#!/usr/bin/env python3
"""Run one structure-conditioned VACE refinement clip.

This is deliberately a probe runner, not a benchmark generator.  Its input video is
the deterministic natural-domain composite, so VACE is asked only whether a neural
video prior improves appearance without destroying the maze or the vehicle trajectory.
The output is inadmissible until the normal natural-domain gates accept it.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--control-video", type=Path, required=True)
    parser.add_argument("--reference-image", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--model-id", default="Wan-AI/Wan2.1-VACE-1.3B")
    parser.add_argument("--vace-model-path", type=Path, default=None)
    parser.add_argument("--t5-path", type=Path, default=None)
    parser.add_argument("--vae-path", type=Path, default=None)
    parser.add_argument("--tokenizer-path", type=Path, default=None)
    parser.add_argument("--height", type=int, default=512)
    parser.add_argument("--width", type=int, default=512)
    parser.add_argument("--num-frames", type=int, default=97)
    parser.add_argument("--fps", type=int, default=16)
    parser.add_argument("--steps", type=int, default=30)
    parser.add_argument("--cfg-scale", type=float, default=5.0)
    parser.add_argument("--vace-scale", type=float, default=1.0)
    parser.add_argument("--seed", type=int, default=20260823)
    parser.add_argument(
        "--offload-mode",
        choices=("none", "cpu", "disk"),
        default="cpu",
        help="DiffSynth VRAM management. A14B requires cpu or disk even on an 80 GB GPU.",
    )
    parser.add_argument(
        "--vram-buffer-gib",
        type=float,
        default=4.0,
        help="GPU memory kept free when DiffSynth manages model residency.",
    )
    parser.add_argument(
        "--prompt",
        default=(
            "A genuine straight-down drone photograph of a real corn maze on compacted "
            "agricultural soil. A small red and black quad bike follows the open maze "
            "corridors from the green start marker toward the red goal flag, leaving subtle "
            "physically plausible tire tracks. The camera and maze remain completely static."
        ),
    )
    parser.add_argument(
        "--negative-prompt",
        default=(
            "animation, illustration, CGI, video game, miniature, toy, synthetic texture, "
            "camera movement, zoom, perspective change, maze deformation, changing walls, "
            "missing corn rows, extra vehicle, duplicated vehicle, wrong route, route arrows, "
            "text, watermark, blur, flicker"
        ),
    )
    return parser.parse_args()


def validate_args(args: argparse.Namespace) -> None:
    """Reject inputs that violate VACE's shape contract."""
    for path in (args.control_video, args.reference_image):
        if not path.is_file():
            raise FileNotFoundError(path)
    if args.height % 16 or args.width % 16:
        raise ValueError("height and width must be multiples of 16")
    if args.num_frames % 4 != 1:
        raise ValueError("num-frames must be 4k+1 for Wan VACE")
    local_paths = (args.vace_model_path, args.t5_path, args.vae_path, args.tokenizer_path)
    if any(path is not None for path in local_paths):
        if not all(path is not None for path in local_paths):
            raise ValueError("all four local model paths must be supplied together")
        for path in local_paths:
            assert path is not None
            if not path.exists():
                raise FileNotFoundError(path)


def model_configs(
    model_id: str,
    model_config: Any,
    local_paths: tuple[Path, Path, Path] | None = None,
    vram_config: dict[str, Any] | None = None,
) -> list[Any]:
    """Build the official DiffSynth model configuration for a supported VACE model."""
    managed = vram_config or {}
    if local_paths is not None:
        return [model_config(path=str(path), **managed) for path in local_paths]
    if model_id == "Wan-AI/Wan2.1-VACE-1.3B":
        return [
            model_config(
                model_id=model_id,
                origin_file_pattern="diffusion_pytorch_model*.safetensors",
                **managed,
            ),
            model_config(
                model_id=model_id,
                origin_file_pattern="models_t5_umt5-xxl-enc-bf16.pth",
                **managed,
            ),
            model_config(
                model_id=model_id, origin_file_pattern="Wan2.1_VAE.pth", **managed
            ),
        ]
    if model_id in {
        "PAI/Wan2.2-VACE-Fun-A14B",
        "alibaba-pai/Wan2.2-VACE-Fun-A14B",
    }:
        return [
            model_config(
                model_id=model_id,
                origin_file_pattern="high_noise_model/diffusion_pytorch_model*.safetensors",
                **managed,
            ),
            model_config(
                model_id=model_id,
                origin_file_pattern="low_noise_model/diffusion_pytorch_model*.safetensors",
                **managed,
            ),
            model_config(
                model_id=model_id,
                origin_file_pattern="models_t5_umt5-xxl-enc-bf16.pth",
                **managed,
            ),
            model_config(
                model_id=model_id, origin_file_pattern="Wan2.1_VAE.pth", **managed
            ),
        ]
    raise ValueError(f"unsupported model-id: {model_id}")


