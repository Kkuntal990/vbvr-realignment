"""Measure an Omni draw against its guide: cuts, camera, motion, outcome and appearance change.

Per the owner's 2026-09-25 decision the Blender clip is a *design* reference, so object appearance
may legitimately change. Nothing here compares pixels of objects. Every measure compares
where and when things change, which survives a restyle:

* **cuts**: consecutive-frame structural similarity in the draw, relative to the guide's own
  consecutive-frame similarity at the same moment (Omni is multi-shot by default);
* **camera**: drift of the draw's static background away from its own first frame (we asked for
  a tripod shot);
* **motion**: per-cell motion energy over time in the draw vs the guide, on a coarse grid over the
  whole 16:9 frame: where motion happens (IoU of active cells), motion outside the guide's
  active cells (added or misplaced movers), and whether it happens at the same time;
* **window**: motion in the draw before the guide starts moving or after it has come to rest
  (measured 2026-09-25 on O-24: both invented events, a wobble and a ninth domino, came in the
  render's four-second still tail);
* **outcome**: the change field last-vs-first (Natural EvalKit's adaptive detector) in the draw vs
  the guide, inside the content box: what ended up different from the start. Each clip is
  compared with its own first frame, so a restyle does not register; the draw's change outside
  the guide's (``outcome_extra``: a third domino fell) and the guide's change the draw lacks
  (``outcome_missing``: a fallen domino stood back up) are measured separately. On the three
  O-24 draws: correct ending 0.15/0.00, third domino 0.46/0.00, re-stood + ninth 0.26/0.24;
* **appearance**: how much the draw's first frame differs from the guide's (a near-identity draw
  is a realism failure, measured 2026-09-25 on O-24).

Thresholds are **provisional** until calibrated on the control battery (plan §4.1); ``verdicts``
are flags for review, not rejections.
"""

import json
import logging
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from think_gen.natural_evalkit.change import change_field, dilate
from think_gen.natural_evalkit.video import ssim_gray, to_lab
from think_gen.omni_photoreal import prepare

logger = logging.getLogger(__name__)

WORK_W, WORK_H = 320, 180
GRID = (16, 9)  # columns x rows over the 16:9 frame
PROVISIONAL = {
    "cut_ssim_drop": 0.35,  # draw consecutive SSIM below guide's by more than this = cut
    "camera_drift_px": 12.0,  # at 320x180
    "motion_iou_min": 0.35,
    "extra_motion_max": 0.35,
    "timing_corr_min": 0.5,
    "outcome_extra_max": 0.30,  # share of the draw's end-vs-start change outside the guide's
    "outcome_missing_max": 0.15,  # share of the guide's end-vs-start change the draw lacks
    "appearance_min": 0.15,  # 1 - SSIM(first frames); below = barely restyled
    "window_grace_s": 0.5,  # draw motion allowed this long before/after the guide's motion
    "outside_window_max": 0.10,  # share of the draw's motion outside the guide's motion window
}
# Owner rule 2026-09-25: "we do not need pixel perfection in color or even the motion; it should be
# similar to the abstract/blender motion and physically make sense." These bars flag only GROSS
# failures; the pixel-level readings above become notes, and the semantic judgment (similar motion,
# plausible physics, same outcome) is the paired review's job.
GROSS = {
    "camera_drift_px": 40.0,  # an eighth of the 320 px frame: a real reframing, not handheld drift
    "invented_event_share": 0.25,  # share of motion after the guide came to rest (1 s grace)
    "invented_grace_s": 1.0,
    "outcome_far": 0.45,  # end-vs-start change outside / missing from the guide's, either way
}


def load(video: Path, count: int | None = None) -> list[np.ndarray]:
    """Frames at 320x180, resampled by time to ``count`` frames when given."""
    frames = [
        cv2.resize(f, (WORK_W, WORK_H), interpolation=cv2.INTER_AREA)
        for f in prepare.read_frames(video)
    ]
    if count is not None and len(frames) != count:
        picks = np.linspace(0, len(frames) - 1, count).round().astype(int)
        frames = [frames[i] for i in picks]
    return frames


def consecutive_ssim(frames: list[np.ndarray]) -> np.ndarray:
    """SSIM between each frame and the previous one (index 0 = 1.0)."""
    out = np.ones(len(frames), np.float32)
    for t in range(1, len(frames)):
        out[t] = ssim_gray(frames[t - 1], frames[t])
    return out


