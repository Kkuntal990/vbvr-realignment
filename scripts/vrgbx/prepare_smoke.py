#!/usr/bin/env python3
"""Prepare one exact-motion O-15 clip for V-RGBX's native forward renderer."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render-dir", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--frames", type=int, default=49)
    parser.add_argument("--start-frame", type=int, default=0)
    parser.add_argument("--fps", type=int, default=15)
    parser.add_argument("--width", type=int, default=832)
    parser.add_argument("--height", type=int, default=480)
    return parser.parse_args()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_video(path: Path, frames: list[np.ndarray], fps: int) -> None:
    if not frames:
        raise ValueError(f"no frames for {path}")
    height, width = frames[0].shape[:2]
    if any(frame.shape[:2] != (height, width) for frame in frames):
        raise ValueError(f"mixed frame sizes for {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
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
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "slow",
        "-crf",
        "12",
        "-pix_fmt",
        "yuv420p",
        str(path),
    ]
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    assert process.stdin is not None
    for frame in frames:
        process.stdin.write(np.ascontiguousarray(frame).tobytes())
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError(f"ffmpeg failed for {path}")


def read_video(path: Path) -> list[np.ndarray]:
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise FileNotFoundError(path)
    frames: list[np.ndarray] = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    if not frames:
        raise ValueError(f"no decoded frames in {path}")
    return frames


def read_aov(paths: list[Path], width: int, height: int) -> list[np.ndarray]:
    frames: list[np.ndarray] = []
    for path in paths:
        frame = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if frame is None:
            raise FileNotFoundError(path)
        if frame.shape[:2] != (height, width):
            raise ValueError(f"{path}: got {frame.shape[1]}x{frame.shape[0]}")
        frames.append(frame)
    return frames


def wide_reference(image: np.ndarray, width: int, height: int) -> np.ndarray:
    """Place the full square VIPE-style anchor in a native landscape frame.

    The Blender camera is vertically fitted, so its central ``height x height`` square
    has the same projection as the reviewed square plate. A blurred cover image fills
    only the extra side context; no task pixel is cropped or stretched.
    """
    source_height, source_width = image.shape[:2]
    cover_scale = max(width / source_width, height / source_height)
    cover = cv2.resize(
        image,
        (round(source_width * cover_scale), round(source_height * cover_scale)),
        interpolation=cv2.INTER_AREA,
    )
    y0 = (cover.shape[0] - height) // 2
    x0 = (cover.shape[1] - width) // 2
    canvas = cover[y0 : y0 + height, x0 : x0 + width].copy()
    canvas = cv2.GaussianBlur(canvas, (0, 0), sigmaX=24, sigmaY=24)

    fit_scale = min(width / source_width, height / source_height)
    fitted = cv2.resize(
        image,
        (round(source_width * fit_scale), round(source_height * fit_scale)),
        interpolation=cv2.INTER_AREA,
    )
    top = (height - fitted.shape[0]) // 2
    left = (width - fitted.shape[1]) // 2
    canvas[top : top + fitted.shape[0], left : left + fitted.shape[1]] = fitted
    return canvas


def tracking_centres(
    frames: list[np.ndarray], colour_rgb: list[float]
) -> tuple[list[list[float]], float]:
    # The compositor writes a Standard-view PNG. Tracking colours are authored as
    # linear RGB node values, so the stored PNG bytes are sRGB-encoded even though
    # the pass is otherwise un-tonemapped. Comparing the linear values directly to
    # those bytes makes every valid object disappear from the tracker.
    linear_rgb = np.asarray(colour_rgb, dtype=np.float32)
    srgb = np.where(
        linear_rgb <= 0.0031308,
        linear_rgb * 12.92,
        1.055 * np.power(linear_rgb, 1.0 / 2.4) - 0.055,
    )
    target_bgr = srgb[::-1] * 255.0
    centres: list[list[float]] = []
    areas: list[int] = []
    for frame in frames:
        distance = np.linalg.norm(frame.astype(np.float32) - target_bgr[None, None, :], axis=2)
        mask = (distance <= 3.5).astype(np.uint8)
        count, _, stats, centroids = cv2.connectedComponentsWithStats(mask, 8)
        valid = [index for index in range(1, count) if stats[index, cv2.CC_STAT_AREA] >= 8]
        if not valid:
            raise ValueError("billiard-ball tracking colour was not found")
        selected = max(valid, key=lambda index: stats[index, cv2.CC_STAT_AREA])
        centres.append([float(value) for value in centroids[selected]])
        areas.append(int(stats[selected, cv2.CC_STAT_AREA]))
    radius = float(np.sqrt(np.median(areas) / np.pi))
    return centres, radius


def main() -> None:
    args = parse_args()
    if args.frames < 2:
        raise ValueError("--frames must be at least 2")
    manifest_path = args.render_dir / "render_manifest.json"
    render_manifest = json.loads(manifest_path.read_text())
    if render_manifest["family"] != "O-15" or render_manifest["variant_id"] != "billiards_table":
        raise ValueError("this first V-RGBX gate is intentionally scoped to O-15 billiards")
    if render_manifest["renderer"]["gbuffer"]["normal_space"] != "camera":
        raise ValueError("V-RGBX requires camera-space normals")

    gbuffer = args.render_dir / "gbuffer"
    albedo_paths = sorted(gbuffer.glob("frame_*.basecolor.png"))
    normal_paths = sorted(gbuffer.glob("frame_*.normal.png"))
    tracking_paths = sorted(gbuffer.glob("frame_*.tracking.png"))
    counts = {len(albedo_paths), len(normal_paths), len(tracking_paths)}
    if len(counts) != 1 or not albedo_paths:
        raise ValueError(
            f"unaligned AOV counts: albedo={len(albedo_paths)}, normal={len(normal_paths)}, "
            f"tracking={len(tracking_paths)}"
        )
    source_count = len(albedo_paths)
    stop_frame = args.start_frame + args.frames
    if args.start_frame < 0 or stop_frame > source_count:
        raise ValueError(
            f"requested contiguous frames [{args.start_frame}, {stop_frame}) "
            f"from a {source_count}-frame render"
        )
    # V-RGBX has a native 49-frame window.  Keep a contiguous slice of the
    # source timeline instead of resampling the complete clip into that window:
    # resampling made the small billiard ball jump ~37 px per frame.
    indices = np.arange(args.start_frame, stop_frame, dtype=int)

    selected_albedo = read_aov([albedo_paths[index] for index in indices], args.width, args.height)
    selected_normal = read_aov([normal_paths[index] for index in indices], args.width, args.height)
    selected_tracking = read_aov(
        [tracking_paths[index] for index in indices], args.width, args.height
    )
    target_frames = read_video(args.render_dir / "ground_truth.mp4")
    if len(target_frames) != source_count:
        raise ValueError(f"RGB frames={len(target_frames)} but AOV frames={source_count}")
    selected_target = [target_frames[index] for index in indices]

    reference = cv2.imread(str(args.reference), cv2.IMREAD_COLOR)
    if reference is None:
        raise FileNotFoundError(args.reference)
    reference_wide = wide_reference(reference, args.width, args.height)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_video(args.output_dir / "albedo.mp4", selected_albedo, args.fps)
    write_video(args.output_dir / "normal.mp4", selected_normal, args.fps)
    write_video(args.output_dir / "target.mp4", selected_target, args.fps)
    cv2.imwrite(str(args.output_dir / "reference.png"), reference_wide)

    tracking_colour = render_manifest["renderer"]["gbuffer"]["tracking_colours"]["billiard_ball"]
    centres, radius = tracking_centres(selected_tracking, tracking_colour)
    path_extent = float(np.linalg.norm(np.ptp(np.asarray(centres), axis=0)))
    if path_extent < args.height * 0.2:
        raise ValueError(f"selected reference has insufficient motion: {path_extent:.1f}px")

    report = {
        "schema": "vbvr-vrgbx-smoke/v1",
        "family": "O-15",
        "variant": "billiards_table",
        "official_model": "aleafy/V-RGBX",
        "mode": "forward-only, reference + randomly interleaved albedo/camera-normal",
        "source_frames": source_count,
        "selected_indices_zero_based": indices.tolist(),
        "target_frames": args.frames,
        "resolution": [args.width, args.height],
        "fps": args.fps,
        "reference": str(args.reference),
        "reference_sha256": sha256(args.reference),
        "render_manifest": str(manifest_path),
        "render_manifest_sha256": sha256(manifest_path),
        "expected_centres": centres,
        "expected_radius_px": radius,
        "expected_path_extent_px": path_extent,
        "conditioning_schedule": "random interleave over available modalities; edit_type=None",
    }
    (args.output_dir / "manifest.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
