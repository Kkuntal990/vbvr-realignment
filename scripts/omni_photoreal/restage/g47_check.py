"""G-47 corn-maze videos checked against their composites: one vehicle on its route, two things.

The vehicle of a video in ``draws/`` (a raw draw, an assembled one or a settled one, by name) is
found in every sampled frame as what differs from the video's own temporal median (its empty
scene: the vehicle never stays anywhere for long), after the frame's smooth tone is put back to
the median's, so a maize field or a path that Omni re-lit or re-drew in place is not a vehicle.
The composite is run through the same tracker, so every number is against what the tracker sees
in the composite, not against a drawn rectangle. The things to collect are left out of the map
until the vehicle is next to them (one that is picked up changes the picture without being a
vehicle). A video keeps its route (``route_kept``) only if nothing fails:

* ``length``: it has the composite's frames;
* ``lost`` / ``second``: exactly one vehicle-sized patch in every sampled frame (at most
  ``TOLERANCE`` sampled frames without it, or with another one anywhere else);
* ``route``: the vehicle is within half a corridor (half a cell) of the composite's in at least
  95% of the sampled frames;
* ``maize``: its centre is never over maize (the corridor, grown a little);
* ``size``: its area is within 30% of the composite's in every sampled frame (but those in
  which it stands over a thing, whose pixels merge with its own);
* ``end``: in the last frames it is on the red tarpaulin (within 0.4 cell of its centre);
* ``thing_before`` / ``thing_after``: each thing is on its cell in the sampled frames before its
  pick-up frame and gone from it after, read where the vehicle's planned footprint is not (a
  thing is nearer its own scene than the scene without it);
* ``tarpaulin``: the red tarpaulin keeps its cell (read by its red where the design's is, away
  from the vehicle) in 90% of the sampled frames and in every one of the last second's.

``selftest`` runs the tracker on the composite (it must pass) and on five deliberately wrong
videos made from it (all must fail): a route through a wall, a vehicle 1.5 times larger, a second
vehicle, a thing never collected, a thing that comes back.

Run from the worktree root:

    export PYTHONPATH=src
    .venv/bin/python scripts/omni_photoreal/restage/g47_check.py G-47/00000 draw1 draw1.still
    .venv/bin/python scripts/omni_photoreal/restage/g47_check.py selftest G-47/00000
    .venv/bin/python scripts/omni_photoreal/restage/g47_check.py assemble G-47/00000 20 \\
        draw1 draw1.still draw2 draw2.still
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import g47_cornmaze as build  # noqa: E402

from think_gen.omni_photoreal import restage  # noqa: E402

HALF = 0.5  # the tracker works at half the frame's size
STEP = 4  # every STEP-th frame is sampled
MEDIAN_STEP = 3  # frames used for the empty scene (the video's temporal median)
DIFF = 36.0  # summed colour difference (3 channels, 0-255 each) from the scene that is "vehicle"
SCENE_DIFF = 60.0  # ... from the design's empty scene, for a vehicle that stands still anywhere
GAIN_WINDOW = 31  # half-size pixels: the window over which a change of tone counts as local
TOLERANCE = 2  # sampled frames in which the count of vehicles may be wrong
MISS_CELLS = 0.5  # the vehicle may be this far (cells) from the composite's
SEEN = 0.95  # share of the sampled frames in which it must be that near
SIZE_BAND = (0.7, 1.3)  # its area against the composite's, in every sampled frame
END_CELLS = 0.4  # at the end it is this near the tarpaulin's centre (cells)
KEPT = 0.6  # a thing is its own scene's when nearer to it than to the scene without it by this
HITS = 0.9  # share of the judged frames in which a thing (or the tarpaulin) must be as it should
JUDGED_LEAST = 4  # judged frames a thing needs before it is held to HITS
ZONE = 0.55  # cells: a thing's zone is left out of the map (but for the vehicle's own place)
STAND = 0.7  # cells: the vehicle is "over" a thing within this (its size is not judged then)
TARP_ZONE = 0.75  # cells: the tarpaulin's, whose cloth Omni re-draws
TRACK = "composite.track.json"


def shrink(image: np.ndarray) -> np.ndarray:
    """A frame at ``HALF`` of its size, uint8."""
    size = (int(image.shape[1] * HALF), int(image.shape[0] * HALF))
    return cv2.resize(image, size, interpolation=cv2.INTER_AREA)


def small_frames(video: Path) -> list[np.ndarray]:
    """Every frame of a video at half size (full-size frames of a long clip do not fit)."""
    capture = cv2.VideoCapture(str(video))
    frames = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        if frame.shape[1] != restage.SIZE[0]:
            frame = cv2.resize(frame, restage.SIZE)
        frames.append(shrink(frame))
    capture.release()
    return frames


def tone_matched(small: np.ndarray, base: np.ndarray) -> np.ndarray:
    """``small`` with its local tone put back to ``base``'s.

    The gain of each pixel is the median over a window of the ratio to the empty scene, so a
    change that covers the window (Omni's re-lighting) is taken out, while the vehicle, smaller
    than half the window, is not.
    """
    ratio = np.clip((small + 8) / (base + 8) * 64, 0, 255).astype(np.uint8)
    gain = np.maximum(cv2.medianBlur(ratio, GAIN_WINDOW).astype(np.float32) / 64, 0.2)
    return (small + 8) / gain - 8


def delta(a: np.ndarray, b: np.ndarray, blur: float) -> np.ndarray:
    """Summed absolute colour difference of two half-size frames, each blurred by ``blur``."""
    a, b = (cv2.GaussianBlur(x, (0, 0), blur) for x in (a, b))
    return np.abs(a - b).sum(axis=2)


def empty_scene(frames: list[np.ndarray]) -> np.ndarray:
    """The temporal median of the video (half size, float): the scene without the vehicle."""
    stack = np.stack(frames[::MEDIAN_STEP])
    return np.median(stack, axis=0).astype(np.float32)


def blobs(diff: np.ndarray, floor: float, threshold: float | None = None
          ) -> list[tuple[float, np.ndarray]]:  # fmt: skip
    """(area, centre) in full-frame pixels of every patch of at least ``floor`` px that differs.

    The area and centre are those of the patch's convex hull: a dark roof on dark shade differs
    little from the empty scene, and the hull (the vehicle's silhouette) does not care.
    """
    mask = (diff > (DIFF if threshold is None else threshold)).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    found = []
    for k in range(1, count):
        if stats[k, cv2.CC_STAT_AREA] / HALF**2 < floor:
            continue
        x, y, w, h = stats[k, :4]
        patch = (labels[y : y + h, x : x + w] == k).astype(np.uint8)
        contours, _ = cv2.findContours(patch, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        hull = cv2.convexHull(np.vstack(contours))
        moments = cv2.moments(hull)
        if moments["m00"] < 1:
            continue
        centre = np.array(
            [moments["m10"] / moments["m00"] + x, moments["m01"] / moments["m00"] + y]
        )
        found.append((float(moments["m00"]) / HALF**2, centre / HALF))
    return found


def footprint_mask(centre: np.ndarray, heading: float, size: list[int], grow: float,
                   shape: tuple) -> np.ndarray:  # fmt: skip
    """Half-size mask of the vehicle's rectangle, ``grow`` px larger on every side (full px)."""
    turn = np.radians(heading)
    a = np.array([np.cos(turn), np.sin(turn)]) * (size[0] / 2 + grow)
    b = np.array([-np.sin(turn), np.cos(turn)]) * (size[1] / 2 + grow)
    box = np.array([centre + a + b, centre + a - b, centre - a - b, centre - a + b]) * HALF
    mask = np.zeros(shape, np.uint8)
    cv2.fillPoly(mask, [np.round(box * 16).astype(np.int32)], 1, cv2.LINE_AA, shift=4)
    return mask > 0


def track(frames: list[np.ndarray], planned: np.ndarray, report: dict, sampled: list[int]
          ) -> dict:  # fmt: skip
    """Every sampled frame's vehicle-sized patches: the one near the plan, and any others.

    The empty scene is the video's median; a thing's zone is blanked while the vehicle is not
    near it (the thing is picked up, so the zone differs from the median in one of the two states).
    """
    cell = build.CELL
    size = report["vehicle_px"]
    floor = 0.3 * size[0] * size[1]
    background = empty_scene(frames)
    zones = zone_list(report)
    rows = []
    for k in sampled:
        fixed = tone_matched(frames[k].astype(np.float32), background)
        diff = delta(fixed, background, 1.5)
        # the things and the tarpaulin change (or are re-drawn) without being a vehicle: their
        # zones are left out, except where the planned vehicle itself stands
        own = footprint_mask(planned[k], report["headings"][k], size, 6.0, diff.shape)
        diff[zone_mask(zones, diff.shape) & ~own] = 0.0
        found = blobs(diff, floor)
        near = [b for b in found if np.linalg.norm(b[1] - planned[k]) <= 1.2 * cell]
        best = max(near, key=lambda b: b[0]) if near else None
        others = [b for b in found if b is not best and b[0] >= 0.5 * size[0] * size[1]
                  and np.linalg.norm(b[1] - planned[k]) > 1.2 * cell]  # fmt: skip
        rows.append({"frame": k, "best": best, "others": others})
    return {"rows": rows}


def zone_list(report: dict) -> list[tuple[np.ndarray, float]]:
    """(centre, radius in px) of the zones a thing or the tarpaulin may change in."""
    zones = [(np.array(t["centre"]), ZONE * build.CELL) for t in report["things"]]
    zones.append((np.array(report["door"]["centre"]), TARP_ZONE * build.CELL))
    return zones


def zone_mask(zones: list[tuple[np.ndarray, float]], shape: tuple) -> np.ndarray:
    """Half-size mask of the zones."""
    mask = np.zeros(shape, np.uint8)
    for centre, radius in zones:
        cv2.circle(mask, (int(centre[0] * HALF), int(centre[1] * HALF)), int(radius * HALF), 1, -1)
    return mask > 0


def composite_track(item: str, report: dict) -> dict:
    """The tracker's view of the composite itself (cached next to it)."""
    folder = build.design_dir(item)
    path = folder / TRACK
    stamp = (folder / "composite.mp4").stat().st_mtime
    if path.exists():
        saved = json.loads(path.read_text())
        if saved["stamp"] == stamp and saved["step"] == STEP:
            return saved
    frames = small_frames(folder / "composite.mp4")
    sampled = list(range(0, len(frames), STEP))
    planned = np.array(report["centres"])
    rows = track(frames, planned, report, sampled)["rows"]
    out = {"stamp": stamp, "step": STEP, "frames": [r["frame"] for r in rows],
           "centre": [r["best"][1].tolist() if r["best"] else None for r in rows],
           "area": [r["best"][0] if r["best"] else None for r in rows]}  # fmt: skip
    path.write_text(json.dumps(out))
    return out


def stage_pairs(folder: Path) -> list[dict]:
    """For each thing and the tarpaulin: the two scenes (with it, without it), half size."""
    base = shrink(cv2.imread(str(folder / "scene_base.png"))).astype(np.float32)
    stages = [shrink(cv2.imread(str(folder / n))).astype(np.float32)
              for n in ("scene.png", "scene_after1.png", "scene_after2.png")]  # fmt: skip
    return [{"kind": "thing", "with": stages[0], "without": stages[1]},
            {"kind": "thing", "with": stages[1], "without": stages[2]},
            {"kind": "tarp", "with": stages[2], "without": base}]  # fmt: skip


def red(frame: np.ndarray) -> np.ndarray:
    """Pixels of tarpaulin red in a half-size BGR frame (bool mask)."""
    hsv = cv2.cvtColor(np.clip(frame, 0, 255).astype(np.uint8), cv2.COLOR_BGR2HSV)
    hue = hsv[..., 0]
    return ((hue < 8) | (hue > 172)) & (hsv[..., 1] > 110) & (hsv[..., 2] > 80)


def read_tarp(frame: np.ndarray, pair: dict, away: np.ndarray) -> bool | None:
    """Is the red tarpaulin on its cell in this half-size frame, read by its colour?

    Omni re-draws the cloth (its creases, pegs, shade), so the tarpaulin is read as red where the
    design's tarpaulin is (away from the vehicle), at 0.6 of the share of the design's own.
    """
    footprint = np.abs(pair["with"] - pair["without"]).sum(axis=2) > 70
    use = footprint & away
    if use.sum() < 40:
        return None
    wanted = float(red(pair["with"])[use].mean())
    return bool(float(red(frame)[use].mean()) >= 0.6 * wanted) if wanted > 0.2 else None


def read_thing(frame: np.ndarray, pair: dict, centre: np.ndarray, away: np.ndarray, radius: float
               ) -> bool | None:  # fmt: skip
    """Is the thing at ``centre`` in this half-size frame (True), gone (False), or hidden (None)?

    Over the pixels that differ between the two scenes within ``radius`` (half px) of ``centre``
    and away from the vehicle (``away`` is a mask), the frame's tone is put back to the scene
    without the thing, and the frame is nearer to one scene or to the other.
    """
    x, y = int(centre[0] * HALF), int(centre[1] * HALF)
    r = int(radius)
    window = (slice(max(y - r, 0), y + r), slice(max(x - r, 0), x + r))
    changes = np.abs(pair["with"][window] - pair["without"][window]).sum(axis=2) > 70
    use = changes & away[window]
    if use.sum() < 25:
        return None
    keep = away.astype(np.float32)
    keep[window] = 0.0
    quarter = (frame.shape[1] // 4, frame.shape[0] // 4)  # the smooth gain is made at 1/4 size
    q = [
        cv2.resize(x, quarter, interpolation=cv2.INTER_AREA) for x in (keep, frame, pair["without"])
    ]
    sigma = GAIN_WINDOW / 2
    weight = cv2.GaussianBlur(q[0], (0, 0), sigma)[..., None]
    a = cv2.GaussianBlur(q[1] * q[0][..., None], (0, 0), sigma)
    b = cv2.GaussianBlur(q[2] * q[0][..., None], (0, 0), sigma)
    gain = np.clip((a + 1e-3) / (b + 1e-3), 0.6, 1.6)
    gain = cv2.resize(
        np.where(weight > 0.02, gain, 1.0),
        (frame.shape[1], frame.shape[0]),
        interpolation=cv2.INTER_LINEAR,
    )
    fixed = frame / gain
    to_with = np.abs(fixed[window] - pair["with"][window]).sum(axis=2)[use].mean()
    to_without = np.abs(fixed[window] - pair["without"][window]).sum(axis=2)[use].mean()
    if to_with < KEPT * to_without:
        return True
    if to_without < KEPT * to_with:
        return False
    return None


def strangers(frames: list[np.ndarray], sampled: list[int], planned: np.ndarray, report: dict,
              folder: Path) -> list[int]:  # fmt: skip
    """Sampled frames in which a vehicle-sized patch stands in a corridor away from the vehicle.

    The empty scene of the median cannot show a second vehicle that never moves (it is in the
    median), so this compares each frame, tone put back, with the design's own scene
    (``scene*.png``: the things as the vehicle has left them), inside the corridors only (a
    re-drawn maize canopy differs everywhere), leaving out the vehicle's planned place and the
    things' zones.
    """
    stages = [shrink(cv2.imread(str(folder / n))).astype(np.float32)
              for n in ("scene.png", "scene_after1.png", "scene_after2.png")]  # fmt: skip
    path = cv2.imread(str(folder / "corridor.png"), cv2.IMREAD_GRAYSCALE)
    inside = cv2.erode((path > 127).astype(np.uint8), np.ones((9, 9), np.uint8))
    inside = cv2.resize(inside, (stages[0].shape[1], stages[0].shape[0]),
                        interpolation=cv2.INTER_NEAREST).astype(np.float32)  # fmt: skip
    size = report["vehicle_px"]
    cell = build.CELL
    hits = []
    zones = zone_mask(zone_list(report), stages[0].shape[:2])
    for k in sampled:
        taken = sum(k >= pick for pick in report["pickup_frames"])
        scene = stages[taken]
        fixed = tone_matched(frames[k].astype(np.float32), scene)
        diff = delta(fixed, scene, 1.5) * inside
        cv2.circle(diff, (int(planned[k][0] * HALF), int(planned[k][1] * HALF)),
                   int(1.2 * cell * HALF), 0.0, -1)  # fmt: skip
        diff[zones] = 0.0
        if blobs(diff, 0.5 * size[0] * size[1], SCENE_DIFF):
            hits.append(k)
    return hits


def check_video(item: str, video: Path, out: Path | None = None) -> dict:
    """Track the vehicle of ``video`` and compare with ``design/composite.json``; saves ``out``."""
    folder = build.design_dir(item)
    report = json.loads((folder / "composite.json").read_text())
    planned = np.array(report["centres"])
    headings = np.array(report["headings"])
    size, cell = report["vehicle_px"], build.CELL
    frames = small_frames(video)
    wanted = len(planned)
    count = min(len(frames), wanted)
    sampled = list(range(0, count, STEP))
    reference = composite_track(item, report)
    ref_at = {
        f: (np.array(c), a)
        for f, c, a in zip(reference["frames"], reference["centre"], reference["area"])
        if c is not None
    }
    rows = track(frames, planned, report, sampled)["rows"]
    corridor = cv2.imread(str(folder / "corridor.png"), cv2.IMREAD_GRAYSCALE) > 127
    corridor = cv2.dilate(corridor.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    miss, ratios, track_xy, ratio_frames = [], [], [], []
    lost = second = maize = skipped = 0
    stranger = strangers(frames, sampled, planned, report, folder)
    # the sampled frames each thing went wrong in, for assembling a video part by part
    bad: dict[str, list[int]] = {n: [] for n in ("lost", "second", "route", "maize", "size",
                                                 "thing", "tarpaulin")}  # fmt: skip
    for row in rows:
        k, best = row["frame"], row["best"]
        target = ref_at.get(k, (planned[k], size[0] * size[1]))
        second += bool(row["others"]) or False
        if row["others"] or k in stranger:
            bad["second"].append(k)
        if best is None:
            lost += 1
            bad["lost"].append(k)
            miss.append(np.inf)
            track_xy.append(None)
            continue
        miss.append(float(np.linalg.norm(best[1] - target[0])))
        if any(np.linalg.norm(planned[k] - np.array(t["centre"])) < STAND * cell
               for t in report["things"]):  # fmt: skip
            skipped += 1  # over a thing, whose own pixels merge with the vehicle's: not judged
        else:
            ratios.append(best[0] / max(target[1], 1.0))
            ratio_frames.append([k, round(float(ratios[-1]), 2)])
            if not SIZE_BAND[0] <= ratios[-1] <= SIZE_BAND[1]:
                bad["size"].append(k)
        track_xy.append([round(float(v), 1) for v in best[1]])
        x, y = int(round(best[1][0])), int(round(best[1][1]))
        over = not (0 <= y < corridor.shape[0] and 0 <= x < corridor.shape[1] and corridor[y, x])
        maize += over
        if over:
            bad["maize"].append(k)
        if miss[-1] > MISS_CELLS * cell:
            bad["route"].append(k)
    bad["route"] += [r["frame"] for r, m in zip(rows, miss) if not np.isfinite(m)]
    miss = np.array(miss)
    tarp_centre = np.array(report["door"]["centre"])
    ends = [t for t in track_xy[-3:] if t]
    end_miss = (
        float(np.linalg.norm(np.median(np.array(ends), axis=0) - tarp_centre)) if ends else None
    )
    # the things and the tarpaulin: read away from the planned vehicle, in the sampled frames
    pairs = stage_pairs(folder)
    shape = frames[0].shape[:2]
    reads: list[list[tuple[int, bool]]] = [[] for _ in pairs]
    for k in sampled:
        away = ~footprint_mask(planned[k], headings[k], size, 6.0, shape)
        for index, pair in enumerate(pairs):
            centre = np.array(
                (report["things"][index]["centre"] if index < 2 else report["door"]["centre"])
            )
            if index == 2:
                verdict = read_tarp(frames[k], pair, away)
            else:
                verdict = read_thing(frames[k], pair, centre, away, 0.5 * cell * HALF)
            if verdict is not None:
                reads[index].append((k, verdict))
    things = []
    for index, thing in enumerate(report["things"]):
        pick = report["pickup_frames"][index]
        before = [v for k, v in reads[index] if k < pick - 2]
        after = [v for k, v in reads[index] if k > pick + 2]
        things.append({
            "colour": thing["colour"], "cell": thing["cell"], "pickup_frame": pick,
            "present_before_share": round(float(np.mean(before)), 3) if before else None,
            "gone_after_share": round(1 - float(np.mean(after)), 3) if after else None,
            "judged_before": len(before), "judged_after": len(after),
        })  # fmt: skip
    for index in range(len(report["things"])):
        pick = report["pickup_frames"][index]
        bad["thing"] += [
            k for k, v in reads[index] if (k < pick - 2 and not v) or (k > pick + 2 and v)
        ]
    bad["tarpaulin"] += [k for k, v in reads[2] if not v]
    tarp = [v for _, v in reads[2]]
    tarp_end = [v for k, v in reads[2] if k >= count - 24]  # the last second: it must be there
    ratio = np.array(ratios) if ratios else np.array([0.0])
    result = {
        "item": item,
        "video": str(video.relative_to(restage.RUN))
        if restage.RUN in video.parents
        else str(video),
        "frames": len(frames), "frames_wanted": wanted, "sampled": len(sampled),
        "lost_frames": lost, "second_vehicle_frames": int(second),
        "stranger_frames": len(stranger),
        "miss_px_median": round(float(np.median(miss[np.isfinite(miss)])), 1)
        if np.isfinite(miss).any() else None,
        "miss_px_p95": round(float(np.percentile(miss[np.isfinite(miss)], 95)), 1)
        if np.isfinite(miss).any() else None,
        "within_half_corridor_share": round(float((miss <= MISS_CELLS * cell).mean()), 3),
        "over_maize_frames": int(maize),
        "area_ratio_min": round(float(ratio.min()), 2),
        "area_ratio_max": round(float(ratio.max()), 2),
        "area_ratio_median": round(float(np.median(ratio)), 2),
        "area_ratio_skipped_over_a_thing": skipped,
        "area_ratio_outside": int(((ratio < SIZE_BAND[0]) | (ratio > SIZE_BAND[1])).sum()),
        "end_miss_px": None if end_miss is None else round(end_miss, 1),
        "things": things,
        "tarpaulin_kept_share": round(float(np.mean(tarp)), 3) if tarp else None,
        "tarpaulin_judged": len(tarp),
        "tarpaulin_end_kept": bool(tarp_end) and all(tarp_end),
        "area_ratio_outside_frames": [f for f in ratio_frames
                                      if not SIZE_BAND[0] <= f[1] <= SIZE_BAND[1]],
        "bad_frames": bad,
        "track": track_xy,
    }  # fmt: skip

    def share_ok(value: float | None, judged: int) -> bool:
        return judged >= JUDGED_LEAST and value is not None and value >= HITS

    failed = [
        name
        for name, ok in (
            ("length", len(frames) >= wanted - 2),
            ("lost", lost <= TOLERANCE),
            ("second", second <= TOLERANCE and len(stranger) <= TOLERANCE),
            ("route", result["within_half_corridor_share"] >= SEEN),
            ("maize", maize == 0),
            ("size", result["area_ratio_outside"] <= TOLERANCE),
            ("end", end_miss is not None and end_miss <= END_CELLS * cell),
            ("thing_before", all(share_ok(t["present_before_share"], t["judged_before"])
                                 for t in things)),
            ("thing_after", all(share_ok(t["gone_after_share"], t["judged_after"])
                                for t in things)),
            (
                "tarpaulin",
                share_ok(result["tarpaulin_kept_share"], len(tarp))
                and result["tarpaulin_end_kept"],
            ),
        )
        if not ok
    ]  # fmt: skip
    result["failed"] = failed
    result["route_kept"] = not failed
    (out or video.with_suffix(".check.json")).write_text(json.dumps(result, indent=1))
    return result


def check(item: str, name: str) -> dict:
    """Check ``draws/<name>.mp4`` of an item; writes ``draws/<name>.check.json``."""
    return check_video(item, restage.item_dir(item) / "draws" / f"{name}.mp4")


# ---- assembling a video part by part
COST = {"lost": 1, "second": 1, "route": 1, "maize": 4, "size": 1, "thing": 2, "tarpaulin": 1}


def part_cost(result: dict, low: int, high: int) -> int:
    """What went wrong in the sampled frames of ``[low, high)``, weighted."""
    return sum(
        COST[name] * sum(low <= k < high for k in frames)
        for name, frames in result["bad_frames"].items()
    )


def assemble(item: str, names: list[str], number: int) -> Path:
    """``draws/draw<number>.mp4`` from the best part (between the composite's cuts) of each video.

    Every part of a part-by-part draw is its own Omni request, so parts of different draws can be
    joined (a still moment, a stop, separates them). A part is scored from each video's check (what
    went wrong in its sampled frames, ``COST``); the video with the least wrong takes the part, the
    first named on a tie.
    """
    folder = restage.item_dir(item)
    report = json.loads((build.design_dir(item) / "composite.json").read_text())
    edges = [0, *report["cuts"], report["frames"]]
    checks = {n: json.loads((folder / "draws" / f"{n}.check.json").read_text()) for n in names}
    chosen = []
    for j in range(len(edges) - 1):
        costs = {n: part_cost(checks[n], edges[j], edges[j + 1]) for n in names}
        best = min(names, key=lambda n: costs[n])
        chosen.append({"part": j, "frames": [edges[j], edges[j + 1]], "from": best, "costs": costs})
    clips: list[list[np.ndarray]] = [[] for _ in chosen]
    for name in sorted({c["from"] for c in chosen}):
        capture = cv2.VideoCapture(str(folder / "draws" / f"{name}.mp4"))
        k = 0
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            if frame.shape[1] != restage.SIZE[0]:
                frame = cv2.resize(frame, restage.SIZE)
            for j, part in enumerate(chosen):
                if part["from"] == name and part["frames"][0] <= k < part["frames"][1]:
                    clips[j].append(frame)
            k += 1
        capture.release()
    joined = restage.join_parts(clips, report["cuts"])
    out = folder / "draws" / f"draw{number}.mp4"
    restage.prepare.write_video(joined, out, restage.FPS)
    origin = json.loads((folder / "draws" / f"{names[0].split('.')[0]}.json").read_text())
    record = {"item": item, "draw": number, "kind": "restage:composite-edit, best parts (g47)",
              "text": origin["text"], "started": origin["started"], "status": "ok",
              "parts_from": chosen, "errors": []}  # fmt: skip
    (folder / "draws" / f"draw{number}.json").write_text(json.dumps(record, indent=1))
    return out


# ---- the self-test
def wrong_videos(item: str) -> dict[str, list[np.ndarray]]:
    """Five deliberately wrong videos made from the composite's own parts."""
    folder = build.design_dir(item)
    sample = item.split("/")[1]
    report = json.loads((folder / "composite.json").read_text())
    task = build.read(sample)
    base = cv2.imread(str(folder / "scene_base.png"))
    alpha = cv2.imread(str(folder / "corridor.png"), cv2.IMREAD_GRAYSCALE).astype(np.float32) / 255
    made = build.scenes(sample, task, base, alpha)
    states = build.vehicle_states(made["sprites"], task, made["gain"])
    run = {"centres": np.array(report["centres"]), "heading": np.array(report["headings"]),
           "frames": report["frames"]}  # fmt: skip
    picks, sun = report["pickup_frames"], build.SUN[sample][0]
    stages = made["stages"]
    videos: dict[str, list[np.ndarray]] = {}
    # 1. a route through a wall: the planned timing, but the vehicle goes straight from the start
    #    cell to the door cell
    steps = np.linalg.norm(np.diff(run["centres"], axis=0, prepend=run["centres"][:1]), axis=1)
    along = np.cumsum(steps) / max(float(steps.sum()), 1.0)
    straight = (
        run["centres"][0][None] * (1 - along[:, None]) + run["centres"][-1][None] * along[:, None]
    )
    wrong = dict(run, centres=straight)
    videos["wrong_route"] = build.render(stages, states, wrong, picks, sun)

    # 2. a vehicle 1.5 times larger
    def grown(state: dict) -> dict:
        h, w = state["alpha"].shape
        size = (int(round(w * 1.5)), int(round(h * 1.5)))
        return {
            "bgr": cv2.resize(state["bgr"], size, interpolation=cv2.INTER_LINEAR),
            "alpha": cv2.resize(state["alpha"], size, interpolation=cv2.INTER_LINEAR),
        }

    videos["large"] = build.render(stages, [grown(s) for s in states], run, picks, sun)
    # 3. a second vehicle parked on a corridor cell the route never uses
    used = {tuple(c) for c in report["route_cells"]}
    free = [(r, c) for r in range(build.CELLS) for c in range(build.CELLS)
            if not task["walls"][r, c] and (r, c) not in used]  # fmt: skip

    def lonely(rc: tuple[int, int]) -> float:
        return min(float(np.linalg.norm(np.array(rc) - np.array(u))) for u in used)

    if free:  # the free corridor cell farthest from the route
        twin_cell = max(free, key=lonely)
    else:  # every corridor cell is used: park it in the middle of the route
        twin_cell = tuple(report["route_cells"][len(report["route_cells"]) // 2])
    twin = build.centre_of(twin_cell)
    with_twin = []
    for stage in stages:
        bgr, mask = build.restage.placed(states[0], (twin[0], twin[1]), 20.0, 1.0, stage.shape)
        frame = restage.shadow(stage.astype(np.float32), mask, (0, 0), 3.0, 0.28)
        with_twin.append(np.clip(restage.over(frame, bgr, mask), 0, 255).astype(np.uint8))
    videos["second_vehicle"] = build.render(with_twin, states, run, picks, sun)
    # 4. and 5. the first thing is never collected / comes back after it was
    centre = np.array(report["things"][0]["centre"])
    box = (
        slice(int(centre[1] - 30), int(centre[1] + 30)),
        slice(int(centre[0] - 30), int(centre[0] + 30)),
    )
    present = np.abs(stages[0].astype(np.int16) - stages[1].astype(np.int16)).sum(axis=2) > 40
    patch = np.zeros(present.shape, bool)
    patch[box] = present[box]
    patch = cv2.dilate(patch.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    comeback = picks[0] + (run["frames"] - picks[0]) // 3
    for name, begin in (("never_collected", picks[0]), ("comes_back", comeback)):
        frames = build.render(stages, states, run, picks, sun)
        for k in range(begin, len(frames)):
            away = np.linalg.norm(run["centres"][k] - centre) > 1.2 * build.CELL
            if away:
                frames[k][patch] = stages[0][patch]
        videos[name] = frames
    return videos


def selftest(item: str) -> dict[str, dict]:
    """The composite must pass; each wrong video must fail."""
    folder = restage.item_dir(item) / "calibration"
    folder.mkdir(exist_ok=True)
    results = {"composite": check_video(item, build.design_dir(item) / "composite.mp4",
                                        folder / "composite.check.json")}  # fmt: skip
    for name, frames in wrong_videos(item).items():
        video = folder / f"{name}.mp4"
        restage.prepare.write_video(frames, video, restage.FPS)
        results[name] = check_video(item, video, folder / f"{name}.check.json")
    return results


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "assemble":  # assemble ITEM NUMBER NAME [NAME ...]
        assemble(sys.argv[2], sys.argv[4:], int(sys.argv[3]))
    elif mode == "selftest":
        for item_name in sys.argv[2:]:
            for key, r in selftest(item_name).items():
                expect = key == "composite"
                verdict = "OK" if r["route_kept"] == expect else "SELFTEST WRONG"
                print(item_name, key, "route_kept", r["route_kept"], verdict, r["failed"])
    else:
        for name in sys.argv[2:]:
            r = check(mode, name)
            skip = ("track", "failed", "things", "item", "video")
            things = [(t["colour"], t["present_before_share"], t["gone_after_share"])
                      for t in r["things"]]  # fmt: skip
            print(mode, name, "route_kept", r["route_kept"], "failed", r["failed"],
                  {k: v for k, v in r.items() if k not in skip}, things)  # fmt: skip
