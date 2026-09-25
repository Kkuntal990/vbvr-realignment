#!/usr/bin/env python3
"""Build an exact natural-RGB Arm C control from a photographic O-32 anchor.

The abstract VBVR movie is used only to recover the ball's temporal progress.  Its
pixels never enter the output.  The ball is extracted from the natural anchor and
composited along the anchor's own ordered blue guide pieces, so the resulting movie
provides a video model with natural appearance, task colour, and an exact motion
timeline in one aligned RGB condition.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Iterable, Sequence

import cv2
import numpy as np
from PIL import Image


def sha256(path: Path) -> str:
    """Return the SHA-256 digest of one file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fit_cover(image: np.ndarray, width: int, height: int) -> np.ndarray:
    """Centre-crop to the target aspect ratio and resize without stretching."""
    source_height, source_width = image.shape[:2]
    source_ratio = source_width / source_height
    target_ratio = width / height
    if source_ratio > target_ratio:
        crop_width = int(round(source_height * target_ratio))
        x0 = (source_width - crop_width) // 2
        image = image[:, x0 : x0 + crop_width]
    elif source_ratio < target_ratio:
        crop_height = int(round(source_width / target_ratio))
        y0 = (source_height - crop_height) // 2
        image = image[y0 : y0 + crop_height]
    return cv2.resize(image, (width, height), interpolation=cv2.INTER_AREA)


def red_mask(frame: np.ndarray) -> np.ndarray:
    """Return a mask for the saturated red task object in one BGR frame."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    low = cv2.inRange(hsv, (0, 95, 70), (14, 255, 255))
    high = cv2.inRange(hsv, (165, 95, 70), (180, 255, 255))
    return cv2.morphologyEx(low | high, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))


def blue_mask(frame: np.ndarray) -> np.ndarray:
    """Return a mask for saturated blue task guides in one BGR frame."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    # Do not close this mask: neighbouring curved modules intentionally touch at
    # full resolution, and closing silently changes the task-bearing object count.
    return cv2.inRange(hsv, (88, 90, 45), (142, 255, 255))


def components(mask: np.ndarray, minimum_area: int) -> list[dict[str, Any]]:
    """Return connected components sorted later by a task-aware chain."""
    count, _, stats, centroids = cv2.connectedComponentsWithStats(mask)
    result: list[dict[str, Any]] = []
    for index in range(1, count):
        area = int(stats[index, cv2.CC_STAT_AREA])
        if area < minimum_area:
            continue
        result.append(
            {
                "area": area,
                "centroid": np.asarray(centroids[index], dtype=np.float64),
                "bbox": [int(value) for value in stats[index, :4]],
            }
        )
    return result


def largest_centroid(mask: np.ndarray, minimum_area: int = 20) -> np.ndarray:
    """Return the centroid of the largest valid component."""
    found = components(mask, minimum_area)
    if not found:
        raise RuntimeError("required coloured object was not detected")
    return max(found, key=lambda component: component["area"])["centroid"]


def chain_from(start: np.ndarray, points: Sequence[np.ndarray]) -> list[np.ndarray]:
    """Order guide-piece centroids by greedy adjacency from the ball start."""
    remaining = [np.asarray(point, dtype=np.float64) for point in points]
    ordered: list[np.ndarray] = []
    cursor = np.asarray(start, dtype=np.float64)
    while remaining:
        index = min(
            range(len(remaining)), key=lambda i: float(np.linalg.norm(remaining[i] - cursor))
        )
        cursor = remaining.pop(index)
        ordered.append(cursor)
    return ordered


def split_blue_centroids(
    mask: np.ndarray, expected_count: int | None = None
) -> tuple[list[np.ndarray], int]:
    """Separate touching blue modules with the smallest successful erosion kernel."""
    candidates: list[tuple[list[dict[str, Any]], int]] = []
    for kernel_size in (1, 3, 5, 7, 9, 11):
        eroded = mask
        if kernel_size > 1:
            eroded = cv2.erode(mask, np.ones((kernel_size, kernel_size), np.uint8))
        found = components(eroded, minimum_area=18)
        candidates.append((found, kernel_size))
        if expected_count is not None and len(found) == expected_count:
            return [component["centroid"] for component in found], kernel_size
    if expected_count is None:
        found, kernel_size = max(candidates, key=lambda candidate: len(candidate[0]))
        return [component["centroid"] for component in found], kernel_size
    counts = {kernel: len(found) for found, kernel in candidates}
    raise RuntimeError(f"could not split {expected_count} blue guides; observed {counts}")


