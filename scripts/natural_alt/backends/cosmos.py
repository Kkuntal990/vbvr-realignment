#!/usr/bin/env python3
"""Cosmos3-Nano backend -- the non-Wan ground-truth arm.

``docs/model-family-decision.md`` section 2.2 picks NVIDIA Cosmos3-Nano as the shipped
different-family arm.  It is chosen for **validity, format and licence, not physics**:
Physics-IQ Verified puts Cosmos3-Nano at 30.3 and Wan 2.2 14B at 32.2, one statistical tie
apart.  Read that document before quoting this backend as an upgrade.

Every fact below was read off a primary source on 2026-08-27 -- the staged checkpoint's own
``model_index.json`` / ``transformer/config.json`` / ``vae/config.json``, the model card at
``/outputs/models/Cosmos3-Nano/README.md``, and ``pipeline_cosmos3_omni.py`` in diffusers
main.  ``docs/cosmos-env-notes.md`` holds the URLs and the derivations.  Three of those facts
contradict the decision doc's summary, and all three change code:

1. **The import name is ``Cosmos3OmniPipeline``** (exported from diffusers main), but the
   checkpoint's ``model_index.json`` declares ``_class_name: Cosmos3OmniDiffusersPipeline``
   and lists a ``vision_encoder`` the pipeline's ``__init__`` does not take.  So
   ``DiffusionPipeline.from_pretrained`` cannot resolve this repo -- the concrete class must
   be named explicitly.  Both spellings are tried and the winner is recorded.
2. **The native frame rate is 24, not 16.**  ``transformer/config.json`` has
   ``base_fps: 24``, the pipeline's ``fps`` default is ``24.0``, and the card's 189-frame
   default pairs with a 7.875 s sound duration -- 189/24 exactly.
3. **The VAE is ``AutoencoderKLWan`` with ``_name_or_path: Wan-AI/Wan2.2-TI2V-5B-Diffusers``**
   -- literally the VAE of the model under test.  The transformer tower is an independent
   NVIDIA Mixture-of-Transformers pretrain and that is where the physics prior lives, but the
   latent space and pixel decoder are shared with Wan2.2-TI2V-5B.  "Independent family" is
   therefore a claim about the generator, not the whole stack.  It belongs in the dataset
   card, so it is written into every clip's provenance and cannot be quietly lost.

**Two silent-damage guards, both from this project's own scar tissue.**  The pipeline
*centre-crops* a conditioning image to the requested size (docstring: "resized while
preserving its aspect ratio, then center-cropped"), so asking for 1:1 output from an 832x480
plate would discard its left and right thirds -- on O-24 that is dominoes 1 and 8, i.e. the
answer.  And the size must be a multiple of 32.  Neither is rounded or cropped silently:
``check_size`` raises, and an aspect change needs an explicit ``allow_aspect_change=True``.

**The guardrail is not optional.**  Cosmos ships under OpenMDW-1.1, whose grant terminates on
guardrail bypass, so this module has no disable switch: the checker is built with
``enable_safety_checker=True`` and every call passes ``enable_safety_check=True``.  If
``cosmos_guardrail`` is missing or its **gated** checkpoint is unreachable, :func:`preflight`
and :meth:`CosmosBackend.load` fail loudly with the URL to request access.  The correct
response to a missing guardrail is the MAGI-1 arm (decision doc section 7, question 3), never
a bypass.

Example:
    python scripts/natural_alt/backends/cosmos.py --preflight-only
    python scripts/natural_alt/backends/cosmos.py --input-dir outputs/natural-alt/input/O-24 \\
        --frames 189 --height 480 --width 480 --report /tmp/cosmos_probe.json
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

from PIL import Image

if __package__:
    from .base import Backend, BackendSpec, GenerationStats, require_multiple
else:  # run as a file: python scripts/natural_alt/backends/cosmos.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from backends.base import (  # noqa: E402
        Backend,
        BackendSpec,
        GenerationStats,
        require_multiple,
    )

logger = logging.getLogger(__name__)

BACKEND_NAME = "cosmos"

# Never a run-time Hub fetch for the model: 33 GB staged and verified 2026-08-27.
DEFAULT_MODEL_DIR = Path("/outputs/models/Cosmos3-Nano")
DEFAULT_NEGATIVE_PROMPT_JSON = "assets/negative_prompt.json"

# nvidia/Cosmos-Guardrail1 is GATED on the Hub ("You need to agree to share your contact
# information") and carries the NVIDIA Open Model License, which is the licence with the
# guardrail-circumvention prohibition.  An unreachable guardrail is a hard stop.
GUARDRAIL_PACKAGE = "cosmos_guardrail"
GUARDRAIL_REPO_URL = "https://huggingface.co/nvidia/Cosmos-Guardrail1"

# vae/config.json scale_factor_spatial 16 x transformer latent_patch_size 2 -> multiples of 32.
VAE_SPATIAL_STRIDE = 16
LATENT_PATCH_SIZE = 2
SIZE_MULTIPLE = VAE_SPATIAL_STRIDE * LATENT_PATCH_SIZE

# vae/config.json scale_factor_temporal 4 with the first frame in its own latent -> 4k+1.
# Card: "durations from 5 to 400 frames, with 189 frames as the default"; 397 is the largest
# legal 4k+1 inside that range.
TEMPORAL_STRIDE = 4
MIN_FRAMES = 5
MAX_FRAMES = 397
DEFAULT_FRAMES = 189

# Card: "Video: ... Max number of frames = 5" for conditioning input -- exactly latent
# indexes 0 (frame 0) and 1 (frames 1-4) at temporal compression 4.
MAX_PREFIX_FRAMES = 5

NATIVE_FPS = 24
DEFAULT_STEPS = 35
DEFAULT_GUIDANCE = 6.0
# The card's own diffusers recipe rebuilds the scheduler with flow_shift=10.0 while the staged
# scheduler_config.json ships 1.0, so this must be applied explicitly or the sampling schedule
# is not the one NVIDIA tested.
DEFAULT_FLOW_SHIFT = 10.0

DTYPE_NAME = "bfloat16"  # card: "Only BF16 precision is tested."
ASPECT_TOLERANCE = 1e-3

# Per-call options this backend understands.  Anything else raises: base.Backend's contract
# is that a silently dropped option is a wrong clip that looks right.
KNOWN_OPTIONS = frozenset({"allow_aspect_change", "fps", "num_inference_steps", "guidance_scale"})

# Env names a caller might reach for to switch the guardrail off.  Refused, loudly.
_BYPASS_ENV_VARS = (
    "COSMOS_DISABLE_GUARDRAIL",
    "COSMOS_DISABLE_SAFETY_CHECKER",
    "COSMOS_ENABLE_SAFETY_CHECKER",
    "DISABLE_COSMOS_GUARDRAIL",
)


class GuardrailUnavailableError(RuntimeError):
    """The Cosmos safety guardrail could not be loaded, so the backend must not run."""


class CosmosEnvironmentError(RuntimeError):
    """The environment cannot run Cosmos3 -- diffusers, torch or the checkpoint is wrong."""


# ---------------------------------------------------------------------------------------
# Pure helpers -- no torch, no diffusers, unit-testable on a laptop
# ---------------------------------------------------------------------------------------


def check_size(height: int, width: int) -> dict[str, Any]:
    """Verify a generation size against the Wan VAE and 2x2 latent patching.

    Raises rather than rounds, following ``base.require_multiple``: silently resampling the
    plate is the error class that cropped and stretched every VBVR clip once already.

    Args:
        height: requested pixel height.
        width: requested pixel width.

    Returns:
        A note recording the accepted size, for provenance.

    Raises:
        ValueError: if either dimension is not a positive multiple of 32.
    """
    require_multiple(height, SIZE_MULTIPLE, "height", BACKEND_NAME)
    require_multiple(width, SIZE_MULTIPLE, "width", BACKEND_NAME)
    return {"height": height, "width": width, "multiple": SIZE_MULTIPLE}


def plan_frames(num_frames: int) -> tuple[int, dict[str, Any]]:
    """Choose the legal ``4k+1`` length to generate so the result can be trimmed exactly.

    Cosmos emits ``4k+1`` frames, so a request that is not ``4k+1`` is rounded **up** and the
    tail is trimmed by the caller -- never rounded down, which would return fewer frames than
    asked for.

    Args:
        num_frames: frames the caller wants back.

    Returns:
        The frame count to generate and a note with the trim that will follow.

    Raises:
        ValueError: if ``num_frames`` is not positive or cannot be satisfied within
            ``[5, 397]``.
    """
    if num_frames <= 0:
        raise ValueError(f"{BACKEND_NAME}: num_frames must be positive; got {num_frames}")
    if num_frames > MAX_FRAMES:
        raise ValueError(
            f"{BACKEND_NAME}: num_frames={num_frames} exceeds the largest legal length "
            f"{MAX_FRAMES} (4k+1 inside the card's 5-400 range)"
        )
    generated = max(MIN_FRAMES, num_frames)
    remainder = (generated - 1) % TEMPORAL_STRIDE
    if remainder:
        generated += TEMPORAL_STRIDE - remainder
    if generated > MAX_FRAMES:
        raise ValueError(
            f"{BACKEND_NAME}: num_frames={num_frames} rounds up to {generated}, past the "
            f"largest legal length {MAX_FRAMES}"
        )
    return generated, {
        "requested": num_frames,
        "generated": generated,
        "trimmed": generated - num_frames,
        "stride": TEMPORAL_STRIDE,
        "range": [MIN_FRAMES, MAX_FRAMES],
    }


def condition_frame_indexes(num_prefix_frames: int) -> tuple[int, ...]:
    """Latent indexes to hold clean for ``num_prefix_frames`` conditioning frames.

    The Wan VAE puts frame 0 in latent 0 and frames 1-4 in latent 1, which is why the card
    caps video conditioning at 5 frames.  One frame pins latent 0 only; two to five pin
    latents 0 and 1 -- the pipeline's own default.

    Args:
        num_prefix_frames: how many real conditioning frames are supplied.

    Returns:
        The tuple for ``condition_frame_indexes_vision``.

    Raises:
        ValueError: if the count is outside ``[1, 5]``.
    """
    if not 1 <= num_prefix_frames <= MAX_PREFIX_FRAMES:
        raise ValueError(
            f"{BACKEND_NAME}: num_prefix_frames must be in [1, {MAX_PREFIX_FRAMES}]; "
            f"got {num_prefix_frames}"
        )
    return (0,) if num_prefix_frames == 1 else (0, 1)


def trim_prefix(frames: Sequence[Any]) -> tuple[list[Any], dict[str, Any]]:
    """Cut a prefix down to the 5 frames Cosmos accepts, keeping the FIRST five.

    ``condition_video_keep="first"`` anchors the leading frames, so dropping from the tail is
    the only trim that keeps frame 0 as the plate -- which the G1 anchor gate requires.
    """
    kept = list(frames[:MAX_PREFIX_FRAMES])
    note = {
        "supplied": len(frames),
        "used": len(kept),
        "max": MAX_PREFIX_FRAMES,
        "trimmed": len(kept) != len(frames),
        "keep": "first",
    }
    return kept, note


def assert_no_guardrail_bypass(env: dict[str, str] | None = None) -> None:
    """Refuse to run if the environment asks for the guardrail to be switched off.

    Args:
        env: environment mapping to inspect; defaults to ``os.environ``.

    Raises:
        GuardrailUnavailableError: if any bypass variable requests a disabled guardrail.
    """
    env = dict(os.environ) if env is None else env
    for name in _BYPASS_ENV_VARS:
        if name not in env:
            continue
        value = env[name].strip().lower()
        disabling = (
            value in {"1", "true", "yes", "on"}
            if name.startswith(("COSMOS_DISABLE", "DISABLE"))
            else value in {"0", "false", "no", "off"}
        )
        if disabling:
            raise GuardrailUnavailableError(
                f"{name}={env[name]!r} asks to bypass the Cosmos guardrail. Refused: "
                "OpenMDW-1.1 terminates automatically on guardrail bypass, which would make "
                "every clip generated here unshippable. If the guardrail cannot be obtained, "
                "use the MAGI-1 backend (docs/model-family-decision.md section 2.2)."
            )


def check_aspect(
    plate_size: tuple[int, int], height: int, width: int, allow_aspect_change: bool
) -> dict[str, Any]:
    """Refuse a generation size that would centre-crop the plate, unless opted into.

    ``Cosmos3OmniPipeline`` resizes a conditioning image preserving its aspect ratio and then
    **centre-crops** to the requested size.  On an 832x480 plate asked for 1:1 that silently
    discards the left and right thirds, which on O-24 removes dominoes 1 and 8 -- the answer.

    Args:
        plate_size: ``(width, height)`` of the plate as loaded.
        height: requested output height.
        width: requested output width.
        allow_aspect_change: opt in to the crop (a capability probe may; a GT run must not).

    Returns:
        A note recording the plate size, the target and whether the aspect changed.

    Raises:
        ValueError: on an unapproved aspect change.
    """
    plate_w, plate_h = plate_size
    changed = abs(plate_w / plate_h - width / height) > ASPECT_TOLERANCE
    if changed and not allow_aspect_change:
        raise ValueError(
            f"{BACKEND_NAME}: the plate is {plate_w}x{plate_h} but generation is "
            f"{width}x{height}; Cosmos centre-crops the conditioning image to the output "
            "aspect, which would cut answer-bearing objects out of the frame. Generate at "
            "the plate's own aspect, or pass allow_aspect_change=True to accept the crop."
        )
    return {
        "plate": [plate_w, plate_h],
        "target": [width, height],
        "aspect_changed": changed,
        "allowed": allow_aspect_change,
    }


def fit_image(image: Image.Image, height: int, width: int) -> Image.Image:
    """Resize an image to exactly ``width x height`` so the pipeline's centre-crop is a no-op."""
    if (image.width, image.height) == (width, height):
        return image
    return image.resize((width, height), Image.LANCZOS)


