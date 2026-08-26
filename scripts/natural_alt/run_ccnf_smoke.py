#!/usr/bin/env python3
"""Generate the CCNF+ smoke clips: Goal Force impulses on Wan2.2-I2V-A14B.

Goal Force (brown-palm/goal-force, MIT) is a physics-impulse ControlNet on the high-noise
expert of Wan2.2-I2V-A14B.  It takes one 832x480 image, a 3-channel "control signal
video" (a moving gaussian blob encoding where the force is applied, in which direction and
how hard) and a caption, and simulates the outcome from its own prior.  This runner feeds
it the accepted natural plate of a VBVR bench item and a CAUSE derived from the abstract
twin's latent state, then leaves the outcome to the model.  Nothing of our motion, pixels
or masks enters the generator; answer preservation is decided downstream by ``gate_ccnf``.

Three arms per item, in this order so a partial run is still useful:

* ``cause``   -- the true impulse, 8 seeds;
* ``wrong``   -- a counterfactual impulse on the same plate, 4 seeds;
* ``nocause`` -- the ControlNet removed from the denoiser, 4 seeds (plain Wan2.2 I2V).

Facts about the vendored code that shape this file (all read from the source, not the
README):

1. ``ControlSignalDataset_Balls`` reads ``coordy`` from the BOTTOM and angles CCW from +x
   with y UP.  Its validation path leaves ``min_force=0/max_force=1`` unless overridden;
   the reference inference script overrides to 30/400 and mass 1/4, and so do we.
2. Passing ``controlnet=False`` to ``pipe()`` is NOT enough to switch the ControlNet off:
   ``model_fn_wan_video`` decides ``use_controlnet = controlnet is not None`` and the
   module is handed in through ``pipe.in_iteration_models`` regardless of the flag, and
   ``WanVideoUnit_ControlVideoEmbedder`` calls ``rearrange(None, ...)`` when no control
   video is given.  ``controlnet_disabled`` removes the module from the in-iteration set
   for the NO-CAUSE arm and ``guard_control_unit`` makes the embedder a no-op on ``None``.
3. ``unified_dataset.py`` imports ``controlnet_aux`` at module level for a Canny detector
   this route never uses; the job strips that package (it drags in timm/opencv pins), so
   ``shim_optional_modules`` provides an import-only stand-in.  Same for ``wandb``.
4. Every ``ModelConfig`` is built with ``path=`` so ``download_if_necessary`` returns at
   once -- a runtime ModelScope pull is the ~1.5 MB/s path that deadlocks on its cache lock.
5. ``num_frames`` must be 4k+1.  81 is, and the output frame count is verified, not assumed.

Example (one family, all arms, resumable):
    python scripts/natural_alt/run_ccnf_smoke.py --index 0 \
        --out /outputs/natural-alt/runs/smoke-v1

Force-convention calibration on the O-15 billiards plate (6 clips + a VAE round-trip):
    python scripts/natural_alt/run_ccnf_smoke.py --calibrate --index 3 \
        --out /outputs/natural-alt/runs/calib-v1
"""

from __future__ import annotations

import argparse
import csv
import importlib.machinery
import importlib.util
import json
import logging
import math
import os
import subprocess
import sys
import time
import traceback
import types
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Sequence

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# The four smoke items, in --index order.  O-17 is excluded from this route by construction
# (its mixed colour is not physical) and must never be appended here.
FAMILIES: tuple[str, ...] = ("O-24", "O-32", "G-21", "O-15")
ARMS: tuple[str, ...] = ("cause", "wrong", "nocause")
ARM_CSV: dict[str, str] = {"cause": "cause.csv", "wrong": "wrong.csv", "nocause": "nocause.csv"}
CALIBRATION_FAMILY = "O-15"

# Goal Force hard-codes its geometry: 832x480, 81 frames, saved at 15 fps.
NUM_FRAMES = 81
FPS = 15
HEIGHT = 480
WIDTH = 832
CONTROLNET_NUM_LAYERS = 10
DEFAULT_STEPS = 50
DEFAULT_VRAM_RESERVE_GB = 16.0
MIN_PARAM_VRAM_GB = 2.0
MAX_CONSECUTIVE_OOM = 2

DEFAULT_CFG = 5.0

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

# Force-convention calibration (route spec step 4): three angles at one magnitude, three
# magnitudes at the item's own cause angle.  Frozen after the first run; never re-tuned.
CALIBRATION_ANGLES: tuple[float, ...] = (0.0, 90.0, 180.0)
CALIBRATION_ANGLE_MAGNITUDE = 250.0
CALIBRATION_MAGNITUDES: tuple[float, ...] = (100.0, 250.0, 400.0)
TRAVEL_FRAMES = 20

# Modules the vendored code imports at module level but this route never exercises.
OPTIONAL_MODULES: tuple[str, ...] = ("controlnet_aux", "wandb")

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

