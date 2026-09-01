"""Unit checks for the guided (ground-truth) LTX backend's pure logic.

This backend is handed the answer on purpose, so its invariants are about *not silently
becoming an unguided generator* and about never leaving the answer-bearing final frame
unpinned. Nothing here touches torch, diffusers or the staged checkpoint.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "natural_alt"))

from backends import base, ltx_condition  # noqa: E402


def test_backend_is_registered() -> None:
    """The registry must resolve the guided backend separately from the i2v one."""
    assert "ltx_condition" in base.BACKEND_REGISTRY
    assert base.BACKEND_REGISTRY["ltx_condition"] != base.BACKEND_REGISTRY["ltx"]


def test_spec_marks_it_as_answer_bearing() -> None:
    """The spec must advertise end-image support and say it is ground truth, not a test."""
    spec = ltx_condition.LtxConditionBackend().spec
    assert spec.supports_end_image is True
    assert "GROUND-TRUTH" in spec.notes


def test_from_args_reads_defaults_off_a_bare_namespace() -> None:
    """One namespace carries every family's flags, so each must have a default."""
    backend = ltx_condition.LtxConditionBackend.from_args(argparse.Namespace())
    assert backend.stride == ltx_condition.DEFAULT_STRIDE
    assert backend.strength == ltx_condition.DEFAULT_STRENGTH


@pytest.mark.parametrize("stride", [1, 2, 4, 8, 16, 40])
def test_final_frame_is_always_pinned(stride: int) -> None:
    """The answer lives on the last frame; leaving it free lets a restyle change it."""
    idx = ltx_condition.condition_indices(80, 81, stride)
    assert idx[0] == 0
    assert idx[-1] == 80


def test_condition_indices_rejects_a_zero_stride() -> None:
    """A zero stride would pin nothing and silently unground the run."""
    with pytest.raises(ValueError, match="must be positive"):
        ltx_condition.condition_indices(80, 81, 0)


def test_guide_frame_mapping_spans_the_whole_guide() -> None:
    """Guide and generation differ in length (80 @16fps vs 8k+1), so mapping is proportional."""
    assert ltx_condition.guide_frame_for(0, 81, 80) == 0
    assert ltx_condition.guide_frame_for(80, 81, 80) == 79
    mid = ltx_condition.guide_frame_for(40, 81, 80)
    assert 38 <= mid <= 41


def test_generate_refuses_without_a_guide(tmp_path: Path) -> None:
    """Without a guide this backend would become the very thing it exists to replace."""
    backend = ltx_condition.LtxConditionBackend(model_dir=tmp_path)
    with pytest.raises(ValueError, match="'guide' render is REQUIRED"):
        backend.generate(tmp_path / "x.png", None, "p", "", 0, 81, 1024, 1024)


def test_generate_refuses_an_unknown_option(tmp_path: Path) -> None:
    """A silently dropped option is a wrong clip that looks right."""
    backend = ltx_condition.LtxConditionBackend(model_dir=tmp_path)
    with pytest.raises(ValueError, match="unknown option"):
        backend.generate(
            tmp_path / "x.png", None, "p", "", 0, 81, 1024, 1024, guide="g.mp4", bogus=1
        )


def test_discover_guides_skips_a_failed_verification(tmp_path: Path) -> None:
    """A render whose own manifest flags the answer must never be offered as ground truth."""
    import run_ltx_guided as R

    for name, ok in (("good", True), ("bad", False)):
        d = tmp_path / "O-15" / "00" / "variants" / name
        d.mkdir(parents=True)
        (d / "ground_truth.mp4").write_bytes(b"x")
        (d / "render_manifest.json").write_text(
            json.dumps(
                {
                    "family": "O-15",
                    "variant_id": name,
                    "verification": {"endpoint_within_tolerance": ok},
                }
            )
        )
    found = R.discover_guides(tmp_path, per_family=5)
    assert [f[2] for f in found] == ["good"]


def test_appearance_captions_never_state_the_task() -> None:
    """The guide fixes the outcome; task text in the caption would fight it."""
    import run_ltx_guided as R

    banned = ("bounce", "fall", "topple", "reach", "solve", "answer", "stops")
    for family, caption in R.APPEARANCE.items():
        lowered = caption.lower()
        for word in banned:
            assert word not in lowered, f"{family} caption states the task: {word!r}"
