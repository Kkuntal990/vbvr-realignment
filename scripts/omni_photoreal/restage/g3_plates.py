"""G-3 re-staged: real plates and bowls sorted on a real kitchen table by a photographed hand.

The abstract task is a stable sort: two kinds of shape, three sizes of each, scattered, then put
in one horizontal line (grouped by kind, small to large). The owner asked for a real kitchen
table with real plates instead of the toy bowls and trays (2026-10-12). Here the abstract
circles are round plates, the squares are square plates and the triangles are deep bowls, each
photographed from above on a plain ground and cut out (one cut-out per size, never enlarged),
and the table is a photograph of a bare kitchen table seen from directly above. A photographed
hand and forearm come in from the nearest long edge (the bottom edge for a piece that starts
below the line; for one that starts above it the top edge, with the same cut-out turned half a
circle), take one piece by its near rim, carry it to its place in the line and go back out,
piece after piece in the final order. The forearm points from the grip at a fixed point 500 px
beyond that edge and keeps the photograph's proportions (no reach is longer than about 350 px).
The whole solution is built frame by frame, so the order holds by construction; between two
pieces nothing moves and the clip is cut there and polished one move at a time
(``restage.polish``).

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g3_plates.py jobs --out F
    PYTHONPATH=src .venv/bin/python -m think_gen.omni_photoreal.restage photos --jobs F
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g3_plates.py build [00000 ...]
"""

from __future__ import annotations

import argparse
import glob
import json
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

REPO = Path(__file__).resolve().parents[3]
BENCH = Path(glob.glob(str(REPO / "outputs/bench500/vbvr-bench/*/G-3_*"))[0])
ASSETS = restage.RUN / "assets"
FAMILY = "G-3"

# ---- the photographs
KINDS = {  # abstract shape -> (crockery, how it is photographed)
    "circle": ("plate", "round dinner plates with a gently raised rim, seen from directly above"),
    "square": ("square plate", "square dinner plates with softly rounded corners and a low "
                               "raised rim, seen from directly above"),
    "triangle": ("bowl", "deep round soup bowls with a steep inside wall, seen from directly "
                         "above, the inside of each bowl visible"),
}  # fmt: skip
GLAZES = {  # glaze -> (words, ground colour of its photograph)
    "blue": ("a glossy cobalt-blue glaze with gentle tonal variation and a slightly darker rim",
             "green"),
    "terracotta": ("a glossy terracotta-orange glaze with fine darker speckles", "green"),
    "sage": ("a satin celadon mint-green glaze, clearly and distinctly green and not grey, with "
             "gentle tonal variation", "blue"),
    "red": ("a glossy tomato-red glaze with gentle tonal variation", "green"),
    "ochre": ("a glossy honey-yellow ochre glaze with a slightly darker rim", "green"),
}  # fmt: skip
# per sample: abstract kind -> glaze (two kinds of one colour get two glazes)
SAMPLES = {
    "00000": {"circle": "blue", "square": "terracotta"},
    "00001": {"triangle": "terracotta", "square": "sage"},
    "00002": {"circle": "red", "square": "blue"},
    "00003": {"triangle": "terracotta", "circle": "ochre"},
    "00004": {"square": "blue", "triangle": "terracotta"},
}
TABLES = {  # per sample: the table and the corner of the kitchen around it
    "00000": "a warm honey-coloured oak plank table with visible wood grain; the backs of two "
             "wooden chairs at the left and right edges and a few terracotta floor tiles in "
             "the corners",
    "00001": "a white-painted farmhouse table with a slightly worn finish and faint grain; a "
             "corner of a woven jute rug and a chair back at the left edge and grey floor "
             "boards at the bottom corners",
    "00002": "a dark walnut dining table with fine grain; two black metal chair backs at the "
             "left and right edges and grey stone floor slabs in the corners",
    "00003": "a pale birch-wood kitchen table with a light grain; the corner of a kitchen "
             "counter with a cupboard door at the top left, a chair back at the right edge and "
             "pale wooden floorboards in the corners",
    "00004": "a pale grey stone-topped kitchen table (honed limestone) with a few fine veins; "
             "two rattan chair backs at the edges and black-and-white floor tiles in the corners",
}  # fmt: skip
RETAKES = ("00002", "00003")  # samples whose table photographs needed two more tries
HAND_VARIANTS = ("a", "b", "c", "d", "e", "f", "g", "h", "i")
LONG_ARMS = ("d", "e", "f")  # the tiny-hand, long-arm tries
SAUCERS = ("g", "h", "i")  # the same, holding a saucer hardly wider than the hand


def sheet_path(kind: str, glaze: str) -> Path:
    """Where the photograph of three pieces of one kind and glaze lives."""
    return ASSETS / f"g3_{KINDS[kind][0].replace(' ', '_')}_{glaze}.png"


