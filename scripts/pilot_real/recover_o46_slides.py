"""Re-recover O-46 card paths and silhouettes from the abstract clips (owner review 2026-09-24).

Owner review: "the rendered videos are inconsistent. The objects are moving erratically."
Cause: the recovered per-frame paths broke wherever one card slides over another. The
tracker swapped identities and lost the covered card, so a path sat still and then jumped
up to 178 canvas px in one frame, moved in bursts, and a covered, stationary card appeared
to move while another card passed over it. The renderer keyframed those paths directly.

The abstract task moves exactly one card at a time in a straight slide from its staging
spot to its outline, and every card has a unique flat colour. So each card is tracked by
its own colour mask, and its path is rebuilt as:

* at its start position until the frame it starts to slide;
* along the straight start-to-end line at CONSTANT speed in between (measured: every
  abstract slide is linear over a whole number of frames), the speed and start frame fitted
  to the tracked centroid on the frames where the card is fully visible (area >= 90 % of its
  unoccluded area), so frames where it is covered follow the same line;
* at its end position from the first frame it arrives.

Silhouettes are re-extracted from the first frame, where no cards overlap, and regularised
(review flags: notched hexagons, circles rendered as ten-sided polygons): convex shapes use
the convex hull simplified to its corners, circles become a smooth 48-gon, stars keep their
contour simplified to ten points.

The previous path and polygon are kept as ``path_tracker_v1`` / ``polygon_tracker_v1``;
``path_recovery`` records the method and checks.

    uv run python scripts/pilot_real/recover_o46_slides.py [--dry-run]
"""

from __future__ import annotations

import argparse
import glob
import json
import math
from pathlib import Path
from typing import Dict, List, Tuple

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
INPUTS = ROOT / "outputs/selected-renders-20260921/input/O-46"
ABSTRACT = sorted(glob.glob(str(ROOT / "outputs/bench500/vbvr-bench/Out-of-Domain_50/O-46_*")))[0]
SCALE = 4.0 / 3.0  # native 768x512 -> centred 1024 canvas
OFFSET_Y = (1024 - 512 * SCALE) / 2.0
COLOUR_TOL = 40
VISIBLE_FRAC = 0.90
AT_TOL = 2.5  # canvas px: "at the start / at the end"


def frames_of(path: str) -> List[np.ndarray]:
    cap = cv2.VideoCapture(path)
    out = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        out.append(frame[..., ::-1].astype(np.int16))  # RGB
    cap.release()
    return out


def to_canvas(x: float, y: float) -> Tuple[float, float]:
    return x * SCALE, y * SCALE + OFFSET_Y


def blob(rgb_frame: np.ndarray, rgb) -> Tuple[float, float, int, np.ndarray]:
    """Centroid (canvas px), area (native px) and mask of the largest blob of this colour."""
    mask = (np.abs(rgb_frame - np.asarray(rgb)).max(axis=2) < COLOUR_TOL).astype(np.uint8)
    n, lab, st, ce = cv2.connectedComponentsWithStats(mask, 8)
    if n <= 1:
        return math.nan, math.nan, 0, mask
    i = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    cx, cy = to_canvas(*ce[i])
    return cx, cy, int(st[i, cv2.CC_STAT_AREA]), (lab == i).astype(np.uint8)


def silhouette(mask: np.ndarray) -> Tuple[List[List[float]], str]:
    """Regularised outline in canvas px and its shape class."""
    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    c = max(cnts, key=cv2.contourArea)
    area = cv2.contourArea(c)
    hull = cv2.convexHull(c)
    solidity = area / max(cv2.contourArea(hull), 1e-6)
    corners = cv2.approxPolyDP(hull, 0.02 * cv2.arcLength(hull, True), True).reshape(-1, 2)
    if solidity < 0.75:
        kind = "star"
        eps = 0.01 * cv2.arcLength(c, True)
        pts = cv2.approxPolyDP(c, eps, True).reshape(-1, 2)
        while len(pts) > 10 and eps < 0.05 * cv2.arcLength(c, True):
            eps *= 1.25
            pts = cv2.approxPolyDP(c, eps, True).reshape(-1, 2)
    elif len(corners) >= 7:
        kind = "circle"
        m = cv2.moments(c)
        cx, cy = m["m10"] / m["m00"], m["m01"] / m["m00"]
        (_, _), r_enc = cv2.minEnclosingCircle(c)
        r = 0.5 * (math.sqrt(area / math.pi) + r_enc)
        pts = np.array(
            [(cx + r * math.cos(2 * math.pi * k / 48), cy + r * math.sin(2 * math.pi * k / 48)) for k in range(48)]
        )
    else:
        kind = {3: "triangle", 4: "quadrilateral", 5: "pentagon", 6: "hexagon"}.get(len(corners), "polygon")
        pts = corners
    return [[round(v, 2) for v in to_canvas(float(x), float(y))] for x, y in pts], kind


