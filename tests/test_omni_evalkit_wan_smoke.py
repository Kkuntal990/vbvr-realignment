"""WAN smoke input-boundary and spatial/timing tests without GPU dependencies."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
from PIL import Image

SCRIPT = Path(__file__).parents[1] / "scripts/eval/omni_evalkit_wan_smoke.py"
SPEC = importlib.util.spec_from_file_location("omni_wan_smoke", SCRIPT)
smoke = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(smoke)


def fixture_input(root: Path, **overrides: object) -> dict:
    """Create a minimal safe manifest and its actual image."""
    row = {
        "item_id": "G-131/00000",
        "family": "G-131",
        "sample_id": "00000",
        "bench_split": "In-Domain_50",
        "first_frame": "first.png",
        "prompt": "Select an item.",
        **overrides,
    }
    Image.new("RGB", (1280, 720)).save(root / "first.png")
    (root / "model_inputs.jsonl").write_text(json.dumps(row) + "\n")
    return row


@pytest.mark.parametrize("frames,generated", [(120, 121), (144, 145), (121, 121), (122, 125)])
def test_duration_is_rounded_without_temporal_stretch(tmp_path, frames, generated):
    fixture_input(tmp_path)
    plan = smoke.make_plan(tmp_path, {"G-131/00000": frames})
    assert plan[0]["generated_frames"] == generated
    assert plan[0]["expected_duration_s"] == generated / 24
    assert plan[0]["source_dimensions"] == [1280, 720]


@pytest.mark.parametrize("field", ["ground_truth", "review_summary", "solution", "flags"])
def test_oracle_fields_are_rejected(tmp_path, field):
    fixture_input(tmp_path, **{field: "must not reach the model"})
    with pytest.raises(ValueError, match="six safe input fields"):
        smoke.make_plan(tmp_path, {"G-131/00000": 120})


def test_duplicate_inputs_fail(tmp_path):
    row = fixture_input(tmp_path)
    with (tmp_path / "model_inputs.jsonl").open("a") as handle:
        handle.write(json.dumps(row) + "\n")
    with pytest.raises(ValueError, match="Duplicate"):
        smoke.make_plan(tmp_path, {"G-131/00000": 120})


def test_square_image_is_not_silently_stretched(tmp_path):
    fixture_input(tmp_path)
    Image.new("RGB", (720, 720)).save(tmp_path / "first.png")
    with pytest.raises(ValueError, match="aspect distortion"):
        smoke.make_plan(tmp_path, {"G-131/00000": 120})


def test_manifest_paths_cannot_escape(tmp_path):
    fixture_input(tmp_path, first_frame="../secret.png")
    with pytest.raises(ValueError, match="escapes dataset"):
        smoke.make_plan(tmp_path, {"G-131/00000": 120})


def test_overlong_smoke_is_rejected(tmp_path):
    fixture_input(tmp_path)
    with pytest.raises(ValueError, match="1–192"):
        smoke.make_plan(tmp_path, {"G-131/00000": 654})
