"""O-45/00004 videos checked against their composite: the disc, the 1 and the other six pans.

The composite fixes where the stick and the disc are in every frame. In a sampled frame of the
polished (or settled) video this checks, with the composite's own frame measured the same way so
that a method's bias cancels:

* **the disc**: while the planned disc is in the picture and off the pan, a circle is fitted to
  it (a Hough search over the edge strength of the lightness, with the arc where the stick leaves
  the disc left out). Its place must be within ``PLACE_PX`` of the composite's and its area
  (radius squared times the planned scale, against the photographed disc's) within
  ``AREA_TOL`` (15%, plus ``EDGE_SLACK`` because a radius is only found to about a pixel);
* **only one disc**: no other circle of about the disc's size where the composite has none
  (before the take-off and after the disc has left, too);
* **the pan floor**: from the lift on (the floor free of the disc) it matches the composite's
  floor, which reads 1, better than it matches the question mark's floor; before the stick comes
  near it still reads the question mark;
* **the other six pans** match the composite's in every sampled frame (normalised correlation);
* **the last frame** is close to the last photograph, and nothing is left where the composite
  has nothing (stick, second disc) at the still moments before and after the action.

Run from the worktree root (``--still`` reads the settled ``draw<k>.still.mp4``; ``--own``
tests the method on the composite itself):

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o45_check.py 1 2 3 [--still]
"""

from __future__ import annotations

import json
import sys

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

ITEM = "O-45/00004"
EVERY = 2  # frames between samples
PLACE_PX = 12.0  # the disc's place may be this far from the composite's
AREA_TOL, EDGE_SLACK = 0.15, 0.10
CORR_PANS = 0.70  # normalised correlation of each of the six other pans with the composite
CORR_FLOOR = 0.45  # ... of the pan floor with the composite's, after the lift
CORR_GAP = 0.12  # the 1 must beat the question mark by this much
LAST_DIFF = 12.0  # mean grey-level difference (tone shift taken out) of the last frame
STRAY_PX = 2500  # pixels strongly different at a still moment (after opening)
SPAN = 14  # centre search (px) of the circle fit
R_LO, R_HI, R_STEP = 0.75, 1.9, 0.25  # radius search (in the planned radius) and its step (px)
R_COMPOSITE = (0.92, 1.08)  # the composite's own fit is believed within this of the planned radius
OFF_PAN = 55.0  # px of travel from which the disc is clear of the pan and the tray's edge
CAP = 6.0  # an edge counts for at most this much (one straight edge must not carry a circle)
CONTRAST = 1.5  # the fitted circle's edge strength against the search's median
ANGLES = np.deg2rad(np.arange(0, 360, 5.0))


def grey(frame: np.ndarray) -> np.ndarray:
    """Lightness of a BGR frame (float)."""
    return cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)[..., 0].astype(np.float32)


