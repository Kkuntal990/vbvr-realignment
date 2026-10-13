"""O-65 re-staged: real animals walk across a natural landscape into their size order.

The abstract task scatters three to five cartoon animal faces of different sizes and has them
slide to one line at the bottom, sorted by size (smallest first from the left in samples 00000 and
00002, largest first in the others). The owner asked for actual animals in a jungle or a landscape
that walk to their places (2026-10-12). Here every face becomes a species of the same rank in
real size (rabbit < fox < deer < zebra < elephant or giraffe), photographed side-on on a blue
ground and cut out. They stand on the short-grass band of a wide landscape photograph
(``design/plate.png``, empty of animals), scattered in the order of the faces' start x, and in the
last frame in one evenly spaced row on the ground line in the order the sample asks.

One animal at a time walks to its place (those that stand in the right place stay), turning to
face the way it walks and, on arrival, to face right again. A walker is drawn in front of the
animals it passes (a lane in front, tried first, made Omni enlarge the walker by 13 to 36 per
cent; their ground lines differ by at most 24 px). Nothing moves for 12 frames
between two walks and the clip is cut in the middle of that still moment, so that Omni polishes
one walk per request (one move per part; see ``o30_gripper.py``). The composite's animals slide
rigidly with a small bob; Omni's job is to make the walking one step.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o65_animals.py
"""

from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

ease = restage.ease

REPO = Path(__file__).resolve().parents[3]
BENCH = Path(glob.glob(str(REPO / "outputs/bench500/vbvr-bench/*/O-65_*"))[0])
W, H = restage.SIZE
FPS = restage.FPS

# Drawn height (px, nose or ears to hooves) of each species in a clip of five; sets of fewer
# animals use the same heights. The order of the real sizes is the order of these numbers.
HEIGHT = {"rabbit": 64, "fox": 86, "deer": 146, "zebra": 188, "elephant": 245, "giraffe": 300}
# Species by sample, smallest to largest. The sets differ from sample to sample.
SPECIES = {
    "00000": ["rabbit", "fox", "deer", "zebra", "elephant"],
    "00001": ["fox", "deer", "elephant"],
    "00002": ["rabbit", "fox", "deer", "zebra", "giraffe"],
    "00003": ["rabbit", "zebra", "giraffe"],
    "00004": ["rabbit", "deer", "zebra", "elephant"],
}
# The ground line (y of the feet in the last frame) in each photograph and a colour grade
# (BGR gains) that puts the studio-lit cut-outs into that photograph's light.
GROUND = {"00000": 590, "00001": 618, "00002": 590, "00003": 585, "00004": 650}
GRADE = {
    "00000": (0.84, 0.95, 1.08),
    "00001": (0.97, 1.0, 0.93),
    "00002": (1.0, 1.0, 0.98),
    "00003": (0.98, 0.98, 0.93),
    "00004": (0.96, 0.98, 0.95),
}
MARGIN, GAP_MIN, GAP_MAX = 16, 18, 56  # frame margin, least and largest gap between two animals
STAGGER = 18  # an animal's ground line at the start lies within this many px of the last one's
START_HOLD, END_HOLD, STILL, TURN = 10, 19, 12, 5  # frames
# A walk lasts 1.8 s or as long as the distance takes at the animal's pace, at most 6 s. Omni
# walks an animal at a natural pace and lags behind a plan that is faster: at 210 to 400 px/s
# the elephants (186 to 245 px tall) came 100 to 210 px late in 14 of 15 draws, a 188 px zebra
# 150 px late; an animal of 150 px or less kept up at 250 px/s. So PACE (px/s) holds up to
# TALL px of height and falls as (TALL / height) ** 0.8 above it (an elephant of 245 px: 141).
WALK_MIN_S, WALK_MAX_S, PACE, TALL = 1.8, 6.0, 210.0, 150.0
RAMP = 4  # frames of speeding up and slowing down
STEP_S = 0.42  # one bob per step
# Samples whose tall animals walk at the full PACE. In 00002 the giraffe planned at 150 px/s was
# stopped 100 px short and the standing deer was walked along by Omni in 6 of 6 draws; planned
# at 210 px/s (a walk of 2.2 s) it was kept up with in all of 3.
FLAT_PACE = ("00002",)
MOVE_MIN = 70  # an animal that starts closer than this to its place stays where it is
PROMPT = (
    "Make Video1 look like real camera footage of the landscape in Image1 with real animals "
    "standing on the grass: one animal walks across the clearing, its legs stepping naturally, "
    "to where Video1 takes it, and stands still there. Image1 is the first frame. Keep every "
    "animal exactly where Video1 has it in every frame, at exactly the size it has in Image1: "
    "the walking animal keeps its pace and its size and never comes closer to the camera, and "
    "the animals that Video1 leaves standing stay perfectly still. There are exactly the animals "
    "of Image1 in every frame: none appears, vanishes, changes into another animal, grows or "
    "shrinks." + restage.LOCK
)