CANDIDATE_NAME = "candidate_15fps.mp4"
CONTROL_NAME = "control_signal.mp4"
IMAGE_NAME = "image_condition.png"
REPORT_NAME = "gen_report.json"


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
                raise RuntimeError(f"{name} is shimmed by run_ccnf_smoke; it is not installed")

        if name == "controlnet_aux":
            module.CannyDetector = _Unavailable  # type: ignore[attr-defined]
        sys.modules[name] = module
        shimmed.append(name)
    return shimmed


def build_seed_plan(
    arms: Sequence[str], seed_base: int, counts: dict[str, int]
) -> list[tuple[str, int]]:
    """Return the ordered (arm, seed) plan.

    Arms always run in canonical order -- every CAUSE seed, then WRONG, then NO-CAUSE --
    whatever order the CLI listed them, so a partial run leaves the primary arm complete.
    Seeds are ``seed_base + i`` in every arm, so WRONG and NO-CAUSE are paired with the
    first CAUSE seeds on identical noise.

    Args:
        arms: Arms to include.
        seed_base: First seed.
        counts: Seeds per arm.

    Returns:
        List of ``(arm, seed)`` in execution order.

    Raises:
        ValueError: On an unknown arm.
    """
    unknown = sorted(set(arms) - set(ARMS))
    if unknown:
        raise ValueError(f"unknown arm(s) {unknown}; choose from {list(ARMS)}")
    plan: list[tuple[str, int]] = []
    for arm in ARMS:
        if arm not in arms:
            continue
        plan.extend((arm, seed_base + index) for index in range(int(counts.get(arm, 0))))
    return plan


def clip_dir(
    out_root: Path, family: str, arm: str, seed: int, row_index: int = 0, n_rows: int = 1
) -> Path:
    """Return the on-disk directory for one clip.

    The contract is ``<out>/<fam>/<arm>/seed_<seed>/``.  A CSV with more than one row
    (not expected for the smoke) gets a ``row<k>_`` prefix so rows cannot overwrite each
    other.

    Args:
        out_root: Run root.
        family: VBVR family code.
        arm: ``cause`` / ``wrong`` / ``nocause`` / ``calibrate``.
        seed: Sampling seed.
        row_index: CSV row index.
        n_rows: Number of rows in the CSV.

    Returns:
        Directory path (not created).
    """
    leaf = f"seed_{seed}" if n_rows == 1 else f"row{row_index}_seed_{seed}"
    return out_root / family / arm / leaf


def is_complete(directory: Path) -> bool:
    """Return True when a clip directory holds a finished, generated clip.

    Resume detection needs both the video and a report whose status is ``generated``:
    a dry run writes a report without a video, and a crash mid-save can leave a video
    without a report.

    Args:
        directory: Clip directory.

    Returns:
        Whether generation can be skipped.
    """
    video = directory / CANDIDATE_NAME
    report = directory / REPORT_NAME
    if not (video.is_file() and report.is_file()):
        return False
    try:
        status = json.loads(report.read_text()).get("status")
    except (OSError, ValueError):
        return False
    return status == "generated" and video.stat().st_size > 0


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


def typed_csv_row(row: dict[str, str]) -> dict[str, Any]:
    """Return a CSV row with numeric fields parsed for the JSON report.

    Args:
        row: String row from ``read_csv_rows``.

    Returns:
        Row with ints/floats where the text parses as a number; ``image``/``caption`` kept.
    """
    typed: dict[str, Any] = {}
    for key, value in row.items():
        if key in ("image", "caption") or value is None:
            typed[key] = value
            continue
        try:
            number = float(value)
        except ValueError:
            typed[key] = value
            continue
        typed[key] = int(number) if number.is_integer() else number
    return typed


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


def build_calibration_rows(
    base_row: dict[str, str],
    angles: Sequence[float] = CALIBRATION_ANGLES,
    angle_magnitude: float = CALIBRATION_ANGLE_MAGNITUDE,
    magnitudes: Sequence[float] = CALIBRATION_MAGNITUDES,
) -> list[tuple[str, dict[str, str]]]:
    """Derive the six force-convention rows from an item's CAUSE row.

    Args:
        base_row: The item's ``cause.csv`` row (plate, projectile position, caption).
        angles: Angles swept at ``angle_magnitude``.
        angle_magnitude: Magnitude for the angle sweep.
        magnitudes: Magnitudes swept at the row's own cause angle.

    Returns:
        ``(calibration_id, row)`` pairs.

    Raises:
        ValueError: If the base row is not a direct-force row.
    """
    if float(base_row["projectile_force_magnitude"]) <= -1.0:
        raise ValueError("calibration needs a direct-force CAUSE row (projectile force > -1)")
    if float(base_row["target_indirect_force_magnitude"]) > -1.0:
        raise ValueError("calibration row must not also carry a goal force")
    cause_angle = float(base_row["projectile_force_angle"])
    rows: list[tuple[str, dict[str, str]]] = []
    for angle in angles:
        row = dict(base_row)
        row["projectile_force_angle"] = f"{angle:g}"
        row["projectile_force_magnitude"] = f"{angle_magnitude:g}"
        rows.append((f"angle_{angle:g}", row))
    for magnitude in magnitudes:
        row = dict(base_row)
        row["projectile_force_angle"] = f"{cause_angle:g}"
        row["projectile_force_magnitude"] = f"{magnitude:g}"
        rows.append((f"mag_{magnitude:g}", row))
    return rows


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


