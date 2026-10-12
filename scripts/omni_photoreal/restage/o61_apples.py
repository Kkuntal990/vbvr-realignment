"""O-61 re-staged: red apples grow on a tree until there are as many as the target count.

The owner replaced the row of symbols (2026-10-12): "edit until we have 6 fruits on the tree".
The abstract sample is a row of symbols with one target symbol; new copies of it are inserted
until the sequence holds N. Here the target symbol is a RED apple on an apple tree
(``design/plate.png``, a photograph of the tree with no fruit). Every other symbol of the abstract
row is one green or yellow apple already hanging on the tree, together with one red apple. Then
K more red apples grow, one after another, each at its own free spot of the crown: a tiny green
bud swells to a full apple in about 1.5 s while it ripens from green to red, and it stays. The
count therefore holds by construction: N red apples at the end, and the green and yellow ones
never change. Arrangement is free; the apples sit on foliage, well apart, and are spread over
the crown. Each hangs from its stalk with a soft shadow and occlusion on the leaves around it.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o61_apples.py [sample ...]
"""

from __future__ import annotations

import glob
import json
import re
import sys
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

REPO = Path(__file__).resolve().parents[3]
BENCH = Path(glob.glob(str(REPO / "outputs/bench500/vbvr-bench/*/O-61_*"))[0])
ASSETS = restage.RUN / "assets" / "apples.png"
# An apple takes 1.5 s to grow, at a steady rate: at 0.9 s with an eased size it went from a
# sixth to most of its size in about 0.3 s, which the reviewer read as popping in.
START_HOLD_S, END_HOLD_S, GROW_S, LEAD_S = 0.5, 1.3, 1.5, 0.1
# others: symbols of the abstract row besides the target (checked against its first frame);
# radius: apple radius in px; light/exposure: the plate's light on the apples; crown: an outline
# the apples stay inside (they must also sit on foliage); avoid: boxes (x0, y0, x1, y1) kept clear
# (the trunk seen through the leaves); gap: closest two apples; seed: layout draw
SAMPLES = {
    "00000": {"others": 3, "radius": 25, "light": (1.0, 0.97, 0.90), "exposure": 1.0, "seed": 3,
              "crown": [(220, 150), (500, 70), (800, 50), (1000, 120), (1090, 260), (1020, 400),
                        (860, 490), (700, 520), (520, 520), (330, 460), (200, 350)],
              "avoid": [(600, 140, 690, 560)]},
    "00001": {"others": 3, "radius": 25, "light": (0.96, 0.98, 1.0), "exposure": 0.95, "seed": 3,
              "crown": [(340, 260), (430, 150), (560, 80), (700, 60), (830, 100), (930, 200),
                        (990, 300), (930, 400), (840, 470), (720, 540), (560, 540), (440, 480),
                        (350, 400)],
              "avoid": [(590, 480, 670, 600)]},
    "00002": {"others": 3, "radius": 24, "light": (1.0, 0.88, 0.68), "exposure": 1.0, "seed": 3,
              "leaf_margin": 16,
              "crown": [(200, 180), (380, 80), (600, 40), (850, 60), (1000, 150), (1080, 300),
                        (980, 420), (850, 500), (700, 530), (540, 520), (380, 480), (250, 400),
                        (170, 300)],
              "avoid": [(590, 470, 690, 620)]},
    "00003": {"others": 4, "radius": 24, "light": (1.0, 0.99, 0.95), "exposure": 1.0, "seed": 3,
              "crown": [(200, 200), (420, 70), (700, 40), (1000, 80), (1170, 200), (1180, 350),
                        (1080, 450), (900, 550), (720, 590), (560, 590), (380, 540), (250, 450),
                        (150, 330)],
              "avoid": [(600, 560, 680, 700)]},
    "00004": {"others": 5, "radius": 25, "light": (1.0, 0.97, 0.90), "exposure": 1.0, "seed": 3,
              "gap": 100,
              "crown": [(330, 260), (420, 170), (560, 130), (700, 120), (800, 190), (900, 260),
                        (980, 340), (940, 430), (840, 500), (720, 560), (600, 590), (500, 540),
                        (400, 470), (320, 380)],
              "avoid": [(590, 570, 680, 720)]},
}  # fmt: skip
# Round 1 (samples 00000, 00002 and 00003 passed with it) had no sentence on ripening or on bare
# spots: in 00001 and 00004 Omni then ripened a green apple to red, grew a spot early and let it
# vanish again, so the wording below says that the others never change and that a spot stays bare.
PROMPT = (
    "Make Video1 look like real camera footage of the apple tree in Image1, filmed as a "
    "time-lapse: new red apples grow on the tree one at a time and stay. Image1 is the first "
    "frame. Keep every apple exactly where Video1 has it and grow each new apple at exactly the "
    "moment and place Video1 does, never two at once. The green and yellow apples that hang on "
    "the tree from the start never ripen: they stay exactly as green and yellow as in Image1 in "
    "every frame, and so does the red apple that is already there. Until Video1 grows a new "
    "apple at a spot, that spot shows only leaves. Never add, remove or move an apple. The "
    "leaves and branches stay as they are."
)