def read(sample: str) -> dict:
    """The abstract sample: its direction and each face's start and end x (1024-px frame).

    Faces are found as the non-white blobs of the first and last frame and matched by their
    median colour (the faces of one sample are all different). They come back in the order of
    the last frame, left to right, with the size (box area) of each.
    """

    def blobs(frame: np.ndarray) -> list[dict]:
        ink = np.abs(frame.astype(int) - 250).sum(axis=2) > 40
        ink[ink.sum(axis=1) > 700] = False  # the baseline
        near = cv2.dilate(ink.astype(np.uint8), np.ones((9, 9), np.uint8))
        count, labels, stats, _ = cv2.connectedComponentsWithStats(near, 8)
        out = []
        for k in range(1, count):
            x, y, w, h, area = stats[k]
            if area >= 150:
                colour = np.median(frame[(labels == k) & ink], axis=0)
                out.append({"x": float(x + w / 2), "size": int(w * h), "colour": colour})
        return out

    folder = BENCH / sample
    first = blobs(cv2.imread(str(folder / "first_frame.png")))
    last = blobs(cv2.imread(str(folder / "final_frame.png")))
    faces = []
    for face in last:
        start = min(first, key=lambda b: float(np.linalg.norm(b["colour"] - face["colour"])))
        faces.append({"start_x": start["x"], "end_x": face["x"], "size": face["size"]})
    faces.sort(key=lambda f: f["end_x"])
    ascending = "smallest to largest" in (folder / "prompt.txt").read_text()
    sizes = [f["size"] for f in faces]
    assert sizes == sorted(sizes, reverse=not ascending), (sample, sizes)
    return {"ascending": ascending, "faces": faces}


def sprite_of(species: str) -> dict:
    """A species' cut-out (all its pieces joined) from the photograph on a blue ground."""
    sheet = cv2.imread(str(restage.RUN / f"assets/o65_{species}.png"))
    alpha = np.zeros(sheet.shape[:2], np.float32)
    bgr = np.zeros_like(sheet)
    for piece in restage.cutouts(sheet, 3000, "blue"):
        x, y, w, h = piece["box"]
        keep = piece["alpha"] > 0
        alpha[y : y + h, x : x + w] = np.maximum(alpha[y : y + h, x : x + w], piece["alpha"])
        bgr[y : y + h, x : x + w][keep] = piece["bgr"][keep]
    ys, xs = np.where(alpha > 0.05)
    box = (slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1))
    return {"bgr": bgr[box], "alpha": alpha[box]}


def sized(sprite: dict, height: float, grade: tuple[float, float, float]) -> dict:
    """The cut-out at a drawn ``height`` and graded, as it faces right and as it faces left."""
    h, w = sprite["alpha"].shape
    scale = height / h
    size = (max(int(round(w * scale)), 4), int(round(height)))
    bgr = cv2.resize(sprite["bgr"], size, interpolation=cv2.INTER_AREA).astype(np.float32)
    bgr = np.clip(bgr * np.float32(grade), 0, 255)
    alpha = cv2.resize(sprite["alpha"], size, interpolation=cv2.INTER_AREA)
    return {"right": (bgr, alpha), "left": (bgr[:, ::-1].copy(), alpha[:, ::-1].copy()),
            "w": size[0], "h": size[1]}  # fmt: skip