def plate_path(sample: str) -> Path:
    """The bare-table photograph of a sample."""
    return restage.item_dir(f"{FAMILY}/{sample}") / "design" / "plate.png"


def jobs() -> list[dict]:
    """Every photograph this family needs, as a jobs list for ``restage photos``."""
    out: list[dict] = []
    for sample, table in TABLES.items():
        prompt = (
            "A real photograph taken from directly above, the camera pointing exactly straight "
            "down with no perspective, close in on the middle of a large kitchen table: "
            f"{table}. The bare table top fills the picture edge to edge, so that at least 92 "
            "percent of the picture is table top, evenly lit and uniform; the table's own edges "
            "are outside the picture except in the extreme corners, where only small slivers of "
            "the room show. The table top is completely bare and uncluttered: no plates, bowls, "
            "cups, cutlery, cloth, food or objects of any kind, and no people or hands. Soft, "
            "even daylight from a window on the upper left, very gentle shadows, natural "
            "colours, sharp detail, no vignette. A candid, true-to-life home photograph."
        )
        for name in ("plate.png", "plate_b.png"):
            out.append({"out": str(plate_path(sample).with_name(name)), "prompt": prompt,
                        "size": [1280, 720]})  # fmt: skip
        if sample in RETAKES:  # the first two tries were tilted or did not fill the picture
            retake = (
                "A real photograph taken from exactly overhead with a long lens, the camera "
                "pointing straight down so that the table's edges are exactly parallel to the "
                f"picture's edges, no perspective and no tilt: {table}. The bare table top fills "
                "the entire picture from edge to edge; the table's own edges are outside the "
                "picture, and only one small sliver of the room shows in a single corner. The "
                "table top is completely bare: no objects, no cloth, no people or hands. Soft "
                "even daylight from a window on the upper left, natural colours, sharp detail, "
                "no vignette, a true-to-life home photograph."
            )
            for name in ("plate_c.png", "plate_d.png"):
                out.append({"out": str(plate_path(sample).with_name(name)), "prompt": retake,
                            "size": [1280, 720]})  # fmt: skip
    seen: set[Path] = set()
    for glazes in SAMPLES.values():
        for kind, glaze in glazes.items():
            path = sheet_path(kind, glaze)
            if path in seen:
                continue
            seen.add(path)
            words, ground = GLAZES[glaze]
            colour = "bright pure green (#00FF00)" if ground == "green" else "pure blue (#0000FF)"
            prompt = (
                f"A product photograph taken from directly above, the camera pointing straight "
                f"down, of three handmade stoneware {KINDS[kind][1]}, side by side in one row "
                f"with wide gaps between them, on a perfectly flat, uniform {colour} background "
                "with flat even light and no cast shadows. The three pieces are the same shape "
                "and the same kind, with the same glaze, but three clearly different sizes: a "
                "small one, a medium one about 1.45 times as wide and a large one about twice as "
                f"wide as the small one. Every piece has {words}, a real hand-thrown irregular "
                "rim, soft highlights and visible depth; it is not a flat disc. Every piece is "
                "completely in the picture and none touches another or the edge. Nothing else "
                "in the picture."
            )
            out.append({"out": str(path), "prompt": prompt, "aspect": "16:9"})
    for variant in HAND_VARIANTS:
        prompt = (
            "A photograph on a perfectly flat, uniform, bright pure green (#00FF00) background, "
            "with flat even light and no shadows, taken from directly above: a person's right "
            "hand and long bare arm come straight up from the bottom edge of the picture and "
            "hold one plain mid-grey round ceramic plate by its near rim, the thumb on top of "
            "the rim and the four fingers underneath it. We look straight down on the hand "
            "and the plate. The arm is very long, bare skin all the way, and runs straight down "
            "out of the bottom of the picture; the hand is small in the picture, about a "
            "seventh of its height. The plate is plain grey with no pattern. Only the hand, the "
            "arm and the one plate; nothing else."
        )
        if (
            variant in LONG_ARMS + SAUCERS
        ):  # the arm must reach from the top of the table to the edge
            prompt = (
                "A photograph on a perfectly flat, uniform, bright pure green (#00FF00) "
                "background, with flat even light and no shadows, taken from directly above and "
                "far away: the picture is very tall and narrow. A person's right hand and a very "
                "long bare arm reach straight up the picture from its bottom edge, as if the "
                "person stood at the bottom edge, and the hand holds one plain mid-grey round "
                "ceramic plate by its near rim, the thumb on top of the rim and the four "
                "fingers underneath it. The hand is tiny in the picture, only about one twelfth "
                "of the picture's height, and the plate is small too; the arm is the longest "
                "part of the picture, bare skin from the hand all the way down to the bottom "
                "edge, with the wrist, forearm, elbow and the start of the upper arm in view. "
                "The plate is plain grey with no pattern. Only the hand, the arm and the one "
                "plate; nothing else."
            )
        if variant in SAUCERS:  # a held plate no bigger than the smallest piece
            prompt = prompt.replace(
                "holds one plain mid-grey round ceramic plate by its near rim",
                "holds one tiny plain mid-grey round ceramic saucer by its near rim, the saucer "
                "hardly wider than the hand itself",
            ).replace("and the plate is small too", "and the saucer is tiny")
        out.append({"out": str(ASSETS / f"g3_hand_{variant}.png"), "prompt": prompt,
                    "aspect": "9:16"})  # fmt: skip
    return out


