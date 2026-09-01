"""The generator seam for CCNF+: one protocol, one factory, and no torch.

The natural ground truth for a released benchmark must not come from the model under test
(Wan2.2-TI2V-5B), and a Wan-lineage generator is a shared-prior problem even when the
checkpoint differs -- ``docs/model-family-decision.md`` section 3.  The answer is not to
replace Wan; it is to run a SECOND, non-Wan arm over the same items with the same exact
verifier and report per-item agreement.  That needs two generators behind one seam, and
this module is the seam::

    Backend.generate(plate_png, prefix_frames | None, prompt, negative_prompt, seed,
                     num_frames, height, width) -> list[PIL.Image]

Two rules make the seam worth cutting here rather than anywhere else:

1. **Everything downstream only sees an MP4.**  ``gate_ccnf``, ``ccnf_postprocess``,
   ``report_ccnf`` and ``build_ccnf_gallery`` take a video path plus the item's input dir,
   so none of them changes when the generator family does.  Nothing in this module may
   widen that contract.
2. **Everything family-private stays private.**  Goal Force's force CSV and MAGI-1's
   chunked autoregressive config are inputs to ONE backend, not pipeline concepts, so
   they travel through ``**options`` and never appear in a caller's vocabulary.

This module imports **no torch** and must keep it that way: the factory, the frame-count
arithmetic and the resolution checks are unit-tested in the local py3.12 venv, which has
cv2, numpy and PIL only.  Concrete backends do their heavy imports inside ``load()`` and
``generate()``, so ``import backends`` stays cheap and portable.
"""

from __future__ import annotations

import importlib
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Sequence

if TYPE_CHECKING:  # pragma: no cover - typing only, never imported at runtime
    from PIL.Image import Image

logger = logging.getLogger(__name__)

# Registry: backend name -> (module under this package, class name).  The import is lazy so
# ``resolve_backend`` costs nothing until a backend is actually asked for, and so a broken
# optional dependency in one backend cannot stop the other from being constructed.
BACKEND_REGISTRY: dict[str, tuple[str, str]] = {
    "goalforce": ("goalforce", "GoalForceBackend"),
    "magi": ("magi", "MagiBackend"),
    "cosmos": ("cosmos", "CosmosBackend"),
    "ltx": ("ltx", "LtxBackend"),
    "ltx_condition": ("ltx_condition", "LtxConditionBackend"),
}

# Model families, for provenance.  A GT clip's family is the ONE fact the two-arm agreement
# report is keyed on, so it is a closed vocabulary rather than free text.
FAMILIES: tuple[str, ...] = ("wan2.2", "magi-1", "cosmos-3", "ltx-2")


# --------------------------------------------------------------------------------------
# Arithmetic (pure; unit-tested without torch)
# --------------------------------------------------------------------------------------


def require_multiple(value: int, multiple: int, label: str, backend: str) -> int:
    """Return ``value`` when it is a positive multiple of ``multiple``.

    Every generator in this project quantises something -- Wan wants ``4k+1`` frames, MAGI
    wants whole 24-frame chunks, every latent DiT wants a size divisible by
    ``vae_downsample * patch_size``.  Getting that wrong silently resamples the plate,
    which is a class of error this project has already been burnt by (480x832 cropping and
    stretching every VBVR clip).  So it raises rather than rounds.

    Args:
        value: The candidate value.
        multiple: Required divisor.
        label: Name of the quantity, for the error message.
        backend: Backend name, for the error message.

    Returns:
        ``value`` unchanged.

    Raises:
        ValueError: If ``value`` is not positive or not a multiple of ``multiple``.
    """
    if value <= 0:
        raise ValueError(f"{backend}: {label} must be positive; got {value}")
    if value % multiple:
        raise ValueError(
            f"{backend}: {label} must be a multiple of {multiple}; got {value} "
            f"(nearest are {value - value % multiple} and {value + multiple - value % multiple})"
        )
    return value


def require_end_image_support(backend: str, supports: bool, end_image: Any) -> None:
    """Refuse a terminal-frame condition a backend cannot deliver.

    Endpoint conditioning is only evidence if the model actually SAW the answer frame.  A
    family that quietly ignores ``end_image`` would produce first-frame-only clips filed
    under the ``endpoint`` arm, and the run would read as "endpoint conditioning does not
    help" when nothing was conditioned at all.  So the seam refuses rather than drops.

    Args:
        backend: Backend name, for the error message.
        supports: :attr:`BackendSpec.supports_end_image` of that backend.
        end_image: Whatever the caller passed; only its None-ness is inspected.

    Returns:
        None.

    Raises:
        NotImplementedError: When ``end_image`` is not None and ``supports`` is False.
    """
    if end_image is None or supports:
        return
    raise NotImplementedError(
        f"{backend}: this backend has no terminal-frame (end_image) condition; it would "
        "generate a first-frame-only clip that looks like an endpoint-conditioned one. "
        "Run the endpoint arm on a backend whose spec sets supports_end_image=True."
    )


