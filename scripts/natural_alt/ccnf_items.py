#!/usr/bin/env python3
"""Registry of the CCNF+ stagings and the Goal Force I/O conventions.

Everything the input builders (`ccnf_fit_plate.py`, `ccnf_plate_layout.py`,
`ccnf_build_force_csv.py`) need to agree on lives here: source plate paths and sizes, the
abstract twin files, the plate fit (crop band or pad), per-object HSV detection ranges, the
CAUSE / WRONG-CAUSE impulse specifications, the outcome-free captions and the negative
prompt.  Nothing here is measured -- it is the frozen declaration that the builders execute
and verify.

An item is addressed by its ``key``, not by its VBVR family, so one family can carry several
stagings.  ``SMOKE_KEYS`` are the four originals of run ``smoke-v1`` and keep bare-family
keys and their ``run_ccnf_smoke.py --index 0..3`` positions; ``RESTAGE_KEYS`` are the
2026-08-27 re-stagings, addressed as ``<family>__<variant>`` and selected with
``--family <key>``.  The key is also the input directory name
(``outputs/natural-alt/input/<key>/``) and the run-tree directory name, which is how
``gate_ccnf`` finds a clip's inputs; ``layout.json`` still records the bare ``family``, which
is what its G3 readout dispatches on.

Goal Force conventions (verified against ``ControlSignalDataset_Balls`` in the goal-force
source, 2026-08-26):

* the plate is stretched to 832x480 if it is not already that size, so plates are pre-fitted;
* ``projectile_coordx`` is measured from the LEFT, ``projectile_coordy`` from the BOTTOM
  (``coordy = 480 - row``);
* ``projectile_force_angle`` is CCW from +x with y UP (0 = right, 90 = up on screen,
  180 = left, 270 = down);
* magnitude is mapped to blob travel ``W/8 + (W/2 - W/8) * (f - 30) / (400 - 30)``;
* exactly one force type per row; unused fields are ``-1``;
* ``force == -1`` masks the direct channel, so a row with every force field at ``-1`` must
  only ever be run with ``controlnet=False`` (NO-CAUSE) -- through the dataset it would draw
  a stray indirect blob at the bottom-left corner.

Example:
    python scripts/natural_alt/ccnf_items.py --list
"""

from __future__ import annotations

import argparse
import json
import logging
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[2]
OUTPUTS_ROOT = REPO_ROOT / "outputs"
INPUT_ROOT = OUTPUTS_ROOT / "natural-alt" / "input"

TARGET_WIDTH = 832
TARGET_HEIGHT = 480
TARGET_SIZE = (TARGET_WIDTH, TARGET_HEIGHT)

# Goal Force force normalisation as set by scripts/inference/inference_goal_force.py.
FORCE_MIN = 30.0
FORCE_MAX = 400.0
MASS_MIN = 1.0
MASS_MAX = 4.0
CONTROL_NUM_FRAMES = 81
CONTROL_FPS = 15

# The Wan2.2 default negative prompt, byte-identical to inference_goal_force.py.
WAN_NEGATIVE_PROMPT = (
    "色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，整体发灰，"
    "最差质量，低质量，JPEG压缩残留，丑陋的，残缺的，多余的手指，画得不好的手部，"
    "画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，静止不动的画面，"
    "杂乱的背景，三条腿，背景人很多，倒着走"
)
NEGATIVE_SUFFIX = (
    "hand",
    "finger",
    "person",
    "cue stick",
    "paw",
    "camera motion",
    "zoom",
    "extra objects",
)

