"""O-2 re-staged: two coloured spotlights on a white stage backdrop slide together and merge.

The owner replaced the paint-mixing table with stage lighting (2026-10-10). Light adds, so the
merged pool is the SUM of the two lights in linear light, not the abstract clip's subtractive
answer: the two pools carry the abstract sample's two colours, and every frame is relit from one
work-lit photograph of the stage (``design/plate.png``) as

    frame = plate * (ambient + gain * (colour_1 * pool_1 + colour_2 * pool_2))        (linear)

so the overlap and the final pool show the additive mix by construction. ``gain`` is lowered when
the sum would clip, which keeps the mix's hue (all three colours dim together).

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o2_spotlights.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

REPO = Path(__file__).resolve().parents[3]
BENCH = (
    REPO
    / "outputs/bench500/vbvr-bench/Out-of-Domain_50"
    / "O-2_pigment_color_mixing_subtractive_data-generator"
)
SAMPLES = ("00000", "00001", "00002", "00003", "00004")
DURATION_S = 5
HOLD_S, SLIDE_S = 0.5, 2.6
AMBIENT_BACKDROP, AMBIENT_ROOM = 0.05, 0.20  # house lights down: share of the work light left
POOL_RADIUS = 0.30  # of the backdrop's height
POOL_EDGE = 0.07  # soft edge, in radii
HOT_SPOT = 0.08  # how much dimmer a pool is at its rim than in its middle
# Beams in the air are not drawn: at 0.04 of the pools Omni turned them into grey wedges, and
# the reviewer read their appearing as a fade-in (5 of 5 videos).
BEAM = 0.0
PROMPT = (
    "Make Video1 look like real camera footage of a small theatre stage with the house lights "
    "down: the two spotlights on the lighting bar each throw one round pool of coloured light "
    "on the white backdrop, the two pools slide together and merge into a single pool in the "
    "middle. Keep each pool's exact position, size and colour in every frame the same as in "
    "Video1, and where the two pools overlap keep exactly the colour Video1 shows there. There "
    "are never more than two pools of light, and at the end there is exactly one. Each "
    "spotlight swivels a little on its bracket so that it keeps pointing at its own pool. "
    "Image1 is the "
    "first frame: keep its exposure for the whole shot. The house lights stay down, the backdrop "
    "outside the pools stays as dark as in Video1, and the colours stay as saturated as in "
    "Video1; do not brighten, relight or wash out the stage." + restage.LOCK
)  # draw 1 (no Image1, no exposure sentences) lit the whole backdrop and paled the pools


def sample_colours(sample: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Left colour, right colour and the abstract clip's own (subtractive) answer, as RGB."""
    first = cv2.imread(str(BENCH / sample / "first_frame.png"))
    final = cv2.imread(str(BENCH / sample / "final_frame.png"))
    flat = first.reshape(-1, 3)
    values, counts = np.unique(flat, axis=0, return_counts=True)
    coloured = [(int(n), v) for n, v in zip(counts, values) if int(v.max()) - int(v.min()) > 25]
    top = [v for _, v in sorted(coloured, key=lambda pair: -pair[0])[:2]]
    xs = [np.nonzero((first == v).all(axis=2))[1].mean() for v in top]
    left, right = (top[0], top[1]) if xs[0] < xs[1] else (top[1], top[0])
    values, counts = np.unique(final.reshape(-1, 3), axis=0, return_counts=True)
    known = {tuple(left), tuple(right)}
    far = lambda v: min(np.abs(v.astype(int) - np.array(k)).max() for k in known) > 30  # noqa: E731
    new = [(int(n), v) for n, v in zip(counts, values)
           if far(v) and int(v.max()) < 245 and (first == v).all(axis=2).sum() < 50]  # fmt: skip
    answer = max(new, key=lambda pair: pair[0])[1]
    return left[::-1].astype(float), right[::-1].astype(float), answer[::-1].astype(float)