def rebuild(track: List[Tuple[float, float, int]], start, end, full_area: float) -> Tuple[List[List[float]], Dict]:
    """Constant-velocity straight slide fitted to the fully visible frames of the abstract.

    The generator moves each card linearly from its start to its outline over a fixed number
    of frames. Progress along the start-end line is fitted as a straight line in time on the
    frames where the card is fully visible and strictly between its start and end; frames
    where it is covered are then filled by the same line instead of by a stalled tracker.
    """
    n = len(track)
    s = np.asarray(start, float)
    e = np.asarray(end, float)
    seg = e - s
    length = float(np.linalg.norm(seg))
    if length < AT_TOL:
        return [[round(float(v), 2) for v in s]] * n, dict(moves=False)
    unit = seg / length
    visible = [a >= VISIBLE_FRAC * full_area and not math.isnan(x) for x, y, a in track]
    pos = [np.asarray((x, y), float) for x, y, a in track]
    prog = [float(np.dot(p - s, unit) / length) if v else math.nan for p, v in zip(pos, visible)]
    perp = [abs(float(np.cross(unit, p - s))) for p, v in zip(pos, visible) if v]
    inner = [i for i in range(n) if visible[i] and AT_TOL / length < prog[i] < 1 - AT_TOL / length]
    assert len(inner) >= 3, "too few clean in-slide frames to fit the slide"
    rate, offset = np.polyfit(inner, [prog[i] for i in inner], 1)
    t0, t1 = -offset / rate, (1.0 - offset) / rate
    # the generator starts and stops on whole frames; snap when the fit agrees
    t0 = round(t0) if abs(t0 - round(t0)) < 0.2 else t0
    t1 = round(t1) if abs(t1 - round(t1)) < 0.2 else t1
    progress = np.clip((np.arange(n) - t0) / (t1 - t0), 0.0, 1.0)
    path = [[round(float(v), 2) for v in s + p * seg] for p in progress]
    fit = np.asarray(path)
    resid = [float(np.linalg.norm(fit[i] - pos[i])) for i in range(n) if visible[i]]
    info = dict(
        moves=True,
        start_frame=float(t0),
        arrive_frame=float(t1),
        fit_frames=len(inner),
        max_fit_residual=round(max(resid), 2),
        max_perpendicular=round(max(perp or [0.0]), 2),
    )
    return path, info


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    report = {}
    for inp in sorted(INPUTS.glob("*/input.json")):
        sample = inp.parent.name
        state = json.loads(inp.read_text())
        video = frames_of(f"{ABSTRACT}/{sample}/ground_truth.mp4")
        checks = []
        for o in state["objects"]:
            old_path = o.get("path_tracker_v1", o["path"])
            old_poly = o.get("polygon_tracker_v1", o["polygon"])
            track = [blob(f, o["rgb"])[:3] for f in video]
            first = blob(video[0], o["rgb"])
            full_area = float(np.median([a for _, _, a in track[:3]]))
            poly, kind = silhouette(first[3])
            start, end = old_path[0], old_path[-1]
            path, info = rebuild(track, start, end, full_area)
            steps = np.linalg.norm(np.diff(np.asarray(path), axis=0), axis=1)
            old_steps = np.linalg.norm(np.diff(np.asarray(old_path, float), axis=0), axis=1)
            info.update(
                id=o["id"],
                shape=kind,
                max_step=round(float(steps.max()), 2),
                max_step_tracker_v1=round(float(old_steps.max()), 2),
                start_error=round(float(np.linalg.norm(np.asarray(first[:2]) - np.asarray(start))), 2),
            )
            checks.append(info)
            if not args.dry_run:
                o.setdefault("path_tracker_v1", old_path)
                o.setdefault("polygon_tracker_v1", old_poly)
                o["path"] = path
                o["polygon"] = poly
                o["shape_class"] = kind
        # one card at a time: slide intervals must not overlap
        spans = sorted((c["start_frame"], c["arrive_frame"], c["id"]) for c in checks if c.get("moves"))
        overlaps = [(a[2], b[2]) for a, b in zip(spans, spans[1:]) if b[0] < a[1]]
        report[sample] = dict(objects=checks, slide_order=[s[2] for s in spans], overlapping_slides=overlaps)
        if not args.dry_run:
            state["path_recovery"] = dict(
                script="scripts/pilot_real/recover_o46_slides.py",
                date="2026-09-24",
                method="per-card colour tracking on the abstract clip; constant-velocity straight "
                "slide fitted on fully visible frames (covered frames follow the fit); first-frame "
                "silhouettes regularised (hull corners / 48-gon circle / 10-point star)",
                checks=report[sample],
            )
            inp.write_text(json.dumps(state, indent=1) + "\n")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
