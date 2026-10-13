"""O-38/00002 scoop videos checked against their composite: which sweets are where.

Usage (from the worktree root; ``stem`` is a file in ``draws/`` without ``.mp4``)::

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o38_check.py draw1 draw20 \
        draw20.still

A video keeps the sweets when, at every still moment between two removals and at the end,

* each of the fifteen sweets' own region matches the composite: the seven that have been taken
  are gone (bare table) and the others are present in their own colour;
* the eight blue sweets match the composite in every sampled frame of the clip;
* nothing sweet-sized and sweet-coloured appears anywhere else, and nothing else changed
  (no tool or hand left in the picture) at the still moments.
"""

from __future__ import annotations

import json
import sys

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

ITEM = "O-38/00002"
DE_LIMIT = 22.0  # CIE76 distance between a region's mean colour in the video and the composite
DE_BLUE = 22.0
EVERY = 2  # frames between the samples of the blue sweets
STRAY_MIN = 250  # px: a coloured blob this large is sweet-sized
CHANGED_SUM = 110  # summed |difference| of the three channels that counts as changed
CHANGED_MAX = 2500  # px of such change away from the sweets, at a still moment
SWEET_HUES = ((21, 126), (140, 179))  # wood is 8 to 20, steel and paper are unsaturated


def lab_of(frame: np.ndarray) -> np.ndarray:
    """A BGR frame in CIE Lab, scaled so that a plain distance is CIE76."""
    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB).astype(np.float32)
    return lab * np.float32([100 / 255, 1, 1])


def sweet_coloured(frame: np.ndarray) -> np.ndarray:
    """Pixels of a vivid colour that is not wood's (a pink, teal, yellow or blue sweet)."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    hue = hsv[..., 0].astype(np.int16)
    in_range = np.zeros(hue.shape, bool)
    for lo, hi in SWEET_HUES:
        in_range |= (hue >= lo) & (hue < hi)
    return in_range & (hsv[..., 1] > 100) & (hsv[..., 2] > 60)


def region_masks(report: dict, folder) -> dict[int, np.ndarray]:
    """Each sweet's own pixels (eroded a little, away from its edge), by region label."""
    labels = cv2.imread(str(folder / "design" / report["regions"]), cv2.IMREAD_GRAYSCALE)
    masks = {}
    for entry in report["sweets"] + report["blue"]:
        label = entry["region_label"]
        mask = cv2.erode((labels == label).astype(np.uint8), np.ones((3, 3), np.uint8))
        masks[label] = mask > 0
    return masks


def means(frame: np.ndarray, masks: dict[int, np.ndarray]) -> dict[int, np.ndarray]:
    """Mean Lab colour of every region in a frame."""
    lab = lab_of(frame)
    return {label: lab[mask].mean(axis=0) for label, mask in masks.items()}


