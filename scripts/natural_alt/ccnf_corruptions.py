#!/usr/bin/env python3
"""Negative (and one legitimacy) controls: deterministic corruptions of a natural positive.

Each corruption targets one gate (docs/natural-route-alt.md section 4.2):

* ``shifted_endpoint`` -- the moving object's final-quarter frames are translated by 8 % of
  the diagonal (vacated pixels inpainted) -> G3 must reject.
* ``time_reversed`` -> G3 (fall order / at-rest / door direction / bounce order).
* ``bg_drift`` -- 0.75 px/frame global translation -> G2b.
* ``bg_recolour`` -- +14/-10/+8 RGB outside the tube from frame 1 on -> G2 chroma.
* ``intruder`` -- a grey disc crossing the frame outside tube and lobe for a third of the
  clip -> G2c.
* ``missing_object`` -- an object G3 checks (G-21 statics, O-24 targets) or else the
  projectile is inpainted away from mid-clip on -> G3.
* ``shadow_sweep`` -- a luminance-only darkening sweep inside the key-light lobe: the
  shadow-legitimacy control, which G2 must PASS.

Example:
    python scripts/natural_alt/ccnf_corruptions.py --clip .../controls/natural_positive.mp4 \\
        --input-dir outputs/natural-alt/input/O-24 --kind intruder --out-dir /tmp/corr
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ccnf_make_natural_controls import write_clip  # noqa: E402
from gate_ccnf import (  # noqa: E402
    FRAME_DIAG,
    ItemInputs,
    TubeInfo,
    declared_tube,
    hsv_mask,
    hsv_ranges_for,
    largest_component,
    load_inputs,
    read_video,
    to_lab,
)

logger = logging.getLogger(__name__)

CORRUPTIONS = (
    "shifted_endpoint",
    "time_reversed",
    "bg_drift",
    "bg_recolour",
    "intruder",
    "missing_object",
    "shadow_sweep",
)
# Gate each corruption is built for; None = decided per item (missing_object) or must PASS.
TARGET_GATE: dict[str, str | None] = {
    "shifted_endpoint": "G3",
    "time_reversed": "G3",
    "bg_drift": "G2b",
    "bg_recolour": "G2",
    "intruder": "G2c",
    "missing_object": None,
    "shadow_sweep": None,
}

SHIFT_FRAC = 0.08
DRIFT_PX_PER_FRAME = 0.75
RECOLOUR_RGB = (14.0, -10.0, 8.0)
INTRUDER_RADIUS_PX = 30
INTRUDER_FRACTION = 0.33
MOVING_DELTA = 12.0
SHADOW_DARKEN = 0.35
_OPEN = np.ones((3, 3), np.uint8)


@dataclass
class CorruptionContext:
    """Item inputs and the declared tube/lobe the corruptions respect."""

    inputs: ItemInputs
    tube: TubeInfo


def corruption_context(input_dir: Path) -> CorruptionContext:
    inputs = load_inputs(Path(input_dir))
    return CorruptionContext(inputs=inputs, tube=declared_tube(inputs))


def moving_mask(frame: np.ndarray, reference: np.ndarray) -> np.ndarray:
    """Pixels that differ from the reference frame (blurred, opened, slightly dilated)."""
    a = cv2.GaussianBlur(frame, (5, 5), 0).astype(np.float32)
    b = cv2.GaussianBlur(reference, (5, 5), 0).astype(np.float32)
    mask = (np.abs(a - b).max(axis=2) > MOVING_DELTA).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, _OPEN)
    return cv2.dilate(mask, np.ones((7, 7), np.uint8)).astype(bool)


def _translate(
    frame: np.ndarray, dx: float, dy: float, border: int = cv2.BORDER_REPLICATE
) -> np.ndarray:
    height, width = frame.shape[:2]
    matrix = np.array([[1.0, 0.0, dx], [0.0, 1.0, dy]], dtype=np.float64)
    return cv2.warpAffine(frame, matrix, (width, height), flags=cv2.INTER_LINEAR, borderMode=border)


def shifted_endpoint(
    frames: np.ndarray, ctx: CorruptionContext
) -> tuple[np.ndarray, dict[str, Any]]:
    n = len(frames)
    start = (3 * n) // 4
    shift = SHIFT_FRAC * FRAME_DIAG / math.sqrt(2.0)
    out = frames.copy()
    touched = 0
    for t in range(start, n):
        moving = moving_mask(frames[t], frames[0])
        if not moving.any():
            continue
        touched += 1
        base = cv2.inpaint(frames[t], moving.astype(np.uint8), 5, cv2.INPAINT_TELEA)
        layer = _translate(frames[t], shift, shift, cv2.BORDER_CONSTANT)
        layer_mask = (
            _translate(moving.astype(np.uint8) * 255, shift, shift, cv2.BORDER_CONSTANT) > 127
        )
        base[layer_mask] = layer[layer_mask]
        out[t] = base
    return out, {"from_frame": start, "shift_px": [shift, shift], "frames_touched": touched}


def time_reversed(frames: np.ndarray, ctx: CorruptionContext) -> tuple[np.ndarray, dict[str, Any]]:
    return frames[::-1].copy(), {}


def bg_drift(frames: np.ndarray, ctx: CorruptionContext) -> tuple[np.ndarray, dict[str, Any]]:
    out = frames.copy()
    for t in range(1, len(frames)):
        out[t] = _translate(frames[t], DRIFT_PX_PER_FRAME * t, 0.0)
    return out, {
        "px_per_frame": DRIFT_PX_PER_FRAME,
        "total_px": DRIFT_PX_PER_FRAME * (len(frames) - 1),
    }


def bg_recolour(frames: np.ndarray, ctx: CorruptionContext) -> tuple[np.ndarray, dict[str, Any]]:
    out = frames.copy()
    outside = ctx.tube.outside_tube
    delta = np.array(
        [RECOLOUR_RGB[2], RECOLOUR_RGB[1], RECOLOUR_RGB[0]], dtype=np.float32
    )  # BGR order
    for t in range(1, len(frames)):
        frame = frames[t].astype(np.float32)
        frame[outside] += delta
        out[t] = np.clip(frame, 0, 255).astype(np.uint8)
    return out, {"rgb_shift": list(RECOLOUR_RGB), "outside_fraction": float(outside.mean())}


def _intruder_row(free: np.ndarray, radius: int) -> tuple[int, int, int] | None:
    """Row and centre-column span of the longest run of disc centres fully inside ``free``.

    ``free`` is eroded by the disc radius first, so every returned centre carries a disc
    that lies ENTIRELY outside tube+lobe -- a disc straddling the tube boundary or the
    frame edge would test the gate on a fraction of its area.  Returns None when no disc
    fits anywhere (the family's declared tube leaves no usable background).
    """
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))
    padded = np.zeros((free.shape[0] + 2 * radius, free.shape[1] + 2 * radius), dtype=np.uint8)
    padded[radius:-radius, radius:-radius] = free.astype(np.uint8)
    centres = cv2.erode(padded, kernel)[radius:-radius, radius:-radius].astype(bool)
    if not centres.any():
        return None
    best: tuple[int, int, int, int] | None = None
    for y in range(0, centres.shape[0], 2):
        band = centres[y]
        if not band.any():
            continue
        run_start, run_len, cur_start = 0, 0, None
        for x in range(centres.shape[1]):
            if band[x]:
                cur_start = x if cur_start is None else cur_start
                if x - cur_start + 1 > run_len:
                    run_start, run_len = cur_start, x - cur_start + 1
            else:
                cur_start = None
        if best is None or run_len > best[3]:
            best = (y, run_start, run_start + run_len, run_len)
    assert best is not None
    return best[0], best[1], best[2]


def intruder(frames: np.ndarray, ctx: CorruptionContext) -> tuple[np.ndarray, dict[str, Any]]:
    n = len(frames)
    radius = INTRUDER_RADIUS_PX
    free = ctx.tube.outside_all
    placement = _intruder_row(free, radius)
    if placement is None:
        return frames.copy(), {
            "not_testable": True,
            "not_testable_reason": (
                f"no disc of radius {radius}px fits fully outside the declared tube+lobe "
                f"(outside_all fraction {float(free.mean()):.3f})"
            ),
            "outside_all_fraction": float(free.mean()),
            "radius_px": radius,
        }
    row, x_start, x_end = placement
    lum = to_lab(frames[0])[..., 0]
    local = float(np.median(lum[max(0, row - radius) : row + radius, x_start:x_end]))
    colour = (60, 60, 60) if local > 50.0 else (200, 200, 200)
    length = max(4, int(math.ceil(INTRUDER_FRACTION * n)))
    start = n // 4
    out = frames.copy()
    for k in range(length):
        t = start + k
        if t >= n:
            break
        x = x_start + (x_end - x_start) * k / max(1, length - 1)
        frame = out[t].copy()
        cv2.circle(frame, (int(round(x)), int(row)), radius, colour, -1, lineType=cv2.LINE_AA)
        out[t] = frame
    return out, {
        "row": int(row),
        "x_range": [int(x_start), int(x_end)],
        "frames": [start, min(n, start + length)],
        "colour": list(colour),
        "radius_px": radius,
        "fully_outside_tube_and_lobe": True,
        "outside_all_fraction": float(free.mean()),
    }


def _erasure_target(ctx: CorruptionContext) -> dict[str, Any] | None:
    """The object whose disappearance the gate stack is built to notice."""
    inputs = ctx.inputs
    objects = inputs.objects
    if inputs.family == "G-21":
        statics = [o for o in objects if o.get("role") == "static" and o.get("name") != "table"]
        if statics:
            return statics[0]
    if inputs.family == "O-24":
        targets = [o for o in objects if o.get("role") == "target"]
        if targets:
            return targets[-1]
    return next((o for o in objects if o.get("role") == "projectile"), None)


def missing_object(frames: np.ndarray, ctx: CorruptionContext) -> tuple[np.ndarray, dict[str, Any]]:
    target = _erasure_target(ctx)
    if target is None:
        return frames.copy(), {"erased": None}
    n = len(frames)
    start = n // 2
    out = frames.copy()
    shape = frames[0].shape[:2]
    tracks_projectile = target.get("role") == "projectile"
    ranges = hsv_ranges_for(target, ctx.inputs.family, abstract=False)
    x0, y0, x1, y1 = (int(v) for v in target["bbox"])
    static_mask = np.zeros(shape, dtype=np.uint8)
    cv2.rectangle(
        static_mask,
        (max(0, x0 - 3), max(0, y0 - 3)),
        (min(shape[1] - 1, x1 + 3), min(shape[0] - 1, y1 + 3)),
        1,
        -1,
    )
    erased_frames = 0
    for t in range(start, n):
        if tracks_projectile:
            mask = cv2.morphologyEx(
                hsv_mask(frames[t], ranges).astype(np.uint8), cv2.MORPH_OPEN, _OPEN
            ).astype(bool)
            best, _ = largest_component(mask, 20)
            if best is None:
                continue
            bx0, by0, bx1, by1 = best["bbox"]
            region = np.zeros(shape, dtype=np.uint8)
            cv2.rectangle(
                region,
                (max(0, bx0 - 3), max(0, by0 - 3)),
                (min(shape[1] - 1, bx1 + 3), min(shape[0] - 1, by1 + 3)),
                1,
                -1,
            )
        else:
            region = static_mask
        out[t] = cv2.inpaint(frames[t], region, 5, cv2.INPAINT_TELEA)
        erased_frames += 1
    bbox_mask = static_mask.astype(bool)
    inside_tube = float((ctx.tube.tube & bbox_mask).sum() / max(1, bbox_mask.sum()))
    expected_gates = ["G3"] if (tracks_projectile or inside_tube >= 0.5) else ["G2", "G3"]
    return out, {
        "erased": target["name"],
        "role": target.get("role"),
        "from_frame": start,
        "frames_erased": erased_frames,
        "bbox_inside_tube_fraction": inside_tube,
        "expected_failing_gates": expected_gates,
    }


def shadow_sweep(frames: np.ndarray, ctx: CorruptionContext) -> tuple[np.ndarray, dict[str, Any]]:
    region = ctx.tube.lobe_only
    n = len(frames)
    out = frames.copy()
    if not region.any():
        return out, {"region_px": 0, "note": "lobe has no pixels outside the tube"}
    ys, xs = np.nonzero(region)
    dx, dy = ctx.tube.shadow_direction
    proj_all = xs * dx + ys * dy
    p0, p1 = float(proj_all.min()), float(proj_all.max())
    sigma = max(8.0, 0.15 * (p1 - p0))
    darkened_px = []
    for t in range(1, n):
        u = t / max(1, n - 1)
        centre = (p0 - 2 * sigma) + (p1 - p0 + 4 * sigma) * u
        weight = np.exp(-(((proj_all - centre) / sigma) ** 2))
        active = weight > 0.01
        if not active.any():
            darkened_px.append(0)
            continue
        lab = to_lab(frames[t])
        sel_y, sel_x = ys[active], xs[active]
        lab[sel_y, sel_x, 0] *= 1.0 - SHADOW_DARKEN * weight[active]
        bgr = np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2BGR) * 255.0, 0, 255).astype(np.uint8)
        frame = out[t].copy()
        frame[sel_y, sel_x] = bgr[sel_y, sel_x]
        out[t] = frame
        darkened_px.append(int(active.sum()))
    return out, {
        "region_px": int(region.sum()),
        "darken": SHADOW_DARKEN,
        "max_active_px": max(darkened_px, default=0),
    }


BUILDERS = {
    "shifted_endpoint": shifted_endpoint,
    "time_reversed": time_reversed,
    "bg_drift": bg_drift,
    "bg_recolour": bg_recolour,
    "intruder": intruder,
    "missing_object": missing_object,
    "shadow_sweep": shadow_sweep,
}


def corrupt(
    frames: np.ndarray, kind: str, ctx: CorruptionContext
) -> tuple[np.ndarray, dict[str, Any]]:
    """Apply one corruption to decoded BGR frames ``(T, H, W, 3)``."""
    if kind not in BUILDERS:
        raise ValueError(f"unknown corruption {kind!r}; known: {CORRUPTIONS}")
    out, meta = BUILDERS[kind](np.asarray(frames), ctx)
    meta = {"kind": kind, "target_gate": TARGET_GATE[kind], **meta}
    return out, meta


def corrupt_clip(
    clip: Path, kind: str, ctx: CorruptionContext, out_dir: Path, fps: int = 15
) -> tuple[Path, dict[str, Any]]:
    """Decode, corrupt and write ``<out_dir>/<kind>.mp4`` (+ ``<kind>.json`` metadata)."""
    frames = read_video(Path(clip))
    out, meta = corrupt(frames, kind, ctx)
    target = Path(out_dir) / f"{kind}.mp4"
    write_clip(list(out), target, fps=fps)
    meta.update({"source": str(clip), "path": str(target), "frames": int(len(out))})
    (Path(out_dir) / f"{kind}.json").write_text(json.dumps(meta, indent=2))
    return target, meta


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--clip", type=Path, required=True)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--kind", choices=CORRUPTIONS + ("all",), default="all")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--fps", type=int, default=15)
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    ctx = corruption_context(args.input_dir)
    kinds = CORRUPTIONS if args.kind == "all" else (args.kind,)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for kind in kinds:
        path, meta = corrupt_clip(args.clip, kind, ctx, args.out_dir, args.fps)
        logger.info(
            "%s -> %s %s",
            kind,
            path,
            {k: v for k, v in meta.items() if k not in ("source", "path")},
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