def fits(start: list[float], final: list[float], widths: list[float]) -> list[int] | None:
    """An order in which the animals can walk to their places, or None.

    A walker may pass anything, but its place must be clear when it gets there (the others at
    their start or their last place), and no two animals may overlap at any still moment.
    """
    n = len(start)
    movers = {i for i in range(n) if abs(start[i] - final[i]) >= MOVE_MIN}

    def apart(i: int, x: float, now: dict[int, float]) -> bool:
        return all(abs(x - now[j]) >= (widths[i] + widths[j]) / 2 + GAP_MIN
                   for j in now if j != i)  # fmt: skip

    def search(now: dict[int, float], left: set[int]) -> list[int] | None:
        if not left:
            return []
        for i in sorted(left, key=lambda k: abs(now[k] - final[k])):
            if apart(i, final[i], now):
                rest = search({**now, i: final[i]}, left - {i})
                if rest is not None:
                    return [i, *rest]
        return None

    held = {i: (final[i] if i not in movers else start[i]) for i in range(n)}
    if not all(apart(i, held[i], held) for i in range(n)):
        return None
    return search(held, movers)


def plan(sample: str, faces: list[dict], widths: list[float]) -> dict:
    """Where the animals stand at the start and at the end, and the order they walk in.

    The last row has even gaps (as wide as fit, centred). The start positions follow the faces'
    start x scaled to the frame. For a random order of walks the start positions are laid left
    to right in the faces' order, each at the allowed spot nearest to its face: clear of the
    animal before it and clear of the place of every animal that walks before it (the place of a
    walker must be free when it gets there). The layout nearest to the faces' own is kept.
    """
    n = len(widths)
    gap = float(np.clip((W - 2 * MARGIN - sum(widths)) / (n - 1), GAP_MIN, GAP_MAX))
    left = (W - sum(widths) - gap * (n - 1)) / 2
    final, edge = [], left
    for w in widths:
        final.append(edge + w / 2)
        edge += w + gap
    wanted = [f["start_x"] * W / 1024 for f in faces]
    by_x = sorted(range(n), key=lambda i: wanted[i])  # animals from left to right at the start
    rng = np.random.default_rng(int(sample) + 65)
    best: tuple[float, list[float], list[int]] | None = None
    for turn in range(15000):
        order = [int(v) for v in rng.permutation(n)]
        spread = 20 + 120 * rng.random()
        start, right = [0.0] * n, float(MARGIN) - GAP_MIN
        for rank, i in enumerate(by_x):
            later = sum(widths[j] + GAP_MIN for j in by_x[rank + 1 :])
            lo, hi = right + GAP_MIN + widths[i] / 2, W - MARGIN - widths[i] / 2 - later
            blocked = [
                (final[a] - (widths[a] + widths[i]) / 2 - GAP_MIN,
                 final[a] + (widths[a] + widths[i]) / 2 + GAP_MIN)
                for a in order[: order.index(i)]
            ]  # fmt: skip
            spots = [lo, hi, *[v for pair in blocked for v in pair]]
            aim = wanted[i] + rng.normal(0, spread)
            ok = [v for v in spots + [aim] if lo <= v <= hi
                  and not any(b0 + 1e-6 < v < b1 - 1e-6 for b0, b1 in blocked)]  # fmt: skip
            if not ok:
                break
            start[i] = min(ok, key=lambda v: abs(v - aim))
            right = start[i] + widths[i] / 2
        else:
            cost = sum(abs(start[i] - wanted[i]) for i in range(n))
            if (best is None or cost < best[0]) and fits(start, final, widths) is not None:
                best = (cost, start, order)
    if best is None:
        raise RuntimeError(f"{sample}: no layout lets the animals walk to their places")
    _, start, order = best
    order = fits(start, final, widths) or order
    for i in range(n):
        if abs(start[i] - final[i]) < MOVE_MIN:
            start[i] = final[i]
    return {"start": start, "final": final, "order": order, "gap": gap}


