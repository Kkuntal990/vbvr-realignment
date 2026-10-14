"""G-206/00003 re-staged as an exact composite: a red hoop falls over a birdhouse and its post.

Abstract G-206 ("ring the pentagon"): several polygons, a red circle is drawn round the pentagon.
The staging (owner-approved on four siblings) is a workshop wall seen straight on with five small
birdhouses on posts, each of a different outline; in the last photograph a red hoop lies round the
foot of the pentagon birdhouse's post (the right-hand green one). In the earlier Omni takes the
hoop dropped in from the top edge over that birdhouse and the rigid hoop shrank by about a
quarter on the way down (163 px wide at the roof, 118 px at rest). Here nothing is left to Omni:

* the hoop is the last photograph's own hoop. Its outer ellipse is fitted to the red pixels, its
  tube thickness and colour are read along the ring at every angle, and the stretches the post
  and a wood shaving hide in the photograph are filled in from their neighbours, so the sprite is a
  whole ring; it is used at exactly that size and shape in every frame (a pure vertical shift);
* it comes in level through the top edge above the post and falls straight down under gravity
  (it is already moving as it enters, a constant acceleration, about 0.6 s from the top edge to
  the roof), lands round the foot of the post, bounces up a few pixels once and settles;
* the far (upper) half of the ring is drawn first, then the birdhouse and its post (a mask cut
  from the first photograph by GrabCut) are put back on top of it, then the near (lower) half, so
  the far arc is hidden behind the house and post and the near arc is in front;
* a soft shadow of the ring falls on what is behind it;
* once it rests, the region round it is cross-faded into the last photograph's own pixels (its
  contact shadow, the shavings it lies among); the last frame is the last photograph.

Nothing else moves: every other frame pixel is the first photograph. The photographs of this
sample are in register (the stretched last photograph is not: it is 0.9 percent out).

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g206_hoop.py
"""

from __future__ import annotations

import json
from typing import Any

import cv2
import numpy as np
from scipy import ndimage as ndi
from scipy.optimize import least_squares

from think_gen.omni_photoreal import restage

ITEM = "G-206/00003"
EARLIER = restage.RUN.parent / "eval500-r12" / ITEM / "design"
FIRST, LAST = EARLIER / "natural_first.png", EARLIER / "natural_last.png"
WIDTH, HEIGHT = restage.SIZE
FPS = restage.FPS

START_HOLD = 12  # frames of nothing (0.5 s)
CLIP_FRAMES = 96  # 4.0 s in all; the end is still
ENTRY_SPEED = 450.0  # px/s when the near arc reaches the top edge
GRAVITY = 800.0  # px/s^2 (about 0.6 s from the top edge to the roof)
RESTITUTION = 0.12  # one small bounce
FADE = 6  # frames over which the region round the ring settles onto the last photograph
SHADOW = (8, 10, 6.0, 0.20)  # offset x, offset y, blur, strength of the ring's soft shadow
# the five birdhouses (x of the post); the fifth is the one the hoop lies round
HOUSE_X = [394, 510, 639, 767, 888]
PROMPT = (
    "Make Video1 look like real camera footage of the workshop wall in Image1: a rigid red "
    "plastic hoop drops in from above, falls over one birdhouse and its post and comes to rest "
    "round the foot of the post. Image1 is the first frame. Keep the hoop exactly where Video1 "
    "has it in every frame and exactly the size it has in Video1 the whole time: it is rigid and "
    "never shrinks, grows or bends. The birdhouses and everything else never move or change."
) + restage.LOCK


