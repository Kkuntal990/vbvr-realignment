#!/usr/bin/env python3
"""Run the Class-R "realify the composite" smoke with Editto (Ditto-1M sim2real).

Editto is an instruction video editor whose LoRA sits on the VACE branch of
Wan2.1-VACE-14B. Its documented sim2real instruction is literally ``Turn it into the
real domain.`` -- the de-CGI operation this project needs -- and unlike SeedVR2 it has a
real strength dial (``--lora_alpha``), which matters because a Class-R pass must change
appearance without moving answer pixels.

Input is the finished Arm C composite, whose motion is already exact, so the model is
only ever asked to translate appearance. Nothing here judges the result: the output is
inadmissible until ``gate_structure.py`` and ``gate_answer_colour.py`` accept it.

Three documented traps are handled here rather than discovered in a bad clip:

1. **The 4k+1 frame contract, and its clamp.** ``infer_ditto.py`` does
   ``num_frames = min(args.num_frames, len(video))`` and DiffSynth then rounds the result
   back UP to the next ``4k+1`` -- past the end of the decoded frames when the source is
   shorter than the request. O-18 is 70 frames against a default request of 73, so it
   would trip exactly this. We therefore pick, per clip, the largest ``4k+1`` that the
   source can actually supply.
2. **The weights must be passed as paths.** ``ModelConfig.download_resource`` defaults to
   ModelScope, whose runtime pull is the ~1.5 MB/s path that deadlocks ranks on its cache
   lock. Passing ``path=`` short-circuits ``download_if_necessary`` entirely.
3. **The tokenizer comes from a different repo by default** -- ``Wan2.1-T2V-1.3B``'s
   ``google/*``, not the VACE checkpoint's own. Left alone it would reach for the network
   mid-run; we point it at the staged copy.

Example:
    python scripts/themes/run_editto_smoke.py \
        --gallery /outputs/theme-smoke/natural-realism-gallery \
        --ditto /workspace/Ditto \
        --out /outputs/theme-smoke/natural-editto-smoke \
        --report /outputs/analysis/editto_smoke.json
"""

from __future__ import annotations

import argparse
import json
import logging
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# The documented sim2real instruction, verbatim from Ditto's example_prompts.txt and its
# ComfyUI workflow. Paraphrasing it would put us off the adapter's training distribution.
SIM2REAL_PROMPT = "Turn it into the real domain."

# The four items the Wan2.2-VACE-Fun-A14B smoke already ran, so Class R and Class M are
# scored on the same clips by the same gate rather than on sets that merely resemble
# each other. O-39 has no Arm C composite on the PVC and is deliberately not substituted.
SMOKE_ITEMS: tuple[dict[str, str], ...] = (
    {"family": "G-12", "variant": "solar_farm"},
    {"family": "O-15", "variant": "billiards_table"},
    {"family": "O-17", "variant": "watercolour_paper"},
    {"family": "O-18", "variant": "aquarium_tank"},
)

# Editto was trained at 832x480x73. Our composites are square, so the choice is between
# distorting them to the training aspect or holding the square and moving off it. We hold
# the square: a stretched frame changes every geometric quantity the benchmark measures.
DEFAULT_SIDE = 512

# Largest frame request. 73 = 4*18+1 is the trained length; per clip we take the largest
# 4k+1 that the source actually has.
MAX_FRAMES = 73

# Ditto's pipeline defaults to 50 sampling steps and does not expose them on the CLI. At
# 512 square that measured 76 minutes per clip on an A10, so the count is injected by the
# patch and kept configurable: a conditioning check does not need full-quality sampling.
DEFAULT_STEPS = 50

# Ditto's own ComfyUI workflow ships cfg 1.2 / shift 2.0 / vace_strength 0.975, while the
# DiffSynth pipeline defaults it silently inherits are cfg 5.0 / shift 5.0 / vace 1.0. When
# the VACE control is doing the work, guidance should be LOW -- cranking it amplifies a
# prompt that says only "Turn it into the real domain." and has nothing to anchor colour.
DEFAULT_CFG = 5.0
DEFAULT_SIGMA_SHIFT = 5.0
DEFAULT_VACE_SCALE = 1.0


