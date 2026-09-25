"""Pure checks for the LTX motion-transfer smoke."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "natural_frontier"))

import run_ltx_motion_smoke as ltx  # noqa: E402


def test_condition_order_keeps_photo_last() -> None:
    plan = ltx.CandidatePlan("O-18", "optical_gel", 0.25)
    assert plan.condition_order == ("full_vbvr_video", "photo_first_frame")
    assert plan.anchor_strength == 1.0


def test_strengths_are_deduplicated_in_order() -> None:
    assert ltx.validate_strengths([0.4, 0.25, 0.4]) == [0.4, 0.25]


@pytest.mark.parametrize("bad", [0, 1, -0.2, 1.2])
def test_strengths_reject_hard_or_missing_control(bad: float) -> None:
    with pytest.raises(ValueError, match="strictly between"):
        ltx.validate_strengths([bad])
