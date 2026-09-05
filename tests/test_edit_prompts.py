"""The edit-prompt grammar is load-bearing; these tests keep it from drifting.

A single framing word turned O-15 into a close-up on 2026-09-04, and an instruction word
would ask the editor to compute an outcome the guide already fixes.  Both vocabularies are
banned in every prompt the pipeline can emit.  v2 also REQUIRES what v1 lacked: each input's
role, timed motion clauses, and a final-state clause -- Google's own guidance for Omni.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "natural_alt"))

import edit_prompts as E  # noqa: E402
import google_client  # noqa: E402

FAMILIES = sorted(E.EDIT_SPECS)


@pytest.mark.parametrize("family", FAMILIES)
def test_plate_prompt_has_no_banned_words(family: str) -> None:
    """A framing word is an instruction to reframe; an instruction word asks for a solve."""
    assert E.banned_words_in(E.plate_prompt(family)) == []


@pytest.mark.parametrize("family", FAMILIES)
def test_video_prompt_has_no_banned_words(family: str) -> None:
    """Same rule, second stage."""
    assert E.banned_words_in(E.video_prompt(family)) == []


@pytest.mark.parametrize("family", FAMILIES)
def test_plate_prompt_follows_googles_edit_template(family: str) -> None:
    """'Using the provided image ... change only ... Keep everything else exactly the same.'"""
    text = E.plate_prompt(family)
    assert text.startswith("Using the provided image")
    assert "change only" in text
    assert "Keep everything else exactly the same" in text


@pytest.mark.parametrize("family", FAMILIES)
def test_video_prompt_states_each_inputs_role(family: str) -> None:
    """Omni guidance: say what the video is for and what the image is for."""
    text = E.video_prompt(family)
    assert "structure and motion reference" in text
    assert "<IMAGE_REF_0> is the first frame" in text
    assert "<IMAGE_REF_0>" not in E.plate_prompt(family)


@pytest.mark.parametrize("family", FAMILIES)
def test_video_prompt_has_timed_motion_covering_the_clip(family: str) -> None:
    """Motion goes in [a-bs] clauses that start at 0 and end at the clip's duration."""
    spec = E.EDIT_SPECS[family]
    text = E.video_prompt(family)
    spans = [(float(a), float(b)) for a, b in re.findall(r"\[(\d+\.\d)-(\d+\.\d)s\]", text)]
    assert spans, "no timed clauses"
    assert spans[0][0] == 0.0
    assert abs(spans[-1][1] - spec.duration_s) < 0.05
    for (_, b1), (a2, _) in zip(spans, spans[1:]):
        assert abs(b1 - a2) < 0.05, "timed clauses must be contiguous"


@pytest.mark.parametrize("family", FAMILIES)
def test_video_prompt_describes_the_final_frame(family: str) -> None:
    """The owner's requirement: the end state is named, not left to the model."""
    text = E.video_prompt(family)
    assert "In the final frame," in text
    assert E.EDIT_SPECS[family].final_state in text


@pytest.mark.parametrize("family", FAMILIES)
def test_video_prompt_ends_with_keep_everything_else(family: str) -> None:
    """Google's one non-negotiable for editing prompts."""
    assert E.video_prompt(family).rstrip().endswith("Keep everything else the same.")


@pytest.mark.parametrize("family", FAMILIES)
def test_every_spec_names_something_to_protect(family: str) -> None:
    """The protect clause is the whole point; an empty one is a silent regression."""
    assert len(E.EDIT_SPECS[family].protect) > 40


@pytest.mark.parametrize("family", FAMILIES)
def test_motion_fractions_are_well_formed(family: str) -> None:
    """Fractions in [0,1], ascending, contiguous -- or the seconds in the prompt are wrong."""
    motion = E.EDIT_SPECS[family].motion
    assert motion[0][0] == 0.0
    assert motion[-1][1] == 1.0
    for (a, b, _), (c, _, _) in zip(motion, motion[1:]):
        assert 0.0 <= a < b <= 1.0
        assert b == c


def test_stagings_follow_the_owner_rules() -> None:
    """Named tabletop traps and the non-physical candy staging are gone."""
    assert E.EDIT_SPECS["O-15"].variant not in {
        "air_hockey_table",
        "billiards_table",
        "foosball_pitch",
        "pinball_playfield",
    }
    assert E.EDIT_SPECS["O-17"].variant != "candy_wrappers"


def test_banned_lists_catch_the_original_failure() -> None:
    """The caption that reframed O-15 must be caught, or the ban is decorative."""
    original = (
        "Photorealistic close product shot of a billiard table, brushed slate bed under "
        "taut cloth, polished resin ball with a crisp specular highlight, soft overhead "
        "softbox light, shallow depth of field, locked tripod camera, real materials."
    )
    found = E.banned_words_in(original)
    assert "product shot" in found
    assert "depth of field" in found


def test_banned_lists_catch_the_abstract_task_text() -> None:
    """The VBVR task prompt itself is an instruction and must be caught."""
    abstract = (
        "Simulate the ball bouncing 6 times off the boundary walls. Using Snell's law, predict"
    )
    found = E.banned_words_in(abstract)
    assert "simulate" in found
    assert "snell" in found
    assert "predict" in found


def test_describing_motion_is_allowed() -> None:
    """v2 requires motion and end-state description; those words must not be banned."""
    assert E.banned_words_in("the puck rebounds off the boards six times and comes to rest") == []


def test_omni_refuses_a_reference_the_prompt_never_mentions(tmp_path: Path) -> None:
    """A plate the instruction does not name is an attachment the model cannot use."""
    guide = tmp_path / "g.mp4"
    guide.write_bytes(b"x")
    with pytest.raises((ValueError, google_client.GoogleApiError)):
        google_client.restyle_video(
            client=object(),
            guide=guide,
            instruction="no reference here",
            dest=tmp_path / "o.mp4",
            reference=tmp_path / "plate.png",
        )


def test_pad_image_matches_video_pad_geometry(tmp_path: Path) -> None:
    """The plate must land on the same pixels as frame 0 of the padded clip."""
    import cv2  # noqa: PLC0415
    import numpy as np  # noqa: PLC0415

    src = tmp_path / "plate.png"
    cv2.imwrite(str(src), np.full((1024, 1024, 3), 200, np.uint8))
    box = google_client.aspect_pad_box(1024, 1024, "16:9")
    assert box is not None
    out = google_client.pad_image_to_box(src, tmp_path / "pad.png", box)
    padded = cv2.imread(str(out))
    assert padded.shape[:2] == (box.padded_height, box.padded_width)
    assert int(padded[512, box.left + 512, 0]) == 200
    assert int(padded[512, 10, 0]) == 0
