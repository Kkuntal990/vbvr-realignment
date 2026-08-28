"""Goal Force on Wan2.2-I2V-A14B, behind the :class:`~backends.base.Backend` seam.

Goal Force (brown-palm/goal-force, MIT) is a physics-impulse ControlNet on the high-noise
expert of Wan2.2-I2V-A14B.  It takes one 832x480 image, a 3-channel "control signal video"
(a moving gaussian blob encoding where a force is applied, in which direction and how hard)
and a caption, and simulates the outcome from its own prior.

**This file is a move, not a rewrite.**  Every constant, path, flag and call below came out
of ``run_ccnf_smoke.py`` unchanged so the arm currently running on the cluster keeps
producing byte-identical clips; the runner now reaches them through
:class:`GoalForceBackend` instead of module-level functions.  The one structural change is
the one the decision doc asked for: **the force CSV is this backend's private input**, so
``ControlSignalDataset_Balls``, the CSV schema and the control-blob arithmetic live here
and no caller needs to know they exist.

Facts about the vendored code that shape this file (all read from the source, not the
README):

1. ``ControlSignalDataset_Balls`` reads ``coordy`` from the BOTTOM and angles CCW from +x
   with y UP.  Its validation path leaves ``min_force=0/max_force=1`` unless overridden;
   the reference inference script overrides to 30/400 and mass 1/4, and so do we.
2. Passing ``controlnet=False`` to ``pipe()`` is NOT enough to switch the ControlNet off:
   ``model_fn_wan_video`` decides ``use_controlnet = controlnet is not None`` and the
   module is handed in through ``pipe.in_iteration_models`` regardless of the flag, and
   ``WanVideoUnit_ControlVideoEmbedder`` calls ``rearrange(None, ...)`` when no control
   video is given.  :func:`controlnet_disabled` removes the module from the in-iteration
   set for the NO-CAUSE arm and :func:`guard_control_unit` makes the embedder a no-op.
3. ``unified_dataset.py`` imports ``controlnet_aux`` at module level for a Canny detector
   this route never uses; the job strips that package, so :func:`shim_optional_modules`
   provides an import-only stand-in.  Same for ``wandb``.
4. Every ``ModelConfig`` is built with ``path=`` so ``download_if_necessary`` returns at
   once -- a runtime ModelScope pull is the ~1.5 MB/s path that deadlocks on its cache lock.
5. ``num_frames`` must be 4k+1.  81 is, and the output frame count is verified, not assumed.
6. ``WanVideoPipeline.__call__`` takes ``end_image: Optional[Image.Image] = None`` and
   ``WanVideoUnit_ImageEmbedder.process`` acts on it: it builds
   ``vae_input = concat([image, zeros(num_frames - 2), end_image])`` and sets
   ``msk[:, -1:] = 1``, marking the LAST frame as conditioned.  It additionally
   concatenates ``image_encoder.encode_image([end_image])`` onto ``clip_context`` **only
   if** ``pipe.dit.has_image_pos_emb``.  **The code path existing is not proof the
   checkpoint is competent at it** -- Wan2.1 shipped a separate FLF2V checkpoint for
   first-last-frame conditioning -- so :func:`read_has_image_pos_emb` is read off the
   built pipeline and recorded per clip, and a clip that ignores the answer frame is the
   measured answer, not a bug to hide.
"""

from __future__ import annotations

import csv
import importlib.machinery
import importlib.util
import inspect
import logging
import math
import os
import subprocess
import sys
import time
import types
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Iterator, Sequence

import numpy as np

if __package__:
    from .base import (
        Backend,
        BackendSpec,
        GenerationStats,
        require_end_image_support,
        require_multiple,
    )
else:  # run as a file: python scripts/natural_alt/backends/goalforce.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from backends.base import (  # noqa: E402
        Backend,
        BackendSpec,
        GenerationStats,
        require_end_image_support,
        require_multiple,
    )

if TYPE_CHECKING:  # pragma: no cover - typing only
    from PIL.Image import Image

logger = logging.getLogger(__name__)

# Goal Force hard-codes its geometry: 832x480, 81 frames, saved at 15 fps.
NUM_FRAMES = 81
FPS = 15
HEIGHT = 480
WIDTH = 832
CONTROLNET_NUM_LAYERS = 10
DEFAULT_STEPS = 50
DEFAULT_CFG = 5.0
DEFAULT_VRAM_RESERVE_GB = 16.0
MIN_PARAM_VRAM_GB = 2.0
SIZE_MULTIPLE = 16

# The training-time normalisation the reference inference script hard-codes.  Left at the
# validation defaults (0/1) a magnitude of 250 would be off the scale by 250x.
FORCE_MIN = 30.0
FORCE_MAX = 400.0
MASS_MIN = 1.0
MASS_MAX = 4.0

# The Wan default negative prompt, verbatim from inference_goal_force.py.
WAN_NEGATIVE_PROMPT = (
    "色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，整体发灰，最差质量，"
    "低质量，JPEG压缩残留，丑陋的，残缺的，多余的手指，画得不好的手部，画得不好的脸部，畸形的，"
    "毁容的，形态畸形的肢体，手指融合，静止不动的画面，杂乱的背景，三条腿，背景人很多，倒着走"
)

# Modules the vendored code imports at module level but this route never exercises.
OPTIONAL_MODULES: tuple[str, ...] = ("controlnet_aux", "wandb")

