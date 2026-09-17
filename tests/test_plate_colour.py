"""Contract tests for the plate-stage colour check.

MEASURED 2026-09-17 on ``G-8/00000/smoke_allotment_soap_curing``: a clip that was correct in
every measured respect -- each object 0.4-2.0 px from its target, found in 100% of frames, zero
settle drift, the right final state -- was rejected because ``gate_track.end_colour_counts``
counted a stack of KRAFT PAPER as a second pale-green soap bar, 60,353 px at 28.3 in OpenCV Lab
against ``COLOUR_TOL_LAB = 32``. The collision was already in ``plate_first.png``; the plate
gates simply never ran that check, so one bad staging burned every draw of every one of its
family's five samples.

The colours below are the measured ones, round-tripped through OpenCV Lab: the soap bar's plate
seed is Lab (218, 112, 145) and the kraft stack is Lab (197, 131, 145) -- exactly 28.3 apart.
"""

from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "natural_alt"))

import abstract_state  # noqa: E402
import gate_track  # noqa: E402
import generic_theme as GT  # noqa: E402

SIDE = 256
N_FRAMES = 6
# abstract palette: saturated, on plain white -- what the tracker reads
ABSTRACT_A = (0, 255, 0)
ABSTRACT_B = (255, 0, 0)
# natural palette: the measured plate colours, given as OpenCV Lab and converted once
LAB_BAR = (218, 112, 145)  # the pale-green soap bar's plate seed
LAB_KRAFT = (197, 131, 145)  # the kraft-paper stack: 28.3 from the bar, inside a tolerance of 32
LAB_COMPOST = (60, 128, 134)  # the dark ground
LAB_OTHER = (150, 150, 90)  # the second tracked bar
LAB_DARK_PROP = (100, 128, 134)  # the same prop made DARK instead of neutral

A_BOX = (40, 88, 40, 88)  # y0, y1, x0, x1
B_BOX = (40, 88, 160, 208)
PROP_BOX = (180, 244, 180, 244)


def bgr(lab: tuple[int, int, int]) -> list[int]:
    """The BGR whose OpenCV Lab is ``lab`` (round-trips exactly for these values)."""
    return cv2.cvtColor(np.array([[list(lab)]], np.uint8), cv2.COLOR_LAB2BGR)[0, 0].tolist()


def fill(img: np.ndarray, box: tuple[int, int, int, int], colour: list[int] | tuple) -> None:
    y0, y1, x0, x1 = box
    img[y0:y1, x0:x1] = colour


def abstract_frames() -> list[np.ndarray]:
    """Two static saturated squares on plain white: two tracks, both alive throughout."""
    f = np.full((SIDE, SIDE, 3), 255, np.uint8)
    fill(f, A_BOX, ABSTRACT_A)
    fill(f, B_BOX, ABSTRACT_B)
    return [f.copy() for _ in range(N_FRAMES)]


def write_plates(out: Path, prop_lab: tuple[int, int, int] | None) -> None:
    """Ground, first and final plates for a staging with (optionally) one prop."""
    ground = np.full((SIDE, SIDE, 3), bgr(LAB_COMPOST), np.uint8)
    first = ground.copy()
    fill(first, A_BOX, bgr(LAB_BAR))
    fill(first, B_BOX, bgr(LAB_OTHER))
    if prop_lab is not None:
        fill(first, PROP_BOX, bgr(prop_lab))
        fill(ground, PROP_BOX, bgr(prop_lab))  # a prop is static: it is part of the ground
    out.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out / "plate_ground.png"), ground)
    cv2.imwrite(str(out / "plate_first.png"), first)
    cv2.imwrite(str(out / "plate_final.png"), first)  # nothing moves in this scene


def run(out: Path, prop_lab: tuple[int, int, int] | None) -> dict:
    frames = abstract_frames()
    tracks = [t for t in abstract_state.track_objects(frames) if max(t.areas) >= GT.MIN_TRACK_AREA]
    write_plates(out, prop_lab)
    return GT.plate_colour_check(out, frames, tracks, set())


def test_the_measured_collision_is_28_point_3_lab_apart() -> None:
    """The fixture is the measurement: the kraft seed sits 28.3 from the bar, tolerance 32."""
    d = float(np.linalg.norm(np.array(LAB_KRAFT, float) - np.array(LAB_BAR, float)))
    assert 28.0 < d < 28.6
    assert d < gate_track.COLOUR_TOL_LAB


def test_a_light_neutral_prop_fails_the_plate(tmp_path: Path) -> None:
    """The G-8 smoke defect, caught at plate time: a second blob of the tracked object's colour.

    The prop is 4,096 px against the bar's 2,304 -- over the half-area counting floor and under
    the ``MAX_GROWTH`` ceiling -- so ``end_colour_counts`` would have counted it in the clip.
    """
    res = run(tmp_path / "neutral", LAB_KRAFT)
    assert res["ok"] is False
    assert res["reasons"], "a failing plate must say why"
    hit = [g for g in res["groups"] if g["found"] > g["allowed"]]
    assert len(hit) == 1
    g = hit[0]
    assert g["expected"] == 1 and g["found"] == 2
    extra = g["extra"]
    assert len(extra) == 1
    cx, cy = extra[0]["centre"]
    assert abs(cx - 211.5) < 2 and abs(cy - 211.5) < 2  # the prop, not a tracked object
    assert extra[0]["area"] == 64 * 64
    assert abs(extra[0]["lab_distance"] - 28.3) < 1.0
    # the reason has to be actionable: centroid, area and distance all named
    assert "(212, 212)" in res["reasons"][0]
    assert "4096 px" in res["reasons"][0] and "28.3 Lab" in res["reasons"][0]


def test_the_same_prop_made_dark_passes(tmp_path: Path) -> None:
    """Lightness is the protective axis: the identical prop at L* 39 clears the tolerance."""
    res = run(tmp_path / "dark", LAB_DARK_PROP)
    assert res["ok"] is True
    assert res["reasons"] == []
    assert [g["found"] for g in res["groups"]] == [g["expected"] for g in res["groups"]]


def test_a_staging_with_no_props_passes(tmp_path: Path) -> None:
    """The control: both tracked objects are found exactly once and nothing else is."""
    res = run(tmp_path / "bare", None)
    assert res["ok"] is True
    assert len(res["groups"]) == 2
    for g in res["groups"]:
        assert g["expected"] == 1 and g["found"] == 1 and g["extra"] == []


def test_missing_plates_are_not_a_failure(tmp_path: Path) -> None:
    """A staging with no plates yet is the first-plate gate's business, not this check's."""
    res = GT.plate_colour_check(tmp_path, abstract_frames(), [], set())
    assert res["ok"] is True
