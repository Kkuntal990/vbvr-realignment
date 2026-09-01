#!/usr/bin/env python3
"""Generate the CCNF+ smoke clips: Goal Force impulses on Wan2.2-I2V-A14B.

Goal Force (brown-palm/goal-force, MIT) is a physics-impulse ControlNet on the high-noise
expert of Wan2.2-I2V-A14B.  It takes one 832x480 image, a 3-channel "control signal
video" (a moving gaussian blob encoding where the force is applied, in which direction and
how hard) and a caption, and simulates the outcome from its own prior.  This runner feeds
it the accepted natural plate of a VBVR bench item and a CAUSE derived from the abstract
twin's latent state, then leaves the outcome to the model.  Nothing of our motion, pixels
or masks enters the generator; answer preservation is decided downstream by ``gate_ccnf``.

Five arms per item, in this order so a partial run is still useful:

* ``endpoint``       -- ENDPOINT CONDITIONING: ControlNet OFF, and the item's ANSWER FRAME
  pinned as the clip's last frame.  Pure first-last-frame conditioning, isolated from the
  impulse.  This arm runs first;
* ``endpoint_cause`` -- both: the true impulse AND the answer frame, so the run can say
  whether the impulse still adds anything once the endpoint is pinned;
* ``cause``          -- the true impulse, 8 seeds;
* ``wrong``          -- a counterfactual impulse on the same plate, 4 seeds;
* ``nocause``        -- the ControlNet removed from the denoiser, 4 seeds (plain Wan2.2
  I2V).

**Why the endpoint arms exist.**  The cluster audit of all 100 EvalKit evaluators found
that under ``task_specific_only=True`` **65 of 100 families never read a mid-clip frame**
and no family compares trajectories: the score is a function of the endpoints.  Two runs
of cause conditioning (``smoke-v1`` 2/16, ``restage-v1`` 0/13) localised the failure to
exactly that -- on the O-32 curved rail the ball FOLLOWED the rail (max path error
98.6 px against a 128.07 px tolerance) and failed only on the final state.  So pin the two
frames that carry score and let the generator own everything in between.

``--arms`` still DEFAULTS to the three original arms (:data:`DEFAULT_ARMS`), so resuming
``smoke-v1`` or ``restage-v1`` with an unchanged command line plans exactly the clips it
planned before; an endpoint run asks for the new arms explicitly
(``--arms endpoint,endpoint_cause``).

**The model call lives in :mod:`backends.goalforce`, not here.**  The natural ground truth
for a released benchmark cannot come from one model family alone (see
``docs/model-family-decision.md`` section 3), so the generator sits behind
:class:`backends.base.Backend` and the Goal Force force CSV is that backend's private
input.  This file keeps everything that is NOT the generator: the arm/seed plan, the
resumable output layout, the clip reports, the OOM abort and the calibration sweep.  It
behaves exactly as it did before the seam was cut -- same CLI, same
``<out>/<fam>/<arm>/seed_<seed>/`` tree, same ``gen_report.json`` fields.

Example (one family, all arms, resumable):
    python scripts/natural_alt/run_ccnf_smoke.py --index 0 \
        --out /outputs/natural-alt/runs/smoke-v1

Force-convention calibration on the O-15 billiards plate (6 clips + a VAE round-trip):
    python scripts/natural_alt/run_ccnf_smoke.py --calibrate --index 3 \
        --out /outputs/natural-alt/runs/calib-v1
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import sys
import traceback
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from backends.goalforce import (  # noqa: E402
    CONTROLNET_NUM_LAYERS,
    CSV_COLUMNS,
    DEFAULT_CFG,
    DEFAULT_STEPS,
    DEFAULT_VRAM_RESERVE_GB,
    FORCE_MAX,
    FORCE_MIN,
    FPS,
    HEIGHT,
    MASS_MAX,
    MASS_MIN,
    MIN_PARAM_VRAM_GB,
    NUM_FRAMES,
    OPTIONAL_MODULES,
    WAN_NEGATIVE_PROMPT,
    WIDTH,
    CsvOnlyDataset,
    GoalForce,
    GoalForceBackend,
    build_dataset,
    build_pipeline,
    checkpoint_sha256,
    controlnet_disabled,
    csv_only_goal_force,
    expected_blob_path,
    expected_weight_paths,
    frame_contract,
    generate_clip,
    goal_force_commit,
    guard_control_unit,
    import_goal_force,
    pipeline_accepts_end_image,
    psnr,
    read_csv_rows,
    read_has_image_pos_emb,
    save_control_signal,
    shim_optional_modules,
    vae_roundtrip,
    vram_limit_gb,
    write_csv_rows,
)
from ccnf_items import RESTAGE_KEYS  # noqa: E402

# Re-exported so `python run_ccnf_smoke.py` and every existing caller keep seeing one
# namespace after the generator moved behind the backend seam.
__all__ = [
    "CONTROLNET_NUM_LAYERS",
    "CSV_COLUMNS",
    "DEFAULT_CFG",
    "DEFAULT_STEPS",
    "DEFAULT_VRAM_RESERVE_GB",
    "FORCE_MAX",
    "FORCE_MIN",
    "FPS",
    "HEIGHT",
    "MASS_MAX",
    "MASS_MIN",
    "MIN_PARAM_VRAM_GB",
    "NUM_FRAMES",
    "OPTIONAL_MODULES",
    "WAN_NEGATIVE_PROMPT",
    "WIDTH",
    "CsvOnlyDataset",
    "GoalForce",
    "GoalForceBackend",
    "build_dataset",
    "build_pipeline",
    "checkpoint_sha256",
    "controlnet_disabled",
    "csv_only_goal_force",
    "expected_blob_path",
    "expected_weight_paths",
    "frame_contract",
    "generate_clip",
    "goal_force_commit",
    "guard_control_unit",
    "import_goal_force",
    "main",
    "pipeline_accepts_end_image",
    "psnr",
    "read_csv_rows",
    "read_has_image_pos_emb",
    "save_control_signal",
    "shim_optional_modules",
    "vae_roundtrip",
    "vram_limit_gb",
    "write_csv_rows",
]

logger = logging.getLogger(__name__)

# The four smoke items, in --index order.  O-17 is excluded from this route by construction
# (its mixed colour is not physical) and must never be appended here.  A NEW STAGING MUST NOT
# BE APPENDED EITHER: --index is a frozen address into this tuple and run smoke-v1 can still be
# resumed by it.  Extra stagings live in ccnf_items.RESTAGE_KEYS and are reached by
# `--family <key>` only (`--family O-32__physics_ramp`); the key is the input directory name
# and the run-tree directory name, so they cannot collide with these four.
FAMILIES: tuple[str, ...] = ("O-24", "O-32", "G-21", "O-15")
SELECTABLE: tuple[str, ...] = FAMILIES + RESTAGE_KEYS
# Canonical arm order.  ``endpoint`` runs FIRST so a partial run still carries the arm the
# run was launched to measure, and ``build_seed_plan`` re-imposes this order whatever the
# CLI listed.  Appending is safe; REORDERING changes which clips a preempted run has.
ARMS: tuple[str, ...] = ("endpoint", "endpoint_cause", "cause", "wrong", "nocause")

# What ``--arms`` defaults to.  Deliberately NOT ``ARMS``: smoke-v1 and restage-v1 are
# resumable by their original command lines, and a default that quietly grew two arms would
# start generating clips those runs never planned.  An endpoint run names them explicitly.
DEFAULT_ARMS: tuple[str, ...] = ("cause", "wrong", "nocause")

# The two arms that pin the answer frame as the clip's last frame.
ENDPOINT_ARMS: tuple[str, ...] = ("endpoint", "endpoint_cause")

# The arms that put the impulse ControlNet in the denoiser.  ``endpoint`` is deliberately
# absent: it isolates first-last-frame conditioning FROM the impulse, so the run can tell
# the two mechanisms apart instead of confounding them.
CONTROLNET_ARMS: tuple[str, ...] = ("cause", "wrong", "endpoint_cause")

# ``endpoint`` reads the NO-CAUSE row because its control signal is never built; the row
# still carries the plate and the caption, which is all a control-free arm needs.
ARM_CSV: dict[str, str] = {
    "endpoint": "nocause.csv",
    "endpoint_cause": "cause.csv",
    "cause": "cause.csv",
    "wrong": "wrong.csv",
    "nocause": "nocause.csv",
}
CALIBRATION_FAMILY = "O-15"

# The terminal-frame condition, rendered analytically from the item's stored latent state
# by ``render_answer_frame.py``.  One STILL image, so the "exact but lifeless" verdict that
# killed the Arm C composite does not apply to it.  ``render_answer_frame`` writes it to
# the ITEM directory; ``images/`` is accepted as a second location so a hand-placed frame
# beside the plate also works.
ANSWER_FRAME_NAME = "answer_frame.png"

MAX_CONSECUTIVE_OOM = 2


# Force-convention calibration (route spec step 4): three angles at one magnitude, three
# magnitudes at the item's own cause angle.  Frozen after the first run; never re-tuned.
CALIBRATION_ANGLES: tuple[float, ...] = (0.0, 90.0, 180.0)
CALIBRATION_ANGLE_MAGNITUDE = 250.0
CALIBRATION_MAGNITUDES: tuple[float, ...] = (100.0, 250.0, 400.0)
TRAVEL_FRAMES = 20


CANDIDATE_NAME = "candidate_15fps.mp4"
CONTROL_NAME = "control_signal.mp4"
IMAGE_NAME = "image_condition.png"
REPORT_NAME = "gen_report.json"


# --------------------------------------------------------------------------------------
# Pure helpers (unit-tested; no torch)
# --------------------------------------------------------------------------------------


def build_seed_plan(
    arms: Sequence[str], seed_base: int, counts: dict[str, int]
) -> list[tuple[str, int]]:
    """Return the ordered (arm, seed) plan.

    Arms always run in :data:`ARMS` order -- every ENDPOINT seed, then ENDPOINT_CAUSE,
    then CAUSE, WRONG and NO-CAUSE -- whatever order the CLI listed them, so a partial run
    leaves the arm the run exists to measure complete.  Seeds are ``seed_base + i`` in
    every arm, so the arms are paired on identical noise.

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