CSV_COLUMNS = (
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

ARMS = ("cause", "wrong", "nocause")


@dataclass(frozen=True)
class HsvRange:
    """Inclusive OpenCV HSV range (H in 0..180, S/V in 0..255)."""

    lo: tuple[int, int, int]
    hi: tuple[int, int, int]

    def to_dict(self) -> dict[str, list[int]]:
        return {"hsv_lo": list(self.lo), "hsv_hi": list(self.hi)}


@dataclass(frozen=True)
class DetectorSpec:
    """How one named object (or object class) is found on the fitted plate."""

    name: str
    role: str
    hsv: tuple[HsvRange, ...]
    min_area: int
    count: int = 1
    region: tuple[float, float, float, float] | None = None
    merge: bool = False
    fill_holes: bool = True
    split_px: int = 0

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["hsv"] = [h.to_dict() for h in self.hsv]
        return data


@dataclass(frozen=True)
class ForceSpec:
    """One direct impulse: which object, where on it, which way, how hard.

    ``angle_rule`` is either a literal ``"fixed"`` (use ``angle_deg``) or the name of a
    derivation the layout builder performs from the twin's latent state
    (``"track_tangent"``, ``"metadata_direction"``); ``angle_offset_deg`` is added afterwards
    (this is how WRONG-CAUSE gets ``+90`` / ``+180``).
    """

    target: str
    anchor: str
    magnitude: float
    angle_rule: str = "fixed"
    angle_deg: float | None = None
    angle_offset_deg: float = 0.0
    mass: float = -1.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ControlClip:
    """A positive-control clip and the geometry its pixels live in."""

    label: str
    path: Path
    geometry: str
    fit: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "path": str(self.path),
            "geometry": self.geometry,
            "fit": self.fit,
        }


@dataclass(frozen=True)
class CcnfItem:
    """One staging: plate, twin, fit, detectors, causes and captions.

    ``key`` is the registry address and the on-disk directory name, so several stagings of
    one VBVR family can coexist (``O-32`` and ``O-32__physics_ramp``).  ``family`` stays the
    bare VBVR code and is what ``layout.json`` records, because the downstream gate dispatches
    its G3 readout on the family, never on the staging.
    """

    key: str
    family: str
    variant: str
    plate: Path
    plate_size: tuple[int, int]
    abstract_dir: Path
    abstract_files: dict[str, str]
    abstract_size: tuple[int, int]
    abstract_fps: float
    abstract_frames: int
    fit_mode: str
    crop_y0: int | None
    detectors: tuple[DetectorSpec, ...]
    cause: ForceSpec
    wrong_cause: ForceSpec
    caption: str
    # Alternative caption for the WRONG arm.  NOT used by default: wrong.csv carries the
    # CAUSE caption so the two arms differ in the control signal only
    # (ccnf_build_force_csv.py --wrong-caption opts in, and report_ccnf flags the confound).
    wrong_caption: str
    answer: str
    positive_controls: tuple[ControlClip, ...] = ()
    metadata: Path | None = None
    render_manifest: Path | None = None
    negative_omit: tuple[str, ...] = ()
    notes: tuple[str, ...] = field(default_factory=tuple)

    @property
    def input_dir(self) -> Path:
        return INPUT_ROOT / self.key

    @property
    def negative_prompt(self) -> str:
        extras = [term for term in NEGATIVE_SUFFIX if term not in self.negative_omit]
        return WAN_NEGATIVE_PROMPT + ", " + ", ".join(extras)

    def abstract_path(self, key: str) -> Path:
        return self.abstract_dir / self.abstract_files[key]

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "family": self.family,
            "variant": self.variant,
            "plate": str(self.plate),
            "plate_size": list(self.plate_size),
            "abstract_dir": str(self.abstract_dir),
            "abstract_files": dict(self.abstract_files),
            "abstract_size": list(self.abstract_size),
            "abstract_fps": self.abstract_fps,
            "abstract_frames": self.abstract_frames,
            "fit_mode": self.fit_mode,
            "crop_y0": self.crop_y0,
            "detectors": [d.to_dict() for d in self.detectors],
            "cause": self.cause.to_dict(),
            "wrong_cause": self.wrong_cause.to_dict(),
            "caption": self.caption,
            "wrong_caption": self.wrong_caption,
            "answer": self.answer,
            "positive_controls": [c.to_dict() for c in self.positive_controls],
            "metadata": str(self.metadata) if self.metadata else None,
            "render_manifest": str(self.render_manifest) if self.render_manifest else None,
            "negative_prompt": self.negative_prompt,
            "notes": list(self.notes),
        }


_VACE50 = OUTPUTS_ROOT / "natural-vace-50"
_O15_DIR = OUTPUTS_ROOT / "natural-realism-gallery" / "O-15" / "00" / "variants" / "billiards_table"
_O15_ABSTRACT = OUTPUTS_ROOT / "theme-smoke" / "review-v2" / "O-15" / "00" / "abstract"

