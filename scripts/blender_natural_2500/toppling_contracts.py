#!/usr/bin/env python3
"""Recover O-23 labelled branch identities and end states from source pixels, on CPU.

This measures the actual first/final orientations, not generic component counts.
The diagram uses symbolic contact distances; a physical layout conversion is explicit.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np


def objects(frame, group):
    hue, saturation, value = cv2.split(cv2.cvtColor(frame, cv2.COLOR_BGR2HSV))
    masks = {
        "A": ((hue < 12) | (hue > 170)) & (saturation > 110) & (value > 40),
        "B": (hue > 95) & (hue < 125) & (saturation > 100) & (value > 40),
        "START": (hue > 40) & (hue < 80) & (saturation > 110) & (value > 40),
        "T": (saturation < 35) & (value > 32) & (value < 135),
    }
    mask = masks[group].astype(np.uint8)
    mask[455:] = 0  # the source legend is below the entire task layout
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    rows = []
    for contour in contours:
        if cv2.contourArea(contour) < 220:
            continue
        (x, y), (w, h), theta = cv2.minAreaRect(contour)
        rows.append(
            {
                "centre_px": [x, y],
                "dimensions_px": [w, h],
                "long_axis_deg": (theta + (90 if h > w else 0)) % 180,
            }
        )
    return sorted(rows, key=lambda row: row["centre_px"][1])


def recover(clip, state_path):
    state = json.loads(state_path.read_text())
    capture = cv2.VideoCapture(str(clip))
    frames = []
    while True:
        ok, image = capture.read()
        if not ok:
            break
        frames.append(image)
    capture.release()
    if len(frames) != state["frames"]:
        raise ValueError("Decoded source count differs from state")
    digest = hashlib.sha256(clip.read_bytes()).hexdigest()
    if digest != state["source_sha256"]:
        raise ValueError("Source hash differs from state")
    identities = []
    groups = {}
    for group in ["START", "T", "A", "B"]:
        first, last = objects(frames[0], group), objects(frames[-1], group)
        if len(first) != len(last) or not first:
            raise ValueError(
                f"Cannot recover stable {group} identities: {len(first)} / {len(last)}"
            )
        groups[group] = len(first)
        for index, (a, z) in enumerate(zip(first, last)):
            displacement = float(np.linalg.norm(np.asarray(a["centre_px"]) - z["centre_px"]))
            if displacement > 9:
                raise ValueError("Ambiguous source identity match")
            angle = abs((z["long_axis_deg"] - a["long_axis_deg"] + 90) % 180 - 90)
            if 15 < angle < 60:
                raise ValueError(f"Ambiguous source end orientation: {group}{index + 1} {angle}")
            identities.append(
                {
                    "label": "START" if group == "START" else f"{group}{index + 1}",
                    "group": group,
                    "ordinal": index + 1,
                    "first": a,
                    "last": z,
                    "centroid_displacement_px": displacement,
                    "axis_change_deg": angle,
                    "fallen": angle >= 60,
                }
            )
    if groups["START"] != 1:
        raise ValueError("Expected exactly one source START")
    for group in ["START", "T", "A", "B"]:
        sequence = [row["fallen"] for row in identities if row["group"] == group]
        if any(sequence[i] and not sequence[i - 1] for i in range(1, len(sequence))):
            raise ValueError("Source falling branch is not a prefix")
    return {
        "schema": "blender-natural-2500-branch-contract/v1",
        "family": "O-23",
        "sample": state["sample"],
        "source_video_sha256": digest,
        "source_frames": len(frames),
        "fps": state["fps"],
        "group_counts": groups,
        "identities": identities,
        "fallen_labels": [row["label"] for row in identities if row["fallen"]],
        "standing_labels": [row["label"] for row in identities if not row["fallen"]],
        "verification": "CV first/final oriented rectangles with stable labelled branch ordering",
        "identity_scope": "Grouped source solids, not generic colour-fragment tracks",
        "physical_layout_conversion_required": True,
        "conversion_reason": (
            "Source trunk/branch junction and gap marks are schematic; actual block spacing "
            "must change for contact and a real unreachable gap while retaining graph/outcome"
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bench-root", type=Path, default=Path("/outputs/vbvr-bench"))
    parser.add_argument("--state-root", type=Path, default=Path("/outputs/bench500-blender/state"))
    parser.add_argument(
        "--campaign-root", type=Path, default=Path("/outputs/blender-natural-2500-20260917")
    )
    args = parser.parse_args()
    if not str(args.campaign_root).startswith("/outputs/blender-natural-2500-"):
        raise ValueError("Branch contracts must use the isolated campaign root")
    if args.campaign_root.resolve() in {args.state_root.resolve(), args.bench_root.resolve()}:
        raise ValueError("Campaign contracts cannot overwrite source inputs")
    cv2.setNumThreads(1)
    for n in range(5):
        sample = f"{n:05d}"
        clips = list(args.bench_root.glob(f"*/O-23_*/{sample}/ground_truth.mp4"))
        if len(clips) != 1:
            raise ValueError(f"Expected one O-23/{sample} source clip")
        record = recover(clips[0], args.state_root / "O-23" / sample / "state.json")
        out = args.campaign_root / "state/O-23" / sample / "toppling_contract.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(record, indent=2) + "\n")
        print(sample, record["group_counts"], record["standing_labels"], flush=True)


if __name__ == "__main__":
    main()