# The Goal Force CSV schema.  Private to this backend by design -- see the module docstring.
CSV_COLUMNS: tuple[str, ...] = (
    "image",
    "projectile_force_angle",
    "projectile_force_magnitude",
    "projectile_coordx",
    "projectile_coordy",
    "projectile_mass",
    "target_indirect_force_angle",
    "target_indirect_force_magnitude",
    "target_coordx",
    "target_coordy",
    "target_mass",
    "width",
    "height",
    "caption",
)

SPEC = BackendSpec(
    name="goalforce",
    family="wan2.2",
    model_id="Wan2.2-I2V-A14B + goal-force ControlNet (step-3000)",
    licence="Apache-2.0 (base) + MIT (ControlNet)",
    native_fps=FPS,
    size_multiple=SIZE_MULTIPLE,
    frame_quantum=4,
    max_prefix_frames=0,
    supports_end_image=True,
    notes=(
        "Wan-lineage: this is the CONTROL arm of the two-family GT comparison, not the "
        "shipped arm. Trained at 832x480 x 81 frames; frame counts must be 4k+1 (the "
        "quantum applies to everything after the anchor frame). The ControlNet consumes a "
        "force CSV that is private to this backend. It accepts a terminal-frame "
        "condition (end_image); whether the checkpoint USES it is recorded per clip as "
        "has_image_pos_emb, not assumed."
    ),
)


# --------------------------------------------------------------------------------------
# Pure helpers (unit-tested; no torch)
# --------------------------------------------------------------------------------------


def shim_optional_modules(names: Sequence[str] = OPTIONAL_MODULES) -> list[str]:
    """Install import-only stand-ins for optional modules that are not installed.

    ``unified_dataset.py`` does ``from controlnet_aux import CannyDetector`` at import and
    ``utils.py`` imports ``wandb``; neither is used on the goal-force inference path.  A
    module that IS installed is never shadowed.

    Args:
        names: Module names to check.

    Returns:
        The names that were shimmed, in order.
    """
    shimmed: list[str] = []
    for name in names:
        if name in sys.modules or importlib.util.find_spec(name) is not None:
            continue
        module = types.ModuleType(name)
        module.__doc__ = f"think-gen import-only shim for {name}; not functional."
        # A bare ModuleType has ``__spec__ = None``, and ``importlib.util.find_spec(name)``
        # raises ``ValueError: <name>.__spec__ is None`` for a module already in
        # ``sys.modules`` -- which is exactly what ``transformers`` does for ``wandb`` at
        # import time (measured 2026-08-26: killed the first smoke pod on an A10).
        module.__spec__ = importlib.machinery.ModuleSpec(name, None)

        class _Unavailable:
            def __init__(self, *args: Any, **kwargs: Any) -> None:
                raise RuntimeError(f"{name} is shimmed by the goalforce backend; not installed")

        if name == "controlnet_aux":
            module.CannyDetector = _Unavailable  # type: ignore[attr-defined]
        sys.modules[name] = module
        shimmed.append(name)
    return shimmed


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    """Read a Goal Force CSV with the csv module (captions may contain commas/newlines).

    Args:
        path: CSV path.

    Returns:
        Rows as string dicts.

    Raises:
        ValueError: If the header is missing a schema column or the file has no rows.
    """
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        header = reader.fieldnames or []
        rows = list(reader)
    missing = [column for column in CSV_COLUMNS if column not in header]
    if missing:
        raise ValueError(f"{path}: missing Goal Force columns {missing}")
    if not rows:
        raise ValueError(f"{path}: no rows")
    return rows


def write_csv_rows(rows: Sequence[dict[str, str]], path: Path) -> None:
    """Write rows in the Goal Force schema (schema columns only, schema order).

    Args:
        rows: Row dicts; extra keys are dropped.
        path: Destination.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(CSV_COLUMNS), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def expected_blob_path(
    row: dict[str, Any],
    force_min: float = FORCE_MIN,
    force_max: float = FORCE_MAX,
    width: int = WIDTH,
    height: int = HEIGHT,
) -> dict[str, Any]:
    """Mirror the dataset's direct-force blob trajectory in image coordinates (y down).

    This is the same arithmetic as ``ControlSignalDataset_Balls._generate_control_video``
    step 2, kept here so the convention table can state what the model was SHOWN without
    re-decoding the control video: ``coordy`` is measured from the bottom and the angle is
    CCW from +x with y up, so angle 90 moves the blob UP the screen.

    Args:
        row: A CSV row (strings or numbers).
        force_min: Lower end of the magnitude normalisation.
        force_max: Upper end of the magnitude normalisation.
        width: Control-signal width.
        height: Control-signal height.

    Returns:
        Start/end pixel, displacement and screen-space direction of the blob.
    """
    force = float(row["projectile_force_magnitude"])
    angle = float(row["projectile_force_angle"])
    x_start = float(row["projectile_coordx"]) / float(row["width"]) * width
    y_start = (1.0 - float(row["projectile_coordy"]) / float(row["height"])) * height
    if force <= -1.0:
        return {"direct_force": False, "start_xy": [x_start, y_start]}
    percent = (force - force_min) / (force_max - force_min)
    displacement = width / 8 + (width / 2 - width / 8) * percent
    x_end = x_start + displacement * math.cos(math.radians(angle))
    y_end = y_start - displacement * math.sin(math.radians(angle))
    return {
        "direct_force": True,
        "angle_deg": angle,
        "magnitude": force,
        "force_percent": percent,
        "displacement_px": displacement,
        "start_xy": [x_start, y_start],
        "end_xy": [x_end, y_end],
        "screen_dx": x_end - x_start,
        "screen_dy": y_end - y_start,
    }


def frame_contract(num_frames: int) -> int:
    """Return ``num_frames`` if it satisfies the Wan ``4k+1`` contract.

    Args:
        num_frames: Requested frame count.

    Returns:
        The same count.

    Raises:
        ValueError: If the count is not congruent to 1 mod 4.
    """
    if num_frames < 5 or (num_frames - 1) % 4:
        raise ValueError(f"num_frames must be 4k+1 (>= 5); got {num_frames}")
    return num_frames


def expected_weight_paths(model_root: Path) -> list[Path]:
    """List every Wan2.2-I2V-A14B file the pipeline needs, in load order.

    Args:
        model_root: ``/outputs/models/Wan2.2-I2V-A14B``.

    Returns:
        12 DiT shards (high then low), the umT5 encoder and the VAE.
    """
    shard = "diffusion_pytorch_model-{index:05d}-of-00006.safetensors"
    high = [model_root / "high_noise_model" / shard.format(index=i) for i in range(1, 7)]
    low = [model_root / "low_noise_model" / shard.format(index=i) for i in range(1, 7)]
    return (
        high + low + [model_root / "models_t5_umt5-xxl-enc-bf16.pth", model_root / "Wan2.1_VAE.pth"]
    )


def goal_force_commit(directory: Path) -> str:
    """Return the goal-force checkout's commit, from git or the staged COMMIT file.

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