def projectile_hsv(layout: dict[str, Any]) -> tuple[list[int], list[int]] | None:
    """Return the projectile's HSV window from ``layout.json``.

    Args:
        layout: Parsed layout.

    Returns:
        ``(hsv_lo, hsv_hi)`` or None when no projectile carries a window.
    """
    for obj in layout.get("objects", []):
        if obj.get("role") == "projectile" and "hsv_lo" in obj and "hsv_hi" in obj:
            return [int(v) for v in obj["hsv_lo"]], [int(v) for v in obj["hsv_hi"]]
    return None


def measure_travel(
    frames: Sequence[np.ndarray],
    hsv_lo: Sequence[int],
    hsv_hi: Sequence[int],
    n_frames: int = TRAVEL_FRAMES,
) -> dict[str, Any]:
    """Cheap colour-centroid readout of where the projectile went in the first frames.

    This is the calibration instrument only -- enough to fix the angle sign and build a
    magnitude-to-travel table.  The gate's CoTracker3/SAM2 readout is the judge.

    Args:
        frames: RGB uint8 frames.
        hsv_lo: Lower OpenCV HSV bound of the projectile.
        hsv_hi: Upper OpenCV HSV bound.
        n_frames: Frames to use from the start.

    Returns:
        Start/end centroid, screen displacement, travel and the measured CCW/y-up angle.
    """
    used = list(frames[:n_frames])
    lo = np.array(hsv_lo, dtype=np.uint8)
    hi = np.array(hsv_hi, dtype=np.uint8)
    centroids: list[list[float] | None] = []
    for frame in used:
        hsv = cv2.cvtColor(np.ascontiguousarray(frame), cv2.COLOR_RGB2HSV)
        mask = cv2.inRange(hsv, lo, hi)
        moments = cv2.moments(mask, binaryImage=True)
        if moments["m00"] < 1.0:
            centroids.append(None)
        else:
            centroids.append([moments["m10"] / moments["m00"], moments["m01"] / moments["m00"]])
    valid = [c for c in centroids if c is not None]
    if len(valid) < 2:
        return {"measured": False, "reason": "projectile colour found in < 2 frames"}
    dx = valid[-1][0] - valid[0][0]
    dy = valid[-1][1] - valid[0][1]
    return {
        "measured": True,
        "frames_used": len(used),
        "coverage": len(valid) / max(1, len(used)),
        "start_xy": valid[0],
        "end_xy": valid[-1],
        "screen_dx": dx,
        "screen_dy": dy,
        "travel_px": math.hypot(dx, dy),
        "angle_deg_ccw_yup": math.degrees(math.atan2(-dy, dx)) % 360.0,
    }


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
# Reports
# --------------------------------------------------------------------------------------