def parse_prompt(sample: str) -> tuple[int, int]:
    """Target count N and number of inserted symbols K from the abstract sample's prompt."""
    text = (BENCH / sample / "prompt.txt").read_text()
    target = re.search(r"(?:minimum|at least) (\d+)", text)
    inserted = re.search(r"[Ii]nsert (\d+)", text)
    if not target or not inserted:
        raise RuntimeError(f"O-61/{sample}: cannot read the counts from {text!r}")
    return int(target.group(1)), int(inserted.group(1))


def abstract_count(sample: str) -> int:
    """Symbols in the abstract first frame (coloured shapes, outlines included)."""
    frame = cv2.imread(str(BENCH / sample / "first_frame.png"))
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = ((hsv[..., 1] > 70) & (hsv[..., 2] > 90)).astype(np.uint8)
    mask = cv2.dilate(mask, np.ones((3, 3), np.uint8))
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    return int(sum(1 for k in range(1, count) if stats[k, cv2.CC_STAT_AREA] > 40))


# ---- sprites
def load_sprites() -> dict[str, list[dict]]:
    """Whole, clean apples (bottom row of the product photograph) by colour."""
    pieces = restage.cutouts(cv2.imread(str(ASSETS)), 8000, "blue")
    found: dict[str, list[dict]] = {"red": [], "green": [], "yellow": []}
    for piece in pieces:
        x, y, w, h = piece["box"]
        if y < 500 or h < 420:  # the top row's bottoms are blurred into the next row
            continue
        solid = piece["alpha"] > 0.9
        hue = float(np.median(cv2.cvtColor(piece["bgr"], cv2.COLOR_BGR2HSV)[..., 0][solid]))
        name = "red" if hue < 12 or hue > 165 else "yellow" if hue < 34 else "green"
        widths = (piece["alpha"] > 0.5).sum(axis=1)
        rows = np.flatnonzero(widths > 0.4 * widths.max())
        piece["body_cy"] = float((rows[0] + rows[-1]) / 2)  # body centre below the stalk top
        piece["body_r"] = float(widths.max() / 2)
        found[name].append(piece)
    for name, pool in found.items():
        if not pool:
            raise RuntimeError(f"no {name} apple found in {ASSETS}")
    return found