def arm_uses_controlnet(arm: str) -> bool:
    """Return whether an arm puts the impulse ControlNet in the denoiser.

    Args:
        arm: Arm name.

    Returns:
        True for CAUSE, WRONG and ENDPOINT_CAUSE; False for NO-CAUSE, ENDPOINT and the
        calibration pseudo-arm.
    """
    return arm in CONTROLNET_ARMS


def arm_uses_end_image(arm: str) -> bool:
    """Return whether an arm pins the answer frame as the clip's last frame.

    Args:
        arm: Arm name.

    Returns:
        True for ENDPOINT and ENDPOINT_CAUSE, False otherwise.
    """
    return arm in ENDPOINT_ARMS


def answer_frame_path(input_root: Path, family: str, name: str = ANSWER_FRAME_NAME) -> Path:
    """Return the item's answer-frame path.

    ``render_answer_frame.write_answer_frame`` writes ``answer_frame.png`` to the item
    directory; a frame placed beside the plate under ``images/`` is accepted too.  The
    item directory wins when both exist, and is what the path names when NEITHER does, so
    a missing-answer-frame error points at the canonical location.

    Args:
        input_root: Root of the staged input tree.
        family: Registry key (``O-32`` or ``O-32__physics_ramp``).
        name: File name of the answer frame.

    Returns:
        The first of ``<input_root>/<family>/<name>`` and
        ``<input_root>/<family>/images/<name>`` that exists, else the first.
    """
    item_dir = Path(input_root) / family
    primary = item_dir / name
    beside_plate = item_dir / "images" / name
    if not primary.is_file() and beside_plate.is_file():
        return beside_plate
    return primary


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
        end_image: Path of the answer frame pinned as the clip's LAST frame, or None when
            the clip was conditioned on the first frame only.  Never inferred from the arm
            name -- it is the file the model was actually handed.
        has_image_pos_emb: ``pipe.dit.has_image_pos_emb``, read off the built pipeline at
            generation time, or None when it could not be read (dry run, CSV-only mode).
            This is the diagnostic for whether the Wan2.2-I2V-A14B checkpoint is really
            competent at last-frame conditioning: the vendored image embedder only folds
            the answer frame into ``clip_context`` when it is True.  A clip that ignores
            the end frame is the measured answer, not a bug to hide.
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
        backend: Registry key of the generator that produced the clip (``goalforce``).
        backend_family: Model family of that generator (``wan2.2``), the field the two-arm
            agreement report keys on.  NOT ``family``, which is the VBVR item code.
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
    end_image: str | None = None
    has_image_pos_emb: bool | None = None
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
    backend: str = ""
    backend_family: str = ""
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
            "end_image": self.end_image,
            "has_image_pos_emb": self.has_image_pos_emb,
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
            "backend": self.backend,
            "backend_family": self.backend_family,
            "calibration_id": self.calibration_id,
            "expected_blob_path": self.expected_blob_path,
            "blob_end_in_frame": self.blob_end_in_frame,
            "created_at": self.created_at,
        }