@dataclass
class CosmosCallRecord:
    """Everything about one :meth:`CosmosBackend.generate` call worth carrying into a report."""

    seed: int | None = None
    fps: float = float(NATIVE_FPS)
    num_inference_steps: int = DEFAULT_STEPS
    guidance_scale: float = DEFAULT_GUIDANCE
    flow_shift: float = DEFAULT_FLOW_SHIFT
    conditioning: str = ""
    condition_frame_indexes: list[int] = field(default_factory=list)
    frames: dict[str, Any] = field(default_factory=dict)
    size: dict[str, Any] = field(default_factory=dict)
    aspect: dict[str, Any] = field(default_factory=dict)
    prefix: dict[str, Any] = field(default_factory=dict)
    add_resolution_template: bool = True
    add_duration_template: bool = True
    prompt_format: str = "plain"
    output_attr: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Return the record as a JSON-serialisable mapping."""
        return {
            "seed": self.seed,
            "fps": self.fps,
            "num_inference_steps": self.num_inference_steps,
            "guidance_scale": self.guidance_scale,
            "flow_shift": self.flow_shift,
            "conditioning": self.conditioning,
            "condition_frame_indexes": self.condition_frame_indexes,
            "frames": self.frames,
            "size": self.size,
            "aspect": self.aspect,
            "prefix": self.prefix,
            "add_resolution_template": self.add_resolution_template,
            "add_duration_template": self.add_duration_template,
            "prompt_format": self.prompt_format,
            "output_attr": self.output_attr,
        }


# ---------------------------------------------------------------------------------------
# Environment discovery
# ---------------------------------------------------------------------------------------


def guardrail_status() -> dict[str, Any]:
    """Report whether the Cosmos guardrail is importable, without importing torch.

    Returns:
        A mapping with ``available``, the gated repo URL, and the standing policy flags.
    """
    import importlib.util

    spec = importlib.util.find_spec(GUARDRAIL_PACKAGE)
    status: dict[str, Any] = {
        "package": GUARDRAIL_PACKAGE,
        "available": spec is not None,
        "repo": GUARDRAIL_REPO_URL,
        "gated": True,
        "enabled": True,
        "bypass_allowed": False,
    }
    if spec is not None:
        try:
            from importlib.metadata import version

            status["version"] = version("cosmos-guardrail")
        except Exception:  # noqa: BLE001 - a missing dist name must not break discovery
            status["version"] = "unknown"
    return status


def read_model_index(model_dir: Path) -> dict[str, Any]:
    """Read the staged ``model_index.json`` -- the checkpoint's own claim about its class."""
    path = Path(model_dir) / "model_index.json"
    if not path.exists():
        raise CosmosEnvironmentError(f"missing {path} -- is {model_dir} the staged Cosmos repo?")
    return json.loads(path.read_text())