def lit_sprite(piece: dict, spec: dict, size: float, flip: bool) -> np.ndarray:
    """Premultiplied linear RGBA of one apple at its final size, in the plate's light."""
    rgb = restage.to_linear(piece["bgr"][..., ::-1].astype(np.float32))
    grey = rgb @ np.float32([0.2126, 0.7152, 0.0722])
    rgb = grey[..., None] + 0.94 * (rgb - grey[..., None])  # a little less saturated than studio
    rgb = rgb * np.float32(spec["light"]) * restage.to_linear(np.float32(255 * spec["exposure"]))
    alpha = piece["alpha"]
    scale = size / piece["body_r"]
    out = np.dstack([rgb * alpha[..., None], alpha]).astype(np.float32)
    out = cv2.resize(out, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    return cv2.flip(out, 1) if flip else out


class Apple:
    """One apple: where it hangs, what colour it is, and (if it grows) when."""

    def __init__(self, centre: tuple[float, float], radius: float, colour: str, grown: bool,
                 start: float, sprites: dict[str, list[dict]], spec: dict,
                 rng: np.random.Generator) -> None:  # fmt: skip
        self.centre, self.radius, self.colour, self.grown = centre, radius, colour, grown
        self.start, self.end = start, start + GROW_S
        self.angle = float(rng.uniform(-7, 7))  # degrees, about the stalk
        flip = bool(rng.integers(2))
        self.ripe = {}
        for name in ("green", "yellow", "red") if grown else (colour,):
            piece = sprites[name][int(rng.integers(len(sprites[name])))]
            self.ripe[name] = (piece, lit_sprite(piece, spec, radius, flip))
        piece = self.ripe["red" if grown else colour][0]
        self.drop = piece["body_cy"] * radius / piece["body_r"]  # stalk top to body centre
        c, s = np.cos(np.radians(self.angle)), np.sin(np.radians(self.angle))
        self.turn = np.float32([[c, -s], [s, c]])
        self.anchor = np.float32(centre) - self.turn @ np.float32([0, self.drop])
        self.half = int(3.2 * radius)  # the box that holds the apple and its shadow
        self.box = (int(centre[0]) - self.half, int(centre[1]) - self.half)

    def layer(self, fraction: float, ripeness: float) -> tuple[np.ndarray, np.ndarray]:
        """Premultiplied colour and alpha of the apple in its box, ``fraction`` of full size."""
        size = 2 * self.half
        names = list(self.ripe)
        # an apple ripens green -> yellow -> red; a cross-fade straight to red passes through brown
        weights = [1.0] if len(names) == 1 else [
            float(np.clip(1 - 2 * ripeness, 0, 1)), 1 - abs(2 * ripeness - 1),
            float(np.clip(2 * ripeness - 1, 0, 1)),
        ]  # fmt: skip
        out = np.zeros((size, size, 4), np.float32)
        for name, weight in zip(names, weights):
            if weight <= 0:
                continue
            sprite = self.ripe[name][1]
            w = max(2, int(round(sprite.shape[1] * fraction)))
            h = max(2, int(round(sprite.shape[0] * fraction)))
            small = cv2.resize(sprite, (w, h), interpolation=cv2.INTER_AREA)
            if name == "green" and len(names) > 1:  # the bud
                small = small * np.float32([0.8, 0.8, 0.8, 1.0])  # an unripe bud is darker
            top = np.float32([w / 2, 0.0])
            offset = self.anchor - np.float32(self.box) - self.turn @ top
            matrix = np.hstack([self.turn, offset[:, None]]).astype(np.float32)
            out += weight * cv2.warpAffine(small, matrix, (size, size), flags=cv2.INTER_LINEAR)
        return out[..., :3], np.clip(out[..., 3], 0, 1)

    def put(self, canvas: np.ndarray, fraction: float = 1.0, ripeness: float = 1.0,
            fade: float = 1.0) -> None:  # fmt: skip
        """Shadow, occlusion and apple on ``canvas`` (linear light), in place."""
        colour, alpha = self.layer(fraction, ripeness)
        alpha, colour = alpha * fade, colour * fade
        r = self.radius
        x0, y0 = self.box
        window = canvas[y0 : y0 + 2 * self.half, x0 : x0 + 2 * self.half]
        shifted = cv2.warpAffine(alpha, np.float32([[1, 0, 0.12 * r], [0, 1, 0.34 * r]]),
                                 alpha.shape[::-1])  # fmt: skip
        cast = cv2.GaussianBlur(shifted, (0, 0), 0.32 * r) * 0.42
        around = cv2.GaussianBlur(alpha, (0, 0), 0.55 * r) * 0.30
        window *= ((1 - cast) * (1 - around))[..., None]
        window *= (1 - alpha)[..., None]
        window += colour


# ---- layout
def crown_places(plate: np.ndarray, spec: dict, total: int, rng: np.random.Generator) -> list:
    """``total`` well-spread spots on the foliage, inside the crown outline."""
    r = spec["radius"]
    outline = np.zeros(plate.shape[:2], np.uint8)
    cv2.fillPoly(outline, [np.array(spec["crown"], np.int32)], 1)
    for x0, y0, x1, y1 in spec.get("avoid", []):
        outline[y0:y1, x0:x1] = 0
    blur = cv2.blur(plate, (3, 3)).astype(int)
    b, g, red = blur[..., 0], blur[..., 1], blur[..., 2]
    leaf = ((g >= red - spec.get("leaf_margin", 4)) & (g > b + 10)).astype(np.float32)
    disc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(2.6 * r) | 1,) * 2)
    cover = cv2.filter2D(leaf, -1, disc.astype(np.float32) / disc.sum())
    edge = cv2.distanceTransform(outline, cv2.DIST_L2, 5)
    ok = (outline > 0) & (cover > 0.85) & (edge > 1.6 * r)
    ys, xs = np.nonzero(ok)
    if len(xs) < 200:
        raise RuntimeError(f"too little foliage to place {total} apples ({len(xs)} px)")
    gap = spec.get("gap", 115)
    chosen: list[np.ndarray] = []
    for _ in range(total):
        pool = rng.choice(len(xs), size=min(len(xs), 2500), replace=False)
        points = np.stack([xs[pool], ys[pool]], axis=1).astype(float)
        if chosen:
            near = np.min([np.linalg.norm(points - c, axis=1) for c in chosen], axis=0)
        else:
            near = np.full(len(points), 1e3)
        inside = np.clip(edge[ys[pool], xs[pool]] / (6 * r), 0, 1)
        score = np.minimum(near, 2.2 * gap) * (0.55 + 0.45 * inside)
        score[near < gap] = -1.0
        if score.max() < 0:
            raise RuntimeError(f"no free spot {gap} px from the others for apple {len(chosen)}")
        chosen.append(points[int(np.argmax(score))])
    return [(float(p[0]), float(p[1])) for p in chosen]