@dataclass
class ClipReport:
    """Provenance for one generated clip (``gen_report.json``).

    Attributes:
        family: VBVR family code.
        arm: ``cause`` / ``wrong`` / ``nocause`` / ``calibrate``.
        seed: Sampling seed.
        csv_row: The Goal Force row that built the control signal (typed).
        caption: Positive prompt actually used.
        negative_prompt: Negative prompt actually used.
        num_frames: Frames requested (4k+1).
        fps: Frame rate the clip was saved at.
        height: Generation height.
        width: Generation width.
        cfg_scale: Classifier-free guidance scale.
        num_inference_steps: Sampling steps.
        goal_force_commit: Commit of the goal-force checkout.
        ckpt_sha256: Digest of the ControlNet checkpoint, when recorded.
        torch_version: ``torch.__version__``.
        gpu_product: ``torch.cuda.get_device_name``.
        elapsed_s: Wall time of the ``pipe()`` call.
        controlnet: Whether the ControlNet was in the denoiser.
        status: ``generated`` / ``dry_run`` / ``failed``.
        error: Traceback tail when failed.
        peak_vram_gb: ``torch.cuda.max_memory_allocated`` after the call.
        torch_fallback: 1 when the job had to install torch 2.5.1 to import diffsynth.
        output: Path of ``candidate_15fps.mp4``.
        control_signal: Path of ``control_signal.mp4`` (None for NO-CAUSE).
        image_condition: Path of the conditioning image.
        num_frames_out: Frames the model actually returned.
        csv: The CSV the row came from.
        row_index: Row index within that CSV.
        run_name: Run directory name.
        calibration_id: Set for calibration clips.
        expected_blob_path: The control blob's start/end on screen for this row (mirrors
            the dataset arithmetic), so the convention table can say what was SHOWN.
        blob_end_in_frame: False when the blob's end lies outside 832x480 -- the model saw
            a truncated impulse (O-15 at magnitude 350 leaves the top edge at ~30 %).
        created_at: ISO timestamp.
    """

    family: str
    arm: str
    seed: int
    csv_row: dict[str, Any]
    caption: str
    negative_prompt: str
    num_frames: int = NUM_FRAMES
    fps: int = FPS
    height: int = HEIGHT
    width: int = WIDTH
    cfg_scale: float = DEFAULT_CFG
    num_inference_steps: int = DEFAULT_STEPS
    goal_force_commit: str = "unknown"
    ckpt_sha256: str | None = None
    torch_version: str = ""
    gpu_product: str = ""
    elapsed_s: float = 0.0
    controlnet: bool = True
    status: str = "pending"
    error: str = ""
    peak_vram_gb: float | None = None
    vram_limit_gb: float | None = None
    torch_fallback: int = 0
    output: str | None = None
    control_signal: str | None = None
    image_condition: str | None = None
    num_frames_out: int | None = None
    csv: str = ""
    row_index: int = 0
    run_name: str = ""
    calibration_id: str | None = None
    expected_blob_path: dict[str, Any] | None = None
    blob_end_in_frame: bool | None = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        """Return the report as a JSON-serialisable mapping."""
        return {
            "family": self.family,
            "arm": self.arm,
            "seed": self.seed,
            "csv_row": self.csv_row,
            "caption": self.caption,
            "negative_prompt": self.negative_prompt,
            "num_frames": self.num_frames,
            "fps": self.fps,
            "height": self.height,
            "width": self.width,
            "cfg_scale": self.cfg_scale,
            "num_inference_steps": self.num_inference_steps,
            "goal_force_commit": self.goal_force_commit,
            "ckpt_sha256": self.ckpt_sha256,
            "torch_version": self.torch_version,
            "gpu_product": self.gpu_product,
            "elapsed_s": round(self.elapsed_s, 2),
            "controlnet": self.controlnet,
            "status": self.status,
            "error": self.error,
            "peak_vram_gb": None if self.peak_vram_gb is None else round(self.peak_vram_gb, 3),
            "vram_limit_gb": self.vram_limit_gb,
            "torch_fallback": self.torch_fallback,
            "output": self.output,
            "control_signal": self.control_signal,
            "image_condition": self.image_condition,
            "num_frames_out": self.num_frames_out,
            "csv": self.csv,
            "row_index": self.row_index,
            "run_name": self.run_name,
            "calibration_id": self.calibration_id,
            "expected_blob_path": self.expected_blob_path,
            "blob_end_in_frame": self.blob_end_in_frame,
            "created_at": self.created_at,
        }


@dataclass
class Provenance:
    """Run-wide facts stamped into every clip report."""

    goal_force_commit: str
    ckpt_sha256: str | None
    torch_version: str
    gpu_product: str
    torch_fallback: int
    run_name: str

    def to_dict(self) -> dict[str, Any]:
        """Return the provenance as a JSON-serialisable mapping."""
        return {
            "goal_force_commit": self.goal_force_commit,
            "ckpt_sha256": self.ckpt_sha256,
            "torch_version": self.torch_version,
            "gpu_product": self.gpu_product,
            "torch_fallback": self.torch_fallback,
            "run_name": self.run_name,
        }


