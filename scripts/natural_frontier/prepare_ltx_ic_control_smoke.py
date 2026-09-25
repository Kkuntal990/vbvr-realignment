#!/usr/bin/env python3
"""Prepare appearance-free Canny controls for the LTX IC-LoRA smoke.

The failed LTX-2.5 experiment supplied the abstract RGB movie as a generic video
condition.  That condition carried both motion *and* abstract appearance.  This
preparer instead converts every VBVR frame to a binary edge map.  The natural
reference image remains a separate frame-zero image condition at inference time.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Iterable

import numpy as np
from PIL import Image


def sha256(path: Path) -> str:
    """Return the SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canny_frame(
    rgb: np.ndarray,
    low_threshold: int,
    high_threshold: int,
    dilation_iterations: int,
) -> np.ndarray:
    """Return a three-channel white-on-black Canny control frame."""
    import cv2  # noqa: PLC0415

    if rgb.ndim != 3 or rgb.shape[2] != 3:
        raise ValueError(f"expected HxWx3 RGB input; got {rgb.shape}")
    if not 0 <= low_threshold < high_threshold <= 255:
        raise ValueError("Canny thresholds must satisfy 0 <= low < high <= 255")
    if dilation_iterations < 0:
        raise ValueError("dilation_iterations must be non-negative")

    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 1.0)
    edges = cv2.Canny(blurred, low_threshold, high_threshold, L2gradient=True)
    if dilation_iterations:
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        edges = cv2.dilate(edges, kernel, iterations=dilation_iterations)
    return np.repeat(edges[:, :, None], 3, axis=2)


def decode_video(path: Path) -> tuple[list[np.ndarray], float]:
    """Decode an RGB video and return all frames plus its native frame rate."""
    import cv2  # noqa: PLC0415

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
    if (len(frames) - 1) % 8:
        raise ValueError(f"LTX requires 8k+1 frames; {path} contains {len(frames)}")
    return frames, fps


def write_video(frames: Iterable[np.ndarray], path: Path, fps: float) -> None:
    """Encode RGB frames as browser-compatible H.264."""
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
            "12",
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


def prepare_item(
    item: dict[str, Any],
    input_root: Path,
    output_root: Path,
    low_threshold: int,
    high_threshold: int,
    dilation_iterations: int,
) -> dict[str, Any]:
    """Prepare one natural anchor plus appearance-free control sequence."""
    family = str(item["family"])
    variant = str(item["variant_id"])
    source = input_root / family / "00" / "variants" / variant
    destination = output_root / family / "00" / "variants" / variant
    destination.mkdir(parents=True, exist_ok=True)

    control_source = source / "control_padded.mp4"
    reference_source = source / "reference.png"
    ground_truth_source = source / "abstract_ground_truth_browser.mp4"
    for path in (control_source, reference_source, ground_truth_source):
        if not path.is_file():
            raise FileNotFoundError(path)

    frames, fps = decode_video(control_source)
    canny_frames = [
        canny_frame(frame, low_threshold, high_threshold, dilation_iterations) for frame in frames
    ]
    canny_path = destination / "canny_control.mp4"
    write_video(canny_frames, canny_path, fps)
    Image.fromarray(canny_frames[0]).save(destination / "canny_first.png")
    Image.fromarray(canny_frames[len(canny_frames) // 2]).save(destination / "canny_middle.png")
    shutil.copy2(reference_source, destination / "reference.png")
    shutil.copy2(ground_truth_source, destination / "abstract_ground_truth.mp4")

    edge_fractions = [
        float(np.count_nonzero(frame[:, :, 0])) / frame[:, :, 0].size for frame in canny_frames
    ]
    record = dict(item)
    record.update(
        {
            "control_type": "canny",
            "control_path": str(canny_path.relative_to(output_root)),
            "control_sha256": sha256(canny_path),
            "reference_path": str((destination / "reference.png").relative_to(output_root)),
            "reference_sha256": sha256(destination / "reference.png"),
            "num_frames": len(canny_frames),
            "fps": fps,
            "canny": {
                "low_threshold": low_threshold,
                "high_threshold": high_threshold,
                "dilation_iterations": dilation_iterations,
                "min_edge_fraction": min(edge_fractions),
                "mean_edge_fraction": sum(edge_fractions) / len(edge_fractions),
                "max_edge_fraction": max(edge_fractions),
            },
            "conditioning_contract": {
                "appearance": "reference.png at frame 0, strength 1.0",
                "motion_geometry": "canny_control.mp4 through LTX IC-LoRA Union Control",
                "raw_abstract_rgb_conditioning": False,
            },
        }
    )
    (destination / "control_report.json").write_text(json.dumps(record, indent=2) + "\n")
    return record


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--families", nargs="*", default=["O-18", "O-32"])
    parser.add_argument("--low-threshold", type=int, default=50)
    parser.add_argument("--high-threshold", type=int, default=140)
    parser.add_argument("--dilation-iterations", type=int, default=2)
    return parser.parse_args()


def main() -> int:
    """Prepare every requested item and write a batch manifest."""
    args = parse_args()
    source_manifest = json.loads((args.input_root / "smoke_manifest.json").read_text())
    families = set(args.families)
    items = [item for item in source_manifest["items"] if item["family"] in families]
    if not items:
        raise RuntimeError(f"none of {sorted(families)} are present in {args.input_root}")
    records = [
        prepare_item(
            item,
            args.input_root,
            args.output_root,
            args.low_threshold,
            args.high_threshold,
            args.dilation_iterations,
        )
        for item in items
    ]
    manifest = {
        "model_id": "Lightricks/LTX-2.3",
        "control_model_id": "Lightricks/LTX-2.3-22b-IC-LoRA-Union-Control",
        "design": "natural frame-zero appearance + Canny-only full-timeline IC-LoRA control",
        "items": records,
    }
    args.output_root.mkdir(parents=True, exist_ok=True)
    (args.output_root / "smoke_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"prepared {len(records)} LTX IC-LoRA controls at {args.output_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