def assign(places: list, others: int, grown: int) -> list[tuple[str, bool, int]]:
    """Colour, grown or not, and growth rank of each spot: grown ones are spread, in order."""
    pts = np.array(places)
    order = [0]  # farthest-first: each growth lands far from the earlier ones
    while len(order) < grown:
        rest = [i for i in range(len(pts)) if i not in order]
        order.append(max(rest, key=lambda i: min(np.linalg.norm(pts[i] - pts[j]) for j in order)))
    rest = [i for i in range(len(pts)) if i not in order]
    # the one red apple that was there from the start: the spot farthest from the growths
    start_red = max(rest, key=lambda i: min(np.linalg.norm(pts[i] - pts[j]) for j in order))
    roles: dict[int, tuple[str, bool, int]] = {i: ("red", True, k) for k, i in enumerate(order)}
    roles[start_red] = ("red", False, -1)
    others_at = sorted((i for i in rest if i != start_red), key=lambda i: pts[i][0])
    for k, i in enumerate(others_at):
        roles[i] = ("green" if k % 2 == 0 else "yellow", False, -1)
    return [roles[i] for i in range(len(pts))]


def build(sample: str) -> dict:
    """Composite, end frames, report and polish request of one sample."""
    item = f"O-61/{sample}"
    spec = SAMPLES[sample]
    target, inserted = parse_prompt(sample)
    if target != inserted + 1:
        raise RuntimeError(
            f"{item}: target {target} but {inserted} inserted (expected {target - 1})"
        )
    if abstract_count(sample) != spec["others"] + 1:
        raise RuntimeError(f"{item}: abstract frame has {abstract_count(sample)} symbols")
    folder = restage.item_dir(item) / "design"
    plate = cv2.imread(str(folder / "plate.png"))
    rng = np.random.default_rng(100 * spec["seed"] + int(sample))
    total = spec["others"] + 1 + inserted
    places = crown_places(plate, spec, total, rng)
    roles = assign(places, spec["others"], inserted)
    duration = 6 if inserted == 2 else 7
    step = (duration - START_HOLD_S - END_HOLD_S) / inserted
    sprites = load_sprites()
    apples = []
    for (colour, grown, rank), place in zip(roles, places):
        radius = spec["radius"] + float(rng.uniform(-1.2, 1.2))
        start = START_HOLD_S + LEAD_S + rank * step if grown else 0.0
        apples.append(Apple(place, radius, colour, grown, start, sprites, spec, rng))
    base = restage.to_linear(plate[..., ::-1]).astype(np.float32)
    for apple in apples:
        if not apple.grown:
            apple.put(base)
    frames = []
    done: set[int] = set()
    for k in range(duration * restage.FPS):
        t = k / restage.FPS
        for index, apple in enumerate(apples):  # a finished growth stays on the tree
            if apple.grown and index not in done and t >= apple.end:
                apple.put(base)
                done.add(index)
        canvas = base.copy()
        for index, apple in enumerate(apples):
            if apple.grown and index not in done and t > apple.start:
                u = (t - apple.start) / GROW_S
                size = 0.12 + 0.88 * float(np.clip(u, 0.0, 1.0))
                ripeness = float(restage.ease((u - 0.2) / 0.75))
                apple.put(canvas, size, ripeness, float(np.clip(u / 0.12, 0, 1)))
        frames.append(restage.to_srgb(canvas)[..., ::-1].copy())
    spec_out = {"prompt": PROMPT + restage.LOCK, "references": ["first.png"],
                "duration_s": duration}  # fmt: skip
    restage.write_design(item, frames, spec_out)
    report = {
        "item": item, "count": target, "grown": inserted, "start_total": spec["others"] + 1,
        "duration_s": duration, "fps": restage.FPS,
        "apples": [{"x": round(a.centre[0], 1), "y": round(a.centre[1], 1),
                    "radius": round(a.radius, 1), "colour": a.colour, "grown": a.grown,
                    "grow_start_s": round(a.start, 3) if a.grown else None,
                    "grow_end_s": round(a.end, 3) if a.grown else None} for a in apples],
    }  # fmt: skip
    (folder / "composite.json").write_text(json.dumps(report, indent=1))
    return report


def main() -> None:
    """Build every sample named on the command line (default: all five)."""
    for sample in sys.argv[1:] or sorted(SAMPLES):
        r = build(sample)
        spots = [(a["x"], a["y"]) for a in r["apples"]]
        gaps = [np.hypot(a[0] - b[0], a[1] - b[1]) for i, a in enumerate(spots)
                for b in spots[i + 1 :]]  # fmt: skip
        grown = sorted(a["grow_start_s"] for a in r["apples"] if a["grown"])
        print(r["item"], "N", r["count"], "K", r["grown"], "apples", len(spots),
              "closest pair %.0f px" % min(gaps), "growths start at", grown,
              "duration", r["duration_s"])  # fmt: skip


if __name__ == "__main__":
    main()