def write_json(path: Path, payload: dict[str, Any]) -> None:
    """Write JSON atomically enough for a report (tmp + rename).

    Args:
        path: Destination.
        payload: Mapping to serialise.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2))
    tmp.replace(path)


def family_summary(out_root: Path, family: str) -> dict[str, Any]:
    """Collect every ``gen_report.json`` under a family into one summary.

    Args:
        out_root: Run root.
        family: Family code.

    Returns:
        Summary with per-arm counts and every clip report.
    """
    clips: list[dict[str, Any]] = []
    for report in sorted((out_root / family).glob(f"*/*/{REPORT_NAME}")):
        try:
            clips.append(json.loads(report.read_text()))
        except (OSError, ValueError):
            continue
    counts: dict[str, dict[str, int]] = {}
    for clip in clips:
        arm_counts = counts.setdefault(str(clip.get("arm")), {})
        status = str(clip.get("status"))
        arm_counts[status] = arm_counts.get(status, 0) + 1
    return {"family": family, "run_root": str(out_root), "counts": counts, "clips": clips}


# --------------------------------------------------------------------------------------
# Model-touching code (only runs inside the goal-force env)
# --------------------------------------------------------------------------------------


@dataclass
class GoalForce:
    """The vendored symbols this runner needs, imported once."""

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
        The budget, never below ``MIN_PARAM_VRAM_GB``.
    """
    return max(MIN_PARAM_VRAM_GB, total_gb - reserve_gb)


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

    Returns:
        ``(frames, elapsed_seconds, peak_vram_gb)``.
    """
    torch = gf.torch
    image = item["video"][0].convert("RGB")
    common = dict(
        prompt=item["prompt"],
        negative_prompt=negative_prompt,
        input_image=image,
        num_frames=frame_contract(NUM_FRAMES),
        height=HEIGHT,
        width=WIDTH,
        seed=seed,
        tiled=True,
        cfg_scale=cfg,
        num_inference_steps=steps,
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
# Orchestration
# --------------------------------------------------------------------------------------


def is_oom(exc: BaseException) -> bool:
    """Return True for a CUDA out-of-memory failure.

    Args:
        exc: The caught exception.

    Returns:
        Whether the message names an out-of-memory condition.
    """
    return "out of memory" in str(exc).lower()


class Runner:
    """Holds the lazily built pipeline and run-wide provenance."""

    def __init__(self, args: argparse.Namespace) -> None:
        """Import the vendored code and gather provenance; the model is built on demand.

        Args:
            args: Parsed CLI arguments.
        """
        self.args = args
        try:
            self.gf = import_goal_force(args.goal_force)
        except ImportError as exc:
            if not args.dry_run:
                raise
            logger.warning("vendored stack unavailable (%s): CSV-only dry run", exc)
            self.gf = csv_only_goal_force()
        torch = self.gf.torch
        cuda = bool(torch is not None and torch.cuda.is_available())
        self.device = args.device if cuda else "cpu"
        gpu = torch.cuda.get_device_name(0) if cuda else "none"
        self.provenance = Provenance(
            goal_force_commit=goal_force_commit(args.goal_force),
            ckpt_sha256=checkpoint_sha256(args.ckpt),
            torch_version=torch.__version__ if torch is not None else "none",
            gpu_product=gpu,
            torch_fallback=int(args.torch_fallback),
            run_name=args.out.name,
        )
        self.pipe: Any = None
        self.consecutive_oom = 0
        logger.info("provenance %s", json.dumps(self.provenance.to_dict()))
        logger.info("diffsynth %s (shimmed: %s)", self.gf.diffsynth_file, self.gf.shimmed)

    def pipeline(self) -> Any:
        """Return the pipeline, building it on first use."""
        if self.pipe is None:
            if not self.gf.torch.cuda.is_available():
                raise RuntimeError("no CUDA device; use --dry-run on CPU")
            self.pipe = build_pipeline(
                self.gf,
                self.args.model_root,
                self.args.ckpt,
                self.device,
                self.args.vram_reserve_gb,
            )
        return self.pipe

    def negative_prompt(self, family_dir: Path) -> str:
        """Return the family's negative prompt, or the Wan default."""
        path = family_dir / "negative_prompt.txt"
        if path.is_file() and path.read_text().strip():
            return path.read_text().strip()
        return WAN_NEGATIVE_PROMPT

    def new_report(
        self, family: str, arm: str, seed: int, row: dict[str, str], negative: str, **extra: Any
    ) -> ClipReport:
        """Return a report pre-filled with run-wide provenance."""
        blob = expected_blob_path(row)
        in_frame: bool | None = None
        if blob.get("direct_force"):
            end_x, end_y = blob["end_xy"]
            in_frame = 0.0 <= end_x < WIDTH and 0.0 <= end_y < HEIGHT
            if not in_frame:
                logger.warning(
                    "%s/%s seed %d: control blob ends OUTSIDE the frame at (%.0f, %.0f) -- "
                    "the model is shown a truncated impulse",
                    family,
                    arm,
                    seed,
                    end_x,
                    end_y,
                )
        return ClipReport(
            family=family,
            arm=arm,
            seed=seed,
            csv_row=typed_csv_row(row),
            caption=row.get("caption", ""),
            negative_prompt=negative,
            cfg_scale=self.args.cfg,
            num_inference_steps=self.args.steps,
            expected_blob_path=blob,
            blob_end_in_frame=in_frame,
            **self.provenance.to_dict(),
            **extra,
        )

    def run_one(
        self,
        report: ClipReport,
        dataset: Any,
        row_index: int,
        directory: Path,
        use_controlnet: bool,
    ) -> list[Any] | None:
        """Generate (or dry-run) one clip into ``directory`` and write its report.

        Every exception is caught, logged and recorded so the batch continues.

        Args:
            report: Pre-filled report.
            dataset: The arm's dataset.
            row_index: Row to generate.
            directory: Clip directory.
            use_controlnet: False for NO-CAUSE.

        Returns:
            The generated frames, or None when nothing was generated.
        """
        directory.mkdir(parents=True, exist_ok=True)
        report.controlnet = use_controlnet
        frames: list[Any] | None = None
        try:
            item = dataset[row_index]
            report.caption = str(item["prompt"])
            image_path = directory / IMAGE_NAME
            item["video"][0].convert("RGB").save(image_path)
            report.image_condition = str(image_path)
            if use_controlnet and item.get("control_video") is not None:
                control_path = directory / CONTROL_NAME
                save_control_signal(self.gf, item["control_video"], control_path)
                report.control_signal = str(control_path)
            if self.args.dry_run:
                report.status = "dry_run"
            else:
                frames, elapsed, peak = generate_clip(
                    self.gf,
                    self.pipeline(),
                    item,
                    report.seed,
                    use_controlnet,
                    report.negative_prompt,
                    self.args.steps,
                    self.args.cfg,
                    self.device,
                )
                report.elapsed_s = elapsed
                report.peak_vram_gb = peak
                report.vram_limit_gb = getattr(self.pipeline(), "ccnf_vram_limit_gb", None)
                self.consecutive_oom = 0
                report.num_frames_out = len(frames)
                if len(frames) != NUM_FRAMES:
                    logger.warning(
                        "%s: model returned %d frames, expected %d",
                        directory,
                        len(frames),
                        NUM_FRAMES,
                    )
                output = directory / CANDIDATE_NAME
                self.gf.save_video(frames, str(output), fps=FPS, quality=5)
                report.output = str(output)
                report.status = "generated"
                logger.info(
                    "%s/%s seed %d -> %s (%.0fs, peak VRAM %.1f GB)",
                    report.family,
                    report.arm,
                    report.seed,
                    output,
                    elapsed,
                    peak,
                )
        except Exception as exc:  # noqa: BLE001 -- per-clip isolation is the point
            report.status = "failed"
            report.error = "".join(traceback.format_exception(exc)).strip()[-4000:]
            logger.error("%s/%s seed %d FAILED: %s", report.family, report.arm, report.seed, exc)
            frames = None
            if is_oom(exc):
                self.consecutive_oom += 1
            else:
                self.consecutive_oom = 0
        finally:
            if not self.args.dry_run and self.gf.torch.cuda.is_available():
                self.gf.torch.cuda.empty_cache()
        write_json(directory / REPORT_NAME, report.to_dict())
        return frames

    def run_family(self, family: str) -> dict[str, Any]:
        """Run every planned clip of one family.

        Args:
            family: Family code.

        Returns:
            The family summary (also written to ``<out>/<fam>/run_report.json``).
        """
        args = self.args
        family_dir = args.input_root / family
        if not (family_dir / "images" / "plate.png").is_file():
            raise FileNotFoundError(f"{family_dir}/images/plate.png is missing; stage the inputs")
        negative = self.negative_prompt(family_dir)
        counts = {
            "cause": args.seeds_cause,
            "wrong": args.seeds_wrong,
            "nocause": args.seeds_nocause,
        }
        plan = build_seed_plan(args.arms, args.seed_base, counts)
        logger.info("%s: %d clips planned: %s", family, len(plan), plan)

        datasets: dict[str, tuple[Any, list[dict[str, str]]] | Exception] = {}
        for arm in dict.fromkeys(arm for arm, _ in plan):
            csv_path = family_dir / ARM_CSV[arm]
            try:
                rows = read_csv_rows(csv_path)
                dataset = build_dataset(self.gf, family_dir, csv_path)
                if len(dataset) != len(rows):
                    raise RuntimeError(
                        f"{csv_path}: dataset kept {len(dataset)} of {len(rows)} rows"
                    )
                datasets[arm] = (dataset, rows)
            except Exception as exc:  # noqa: BLE001
                logger.error("%s/%s: cannot build dataset: %s", family, arm, exc)
                datasets[arm] = exc

        aborted = False
        for arm, seed in plan:
            entry = datasets[arm]
            csv_path = family_dir / ARM_CSV[arm]
            if isinstance(entry, Exception):
                directory = clip_dir(args.out, family, arm, seed)
                directory.mkdir(parents=True, exist_ok=True)
                report = self.new_report(family, arm, seed, {}, negative, csv=str(csv_path))
                report.status = "failed"
                report.error = f"dataset build failed: {entry}"
                write_json(directory / REPORT_NAME, report.to_dict())
                continue
            dataset, rows = entry
            for row_index, row in enumerate(rows):
                directory = clip_dir(args.out, family, arm, seed, row_index, len(rows))
                if not args.dry_run and is_complete(directory):
                    logger.info("%s: complete, skipping (resume)", directory)
                    continue
                if self.consecutive_oom >= MAX_CONSECUTIVE_OOM:
                    aborted = True
                    break
                report = self.new_report(
                    family, arm, seed, row, negative, csv=str(csv_path), row_index=row_index
                )
                self.run_one(report, dataset, row_index, directory, use_controlnet=arm != "nocause")
                write_json(args.out / family / "run_report.json", family_summary(args.out, family))
            if aborted:
                break
        summary = family_summary(args.out, family)
        if aborted:
            summary["aborted_oom"] = True
            logger.error(
                "%s: ABORTED after %d consecutive CUDA OOM failures; remaining clips not "
                "attempted (raise --vram-reserve-gb or use a bigger card)",
                family,
                self.consecutive_oom,
            )
        write_json(args.out / family / "run_report.json", summary)
        logger.info("%s counts: %s", family, json.dumps(summary["counts"]))
        return summary

    def run_calibration(self, family: str = CALIBRATION_FAMILY) -> dict[str, Any]:
        """Run the six force-convention clips and write the convention table.

        Args:
            family: Must be the calibration item (O-15).

        Returns:
            The convention table (also written to ``--analysis-out``).
        """
        args = self.args
        if family != CALIBRATION_FAMILY:
            raise SystemExit(f"--calibrate runs on {CALIBRATION_FAMILY} only (got {family})")
        family_dir = args.input_root / family
        plate = family_dir / "images" / "plate.png"
        if not plate.is_file():
            raise FileNotFoundError(f"{plate} is missing; stage the inputs")
        negative = self.negative_prompt(family_dir)
        base_row = read_csv_rows(family_dir / ARM_CSV["cause"])[0]
        calibration = build_calibration_rows(base_row)
        calib_root = args.out / family / "calibrate"
        csv_path = calib_root / "calibrate.csv"
        write_csv_rows([row for _, row in calibration], csv_path)
        dataset = build_dataset(self.gf, family_dir, csv_path)
        if len(dataset) != len(calibration):
            raise RuntimeError(f"calibration dataset kept {len(dataset)}/{len(calibration)} rows")

        hsv: tuple[list[int], list[int]] | None = None
        layout_path = family_dir / "layout.json"
        if layout_path.is_file():
            hsv = projectile_hsv(json.loads(layout_path.read_text()))
        if hsv is None:
            logger.warning(
                "%s: no projectile HSV window in layout.json; travel not measured", family
            )

        table: dict[str, Any] = {
            "family": family,
            "seed": args.seed_base,
            "run_root": str(args.out),
            "provenance": self.provenance.to_dict(),
            "convention": {
                "coordy_measured_from": "bottom (coordy = 480 - row)",
                "angle": "degrees CCW from +x with y UP (0=right, 90=up on screen, 180=left)",
                "force_range": [FORCE_MIN, FORCE_MAX],
                "blob_displacement_px": [WIDTH / 8, WIDTH / 2],
                "mass_range": [MASS_MIN, MASS_MAX],
            },
            "readout": (
                f"HSV colour centroid of the projectile over the first {TRAVEL_FRAMES} frames; "
                "calibration instrument only, gate_ccnf's tracker readout is the judge"
            ),
            "clips": [],
            "vae_roundtrip": None,
        }
        for calib_id, row in calibration:
            row_index = [cid for cid, _ in calibration].index(calib_id)
            directory = calib_root / calib_id
            report = self.new_report(
                family,
                "calibrate",
                args.seed_base,
                row,
                negative,
                csv=str(csv_path),
                row_index=row_index,
                calibration_id=calib_id,
            )
            frames: list[Any] | None
            if not args.dry_run and is_complete(directory):
                logger.info("%s: complete, re-reading for the table", directory)
                frames = read_video_frames(directory / CANDIDATE_NAME)
                report = ClipReport(
                    **{
                        k: v
                        for k, v in json.loads((directory / REPORT_NAME).read_text()).items()
                        if k in ClipReport.__dataclass_fields__
                    }
                )
            else:
                generated = self.run_one(report, dataset, row_index, directory, use_controlnet=True)
                frames = (
                    None if generated is None else [np.asarray(f.convert("RGB")) for f in generated]
                )
            entry: dict[str, Any] = {
                "calibration_id": calib_id,
                "angle_deg": float(row["projectile_force_angle"]),
                "magnitude": float(row["projectile_force_magnitude"]),
                "status": report.status,
                "output": report.output,
                "expected": expected_blob_path(row),
                "measured": None,
            }
            if frames and hsv is not None:
                entry["measured"] = measure_travel(frames, hsv[0], hsv[1])
            table["clips"].append(entry)
            write_json(calib_root / "convention_table.json", table)

        if not args.dry_run:
            try:
                table["vae_roundtrip"] = vae_roundtrip(self.gf, self.pipeline(), plate, calib_root)
            except Exception as exc:  # noqa: BLE001
                logger.error("VAE round-trip failed: %s", exc)
                table["vae_roundtrip"] = {"error": str(exc)}
        write_json(calib_root / "convention_table.json", table)
        try:
            write_json(args.analysis_out, table)
            logger.info("wrote %s", args.analysis_out)
        except OSError as exc:
            logger.warning("could not write %s: %s", args.analysis_out, exc)
        return table


