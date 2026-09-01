#!/usr/bin/env python3
"""Run official Wan2.2 VACE-Fun masked refinement on prepared natural proxies."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument(
        "--memory-mode",
        choices=("model_cpu_offload", "model_group_offload", "sequential_cpu_offload"),
        default="model_cpu_offload",
    )
    parser.add_argument("--steps", type=int, default=50)
    parser.add_argument("--cfg-scale", type=float, default=5.0)
    parser.add_argument("--vace-context-scale", type=float, default=1.0)
    return parser.parse_args()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_bgr(path: Path, frames: int) -> list[np.ndarray]:
    capture = cv2.VideoCapture(str(path))
    output: list[np.ndarray] = []
    while len(output) < frames:
        ok, frame = capture.read()
        if not ok:
            break
        output.append(frame)
    capture.release()
    if len(output) != frames:
        raise RuntimeError(f"{path} decoded {len(output)} frames, expected {frames}")
    return output


def tensor_rgb(sample: Any) -> list[np.ndarray]:
    array = sample[0].detach().float().cpu().clamp(0, 1)
    array = array.permute(1, 2, 3, 0).numpy()
    return [np.rint(frame * 255).astype(np.uint8) for frame in array]


def composite_frames(
    generated_rgb: list[np.ndarray],
    proxy_bgr: list[np.ndarray],
    masks_bgr: list[np.ndarray],
    native_frames: int,
) -> tuple[list[np.ndarray], dict[str, Any]]:
    output: list[np.ndarray] = []
    changed_fractions: list[float] = []
    outside_max_errors: list[int] = []
    for index in range(native_frames):
        generated = cv2.cvtColor(generated_rgb[index], cv2.COLOR_RGB2BGR)
        proxy = proxy_bgr[index]
        mask = cv2.cvtColor(masks_bgr[index], cv2.COLOR_BGR2GRAY)
        binary = np.where(mask >= 127, 255, 0).astype(np.uint8)
        distance = cv2.distanceTransform(binary, cv2.DIST_L2, 3)
        alpha = np.minimum(distance / 4.0, 1.0)[..., None].astype(np.float32)
        blended = (
            np.rint(proxy.astype(np.float32) * (1.0 - alpha) + generated.astype(np.float32) * alpha)
            .clip(0, 255)
            .astype(np.uint8)
        )
        outside = binary == 0
        outside_error = np.abs(blended.astype(np.int16) - proxy.astype(np.int16))[outside]
        outside_max_errors.append(int(outside_error.max(initial=0)))
        changed_fractions.append(float(np.mean(np.any(blended != proxy, axis=2))))
        output.append(blended)
    report = {
        "outside_mask_max_abs_error_preencode": max(outside_max_errors),
        "changed_fraction_min_preencode": round(min(changed_fractions), 6),
        "changed_fraction_max_preencode": round(max(changed_fractions), 6),
    }
    if report["outside_mask_max_abs_error_preencode"] != 0:
        raise RuntimeError("hard composite changed pixels outside the declared halo")
    return output, report


def encode_frames(frames: list[np.ndarray], output: Path, fps: int) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="masked-vace-") as temporary:
        frame_root = Path(temporary)
        for index, frame in enumerate(frames):
            if not cv2.imwrite(str(frame_root / f"{index:05d}.png"), frame):
                raise RuntimeError("failed to write post-composite frame")
        subprocess.run(
            [
                "/usr/bin/ffmpeg",
                "-nostdin",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-framerate",
                str(fps),
                "-i",
                str(frame_root / "%05d.png"),
                "-an",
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
                str(output),
            ],
            check=True,
        )


def configure_pipeline(args: argparse.Namespace) -> tuple[Any, Any, Any, float]:
    import torch
    from diffusers import FlowMatchEulerDiscreteScheduler
    from omegaconf import OmegaConf
    from transformers import AutoTokenizer
    from videox_fun.models import AutoencoderKLWan, VaceWanTransformer3DModel, WanT5EncoderModel
    from videox_fun.pipeline import Wan2_2VaceFunPipeline
    from videox_fun.utils.fp8_optimization import replace_parameters_by_name
    from videox_fun.utils.utils import filter_kwargs

    device = torch.device("cuda")
    dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    config = OmegaConf.load(args.config)
    transformer_options = OmegaConf.to_container(config["transformer_additional_kwargs"])
    low_path = args.model / config["transformer_additional_kwargs"].get(
        "transformer_low_noise_model_subpath", "low_noise_model"
    )
    high_path = args.model / config["transformer_additional_kwargs"].get(
        "transformer_high_noise_model_subpath", "high_noise_model"
    )
    print(f"loading low-noise transformer from {low_path}", flush=True)
    transformer = VaceWanTransformer3DModel.from_pretrained(
        low_path,
        transformer_additional_kwargs=transformer_options,
        low_cpu_mem_usage=True,
        torch_dtype=dtype,
    )
    print(f"loading high-noise transformer from {high_path}", flush=True)
    transformer_2 = VaceWanTransformer3DModel.from_pretrained(
        high_path,
        transformer_additional_kwargs=transformer_options,
        low_cpu_mem_usage=True,
        torch_dtype=dtype,
    )
    vae_options = OmegaConf.to_container(config["vae_kwargs"])
    vae = AutoencoderKLWan.from_pretrained(
        str(args.model / config["vae_kwargs"].get("vae_subpath", "Wan2.1_VAE.pth")),
        additional_kwargs=vae_options,
    ).to(dtype)
    tokenizer = AutoTokenizer.from_pretrained(
        str(args.model / config["text_encoder_kwargs"].get("tokenizer_subpath", "google/umt5-xxl"))
    )
    text_encoder = WanT5EncoderModel.from_pretrained(
        str(
            args.model
            / config["text_encoder_kwargs"].get(
                "text_encoder_subpath", "models_t5_umt5-xxl-enc-bf16.pth"
            )
        ),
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
    pipeline = Wan2_2VaceFunPipeline(
        transformer=transformer,
        transformer_2=transformer_2,
        vae=vae,
        tokenizer=tokenizer,
        text_encoder=text_encoder,
        scheduler=scheduler,
    )
    if args.memory_mode == "sequential_cpu_offload":
        replace_parameters_by_name(transformer, ["modulation"], device=device)
        transformer.freqs = transformer.freqs.to(device=device)
        replace_parameters_by_name(transformer_2, ["modulation"], device=device)
        transformer_2.freqs = transformer_2.freqs.to(device=device)
        pipeline.enable_sequential_cpu_offload(device=device)
    elif args.memory_mode == "model_group_offload":
        # This is VideoX-Fun's official middle ground for 48 GB GPUs: leaf-level
        # transfers are prefetched on a CUDA stream instead of synchronizing every
        # layer as sequential_cpu_offload does.
        from videox_fun.utils import register_auto_device_hook, safe_enable_group_offload

        register_auto_device_hook(pipeline.transformer)
        register_auto_device_hook(pipeline.transformer_2)
        safe_enable_group_offload(
            pipeline,
            onload_device=device,
            offload_device="cpu",
            offload_type="leaf_level",
            use_stream=True,
        )
    else:
        pipeline.enable_model_cpu_offload(device=device)
    boundary = float(config["transformer_additional_kwargs"].get("boundary", 0.875))
    return pipeline, torch, dtype, boundary


def run() -> None:
    args = parse_args()
    manifest = json.loads((args.root / "input" / "manifest.json").read_text())
    if args.steps != int(manifest["steps"]):
        raise RuntimeError("CLI steps disagree with the frozen input manifest")
    pipeline, torch, dtype, boundary = configure_pipeline(args)
    from videox_fun.utils.utils import get_image_latent, get_video_to_video_latent

    report: dict[str, Any] = {
        "status": "running",
        "model": str(args.model),
        "memory_mode": args.memory_mode,
        "steps": args.steps,
        "cfg_scale": args.cfg_scale,
        "vace_context_scale": args.vace_context_scale,
        "cuda_device": torch.cuda.get_device_name(0),
        "dtype": str(dtype),
        "items": [],
    }
    report_path = args.root / "run_report.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n")

    for item in manifest["items"]:
        directory = args.root / "input" / item["directory"]
        proxy_path = directory / "proxy_padded.mp4"
        mask_path = directory / "mask_padded.mp4"
        reference_path = directory / "reference.png"
        model_frames = int(item["model_frames"])
        native_frames = int(item["native_frames"])
        fps = int(item["fps"])
        sample_size = [int(item["height"]), int(item["width"])]
        proxy_tensor, _, _, _ = get_video_to_video_latent(
            str(proxy_path), model_frames, sample_size, fps=fps, ref_image=None
        )
        mask_tensor, _, _, _ = get_video_to_video_latent(
            str(mask_path), model_frames, sample_size, fps=fps, ref_image=None
        )
        mask_tensor = mask_tensor[:, :1]
        reference_tensor = get_image_latent(
            str(reference_path), sample_size=sample_size, padding=False
        )
        proxy_bgr = read_bgr(proxy_path, model_frames)
        masks_bgr = read_bgr(mask_path, model_frames)

        for seed in manifest["seeds"]:
            seed = int(seed)
            output_dir = args.root / "output" / item["directory"] / f"seed_{seed}"
            raw_path = output_dir / "raw.mp4"
            final_path = output_dir / "final.mp4"
            item_report_path = output_dir / "report.json"
            if final_path.is_file() and item_report_path.is_file():
                prior = json.loads(item_report_path.read_text())
                report["items"].append(prior)
                print(f"skipping complete {item['family']} seed {seed}", flush=True)
                continue
            output_dir.mkdir(parents=True, exist_ok=True)
            print(f"rendering {item['family']} seed {seed}", flush=True)
            started = time.monotonic()
            generator = torch.Generator(device="cuda").manual_seed(seed)
            with torch.no_grad():
                sample = pipeline(
                    item["prompt"],
                    num_frames=model_frames,
                    negative_prompt=item["negative_prompt"],
                    height=sample_size[0],
                    width=sample_size[1],
                    generator=generator,
                    guidance_scale=args.cfg_scale,
                    num_inference_steps=args.steps,
                    video=proxy_tensor,
                    mask_video=mask_tensor,
                    control_video=None,
                    subject_ref_images=reference_tensor,
                    boundary=boundary,
                    shift=12.0,
                    vace_context_scale=args.vace_context_scale,
                ).videos
            generated_rgb = tensor_rgb(sample)
            encode_frames(
                [cv2.cvtColor(frame, cv2.COLOR_RGB2BGR) for frame in generated_rgb],
                raw_path,
                fps,
            )
            final_frames, composite_report = composite_frames(
                generated_rgb, proxy_bgr, masks_bgr, native_frames
            )
            encode_frames(final_frames, final_path, fps)
            elapsed = time.monotonic() - started
            item_report = {
                "family": item["family"],
                "variant": item["variant"],
                "seed": seed,
                "native_frames": native_frames,
                "model_frames": model_frames,
                "fps": fps,
                "steps": args.steps,
                "cfg_scale": args.cfg_scale,
                "vace_context_scale": args.vace_context_scale,
                "elapsed_seconds": round(elapsed, 3),
                "raw": str(raw_path),
                "final": str(final_path),
                "raw_sha256": sha256(raw_path),
                "final_sha256": sha256(final_path),
                "composite": composite_report,
            }
            item_report_path.write_text(json.dumps(item_report, indent=2) + "\n")
            report["items"].append(item_report)
            report_path.write_text(json.dumps(report, indent=2) + "\n")
            del sample, generated_rgb
            torch.cuda.empty_cache()

    report["status"] = "complete"
    report_path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    run()