def fit_circle(light: np.ndarray, centre: tuple[float, float], leave_out: tuple[float, float],
               radii: np.ndarray) -> tuple[float, float, float, float]:  # fmt: skip
    """The circle (x, y, radius, contrast) near ``centre`` whose rim has the strongest edge.

    ``leave_out`` is the (low, high) range of directions in degrees (0 = right, 90 = down) not
    used on any rim (the stick leaves the disc there). The score of a circle is the mean absolute
    derivative of the lightness across its rim (each edge counted for at most ``CAP``);
    ``contrast`` is the best score over the search's median.
    """
    cx, cy = int(round(centre[0])), int(round(centre[1]))
    half = SPAN + int(radii.max()) + 3
    x0, y0 = max(cx - half, 0), max(cy - half, 0)
    x1, y1 = min(cx + half + 1, light.shape[1]), min(cy + half + 1, light.shape[0])
    window = cv2.GaussianBlur(light[y0:y1, x0:x1], (0, 0), 1.0)
    gx = cv2.Sobel(window, cv2.CV_32F, 1, 0, ksize=3) / 8
    gy = cv2.Sobel(window, cv2.CV_32F, 0, 1, ksize=3) / 8
    score = np.zeros((len(radii), 2 * SPAN + 1, 2 * SPAN + 1), np.float32)
    rows = slice(cy - y0 - SPAN, cy - y0 + SPAN + 1)
    columns = slice(cx - x0 - SPAN, cx - x0 + SPAN + 1)
    size = (window.shape[1], window.shape[0])
    used = 0
    for angle in ANGLES:
        degrees = np.rad2deg(angle)
        if leave_out[0] <= degrees <= leave_out[1]:
            continue
        used += 1
        slope = np.minimum(np.abs(gx * np.cos(angle) + gy * np.sin(angle)), CAP)
        for j, radius in enumerate(radii):  # the edge strength a radius away, to a fraction of a px
            move = np.float32([[1, 0, -radius * np.cos(angle)], [0, 1, -radius * np.sin(angle)]])
            shifted = cv2.warpAffine(slope, move, size, flags=cv2.INTER_LINEAR,
                                     borderMode=cv2.BORDER_REPLICATE)  # fmt: skip
            score[j] += shifted[rows, columns]
    score /= max(used, 1)
    j, dy, dx = np.unravel_index(int(np.argmax(score)), score.shape)
    radius = float(radii[j])
    if 0 < j < len(radii) - 1:  # a parabola through the three radii for a sub-pixel radius
        a, b, c = score[j - 1, dy, dx], score[j, dy, dx], score[j + 1, dy, dx]
        denom = a - 2 * b + c
        radius += 0.5 * (a - c) / denom if denom < -1e-6 else 0.0
    best = float(score[j, dy, dx])
    return cx + dx - SPAN, cy + dy - SPAN, radius, best / (float(np.median(score)) + 1e-6)


def correlation(a: np.ndarray, b: np.ndarray) -> float:
    """Normalised correlation of two grey patches."""
    a, b = a - a.mean(), b - b.mean()
    return float((a * b).sum() / (np.sqrt((a * a).sum() * (b * b).sum()) + 1e-6))


def circles(frame: np.ndarray) -> list[tuple[float, float, float]]:
    """Strong circles of about the disc's size anywhere in a frame."""
    gray = cv2.GaussianBlur(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (0, 0), 1.2)
    found = cv2.HoughCircles(gray, cv2.HOUGH_GRADIENT, 1, 30, param1=80, param2=26,
                             minRadius=14, maxRadius=30)  # fmt: skip
    return [] if found is None else [tuple(map(float, c)) for c in found[0]]


