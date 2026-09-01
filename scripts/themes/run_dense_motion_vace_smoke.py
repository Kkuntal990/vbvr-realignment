#!/usr/bin/env python3
"""Run a single continuous VACE composition from a natural start and dense layout."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from run_masked_vace_smoke import configure_pipeline, encode_frames, tensor_rgb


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


def resample_frames(frames: list[np.ndarray], target_length: int) -> list[np.ndarray]:
    positions = np.linspace(0.0, len(frames) - 1, target_length)
    output: list[np.ndarray] = []
    for position in positions:
        left = int(np.floor(position))
        right = min(left + 1, len(frames) - 1)
        weight = float(position - left)
        output.append(
            frames[left].copy()
            if left == right or weight == 0
            else cv2.addWeighted(frames[left], 1.0 - weight, frames[right], weight, 0)
        )
    return output


def run() -> None:
    args = parse_args()
    manifest = json.loads((args.root / "input" / "manifest.json").read_text())
    if args.steps != int(manifest["steps"]):
        raise RuntimeError("CLI steps disagree with the frozen manifest")

    pipeline, torch, dtype, boundary = configure_pipeline(args)
    from videox_fun.utils.utils import get_image_to_video_latent, get_video_to_video_latent

    report: dict[str, Any] = {
        "status": "running",
        "method": manifest["method"],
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

    for item_index, item in enumerate(manifest["items"]):
        family = item["family"]
        input_root = args.root / "input" / item["directory"]
        output_root = args.root / "output" / family
        output_root.mkdir(parents=True, exist_ok=True)
        final_path = output_root / "final.mp4"
        item_report_path = output_root / "report.json"
        if final_path.is_file() and item_report_path.is_file():
            prior = json.loads(item_report_path.read_text())
            report["items"].append(prior)
            print(f"skipping complete {family}", flush=True)
            continue

        model_frames = int(item["model_frames"])
        sample_size = [512, 512]
        start_path = input_root / "natural_start.png"
        control_path = input_root / "layout_control_81.mp4"
        inpaint_video, inpaint_mask, _ = get_image_to_video_latent(
            str(start_path), None, video_length=model_frames, sample_size=sample_size
        )
        control_video, _, _, _ = get_video_to_video_latent(
            str(control_path), model_frames, sample_size, fps=int(item["model_fps"]), ref_image=None
        )
        started = time.monotonic()
        seed = int(manifest["seed"]) + item_index * 100
        generator = torch.Generator(device="cuda").manual_seed(seed)
        print(f"rendering {family}: one {model_frames}-frame dense-control pass", flush=True)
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
                video=inpaint_video,
                mask_video=inpaint_mask,
                control_video=control_video,
                subject_ref_images=None,
                boundary=boundary,
                shift=12.0,
                vace_context_scale=args.vace_context_scale,
            ).videos

        raw_rgb = tensor_rgb(sample)
        raw_bgr = [cv2.cvtColor(frame, cv2.COLOR_RGB2BGR) for frame in raw_rgb]
        start_bgr = cv2.imread(str(start_path), cv2.IMREAD_COLOR)
        if start_bgr is None:
            raise RuntimeError(f"failed to decode {start_path}")
        exact_model = [frame.copy() for frame in raw_bgr]
        exact_model[0] = start_bgr
        encode_frames(raw_bgr, output_root / "raw_81.mp4", int(item["model_fps"]))
        encode_frames(exact_model, output_root / "exact_start_81.mp4", int(item["model_fps"]))

        final_frames = resample_frames(exact_model, int(item["native_frames"]))
        final_frames[0] = start_bgr
        encode_frames(final_frames, final_path, int(item["native_fps"]))
        item_report = {
            "family": family,
            "status": "generated_not_gated",
            "method": manifest["method"],
            "seed": seed,
            "model_frames": model_frames,
            "native_frames": int(item["native_frames"]),
            "native_fps": int(item["native_fps"]),
            "control": str(control_path),
            "final": str(final_path),
            "final_sha256": sha256(final_path),
            "elapsed_seconds": round(time.monotonic() - started, 3),
        }
        item_report_path.write_text(json.dumps(item_report, indent=2) + "\n")
        report["items"].append(item_report)
        report_path.write_text(json.dumps(report, indent=2) + "\n")
        del sample, raw_rgb, raw_bgr, exact_model, control_video, inpaint_video, inpaint_mask
        torch.cuda.empty_cache()

    report["status"] = "complete"
    report_path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    run()
