#!/usr/bin/env python3
"""Run the locally reproduced DAR adapter on one staged VBVR-Natural item."""

from __future__ import annotations

import argparse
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
    parser.add_argument("--case", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--steps", type=int, default=50)
    parser.add_argument("--guidance", type=float, default=3.0)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--height", type=int, default=512)
    parser.add_argument("--width", type=int, default=512)
    parser.add_argument("--frames", type=int, default=81)
    parser.add_argument("--fps", type=int, default=16)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = OmegaConf.load(args.config)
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
    pipeline = merge_lora(pipeline, str(args.lora), 1.0, device="cpu", dtype=dtype)
    pipeline.to("cuda")

    spec = json.loads((args.case / "case.json").read_text())
    import numpy as np

    with np.load(args.case / "geometry.npz") as archive:
        geometry = np.asarray(archive["geometry"], dtype=np.float32)
    plucker = np.asarray(
        process_pose_file(str(args.case / "camera.txt"), width=args.width, height=args.height),
        dtype=np.float32,
    )
    control = torch.from_numpy(combine_control(plucker, geometry))
    control = control.permute(3, 0, 1, 2).unsqueeze(0).to(dtype=dtype)
    start, mask, _ = get_image_to_video_latent(
        str(args.case / "reference.png"),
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
    args.output.parent.mkdir(parents=True, exist_ok=True)
    save_videos_grid(video, str(args.output), fps=args.fps)
    report = {**spec, "output": str(args.output), "steps": args.steps, "seed": args.seed}
    args.output.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