# ---- colour of the hoop
def red_mask(image: np.ndarray) -> np.ndarray:
    """Pixels coloured like the hoop's red plastic (not wood shavings, not the pencil)."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    hue, sat, val = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    return (((hue <= 7) | (hue >= 168)) & (sat > 110) & (val > 90)).astype(np.uint8)


# ---- the ring: ellipse, thickness and colour read along it
def fit_outer(last: np.ndarray) -> tuple[float, float, float, float]:
    """The ring's outer ellipse ``(cx, cy, a, b)`` fitted to its red pixels.

    A robust least-squares fit of an axis-aligned ellipse (the ring lies flat on the bench) to the
    red pixels in a band round a hand guess, so the shavings lying near the ring do not pull it.
    """
    guess = np.array([891.5, 545.0, 53.0, 16.5])
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
    red = red_mask(last)
    centre_line = guess
    for _ in range(3):
        r = np.sqrt(((xx - centre_line[0]) / centre_line[2]) ** 2
                    + ((yy - centre_line[1]) / centre_line[3]) ** 2)  # fmt: skip
        keep = (r > 0.78) & (r < 1.25) & (red > 0)
        ys, xs = np.nonzero(keep)

        def residual(p: np.ndarray, xs: np.ndarray = xs, ys: np.ndarray = ys) -> np.ndarray:
            rr = np.sqrt(((xs - p[0]) / p[2]) ** 2 + ((ys - p[1]) / p[3]) ** 2)
            return (rr - 1.0) * (p[2] + p[3]) / 2

        fit = least_squares(residual, centre_line, loss="soft_l1", f_scale=1.5)
        centre_line = fit.x
    cx, cy, a, b = centre_line
    return (
        float(cx),
        float(cy),
        float(a) + 5.0,
        float(b) + 3.0,
    )  # + half of the tube (wider at the ends)


def ring_tables(last: np.ndarray, ell: tuple, steps: int = 720, depth: int = 30) -> dict:
    """Per angle: the ring's tube thickness (px) and its colour at 0.5 px depths from the edge.

    Where the post or a shaving hides the ring in the photograph (no red run at that angle) the
    thickness and the colours come from the nearest angles on either side.
    """
    cx, cy, a, b = ell
    red = red_mask(last)
    theta = np.arange(steps) * 2 * np.pi / steps
    px, py = cx + a * np.cos(theta), cy + b * np.sin(theta)
    nx, ny = np.cos(theta) / a, np.sin(theta) / b  # outward normal (unnormalised)
    norm = np.hypot(nx, ny)
    nx, ny = nx / norm, ny / norm
    d = np.arange(depth) * 0.5
    sx = px[:, None] - nx[:, None] * d[None, :]  # going inward
    sy = py[:, None] - ny[:, None] * d[None, :]
    hit = cv2.remap(red.astype(np.float32), sx.astype(np.float32), sy.astype(np.float32),
                    cv2.INTER_LINEAR) > 0.5  # fmt: skip
    colour = cv2.remap(last.astype(np.float32), sx.astype(np.float32), sy.astype(np.float32),
                       cv2.INTER_LINEAR)  # fmt: skip
    # thickness: the length of the red run that starts within 3 px of the outer edge
    thick = np.zeros(steps)
    valid = np.zeros(steps, bool)
    for k in range(steps):
        run = hit[k]
        start = int(np.argmax(run[:7])) if run[:7].any() else -1
        if start < 0:
            continue
        end = start
        while end < depth and run[end]:
            end += 1
        if end - start >= 6:  # at least 3 px of tube
            thick[k], valid[k] = end * 0.5, True
    idx = np.arange(steps)
    for table in (thick,):
        table[~valid] = np.interp(idx[~valid], idx[valid], table[valid], period=steps)
    smooth = ndi.gaussian_filter1d(thick, 4, mode="wrap")
    for ch in range(3):
        for j in range(depth):
            col = colour[:, j, ch]
            ok = valid & hit[:, j]
            if ok.sum() > 10:
                colour[~ok, j, ch] = np.interp(idx[~ok], idx[ok], col[ok], period=steps)
    return {"thick": smooth, "colour": colour, "steps": steps, "depth": depth,
            "valid_share": float(valid.mean())}  # fmt: skip


def ring_sprite(ell: tuple, tables: dict, pad: int = 8) -> dict:
    """The whole ring as a premultiplied sprite with its alpha, and the box it sits in."""
    cx, cy, a, b = ell
    x0, y0 = int(cx - a) - pad, int(cy - b) - pad
    x1, y1 = int(cx + a) + pad + 1, int(cy + b) + pad + 1
    ys, xs = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    u, v = (xs - cx) / a, (ys - cy) / b
    r = np.sqrt(u * u + v * v)
    theta = np.arctan2(v, u) % (2 * np.pi)
    gradient = np.sqrt((np.cos(theta) / a) ** 2 + (np.sin(theta) / b) ** 2)
    depth = (1.0 - r) / gradient  # px inside the outer edge
    steps = tables["steps"]
    row = (theta / (2 * np.pi) * steps).astype(np.float32)
    thick_table = tables["thick"].reshape(-1, 1).astype(np.float32)
    thick = cv2.remap(
        thick_table, np.zeros_like(row), row, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP
    )
    alpha = np.clip(depth + 0.5, 0, 1) * np.clip(thick - depth + 0.5, 0, 1)
    column = np.clip(depth, 0, tables["depth"] / 2 - 0.5) * 2
    bgr = cv2.remap(tables["colour"], column.astype(np.float32), row, cv2.INTER_LINEAR,
                    borderMode=cv2.BORDER_WRAP)  # fmt: skip
    return {"bgr": bgr, "alpha": alpha.astype(np.float32), "box": (x0, y0, x1, y1),
            "centre": (cx, cy), "ys": ys}  # fmt: skip


def paste(sprite: dict, dy: float, scale: float = 1.0, dx: float = 0.0, part: str = "all") -> tuple:
    """The sprite on a full frame, moved by ``(dx, dy)``: colour and alpha.

    ``part`` is "far" (the sprite above the ring's centre line), "near" (below it) or "all".
    ``scale`` is only used by the calibration videos that deliberately get the size wrong.
    """
    x0, y0, x1, y1 = sprite["box"]
    cxs, cys = sprite["centre"]
    alpha = sprite["alpha"].copy()
    if part == "far":
        alpha = alpha * (sprite["ys"] < cys)
    elif part == "near":
        alpha = alpha * (sprite["ys"] >= cys)
    matrix = np.float32([[scale, 0, dx + cxs * (1 - scale)], [0, scale, dy + cys * (1 - scale)]])
    full = np.zeros((HEIGHT, WIDTH), np.float32)
    colour = np.zeros((HEIGHT, WIDTH, 3), np.float32)
    full[y0:y1, x0:x1] = alpha
    colour[y0:y1, x0:x1] = sprite["bgr"]
    size = (WIDTH, HEIGHT)
    return (cv2.warpAffine(colour, matrix, size, flags=cv2.INTER_LINEAR),
            cv2.warpAffine(full, matrix, size, flags=cv2.INTER_LINEAR))  # fmt: skip


# ---- the birdhouse
def house_mask(first: np.ndarray) -> np.ndarray:
    """The pentagon birdhouse and its post and base (1.0 inside, soft edge), cut by GrabCut.

    Seeded with a hand-drawn outline (roof, body, post, base) that is grown and shrunk to give the
    sure and the possible areas; checked by overlay on 2026-10-13.
    """

    def poly(points: list[tuple[int, int]]) -> np.ndarray:
        return np.array([[740 + x / 4, 360 + y / 4] for x, y in points], np.float32)

    shapes = [
        poly([(480, 285), (583, 196), (695, 252), (716, 322), (690, 316), (660, 292), (548, 378)]),
        poly([(527, 390), (548, 378), (690, 308), (692, 485), (640, 486), (600, 478), (560, 440)]),
        poly([(574, 470), (624, 470), (624, 738), (574, 738)]),
        poly([(520, 712), (660, 712), (675, 765), (540, 765)]),
    ]
    approx = np.zeros((HEIGHT, WIDTH), np.uint8)
    for shape in shapes:
        cv2.fillPoly(approx, [np.round(shape).astype(np.int32)], 1)
    labels = np.full((HEIGHT, WIDTH), cv2.GC_BGD, np.uint8)
    labels[cv2.dilate(approx, np.ones((11, 11), np.uint8)) > 0] = cv2.GC_PR_BGD
    labels[approx > 0] = cv2.GC_PR_FGD
    labels[cv2.erode(approx, np.ones((7, 7), np.uint8)) > 0] = cv2.GC_FGD
    x0, y0, x1, y1 = 830, 390, 960, 580
    window = labels[y0:y1, x0:x1].copy()
    cv2.grabCut(first[y0:y1, x0:x1].copy(), window, None, np.zeros((1, 65)), np.zeros((1, 65)),
                6, cv2.GC_INIT_WITH_MASK)  # fmt: skip
    mask = np.zeros((HEIGHT, WIDTH), np.uint8)
    mask[y0:y1, x0:x1] = ((window == cv2.GC_FGD) | (window == cv2.GC_PR_FGD)).astype(np.uint8)
    mask = cv2.dilate(mask, np.ones((3, 3), np.uint8))
    return cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 0.8)


# ---- the clip
def trajectory(rest_y: float, edge: float, count: int) -> tuple[list[float], dict]:
    """The ring centre's y in every frame, and the frames of its entry, impact and settling."""
    y_entry = -(edge + 3.0)
    ys: list[float] = []
    info: dict[str, Any] = {"entry_frame": START_HOLD}
    # time from entry to impact: y_entry + v t + g t^2 / 2 = rest_y
    t_hit = (-ENTRY_SPEED + np.sqrt(ENTRY_SPEED**2 + 2 * GRAVITY * (rest_y - y_entry))) / GRAVITY
    v_hit = ENTRY_SPEED + GRAVITY * t_hit
    v_up = RESTITUTION * v_hit
    t_bounce = 2 * v_up / GRAVITY
    for k in range(count):
        t = (k - START_HOLD) / FPS
        if t < 0:
            ys.append(y_entry - 400.0)  # not in the picture
        elif t < t_hit:
            ys.append(y_entry + ENTRY_SPEED * t + 0.5 * GRAVITY * t * t)
        elif t < t_hit + t_bounce:
            s = t - t_hit
            ys.append(rest_y - (v_up * s - 0.5 * GRAVITY * s * s))
        else:
            ys.append(rest_y)
    first_hit = next(
        k for k, y in enumerate(ys) if k >= START_HOLD and (k - START_HOLD) / FPS >= t_hit
    )
    settled = next(k for k in range(first_hit, count) if (k - START_HOLD) / FPS >= t_hit + t_bounce)
    info.update(
        impact_frame=first_hit,
        settled_frame=settled,
        impact_time_s=round(float(t_hit), 3),
        impact_speed_px_s=round(float(v_hit), 1),
        bounce_px=round(float(v_up**2 / (2 * GRAVITY)), 1),
    )
    return ys, info


def render(plan: dict | None = None) -> tuple[list[np.ndarray], dict]:
    """The composite's frames and its report. ``plan`` bends the build for calibration videos.

    ``plan`` keys: ``top_scale`` (ring this much larger at the top, easing back to 1 at rest),
    ``dx`` (a sideways shift of the whole fall and the rest place), ``second`` (a second ring a
    little to the left falls with the first), ``no_fade`` (do not settle onto the last photograph).
    """
    plan = plan or {}
    first = cv2.imread(str(FIRST))
    last = cv2.imread(str(LAST))
    ell = fit_outer(last)
    tables = ring_tables(last, ell)
    sprite = ring_sprite(ell, tables)
    cx, cy, a, b = ell
    house = house_mask(first)[..., None]
    edge = b + 2.0
    ys, info = trajectory(cy, edge, CLIP_FRAMES)
    dx_all = float(plan.get("dx", 0.0))
    fade_mask = None
    ring_alpha_rest = paste(sprite, 0.0)[1]
    grown = cv2.dilate((ring_alpha_rest > 0.05).astype(np.uint8), np.ones((49, 49), np.uint8))
    fade_mask = cv2.GaussianBlur(grown.astype(np.float32), (0, 0), 6)[..., None]
    first_f, last_f = first.astype(np.float32), last.astype(np.float32)
    frames: list[np.ndarray] = []
    centres, widths, visible = [], [], []
    settled = info["settled_frame"]
    for k in range(CLIP_FRAMES):
        dy = ys[k] - cy
        scale = 1.0
        if "top_scale" in plan:  # larger at the top, back to 1 at rest
            share = float(np.clip((ys[k] - 0.0) / max(cy, 1.0), 0, 1))
            scale = 1.0 + (plan["top_scale"] - 1.0) * (1.0 - share)
        canvas = first_f.copy()
        if k >= START_HOLD:
            layers = [(dx_all, 0.0)]
            if plan.get("second"):
                layers.append((dx_all - 123.0, 0.0))
            everything = np.zeros((HEIGHT, WIDTH), np.float32)
            drawn = []
            for ddx, _ in layers:
                full = paste(sprite, dy, scale, ddx, "all")
                everything = np.maximum(everything, full[1])
                drawn.append(ddx)
            ox, oy, blur, strength = SHADOW
            moved = cv2.warpAffine(
                everything, np.float32([[1, 0, ox], [0, 1, oy]]), (WIDTH, HEIGHT)
            )
            shade = cv2.GaussianBlur(moved, (0, 0), blur) * strength * (1.0 - house[..., 0])
            canvas = canvas * (1 - shade[..., None])
            for ddx in drawn:
                bgr, alpha = paste(sprite, dy, scale, ddx, "far")
                canvas = restage.over(canvas, bgr, alpha)
            canvas = canvas * (1 - house) + first_f * house  # house and post stand in front
            for ddx in drawn:
                bgr, alpha = paste(sprite, dy, scale, ddx, "near")
                canvas = restage.over(canvas, bgr, alpha)
            if k >= settled and not plan.get("no_fade"):
                u = float(restage.ease((k - settled + 1) / FADE))
                canvas = canvas * (1 - fade_mask * u) + last_f * (fade_mask * u)
        frames.append(np.clip(canvas + 0.5, 0, 255).astype(np.uint8))
        centres.append([round(cx + dx_all, 1), round(float(ys[k]), 1)])
        widths.append(round(2 * a * scale, 1))
        visible.append(bool(k >= START_HOLD and ys[k] + b + 3 > 0))
    frames[0] = first.copy()
    if not plan:
        frames[-1] = last.copy()
        blend = 8  # the picture settles onto the last photograph exactly
        for index in range(CLIP_FRAMES - blend, CLIP_FRAMES):
            m = float(restage.ease((index - (CLIP_FRAMES - blend) + 1) / blend))
            frames[index] = np.clip(frames[index] * (1 - m) + last_f * m + 0.5, 0, 255).astype(
                np.uint8
            )
    report = {
        "item": ITEM, "frames": CLIP_FRAMES, "fps": FPS, "seconds": CLIP_FRAMES / FPS,
        "hoop": {"outer_ellipse": [round(v, 2) for v in ell], "width_px": round(2 * a, 1),
                 "height_px": round(2 * b, 1), "rest_centre": [round(cx, 1), round(cy, 1)],
                 "rest_box": [round(cx - a), round(cy - b), round(2 * a), round(2 * b)],
                 "tube_px_median": round(float(np.median(tables["thick"])), 2),
                 "arc_read_share": round(tables["valid_share"], 3)},
        "motion": {"entry_speed_px_s": ENTRY_SPEED, "gravity_px_s2": GRAVITY,
                   "restitution": RESTITUTION, **info},
        "centres": centres, "widths": widths, "visible": visible,
        "houses": house_boxes(), "house_mask_px": int((house[..., 0] > 0.5).sum()),
        "post_x": [HOUSE_X[-1]],
    }  # fmt: skip
    return frames, report


def house_boxes() -> list[list[int]]:
    """Boxes ``[x0, y0, x1, y1]`` of the five birdhouses with their posts and bases."""
    return [[x - 50, 360, x + 50, 560] for x in HOUSE_X]


def build() -> dict:
    """Write the composite, its report and the polish request."""
    frames, report = render()
    restage.write_design(
        ITEM, frames,
        {"prompt": PROMPT, "references": ["first.png"], "duration_s": round(len(frames) / FPS, 3)},
    )  # fmt: skip
    folder = restage.item_dir(ITEM) / "design"
    (folder / "composite.json").write_text(json.dumps(report))
    return report


if __name__ == "__main__":
    r = build()
    print(r["item"], "frames", r["frames"], "(%.1f s)" % r["seconds"])
    print("hoop", r["hoop"])
    print("motion", r["motion"])
