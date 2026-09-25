#!/usr/bin/env python3
"""Run LTX with a natural first frame and Arm C-derived sparse motion tracks."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
import traceback
from pathlib import Path
from typing import Any


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_control_strengths(values: list[float]) -> list[float]:
    """Validate and de-duplicate motion-track strengths in input order."""
    result: list[float] = []
    for raw in values:
        value = float(raw)
        if not 0.0 < value <= 1.0:
            raise ValueError(f"control strength must be in (0, 1]; got {raw}")
        if value not in result:
            result.append(value)
    if not result:
        raise ValueError("at least one control strength is required")
    return result


def validate_attention_strength(value: float) -> float:
    """Validate the IC-LoRA attention weight."""
    result = float(value)
    if not 0.0 <= result <= 1.0:
        raise ValueError(f"attention strength must be in [0, 1]; got {value}")
    return result


def validate_vae_tiles(
    spatial_tile: int,
    spatial_overlap: int,
    temporal_tile: int,
    temporal_overlap: int,
) -> None:
    """Validate tile dimensions against the LTX video-VAE latent grid."""
    for name, value in (
        ("spatial tile", spatial_tile),
        ("spatial overlap", spatial_overlap),
        ("temporal tile", temporal_tile),
        ("temporal overlap", temporal_overlap),
    ):
        if value <= 0:
            raise ValueError(f"{name} must be positive; got {value}")
    if spatial_tile % 32 or spatial_overlap % 32:
        raise ValueError("spatial tile and overlap must be divisible by 32")
    if temporal_tile % 8 or temporal_overlap % 8:
        raise ValueError("temporal tile and overlap must be divisible by 8")
    if spatial_overlap >= spatial_tile:
        raise ValueError("spatial overlap must be smaller than its tile")
    if temporal_overlap >= temporal_tile:
        raise ValueError("temporal overlap must be smaller than its tile")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--gemma-root", type=Path, required=True)
    parser.add_argument("--spatial-upscaler", type=Path, required=True)
    parser.add_argument("--motion-lora", type=Path, required=True)
    parser.add_argument("--families", nargs="*", default=[])
    parser.add_argument("--control-strengths", nargs="+", type=float, default=[1.0])
    parser.add_argument("--conditioning-attention-strength", type=float, default=1.0)
    parser.add_argument("--seed", type=int, default=20260903)
    parser.add_argument("--offload", choices=["none", "cpu", "disk"], default="cpu")
    parser.add_argument("--quantization", choices=["none", "fp8-cast"], default="fp8-cast")
    parser.add_argument("--vae-spatial-tile", type=int, default=384)
    parser.add_argument("--vae-spatial-overlap", type=int, default=64)
    parser.add_argument("--vae-temporal-tile", type=int, default=32)
    parser.add_argument("--vae-temporal-overlap", type=int, default=8)
    parser.add_argument("--skip-stage-2", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    strengths = validate_control_strengths(args.control_strengths)
    attention_strength = validate_attention_strength(args.conditioning_attention_strength)
    validate_vae_tiles(
        args.vae_spatial_tile,
        args.vae_spatial_overlap,
        args.vae_temporal_tile,
        args.vae_temporal_overlap,
    )
    for path in (args.checkpoint, args.gemma_root, args.spatial_upscaler, args.motion_lora):
        if not path.exists():
            raise FileNotFoundError(path)

    manifest = json.loads((args.input_root / "smoke_manifest.json").read_text())
    requested = set(args.families)
    items = [item for item in manifest["items"] if not requested or item["family"] in requested]
    if not items:
        raise RuntimeError("no requested families are present in the input manifest")

    import torch  # noqa: PLC0415
    from ltx_core.loader import (  # noqa: PLC0415
        LTXV_LORA_COMFY_RENAMING_MAP,
        LoraPathStrengthAndSDOps,
    )
    from ltx_core.model.video_vae import get_video_chunks_number  # noqa: PLC0415
    from ltx_core.quantization.fp8_cast import (  # noqa: PLC0415
        build_policy as build_fp8_cast_policy,
    )
    from ltx_core.tiling import DimensionSizeConfig, TileSizeConfig  # noqa: PLC0415
    from ltx_pipelines.ic_lora import ICLoraPipeline  # noqa: PLC0415
    from ltx_pipelines.utils.args import ImageConditioningInput  # noqa: PLC0415
    from ltx_pipelines.utils.media_io import encode_video  # noqa: PLC0415
    from ltx_pipelines.utils.model_paths import ModelPaths  # noqa: PLC0415
    from ltx_pipelines.utils.types import OffloadMode  # noqa: PLC0415

    model_paths = ModelPaths.from_monolith(str(args.checkpoint), str(args.gemma_root))
    motion_lora = LoraPathStrengthAndSDOps(
        str(args.motion_lora),
        1.0,
        LTXV_LORA_COMFY_RENAMING_MAP,
    )
    quantization = (
        build_fp8_cast_policy(str(args.checkpoint)) if args.quantization == "fp8-cast" else None
    )
    print(
        f"loading LTX motion-track IC-LoRA on {torch.cuda.get_device_name(0)}; "
        f"offload={args.offload}; quantization={args.quantization}",
        flush=True,
    )
    pipeline = ICLoraPipeline(
        model_paths=model_paths,
        spatial_upsampler_path=str(args.spatial_upscaler),
        loras=[motion_lora],
        quantization=quantization,
        offload_mode=OffloadMode(args.offload),
    )
    tiling = TileSizeConfig(
        frames=DimensionSizeConfig(
            tile_size=args.vae_temporal_tile,
            overlap=args.vae_temporal_overlap,
        ),
        height=DimensionSizeConfig(
            tile_size=args.vae_spatial_tile,
            overlap=args.vae_spatial_overlap,
        ),
        width=DimensionSizeConfig(
            tile_size=args.vae_spatial_tile,
            overlap=args.vae_spatial_overlap,
        ),
    )

    reports: list[dict[str, Any]] = []
    for item_index, item in enumerate(items):
        family = str(item["family"])
        variant = str(item["variant_id"])
        source = args.input_root / family / "00" / "variants" / variant
        reference = source / "reference.png"
        control = source / "motion_track_control.mp4"
        width, height = int(item["width"]), int(item["height"])
        num_frames, fps = int(item["num_frames"]), float(item["fps"])
        # This pipeline has no negative-prompt input. Keep the positive prompt free of
        # unwanted visual nouns: diffusion models may render a concept even when it is
        # mentioned in a negated phrase (for example, "no colored line").
        prompt = (
            str(item["prompt"])
            + " The initial photograph defines the identity, materials, lighting, camera, scene "
            "geometry and colors for the complete video. Maintain a continuous live-action "
            "scene, stable object identities, realistic physical contact and photographic "
            "materials in every frame."
        )
        for strength in strengths:
            tag = f"control_{strength:.2f}".replace(".", "p")
            destination = args.output_root / family / "00" / "variants" / variant / tag
            destination.mkdir(parents=True, exist_ok=True)
            output = destination / "ltx2_3_motion_track.mp4"
            report_path = destination / "motion_track_report.json"
            record: dict[str, Any] = {
                "status": "running",
                "model_id": manifest["model_id"],
                "control_model_id": manifest["control_model_id"],
                "family": family,
                "variant": variant,
                "seed": args.seed + item_index,
                "width": width,
                "height": height,
                "num_frames": num_frames,
                "fps": fps,
                "appearance_condition": str(reference),
                "appearance_strength": 1.0,
                "motion_condition": str(control),
                "motion_strength": strength,
                "conditioning_attention_strength": attention_strength,
                "control_type": "appearance-free sparse point trajectories",
                "conditioning_contract": item["conditioning_contract"],
                "reference_sha256": sha256(reference),
                "motion_control_sha256": sha256(control),
                "prompt": prompt,
                "negative_prompt": item["negative_prompt"],
                "negative_prompt_applied": False,
                "offload": args.offload,
                "quantization": args.quantization,
                "skip_stage_2": args.skip_stage_2,
                "vae_tiling": {
                    "spatial_tile": args.vae_spatial_tile,
                    "spatial_overlap": args.vae_spatial_overlap,
                    "temporal_tile": args.vae_temporal_tile,
                    "temporal_overlap": args.vae_temporal_overlap,
                },
                "gpu": torch.cuda.get_device_name(0),
            }
            if output.is_file() and not args.overwrite:
                record.update(status="existing", output=str(output), output_sha256=sha256(output))
                report_path.write_text(json.dumps(record, indent=2) + "\n")
                reports.append(record)
                continue

            print(
                f"generating {family}/{variant} at {width}x{height}; "
                f"motion strength={strength:.2f}",
                flush=True,
            )
            torch.cuda.reset_peak_memory_stats()
            started = time.time()
            try:
                with torch.inference_mode():
                    result = pipeline(
                        prompt=prompt,
                        seed=args.seed + item_index,
                        height=height,
                        width=width,
                        num_frames=num_frames,
                        frame_rate=fps,
                        images=[ImageConditioningInput(str(reference), 0, 1.0, None)],
                        video_conditioning=[(str(control), strength)],
                        enhance_prompt=False,
                        tiling_config=tiling,
                        conditioning_attention_strength=attention_strength,
                        skip_stage_2=args.skip_stage_2,
                        conditioning_attention_mask=None,
                        color_space=None,
                    )
                    encode_video(
                        video=result.video,
                        fps=fps,
                        audio=result.audio,
                        output_path=str(output),
                        video_chunks_number=get_video_chunks_number(
                            result.num_frames, result.tiling_config
                        ),
                        color_space=None,
                    )
                record.update(
                    status="generated",
                    output=str(output),
                    output_sha256=sha256(output),
                    elapsed_seconds=round(time.time() - started, 2),
                    peak_vram_gib=round(torch.cuda.max_memory_allocated() / 1024**3, 3),
                )
            except Exception as exc:  # noqa: BLE001
                traceback.print_exc()
                record.update(
                    status="failed",
                    elapsed_seconds=round(time.time() - started, 2),
                    error=f"{type(exc).__name__}: {exc}",
                )
            report_path.write_text(json.dumps(record, indent=2) + "\n")
            reports.append(record)
            print(json.dumps({"family": family, "status": record["status"]}), flush=True)
            torch.cuda.empty_cache()

    args.output_root.mkdir(parents=True, exist_ok=True)
    (args.output_root / "motion_track_batch_report.json").write_text(
        json.dumps(
            {
                "design": manifest["design"],
                "results": reports,
            },
            indent=2,
        )
        + "\n"
    )
    return 0 if all(record["status"] in {"generated", "existing"} for record in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