def checkpoint_sha256(ckpt: Path) -> str | None:
    """Read the sha256 the staging job wrote next to the checkpoint.

    Hashing 7.55 GB from cephfs on every clip is not worth it; the staging job records the
    digest once as ``<stem>.sha256`` (``sha256sum`` format).

    Args:
        ckpt: Checkpoint path.

    Returns:
        The hex digest, or None when no sidecar exists.
    """
    sidecar = ckpt.with_suffix(".sha256")
    if not sidecar.is_file():
        return None
    text = sidecar.read_text().strip()
    return text.split()[0] if text else None


def vram_limit_gb(total_gb: float, reserve_gb: float) -> float:
    """Return the parameter budget (GB) handed to DiffSynth's VRAM manager.

    The vendored ``enable_vram_management()`` default keeps only ``vram_buffer=0.5`` GB
    free and fills the rest of the card with parameters, which OOMs at 832x480x81
    (measured 2026-08-26 on an L40: 533 MiB free when attention asked for 864 MiB).
    Parameters above the budget stream from host RAM; the reserve stays free for
    activations.

    Args:
        total_gb: Total device memory in GB.
        reserve_gb: Activation headroom to keep off the parameter budget.

    Returns:
        The budget, never below :data:`MIN_PARAM_VRAM_GB`.
    """
    return max(MIN_PARAM_VRAM_GB, total_gb - reserve_gb)


def guard_control_unit(pipe: Any) -> None:
    """Make the vendored control-video embedder a no-op when no control video is given.

    ``WanVideoUnit_ControlVideoEmbedder.process`` rearranges its input unconditionally, so
    ``control_signal_video=None`` (the NO-CAUSE arm) raises inside ``einops``.  The unit is
    matched by class name so the vendored module is never imported here.

    Args:
        pipe: Anything with a ``units`` list.

    Raises:
        RuntimeError: If the unit is absent (upstream changed).
    """
    for unit in pipe.units:
        if type(unit).__name__ != "WanVideoUnit_ControlVideoEmbedder":
            continue
        original = unit.process

        def process(
            pipe_: Any,
            control_signal_video: Any,
            tiled: Any,
            tile_size: Any,
            tile_stride: Any,
            _original: Any = original,
        ) -> dict[str, Any]:
            if control_signal_video is None:
                return {}
            return _original(
                pipe_,
                control_signal_video,
                tiled=tiled,
                tile_size=tile_size,
                tile_stride=tile_stride,
            )

        unit.process = process
        return
    raise RuntimeError("pipeline has no WanVideoUnit_ControlVideoEmbedder; upstream changed")


@contextmanager
def controlnet_disabled(pipe: Any) -> Iterator[None]:
    """Run the denoiser without the ControlNet (the NO-CAUSE arm).

    ``pipe()`` builds ``models = {name: getattr(pipe, name) for name in
    pipe.in_iteration_models}`` and ``model_fn_wan_video`` switches the ControlNet on
    whenever that mapping carries one, so removing the names is the only honest way to
    get plain Wan2.2-I2V inference from a pipeline that has loaded the weights.

    Args:
        pipe: The WanVideoPipeline (or any object with the two tuples).
    """
    saved = (tuple(pipe.in_iteration_models), tuple(pipe.in_iteration_models_2))
    excluded = {"controlnet", "controlnet2"}
    pipe.in_iteration_models = tuple(n for n in saved[0] if n not in excluded)
    pipe.in_iteration_models_2 = tuple(n for n in saved[1] if n not in excluded)
    try:
        yield
    finally:
        pipe.in_iteration_models, pipe.in_iteration_models_2 = saved