@dataclass
class ItemResult:
    """Outcome of one clip through the editor.

    Attributes:
        family: VBVR family code.
        variant: Natural staging identifier.
        source: The Arm C composite fed in.
        output: The generated clip, when one was produced.
        source_frames: Frames the source actually has.
        num_frames: Frames requested, always 4k+1 and never above source_frames.
        status: ``generated_not_gated`` or ``failed``.
        elapsed_seconds: Wall time for the inference call.
        detail: Error text when the run failed.
    """

    family: str
    variant: str
    source: str
    output: str | None
    source_frames: int
    num_frames: int
    status: str
    elapsed_seconds: float = 0.0
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Return the result as a JSON-serialisable mapping."""
        return {
            "family": self.family,
            "variant": self.variant,
            "source": self.source,
            "output": self.output,
            "source_frames": self.source_frames,
            "num_frames": self.num_frames,
            "status": self.status,
            "elapsed_seconds": round(self.elapsed_seconds, 2),
            "detail": self.detail,
        }


@dataclass
class SmokeReport:
    """Everything needed to reproduce or audit the batch.

    Attributes:
        model: Base checkpoint the LoRA was applied to.
        lora: Path to the adapter used.
        lora_alpha: Adapter strength.
        prompt: The edit instruction.
        height: Render height.
        width: Render width.
        seed: Sampling seed.
        items: Per-clip results.
    """

    model: str
    lora: str
    lora_alpha: float
    prompt: str
    height: int
    width: int
    seed: int
    cfg_scale: float = DEFAULT_CFG
    sigma_shift: float = DEFAULT_SIGMA_SHIFT
    vace_scale: float = DEFAULT_VACE_SCALE
    steps: int = DEFAULT_STEPS
    items: list[ItemResult] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Return the report as a JSON-serialisable mapping."""
        return {
            "status": "generated_not_gated",
            "route": "class-R/editto-sim2real",
            "model": self.model,
            "lora": self.lora,
            "lora_alpha": self.lora_alpha,
            "prompt": self.prompt,
            "cfg_scale": self.cfg_scale,
            "sigma_shift": self.sigma_shift,
            "vace_scale": self.vace_scale,
            "steps": self.steps,
            "height": self.height,
            "width": self.width,
            "seed": self.seed,
            "items": [item.to_dict() for item in self.items],
        }


def frame_count(video: Path) -> int:
    """Return a clip's decoded frame count.

    Args:
        video: Path to the clip.

    Returns:
        Number of frames ffprobe can decode.
    """
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-count_frames",
            "-show_entries",
            "stream=nb_read_frames",
            "-of",
            "csv=p=0",
            str(video),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return int(result.stdout.strip().split(",")[0])


def largest_4k_plus_1(available: int, ceiling: int = MAX_FRAMES) -> int:
    """Return the largest ``4k+1`` frame count a clip can actually supply.

    DiffSynth rounds a non-conforming request UP, so asking for more frames than the
    source has produces an index past the end of the decoded list rather than an error.
    Choosing the count here is what keeps that from happening.

    Args:
        available: Frames the source clip has.
        ceiling: Never request more than this.

    Returns:
        A frame count congruent to 1 mod 4 and no greater than either bound.

    Raises:
        ValueError: If the clip is too short to form any valid request.
    """
    limit = min(available, ceiling)
    if limit < 5:
        raise ValueError(f"clip has only {available} frames; too short for a 4k+1 request")
    return limit - ((limit - 1) % 4)


