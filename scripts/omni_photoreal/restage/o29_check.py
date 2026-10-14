"""O-29 rake videos checked against their composite: every ball kept, where it should be.

Usage (from the worktree root; a stem is a file in ``draws/`` without ``.mp4``)::

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o29_check.py 00001 draw20.still
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o29_check.py --calibrate 00001

A video keeps the balls (``balls_kept``) when

* in every sampled frame the amount of each ball colour on the cloth agrees with the
  composite's own frame to within a fraction of one ball (so an extra, a missing or a
  recoloured ball fails; the composite is the reference at the same frame, so a ball the rake
  hides in both does not count). Only a run of three or more sampled frames fails;
* at every still moment (the 8 frames between pushes, the opening hold, the closing hold) each
  ball is where the composite has it: its own colour covers the middle of its disc;
* nothing ball-coloured appears away from where the composite has that colour (within a margin
  that is wider while things move, so a rake that runs a little late is not an extra ball);
* the group's centre at the end is within 10 px of the target centre (and within 6 px of the
  composite's own final centre);
* the plaque's lettering matches the composite's (normalised correlation), at every still
  moment and in nearly all other frames.

``--calibrate`` writes deliberately wrong videos next to the draws (``cal_*.mp4``) and checks
them together with the composite re-encoded and a graded copy of it: the right ones must pass,
every wrong one must fail.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from scipy import ndimage as ndi

sys.path.insert(0, str(Path(__file__).resolve().parent))
from o29_rake import SAMPLES, cloth, find_plaque  # noqa: E402

from think_gen.omni_photoreal import prepare, restage  # noqa: E402

HALF = (restage.SIZE[0] // 2, restage.SIZE[1] // 2)
RAIL = 31  # px kept clear of the rail: the cloth's dark edge there is bluer than any ball is
SAT_SHARE = 0.75  # of the ball colour's own saturation: the paler wood of a rake is not a ball
RAKE_MARGIN = 31  # half-res px grown round the composite's rake (about 60 px)
SPECK = 40  # half-res px: a smaller patch of ball colour (a pocket's edge, a speck) is no ball
CLOTH = "_cloth"  # the reference class of the table's own colour
EVERY = 2  # frames between the samples of the area check
TOL_ABS, TOL_REL = 0.5, 0.05  # of one ball's area, and of the colour's own area
RUN_FAIL = 3  # consecutive sampled frames out of tolerance that fail the video
SEAM, SEAM_TOL = 12, 1.6  # frames either side of a cut where the parts' tones are matched, and the
# wider tolerance there (the calibration of the colours was made on the still frames of the part)
DISC = 0.55  # of a ball's radius: the part of its disc that must show its own colour
DISC_MIN = 0.55  # share of that disc in the ball's colour (the composite's own is about 0.9)
STRAY_SHARE = 0.4  # of one ball's area: a coloured blob this large away from home is a stray
MARGIN_STILL, MARGIN_MOVE, WINDOW = 5, 9, 30  # half-res px; frames either side while moving
CENTRE_MAX, CENTRE_KEPT = 10.0, 6.0  # px from the target, and from the composite's final centre
PLAQUE_MIN = 0.75  # normalised correlation of the lettering


def hue_apart(h: np.ndarray, centre: float) -> np.ndarray:
    """Circular distance (OpenCV hue units, 0-179) of ``h`` from ``centre``."""
    d = np.abs(h - centre)
    return np.minimum(d, 180.0 - d)


def references(
    frames: list[np.ndarray], report: dict[str, Any], allowed: np.ndarray, ks: list[int]
) -> dict[str, tuple]:
    """Each ball colour as this video shows it: median hue, saturation and value of its balls.

    Measured in still frames ``ks``, where every ball is at its composite place, so a polish that
    shifts the hue of the whole picture (orange turning towards yellow) does not move the
    classes' boundaries off the balls. Every part of a polish is its own request and has its
    own tone, so each part gets its own references.
    """
    colours = list(dict.fromkeys(b["colour"] for b in report["balls"]))
    pools: dict[str, list[np.ndarray]] = {c: [] for c in colours}
    yy, xx = np.mgrid[0 : HALF[1], 0 : HALF[0]].astype(np.float32)
    for k in ks:
        hsv = cv2.cvtColor(cv2.resize(frames[k], HALF, interpolation=cv2.INTER_AREA),
                           cv2.COLOR_BGR2HSV)  # fmt: skip
        for i, ball in enumerate(report["balls"]):
            cx, cy = (v / 2 for v in report["centres"][k][i])
            disc = np.hypot(xx - cx, yy - cy) <= report["radii"][k][i] / 2 * 0.6
            pixels = hsv[disc]
            pools[ball["colour"]].append(pixels[pixels[:, 1] > 60])
    refs = {}
    for colour, parts in pools.items():
        pixels = np.concatenate(parts).astype(np.float32)
        angle = pixels[:, 0] * 2 * np.pi / 180
        hue = (np.degrees(np.arctan2(np.sin(angle).mean(), np.cos(angle).mean())) / 2) % 180
        refs[colour] = (float(hue), float(np.median(pixels[:, 1])), float(np.median(pixels[:, 2])))
    # the cloth is a class too: a ball colour never reaches as close to it as to another ball.
    # Its saturation (which varies across the picture, bluer and stronger towards the far end) is
    # kept as a ceiling that a ball of a nearby hue has to clear.
    small = cv2.resize(frames[ks[0]], HALF, interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    free = allowed.copy()
    for i in range(len(report["balls"])):
        cx, cy = (v / 2 for v in report["centres"][ks[0]][i])
        free &= np.hypot(xx - cx, yy - cy) > report["radii"][ks[0]][i] / 2 + 4
    pixels = hsv[free].astype(np.float32)
    median = np.median(pixels, axis=0)
    ceiling = float(np.percentile(pixels[:, 1], 99.5))
    refs[CLOTH] = (float(median[0]), float(median[1]), float(median[2]), ceiling)
    return refs


def ball_masks(frame: np.ndarray, allowed: np.ndarray, refs: dict[str, tuple]) -> dict:
    """Half-resolution masks of each ball colour on the cloth.

    A pixel belongs to the class (each ball colour, and the cloth) whose hue, saturation and
    value it is nearest to; it is a ball pixel when that class is a ball colour, its hue is
    within 12 units of the ball's, and it is as saturated as the ball is (a share of it, and more
    than the cloth ever is when the hues are close).
    """
    small = cv2.resize(frame, HALF, interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV).astype(np.float32)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    names = list(refs)
    distance = np.stack(
        [
            hue_apart(h, refs[c][0]) + 0.12 * np.abs(s - refs[c][1]) + 0.03 * np.abs(v - refs[c][2])
            for c in names
        ]
    )
    label = distance.argmin(axis=0)
    out = {}
    for index, colour in enumerate(names):
        if colour == CLOTH:
            continue
        hue, sat = refs[colour][0], refs[colour][1]
        floor = SAT_SHARE * sat
        if hue_apart(np.float32(refs[CLOTH][0]), hue) < 15:  # a hue the cloth can show too
            floor = max(floor, refs[CLOTH][3] + 10)
        mask = (label == index) & (hue_apart(h, hue) <= 12.0) & (s >= floor) & allowed
        mask = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
        keep = np.isin(labels, [i for i in range(1, count) if stats[i, 4] >= SPECK])
        out[colour] = keep
    return out


def segments(report: dict[str, Any]) -> list[tuple[int, int, list[int]]]:
    """The parts a polish was made in: ``(first frame, end, still frames to calibrate on)``."""
    bounds = [0, *report["cuts"], report["frames"]]
    out = []
    for j in range(len(bounds) - 1):
        lo, hi = bounds[j], bounds[j + 1]
        out.append(
            (lo, hi, list(range(2, report["start_hold"])) if j == 0 else [lo + 1, lo + 2, lo + 3])
        )
    return out


def rake_zone(report: dict[str, Any], k: int) -> np.ndarray | None:
    """Half-resolution mask of where the composite has the rake in frame ``k`` (blade, handle).

    Wood is the colour of a yellow or an orange ball to a colour test, and a polish redraws the
    rake as it likes (a comb with tines), so what lies on or near the composite's rake is left
    out of the ball masks, in the composite and in the video alike.
    """
    rake = report["rake"][k]
    if rake is None:
        return None
    push = report["pushes"][report["push_of_frame"][k]]
    front, d = np.array(rake["front"]) / 2, np.array(rake["d"])
    n = np.array([-d[1], d[0]])
    half, thick = push["blade_width"] / 4, 12.0
    zone = np.zeros((HALF[1], HALF[0]), np.uint8)
    corners = [front - n * half, front + n * half, front + n * half - d * thick,
               front - n * half - d * thick]  # fmt: skip
    cv2.fillConvexPoly(zone, np.round(np.array(corners) * 8).astype(np.int32), 1, cv2.LINE_8, 3)
    end = front - d * 1200
    cv2.line(zone, tuple(np.round(front - d * thick).astype(int)), tuple(np.round(end).astype(int)),
             1, 9)  # fmt: skip
    return cv2.dilate(zone, np.ones((RAKE_MARGIN,) * 2, np.uint8)) > 0


def stack_masks(frames: list[np.ndarray], allowed: np.ndarray, report: dict[str, Any]) -> dict:
    """Masks of every frame, one boolean array (frames, h, w) per colour, part by part."""
    colours = list(dict.fromkeys(b["colour"] for b in report["balls"]))
    stack = {c: np.zeros((len(frames), HALF[1], HALF[0]), bool) for c in colours}
    for lo, hi, ks in segments(report):
        refs = references(frames, report, allowed, ks)
        for k in range(lo, min(hi, len(frames))):
            zone = rake_zone(report, k)
            here = allowed if zone is None else allowed & ~zone
            for colour, mask in ball_masks(frames[k], here, refs).items():
                stack[colour][k] = mask
    return stack


def correlation(a: np.ndarray, b: np.ndarray) -> float:
    """Normalised correlation of two grey patches (tone and gain taken out)."""
    a, b = a.astype(np.float32).ravel(), b.astype(np.float32).ravel()
    a, b = a - a.mean(), b - b.mean()
    return float((a * b).sum() / (np.sqrt((a * a).sum() * (b * b).sum()) + 1e-6))


_WANT: dict[tuple, dict] = {}  # the composite's masks, made once per process


def cloth_allowed(first: np.ndarray, cfg: dict[str, Any]) -> np.ndarray:
    """Half-resolution mask of the cloth to look at.

    The teal region with whatever lies inside it filled in (balls, the plaque); the pockets and
    the rails stay out, as does a margin along them, the plaque and the things on the rail.
    """
    _, teal = cloth(first)
    plaque = find_plaque(first, cfg["display"])
    region = ndi.binary_fill_holes(
        cv2.morphologyEx(teal, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    ).astype(np.uint8)
    allowed = cv2.erode(region, np.ones((RAIL, RAIL), np.uint8)) > 0
    allowed &= cv2.dilate(plaque["mask"], np.ones((9, 9), np.uint8)) == 0
    for x0, y0, x1, y1 in cfg["skip"]:
        allowed[y0:y1, x0:x1] = False
    return cv2.resize(allowed.astype(np.uint8), HALF, interpolation=cv2.INTER_NEAREST) > 0


def check(sample: str, stem: str) -> dict[str, Any]:
    """Compare ``draws/<stem>.mp4`` with the composite; write ``draws/<stem>.check.json``."""
    item = f"O-29/{sample}"
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    theirs = restage.read_frames(folder / "design" / "composite.mp4")
    mine = restage.read_frames(folder / "draws" / f"{stem}.mp4")
    count = min(len(mine), len(theirs))
    colours = list(dict.fromkeys(b["colour"] for b in report["balls"]))
    cfg = SAMPLES[sample]
    allowed = cloth_allowed(theirs[0], cfg)
    centres = np.array(report["centres"][0])
    outside = [i for i, (x, y) in enumerate(centres) if not allowed[int(y // 2), int(x // 2)]]
    if outside:
        raise RuntimeError(f"balls {outside} start outside the checked cloth")
    key = (sample, len(theirs), (folder / "design" / "composite.mp4").stat().st_mtime)
    if key not in _WANT:
        _WANT[key] = stack_masks(theirs, allowed, report)
    want = _WANT[key]
    have = stack_masks(mine[:count], allowed, report)
    number = {c: sum(b["colour"] == c for b in report["balls"]) for c in colours}
    unit = {c: float(want[c][0].sum()) / number[c] for c in colours}

    stills: list[int] = []
    for lo, hi in report["stills"]:
        stills += list(range(lo, min(hi, count - 1) + 1))
    stills += [k for k in range(2, report["start_hold"], 2) if k < count]
    still_set = set(stills)

    # 1. the amount of each colour, every sampled frame, against the composite's frame
    worst = {c: 0.0 for c in colours}
    bad: list[int] = []
    for k in range(0, count, EVERY):
        off = False
        for c in colours:
            a_have, a_want = float(have[c][k].sum()), float(want[c][k].sum())
            dev = (a_have - a_want) / unit[c]
            if abs(dev) > abs(worst[c]):
                worst[c] = dev
            widen = SEAM_TOL if any(abs(k - cut) < SEAM for cut in report["cuts"]) else 1.0
            if abs(a_have - a_want) > widen * (TOL_ABS * unit[c] + TOL_REL * a_want):
                off = True
        if off:
            bad.append(k)
    longest, run = 0, 0
    previous = None
    for k in bad:
        run = run + 1 if previous is not None and k - previous == EVERY else 1
        longest = max(longest, run)
        previous = k
    # 2. at every still moment each ball is at home: its own colour fills its disc
    home_bad: list[dict] = []
    worst_home = 1.0
    yy, xx = np.mgrid[0 : HALF[1], 0 : HALF[0]].astype(np.float32)
    for k in sorted(still_set):
        if k >= count:
            continue
        for i, ball in enumerate(report["balls"]):
            cx, cy = (v / 2 for v in report["centres"][k][i])
            r = report["radii"][k][i] / 2 * DISC
            disc = np.hypot(xx - cx, yy - cy) <= r
            if not disc.any():
                continue
            share = float(have[ball["colour"]][k][disc].mean())
            own = float(want[ball["colour"]][k][disc].mean())
            if own < 0.8:
                continue  # the rake (or another ball) covers it in the composite
            worst_home = min(worst_home, share)
            if share < DISC_MIN:
                home_bad.append({"frame": k, "ball": i, "colour": ball["colour"],
                                 "share": round(share, 2)})  # fmt: skip
    # 3. nothing ball-coloured away from where the composite has that colour
    strays: list[dict] = []
    for k in range(0, count, EVERY):
        moving = k not in still_set
        for c in colours:
            if moving:
                lo, hi = max(k - WINDOW, 0), min(k + WINDOW + 1, len(theirs))
                near = want[c][lo:hi].any(axis=0)
                margin = MARGIN_MOVE
            else:
                near = want[c][k]
                margin = MARGIN_STILL
            zone = cv2.dilate(near.astype(np.uint8), np.ones((2 * margin + 1,) * 2, np.uint8)) > 0
            extra = cv2.morphologyEx((have[c][k] & ~zone).astype(np.uint8), cv2.MORPH_OPEN,
                                     np.ones((3, 3), np.uint8))  # fmt: skip
            parts, _, stats, _ = cv2.connectedComponentsWithStats(extra, 8)
            for j in range(1, parts):
                if stats[j, 4] >= STRAY_SHARE * unit[c]:
                    strays.append({"frame": k, "colour": c, "px": int(stats[j, 4] * 4),
                                   "box": [int(v) * 2 for v in stats[j, :4]]})  # fmt: skip
    # 4. where the balls end up: the centre of everything ball-coloured, over the closing hold
    lo = report["stills"][-1][0] + 2
    tail = [k for k in range(lo, min(report["stills"][-1][1], count - 1) + 1)]

    def centroid(masks: dict, k: int) -> np.ndarray:
        union = np.zeros((HALF[1], HALF[0]), bool)
        for c in colours:
            union |= masks[c][k]
        ys, xs = np.nonzero(union)
        return np.array([xs.mean(), ys.mean()]) * 2 if len(xs) else np.array([np.nan, np.nan])

    bias = np.mean(
        [centroid(want, k) - np.mean(report["centres"][k], axis=0) for k in tail], axis=0
    )
    seen = np.mean([centroid(have, k) for k in tail], axis=0) - bias
    target = np.array(report["target_centre"])
    kept_centre = np.mean([np.mean(report["centres"][k], axis=0) for k in tail], axis=0)
    from_target = float(np.hypot(*(seen - target)))
    from_composite = float(np.hypot(*(seen - kept_centre)))
    # 5. the plaque's lettering
    words = report["plaque"]["words"]
    rows = report["plaque"]["text_rows"]
    x0, x1 = words[0][0] - 2, words[-1][1] + 2
    y0, y1 = rows[0] - 2, rows[1] + 2
    plaque_scores, plaque_bad = [], 0
    for k in range(0, count, 2):
        score = correlation(
            cv2.cvtColor(mine[k][y0:y1, x0:x1], cv2.COLOR_BGR2GRAY),
            cv2.cvtColor(theirs[k][y0:y1, x0:x1], cv2.COLOR_BGR2GRAY),
        )
        plaque_scores.append(score)
        plaque_bad += score < PLAQUE_MIN
    still_scores = [s for k, s in zip(range(0, count, 2), plaque_scores) if k in still_set]
    result = {
        "item": item, "video": f"{stem}.mp4", "frames": count, "frames_wanted": len(theirs),
        "sampled_frames": len(range(0, count, EVERY)),
        "amount_worst_deviation_balls": {c: round(v, 2) for c, v in worst.items()},
        "amount_frames_off": len(bad), "amount_longest_run": longest, "amount_off_frames": bad[:20],
        "stills_checked": len([k for k in still_set if k < count]),
        "home_worst_share": round(worst_home, 2), "home_failures": home_bad[:12],
        "home_failure_count": len(home_bad),
        "stray_blobs": strays[:12], "stray_blob_count": len(strays),
        "final_centre_seen": [round(float(v), 1) for v in seen],
        "target_centre": [round(float(v), 1) for v in target],
        "final_from_target_px": round(from_target, 1),
        "final_from_composite_px": round(from_composite, 1),
        "plaque_min": round(min(plaque_scores), 3),
        "plaque_still_min": round(min(still_scores), 3) if still_scores else None,
        "plaque_frames_off": int(plaque_bad), "plaque_frames": len(plaque_scores),
    }  # fmt: skip
    balls_ok = bool(
        longest < RUN_FAIL
        and not home_bad
        and not strays
        and from_target <= CENTRE_MAX
        and from_composite <= CENTRE_KEPT
        and count >= len(theirs) - 2
    )
    plaque_ok = bool(
        (not still_scores or min(still_scores) >= PLAQUE_MIN)
        and plaque_bad <= 0.1 * len(plaque_scores)
    )
    result["balls_ok_without_plaque"] = balls_ok  # the plaque is put back from the composite
    result["balls_kept"] = balls_ok and plaque_ok
    (folder / "draws" / f"{stem}.check.json").write_text(json.dumps(result, indent=1))
    return result


def show(r: dict[str, Any]) -> None:
    """One line of the numbers that matter."""
    print(
        r["video"], "frames", r["frames"], "/", r["frames_wanted"],
        "| amount worst", r["amount_worst_deviation_balls"], "off", r["amount_frames_off"],
        "run", r["amount_longest_run"],
        "| home fails", r["home_failure_count"], "worst", r["home_worst_share"],
        "| strays", r["stray_blob_count"],
        "| final", r["final_centre_seen"], "vs target", r["target_centre"],
        r["final_from_target_px"], "px (composite", r["final_from_composite_px"], ")",
        "| plaque min", r["plaque_min"], "still", r["plaque_still_min"],
        "| BALLS KEPT", r["balls_kept"],
    )  # fmt: skip


# ---- calibration: the composite, a graded copy, and four wrong videos
def graded(frames: list[np.ndarray]) -> list[np.ndarray]:
    """A re-graded, softer, noisier copy: what a polish does to the pixels, not to the balls."""
    rng = np.random.default_rng(1)
    out = []
    for frame in frames:
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV).astype(np.float32)
        hsv[..., 1] *= 0.94
        hsv[..., 2] = np.clip(hsv[..., 2] * 1.04 + 4, 0, 255)
        soft = cv2.GaussianBlur(cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR), (0, 0), 0.8)
        noisy = soft.astype(np.float32) + rng.normal(0, 2.0, soft.shape).astype(np.float32)
        out.append(np.clip(noisy, 0, 255).astype(np.uint8))
    return out


def clear_of_rake(rake: dict | None, point: tuple) -> bool:
    """True when ``point`` is well away from the rake's blade and handle in this frame."""
    if rake is None:
        return True
    front, d = np.array(rake["front"]), np.array(rake["d"])
    offset = np.array(point, np.float64) - front
    if np.hypot(*offset) < 300:
        return False
    along = float(offset @ d)  # the handle runs back from the blade, along -d
    across = abs(float(offset @ np.array([-d[1], d[0]])))
    return along > 0 or across > 100


