"""O-64 arm videos checked against their composites: every container stays where the arm puts it.

For each container, inside its own footprint at the place the composite plans for it (frame by
frame, the part under the arm left out), the Omni video must look like the composite and not like
the bare table (a container that moved, vanished or was swapped fails), the container must be the
composite's own container in the first frame, and no container-sized change may appear anywhere
else on the table.

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o64_check.py \
        <draw> O-64/00000 ...
"""

from __future__ import annotations

import json
import sys

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

STEP = 3  # every third frame is checked, and the last
BLUR = 1.5  # px, both videos: texture is redrawn by Omni, colour and place are not
MATCH_DIFF = 26.0  # mean colour distance (0-255, per channel) inside a footprint that still counts
MATCH_RATIO = 0.55  # ... and it must be this much nearer the composite than the bare table
MATCH_CORRELATION = 0.5  # ... or (a silver tin on a pale table) share its pattern, by correlation
FRAME_SHARE = 0.9  # share of the checked frames each container must match in
SAME_CORRELATION = 0.6  # grey-level correlation in the first frame (same container)
SAME_DIFF = 14.0  # ... or a colour distance this small (a plain tin has no texture)
EXTRA_LEVEL = 55.0  # mean colour distance that marks a pixel as changed away from the plan
EXTRA_AREA = 0.45  # a changed blob this share of the smallest container is a stray container
EXTRA_FRAMES = 2  # ... in this many checked frames


def read(path: str) -> list[np.ndarray]:
    """All frames of a video at the composite's size."""
    capture = cv2.VideoCapture(path)
    frames = []
    while True:
        ok, frame = capture.read()
        if not ok:
            return frames
        frames.append(
            cv2.resize(frame, restage.SIZE) if frame.shape[1] != restage.SIZE[0] else frame
        )


def footprint_mask(small: np.ndarray, centre: list[float], shape: tuple) -> np.ndarray:
    """A container's footprint (a small 0-255 image) pasted at ``centre`` on a full-frame mask."""
    full = np.zeros(shape[:2], bool)
    h, w = small.shape
    x, y = int(round(centre[0] - w / 2)), int(round(centre[1] - h / 2))
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, shape[1]), min(y + h, shape[0])
    if x1 > x0 and y1 > y0:
        full[y0:y1, x0:x1] = small[y0 - y : y1 - y, x0 - x : x1 - x] > 127
    return full


def arm_cover(shape: tuple, base, elbow, head, arm: dict, grow: float) -> np.ndarray:
    """Pixels the arm covers, grown by ``grow`` px (both links, the caps, the base plate)."""
    mask = np.zeros(shape[:2], np.uint8)

    def point(p) -> tuple[int, int]:
        return int(round(p[0])), int(round(p[1]))

    for a, b, width in ((base, elbow, arm["w1"]), (elbow, head, arm["w2"])):
        cv2.line(mask, point(a), point(b), 1, int(round(width + 2 * grow)))
        cv2.circle(mask, point(b), int(round(width / 2 + grow)), 1, -1)
    cv2.circle(mask, point(base), int(round(arm["plate_r"] + grow)), 1, -1)
    cv2.circle(mask, point(elbow), int(round(arm["elbow_r"] + grow)), 1, -1)
    cv2.circle(mask, point(head), int(round(arm["cup_r"] + grow)), 1, -1)
    return mask > 0


def distance(a: np.ndarray, b: np.ndarray, mask: np.ndarray) -> float:
    """Mean per-channel colour distance (0-255) between two blurred frames inside ``mask``."""
    return float(np.abs(a[mask] - b[mask]).mean()) if mask.any() else float("nan")