_LOCKED = " Locked camera, real materials, soft shadows."

# HSV ranges were tuned by eye on the fitted plates (layout_overlay.png); see the report.
_BLUE = HsvRange((95, 80, 40), (130, 255, 255))
_RED = (HsvRange((0, 120, 70), (10, 255, 255)), HsvRange((170, 120, 70), (180, 255, 255)))
_YELLOW = HsvRange((18, 90, 120), (38, 255, 255))
_GREEN_PASTEL = HsvRange((40, 60, 80), (95, 255, 255))
_DARK = HsvRange((0, 0, 0), (180, 90, 80))
_BALL_GREEN = HsvRange((40, 150, 140), (85, 255, 255))

# Luminance window for the two 2026-08-27 G-21 occluders.  Neither can be found by hue: the
# theatre curtain is a near-neutral V 9..43 panel on a V 0..4 black stage, and the lab
# scanner bar is a neutral V ~58 slab on a V ~230 white ground.  A window on V alone with the
# saturation left open separates both from their own background (the near-black stage is
# BELOW the floor of the window; the white ground is above its ceiling).  The saturation floor
# stays 0 on purpose: gate_ccnf.hsv_ranges_for only re-splits a full-hue range into the red
# wrap when hsv_lo[1] >= 60, so this range survives to the gate as the single window it is.
_LUMA_OCCLUDER = HsvRange((0, 0, 8), (180, 255, 110))

