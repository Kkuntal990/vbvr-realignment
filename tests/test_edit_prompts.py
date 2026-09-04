"""The edit-prompt grammar is load-bearing; these tests keep it from drifting.

A single framing word turned O-15 into a close-up on 2026-09-04, and a single task word
would leak the answer into the conditioning.  Both vocabularies are banned in every prompt
the pipeline can emit, and the four clauses must appear in order.
"""

from __future__ import annotations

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
    """A framing word is an instruction to reframe; a task word leaks the answer."""
    assert E.banned_words_in(E.plate_prompt(family)) == []


@pytest.mark.parametrize("family", FAMILIES)
def test_video_prompt_has_no_banned_words(family: str) -> None:
    """Same rule, second stage."""
    assert E.banned_words_in(E.video_prompt(family)) == []


@pytest.mark.parametrize("family", FAMILIES)
def test_four_clauses_in_order(family: str) -> None:
    """change -> keep -> protect -> add nothing, always, so no prompt can omit a clause."""
    spec = E.EDIT_SPECS[family]
    for text in (E.plate_prompt(family), E.video_prompt(family)):
        i_change = text.index(spec.change)
        i_keep = text.index(E.UNIVERSAL_KEEP)
        i_protect = text.index(spec.protect)
        i_nothing = text.index(E.ADD_NOTHING)
        assert i_change < i_keep < i_protect < i_nothing


@pytest.mark.parametrize("family", FAMILIES)
def test_video_prompt_addresses_the_reference(family: str) -> None:
    """Without <IMAGE_REF_0> in the text the plate is an unexplained attachment."""
    assert "<IMAGE_REF_0>" in E.video_prompt(family)
    assert "<IMAGE_REF_0>" not in E.plate_prompt(family)


@pytest.mark.parametrize("family", FAMILIES)
def test_every_spec_names_something_to_protect(family: str) -> None:
    """The protect clause is the whole point; an empty one is a silent regression."""
    assert len(E.EDIT_SPECS[family].protect) > 40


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


def test_banned_lists_catch_task_narration() -> None:
    """The VACE prompt style must be caught too."""
    vace = "collects the three small maintenance markers in their scheduled order"
    assert "collect" in E.banned_words_in(vace)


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
    assert int(padded[512, box.left + 512, 0]) == 200  # content where it should be
    assert int(padded[512, 10, 0]) == 0  # black bar where it should be
