#!/usr/bin/env python3
"""Stage a full-timeline, photo-anchored comparison without generating new motion.

All source frames are retained during 16 -> 24 fps nearest-frame resampling.
Cosmos receives separately encoded full edge and appearance controls, not sparse
tracks. Hosted editors receive the aligned full RGB clip and the same photograph.
Prior outputs are historical references, never matched model-only comparisons.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import subprocess
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

FAMILIES = ("G-12", "O-15", "O-17", "O-18", "O-32")
SCENES = {
    "G-12": "A real garden rover moving through a community allotment and collecting produce.",
    "O-15": "A real green billiard ball rolling and bouncing on a vintage billiards table.",
    "O-17": "Real wet coloured pigment pools moving and merging on textured watercolour paper.",
    "O-18": "A real tabletop glass optics experiment with a progressively visible light beam.",
    "O-32": "A real red ball rolling beside separate blue guides on a textured tabletop.",
}
NEGATIVE = (
    "cartoon, CGI, flicker, morphing, extra objects, disappearing objects, changed colours, "
    "added tracks, changed geometry, scene cuts, camera shake, text, watermark"
)


def sha256(path: Path) -> str:
    """Hash a staged input without exposing its contents."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def timeline_indices(count: int, source_fps: float, target_fps: int = 24) -> list[int]:
    """Resample timestamps without shortening the source or dropping source frames."""
    if count < 2 or not 0 < source_fps <= target_fps:
        raise ValueError("Expected a moving source with fps <= target fps; no silent decimation")
    length = math.ceil(count * target_fps / source_fps)
    indices = [min(count - 1, int(i * source_fps / target_fps)) for i in range(length)]
    if set(indices) != set(range(count)):
        raise ValueError("Resampling unexpectedly dropped source frames")
    return indices


def read_video(path: Path) -> tuple[list[np.ndarray], float]:
    """Decode a source in RGB and fail on empty clips."""
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS)
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    cap.release()
    if len(frames) < 2 or fps <= 0:
        raise ValueError(f"Invalid source video: {path}")
    return frames, fps


def restore_png_anchors(root: Path) -> None:
    """Restore original PNG anchors; FPS is handled by the inference wrapper."""
    manifest_path = root / "comparison_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    for item in manifest["items"]:
        assert item["family"] in FAMILIES
        folder = root / "input" / item["family"]
        anchor = folder / "reference.png"
        assert sha256(anchor) == item["input_sha256"][anchor.name]
        item["input_sha256"].pop("reference_anchor.mkv", None)
        (folder / "manifest.json").write_text(json.dumps(item, indent=2) + "\n")
        spec_path = root / "specs" / f"{item['family']}.json"
        spec = json.loads(spec_path.read_text())
        spec["vision_path"] = str(Path(spec["vision_path"]).with_name(anchor.name))
        spec_path.write_text(json.dumps(spec, indent=2) + "\n")
    manifest["providers"]["cosmos3"] = "RETRY_AFTER_TIMING_AND_CUDA_PREFLIGHT_FIX"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")


def write_video(frames: list[np.ndarray], path: Path, fps: int, lossless: bool = False) -> None:
    """Write a full clip, using lossless 4:4:4 for control signals."""
    height, width = frames[0].shape[:2]
    command = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{width}x{height}",
        "-r",
        str(fps),
        "-i",
        "pipe:0",
        "-an",
        "-c:v",
        "libx264",
        "-crf",
        "0" if lossless else "17",
        "-pix_fmt",
        "yuv444p" if lossless else "yuv420p",
        "-movflags",
        "+faststart",
        str(path),
    ]
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    assert process.stdin is not None
    try:
        for frame in frames:
            process.stdin.write(np.ascontiguousarray(frame).tobytes())
    finally:
        process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError(f"Encoding failed: {path}")


def cosmos_spec(item: dict[str, Any], remote_root: str) -> dict[str, Any]:
    """Use the native transfer schema with independent hints and a photo anchor."""
    root = f"{remote_root}/input/{item['family']}"
    return {
        "name": item["family"],
        "model_mode": "video2video",
        "resolution": "480",
        "aspect_ratio": item["aspect_ratio"],
        "fps": 24,
        "num_frames": item["control_frames"],
        "max_frames": item["control_frames"],
        "num_video_frames_per_chunk": item["control_frames"],
        "num_conditional_frames": 1,
        "num_first_chunk_conditional_frames": 1,
        "share_vision_temporal_positions": True,
        "negative_metadata_mode": "none",
        "negative_prompt_keep_metadata": False,
        "guidance": 3.0,
        "control_guidance": 1.5,
        "shift": 10.0,
        "num_steps": 50,
        "seed": 20260904,
        "prompt": item["prompt"],
        "negative_prompt": NEGATIVE,
        "vision_path": f"{root}/reference.png",
        "edge": {"control_path": f"{root}/edge.mp4", "weight": 0.8},
        "blur": {"control_path": f"{root}/appearance.mp4", "weight": 0.2},
        "emphasize_control_in_prompt": False,
    }