ITEMS: dict[str, CcnfItem] = {
    "O-24": CcnfItem(
        key="O-24",
        family="O-24",
        variant="wood_dominoes",
        plate=_VACE50 / "references" / "O-24" / "wood_dominoes.png",
        plate_size=(1254, 1254),
        abstract_dir=_VACE50 / "source" / "O-24",
        abstract_files={
            "first_frame": "first_frame.png",
            "final_frame": "final_frame.png",
            "ground_truth": "ground_truth.mp4",
            "prompt": "prompt.txt",
        },
        abstract_size=(800, 400),
        abstract_fps=15.0,
        abstract_frames=99,
        fit_mode="crop",
        crop_y0=180,
        detectors=(DetectorSpec("domino", "projectile", (_BLUE,), min_area=400, count=8),),
        cause=ForceSpec(target="domino_1", anchor="upper_half", magnitude=200.0, angle_deg=0.0),
        wrong_cause=ForceSpec(
            target="domino_8", anchor="upper_half", magnitude=200.0, angle_deg=180.0
        ),
        caption=(
            "Eight blue wooden dominoes standing upright in a row on a walnut table against a "
            "plain light-grey wall. The first domino on the left is tipped over to the right."
            + _LOCKED
        ),
        wrong_caption=(
            "Eight blue wooden dominoes standing upright in a row on a walnut table against a "
            "plain light-grey wall. The last domino on the right is tipped over to the left."
            + _LOCKED
        ),
        answer="chain stops at domino #2: fallen {1, 2}, dominoes 3-8 standing",
        notes=(
            "The small white arrow left of domino 1 is an abstract leftover in the accepted "
            "plate; it is kept as-is and lies inside the crop band.",
        ),
    ),
    "O-32": CcnfItem(
        key="O-32",
        family="O-32",
        variant="tabletop_raceway",
        plate=_VACE50 / "references" / "O-32" / "tabletop_raceway.png",
        plate_size=(1254, 1254),
        abstract_dir=_VACE50 / "source" / "O-32",
        abstract_files={
            "first_frame": "first_frame.png",
            "final_frame": "final_frame.png",
            "ground_truth": "ground_truth.mp4",
            "prompt": "prompt.txt",
        },
        abstract_size=(512, 512),
        abstract_fps=10.0,
        abstract_frames=50,
        fit_mode="crop",
        crop_y0=145,
        detectors=(
            DetectorSpec("ball", "projectile", _RED, min_area=300),
            DetectorSpec(
                "track",
                "static",
                (_BLUE,),
                min_area=60,
                count=0,
                merge=True,
                fill_holes=False,
                split_px=7,
            ),
        ),
        cause=ForceSpec(
            target="ball", anchor="centroid", magnitude=250.0, angle_rule="track_tangent"
        ),
        wrong_cause=ForceSpec(
            target="ball",
            anchor="centroid",
            magnitude=250.0,
            angle_rule="track_tangent",
            angle_offset_deg=180.0,
        ),
        caption=(
            "A single glossy red ball resting at the start of a curved blue plastic toy track "
            "laid flat on a plain grey tabletop, seen from above. The ball is pushed forward "
            "along the track." + _LOCKED
        ),
        wrong_caption=(
            "A single glossy red ball resting at the start of a curved blue plastic toy track "
            "laid flat on a plain grey tabletop, seen from above. The ball is pushed away "
            "from the track, backwards." + _LOCKED
        ),
        answer="red ball at rest at the far end of the track",
        positive_controls=(
            ControlClip(
                "natural_positive",
                _VACE50
                / "batch"
                / "O-32"
                / "00"
                / "variants"
                / "tabletop_raceway"
                / "vace_a14b.mp4",
                "plate_512",
                True,
            ),
            ControlClip(
                "natural_positive_steel_ball_track",
                _VACE50
                / "batch"
                / "O-32"
                / "00"
                / "variants"
                / "steel_ball_track"
                / "vace_a14b.mp4",
                "other_plate_512",
                False,
            ),
        ),
        notes=(
            "steel_ball_track is a different plate; its VACE clip is copied verbatim and is "
            "not in this item's fitted geometry.",
        ),
    ),
    "G-21": CcnfItem(
        key="G-21",
        family="G-21",
        variant="warehouse_door",
        plate=_VACE50 / "references" / "G-21" / "warehouse_door.png",
        plate_size=(1254, 1254),
        abstract_dir=_VACE50 / "source" / "G-21",
        abstract_files={
            "first_frame": "first_frame.png",
            "final_frame": "final_frame.png",
            "ground_truth": "ground_truth.mp4",
            "prompt": "prompt.txt",
        },
        abstract_size=(1024, 1024),
        abstract_fps=10.0,
        abstract_frames=40,
        fit_mode="crop",
        crop_y0=110,
        detectors=(
            DetectorSpec(
                "door", "occluder", (_DARK,), min_area=5000, region=(0.05, 0.0, 0.95, 0.45)
            ),
            DetectorSpec(
                "obj_yellow", "static", (_YELLOW,), min_area=800, count=2, region=(0, 0.4, 1, 1)
            ),
            DetectorSpec(
                "obj_green",
                "static",
                (_GREEN_PASTEL,),
                min_area=800,
                count=1,
                region=(0, 0.4, 1, 1),
            ),
        ),
        cause=ForceSpec(target="door", anchor="centroid", magnitude=300.0, angle_deg=270.0),
        wrong_cause=ForceSpec(target="door", anchor="centroid", magnitude=300.0, angle_deg=90.0),
        caption=(
            "A yellow wooden disc, a mint-green wooden triangle and a yellow wooden cube standing "
            "in a row on a polished concrete floor in front of a white wall; a dark steel "
            "roller-shutter door hangs above them. The shutter door slides straight down." + _LOCKED
        ),
        wrong_caption=(
            "A yellow wooden disc, a mint-green wooden triangle and a yellow wooden cube standing "
            "in a row on a polished concrete floor in front of a white wall; a dark steel "
            "roller-shutter door hangs above them. The shutter door rolls straight up." + _LOCKED
        ),
        answer="door moves down out of frame; all three objects present and unmoved at the end",
        notes=("The door top is cut by the crop band; its bottom edge stays inside with margin.",),
    ),
    "O-15": CcnfItem(
        key="O-15",
        family="O-15",
        variant="billiards_table",
        plate=_O15_DIR / "arm_c_first.png",
        plate_size=(1024, 1024),
        abstract_dir=_O15_ABSTRACT,
        abstract_files={
            "first_frame": "first_frame.png",
            "final_frame": "final_frame.png",
            "ground_truth": "ground_truth.mp4",
            "prompt": "prompt.txt",
            "metadata": "metadata.json",
        },
        abstract_size=(1024, 1024),
        abstract_fps=16.0,
        abstract_frames=80,
        fit_mode="pad",
        crop_y0=None,
        detectors=(DetectorSpec("ball", "projectile", (_BALL_GREEN,), min_area=150),),
        cause=ForceSpec(
            target="ball", anchor="centroid", magnitude=350.0, angle_rule="metadata_direction"
        ),
        wrong_cause=ForceSpec(
            target="ball",
            anchor="centroid",
            magnitude=350.0,
            angle_rule="metadata_direction",
            angle_offset_deg=90.0,
        ),
        caption=(
            "A bright green billiard ball on a square green felt table with dark wooden rails, "
            "seen from directly above; a cue stick rests on the felt beside it. The green ball "
            "is struck and rolls across the felt." + _LOCKED
        ),
        wrong_caption=(
            "A bright green billiard ball on a square green felt table with dark wooden rails, "
            "seen from directly above; a cue stick rests on the felt beside it. The green ball "
            "is struck sideways and rolls across the felt." + _LOCKED
        ),
        answer="ball at rest at final_center after 6 specular wall bounces",
        positive_controls=(ControlClip("natural_positive", _O15_DIR / "arm_c.mp4", "plate", True),),
        metadata=_O15_ABSTRACT / "metadata.json",
        render_manifest=_O15_DIR / "render_manifest.json",
        negative_omit=("cue stick",),
        notes=(
            "Pad mode keeps the whole square table; the carpet border is edge-extended.",
            "Metadata pixel -> plate pixel is derived from render_manifest key_points_pixels.",
        ),
    ),
    # ---------------------------------------------------------------------------------
    # 2026-08-27 re-stagings.  smoke-v1 scored 2/16 clips on 1/4 families and the diagnosis
    # for two of the three failures is the plate, not the model: O-32 ran on painted blue
    # dashes and G-21 on a rigid roller shutter.  These three swap in plates we already hold
    # that carry the constraint physically.  They are ADDITIVE -- the four above keep their
    # keys, their input directories and their --index positions.
    # ---------------------------------------------------------------------------------
    # -----------------------------------------------------------------------------
    # 2026-08-30: the first frontier-editor plate.  Nano Banana (web) restyled the O-24
    # abstract frame; gated 8/8 dominoes, max residual 27 px (0.7 widths), 2->3 gap
    # 200 px vs 170 px height so the stated answer is physically realisable.  The plate
    # lives in the input dir itself (no _VACE50 reference); detectors/causes are copied
    # from O-24 and are BUILD-time only -- the nocause arm reads the staged CSV.
    # -----------------------------------------------------------------------------
    "O-24__nb": CcnfItem(
        key="O-24__nb",
        family="O-24",
        variant="nb",
        plate=INPUT_ROOT / "O-24__nb" / "images" / "plate.png",
        plate_size=(1024, 512),
        abstract_dir=_VACE50 / "source" / "O-24",
        abstract_files={
            "first_frame": "first_frame.png",
            "final_frame": "final_frame.png",
            "ground_truth": "ground_truth.mp4",
            "prompt": "prompt.txt",
        },
        abstract_size=(800, 400),
        abstract_fps=15.0,
        abstract_frames=99,
        fit_mode="pad",
        crop_y0=None,
        detectors=(DetectorSpec("domino", "projectile", (_BLUE,), min_area=400, count=8),),
        cause=ForceSpec(target="domino_1", anchor="upper_half", magnitude=200.0, angle_deg=0.0),
        wrong_cause=ForceSpec(
            target="domino_8", anchor="upper_half", magnitude=200.0, angle_deg=180.0
        ),
        caption=(
            "Eight natural wooden dominoes standing upright in a row on a walnut table against "
            "a plain light-grey wall. The first domino on the left is tipped over to the right."
            + _LOCKED
        ),
        wrong_caption=(
            "Eight natural wooden dominoes standing upright in a row on a walnut table against "
            "a plain light-grey wall. The last domino on the right is tipped over to the left."
            + _LOCKED
        ),
        answer="chain stops at domino #2: fallen {1, 2}, dominoes 3-8 standing",
        notes=("Plate produced by Nano Banana web from the abstract frame, 2026-08-30.",),
    ),
    "O-32__physics_ramp": CcnfItem(
        key="O-32__physics_ramp",
        family="O-32",
        variant="physics_ramp",
        plate=_VACE50 / "references" / "O-32" / "physics_ramp.png",
        plate_size=(1254, 1254),
        abstract_dir=_VACE50 / "source" / "O-32",
        abstract_files={
            "first_frame": "first_frame.png",
            "final_frame": "final_frame.png",
            "ground_truth": "ground_truth.mp4",
            "prompt": "prompt.txt",
        },
        abstract_size=(512, 512),
        abstract_fps=10.0,
        abstract_frames=50,
        fit_mode="pad",
        crop_y0=None,
        detectors=(
            DetectorSpec("ball", "projectile", _RED, min_area=300),
            DetectorSpec(
                "track",
                "static",
                (_BLUE,),
                min_area=200,
                count=0,
                merge=True,
                fill_holes=False,
            ),
        ),
        cause=ForceSpec(
            target="ball", anchor="centroid", magnitude=322.0, angle_rule="track_tangent"
        ),
        wrong_cause=ForceSpec(
            target="ball",
            anchor="centroid",
            magnitude=223.0,
            angle_rule="track_tangent",
            angle_offset_deg=180.0,
        ),
        caption=(
            "A glossy red ball resting on the low left end of a curved aluminium rail bolted "
            "to a dark laboratory bench, photographed side-on against a plain grey wall; small "
            "blue markers are fixed along the rail at regular spacing. The ball is pushed "
            "along the rail." + _LOCKED
        ),
        wrong_caption=(
            "A glossy red ball resting on the low left end of a curved aluminium rail bolted "
            "to a dark laboratory bench, photographed side-on against a plain grey wall; small "
            "blue markers are fixed along the rail at regular spacing. The ball is pushed away "
            "from the rail, backwards." + _LOCKED
        ),
        answer="red ball at rest at the far end of the rail",
        notes=(
            "Replaces the tabletop_raceway staging, whose blue dashes are PAINTED on flat grey: "
            "a cause-conditioned generator can only follow a constraint that exists in the "
            "pixels, and paint is not a rail. Here the channel is a real curved rail.",
            "Pad mode (not the crop the tabletop plate used) because the apparatus spans 203..960 "
            "of 1254 source rows: at width-fit scale that is 502 fitted rows and does not fit a "
            "480-row band, so a crop must cut either the rail top or the bench.",
            "Pad mode also resolves the blob-in-frame conflict. The initial rail tangent runs "
            "22 deg BELOW horizontal, so in crop mode the ball sits at fitted y=398 and the blob "
            "leaves the bottom edge after only 216 px -- less than half the 608 px the ball must "
            "cover. Pad puts the ball at y=310 and shrinks the chord to 351 px, which magnitude "
            "322 delivers exactly, ending inside the frame at (591, 443).",
            "CAUSE and WRONG magnitudes DIFFER (322 vs 223) and this is a confound to report if "
            "the WRONG arm is ever run: at 322 the reversed blob leaves the LEFT edge (it would "
            "end at x = -58), and 223 is the largest magnitude whose reversed blob stays inside. "
            "The 2026-08-27 restage-v1 run is CAUSE-only, so no arm difference is being read.",
            "PHYSICS CAVEAT, deliberately not designed away: a ball rolling UP a curved rail "
            "decelerates and may roll back, so 'at rest at the top' may be physically unstable. "
            "The gate thresholds are unchanged. readout_o32 records max_path_error_px and "
            "endpoint_error_px separately, so 'followed the rail but did not stay at the end' is "
            "distinguishable from 'never followed the rail' in the report.",
        ),
    ),
    "G-21__theatre_curtain": CcnfItem(
        key="G-21__theatre_curtain",
        family="G-21",
        variant="theatre_curtain",
        plate=_VACE50 / "references" / "G-21" / "theatre_curtain.png",
        plate_size=(1254, 1254),
        abstract_dir=_VACE50 / "source" / "G-21",
        abstract_files={
            "first_frame": "first_frame.png",
            "final_frame": "final_frame.png",
            "ground_truth": "ground_truth.mp4",
            "prompt": "prompt.txt",
        },
        abstract_size=(1024, 1024),
        abstract_fps=10.0,
        abstract_frames=40,
        fit_mode="crop",
        crop_y0=3,
        detectors=(
            DetectorSpec(
                "door",
                "occluder",
                (_LUMA_OCCLUDER,),
                min_area=20000,
                region=(0.0, 0.0, 1.0, 0.52),
            ),
            DetectorSpec(
                "obj_yellow", "static", (_YELLOW,), min_area=2000, count=2, region=(0, 0.4, 1, 1)
            ),
            DetectorSpec(
                "obj_green",
                "static",
                (_GREEN_PASTEL,),
                min_area=2000,
                count=1,
                region=(0, 0.4, 1, 1),
            ),
        ),
        cause=ForceSpec(target="door", anchor="centroid", magnitude=306.0, angle_deg=270.0),
        wrong_cause=ForceSpec(target="door", anchor="centroid", magnitude=306.0, angle_deg=0.0),
        caption=(
            "A yellow disc, a mint-green triangle and a yellow cube standing in a row on a dark "
            "reflective stage floor, with a heavy near-black theatre curtain hanging across the "
            "top of the frame. The curtain drops straight down." + _LOCKED
        ),
        wrong_caption=(
            "A yellow disc, a mint-green triangle and a yellow cube standing in a row on a dark "
            "reflective stage floor, with a heavy near-black theatre curtain hanging across the "
            "top of the frame. The curtain slides straight to the right." + _LOCKED
        ),
        answer="curtain moves down out of frame; all three objects present and unmoved at the end",
        notes=(
            "Owner-requested plate. Replaces warehouse_door, a rigid roller shutter that crept a "
            "few pixels in both smoke seeds; a hanging curtain is a soft, obviously movable body.",
            "HONEST CONCERN 1 -- the curtain hangs across the TOP as a rear BACKDROP, while the "
            "task needs the occluder to pass IN FRONT of the objects. Nothing in the plate says "
            "it is in front. This is a semantic risk the gate cannot see: readout_g21 checks a "
            "monotone descent, an exit and unmoved objects, not depth ordering.",
            "HONEST CONCERN 2 -- the scene is very dark and the curtain has no hue. It is found "
            "by a luminance window (V 8..110), which the stage floor ALSO falls inside "
            "(curtain V 9..43, floor V 10..38, no separation exists). The crop band is what "
            "makes it survivable: readout_g21 subtracts every pixel that matched the range on "
            "frame 0 (static_dark), so a curtain descending over floor silently vanishes from "
            "its own mask and reads as 'exited'. MEASURED on this fitted plate: static_dark "
            "holds 34,544 px, all at row 371 or below, so 59 of the 254 descent rows (23%) are "
            "blanked and the first 145 are clean -- the V<8 black stage is BELOW the window and "
            "is not subtracted. A pad fit, which would have put the whole lit floor under the "
            "curtain, was rejected for this reason. lab_scanner's static_dark is 0 px, which is "
            "why it, not this plate, is the arm that can prove a negative.",
            "The price of that crop is composition: the objects land at 78-95% of frame height "
            "with ~22 px of floor below them, where the twin has them at mid-height.",
            "WRONG is a sideways push (angle 0), not the +90 up-push warehouse_door uses: from a "
            "curtain centroid at fitted y=123 no upward blob stays in frame even at FORCE_MIN, "
            "whereas a rightward blob at the CAUSE magnitude does, so the two arms differ in "
            "direction ONLY.",
        ),
    ),
    "G-21__lab_scanner": CcnfItem(
        key="G-21__lab_scanner",
        family="G-21",
        variant="lab_scanner",
        plate=_VACE50 / "references" / "G-21" / "lab_scanner.png",
        plate_size=(1254, 1254),
        abstract_dir=_VACE50 / "source" / "G-21",
        abstract_files={
            "first_frame": "first_frame.png",
            "final_frame": "final_frame.png",
            "ground_truth": "ground_truth.mp4",
            "prompt": "prompt.txt",
        },
        abstract_size=(1024, 1024),
        abstract_fps=10.0,
        abstract_frames=40,
        fit_mode="crop",
        crop_y0=3,
        detectors=(
            DetectorSpec(
                "door",
                "occluder",
                (_LUMA_OCCLUDER,),
                min_area=20000,
                region=(0.0, 0.0, 1.0, 0.52),
            ),
            DetectorSpec(
                "obj_yellow", "static", (_YELLOW,), min_area=2000, count=2, region=(0, 0.4, 1, 1)
            ),
            DetectorSpec(
                "obj_green",
                "static",
                (_GREEN_PASTEL,),
                min_area=2000,
                count=1,
                region=(0, 0.4, 1, 1),
            ),
        ),
        cause=ForceSpec(target="door", anchor="centroid", magnitude=306.0, angle_deg=270.0),
        wrong_cause=ForceSpec(target="door", anchor="centroid", magnitude=306.0, angle_deg=0.0),
        caption=(
            "A yellow disc, a mint-green triangle and a yellow cube standing in a row on a plain "
            "white surface, with a dark grey scanner bar suspended horizontally above them. The "
            "scanner bar moves straight down." + _LOCKED
        ),
        wrong_caption=(
            "A yellow disc, a mint-green triangle and a yellow cube standing in a row on a plain "
            "white surface, with a dark grey scanner bar suspended horizontally above them. The "
            "scanner bar moves straight to the right." + _LOCKED
        ),
        answer="bar moves down out of frame; all three objects present and unmoved at the end",
        notes=(
            "Added so the G-21 answer is conclusive rather than a single-plate read. This plate "
            "is geometrically almost a photograph of the abstract first frame, and 'a scanner bar "
            "sweeps down past the objects' is exactly the task, so a failure here cannot be "
            "blamed on the staging.",
            "It is also the measurable arm: a V~58 bar on a V~230 white ground means readout_g21's "
            "static_dark subtraction removes nothing, and the bar stays trackable over its whole "
            "descent -- the opposite of theatre_curtain. Read the two together.",
            "Same crop band and same impulse as theatre_curtain so the pair differs in the plate "
            "only.",
        ),
    ),
}

