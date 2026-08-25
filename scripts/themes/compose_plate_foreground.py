#!/usr/bin/env python3
"""Composite a photographic static plate with an analytic RGBA foreground layer.

The foreground is the simulator's task-bearing motion, rendered frame-for-frame by
``render_foreground_layer.py``.  This compositor never interpolates positions or asks a
generative model to invent intermediate states; it validates the layer identity and then
performs a straight alpha composite over the same plate on every frame.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plate", type=Path, required=True)
    parser.add_argument("--layer-dir", type=Path, required=True)
    parser.add_argument("--render-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, default=None)
    return parser.parse_args()


def sha256(path: Path) -> str:
    """Hash a file for the composition report."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_identity(layer: dict[str, Any], render: dict[str, Any]) -> tuple[int, int]:
    """Refuse a layer from the wrong family, sample, variant, or source item."""
    fields = ("family", "sample_index", "variant_id", "source_metadata_sha256")
    mismatches = {
        field: (layer.get(field), render.get(field))
        for field in fields
        if layer.get(field) != render.get(field)
    }
    if mismatches:
        raise RuntimeError(f"layer/render identity mismatch: {mismatches}")
    frame_count = int(layer["frame_count"])
    if int(layer["frames_written"]) != frame_count:
        raise RuntimeError(
            f"layer has {layer['frames_written']} frames but the clip requires {frame_count}"
        )
    resolution = int(layer["resolution"])
    return frame_count, resolution


def encode(frames: Path, output: Path, fps: int) -> None:
    """Encode loss-controlled benchmark frames to H.264."""
    # The PyTorch image also ships a restricted Conda ffmpeg ahead of the Debian binary
    # on PATH.  It lacks standard libx264 options such as ``-preset`` despite accepting
    # the same executable name, so prefer the full package installed by the render job.
    system_ffmpeg = Path("/usr/bin/ffmpeg")
    ffmpeg = str(system_ffmpeg) if system_ffmpeg.is_file() else shutil.which("ffmpeg")
    if not ffmpeg:
        raise FileNotFoundError("ffmpeg was not found")
    output.parent.mkdir(parents=True, exist_ok=True)
    partial = output.with_name(f"{output.stem}.partial{output.suffix}")
    subprocess.run(
        [
            ffmpeg,
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-framerate",
            str(fps),
            "-i",
            str(frames / "%04d.png"),
            "-c:v",
            "libx264",
            "-preset",
            "slow",
            "-crf",
            "12",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(partial),
        ],
        check=True,
    )
    os.replace(partial, output)


def main() -> None:
    """Validate, composite, encode, and report one clip."""
    args = parse_args()
    layer_manifest_path = args.layer_dir / "layer_manifest.json"
    layer = json.loads(layer_manifest_path.read_text())
    render = json.loads(args.render_manifest.read_text())
    frame_count, resolution = validate_identity(layer, render)

    paths = [args.layer_dir / f"foreground_{index:04d}.png" for index in range(frame_count)]
    missing = [path for path in paths if not path.is_file()]
    if missing:
        raise RuntimeError(f"missing {len(missing)} foreground frames; first is {missing[0]}")
    plate = Image.open(args.plate).convert("RGBA")
    if plate.size != (resolution, resolution):
        raise RuntimeError(
            f"plate is {plate.size}, layer contract requires {(resolution, resolution)}"
        )

    with tempfile.TemporaryDirectory(prefix="vbvr-natural-compose-") as directory:
        frames_dir = Path(directory)
        for index, path in enumerate(paths):
            foreground = Image.open(path).convert("RGBA")
            if foreground.size != plate.size:
                raise RuntimeError(f"{path} is {foreground.size}, expected {plate.size}")
            Image.alpha_composite(plate, foreground).convert("RGB").save(
                frames_dir / f"{index:04d}.png"
            )
        encode(frames_dir, args.output, int(layer["fps"]))

    report_path = args.report or args.output.with_suffix(".composition.json")
    report = {
        "status": "composited",
        "family": layer["family"],
        "sample_index": layer["sample_index"],
        "variant_id": layer["variant_id"],
        "frame_count": frame_count,
        "fps": layer["fps"],
        "resolution": resolution,
        "construction": layer["construction"],
        "plate": str(args.plate),
        "plate_sha256": sha256(args.plate),
        "layer_manifest": str(layer_manifest_path),
        "layer_manifest_sha256": sha256(layer_manifest_path),
        "render_manifest": str(args.render_manifest),
        "render_manifest_sha256": sha256(args.render_manifest),
        "output": str(args.output),
        "output_sha256": sha256(args.output),
    }
    report_path.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
