"""LTX-2.5 through ``diffusers.LTX2ImageToVideoPipeline``, pinned to the staged weights.

Why this backend exists.  The natural-domain items are only a benchmark if a *capable*
model can be run on them: with a weak generator every item fails, and "the instrument
works" is indistinguishable from "the model is bad".  Wan2.2 does not appear in the
current Artificial Analysis image-to-video top seven; LTX-2.5 does, and it is the
strongest model this project can both legally and physically run --

* MiniMax H3 scores higher among open weights but its licence **forbids local deployment
  in the US/EU/UK/KR**, and Nautilus is US-hosted.
* MAGI-2 Preview is Apache-2.0 but wants 8 Hopper GPUs and 307 GB of weights.
* LTX-2.5 is 22B, its recommended configuration is a single A100-80GB, and the LTX-2.x
  Community Licence is free under $10M ARR.

**The prompt enhancer is the trap in this pipeline.**  ``model_index.json`` wires in a
Gemma4 ``prompt_enhancer`` that rewrites the caption before it reaches the text encoder.
Our captions are the experimental variable -- they are written to state the scene without
stating the outcome -- so a silent rewrite would produce a clip filed under a caption the
model never saw.  That is the same class of error as a dropped conditioning signal, so
:func:`resolve_enhancer_kwarg` refuses to run rather than hope: the backend either proves
the enhancer is off or raises.

The pipeline is built once (lazily on first :meth:`generate`, or eagerly through
:meth:`load`) and reused across items and seeds.  Construction touches no weights and
needs no CUDA, so a dry run on a laptop reaches the same code path as a pod.
"""

from __future__ import annotations

import inspect
import json
import logging
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

from PIL import Image

if __package__:
    from .base import (
        Backend,
        BackendSpec,
        GenerationStats,
        require_end_image_support,
        require_multiple,
    )
else:  # run as a file: python scripts/natural_alt/backends/ltx.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from backends.base import (  # noqa: E402
        Backend,
        BackendSpec,
        GenerationStats,
        require_end_image_support,
        require_multiple,
    )

logger = logging.getLogger(__name__)

BACKEND_NAME = "ltx"
DEFAULT_MODEL_DIR = Path("/outputs/models/LTX-2.5-Diffusers")

# The VAE is AutoencoderKLLTX2Video: patch_size 4, and ``downsample_type`` spatially
# halves at 3 of its 4 stages -> 4 * 2**3 = 32 px, and temporally at 3 stages -> 8 frames.
# Both are read back from the staged config in :func:`preflight` rather than trusted.
SIZE_MULTIPLE = 32
TEMPORAL_STRIDE = 8
NATIVE_FPS = 24

DEFAULT_STEPS = 30
DEFAULT_GUIDANCE = 1.0
MAX_PREFIX_FRAMES = 0

KNOWN_OPTIONS = frozenset(
    {
        "num_inference_steps",
        "guidance_scale",
        "stg_scale",
        "frame_rate",
        "allow_aspect_change",
        # LTX re-compresses the conditioning image through H.264 at this CRF before
        # encoding it (PyAV required).  Left at the pipeline default so the plate reaches
        # the model the way LTX's own training data did; exposed so it can be pinned or
        # disabled deliberately, and recorded per clip either way.
        "image_crf",
    }
)
ASPECT_TOLERANCE = 1e-3


class LtxEnvironmentError(RuntimeError):
    """Raised when diffusers lacks ``LTX2Pipeline`` or the staged weights are incomplete."""


class PromptEnhancerError(RuntimeError):
    """Raised when the Gemma4 prompt enhancer cannot be proven to be disabled.

    A rewritten caption is not a cosmetic difference here: the caption is the variable
    under test, so a clip generated from an enhanced prompt is evidence about a prompt we
    did not write and cannot reconstruct.
    """


# --------------------------------------------------------------------------------------
# Arithmetic and inspection (pure; unit-tested without torch or weights)
# --------------------------------------------------------------------------------------