def check(item: str, stem: str) -> dict:
    """Compare ``draws/<stem>.mp4`` with the composite; write ``draws/<stem>.check.json``."""
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    masks = region_masks(report, folder)
    theirs = restage.read_frames(folder / "design" / "composite.mp4")
    mine = restage.read_frames(folder / "draws" / f"{stem}.mp4")
    count = min(len(mine), len(theirs))
    first_means, last_means = means(theirs[0], masks), means(theirs[-1], masks)
    # a limit for each removed sweet well inside the gap between "sweet there" and "bare table"
    limits = {}
    for s in report["sweets"]:
        label = s["region_label"]
        gap = float(np.linalg.norm(first_means[label] - last_means[label]))
        limits[label] = min(DE_LIMIT, 0.5 * gap)
    union = np.zeros(next(iter(masks.values())).shape, np.uint8)
    for mask in masks.values():
        union |= mask.astype(np.uint8)
    guard = cv2.dilate(union, np.ones((21, 21), np.uint8)) > 0

    stops: list[int] = []  # every frame of every still moment, and a few of the opening hold
    for lo, hi in report["stills"]:
        stops += [k for k in range(lo, min(hi, count - 1) + 1)]
    stops += [k for k in range(3, report["start_hold"], 3) if k < count]
    stops.append(count - 1)
    stops = sorted(set(stops))

    worst = {s["region_label"]: 0.0 for s in report["sweets"]}
    state_bad: list[dict] = []
    stray_blobs, changed_max = [], 0
    for k in stops:
        seen, want = means(mine[k], masks), means(theirs[k], masks)
        for s in report["sweets"]:
            label = s["region_label"]
            distance = float(np.linalg.norm(seen[label] - want[label]))
            worst[label] = max(worst[label], distance)
            if distance > limits[label]:
                state_bad.append(
                    {
                        "frame": k,
                        "sweet": s["id"],
                        "colour": s["colour"],
                        "distance": round(distance, 1),
                        "present_in_composite": s["id"] in report["on_table"][k],
                    }
                )
        # something sweet-coloured and sweet-sized where the composite has none
        mine_colour = sweet_coloured(mine[k]).astype(np.uint8)
        theirs_colour = cv2.dilate(
            sweet_coloured(theirs[k]).astype(np.uint8), np.ones((15, 15), np.uint8)
        )
        new = cv2.morphologyEx(mine_colour & (1 - theirs_colour) & (1 - guard.astype(np.uint8)),
                               cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))  # fmt: skip
        parts, _, stats, _ = cv2.connectedComponentsWithStats(new, 8)
        for j in range(1, parts):
            if stats[j, 4] >= STRAY_MIN:
                stray_blobs.append({"frame": k, "box": [int(v) for v in stats[j, :4]],
                                    "px": int(stats[j, 4])})  # fmt: skip
        # nothing else changed: no tool, no hand left in the picture
        apart = np.abs(mine[k].astype(np.float32) - theirs[k].astype(np.float32)).sum(axis=2)
        changed = cv2.morphologyEx((apart > CHANGED_SUM).astype(np.uint8), cv2.MORPH_OPEN,
                                   np.ones((9, 9), np.uint8))  # fmt: skip
        changed_max = max(changed_max, int((changed > 0)[~guard].sum()))

    # the blue sweets, every other frame of the whole clip
    blue_worst = {b["id"]: 0.0 for b in report["blue"]}
    blue_bad = 0
    sampled = list(range(0, count, EVERY))
    for k in sampled:
        seen, want = means(mine[k], masks), means(theirs[k], masks)
        for b in report["blue"]:
            distance = float(np.linalg.norm(seen[b["region_label"]] - want[b["region_label"]]))
            blue_worst[b["id"]] = max(blue_worst[b["id"]], distance)
            blue_bad += distance > DE_BLUE
    # (not gated) sweets still waiting on the table hold their colour in the moving frames too
    waiting_ok = waiting = 0
    for k in sampled:
        if k in stops:
            continue
        seen, want = means(mine[k], masks), means(theirs[k], masks)
        for s in report["sweets"]:
            if s["id"] in report["on_table"][k]:
                waiting += 1
                waiting_ok += (
                    float(np.linalg.norm(seen[s["region_label"]] - want[s["region_label"]]))
                    <= limits[s["region_label"]]
                )  # noqa: E501

    result = {
        "item": item, "video": f"{stem}.mp4", "frames": count, "frames_wanted": len(theirs),
        "stop_frames": len(stops), "sweet_limits": {str(k): round(v, 1) for k, v in limits.items()},
        "removed_sweets_worst_distance": {str(k): round(v, 1) for k, v in worst.items()},
        "state_failures": state_bad[:12], "state_failure_count": len(state_bad),
        "stray_blobs": stray_blobs[:12], "stray_blob_count": len(stray_blobs),
        "changed_px_at_stills_max": changed_max,
        "blue_worst_distance": {str(k): round(v, 1) for k, v in blue_worst.items()},
        "blue_frames_off": int(blue_bad), "blue_frames_sampled": len(sampled) * len(report["blue"]),
        "waiting_sweets_hold_share": round(waiting_ok / max(waiting, 1), 3),
    }  # fmt: skip
    result["sweets_kept"] = bool(
        not state_bad
        and not stray_blobs
        and changed_max < CHANGED_MAX
        and blue_bad == 0
        and count >= len(theirs) - 2
    )
    (folder / "draws" / f"{stem}.check.json").write_text(json.dumps(result, indent=1))
    return result


if __name__ == "__main__":
    for name in sys.argv[1:]:
        r = check(ITEM, name)
        print(
            name,
            "frames",
            r["frames"],
            "state fails",
            r["state_failure_count"],
            "stray",
            r["stray_blob_count"],
            "changed px",
            r["changed_px_at_stills_max"],
            "blue off",
            r["blue_frames_off"],
            "worst blue",
            max(r["blue_worst_distance"].values()),
            "waiting",
            r["waiting_sweets_hold_share"],
            "KEPT",
            r["sweets_kept"],
        )
