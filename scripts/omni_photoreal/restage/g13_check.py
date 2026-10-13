"""G-13 forklift videos checked against their composites: one forklift on its route, the bays kept.

The forklift of ``draws/<name>.mp4`` is found frame by frame as what differs from the empty scene
(``design/scene.png``, its tone put back to the scene's wherever Omni re-lit the floor) and is
yellow: a car-sized patch whose pieces are merged (on a yellow bay the forklift's yellow body
cancels against the paint and only its dark parts differ), kept when yellow makes up enough of
the merged region. The same tracker runs on the composite, so where the draw's forklift is, and
how large, is compared with what the tracker sees in the composite, not with the planned centre
(which the end of the route must still match). Besides the track the check reads the paint: the
five bays (start green, end red, stations yellow) must keep their colour in their own cell in the
first, middle and last frames, away from the forklift's planned footprint, and nothing else of
forklift size may appear.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g13_check.py G-13/00000 \\
        draw1 draw1.still
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g13_check.py selftest G-13/00000
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import g13_forklift as builder  # noqa: E402

from think_gen.omni_photoreal import restage  # noqa: E402

HALF = 0.5  # the tracker works at half the frame's size
DIFF = 70.0  # summed colour difference (3 channels, 0-255 each) from the scene that is "forklift"
MERGE = 7  # half-size pixels: pieces of one forklift closer than this are one patch
MIN_AREA = 0.2  # a patch is a forklift at this share of the sprite's area (full-size pixels)
OTHER_AREA = 0.35  # ... and counts as a second forklift elsewhere at this share of the area
YELLOW_SHARE = 0.08  # share of a patch's merged region that must be forklift yellow
GAIN_WINDOW = 31  # half-size pixels: the window over which a change of tone counts as local
MISS_CELLS = 0.5  # the forklift may sit this far (cells) from where the composite has it
HITS = 0.95  # share of the frames that must be within MISS_CELLS
ONE_TOL = 0.02  # share of the frames in which the count of forklifts may differ from one
AREA_BAND = 0.25  # the median area may differ by this from the composite's
SIZE_LOW, SIZE_HIGH = 0.6, 1.6  # ... and no frame's area may leave this band (a grown forklift)
PAINT_KEPT = 0.6  # a bay keeps this share of the paint it has in the composite
EXTRA_FRAMES = 3  # frames in which another forklift-sized yellow thing may be seen


def yellow(frame: np.ndarray) -> np.ndarray:
    """Pixels of forklift yellow (a bool mask)."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    return (hsv[..., 0] >= 15) & (hsv[..., 0] <= 36) & (hsv[..., 1] >= 100) & (hsv[..., 2] >= 110)


def shrink(image: np.ndarray) -> np.ndarray:
    """A frame at ``HALF`` of its size, float."""
    size = (int(image.shape[1] * HALF), int(image.shape[0] * HALF))
    return cv2.resize(image, size, interpolation=cv2.INTER_AREA).astype(np.float32)


def tone_matched(small: np.ndarray, base: np.ndarray) -> np.ndarray:
    """``small`` with its local tone put back to the scene's (Omni re-lights what it polishes).

    The gain of each pixel is the median over a window of the ratio to the scene: a change that
    covers the window is taken out, the forklift (smaller than half of it) is not.
    """
    ratio = np.clip((small + 8) / (base + 8) * 64, 0, 255).astype(np.uint8)
    gain = np.maximum(cv2.medianBlur(ratio, GAIN_WINDOW).astype(np.float32) / 64, 0.2)
    return (small + 8) / gain - 8


def patches(
    frame: np.ndarray, scene_small: np.ndarray, area: float
) -> list[tuple[float, np.ndarray]]:
    """(area, centre) in full-size pixels of every forklift-sized yellow patch of a frame."""
    small = shrink(frame)
    fixed = tone_matched(small, scene_small)
    difference = np.abs(
        cv2.GaussianBlur(fixed, (0, 0), 1.5) - cv2.GaussianBlur(scene_small, (0, 0), 1.5)
    )
    mask = (difference.sum(axis=2) > DIFF).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    merged = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (MERGE, MERGE)))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(merged, 8)
    paint = yellow(
        cv2.resize(frame, (small.shape[1], small.shape[0]), interpolation=cv2.INTER_AREA)
    )
    found = []
    for k in range(1, count):
        inside = labels == k
        piece = inside & (mask > 0)
        size = float(piece.sum()) / HALF**2
        if size < MIN_AREA * area or paint[inside].mean() < YELLOW_SHARE:
            continue
        ys, xs = np.nonzero(piece)
        found.append((size, np.array([xs.mean(), ys.mean()]) / HALF))
    return found


