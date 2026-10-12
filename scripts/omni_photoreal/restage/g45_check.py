"""G-45 car videos checked against their composites: one car on its route, the parcels, the bays.

The car of ``draws/draw<k>.mp4`` is found as what moves (differs from the draw's own temporal
median), so streets, rooftops and paint of any colour cannot be mistaken for it, and neither can
scenery Omni re-lit or re-drew in place; the composite's car is found against the car-less scene,
and the draw's car is compared with it. Besides the track the check reads the paint: the named
parcel must be there before the pick-up and gone after it, the other parcels and every bay must
stay, and the scenery away from the car must not change.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g45_check.py 1 G-45/00000
"""

from __future__ import annotations

import json
import sys

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

HALF = 0.5  # the track is found at half the frame's size
CAR_DE = 120.0  # summed colour difference (3 channels, 0-255 each) from the scene that is "car"
SCENE_DE = 90.0  # ... that counts as a change of the scenery away from the car
GAIN_WINDOW = 31  # half-size pixels: the window over which a change of tone counts as local
HITS = 0.9  # share of the frames a parcel or bay must be (or not be) seen in
MARGIN = 12  # frames either side of the pick-up that leave the parcel's presence unjudged
# OpenCV hue ranges (0-180) of the paints, with the saturation and value they must exceed.
PAINT = {
    "red": (((0, 9), (170, 180)), 140, 90),
    "blue": (((95, 125),), 140, 90),
    "yellow": (((18, 34),), 140, 110),
}


def paint(frame: np.ndarray, colour: str) -> np.ndarray:
    """Pixels of a frame that have the paint ``colour`` (bool mask)."""
    ranges, sat, val = PAINT[colour]
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    inside = np.zeros(frame.shape[:2], bool)
    for low, high in ranges:
        inside |= (hsv[..., 0] >= low) & (hsv[..., 0] <= high)
    return inside & (hsv[..., 1] >= sat) & (hsv[..., 2] >= val)


def share(mask: np.ndarray, centre: list[float], half: float) -> float:
    """Share of the pixels of a square window around ``centre`` that are set in ``mask``."""
    x, y = int(round(centre[0])), int(round(centre[1]))
    window = mask[
        max(y - int(half), 0) : y + int(half) + 1, max(x - int(half), 0) : x + int(half) + 1
    ]
    return float(window.mean()) if window.size else 0.0


def shrink(image: np.ndarray) -> np.ndarray:
    """A frame at ``HALF`` of its size, float."""
    size = (int(image.shape[1] * HALF), int(image.shape[0] * HALF))
    return cv2.resize(image, size, interpolation=cv2.INTER_AREA).astype(np.float32)


def tone_matched(small: np.ndarray, base: np.ndarray) -> np.ndarray:
    """``small`` with its local tone put back to the scene's.

    Omni re-lights what it polishes (the pale streets of one photograph came back dark asphalt).
    The gain of each pixel is the median over a window of the ratio to the scene, so a change that
    covers the window is taken out while the car, smaller than half the window, is not.
    """
    ratio = np.clip((small + 8) / (base + 8) * 64, 0, 255).astype(np.uint8)
    gain = np.maximum(cv2.medianBlur(ratio, GAIN_WINDOW).astype(np.float32) / 64, 0.2)
    return (small + 8) / gain - 8


def delta(small: np.ndarray, base: np.ndarray, blur: float) -> np.ndarray:
    """Summed absolute colour difference of two half-size frames, each blurred by ``blur``."""
    small, base = (cv2.GaussianBlur(a, (0, 0), blur) for a in (small, base))
    return np.abs(small - base).sum(axis=2)


def cars(diff: np.ndarray, floor: float) -> list[tuple[float, np.ndarray]]:
    """(area, centre) in full-frame pixels of every car-sized patch that differs from the scene."""
    mask = (diff > CAR_DE).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    count, _, stats, centres = cv2.connectedComponentsWithStats(mask, 8)
    return [
        (float(stats[k, cv2.CC_STAT_AREA]) / HALF**2, centres[k] / HALF)
        for k in range(1, count)
        if stats[k, cv2.CC_STAT_AREA] / HALF**2 >= floor
    ]