def paste(canvas: np.ndarray, art: dict, x: float, ground: float, face: int, across: float,
          lift: float) -> np.ndarray:  # fmt: skip
    """One animal on ``canvas`` with its feet at ``ground`` (raised by ``lift``) and a shadow.

    ``across`` (0-1) narrows it about its middle, which is how a turn looks from the side.
    """
    bgr, alpha = art["right" if face > 0 else "left"]
    w, h = art["w"], art["h"]
    half = w * across / 2
    sigma = 0.035 * h + 2.0
    x0, x1 = int(x - w / 2 - 3 * sigma - 4), int(x + w / 2 + 3 * sigma + 4)
    y0, y1 = int(ground - h - 6), int(ground + 3 * sigma + 8)
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
    # the contact shadow: a flat soft ellipse under the feet (it stays on the ground in a bob)
    ellipse = np.zeros((y1 - y0, x1 - x0), np.float32)
    radius = (max(int(0.42 * half * 2), 3), max(int(0.045 * h), 3))
    cv2.ellipse(ellipse, (int(x - x0), int(ground - y0 - 1)), radius, 0, 0, 360, 1.0, -1)
    soft = cv2.GaussianBlur(ellipse, (0, 0), sigma)[..., None] * 0.5
    canvas[y0:y1, x0:x1] *= 1 - soft
    # the animal itself, narrowed about its middle and placed at a subpixel position
    matrix = np.float32([[across, 0, x - half - x0], [0, 1, ground - lift - h - y0]])
    size = (x1 - x0, y1 - y0)
    layer = cv2.warpAffine(bgr, matrix, size, flags=cv2.INTER_LINEAR)
    cover = cv2.warpAffine(alpha, matrix, size, flags=cv2.INTER_LINEAR)[..., None]
    canvas[y0:y1, x0:x1] = canvas[y0:y1, x0:x1] * (1 - cover) + layer * cover
    return canvas


def place(s: dict, art: dict) -> dict:
    """Where an animal is in one frame: its middle, its ground line, its facing and its box."""
    half, ground = art["w"] * s["across"] / 2, s["y"] - s["lift"]
    return {"x": round(s["x"], 1), "ground": round(ground, 1), "face": s["face"],
            "box": [round(s["x"] - half), round(ground - art["h"]),
                    round(s["x"] + half), round(ground)]}  # fmt: skip


def trapezoid(count: int) -> np.ndarray:
    """Speed over ``count`` frames: ramp up, steady, ramp down (0-1)."""
    t = np.arange(count) + 0.5
    return np.clip(np.minimum(t / RAMP, (count - t) / RAMP), 0.0, 1.0)