def footprint(centre: list, heading: float, size: list[int], grow: float) -> np.ndarray:
    """The planned forklift's footprint (a rectangle, grown by ``grow`` px) as a full-size mask."""
    turn = np.radians(heading)
    along = np.array([np.cos(turn), np.sin(turn)]) * (size[0] / 2 + grow)
    across = np.array([-np.sin(turn), np.cos(turn)]) * (size[1] / 2 + grow)
    c = np.array(centre)
    box = np.array([c + along + across, c + along - across, c - along - across, c - along + across])
    mask = np.zeros((restage.SIZE[1], restage.SIZE[0]), np.uint8)
    cv2.fillPoly(mask, [np.round(box).astype(np.int32)], 1)
    return mask.astype(bool)


def bay_share(frame: np.ndarray, bay: dict, plan: dict, k: int, size: list[int]) -> float:
    """Share of a bay's cell window (minus the forklift's planned footprint) in its colour."""
    x, y = bay["centre"]
    half = int(bay["side_px"] / 2)
    window = np.zeros((restage.SIZE[1], restage.SIZE[0]), bool)
    window[int(y) - half : int(y) + half, int(x) - half : int(x) + half] = True
    window &= ~footprint(plan["centres"][k], plan["headings"][k], size, 8.0)
    if window.sum() < 0.15 * (2 * half) ** 2:
        return float("nan")
    return float(builder.paint_mask(frame, bay["colour"])[window].mean())


def load(video: Path, count: int | None = None) -> list[np.ndarray]:
    """The frames of a video at the run's size."""
    frames = restage.read_frames(video)
    return frames if count is None else frames[:count]


