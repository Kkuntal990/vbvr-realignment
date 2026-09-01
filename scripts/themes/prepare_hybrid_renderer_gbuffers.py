#!/usr/bin/env python3
"""Stage exact renderer G-buffers for a 57-frame DiffusionRenderer smoke.

DiffusionRenderer's loader groups files by the basename before the first dot.  All
frames for one clip must therefore be named ``<clip>.<frame>.<pass>.png``.  This adapter
also samples the source timeline uniformly, including both endpoints, so a 57-frame
model input cannot silently omit the task outcome.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path

LABELS = ("basecolor", "normal", "depth", "roughness", "metallic")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family", choices=("O-15", "O-24"), required=True)
    parser.add_argument("--render-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--frames", type=int, default=57)
    parser.add_argument("--fps", type=int, default=24)
    return parser.parse_args()


def uniform_indices(source_count: int, target_count: int) -> list[int]:
    if source_count < 2 or target_count < 2:
        raise ValueError("source and target frame counts must both be at least two")
    return [round(index * (source_count - 1) / (target_count - 1)) for index in range(target_count)]


def main() -> None:
    args = parse_args()
    manifest_path = args.render_dir / "render_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    source_count = int(manifest["frame_count"])
    selected = uniform_indices(source_count, args.frames)
    clip = args.family.replace("-", "").lower()
    source_prefix = clip

    if args.output_dir.exists():
        shutil.rmtree(args.output_dir)
    gbuffer_out = args.output_dir / "gbuffer"
    reference_frames = args.output_dir / "reference_frames"
    gbuffer_out.mkdir(parents=True)
    reference_frames.mkdir(parents=True)

    missing: list[str] = []
    for target_index, source_index in enumerate(selected):
        for label in LABELS:
            source = args.render_dir / "gbuffer" / f"{source_prefix}.{source_index:04d}.{label}.png"
            if not source.exists():
                missing.append(str(source))
                continue
            shutil.copy2(source, gbuffer_out / f"{clip}.{target_index:04d}.{label}.png")
        beauty = args.render_dir / "frames" / f"{source_index + 1:04d}.png"
        if not beauty.exists():
            missing.append(str(beauty))
        else:
            shutil.copy2(beauty, reference_frames / f"{clip}.{target_index:04d}.png")
    if missing:
        raise FileNotFoundError("missing staged inputs:\n" + "\n".join(missing[:20]))

    reference_video = args.output_dir / "deterministic_57.mp4"
    # The PyTorch image also contains a Conda ffmpeg shim which accepts decoding options
    # but not libx264's `-preset`. Prefer the distro binary installed by the job; retain a
    # PATH fallback for macOS/local validation.
    ffmpeg = Path("/usr/bin/ffmpeg")
    ffmpeg_command = str(ffmpeg) if ffmpeg.exists() else (shutil.which("ffmpeg") or "ffmpeg")
    subprocess.run(
        [
            ffmpeg_command,
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-framerate",
            str(args.fps),
            "-i",
            str(reference_frames / f"{clip}.%04d.png"),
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
            str(reference_video),
        ],
        check=True,
    )
    stage_manifest = {
        "family": args.family,
        "source_render_manifest": str(manifest_path),
        "source_frame_count": source_count,
        "model_frame_count": args.frames,
        "model_fps": args.fps,
        "source_frame_indices_zero_based": selected,
        "includes_first_frame": selected[0] == 0,
        "includes_final_frame": selected[-1] == source_count - 1,
        "labels": {label: args.frames for label in LABELS},
        "loader_group_prefix": clip,
        "motion_authority": "deterministic renderer; neural model receives exact per-frame G-buffers",
    }
    (args.output_dir / "stage_manifest.json").write_text(
        json.dumps(stage_manifest, indent=2) + "\n"
    )
    print(json.dumps(stage_manifest, indent=2))


if __name__ == "__main__":
    main()
