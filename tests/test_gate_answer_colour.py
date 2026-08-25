"""Tests for the answer-colour staging gate."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "themes"))

import gate_answer_colour as gate  # noqa: E402


def solid(colour: tuple[int, int, int], size: int = 64) -> np.ndarray:
    return np.full((size, size, 3), colour, dtype=np.uint8)


def test_colour_mask_matches_target_hue() -> None:
    image = solid((30, 30, 30))
    image[10:20, 10:20] = (0, 200, 0)
    mask = gate.colour_mask(image, (0, 128, 0))
    assert mask[10:20, 10:20].all()
    assert not mask[40:50, 40:50].any()


def test_colour_mask_tolerates_view_transform_shift() -> None:
    """AgX moves value and saturation far more than hue, so a shifted green still matches."""
    image = solid((20, 20, 20))
    image[5:15, 5:15] = (38, 149, 12)  # measured off a real billiards render
    assert gate.colour_mask(image, (0, 128, 0))[5:15, 5:15].mean() > 0.9


def test_colour_mask_rejects_desaturated_neighbour() -> None:
    """Green baize sits at the ball's hue but well under the saturation floor."""
    image = solid((96, 115, 97))
    assert gate.colour_mask(image, (0, 128, 0)).sum() == 0


def test_largest_blob_ignores_scattered_speckle() -> None:
    mask = np.zeros((60, 60), dtype=bool)
    mask[10:20, 10:20] = True  # 100 px object
    mask[40, 40] = mask[45, 50] = True  # speckle
    size, centroid = gate.largest_blob(mask)
    assert size == 100
    assert centroid == pytest.approx((14.5, 14.5))


def test_largest_blob_reports_saturation_instead_of_hanging() -> None:
    mask = np.ones((600, 600), dtype=bool)  # 360k > MAX_LABELLED_PIXELS
    assert gate.largest_blob(mask)[0] == -1


def test_judge_flags_occlusion() -> None:
    """The factory_floor v2 regression: the lip covered the tote's coloured top face."""

    def reading(blob: int, outside: int = 0) -> gate.ColourReading:
        return gate.ColourReading(
            "O-15",
            "factory_floor",
            0,
            "ball",
            (0, 128, 0),
            blob + outside,
            blob,
            (0.0, 0.0),
            outside,
        )

    verdict = gate.judge("O-15", "factory_floor", [reading(362)], [reading(2226)])
    assert verdict.verdict == "OCCLUDED"
    assert verdict.blob_ratio < gate.OCCLUSION_RATIO


def test_judge_flags_same_hue_scenery() -> None:
    def reading(blob: int, outside: int) -> gate.ColourReading:
        return gate.ColourReading(
            "O-15",
            "billiards_table",
            0,
            "ball",
            (0, 128, 0),
            blob + outside,
            blob,
            (0.0, 0.0),
            outside,
        )

    verdict = gate.judge("O-15", "billiards_table", [reading(3668, 19679)], [reading(3600, 0)])
    assert verdict.verdict == "DISTRACTOR"


def test_judge_refuses_to_score_against_a_blind_reference() -> None:
    """A reference with no blob makes every ratio meaningless; say so, do not return 0.0."""

    def reading(blob: int) -> gate.ColourReading:
        return gate.ColourReading("O-18", "fog_tank", 0, "ray", (0, 128, 0), blob, blob, None, 0)

    assert gate.judge("O-18", "fog_tank", [reading(500)], [reading(3)]).verdict == "UNMEASURABLE"


def test_answer_objects_picks_up_rewards_as_well_as_objects() -> None:
    metadata = {
        "parameters": {
            "objects": [{"symbol": "ball", "color": [0, 128, 0]}, {"symbol": "path"}],
            "rewards": [{"id": 0, "color": [255, 100, 100]}],
        }
    }
    found = gate.answer_objects(metadata)
    assert len(found) == 2
    assert {tuple(o["color"]) for o in found} == {(0, 128, 0), (255, 100, 100)}


def _reading(symbol: str, blob: int, outside: int = 0) -> gate.ColourReading:
    total = (blob if blob > 0 else 0) + outside
    return gate.ColourReading(
        "O-39", "corn_maze", 0, symbol, (50, 200, 50), total, blob, (0.0, 0.0), outside
    )


def test_saturation_sentinel_survives_the_per_symbol_maximum() -> None:
    """max(0, -1) silently turned a saturated symbol into an 'occluded' one."""
    staged = [_reading("start", 700), _reading("path", -1, 582_758)]
    reference = [_reading("start", 800), _reading("path", -1, 500_000)]
    verdict = gate.judge("O-39", "corn_maze", staged, reference)
    # 'path' is unmeasurable in the REFERENCE too, so it is excluded, not scored.
    assert "path" in verdict.unmeasurable_symbols
    assert verdict.verdict == "OK"


def test_symbol_the_reference_cannot_resolve_is_excluded_not_scored() -> None:
    """O-39's solution polyline carries a colour but is deliberately never rendered."""
    staged = [_reading("start", 700), _reading("path", 3)]
    reference = [_reading("start", 800), _reading("path", 4)]
    verdict = gate.judge("O-39", "corn_maze", staged, reference)
    assert verdict.unmeasurable_symbols == ["path"]
    assert verdict.per_symbol_ratio == pytest.approx({"start": 0.875})


def test_staging_that_paints_the_scene_the_answer_colour_is_saturated() -> None:
    staged = [_reading("start", -1, 400_000)]
    reference = [_reading("start", 800)]
    assert gate.judge("O-39", "corn_maze", staged, reference).verdict == "SATURATED"


def test_the_weakest_measurable_symbol_governs() -> None:
    """One unreadable reward marker breaks the task even if the others are fine."""
    staged = [_reading("0", 4272), _reading("1", 5343), _reading("2", 7)]
    reference = [_reading("0", 4000), _reading("1", 5000), _reading("2", 4000)]
    verdict = gate.judge("G-12", "car_park", staged, reference)
    assert verdict.verdict == "OCCLUDED"
    assert verdict.per_symbol_ratio["2"] < 0.01
    assert verdict.per_symbol_ratio["0"] > 1.0


def test_all_symbols_unmeasurable_reports_unmeasurable() -> None:
    staged = [_reading("path", 5)]
    reference = [_reading("path", 5)]
    assert gate.judge("O-39", "x", staged, reference).verdict == "UNMEASURABLE"
