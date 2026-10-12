"""O-15 re-staged: a plain black ball on the table, no arrow; only the motion has to be right.

The owner dropped the pool ball and the paper arrow (2026-10-12). The route is the one
``rollpath.py`` solved for each sample (the guide's cushions in order, solved exactly between the
photographed start and end, slowing to rest), read from the old run's
``design/physics_composite.json``. Here the photograph loses its arrow (the cloth is filled in
where it lay), and a drawn ball goes along the route: plain black, one soft highlight where the
photographed ball had its own, the same from every side, so rolling shows nothing that could
turn into a pool-ball marking.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o15_ball.py
"""

from __future__ import annotations

import json
import sys

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

OLD = restage.RUN.parent / "eval500-r12" / "O-15"
SAMPLES = ("00000", "00001", "00002", "00003", "00004")
SHADOW = {"offset": (-0.05, 0.95), "axes": (1.08, 0.38), "strength": 0.5}  # ball radii (rollpath)
BODY = np.array([24.0, 22.0, 22.0])  # the ball's black (BGR)
# With the photographed ball's own bright highlight, 8 of 10 draws came back with white patches
# turning on the ball (pool-ball markings again); the two clean ones had rendered it matte. These
# samples' balls are therefore drawn dull, with a faint highlight, and described as matte.
MATTE = ("00000", "00001", "00002")
MATTE_NOTE = (
    " The ball is dull matte rubber: it does not shine, and it shows no highlight, reflection or "
    "bright spot at any time."
)
PROMPT = (
    "Make Video1 look like real camera footage of the scene in Image1, with the one black ball "
    "of Video1 rolling on the green cloth: a real solid rubber ball, the same plain black from "
    "every side, with no white spot, patch, number, stripe or marking on it at any time, and a "
    "soft contact shadow. It rebounds off the cushions and comes to rest. Keep the ball's exact "
    "path, speed and size the same as in Video1. There is exactly one ball on the table in "
    "every frame and nothing else lies on the cloth." + restage.LOCK
)


def arrow_mask(plate: np.ndarray, quad: np.ndarray) -> np.ndarray:
    """The paper arrow on the cloth: the largest pale, unsaturated thing on the playing surface.

    Pale and unsaturated are measured against the cloth's own median, since the five cloths
    differ (bright green, dark green, grey-green under warm light).
    """
    inside = np.zeros(plate.shape[:2], np.uint8)
    cv2.fillConvexPoly(inside, quad.astype(np.int32), 1)
    inside = cv2.erode(inside, np.ones((31, 31), np.uint8)) > 0
    hsv = cv2.cvtColor(plate, cv2.COLOR_BGR2HSV).astype(np.float32)
    hue, saturation, value = (np.median(hsv[..., k][inside]) for k in range(3))
    washed = (hsv[..., 1] < saturation * 0.6) & (hsv[..., 2] > value + 25)  # near-white paper
    other = (np.abs(hsv[..., 0] - hue) > 20) & (hsv[..., 2] > value + 10)  # peach or cream paper
    pale = (inside & (washed | other)).astype(np.uint8)
    pale = cv2.morphologyEx(pale, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(pale, 8)
    if count < 2:
        return np.zeros(plate.shape[:2], np.uint8)
    biggest = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    arrow = (labels == biggest).astype(np.uint8)
    # a faint arrow (pale paper on pale cloth) is caught only in part: add whatever else stands
    # out from the cloth around it within reach of that part (its shaft, its soft shadow)
    cloth = cv2.medianBlur(plate, 61).astype(np.int16)
    apart = (np.abs(plate.astype(np.int16) - cloth).max(axis=2) > 9) & inside
    reach = cv2.dilate(arrow, np.ones((121, 121), np.uint8)) > 0
    arrow |= cv2.morphologyEx(
        (apart & reach).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)
    )
    return cv2.dilate(arrow, np.ones((15, 15), np.uint8))


def without_arrow(plate: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """The photograph with the cloth continued where the arrow lay, grain included."""
    filled = cv2.inpaint(plate, mask * 255, 7, cv2.INPAINT_TELEA)
    ring = cv2.dilate(mask, np.ones((41, 41), np.uint8)) - mask
    grain = plate.astype(np.float32) - cv2.GaussianBlur(plate, (0, 0), 3).astype(np.float32)
    # the cloth's fine grain only (a robust spread: specks and wear marks would overstate it)
    spread = float(np.median(np.abs(grain[ring > 0])) * 1.48) * 0.7
    rng = np.random.default_rng(15)
    noise = cv2.GaussianBlur(rng.normal(0, 1, plate.shape[:2]).astype(np.float32), (0, 0), 0.8)
    noise = noise / noise.std() * spread
    soft = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 2)[..., None]
    return np.clip(filled.astype(np.float32) + noise[..., None] * soft, 0, 255).astype(np.uint8)


