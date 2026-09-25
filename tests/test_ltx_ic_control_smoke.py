"""Pure checks for the LTX IC-LoRA control runner."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "scripts" / "natural_frontier" / "run_ltx_ic_control_smoke.py"
SPEC = importlib.util.spec_from_file_location("run_ltx_ic_control_smoke", SCRIPT)
assert SPEC and SPEC.loader
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


def test_control_strengths_are_deduplicated_in_order() -> None:
    assert runner.validate_control_strengths([1.0, 0.8, 1.0]) == [1.0, 0.8]


@pytest.mark.parametrize("bad", [0.0, -0.1, 1.1])
def test_control_strengths_reject_invalid_values(bad: float) -> None:
    with pytest.raises(ValueError, match="in \\(0, 1\\]"):
        runner.validate_control_strengths([bad])


def test_explicit_vae_tiles_accept_ltx_grid() -> None:
    runner.validate_vae_tiles(384, 64, 32, 8)


@pytest.mark.parametrize(
    ("values", "message"),
    [
        ((383, 64, 32, 8), "divisible by 32"),
        ((384, 64, 31, 8), "divisible by 8"),
        ((64, 64, 32, 8), "spatial overlap"),
        ((384, 64, 8, 8), "temporal overlap"),
    ],
)
def test_explicit_vae_tiles_reject_invalid_layout(
    values: tuple[int, int, int, int], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        runner.validate_vae_tiles(*values)


def test_runner_matches_official_inference_mode_contract() -> None:
    source = SCRIPT.read_text()
    assert "with torch.inference_mode():" in source
    inference_block = source.split("with torch.inference_mode():", maxsplit=1)[1]
    assert inference_block.index("encode_video(") < inference_block.index("record.update(")