# ---- the staging
W, H = restage.SIZE
BOX = (120, 80, 1160, 640)  # the bare table every background must give (x0, y0, x1, y1)
WIDTHS = (80, 115, 160)  # drawn width of the small, medium and large piece
GAP = 56  # px between two neighbours in the final line
LINE_Y = 360
# the arm always points at one fixed point: 500 px below the bottom edge, or above the top edge
BASES = {"bottom": np.array([640.0, H + 500.0]), "top": np.array([640.0, -500.0])}
TABLE_FILE = {"00000": "plate.png", "00001": "plate_b.png", "00002": "plate_c.png",
              "00003": "plate_c.png", "00004": "plate.png"}  # fmt: skip
TABLE_ZOOM = {"00000": 1.0, "00001": 1.04, "00002": 1.07, "00003": 1.10, "00004": 1.03}
HAND_USED = "i"
HAND_WIDTH = 64  # px across the hand and the fingers
LIFT = 0.04  # a carried piece grows by this share and its shadow moves away
START_HOLD, END_HOLD, STILL = 10, 19, 8  # frames
HOLD, UP, DOWN, OPEN = 3, 2, 2, 1  # frames of each phase of one move
RISE_PX, SINK_PX, CARRY_PX = 60.0, 70.0, 34.0  # most px per frame of each phase
PROMPT = (
    "Make Video1 look like real camera footage, looking straight down, of the kitchen table in "
    "Image1: a person's right hand reaches in from the nearest edge of the picture, picks up "
    "one plate by its rim, carries it across the table, sets it down and goes back out of the "
    "picture. Image1 is "
    "the first frame. Keep the hand and every plate and bowl exactly where Video1 has them in "
    "every frame, at exactly the size, shape and colour they have in Image1. A piece moves only "
    "while the hand holds it; the others stay perfectly still. One hand only, no second hand, "
    "no body; no piece appears, vanishes, changes or is duplicated."
    + restage.LOCK.replace(", and show no people or hands", "")
)


def shapes(frame: np.ndarray) -> list[dict]:
    """The abstract shapes of a frame: kind (from the fill of its box), width, centre."""
    ground = frame[4, 4].astype(int)
    mask = (np.abs(frame.astype(int) - ground).sum(axis=2) > 40).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    found = []
    for k in range(1, count):
        x, y, w, h, area = (int(v) for v in stats[k])
        if area < 150:
            continue
        fill = area / (w * h)
        kind = "square" if fill > 0.9 else "circle" if fill > 0.7 else "triangle"
        found.append({"kind": kind, "w": w, "area": area, "x": x + w / 2, "y": y + h / 2})
    return found


def read_task(sample: str) -> list[dict]:
    """The six shapes of a sample, in the order of the final line (``place`` 0 to 5)."""
    first = shapes(cv2.imread(str(BENCH / sample / "first_frame.png")))
    final = shapes(cv2.imread(str(BENCH / sample / "final_frame.png")))
    assert len(first) == len(final) == 6, (sample, len(first), len(final))
    pieces = []
    for end in sorted(final, key=lambda s: s["x"]):
        start = min((s for s in first if s["kind"] == end["kind"]),
                    key=lambda s: abs(s["area"] - end["area"]))  # fmt: skip
        pieces.append(
            {"kind": end["kind"], "abstract_w": end["w"], "start_abs": (start["x"], start["y"]),
             "end_abs": (end["x"], end["y"])}
        )  # fmt: skip
    for piece in pieces:
        group = sorted(p["abstract_w"] for p in pieces if p["kind"] == piece["kind"])
        piece["rank"] = group.index(piece["abstract_w"])
        piece["width"] = WIDTHS[piece["rank"]]
        piece["glaze"] = SAMPLES[sample][piece["kind"]]
    for place, piece in enumerate(pieces):
        piece["id"] = piece["place"] = place
    kinds = [p["kind"] for p in pieces]
    ranks = [p["rank"] for p in pieces]
    assert kinds[0] == kinds[1] == kinds[2] != kinds[3] == kinds[4] == kinds[5], kinds
    assert ranks == [0, 1, 2, 0, 1, 2], ranks
    return pieces