def backdrop(plate: np.ndarray) -> tuple[np.ndarray, tuple[int, int, int, int]]:
    """Soft mask of the white backdrop and its box (x, y, w, h)."""
    bright = (plate.min(axis=2) > 140).astype(np.uint8)
    bright = cv2.morphologyEx(bright, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(bright, 8)
    biggest = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    filled = cv2.morphologyEx((labels == biggest).astype(np.uint8), cv2.MORPH_CLOSE,
                              np.ones((61, 61), np.uint8))  # fmt: skip
    # a pale stage floor joins the backdrop from below: stop where the bright rows grow wider
    widths = filled.sum(axis=1)
    rows = np.flatnonzero(widths > 0)
    usual = np.median(widths[rows[: len(rows) // 2]])
    wider = [r for r in rows[len(rows) // 3 :] if widths[r] > usual * 1.06]
    if wider:
        filled[wider[0] - 6 :] = 0
    x, y, w, h = cv2.boundingRect(filled)
    return cv2.GaussianBlur(filled.astype(np.float32), (0, 0), 6), (x, y, w, h)


def fixtures(plate: np.ndarray, box: tuple[int, int, int, int]) -> list[tuple[float, float]]:
    """Lens positions of the two spotlight fixtures: dark shapes standing before the backdrop."""
    x, y, w, h = box
    inside = np.zeros(plate.shape[:2], np.uint8)
    inside[y + 4 : y + int(h * 0.45), x + int(w * 0.08) : x + int(w * 0.92)] = 1
    dark = ((plate.max(axis=2) < 80) & (inside > 0)).astype(np.uint8)
    dark = cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((11, 11), np.uint8))  # drops the bar
    count, _, stats, centres = cv2.connectedComponentsWithStats(dark, 8)
    blobs = sorted(((stats[k, cv2.CC_STAT_AREA], k) for k in range(1, count)), reverse=True)[:2]
    found = [(float(centres[k][0]), float(stats[k, cv2.CC_STAT_TOP] + stats[k, cv2.CC_STAT_HEIGHT]))
             for _, k in blobs]  # fmt: skip
    return sorted(found)


def disc(shape: tuple[int, int], centre: tuple[float, float], radius: float) -> np.ndarray:
    """A pool of light: 1 inside, a soft edge, 0 outside."""
    yy, xx = np.mgrid[0 : shape[0], 0 : shape[1]].astype(np.float32)
    distance = np.hypot(xx - centre[0], yy - centre[1]) / radius
    edge = np.clip((1 + POOL_EDGE - distance) / (2 * POOL_EDGE), 0.0, 1.0)
    return edge * (1.0 - HOT_SPOT * np.clip(distance, 0, 1) ** 2)  # a little brighter in the middle


def beam(shape: tuple[int, int], lens: tuple[float, float], centre: tuple[float, float],
         radius: float) -> np.ndarray:  # fmt: skip
    """The beam in the air between a fixture and its pool (a soft cone, fading from the lens)."""
    canvas = np.zeros(shape, np.float32)
    axis = np.array(centre) - np.array(lens)
    side = np.array([-axis[1], axis[0]]) / (np.linalg.norm(axis) + 1e-6)
    cone = np.array([lens + side * 4, centre + side * radius, centre - side * radius,
                     lens - side * 4]).astype(np.int32)  # fmt: skip
    cv2.fillConvexPoly(canvas, cone, 1.0, cv2.LINE_AA)
    return cv2.GaussianBlur(canvas, (0, 0), 5)


def build(sample: str) -> dict:
    """Composite, end frames, report and polish request of one sample."""
    item = f"O-2/{sample}"
    folder = restage.item_dir(item) / "design"
    plate = cv2.imread(str(folder / "plate.png"))
    linear = restage.to_linear(plate[..., ::-1])  # RGB, linear
    mask, (x, y, w, h) = backdrop(plate)
    lenses = fixtures(plate, (x, y, w, h))
    left, right, subtractive = sample_colours(sample)
    lights = [restage.to_linear(left), restage.to_linear(right)]
    total = lights[0] + lights[1]
    dim = min(1.0, 0.97 / float(total.max()))
    # the backdrop's own brightness under the work light, smoothed: dividing by it makes a pool
    # show its light's colour wherever it stands (the photograph is brighter in the middle)
    grey = cv2.GaussianBlur(linear.mean(axis=2), (0, 0), 25)
    gain = (dim / np.maximum(grey, 0.2))[..., None]
    radius = POOL_RADIUS * h
    row = y + 0.52 * h
    starts = [(x + 0.26 * w, row), (x + 0.74 * w, row)]
    middle = (x + 0.5 * w, row)
    ambient = (AMBIENT_ROOM + (AMBIENT_BACKDROP - AMBIENT_ROOM) * mask)[..., None]
    count = DURATION_S * restage.FPS
    frames, centres = [], []
    for k in range(count):
        u = float(restage.ease((k / restage.FPS - HOLD_S) / SLIDE_S))
        light = np.zeros_like(linear)
        now = []
        for start, colour, lens in zip(starts, lights, lenses):
            centre = (start[0] + (middle[0] - start[0]) * u, start[1])
            pool = disc(plate.shape[:2], centre, radius) * mask
            air = beam(plate.shape[:2], lens, centre, radius) * BEAM
            light += colour * (pool + air * (1 - pool))[..., None]
            now.append([round(centre[0], 1), round(centre[1], 1)])
        frames.append(restage.to_srgb(linear * (ambient + gain * light))[..., ::-1].copy())
        centres.append(now)
    spec = {"prompt": PROMPT, "references": ["first.png"], "duration_s": DURATION_S}
    restage.write_design(item, frames, spec)
    core = disc(plate.shape[:2], middle, radius * 0.6) > 0.5
    cores = [disc(plate.shape[:2], start, radius * 0.6) > 0.5 for start in starts]
    seen = lambda frame, where: frame[where][:, ::-1].mean(axis=0).round(0).astype(int).tolist()  # noqa: E731
    report = {
        "item": item,
        "left_rgb": left.astype(int).tolist(),
        "right_rgb": right.astype(int).tolist(),
        "additive_rgb": restage.to_srgb(total * dim).tolist(),
        "additive_rgb_unscaled": restage.to_srgb(total).tolist(),
        "abstract_subtractive_rgb": subtractive.astype(int).tolist(),
        "dim": round(dim, 3),
        "shown_left_rgb": seen(frames[0], cores[0]),
        "shown_right_rgb": seen(frames[0], cores[1]),
        "shown_merged_rgb": seen(frames[-1], core),
        "radius": round(radius, 1),
        "starts": [[round(float(v), 1) for v in start] for start in starts],
        "middle": [round(float(v), 1) for v in middle],
        "lenses": [[round(float(v), 1) for v in lens] for lens in lenses],
        "centres": centres,
    }
    (folder / "composite.json").write_text(json.dumps(report, indent=1))
    return report


def main() -> None:
    """Build every sample named on the command line (default: all five)."""
    for sample in sys.argv[1:] or SAMPLES:
        r = build(sample)
        print(r["item"], "left", r["left_rgb"], "right", r["right_rgb"], "-> light adds to",
              r["additive_rgb"], "(abstract pigment answer", r["abstract_subtractive_rgb"], ")",
              "shown", r["shown_left_rgb"], r["shown_right_rgb"], r["shown_merged_rgb"],
              "lenses", [[int(v) for v in lens] for lens in r["lenses"]])  # fmt: skip


if __name__ == "__main__":
    main()