def read_has_image_pos_emb(pipe: Any) -> bool | None:
    """Return ``pipe.dit.has_image_pos_emb``, or None when it cannot be read.

    This is THE diagnostic for endpoint conditioning on this checkpoint.  The vendored
    image embedder only folds the answer frame into ``clip_context`` when the DiT carries
    image position embeddings; without them the terminal frame reaches the model through
    the VAE mask alone.  Either way the number belongs in the clip report, because "the
    model ignored the end frame" is a result and must be attributable.

    Args:
        pipe: The built pipeline (or anything, including None).

    Returns:
        The flag as a bool, or None when there is no ``dit`` or no such attribute.
    """
    dit = getattr(pipe, "dit", None)
    value = getattr(dit, "has_image_pos_emb", None)
    return None if value is None else bool(value)


def pipeline_accepts_end_image(pipe: Any) -> bool | None:
    """Return whether ``pipe(...)`` takes an ``end_image`` keyword.

    Args:
        pipe: The built pipeline (or a stub).

    Returns:
        True / False when the signature can be read, None when it cannot -- a wrapped or
        C-implemented callable is undeterminable, and an undeterminable answer must not be
        turned into a refusal.
    """
    try:
        signature = inspect.signature(pipe.__call__ if hasattr(pipe, "__call__") else pipe)
    except (TypeError, ValueError):  # pragma: no cover - exotic callables only
        return None
    parameters = signature.parameters
    if "end_image" in parameters:
        return True
    if any(p.kind is inspect.Parameter.VAR_KEYWORD for p in parameters.values()):
        return None  # **kwargs could swallow it; not a positive answer either way
    return False


def psnr(a: np.ndarray, b: np.ndarray) -> float:
    """Peak signal-to-noise ratio between two uint8 images.

    Args:
        a: First image.
        b: Second image, same shape.

    Returns:
        PSNR in dB (``inf`` when identical).
    """
    mse = float(np.mean((a.astype(np.float64) - b.astype(np.float64)) ** 2))
    if mse == 0.0:
        return float("inf")
    return 10.0 * math.log10(255.0**2 / mse)


# --------------------------------------------------------------------------------------
# The vendored stack
# --------------------------------------------------------------------------------------


@dataclass
class GoalForce:
    """The vendored symbols this backend needs, imported once."""

    torch: Any
    pipeline_cls: Any
    model_config_cls: Any
    dataset_cls: Any
    save_video: Any
    diffsynth_file: str
    shimmed: list[str]


class CsvOnlyDataset:
    """Dry-run stand-in for ``ControlSignalDataset_Balls`` when torch is unavailable.

    Mirrors the vendored dataset's row filter (the image must exist under ``images/``)
    and item keys (``prompt``, ``video``) so a local ``--dry-run`` validates the input
    tree; it never builds a control signal.
    """

    def __init__(self, base_path: str, metadata_path: str, **_: Any) -> None:
        """Keep the rows whose image exists, as the vendored dataset does."""
        from PIL import Image

        self.base = Path(base_path)
        self.rows = [
            row
            for row in read_csv_rows(Path(metadata_path))
            if (self.base / "images" / row["image"]).is_file()
        ]
        self._image = Image

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, index: int) -> dict[str, Any]:
        row = self.rows[index]
        image = self._image.open(self.base / "images" / row["image"]).convert("RGB")
        if image.size != (WIDTH, HEIGHT):
            image = image.resize((WIDTH, HEIGHT))
        return {"prompt": row["caption"], "video": [image], "control_video": None}


def csv_only_goal_force() -> GoalForce:
    """A ``GoalForce`` with no torch: ``--dry-run`` on a machine without the stack."""
    return GoalForce(
        torch=None,
        pipeline_cls=None,
        model_config_cls=None,
        dataset_cls=CsvOnlyDataset,
        save_video=None,
        diffsynth_file="none (csv-only dry run)",
        shimmed=[],
    )


def import_goal_force(goal_force_dir: Path) -> GoalForce:
    """Import the vendored goal-force code exactly the way its inference script does.

    Args:
        goal_force_dir: Checkout (or copy) of brown-palm/goal-force.

    Returns:
        The imported symbols.

    Raises:
        RuntimeError: If ``diffsynth`` resolves outside the checkout -- i.e. an upstream
            DiffSynth-Studio is shadowing the vendored fork.
    """
    shimmed = shim_optional_modules()
    sys.path.insert(0, str(goal_force_dir))
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    import diffsynth
    import torch
    from diffsynth import save_video
    from src.goal_force.unified_dataset import ControlSignalDataset_Balls
    from src.goal_force.wan_video_new import ModelConfig, WanVideoPipeline

    diffsynth_file = str(Path(diffsynth.__file__).resolve())
    if not diffsynth_file.startswith(str(goal_force_dir.resolve())):
        raise RuntimeError(
            f"diffsynth resolved to {diffsynth_file}, outside {goal_force_dir}: an upstream "
            "DiffSynth-Studio is shadowing the vendored fork (never install it in this env)"
        )
    return GoalForce(
        torch=torch,
        pipeline_cls=WanVideoPipeline,
        model_config_cls=ModelConfig,
        dataset_cls=ControlSignalDataset_Balls,
        save_video=save_video,
        diffsynth_file=diffsynth_file,
        shimmed=shimmed,
    )


