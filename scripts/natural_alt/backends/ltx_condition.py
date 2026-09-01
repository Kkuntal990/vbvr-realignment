"""LTX-2.5 through ``diffusers.LTX2ConditionPipeline`` -- guided by a Blender render.

**This backend is for building the CORRECT video, not for testing a model.**  Everything
the other backends must withhold, this one supplies on purpose.

The problem it solves.  A diffusion video model has no persistent object representation:
each frame is denoised in latent space with nothing asserting "this is the same domino as
last frame", so objects drift in shape, size and colour while they move, and the motion is
plausible rather than physical.  Neither more seeds nor better scoring touches that -- it is
a property of the generator.  Measured on the ltx-v1 runs: dominoes vanished mid-fall, the
G-21 disc fell to 0.11 of its area, the curtain grew to 1.96x.

The fix is to stop asking the model for the motion at all.  ``natural-v9`` holds Blender
4.3.2 / CYCLES renders (1024^2, 32 samples, HDRI + PBR) whose trajectories are reconstructed
analytically from each item's stored latent state and **verified against the expected
answer** -- 50/50 renders carry ``endpoint_within_tolerance`` and ``num_bounces_exact`` in
their manifest.  Real 3D geometry cannot morph, and its occlusion and perspective are
correct by construction, which is exactly what 2D sprite composites could never deliver.

So the render supplies motion and identity; the model supplies only appearance.  Frames are
handed to the pipeline as ``LTX2VideoCondition`` items at a fixed stride, and the answer is
re-read from the OUTPUT afterwards: if the guide's answer does not survive the restyle, the
clip is not usable no matter how good it looks.
"""

from __future__ import annotations

import json
import logging
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

from PIL import Image

if __package__:
    from .base import Backend, BackendSpec, GenerationStats, require_multiple
else:  # run as a file: python scripts/natural_alt/backends/ltx_condition.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from backends.base import (  # noqa: E402
        Backend,
        BackendSpec,
        GenerationStats,
        require_multiple,
    )

logger = logging.getLogger(__name__)

BACKEND_NAME = "ltx_condition"
DEFAULT_MODEL_DIR = Path("/outputs/models/LTX-2.5-Diffusers")
SIZE_MULTIPLE = 32
TEMPORAL_STRIDE = 8
NATIVE_FPS = 24

DEFAULT_STRIDE = 8
DEFAULT_STRENGTH = 1.0
DEFAULT_STEPS = 30
DEFAULT_GUIDANCE = 3.0

KNOWN_OPTIONS = frozenset(
    {
        "num_inference_steps",
        "guidance_scale",
        "stg_scale",
        "frame_rate",
        "guide_stride",
        "guide_strength",
    }
)


class LtxConditionError(RuntimeError):
    """Raised when the condition pipeline or its guide cannot be used as declared."""


def import_condition_api() -> tuple[Any, Any]:
    """Return ``(LTX2ConditionPipeline, LTX2VideoCondition)`` from wherever they live.

    diffusers 0.40.0 exports both from ``diffusers.pipelines.ltx2`` but does NOT re-export
    ``LTX2VideoCondition`` at the top level, so the obvious ``from diffusers import ...``
    fails at runtime with an ImportError that only shows up in a pod.  Try both paths.

    Returns:
        The pipeline class and the condition dataclass.

    Raises:
        LtxConditionError: If neither import path yields both names.
    """
    errors: list[str] = []
    for module in ("diffusers", "diffusers.pipelines.ltx2"):
        try:
            mod = __import__(module, fromlist=["LTX2ConditionPipeline", "LTX2VideoCondition"])
            pipeline = getattr(mod, "LTX2ConditionPipeline")
            condition = getattr(mod, "LTX2VideoCondition")
        except (ImportError, AttributeError) as exc:
            errors.append(f"{module}: {exc}")
            continue
        logger.info("ltx_condition: condition API from %s", module)
        return pipeline, condition
    raise LtxConditionError(
        f"{BACKEND_NAME}: could not import LTX2ConditionPipeline + LTX2VideoCondition; "
        + " | ".join(errors)
    )