def strays(a: np.ndarray, b: np.ndarray) -> int:
    """Pixels where two frames differ strongly (tone shift taken out), after an opening."""
    d = a.astype(np.float32) - b.astype(np.float32)
    d -= cv2.GaussianBlur(d, (0, 0), 40)
    apart = (np.abs(d).sum(axis=2) > 110).astype(np.uint8)
    apart = cv2.morphologyEx(apart, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    return int(apart.sum())


def measure(mine: list[np.ndarray], theirs: list[np.ndarray], plan: dict, first: np.ndarray,
            last: np.ndarray) -> dict:  # fmt: skip
    """Every measurement of a video's frames ``mine`` against the composite's ``theirs``."""
    count = min(len(mine), len(theirs))
    disc, stick = plan["disc"], plan["stick"]
    home = np.array(disc["centre"])
    radius = disc["radius_eq"]
    pans = plan["pans"]
    steps = plan["frames"]
    degrees = np.rad2deg(np.arctan2(stick["axis"][1], stick["axis"][0]))
    leave_out = (degrees - 30, degrees + 30)
    mask = np.zeros(first.shape[:2], np.uint8)
    cv2.circle(mask, (int(round(home[0])), int(round(home[1]))), 15, 255, -1)  # the floor
    floor = mask > 0
    ys, xs = np.nonzero(floor)
    box = (slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1))
    patch = floor[box]
    areas, errors, contrasts, missing = [], [], [], []
    extra, one_floor, q_floor, early_q = [], [], [], []
    sampled = list(range(0, count, EVERY))
    for k in sampled:
        step = steps[k]
        centre = np.array(step["disc"])
        shift = float(np.hypot(*(centre - home)))
        v, c = mine[k], theirs[k]
        # the disc, once it is off the pan and well inside the frame
        if shift >= OFF_PAN and centre[1] <= restage.SIZE[1] - 24:
            planned = radius * step["scale"]
            grid = np.arange(R_LO * planned, R_HI * planned + R_STEP, R_STEP)
            fc = fit_circle(grey(c), tuple(centre), leave_out, grid)
            near = float(np.hypot(fc[0] - centre[0], fc[1] - centre[1])) <= 6
            if fc[3] >= CONTRAST and near and R_COMPOSITE[0] <= fc[2] / planned <= R_COMPOSITE[1]:
                # the composite's own disc is measurable here: look for the video's near it
                fv = fit_circle(grey(v), (fc[0], fc[1]), leave_out, grid)
                contrasts.append(round(fv[3], 2))
                if fv[3] < CONTRAST:
                    missing.append(k)
                areas.append(round((fv[2] / radius) ** 2, 3))
                errors.append(round(float(np.hypot(fv[0] - fc[0], fv[1] - fc[1])), 2))
        # a second disc: a circle of about the disc's size that the composite does not have
        if shift >= 4 or step["t"] >= 3.0 or step["t"] <= 1.0:
            mine_c, base_c = circles(v), circles(c)
            known = [(x, y) for x, y, _ in base_c] + [(p[0], p[1]) for p in pans]
            known.append(tuple(centre))
            stray = [
                (x, y, r)
                for x, y, r in mine_c
                if min(np.hypot(x - kx, y - ky) for kx, ky in known) > 16
                and not (x < 40 and y < 100)  # the chair/steps at the corner
            ]
            extra.append(len(stray))
        # the pan floor
        gv, gc = grey(v)[box], grey(c)[box]
        gq = grey(first)[box]
        if shift >= 42:
            one = correlation(gv[patch], gc[patch])
            ask = correlation(gv[patch], gq[patch])
            one_floor.append(round(one, 3))
            q_floor.append(round(one - ask, 3))
        if step["t"] <= 1.0:
            early_q.append(round(correlation(gv[patch], gq[patch]), 3))
    # the stick: where the composite has its middle line, the video has it too (not a verdict)
    axis = np.array(stick["axis"])
    sideways = np.array([axis[1], -axis[0]])
    yy, xx = np.mgrid[: first.shape[0], : first.shape[1]].astype(np.float32)
    off = []
    for k in sampled:
        if not 0.5 <= steps[k]["t"] <= 3.3:
            continue
        tip = np.array(steps[k]["tip"])
        along = (xx - tip[0]) * axis[0] + (yy - tip[1]) * axis[1]
        across = (xx - tip[0]) * sideways[0] + (yy - tip[1]) * sideways[1]
        line = (np.abs(across) <= 3) & (along >= 12) & (along <= 700)
        if line.sum() < 40:
            continue
        d = mine[k].astype(np.float32) - theirs[k].astype(np.float32)
        d -= np.median(d.reshape(-1, 3), axis=0)
        off.append(float((np.abs(d).sum(axis=2)[line] > 60).mean()))
    # the six other pans, in every sampled frame
    pan_corr = [[] for _ in range(6)]
    for k in sampled:
        gv, gc = grey(mine[k]), grey(theirs[k])
        for i, (x, y, r) in enumerate(pans[:6]):
            sl = (slice(int(y - 26), int(y + 27)), slice(int(x - 26), int(x + 27)))
            pan_corr[i].append(correlation(gv[sl], gc[sl]))
    # still moments: the opening (before the stick shows) and the end (stick and disc gone)
    still_ks = [k for k in sampled if steps[k]["t"] <= 0.35 or steps[k]["t"] >= 3.6]
    left = [strays(mine[k], theirs[k]) for k in still_ks]
    end = cv2.GaussianBlur(grey(mine[count - 1]), (0, 0), 2.0)
    want = cv2.GaussianBlur(grey(last), (0, 0), 2.0)
    end_diff = float(np.abs((end - end.mean()) - (want - want.mean())).mean())
    tol = AREA_TOL + EDGE_SLACK
    result = {
        "frames": count,
        "frames_wanted": len(theirs),
        "disc_area_ratio_min": min(areas) if areas else None,
        "disc_area_ratio_max": max(areas) if areas else None,
        "disc_area_ratio_median": float(np.median(areas)) if areas else None,
        "disc_frames_measured": len(areas),
        "disc_place_error_max_px": max(errors) if errors else None,
        "disc_edge_contrast_min": min(contrasts) if contrasts else None,
        "disc_missing_frames": missing,
        "extra_circles_max": max(extra) if extra else 0,
        "pan_floor_one_corr_min": min(one_floor) if one_floor else None,
        "pan_floor_one_over_question_min": min(q_floor) if q_floor else None,
        "pan_floor_question_early_corr_min": min(early_q) if early_q else None,
        "six_pans_corr_min": round(min(min(c) for c in pan_corr), 3),
        "six_pans_corr_min_each": [round(min(c), 3) for c in pan_corr],
        "stick_line_off_share_max": round(max(off), 3) if off else None,
        "stray_px_at_stills_max": max(left) if left else 0,
        "last_frame_diff": round(end_diff, 2),
    }
    result["disc_kept"] = bool(
        len(areas) >= 8
        and abs(float(np.median(areas)) - 1) <= AREA_TOL
        and min(areas) >= 1 - tol
        and max(areas) <= 1 + tol
        and max(errors) <= PLACE_PX
        and not missing
        and result["extra_circles_max"] == 0
        and one_floor
        and min(one_floor) >= CORR_FLOOR
        and min(q_floor) >= CORR_GAP
        and (not early_q or min(early_q) >= CORR_FLOOR)
        and result["six_pans_corr_min"] >= CORR_PANS
        and end_diff <= LAST_DIFF
        and result["stray_px_at_stills_max"] < STRAY_PX
        and count >= len(theirs) - 2
    )
    return result


