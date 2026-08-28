#!/usr/bin/env python3
"""The ANSWER FRAME: the natural final frame showing an item's answer, as one still image.

Endpoint conditioning pins the two frames VBVR-EvalKit actually scores -- the first frame
(the plate we hold) and the last frame (the answer).  This module builds the second one.

The construction is *not* new code.  ``ccnf_make_natural_controls`` already warps the
plate's own object crops along the analytic motion and inpaints the vacated region, and the
**last frame of that construction is exactly the answer frame**; this module calls
``build_frames`` and takes ``frames[-1]``, so there are never two implementations that have
to agree.  Everything else here is provenance and a self-check.

(Where ``controls/natural_positive.mp4`` was itself built by that builder the answer frame
is its last frame up to H.264 loss.  It is NOT for ``O-32`` and ``O-15``, whose shipped
positives are a VACE clip and an Arm C clip -- which is what makes the self-check below a
real test rather than a tautology: the O-32 positive's own ball rests 31.6 px from the
analytic endpoint.)

Per family (all of it inherited from the control builder):

* ``O-32`` / ``O-32__physics_ramp`` -- the ball crop translated to the end of
  ``expected.path`` (= ``expected.endpoint_xy``), its start position plate-inpainted.
* ``O-15`` -- the ball crop at the endpoint after its bounces, start inpainted.
* ``O-24`` -- the expected ``fallen`` dominoes rotated flat (80 deg) about their base
  corners, their standing footprints inpainted; the standing dominoes untouched.
* ``G-21`` (all three stagings) -- the occluder translated below the frame, the region it
  covered filled from the plate rows just under it; the three objects untouched.

Self-check (``--self-check``, on by default).  A rendered frame is only trustworthy if the
instrument that will judge the generated clips reads it as the answer, so G3 is run twice:

1. ``positive_tail`` -- the item's gate-passing ``controls/natural_positive.mp4`` with its
   last ``--tail-frames`` frames replaced by this answer frame.  This is the decisive one:
   real dynamics, our final state.  **G3 must PASS.**
2. ``degenerate`` -- ``[plate] * (n-1) + [answer_frame]``.  Reported for completeness, but
   G3 also asserts things no still image can carry (O-24's fall order, O-15's reflection
   order, O-32's 8-frame rest), so a FAIL here is read against ``dynamic_g3_assertions``.

``--fill-mode`` is the one place this module may leave the control builder's pixels.
``control`` (default) is byte-identical to the natural positive's last frame.
``clean_band`` repaints a G-21 occluder footprint from a shadow-free band: ``build_g21``
tiles the 24 rows directly under the occluder and on these plates those rows are the
contact-shadow ramp, which paints a striped panel where a plain wall belongs.  Both modes
pass the self-check; ``clean_band`` is the better *conditioning image*, ``control`` the
better *verification artefact*.

Outputs ``answer_frame.png`` and ``answer_frame.json`` in the item directory.

Example:
    python scripts/natural_alt/render_answer_frame.py --input-root outputs/natural-alt/input
    python scripts/natural_alt/render_answer_frame.py --key O-32 --out /tmp/o32_answer.png
    python scripts/natural_alt/render_answer_frame.py --key G-21 --fill-mode clean_band
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ccnf_make_natural_controls as make  # noqa: E402
import gate_ccnf as gate  # noqa: E402

logger = logging.getLogger(__name__)

SCHEMA = "ccnf-answer-frame/v1"
PNG_NAME = "answer_frame.png"
JSON_NAME = "answer_frame.json"
POSITIVE_NAME = make.POSITIVE_NAME
DEFAULT_INPUT_ROOT = Path("outputs/natural-alt/input")
BUILDER = "ccnf_make_natural_controls.build_frames[-1]"

# ``make.inpaint`` dilates its mask by this radius before cv2.INPAINT_TELEA(radius 5).
INPAINT_DILATE_PX = 3
INPAINT_RADIUS_PX = 5
# ``_slide_ball`` masks the ball crop with this much slack around the fitted radius.
BALL_MASK_SLACK_PX = 1.5
# ``build_g21`` tiles at most this many rows from under the occluder to fill its footprint.
DOOR_FILL_BAND_PX = 24
# ``--fill-mode clean_band`` searches this far below the occluder for a shadow-free band.
CLEAN_BAND_MAX_OFFSET_PX = 120
CLEAN_BAND_STEP_PX = 2
FILL_MODES = ("control", "clean_band")
# How many trailing frames of the positive control the self-check replaces.  8 is
# FROZEN_THRESHOLDS['o32_rest_frames'] -- replacing fewer leaves the control's own rest
# window straddling two endpoints and manufactures a motion reading (measured: the O-32
# VACE positive rests 31.6 px from the analytic endpoint, so a 1-frame swap reads
# 'still moving' about the control, not about this frame).
DEFAULT_TAIL_FRAMES = int(gate.FROZEN_THRESHOLDS["o32_rest_frames"])

# G3 assertions that a still image cannot satisfy, so a static self-check clip cannot pass.
DYNAMIC_G3_ASSERTIONS: dict[str, tuple[str, ...]] = {
    "O-24": ("fall order: domino 1 must start falling strictly before domino 2",),
    "O-32": ("rest: the ball must not move over the last 8 frames",),
    "O-15": ("wall-contact order: 6 reflections must be observed in sequence",),
    "G-21": (),
}


@dataclass
class AnswerFrame:
    """One rendered answer frame plus how it was built and how it measured."""

    key: str
    family: str
    variant: str
    input_dir: Path
    image: np.ndarray
    answer: str
    n_frames: int
    construction: dict[str, Any]
    builder_meta: dict[str, Any]
    fill_mode: str = "control"
    png_path: Path | None = None
    json_path: Path | None = None
    sha256: str | None = None
    self_check: dict[str, Any] = field(default_factory=dict)

    @property
    def pil(self) -> Image.Image:
        """The frame as an RGB ``PIL.Image``."""
        return Image.fromarray(cv2.cvtColor(self.image, cv2.COLOR_BGR2RGB))

    def to_dict(self) -> dict[str, Any]:
        """JSON record of the frame (never the pixels)."""
        return {
            "schema": SCHEMA,
            "key": self.key,
            "family": self.family,
            "variant": self.variant,
            "input_dir": str(self.input_dir),
            "png": str(self.png_path) if self.png_path else None,
            "sha256": self.sha256,
            "size": [int(self.image.shape[1]), int(self.image.shape[0])],
            "builder": BUILDER,
            "n_frames": self.n_frames,
            "fill_mode": self.fill_mode,
            "answer": self.answer,
            "construction": gate._jsonable(self.construction),
            "builder_meta": gate._jsonable(self.builder_meta),
            "self_check": gate._jsonable(self.self_check),
        }


# ---------------------------------------------------------------------------------------
# Provenance
# ---------------------------------------------------------------------------------------


def _rect(name: str, bbox: Sequence[float], role: str = "") -> dict[str, Any]:
    x0, y0, x1, y1 = (float(v) for v in bbox)
    return {"name": name, "role": role, "kind": "rect", "bbox": [x0, y0, x1, y1]}


def _circle(name: str, centre: Sequence[float], radius: float, role: str = "") -> dict[str, Any]:
    return {
        "name": name,
        "role": role,
        "kind": "circle",
        "centre_xy": [float(centre[0]), float(centre[1])],
        "radius_px": float(radius),
    }


def _inpaint_record(region: dict[str, Any]) -> dict[str, Any]:
    record = dict(region)
    record.update(
        {
            "method": "cv2.INPAINT_TELEA",
            "dilate_px": INPAINT_DILATE_PX,
            "inpaint_radius_px": INPAINT_RADIUS_PX,
        }
    )
    return record


def _dominoes_by_index(inputs: gate.ItemInputs) -> dict[int, dict[str, Any]]:
    out: dict[int, dict[str, Any]] = {}
    for obj in inputs.objects:
        name = str(obj.get("name", ""))
        if name.startswith("domino"):
            out[int(name.rsplit("_", 1)[-1])] = obj
    return out


def _construction_o24(inputs: gate.ItemInputs) -> dict[str, Any]:
    """Rotate the expected fallen dominoes flat about their base corners; inpaint behind."""
    dominoes = _dominoes_by_index(inputs)
    fallen = [int(i) for i in inputs.expected.get("fallen", [])]
    direction = -1 if str(inputs.expected.get("fall_direction", "right")) == "left" else 1
    crops, transforms, inpaints = [], [], []
    for index in fallen:
        obj = dominoes[index]
        x0, y0, x1, y1 = (float(v) for v in obj["bbox"])
        pivot = (x1, y1) if direction >= 0 else (x0, y1)
        angle = -direction * make.FALL_END_ANGLE_DEG
        matrix = cv2.getRotationMatrix2D(pivot, angle, 1.0)
        crops.append(_rect(str(obj["name"]), obj["bbox"], str(obj.get("role", ""))))
        transforms.append(
            {
                "name": str(obj["name"]),
                "kind": "rotate",
                "pivot_xy": [pivot[0], pivot[1]],
                "angle_deg": float(angle),
                "fall_direction": "left" if direction < 0 else "right",
                "matrix": [[float(v) for v in row] for row in matrix],
            }
        )
        inpaints.append(_inpaint_record(_rect(str(obj["name"]), obj["bbox"], "vacated footprint")))
    untouched = [
        str(dominoes[i]["name"])
        for i in sorted(int(i) for i in inputs.expected.get("standing", []))
    ]
    return {
        "source_image": "images/plate.png",
        "source_crops": crops,
        "transforms": transforms,
        "inpaint_regions": inpaints,
        "fill_regions": [],
        "untouched": untouched,
        "paste_order": [str(dominoes[i]["name"]) for i in sorted(fallen, reverse=True)],
    }


def _construction_g21(inputs: gate.ItemInputs) -> dict[str, Any]:
    """Translate the occluder out of the bottom of the frame; tile-fill what it covered."""
    height, _ = inputs.plate.shape[:2]
    door = next(o for o in inputs.objects if o.get("role") == "occluder")
    x0, y0, x1, y1 = (int(v) for v in door["bbox"])
    travel = float(height - y0)
    band_h = int(min(DOOR_FILL_BAND_PX, height - y1))
    fill = {
        "name": str(door["name"]),
        "kind": "tile_fill",
        "region_bbox": [float(x0), float(y0), float(x1), float(y1)],
        "source_band_bbox": [float(x0), float(y1), float(x1), float(y1 + max(band_h, 1))],
        "band_height_px": band_h,
        "mirrored_tiling": band_h > 0,
        "note": (
            "rows just below the occluder, tiled upward with alternate rows flipped"
            if band_h > 0
            else "no band below the occluder; the last row under it is repeated"
        ),
    }
    return {
        "source_image": "images/plate.png",
        "source_crops": [_rect(str(door["name"]), door["bbox"], "occluder")],
        "transforms": [
            {
                "name": str(door["name"]),
                "kind": "translate",
                "delta_xy": [0.0, travel],
                "travel_px": travel,
                "exits_frame": True,
                "matrix": [[1.0, 0.0, 0.0], [0.0, 1.0, travel]],
            }
        ],
        "inpaint_regions": [],
        "fill_regions": [fill],
        "untouched": [
            str(o["name"])
            for o in inputs.objects
            if o.get("role") == "static" and o.get("name") != "table"
        ],
        "paste_order": [str(door["name"])],
    }


# ---------------------------------------------------------------------------------------
# Optional clean-band refill (G-21 only)
# ---------------------------------------------------------------------------------------


def _tile_band(band: np.ndarray, rows: int) -> np.ndarray:
    """Tile ``band`` upward to ``rows`` with alternate copies flipped (``build_g21``'s rule)."""
    tiles: list[np.ndarray] = []
    flip = False
    while sum(t.shape[0] for t in tiles) < rows:
        tiles.append(band[::-1] if flip else band)
        flip = not flip
    return np.concatenate(tiles, axis=0)[:rows][::-1]


def flattest_band_offset(
    plate: np.ndarray,
    x0: int,
    x1: int,
    y1: int,
    band_h: int,
    max_offset: int = CLEAN_BAND_MAX_OFFSET_PX,
    step: int = CLEAN_BAND_STEP_PX,
) -> tuple[int, float]:
    """Offset below the occluder whose ``band_h``-row band varies least between rows.

    Args:
        plate: The fitted plate (BGR).
        x0: Left edge of the occluder.
        x1: Right edge of the occluder.
        y1: Bottom edge of the occluder.
        band_h: Band height in rows.
        max_offset: Deepest offset considered.
        step: Offset stride.

    Returns:
        ``(offset_px, flatness)`` where flatness is the summed absolute difference between
        consecutive row means -- 0 for a perfectly uniform band, large across a shadow ramp.
    """
    height = plate.shape[0]
    best, best_score = 0, None
    for offset in range(0, max_offset + 1, max(1, step)):
        top = y1 + offset
        if top + band_h > height:
            break
        rows = plate[top : top + band_h, x0:x1].reshape(band_h, -1).mean(axis=1)
        score = float(np.abs(np.diff(rows)).sum())
        if best_score is None or score < best_score:
            best, best_score = offset, score
    return best, float(best_score if best_score is not None else 0.0)


def apply_clean_band_fill(
    image: np.ndarray, inputs: gate.ItemInputs
) -> tuple[np.ndarray, dict[str, Any]]:
    """Refill a G-21 occluder footprint from a band clear of the occluder's contact shadow.

    ``build_g21`` tiles the 24 rows immediately under the occluder, and on these plates
    those rows ARE the shadow ramp (measured: mean 116 -> 222 over 24 rows on
    ``G-21__lab_scanner``), so tiling them paints a striped panel where a plain wall
    belongs.  This repaints the same region from the flattest band within
    ``CLEAN_BAND_MAX_OFFSET_PX`` rows below the occluder, tiled by the same rule.

    Args:
        image: The answer frame to repaint (BGR); not modified in place.
        inputs: The item's plate + layout.

    Returns:
        ``(image, record)``; the image is returned unchanged with an explanatory record
        when the family has no occluder footprint to refill.
    """
    if inputs.family != "G-21":
        return image, {"mode": "clean_band", "applied": False, "reason": "no occluder footprint"}
    height = inputs.plate.shape[0]
    door = next(o for o in inputs.objects if o.get("role") == "occluder")
    x0, y0, x1, y1 = (int(v) for v in door["bbox"])
    band_h = int(min(DOOR_FILL_BAND_PX, height - y1))
    if band_h <= 0:
        return image, {
            "mode": "clean_band",
            "applied": False,
            "reason": "no rows below the occluder",
        }
    offset, flatness = flattest_band_offset(inputs.plate, x0, x1, y1, band_h)
    _, baseline = flattest_band_offset(inputs.plate, x0, x1, y1, band_h, max_offset=0)
    out = image.copy()
    out[y0:y1, x0:x1] = _tile_band(inputs.plate[y1 + offset : y1 + offset + band_h, x0:x1], y1 - y0)
    record = {
        "mode": "clean_band",
        "applied": True,
        "region_bbox": [float(x0), float(y0), float(x1), float(y1)],
        "source_band_bbox": [
            float(x0),
            float(y1 + offset),
            float(x1),
            float(y1 + offset + band_h),
        ],
        "band_offset_px": int(offset),
        "band_height_px": band_h,
        "band_flatness": flatness,
        "band_flatness_at_offset_0": baseline,
        "changed_px": int(np.count_nonzero(np.any(out != image, axis=2))),
    }
    return out, record


def _construction_ball(inputs: gate.ItemInputs) -> dict[str, Any]:
    """Translate the ball crop to the end of the analytic path; inpaint its start disc."""
    ball = next(o for o in inputs.objects if o.get("role") == "projectile")
    radius = float(inputs.expected.get("ball_radius_fitted_px") or gate.object_radius(ball))
    mask_radius = radius + BALL_MASK_SLACK_PX
    centre = np.asarray(ball["centroid"], dtype=np.float64)
    path = np.asarray(gate.expected_path(inputs), dtype=np.float64)
    if len(path) < 2:
        raise ValueError(f"{inputs.family}: expected path has fewer than two points")
    end = path[-1]
    delta = end - centre
    declared = inputs.expected.get("endpoint_xy")
    endpoint_gap = (
        float(np.linalg.norm(end - np.asarray(declared, dtype=np.float64)))
        if declared is not None
        else None
    )
    return {
        "source_image": "images/plate.png",
        "source_crops": [_circle(str(ball["name"]), centre, mask_radius, "projectile")],
        "transforms": [
            {
                "name": str(ball["name"]),
                "kind": "translate",
                "delta_xy": [float(delta[0]), float(delta[1])],
                "from_xy": [float(centre[0]), float(centre[1])],
                "to_xy": [float(end[0]), float(end[1])],
                "matrix": [[1.0, 0.0, float(delta[0])], [0.0, 1.0, float(delta[1])]],
            }
        ],
        "inpaint_regions": [
            _inpaint_record(_circle(str(ball["name"]), centre, mask_radius, "vacated start disc"))
        ],
        "fill_regions": [],
        "untouched": [str(o["name"]) for o in inputs.objects if o.get("role") != "projectile"],
        "paste_order": [str(ball["name"])],
        "ball_radius_px": radius,
        "declared_endpoint_xy": (
            [float(declared[0]), float(declared[1])] if declared is not None else None
        ),
        "path_end_vs_declared_endpoint_px": endpoint_gap,
    }


_CONSTRUCTIONS = {
    "O-24": _construction_o24,
    "G-21": _construction_g21,
    "O-32": _construction_ball,
    "O-15": _construction_ball,
}


def construction_record(inputs: gate.ItemInputs) -> dict[str, Any]:
    """Describe how this family's answer frame is composited from the plate.

    Args:
        inputs: The item's plate + ``layout.json`` + ``fit.json``, from ``load_inputs``.

    Returns:
        Source crops, transforms, inpaint/fill regions and the untouched objects.

    Raises:
        ValueError: The family has no answer-frame construction.
    """
    builder = _CONSTRUCTIONS.get(inputs.family)
    if builder is None:
        raise ValueError(f"no answer-frame construction for family {inputs.family}")
    return builder(inputs)


# ---------------------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------------------


def build_answer_frame(
    input_dir: Path, n_frames: int = make.NUM_FRAMES, fill_mode: str = "control"
) -> AnswerFrame:
    """Render one item's answer frame (BGR) with its provenance, without touching disk.

    Args:
        input_dir: ``outputs/natural-alt/input/<KEY>``.
        n_frames: Frame count handed to the control builder; the answer frame is its last
            frame, so this only pins the schedule the builder interpolates over.
        fill_mode: ``control`` keeps the control builder's pixels byte for byte;
            ``clean_band`` repaints a G-21 occluder footprint from a shadow-free band
            (see ``apply_clean_band_fill``) and is a deliberate divergence from the
            natural positive control.

    Returns:
        The frame plus its construction record.

    Raises:
        ValueError: The family has no answer-frame construction, or ``fill_mode`` is not
            one of ``FILL_MODES``.
    """
    if fill_mode not in FILL_MODES:
        raise ValueError(f"fill_mode must be one of {FILL_MODES}, got {fill_mode!r}")
    input_dir = Path(input_dir)
    inputs = gate.load_inputs(input_dir)
    construction = construction_record(inputs)
    frames, builder_meta = make.build_frames(inputs, n_frames)
    image = np.ascontiguousarray(frames[-1])
    construction["fill_mode"] = fill_mode
    if fill_mode == "clean_band":
        image, record = apply_clean_band_fill(image, inputs)
        construction["clean_band_fill"] = record
    return AnswerFrame(
        key=input_dir.name,
        family=inputs.family,
        variant=inputs.variant,
        input_dir=input_dir,
        image=image,
        answer=str(inputs.layout.get("answer", "")),
        n_frames=int(n_frames),
        construction=construction,
        builder_meta=dict(builder_meta),
        fill_mode=fill_mode,
    )


def render_answer_frame(input_dir: Path, fill_mode: str = "control") -> Image.Image:
    """The natural final frame showing this item's answer, as an RGB ``PIL.Image``.

    Args:
        input_dir: ``outputs/natural-alt/input/<KEY>``.
        fill_mode: See ``build_answer_frame``.

    Returns:
        The answer frame, 832x480 RGB.
    """
    return build_answer_frame(input_dir, fill_mode=fill_mode).pil


# ---------------------------------------------------------------------------------------
# Self-check
# ---------------------------------------------------------------------------------------


def _g3_summary(result: gate.GateResult) -> dict[str, Any]:
    g3 = result.gate("G3")
    g4 = result.gate("G4")
    measured = {}
    if g3 is not None:
        keys = (
            "coverage",
            "endpoint_error_px",
            "endpoint_tolerance_px",
            "max_path_error_px",
            "path_tolerance_px",
            "rest_spread_px",
            "rest_tolerance_px",
            "final_centroid",
            "expected_endpoint",
            "fallen",
            "standing",
            "expected_fallen",
            "expected_standing",
            "fall_order_ok",
            "angle_deg_final",
            "door_initial_area_px",
            "door_final_area_px",
            "door_exited",
            "door_x_drift_px",
            "wall_order_observed",
            "wall_order_expected",
            "max_second_blob_ratio",
        )
        measured = {k: g3.measurements[k] for k in keys if k in g3.measurements}
        if "objects" in g3.measurements:
            measured["objects"] = [
                {
                    "name": o.get("name"),
                    "status": o.get("status"),
                    "final_offset_px": o.get("final_offset_px"),
                    "crop_ssim": o.get("crop_ssim"),
                }
                for o in g3.measurements["objects"]
            ]
    return {
        "G3": {
            "status": g3.status if g3 else None,
            "reason": g3.reason if g3 else None,
            "measurements": measured,
        },
        "G4": {"status": g4.status if g4 else None, "reason": g4.reason if g4 else None},
        "frame_count": result.frame_count,
    }


def self_check(
    input_dir: Path,
    image: np.ndarray,
    n_frames: int = make.NUM_FRAMES,
    tail_frames: int = DEFAULT_TAIL_FRAMES,
) -> dict[str, Any]:
    """Judge the answer frame with the instrument that will judge the generated clips.

    Args:
        input_dir: ``outputs/natural-alt/input/<KEY>``.
        image: The rendered answer frame (BGR, 832x480).
        n_frames: Length of the degenerate clip.
        tail_frames: Trailing frames of the positive control replaced by the answer frame.

    Returns:
        Both checks with their G3/G4 numbers plus an overall ``verdict``:
        ``PASS`` (the decisive ``positive_tail`` check passed), ``FAIL``, or
        ``NO_POSITIVE`` when the item ships no natural positive to substitute into.
    """
    input_dir = Path(input_dir)
    inputs = gate.load_inputs(input_dir)
    gates = ["G3", "G4"]
    out: dict[str, Any] = {
        "tail_frames": int(tail_frames),
        "dynamic_g3_assertions": list(DYNAMIC_G3_ASSERTIONS.get(inputs.family, ())),
    }

    degenerate = np.stack([inputs.plate] * max(1, n_frames - 1) + [image])
    result = gate.gate_candidate(
        input_dir / "<degenerate>", input_dir, gates=gates, frames=degenerate
    )
    out["degenerate"] = _g3_summary(result)
    out["degenerate"]["clip"] = f"[plate] * {max(1, n_frames - 1)} + [answer_frame]"

    positive_path = input_dir / "controls" / POSITIVE_NAME
    if positive_path.exists():
        positive = gate.read_video(positive_path)
        base = gate.gate_candidate(positive_path, input_dir, gates=gates, frames=positive)
        keep = max(0, len(positive) - int(tail_frames))
        substituted = np.concatenate([positive[:keep], np.stack([image] * (len(positive) - keep))])
        result = gate.gate_candidate(
            input_dir / "<positive_tail>", input_dir, gates=gates, frames=substituted
        )
        out["positive_baseline"] = _g3_summary(base)
        out["positive_tail"] = _g3_summary(result)
        out["positive_tail"]["clip"] = (
            f"{POSITIVE_NAME}[:{keep}] + [answer_frame] * {len(positive) - keep}"
        )
        out["positive_tail"]["positive_source"] = str(positive_path)
        out["verdict"] = "PASS" if out["positive_tail"]["G3"]["status"] == gate.PASS else "FAIL"
    else:
        out["verdict"] = "NO_POSITIVE"
    return out


# ---------------------------------------------------------------------------------------
# Disk
# ---------------------------------------------------------------------------------------


def write_answer_frame(
    input_dir: Path,
    out: Path | None = None,
    n_frames: int = make.NUM_FRAMES,
    run_self_check: bool = True,
    tail_frames: int = DEFAULT_TAIL_FRAMES,
    skip_existing: bool = False,
    fill_mode: str = "control",
) -> AnswerFrame:
    """Render one item's answer frame and write ``answer_frame.png`` + ``answer_frame.json``.

    Args:
        input_dir: ``outputs/natural-alt/input/<KEY>``.
        out: PNG path override; the JSON is written beside it. Defaults to the item dir.
        n_frames: Frame count handed to the control builder.
        run_self_check: Run the G3 self-check and record it in the JSON.
        tail_frames: Trailing frames of the positive control the self-check replaces.
        skip_existing: Return early (rendering nothing) when the PNG already exists.
        fill_mode: See ``build_answer_frame``.

    Returns:
        The rendered frame with ``png_path`` / ``json_path`` / ``sha256`` filled in.
    """
    input_dir = Path(input_dir)
    png_path = Path(out) if out is not None else input_dir / PNG_NAME
    json_path = png_path.parent / JSON_NAME
    if skip_existing and png_path.exists():
        logger.info("%s: %s exists; skipped", input_dir.name, png_path)
        frame = build_answer_frame(input_dir, n_frames, fill_mode)
        frame.png_path, frame.json_path = png_path, json_path
        frame.sha256 = hashlib.sha256(png_path.read_bytes()).hexdigest()
        return frame
    frame = build_answer_frame(input_dir, n_frames, fill_mode)
    if run_self_check:
        frame.self_check = self_check(input_dir, frame.image, n_frames, tail_frames)
    png_path.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(png_path), frame.image):
        raise RuntimeError(f"failed to write {png_path}")
    frame.png_path, frame.json_path = png_path, json_path
    frame.sha256 = hashlib.sha256(png_path.read_bytes()).hexdigest()
    json_path.write_text(json.dumps(frame.to_dict(), indent=2) + "\n")
    verdict = frame.self_check.get("verdict", "SKIPPED")
    logger.info("%s: wrote %s (self-check %s)", input_dir.name, png_path, verdict)
    return frame