def highlight(photo: np.ndarray, ball: dict) -> tuple[np.ndarray, float]:
    """Where the photographed ball shines (offset in radii) and how brightly (grey levels)."""
    cx, cy = ball["centre"]
    r = ball["radius"]
    yy, xx = np.mgrid[0 : photo.shape[0], 0 : photo.shape[1]]
    disc = np.hypot(xx - cx, yy - cy) < r * 0.8
    grey = cv2.GaussianBlur(cv2.cvtColor(photo, cv2.COLOR_BGR2GRAY), (0, 0), 1.5).astype(np.float32)
    grey[~disc] = 0
    y, x = np.unravel_index(int(np.argmax(grey)), grey.shape)
    offset = np.array([(x - cx) / r, (y - cy) / r])
    return np.clip(offset, -0.5, 0.5), float(np.clip(grey[y, x] - 30, 40, 110))


def draw_ball(canvas: np.ndarray, centre: np.ndarray, radius: float, shine: tuple) -> np.ndarray:
    """``canvas`` (float BGR) with the shadowed black ball at ``centre``."""
    x0, y0 = int(centre[0] - radius * 3), int(centre[1] - radius * 3)
    x1, y1 = int(centre[0] + radius * 3) + 1, int(centre[1] + radius * 3) + 1
    x0, y0 = max(x0, 0), max(y0, 0)
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    patch = canvas[y0:y1, x0:x1]
    sx, sy = centre + np.array(SHADOW["offset"]) * radius
    ax, ay = np.maximum(np.array(SHADOW["axes"]) * radius, 1.0)
    shade = np.exp(-(((xx - sx) / ax) ** 2 + ((yy - sy) / ay) ** 2) * 1.2) * SHADOW["strength"]
    patch = patch * (1 - shade[..., None])
    distance = np.hypot(xx - centre[0], yy - centre[1])
    alpha = np.clip(radius - distance + 0.5, 0.0, 1.0)[..., None]
    offset, strength = shine
    hx, hy = centre + offset * radius
    glow = strength * np.exp(-(((xx - hx) ** 2 + (yy - hy) ** 2) / (0.22 * radius) ** 2))
    rim = 10.0 * np.clip(distance / radius, 0, 1) ** 4  # a little light off the cloth at the edge
    body = BODY[None, None] + (glow + rim)[..., None]
    out = canvas.copy()
    out[y0:y1, x0:x1] = patch * (1 - alpha) + body * alpha
    return out


def build(sample: str) -> dict:
    """Composite, end frames, report and polish request of one sample."""
    item = f"O-15/{sample}"
    old = OLD / sample / "design"
    route = json.loads((old / "physics_composite.json").read_text())
    plate = cv2.imread(str(old / "plate_ball.png"))
    mask = arrow_mask(plate, np.array(route["table_quad"]))
    if not 800 < mask.sum() < 30000:
        raise RuntimeError(f"{item}: the arrow was not found ({int(mask.sum())} px)")
    clean = without_arrow(plate, mask)
    folder = restage.item_dir(item) / "design"
    folder.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(folder / "plate.png"), clean)
    shine = highlight(cv2.imread(str(old / "composite_source.png")), route["ball"])
    prompt = PROMPT
    if sample in MATTE:
        shine = (shine[0], 22.0)
        prompt = PROMPT.replace(restage.LOCK, MATTE_NOTE + restage.LOCK)
    centres, radii = np.array(route["centres"]), np.array(route["radii"])
    base = clean.astype(np.float32)
    frames = [
        np.clip(draw_ball(base, c, r, shine), 0, 255).astype(np.uint8)
        for c, r in zip(centres, radii)
    ]
    seconds = len(frames) / restage.FPS
    restage.write_design(
        item, frames, {"prompt": prompt, "references": ["plate.png"], "duration_s": seconds}
    )
    report = {
        "item": item,
        "arrow_px_filled": int(mask.sum()),
        "highlight_offset": [round(float(v), 2) for v in shine[0]],
        "highlight_strength": round(shine[1], 1),
        "rails": route["rails"],
        "ends_on": route["ends_on"],
        "moves_until_s": route["moves_until_s"],
        "vertices": route["vertices"],
        "table_quad": route["table_quad"],
        "centres": route["centres"],
        "radii": route["radii"],
    }
    (folder / "composite.json").write_text(json.dumps(report, indent=1))
    return report


def main() -> None:
    """Build every sample named on the command line (default: all five)."""
    for sample in sys.argv[1:] or SAMPLES:
        r = build(sample)
        print(
            r["item"],
            "arrow filled",
            r["arrow_px_filled"],
            "px",
            "cushions",
            r["rails"],
            "then rests on",
            r["ends_on"],
            "highlight",
            r["highlight_offset"],
            r["highlight_strength"],
        )


if __name__ == "__main__":
    main()
