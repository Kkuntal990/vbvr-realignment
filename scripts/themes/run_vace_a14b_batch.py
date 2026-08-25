#!/usr/bin/env python3
"""Run the four-family Wan2.2 VACE-Fun A14B natural-domain smoke."""

from __future__ import annotations

import argparse
import fcntl
import json
import subprocess
import time
from pathlib import Path
from typing import Any

from run_vace_refinement import model_configs

MODEL_ID = "alibaba-pai/Wan2.2-VACE-Fun-A14B"


def parse_args() -> argparse.Namespace:
    """Parse batch options."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--height", type=int, default=768)
    parser.add_argument("--width", type=int, default=768)
    parser.add_argument("--steps", type=int, default=30)
    parser.add_argument("--cfg-scale", type=float, default=5.0)
    parser.add_argument("--vace-scale", type=float, default=1.0)
    parser.add_argument("--seed", type=int, default=20260824)
    parser.add_argument("--vram-buffer-gib", type=float, default=4.0)
    parser.add_argument("--families", nargs="*", default=None)
    parser.add_argument("--batch-report", type=Path, default=None)
    parser.add_argument("--t5-path", type=Path, default=None)
    parser.add_argument("--vae-path", type=Path, default=None)
    parser.add_argument("--tokenizer-path", type=Path, default=None)
    return parser.parse_args()


def crop_and_probe(raw: Path, output: Path, native_frames: int, fps: int) -> dict[str, Any]:
    """Remove contract padding, encode a browser-safe file, and return stream facts."""
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(raw),
            "-frames:v",
            str(native_frames),
            "-r",
            str(fps),
            "-c:v",
            "libx264",
            "-preset",
            "slow",
            "-crf",
            "14",
            "-pix_fmt",
            "yuv420p",
            str(output),
        ],
        check=True,
    )
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-count_frames",
            "-show_entries",
            "stream=codec_name,pix_fmt,width,height,avg_frame_rate,nb_read_frames",
            "-of",
            "json",
            str(output),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(probe.stdout)["streams"][0]


def extract_review_frames(video: Path, directory: Path, native_frames: int) -> None:
    """Extract deterministic first, middle, and final frames for quick inspection."""
    positions = {
        "vace_first.png": 0,
        "vace_middle.png": native_frames // 2,
        "vace_final.png": native_frames - 1,
    }
    for name, frame in positions.items():
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-i",
                str(video),
                "-vf",
                f"select=eq(n\\,{frame})",
                "-frames:v",
                "1",
                str(directory / name),
            ],
            check=True,
        )


def main() -> None:
    """Load A14B once, then render and package every selected smoke item."""
    args = parse_args()
    if args.height % 16 or args.width % 16:
        raise ValueError("height and width must be multiples of 16")
    common_paths = (args.t5_path, args.vae_path, args.tokenizer_path)
    if any(path is not None for path in common_paths):
        if not all(path is not None for path in common_paths):
            raise ValueError("t5, VAE, and tokenizer paths must be supplied together")
        for path in common_paths:
            assert path is not None
            if not path.exists():
                raise FileNotFoundError(path)
    manifest_path = args.root / "smoke_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    selected = set(args.families or [])
    items = [
        item for item in manifest["items"] if not selected or item["family"] in selected
    ]
    if not items:
        raise ValueError("no smoke items selected")

    # Different GPU resource pools may race to pick up the same family while we fall
    # through A100 -> H100 -> A6000 -> generic cards.  Hold a PVC-backed advisory lock for
    # the entire model lifetime.  A second worker waits, then exits before loading A14B if
    # the first worker already finished every variant.
    selected_families = sorted({str(item["family"]) for item in items})
    lock_name = "__".join(selected_families)
    lock_dir = args.root / ".locks"
    lock_dir.mkdir(parents=True, exist_ok=True)
    lock_handle = (lock_dir / f"{lock_name}.lock").open("w")
    print(f"Waiting for batch lock {lock_name}", flush=True)
    fcntl.flock(lock_handle, fcntl.LOCK_EX)
    print(f"Acquired batch lock {lock_name}", flush=True)

    report_path = args.batch_report or args.root / "vace_batch_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    completed_reports: list[dict[str, Any]] = []
    for item in items:
        directory = (
            args.root
            / str(item["family"])
            / "00"
            / "variants"
            / str(item["variant_id"])
        )
        output = directory / "vace_a14b.mp4"
        item_report = directory / "vace_report.json"
        if output.is_file() and item_report.is_file():
            completed_reports.append(json.loads(item_report.read_text()))
    if len(completed_reports) == len(items):
        report = {
            "status": "already_complete",
            "model_id": MODEL_ID,
            "items": completed_reports,
        }
        report_path.write_text(json.dumps(report, indent=2) + "\n")
        print(f"All {len(items)} selected items already complete; skipping model load", flush=True)
        return

    import torch
    from diffsynth.pipelines.wan_video import ModelConfig, WanVideoPipeline
    from diffsynth.utils.data import VideoData, save_video
    from PIL import Image

    compute_dtype = (
        torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    )
    vram_limit = max(
        1.0, torch.cuda.mem_get_info("cuda")[1] / (1024**3) - args.vram_buffer_gib
    )
    managed = {
        "offload_dtype": compute_dtype,
        "offload_device": "cpu",
        "onload_dtype": compute_dtype,
        "onload_device": "cpu",
        "preparing_dtype": compute_dtype,
        "preparing_device": "cuda",
        "computation_dtype": compute_dtype,
        "computation_device": "cuda",
    }
    remote_configs = model_configs(MODEL_ID, ModelConfig, vram_config=managed)
    if args.t5_path is not None:
        assert args.vae_path is not None
        assert args.tokenizer_path is not None
        pipeline_model_configs = remote_configs[:2] + [
            ModelConfig(path=str(args.t5_path), **managed),
            ModelConfig(path=str(args.vae_path), **managed),
        ]
        tokenizer_config = ModelConfig(path=str(args.tokenizer_path))
    else:
        pipeline_model_configs = remote_configs
        tokenizer_config = ModelConfig(
            model_id="Wan-AI/Wan2.1-T2V-1.3B",
            origin_file_pattern="google/umt5-xxl/",
        )
    print(f"Loading {MODEL_ID} with a {vram_limit:.2f} GiB VRAM limit", flush=True)
    load_started = time.monotonic()
    pipe = WanVideoPipeline.from_pretrained(
        torch_dtype=compute_dtype,
        device="cuda",
        model_configs=pipeline_model_configs,
        tokenizer_config=tokenizer_config,
        vram_limit=vram_limit,
    )
    model_load_seconds = time.monotonic() - load_started
    print(f"Pipeline ready in {model_load_seconds:.1f} seconds", flush=True)

    batch_report: dict[str, Any] = {
        "status": "running",
        "model_id": MODEL_ID,
        "model_load_seconds": round(model_load_seconds, 3),
        "cuda_device": torch.cuda.get_device_name(0),
        "torch_version": torch.__version__,
        "compute_dtype": str(compute_dtype),
        "vram_limit_gib": round(vram_limit, 3),
        "common_model_paths": {
            "t5": str(args.t5_path) if args.t5_path else None,
            "vae": str(args.vae_path) if args.vae_path else None,
            "tokenizer": str(args.tokenizer_path) if args.tokenizer_path else None,
        },
        "items": [],
    }
    for index, item in enumerate(items):
        family = item["family"]
        variant = item["variant_id"]
        directory = args.root / family / "00" / "variants" / variant
        raw = directory / "vace_raw_padded.mp4"
        output = directory / "vace_a14b.mp4"
        item_report_path = directory / "vace_report.json"
        if output.is_file() and item_report_path.is_file():
            prior = json.loads(item_report_path.read_text())
            batch_report["items"].append(prior)
            print(f"Skipping completed {family}/{variant}", flush=True)
            continue

        control = directory / "control_padded.mp4"
        reference = directory / "reference.png"
        for path in (control, reference):
            if not path.is_file():
                raise FileNotFoundError(path)
        generated_frames = int(item["vace_frames"])
        native_frames = int(item["native_frames"])
        if generated_frames % 4 != 1:
            raise ValueError(f"{family} has invalid VACE frame count {generated_frames}")

        print(
            f"[{index + 1}/{len(items)}] Rendering {family}/{variant}: "
            f"{generated_frames} frames at {args.width}x{args.height}",
            flush=True,
        )
        started = time.monotonic()
        control_video = VideoData(str(control), height=args.height, width=args.width)
        reference_image = (
            Image.open(reference)
            .convert("RGB")
            .resize((args.width, args.height), Image.Resampling.LANCZOS)
        )
        video = pipe(
            prompt=item["prompt"],
            negative_prompt=item["negative_prompt"],
            vace_video=control_video,
            vace_reference_image=reference_image,
            vace_scale=args.vace_scale,
            height=args.height,
            width=args.width,
            num_frames=generated_frames,
            num_inference_steps=args.steps,
            cfg_scale=args.cfg_scale,
            seed=args.seed + index,
            tiled=True,
        )
        save_video(video, str(raw), fps=int(item["fps"]), quality=5)
        stream = crop_and_probe(
            raw, output, native_frames=native_frames, fps=int(item["fps"])
        )
        extract_review_frames(output, directory, native_frames)
        elapsed = time.monotonic() - started
        item_report = {
            "status": "generated_not_gated",
            "family": family,
            "variant_id": variant,
            "model_id": MODEL_ID,
            "control_video": str(control),
            "reference_image": str(reference),
            "output": str(output),
            "height": args.height,
            "width": args.width,
            "num_frames": generated_frames,
            "native_frames": native_frames,
            "fps": int(item["fps"]),
            "steps": args.steps,
            "cfg_scale": args.cfg_scale,
            "vace_scale": args.vace_scale,
            "seed": args.seed + index,
            "elapsed_seconds": round(elapsed, 3),
            "stream": stream,
        }
        item_report_path.write_text(json.dumps(item_report, indent=2) + "\n")
        batch_report["items"].append(item_report)
        report_path.write_text(json.dumps(batch_report, indent=2) + "\n")
        print(json.dumps(item_report, indent=2), flush=True)
        del video, control_video, reference_image
        torch.cuda.empty_cache()

    batch_report["status"] = "generated_not_gated"
    report_path.write_text(json.dumps(batch_report, indent=2) + "\n")
    print(json.dumps(batch_report, indent=2), flush=True)


if __name__ == "__main__":
    main()