def camera_drift(frames: list[np.ndarray], static: np.ndarray | None = None) -> float:
    """Largest translation (px at 320x180) of the static scene vs frame 0 (phase correlation).

    ``static`` (H, W) marks where the guide never moves; everything else is replaced by the
    frame's mean first, so a large moving object (a curtain sweeping the frame on G-21) is not
    read as camera motion.
    """

    def prep(frame: np.ndarray) -> np.ndarray:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32)
        if static is not None and static.any():
            gray = np.where(static, gray, float(gray[static].mean()))
        return gray

    base = prep(frames[0])
    window = cv2.createHanningWindow(base.shape[::-1], cv2.CV_32F)
    worst = 0.0
    for frame in frames[:: max(1, len(frames) // 24)]:
        (dx, dy), _ = cv2.phaseCorrelate(base, prep(frame), window)
        worst = max(worst, float(np.hypot(dx, dy)))
    return worst


def motion_grid(frames: list[np.ndarray]) -> np.ndarray:
    """(T, rows, cols) fraction of each cell changing vs the previous frame (adaptive mask)."""
    cols, rows = GRID
    labs = [to_lab(f) for f in frames]
    out = np.zeros((len(frames), rows, cols), np.float32)
    for t in range(1, len(frames)):
        diff = labs[t] - labs[t - 1]
        de = np.sqrt((diff * diff).sum(axis=-1))
        sub = de[::2, ::2]
        med = float(np.median(sub))
        mad = float(np.median(np.abs(sub - med))) * 1.4826
        mask = (de > max(10.0, min(med + 6 * mad, 40.0))).astype(np.float32)
        out[t] = cv2.resize(mask, (cols, rows), interpolation=cv2.INTER_AREA)
    return out


def active_cells(grid: np.ndarray, frac: float = 0.2) -> np.ndarray:
    """Cells whose total motion is at least ``frac`` of the busiest cell's."""
    total = grid.sum(axis=0)
    return total >= frac * total.max() if total.max() > 0 else np.zeros_like(total, bool)


def iou(a: np.ndarray, b: np.ndarray) -> float:
    """Intersection over union of two boolean arrays (1.0 when both are empty)."""
    union = np.logical_or(a, b).sum()
    return float(np.logical_and(a, b).sum() / union) if union else 1.0


def motion_window(series: np.ndarray, floor: float = 0.02) -> tuple[int, int] | None:
    """First and last frame whose motion energy exceeds ``floor`` (None if nothing moves)."""
    moving = np.nonzero(series > floor)[0]
    return (int(moving[0]), int(moving[-1])) if len(moving) else None


def content_crop(frame: np.ndarray) -> np.ndarray:
    """The square Blender content region of a 320x180 frame."""
    x, y, w, h = prepare.content_box()
    s = WORK_W / prepare.OUT_W
    return frame[int(y * s) : int((y + h) * s), int(x * s) : int((x + w) * s)]


def measure(guide: Path, draw: Path) -> dict[str, Any]:
    """All measures and provisional flags for one draw.

    Args:
        guide: The guide video the draw was made from.
        draw: Omni's output video.

    Returns:
        JSON-serialisable measures plus ``flags`` (names of provisional bars crossed).
    """
    g = load(guide)
    d = load(draw, count=len(g))
    bars = PROVISIONAL

    g_ssim, d_ssim = consecutive_ssim(g), consecutive_ssim(d)
    drop = g_ssim - d_ssim
    cut_frames = [int(t) for t in np.nonzero(drop > bars["cut_ssim_drop"])[0]]

    g_grid, d_grid = motion_grid(g), motion_grid(d)
    moving_cells = cv2.dilate((g_grid.sum(axis=0) > 0).astype(np.uint8), np.ones((3, 3), np.uint8))
    static = cv2.resize(1 - moving_cells, (WORK_W, WORK_H), interpolation=cv2.INTER_NEAREST) > 0
    static_share = float(static.mean())
    drift: float | None = None
    if static_share >= 0.2:  # too little still scene to anchor a camera estimate (G-21 curtain)
        drift = max(0.0, camera_drift(d, static) - camera_drift(g, static))
    g_active, d_active = active_cells(g_grid), active_cells(d_grid)
    halo = cv2.dilate(g_active.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    d_total = d_grid.sum(axis=0)
    extra = float(d_total[~halo].sum() / d_total.sum()) if d_total.sum() > 0 else 0.0
    g_series, d_series = g_grid.sum(axis=(1, 2)), d_grid.sum(axis=(1, 2))
    timing = (
        float(np.corrcoef(g_series, d_series)[0, 1])
        if g_series.std() > 0 and d_series.std() > 0
        else 0.0
    )

    window = motion_window(g_series)
    wide = np.ones(len(d_series), bool)
    if window is not None:
        wide_grace = int(round(GROSS["invented_grace_s"] * 24))
        wide[max(0, window[0] - wide_grace) : window[1] + wide_grace + 1] = False
    invented_share = (
        float(d_series[wide].sum() / d_series.sum()) if float(d_series.sum()) > 0 else 0.0
    )
    grace = int(round(bars["window_grace_s"] * 24))
    outside = np.ones(len(d_series), bool)
    if window is not None:
        outside[max(0, window[0] - grace) : window[1] + grace + 1] = False
    d_sum = float(d_series.sum())
    outside_share = float(d_series[outside].sum() / d_sum) if d_sum > 0 else 0.0
    invented = [int(t) for t in np.nonzero(outside & (d_series > 0.02))[0]]

    g_field = change_field(to_lab(content_crop(g[-1])), to_lab(content_crop(g[0])), min_area=6)
    d_field = change_field(to_lab(content_crop(d[-1])), to_lab(content_crop(d[0])), min_area=6)
    outcome = iou(dilate(g_field.mask, 3), dilate(d_field.mask, 3))
    outcome_extra = float(
        (d_field.mask & ~dilate(g_field.mask, 4)).sum() / max(1, d_field.mask.sum())
    )
    outcome_missing = float(
        (g_field.mask & ~dilate(d_field.mask, 4)).sum() / max(1, g_field.mask.sum())
    )

    appearance = 1.0 - ssim_gray(g[0], d[0])

    result = {
        "frames": len(g),
        "cut_frames": cut_frames,
        "camera_drift_px": None if drift is None else round(drift, 2),
        "static_share": round(static_share, 3),
        "motion_iou": round(iou(g_active, d_active), 3),
        "extra_motion": round(extra, 3),
        "timing_corr": round(timing, 3),
        "guide_motion_window": list(window) if window else None,
        "outside_window_share": round(outside_share, 3),
        "outside_window_frames": invented[:40],
        "outcome_iou": round(outcome, 3),
        "outcome_extra": round(outcome_extra, 3),
        "outcome_missing": round(outcome_missing, 3),
        "outcome_components": [len(g_field.components), len(d_field.components)],
        "appearance_change": round(appearance, 3),
        "bars": bars,
    }
    result["invented_event_share"] = round(invented_share, 3)
    flags = []  # gross failures only (owner rule); ``notes`` keep the pixel-level readings
    if cut_frames:
        flags.append("cut")
    if drift is not None and drift > GROSS["camera_drift_px"]:
        flags.append("camera_reframed")
    if invented_share > GROSS["invented_event_share"]:
        flags.append("invented_event")
    if max(outcome_extra, outcome_missing) > GROSS["outcome_far"]:
        flags.append("ending_far_off")
    notes = []
    if drift is not None and drift > bars["camera_drift_px"]:
        notes.append("camera_moved")
    if result["motion_iou"] < bars["motion_iou_min"]:
        notes.append("motion_elsewhere")
    if extra > bars["extra_motion_max"]:
        notes.append("extra_motion")
    if timing < bars["timing_corr_min"]:
        notes.append("timing")
    if outside_share > bars["outside_window_max"]:
        notes.append("motion_outside_window")
    if outcome_extra > bars["outcome_extra_max"]:
        notes.append("outcome_extra_change")
    if outcome_missing > bars["outcome_missing_max"]:
        notes.append("outcome_missing_change")
    if appearance < bars["appearance_min"]:
        notes.append("barely_restyled")
    result["flags"] = flags
    result["notes"] = notes
    result["gross_bars"] = GROSS
    return result


def measure_attempt(attempt: Path) -> dict[str, Any]:
    """Measure ``attempt/omni.mp4`` against the guide it was made from; save ``gates.json``."""
    record_path = attempt / "result.json"
    record = json.loads(record_path.read_text()) if record_path.exists() else {}
    relative = record.get("guide")
    guide = attempt.parent / (relative if isinstance(relative, str) else "guide/guide.mp4")
    result = measure(guide, attempt / "omni.mp4")
    (attempt / "gates.json").write_text(json.dumps(result, indent=1))
    return result