def check(item: str, draw: int) -> dict:
    """Measure ``draws/draw<k>.mp4`` against ``design/composite.json`` and its composite."""
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    video = read(str(folder / "draws" / f"draw{draw}.mp4"))
    original = read(str(folder / "design" / "composite.mp4"))
    bare = cv2.imread(str(folder / "design" / "plate.png"))
    shape = original[0].shape
    count = min(len(video), len(original))
    arm = report["arm"]
    base = report["base"]
    steps = sorted({*range(0, count, STEP), count - 1})
    kernel = np.ones((9, 9), np.uint8)
    smallest = min(c["size"][0] * c["size"][1] for c in report["containers"])
    footprints = [
        cv2.erode(cv2.imread(str(folder / "design" / c["footprint"]), cv2.IMREAD_GRAYSCALE),
                  np.ones((7, 7), np.uint8))
        for c in report["containers"]
    ]  # fmt: skip
    soft = lambda f: cv2.GaussianBlur(f.astype(np.float32), (0, 0), BLUR)  # noqa: E731
    bare_soft = soft(bare)
    per_container = [
        {"container": c["container"], "outline": c["outline"], "frames": 0, "ok_flags": [],
         "diff": [], "ratio": [], "pattern": []}
        for c in report["containers"]
    ]  # fmt: skip
    stray_frames, stray_worst, drift, arm_diff = 0, 0.0, [], []
    for k in steps:
        a, b = soft(video[k]), soft(original[k])
        covered = arm_cover(shape, base, report["elbows"][k], report["heads"][k], arm, 6.0)
        arm_only = arm_cover(shape, base, report["elbows"][k], report["heads"][k], arm, -4.0)
        arm_diff.append(distance(a, b, arm_only))
        planned = np.zeros(shape[:2], bool)
        for index, c in enumerate(report["containers"]):
            place = footprint_mask(footprints[index], c["centres"][k], shape)
            planned |= cv2.dilate(place.astype(np.uint8), kernel, iterations=2) > 0
            own = place & ~covered  # the part of the container the gripper and links leave open
            if own.sum() < 0.25 * (footprints[index] > 127).sum():
                continue  # nearly all under the arm in this frame
            d_video, d_bare = distance(a, b, own), distance(a, bare_soft, own)
            ratio = d_video / max(d_bare, 1e-3)
            grey_a, grey_b = a[own].mean(axis=1), b[own].mean(axis=1)
            pattern = float(np.corrcoef(grey_a, grey_b)[0, 1]) if grey_b.std() > 1.0 else 0.0
            row = per_container[index]
            row["frames"] += 1
            row["ok_flags"].append(
                bool(
                    d_video <= MATCH_DIFF and (ratio <= MATCH_RATIO or pattern >= MATCH_CORRELATION)
                )
            )
            row["diff"].append(d_video)
            row["ratio"].append(ratio)
            row["pattern"].append(pattern)
        # nothing container-sized changed elsewhere (away from every planned place and the arm)
        away = ~planned & ~cv2.dilate(covered.astype(np.uint8), kernel, iterations=3).astype(bool)
        changed = (np.abs(a - b).mean(axis=2) > EXTRA_LEVEL) & away
        changed = cv2.morphologyEx(
            changed.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)
        )
        blobs = cv2.connectedComponentsWithStats(changed, 8)[2][1:, cv2.CC_STAT_AREA]
        worst = float(blobs.max() / smallest) if len(blobs) else 0.0
        stray_worst = max(stray_worst, worst)
        stray_frames += int(worst >= EXTRA_AREA)
        drift.append(float(np.abs(a - b)[away].mean()))
    # the same container as in the composite's first frame (texture, or colour for a plain tin)
    first_a, first_b = video[0].astype(np.float32), original[0].astype(np.float32)
    grey_a = cv2.cvtColor(video[0], cv2.COLOR_BGR2GRAY).astype(np.float32)
    grey_b = cv2.cvtColor(original[0], cv2.COLOR_BGR2GRAY).astype(np.float32)
    for index, c in enumerate(report["containers"]):
        own = footprint_mask(footprints[index], c["start"], shape)
        own &= ~arm_cover(shape, base, report["elbows"][0], report["heads"][0], arm, 6.0)
        correlation = float(np.corrcoef(grey_a[own], grey_b[own])[0, 1]) if own.sum() > 20 else 0.0
        apart = distance(first_a, first_b, own)
        row = per_container[index]
        row["start_correlation"] = round(correlation, 3)
        row["start_colour_apart"] = round(apart, 1)
        row["same_part"] = bool(correlation > SAME_CORRELATION or apart < SAME_DIFF)
    for row in per_container:
        row["share_ok"] = round(sum(row["ok_flags"]) / max(row["frames"], 1), 2)
        row["end_ok"] = bool(row["ok_flags"] and row["ok_flags"][-1])
        row["pattern_median"] = (
            round(float(np.median(row["pattern"])), 2) if row["pattern"] else None
        )
        row["diff_median"] = round(float(np.median(row["diff"])), 1) if row["diff"] else None
        row["diff_max"] = round(float(max(row["diff"])), 1) if row["diff"] else None
        row["ratio_median"] = round(float(np.median(row["ratio"])), 2) if row["ratio"] else None
        row["ratio_max"] = round(float(max(row["ratio"])), 2) if row["ratio"] else None
        del row["diff"], row["ratio"], row["pattern"], row["ok_flags"]
        row["ok"] = bool(row["share_ok"] >= FRAME_SHARE and row["end_ok"] and row["same_part"])
    result = {
        "item": item,
        "draw": draw,
        "frames": len(video),
        "frames_wanted": len(original),
        "containers": per_container,
        "stray_blob_frames": stray_frames,
        "stray_blob_worst_share": round(stray_worst, 2),
        "away_change_median": round(float(np.median(drift)), 1),
        "arm_diff_median": round(float(np.nanmedian(arm_diff)), 1),  # where the composite's arm is
        "arm_diff_end": round(float(arm_diff[-1]), 1),
    }
    result["places_kept"] = bool(
        all(row["ok"] for row in per_container)
        and stray_frames < EXTRA_FRAMES
        and len(video) >= len(original) - 2
    )
    (folder / "draws" / f"draw{draw}.check.json").write_text(json.dumps(result, indent=1))
    return result


if __name__ == "__main__":
    for name in sys.argv[2:]:
        r = check(name, int(sys.argv[1]))
        print(r["item"], "draw", r["draw"], "frames", r["frames"], "kept", r["places_kept"],
              "stray frames", r["stray_blob_frames"], "worst", r["stray_blob_worst_share"],
              "away change", r["away_change_median"])  # fmt: skip
        for row in r["containers"]:
            print("   ", {k: v for k, v in row.items() if k not in ("frames",)})
