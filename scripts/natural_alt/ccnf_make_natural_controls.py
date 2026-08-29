#!/usr/bin/env python3
"""Natural POSITIVE controls: the fitted plate's own object crops warped along the twin schedule.

These are crude but they are natural pixels with the correct outcome, which is what the
gate battery needs (docs/natural-route-alt.md section 4.1): every gate must ACCEPT them,
and every corruption of them must be caught.  Per family:

* O-24 -- dominoes in the expected fallen set rotate about their base-right corner from 0
  to ~80 degrees on the abstract twin's fall timing (read from ``abstract_gt.mp4`` when
  available, defaults otherwise), then hold.  The vacated footprint is plate-inpainted.
* G-21 -- the door crop translates straight down until it leaves the frame, revealing a fill
  tiled from the plate rows just below the door; it occludes the objects on the way.
* O-32 -- the ball crop slides along ``expected.path`` with an ease-out and rests at the
  end; the start is inpainted.
* O-15 -- Task A's fitted Arm C clip is used when present; otherwise the ball crop slides
  along the bounce polyline at constant speed.

Output: ``controls/natural_positive.mp4`` (81 frames, 832x480, 15 fps, H.264 yuv420p).
An existing file is kept unless ``--force`` is given.

Example:
    python scripts/natural_alt/ccnf_make_natural_controls.py --input-root outputs/natural-alt/input
"""

from __future__ import annotations

import argparse
import logging
import math
import subprocess
import sys
from pathlib import Path
from typing import Any, Sequence

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gate_ccnf import (  # noqa: E402
    FROZEN_THRESHOLDS,
    ItemInputs,
    detect_dominoes,
    expected_path,
    hsv_mask,
    load_inputs,
    measure_dominoes,
    object_radius,
    read_video,
    warp_abstract_frames,
)

logger = logging.getLogger(__name__)

NUM_FRAMES = 81
FPS = 15
CRF = 12
FALL_END_ANGLE_DEG = 80.0
DEFAULT_FALL_START = 0.10
DEFAULT_FALL_STAGGER = 0.14
DEFAULT_FALL_DURATION = 0.18
DOOR_EXIT_FRACTION = 0.95
BALL_REST_FRAMES = 10
POSITIVE_NAME = "natural_positive.mp4"


# ---------------------------------------------------------------------------------------
# Clip I/O
# ---------------------------------------------------------------------------------------