def calibrate(sample: str) -> None:
    """Write the wrong videos of a sample, check them with the right ones, print the verdicts."""
    from o29_rake import Scene, make_rake  # noqa: PLC0415

    item = f"O-29/{sample}"
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    frames = restage.read_frames(folder / "design" / "composite.mp4")
    scene = Scene(sample)
    out = folder / "draws"
    out.mkdir(parents=True, exist_ok=True)
    stills = report["stills"]
    pushes = report["pushes"]
    made: dict[str, list[np.ndarray]] = {"cal_composite": frames, "cal_graded": graded(frames)}

    def redraw(
        change, start: int, stop: int | None = None, everyone: bool = False
    ) -> list[np.ndarray]:
        """Frames ``start`` on, re-rendered from the composite's own record with ``change``."""
        sprites: dict[int, dict] = {}
        result = list(frames)
        for k in range(start, stop if stop is not None else len(frames)):
            pos = np.array(report["centres"][k], np.float64)
            rad = np.array(report["radii"][k], np.float64)
            pos, rad = change(k, pos, rad)
            rake = None
            if report["rake"][k] is not None:
                p = report["push_of_frame"][k]
                width = int(pushes[p]["blade_width"])
                sprites.setdefault(width, make_rake(float(width)))
                rake = {"sprite": sprites[width], "front": np.array(report["rake"][k]["front"]),
                        "d": np.array(report["rake"][k]["d"])}  # fmt: skip
            touched = set(scene.clusters) if everyone else set(report["touched"][k])
            result[k] = scene.render(pos, rad, touched, rake, report["count"][k])
        return result

    k0 = stills[0][0]  # the first still moment between pushes (or the closing hold)
    window = range(k0, min(k0 + 24, len(frames)))  # about one second
    # an extra ball for one second: a copy of a ball of the first absorbed colour, somewhere bare
    donor = next(b for b in report["balls"] if b["colour"] != "red")
    inside = cv2.erode(cloth(frames[0])[0], np.ones((61, 61), np.uint8))
    best_gap, free = 0.0, None
    for y in range(40, restage.SIZE[1] - 40, 20):
        for x in range(40, restage.SIZE[0] - 40, 20):
            if not inside[y, x]:
                continue
            gap = min(
                float(np.hypot(*(np.array(c) - (x, y))))
                for k in (window[0], window[-1])
                for c in report["centres"][k]
            )
            if gap > best_gap and all(clear_of_rake(report["rake"][k], (x, y)) for k in window):
                best_gap, free = gap, np.array([float(x), float(y)])
    extra = [f.copy() for f in frames]
    sprite = scene.sprites[donor["id"]]
    for k in window:
        x0, y0 = sprite["origin"]
        h, w = sprite["alpha"].shape
        shift = (free[0] - donor["start"][0], free[1] - donor["start"][1])
        canvas = extra[k].astype(np.float32)
        ox, oy = int(round(x0 + shift[0])), int(round(y0 + shift[1]))
        canvas[oy : oy + h, ox : ox + w] = (
            canvas[oy : oy + h, ox : ox + w] * (1 - sprite["alpha"][..., None]) + sprite["premult"]
        )
        extra[k] = np.clip(canvas, 0, 255).astype(np.uint8)
    made["cal_extra_ball"] = extra
    # a ball recoloured for one second (a green or yellow one goes red)
    recoloured = [f.copy() for f in frames]
    index = donor["id"]
    for k in window:
        cx, cy = report["centres"][k][index]
        r = report["radii"][k][index]
        hsv = cv2.cvtColor(recoloured[k], cv2.COLOR_BGR2HSV)
        yy, xx = np.mgrid[0 : hsv.shape[0], 0 : hsv.shape[1]]
        inside = np.hypot(xx - cx, yy - cy) <= r
        hsv[..., 0][inside] = 0
        recoloured[k] = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    made["cal_recoloured"] = recoloured
    # a ball vanishes for one second: the empty cloth is put over it
    vanished = [f.copy() for f in frames]
    plate = scene.empty["clean"]
    for k in window:
        cx, cy = report["centres"][k][index]
        r = report["radii"][k][index] + 3.0
        x0, y0, x1, y1 = int(cx - r - 3), int(cy - r - 3), int(cx + r + 4), int(cy + r + 4)
        ys, xs = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        alpha = np.clip(r - np.hypot(xs - cx, ys - cy) + 0.5, 0, 1)[..., None]
        patch = vanished[k][y0:y1, x0:x1].astype(np.float32)
        vanished[k][y0:y1, x0:x1] = np.clip(
            patch * (1 - alpha) + plate[y0:y1, x0:x1] * alpha, 0, 255
        ).astype(np.uint8)
    made["cal_vanished"] = vanished
    # a ball left behind: the first red ball stays where it started once the first push ends
    first = pushes[0]
    red = next(b["id"] for b in report["balls"] if b["colour"] == "red")
    start = np.array(report["balls"][red]["start"])
    lag = first["frames"]["contact"]

    def behind(k: int, pos: np.ndarray, rad: np.ndarray) -> tuple:
        if k >= first["frames"]["enter"]:
            pos = pos.copy()
            pos[red] = start
        return pos, rad

    made["cal_left_behind"] = redraw(behind, first["frames"]["enter"])
    del lag
    # the group ends 40 px off: everything shifts, gradually, over the last push
    last = pushes[-1]
    shift = np.array([40.0, 0.0])
    a, b = last["frames"]["enter"], last["frames"]["contact"]

    def off(k: int, pos: np.ndarray, rad: np.ndarray) -> tuple:
        if k >= a:
            pos = pos + shift * min(1.0, (k - a) / max(b - a, 1))
        return pos, rad

    made["cal_off40"] = redraw(off, a, everyone=True)
    verdicts = {}
    for name, video in made.items():
        prepare.write_video(video, out / f"{name}.mp4", restage.FPS)
        r = check(sample, name)
        show(r)
        verdicts[name] = r["balls_kept"]
    right = ("cal_composite", "cal_graded")
    ok = all(verdicts[n] for n in right) and not any(
        v for n, v in verdicts.items() if n not in right
    )
    print(sample, "CALIBRATION", "OK" if ok else "FAILED", verdicts)


def recheck(sample: str) -> None:
    """Check the calibration videos already written for a sample, and print the verdicts."""
    folder = restage.item_dir(f"O-29/{sample}") / "draws"
    verdicts = {}
    for path in sorted(folder.glob("cal_*.mp4")):
        r = check(sample, path.stem)
        show(r)
        verdicts[path.stem] = r["balls_kept"]
    right = ("cal_composite", "cal_graded")
    ok = all(verdicts[n] for n in right) and not any(
        v for n, v in verdicts.items() if n not in right
    )
    print(sample, "CALIBRATION", "OK" if ok else "FAILED", verdicts)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--calibrate":
        for sample in args[1:]:
            calibrate(sample)
    elif args and args[0] == "--recheck":
        for sample in args[1:]:
            recheck(sample)
    else:
        for stem in args[1:]:
            show(check(args[0], stem))
