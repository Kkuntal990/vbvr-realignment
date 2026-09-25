#!/usr/bin/env python3
"""Run LTX-2.3 with separate natural appearance and Canny control channels."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
import traceback
from pathlib import Path
from typing import Any


def sha256(path: Path) -> str:
    """Return the SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_control_strengths(values: list[float]) -> list[float]:
    """Validate and de-duplicate IC-LoRA strengths while retaining order."""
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


def validate_vae_tiles(
    spatial_tile: int,
    spatial_overlap: int,
    temporal_tile: int,
    temporal_overlap: int,
) -> None:
    """Validate explicit tiles against the LTX video-VAE latent grid."""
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
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--gemma-root", type=Path, required=True)
    parser.add_argument("--spatial-upscaler", type=Path, required=True)
    parser.add_argument("--union-lora", type=Path, required=True)
    parser.add_argument("--families", nargs="*", default=["O-18", "O-32"])
    parser.add_argument("--control-strengths", nargs="+", type=float, default=[1.0])
    parser.add_argument("--seed", type=int, default=20260922)
    parser.add_argument("--height", type=int, default=512)
    parser.add_argument("--width", type=int, default=512)
    parser.add_argument("--offload", choices=["none", "cpu", "disk"], default="cpu")
    parser.add_argument("--quantization", choices=["none", "fp8-cast"], default="none")
    parser.add_argument("--vae-spatial-tile", type=int, default=384)
    parser.add_argument("--vae-spatial-overlap", type=int, default=64)
    parser.add_argument("--vae-temporal-tile", type=int, default=32)
    parser.add_argument("--vae-temporal-overlap", type=int, default=8)
    parser.add_argument("--skip-stage-2", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def main() -> int:
    """Load LTX once, generate selected controlled clips, and record provenance."""
    args = parse_args()
    strengths = validate_control_strengths(args.control_strengths)
    validate_vae_tiles(
        args.vae_spatial_tile,
        args.vae_spatial_overlap,
        args.vae_temporal_tile,
        args.vae_temporal_overlap,
    )
    for path in (args.checkpoint, args.gemma_root, args.spatial_upscaler, args.union_lora):
        if not path.exists():
            raise FileNotFoundError(path)

    manifest = json.loads((args.input_root / "smoke_manifest.json").read_text())
    families = set(args.families)
    items = [item for item in manifest["items"] if item["family"] in families]
    if not items:
        raise RuntimeError(f"none of {sorted(families)} are present in {args.input_root}")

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
    union_lora = LoraPathStrengthAndSDOps(
        str(args.union_lora),
        1.0,
        LTXV_LORA_COMFY_RENAMING_MAP,
    )
    print(
        f"loading LTX-2.3 IC-LoRA on {torch.cuda.get_device_name(0)}; "
        f"offload={args.offload}; quantization={args.quantization}",
        flush=True,
    )
    quantization = (
        build_fp8_cast_policy(str(args.checkpoint)) if args.quantization == "fp8-cast" else None
    )
    pipe = ICLoraPipeline(
        model_paths=model_paths,
        spatial_upsampler_path=str(args.spatial_upscaler),
        loras=[union_lora],
        quantization=quantization,
        offload_mode=OffloadMode(args.offload),
    )
    tiling_config = TileSizeConfig(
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
    for item in items:
        family = str(item["family"])
        variant = str(item["variant_id"])
        source = args.input_root / family / "00" / "variants" / variant
        reference_path = source / "reference.png"
        control_path = source / "canny_control.mp4"
        num_frames = int(item["num_frames"])
        fps = float(item["fps"])
        prompt = (
            str(item["prompt"])
            + " The scene remains a photorealistic live-action photograph in every frame. "
            "The edge guide controls only geometry and motion; it does not define color, "
            "texture, material, lighting, or visual style."
        )

        for strength in strengths:
            tag = f"control_{strength:.2f}".replace(".", "p")
            destination = args.output_root / family / "00" / "variants" / variant / tag
            destination.mkdir(parents=True, exist_ok=True)
            output_path = destination / "ltx2_3_union_canny.mp4"
            report_path = destination / "ltx_ic_report.json"
            record: dict[str, Any] = {
                "status": "running",
                "model_id": "Lightricks/LTX-2.3",
                "control_model_id": "Lightricks/LTX-2.3-22b-IC-LoRA-Union-Control",
                "family": family,
                "variant": variant,
                "seed": args.seed,
                "height": args.height,
                "width": args.width,
                "num_frames": num_frames,
                "fps": fps,
                "control_strength": strength,
                "appearance_condition": str(reference_path),
                "appearance_strength": 1.0,
                "control_condition": str(control_path),
                "control_type": "canny",
                "raw_abstract_rgb_conditioning": False,
                "reference_sha256": sha256(reference_path),
                "control_sha256": sha256(control_path),
                "prompt": prompt,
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
            if output_path.is_file() and not args.overwrite:
                record.update(
                    status="existing",
                    output=str(output_path),
                    output_sha256=sha256(output_path),
                )
                report_path.write_text(json.dumps(record, indent=2) + "\n")
                reports.append(record)
                continue

            print(f"generating {family}/{variant} with control={strength:.2f}", flush=True)
            torch.cuda.reset_peak_memory_stats()
            started = time.time()
            try:
                # Match the official ICLoraPipeline CLI. Without inference mode,
                # streaming-built weights are inference tensors but the forward pass
                # tries to save activations for autograd, causing both excess VRAM and
                # a hard failure at the first denoising step.
                with torch.inference_mode():
                    result = pipe(
                        prompt=prompt,
                        seed=args.seed,
                        height=args.height,
                        width=args.width,
                        num_frames=num_frames,
                        frame_rate=fps,
                        images=[ImageConditioningInput(str(reference_path), 0, 1.0, None)],
                        video_conditioning=[(str(control_path), strength)],
                        enhance_prompt=False,
                        tiling_config=tiling_config,
                        conditioning_attention_strength=1.0,
                        skip_stage_2=args.skip_stage_2,
                        conditioning_attention_mask=None,
                        color_space=None,
                    )
                    # Video decoding is lazy: consuming result.video is still part
                    # of model inference and must remain in this context too.
                    encode_video(
                        video=result.video,
                        fps=fps,
                        audio=result.audio,
                        output_path=str(output_path),
                        video_chunks_number=get_video_chunks_number(
                            result.num_frames,
                            result.tiling_config,
                        ),
                        color_space=None,
                    )
                record.update(
                    status="generated",
                    output=str(output_path),
                    output_sha256=sha256(output_path),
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
    (args.output_root / "ltx_ic_batch_report.json").write_text(
        json.dumps(
            {
                "design": "natural frame-zero image + appearance-free Canny IC-LoRA control",
                "results": reports,
            },
            indent=2,
        )
        + "\n"
    )
    return 0 if all(record["status"] in {"generated", "existing"} for record in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