def prepare(args: argparse.Namespace) -> None:
    """Prepare five sources and provider requests; do not label missing outputs successes."""
    records = json.loads((args.previous_input / "smoke_manifest.json").read_text())["items"]
    args.output.mkdir(parents=True, exist_ok=True)
    items = []
    for old in records:
        family = old["family"]
        if family not in FAMILIES:
            continue
        source = args.source / family / "00" / "variants" / old["variant_id"]
        destination = args.output / "input" / family
        destination.mkdir(parents=True, exist_ok=True)
        frames, fps = read_video(source / "arm_c.mp4")
        photo = np.asarray(Image.open(source / "reference.png").convert("RGB"))
        photo_height, photo_width = photo.shape[:2]
        width, height = (832, 480) if family == "O-32" else (640, 640)
        if abs(photo_width / photo_height - width / height) > 0.02:
            raise ValueError(f"Unexpected reference aspect ratio for {family}")
        # The earlier registration maps ORIGINAL Arm C pixels to ORIGINAL photo
        # pixels. Do not apply that homography to an already resized reference.
        homography = np.asarray(old["registration"]["homography"], dtype=np.float64)
        resize = np.diag([width / photo_width, height / photo_height, 1.0])
        mapping = resize @ homography
        reference = cv2.resize(photo, (width, height), interpolation=cv2.INTER_AREA)
        coverage = cv2.warpPerspective(
            np.ones(frames[0].shape[:2], np.uint8),
            mapping,
            (width, height),
            flags=cv2.INTER_NEAREST,
        )
        aligned = []
        for frame in frames:
            warped = cv2.warpPerspective(frame, mapping, (width, height))
            warped[coverage == 0] = reference[coverage == 0]
            aligned.append(warped)
        indices = timeline_indices(len(frames), fps)
        full = [aligned[index] for index in indices]
        control_count = 4 * math.ceil((len(full) - 1) / 4) + 1
        controls = full + [full[-1]] * (control_count - len(full))
        edges, appearances = [], []
        for frame in controls:
            # Crisp edges remain a separate stream. This appearance branch is
            # spatial low-frequency RGB, not temporally blurred motion.
            edges.append(
                cv2.cvtColor(
                    cv2.Canny(cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY), 100, 200),
                    cv2.COLOR_GRAY2RGB,
                )
            )
            small = cv2.resize(frame, (width // 16, height // 16), interpolation=cv2.INTER_AREA)
            appearances.append(cv2.resize(small, (width, height), interpolation=cv2.INTER_LINEAR))
        Image.fromarray(reference).save(destination / "reference.png")
        Image.fromarray(full[0]).save(destination / "source_first.png")
        # Identical duration for all providers, including Cosmos's cloned tail.
        write_video(controls, destination / "source.mp4", 24)
        write_video(edges, destination / "edge.mp4", 24, lossless=True)
        write_video(appearances, destination / "appearance.mp4", 24, lossless=True)
        abstract_frames, abstract_fps = read_video(source / "abstract_ground_truth.mp4")
        # Preserve the supplied baseline's full timeline. Its legacy filename
        # is not proof that it contains unmodified original VBVR pixels.
        if not float(abstract_fps).is_integer():
            raise ValueError("Noninteger abstract FPS needs an explicit timebase policy")
        write_video(abstract_frames, destination / "abstract.mp4", int(abstract_fps))
        prompt = (
            SCENES[family] + " Photographic materials, natural light and coherent contact shadows. "
            "Match the photographic reference appearance. Preserve the input video's object count, "
            "colours, geometry, motion, timing and final state. Change surface appearance only."
        )
        item = {
            "family": family,
            "baseline_label": "Supplied baseline — original VBVR provenance unverified",
            "baseline_source_path": str(source / "abstract_ground_truth.mp4"),
            "variant": old["variant_id"],
            "task": old["task"],
            "prompt": prompt,
            "width": width,
            "height": height,
            "aspect_ratio": "16,9" if family == "O-32" else "1,1",
            "source_frames": len(frames),
            "source_fps": fps,
            "source_duration": len(frames) / fps,
            "output_fps": 24,
            "edit_frames": control_count,
            "resampled_frames": len(full),
            "control_frames": control_count,
            "tail_padding_frames": control_count - len(full),
            "source_frame_indices": indices,
            "registration": old["registration"],
            "uncovered_fraction": float(np.mean(coverage == 0)),
            "original_paths": {
                "arm_c": str(source / "arm_c.mp4"),
                "photo": str(source / "reference.png"),
            },
            "input_sha256": {
                name: sha256(destination / name)
                for name in (
                    "source.mp4",
                    "reference.png",
                    "edge.mp4",
                    "appearance.mp4",
                )
            },
            "quality_status": "UNREVIEWED: registration and task fidelity require validation",
        }
        (destination / "manifest.json").write_text(json.dumps(item, indent=2) + "\n")
        spec_dir = args.output / "specs"
        spec_dir.mkdir(exist_ok=True)
        (spec_dir / f"{family}.json").write_text(
            json.dumps(cosmos_spec(item, args.remote_root), indent=2) + "\n"
        )
        # Historical references use different prompts/conditioning/timebases.
        prior = args.previous_results / family / "00" / "variants" / old["variant_id"]
        candidates = list(prior.glob("control_1p00/*.mp4"))
        if len(candidates) == 1:
            shutil.copy2(candidates[0], destination / "historical_ltx.mp4")
        items.append(item)
        print(
            f"Prepared {family}: {len(frames)}@{fps:g} -> {len(full)}@24; "
            f"pad {control_count - len(full)}"
        )
    if {item["family"] for item in items} != set(FAMILIES):
        raise ValueError("Missing requested families")
    manifest = {
        "design": "Full-timeline transfer; no training; separate photographic anchor",
        "items": items,
        "providers": {
            "cosmos3": "SETUP",
            "aleph2": "BLOCKED_CREDENTIALS",
            "kling3_omni": "BLOCKED_CREDENTIALS",
        },
        "comparison_note": "Old LTX/VACE clips are historical context, not matched model ablations",
    }
    (args.output / "comparison_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--previous-input", required=True, type=Path)
    parser.add_argument("--previous-results", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--remote-root", default="/outputs/natural-v2v-codex")
    prepare(parser.parse_args())