def blank(diff: np.ndarray, centre: np.ndarray, radius: float) -> None:
    """Zero a disc of a half-size difference map around a full-frame ``centre``."""
    cv2.circle(diff, (int(centre[0] * HALF), int(centre[1] * HALF)), int(radius * HALF), 0.0, -1)


def check(item: str, draw: int) -> dict:
    """Track the car of ``draws/draw<k>.mp4`` and compare with ``design/composite.json``.

    The draw's car is what differs from the draw's own temporal median (its static background, so
    anything Omni re-rendered in place is not a car); the composite's car is what differs from
    the scene. Parcels are left out of both until the car is next to them: one that is picked up
    changes the picture without being a car.
    """
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    wanted = np.array(report["centres"])
    cell, pickup = report["cell_px"], report["pickup_frame"]
    car_area = report["car_px"][0] * report["car_px"][1] * 0.75
    scene = cv2.imread(str(folder / "design" / "scene.png"))
    collected = cv2.imread(str(folder / "design" / "scene_collected.png"))
    small_scene, small_collected = shrink(scene), shrink(collected)
    parcels, bays = report["parcels"], report["bays"]
    named = next(p for p in parcels if p["named"])
    capture = cv2.VideoCapture(str(folder / "draws" / f"draw{draw}.mp4"))
    rows: dict[str, list] = {key: [] for key in ("miss", "size", "far", "change", "track")}
    seen: dict[str, list[tuple[int, bool]]] = {}  # paint patches: (frame, present) per object
    reference = {  # share of each patch that is paint in the scene
        ("p", p["colour"]): share(paint(scene, p["colour"]), p["centre"], 0.28 * cell)
        for p in parcels
    }
    reference.update({("b", b["colour"]): share(paint(scene, b["colour"]), b["centre"], 0.6 * cell)
                      for b in bays})  # fmt: skip
    stack: list[np.ndarray] = []
    while len(stack) < len(wanted):  # pass one: the paint, the scenery, and the frames at half size
        ok, frame = capture.read()
        if not ok:
            break
        if frame.shape[:2] != scene.shape[:2]:
            frame = cv2.resize(frame, (scene.shape[1], scene.shape[0]))
        index = len(stack)
        small = shrink(frame)
        stack.append(small.astype(np.uint8))
        fixed = tone_matched(small, small_scene)
        away = np.ones(small.shape[:2], bool)
        x, y = (wanted[index] * HALF).astype(int)
        radius = int(1.5 * cell * HALF)
        away[max(y - radius, 0) : y + radius, max(x - radius, 0) : x + radius] = False
        loose = np.minimum(delta(fixed, small_scene, 3.0), delta(fixed, small_collected, 3.0))
        rows["change"].append(float((loose[away] > SCENE_DE).mean()))
        for kind, things, half in (("p", parcels, 0.28), ("b", bays, 0.6)):
            for thing in things:
                over = np.linalg.norm(wanted[index] - np.array(thing["centre"])) < 1.2 * cell
                if over and not (kind == "b" and index >= len(wanted) - 12):
                    continue  # the car is on it: leave this frame out (a bay's outline stays seen)
                now = share(paint(frame, thing["colour"]), thing["centre"], half * cell)
                ratio = now / max(reference[(kind, thing["colour"])], 1e-6)
                seen.setdefault(f"{kind}:{thing['colour']}", []).append((index, ratio >= 0.5))
    index = len(stack)
    background = np.median(np.stack(stack), axis=0).astype(np.float32) if stack else None
    source = cv2.VideoCapture(str(folder / "design" / "composite.mp4"))
    lost = 0
    for k in range(index):  # pass two: the car
        ok, original = source.read()
        flat = shrink(original)
        planned_map = np.minimum(delta(flat, small_scene, 1.5), delta(flat, small_collected, 1.5))
        found_map = delta(stack[k].astype(np.float32), background, 1.5)
        for image in (planned_map, found_map):
            for p in parcels:  # a parcel that is picked up (or put back) is not a car
                if np.linalg.norm(wanted[k] - np.array(p["centre"])) > 1.3 * cell:
                    blank(image, np.array(p["centre"]), 0.45 * cell)
        found, planned = cars(found_map, 0.35 * car_area), cars(planned_map, 0.35 * car_area)
        target = (min(planned, key=lambda b: np.linalg.norm(b[1] - wanted[k]))
                  if planned else (car_area, wanted[k]))  # fmt: skip
        near = [b for b in found if np.linalg.norm(b[1] - target[1]) <= 1.2 * cell]
        if not near:
            lost += 1
            rows["track"].append(None)
        else:
            best = max(near, key=lambda b: b[0])
            rows["miss"].append(float(np.linalg.norm(best[1] - target[1])))
            rows["size"].append(best[0] / target[0])
            rows["track"].append([round(float(v), 1) for v in best[1]])
        others = [b for b in found if np.linalg.norm(b[1] - target[1]) > 1.2 * cell]
        rows["far"].append(any(b[0] >= 0.5 * car_area for b in others))

    def kept(key: str, frames: range | None = None) -> float:
        marks = [p for i, p in seen.get(key, []) if frames is None or i in frames]
        return float(np.mean(marks)) if marks else 0.0

    miss = np.array(rows["miss"]) if rows["miss"] else np.array([np.inf])
    last = len(wanted)
    result = {
        "item": item,
        "draw": draw,
        "frames": index,
        "frames_wanted": last,
        "car_lost_frames": lost,
        "second_car_frames": int(sum(rows["far"])),
        "miss_px_median": round(float(np.median(miss)), 1),
        "miss_px_p95": round(float(np.percentile(miss, 95)), 1),
        "miss_px_max": round(float(miss.max()), 1),
        "within_half_street_share": round(float((miss <= 0.5 * cell).sum() / max(index, 1)), 3),
        "end_miss_px": round(float(rows["miss"][-1]), 1)
        if rows["track"] and rows["track"][-1]
        else None,
        "car_area_ratio_median": round(float(np.median(rows["size"])), 2) if rows["size"] else None,
        "named_parcel_before_share": round(
            kept(f"p:{named['colour']}", range(0, pickup - MARGIN)), 3
        ),
        "named_parcel_gone_share": round(
            1 - kept(f"p:{named['colour']}", range(pickup + MARGIN, last)), 3
        ),
        "other_parcels_kept_share": round(
            min([kept(f"p:{p['colour']}") for p in parcels if not p["named"]] or [1.0]), 3
        ),
        "bays_kept_share": round(min(kept(f"b:{b['colour']}") for b in bays), 3),
        "bays_kept_at_end_share": round(
            min(kept(f"b:{b['colour']}", range(last - 12, last)) for b in bays), 3
        ),
        "scene_changed_share_median": round(float(np.median(rows["change"])), 4),
        "scene_changed_share_max": round(max(rows["change"]), 4),
        "track": rows["track"],
    }
    size = result["car_area_ratio_median"] or 0.0
    failed = [
        name
        for name, ok in (
            ("length", index >= last - 2),
            ("lost", lost <= 3),
            ("second_car", result["second_car_frames"] <= 3),
            ("route", result["within_half_street_share"] >= 0.95),
            ("size", 0.6 <= size <= 1.6),
            ("parcel_before", result["named_parcel_before_share"] >= HITS),
            ("parcel_gone", result["named_parcel_gone_share"] >= HITS),
            ("other_parcels", result["other_parcels_kept_share"] >= HITS),
            (
                "bays",
                result["bays_kept_share"] >= HITS and result["bays_kept_at_end_share"] >= HITS,
            ),
            ("scene", result["scene_changed_share_median"] <= 0.1),
        )
        if not ok
    ]
    result["failed"] = failed
    result["route_kept"] = not failed
    (folder / "draws" / f"draw{draw}.check.json").write_text(json.dumps(result, indent=1))
    return result


if __name__ == "__main__":
    for name in sys.argv[2:]:
        r = check(name, int(sys.argv[1]))
        print({k: v for k, v in r.items() if k != "track"})