def judge(
    frames: list[np.ndarray], folder: Path, composite: list[np.ndarray] | None = None
) -> dict:
    """Track and judge the frames of one video against ``folder``'s composite and scene."""
    plan = json.loads((folder / "design" / "composite.json").read_text())
    scene = cv2.imread(str(folder / "design" / "scene.png"))
    scene_small = shrink(scene)
    reference = composite if composite is not None else load(folder / "design" / "composite.mp4")
    size, cell = plan["vehicle_px"], plan["grid"]["cell_px"]
    area = float(size[0] * size[1]) * 0.75
    wanted = np.array(plan["centres"])
    last = len(wanted)
    count = min(len(frames), last)
    track, ratios, per_frame, misses, counts, extra, lost = [], [], [], [], [], 0, 0
    seen = {}
    for k in range(count):
        mine = patches(frames[k], scene_small, area)
        theirs = patches(reference[k], scene_small, area)
        target = (
            min(theirs, key=lambda p: np.linalg.norm(p[1] - wanted[k]))
            if theirs
            else (area, wanted[k])
        )
        near = [p for p in mine if np.linalg.norm(p[1] - target[1]) <= 1.2 * cell]
        far = [p for p in mine if np.linalg.norm(p[1] - target[1]) > 1.2 * cell]
        counts.append(len(mine))
        extra += any(p[0] >= OTHER_AREA * area for p in far)
        if not near:
            lost += 1
            track.append(None)
            per_frame.append(None)
            misses.append(float("inf"))
        else:
            best = max(near, key=lambda p: p[0])
            track.append([round(float(v), 1) for v in best[1]])
            misses.append(float(np.linalg.norm(best[1] - target[1])))
            ratios.append(best[0] / max(target[0], 1.0))
            per_frame.append(round(ratios[-1], 3))
    # the paint: first, middle and last frame, away from the forklift's planned footprint
    plan_for = {"centres": plan["centres"], "headings": plan["headings"]}
    for name, k in (("first", 0), ("middle", count // 2), ("last", count - 1)):
        for bay in plan["bays"]:
            now = bay_share(frames[k], bay, plan_for, k, size)
            was = bay_share(reference[k], bay, plan_for, k, size)
            if not np.isnan(now) and not np.isnan(was) and was > 0.2:
                seen.setdefault(bay["name"], {})[name] = round(now / was, 3)
    miss = np.array(misses) if misses else np.array([np.inf])
    within = float((miss <= MISS_CELLS * cell).sum() / max(count, 1))
    end_miss = misses[-1] if misses else float("inf")
    end_planned = (
        float(np.linalg.norm(np.array(track[-1]) - wanted[-1])) if track and track[-1] else None
    )
    bays_min = min([v for per in seen.values() for v in per.values()] or [0.0])
    not_one = sum(c != 1 for c in counts)
    result = {
        "frames": count,
        "frames_wanted": last,
        "forklift_lost_frames": lost,
        "not_exactly_one_frames": int(not_one),
        "second_forklift_frames": int(extra),
        "within_half_cell_share": round(within, 3),
        "miss_px_median": round(float(np.median(miss[np.isfinite(miss)])), 1)
        if np.isfinite(miss).any()
        else None,
        "miss_px_p95": round(float(np.percentile(miss, 95)), 1)
        if np.isfinite(np.percentile(miss, 95))
        else None,
        "end_miss_px": round(end_miss, 1) if np.isfinite(end_miss) else None,
        "end_from_planned_px": round(end_planned, 1) if end_planned is not None else None,
        "area_ratio_median": round(float(np.median(ratios)), 3) if ratios else None,
        "area_ratio_p5": round(float(np.percentile(ratios, 5)), 3) if ratios else None,
        "area_ratio_p95": round(float(np.percentile(ratios, 95)), 3) if ratios else None,
        "size_off_frames": int(sum(not SIZE_LOW <= r <= SIZE_HIGH for r in ratios)),
        "area_ratio_frames": per_frame,
        "bays_kept": seen,
        "bays_kept_min": round(bays_min, 3),
        "track": track,
    }
    ratio = result["area_ratio_median"] or 0.0
    failed = [
        name
        for name, ok in (
            ("length", count >= last - 2),
            ("one_forklift", not_one <= ONE_TOL * count),
            ("lost", lost <= ONE_TOL * count),
            ("second_forklift", extra <= EXTRA_FRAMES),
            ("route", within >= HITS),
            ("end_on_red", end_planned is not None and end_planned <= MISS_CELLS * cell),
            ("size", 1 - AREA_BAND <= ratio <= 1 + AREA_BAND),
            ("size_frames", result["size_off_frames"] <= ONE_TOL * count),
            ("bays", bool(seen) and len(seen) == len(plan["bays"]) and bays_min >= PAINT_KEPT),
        )
        if not ok
    ]
    result["failed"] = failed
    result["route_kept"] = not failed
    return result


def check(item: str, name: str) -> dict:
    """Judge ``draws/<name>.mp4`` and write ``draws/<name>.check.json``."""
    folder = restage.item_dir(item)
    result = judge(load(folder / "draws" / f"{name}.mp4"), folder)
    result = {"item": item, "draw": name, **result}
    (folder / "draws" / f"{name}.check.json").write_text(json.dumps(result, indent=1))
    return result


def selftest(item: str) -> None:
    """The composite must pass; deliberately wrong videos built from it must fail."""
    folder = restage.item_dir(item)
    sample = item.split("/")[1]
    composite = load(folder / "design" / "composite.mp4")
    plan = json.loads((folder / "design" / "composite.json").read_text())
    scene = cv2.imread(str(folder / "design" / "scene.png"))
    sprite = builder.vehicle()
    centres, headings = np.array(plan["centres"]), np.array(plan["headings"])
    other = next(s for s in builder.SAMPLES if s != sample)
    wrong = builder.timeline(builder.read(other)["route"], builder.read(other)["stops"])
    n = len(composite)
    cases: dict[str, list[np.ndarray]] = {
        "composite (must pass)": composite,
        "route of another sample": builder.render(
            scene, sprite, wrong["centres"][:n], wrong["headings"][:n]
        ),
        "time reversed": composite[::-1],
        "delayed 0.6 s": [composite[0]] * 14 + composite[: n - 14],
        "no forklift": [scene] * n,
    }
    big = {
        k: cv2.resize(v, None, fx=1.5, fy=1.5, interpolation=cv2.INTER_AREA)
        for k, v in sprite.items()
    }
    cases["forklift 1.5x"] = builder.render(scene, big, centres, headings)
    second = builder.render(scene, sprite, np.array([builder.centre((0, 9))] * n), np.zeros(n))
    cases["a second forklift"] = [
        np.where((a != scene).any(axis=2, keepdims=True), a, b) for a, b in zip(second, composite)
    ]
    x, y = (int(v) for v in plan["bays"][2]["centre"])
    half = int(plan["bays"][2]["side_px"] / 2) + 3
    patched = []
    for frame in composite:
        frame = frame.copy()
        frame[y - half : y + half, x - half : x + half] = scene[
            y - half : y + half, x - 3 * half : x - half
        ]
        patched.append(frame)
    cases["station 1 painted over"] = patched
    swapped = []
    for frame in composite:
        frame = frame.copy()
        x0, y0 = (int(v) for v in plan["bays"][0]["centre"])
        patch = frame[y0 - half : y0 + half, x0 - half : x0 + half]
        frame[y0 - half : y0 + half, x0 - half : x0 + half] = patch[
            ..., [0, 2, 1]
        ]  # green becomes red
        swapped.append(frame)
    cases["start bay recoloured"] = swapped
    for label, frames in cases.items():
        r = judge(frames, folder, composite)
        print(
            f"{label:28s} route_kept={r['route_kept']!s:5s} failed={r['failed']} "
            f"within={r['within_half_cell_share']} area={r['area_ratio_median']} "
            f"not_one={r['not_exactly_one_frames']} bays_min={r['bays_kept_min']}"
        )


if __name__ == "__main__":
    if sys.argv[1] == "selftest":
        selftest(sys.argv[2])
    else:
        for name in sys.argv[2:]:
            r = check(sys.argv[1], name)
            print({k: v for k, v in r.items() if k != "track"})