def patch_inference_script(
    ditto_root: Path,
    model_root: Path,
    height: int = DEFAULT_SIDE,
    width: int = DEFAULT_SIDE,
    steps: int = DEFAULT_STEPS,
    cfg_scale: float = DEFAULT_CFG,
    sigma_shift: float = DEFAULT_SIGMA_SHIFT,
    vace_scale: float = DEFAULT_VACE_SCALE,
) -> Path:
    """Rewrite Ditto's inference script to load PVC weights instead of pulling them.

    The upstream script builds ``ModelConfig`` objects with ``model_id``/
    ``origin_file_pattern``, which resolves through ModelScope at runtime. We replace that
    block with explicit ``path=`` entries and pin the tokenizer, which otherwise defaults
    to a different repo entirely.

    It also pins the GENERATION geometry, which is not a nicety. ``infer_ditto.py`` passes
    ``--height``/``--width`` only to ``VideoData``, i.e. to the input resize, and never to
    ``pipe()`` -- whose own defaults are 480x832. The first run therefore resized a square
    control video to 512x512 and then generated at 832x480, and the mismatch made the VACE
    conditioning inert: the output was a close-up of text on paper with no relation to the
    control clip. Passing height/width here is what makes the control video actually bind.

    Args:
        ditto_root: Checkout of the Ditto repository.
        model_root: Directory holding the staged Wan2.1-VACE-14B files.
        height: Generation height, forced into the pipe() call.
        width: Generation width, forced into the pipe() call.
        steps: Sampling steps; Ditto's pipeline default of 50 is not CLI-exposed.
        cfg_scale: Classifier-free guidance. None of these three are CLI-exposed either, so
            the pipeline's own defaults applied on the first run -- cfg 5.0, shift 5.0 --
            against Ditto's shipped workflow, which uses 1.2 and 2.0. High guidance with a
            near-contentless instruction prompt amplifies the text direction and is what
            produced the oversaturated, bloom-haloed objects we measured.
        sigma_shift: Noise schedule shift.
        vace_scale: Strength of the VACE control branch.

    Returns:
        Path to the patched script.

    Raises:
        RuntimeError: If the expected pipeline construction cannot be found.
    """
    script = ditto_root / "inference" / "infer_ditto.py"
    source = script.read_text()
    if "WanVideoPipeline.from_pretrained" not in source:
        raise RuntimeError(f"{script} does not build a WanVideoPipeline; upstream changed")

    shards = sorted(model_root.glob("diffusion_pytorch_model-*-of-*.safetensors"))
    if not shards:
        raise RuntimeError(f"no DiT shards under {model_root}")
    shard_literal = "[\n" + "".join(f'        "{p}",\n' for p in shards) + "    ]"

    marker = "# THINKGEN_PATCHED_MODEL_CONFIGS"
    if marker in source:
        return script

    helper = f'''
{marker}
def _thinkgen_model_configs():
    """Return ModelConfigs bound to PVC paths, never a runtime ModelScope pull."""
    from diffsynth.pipelines.wan_video_new import ModelConfig

    return [
        ModelConfig(path={shard_literal}, offload_device="cpu"),
        ModelConfig(
            path="{model_root / "models_t5_umt5-xxl-enc-bf16.pth"}",
            offload_device="cpu",
        ),
        ModelConfig(path="{model_root / "Wan2.1_VAE.pth"}", offload_device="cpu"),
    ]


def _thinkgen_tokenizer_config():
    """Pin the tokenizer to the staged copy; the default points at another repo."""
    from diffsynth.pipelines.wan_video_new import ModelConfig

    return ModelConfig(path="{model_root / "google" / "umt5-xxl"}")

'''
    lines = source.splitlines(keepends=True)
    for index, line in enumerate(lines):
        if line.startswith("def ") or line.startswith("if __name__"):
            lines.insert(index, helper)
            break
    else:
        lines.append(helper)
    source = "".join(lines)

    # Replace whatever argument list upstream passes with our explicit one. The call is
    # rewritten rather than edited in place so an upstream change to the model list
    # cannot silently reintroduce a network fetch.
    start = source.index("WanVideoPipeline.from_pretrained")
    depth = 0
    end = start
    for position in range(source.index("(", start), len(source)):
        if source[position] == "(":
            depth += 1
        elif source[position] == ")":
            depth -= 1
            if depth == 0:
                end = position + 1
                break
    replacement = (
        "WanVideoPipeline.from_pretrained(\n"
        "        torch_dtype=torch.bfloat16,\n"
        "        device=device,\n"
        "        model_configs=_thinkgen_model_configs(),\n"
        "        tokenizer_config=_thinkgen_tokenizer_config(),\n"
        "    )"
    )
    source = source[:start] + replacement + source[end:]

    # Force generation geometry and step count into the pipe() call.
    anchor = "        tiled=True,\n    )"
    if anchor not in source:
        raise RuntimeError("could not find the pipe() call's tiled=True argument")
    source = source.replace(
        anchor,
        "        tiled=True,\n"
        f"        height={height},\n"
        f"        width={width},\n"
        f"        num_inference_steps={steps},\n"
        f"        cfg_scale={cfg_scale},\n"
        f"        sigma_shift={sigma_shift},\n"
        f"        vace_scale={vace_scale},\n"
        "    )",
        1,
    )
    script.write_text(source)
    logger.info("patched %s for PVC weights", script)
    return script