def read_guide(path: Path, height: int, width: int) -> list[Image.Image]:
    """Load every frame of a guide render, resized to the generation grid.

    Args:
        path: The Blender render (``natural-v9/.../ground_truth.mp4``).
        height: Generation height.
        width: Generation width.

    Returns:
        RGB frames in order.

    Raises:
        LtxConditionError: If the video cannot be read or holds no frames.
    """
    import cv2  # noqa: PLC0415

    capture = cv2.VideoCapture(str(path))
    frames: list[Image.Image] = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        image = Image.fromarray(rgb)
        if image.size != (width, height):
            image = image.resize((width, height), Image.LANCZOS)
        frames.append(image)
    capture.release()
    if not frames:
        raise LtxConditionError(f"{BACKEND_NAME}: no frames read from guide {path}")
    return frames


def condition_indices(n_guide: int, n_out: int, stride: int) -> list[int]:
    """Output-frame indices to pin, and which guide frame each corresponds to.

    Frame 0 is always pinned (it is the plate) and so is the final frame, because the
    answer lives on it -- an unpinned last frame is the one place a restyle could silently
    change the outcome.

    Args:
        n_guide: Frames available in the guide.
        n_out: Frames being generated.
        stride: Pin every ``stride``-th output frame.

    Returns:
        Sorted output indices to condition on.

    Raises:
        ValueError: If ``stride`` is not positive.
    """
    if stride <= 0:
        raise ValueError(f"{BACKEND_NAME}: guide_stride must be positive; got {stride}")
    idx = set(range(0, n_out, stride))
    idx.add(0)
    idx.add(n_out - 1)
    return sorted(i for i in idx if i < n_out and n_guide > 0)


def guide_frame_for(out_index: int, n_out: int, n_guide: int) -> int:
    """Map an output frame index onto the guide's timeline.

    The guide and the generation may differ in length (80 frames at 16 fps vs LTX's 8k+1
    grid), so the mapping is proportional rather than one-to-one.

    Args:
        out_index: Index in the generated clip.
        n_out: Total generated frames.
        n_guide: Total guide frames.

    Returns:
        The nearest guide frame index.
    """
    if n_out <= 1:
        return 0
    pos = out_index / (n_out - 1)
    return min(n_guide - 1, max(0, round(pos * (n_guide - 1))))


@dataclass
class GuideRecord:
    """What was pinned, so a reader can tell how much of the clip the model authored."""

    guide: str = ""
    guide_frames: int = 0
    out_frames: int = 0
    stride: int = DEFAULT_STRIDE
    strength: float = DEFAULT_STRENGTH
    pinned_indices: list[int] = field(default_factory=list)
    pinned_fraction: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        """Return the record as a JSON-serialisable mapping."""
        return {
            "guide": self.guide,
            "guide_frames": self.guide_frames,
            "out_frames": self.out_frames,
            "stride": self.stride,
            "strength": self.strength,
            "pinned_indices": self.pinned_indices,
            "pinned_fraction": round(self.pinned_fraction, 4),
        }


