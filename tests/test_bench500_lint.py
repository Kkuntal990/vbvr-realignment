"""Contract tests for the diversity/detail linter.

Each test names the measured prior-campaign defect it is there to block.
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "natural_alt"))

import bench500_lint as L  # noqa: E402


def good(key: str, **kw: object) -> dict:
    """A staging that passes every per-staging rule."""
    v = {
        "key": key,
        "domain_tag": key,
        "scene": f"a {key} seen from directly above",
        "camera": "from directly above",
        "ground_abstract": "the plain white background",
        "ground": "a scrubbed beech worktop with a satin waxed finish, filling the whole frame",
        "setting": "a working bakery kitchen",
        "lighting": "Light rakes in from the left, from a window, picking out the glaze.",
        "props": [
            # dark, not neutral: a LIGHT prop is the measured collision (see prop-light below)
            "a folded charcoal cloth at the top right corner",
            "a flour scoop at the far left edge",
            "a stack of proving baskets beyond the worktop",
        ],
        "style": "Shot as a documentary photograph.",
        "elements": [
            {
                "abstract": "the red circle",
                "real": "a red enamelled tin lid",
                "kind": "mover",
                "detail": "Its rim is rolled and the enamel is chipped on one side.",
            }
        ],
        "motion": "The lid rolls right and stops where <LAST_FRAME> shows it.",
    }
    v.update(kw)
    return v


def rules(findings: list[dict], level: str | None = None) -> set[str]:
    return {f["rule"] for f in findings if level is None or f["level"] == level}


def test_a_complete_staging_passes() -> None:
    """The linter must not fire on a staging that does everything asked of it."""
    assert rules(L.check_one("G-8", good("bakery_worktop")), "ERROR") == set()


def test_the_drafting_table_signature_is_blocked() -> None:
    """'drafting' appeared in 86 of the 201 delivered plans; it is the rejected look."""
    v = good("x", scene="a wooden drafting table seen from above")
    assert "banned-term" in rules(L.check_one("G-8", v), "ERROR")


def test_an_answer_realised_as_light_is_blocked() -> None:
    """37% of the prior campaign projected its answer; the projection is what the veto rejected."""
    v = good("x", motion="A green highlight is projected onto the chosen tile.")
    assert "banned-treatment" in rules(L.check_one("G-8", v), "ERROR")


def test_an_element_without_a_detail_clause_is_blocked() -> None:
    """1 of 201 prior plans named a real subtype; the detail clause is the whole fix."""
    v = good("x", elements=[{"abstract": "the red circle", "real": "a red lid", "kind": "mover"}])
    assert "element-detail" in rules(L.check_one("G-8", v), "ERROR")


def test_an_element_whose_detail_names_no_construction_is_blocked() -> None:
    """Construction is what makes an object recognizable before any texture is added."""
    v = good(
        "x",
        elements=[
            {
                "abstract": "the red circle",
                "real": "a red lid",
                "kind": "mover",
                "detail": "It is a nice deep red and looks quite old.",
            }
        ],
    )
    assert "element-construction" in rules(L.check_one("G-8", v), "ERROR")


def test_a_prop_with_no_stated_position_is_blocked() -> None:
    """A prop with no position is a prop the model may place on top of a tracked object."""
    v = good("x", props=["a linen cloth", "a flour scoop at the far left", "baskets beyond it"])
    assert "prop-position" in rules(L.check_one("G-8", v), "ERROR")


def test_missing_lighting_is_blocked() -> None:
    """1 of 201 prior plans named a lighting direction."""
    assert "lighting-missing" in rules(L.check_one("G-8", good("x", lighting="")), "ERROR")


def test_pixel_measurements_in_the_video_prompt_are_blocked() -> None:
    """Measured: rendered as on-screen text in 3 of the first 6 clips inspected."""
    v = good("x", motion="The lid rolls 240 px to the right.")
    assert "video-pixels" in rules(L.check_one("G-8", v), "ERROR")


def test_three_stagings_on_a_table_trip_the_surface_cap() -> None:
    """table 78/201, desk 46, board 35: capping each at two would have blocked 159 of 201."""
    rows = [
        ("G-1", good("a", ground="a pine table top, satin waxed")),
        ("G-2", good("b", ground="an oak table top, satin waxed")),
        ("G-3", good("c", ground="a birch table top, satin waxed")),
    ]
    assert "surface-cap" in rules(L.check_corpus(rows), "ERROR")


def test_a_repeated_domain_tag_is_blocked() -> None:
    """Two stagings sharing a tag are one staging counted twice."""
    rows = [("G-1", good("twin")), ("G-2", good("twin"))]
    assert "domain-tag-unique" in rules(L.check_corpus(rows), "ERROR")


def test_an_all_indoor_corpus_fails_the_outdoor_quota() -> None:
    """The prior campaign had 0 outdoor scenes in 201. The floor exists to make that visible."""
    rows = [(f"G-{i}", good(f"bench_{i}")) for i in range(10)]
    found = [f for f in L.check_corpus(rows) if f["rule"] == "archetype-quota"]
    assert any("outdoor" in f["message"] for f in found)


def test_quotas_scale_to_the_corpus_actually_being_linted() -> None:
    """The floors are stated per 300 stagings, so a 30-staging sample must not demand 40."""
    rows = [(f"G-{i}", good(f"bench_{i}")) for i in range(30)]
    msg = next(f["message"] for f in L.check_corpus(rows) if "outdoor" in f.get("message", ""))
    assert "floor 4" in msg


def test_a_saturated_prop_colour_is_a_warning_not_an_error() -> None:
    """MEASURED 2026-09-17: hue purity is not the axis that failed, so this rule is advisory.

    The G-8 smoke was rejected by a NEUTRAL prop, not a coloured one -- kraft paper at 28.3 Lab
    from a pale-green soap bar against ``COLOUR_TOL_LAB = 32``. A saturated prop still has to be
    checked against every tracked hue in all five samples, so the rule stays; it is a WARN
    because a saturated prop that clears those hues is fine, whereas a light one is not.
    """
    v = good(
        "x", props=["a red toolbox at the far left", "a cloth at the top right", "a jar beyond it"]
    )
    found = L.check_one("G-8", v)
    assert "prop-colour" in rules(found, "WARN")
    assert "prop-colour" not in rules(found, "ERROR")


def test_a_light_neutral_prop_is_an_error() -> None:
    """MEASURED 2026-09-17 on the G-8 smoke: kraft paper was counted as a SECOND pale-green bar.

    ``end_colour_counts`` masked the final frame at ``COLOUR_TOL_LAB = 32`` per pixel and the
    kraft-paper stack measured 28.3 Lab from the soap bar's own seed, at 60,353 px -- far over
    the half-area counting floor. The abstract palette is pastel, so "make the prop neutral"
    is the wrong advice: a perfectly neutral grey at the bar's lightness measures 23.3, closer
    still. Lightness, not hue purity, is the protective axis.
    """
    v = good(
        "x",
        props=[
            "a stack of kraft paper sheets at the top-right corner",
            "a cloth at the top right",
            "a jar beyond it",
        ],
    )
    found = L.check_one("G-8", v)
    assert "prop-light" in rules(found, "ERROR")
    assert any("28.3" in f["message"] for f in found if f["rule"] == "prop-light")


def test_a_prop_that_moves_is_blocked() -> None:
    """A prop that animates is outside the frame-0 argument and inflates changed() everywhere."""
    v = good(
        "x",
        props=["a steaming kettle at the far left", "a cloth at the top right", "a jar beyond it"],
    )
    assert "prop-motion" in rules(L.check_one("G-8", v), "ERROR")


# --- the allocation rule ---------------------------------------------------------------------
#
# MEASURED 2026-09-17 over the first 20 planned families (60 stagings), which is why this rule
# exists: 39 stagings used a domain from their own allocated pool and 21 did not, so 11 of the
# 20 families abandoned the pool they were given for at least one staging -- and three of them
# (G-131, G-134, G-135) independently reached for the SAME domain, ``tilesetter_screed_floor``.
# That planning run was killed and re-planned from a corrected brief. All 60 tags did land
# somewhere in the 435-entry library, so what the fixture measures is pool discipline.


def allocation(pools: dict[str, list[str]]) -> dict:
    """An ``allocation.json`` shaped like the real one: private pools plus a shared reserve."""
    return {
        "allocation": {f: {"pool": [{"domain_tag": t} for t in ts]} for f, ts in pools.items()},
        "leftover": ["spare_lock_gate_sill", "spare_kiln_car_deck"],
    }


def ideation_dir(tmp_path: Path, family: str, *stagings: dict) -> Path:
    """One ideation directory holding one family file, as the planner writes it."""
    (tmp_path / f"{family}.json").write_text(
        json.dumps({"family": family, "variants": list(stagings)})
    )
    return tmp_path


def test_a_staging_on_its_own_allocated_domain_passes() -> None:
    """39 of the 60 measured stagings did exactly this; the rule must be silent on all of them."""
    rows = [("G-8", good("bakery_worktop"))]
    alloc = allocation({"G-8": ["bakery_worktop", "lock_gate_sill", "kiln_car_deck"]})
    assert L.check_allocation(rows, alloc) == []


def test_a_staging_on_a_reserve_domain_passes() -> None:
    """The 135 unclaimed domains exist to be spent, so taking one is not this rule's defect.

    It is, though, how three families collided on ``tilesetter_screed_floor``: the reserve is
    shared and uncoordinated, so a second family taking the same one is caught downstream by
    ``domain-tag-unique``, never here.
    """
    rows = [("G-8", good("spare_lock_gate_sill"))]
    assert L.check_allocation(rows, allocation({"G-8": ["bakery_worktop"]})) == []


def test_an_invented_domain_is_an_error_naming_the_pool() -> None:
    """A staging on an invented domain carries none of the allocation's guarantees.

    The allocation is what makes the 300 stagings pairwise distinct, what holds the archetype
    floors, and what keeps two families off one object class. The message therefore has to hand
    the planner the pool it was supposed to copy from, or the error is not actionable.
    """
    rows = [("G-8", good("tilesetter_screed_floor"))]
    found = L.check_allocation(rows, allocation({"G-8": ["bakery_worktop", "lock_gate_sill"]}))
    assert rules(found, "ERROR") == {"domain-not-allocated"}
    msg = found[0]["message"]
    assert "tilesetter_screed_floor" in msg
    assert "bakery_worktop" in msg and "lock_gate_sill" in msg


def test_a_family_the_allocation_does_not_cover_is_skipped() -> None:
    """A family with no pool has nothing to be measured against: silence, not a failure."""
    rows = [("G-999", good("whatever_domain"))]
    assert L.check_allocation(rows, allocation({"G-8": ["bakery_worktop"]})) == []


def test_a_staging_with_no_domain_tag_is_reported_once_not_twice() -> None:
    """``domain-tag-missing`` already owns that defect, and one defect must not read as two.

    ``check_corpus`` stopped falling back to ``key`` precisely so a tagless staging is named
    rather than silently exempted; this rule then has to stay out of its way.
    """
    v = good("x")
    v["domain_tag"] = ""
    rows = [("G-8", v)]
    assert "domain-tag-missing" in rules(L.check_corpus(rows), "ERROR")
    assert L.check_allocation(rows, allocation({"G-8": ["bakery_worktop"]})) == []


def test_the_allocation_flag_defaults_to_the_committed_allocation(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The rule must be ON unasked, or the run it guards is precisely the run that skips it."""
    assert (L.REPO / "docs" / "real-omni-v3" / "allocation.json").exists()
    d = ideation_dir(tmp_path, "G-8", good("bakery_worktop"))
    with caplog.at_level(logging.WARNING):
        L.main(["--ideation", str(d)])
    assert "rule is OFF" not in caplog.text


def test_an_absent_allocation_turns_the_rule_off_instead_of_crashing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A checkout without the doc must still lint: the rule says OFF, the run reaches a verdict."""
    d = ideation_dir(tmp_path, "G-8", good("bakery_worktop"))
    with caplog.at_level(logging.WARNING):
        rc = L.main(["--ideation", str(d), "--allocation", str(tmp_path / "absent.json")])
    assert "rule is OFF" in caplog.text
    assert rc in (0, 1)
