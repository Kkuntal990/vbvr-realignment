#!/usr/bin/env python3
"""Run the locally reproduced DAR adapter on one staged VBVR-Natural item."""

from __future__ import annotations

import argparse
import gc
import json
from pathlib import Path

import torch
from diffusers import FlowMatchEulerDiscreteScheduler
from omegaconf import OmegaConf
from transformers import AutoTokenizer
from videox_fun.data import process_pose_file
from videox_fun.models import AutoencoderKLWan3_8, Wan2_2Transformer3DModel, WanT5EncoderModel
from videox_fun.pipeline import Wan2_2FunControlPipeline
from videox_fun.utils.lora_utils import merge_lora
from videox_fun.utils.utils import filter_kwargs, get_image_to_video_latent, save_videos_grid

from scripts.dar.controls import combine_control
from scripts.dar.videox_fun_bridge import load_dar_adapter


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--adapter", type=Path, required=True)
    parser.add_argument("--lora", type=Path, required=True)
    parser.add_argument("--case", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--cases-manifest", type=Path)
    parser.add_argument("--shard-index", type=int, default=0)
    parser.add_argument("--shard-count", type=int, default=1)
    parser.add_argument("--output-root", type=Path)
    parser.add_argument("--steps", type=int, default=50)
    parser.add_argument("--guidance", type=float, default=3.0)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--height", type=int, default=512)
    parser.add_argument("--width", type=int, default=512)
    parser.add_argument("--frames", type=int, default=81)
    parser.add_argument("--fps", type=int, default=16)
    return parser.parse_args()


def load_pipeline(args: argparse.Namespace, config: object) -> Wan2_2FunControlPipeline:
    """Load and merge the model once so a worker can generate several cases."""
    kwargs = OmegaConf.to_container(config["transformer_additional_kwargs"])
    subpath = kwargs.get("transformer_low_noise_model_subpath", "transformer")
    dtype = torch.bfloat16
    transformer = Wan2_2Transformer3DModel.from_pretrained(
        str(args.model / subpath),
        transformer_additional_kwargs=kwargs,
        torch_dtype=dtype,
    )
    load_dar_adapter(transformer, args.adapter)
    vae = AutoencoderKLWan3_8.from_pretrained(
        str(args.model / config["vae_kwargs"].get("vae_subpath", "vae")),
        additional_kwargs=OmegaConf.to_container(config["vae_kwargs"]),
    ).to(dtype)
    tokenizer = AutoTokenizer.from_pretrained(
        str(args.model / config["text_encoder_kwargs"].get("tokenizer_subpath", "tokenizer"))
    )
    text_encoder = WanT5EncoderModel.from_pretrained(
        str(args.model / config["text_encoder_kwargs"].get("text_encoder_subpath", "text_encoder")),
        additional_kwargs=OmegaConf.to_container(config["text_encoder_kwargs"]),
        low_cpu_mem_usage=True,
        torch_dtype=dtype,
    ).eval()
    scheduler = FlowMatchEulerDiscreteScheduler(
        **filter_kwargs(
            FlowMatchEulerDiscreteScheduler,
            OmegaConf.to_container(config["scheduler_kwargs"]),
        )
    )
    pipeline = Wan2_2FunControlPipeline(
        transformer=transformer,
        transformer_2=None,
        vae=vae,
        tokenizer=tokenizer,
        text_encoder=text_encoder,
        scheduler=scheduler,
    )
    # Upstream merges 240 rank-256 matrices serially.  Only the current target layer and
    # its two low-rank factors are moved, so CUDA makes this minutes faster without ever
    # materializing a second full transformer on the GPU.
    pipeline = merge_lora(pipeline, str(args.lora), 1.0, device="cuda", dtype=dtype)
    pipeline.to("cuda")
    return pipeline


def generate_case(
    pipeline: Wan2_2FunControlPipeline,
    args: argparse.Namespace,
    config: object,
    case: Path,
    output: Path,
) -> None:
    """Generate one held-out clip with a freshly reset matched seed."""
    dtype = torch.bfloat16
    if output.is_file() and output.stat().st_size > 1024 and output.with_suffix(".json").is_file():
        print(f"Reusing completed output: {output}")
        return

    spec = json.loads((case / "case.json").read_text())
    import numpy as np

    with np.load(case / "geometry.npz") as archive:
        geometry = np.asarray(archive["geometry"], dtype=np.float32)
    plucker = np.asarray(
        process_pose_file(str(case / "camera.txt"), width=args.width, height=args.height),
        dtype=np.float32,
    )
    control = torch.from_numpy(combine_control(plucker, geometry))
    control = control.permute(3, 0, 1, 2).unsqueeze(0).to(dtype=dtype)
    start, mask, _ = get_image_to_video_latent(
        str(case / "reference.png"),
        None,
        video_length=args.frames,
        sample_size=[args.height, args.width],
    )
    generator = torch.Generator(device="cuda").manual_seed(args.seed)
    with torch.inference_mode():
        video = pipeline(
            spec["prompt"],
            negative_prompt=(
                "animation, illustration, CGI, extra objects, missing objects, identity drift, "
                "colour change, geometry change, camera motion, blur, text, watermark"
            ),
            num_frames=args.frames,
            height=args.height,
            width=args.width,
            generator=generator,
            guidance_scale=args.guidance,
            num_inference_steps=args.steps,
            video=start,
            mask_video=mask,
            packed_camera_geometry_control=control,
            boundary=config["transformer_additional_kwargs"].get("boundary", 0.875),
        ).videos
    output.parent.mkdir(parents=True, exist_ok=True)
    save_videos_grid(video, str(output), fps=args.fps)
    report = {**spec, "output": str(output), "steps": args.steps, "seed": args.seed}
    output.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")
    del video, control, geometry, plucker, start, mask
    gc.collect()
    torch.cuda.empty_cache()


def main() -> None:
    args = parse_args()
    if args.shard_count < 1 or not 0 <= args.shard_index < args.shard_count:
        raise ValueError("shard index must be in [0, shard count)")
    if args.cases_manifest:
        if args.output_root is None:
            raise ValueError("--output-root is required with --cases-manifest")
        records = json.loads(args.cases_manifest.read_text())
        tasks = [
            (
                Path(record["path"]),
                args.output_root / record["family"] / record["variant"] / "dar.mp4",
            )
            for index, record in enumerate(records)
            if index % args.shard_count == args.shard_index
        ]
    else:
        if args.case is None or args.output is None:
            raise ValueError("--case and --output are required for single-case inference")
        tasks = [(args.case, args.output)]
    config = OmegaConf.load(args.config)
    pipeline = load_pipeline(args, config)
    for case, output in tasks:
        generate_case(pipeline, args, config, case, output)


if __name__ == "__main__":
    main()