def build_dataset(gf: GoalForce, base_path: Path, csv_path: Path) -> Any:
    """Construct the validation dataset with the training-time normalisation.

    Args:
        gf: Imported symbols.
        base_path: Directory holding ``images/plate.png``.
        csv_path: Goal Force CSV.

    Returns:
        A ``ControlSignalDataset_Balls``.

    Raises:
        RuntimeError: If the dataset dropped every row (image name not under ``images/``).
    """
    dataset = gf.dataset_cls(
        base_path=str(base_path),
        metadata_path=str(csv_path),
        is_validation_dataset=True,
        num_frames=NUM_FRAMES,
        height=HEIGHT,
        width=WIDTH,
    )
    dataset.min_mass = MASS_MIN
    dataset.max_mass = MASS_MAX
    dataset.min_force = FORCE_MIN
    dataset.max_force = FORCE_MAX
    dataset.min_indirect_force = dataset.min_force
    dataset.max_indirect_force = dataset.max_force
    if len(dataset) == 0:
        raise RuntimeError(
            f"{csv_path}: no row matched an image under {base_path / 'images'} "
            "(the `image` column must name a file there)"
        )
    return dataset


def build_pipeline(
    gf: GoalForce,
    model_root: Path,
    ckpt: Path,
    device: str,
    vram_reserve_gb: float = DEFAULT_VRAM_RESERVE_GB,
) -> Any:
    """Build the Wan2.2-I2V-A14B + Goal Force pipeline from PVC files only.

    Args:
        gf: Imported symbols.
        model_root: ``/outputs/models/Wan2.2-I2V-A14B``.
        ckpt: Goal Force ControlNet checkpoint.
        device: CUDA device string.
        vram_reserve_gb: Activation headroom kept off DiffSynth's parameter budget.

    Returns:
        The pipeline with VRAM management enabled and the control unit guarded; the
        budget is recorded on it as ``ccnf_vram_limit_gb``.

    Raises:
        FileNotFoundError: If any weight file is missing.
    """
    paths = expected_weight_paths(model_root)
    missing = [str(p) for p in paths if not p.is_file()]
    if missing:
        raise FileNotFoundError(f"missing Wan2.2-I2V-A14B files: {missing}")
    if not ckpt.is_file():
        raise FileNotFoundError(f"missing Goal Force checkpoint {ckpt}")
    tokenizer = model_root / "google" / "umt5-xxl"
    if not tokenizer.is_dir():
        raise FileNotFoundError(f"missing tokenizer dir {tokenizer}")

    ModelConfig = gf.model_config_cls
    torch = gf.torch
    started = time.time()
    pipe = gf.pipeline_cls.from_pretrained(
        torch_dtype=torch.bfloat16,
        device=device,
        tokenizer_config=ModelConfig(path=str(tokenizer)),
        model_configs=[
            ModelConfig(path=[str(p) for p in paths[0:6]], offload_device="cpu"),
            ModelConfig(path=[str(p) for p in paths[6:12]], offload_device="cpu"),
            ModelConfig(path=str(paths[12]), offload_device="cpu"),
            ModelConfig(path=str(paths[13]), offload_device="cpu"),
        ],
        controlnet=True,
        controlnet_num_layers=CONTROLNET_NUM_LAYERS,
    )
    pipe.load_controlnet_weights(pipe.controlnet, str(ckpt), torch_dtype=torch.bfloat16)
    total_gb = torch.cuda.get_device_properties(torch.device(device)).total_memory / 1024**3
    limit = vram_limit_gb(total_gb, vram_reserve_gb)
    pipe.enable_vram_management(vram_limit=limit)
    pipe.ccnf_vram_limit_gb = limit
    guard_control_unit(pipe)
    logger.info(
        "pipeline built in %.0fs (controlnet layers=%d; device %.1f GB, param budget %.1f GB, "
        "reserve %.1f GB)",
        time.time() - started,
        CONTROLNET_NUM_LAYERS,
        total_gb,
        limit,
        vram_reserve_gb,
    )
    return pipe


def generate_clip(
    gf: GoalForce,
    pipe: Any,
    item: dict[str, Any],
    seed: int,
    use_controlnet: bool,
    negative_prompt: str,
    steps: int,
    cfg: float,
    device: str,
    num_frames: int = NUM_FRAMES,
    height: int = HEIGHT,
    width: int = WIDTH,
    end_image: Any = None,
) -> tuple[list[Any], float, float]:
    """Run one ``pipe()`` call.

    Args:
        gf: Imported symbols.
        pipe: Built pipeline.
        item: One dataset item (``video``, ``prompt``, ``control_video``).
        seed: Sampling seed.
        use_controlnet: False for the NO-CAUSE arm.
        negative_prompt: Negative prompt.
        steps: Sampling steps.
        cfg: Guidance scale.
        device: CUDA device.
        num_frames: Frames to generate (4k+1).
        height: Generation height.
        width: Generation width.
        end_image: The answer frame, or None.  The keyword is added to the call ONLY when
            it is not None, so a first-frame-only clip is byte-identical to what the
            pre-endpoint runner produced.

    Returns:
        ``(frames, elapsed_seconds, peak_vram_gb)``.

    Raises:
        ValueError: If an ``end_image`` was given and ``pipe`` demonstrably has no such
            keyword -- dropping it would file a first-frame-only clip under the endpoint
            arm.
    """
    torch = gf.torch
    image = item["video"][0].convert("RGB")
    common = dict(
        prompt=item["prompt"],
        negative_prompt=negative_prompt,
        input_image=image,
        num_frames=frame_contract(num_frames),
        height=height,
        width=width,
        seed=seed,
        tiled=True,
        cfg_scale=cfg,
        num_inference_steps=steps,
    )
    if end_image is not None:
        if pipeline_accepts_end_image(pipe) is False:
            raise ValueError(
                "the vendored WanVideoPipeline takes no end_image keyword; this checkout "
                "predates first-last-frame conditioning and the answer frame would be "
                "silently dropped"
            )
        common["end_image"] = end_image
        logger.info(
            "endpoint conditioning ON: end_image %dx%d, has_image_pos_emb=%s",
            end_image.size[0],
            end_image.size[1],
            read_has_image_pos_emb(pipe),
        )
    torch.cuda.reset_peak_memory_stats()
    started = time.time()
    if use_controlnet:
        frames = pipe(
            controlnet=True, control_signal_video=item["control_video"].to(device), **common
        )
    else:
        with controlnet_disabled(pipe):
            frames = pipe(controlnet=False, control_signal_video=None, **common)
    elapsed = time.time() - started
    peak = torch.cuda.max_memory_allocated() / 2**30
    return frames, elapsed, peak