def read_vae_config(model_dir: Path) -> dict[str, Any]:
    """Read ``vae/config.json`` so the Wan-VAE provenance travels with every clip."""
    path = Path(model_dir) / "vae" / "config.json"
    return json.loads(path.read_text()) if path.exists() else {}


def preflight(model_dir: Path | str = DEFAULT_MODEL_DIR) -> dict[str, Any]:
    """Check every precondition for a Cosmos run and say which one failed.

    A failed spike that says which rung broke is the deliverable, so each check records its
    own verdict instead of raising on the first problem.  The one exception is a guardrail
    bypass request, which is a licence violation and stops everything.

    Args:
        model_dir: the staged Cosmos3-Nano directory.

    Returns:
        A report with an ``ok`` flag and one entry per check.

    Raises:
        GuardrailUnavailableError: if the environment requests a guardrail bypass.
    """
    assert_no_guardrail_bypass()
    model_dir = Path(model_dir)
    report: dict[str, Any] = {"model_dir": str(model_dir), "checks": {}}

    def _check(name: str, ok: bool, **detail: Any) -> None:
        report["checks"][name] = {"ok": bool(ok), **detail}

    _check("model_dir_exists", model_dir.is_dir())
    for sub in ("transformer", "vae", "scheduler", "text_tokenizer"):
        _check(f"has_{sub}", (model_dir / sub).is_dir())

    try:
        index = read_model_index(model_dir)
    except Exception as exc:  # noqa: BLE001 - discovery must report, not crash
        _check("model_index_readable", False, error=str(exc))
    else:
        _check("model_index_readable", True)
        report["model_index_class"] = index.get("_class_name", "")
        report["model_index_diffusers_version"] = index.get("_diffusers_version", "")

    vae_config = read_vae_config(model_dir)
    report["vae_class"] = vae_config.get("_class_name", "")
    report["vae_name_or_path"] = vae_config.get("_name_or_path", "")

    try:
        import torch
    except Exception as exc:  # noqa: BLE001
        _check("torch_import", False, error=f"{type(exc).__name__}: {exc}")
    else:
        _check("torch_import", True)
        report["torch_version"] = torch.__version__
        cuda = torch.cuda.is_available()
        _check("torch_cuda", cuda)
        if cuda:
            report["gpu_name"] = torch.cuda.get_device_name(0)
            report["gpu_total_gb"] = round(
                torch.cuda.get_device_properties(0).total_memory / 1024**3, 2
            )
            _check("bf16_supported", bool(torch.cuda.is_bf16_supported()))

    try:
        import diffusers
    except Exception as exc:  # noqa: BLE001
        _check("diffusers_import", False, error=f"{type(exc).__name__}: {exc}")
    else:
        _check("diffusers_import", True)
        report["diffusers_version"] = diffusers.__version__
        has_class = hasattr(diffusers, "Cosmos3OmniPipeline")
        _check(
            "diffusers_has_Cosmos3OmniPipeline",
            has_class,
            hint=""
            if has_class
            else 'pip install "diffusers @ git+https://github.com/huggingface/diffusers.git"'
            " -- Cosmos3OmniPipeline is only in diffusers main; the released wheel stops at"
            " Cosmos2_5_PredictBasePipeline",
        )

    try:
        import transformers
    except Exception as exc:  # noqa: BLE001
        _check("transformers_import", False, error=f"{type(exc).__name__}: {exc}")
    else:
        _check("transformers_import", True)
        report["transformers_version"] = transformers.__version__
        _check(
            "transformers_has_Qwen3VL",
            hasattr(transformers, "Qwen3VLVisionModel"),
            hint="model_index.json lists a Qwen3VLVisionModel vision_encoder",
        )

    guard = guardrail_status()
    report["guardrail"] = guard
    _check(
        "guardrail_available",
        guard["available"],
        hint=""
        if guard["available"]
        else f"pip install {GUARDRAIL_PACKAGE}; its checkpoint repo {GUARDRAIL_REPO_URL} is "
        "GATED -- request access with the run's HF_TOKEN account. Never pass "
        "enable_safety_checker=False: OpenMDW-1.1 terminates on guardrail bypass",
    )

    report["ok"] = all(c["ok"] for c in report["checks"].values())
    return report