def probe_imports(goal_force_dir: Path) -> int:
    """Import the vendored stack and print what resolved (the job's install probe).

    Args:
        goal_force_dir: goal-force checkout.

    Returns:
        Process exit code.
    """
    try:
        gf = import_goal_force(goal_force_dir)
        import transformers

        print(f"torch {gf.torch.__version__} cuda={gf.torch.cuda.is_available()}")
        print(f"transformers {transformers.__version__}")
        print(f"diffsynth {gf.diffsynth_file}")
        print(f"shimmed {gf.shimmed}")
        print(f"pipeline {gf.pipeline_cls.__module__}.{gf.pipeline_cls.__name__}")
        print(f"dataset {gf.dataset_cls.__module__}.{gf.dataset_cls.__name__}")
        print("PROBE_IMPORTS_OK")
        return 0
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        print(f"PROBE_IMPORTS_FAILED: {exc}")
        return 1


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments.

    Args:
        argv: Arguments (defaults to ``sys.argv[1:]``).

    Returns:
        Parsed namespace with ``families`` and ``arms`` resolved.
    """
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--input-root", type=Path, default=Path("/outputs/natural-alt/input"))
    parser.add_argument("--goal-force", type=Path, default=Path("/outputs/tools/goal-force"))
    parser.add_argument("--model-root", type=Path, default=Path("/outputs/models/Wan2.2-I2V-A14B"))
    parser.add_argument(
        "--ckpt", type=Path, default=Path("/outputs/models/goal-force/step-3000.safetensors")
    )
    parser.add_argument("--out", type=Path, default=Path("/outputs/natural-alt/runs/smoke-v1"))
    parser.add_argument("--family", choices=FAMILIES, default=None)
    parser.add_argument(
        "--index", type=int, default=None, help=f"0..{len(FAMILIES) - 1} into {FAMILIES}"
    )
    parser.add_argument("--arms", default=",".join(ARMS))
    parser.add_argument("--seeds-cause", type=int, default=8)
    parser.add_argument("--seeds-wrong", type=int, default=4)
    parser.add_argument("--seeds-nocause", type=int, default=4)
    parser.add_argument("--seed-base", type=int, default=20260826)
    parser.add_argument("--steps", type=int, default=DEFAULT_STEPS)
    parser.add_argument(
        "--vram-reserve-gb",
        type=float,
        default=DEFAULT_VRAM_RESERVE_GB,
        help="activation headroom kept off DiffSynth's parameter budget (GB)",
    )
    parser.add_argument("--cfg", type=float, default=DEFAULT_CFG)
    parser.add_argument("--device", default="cuda:0")
    parser.add_argument(
        "--torch-fallback", type=int, default=0, help="1 if the job installed torch 2.5.1"
    )
    parser.add_argument(
        "--analysis-out", type=Path, default=Path("/outputs/analysis/ccnf_force_convention.json")
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="build control videos + reports, skip the model"
    )
    parser.add_argument(
        "--calibrate", action="store_true", help="O-15 force-convention clips instead of the arms"
    )
    parser.add_argument(
        "--probe-imports", action="store_true", help="import the vendored stack and exit"
    )
    args = parser.parse_args(argv)

    if args.index is not None and args.family is not None:
        parser.error("give --family or --index, not both")
    if args.index is not None:
        if not 0 <= args.index < len(FAMILIES):
            parser.error(f"--index {args.index} out of range 0..{len(FAMILIES) - 1}")
        args.families = [FAMILIES[args.index]]
    elif args.family is not None:
        args.families = [args.family]
    else:
        args.families = list(FAMILIES)
    args.arms = [arm.strip() for arm in args.arms.split(",") if arm.strip()]
    unknown = sorted(set(args.arms) - set(ARMS))
    if unknown:
        parser.error(f"unknown arm(s) {unknown}")
    return args


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point.

    Args:
        argv: Arguments (defaults to ``sys.argv[1:]``).

    Returns:
        Exit code: non-zero when nothing was generated in a real run.
    """
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args(argv)
    if args.probe_imports:
        return probe_imports(args.goal_force)

    args.out.mkdir(parents=True, exist_ok=True)
    runner = Runner(args)
    if args.calibrate:
        if len(args.families) != 1:
            raise SystemExit("--calibrate needs --index 3 (or --family O-15)")
        table = runner.run_calibration(args.families[0])
        generated = sum(1 for clip in table["clips"] if clip["status"] in ("generated", "dry_run"))
        logger.info("calibration: %d/%d clips", generated, len(table["clips"]))
        return 0 if generated else 1

    produced = 0
    attempted = 0
    for family in args.families:
        summary = runner.run_family(family)
        for arm_counts in summary["counts"].values():
            produced += arm_counts.get("generated", 0) + arm_counts.get("dry_run", 0)
            attempted += sum(arm_counts.values())
    logger.info("done: %d/%d clip reports generated or dry-run", produced, attempted)
    return 0 if produced else 1


if __name__ == "__main__":
    sys.exit(main())