def round_up_to_multiple(value: int, multiple: int) -> int:
    """Return the smallest multiple of ``multiple`` that is >= ``value``.

    Args:
        value: Lower bound (may be 0).
        multiple: Positive divisor.

    Returns:
        The rounded value.

    Raises:
        ValueError: If ``multiple`` is not positive or ``value`` is negative.
    """
    if multiple <= 0:
        raise ValueError(f"multiple must be positive; got {multiple}")
    if value < 0:
        raise ValueError(f"value must be non-negative; got {value}")
    return ((value + multiple - 1) // multiple) * multiple


# --------------------------------------------------------------------------------------
# Value types
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class BackendSpec:
    """Static description of one generator backend.

    This is provenance, not configuration: it answers "which model family produced this
    clip, under what licence, and what does that family quantise?" for the dataset card and
    for the two-arm agreement report.

    Attributes:
        name: Registry key (``goalforce`` / ``magi`` / ``cosmos``).
        family: Model family, one of :data:`FAMILIES`.  This is the field the validity
            argument turns on -- two arms agree or disagree BY FAMILY, not by checkpoint.
        model_id: Human-readable checkpoint identity, e.g. ``Wan2.2-I2V-A14B+goal-force``.
        licence: Licence of the weights actually loaded, as it must appear on the card.
        native_fps: The frame rate the family generates at (not a resample target).
        size_multiple: Generation height and width must both be a multiple of this.
        frame_quantum: Frames the family emits in one indivisible step (1 = arbitrary).
        max_prefix_frames: Conditioning frames the family accepts; 0 means plate-only.
        supports_end_image: Whether the family accepts a TERMINAL-frame condition (the
            answer frame).  This is a claim about the code path, not about competence:
            a checkpoint can accept ``end_image`` and still ignore it, which is why
            :func:`backends.goalforce.read_has_image_pos_emb` is recorded per clip.
        notes: Anything a reader needs before quoting a number from this backend.
    """

    name: str
    family: str
    model_id: str
    licence: str
    native_fps: int
    size_multiple: int
    frame_quantum: int = 1
    max_prefix_frames: int = 0
    supports_end_image: bool = False
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Return the spec as a JSON-serialisable mapping."""
        return {
            "name": self.name,
            "family": self.family,
            "model_id": self.model_id,
            "licence": self.licence,
            "native_fps": self.native_fps,
            "size_multiple": self.size_multiple,
            "frame_quantum": self.frame_quantum,
            "max_prefix_frames": self.max_prefix_frames,
            "supports_end_image": self.supports_end_image,
            "notes": self.notes,
        }


@dataclass
class GenerationStats:
    """What the most recent :meth:`Backend.generate` call cost and produced.

    ``generate`` returns frames because that is the seam the pipeline needs; the cost of
    the call is reported separately through :meth:`Backend.last_stats` so the signature
    stays the same across families that measure very different things.

    Attributes:
        elapsed_s: Wall time of the generation call.
        peak_vram_gb: Peak device allocation, when the backend can measure it.
        frames_generated: Frames the model actually produced, BEFORE any trim.
        frames_returned: Frames handed back to the caller.
        frames_trimmed: ``frames_generated - frames_returned``; non-zero whenever the
            family's frame quantum overshoots the requested count.
        extra: Backend-private facts worth carrying into the clip report.
    """

    elapsed_s: float = 0.0
    peak_vram_gb: float | None = None
    frames_generated: int = 0
    frames_returned: int = 0
    frames_trimmed: int = 0
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return the stats as a JSON-serialisable mapping."""
        return {
            "elapsed_s": round(self.elapsed_s, 2),
            "peak_vram_gb": None if self.peak_vram_gb is None else round(self.peak_vram_gb, 3),
            "frames_generated": self.frames_generated,
            "frames_returned": self.frames_returned,
            "frames_trimmed": self.frames_trimmed,
            "extra": self.extra,
        }


# --------------------------------------------------------------------------------------
# The protocol
# --------------------------------------------------------------------------------------


class Backend(ABC):
    """One video generator, reduced to the call the CCNF+ pipeline actually makes.

    Subclasses must be constructible without CUDA and without their heavy dependencies
    importable -- construction records paths and validates nothing that needs a GPU, so a
    ``--dry-run`` on a laptop reaches the same code path as a pod.  The model is built on
    first :meth:`generate` (or explicitly through :meth:`load`).
    """

    @classmethod
    @abstractmethod
    def from_args(cls, args: Any) -> "Backend":
        """Build this backend from a parsed CLI namespace.

        :func:`resolve_backend` calls this, so it is part of the contract rather than a
        convenience.  Read every attribute with a default: one namespace carries the
        arguments of every family, and a caller that only wants MAGI will not have set
        ``--vram-reserve-gb``.

        Args:
            args: Anything with attributes -- an ``argparse.Namespace`` in practice.

        Returns:
            The constructed backend.
        """

    @property
    @abstractmethod
    def spec(self) -> BackendSpec:
        """Return the static description of this backend."""

    @property
    def name(self) -> str:
        """Registry key of this backend."""
        return self.spec.name

    @property
    def family(self) -> str:
        """Model family of this backend, for provenance."""
        return self.spec.family

    def load(self) -> None:
        """Build the model eagerly.

        The default is a no-op: backends that build lazily inside :meth:`generate` need
        nothing here, and backends that shell out to an upstream CLI have nothing to build.
        """

    @abstractmethod
    def generate(
        self,
        plate_png: Path,
        prefix_frames: Sequence["Image"] | None,
        prompt: str,
        negative_prompt: str,
        seed: int,
        num_frames: int,
        height: int,
        width: int,
        end_image: "Image | None" = None,
        **options: Any,
    ) -> list["Image"]:
        """Generate one clip.

        Args:
            plate_png: The accepted natural plate; the clip's first frame condition.
            prefix_frames: Analytic motion prefix, or None for plate-only conditioning.
                A backend whose :attr:`BackendSpec.max_prefix_frames` is 0 must raise when
                this is not None rather than silently ignore it.
            prompt: Positive caption.
            negative_prompt: Negative caption; pass "" for families that have none.
            seed: Sampling seed.
            num_frames: Frames requested.  A backend whose quantum overshoots must trim to
                exactly this many and record the trim in :meth:`last_stats`.
            height: Generation height in pixels.
            width: Generation width in pixels.
            end_image: The ANSWER FRAME -- the clip's terminal-frame condition, composited
                deterministically from the item's stored latent state -- or None for
                first-frame-only conditioning.  It defaults to None so every call site that
                predates endpoint conditioning is unchanged.  A backend whose
                :attr:`BackendSpec.supports_end_image` is False MUST raise when this is not
                None (see :func:`require_end_image_support`): a silently dropped terminal
                condition is a clip that looks like evidence about endpoint conditioning
                and is not, which is the exact class of false finding this project has
                already manufactured once.
            **options: Backend-private inputs (Goal Force's control signal, MAGI's config
                overrides).  A backend MUST raise on an option it does not recognise --
                a silently dropped control signal is a wrong clip that looks right.

        Returns:
            Exactly ``num_frames`` RGB PIL images, in order, starting at the plate.
        """

    @abstractmethod
    def provenance(self) -> dict[str, Any]:
        """Return the facts a clip report needs to identify what produced it.

        Returns:
            A JSON-serialisable mapping.  It always carries ``backend``, ``family``,
            ``model_id`` and ``licence`` from :attr:`spec`; everything else is
            family-specific (checkpoint digests, upstream commit, config used).
        """

    def last_stats(self) -> GenerationStats | None:
        """Return the stats of the most recent :meth:`generate` call.

        This is per-call state, so :meth:`generate` is not thread-safe and the stats must
        be read before the next call.

        Returns:
            The stats, or None when nothing has been generated yet.
        """
        return getattr(self, "_last_stats", None)

    def close(self) -> None:
        """Release the model and any device memory.  The default is a no-op."""

    def base_provenance(self) -> dict[str, Any]:
        """Return the spec fields every backend's :meth:`provenance` starts from.

        Returns:
            Mapping with ``backend``, ``family``, ``model_id``, ``licence``, ``spec``.
        """
        return {
            "backend": self.spec.name,
            "family": self.spec.family,
            "model_id": self.spec.model_id,
            "licence": self.spec.licence,
            "spec": self.spec.to_dict(),
        }


# --------------------------------------------------------------------------------------
# Factory
# --------------------------------------------------------------------------------------


def backend_names() -> list[str]:
    """Return the registered backend names, sorted.

    Returns:
        Names accepted by :func:`resolve_backend`.
    """
    return sorted(BACKEND_REGISTRY)


def resolve_backend(name: str, args: Any) -> Backend:
    """Construct a backend by name from a parsed CLI namespace.

    The concrete module is imported here and nowhere else, so a backend whose optional
    dependency is missing fails only when it is asked for.

    Each backend reads its own attributes off ``args`` with defaults, so one argparse
    namespace can carry both:

    * ``goalforce``: ``goal_force`` (checkout dir), ``model_root``, ``ckpt``, ``device``,
      ``vram_reserve_gb``, ``steps``, ``cfg``, ``allow_csv_only``.
    * ``magi``: ``magi_repo`` (upstream checkout), ``magi_root`` (staged weights),
      ``magi_variant`` (``base`` / ``distill``), ``magi_steps``, ``magi_fps``,
      ``magi_work_dir``, ``magi_python``, ``magi_timeout_s``, ``device``.

    Args:
        name: Registry key; see :func:`backend_names`.
        args: Anything with attributes -- an ``argparse.Namespace`` in practice.

    Returns:
        The constructed backend.

    Raises:
        ValueError: On an unknown name.
    """
    key = str(name).strip().lower()
    if key not in BACKEND_REGISTRY:
        raise ValueError(f"unknown backend {name!r}; choose from {backend_names()}")
    module_name, class_name = BACKEND_REGISTRY[key]
    module = importlib.import_module(f"{__package__}.{module_name}")
    backend_cls = getattr(module, class_name)
    backend = backend_cls.from_args(args)
    logger.info("resolved backend %s (family %s)", backend.name, backend.family)
    return backend
