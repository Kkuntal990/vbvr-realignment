#!/usr/bin/env python3
"""Generate VACE intervals between five natural keyframes and stitch exact anchors."""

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


def anchor_bgr(path: Path) -> np.ndarray:
    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image is None:
        raise RuntimeError(f"failed to load {path}")
    return image


def resample_frames(frames: list[np.ndarray], target_length: int) -> list[np.ndarray]:
    """Linearly resample decoded frames while preserving the exact temporal endpoints."""
    if len(frames) == target_length:
        return [frame.copy() for frame in frames]
    positions = np.linspace(0.0, len(frames) - 1, target_length)
    output: list[np.ndarray] = []
    for position in positions:
        left = int(np.floor(position))
        right = min(left + 1, len(frames) - 1)
        weight = float(position - left)
        if right == left or weight == 0:
            output.append(frames[left].copy())
        else:
            blended = cv2.addWeighted(frames[left], 1.0 - weight, frames[right], weight, 0)
            output.append(blended)
    return output


def run() -> None:
    args = parse_args()
    manifest = json.loads((args.root / "input" / "manifest.json").read_text())
    if args.steps != int(manifest["steps"]):
        raise RuntimeError("CLI steps disagree with the frozen input manifest")
    pipeline, torch, dtype, boundary = configure_pipeline(args)
    from videox_fun.utils.utils import get_image_to_video_latent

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

        anchor_paths = [Path(path) for path in item["natural_anchors"]]
        # Local manifests are rewritten under /outputs before upload. Resolve only
        # by basename so the remote smoke is independent of the workstation path.
        anchor_paths = [input_root / "natural_keyframes" / path.name for path in anchor_paths]
        anchors = [anchor_bgr(path) for path in anchor_paths]
        sample_size = [512, 512]
        segments_raw: list[list[np.ndarray]] = []
        segments_exact: list[list[np.ndarray]] = []
        segment_reports: list[dict[str, Any]] = []
        started_item = time.monotonic()

        for segment_index in range(4):
            segment_dir = output_root / f"segment_{segment_index}"
            segment_dir.mkdir(parents=True, exist_ok=True)
            print(f"rendering {family} interval {segment_index + 1}/4", flush=True)
            inpaint_video, inpaint_mask, _ = get_image_to_video_latent(
                str(anchor_paths[segment_index]),
                str(anchor_paths[segment_index + 1]),
                video_length=int(item["segment_frames"]),
                sample_size=sample_size,
            )
            generator = torch.Generator(device="cuda").manual_seed(
                int(manifest["seed"]) + item_index * 100 + segment_index
            )
            started = time.monotonic()
            with torch.no_grad():
                sample = pipeline(
                    item["prompt"],
                    num_frames=int(item["segment_frames"]),
                    negative_prompt=item["negative_prompt"],
                    height=sample_size[0],
                    width=sample_size[1],
                    generator=generator,
                    guidance_scale=args.cfg_scale,
                    num_inference_steps=args.steps,
                    video=inpaint_video,
                    mask_video=inpaint_mask,
                    control_video=None,
                    # First/last-frame interpolation is VACE's native hard-frame
                    # route. Full-scene anchors must not also enter the subject-ref
                    # channel, which is designed for isolated subjects and can cause
                    # object duplication.
                    subject_ref_images=None,
                    boundary=boundary,
                    shift=12.0,
                    vace_context_scale=args.vace_context_scale,
                ).videos
            raw_rgb = tensor_rgb(sample)
            raw_bgr = [cv2.cvtColor(frame, cv2.COLOR_RGB2BGR) for frame in raw_rgb]
            exact_bgr = [frame.copy() for frame in raw_bgr]
            exact_bgr[0] = anchors[segment_index].copy()
            exact_bgr[-1] = anchors[segment_index + 1].copy()
            encode_frames(raw_bgr, segment_dir / "raw.mp4", 16)
            encode_frames(exact_bgr, segment_dir / "exact_endpoints.mp4", 16)
            elapsed = time.monotonic() - started
            segment_reports.append(
                {
                    "segment": segment_index,
                    "start_anchor": str(anchor_paths[segment_index]),
                    "end_anchor": str(anchor_paths[segment_index + 1]),
                    "seed": int(manifest["seed"]) + item_index * 100 + segment_index,
                    "elapsed_seconds": round(elapsed, 3),
                    "raw": str(segment_dir / "raw.mp4"),
                    "exact_endpoints": str(segment_dir / "exact_endpoints.mp4"),
                }
            )
            segments_raw.append(raw_bgr)
            segments_exact.append(exact_bgr)
            del sample, raw_rgb
            torch.cuda.empty_cache()

        stitched_raw = segments_raw[0] + sum((segment[1:] for segment in segments_raw[1:]), [])
        stitched_exact = segments_exact[0] + sum(
            (segment[1:] for segment in segments_exact[1:]), []
        )
        encode_frames(stitched_raw, output_root / "raw_stitched_81.mp4", 16)
        encode_frames(stitched_exact, output_root / "anchored_stitched_81.mp4", 16)

        native_frames = int(item["native_frames"])
        final_frames = resample_frames(stitched_exact, native_frames)
        for native_index, anchor in zip(item["source_anchor_indices"], anchors, strict=True):
            final_frames[int(native_index)] = anchor.copy()
        encode_frames(final_frames, final_path, int(item["native_fps"]))
        item_report = {
            "family": family,
            "status": "generated_not_gated",
            "method": "four first/last-keyframe VACE intervals; exact anchor replacement",
            "model_frames": len(stitched_exact),
            "native_frames": native_frames,
            "native_fps": int(item["native_fps"]),
            "source_anchor_indices": item["source_anchor_indices"],
            "model_anchor_indices": item["model_anchor_indices"],
            "final": str(final_path),
            "final_sha256": sha256(final_path),
            "elapsed_seconds": round(time.monotonic() - started_item, 3),
            "segments": segment_reports,
        }
        item_report_path.write_text(json.dumps(item_report, indent=2) + "\n")
        report["items"].append(item_report)
        report_path.write_text(json.dumps(report, indent=2) + "\n")

    report["status"] = "complete"
    report_path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    run()