# ---------------------------------------------------------------------------------------
# Backend
# ---------------------------------------------------------------------------------------


class CosmosBackend(Backend):
    """Cosmos3-Nano through ``diffusers.Cosmos3OmniPipeline``, pinned to the staged weights.

    The pipeline is built once (lazily on first :meth:`generate`, or eagerly via
    :meth:`load`) and reused across items and seeds.  Construction touches no weights and
    needs no CUDA, so a dry run on a laptop reaches the same code path as a pod.
    """

    def __init__(
        self,
        model_dir: Path | str = DEFAULT_MODEL_DIR,
        steps: int = DEFAULT_STEPS,
        cfg: float = DEFAULT_GUIDANCE,
        flow_shift: float = DEFAULT_FLOW_SHIFT,
        fps: int = NATIVE_FPS,
        offload: bool = False,
        add_resolution_template: bool = True,
        add_duration_template: bool = True,
        allow_aspect_change: bool = False,
        device: str = "cuda",
    ) -> None:
        """Configure the backend; no weights are touched here.

        Args:
            model_dir: staged Cosmos3-Nano directory -- never a Hub id, so no run-time fetch.
            steps: denoising steps; the card's own recipe uses 35.
            cfg: guidance scale; the card's own recipe uses 6.0.
            flow_shift: UniPC flow shift; the card rebuilds the scheduler with 10.0 while the
                staged ``scheduler_config.json`` ships 1.0.
            fps: generation frame rate; 24 is native (``transformer/config.json base_fps``).
            offload: use accelerate model CPU offload instead of resident ``device_map``.
            add_resolution_template: pipeline default. NVIDIA's server examples disable it,
                but only alongside a JSON-upsampled prompt that already carries ``resolution``.
            add_duration_template: as above, for duration.
            allow_aspect_change: default for the per-call aspect guard.
            device: torch device string.

        Raises:
            GuardrailUnavailableError: if the environment requests a guardrail bypass.
        """
        assert_no_guardrail_bypass()
        self.model_dir = Path(model_dir)
        self.steps = int(steps)
        self.cfg = float(cfg)
        self.flow_shift = float(flow_shift)
        self.fps = int(fps)
        self.offload = bool(offload)
        self.add_resolution_template = bool(add_resolution_template)
        self.add_duration_template = bool(add_duration_template)
        self.allow_aspect_change = bool(allow_aspect_change)
        self.device = str(device)
        self.pipe: Any = None
        self._last_stats: GenerationStats | None = None
        self._call = CosmosCallRecord(
            fps=float(fps),
            num_inference_steps=self.steps,
            guidance_scale=self.cfg,
            flow_shift=self.flow_shift,
            add_resolution_template=self.add_resolution_template,
            add_duration_template=self.add_duration_template,
        )
        self._env: dict[str, Any] = {}
        self._default_negative: str | None = None

    @classmethod
    def from_args(cls, args: Any) -> "CosmosBackend":
        """Build from a parsed CLI namespace.

        Args:
            args: namespace with any of ``cosmos_model_dir``, ``cosmos_steps``,
                ``cosmos_cfg``, ``cosmos_flow_shift``, ``cosmos_fps``, ``cosmos_offload``,
                ``cosmos_allow_aspect_change``, ``device``.

        Returns:
            The backend.
        """
        return cls(
            model_dir=Path(getattr(args, "cosmos_model_dir", DEFAULT_MODEL_DIR)),
            steps=int(getattr(args, "cosmos_steps", DEFAULT_STEPS)),
            cfg=float(getattr(args, "cosmos_cfg", DEFAULT_GUIDANCE)),
            flow_shift=float(getattr(args, "cosmos_flow_shift", DEFAULT_FLOW_SHIFT)),
            fps=int(getattr(args, "cosmos_fps", NATIVE_FPS)),
            offload=bool(getattr(args, "cosmos_offload", False)),
            allow_aspect_change=bool(getattr(args, "cosmos_allow_aspect_change", False)),
            device=str(getattr(args, "device", "cuda")),
        )

    @property
    def spec(self) -> BackendSpec:
        """Return the static description of this backend."""
        return BackendSpec(
            name=BACKEND_NAME,
            family="cosmos-3",
            model_id="nvidia/Cosmos3-Nano",
            licence="OpenMDW-1.1",
            native_fps=self.fps,
            size_multiple=SIZE_MULTIPLE,
            frame_quantum=TEMPORAL_STRIDE,
            max_prefix_frames=MAX_PREFIX_FRAMES,
            notes=(
                "Shipped non-Wan arm, chosen for validity/format/licence, NOT physics "
                "(Physics-IQ Verified 30.3 vs Wan 2.2 14B 32.2 -- one tie band). Emits 4k+1 "
                "frames and trims the tail. bf16 only. Attribution 'Built on NVIDIA Cosmos' "
                "is required and the guardrail must never be bypassed. CAVEAT: the VAE is "
                "AutoencoderKLWan from Wan2.2-TI2V-5B, so the latent space is shared with the "
                "model under test even though the transformer tower is not."
            ),
        )

    # -- loading ------------------------------------------------------------------------

    def load(self) -> None:
        """Build the pipeline from the staged weights, with the guardrail enabled.

        Raises:
            GuardrailUnavailableError: if ``cosmos_guardrail`` is missing or its gated
                checkpoint cannot be fetched.
            CosmosEnvironmentError: if diffusers lacks ``Cosmos3OmniPipeline`` or the
                checkpoint is not where it should be.
        """
        assert_no_guardrail_bypass()
        if self.pipe is not None:
            return
        report = preflight(self.model_dir)
        guard = report["guardrail"]
        if not guard["available"]:
            raise GuardrailUnavailableError(
                f"{GUARDRAIL_PACKAGE} is not installed, so the Cosmos safety checker cannot be "
                f"constructed. Install it and request access to the gated checkpoint at "
                f"{GUARDRAIL_REPO_URL}. Disabling the guardrail is not an option: OpenMDW-1.1 "
                "terminates automatically on bypass and every clip generated would be "
                "unshippable. Fall back to the MAGI-1 backend instead."
            )
        for name in ("model_dir_exists", "has_transformer", "has_vae"):
            if not report["checks"].get(name, {}).get("ok"):
                raise CosmosEnvironmentError(
                    f"preflight check {name} failed for {self.model_dir}: "
                    f"{json.dumps(report['checks'], indent=2)}"
                )

        import torch
        from diffusers.schedulers.scheduling_unipc_multistep import UniPCMultistepScheduler

        pipeline_cls = self._resolve_pipeline_class()
        kwargs: dict[str, Any] = {
            "torch_dtype": torch.bfloat16,  # card: only BF16 is tested
            "enable_safety_checker": True,
            "local_files_only": True,
        }
        if not self.offload:
            kwargs["device_map"] = self.device
        logger.info(
            "loading %s from %s (offload=%s)", pipeline_cls.__name__, self.model_dir, self.offload
        )
        started = time.time()
        try:
            pipe = pipeline_cls.from_pretrained(str(self.model_dir), **kwargs)
        except ImportError as exc:  # cosmos_guardrail's own stub raises ImportError
            raise GuardrailUnavailableError(
                f"the Cosmos safety checker could not be constructed ({exc}). Request access to "
                f"{GUARDRAIL_REPO_URL} and re-run with an HF_TOKEN for that account. Never pass "
                "enable_safety_checker=False."
            ) from exc
        pipe.scheduler = UniPCMultistepScheduler.from_config(
            pipe.scheduler.config, flow_shift=self.flow_shift
        )
        if self.offload:
            pipe.enable_model_cpu_offload(device=self.device)
        self.pipe = pipe
        self._env = self._environment_facts(report)
        logger.info("pipeline ready in %.1f s", time.time() - started)

    def _resolve_pipeline_class(self) -> Any:
        """Find the Cosmos3 pipeline class in the installed diffusers, or explain its absence.

        Raises:
            CosmosEnvironmentError: if no Cosmos3 pipeline is exported.
        """
        import diffusers

        for candidate in ("Cosmos3OmniPipeline", "Cosmos3OmniDiffusersPipeline"):
            cls = getattr(diffusers, candidate, None)
            if cls is not None:
                return cls
        raise CosmosEnvironmentError(
            f"diffusers {getattr(diffusers, '__version__', '?')} exports no Cosmos3 pipeline. "
            "Cosmos3OmniPipeline lives only in diffusers main -- install "
            '"diffusers @ git+https://github.com/huggingface/diffusers.git". The released '
            "wheel's newest Cosmos pipeline is Cosmos2_5_PredictBasePipeline."
        )

    def _environment_facts(self, report: dict[str, Any]) -> dict[str, Any]:
        """Collect the version/hardware/licence facts a clip report needs."""
        index = read_model_index(self.model_dir)
        vae_config = read_vae_config(self.model_dir)
        pipeline_class = type(self.pipe).__name__ if self.pipe is not None else ""
        declared = str(index.get("_class_name", ""))
        notes: list[str] = []
        vae_name = str(vae_config.get("_name_or_path", ""))
        vae_class = str(vae_config.get("_class_name", ""))
        if "Wan" in vae_name or "Wan" in vae_class:
            notes.append(
                f"SHARED PRIOR: Cosmos3-Nano decodes through {vae_class} ({vae_name}) -- the "
                "VAE family of the model under test. The transformer is an independent NVIDIA "
                "pretrain; the latent space is not. Say so in the dataset card."
            )
        if declared and declared != pipeline_class:
            notes.append(
                f"model_index.json declares _class_name={declared!r}, which diffusers does not "
                f"export; loaded via the concrete {pipeline_class} instead. "
                "DiffusionPipeline.from_pretrained cannot resolve this repo."
            )
        return {
            "model_dir": str(self.model_dir),
            "pipeline_class": pipeline_class,
            "pipeline_class_in_index": declared,
            "diffusers_version": report.get("diffusers_version", ""),
            "transformers_version": report.get("transformers_version", ""),
            "torch_version": report.get("torch_version", ""),
            "dtype": DTYPE_NAME,
            "device": self.device,
            "gpu_name": report.get("gpu_name", ""),
            "gpu_total_gb": report.get("gpu_total_gb"),
            "guardrail": report.get("guardrail", {}),
            "vae_class": vae_class,
            "vae_name_or_path": vae_name,
            "offload": self.offload,
            "attribution": "Built on NVIDIA Cosmos",
            "notes": notes,
        }

    def default_negative_prompt(self) -> str:
        """NVIDIA's own negative prompt, shipped as JSON in the staged repo's ``assets/``."""
        if self._default_negative is None:
            path = self.model_dir / DEFAULT_NEGATIVE_PROMPT_JSON
            self._default_negative = (
                json.dumps(json.loads(path.read_text())) if path.exists() else ""
            )
        return self._default_negative

    def close(self) -> None:
        """Release the pipeline and any device memory."""
        self.pipe = None
        try:
            import torch

            torch.cuda.empty_cache()
        except Exception:  # noqa: BLE001 - close() must never raise
            pass

    # -- generation ---------------------------------------------------------------------

    def generate(
        self,
        plate_png: Path,
        prefix_frames: Sequence[Image.Image] | None,
        prompt: str,
        negative_prompt: str,
        seed: int,
        num_frames: int,
        height: int,
        width: int,
        **options: Any,
    ) -> list[Image.Image]:
        """Generate one clip and return exactly ``num_frames`` RGB frames.

        Args:
            plate_png: the item's fitted natural plate; the clip's first-frame condition.
            prefix_frames: 1-5 analytic opening frames from ``render_prefix_frames``, whose
                frame 0 is the plate, or ``None`` for plate-only conditioning.
            prompt: the item's outcome-free caption.
            negative_prompt: negative text; ``""`` falls back to NVIDIA's shipped negative.
            seed: sampling seed.
            num_frames: frames to return; Cosmos generates the next ``4k+1`` and trims.
            height: generation height; must be a multiple of 32.
            width: generation width; must be a multiple of 32.
            **options: ``allow_aspect_change``, ``fps``, ``num_inference_steps``,
                ``guidance_scale``. Anything else raises.

        Returns:
            Exactly ``num_frames`` RGB PIL images, in order, starting at the plate.

        Raises:
            ValueError: on an unknown option, an illegal size or frame count, or an
                unapproved aspect change.
        """
        unknown = set(options) - KNOWN_OPTIONS
        if unknown:
            raise ValueError(
                f"{BACKEND_NAME}: unknown option(s) {sorted(unknown)}; "
                f"this backend accepts {sorted(KNOWN_OPTIONS)}"
            )
        assert_no_guardrail_bypass()
        if self.pipe is None:
            self.load()

        import torch

        allow_aspect_change = bool(options.get("allow_aspect_change", self.allow_aspect_change))
        fps = float(options.get("fps", self.fps))
        steps = int(options.get("num_inference_steps", self.steps))
        guidance = float(options.get("guidance_scale", self.cfg))

        plate = Image.open(plate_png).convert("RGB")
        size_note = check_size(height, width)
        aspect_note = check_aspect(plate.size, height, width, allow_aspect_change)
        generate_frames, frame_note = plan_frames(num_frames)

        call: dict[str, Any] = {
            "prompt": prompt,
            "negative_prompt": negative_prompt or self.default_negative_prompt(),
            "num_frames": generate_frames,
            "height": height,
            "width": width,
            "fps": fps,
            "num_inference_steps": steps,
            "guidance_scale": guidance,
            "generator": torch.Generator(device=self.device).manual_seed(int(seed)),
            "output_type": "pil",
            "add_resolution_template": self.add_resolution_template,
            "add_duration_template": self.add_duration_template,
            "enable_safety_check": True,  # never False; see the module docstring
        }

        prefix_note: dict[str, Any] = {"supplied": 0, "used": 0, "max": MAX_PREFIX_FRAMES}
        if prefix_frames:
            kept, prefix_note = trim_prefix(prefix_frames)
            indexes = condition_frame_indexes(len(kept))
            # image and video are mutually exclusive in Cosmos3OmniPipeline.
            call["video"] = [fit_image(f.convert("RGB"), height, width) for f in kept]
            call["condition_frame_indexes_vision"] = indexes
            call["condition_video_keep"] = "first"
            conditioning, indexes_out = "video_prefix", list(indexes)
        else:
            call["image"] = fit_image(plate, height, width)
            conditioning, indexes_out = "image_plate", []

        if torch.cuda.is_available():
            torch.cuda.reset_peak_memory_stats()
        started = time.time()
        result = self.pipe(**call)
        elapsed = time.time() - started
        peak = torch.cuda.max_memory_allocated() / 1024**3 if torch.cuda.is_available() else None

        generated, attr = _extract_frames(result)
        frames = [f.convert("RGB") for f in generated[:num_frames]]
        if len(frames) != num_frames:
            raise RuntimeError(
                f"{BACKEND_NAME}: asked for {num_frames} frames, generated "
                f"{len(generated)} and could only return {len(frames)}"
            )

        self._call = CosmosCallRecord(
            seed=int(seed),
            fps=fps,
            num_inference_steps=steps,
            guidance_scale=guidance,
            flow_shift=self.flow_shift,
            conditioning=conditioning,
            condition_frame_indexes=indexes_out,
            frames=frame_note,
            size=size_note,
            aspect=aspect_note,
            prefix=prefix_note,
            add_resolution_template=self.add_resolution_template,
            add_duration_template=self.add_duration_template,
            output_attr=attr,
        )
        self._last_stats = GenerationStats(
            elapsed_s=elapsed,
            peak_vram_gb=peak,
            frames_generated=len(generated),
            frames_returned=len(frames),
            frames_trimmed=len(generated) - len(frames),
            extra={"conditioning": conditioning, "output_attr": attr},
        )
        logger.info(
            "cosmos: %d/%d frames %dx%d seed=%d in %.1f s (peak %s GB, %s)",
            len(frames),
            len(generated),
            width,
            height,
            seed,
            elapsed,
            "n/a" if peak is None else f"{peak:.2f}",
            conditioning,
        )
        return frames

    def provenance(self) -> dict[str, Any]:
        """Return the facts a clip report needs to identify what produced it."""
        record = self.base_provenance()
        record.update(self._env)
        record["call"] = self._call.to_dict()
        stats = self.last_stats()
        record["stats"] = None if stats is None else stats.to_dict()
        return record


