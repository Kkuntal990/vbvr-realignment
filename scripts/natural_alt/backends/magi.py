#!/usr/bin/env python3
"""MAGI-1 4.5B image-to-video, behind the :class:`~backends.base.Backend` seam.

MAGI-1 (SandAI, Apache-2.0) is the **non-Wan insurance arm** of the two-family ground-truth
comparison in ``docs/model-family-decision.md`` section 2.2: an autoregressive chunked DiT
whose published environment (``python 3.10.12 / torch 2.4.0 / CUDA 12.4``) matches our base
image, whose 4.5B checkpoint runs in 24 GB, and which generates at arbitrary resolution.
It is here to produce a non-Wan number on our own five families while the Cosmos
environment spike runs -- not because it generates better physics.  Say that plainly: the
i2v numbers everyone cites for MAGI (48.4 v2v, 64.5 with best-of-N) come from a **video**
continuation setting; the 24B scores **30.2 on i2v** and the 4.5B has **no published
standalone i2v number at all**.

**How upstream is actually invoked -- verified against the source, not the README.**
There is no importable python generation API worth binding to.  ``MagiPipeline`` is driven
entirely by a config JSON (``MagiConfig.from_json``), its entry point is
``inference/pipeline/entry.py``, and three module-level facts make in-process use hostile:

* ``inference/pipeline/prompt_process.py`` does ``np.load(SPECIAL_TOKEN_PATH)`` **at import
  time**, defaulting to the RELATIVE path ``example/assets/special_tokens.npz`` -- so the
  import only succeeds from the repo root or with that env var set to an absolute path;
* ``MagiPipeline.__init__`` calls ``dist_init``, i.e. it expects a torch.distributed world
  (``MASTER_ADDR``/``MASTER_PORT``/``WORLD_SIZE``) even at ``pp_size=cp_size=1``;
* ``inference/model/dit/dit_module.py`` imports ``flashinfer``, ``triton`` and three
  ``flash_attn`` entry points at module level with **no SDPA fallback**.

So this backend is a **subprocess wrapper around the CLI upstream ships**, which is a
legitimate implementation because it is the only interface upstream actually supports.  It
also buys isolation: the flash-attn / flashinfer / triton import stack never enters our
process, and a crashed generation cannot take the runner's pipeline with it.

**Frame-count quantisation (the number to record).**  MAGI generates whole chunks of
``chunk_width`` latent frames, each latent frame decoding to
``temporal_downsample_factor`` pixel frames -- 6 x 4 = **24 pixel frames per chunk** at the
shipped config.  Reproducing ``extract_feature_for_inference`` exactly::

    chunks          = ceil((num_frames // tdf + prefix_latent_frames) / chunk_width)
    frames_expected = chunks * chunk_width * tdf

with ``prefix_latent_frames = 1`` for i2v, because ``VaeHelper.patch_vae_encode`` expands a
single image to 4 frames and then keeps ``z[:, :, :1]``.  Nothing upstream trims back to
``num_frames``, so a 96-frame request yields **120 frames**; :class:`MagiBackend` trims the
tail and records ``frames_trimmed`` in provenance rather than quietly returning a longer
clip than was asked for.

**Resolution.** Arbitrary, but ``latent = size // 8`` and ``patch_size = 2``, so height and
width must be multiples of **16**.  Upstream's ``ffmpeg_i2v`` loads the conditioning image
with ``aspect_policy="fit"``, which is a **plain ``scale`` filter: it STRETCHES**, it does
not letterbox.  Generating at a size whose aspect differs from the plate's therefore
distorts the plate, and this backend refuses to do that silently -- pass
``allow_aspect_change=True`` to opt in (the capability probe does; a GT run must not).
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Sequence

import cv2
import numpy as np

if __package__:
    from .base import Backend, BackendSpec, GenerationStats, require_multiple
else:  # run as a file: python scripts/natural_alt/backends/magi.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from backends.base import (  # noqa: E402
        Backend,
        BackendSpec,
        GenerationStats,
        require_multiple,
    )

if TYPE_CHECKING:  # pragma: no cover - typing only
    from PIL.Image import Image

logger = logging.getLogger(__name__)

DEFAULT_REPO = Path("/outputs/tools/MAGI-1")
DEFAULT_WEIGHTS_ROOT = Path("/outputs/models/MAGI-1")
DEFAULT_MASTER_PORT = 6009
DEFAULT_TIMEOUT_S = 4 * 60 * 60
SIZE_MULTIPLE = 16

# The 4.5B geometry, read off example/4.5B/4.5B_base_config.json.
CHUNK_WIDTH = 6
TEMPORAL_DOWNSAMPLE_FACTOR = 4
FRAMES_PER_CHUNK = CHUNK_WIDTH * TEMPORAL_DOWNSAMPLE_FACTOR  # 24
DEFAULT_NUM_FRAMES = 96
DEFAULT_FPS = 24
DEFAULT_SIDE = 720
DEFAULT_STEPS = 64

# ``ffmpeg_v2v`` is called with prefix_frame=32 and returns video[:32], so a longer prefix
# is silently truncated to its FIRST 32 frames.  We refuse rather than truncate.
MAX_PREFIX_FRAMES = 32

# The two 4.5B checkpoints staged on the PVC.  ``load`` is the PARENT directory: upstream's
# ``load_state_dict`` appends ``inference_weight`` or ``inference_weight.distill`` itself.
# ``MagiConfig.from_json`` asserts cfg_number==1 for distill and ==3 for base, so the pair
# is not free to vary.
VARIANTS: dict[str, dict[str, Any]] = {
    "base": {
        "subdir": "ckpt/magi/4.5B_base",
        "weight_subdir": "inference_weight",
        "distill": False,
        "cfg_number": 3,
        "model_id": "MAGI-1-4.5B (base)",
    },
    "distill": {
        "subdir": "ckpt/magi/4.5B_distill",
        "weight_subdir": "inference_weight.distill",
        "distill": True,
        "cfg_number": 1,
        "model_id": "MAGI-1-4.5B-distill",
    },
}

T5_SUBDIR = "ckpt/t5/t5-v1_1-xxl"
VAE_SUBDIR = "ckpt/vae"

# Upstream's example/4.5B/4.5B_base_config.json, embedded verbatim.  It has to be complete:
# ``MagiConfig._check_missing_fields`` requires EVERY dataclass field to be present in the
# JSON, so a hand-written partial config raises instead of taking defaults.  Embedding it
# also means the frame arithmetic can be unit-tested without a repo checkout.
CONFIG_TEMPLATE: dict[str, Any] = {
    "model_config": {
        "model_name": "videodit_ardf",
        "num_layers": 34,
        "hidden_size": 3072,
        "ffn_hidden_size": 12288,
        "num_attention_heads": 24,
        "num_query_groups": 8,
        "kv_channels": 128,
        "layernorm_epsilon": 1e-06,
        "apply_layernorm_1p": True,
        "x_rescale_factor": 1,
        "half_channel_vae": False,
        "params_dtype": "torch.bfloat16",
        "patch_size": 2,
        "t_patch_size": 1,
        "in_channels": 16,
        "out_channels": 16,
        "cond_hidden_ratio": 0.25,
        "caption_channels": 4096,
        "caption_max_length": 800,
        "xattn_cond_hidden_ratio": 1.0,
        "cond_gating_ratio": 1.0,
        "gated_linear_unit": False,
    },
    "runtime_config": {
        "cfg_number": 3,
        "cfg_t_range": [0.0, 0.0217, 0.1, 0.3, 0.999],
        "prev_chunk_scales": [1.5, 1.5, 1.5, 1.0, 1.0],
        "text_scales": [7.5, 7.5, 7.5, 0.0, 0.0],
        "noise2clean_kvrange": [5, 4, 3, 2],
        "clean_chunk_kvrange": 1,
        "clean_t": 0.9999,
        "seed": 1234,
        "num_frames": DEFAULT_NUM_FRAMES,
        "video_size_h": DEFAULT_SIDE,
        "video_size_w": DEFAULT_SIDE,
        "num_steps": DEFAULT_STEPS,
        "window_size": 4,
        "fps": DEFAULT_FPS,
        "chunk_width": CHUNK_WIDTH,
        "load": "",
        "t5_pretrained": "",
        "t5_device": "cpu",
        "vae_pretrained": "",
        "scale_factor": 0.18215,
        "temporal_downsample_factor": TEMPORAL_DOWNSAMPLE_FACTOR,
    },
    "engine_config": {
        "distributed_backend": "nccl",
        "distributed_timeout_minutes": 15,
        "pp_size": 1,
        "cp_size": 1,
        "cp_strategy": "cp_ulysses",
        "ulysses_overlap_degree": 1,
        "fp8_quant": False,
        "distill_nearly_clean_chunk_threshold": 0.3,
        "shortcut_mode": "8,16,16",
        "distill": False,
        "kv_offload": True,
        "enable_cuda_graph": False,
    },
}

# Verbatim from example/4.5B/run.sh, minus MASTER_PORT / CUDA_VISIBLE_DEVICES / PYTHONPATH,
# which this backend sets per call.  TORCH_CUDA_ARCH_LIST is widened from upstream's
# "8.9;9.0" to cover the whole 24 GB lane (A10/A40/A6000/A5000/3090 are sm_86).
BASE_ENV: dict[str, str] = {
    "MASTER_ADDR": "localhost",
    "GPUS_PER_NODE": "1",
    "NNODES": "1",
    "WORLD_SIZE": "1",
    "PAD_HQ": "1",
    "PAD_DURATION": "1",
    "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
    "OFFLOAD_T5_CACHE": "true",
    "OFFLOAD_VAE_CACHE": "true",
    "TORCH_CUDA_ARCH_LIST": "8.0;8.6;8.9;9.0",
    "TOKENIZERS_PARALLELISM": "false",
    "PYTHONUNBUFFERED": "1",
}

PEAK_VRAM_RE = re.compile(r"max memory allocated:\s*([0-9.]+)\s*GB")


# --------------------------------------------------------------------------------------
# Pure helpers (unit-tested; no torch, no repo checkout)
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class MagiChunkPlan:
    """How many frames MAGI will actually emit for a request, and what gets trimmed.

    Attributes:
        num_frames_requested: What the caller asked for.
        prefix_latent_frames: Latent frames the conditioning contributes (1 for i2v).
        chunk_width: Latent frames per autoregressive chunk.
        temporal_downsample_factor: Pixel frames per latent frame.
        chunks: Chunks the model will denoise.
        latent_frames: ``chunks * chunk_width``.
        frames_expected: Pixel frames the model will emit, BEFORE the trim.
        frames_trimmed: ``frames_expected - num_frames_requested``.
    """

    num_frames_requested: int
    prefix_latent_frames: int
    chunk_width: int
    temporal_downsample_factor: int
    chunks: int
    latent_frames: int
    frames_expected: int
    frames_trimmed: int

    def to_dict(self) -> dict[str, Any]:
        """Return the plan as a JSON-serialisable mapping."""
        return {
            "num_frames_requested": self.num_frames_requested,
            "prefix_latent_frames": self.prefix_latent_frames,
            "chunk_width": self.chunk_width,
            "temporal_downsample_factor": self.temporal_downsample_factor,
            "chunks": self.chunks,
            "latent_frames": self.latent_frames,
            "frames_expected": self.frames_expected,
            "frames_trimmed": self.frames_trimmed,
        }


def prefix_latent_frames(
    prefix_pixel_frames: int,
    temporal_downsample_factor: int = TEMPORAL_DOWNSAMPLE_FACTOR,
    max_prefix_frames: int = MAX_PREFIX_FRAMES,
) -> int:
    """Return the latent frames a conditioning prefix contributes.

    Mirrors ``video_process.py``.  A single image (``prefix_pixel_frames <= 1``) goes
    through ``patch_vae_encode``, which expands it to 4 frames and keeps ``z[:, :, :1]`` --
    exactly ONE latent frame.  A prefix VIDEO is read by ``ffmpeg_v2v(prefix_frame=32)``,
    which returns ``video[:32]``, and then encoded at the VAE's 4x temporal compression.

    The 4-frame quantum is a real constraint on the plan in
    ``docs/model-family-decision.md`` phase 4: the "5-frame analytic prefix" it names is not
    expressible here.  Render 4 or 8.

    Args:
        prefix_pixel_frames: Frames in the conditioning prefix (0 or 1 = a still plate).
        temporal_downsample_factor: The VAE's temporal compression.
        max_prefix_frames: Upstream's hard truncation point.

    Returns:
        Latent frames the prefix contributes.

    Raises:
        ValueError: If the prefix is longer than upstream will read, or is not a whole
            number of temporal-downsample steps (the ViT VAE cannot encode a partial one).
    """
    if prefix_pixel_frames <= 1:
        return 1
    if prefix_pixel_frames > max_prefix_frames:
        raise ValueError(
            f"magi: prefix of {prefix_pixel_frames} frames exceeds the {max_prefix_frames} "
            "upstream's ffmpeg_v2v(prefix_frame=32) reads; it would be silently truncated"
        )
    if prefix_pixel_frames % temporal_downsample_factor:
        raise ValueError(
            f"magi: prefix must be a multiple of {temporal_downsample_factor} frames "
            f"(the VAE's temporal compression); got {prefix_pixel_frames}. The decision "
            "doc's 5-frame prefix is not expressible -- render 4 or 8."
        )
    return prefix_pixel_frames // temporal_downsample_factor


def plan_chunks(
    num_frames: int,
    prefix_pixel_frames: int = 1,
    chunk_width: int = CHUNK_WIDTH,
    temporal_downsample_factor: int = TEMPORAL_DOWNSAMPLE_FACTOR,
) -> MagiChunkPlan:
    """Reproduce upstream's chunk arithmetic for one request.

    From ``extract_feature_for_inference``::

        clean_chunk_num = prefix_latent // chunk_width
        infer_chunk_num = ceil((num_frames // tdf + prefix_latent) / chunk_width)
        latent_size_t   = infer_chunk_num * chunk_width

    and the decoder expands every latent frame to ``tdf`` pixel frames, so the file
    upstream writes holds ``infer_chunk_num * chunk_width * tdf`` frames with **no trim
    back to num_frames**.

    Args:
        num_frames: Frames requested.
        prefix_pixel_frames: Frames in the conditioning prefix (1 for a plate).
        chunk_width: Latent frames per chunk.
        temporal_downsample_factor: Pixel frames per latent frame.

    Returns:
        The plan.

    Raises:
        ValueError: If ``num_frames`` is not positive, or the prefix is unusable.
    """
    if num_frames <= 0:
        raise ValueError(f"magi: num_frames must be positive; got {num_frames}")
    latent_prefix = prefix_latent_frames(prefix_pixel_frames, temporal_downsample_factor)
    chunks = math.ceil((num_frames // temporal_downsample_factor + latent_prefix) / chunk_width)
    latent_frames = chunks * chunk_width
    frames_expected = latent_frames * temporal_downsample_factor
    return MagiChunkPlan(
        num_frames_requested=num_frames,
        prefix_latent_frames=latent_prefix,
        chunk_width=chunk_width,
        temporal_downsample_factor=temporal_downsample_factor,
        chunks=chunks,
        latent_frames=latent_frames,
        frames_expected=frames_expected,
        frames_trimmed=max(0, frames_expected - num_frames),
    )


def build_config(
    load_dir: Path,
    t5_dir: Path,
    vae_dir: Path,
    seed: int,
    num_frames: int,
    height: int,
    width: int,
    fps: int = DEFAULT_FPS,
    steps: int = DEFAULT_STEPS,
    variant: str = "base",
    runtime_overrides: dict[str, Any] | None = None,
    engine_overrides: dict[str, Any] | None = None,
    template: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return a complete MAGI config dict for one generation.

    Args:
        load_dir: Checkpoint PARENT dir (upstream appends ``inference_weight``).
        t5_dir: T5 encoder dir.
        vae_dir: VAE dir.
        seed: Sampling seed.
        num_frames: Frames requested.
        height: Generation height (multiple of 16).
        width: Generation width (multiple of 16).
        fps: Output frame rate.
        steps: Denoising steps.
        variant: ``base`` or ``distill``; sets ``cfg_number`` and ``engine.distill``.
        runtime_overrides: Extra ``runtime_config`` keys (probing only).
        engine_overrides: Extra ``engine_config`` keys (probing only).
        template: Config template; defaults to :data:`CONFIG_TEMPLATE`.

    Returns:
        A config dict carrying every field ``MagiConfig`` requires.

    Raises:
        ValueError: On an unknown variant, a bad size, or an override that is not a
            recognised config key.
    """
    if variant not in VARIANTS:
        raise ValueError(f"magi: unknown variant {variant!r}; choose from {sorted(VARIANTS)}")
    require_multiple(height, SIZE_MULTIPLE, "height", "magi")
    require_multiple(width, SIZE_MULTIPLE, "width", "magi")
    config = json.loads(json.dumps(template if template is not None else CONFIG_TEMPLATE))
    runtime = config["runtime_config"]
    engine = config["engine_config"]
    runtime.update(
        {
            "cfg_number": VARIANTS[variant]["cfg_number"],
            "seed": int(seed),
            "num_frames": int(num_frames),
            "video_size_h": int(height),
            "video_size_w": int(width),
            "num_steps": int(steps),
            "fps": int(fps),
            "load": str(load_dir),
            "t5_pretrained": str(t5_dir),
            "vae_pretrained": str(vae_dir),
        }
    )
    engine["distill"] = bool(VARIANTS[variant]["distill"])
    for overrides, section, name in (
        (runtime_overrides, runtime, "runtime_config"),
        (engine_overrides, engine, "engine_config"),
    ):
        for key, value in (overrides or {}).items():
            if key not in section:
                raise ValueError(f"magi: {name} has no key {key!r}")
            section[key] = value
    return config


def parse_peak_vram_gb(text: str) -> float | None:
    """Read the peak allocation MAGI prints when the pipeline finishes.

    ``MagiPipeline._run`` ends with ``Finish MagiPipeline, max memory allocated: X GB,
    max memory reserved: Y GB``.  That is the only VRAM number available to a subprocess
    wrapper, and it is the allocated figure, not reserved.

    Args:
        text: Combined stdout/stderr of the run.

    Returns:
        Peak allocated GB, or None when the line is absent (i.e. the run did not finish).
    """
    matches = PEAK_VRAM_RE.findall(text)
    return float(matches[-1]) if matches else None


def read_video_frames(path: Path) -> list[np.ndarray]:
    """Decode a clip to RGB uint8 frames with OpenCV.

    Args:
        path: Video path.

    Returns:
        Frames in order.
    """
    capture = cv2.VideoCapture(str(path))
    frames: list[np.ndarray] = []
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            frames.append(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    finally:
        capture.release()
    return frames


def image_size(path: Path) -> tuple[int, int]:
    """Return ``(width, height)`` of an image without importing torch.

    Args:
        path: Image path.

    Returns:
        Width and height in pixels.

    Raises:
        FileNotFoundError: If the image cannot be decoded.
    """
    from PIL import Image

    with Image.open(path) as handle:
        return int(handle.width), int(handle.height)


def write_prefix_video(frames: Sequence[Any], path: Path, fps: int) -> Path:
    """Write a conditioning prefix to an mp4 upstream's ``ffmpeg_v2v`` can read.

    Args:
        frames: RGB PIL images or HxWx3 uint8 arrays.
        path: Destination mp4.
        fps: Frame rate; must match the config's ``fps`` or ``ffmpeg_v2v``'s ``fps``
            filter will resample the prefix.

    Returns:
        ``path``.

    Raises:
        ValueError: If ``frames`` is empty or the frames differ in size.
    """
    arrays = [
        np.asarray(frame.convert("RGB") if hasattr(frame, "convert") else frame) for frame in frames
    ]
    if not arrays:
        raise ValueError("magi: prefix video needs at least one frame")
    shapes = {array.shape for array in arrays}
    if len(shapes) != 1:
        raise ValueError(f"magi: prefix frames differ in shape: {sorted(shapes)}")
    height, width = arrays[0].shape[:2]
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(
        str(path), cv2.VideoWriter_fourcc(*"mp4v"), float(fps), (width, height)
    )
    try:
        for array in arrays:
            writer.write(cv2.cvtColor(array, cv2.COLOR_RGB2BGR))
    finally:
        writer.release()
    return path


# --------------------------------------------------------------------------------------
# The backend
# --------------------------------------------------------------------------------------


@dataclass
class MagiPaths:
    """Every path one MAGI variant needs, resolved off the staged weights root.

    Attributes:
        repo: Upstream checkout (holds ``inference/`` and ``example/assets``).
        load: Checkpoint PARENT dir passed as ``runtime_config.load``.
        weights: The directory upstream actually reads the shards from.
        t5: T5 encoder dir.
        vae: VAE dir.
        special_tokens: ``example/assets/special_tokens.npz``, loaded at import time.
        entry: ``inference/pipeline/entry.py``.
    """

    repo: Path
    load: Path
    weights: Path
    t5: Path
    vae: Path
    special_tokens: Path
    entry: Path

    def missing(self) -> list[str]:
        """Return the paths that do not exist, as strings.

        Returns:
            Missing paths, in declaration order.
        """
        checks: list[tuple[Path, bool]] = [
            (self.repo, True),
            (self.entry, False),
            (self.special_tokens, False),
            (self.load, True),
            (self.weights, True),
            (self.t5, True),
            (self.vae, True),
        ]
        return [
            str(path)
            for path, is_dir in checks
            if not (path.is_dir() if is_dir else path.is_file())
        ]

    def to_dict(self) -> dict[str, str]:
        """Return the paths as a JSON-serialisable mapping."""
        return {
            "repo": str(self.repo),
            "load": str(self.load),
            "weights": str(self.weights),
            "t5": str(self.t5),
            "vae": str(self.vae),
            "special_tokens": str(self.special_tokens),
            "entry": str(self.entry),
        }


class MagiBackend(Backend):
    """MAGI-1 4.5B i2v/v2v, driven through the CLI upstream ships.

    Construction is free: it resolves paths and validates nothing that needs a GPU, so the
    factory and the frame arithmetic are testable in a venv with no torch.
    """

    def __init__(
        self,
        repo: Path = DEFAULT_REPO,
        weights_root: Path = DEFAULT_WEIGHTS_ROOT,
        variant: str = "base",
        steps: int = DEFAULT_STEPS,
        fps: int = DEFAULT_FPS,
        work_dir: Path | None = None,
        python_exe: str | None = None,
        timeout_s: int = DEFAULT_TIMEOUT_S,
        device: str = "cuda:0",
        master_port: int = DEFAULT_MASTER_PORT,
        allow_aspect_change: bool = False,
        keep_work_dir: bool = True,
    ) -> None:
        """Record paths and settings; import and load nothing.

        Args:
            repo: Upstream MAGI-1 checkout.
            weights_root: Staged weights root (holds ``ckpt/``).
            variant: ``base`` or ``distill``.
            steps: Denoising steps.
            fps: Output frame rate.
            work_dir: Where per-call configs, logs and raw mp4s land.  Defaults to a
                ``magi-work`` dir beside the output.
            python_exe: Interpreter for the subprocess; defaults to this one.
            timeout_s: Kill the generation after this long.
            device: CUDA device; only the index is used (as ``CUDA_VISIBLE_DEVICES``).
            master_port: ``MASTER_PORT`` for ``dist_init``.
            allow_aspect_change: Permit a generation aspect that differs from the plate's,
                which upstream's ``ffmpeg_i2v`` handles by STRETCHING.
            keep_work_dir: Keep the per-call working files (config, log, raw mp4).

        Raises:
            ValueError: On an unknown variant.
        """
        if variant not in VARIANTS:
            raise ValueError(f"magi: unknown variant {variant!r}; choose from {sorted(VARIANTS)}")
        self.repo = Path(repo)
        self.weights_root = Path(weights_root)
        self.variant = variant
        self.steps = int(steps)
        self.fps = int(fps)
        self.work_dir = Path(work_dir) if work_dir is not None else None
        self.python_exe = python_exe or sys.executable
        self.timeout_s = int(timeout_s)
        self.device = str(device)
        self.master_port = int(master_port)
        self.allow_aspect_change = bool(allow_aspect_change)
        self.keep_work_dir = bool(keep_work_dir)
        self._last_stats: GenerationStats | None = None
        self._last_config: dict[str, Any] | None = None

    @classmethod
    def from_args(cls, args: Any) -> "MagiBackend":
        """Build from a parsed CLI namespace.

        Args:
            args: Namespace with any of ``magi_repo``, ``magi_root``, ``magi_variant``,
                ``magi_steps``, ``magi_fps``, ``magi_work_dir``, ``magi_python``,
                ``magi_timeout_s``, ``magi_master_port``, ``magi_allow_aspect_change``,
                ``device``.

        Returns:
            The backend.
        """
        work_dir = getattr(args, "magi_work_dir", None)
        return cls(
            repo=Path(getattr(args, "magi_repo", DEFAULT_REPO)),
            weights_root=Path(getattr(args, "magi_root", DEFAULT_WEIGHTS_ROOT)),
            variant=str(getattr(args, "magi_variant", "base")),
            steps=int(getattr(args, "magi_steps", DEFAULT_STEPS)),
            fps=int(getattr(args, "magi_fps", DEFAULT_FPS)),
            work_dir=Path(work_dir) if work_dir else None,
            python_exe=getattr(args, "magi_python", None),
            timeout_s=int(getattr(args, "magi_timeout_s", DEFAULT_TIMEOUT_S)),
            device=str(getattr(args, "device", "cuda:0")),
            master_port=int(getattr(args, "magi_master_port", DEFAULT_MASTER_PORT)),
            allow_aspect_change=bool(getattr(args, "magi_allow_aspect_change", False)),
        )

    @property
    def spec(self) -> BackendSpec:
        """Return the static description of this backend."""
        return BackendSpec(
            name="magi",
            family="magi-1",
            model_id=VARIANTS[self.variant]["model_id"],
            licence="Apache-2.0",
            native_fps=self.fps,
            size_multiple=SIZE_MULTIPLE,
            frame_quantum=FRAMES_PER_CHUNK,
            max_prefix_frames=MAX_PREFIX_FRAMES,
            notes=(
                "Non-Wan arm. No negative prompt (CFG uses a null caption embedding). "
                "Emits whole 24-frame chunks and does not trim, so frames_trimmed is "
                "always recorded. The 4.5B has no published standalone i2v physics number."
            ),
        )

    def paths(self) -> MagiPaths:
        """Resolve every path this variant needs.

        Returns:
            The resolved paths (existence is not checked here).
        """
        variant = VARIANTS[self.variant]
        load = self.weights_root / variant["subdir"]
        return MagiPaths(
            repo=self.repo,
            load=load,
            weights=load / variant["weight_subdir"],
            t5=self.weights_root / T5_SUBDIR,
            vae=self.weights_root / VAE_SUBDIR,
            special_tokens=self.repo / "example" / "assets" / "special_tokens.npz",
            entry=self.repo / "inference" / "pipeline" / "entry.py",
        )

    def load(self) -> None:
        """Check that every path exists; there is nothing to build in-process.

        Raises:
            FileNotFoundError: If the checkout or any weight directory is missing.
        """
        missing = self.paths().missing()
        if missing:
            raise FileNotFoundError(f"magi: missing {missing}")

    def environment(self) -> dict[str, str]:
        """Return the subprocess environment, from ``example/4.5B/run.sh``.

        Returns:
            A full environment mapping (this process's, plus the MAGI variables).
        """
        paths = self.paths()
        env = dict(os.environ)
        env.update(BASE_ENV)
        env["MASTER_PORT"] = str(self.master_port)
        env["CUDA_VISIBLE_DEVICES"] = self.device.rsplit(":", 1)[-1] if ":" in self.device else "0"
        # prompt_process.py does np.load(SPECIAL_TOKEN_PATH) AT IMPORT, defaulting to a
        # RELATIVE path -- an absolute one is what makes the entry point runnable from
        # anywhere, and cwd is set to the repo anyway so both routes agree.
        env["SPECIAL_TOKEN_PATH"] = str(paths.special_tokens)
        env["PYTHONPATH"] = os.pathsep.join(
            [str(paths.repo)] + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else [])
        )
        return env

    def generate(
        self,
        plate_png: Path,
        prefix_frames: Sequence["Image"] | None,
        prompt: str,
        negative_prompt: str,
        seed: int,
        num_frames: int = DEFAULT_NUM_FRAMES,
        height: int = DEFAULT_SIDE,
        width: int = DEFAULT_SIDE,
        **options: Any,
    ) -> list["Image"]:
        """Generate one clip; see :meth:`backends.base.Backend.generate`.

        Args:
            plate_png: The plate, passed to upstream as ``--image_path`` (i2v) or used only
                for the aspect check when ``prefix_frames`` is given (v2v).
            prefix_frames: A motion prefix of 4..32 frames, or None for plate-only.
            prompt: Positive caption.
            negative_prompt: Ignored -- MAGI has no negative-prompt channel.  A non-empty
                value is WARNED about and recorded as ``negative_prompt_ignored``, never
                silently dropped.
            seed: Sampling seed.
            num_frames: Frames requested; the tail beyond this is trimmed.
            height: Generation height (multiple of 16).
            width: Generation width (multiple of 16).
            **options: ``out_dir`` (where the raw mp4 and log land),
                ``runtime_overrides`` / ``engine_overrides`` (probing only).

        Returns:
            Exactly ``num_frames`` PIL images -- or fewer, with a warning, if upstream
            emitted fewer than planned.

        Raises:
            TypeError: On an unrecognised option.
            FileNotFoundError: If the checkout or weights are missing.
            RuntimeError: If the subprocess fails or writes no video.
            ValueError: On a bad size, prefix or aspect change.
        """
        from PIL import Image

        plate_png = Path(plate_png)
        out_dir = Path(options.pop("out_dir", self.work_dir or plate_png.parent))
        runtime_overrides = options.pop("runtime_overrides", None)
        engine_overrides = options.pop("engine_overrides", None)
        if options:
            raise TypeError(f"{self.name}: unknown option(s) {sorted(options)}")

        self.load()
        paths = self.paths()
        require_multiple(height, SIZE_MULTIPLE, "height", self.name)
        require_multiple(width, SIZE_MULTIPLE, "width", self.name)
        self._check_aspect(Path(plate_png), height, width)
        if negative_prompt:
            logger.warning(
                "%s: MAGI has no negative-prompt channel (CFG uses a null caption "
                "embedding); the %d-character negative prompt is NOT applied",
                self.name,
                len(negative_prompt),
            )

        work = out_dir / "magi_work"
        work.mkdir(parents=True, exist_ok=True)
        prefix_count = len(prefix_frames) if prefix_frames else 0
        plan = plan_chunks(num_frames, max(1, prefix_count))
        config = build_config(
            load_dir=paths.load,
            t5_dir=paths.t5,
            vae_dir=paths.vae,
            seed=seed,
            num_frames=num_frames,
            height=height,
            width=width,
            fps=self.fps,
            steps=self.steps,
            variant=self.variant,
            runtime_overrides=runtime_overrides,
            engine_overrides=engine_overrides,
        )
        config_path = work / "magi_config.json"
        config_path.write_text(json.dumps(config, indent=4))
        self._last_config = config

        raw_video = work / "magi_raw.mp4"
        command = [
            self.python_exe,
            str(paths.entry),
            "--config_file",
            str(config_path),
            "--mode",
            "v2v" if prefix_count else "i2v",
            "--prompt",
            prompt,
            "--output_path",
            str(raw_video),
        ]
        if prefix_count:
            prefix_path = write_prefix_video(prefix_frames or [], work / "prefix.mp4", self.fps)
            command += ["--prefix_video_path", str(prefix_path)]
        else:
            command += ["--image_path", str(plate_png)]

        log_path = work / "magi_stdout.log"
        logger.info(
            "%s: %s %dx%d x%d frames (%d chunks -> %d frames, trim %d), seed %d",
            self.name,
            "v2v" if prefix_count else "i2v",
            width,
            height,
            num_frames,
            plan.chunks,
            plan.frames_expected,
            plan.frames_trimmed,
            seed,
        )
        started = time.time()
        result = subprocess.run(
            command,
            cwd=str(paths.repo),
            env=self.environment(),
            capture_output=True,
            text=True,
            timeout=self.timeout_s,
            check=False,
        )
        elapsed = time.time() - started
        output = (result.stdout or "") + (result.stderr or "")
        log_path.write_text(output)
        if result.returncode != 0:
            raise RuntimeError(
                f"{self.name}: entry.py exited {result.returncode}; see {log_path}\n"
                + output.strip()[-4000:]
            )
        if not raw_video.is_file() or raw_video.stat().st_size == 0:
            raise RuntimeError(f"{self.name}: entry.py wrote no video at {raw_video}")

        arrays = read_video_frames(raw_video)
        if not arrays:
            raise RuntimeError(f"{self.name}: {raw_video} decoded to zero frames")
        if len(arrays) != plan.frames_expected:
            logger.warning(
                "%s: upstream emitted %d frames, the chunk plan said %d -- recording both",
                self.name,
                len(arrays),
                plan.frames_expected,
            )
        if len(arrays) < num_frames:
            logger.warning(
                "%s: only %d frames available for a %d-frame request",
                self.name,
                len(arrays),
                num_frames,
            )
        kept = arrays[:num_frames]
        frames = [Image.fromarray(array) for array in kept]
        self._last_stats = GenerationStats(
            elapsed_s=elapsed,
            peak_vram_gb=parse_peak_vram_gb(output),
            frames_generated=len(arrays),
            frames_returned=len(frames),
            frames_trimmed=len(arrays) - len(frames),
            extra={
                "mode": "v2v" if prefix_count else "i2v",
                "variant": self.variant,
                "chunk_plan": plan.to_dict(),
                "raw_video": str(raw_video),
                "config": str(config_path),
                "log": str(log_path),
                "negative_prompt_ignored": bool(negative_prompt),
                "prefix_frames": prefix_count,
            },
        )
        if not self.keep_work_dir:
            shutil.rmtree(work, ignore_errors=True)
            # The paths in ``extra`` are gone; say so rather than hand back a dead path a
            # caller would copy from.
            self._last_stats.extra.update({"raw_video": None, "config": None, "log": None})
        return frames

    def provenance(self) -> dict[str, Any]:
        """Return what produced the clip: checkout, weights, config, quantisation.

        Returns:
            A JSON-serialisable mapping.
        """
        paths = self.paths()
        provenance = self.base_provenance()
        provenance.update(
            {
                "variant": self.variant,
                "paths": paths.to_dict(),
                "repo_commit": repo_commit(self.repo),
                "weight_files": weight_manifest(paths.weights),
                "num_inference_steps": self.steps,
                "fps": self.fps,
                "frames_per_chunk": FRAMES_PER_CHUNK,
                "negative_prompt_supported": False,
                "config": self._last_config,
            }
        )
        return provenance

    def _check_aspect(self, plate_png: Path, height: int, width: int) -> None:
        """Refuse a generation aspect that would stretch the plate.

        ``ffmpeg_i2v(aspect_policy="fit")`` is a bare ``scale`` filter -- it distorts rather
        than letterboxes -- and a distorted plate breaks the item-matched twin.

        Args:
            plate_png: The plate.
            height: Generation height.
            width: Generation width.

        Raises:
            ValueError: If the aspect differs and ``allow_aspect_change`` is False.
        """
        plate_w, plate_h = image_size(plate_png)
        if abs(plate_w / plate_h - width / height) <= 1e-3:
            return
        message = (
            f"{self.name}: plate is {plate_w}x{plate_h} (aspect {plate_w / plate_h:.3f}) but "
            f"generation is {width}x{height} (aspect {width / height:.3f}); upstream's "
            "ffmpeg_i2v STRETCHES rather than letterboxes, so the plate would be distorted"
        )
        if not self.allow_aspect_change:
            raise ValueError(message + " -- pass allow_aspect_change=True to accept it")
        logger.warning("%s (accepted: allow_aspect_change=True)", message)


def repo_commit(directory: Path) -> str:
    """Return a checkout's commit, from git or a staged ``COMMIT`` file.

    Args:
        directory: Repository directory (a copy is fine).

    Returns:
        40-hex commit, or ``unknown``.
    """
    if (directory / ".git").exists():
        try:
            result = subprocess.run(
                ["git", "-C", str(directory), "rev-parse", "HEAD"],
                check=True,
                capture_output=True,
                text=True,
            )
            return result.stdout.strip() or "unknown"
        except (OSError, subprocess.CalledProcessError):
            pass
    commit_file = directory / "COMMIT"
    if commit_file.is_file():
        text = commit_file.read_text().strip()
        if text:
            return text.split()[0]
    return "unknown"


def weight_manifest(weights_dir: Path) -> list[dict[str, Any]]:
    """List the checkpoint shards with sizes, as a cheap identity record.

    Hashing 8.9 GB off cephfs on every clip is not worth it and there is no sidecar digest
    for MAGI, so size + name is what the report can honestly carry.

    Args:
        weights_dir: The ``inference_weight`` directory upstream reads.

    Returns:
        One mapping per file, sorted by name.
    """
    if not weights_dir.is_dir():
        return []
    return [
        {"name": path.name, "bytes": path.stat().st_size}
        for path in sorted(weights_dir.iterdir())
        if path.is_file()
    ]


# --------------------------------------------------------------------------------------
# Capability probe CLI
# --------------------------------------------------------------------------------------


@dataclass
class ProbeReport:
    """One capability-probe clip, written as ``gen_report.json``.

    Attributes:
        status: ``generated`` / ``failed``.
        plate: Plate used.
        prompt: Caption used.
        seed: Sampling seed.
        num_frames: Frames requested.
        height: Generation height.
        width: Generation width.
        fps: Output frame rate.
        output: The mp4 kept as the candidate.
        stats: :meth:`Backend.last_stats` as a mapping.
        provenance: :meth:`Backend.provenance`.
        error: Traceback tail when failed.
    """

    status: str
    plate: str
    prompt: str
    seed: int
    num_frames: int
    height: int
    width: int
    fps: int
    output: str | None = None
    stats: dict[str, Any] = field(default_factory=dict)
    provenance: dict[str, Any] = field(default_factory=dict)
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Return the report as a JSON-serialisable mapping."""
        return {
            "status": self.status,
            "plate": self.plate,
            "prompt": self.prompt,
            "seed": self.seed,
            "num_frames": self.num_frames,
            "height": self.height,
            "width": self.width,
            "fps": self.fps,
            "output": self.output,
            "stats": self.stats,
            "provenance": self.provenance,
            "error": self.error,
        }


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for the one-clip capability probe.

    Args:
        argv: Arguments (defaults to ``sys.argv[1:]``).

    Returns:
        Parsed namespace.
    """
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--plate", type=Path, required=True, help="conditioning image")
    parser.add_argument("--caption", type=Path, default=None, help="file holding the prompt")
    parser.add_argument("--prompt", default=None, help="prompt text (overrides --caption)")
    parser.add_argument("--out", type=Path, required=True, help="output directory")
    parser.add_argument("--magi-repo", type=Path, default=DEFAULT_REPO)
    parser.add_argument("--magi-root", type=Path, default=DEFAULT_WEIGHTS_ROOT)
    parser.add_argument("--magi-variant", choices=sorted(VARIANTS), default="base")
    parser.add_argument("--magi-steps", type=int, default=DEFAULT_STEPS)
    parser.add_argument("--magi-fps", type=int, default=DEFAULT_FPS)
    parser.add_argument("--magi-master-port", type=int, default=DEFAULT_MASTER_PORT)
    parser.add_argument("--magi-timeout-s", type=int, default=DEFAULT_TIMEOUT_S)
    parser.add_argument(
        "--magi-allow-aspect-change",
        action="store_true",
        help="accept a generation aspect that stretches the plate (probes only, never GT)",
    )
    parser.add_argument("--num-frames", type=int, default=DEFAULT_NUM_FRAMES)
    parser.add_argument("--height", type=int, default=DEFAULT_SIDE)
    parser.add_argument("--width", type=int, default=DEFAULT_SIDE)
    parser.add_argument("--seed", type=int, default=20260827)
    parser.add_argument("--device", default="cuda:0")
    parser.add_argument(
        "--plan-only", action="store_true", help="print the chunk plan and exit (no model)"
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Generate one probe clip and write ``gen_report.json`` beside it.

    Args:
        argv: Arguments (defaults to ``sys.argv[1:]``).

    Returns:
        Exit code: 0 when a clip was written.
    """
    import traceback

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args(argv)
    prompt = args.prompt
    if prompt is None and args.caption is not None:
        prompt = args.caption.read_text().strip()
    if not prompt:
        raise SystemExit("give --prompt or --caption")

    plan = plan_chunks(args.num_frames)
    logger.info("chunk plan: %s", json.dumps(plan.to_dict()))
    if args.plan_only:
        return 0

    args.out.mkdir(parents=True, exist_ok=True)
    backend = MagiBackend.from_args(args)
    report = ProbeReport(
        status="failed",
        plate=str(args.plate),
        prompt=prompt,
        seed=args.seed,
        num_frames=args.num_frames,
        height=args.height,
        width=args.width,
        fps=args.magi_fps,
    )
    try:
        frames = backend.generate(
            plate_png=args.plate,
            prefix_frames=None,
            prompt=prompt,
            negative_prompt="",
            seed=args.seed,
            num_frames=args.num_frames,
            height=args.height,
            width=args.width,
            out_dir=args.out,
        )
        stats = backend.last_stats()
        # Keep the mp4 upstream wrote rather than re-encoding the decoded frames: the raw
        # file IS the artefact, and a second libx264 pass would only add loss.
        candidate = args.out / f"candidate_{args.magi_fps}fps.mp4"
        shutil.copyfile(stats.extra["raw_video"], candidate)
        frames[0].save(args.out / "image_condition.png")
        report.status = "generated"
        report.output = str(candidate)
        report.stats = stats.to_dict()
        logger.info(
            "MAGI probe OK: %d frames -> %s (%.0fs, peak VRAM %s GB)",
            len(frames),
            candidate,
            stats.elapsed_s,
            stats.peak_vram_gb,
        )
    except Exception as exc:  # noqa: BLE001 -- a probe reports its failure, it does not hide it
        report.error = "".join(traceback.format_exception(exc)).strip()[-4000:]
        logger.error("MAGI probe FAILED: %s", exc)
    report.provenance = backend.provenance()
    (args.out / "gen_report.json").write_text(json.dumps(report.to_dict(), indent=2))
    return 0 if report.status == "generated" else 1


if __name__ == "__main__":
    sys.exit(main())