@dataclass
class Provenance:
    """Run-wide facts stamped into every clip report.

    ``backend`` and ``backend_family`` are what make the two-arm GT comparison readable:
    a clip's model FAMILY is the fact the validity argument turns on (see
    ``docs/model-family-decision.md`` section 3), and ``report_passk.build_agreement_section``
    reports ``family_independence: UNVERIFIED`` unless it can read that family off the run
    rather than take the caller's word for it.  The key is ``backend_family``, never a bare
    ``family``: ``ClipReport`` already uses ``family`` for the VBVR item code (``O-24``), and
    it is spread as ``ClipReport(family=..., **provenance.to_dict())``, so a bare key would
    both collide at construction and silently report the item code as the model family.
    """

    goal_force_commit: str
    ckpt_sha256: str | None
    torch_version: str
    gpu_product: str
    torch_fallback: int
    run_name: str
    backend: str = ""
    backend_family: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Return the provenance as a JSON-serialisable mapping."""
        return {
            "goal_force_commit": self.goal_force_commit,
            "ckpt_sha256": self.ckpt_sha256,
            "torch_version": self.torch_version,
            "gpu_product": self.gpu_product,
            "torch_fallback": self.torch_fallback,
            "run_name": self.run_name,
            "backend": self.backend,
            "backend_family": self.backend_family,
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
    """Holds the generator backend and run-wide provenance."""

    def __init__(self, args: argparse.Namespace) -> None:
        """Build the backend and gather provenance; the model is built on demand.

        The backend imports the vendored stack on first use, so a ``--dry-run`` on a
        machine without torch falls back to the CSV-only dataset exactly as before.

        Args:
            args: Parsed CLI arguments.
        """
        self.args = args
        # The import is injected through this module's own ``import_goal_force`` rather
        # than bound at class-definition time, so a caller that stubs the vendored stack
        # here still sees the stub through the backend.
        self.backend = GoalForceBackend.from_args(
            args, import_fn=lambda directory: import_goal_force(directory)
        )
        # Reading ``device`` imports the vendored stack, so an env failure surfaces here
        # rather than inside the first clip's per-clip exception handler.
        self.device = self.backend.device
        self.provenance = Provenance(
            goal_force_commit=goal_force_commit(args.goal_force),
            ckpt_sha256=checkpoint_sha256(args.ckpt),
            torch_version=(
                self.backend.torch.__version__ if self.backend.torch is not None else "none"
            ),
            gpu_product=self.backend.gpu_product,
            torch_fallback=int(args.torch_fallback),
            run_name=args.out.name,
            backend=self.backend.name,
            backend_family=self.backend.family,
        )
        self.consecutive_oom = 0
        logger.info("provenance %s", json.dumps(self.provenance.to_dict()))
        logger.info("backend %s (family %s)", self.backend.name, self.backend.family)
        logger.info(
            "diffsynth %s (shimmed: %s)", self.backend.gf.diffsynth_file, self.backend.gf.shimmed
        )

    @property
    def gf(self) -> GoalForce:
        """The vendored symbols, kept as an attribute for callers that predate the seam."""
        return self.backend.gf

    def pipeline(self) -> Any:
        """Return the pipeline, building it on first use."""
        return self.backend.pipeline()

    def negative_prompt(self, family_dir: Path) -> str:
        """Return the family's negative prompt, or the Wan default."""
        path = family_dir / "negative_prompt.txt"
        if path.is_file() and path.read_text().strip():
            return path.read_text().strip()
        return WAN_NEGATIVE_PROMPT

    def load_end_image(self, path: Path | None) -> Any | None:
        """Open the answer frame that will be pinned as the clip's last frame.

        Args:
            path: Answer-frame path, or None for first-frame-only conditioning.

        Returns:
            An RGB PIL image, or None when ``path`` is None.

        Raises:
            FileNotFoundError: When the path is given but missing -- an endpoint arm with
                no answer frame must fail loudly, not fall back to a first-frame-only clip
                filed under the endpoint arm.
        """
        if path is None:
            return None
        from PIL import Image

        path = Path(path)
        if not path.is_file():
            raise FileNotFoundError(
                f"{path}: the endpoint arm needs an answer frame; render it first "
                "(the terminal state, composited from the item's stored latent state)"
            )
        image = Image.open(path).convert("RGB")
        if image.size != (WIDTH, HEIGHT):
            logger.warning(
                "%s: answer frame is %dx%d, not %dx%d -- the backend will resize it, "
                "which MOVES the answer",
                path,
                image.size[0],
                image.size[1],
                WIDTH,
                HEIGHT,
            )
        return image

    def new_report(
        self, family: str, arm: str, seed: int, row: dict[str, str], negative: str, **extra: Any
    ) -> ClipReport:
        """Return a report pre-filled with run-wide provenance."""
        # The dataset-build failure path builds a report from an EMPTY row so the run
        # records which arm could not start; ``expected_blob_path`` raises KeyError on one.
        # Reported as a defect: before this guard, any dataset-build failure crashed the
        # whole family instead of writing the failed report it was written to write.
        blob = expected_blob_path(row) if "projectile_force_magnitude" in row else None
        in_frame: bool | None = None
        if blob and blob.get("direct_force"):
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
        end_image_path: Path | None = None,
    ) -> list[Any] | None:
        """Generate (or dry-run) one clip into ``directory`` and write its report.

        Every exception is caught, logged and recorded so the batch continues.

        Args:
            report: Pre-filled report.
            dataset: The arm's dataset.
            row_index: Row to generate.
            directory: Clip directory.
            use_controlnet: False for NO-CAUSE and ENDPOINT.
            end_image_path: The answer frame to pin as the clip's last frame, or None.
                It is OPENED even on a dry run, so ``--dry-run`` exercises the endpoint
                path -- a missing or unreadable answer frame is caught without a GPU.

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
                self.backend.save_control_signal(item["control_video"], control_path)
                report.control_signal = str(control_path)
            end_image = self.load_end_image(end_image_path)
            if end_image is not None:
                report.end_image = str(end_image_path)
            if self.args.dry_run:
                report.status = "dry_run"
            else:
                # ``item`` already carries the plate the vendored dataset loaded and
                # fitted, so the backend uses that verbatim and this path is provenance
                # only -- it names the file the CSV row pointed at.
                plate_png = (
                    self.args.input_root
                    / report.family
                    / "images"
                    / str(report.csv_row.get("image", "plate.png"))
                )
                frames = self.backend.generate(
                    plate_png=plate_png,
                    prefix_frames=None,
                    prompt=report.caption,
                    negative_prompt=report.negative_prompt,
                    seed=report.seed,
                    num_frames=NUM_FRAMES,
                    height=HEIGHT,
                    width=WIDTH,
                    end_image=end_image,
                    item=item,
                    use_controlnet=use_controlnet,
                )
                stats = self.backend.last_stats()
                report.elapsed_s = stats.elapsed_s
                report.peak_vram_gb = stats.peak_vram_gb
                report.vram_limit_gb = stats.extra.get("vram_limit_gb")
                report.has_image_pos_emb = stats.extra.get("has_image_pos_emb")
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
                self.backend.save_video(frames, output, fps=FPS)
                report.output = str(output)
                report.status = "generated"
                logger.info(
                    "%s/%s seed %d -> %s (%.0fs, peak VRAM %.1f GB, end_image=%s, "
                    "has_image_pos_emb=%s)",
                    report.family,
                    report.arm,
                    report.seed,
                    output,
                    stats.elapsed_s,
                    stats.peak_vram_gb,
                    report.end_image is not None,
                    report.has_image_pos_emb,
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
            if not self.args.dry_run:
                self.backend.empty_cache()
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
            "endpoint": args.seeds_endpoint,
            "endpoint_cause": args.seeds_endpoint_cause,
            "cause": args.seeds_cause,
            "wrong": args.seeds_wrong,
            "nocause": args.seeds_nocause,
        }
        plan = build_seed_plan(args.arms, args.seed_base, counts)
        logger.info("%s: %d clips planned: %s", family, len(plan), plan)

        end_image_path = answer_frame_path(args.input_root, family, args.answer_frame_name)
        wants_end_image = any(arm_uses_end_image(arm) for arm, _ in plan)
        if wants_end_image and not end_image_path.is_file():
            # Fail the endpoint arms here rather than per clip, so the run says ONCE what
            # is missing instead of burying it in n identical tracebacks.
            logger.error(
                "%s: no answer frame at %s; the endpoint arms cannot run", family, end_image_path
            )
        elif wants_end_image:
            logger.info("%s: endpoint arms pin %s as the last frame", family, end_image_path)

        datasets: dict[str, tuple[Any, list[dict[str, str]]] | Exception] = {}
        for arm in dict.fromkeys(arm for arm, _ in plan):
            csv_path = family_dir / ARM_CSV[arm]
            try:
                if arm_uses_end_image(arm) and not end_image_path.is_file():
                    raise FileNotFoundError(
                        f"{end_image_path}: the {arm} arm needs an answer frame"
                    )
                rows = read_csv_rows(csv_path)
                dataset = self.backend.dataset(family_dir, csv_path)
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
                self.run_one(
                    report,
                    dataset,
                    row_index,
                    directory,
                    use_controlnet=arm_uses_controlnet(arm),
                    end_image_path=end_image_path if arm_uses_end_image(arm) else None,
                )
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
        dataset = self.backend.dataset(family_dir, csv_path)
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
                table["vae_roundtrip"] = self.backend.vae_roundtrip(plate, calib_root)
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
    parser.add_argument(
        "--family",
        default=None,
        help="registry key to run; the four smoke families or a ccnf_items.RESTAGE_KEYS staging",
    )
    parser.add_argument(
        "--allow-unregistered-nocause",
        action="store_true",
        help=(
            "Permit a safe input-directory key that is not in the CCNF registry, but only "
            "when --arms nocause. This is for plain-I2V visual-prompt probes that have no "
            "force layout and must never enable the ControlNet arms."
        ),
    )
    parser.add_argument(
        "--index", type=int, default=None, help=f"0..{len(FAMILIES) - 1} into {FAMILIES}"
    )
    parser.add_argument(
        "--arms",
        default=",".join(DEFAULT_ARMS),
        help=(
            f"comma-separated subset of {list(ARMS)}; defaults to {list(DEFAULT_ARMS)} so "
            "an existing run resumes unchanged. The endpoint arms pin the answer frame as "
            "the clip's last frame: `endpoint` is that alone (ControlNet OFF), "
            "`endpoint_cause` is that plus the impulse"
        ),
    )
    parser.add_argument("--seeds-endpoint", type=int, default=4)
    parser.add_argument("--seeds-endpoint-cause", type=int, default=4)
    parser.add_argument("--seeds-cause", type=int, default=8)
    parser.add_argument("--seeds-wrong", type=int, default=4)
    parser.add_argument("--seeds-nocause", type=int, default=4)
    parser.add_argument(
        "--answer-frame-name",
        default=ANSWER_FRAME_NAME,
        help=(
            "file name of the answer frame, looked up in <input-root>/<family>/ and then "
            "in <input-root>/<family>/images/ (render_answer_frame.py writes the first)"
        ),
    )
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

    args.arms = [arm.strip() for arm in args.arms.split(",") if arm.strip()]
    unknown = sorted(set(args.arms) - set(ARMS))
    if unknown:
        parser.error(f"unknown arm(s) {unknown}")
    if args.index is not None and args.family is not None:
        parser.error("give --family or --index, not both")
    if args.index is not None:
        if not 0 <= args.index < len(FAMILIES):
            parser.error(f"--index {args.index} out of range 0..{len(FAMILIES) - 1}")
        args.families = [FAMILIES[args.index]]
    elif args.family is not None:
        if args.family not in SELECTABLE:
            safe_key = Path(args.family).name == args.family and args.family not in {"", ".", ".."}
            if not args.allow_unregistered_nocause:
                parser.error(
                    f"unregistered --family {args.family!r}; pass "
                    "--allow-unregistered-nocause for a plain-I2V probe"
                )
            if args.arms != ["nocause"]:
                parser.error("an unregistered family is restricted to exactly --arms nocause")
            if not safe_key:
                parser.error("an unregistered family must be one safe directory name")
        args.families = [args.family]
    else:
        args.families = list(FAMILIES)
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
