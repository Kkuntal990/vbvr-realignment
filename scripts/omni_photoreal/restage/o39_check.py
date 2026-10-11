"""O-39 car videos checked against their composites: the track, one car, the maze unchanged."""

from __future__ import annotations

import json
import sys

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

MISS_PX = 20.0  # the car may sit this far from the composite's car
STILL_DE = 30.0  # mean colour change of the scene away from the car that counts as a change


def blue(frame: np.ndarray) -> np.ndarray:
    """Pixels of the blue car body."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    return cv2.inRange(hsv, (98, 110, 90), (125, 255, 255))


def check(item: str, draw: int) -> dict:
    """Track the car of ``draws/draw<k>.mp4`` and compare with ``design/composite.json``."""
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    wanted = np.array(report["centres"])
    capture = cv2.VideoCapture(str(folder / "draws" / f"draw{draw}.mp4"))
    source = cv2.VideoCapture(str(folder / "design" / "composite.mp4"))
    misses, lost, extra, changed, track, sizes = [], 0, 0, [], [], []
    index = 0
    while True:
        ok, frame = capture.read()
        ok2, original = source.read()
        if not ok or not ok2 or index >= len(wanted):
            break
        if frame.shape != original.shape:
            frame = cv2.resize(frame, (original.shape[1], original.shape[0]))
        x, y = wanted[index].astype(int)
        scenery = cv2.dilate(blue(original), np.ones((25, 25), np.uint8))
        scenery[max(y - 45, 0) : y + 45, max(x - 45, 0) : x + 45] = 0  # blue that is not the car

        def cars(image: np.ndarray) -> list[tuple[int, np.ndarray]]:
            # closing joins the bonnet and the boot across the white roof
            mask = cv2.morphologyEx(blue(image), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
            mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
            mask[scenery > 0] = 0
            count, _, stats, centres = cv2.connectedComponentsWithStats(mask, 8)
            return [(int(stats[k, cv2.CC_STAT_AREA]), centres[k]) for k in range(1, count)
                    if stats[k, cv2.CC_STAT_AREA] >= 25]  # fmt: skip

        blobs = cars(frame)
        reference = cars(original)
        # the same tracker on the composite gives where it sees the composite's car
        target = (min(reference, key=lambda blob: np.linalg.norm(blob[1] - wanted[index]))[1]
                  if reference else wanted[index])  # fmt: skip
        if not blobs:
            lost += 1
            track.append(None)
        else:
            nearest = min(blobs, key=lambda blob: np.linalg.norm(blob[1] - target))
            misses.append(float(np.linalg.norm(nearest[1] - target)))
            track.append([round(float(v), 1) for v in nearest[1]])
            if reference:
                sizes.append(nearest[0] / max(r[0] for r in reference))
            far = [b for b in blobs if np.linalg.norm(b[1] - target) > 45 and b[0] >= 60]
            extra += bool(far)
        away = np.ones(frame.shape[:2], bool)
        away[max(y - 50, 0) : y + 50, max(x - 50, 0) : x + 50] = False
        difference = np.abs(frame.astype(np.float32) - original.astype(np.float32)).sum(axis=2)
        changed.append(float((difference[away] > STILL_DE * 3).mean()))
        index += 1
    misses_array = np.array(misses) if misses else np.array([np.inf])
    result = {
        "item": item,
        "draw": draw,
        "frames": index,
        "frames_wanted": len(wanted),
        "car_lost_frames": lost,
        "second_blue_object_frames": extra,
        "miss_px_median": round(float(np.median(misses_array)), 1),
        "miss_px_p95": round(float(np.percentile(misses_array, 95)), 1),
        "miss_px_max": round(float(misses_array.max()), 1),
        "end_miss_px": round(misses[-1], 1) if track and track[-1] else None,
        "car_area_ratio_median": round(float(np.median(sizes)), 2) if sizes else None,
        "scene_changed_share_max": round(max(changed), 4),
        "scene_changed_share_median": round(float(np.median(changed)), 4),
        "track": track,
    }
    size = result["car_area_ratio_median"] or 0.0
    result["route_kept"] = bool(
        lost <= 3 and extra <= 2 and result["miss_px_p95"] <= MISS_PX and 0.6 <= size <= 1.6
        and index >= len(wanted) - 2
    )  # fmt: skip
    (folder / "draws" / f"draw{draw}.check.json").write_text(json.dumps(result, indent=1))
    return result


if __name__ == "__main__":
    for name in sys.argv[2:]:
        r = check(name, int(sys.argv[1]))
        print({k: v for k, v in r.items() if k != "track"})