def write_clip(frames: Sequence[np.ndarray], path: Path, fps: int = FPS, crf: int = CRF) -> Path:
    """Write BGR frames as H.264 yuv420p.

    Frames are piped raw into ffmpeg (no intermediate lossy pass); if ffmpeg is missing the
    clip goes through ``cv2.VideoWriter('mp4v')`` instead and a warning is logged.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    height, width = frames[0].shape[:2]
    cmd = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{width}x{height}",
        "-r",
        str(fps),
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        str(crf),
        "-movflags",
        "+faststart",
        str(path),
    ]
    try:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    except FileNotFoundError:
        logger.warning("ffmpeg not found; writing %s with cv2 mp4v", path)
        writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height))
        for frame in frames:
            writer.write(np.ascontiguousarray(frame))
        writer.release()
        return path
    assert proc.stdin is not None
    for frame in frames:
        proc.stdin.write(np.ascontiguousarray(frame, dtype=np.uint8).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed writing {path}")
    return path


# ---------------------------------------------------------------------------------------
# Compositing helpers
# ---------------------------------------------------------------------------------------


def rect_mask(shape: tuple[int, int], bbox: Sequence[float], grow: int = 0) -> np.ndarray:
    mask = np.zeros(shape, dtype=np.uint8)
    x0, y0, x1, y1 = (int(round(v)) for v in bbox)
    cv2.rectangle(
        mask,
        (max(0, x0 - grow), max(0, y0 - grow)),
        (min(shape[1] - 1, x1 + grow), min(shape[0] - 1, y1 + grow)),
        1,
        -1,
    )
    return mask.astype(bool)


def circle_mask(shape: tuple[int, int], centre: Sequence[float], radius: float) -> np.ndarray:
    mask = np.zeros(shape, dtype=np.uint8)
    cv2.circle(mask, (int(round(centre[0])), int(round(centre[1]))), int(math.ceil(radius)), 1, -1)
    return mask.astype(bool)


def inpaint(plate: np.ndarray, mask: np.ndarray, grow: int = 3) -> np.ndarray:
    kernel = np.ones((2 * grow + 1, 2 * grow + 1), np.uint8)
    grown = cv2.dilate(mask.astype(np.uint8), kernel)
    return cv2.inpaint(plate, grown, 5, cv2.INPAINT_TELEA)


def paste_layer(
    canvas: np.ndarray, layer: np.ndarray, mask: np.ndarray, matrix: np.ndarray
) -> np.ndarray:
    """Composite ``layer`` (masked) onto ``canvas`` after the 2x3 affine ``matrix``."""
    height, width = canvas.shape[:2]
    warped = cv2.warpAffine(
        layer,
        matrix,
        (width, height),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=0,
    )
    alpha = cv2.warpAffine(mask.astype(np.float32), matrix, (width, height), flags=cv2.INTER_LINEAR)
    alpha = np.clip(alpha, 0.0, 1.0)[..., None]
    out = canvas.astype(np.float32) * (1.0 - alpha) + warped.astype(np.float32) * alpha
    return np.clip(out, 0, 255).astype(np.uint8)


def smoothstep(u: float) -> float:
    u = min(1.0, max(0.0, u))
    return u * u * (3.0 - 2.0 * u)


def translation(dx: float, dy: float) -> np.ndarray:
    return np.array([[1.0, 0.0, dx], [0.0, 1.0, dy]], dtype=np.float64)


def polyline_position(path: np.ndarray, distance: float) -> np.ndarray:
    """Point at arc length ``distance`` along ``path``."""
    seg = np.linalg.norm(np.diff(path, axis=0), axis=1)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    distance = min(max(0.0, distance), float(cum[-1]))
    k = int(np.searchsorted(cum, distance, side="right") - 1)
    k = min(max(k, 0), len(seg) - 1)
    t = 0.0 if seg[k] <= 1e-9 else (distance - cum[k]) / seg[k]
    return path[k] + (path[k + 1] - path[k]) * t


# ---------------------------------------------------------------------------------------
# Families
# ---------------------------------------------------------------------------------------


def domino_timing(
    inputs: ItemInputs, fallen: Sequence[int], abstract_clip: Path | None
) -> tuple[dict[int, tuple[float, float]], str]:
    """Fall start/end per fallen domino as clip-length fractions (twin timing, else defaults)."""
    thr = FROZEN_THRESHOLDS
    timing: dict[int, tuple[float, float]] = {}
    source = "default"
    if abstract_clip is not None and abstract_clip.exists():
        try:
            frames = warp_abstract_frames(read_video(abstract_clip), inputs.fit)
            dominoes, _, ranges, _ = detect_dominoes(frames[0], inputs, abstract=True)
            if dominoes:
                median_area = float(np.median([d["area0"] for d in dominoes]))
                min_area = max(10, int(thr["o24_min_component_frac"] * median_area))
                direction = (
                    -1 if str(inputs.expected.get("fall_direction", "right")) == "left" else 1
                )
                angles = {d["index"]: [] for d in dominoes}
                for frame in frames:
                    mask = hsv_mask(frame, ranges)
                    mask = cv2.morphologyEx(
                        mask.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)
                    ).astype(bool)
                    for m in measure_dominoes(mask, dominoes, min_area, direction):
                        angles[m["index"]].append(
                            m["angle_deg"] if m["angle_deg"] is not None else 0.0
                        )
                n = max(1, len(frames) - 1)
                for index in fallen:
                    series = angles.get(int(index), [])
                    start = next(
                        (t for t, a in enumerate(series) if a >= thr["o24_fall_start_angle_deg"]),
                        None,
                    )
                    end = next(
                        (t for t, a in enumerate(series) if a >= thr["o24_fallen_angle_deg"]), None
                    )
                    if start is not None and end is not None and end > start:
                        timing[int(index)] = (start / n, end / n)
                if len(timing) == len(fallen):
                    source = f"abstract:{abstract_clip.name}"
        except Exception as exc:  # noqa: BLE001 - a control builder must not die on a bad twin
            logger.warning("O-24 timing from the abstract twin failed (%s); using defaults", exc)
            timing = {}
    if len(timing) != len(fallen):
        timing = {}
        for k, index in enumerate(fallen):
            start = DEFAULT_FALL_START + DEFAULT_FALL_STAGGER * k
            timing[int(index)] = (start, start + DEFAULT_FALL_DURATION)
        source = "default"
    # Enforce a strictly staggered order so t_1 < t_2 holds in the control.
    last = -1.0
    for index in fallen:
        start, end = timing[int(index)]
        if start <= last + 0.02:
            shift = last + 0.02 - start
            start, end = start + shift, end + shift
        timing[int(index)] = (start, max(end, start + 0.05))
        last = start
    return timing, source


def build_o24(
    inputs: ItemInputs, n_frames: int, abstract_clip: Path | None
) -> tuple[list[np.ndarray], dict[str, Any]]:
    plate = inputs.plate
    shape = plate.shape[:2]
    fallen = [int(i) for i in inputs.expected.get("fallen", [1, 2])]
    direction = -1 if str(inputs.expected.get("fall_direction", "right")) == "left" else 1
    dominoes = {}
    for obj in inputs.objects:
        name = str(obj.get("name", ""))
        if name.startswith("domino"):
            dominoes[int(name.rsplit("_", 1)[-1])] = obj
    timing, source = domino_timing(inputs, fallen, abstract_clip)
    bg = plate.copy()
    for index in fallen:
        bg = inpaint(bg, rect_mask(shape, dominoes[index]["bbox"]))
    frames = []
    for t in range(n_frames):
        u = t / max(1, n_frames - 1)
        canvas = bg.copy()
        for index in sorted(
            fallen, reverse=True
        ):  # later dominoes first; the earlier one lands on top
            obj = dominoes[index]
            x0, y0, x1, y1 = obj["bbox"]
            start, end = timing[index]
            angle = FALL_END_ANGLE_DEG * smoothstep((u - start) / max(1e-6, end - start))
            pivot = (float(x1), float(y1)) if direction >= 0 else (float(x0), float(y1))
            matrix = cv2.getRotationMatrix2D(pivot, -direction * angle, 1.0)
            layer = np.zeros_like(plate)
            mask = rect_mask(shape, obj["bbox"])
            layer[mask] = plate[mask]
            canvas = paste_layer(canvas, layer, mask, matrix)
        frames.append(canvas)
    return frames, {
        "timing_fractions": {str(k): list(v) for k, v in timing.items()},
        "timing_source": source,
    }


def build_g21(inputs: ItemInputs, n_frames: int) -> tuple[list[np.ndarray], dict[str, Any]]:
    plate = inputs.plate
    shape = plate.shape[:2]
    door = next(o for o in inputs.objects if o.get("role") == "occluder")
    x0, y0, x1, y1 = (int(v) for v in door["bbox"])
    bg = plate.copy()
    band_h = min(24, shape[0] - y1)
    if band_h > 0:
        band = plate[y1 : y1 + band_h, x0:x1]
        rows = y1 - y0
        tiles = []
        flip = False
        while sum(t.shape[0] for t in tiles) < rows:
            tiles.append(band[::-1] if flip else band)
            flip = not flip
        fill = np.concatenate(tiles, axis=0)[:rows][::-1]
        bg[y0:y1, x0:x1] = fill
    else:
        bg[y0:y1, x0:x1] = plate[y1 - 1 : y1, x0:x1]
    layer = np.zeros_like(plate)
    mask = rect_mask(shape, door["bbox"])
    layer[mask] = plate[mask]
    travel = float(shape[0] - y0)
    exit_frame = max(1, int(round(DOOR_EXIT_FRACTION * (n_frames - 1))))
    frames = []
    for t in range(n_frames):
        dy = travel * min(1.0, t / exit_frame)
        frames.append(paste_layer(bg.copy(), layer, mask, translation(0.0, dy)))
    return frames, {"door_travel_px": travel, "exit_frame": exit_frame}


def _slide_ball(
    inputs: ItemInputs,
    n_frames: int,
    ease_out: bool,
    rest_frames: int,
    arc_lengths: Sequence[float] | None = None,
) -> tuple[list[np.ndarray], dict[str, Any]]:
    """Composite the projectile along its analytic polyline.

    ``arc_lengths`` overrides the built-in easing with a supplied arc length per frame --
    the seam solver-owned motion drives.  The polyline itself is never touched, so the
    answer is identical whichever timing is used.
    """
    plate = inputs.plate
    shape = plate.shape[:2]
    ball = next(o for o in inputs.objects if o.get("role") == "projectile")
    radius = float(inputs.expected.get("ball_radius_fitted_px") or object_radius(ball))
    centre = np.asarray(ball["centroid"], dtype=np.float64)
    mask = circle_mask(shape, centre, radius + 1.5)
    bg = inpaint(plate, mask)
    layer = np.zeros_like(plate)
    layer[mask] = plate[mask]
    path = np.asarray(expected_path(inputs), dtype=np.float64)
    if len(path) < 2:
        raise ValueError(f"{inputs.family}: expected path has fewer than two points")
    residual = centre - path[0]
    seg = np.linalg.norm(np.diff(path, axis=0), axis=1)
    total = float(seg.sum())
    move_frames = max(1, n_frames - 1 - rest_frames)
    frames = []
    positions = []
    for t in range(n_frames):
        if arc_lengths is not None:
            s = float(arc_lengths[min(t, len(arc_lengths) - 1)])
        else:
            u = min(1.0, t / move_frames)
            s = total * (1.0 - (1.0 - u) ** 2 if ease_out else u)
        pos = polyline_position(path, s)
        taper = max(0.0, 1.0 - s / max(1e-6, 0.2 * total))
        pos = pos + residual * taper
        positions.append(pos.tolist())
        frames.append(
            paste_layer(bg.copy(), layer, mask, translation(pos[0] - centre[0], pos[1] - centre[1]))
        )
    return frames, {
        "path_length_px": total,
        "move_frames": move_frames,
        "positions": positions,
        "start_residual_px": float(np.linalg.norm(residual)),
        "timing": "supplied" if arc_lengths is not None else ("ease_out" if ease_out else "linear"),
    }


def build_o32(inputs: ItemInputs, n_frames: int) -> tuple[list[np.ndarray], dict[str, Any]]:
    return _slide_ball(inputs, n_frames, ease_out=True, rest_frames=BALL_REST_FRAMES)


def build_o15(inputs: ItemInputs, n_frames: int) -> tuple[list[np.ndarray], dict[str, Any]]:
    return _slide_ball(inputs, n_frames, ease_out=False, rest_frames=0)


def build_frames(
    inputs: ItemInputs, n_frames: int = NUM_FRAMES
) -> tuple[list[np.ndarray], dict[str, Any]]:
    """Render the natural positive for one item (frames + build metadata)."""
    if inputs.family == "O-24":
        abstract_clip = inputs.input_dir / "controls" / "abstract_gt.mp4"
        if not abstract_clip.exists():
            abstract_clip = inputs.input_dir / "abstract" / "ground_truth.mp4"
        return build_o24(inputs, n_frames, abstract_clip)
    if inputs.family == "G-21":
        return build_g21(inputs, n_frames)
    if inputs.family == "O-32":
        return build_o32(inputs, n_frames)
    if inputs.family == "O-15":
        return build_o15(inputs, n_frames)
    raise ValueError(f"no natural-control builder for family {inputs.family}")


def build_positive(
    input_dir: Path, n_frames: int = NUM_FRAMES, force: bool = False
) -> tuple[Path, dict[str, Any]]:
    """Ensure ``controls/natural_positive.mp4`` exists for an item; build it if missing."""
    input_dir = Path(input_dir)
    target = input_dir / "controls" / POSITIVE_NAME
    if target.exists() and not force:
        return target, {"built": False, "source": "existing"}
    inputs = load_inputs(input_dir)
    frames, meta = build_frames(inputs, n_frames)
    write_clip(frames, target)
    meta.update({"built": True, "frames": len(frames), "source": "ccnf_make_natural_controls"})
    logger.info(
        "%s: wrote %s (%d frames, %s)",
        inputs.family,
        target,
        len(frames),
        meta.get("timing_source", ""),
    )
    return target, meta


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--input-root", type=Path, default=Path("outputs/natural-alt/input"))
    parser.add_argument("--family", nargs="*", help="restrict to these families")
    parser.add_argument("--frames", type=int, default=NUM_FRAMES)
    parser.add_argument("--force", action="store_true", help="rebuild even if the clip exists")
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    dirs = sorted(p for p in args.input_root.iterdir() if (p / "layout.json").exists())
    if args.family:
        dirs = [d for d in dirs if d.name in args.family]
    if not dirs:
        logger.error("no prepared items under %s", args.input_root)
        return 1
    for input_dir in dirs:
        target, meta = build_positive(input_dir, args.frames, args.force)
        logger.info("%s -> %s %s", input_dir.name, target, "built" if meta["built"] else "kept")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