def read_video(path: Path) -> tuple[list[np.ndarray], float]:
    """Decode a video into BGR frames and return its frame rate."""
    capture = cv2.VideoCapture(str(path))
    fps = float(capture.get(cv2.CAP_PROP_FPS))
    frames: list[np.ndarray] = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    if not frames or fps <= 0:
        raise RuntimeError(f"could not decode {path}")
    return frames, fps


def write_video(frames: Iterable[np.ndarray], path: Path, fps: float, crf: int = 12) -> None:
    """Write BGR frames as browser-compatible H.264."""
    frames = list(frames)
    if not frames:
        raise ValueError("cannot write an empty video")
    height, width = frames[0].shape[:2]
    path.parent.mkdir(parents=True, exist_ok=True)
    process = subprocess.Popen(  # noqa: S603
        [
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
        ],
        stdin=subprocess.PIPE,
    )
    assert process.stdin is not None
    for frame in frames:
        process.stdin.write(np.ascontiguousarray(frame, dtype=np.uint8).tobytes())
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError(f"ffmpeg failed writing {path}")


def monotonic_progress(centroids: Sequence[np.ndarray]) -> np.ndarray:
    """Convert tracked centroids into monotonic cumulative path progress."""
    points = np.asarray(centroids, dtype=np.float64)
    if len(points) < 2:
        raise ValueError("at least two tracked positions are required")
    steps = np.linalg.norm(np.diff(points, axis=0), axis=1)
    # Compression noise during a rest can add tiny apparent motion.  Ignore subpixel steps.
    steps[steps < 0.75] = 0.0
    cumulative = np.concatenate([[0.0], np.cumsum(steps)])
    if cumulative[-1] <= 0:
        raise RuntimeError("tracked object never moves")
    return cumulative / cumulative[-1]


def polyline_position(path: np.ndarray, progress: float) -> np.ndarray:
    """Return the point at normalized arc length ``progress`` on a polyline."""
    segments = np.linalg.norm(np.diff(path, axis=0), axis=1)
    cumulative = np.concatenate([[0.0], np.cumsum(segments)])
    if cumulative[-1] <= 0:
        raise ValueError("natural guide path has zero length")
    distance = float(np.clip(progress, 0.0, 1.0)) * cumulative[-1]
    index = int(np.searchsorted(cumulative, distance, side="right") - 1)
    index = min(max(index, 0), len(segments) - 1)
    local = 0.0 if segments[index] <= 1e-9 else (distance - cumulative[index]) / segments[index]
    return path[index] + local * (path[index + 1] - path[index])


def filled_largest_component(mask: np.ndarray) -> np.ndarray:
    """Fill the contour of the largest foreground component."""
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        raise RuntimeError("no contour found for natural ball")
    result = np.zeros_like(mask)
    cv2.drawContours(result, [max(contours, key=cv2.contourArea)], -1, 255, thickness=-1)
    return cv2.morphologyEx(result, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))


def translate_layer(layer: np.ndarray, dx: float, dy: float) -> np.ndarray:
    """Translate an image-sized layer without wrapping."""
    matrix = np.asarray([[1.0, 0.0, dx], [0.0, 1.0, dy]], dtype=np.float32)
    return cv2.warpAffine(
        layer,
        matrix,
        (layer.shape[1], layer.shape[0]),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=0,
    )