def radius(piece: dict) -> float:
    """Half the width, grown a little for a square (its corners) when pieces must keep apart."""
    return piece["width"] / 2 * (1.2 if piece["kind"] == "square" else 1.0)


def line_centres(pieces: list[dict], order: list[int]) -> dict[int, tuple[float, float]]:
    """Final centres: one horizontal line, equal gaps, centred, in the given order of piece ids."""
    total = sum(pieces[i]["width"] for i in order) + GAP * (len(order) - 1)
    x = W / 2 - total / 2
    centres = {}
    for i in order:
        centres[i] = (x + pieces[i]["width"] / 2, float(LINE_Y))
        x += pieces[i]["width"] + GAP
    return centres


def scatter(
    pieces: list[dict], ends: dict[int, tuple[float, float]]
) -> dict[int, tuple[float, float]]:
    """Start centres: the abstract starts mapped into the table, moved apart just enough.

    No piece may touch another or lie where the final line will stand (every final place is a
    circle of its own radius, kept clear by a margin), and all stay inside ``BOX``.
    """
    x0, y0, x1, y1 = BOX
    pos = {}
    for p in pieces:
        ax, ay = p["start_abs"]
        pos[p["id"]] = np.array([x0 + ax / 1024 * (x1 - x0), y0 + ay / 1024 * (y1 - y0)])
    side = {p["id"]: -1.0 if p["start_abs"][1] < 512 else 1.0 for p in pieces}
    for _ in range(6000):
        moved = 0.0
        for p in pieces:
            r, here = radius(p), pos[p["id"]]
            lo = np.array([x0 + r + 10, y0 + r + 10])
            hi = np.array([x1 - r - 10, y1 - r - 10])
            clamped = np.clip(here, lo, hi)
            moved += float(np.abs(clamped - here).sum())
            here[:] = clamped
            for q in pieces:  # keep clear of every final place (a vertical push to the near side)
                need = r + radius(q) + 16
                dx = here[0] - ends[q["id"]][0]
                if abs(dx) < need:
                    dy = need * np.sqrt(1 - (dx / need) ** 2)
                    sign = np.sign(here[1] - LINE_Y) or side[p["id"]]
                    if abs(here[1] - LINE_Y) < dy:
                        moved += dy - abs(here[1] - LINE_Y)
                        here[1] = LINE_Y + sign * (dy + 0.5)
        for a in range(len(pieces)):
            for b in range(a + 1, len(pieces)):
                pa, pb = pos[pieces[a]["id"]], pos[pieces[b]["id"]]
                need = radius(pieces[a]) + radius(pieces[b]) + 20
                gap = pa - pb
                dist = float(np.hypot(*gap)) or 1e-3
                if dist < need:
                    push = gap / dist * (need - dist) / 2
                    pa += push
                    pb -= push
                    moved += need - dist
        if moved < 1e-3:
            break
    return {i: (float(v[0]), float(v[1])) for i, v in pos.items()}


