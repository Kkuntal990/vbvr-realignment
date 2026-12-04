"""Recover the omitted low-contrast circle from the pinned abstract video."""

from __future__ import annotations

import hashlib
from pathlib import Path

import cv2
import numpy as np


def recover(data: dict, release: Path) -> dict:
    sample = data["sample"]
    if sample != "00002":
        return data
    source = next(release.glob(f"abstract/*/G-240_*/{sample}/ground_truth.mp4"))
    cap = cv2.VideoCapture(str(source))
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    cap.release()
    assert len(frames) == data["frames"]
    first = frames[0]
    h, w = first.shape[:2]
    # Only the omitted leftmost component; all existing panel geometry stays pinned.
    mask = (np.max(255 - first.astype(np.int16), axis=2) > 18).astype(np.uint8)
    mask[:, int(w * 0.28) :] = 0
    count, labels, stats, centers = cv2.connectedComponentsWithStats(mask, 8)
    candidates = [i for i in range(1, count) if stats[i, cv2.CC_STAT_AREA] > w * h * 0.015]
    assert len(candidates) == 1, (candidates, stats.tolist())
    label = candidates[0]
    component = (labels == label).astype(np.uint8)
    contours, _ = cv2.findContours(component, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contour = max(contours, key=cv2.contourArea)
    polygon = cv2.approxPolyDP(contour, 0.7, True).reshape(-1, 2)
    rgb = np.median(first[component.astype(bool)], axis=0).round().astype(int).tolist()
    x, y, bw, bh = stats[label, :4]
    center = centers[label].tolist()
    region = cv2.dilate(component, np.ones((13, 13), np.uint8)).astype(bool)
    dark = [int(np.sum((np.max(frame, axis=2) < 90) & region)) for frame in frames]
    assert dark[0] < 20 and dark[-1] > 500, (dark[0], dark[-1])
    alpha = np.maximum.accumulate(np.clip(np.asarray(dark) / dark[-1], 0, 1)).tolist()
    scale = data["width"] / w
    assert abs(data["height"] / h - scale) < 1e-9
    circle = dict(
        id="closure-circle",
        center=[v * scale for v in center],
        bbox=[float(v * scale) for v in [x, y, bw, bh]],
        rgb=rgb,
        polygon=(polygon * scale).tolist(),
        has_border=False,
        border_alpha=alpha,
        area=float(stats[label, cv2.CC_STAT_AREA] * scale * scale),
    )
    assert 180 < circle["bbox"][2] < 210, circle["bbox"]
    data["objects"].insert(0, circle)
    data["closure_recovery"] = dict(
        source_video_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        method="Low-contrast connected component; measured dark perimeter coverage",
        threshold=18,
        initial_dark_pixels=dark[0],
        final_dark_pixels=dark[-1],
        rgb=rgb,
    )
    return data
