"""Tests for the 2AFC realism probe's scoring logic.

The probe's whole value is that it produces a number nobody can argue with, so the tests
target the two ways such a number goes wrong quietly: an unparsable reply being counted as
a loss (which pushes a result below its own chance floor), and a position-biased judge
being read as a preference (which invents an effect out of left-right order).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

PROBE = Path(__file__).resolve().parents[1] / "scripts" / "probe"


def _load(name: str):
    """Import a probe script by path; they are scripts, not an installed package."""
    if str(PROBE) not in sys.path:
        sys.path.insert(0, str(PROBE))
    spec = importlib.util.spec_from_file_location(name, PROBE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    # Registered BEFORE exec: @dataclass resolves annotations through
    # sys.modules[cls.__module__], which is None for a module that is not yet there.
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


probe = _load("realism_2afc")


class TestPickLetter:
    def test_explicit_marker_wins(self):
        assert probe.pick_letter("Image A has plastic shading. Answer: B") == 1

    def test_marker_beats_earlier_mentions(self):
        # A reply that discusses A at length then answers B must score B.
        text = "A looks sharp. A has bloom. A is suspicious.\nAnswer: B"
        assert probe.pick_letter(text) == 1

    def test_falls_back_to_last_mention(self):
        # A truncated thinking block never closes </think> and never reaches the marker;
        # the LAST letter mentioned is the closest thing to a conclusion.
        assert probe.pick_letter("maybe A, but the wear on B is convincing, so B") == 1

    def test_unparsable_returns_none(self):
        assert probe.pick_letter("I cannot determine which is which.") is None

    def test_none_is_not_a_loss(self):
        # Guards the specific bug the docstring calls out: None must be distinguishable
        # from "chose index 0", or unparsable replies silently become wins for arm A.
        assert probe.pick_letter("no letters here") is not probe.LETTERS.index("A")


class TestPairResult:
    def test_coverage_excludes_unparsed(self):
        r = probe.PairResult(label="x", n=10, parsed=8)
        assert r.coverage == pytest.approx(0.8)

    def test_rate_averages_orders_not_judgements(self):
        # 4 of 4 in one order, 0 of 1 in the other. Pooling would give 4/5 = 0.80 and let
        # the better-covered order dominate; averaging the orders gives 0.50.
        r = probe.PairResult(label="x", n=5, parsed=5, wins_ab=4, n_ab=4, wins_ba=0, n_ba=1)
        assert r.rate == pytest.approx(0.5)

    def test_position_bias_is_the_order_gap(self):
        r = probe.PairResult(label="x", n=4, parsed=4, wins_ab=2, n_ab=2, wins_ba=0, n_ba=2)
        assert r.position_bias == pytest.approx(1.0)

    def test_no_parsed_items_yields_none_not_zero(self):
        # 0.0 would read as "arm B never won"; None reads as "we did not measure".
        r = probe.PairResult(label="x", n=6, parsed=0)
        assert r.rate is None
        assert r.to_dict()["rate"] is None

    def test_single_order_still_reports_a_rate(self):
        r = probe.PairResult(label="x", n=2, parsed=2, wins_ab=1, n_ab=2)
        assert r.rate == pytest.approx(0.5)
        assert r.position_bias is None


class TestFindClips:
    def test_parses_family_sample_variant(self, tmp_path):
        clip = tmp_path / "O-39" / "00" / "variants" / "corn_maze" / "ground_truth.mp4"
        clip.parent.mkdir(parents=True)
        clip.write_bytes(b"")
        assert probe.find_clips(tmp_path, set()) == {"O-39/00/corn_maze": clip}

    def test_family_filter_applies(self, tmp_path):
        for family in ("O-39", "O-15"):
            clip = tmp_path / family / "00" / "variants" / "v" / "ground_truth.mp4"
            clip.parent.mkdir(parents=True)
            clip.write_bytes(b"")
        assert set(probe.find_clips(tmp_path, {"O-39"})) == {"O-39/00/v"}


class TestClipFrames:
    @staticmethod
    def _write_clip(path: Path, frames: int) -> None:
        cv2 = pytest.importorskip("cv2")
        writer = cv2.VideoWriter(
            str(path), cv2.VideoWriter_fourcc(*"mp4v"), 10.0, (32, 32)
        )
        for i in range(frames):
            frame = np.full((32, 32, 3), i * 8 % 256, dtype=np.uint8)
            writer.write(frame)
        writer.release()

    def test_samples_include_both_endpoints(self, tmp_path):
        clip = tmp_path / "c.mp4"
        self._write_clip(clip, 20)
        got = probe.clip_frames(clip, 3, 64)
        assert len(got) == 3

    def test_unreadable_clip_returns_empty(self, tmp_path):
        bad = tmp_path / "bad.mp4"
        bad.write_bytes(b"not a video")
        assert probe.clip_frames(bad, 3, 64) == []