# ---- the crockery
def straightened(piece: dict) -> dict:
    """A square plate turned until its sides are level (the model draws them a little askew)."""
    pad = 24
    alpha = cv2.copyMakeBorder(piece["alpha"], pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
    bgr = cv2.copyMakeBorder(piece["bgr"], pad, pad, pad, pad, cv2.BORDER_REPLICATE)
    contours, _ = cv2.findContours((alpha > 0.5).astype(np.uint8), cv2.RETR_EXTERNAL,
                                   cv2.CHAIN_APPROX_NONE)  # fmt: skip
    (cx, cy), _, angle = cv2.minAreaRect(max(contours, key=len))
    angle = angle % 90
    angle = angle - 90 if angle > 45 else angle
    best = None
    for turn in (angle, -angle):
        matrix = cv2.getRotationMatrix2D((cx, cy), turn, 1.0)
        size = (alpha.shape[1], alpha.shape[0])
        a = cv2.warpAffine(alpha, matrix, size)
        box = cv2.boundingRect((a > 0.5).astype(np.uint8))
        if best is None or box[2] * box[3] < best[0]:
            best = (box[2] * box[3], matrix)
    size = (alpha.shape[1], alpha.shape[0])
    return {"alpha": cv2.warpAffine(alpha, best[1], size),
            "bgr": cv2.warpAffine(bgr, best[1], size, borderMode=cv2.BORDER_REPLICATE)}  # fmt: skip


def at_width(piece: dict, width: int) -> dict:
    """A cut-out cropped to its alpha and scaled DOWN so it is ``width`` px across."""
    x, y, w, h = cv2.boundingRect((piece["alpha"] > 0.05).astype(np.uint8))
    factor = width / w
    assert factor < 1.0, "a cut-out must never be enlarged"
    size = (int(round(w * factor)), int(round(h * factor)))
    bgr = cv2.resize(piece["bgr"][y : y + h, x : x + w], size, interpolation=cv2.INTER_AREA)
    alpha = cv2.resize(piece["alpha"][y : y + h, x : x + w], size, interpolation=cv2.INTER_AREA)
    return {"bgr": bgr, "alpha": alpha}


def crockery(sample: str) -> dict[tuple[str, int], dict]:
    """Cut-outs of a sample: (kind, rank) -> sprite, each at the one size it is drawn."""
    out = {}
    for kind, glaze in SAMPLES[sample].items():
        sheet = cv2.imread(str(sheet_path(kind, glaze)))
        found = restage.cutouts(sheet, 40000, GLAZES[glaze][1])
        found = sorted(found, key=lambda c: -c["alpha"].sum())[:3]
        assert len(found) == 3, (kind, glaze, len(found))
        found.sort(key=lambda c: c["box"][2])
        for rank, piece in enumerate(found):
            if kind == "square":
                piece = straightened(piece)
            out[(kind, rank)] = at_width(piece, WIDTHS[rank])
    return out


# ---- the hand
def hand_sprite(variant: str = HAND_USED) -> dict:
    """The photographed hand and forearm without the saucer it held, ready to draw.

    Two layers: ``body`` is all the skin (it goes UNDER the held piece, which hides the fingers
    that went beneath the saucer) and ``thumb`` is the skin that lay over the saucer (it goes
    OVER the piece). ``tip`` is the thumb tip (the grip), ``u`` the unit vector from the tip to
    the saucer's middle, ``inset`` how far inside the saucer's rim the tip lay and ``axis`` the
    forearm's direction. The forearm keeps the photograph's proportions (no lengthening): no
    reach is longer than the arm.
    """
    sheet = cv2.imread(str(ASSETS / f"g3_hand_{variant}.png"))
    whole = max(restage.cutouts(sheet, 20000), key=lambda c: c["alpha"].size)
    bgr, cut = whole["bgr"], whole["alpha"]
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    skin = (hsv[..., 1] > 45) & ((hsv[..., 0] < 28) | (hsv[..., 0] > 168)) & (cut > 0.5)
    skin = cv2.morphologyEx(skin.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(skin, 8)
    skin = (labels == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))).astype(np.uint8)
    grey = ((hsv[..., 1] < 40) & (cut > 0.5) & (skin == 0)).astype(np.uint8)
    grey = cv2.morphologyEx(grey, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(grey, 8)
    plate = (labels == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))).astype(np.uint8)
    contours, _ = cv2.findContours(plate, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    (cx, cy), rim = cv2.minEnclosingCircle(max(contours, key=len))
    # the skin's own edge carries the green ground's spill: repaint it from the skin just inside
    core = cv2.erode(skin, np.ones((13, 13), np.uint8)).astype(np.float32)
    weight = cv2.GaussianBlur(core, (0, 0), 6) + 1e-4
    fill = cv2.GaussianBlur(bgr.astype(np.float32) * core[..., None], (0, 0), 6) / weight[..., None]
    edge = (skin > 0) & (core == 0)
    bgr = bgr.copy()
    bgr[edge] = np.clip(fill[edge], 0, 255).astype(np.uint8)
    ys, xs = np.nonzero(skin)
    dist = np.hypot(xs - cx, ys - cy)
    inside = np.nonzero(dist < rim - 2)[0]
    tip_k = inside[int(np.argmin(dist[inside]))]  # the skin nearest the saucer's middle
    tip = np.array([xs[tip_k], ys[tip_k]], np.float32)
    centre = np.array([cx, cy], np.float32)
    toward = (centre - tip) / np.linalg.norm(centre - tip)
    inset = float(rim - np.linalg.norm(centre - tip))
    rows = np.nonzero(skin.any(axis=1))[0]
    width = skin.sum(axis=1).astype(np.float32)
    top = int(tip[1])
    low, high = top + int(0.2 * (rows[-1] - top)), top + int(0.5 * (rows[-1] - top))
    wrist = low + int(np.argmin(cv2.GaussianBlur(width[low:high, None], (1, 0), 15)[:, 0]))
    knuckles = float(width[top : wrist - 100].max())
    disc = np.zeros_like(skin)
    cv2.circle(disc, (int(cx), int(cy)), int(rim - 1), 1, -1)
    soft = cv2.GaussianBlur(cv2.erode(skin, np.ones((3, 3), np.uint8)).astype(np.float32),
                            (0, 0), 1.6) * cut  # fmt: skip

    f = HAND_WIDTH / knuckles

    def scaled(image: np.ndarray) -> np.ndarray:
        size = (int(image.shape[1] * f), int(image.shape[0] * f))
        return cv2.resize(image.astype(np.float32), size, interpolation=cv2.INTER_AREA)

    colour, body, thumb = scaled(bgr), scaled(soft), scaled(soft * disc)
    xs_b, ys_b = np.nonzero(body[-60:] > 0.5)[1], np.nonzero(body[-60:] > 0.5)[0]
    end = np.array([xs_b.mean(), ys_b.mean() + body.shape[0] - 60])
    rows_w = np.nonzero(body[int(wrist * f) - 2 : int(wrist * f) + 2] > 0.5)
    mid = np.array([rows_w[1].mean(), wrist * f])
    axis = (end - mid) / np.linalg.norm(end - mid)
    points = np.argwhere(body > 0.1)[::3][:, ::-1].astype(np.float32)
    return {"bgr": np.clip(colour, 0, 255).astype(np.uint8), "body": body, "thumb": thumb,
            "tip": tip * f, "u": toward, "inset": inset * f, "axis": axis,
            "hull": cv2.convexHull(points)[:, 0, :], "width": HAND_WIDTH}  # fmt: skip


def pose(hand: dict, grip: np.ndarray, scale: float, base: np.ndarray) -> np.ndarray:
    """2x3 matrix drawing the hand with its thumb tip on ``grip`` and its forearm aimed at ``base``.

    For the top edge the base is above the picture: the same cut-out, turned about half a circle.
    """
    aim = base - grip
    turn = np.arctan2(aim[1], aim[0]) - np.arctan2(hand["axis"][1], hand["axis"][0])
    c, s = np.cos(turn) * scale, np.sin(turn) * scale
    matrix = np.array([[c, -s], [s, c]], np.float32)
    return np.hstack([matrix, (grip - matrix @ hand["tip"])[:, None]]).astype(np.float32)


def held_offset(hand: dict, grip: np.ndarray, scale: float, piece: dict,
                base: np.ndarray) -> np.ndarray:  # fmt: skip
    """From the thumb tip to the middle of the piece it holds (tip a little inside the rim)."""
    toward = pose(hand, grip, 1.0, base)[:, :2] @ hand["u"]
    half = piece["width"] / 2
    if piece["kind"] == "square":  # a square is held by the middle of its near side
        toward = toward * np.array([0.4, 1.0])
        toward /= np.linalg.norm(toward)
        half = half / max(abs(toward[0]), abs(toward[1]))
    inset = min(hand["inset"], 0.3 * piece["width"] / 2)
    return toward * scale * (half - inset)


def grip_for(hand: dict, centre: np.ndarray, scale: float, piece: dict,
             base: np.ndarray) -> np.ndarray:  # fmt: skip
    """The thumb-tip position that holds ``piece`` with its middle at ``centre``."""
    side = 1.0 if base[1] > H else -1.0  # the grip is on the piece's near side: below or above
    grip = centre + np.array([0.0, side * piece["width"] / 2 * scale])
    for _ in range(6):
        grip = centre - held_offset(hand, grip, scale, piece, base)
    return grip


def rest_grip(hand: dict, grip: np.ndarray, base: np.ndarray) -> np.ndarray:
    """Where the hand waits: along its own arm beyond ``grip``, wholly out of the picture."""
    aim = (base - grip) / np.linalg.norm(base - grip)
    for step in range(0, 2000, 10):
        here = grip + aim * step
        matrix = pose(hand, here, 1.0, base)
        y = (hand["hull"] @ matrix[:, :2].T + matrix[:, 2])[:, 1]
        if (base[1] > H and y.min() >= H + 6) or (base[1] < 0 and y.max() <= -6):
            return here
    raise RuntimeError("the hand never leaves the picture")


def arm_margin(hand: dict, matrix: np.ndarray, base: np.ndarray) -> float:
    """How far beyond the picture's edge the arm's cut end lies (negative: it would show)."""
    h, w = hand["bgr"].shape[:2]
    ends = np.array([[0, h - 1], [w - 1, h - 1]], np.float32) @ matrix[:, :2].T + matrix[:, 2]
    return float(ends[:, 1].min() - H) if base[1] > H else float(-ends[:, 1].max())


# ---- drawing
def lay_piece(canvas: np.ndarray, sprite: dict, centre: tuple[float, float],
              lift: float = 0.0) -> np.ndarray:  # fmt: skip
    """A piece on the table with its contact shadow (lifted: larger, shadow moved off)."""
    scale = 1 + LIFT * lift
    bgr, alpha = restage.placed(sprite, centre, 0.0, scale, canvas.shape)
    canvas = restage.shadow(canvas, alpha, (2, 3), 2.0, 0.42 * (1 - 0.75 * lift))
    canvas = restage.shadow(canvas, alpha, (6 + 9 * lift, 8 + 12 * lift), 5 + 6 * lift,
                            0.30 - 0.08 * lift)  # fmt: skip
    return restage.over(canvas, bgr, alpha)


def warped(hand: dict, matrix: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The hand's colour, body alpha and thumb alpha drawn into the frame."""
    size = (W, H)
    bgr = cv2.warpAffine(hand["bgr"], matrix, size, flags=cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_REPLICATE)  # fmt: skip
    body = cv2.warpAffine(hand["body"], matrix, size, flags=cv2.INTER_LINEAR)
    thumb = cv2.warpAffine(hand["thumb"], matrix, size, flags=cv2.INTER_LINEAR)
    return bgr, body, thumb


def table_photo(sample: str) -> np.ndarray:
    """The bare table of a sample: the chosen photograph, enlarged a little about its middle.

    Some photographs showed a chair or the floor inside the central 1040x560 px that the pieces
    use; a crop of the middle, scaled up by ``TABLE_ZOOM``, puts those edges outside it.
    """
    image = cv2.imread(str(plate_path(sample).with_name(TABLE_FILE[sample])))
    zoom = TABLE_ZOOM[sample]
    if zoom > 1.0:
        w, h = round(W / zoom), round(H / zoom)
        x, y = (W - w) // 2, (H - h) // 2
        image = cv2.resize(image[y : y + h, x : x + w], (W, H), interpolation=cv2.INTER_CUBIC)
    return image


# ---- one sample
def compose(sample: str, order: list[int] | None = None) -> tuple[list[np.ndarray], dict]:
    """The composite frames and the report of one sample.

    ``order`` (piece ids, left to right) is the line the hand builds; the default is the
    abstract's own, any other is for calibrating the check with a wrong video.
    """
    pieces = read_task(sample)
    order = order or [p["id"] for p in pieces]
    right = line_centres(pieces, [p["id"] for p in pieces])
    starts = scatter(pieces, right)
    ends = line_centres(pieces, order)
    table = table_photo(sample).astype(np.float32)
    sprites = crockery(sample)
    hand = hand_sprite()
    sprite_of = {p["id"]: sprites[(p["kind"], p["rank"])] for p in pieces}
    where = {i: np.array(c, np.float64) for i, c in starts.items()}
    frames: list[np.ndarray] = []
    centres: list[list[list[float]]] = []
    marks: list[dict] = []
    edge = {"base": BASES["bottom"], "name": "bottom"}  # the edge the hand now comes from

    def shoot(grasped: int | None = None, grip: np.ndarray | None = None, lift: float = 0.0,
              count: int = 1) -> None:  # fmt: skip
        canvas = table.copy()
        for i in sorted(where, key=lambda k: where[k][1]):
            if i != grasped:
                canvas = lay_piece(canvas, sprite_of[i], tuple(where[i]))
        thumb = None
        if grip is not None:
            scale = 1 + LIFT * lift
            matrix = pose(hand, grip, scale, edge["base"])
            bgr, body, thumb_alpha = warped(hand, matrix)
            canvas = restage.shadow(canvas, body, (13 + 5 * lift, 18 + 7 * lift), 9.0, 0.24)
            canvas = restage.over(canvas, bgr, body)
            thumb = (bgr, thumb_alpha)
        if grasped is not None:
            canvas = lay_piece(canvas, sprite_of[grasped], tuple(where[grasped]), lift)
        if thumb is not None:
            canvas = restage.shadow(canvas, thumb[1], (3, 4), 3.0, 0.25)
            canvas = restage.over(canvas, *thumb)
        image = np.clip(canvas, 0, 255).astype(np.uint8)
        frames.extend([image] * count)
        centres.extend([[[round(float(where[i][0]), 2), round(float(where[i][1]), 2)]
                         for i in sorted(where)]] * count)  # fmt: skip
        mark = {"grasped": grasped}
        if grip is not None:
            mark.update(grip=[round(float(v), 1) for v in grip], edge=edge["name"],
                        margin=round(arm_margin(hand, matrix, edge["base"]), 1))  # fmt: skip
        marks.extend([mark] * count)

    cuts: list[int] = []
    stills: list[dict] = []
    moves: list[dict] = []
    moved: list[int] = []
    shoot(count=START_HOLD)
    stills.append({"frame": START_HOLD // 2, "moved": []})
    todo = [i for i in order if float(np.hypot(*(np.array(ends[i]) - where[i]))) > 3.0]
    for number, i in enumerate(todo):
        piece, first = pieces[i], len(frames)
        start, end = where[i].copy(), np.array(ends[i])
        # a piece lying above the line is fetched from the top edge, one below it from the bottom
        edge["name"] = "top" if start[1] < LINE_Y else "bottom"
        edge["base"] = BASES[edge["name"]]
        base = edge["base"]
        g0 = grip_for(hand, start, 1.0, piece, base)
        away = rest_grip(hand, g0, base)
        steps = int(np.clip(np.ceil(np.linalg.norm(away - g0) / RISE_PX), 6, 12))
        for u in restage.ease(np.arange(1, steps + 1) / steps):
            shoot(i, away + (g0 - away) * u)
        shoot(i, g0, count=HOLD)
        for k in range(1, UP + 1):
            shoot(i, grip_for(hand, start, 1 + LIFT * k / UP, piece, base), k / UP)
        carry = int(np.clip(np.ceil(np.linalg.norm(end - start) / CARRY_PX), 7, 14))
        for u in restage.ease(np.arange(1, carry + 1) / carry):
            where[i] = start + (end - start) * u
            shoot(i, grip_for(hand, where[i], 1 + LIFT, piece, base), 1.0)
        for k in range(1, DOWN + 1):
            shoot(i, grip_for(hand, end, 1 + LIFT * (1 - k / DOWN), piece, base), 1 - k / DOWN)
        g1 = grip_for(hand, end, 1.0, piece, base)
        shoot(i, g1, count=OPEN)
        gone = rest_grip(hand, g1, base)
        steps = int(np.clip(np.ceil(np.linalg.norm(gone - g1) / SINK_PX), 5, 10))
        for u in restage.ease(np.arange(1, steps + 1) / steps):
            shoot(i, g1 + (gone - g1) * u)
        reach, along = 0.0, 0.0  # the grip's distance from its edge, and the arm's length to it
        for mark in marks[first:]:
            if "grip" in mark:
                y = mark["grip"][1]
                near = (H - y) if edge["name"] == "bottom" else y
                aim = base - np.array(mark["grip"])
                reach = max(reach, near)
                along = max(along, near * np.linalg.norm(aim) / abs(aim[1]) if near > 0 else 0.0)
        moves.append({"piece": i, "frames": [first, len(frames)], "edge": edge["name"],
                      "reach": round(reach, 1), "arm_visible": round(along, 1)})  # fmt: skip
        moved.append(i)
        if number < len(todo) - 1:
            cuts.append(len(frames) + STILL // 2)
            shoot(count=STILL)
            stills.append({"frame": len(frames) - STILL // 2, "moved": list(moved)})
    shoot(count=END_HOLD)
    stills.append({"frame": len(frames) - 1, "moved": list(moved)})
    report = {
        "item": f"{FAMILY}/{sample}",
        "pieces": [{"id": p["id"], "kind": p["kind"], "glaze": p["glaze"], "rank": p["rank"],
                    "width": p["width"], "abstract_w": p["abstract_w"], "place": p["place"],
                    "start": [round(v, 2) for v in starts[p["id"]]],
                    "end": [round(v, 2) for v in ends[p["id"]]],
                    "moved": p["id"] in moved} for p in pieces],
        "order": order, "moves": moves, "cuts": cuts, "stills": stills, "frames": len(frames),
        "fps": restage.FPS, "line_y": LINE_Y, "gap": GAP, "table_file": TABLE_FILE[sample],
        "table_zoom": TABLE_ZOOM[sample], "hand": HAND_USED, "hand_width": HAND_WIDTH,
        "centres": centres, "marks": marks,
        "reach_max": max((m["reach"] for m in moves), default=0.0),
        "arm_margin_min": min((m["margin"] for m in marks if "margin" in m), default=0.0),
    }  # fmt: skip
    return frames, report


def build(sample: str) -> dict:
    """Write the composite, its end frames, report and polish request of one sample."""
    frames, report = compose(sample)
    item = report["item"]
    seconds = len(frames) / restage.FPS
    folder = restage.write_design(item, frames, {"prompt": PROMPT, "references": ["first.png"],
                                                 "duration_s": round(seconds, 3),
                                                 "cuts": report["cuts"]})  # fmt: skip
    cv2.imwrite(str(folder / "table.png"), table_photo(sample))
    (folder / "composite.json").write_text(json.dumps(report))
    return report


def main() -> None:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("jobs", help="write the jobs file of the photographs")
    make.add_argument("--out", type=Path, required=True)
    run = commands.add_parser("build", help="build the composites")
    run.add_argument("samples", nargs="*", default=sorted(SAMPLES))
    args = parser.parse_args()
    if args.command == "jobs":
        args.out.write_text(json.dumps(jobs(), indent=1))
        print(args.out, len(jobs()), "photographs")
    else:
        for sample in args.samples:
            r = build(sample)
            print(
                r["item"],
                "frames",
                r["frames"],
                "(%.1f s)" % (r["frames"] / restage.FPS),
                "cuts",
                r["cuts"],
                "edges",
                "".join(m["edge"][0] for m in r["moves"]),
                "reach",
                [m["reach"] for m in r["moves"]],
                "arm",
                max(m["arm_visible"] for m in r["moves"]),
                "end margin",
                r["arm_margin_min"],
            )


if __name__ == "__main__":
    main()