def build(sample: str, sprites: dict[str, dict]) -> dict:
    """Composite, end frames, report and polish request of one sample."""
    item = f"O-65/{sample}"
    folder = restage.item_dir(item) / "design"
    plate = cv2.resize(cv2.imread(str(folder / "plate.png")), restage.SIZE).astype(np.float32)
    task = read(sample)
    names = SPECIES[sample] if task["ascending"] else SPECIES[sample][::-1]  # by place
    ground = float(GROUND[sample])
    n = len(names)
    scale = 1.0
    while True:  # shrink the set until the animals can walk to their places
        arts = [sized(sprites[s], HEIGHT[s] * scale, GRADE[sample]) for s in names]
        try:
            where = plan(sample, task["faces"], [a["w"] for a in arts])
            break
        except RuntimeError:
            scale -= 0.04
            if scale < 0.5:
                raise
    rng = np.random.default_rng(int(sample) + 650)
    lines = [ground + float(v) for v in rng.permutation(np.linspace(-STAGGER, 6, n))]
    for i in range(n):  # an animal that stays keeps the ground line of the last frame
        lines[i] = ground if where["start"][i] == where["final"][i] else lines[i]
    now = [{"x": where["start"][i], "y": lines[i], "face": 1, "across": 1.0, "lift": 0.0}
           for i in range(n)]  # fmt: skip
    states: list[list[dict]] = []
    walks: dict[int, dict] = {}
    cuts: list[int] = []

    def emit(count: int = 1) -> None:
        states.extend([[dict(s) for s in now] for _ in range(count)])

    def turn(i: int, face: int) -> None:
        for u in (np.arange(TURN) + 1.0) / TURN:
            now[i]["face"] = face if u > 0.5 else -face
            now[i]["across"] = max(abs(float(np.cos(np.pi * u))), 0.14)
            emit()
        now[i].update(face=face, across=1.0)

    emit(START_HOLD)
    for k, i in enumerate(where["order"]):
        if k:
            cuts.append(len(states) + STILL // 2)
            emit(STILL)
        first = len(states)
        reach = where["final"][i] - now[i]["x"]
        face = 1 if reach > 0 else -1
        if now[i]["face"] != face:
            turn(i, face)
        pace = PACE * (1.0 if sample in FLAT_PACE else min(1.0, (TALL / arts[i]["h"]) ** 0.8))
        count = int(round(FPS * float(np.clip(abs(reach) / pace, WALK_MIN_S, WALK_MAX_S))))
        speed = trapezoid(count)
        covered = np.cumsum(speed) / speed.sum()
        x0, y0, amp = now[i]["x"], now[i]["y"], 0.02 * arts[i]["h"]
        moving = len(states)
        for j in range(count):
            now[i]["x"] = x0 + reach * float(covered[j])
            now[i]["y"] = y0 + (ground - y0) * float(covered[j])
            beat = 0.5 - 0.5 * np.cos(2 * np.pi * j / (STEP_S * FPS))
            now[i]["lift"] = amp * float(beat) * float(speed[j])
            states.append([dict(s) for s in now])
            states[-1][i]["walking"] = True
        now[i].update(x=where["final"][i], y=ground, lift=0.0)
        if now[i]["face"] != 1:
            turn(i, 1)
        walks[i] = {"frames": [first, len(states)], "moving": [moving, moving + count]}
    emit(END_HOLD)

    frames, places = [], []
    for state in states:
        canvas = plate.copy()
        walking = [k for k, s in enumerate(state) if s.get("walking")]
        for k in sorted(range(n), key=lambda k: (k in walking, state[k]["y"])):
            s = state[k]
            canvas = paste(canvas, arts[k], s["x"], s["y"], s["face"], s["across"], s["lift"])
        frames.append(np.clip(canvas, 0, 255).astype(np.uint8))
        places.append([place(s, arts[k]) for k, s in enumerate(state)])
    seconds = len(frames) / FPS
    restage.write_design(item, frames, {"prompt": PROMPT, "references": ["first.png"],
                                        "duration_s": round(seconds, 3), "cuts": cuts})  # fmt: skip
    report = {
        "item": item,
        "ascending": task["ascending"],
        "scale": round(scale, 2),
        "ground": ground,
        "frames": len(frames),
        "cuts": cuts,
        "order": where["order"],
        "animals": [
            {
                "place": i,
                "species": names[i],
                "height": arts[i]["h"],
                "width": arts[i]["w"],
                "start_x": round(where["start"][i], 1),
                "end_x": round(where["final"][i], 1),
                "start_ground": round(lines[i], 1),
                "ground": ground,
                "walk": walks.get(i),
            }
            for i in range(n)
        ],  # fmt: skip
        "places": places,
    }
    (folder / "composite.json").write_text(json.dumps(report))
    return report


def main() -> None:
    """Build every sample named on the command line (default: all five)."""
    sprites = {s: sprite_of(s) for s in HEIGHT}
    for sample in sys.argv[1:] or sorted(SPECIES):
        r = build(sample, sprites)
        print(
            r["item"],
            "asc" if r["ascending"] else "desc",
            [a["species"] for a in r["animals"]],
            "scale",
            r["scale"],
            "frames",
            r["frames"],
            "(%.1f s)" % (r["frames"] / FPS),
            "cuts",
            r["cuts"],
            "order",
            r["order"],
        )


if __name__ == "__main__":
    main()