def save_control_signal(gf: GoalForce, control_video: Any, path: Path) -> None:
    """Save the 3-channel control signal as the reference script does.

    Args:
        gf: Imported symbols.
        control_video: ``(F, H, W, 3)`` bf16 tensor in [0, 1].
        path: Destination mp4.
    """
    array = (control_video.to(gf.torch.float32).numpy() * 255.0).astype(np.uint8)
    gf.save_video(array, str(path), fps=FPS, quality=5)


def vae_roundtrip(gf: GoalForce, pipe: Any, plate: Path, out_dir: Path) -> dict[str, Any]:
    """Encode/decode the fitted plate through the Wan VAE (the G1 anchor ceiling).

    Args:
        gf: Imported symbols.
        pipe: Built pipeline.
        plate: The 832x480 plate.
        out_dir: Where to write ``vae_roundtrip.png``.

    Returns:
        Paths and the PSNR between plate and round-trip.
    """
    from PIL import Image

    torch = gf.torch
    image = Image.open(plate).convert("RGB")
    array = np.asarray(image).astype(np.float32) / 127.5 - 1.0
    video = torch.from_numpy(array).permute(2, 0, 1)[None, :, None]  # (1, 3, 1, H, W)
    pipe.load_models_to_device(["vae"])
    latents = pipe.vae.encode(
        video.to(dtype=pipe.torch_dtype, device=pipe.device),
        device=pipe.device,
        tiled=True,
        tile_size=(30, 52),
        tile_stride=(15, 26),
    ).to(dtype=pipe.torch_dtype, device=pipe.device)
    decoded = pipe.vae.decode(
        latents, device=pipe.device, tiled=True, tile_size=(30, 52), tile_stride=(15, 26)
    )
    frames = pipe.vae_output_to_video(decoded)
    pipe.load_models_to_device([])
    out_path = out_dir / "vae_roundtrip.png"
    frames[0].save(out_path)
    return {
        "plate": str(plate),
        "roundtrip": str(out_path),
        "psnr_db": psnr(np.asarray(image), np.asarray(frames[0].convert("RGB"))),
    }


# --------------------------------------------------------------------------------------
# The backend
# --------------------------------------------------------------------------------------