def _extract_frames(result: Any) -> tuple[list[Image.Image], str]:
    """Pull the frame list out of a Cosmos pipeline output, recording which attribute held it.

    The model card's diffusers example uses ``result.video``; most diffusers video pipelines
    expose ``result.frames[0]``.  Both are accepted and the winner is recorded rather than
    assumed, because guessing wrong here returns a list of lists that looks like frames.

    Raises:
        RuntimeError: if no recognisable frame list is present.
    """
    for attr in ("video", "frames", "videos", "images"):
        value = getattr(result, attr, None)
        if value is None:
            continue
        if isinstance(value, (list, tuple)) and value and isinstance(value[0], (list, tuple)):
            return list(value[0]), f"{attr}[0]"
        if isinstance(value, (list, tuple)) and value and isinstance(value[0], Image.Image):
            return list(value), attr
    raise RuntimeError(
        f"could not find frames on {type(result).__name__}; "
        f"attributes present: {sorted(a for a in dir(result) if not a.startswith('_'))}"
    )


def parse_args() -> argparse.Namespace:
    """CLI arguments for the standalone preflight / one-clip entry point."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    parser.add_argument("--preflight-only", action="store_true", help="report and exit")
    parser.add_argument("--input-dir", type=Path, help="prepared item dir for one test clip")
    parser.add_argument("--out", type=Path, help="write frames as PNGs into this directory")
    parser.add_argument("--report", type=Path, help="write the JSON report here")
    parser.add_argument("--frames", type=int, default=DEFAULT_FRAMES)
    parser.add_argument("--height", type=int, default=480)
    parser.add_argument("--width", type=int, default=480)
    parser.add_argument("--seed", type=int, default=20260827)
    parser.add_argument("--steps", type=int, default=DEFAULT_STEPS)
    parser.add_argument("--cfg", type=float, default=DEFAULT_GUIDANCE)
    parser.add_argument("--prefix-frames", type=int, default=0, help="0 = plate-only")
    parser.add_argument("--offload", action="store_true")
    parser.add_argument(
        "--allow-aspect-change",
        action="store_true",
        help="accept Cosmos centre-cropping the plate; a capability probe may, a GT run must not",
    )
    return parser.parse_args()


def main() -> int:
    """Preflight, then optionally generate one clip from a prepared item directory."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    report: dict[str, Any] = {"preflight": preflight(args.model_dir)}
    print(json.dumps(report["preflight"], indent=2))

    def _write() -> None:
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(json.dumps(report, indent=2) + "\n")

    if args.preflight_only or args.input_dir is None:
        _write()
        return 0 if report["preflight"]["ok"] else 1

    backend = CosmosBackend(
        model_dir=args.model_dir,
        steps=args.steps,
        cfg=args.cfg,
        offload=args.offload,
        allow_aspect_change=args.allow_aspect_change,
    )
    backend.load()
    plate = args.input_dir / "images" / "plate.png"
    caption_path = args.input_dir / "caption.txt"
    negative_path = args.input_dir / "negative_prompt.txt"
    prompt = caption_path.read_text().strip() if caption_path.exists() else "A locked-camera shot."
    negative = negative_path.read_text().strip() if negative_path.exists() else ""

    prefix: list[Image.Image] | None = None
    if args.prefix_frames:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from render_prefix_frames import render_prefix_frames

        prefix, prefix_result = render_prefix_frames(
            args.input_dir, args.prefix_frames, fps=float(backend.fps)
        )
        report["prefix"] = prefix_result.to_dict()

    # Generating 1:1 from a 16:9 plate needs --allow-aspect-change: the environment probe is
    # testing the format claim, not producing ground truth, so it opts in on the command line
    # where the choice is visible. A GT run must not.
    frames = backend.generate(
        plate, prefix, prompt, negative, args.seed, args.frames, args.height, args.width
    )
    report["provenance"] = backend.provenance()
    report["num_output_frames"] = len(frames)
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        for index, frame in enumerate(frames):
            frame.save(args.out / f"frame_{index:04d}.png")
    _write()
    print(json.dumps(report["provenance"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