def main() -> None:
    """Load VACE, refine the control clip, and record reproducibility metadata."""
    args = parse_args()
    validate_args(args)

    import torch
    from diffsynth.pipelines.wan_video import ModelConfig, WanVideoPipeline
    from diffsynth.utils.data import VideoData, save_video
    from PIL import Image

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)

    local_model_paths = None
    tokenizer_config = ModelConfig(
        model_id="Wan-AI/Wan2.1-T2V-1.3B",
        origin_file_pattern="google/umt5-xxl/",
    )
    if args.vace_model_path is not None:
        assert args.t5_path is not None
        assert args.vae_path is not None
        assert args.tokenizer_path is not None
        local_model_paths = (args.vace_model_path, args.t5_path, args.vae_path)
        tokenizer_config = ModelConfig(path=str(args.tokenizer_path))

    vram_config: dict[str, Any] | None = None
    if args.offload_mode != "none":
        offload_value: Any = "disk" if args.offload_mode == "disk" else torch.bfloat16
        offload_device = "disk" if args.offload_mode == "disk" else "cpu"
        vram_config = {
            "offload_dtype": offload_value,
            "offload_device": offload_device,
            "onload_dtype": torch.bfloat16,
            "onload_device": "cpu",
            "preparing_dtype": torch.bfloat16,
            "preparing_device": "cuda",
            "computation_dtype": torch.bfloat16,
            "computation_device": "cuda",
        }

    available_gib = torch.cuda.mem_get_info("cuda")[1] / (1024**3)
    vram_limit = max(1.0, available_gib - args.vram_buffer_gib)
    pipeline_kwargs: dict[str, Any] = {
        "torch_dtype": torch.bfloat16,
        "device": "cuda",
        "model_configs": model_configs(
            args.model_id, ModelConfig, local_model_paths, vram_config
        ),
        "tokenizer_config": tokenizer_config,
    }
    if vram_config is not None:
        pipeline_kwargs["vram_limit"] = vram_limit

    pipe = WanVideoPipeline.from_pretrained(**pipeline_kwargs)
    control_video = VideoData(
        str(args.control_video),
        height=args.height,
        width=args.width,
    )
    reference_image = (
        Image.open(args.reference_image)
        .convert("RGB")
        .resize((args.width, args.height), Image.Resampling.LANCZOS)
    )

    started = time.monotonic()
    video = pipe(
        prompt=args.prompt,
        negative_prompt=args.negative_prompt,
        vace_video=control_video,
        vace_reference_image=reference_image,
        vace_scale=args.vace_scale,
        height=args.height,
        width=args.width,
        num_frames=args.num_frames,
        num_inference_steps=args.steps,
        cfg_scale=args.cfg_scale,
        seed=args.seed,
        tiled=True,
    )
    save_video(video, str(args.output), fps=args.fps, quality=5)
    elapsed = time.monotonic() - started

    report = {
        "status": "generated_not_gated",
        "model_id": args.model_id,
        "local_model_paths": {
            "vace": str(args.vace_model_path) if args.vace_model_path else None,
            "t5": str(args.t5_path) if args.t5_path else None,
            "vae": str(args.vae_path) if args.vae_path else None,
            "tokenizer": str(args.tokenizer_path) if args.tokenizer_path else None,
        },
        "control_video": str(args.control_video),
        "reference_image": str(args.reference_image),
        "output": str(args.output),
        "height": args.height,
        "width": args.width,
        "num_frames": args.num_frames,
        "fps": args.fps,
        "steps": args.steps,
        "cfg_scale": args.cfg_scale,
        "vace_scale": args.vace_scale,
        "offload_mode": args.offload_mode,
        "vram_limit_gib": round(vram_limit, 3),
        "seed": args.seed,
        "prompt": args.prompt,
        "negative_prompt": args.negative_prompt,
        "elapsed_seconds": round(elapsed, 3),
        "torch_version": torch.__version__,
        "cuda_device": torch.cuda.get_device_name(0),
    }
    args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