def item_dirs(input_root: Path, keys: Sequence[str] | None = None) -> list[Path]:
    """Prepared item directories under ``input_root``, optionally restricted to ``keys``."""
    input_root = Path(input_root)
    dirs = sorted(p for p in input_root.iterdir() if (p / "layout.json").exists())
    if keys:
        wanted = set(keys)
        dirs = [d for d in dirs if d.name in wanted]
    return dirs


# ---------------------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------------------


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse the command line."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--input-root", type=Path, default=DEFAULT_INPUT_ROOT)
    parser.add_argument("--key", nargs="*", help="staging keys to render (default: all prepared)")
    parser.add_argument("--out", type=Path, help="PNG path override (single key only)")
    parser.add_argument("--frames", type=int, default=make.NUM_FRAMES)
    parser.add_argument("--tail-frames", type=int, default=DEFAULT_TAIL_FRAMES)
    parser.add_argument("--no-self-check", action="store_true", help="skip the G3 self-check")
    parser.add_argument(
        "--fill-mode",
        choices=FILL_MODES,
        default="control",
        help=(
            "control: byte-identical to the natural positive's last frame (default); "
            "clean_band: repaint a G-21 occluder footprint from a shadow-free band"
        ),
    )
    parser.add_argument("--skip-existing", action="store_true")
    parser.add_argument("--report", type=Path, help="write a combined JSON report here")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Render the answer frame for every selected item; non-zero if any self-check failed."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    dirs = item_dirs(args.input_root, args.key)
    if not dirs:
        logger.error("no prepared items under %s", args.input_root)
        return 1
    if args.out is not None and len(dirs) != 1:
        logger.error("--out needs exactly one --key (matched %d)", len(dirs))
        return 1
    records, failed = [], 0
    for input_dir in dirs:
        frame = write_answer_frame(
            input_dir,
            out=args.out,
            n_frames=args.frames,
            run_self_check=not args.no_self_check,
            tail_frames=args.tail_frames,
            skip_existing=args.skip_existing,
            fill_mode=args.fill_mode,
        )
        record = frame.to_dict()
        records.append(record)
        if frame.self_check.get("verdict") == "FAIL":
            failed += 1
            logger.error(
                "%s: self-check FAILED -- %s",
                frame.key,
                frame.self_check["positive_tail"]["G3"]["reason"],
            )
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps({"schema": SCHEMA, "items": records}, indent=2) + "\n")
        logger.info("report -> %s", args.report)
    logger.info("%d item(s), %d self-check failure(s)", len(records), failed)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
