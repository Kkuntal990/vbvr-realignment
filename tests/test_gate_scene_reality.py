"""Tests for the pure logic of the scene-reality gate (no GPU needed)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "themes"))

import gate_scene_reality as gate  # noqa: E402


def reading(variant: str, kind: str | None, name: str = "x", hit: bool = True) -> gate.SceneReading:
    return gate.SceneReading("O-39", variant, 0, name, kind, hit, False)


def test_pick_letter_takes_the_last_match_not_the_first() -> None:
    """A thinking chain names options before deciding; the decision is at the end."""
    text = "Could be A, or maybe C ... on reflection\nAnswer: B"
    assert gate.pick_letter(text) == 1


def test_pick_letter_survives_an_unterminated_thinking_block() -> None:
    """A truncated chain never closes </think>, so parsing must not depend on it."""
    assert gate.pick_letter("<think>weighing A against C. It is C") == 2


def test_pick_letter_returns_none_rather_than_guessing() -> None:
    assert gate.pick_letter("I cannot tell from this image.") is None


def test_clean_name_strips_thinking_and_boilerplate() -> None:
    assert gate.clean_name("<think>hmm</think>\nAnswer: A corn maze seen from above") == (
        "corn maze seen from above"
    )


def test_domain_keywords_include_id_tokens_and_synonyms() -> None:
    words = gate.domain_keywords("corn_maze")
    assert {"corn", "maze"} <= words
    assert "maize" in words


def test_control_that_reads_as_a_place_invalidates_the_run() -> None:
    """If the abstract twin reads as a real place the question is not discriminating."""
    rows = [reading("abstract", gate.KIND_RENDER) for _ in range(4)]
    assert gate.summarise(rows, "abstract", is_control=True).verdict == "INSTRUMENT_BROKEN"


def test_control_reading_as_a_diagram_passes() -> None:
    rows = [reading("abstract", gate.KIND_DIAGRAM) for _ in range(4)]
    assert gate.summarise(rows, "abstract", is_control=True).verdict == "CONTROL_OK"


def test_staging_read_as_a_diagram_fails() -> None:
    rows = [reading("refinery_pipes", gate.KIND_DIAGRAM) for _ in range(4)]
    assert gate.summarise(rows, "refinery_pipes", is_control=False).verdict == "READS_AS_DIAGRAM"


def test_right_kind_but_wrong_domain_is_its_own_failure() -> None:
    """Reading as a place is not enough; it has to read as THE place."""
    rows = [reading("refinery_pipes", gate.KIND_RENDER, hit=False) for _ in range(4)]
    assert gate.summarise(rows, "refinery_pipes", is_control=False).verdict == "WRONG_DOMAIN"


def test_low_parse_coverage_is_unreliable_not_a_failure() -> None:
    """An unparsable reply must never be scored as a bad staging."""
    rows = [reading("corn_maze", None) for _ in range(3)] + [
        reading("corn_maze", gate.KIND_PHOTOGRAPH)
    ]
    assert gate.summarise(rows, "corn_maze", is_control=False).verdict == "UNRELIABLE"


def test_place_rate_counts_photographs_and_renders_of_real_places() -> None:
    rows = [
        reading("corn_maze", gate.KIND_PHOTOGRAPH),
        reading("corn_maze", gate.KIND_RENDER),
        reading("corn_maze", gate.KIND_DIAGRAM),
        reading("corn_maze", gate.KIND_RENDER),
    ]
    verdict = gate.summarise(rows, "corn_maze", is_control=False)
    assert verdict.place_rate == 0.75
    assert verdict.photo_rate == 0.25
    assert verdict.verdict == "OK"
