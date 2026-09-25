#!/usr/bin/env python3
"""Generate LTX-2.5 natural videos from a photo anchor and an aligned RGB timeline.

This is deliberately not plain image-to-video. Each call supplies two LTX video
conditions, in this order:

1. every frame of an aligned control clip at a tunable strength; and
2. the photographic first frame at strength 1.0.

``LTX2ConditionPipeline`` applies index-zero conditions by replacing the covered
latent tokens. The photo is therefore last so it overrides the control's first-frame
token, while the lower-strength sequence continues to guide the remaining timeline.
For the Arm C route the complete control is already natural RGB and carries exact
motion plus task colour; no abstract pixels reach the model. The ordering, domain,
contract, and hashes are written to every candidate report.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable

from PIL import Image

MODEL_ID = "Lightricks/LTX-2.5-Diffusers"
MODEL_DIR = Path("/outputs/models/LTX-2.5-Diffusers")
NEGATIVE = (
    "cartoon, animation, illustration, CGI, synthetic render, videogame, diagram, "
    "camera movement, zoom, jitter, flicker, object morphing, object duplication, "
    "missing object, changed object color, changed object count, broken geometry, "
    "wrong trajectory, impossible motion, unrequested structure, connecting rails, "
    "grooves, machinery, repeated pattern, text, watermark, blur"
)


@dataclass(frozen=True)
class CandidatePlan:
    """One auditable LTX generation call."""

    family: str
    variant: str
    motion_strength: float
    anchor_strength: float = 1.0
    condition_order: tuple[str, str] = ("full_vbvr_video", "photo_first_frame")


def sha256(path: Path) -> str:
    """Return the SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_strengths(strengths: Iterable[float]) -> list[float]:
    """Validate and de-duplicate motion strengths without changing their order."""
    result: list[float] = []
    for raw in strengths:
        strength = float(raw)
        if not 0.0 < strength < 1.0:
            raise ValueError(f"motion strength must be strictly between 0 and 1; got {raw}")
        if strength not in result:
            result.append(strength)
    if not result:
        raise ValueError("at least one motion strength is required")
    return result


def load_video(path: Path, width: int, height: int) -> list[Image.Image]:
    """Decode a complete control video to RGB PIL frames."""
    import cv2  # noqa: PLC0415

    capture = cv2.VideoCapture(str(path))
    frames: list[Image.Image] = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        image = Image.fromarray(frame)
        if image.size != (width, height):
            image = image.resize((width, height), Image.Resampling.LANCZOS)
        frames.append(image)
    capture.release()
    if not frames:
        raise RuntimeError(f"no frames decoded from {path}")
    if (len(frames) - 1) % 8:
        raise ValueError(
            f"LTX requires 8k+1 frames; {path} contains {len(frames)}. "
            "Prepare a padded VBVR control first."
        )
    return frames


def write_video(frames: list[Image.Image], path: Path, fps: int) -> None:
    """Write browser-compatible H.264 without creating an intermediate frame tree."""
    path.parent.mkdir(parents=True, exist_ok=True)
    process = subprocess.Popen(  # noqa: S603
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "image2pipe",
            "-vcodec",
            "png",
            "-r",
            str(fps),
            "-i",
            "-",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "17",
            str(path),
        ],
        stdin=subprocess.PIPE,
    )
    assert process.stdin is not None
    for frame in frames:
        buffer = io.BytesIO()
        frame.convert("RGB").save(buffer, format="PNG")
        process.stdin.write(buffer.getvalue())
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError(f"ffmpeg failed writing {path}")


def extract_frames(result: Any) -> list[Image.Image]:
    """Extract the first generated video from a Diffusers result."""
    frames = getattr(result, "frames", None)
    if frames is None and isinstance(result, dict):
        frames = result.get("frames")
    if frames is None:
        raise RuntimeError("LTX result has no frames")
    batch = frames[0] if frames and not isinstance(frames[0], Image.Image) else frames
    return [frame if isinstance(frame, Image.Image) else Image.fromarray(frame) for frame in batch]


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--model-dir", type=Path, default=MODEL_DIR)
    parser.add_argument("--families", nargs="*", default=["O-18", "O-32"])
    parser.add_argument("--motion-strengths", nargs="+", type=float, default=[0.25, 0.40])
    parser.add_argument("--seed", type=int, default=20260921)
    parser.add_argument("--width", type=int, default=512)
    parser.add_argument("--height", type=int, default=512)
    parser.add_argument("--steps", type=int, default=30)
    parser.add_argument("--guidance", type=float, default=3.0)
    return parser.parse_args()