def check_size(height: int, width: int) -> dict[str, Any]:
    """Validate the generation size against the LTX-2 latent grid.

    Args:
        height: Generation height in pixels.
        width: Generation width in pixels.

    Returns:
        A record of what was checked, for the clip report.

    Raises:
        ValueError: If either dimension is not a positive multiple of 32.
    """
    require_multiple(height, SIZE_MULTIPLE, "height", BACKEND_NAME)
    require_multiple(width, SIZE_MULTIPLE, "width", BACKEND_NAME)
    return {"height": height, "width": width, "size_multiple": SIZE_MULTIPLE}


def plan_frames(num_frames: int) -> tuple[int, dict[str, Any]]:
    """Return the frame count LTX-2 must generate to cover ``num_frames``, and the trim.

    LTX-2 emits ``8k+1`` frames.  Asking for 81 costs nothing (81 = 8*10 + 1); asking for
    80 generates 81 and trims one.  The trim is recorded rather than hidden so a reader can
    tell a requested length from a delivered one.

    Args:
        num_frames: Frames the caller wants back.

    Returns:
        ``(generate_frames, note)``.

    Raises:
        ValueError: If ``num_frames`` is not positive.
    """
    if num_frames <= 0:
        raise ValueError(f"{BACKEND_NAME}: num_frames must be positive; got {num_frames}")
    if num_frames == 1:
        generate = 1
    else:
        steps = -(-(num_frames - 1) // TEMPORAL_STRIDE)
        generate = steps * TEMPORAL_STRIDE + 1
    return generate, {
        "requested": num_frames,
        "generated": generate,
        "trimmed": generate - num_frames,
        "temporal_stride": TEMPORAL_STRIDE,
    }


def check_aspect(
    plate_size: tuple[int, int], height: int, width: int, allow_change: bool
) -> dict[str, Any]:
    """Refuse an unapproved aspect-ratio change between plate and generation size.

    Cropping and stretching every clip is an error this project has already shipped once,
    so the mismatch has to be opted into explicitly.

    Args:
        plate_size: ``(width, height)`` of the plate, as PIL reports it.
        height: Generation height.
        width: Generation width.
        allow_change: Whether a mismatch is permitted.

    Returns:
        A record of the comparison.

    Raises:
        ValueError: If the aspect ratio changes and ``allow_change`` is False.
    """
    plate_w, plate_h = plate_size
    plate_aspect = plate_w / plate_h
    target_aspect = width / height
    changed = abs(plate_aspect - target_aspect) > ASPECT_TOLERANCE
    if changed and not allow_change:
        raise ValueError(
            f"{BACKEND_NAME}: plate is {plate_w}x{plate_h} (aspect {plate_aspect:.4f}) but "
            f"generation is {width}x{height} (aspect {target_aspect:.4f}); this would crop "
            "or stretch the item. Pass allow_aspect_change=True only if that is intended."
        )
    return {
        "plate": [plate_w, plate_h],
        "target": [width, height],
        "plate_aspect": round(plate_aspect, 6),
        "target_aspect": round(target_aspect, 6),
        "changed": changed,
        "allowed": bool(allow_change),
    }


def fit_image(image: Image.Image, height: int, width: int) -> Image.Image:
    """Resize ``image`` to exactly ``width`` x ``height`` with Lanczos.

    Args:
        image: Source image.
        height: Target height.
        width: Target width.

    Returns:
        The resized RGB image, or the original when it is already the right size.
    """
    if image.size == (width, height):
        return image
    return image.resize((width, height), Image.LANCZOS)


def resolve_enhancer_kwarg(signature_params: Sequence[str]) -> str:
    """Return the pipeline keyword that switches the Gemma4 prompt enhancer off.

    Diffusers has spelled this differently across the LTX pipelines, so the name is
    discovered from the installed signature rather than hard-coded.  When no such keyword
    exists the backend must not run: an enhanced prompt is a caption we did not write.

    Args:
        signature_params: Parameter names of ``LTX2Pipeline.__call__``.

    Returns:
        The keyword to pass as ``False``.

    Raises:
        PromptEnhancerError: If no recognised keyword is present.
    """
    for candidate in (
        "enable_prompt_enhancement",  # the real name in diffusers 0.40.0, read in-pod
        "enhance_prompt",
        "use_prompt_enhancer",
        "prompt_enhancer",
    ):
        if candidate in signature_params:
            return candidate
    raise PromptEnhancerError(
        f"{BACKEND_NAME}: LTX2Pipeline.__call__ exposes none of "
        "'enhance_prompt' / 'use_prompt_enhancer' / 'prompt_enhancer', so the Gemma4 "
        "enhancer cannot be proven off. Refusing to generate: the caption is the variable "
        "under test and a rewritten one is unrecoverable. Either pin a diffusers version "
        "that exposes the flag, or load the pipeline with prompt_enhancer=None."
    )


def read_json(path: Path) -> dict[str, Any]:
    """Read a JSON file, returning ``{}`` when it is absent or unparsable.

    Args:
        path: File to read.

    Returns:
        The parsed mapping, or an empty mapping.
    """
    try:
        with path.open(encoding="utf-8") as handle:
            loaded = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return {}
    return loaded if isinstance(loaded, dict) else {}


def vae_quanta(vae_config: dict[str, Any]) -> dict[str, int]:
    """Derive the spatial and temporal quanta from a staged LTX-2 VAE config.

    The constants at the top of this module are what the code uses; this recomputes them
    from the checkpoint so :func:`preflight` can flag a mismatch instead of silently
    generating at the wrong grid.

    Args:
        vae_config: Parsed ``vae/config.json``.

    Returns:
        ``{"size_multiple": int, "temporal_stride": int}``; zeros when undeterminable.
    """
    downsample = vae_config.get("downsample_type")
    patch = vae_config.get("patch_size")
    if not isinstance(downsample, list) or not isinstance(patch, int):
        return {"size_multiple": 0, "temporal_stride": 0}
    spatial = sum(1 for d in downsample if d in ("spatial", "spatiotemporal"))
    temporal = sum(1 for d in downsample if d in ("temporal", "spatiotemporal"))
    return {"size_multiple": patch * 2**spatial, "temporal_stride": 2**temporal}


def preflight(model_dir: Path | str = DEFAULT_MODEL_DIR) -> dict[str, Any]:
    """Check the staged checkpoint and the installed diffusers before any weight is read.

    Args:
        model_dir: Staged ``LTX-2.5-Diffusers`` directory.

    Returns:
        A report with a ``checks`` list; every entry has ``name`` and ``ok``.
    """
    model_dir = Path(model_dir)
    checks: list[dict[str, Any]] = []

    def _check(name: str, ok: bool, **detail: Any) -> None:
        checks.append({"name": name, "ok": bool(ok), **detail})

    index = read_json(model_dir / "model_index.json")
    _check("model_index", bool(index), path=str(model_dir / "model_index.json"))
    _check(
        "pipeline_class",
        index.get("_class_name") == "LTX2Pipeline",
        found=index.get("_class_name"),
    )
    _check("has_prompt_enhancer", "prompt_enhancer" in index, note="must be disabled per call")

    vae_config = read_json(model_dir / "vae" / "config.json")
    quanta = vae_quanta(vae_config)
    _check(
        "vae_quanta",
        quanta["size_multiple"] == SIZE_MULTIPLE and quanta["temporal_stride"] == TEMPORAL_STRIDE,
        derived=quanta,
        module_constants={"size_multiple": SIZE_MULTIPLE, "temporal_stride": TEMPORAL_STRIDE},
    )

    try:
        import diffusers  # noqa: PLC0415

        # The IMAGE-to-video class, not LTX2Pipeline: the latter is text-to-video and
        # would ignore the plate.  See resolve_pipeline_class.
        has_class = hasattr(diffusers, "LTX2ImageToVideoPipeline")
        version = getattr(diffusers, "__version__", "unknown")
    except ImportError as exc:  # pragma: no cover - environment-dependent
        has_class, version = False, f"import failed: {exc}"
    _check("diffusers_LTX2ImageToVideoPipeline", has_class, diffusers_version=version)

    return {
        "model_dir": str(model_dir),
        "checks": checks,
        "ok": all(c["ok"] for c in checks),
        "model_index": index,
    }


def _to_pil(frame: Any) -> Image.Image:
    """Convert one numpy frame to RGB PIL, accepting float [0,1] or uint8 [0,255].

    Args:
        frame: HxWxC array-like.

    Returns:
        The RGB image.
    """
    import numpy as np  # noqa: PLC0415

    array = np.asarray(frame)
    if array.dtype != np.uint8:
        array = (np.clip(array, 0.0, 1.0) * 255.0).round().astype(np.uint8)
    return Image.fromarray(array).convert("RGB")


def resolve_pipeline_class() -> Any:
    """Return the LTX-2 IMAGE-to-video pipeline class from the installed diffusers.

    ``model_index.json`` names ``LTX2Pipeline``, but that class is text-to-video: its
    ``__call__`` has no ``image`` parameter and would ignore the plate completely, yielding
    a clip that looks plate-conditioned and is not.  Image-to-video is a separate class,
    ``LTX2ImageToVideoPipeline`` (``pipeline_ltx2_image2video.py``), and it must be named
    explicitly -- the same trap the Cosmos backend documents.

    Returns:
        The pipeline class.

    Raises:
        LtxEnvironmentError: If the installed diffusers has no such class.
    """
    import diffusers  # noqa: PLC0415

    for name in ("LTX2ImageToVideoPipeline", "LTX2ImageToVideoPipe"):
        cls = getattr(diffusers, name, None)
        if cls is not None:
            logger.info("ltx: using %s", name)
            return cls
    raise LtxEnvironmentError(
        f"{BACKEND_NAME}: installed diffusers "
        f"{getattr(diffusers, '__version__', '?')} exposes no LTX2ImageToVideoPipeline; "
        "LTX2Pipeline alone is text-to-video and would ignore the plate."
    )


@dataclass
class LtxCallRecord:
    """Exactly what was asked of the pipeline, for the clip report."""

    seed: int = 0
    frame_rate: float = float(NATIVE_FPS)
    num_inference_steps: int = DEFAULT_STEPS
    guidance_scale: float = DEFAULT_GUIDANCE
    enhancer_kwarg: str = ""
    enhancer_disabled: bool = False
    used_distilled_sigmas: bool = False
    stg_scale: float = 0.0
    image_crf: int | None = None
    frames: dict[str, Any] = field(default_factory=dict)
    size: dict[str, Any] = field(default_factory=dict)
    aspect: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return the record as a JSON-serialisable mapping."""
        return {
            "seed": self.seed,
            "frame_rate": self.frame_rate,
            "num_inference_steps": self.num_inference_steps,
            "guidance_scale": self.guidance_scale,
            "enhancer_kwarg": self.enhancer_kwarg,
            "enhancer_disabled": self.enhancer_disabled,
            "used_distilled_sigmas": self.used_distilled_sigmas,
            "stg_scale": self.stg_scale,
            "image_crf": self.image_crf,
            "frames": self.frames,
            "size": self.size,
            "aspect": self.aspect,
        }


class LtxBackend(Backend):
    """LTX-2.5 image-to-video, plate-conditioned, with the prompt enhancer forced off."""

    def __init__(
        self,
        model_dir: Path | str = DEFAULT_MODEL_DIR,
        steps: int = DEFAULT_STEPS,
        cfg: float = DEFAULT_GUIDANCE,
        stg: float = 0.0,
        distilled_sigmas: bool = True,
        fps: int = NATIVE_FPS,
        offload: bool = True,
        sequential_offload: bool = False,
        allow_aspect_change: bool = False,
        device: str = "cuda",
    ) -> None:
        """Configure the backend; no weights are touched here.

        Args:
            model_dir: Staged LTX-2.5-Diffusers directory -- never a Hub id, so no
                run-time fetch and no gated download inside a training pod.
            steps: Denoising steps. Only consulted when ``distilled_sigmas`` is False --
                the distilled schedule fixes its own step count.
            cfg: Guidance scale. The distilled recipe uses 1.0; LTX's own i2v example uses
                3.0 with 30 steps.
            stg: Spatio-temporal guidance scale. 0.0 disables it. It exists for temporal
                coherence, which is the axis on which this checkpoint loses objects
                mid-motion, so it is the natural knob to raise alongside step count.
            distilled_sigmas: Use LTX's distilled sigma schedule (few steps, fast). Set
                False to denoise with ``steps`` instead. Objects dissolving while they
                move is a classic under-sampling artifact, so this is the first thing to
                turn off when the answer-bearing object fails to persist.
            fps: Generation frame rate; 24 is native.
            offload: Use accelerate model CPU offload, which swaps whole COMPONENTS.
                Enough on an 80 GB card; NOT enough on 48 GB, where the ~38 GB bf16
                transformer is itself one component and OOMs (measured: 42.73 GiB
                allocated on a 44.39 GiB card, all 8 clips lost).
            sequential_offload: Use accelerate SEQUENTIAL offload, which swaps submodules
                and so fits far less VRAM at a large speed cost. The only way to run this
                checkpoint on a 48 GB card; ignored unless ``offload`` is also set.
            allow_aspect_change: Default for the per-call aspect guard.
            device: Torch device string.
        """
        self.model_dir = Path(model_dir)
        self.steps = int(steps)
        self.cfg = float(cfg)
        self.stg = float(stg)
        self.distilled_sigmas = bool(distilled_sigmas)
        self.fps = int(fps)
        self.offload = bool(offload)
        self.sequential_offload = bool(sequential_offload)
        self.allow_aspect_change = bool(allow_aspect_change)
        self.device = str(device)
        self.pipe: Any = None
        self._last_stats: GenerationStats | None = None
        self._call = LtxCallRecord()
        self._enhancer_kwarg = ""
        self._sigmas: Any = None

    @classmethod
    def from_args(cls, args: Any) -> "LtxBackend":
        """Build from a parsed CLI namespace.

        Args:
            args: Namespace with any of ``ltx_model_dir``, ``ltx_steps``, ``ltx_cfg``,
                ``ltx_fps``, ``ltx_offload``, ``ltx_allow_aspect_change``, ``device``.

        Returns:
            The backend.
        """
        return cls(
            model_dir=Path(getattr(args, "ltx_model_dir", DEFAULT_MODEL_DIR)),
            steps=int(getattr(args, "ltx_steps", DEFAULT_STEPS)),
            cfg=float(getattr(args, "ltx_cfg", DEFAULT_GUIDANCE)),
            stg=float(getattr(args, "ltx_stg", 0.0)),
            distilled_sigmas=not bool(getattr(args, "ltx_no_distilled_sigmas", False)),
            fps=int(getattr(args, "ltx_fps", NATIVE_FPS)),
            offload=bool(getattr(args, "ltx_offload", True)),
            sequential_offload=bool(getattr(args, "ltx_sequential_offload", False)),
            allow_aspect_change=bool(getattr(args, "ltx_allow_aspect_change", False)),
            device=str(getattr(args, "device", "cuda")),
        )

    @property
    def spec(self) -> BackendSpec:
        """Return the static description of this backend."""
        return BackendSpec(
            name=BACKEND_NAME,
            family="ltx-2",
            model_id="Lightricks/LTX-2.5-Diffusers",
            licence="LTX-2.x Community Licence (free under $10M ARR)",
            native_fps=self.fps,
            size_multiple=SIZE_MULTIPLE,
            frame_quantum=TEMPORAL_STRIDE,
            max_prefix_frames=MAX_PREFIX_FRAMES,
            supports_end_image=False,
            notes=(
                "The strong arm. Chosen because a benchmark run only on a weak generator "
                "cannot separate 'the instrument works' from 'the model is bad': Wan2.2 is "
                "absent from the current Artificial Analysis i2v top seven and LTX-2.5 is "
                "in it. MiniMax H3 scores higher among open weights but its licence bars "
                "local deployment in the US, and MAGI-2 wants 8 Hopper GPUs. The Gemma4 "
                "prompt enhancer in model_index.json is forced OFF per call and the flag "
                "is recorded per clip; the licence requires disclosing machine-generated "
                "output and forbids stripping provenance features, so any latent disclosure "
                "must be measured before an SSIM gate reads these pixels."
            ),
        )

    def load(self) -> None:
        """Build the pipeline from the staged weights and prove the enhancer can be off.

        Raises:
            LtxEnvironmentError: If diffusers lacks ``LTX2Pipeline`` or the checkpoint is
                not where it should be.
            PromptEnhancerError: If the enhancer cannot be switched off.
        """
        if self.pipe is not None:
            return
        report = preflight(self.model_dir)
        failed = [c for c in report["checks"] if not c["ok"]]
        blocking = [c for c in failed if c["name"] != "has_prompt_enhancer"]
        if blocking:
            raise LtxEnvironmentError(
                f"{BACKEND_NAME}: preflight failed: {json.dumps(blocking, indent=1)}"
            )

        import torch  # noqa: PLC0415

        pipeline_cls = resolve_pipeline_class()
        params = list(inspect.signature(pipeline_cls.__call__).parameters)
        if "image" not in params:
            raise LtxEnvironmentError(
                f"{BACKEND_NAME}: {pipeline_cls.__name__}.__call__ has no 'image' parameter, "
                "so it is text-to-video and would ignore the plate entirely -- producing a "
                "clip that looks conditioned and is not. Use LTX2ImageToVideoPipeline."
            )
        self._enhancer_kwarg = resolve_enhancer_kwarg(params)

        self._sigmas = None
        if "sigmas" in params and self.distilled_sigmas:
            try:
                from diffusers.pipelines.ltx2.utils import (  # noqa: PLC0415
                    DISTILLED_SIGMA_VALUES,
                )

                self._sigmas = DISTILLED_SIGMA_VALUES
            except ImportError:
                logger.info("ltx: no DISTILLED_SIGMA_VALUES; falling back to step count")

        self.pipe = pipeline_cls.from_pretrained(str(self.model_dir), torch_dtype=torch.bfloat16)
        if self.offload and self.sequential_offload:
            self.pipe.enable_sequential_cpu_offload()
        elif self.offload:
            self.pipe.enable_model_cpu_offload()
        else:
            self.pipe.to(self.device)
        logger.info(
            "ltx: pipeline ready (enhancer off via %r, distilled sigmas: %s, offload: %s)",
            self._enhancer_kwarg,
            self._sigmas is not None,
            self.offload,
        )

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
        end_image: Image.Image | None = None,
        **options: Any,
    ) -> list[Image.Image]:
        """Generate one clip and return exactly ``num_frames`` RGB frames.

        Args:
            plate_png: The item's fitted natural plate; the clip's first-frame condition.
            prefix_frames: Must be None -- this family takes no motion prefix.
            prompt: The item's outcome-free caption, passed through unmodified.
            negative_prompt: Negative text; ``""`` falls back to the shipped default.
            seed: Sampling seed.
            num_frames: Frames to return; LTX generates the next ``8k+1`` and trims.
            height: Generation height; must be a multiple of 32.
            width: Generation width; must be a multiple of 32.
            end_image: Must be None; this family has no terminal-frame condition.
            **options: ``num_inference_steps``, ``guidance_scale``, ``frame_rate``,
                ``allow_aspect_change``. Anything else raises.

        Returns:
            Exactly ``num_frames`` RGB PIL images, in order, starting at the plate.

        Raises:
            ValueError: On an unknown option, an illegal size or frame count, an
                unapproved aspect change, or a supplied motion prefix.
            NotImplementedError: If ``end_image`` is not None.
        """
        unknown = set(options) - KNOWN_OPTIONS
        if unknown:
            raise ValueError(
                f"{BACKEND_NAME}: unknown option(s) {sorted(unknown)}; "
                f"this backend accepts {sorted(KNOWN_OPTIONS)}"
            )
        require_end_image_support(BACKEND_NAME, self.spec.supports_end_image, end_image)
        if prefix_frames:
            raise ValueError(
                f"{BACKEND_NAME}: this backend conditions on the plate only "
                f"(max_prefix_frames={MAX_PREFIX_FRAMES}); {len(prefix_frames)} prefix "
                "frames were supplied and would be silently ignored."
            )
        if self.pipe is None:
            self.load()

        import torch  # noqa: PLC0415

        allow_aspect_change = bool(options.get("allow_aspect_change", self.allow_aspect_change))
        frame_rate = float(options.get("frame_rate", self.fps))
        steps = int(options.get("num_inference_steps", self.steps))
        guidance = float(options.get("guidance_scale", self.cfg))
        stg = float(options.get("stg_scale", self.stg))

        plate = Image.open(plate_png).convert("RGB")
        size_note = check_size(height, width)
        aspect_note = check_aspect(plate.size, height, width, allow_aspect_change)
        generate_frames, frame_note = plan_frames(num_frames)

        call: dict[str, Any] = {
            "image": fit_image(plate, height, width),
            "prompt": prompt,
            "num_frames": generate_frames,
            "height": height,
            "width": width,
            "frame_rate": frame_rate,
            "guidance_scale": guidance,
            "stg_scale": stg,
            "generator": torch.Generator(device=self.device).manual_seed(int(seed)),
            "output_type": "pil",
            self._enhancer_kwarg: False,
        }
        if negative_prompt:
            call["negative_prompt"] = negative_prompt
        if "image_crf" in options:
            call["image_crf"] = int(options["image_crf"])
        if self._sigmas is not None:
            call["sigmas"] = self._sigmas
        else:
            call["num_inference_steps"] = steps

        if torch.cuda.is_available():
            torch.cuda.reset_peak_memory_stats()
        started = time.time()
        result = self.pipe(**call)
        elapsed = time.time() - started
        peak = torch.cuda.max_memory_allocated() / 1024**3 if torch.cuda.is_available() else None

        generated = self._extract_frames(result)
        frames = [f.convert("RGB") for f in generated[:num_frames]]
        if len(frames) != num_frames:
            raise RuntimeError(
                f"{BACKEND_NAME}: asked for {num_frames} frames, generated "
                f"{len(generated)} and could only return {len(frames)}"
            )

        self._call = LtxCallRecord(
            seed=int(seed),
            frame_rate=frame_rate,
            num_inference_steps=steps,
            guidance_scale=guidance,
            enhancer_kwarg=self._enhancer_kwarg,
            enhancer_disabled=True,
            used_distilled_sigmas=self._sigmas is not None,
            stg_scale=stg,
            image_crf=options.get("image_crf"),
            frames=frame_note,
            size=size_note,
            aspect=aspect_note,
        )
        self._last_stats = GenerationStats(
            elapsed_s=elapsed,
            peak_vram_gb=peak,
            frames_generated=len(generated),
            frames_returned=len(frames),
            frames_trimmed=len(generated) - len(frames),
            extra={"enhancer_disabled": True, "distilled_sigmas": self._sigmas is not None},
        )
        logger.info(
            "ltx: %d/%d frames %dx%d seed=%d in %.1f s (peak %s GB)",
            len(frames),
            len(generated),
            width,
            height,
            seed,
            elapsed,
            "n/a" if peak is None else f"{peak:.2f}",
        )
        return frames

    @staticmethod
    def _extract_frames(result: Any) -> list[Image.Image]:
        """Pull the video frame list out of an LTX-2 pipeline result.

        LTX-2 returns audio alongside video, so the video attribute has to be selected
        explicitly rather than taking the first field of the output object.

        Args:
            result: Whatever the pipeline returned.

        Returns:
            The frames of the first (only) batch item.

        Raises:
            RuntimeError: If no video field can be found.
        """
        frames = getattr(result, "frames", None)
        if frames is None and isinstance(result, dict):
            frames = result.get("frames")
        if frames is None and isinstance(result, (list, tuple)) and result:
            # return_dict=False yields (video, audio); the video is first.
            frames = result[0]
        if frames is None:
            raise RuntimeError(
                f"{BACKEND_NAME}: pipeline result has no video field; got "
                f"{type(result).__name__} with {dir(result)[:12]}"
            )
        batch = frames[0] if len(frames) and not isinstance(frames[0], Image.Image) else frames
        return [f if isinstance(f, Image.Image) else _to_pil(f) for f in batch]

    def last_stats(self) -> GenerationStats | None:
        """Return the stats of the most recent :meth:`generate` call."""
        return self._last_stats

    def call_record(self) -> dict[str, Any]:
        """Return the most recent pipeline call, for the clip report."""
        return self._call.to_dict()

    def provenance(self) -> dict[str, Any]:
        """Return the facts a clip report needs to identify what produced it."""
        record = self.base_provenance()
        record["model_dir"] = str(self.model_dir)
        record["offload"] = self.offload
        record["sequential_offload"] = self.sequential_offload
        record["call"] = self._call.to_dict()
        stats = self.last_stats()
        record["stats"] = None if stats is None else stats.to_dict()
        return record


def main() -> None:
    """Print the preflight report for the staged checkpoint."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    print(json.dumps(preflight(), indent=1))


if __name__ == "__main__":
    main()
