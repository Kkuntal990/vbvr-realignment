#!/usr/bin/env python3
"""Convert natural Arm C timelines into appearance-free LTX motion-track guides.

Arm C is used as a source of object coordinates only.  The model receives neither
the Arm C RGB frames nor abstract VBVR pixels: it receives a high-quality natural
first frame plus the sparse coloured trails expected by the official LTX-2.3
Motion-Track-Control IC-LoRA.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import shutil
import subprocess
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

MODEL_ID = "Lightricks/LTX-2.3"
CONTROL_MODEL_ID = "Lightricks/LTX-2.3-22b-IC-LoRA-Motion-Track-Control"
OUTPUT_FRAMES = 81
FPS = 16.0

ITEMS: dict[str, dict[str, Any]] = {
    "G-12": {
        "variant": "allotment_plots",
        "task": "ordered collection by a garden rover",
        "size": (768, 768),
        "prompt": (
            "Locked straight-down documentary video of a real autonomous garden rover in a "
            "10-by-10 community allotment. Exactly one small beige rover drives cell by cell "
            "along the supplied trajectory, collects the three produce bundles in order so "
            "each disappears only when reached, then stops on the muted red destination pad. "
            "Preserve the complete grid, start pad, destination pad, item positions and object "
            "colours from the photograph. Real soil, timber, gravel and soft overcast daylight; "
            "physically plausible wheel motion. The same single rover remains visually coherent "
            "throughout, and the overhead camera stays stable."
        ),
    },
    "O-15": {
        "variant": "billiards_table",
        "task": "six elastic billiard-ball reflections",
        "size": (768, 768),
        "prompt": (
            "Locked overhead live-action photograph of a real vintage billiards table. Exactly "
            "one glossy green billiard ball is struck from the photographed starting point, "
            "rolls smoothly over dark-green wool, follows the supplied multi-bounce trajectory, "
            "reflects naturally from the rubber cushions six times, and stops at the final wall. "
            "The six pockets, hardwood rails and table geometry remain unchanged. Realistic "
            "rolling spin, elastic impacts, coherent reflections and contact shadow. The same "
            "single ball remains visually coherent throughout on clear, unmarked felt."
        ),
    },
    "O-17": {
        "variant": "watercolour_paper",
        "task": "subtractive colour merging",
        "size": (768, 768),
        "prompt": (
            "Locked straight-down macro photograph of two real wet watercolor blooms on taped "
            "cold-press paper. The darker burnt-coral pool and lighter rose-coral pool move toward "
            "one another along the two supplied trajectories under a gentle controlled paper tilt. "
            "They touch, wick together through the paper fibres and finish as one fully merged "
            "blue-green subtractive mixture at the midpoint. Preserve the paper, tape, wood, "
            "initial pigment positions and colours. Natural capillary flow and wet sheen. The two "
            "original pools remain coherent until contact and then become one coherent pool."
        ),
    },
    "O-18": {
        "variant": "aquarium_tank",
        "task": "glass refraction path",
        "size": (768, 768),
        "prompt": (
            "Locked overhead documentary video of a real tabletop optics experiment. One narrow "
            "white laser beam from the photographed metal emitter enters the clear glass at the "
            "same incidence point. As the laser power rises, its refracted path becomes visible "
            "progressively from the interface to the far end along the supplied track, bending "
            "toward the normal by the physically correct small angle. Preserve the tank, emitter, "
            "glass boundary and workbench. Real glass reflections, one coherent beam and "
            "restrained optical glow."
        ),
    },
    "O-32": {
        "variant": "tabletop_raceway",
        "task": "rolling ball on a curved marked route",
        # Two-stage IC-LoRA downsamples by 2 before the VAE, so both output
        # dimensions must be divisible by 128. 896x512 closely preserves the
        # 832x480 source aspect ratio without stretching the photographic anchor.
        "size": (896, 512),
        "prompt": (
            "Locked straight-down photorealistic video of a real tabletop physics demonstration. "
            "Exactly one glossy red ball rolls smoothly from its photographed starting point along "
            "the supplied J-shaped trajectory marked by nine separate blue modular guide pieces "
            "and comes to rest at the far end. Preserve the guide count, arrangement, saturated "
            "red and blue colours, concrete worktop and stable camera. The blue markers never move "
            "or join. Natural rolling, contact shadow, daylight and lens response. The same single "
            "ball remains visually coherent throughout on the unchanged worktop."
        ),
    },
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_video(path: Path) -> tuple[list[np.ndarray], float]:
    """Decode an RGB video and its frame rate."""
    capture = cv2.VideoCapture(str(path))
    fps = float(capture.get(cv2.CAP_PROP_FPS))
    frames: list[np.ndarray] = []
    while True:
        ok, bgr = capture.read()
        if not ok:
            break
        frames.append(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
    capture.release()
    if not frames:
        raise RuntimeError(f"no frames decoded from {path}")
    if fps <= 0:
        raise RuntimeError(f"invalid frame rate {fps} in {path}")
    return frames, fps


def write_video(frames: Iterable[np.ndarray], path: Path, fps: float, crf: int = 12) -> None:
    """Encode RGB frames to browser-compatible H.264."""
    path.parent.mkdir(parents=True, exist_ok=True)
    process = subprocess.Popen(  # noqa: S603
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "image2pipe",
            "-vcodec",
            "png",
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
            str(path),
        ],
        stdin=subprocess.PIPE,
    )
    assert process.stdin is not None
    for frame in frames:
        buffer = io.BytesIO()
        Image.fromarray(frame).save(buffer, format="PNG")
        process.stdin.write(buffer.getvalue())
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError(f"ffmpeg failed writing {path}")


def largest_centroid(mask: np.ndarray, min_area: int) -> np.ndarray | None:
    """Centroid of the largest component meeting ``min_area``."""
    count, _labels, stats, centroids = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    candidates = [index for index in range(1, count) if stats[index, cv2.CC_STAT_AREA] >= min_area]
    if not candidates:
        return None
    selected = max(candidates, key=lambda index: stats[index, cv2.CC_STAT_AREA])
    return centroids[selected]


def fill_missing(track: Sequence[np.ndarray | None]) -> np.ndarray:
    """Linearly interpolate missing coordinates and reject an entirely empty track."""
    result = np.full((len(track), 2), np.nan, dtype=np.float64)
    for index, point in enumerate(track):
        if point is not None:
            result[index] = point
    for axis in range(2):
        valid = np.isfinite(result[:, axis])
        if not valid.any():
            raise RuntimeError("track contains no measured coordinates")
        result[:, axis] = np.interp(
            np.arange(len(result)), np.flatnonzero(valid), result[valid, axis]
        )
    return result


def extract_g12(frames: Sequence[np.ndarray]) -> list[np.ndarray]:
    """Track the beige garden rover, excluding smaller similarly coloured rewards."""
    target = np.asarray([189.0, 175.0, 154.0])
    previous = np.asarray([146.0, 227.0])
    measured: list[np.ndarray | None] = []
    for frame in frames:
        distance = np.linalg.norm(frame.astype(np.float32) - target, axis=2)
        mask = distance < 35.0
        count, _labels, stats, centroids = cv2.connectedComponentsWithStats(
            mask.astype(np.uint8), 8
        )
        candidates = [
            centroids[index] for index in range(1, count) if stats[index, cv2.CC_STAT_AREA] >= 700
        ]
        point = (
            min(candidates, key=lambda item: np.linalg.norm(item - previous))
            if candidates
            else None
        )
        if point is not None:
            previous = point
        measured.append(point)
    return [fill_missing(measured)]


def extract_o15(frames: Sequence[np.ndarray]) -> list[np.ndarray]:
    """Track the bright green billiard ball independent of the darker felt."""
    measured: list[np.ndarray | None] = []
    for frame in frames:
        hsv = cv2.cvtColor(frame, cv2.COLOR_RGB2HSV)
        mask = (
            (hsv[:, :, 0] > 35) & (hsv[:, :, 0] < 85) & (hsv[:, :, 1] > 120) & (hsv[:, :, 2] > 120)
        )
        ys, xs = np.where(mask)
        measured.append(np.asarray([xs.mean(), ys.mean()]) if len(xs) >= 100 else None)
    return [fill_missing(measured)]


def extract_o17(frames: Sequence[np.ndarray]) -> list[np.ndarray]:
    """Track both pigments until they converge into the mixed region."""
    previous = [np.asarray([418.0, 359.0]), np.asarray([332.0, 741.0])]
    tracks: list[list[np.ndarray | None]] = [[], []]
    for frame in frames:
        hsv = cv2.cvtColor(frame, cv2.COLOR_RGB2HSV)
        red = (
            ((hsv[:, :, 0] < 15) | (hsv[:, :, 0] > 170)) & (hsv[:, :, 1] > 40) & (hsv[:, :, 2] > 80)
        )
        cyan = (
            (hsv[:, :, 0] >= 80) & (hsv[:, :, 0] <= 105) & (hsv[:, :, 1] > 60) & (hsv[:, :, 2] > 70)
        )
        region = np.zeros_like(red)
        region[140:890, 140:890] = True
        task = (red | cyan) & region
        count, _labels, stats, centroids = cv2.connectedComponentsWithStats(
            task.astype(np.uint8), 8
        )
        candidates = [
            centroids[index] for index in range(1, count) if stats[index, cv2.CC_STAT_AREA] >= 5000
        ]
        if len(candidates) >= 2:
            first = min(candidates, key=lambda item: np.linalg.norm(item - previous[0]))
            remaining = [item for item in candidates if not np.array_equal(item, first)]
            second = min(remaining, key=lambda item: np.linalg.norm(item - previous[1]))
            current = [first, second]
        elif len(candidates) == 1:
            current = [candidates[0], candidates[0]]
        else:
            current = [None, None]
        for index, point in enumerate(current):
            tracks[index].append(point)
            if point is not None:
                previous[index] = point
    return [fill_missing(track) for track in tracks]


def extract_o18(frames: Sequence[np.ndarray]) -> list[np.ndarray]:
    """Track the growing tip of the refracted laser, not its RGB pixels."""
    measured: list[np.ndarray | None] = []
    start = np.asarray([512.0, 512.0])
    for frame in frames:
        hsv = cv2.cvtColor(frame, cv2.COLOR_RGB2HSV)
        bright = (hsv[:, :, 1] < 70) & (hsv[:, :, 2] > 170)
        ys, xs = np.where(bright)
        keep = (xs >= 480) & (xs <= 580) & (ys >= 570) & (ys <= 910)
        ys, xs = ys[keep], xs[keep]
        if not len(ys):
            measured.append(start)
            continue
        bottom = int(ys.max())
        near_tip = xs[ys >= bottom - 4]
        measured.append(np.asarray([float(np.median(near_tip)), float(bottom)]))
    # A stationary point keeps the physical interface anchored while the other track grows.
    return [fill_missing(measured), np.repeat(start[None, :], len(frames), axis=0)]


def extract_o32(frames: Sequence[np.ndarray]) -> list[np.ndarray]:
    """Track the saturated red ball in the natural Arm C control."""
    measured: list[np.ndarray | None] = []
    for frame in frames:
        hsv = cv2.cvtColor(frame, cv2.COLOR_RGB2HSV)
        mask = (
            (hsv[:, :, 1] > 100)
            & (hsv[:, :, 2] > 70)
            & ((hsv[:, :, 0] < 12) | (hsv[:, :, 0] > 165))
        )
        measured.append(largest_centroid(mask, 100))
    return [fill_missing(measured)]


EXTRACTORS: dict[str, Callable[[Sequence[np.ndarray]], list[np.ndarray]]] = {
    "G-12": extract_g12,
    "O-15": extract_o15,
    "O-17": extract_o17,
    "O-18": extract_o18,
    "O-32": extract_o32,
}


def resample_track(track: np.ndarray, count: int) -> np.ndarray:
    """Resample a complete track over normalized time, preserving holds and timing."""
    if len(track) < 2 or count < 2:
        raise ValueError("tracks and outputs must each contain at least two points")
    source_t = np.linspace(0.0, 1.0, len(track))
    output_t = np.linspace(0.0, 1.0, count)
    return np.column_stack([np.interp(output_t, source_t, track[:, axis]) for axis in range(2)])


def estimate_homography(source: np.ndarray, target: np.ndarray) -> tuple[np.ndarray, int, int]:
    """Register the renderer first frame to its photographic edit."""
    sift = cv2.SIFT_create(nfeatures=8000)
    source_gray = cv2.cvtColor(source, cv2.COLOR_RGB2GRAY)
    target_gray = cv2.cvtColor(target, cv2.COLOR_RGB2GRAY)
    source_keys, source_desc = sift.detectAndCompute(source_gray, None)
    target_keys, target_desc = sift.detectAndCompute(target_gray, None)
    if source_desc is None or target_desc is None:
        raise RuntimeError("SIFT found no descriptors for anchor registration")
    pairs = cv2.BFMatcher().knnMatch(source_desc, target_desc, k=2)
    good = [first for first, second in pairs if first.distance < 0.7 * second.distance]
    if len(good) < 12:
        raise RuntimeError(f"only {len(good)} reliable anchor matches")
    source_points = np.float32([source_keys[match.queryIdx].pt for match in good])
    target_points = np.float32([target_keys[match.trainIdx].pt for match in good])
    homography, inlier_mask = cv2.findHomography(source_points, target_points, cv2.RANSAC, 4.0)
    if homography is None or inlier_mask is None or int(inlier_mask.sum()) < 12:
        raise RuntimeError("anchor homography did not meet the inlier gate")
    return homography, len(good), int(inlier_mask.sum())


def transform_tracks(
    tracks: Sequence[np.ndarray],
    homography: np.ndarray,
    width: int,
    height: int,
    target_shape: tuple[int, int],
) -> list[np.ndarray]:
    """Map Arm C points through anchor registration and final output resizing."""
    target_height, target_width = target_shape
    scale = min(width / target_width, height / target_height)
    offset_x = (width - target_width * scale) / 2.0
    offset_y = (height - target_height * scale) / 2.0
    resize = np.asarray([[scale, 0.0, offset_x], [0.0, scale, offset_y], [0.0, 0.0, 1.0]])
    mapping = resize @ homography
    transformed: list[np.ndarray] = []
    for track in tracks:
        homogeneous = np.column_stack([track, np.ones(len(track))])
        mapped = (mapping @ homogeneous.T).T
        mapped = mapped[:, :2] / mapped[:, 2:3]
        mapped[:, 0] = np.clip(mapped[:, 0], 0, width - 1)
        mapped[:, 1] = np.clip(mapped[:, 1], 0, height - 1)
        transformed.append(mapped)
    return transformed


def fit_reference(reference: np.ndarray, width: int, height: int) -> np.ndarray:
    """Resize without distortion and fill small margins by reflecting real pixels."""
    source_height, source_width = reference.shape[:2]
    scale = min(width / source_width, height / source_height)
    resized_width = round(source_width * scale)
    resized_height = round(source_height * scale)
    resized = cv2.resize(
        reference,
        (resized_width, resized_height),
        interpolation=cv2.INTER_LANCZOS4,
    )
    left = (width - resized_width) // 2
    right = width - resized_width - left
    top = (height - resized_height) // 2
    bottom = height - resized_height - top
    return cv2.copyMakeBorder(
        resized,
        top,
        bottom,
        left,
        right,
        borderType=cv2.BORDER_REFLECT_101,
    )


def age_colour(ratio: float) -> np.ndarray:
    """Official blue→green→yellow→red trail gradient, returned in RGB file order."""
    colour = np.zeros(3, dtype=np.float32)
    if ratio <= 1.0 / 3.0:
        value = ratio * 3.0
        colour[1], colour[2] = value, 1.0 - value
    elif ratio <= 2.0 / 3.0:
        value = (ratio - 1.0 / 3.0) * 3.0
        colour[0], colour[1] = value, 1.0
    else:
        value = (ratio - 2.0 / 3.0) * 3.0
        colour[0], colour[1] = 1.0, 1.0 - value
    # The official ComfyUI node swaps RGB→BGR before returning its IMAGE tensor.
    return np.round(colour[[2, 1, 0]] * 255).astype(np.uint8)


def render_motion_guide(tracks: Sequence[np.ndarray], width: int, height: int) -> list[np.ndarray]:
    """CPU equivalent of the official ``LTXVDrawTracks`` node."""
    count = max(len(track) for track in tracks)
    reference_short_side = 1080
    if height <= width:
        render_height = reference_short_side
        render_width = int(width * reference_short_side / height)
    else:
        render_width = reference_short_side
        render_height = int(height * reference_short_side / width)
    scale_x, scale_y = render_width / width, render_height / height
    frames: list[np.ndarray] = []
    for frame_index in range(count):
        canvas = np.zeros((render_height, render_width, 3), dtype=np.uint8)
        oldest = max(0, frame_index - 50)
        for age_index in range(oldest, frame_index + 1):
            age = frame_index - age_index
            ratio = 1.0 - age / 50.0
            radius = 2.0 + 6.0 * ratio
            colour = tuple(int(value) for value in age_colour(ratio))
            for track in tracks:
                if age_index >= len(track):
                    continue
                x, y = track[age_index]
                center = (round(float(x) * scale_x), round(float(y) * scale_y))
                cv2.circle(canvas, center, round(radius), colour, thickness=-1, lineType=cv2.LINE_8)
        frames.append(cv2.resize(canvas, (width, height), interpolation=cv2.INTER_LINEAR))
    return frames


def prepare_item(family: str, source_root: Path, output_root: Path) -> dict[str, Any]:
    spec = ITEMS[family]
    variant = str(spec["variant"])
    source = source_root / family / "00" / "variants" / variant
    destination = output_root / family / "00" / "variants" / variant
    destination.mkdir(parents=True, exist_ok=True)
    for filename in (
        "arm_c.mp4",
        "reference.png",
        "reference_source.png",
        "abstract_ground_truth.mp4",
    ):
        if not (source / filename).is_file():
            raise FileNotFoundError(source / filename)

    arm_frames, source_fps = read_video(source / "arm_c.mp4")
    source_reference = np.asarray(Image.open(source / "reference_source.png").convert("RGB"))
    natural_reference = np.asarray(Image.open(source / "reference.png").convert("RGB"))
    if source_reference.shape[:2] == natural_reference.shape[:2] == arm_frames[0].shape[:2]:
        homography, matches, inliers = np.eye(3), 0, 0
        registration = "identity"
    elif source_reference.shape[:2] == arm_frames[0].shape[:2]:
        homography, matches, inliers = estimate_homography(source_reference, natural_reference)
        registration = "sift-ransac-homography"
    else:
        # O-32's Arm C was already constructed directly at the final photo dimensions.
        if natural_reference.shape[:2] != arm_frames[0].shape[:2]:
            raise RuntimeError("Arm C and photographic anchor have incompatible geometry")
        homography, matches, inliers = np.eye(3), 0, 0
        registration = "identity-armc-to-anchor"

    width, height = spec["size"]
    tracks = [resample_track(track, OUTPUT_FRAMES) for track in EXTRACTORS[family](arm_frames)]
    tracks = transform_tracks(
        tracks,
        homography,
        int(width),
        int(height),
        natural_reference.shape[:2],
    )
    guide_frames = render_motion_guide(tracks, int(width), int(height))
    guide_path = destination / "motion_track_control.mp4"
    write_video(guide_frames, guide_path, FPS)
    Image.fromarray(guide_frames[0]).save(destination / "motion_track_first.png")
    Image.fromarray(guide_frames[len(guide_frames) // 2]).save(
        destination / "motion_track_middle.png"
    )
    Image.fromarray(guide_frames[-1]).save(destination / "motion_track_final.png")
    Image.fromarray(fit_reference(natural_reference, int(width), int(height))).save(
        destination / "reference.png"
    )
    shutil.copy2(source / "arm_c.mp4", destination / "arm_c.mp4")
    shutil.copy2(source / "abstract_ground_truth.mp4", destination / "abstract_ground_truth.mp4")

    serialised_tracks = [
        [{"x": round(float(x), 3), "y": round(float(y), 3)} for x, y in track] for track in tracks
    ]
    (destination / "tracks.json").write_text(json.dumps(serialised_tracks, indent=2) + "\n")
    record = {
        "family": family,
        "sample_index": 0,
        "variant_id": variant,
        "task": spec["task"],
        "prompt": spec["prompt"],
        "negative_prompt": (
            "CGI, illustration, animation, game graphics, synthetic render, object morphing, "
            "object duplication, disappearing subject, changed object colour, changed object "
            "count, wrong trajectory, impossible motion, camera movement, scene cut, added "
            "structures, text, watermark"
        ),
        "width": int(width),
        "height": int(height),
        "num_frames": OUTPUT_FRAMES,
        "fps": FPS,
        "reference": str((destination / "reference.png").relative_to(output_root)),
        "motion_control": str(guide_path.relative_to(output_root)),
        "tracks": str((destination / "tracks.json").relative_to(output_root)),
        "arm_c_review": str((destination / "arm_c.mp4").relative_to(output_root)),
        "abstract_ground_truth": str(
            (destination / "abstract_ground_truth.mp4").relative_to(output_root)
        ),
        "track_count": len(tracks),
        "source_arm_c_frames": len(arm_frames),
        "source_arm_c_fps": source_fps,
        "registration": {
            "method": registration,
            "reliable_matches": matches,
            "ransac_inliers": inliers,
            "homography": np.round(homography, 8).tolist(),
        },
        "conditioning_contract": {
            "appearance": "high-quality natural reference at frame zero, strength 1.0",
            "motion": "sparse point trails extracted from the natural Arm C state timeline",
            "colour": (
                "natural reference plus explicit semantic colour prompt; validated after generation"
            ),
            "arm_c_rgb_pixels_reach_model": False,
            "abstract_pixels_reach_model": False,
        },
        "provenance": {
            "reference_sha256": sha256(destination / "reference.png"),
            "motion_control_sha256": sha256(guide_path),
            "arm_c_sha256": sha256(source / "arm_c.mp4"),
        },
    }
    (destination / "control_report.json").write_text(json.dumps(record, indent=2) + "\n")
    return record


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--families", nargs="*", default=list(ITEMS))
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    unknown = sorted(set(args.families) - ITEMS.keys())
    if unknown:
        raise ValueError(f"unsupported smoke families: {unknown}")
    records = [prepare_item(family, args.source_root, args.output_root) for family in args.families]
    manifest = {
        "model_id": MODEL_ID,
        "control_model_id": CONTROL_MODEL_ID,
        "design": "natural first frame + appearance-free sparse tracks extracted from Arm C",
        "items": records,
    }
    args.output_root.mkdir(parents=True, exist_ok=True)
    (args.output_root / "smoke_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"prepared {len(records)} motion-track controls at {args.output_root}")


if __name__ == "__main__":
    main()