class GoalForceBackend(Backend):
    """Wan2.2-I2V-A14B + Goal Force behind the shared generator seam.

    The model is built on first use, so constructing this is free and safe on a laptop:
    ``--dry-run`` reaches exactly the same code path a pod does, minus ``pipe()``.
    """

    def __init__(
        self,
        goal_force_dir: Path,
        model_root: Path,
        ckpt: Path,
        device: str = "cuda:0",
        vram_reserve_gb: float = DEFAULT_VRAM_RESERVE_GB,
        steps: int = DEFAULT_STEPS,
        cfg: float = DEFAULT_CFG,
        allow_csv_only: bool = False,
        torch_fallback: int = 0,
        import_fn: Callable[[Path], GoalForce] | None = None,
    ) -> None:
        """Record paths and settings; import and build nothing.

        Args:
            goal_force_dir: Checkout (or copy) of brown-palm/goal-force.
            model_root: ``/outputs/models/Wan2.2-I2V-A14B``.
            ckpt: Goal Force ControlNet checkpoint.
            device: Requested CUDA device; downgraded to ``cpu`` when CUDA is absent.
            vram_reserve_gb: Activation headroom kept off DiffSynth's parameter budget.
            steps: Sampling steps.
            cfg: Guidance scale.
            allow_csv_only: Fall back to :class:`CsvOnlyDataset` when the vendored stack
                cannot be imported (dry runs on a machine without torch).
            torch_fallback: 1 when the job installed torch 2.5.1 to import diffsynth.
            import_fn: How to import the vendored stack; defaults to
                :func:`import_goal_force`.  Injectable so a caller can supply a stub
                without a GPU or a checkout -- the dry-run tests do exactly that.
        """
        self.import_fn = import_fn or import_goal_force
        self.goal_force_dir = Path(goal_force_dir)
        self.model_root = Path(model_root)
        self.ckpt = Path(ckpt)
        self.requested_device = device
        self.vram_reserve_gb = float(vram_reserve_gb)
        self.steps = int(steps)
        self.cfg = float(cfg)
        self.allow_csv_only = bool(allow_csv_only)
        self.torch_fallback = int(torch_fallback)
        self._gf: GoalForce | None = None
        self._pipe: Any = None
        self._last_stats: GenerationStats | None = None

    @classmethod
    def from_args(
        cls, args: Any, import_fn: Callable[[Path], GoalForce] | None = None
    ) -> "GoalForceBackend":
        """Build from a parsed CLI namespace.

        Args:
            args: Namespace with ``goal_force``, ``model_root``, ``ckpt`` and optionally
                ``device``, ``vram_reserve_gb``, ``steps``, ``cfg``, ``dry_run``,
                ``torch_fallback``.
            import_fn: Override for the vendored import; see :meth:`__init__`.

        Returns:
            The backend.
        """
        return cls(
            goal_force_dir=Path(getattr(args, "goal_force", "/outputs/tools/goal-force")),
            model_root=Path(getattr(args, "model_root", "/outputs/models/Wan2.2-I2V-A14B")),
            ckpt=Path(getattr(args, "ckpt", "/outputs/models/goal-force/step-3000.safetensors")),
            device=str(getattr(args, "device", "cuda:0")),
            vram_reserve_gb=float(getattr(args, "vram_reserve_gb", DEFAULT_VRAM_RESERVE_GB)),
            steps=int(getattr(args, "steps", DEFAULT_STEPS)),
            cfg=float(getattr(args, "cfg", DEFAULT_CFG)),
            allow_csv_only=bool(getattr(args, "allow_csv_only", getattr(args, "dry_run", False))),
            torch_fallback=int(getattr(args, "torch_fallback", 0)),
            import_fn=import_fn,
        )

    @property
    def spec(self) -> BackendSpec:
        """Return the static description of this backend."""
        return SPEC

    # ---- the vendored stack -----------------------------------------------------------

    @property
    def gf(self) -> GoalForce:
        """Return the imported vendored symbols, importing on first use.

        Raises:
            ImportError: When the stack is unavailable and ``allow_csv_only`` is False.
        """
        if self._gf is None:
            try:
                self._gf = self.import_fn(self.goal_force_dir)
            except ImportError as exc:
                if not self.allow_csv_only:
                    raise
                logger.warning("vendored stack unavailable (%s): CSV-only mode", exc)
                self._gf = csv_only_goal_force()
        return self._gf

    @property
    def torch(self) -> Any:
        """Return the imported ``torch`` module, or None in CSV-only mode."""
        return self.gf.torch

    @property
    def cuda_available(self) -> bool:
        """Whether a CUDA device is usable."""
        torch = self.gf.torch
        return bool(torch is not None and torch.cuda.is_available())

    @property
    def device(self) -> str:
        """The device the pipeline will actually use."""
        return self.requested_device if self.cuda_available else "cpu"

    @property
    def gpu_product(self) -> str:
        """Name of the CUDA device, or ``none``."""
        return self.gf.torch.cuda.get_device_name(0) if self.cuda_available else "none"

    def load(self) -> None:
        """Build the pipeline eagerly."""
        self.pipeline()

    def pipeline(self) -> Any:
        """Return the pipeline, building it on first use.

        Returns:
            The ``WanVideoPipeline``.

        Raises:
            RuntimeError: When no CUDA device is present.
        """
        if self._pipe is None:
            if not self.cuda_available:
                raise RuntimeError("no CUDA device; the Goal Force backend needs one")
            self._pipe = build_pipeline(
                self.gf, self.model_root, self.ckpt, self.device, self.vram_reserve_gb
            )
        return self._pipe

    def close(self) -> None:
        """Drop the pipeline and empty the CUDA cache."""
        self._pipe = None
        self.empty_cache()

    def empty_cache(self) -> None:
        """Release cached CUDA blocks, when there is a CUDA device."""
        if self.cuda_available:
            self.gf.torch.cuda.empty_cache()

    # ---- this backend's private input: the force CSV ----------------------------------

    def dataset(self, base_path: Path, csv_path: Path) -> Any:
        """Build the control-signal dataset for one arm's force CSV.

        The CSV is this backend's private input: it encodes where the impulse is applied,
        in which direction and how hard, and no other family has an equivalent.

        Args:
            base_path: The item's input dir (holds ``images/plate.png``).
            csv_path: The arm's Goal Force CSV.

        Returns:
            A ``ControlSignalDataset_Balls`` (or :class:`CsvOnlyDataset` in CSV-only mode).
        """
        return build_dataset(self.gf, Path(base_path), Path(csv_path))

    def plate_item(self, plate_png: Path, prompt: str) -> dict[str, Any]:
        """Return a control-free dataset item from a plate, mirroring the vendored loader.

        This is the family-agnostic entry -- what a caller gets when it passes only the
        protocol arguments and no force CSV.  It is the NO-CAUSE conditioning: plain
        Wan2.2-I2V from one frame.

        Args:
            plate_png: The plate.
            prompt: Positive caption.

        Returns:
            An item with ``video``, ``prompt`` and a ``control_video`` of None.
        """
        from PIL import Image

        image = Image.open(plate_png).convert("RGB")
        if image.size != (WIDTH, HEIGHT):
            image = image.resize((WIDTH, HEIGHT))
        return {"prompt": prompt, "video": [image], "control_video": None}

    def save_video(self, frames: Sequence[Any], path: Path, fps: int = FPS) -> None:
        """Write frames to an mp4 with the vendored writer.

        Args:
            frames: PIL images (or an ndarray, as the control signal is).
            path: Destination mp4.
            fps: Frame rate.
        """
        self.gf.save_video(list(frames), str(path), fps=fps, quality=5)

    def save_control_signal(self, control_video: Any, path: Path) -> None:
        """Write the 3-channel control signal as the reference script does.

        Args:
            control_video: ``(F, H, W, 3)`` bf16 tensor in [0, 1].
            path: Destination mp4.
        """
        save_control_signal(self.gf, control_video, Path(path))

    def vae_roundtrip(self, plate: Path, out_dir: Path) -> dict[str, Any]:
        """Encode/decode the plate through the Wan VAE (the G1 anchor ceiling).

        Args:
            plate: The 832x480 plate.
            out_dir: Where to write ``vae_roundtrip.png``.

        Returns:
            Paths and PSNR.
        """
        return vae_roundtrip(self.gf, self.pipeline(), Path(plate), Path(out_dir))

    # ---- the seam ---------------------------------------------------------------------

    def generate(
        self,
        plate_png: Path,
        prefix_frames: Sequence["Image"] | None,
        prompt: str,
        negative_prompt: str,
        seed: int,
        num_frames: int = NUM_FRAMES,
        height: int = HEIGHT,
        width: int = WIDTH,
        end_image: "Image | None" = None,
        **options: Any,
    ) -> list["Image"]:
        """Generate one clip; see :meth:`backends.base.Backend.generate`.

        Args:
            plate_png: The plate.  Ignored when ``item`` is supplied, because the vendored
                dataset has already loaded and fitted it.
            prefix_frames: Must be None -- Goal Force conditions on ONE frame.
            prompt: Positive caption.
            negative_prompt: Negative caption.
            seed: Sampling seed.
            num_frames: Frames to generate; must satisfy Wan's ``4k+1`` contract.
            height: Generation height (multiple of 16).
            width: Generation width (multiple of 16).
            end_image: The ANSWER FRAME, pinned as the clip's last frame, or None.  It is
                converted to RGB and resized to the generation geometry when it does not
                already match, with a warning -- a silently rescaled answer frame is a
                moved answer.
            **options: ``item`` -- a prepared dataset item carrying the control signal;
                ``use_controlnet`` -- False for the NO-CAUSE and ENDPOINT arms.

        Returns:
            ``num_frames`` PIL images.

        Raises:
            TypeError: On an unrecognised option.
            ValueError: On a prefix, a bad frame count or a bad size.
        """
        item = options.pop("item", None)
        use_controlnet = bool(options.pop("use_controlnet", True))
        if options:
            raise TypeError(f"{self.name}: unknown option(s) {sorted(options)}")
        require_end_image_support(self.name, self.spec.supports_end_image, end_image)
        if prefix_frames:
            raise ValueError(
                f"{self.name}: Goal Force conditions on ONE frame (max_prefix_frames=0); "
                "use a family that accepts a motion prefix"
            )
        frame_contract(num_frames)
        require_multiple(height, SIZE_MULTIPLE, "height", self.name)
        require_multiple(width, SIZE_MULTIPLE, "width", self.name)
        if (height, width) != (HEIGHT, WIDTH):
            logger.warning(
                "%s: generating at %dx%d, but the ControlNet was trained at %dx%d -- the "
                "control signal is built at the trained geometry and will not align",
                self.name,
                width,
                height,
                WIDTH,
                HEIGHT,
            )
        if end_image is not None:
            end_image = end_image.convert("RGB")
            if end_image.size != (width, height):
                logger.warning(
                    "%s: answer frame is %dx%d, generating at %dx%d -- resizing",
                    self.name,
                    end_image.size[0],
                    end_image.size[1],
                    width,
                    height,
                )
                end_image = end_image.resize((width, height))
        if item is None:
            item = self.plate_item(Path(plate_png), prompt)
        if use_controlnet and item.get("control_video") is None:
            raise ValueError(
                f"{self.name}: use_controlnet=True but the item carries no control video; "
                "pass item= from dataset() or set use_controlnet=False"
            )
        frames, elapsed, peak = generate_clip(
            self.gf,
            self.pipeline(),
            {**item, "prompt": prompt},
            seed,
            use_controlnet,
            negative_prompt,
            self.steps,
            self.cfg,
            self.device,
            num_frames=num_frames,
            height=height,
            width=width,
            end_image=end_image,
        )
        self._last_stats = GenerationStats(
            elapsed_s=elapsed,
            peak_vram_gb=peak,
            frames_generated=len(frames),
            frames_returned=len(frames),
            frames_trimmed=0,
            extra={
                "controlnet": use_controlnet,
                "end_image": end_image is not None,
                "has_image_pos_emb": read_has_image_pos_emb(self._pipe),
                "vram_limit_gb": getattr(self._pipe, "ccnf_vram_limit_gb", None),
                "steps": self.steps,
                "cfg_scale": self.cfg,
            },
        )
        return frames

    def provenance(self) -> dict[str, Any]:
        """Return what produced the clip: checkout, checkpoint, torch, device.

        Returns:
            A JSON-serialisable mapping.
        """
        torch = self._gf.torch if self._gf is not None else None
        provenance = self.base_provenance()
        provenance.update(
            {
                "goal_force_commit": goal_force_commit(self.goal_force_dir),
                "ckpt": str(self.ckpt),
                "ckpt_sha256": checkpoint_sha256(self.ckpt),
                "model_root": str(self.model_root),
                "controlnet_num_layers": CONTROLNET_NUM_LAYERS,
                "num_inference_steps": self.steps,
                "cfg_scale": self.cfg,
                "vram_reserve_gb": self.vram_reserve_gb,
                "torch_version": torch.__version__ if torch is not None else "none",
                "torch_fallback": self.torch_fallback,
                "gpu_product": self.gpu_product if self._gf is not None else "unknown",
                "diffsynth_file": self._gf.diffsynth_file if self._gf is not None else "unknown",
                "shimmed": list(self._gf.shimmed) if self._gf is not None else [],
            }
        )
        return provenance