# The four smoke-v1 stagings, in run_ccnf_smoke.py --index 0..3 order.  Frozen: adding a
# staging must never renumber these.
SMOKE_KEYS: tuple[str, ...] = ("O-24", "O-32", "G-21", "O-15")
# The 2026-08-27 re-stagings, selected by `--family <key>`, never by --index.
RESTAGE_KEYS: tuple[str, ...] = (
    "O-24__nb",
    "O-32__physics_ramp",
    "G-21__theatre_curtain",
    "G-21__lab_scanner",
)
ITEM_KEYS: tuple[str, ...] = tuple(ITEMS)


def get_item(key: str) -> CcnfItem:
    """Return the registered staging addressed by ``key`` or raise ``KeyError``.

    Args:
        key: Registry key -- a bare VBVR family for the four smoke stagings (``"O-32"``) or
            ``"<family>__<variant>"`` for a re-staging (``"O-32__physics_ramp"``).

    Returns:
        The frozen :class:`CcnfItem`.

    Raises:
        KeyError: If no staging carries that key.
    """
    if key not in ITEMS:
        raise KeyError(f"unknown CCNF item {key!r}; known: {sorted(ITEMS)}")
    return ITEMS[key]


def selected_items(keys: list[str] | None) -> list[CcnfItem]:
    """Resolve a CLI key list (``None`` or empty means every registered staging).

    Args:
        keys: Registry keys, or ``None``/empty for all of them.

    Returns:
        The matching items, in the order given (registry order when ``keys`` is empty).
    """
    if not keys:
        return list(ITEMS.values())
    return [get_item(key) for key in keys]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--list", action="store_true", help="print the registry as JSON")
    parser.add_argument(
        "--family",
        nargs="*",
        help=f"restrict to these registry keys (default: all of {list(ITEM_KEYS)})",
    )
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    items = selected_items(args.family)
    if args.list:
        print(
            json.dumps({item.key: item.to_dict() for item in items}, indent=2, ensure_ascii=False)
        )
    for item in items:
        missing = [
            str(p)
            for p in (item.plate, *(item.abstract_path(k) for k in item.abstract_files))
            if not p.exists()
        ]
        logger.info(
            "%s (%s/%s) inputs present: %s",
            item.key,
            item.family,
            item.variant,
            "yes" if not missing else missing,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