class LtxConditionBackend(Backend):
    """Restyle a verified Blender render into photoreal video, pinning its motion."""

    def __init__(
        self,
        model_dir: Path | str = DEFAULT_MODEL_DIR,
        steps: int = DEFAULT_STEPS,
        cfg: float = DEFAULT_GUIDANCE,
        stg: float = 0.0,
        stride: int = DEFAULT_STRIDE,
        strength: float = DEFAULT_STRENGTH,
        fps: int = NATIVE_FPS,
        offload: bool = True,
        device: str = "cuda",
    ) -> None:
        """Configure the backend; no weights are touched here.

        Args:
            model_dir: Staged LTX-2.5-Diffusers directory.
            steps: Denoising steps. 30 is LTX's own i2v recipe; the distilled schedule is
                deliberately NOT used here -- under-sampling is what dissolves objects.
            cfg: Guidance scale; 3.0 per the same recipe.
            stg: Spatio-temporal guidance, for temporal coherence.
            stride: Pin every Nth output frame to the guide.
            strength: Conditioning strength for the pinned frames.
            fps: Generation frame rate.
            offload: accelerate model CPU offload (the transformer alone is ~38 GB).
            device: Torch device string.
        """
        self.model_dir = Path(model_dir)
        self.steps = int(steps)
        self.cfg = float(cfg)
        self.stg = float(stg)
        self.stride = int(stride)
        self.strength = float(strength)
        self.fps = int(fps)
        self.offload = bool(offload)
        self.device = str(device)
        self.pipe: Any = None
        self._last_stats: GenerationStats | None = None
        self._guide = GuideRecord()

    @classmethod
    def from_args(cls, args: Any) -> "LtxConditionBackend":
        """Build from a parsed CLI namespace.

        Args:
            args: Namespace with any of ``ltx_model_dir``, ``ltx_steps``, ``ltx_cfg``,
                ``ltx_stg``, ``guide_stride``, ``guide_strength``, ``ltx_fps``,
                ``ltx_offload``, ``device``.

        Returns:
            The backend.
        """
        return cls(
            model_dir=Path(getattr(args, "ltx_model_dir", DEFAULT_MODEL_DIR)),
            steps=int(getattr(args, "ltx_steps", DEFAULT_STEPS)),
            cfg=float(getattr(args, "ltx_cfg", DEFAULT_GUIDANCE)),
            stg=float(getattr(args, "ltx_stg", 0.0)),
            stride=int(getattr(args, "guide_stride", DEFAULT_STRIDE)),
            strength=float(getattr(args, "guide_strength", DEFAULT_STRENGTH)),
            fps=int(getattr(args, "ltx_fps", NATIVE_FPS)),
            offload=bool(getattr(args, "ltx_offload", True)),
            device=str(getattr(args, "device", "cuda")),
        )

    @property
    def spec(self) -> BackendSpec:
        """Return the static description of this backend."""
        return BackendSpec(
            name=BACKEND_NAME,
            family="ltx-2",
            model_id="Lightricks/LTX-2.5-Diffusers (LTX2ConditionPipeline)",
            licence="LTX-2.x Community Licence (free under $10M ARR)",
            native_fps=self.fps,
            size_multiple=SIZE_MULTIPLE,
            frame_quantum=TEMPORAL_STRIDE,
            max_prefix_frames=0,
            supports_end_image=True,
            notes=(
                "GROUND-TRUTH backend: it is handed the answer on purpose and must never "
                "be used to score a model. Motion and object identity come from a verified "
                "Blender CYCLES render (natural-v9, 50/50 manifests pass "
                "endpoint_within_tolerance and num_bounces_exact); the model supplies "
                "appearance only. The final frame is always pinned because the answer lives "
                "on it. Re-read the answer from the OUTPUT before trusting any clip."
            ),
        )

    def load(self) -> None:
        """Build the condition pipeline from the staged weights.

        Raises:
            LtxConditionError: If diffusers lacks ``LTX2ConditionPipeline``.
        """
        if self.pipe is not None:
            return
        import torch  # noqa: PLC0415

        pipeline_cls, _ = import_condition_api()
        self.pipe = pipeline_cls.from_pretrained(str(self.model_dir), torch_dtype=torch.bfloat16)
        if self.offload:
            self.pipe.enable_model_cpu_offload()
        else:
            self.pipe.to(self.device)
        logger.info("ltx_condition: pipeline ready (offload=%s)", self.offload)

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
        """Restyle the guide render into photoreal video with its motion pinned.

        Args:
            plate_png: Unused as a condition -- the guide's frame 0 is the plate. Kept for
                protocol compatibility and recorded.
            prefix_frames: Must be None.
            prompt: Appearance caption. It describes materials and lighting, NOT the task:
                the outcome is already fixed by the guide.
            negative_prompt: Negative text.
            seed: Sampling seed.
            num_frames: Frames to return.
            height: Generation height; multiple of 32.
            width: Generation width; multiple of 32.
            end_image: Unused; the guide's last frame is pinned instead.
            **options: ``guide`` (REQUIRED, path to the render) plus anything in
                :data:`KNOWN_OPTIONS`.

        Returns:
            Exactly ``num_frames`` RGB PIL images.

        Raises:
            ValueError: On an unknown option, a missing guide, or an illegal size.
        """
        guide_path = options.pop("guide", None)
        unknown = set(options) - KNOWN_OPTIONS
        if unknown:
            raise ValueError(
                f"{BACKEND_NAME}: unknown option(s) {sorted(unknown)}; "
                f"this backend accepts 'guide' plus {sorted(KNOWN_OPTIONS)}"
            )
        if guide_path is None:
            raise ValueError(
                f"{BACKEND_NAME}: a 'guide' render is REQUIRED -- without it this backend "
                "would silently become an unconditioned generator, which is the one thing "
                "it exists not to be."
            )
        if prefix_frames:
            raise ValueError(f"{BACKEND_NAME}: prefix_frames is not used; pass the guide")
        if self.pipe is None:
            self.load()

        import torch  # noqa: PLC0415

        _, LTX2VideoCondition = import_condition_api()  # noqa: N806
        require_multiple(height, SIZE_MULTIPLE, "height", BACKEND_NAME)
        require_multiple(width, SIZE_MULTIPLE, "width", BACKEND_NAME)
        stride = int(options.get("guide_stride", self.stride))
        strength = float(options.get("guide_strength", self.strength))
        frame_rate = float(options.get("frame_rate", self.fps))
        steps = int(options.get("num_inference_steps", self.steps))
        guidance = float(options.get("guidance_scale", self.cfg))
        stg = float(options.get("stg_scale", self.stg))

        guide = read_guide(Path(guide_path), height, width)
        indices = condition_indices(len(guide), num_frames, stride)
        conditions = [
            LTX2VideoCondition(
                frames=guide[guide_frame_for(i, num_frames, len(guide))],
                index=i,
                strength=strength,
            )
            for i in indices
        ]
        self._guide = GuideRecord(
            guide=str(guide_path),
            guide_frames=len(guide),
            out_frames=num_frames,
            stride=stride,
            strength=strength,
            pinned_indices=indices,
            pinned_fraction=len(indices) / max(1, num_frames),
        )

        call: dict[str, Any] = {
            "conditions": conditions,
            "prompt": prompt,
            "num_frames": num_frames,
            "height": height,
            "width": width,
            "frame_rate": frame_rate,
            "num_inference_steps": steps,
            "guidance_scale": guidance,
            "stg_scale": stg,
            "generator": torch.Generator(device=self.device).manual_seed(int(seed)),
            "output_type": "pil",
            "enable_prompt_enhancement": False,
        }
        if negative_prompt:
            call["negative_prompt"] = negative_prompt

        if torch.cuda.is_available():
            torch.cuda.reset_peak_memory_stats()
        started = time.time()
        result = self.pipe(**call)
        elapsed = time.time() - started
        peak = torch.cuda.max_memory_allocated() / 1024**3 if torch.cuda.is_available() else None

        frames = self._extract_frames(result)[:num_frames]
        if len(frames) != num_frames:
            raise RuntimeError(f"{BACKEND_NAME}: asked for {num_frames} frames, got {len(frames)}")
        self._last_stats = GenerationStats(
            elapsed_s=elapsed,
            peak_vram_gb=peak,
            frames_generated=len(frames),
            frames_returned=len(frames),
            frames_trimmed=0,
            extra={"pinned": len(indices), "pinned_fraction": self._guide.pinned_fraction},
        )
        logger.info(
            "ltx_condition: %d frames %dx%d seed=%d, %d/%d pinned (stride %d, strength %.2f) "
            "in %.1f s",
            len(frames),
            width,
            height,
            seed,
            len(indices),
            num_frames,
            stride,
            strength,
            elapsed,
        )
        return frames

    @staticmethod
    def _extract_frames(result: Any) -> list[Image.Image]:
        """Pull the video frames out of an LTX-2 result (audio rides alongside).

        Args:
            result: Pipeline output.

        Returns:
            The frames of the first batch item.

        Raises:
            RuntimeError: If no video field is present.
        """
        frames = getattr(result, "frames", None)
        if frames is None and isinstance(result, dict):
            frames = result.get("frames")
        if frames is None and isinstance(result, (list, tuple)) and result:
            frames = result[0]
        if frames is None:
            raise RuntimeError(f"{BACKEND_NAME}: result has no video field")
        batch = frames[0] if len(frames) and not isinstance(frames[0], Image.Image) else frames
        return [
            f if isinstance(f, Image.Image) else Image.fromarray(f).convert("RGB") for f in batch
        ]

    def last_stats(self) -> GenerationStats | None:
        """Return the stats of the most recent :meth:`generate` call."""
        return self._last_stats

    def provenance(self) -> dict[str, Any]:
        """Return the facts a clip report needs to identify what produced it."""
        record = self.base_provenance()
        record["model_dir"] = str(self.model_dir)
        record["guide"] = self._guide.to_dict()
        record["steps"] = self.steps
        record["guidance_scale"] = self.cfg
        stats = self.last_stats()
        record["stats"] = None if stats is None else stats.to_dict()
        return record


def main() -> None:
    """Print what would be pinned for a given guide length, output length and stride."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    n_guide, n_out, stride = 80, 81, DEFAULT_STRIDE
    idx = condition_indices(n_guide, n_out, stride)
    print(
        json.dumps(
            {
                "guide_frames": n_guide,
                "out_frames": n_out,
                "stride": stride,
                "pinned": idx,
                "pinned_fraction": round(len(idx) / n_out, 4),
                "guide_frame_for_each": [guide_frame_for(i, n_out, n_guide) for i in idx],
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