def run_item(
    item: dict[str, str],
    gallery: Path,
    ditto_root: Path,
    out_root: Path,
    args: argparse.Namespace,
) -> ItemResult:
    """Push one Arm C composite through Editto.

    Args:
        item: Family and variant identifiers.
        gallery: Root of the Arm C gallery.
        ditto_root: Checkout of the Ditto repository.
        out_root: Directory to write generated clips into.
        args: Parsed CLI arguments.

    Returns:
        The per-item result.
    """
    family, variant = item["family"], item["variant"]
    source = gallery / family / "00" / "variants" / variant / "arm_c.mp4"
    destination = out_root / family / "00" / "variants" / variant
    destination.mkdir(parents=True, exist_ok=True)
    output = destination / "editto.mp4"

    if not source.exists():
        return ItemResult(
            family, variant, str(source), None, 0, 0, "failed", detail="missing source"
        )

    available = frame_count(source)
    num_frames = largest_4k_plus_1(available, args.max_frames)
    logger.info(
        "%s/%s: %d source frames -> requesting %d (4k+1)", family, variant, available, num_frames
    )

    command = [
        "python",
        "inference/infer_ditto.py",
        "--input_video",
        str(source),
        "--output_video",
        str(output),
        "--prompt",
        args.prompt,
        "--lora_path",
        args.lora,
        "--lora_alpha",
        str(args.lora_alpha),
        "--num_frames",
        str(num_frames),
        "--height",
        str(args.height),
        "--width",
        str(args.width),
        "--seed",
        str(args.seed),
        "--fps",
        str(args.fps),
        "--device_id",
        "0",
    ]
    started = time.time()
    process = subprocess.run(command, cwd=ditto_root, capture_output=True, text=True)
    elapsed = time.time() - started
    # Echo the child's own output. Capturing it and printing only on failure hid whether
    # the LoRA was loaded at all -- "Loading Ditto LoRA model: ..." never reached the pod
    # log, so a successful-looking run carried no evidence of what it actually ran.
    for line in (process.stdout or "").splitlines():
        if any(k in line for k in ("LoRA", "Loading", "Warning", "Error")):
            logger.info("[ditto] %s", line)
    if process.returncode != 0 or not output.exists():
        tail = (process.stderr or process.stdout or "").strip().splitlines()[-25:]
        logger.error("%s/%s FAILED after %.0fs", family, variant, elapsed)
        return ItemResult(
            family,
            variant,
            str(source),
            None,
            available,
            num_frames,
            "failed",
            elapsed_seconds=elapsed,
            detail="\n".join(tail),
        )
    logger.info("%s/%s -> %s (%.0fs)", family, variant, output, elapsed)
    return ItemResult(
        family,
        variant,
        str(source),
        str(output),
        available,
        num_frames,
        "generated_not_gated",
        elapsed_seconds=elapsed,
    )


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gallery", type=Path, required=True)
    parser.add_argument("--ditto", type=Path, required=True)
    parser.add_argument("--model-root", type=Path, default=Path("/outputs/models/Wan2.1-VACE-14B"))
    parser.add_argument(
        "--lora", default="/outputs/models/Editto/models/ditto_sim2real.safetensors"
    )
    parser.add_argument("--lora-alpha", type=float, default=1.0)
    parser.add_argument("--prompt", default=SIM2REAL_PROMPT)
    parser.add_argument("--height", type=int, default=DEFAULT_SIDE)
    parser.add_argument("--width", type=int, default=DEFAULT_SIDE)
    parser.add_argument("--max-frames", type=int, default=MAX_FRAMES)
    parser.add_argument("--steps", type=int, default=DEFAULT_STEPS)
    parser.add_argument("--cfg-scale", type=float, default=DEFAULT_CFG)
    parser.add_argument("--sigma-shift", type=float, default=DEFAULT_SIGMA_SHIFT)
    parser.add_argument("--vace-scale", type=float, default=DEFAULT_VACE_SCALE)
    parser.add_argument("--fps", type=int, default=16)
    parser.add_argument("--seed", type=int, default=20260825)
    parser.add_argument(
        "--index",
        type=int,
        default=None,
        help=(
            "Process only SMOKE_ITEMS[index]. Used by the indexed Job so the four clips "
            "run on four GPUs concurrently: at ~50 sampling steps a serial batch is hours, "
            "and wall time then collapses to the single slowest clip plus model load."
        ),
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    return parser.parse_args()


def main() -> None:
    """Run the Editto smoke over the fixed item set."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    if args.height % 16 or args.width % 16:
        raise SystemExit("height and width must be multiples of 16 for the Wan VAE")

    patch_inference_script(
        args.ditto,
        args.model_root,
        height=args.height,
        width=args.width,
        steps=args.steps,
        cfg_scale=args.cfg_scale,
        sigma_shift=args.sigma_shift,
        vace_scale=args.vace_scale,
    )
    args.out.mkdir(parents=True, exist_ok=True)

    report = SmokeReport(
        model=str(args.model_root),
        lora=args.lora,
        lora_alpha=args.lora_alpha,
        prompt=args.prompt,
        height=args.height,
        width=args.width,
        seed=args.seed,
        cfg_scale=args.cfg_scale,
        sigma_shift=args.sigma_shift,
        vace_scale=args.vace_scale,
        steps=args.steps,
    )
    # The report is rewritten after EVERY item, not once at the end. At ~50 sampling steps
    # a four-clip batch runs for hours, and a crash or preemption on the last clip would
    # otherwise discard every clip before it -- the outputs would be on disk with nothing
    # recording what produced them.
    args.report.parent.mkdir(parents=True, exist_ok=True)
    if args.index is None:
        selected = list(SMOKE_ITEMS)
    else:
        if not 0 <= args.index < len(SMOKE_ITEMS):
            raise SystemExit(f"--index {args.index} out of range 0..{len(SMOKE_ITEMS) - 1}")
        selected = [SMOKE_ITEMS[args.index]]
        logger.info("shard %d/%d: %s", args.index, len(SMOKE_ITEMS), selected[0])

    for item in selected:
        report.items.append(run_item(item, args.gallery, args.ditto, args.out, args))
        args.report.write_text(json.dumps(report.to_dict(), indent=2))
        logger.info("report updated after %s/%s", item["family"], item["variant"])
    generated = sum(1 for i in report.items if i.status == "generated_not_gated")
    logger.info("wrote %s (%d/%d generated)", args.report, generated, len(report.items))
    if generated == 0:
        raise SystemExit("no clips generated")


if __name__ == "__main__":
    main()