def composite_ball(
    background: np.ndarray,
    ball_layer: np.ndarray,
    ball_alpha: np.ndarray,
    centre: np.ndarray,
    start: np.ndarray,
    radius: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Add a soft contact shadow and the translated natural ball to one frame."""
    dx, dy = centre - start
    canvas = background.copy()
    shadow = np.zeros(background.shape[:2], dtype=np.uint8)
    shadow_centre = (int(round(centre[0] + 0.16 * radius)), int(round(centre[1] + 0.20 * radius)))
    cv2.ellipse(
        shadow,
        shadow_centre,
        (max(2, int(round(radius * 0.90))), max(2, int(round(radius * 0.38)))),
        8.0,
        0.0,
        360.0,
        90,
        -1,
    )
    shadow = cv2.GaussianBlur(shadow, (0, 0), max(1.0, radius * 0.22))
    shade = shadow.astype(np.float32)[..., None] / 255.0
    canvas = np.clip(canvas.astype(np.float32) * (1.0 - 0.34 * shade), 0, 255).astype(np.uint8)

    moved_layer = translate_layer(ball_layer, float(dx), float(dy))
    moved_alpha = (
        translate_layer(ball_alpha, float(dx), float(dy)).astype(np.float32)[..., None] / 255.0
    )
    composed = (
        canvas.astype(np.float32) * (1.0 - moved_alpha)
        + moved_layer.astype(np.float32) * moved_alpha
    )
    return np.clip(composed, 0, 255).astype(np.uint8), moved_alpha[..., 0] > 0.05


def colour_summary(frame: np.ndarray, mask: np.ndarray) -> dict[str, list[float]]:
    """Record median RGB and HSV for an answer-bearing colour region."""
    pixels = frame[mask > 0]
    if not len(pixels):
        raise RuntimeError("colour summary received an empty mask")
    rgb = np.median(pixels[:, ::-1], axis=0)
    hsv_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    hsv = np.median(hsv_frame[mask > 0], axis=0)
    return {
        "median_rgb": [round(float(value), 2) for value in rgb],
        "median_hsv_opencv": [round(float(value), 2) for value in hsv],
    }


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--anchor", type=Path, required=True)
    parser.add_argument("--abstract-video", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--family", default="O-32")
    parser.add_argument("--variant", default="tabletop_raceway_photo_v2")
    parser.add_argument("--width", type=int, default=832)
    parser.add_argument("--height", type=int, default=480)
    parser.add_argument("--frames", type=int, default=81)
    parser.add_argument("--fps", type=float, default=16.0)
    return parser.parse_args()


def main() -> int:
    """Prepare one Arm C RGB control, masks, and an auditable manifest."""
    args = parse_args()
    if args.family != "O-32":
        raise ValueError("this first implementation is intentionally scoped to O-32")
    if (args.frames - 1) % 8:
        raise ValueError("LTX requires an 8k+1 frame count")
    if args.width % 32 or args.height % 32:
        raise ValueError("LTX width and height must be divisible by 32")
    for path in (args.anchor, args.abstract_video):
        if not path.is_file():
            raise FileNotFoundError(path)

    destination = args.output_root / args.family / "00" / "variants" / args.variant
    destination.mkdir(parents=True, exist_ok=True)
    anchor_original = cv2.imread(str(args.anchor), cv2.IMREAD_COLOR)
    if anchor_original is None:
        raise RuntimeError(f"could not decode {args.anchor}")
    anchor = fit_cover(anchor_original, args.width, args.height)
    reference_path = destination / "reference.png"
    cv2.imwrite(str(reference_path), anchor)
    shutil.copy2(args.anchor, destination / "reference_source.png")

    abstract_frames, abstract_fps = read_video(args.abstract_video)
    abstract_ball_centres = [
        largest_centroid(red_mask(frame), minimum_area=20) for frame in abstract_frames
    ]
    source_progress = monotonic_progress(abstract_ball_centres)
    source_times = np.arange(len(source_progress), dtype=np.float64) / abstract_fps
    target_times = np.arange(args.frames, dtype=np.float64) / args.fps
    target_progress = np.interp(target_times, source_times, source_progress, right=1.0)
    target_progress = np.maximum.accumulate(target_progress)

    abstract_blue_points, _ = split_blue_centroids(blue_mask(abstract_frames[0]))
    natural_blue = blue_mask(anchor)
    natural_blue_points, split_kernel = split_blue_centroids(
        natural_blue, expected_count=len(abstract_blue_points)
    )
    natural_ball_raw = red_mask(anchor)
    natural_ball = filled_largest_component(natural_ball_raw)
    start = largest_centroid(natural_ball, minimum_area=100)
    guide_points = chain_from(start, natural_blue_points)
    natural_path = np.asarray([start, *guide_points], dtype=np.float64)

    contour = max(
        cv2.findContours(natural_ball, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0],
        key=cv2.contourArea,
    )
    (_, _), radius = cv2.minEnclosingCircle(contour)
    # The photographic ball casts a shadow wider than its saturated-red mask.  Erasing
    # only the ball leaves a dark stationary "second ball" once the layer moves.  Remove
    # the complete ball neighbourhood while protecting the neighbouring blue guide and
    # a small safety margin around it.
    erase = np.zeros(anchor.shape[:2], dtype=np.uint8)
    cv2.circle(
        erase,
        (int(round(start[0])), int(round(start[1]))),
        int(round(radius * 2.20)),
        255,
        -1,
    )
    protected_blue = cv2.dilate(natural_blue, np.ones((7, 7), np.uint8))
    erase[protected_blue > 0] = 0
    # Telea inpainting propagated the adjacent guide's dark edge into the vacated
    # circle, manufacturing a stationary brown "ball".  This plate is locally flat,
    # so use real nearby tabletop texture as the donor and feather only the erased
    # neighbourhood.  The protected task guide is copied byte-for-byte.
    donor_offset = int(round(radius * 4.0))
    donor = translate_layer(anchor, float(donor_offset), 0.0)
    erase_alpha = cv2.GaussianBlur(erase, (0, 0), 2.0).astype(np.float32)[..., None] / 255.0
    background = np.clip(
        anchor.astype(np.float32) * (1.0 - erase_alpha) + donor.astype(np.float32) * erase_alpha,
        0,
        255,
    ).astype(np.uint8)
    ball_layer = np.zeros_like(anchor)
    ball_layer[natural_ball > 0] = anchor[natural_ball > 0]
    ball_alpha = cv2.GaussianBlur(natural_ball, (0, 0), 0.75)

    frames: list[np.ndarray] = []
    masks: list[np.ndarray] = []
    positions: list[list[float]] = []
    for index, progress in enumerate(target_progress):
        centre = polyline_position(natural_path, float(progress))
        positions.append([round(float(value), 4) for value in centre])
        if index == 0:
            frame = anchor.copy()
            moved_ball = natural_ball > 0
        else:
            frame, moved_ball = composite_ball(
                background, ball_layer, ball_alpha, centre, start, float(radius)
            )
        task_mask = (natural_blue > 0) | moved_ball
        frames.append(frame)
        masks.append(np.repeat((task_mask.astype(np.uint8) * 255)[..., None], 3, axis=2))

    control_path = destination / "arm_c_rgb.mp4"
    write_video(frames, control_path, args.fps)
    shutil.copy2(control_path, destination / "control_padded.mp4")
    write_video(masks, destination / "task_mask.mp4", args.fps, crf=0)
    Image.fromarray(cv2.cvtColor(frames[-1], cv2.COLOR_BGR2RGB)).save(destination / "final.png")

    prompt = (
        "Locked straight-down photorealistic video of a real tabletop physics demonstration. "
        "Exactly one glossy red ball rolls smoothly from its starting point along the complete "
        "J-shaped row of separate blue modular guide pieces and comes to rest at the far end. "
        "Preserve the exact guide count, arrangement, saturated red and blue object colours, "
        "trajectory, timing, and final resting point in the RGB control video. The blue guides "
        "remain fixed and separate. Do not create connecting rails, grooves, machinery, repeated "
        "patterns, or additional objects. Natural materials, coherent contact shadow, physically "
        "plausible rolling, stable camera, realistic daylight and lens response."
    )
    item = {
        "family": args.family,
        "sample_index": 0,
        "variant_id": args.variant,
        "task": "rolling ball on a curved path",
        "fps": args.fps,
        "num_frames": args.frames,
        "width": args.width,
        "height": args.height,
        "prompt": prompt,
        "reference": str(reference_path.relative_to(args.output_root)),
        "control": str(control_path.relative_to(args.output_root)),
        "control_padded": str((destination / "control_padded.mp4").relative_to(args.output_root)),
        "task_mask": str((destination / "task_mask.mp4").relative_to(args.output_root)),
        "conditioning_contract": {
            "appearance_anchor": "high-quality photographic reference.png at frame zero",
            "motion_and_colour": "complete deterministic natural Arm C RGB video",
            "abstract_pixels_reach_model": False,
            "abstract_use": "temporal progress extraction only",
        },
        "colour_targets": {
            "ball": colour_summary(anchor, natural_ball),
            "guides": colour_summary(anchor, natural_blue),
        },
        "geometry": {
            "guide_count": len(guide_points),
            "guide_split_erosion_kernel": split_kernel,
            "ball_start_xy": [round(float(value), 4) for value in start],
            "ball_radius_px": round(float(radius), 4),
            "natural_path_xy": [
                [round(float(value), 4) for value in point] for point in natural_path
            ],
            "output_positions_xy": positions,
        },
        "provenance": {
            "anchor_source": str(args.anchor),
            "anchor_source_sha256": sha256(args.anchor),
            "reference_sha256": sha256(reference_path),
            "abstract_video": str(args.abstract_video),
            "abstract_video_sha256": sha256(args.abstract_video),
            "arm_c_rgb_sha256": sha256(control_path),
        },
    }
    (destination / "arm_c_manifest.json").write_text(json.dumps(item, indent=2) + "\n")
    batch = {
        "design": "high-quality natural anchor + deterministic Arm C RGB motion/colour control",
        "items": [item],
    }
    (args.output_root / "smoke_manifest.json").write_text(json.dumps(batch, indent=2) + "\n")
    print(
        json.dumps(
            {"status": "prepared", "output": str(destination), "guide_count": len(guide_points)}
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