def main() -> int:
    """Run every selected LTX candidate and write a batch report."""
    args = parse_args()
    strengths = validate_strengths(args.motion_strengths)
    manifest = json.loads((args.input_root / "smoke_manifest.json").read_text())
    items = [item for item in manifest["items"] if item["family"] in set(args.families)]
    if not items:
        raise RuntimeError(f"no requested families found in {args.input_root}")

    import torch  # noqa: PLC0415
    from diffusers import LTX2ConditionPipeline  # noqa: PLC0415
    from diffusers.pipelines.ltx2.pipeline_ltx2_condition import (  # noqa: PLC0415
        LTX2VideoCondition,
    )

    # Prompt enhancement is disabled by contract. Do not load its separate Gemma weights:
    # this saves roughly 10 GiB of host memory without changing the model input.
    print(f"loading LTX-2.5 pipeline from {args.model_dir}", flush=True)
    pipe = LTX2ConditionPipeline.from_pretrained(
        str(args.model_dir),
        torch_dtype=torch.bfloat16,
        prompt_enhancer=None,
        duration_head=None,
    )
    gpu_memory_gib = torch.cuda.get_device_properties(0).total_memory / 1024**3
    if gpu_memory_gib >= 44:
        # The active bf16 transformer is ~35.4 GiB. On 48 GiB-class GPUs it can
        # be transferred as one component; tiling leaves headroom for the VAE.
        offload_mode = "model_cpu_offload"
        pipe.enable_model_cpu_offload()
    else:
        # A single bf16 transformer component does not fit safely on a 48 GiB card.
        offload_mode = "sequential_cpu_offload"
        pipe.enable_sequential_cpu_offload()
    if hasattr(pipe.vae, "enable_tiling"):
        pipe.vae.enable_tiling()
    print(
        f"pipeline ready on {torch.cuda.get_device_name(0)} "
        f"({gpu_memory_gib:.1f} GiB); offload={offload_mode}",
        flush=True,
    )
    reports: list[dict[str, Any]] = []

    for item in items:
        family = str(item["family"])
        variant = str(item["variant_id"])
        source = args.input_root / family / "00" / "variants" / variant
        control_path = source / "control_padded.mp4"
        anchor_path = source / "reference.png"
        control = load_video(control_path, args.width, args.height)
        anchor = Image.open(anchor_path).convert("RGB")
        if anchor.size != (args.width, args.height):
            anchor = anchor.resize((args.width, args.height), Image.Resampling.LANCZOS)

        for motion_strength in strengths:
            conditioning_contract = item.get("conditioning_contract", {})
            control_kind = (
                "natural_arm_c_rgb_video"
                if conditioning_contract.get("abstract_pixels_reach_model") is False
                else "full_vbvr_video"
            )
            plan = CandidatePlan(
                family,
                variant,
                motion_strength,
                condition_order=(control_kind, "photo_first_frame"),
            )
            tag = f"motion_{motion_strength:.2f}".replace(".", "p")
            output_dir = args.output_root / family / "00" / "variants" / variant / tag
            output_dir.mkdir(parents=True, exist_ok=True)
            output_path = output_dir / "ltx2_5.mp4"
            report_path = output_dir / "ltx_report.json"
            record: dict[str, Any] = {
                "status": "running",
                "model_id": MODEL_ID,
                "model_dir": str(args.model_dir),
                "plan": asdict(plan),
                "control": str(control_path),
                "control_sha256": sha256(control_path),
                "control_kind": control_kind,
                "conditioning_contract": conditioning_contract,
                "colour_targets": item.get("colour_targets"),
                "task_mask": item.get("task_mask"),
                "anchor": str(anchor_path),
                "anchor_sha256": sha256(anchor_path),
                "frames": len(control),
                "fps": int(item["fps"]),
                "width": args.width,
                "height": args.height,
                "steps": args.steps,
                "guidance_scale": args.guidance,
                "seed": args.seed,
                "prompt": item["prompt"],
                "negative_prompt": NEGATIVE,
                "prompt_enhancement": False,
                "gpu": torch.cuda.get_device_name(0),
                "gpu_memory_gib": round(gpu_memory_gib, 3),
                "offload_mode": offload_mode,
            }
            try:
                print(
                    f"starting {family}/{variant} at motion strength {motion_strength:.2f} "
                    f"with {len(control)} frames",
                    flush=True,
                )
                # The full video comes first. The photo is intentionally last so its
                # strength-1 latent replaces the control's first-frame latent.
                conditions = [
                    LTX2VideoCondition(frames=control, index=0, strength=motion_strength),
                    LTX2VideoCondition(frames=anchor, index=0, strength=1.0),
                ]
                started = time.time()
                result = pipe(
                    conditions=conditions,
                    prompt=item["prompt"],
                    negative_prompt=NEGATIVE,
                    width=args.width,
                    height=args.height,
                    num_frames=len(control),
                    frame_rate=float(item["fps"]),
                    num_inference_steps=args.steps,
                    guidance_scale=args.guidance,
                    stg_scale=1.0,
                    modality_scale=3.0,
                    guidance_rescale=0.7,
                    generator=torch.Generator(device="cuda").manual_seed(args.seed),
                    output_type="pil",
                    enable_prompt_enhancement=False,
                )
                frames = extract_frames(result)
                if len(frames) != len(control):
                    raise RuntimeError(f"expected {len(control)} output frames, got {len(frames)}")
                write_video(frames, output_path, int(item["fps"]))
                record.update(
                    status="generated",
                    output=str(output_path),
                    output_sha256=sha256(output_path),
                    elapsed_seconds=round(time.time() - started, 2),
                    peak_vram_gib=round(torch.cuda.max_memory_allocated() / 1024**3, 3),
                )
            except Exception as exc:  # noqa: BLE001
                record.update(status="failed", error=f"{type(exc).__name__}: {exc}")
            report_path.write_text(json.dumps(record, indent=2) + "\n")
            reports.append(record)
            print(
                json.dumps(
                    {
                        "family": family,
                        "strength": motion_strength,
                        "status": record["status"],
                    }
                )
            )
            torch.cuda.empty_cache()

    args.output_root.mkdir(parents=True, exist_ok=True)
    (args.output_root / "ltx_batch_report.json").write_text(
        json.dumps(
            {
                "model_id": MODEL_ID,
                "design": manifest.get(
                    "design",
                    "aligned RGB video condition followed by strength-1 photo first frame",
                ),
                "results": reports,
            },
            indent=2,
        )
        + "\n"
    )
    return 0 if all(report["status"] == "generated" for report in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