def check(draw: int, settled: bool = False, own: bool = False) -> dict:
    """Measure ``draws/draw<k>[.still].mp4`` against the composite; write the report.

    ``own`` measures the composite against itself (a test of the method; nothing is written).
    """
    folder = restage.item_dir(ITEM)
    plan = json.loads((folder / "design" / "composite.json").read_text())
    name = f"draw{draw}.still" if settled else f"draw{draw}"
    theirs = restage.read_frames(folder / "design" / "composite.mp4")
    mine = theirs if own else restage.read_frames(folder / "draws" / f"{name}.mp4")
    first = cv2.imread(str(folder / "design" / "first.png"))
    last = cv2.imread(str(folder / "design" / "last.png"))
    result = {"item": ITEM, "draw": draw, "settled": settled}
    result.update(measure(mine, theirs, plan, first, last))
    if not own:
        report = folder / "draws" / f"{name}.check.json"
        report.write_text(json.dumps(result, indent=1, default=float))
    return result


if __name__ == "__main__":
    flags = [a for a in sys.argv[1:] if a.startswith("--")]
    for number in (a for a in sys.argv[1:] if not a.startswith("--")):
        r = check(int(number), "--still" in flags, "--own" in flags)
        print(
            r["item"],
            "d",
            r["draw"],
            "still" if r["settled"] else "raw",
            "area",
            r["disc_area_ratio_min"],
            r["disc_area_ratio_max"],
            "place",
            r["disc_place_error_max_px"],
            "extra",
            r["extra_circles_max"],
            "one",
            r["pan_floor_one_corr_min"],
            r["pan_floor_one_over_question_min"],
            "pans",
            r["six_pans_corr_min"],
            "stray",
            r["stray_px_at_stills_max"],
            "last",
            r["last_frame_diff"],
            "kept",
            r["disc_kept"],
        )
