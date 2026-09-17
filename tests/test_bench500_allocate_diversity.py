"""Contract tests for the allocator's within-family diversity preference.

The matching already guarantees the 300 settings are pairwise distinct ACROSS families.  These
cover the other half: that a family's own three differ from EACH OTHER, and that wanting them
to never costs a slot.  O-27 shipped "Brickworks kiln-car stack" and "Garden wall brick course"
-- one 215 x 102.5 x 65 mm glazed brick, staged twice -- which is the case test 3 encodes.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "natural_alt"))

import bench500_allocate as A  # noqa: E402

ALL7 = {
    c: f"carried as {c}" for c in ("red", "orange", "yellow", "green", "cyan", "blue", "magenta")
}

# the two stagings a prior review found in O-27's pool, verbatim
BRICK_KILN = "a glazed brick, 215 by 102.5 by 65 mm, stacked in an open herringbone lattice."
BRICK_WALL = "a glazed engineering brick, 215 by 102.5 by 65 mm, laid in a stretcher bond."
TOOL_WALL = "a dipped-handle hand tool: a 250 mm combination pliers, a 200 mm adjustable spanner."


def setting(tag: str, classes: list[str], object_class: str = "", sid: str | None = None) -> dict:
    return {
        "id": sid or tag.upper(),
        "domain_tag": tag,
        "name": tag.replace("_", " "),
        "mechanic_classes": classes,
        "object_class": object_class,
        "colour_carriers": ALL7,
    }


def varying(*fids: str) -> dict:
    return {f: {"colour": "VARYING", "stable_hues": []} for f in fids}


def tags(res: dict, fid: str) -> list[str]:
    return [p["domain_tag"] for p in res["allocation"][fid]["pool"]]


# --- the heuristic itself ------------------------------------------------------------------


def test_the_two_o27_bricks_collide_and_the_tool_wall_does_not() -> None:
    """The defect this preference exists for: same object class under two staging names."""
    assert A.head_noun(BRICK_KILN) == "brick"
    assert A.head_noun(BRICK_WALL) == "brick"
    assert A.head_noun(TOOL_WALL) == "tool"


def test_the_dimension_clause_never_becomes_the_head_noun() -> None:
    """ "25-45 mm across" is measurement debris; 29 of 435 settings headed as "mm" without this."""
    assert A.head_noun("Cut food pieces 25-45 mm across - konnyaku lozenges, fish-cake discs.") == (
        "piece"
    )
    assert A.head_noun("A near-white-cored beam about 3 mm through, thrown by a bench source.") == (
        "beam"
    )


def test_a_trailing_prepositional_phrase_does_not_supply_the_head() -> None:
    """ "pins FROM a coloured glow set" is a pin, not a set."""
    assert A.head_noun(
        "Regulation tenpin bowling pins from a coloured glow set - 381 mm tall."
    ) == ("pin")
    assert A.head_noun("Folded hotel towels squared into piles of different heights.") == "towel"


def test_an_unreadable_object_class_is_blank_not_a_wildcard() -> None:
    """A blank head must not be penalised as if every other blank were the same object."""
    assert A.head_noun("") == ""
    assert A.head_noun("  ") == ""


def test_the_authoring_group_is_the_id_prefix() -> None:
    assert A.authoring_group("PLACE-57") == "place"
    assert A.authoring_group("B2TRANSFORM-07") == "b2transform"
    assert A.authoring_group("SOLO") == "solo"


# --- the preference inside the matching -----------------------------------------------------


def test_a_family_prefers_an_object_class_it_does_not_already_hold() -> None:
    """Two bricks and a pole, all equally in demand: the second pick must be the pole."""
    settings = [
        setting("brick_kiln", ["pick-and-place"], BRICK_KILN, "PLACE-57"),
        setting("brick_wall", ["pick-and-place"], BRICK_WALL, "PLACE-45"),
        setting(
            "pole_arena", ["pick-and-place"], "a wooden showjump pole, 3.0 m long.", "PLACE-03"
        ),
    ]
    families = {"F-1": {"mechanic_class": "pick-and-place"}}
    got = A.allocate(families, varying("F-1"), settings, pool=2, banned=set())
    assert sorted(tags(got, "F-1")) == ["brick_kiln", "pole_arena"]
    # and without the preference the tie goes to the alphabetically next brick, as it used to
    was = A.allocate(families, varying("F-1"), settings, pool=2, banned=set(), diversity=False)
    assert sorted(tags(was, "F-1")) == ["brick_kiln", "brick_wall"]


def test_the_authoring_group_breaks_a_tie_the_object_class_leaves_open() -> None:
    """Three distinct objects, so only the id prefix separates them: don't take two PLACEs."""
    settings = [
        setting("aaa_bed", ["pick-and-place"], "a cut glass piece, 90 by 60 mm.", "PLACE-40"),
        setting("bbb_rack", ["pick-and-place"], "a wooden showjump pole, 3.0 m long.", "PLACE-03"),
        setting("ccc_line", ["pick-and-place"], "a moulded plastic tote, 600 mm long.", "ROUTE-12"),
    ]
    families = {"F-1": {"mechanic_class": "pick-and-place"}}
    got = A.allocate(families, varying("F-1"), settings, pool=2, banned=set())
    assert sorted(tags(got, "F-1")) == ["aaa_bed", "ccc_line"]
    was = A.allocate(families, varying("F-1"), settings, pool=2, banned=set(), diversity=False)
    assert sorted(tags(was, "F-1")) == ["aaa_bed", "bbb_rack"]


def test_the_object_class_key_outranks_the_authoring_group_key() -> None:
    """A repeated object is the real defect; a repeated author is only a house-style risk."""
    settings = [
        setting("aaa_kiln", ["pick-and-place"], BRICK_KILN, "PLACE-57"),
        # same author, different object  vs  different author, the same brick again
        setting("bbb_arena", ["pick-and-place"], "a wooden showjump pole, 3.0 m.", "PLACE-03"),
        setting("aab_wall", ["pick-and-place"], BRICK_WALL, "ROUTE-45"),
    ]
    families = {"F-1": {"mechanic_class": "pick-and-place"}}
    got = A.allocate(families, varying("F-1"), settings, pool=2, banned=set())
    assert sorted(tags(got, "F-1")) == ["aaa_kiln", "bbb_arena"]


def test_diversity_outranks_demand_and_demand_still_breaks_the_tie_under_it() -> None:
    """The 2026-09-17 reorder, pinned: a non-repeat wins even when it is the scarcer setting.

    Under the old ``(demand, noun, group, tag)`` key F-1's second pick was the second brick,
    because both bricks are wanted by one family and the pole by three.  Diversity leading
    inverts that.  Demand is not gone -- it is what keeps F-2 and F-3 off the shared pole in
    round 1, since every optics setting here is a "pole" to them and they are separated by
    nothing else.
    """
    pole = "a wooden showjump pole, 3.0 m long."
    settings = [
        setting("aaa_kiln", ["pick-and-place"], BRICK_KILN, "PLACE-57"),
        setting("bbb_wall", ["pick-and-place"], BRICK_WALL, "PLACE-45"),
        # wanted by all three families, so the demand key ranks it LAST of F-1's three
        setting("ccc_pole", ["pick-and-place", "optics"], pole, "OPTICS-03"),
        *[setting(f"opt_{c}", ["optics"], pole, f"OPTICS-1{i}") for i, c in enumerate("abcd")],
    ]
    families = {
        "F-1": {"mechanic_class": "pick-and-place"},
        "F-2": {"mechanic_class": "optics"},
        "F-3": {"mechanic_class": "optics"},
    }
    pkts = varying(*families)
    got = A.allocate(families, pkts, settings, pool=2, banned=set())
    assert sorted(tags(got, "F-1")) == ["aaa_kiln", "ccc_pole"]
    was = A.allocate(families, pkts, settings, pool=2, banned=set(), diversity=False)
    assert sorted(tags(was, "F-1")) == ["aaa_kiln", "bbb_wall"]
    # demoting demand did not cost a slot: six of the seven settings are still spent
    assert got["stats"]["settings_assigned"] == was["stats"]["settings_assigned"] == 6
    assert got["unplaced"] == was["unplaced"] == []


def test_diversity_never_costs_a_slot() -> None:
    """When the only way to fill three is to accept a repeat, fill three and take the repeat."""
    settings = [
        setting("brick_a", ["pick-and-place"], BRICK_KILN, "PLACE-57"),
        setting("brick_b", ["pick-and-place"], BRICK_WALL, "PLACE-45"),
        setting("brick_c", ["pick-and-place"], "a fired clay brick, 215 mm long.", "PLACE-46"),
    ]
    families = {"F-1": {"mechanic_class": "pick-and-place"}}
    got = A.allocate(families, varying("F-1"), settings, pool=3, banned=set())
    assert sorted(tags(got, "F-1")) == ["brick_a", "brick_b", "brick_c"]
    assert got["unplaced"] == []
    assert got["stats"]["families_repeating_object_class"] == 1


def test_a_diversity_pick_is_given_back_when_a_scarcer_family_needs_it() -> None:
    """The preference may reorder a candidate list; it may not starve the augmenting path."""
    settings = [
        # the only setting F-narrow can use, and the one F-wide would prefer for variety
        setting("shared_pole", ["pick-and-place", "optics"], "a wooden pole, 3.0 m.", "PLACE-03"),
        setting("brick_a", ["pick-and-place"], BRICK_KILN, "PLACE-57"),
        setting("brick_b", ["pick-and-place"], BRICK_WALL, "PLACE-45"),
    ]
    families = {
        "F-narrow": {"mechanic_class": "optics"},
        "F-wide": {"mechanic_class": "pick-and-place"},
    }
    got = A.allocate(families, varying("F-narrow", "F-wide"), settings, pool=2, banned=set())
    assert tags(got, "F-narrow") == ["shared_pole"]
    assert sorted(tags(got, "F-wide")) == ["brick_a", "brick_b"]
    assert got["stats"]["settings_assigned"] == 3


def test_the_matching_stays_the_same_size_with_the_preference_on_or_off() -> None:
    """The 0-families-short guarantee is the hard requirement; variety is the soft one."""
    objects = ["a glazed brick, 215 mm.", "a wooden pole, 3.0 m.", "a cut glass piece, 90 mm."]
    groups = ["PLACE", "ROUTE", "CONTACT"]
    classes = [
        ["pick-and-place"],
        ["pick-and-place", "optics"],
        ["optics"],
        ["optics", "toppling-cascade"],
        ["toppling-cascade"],
    ]
    settings = [
        setting(f"s{i:02d}", classes[i % 5], objects[i % 3], f"{groups[i % 3]}-{i:02d}")
        for i in range(14)
    ]
    families = {
        "F-1": {"mechanic_class": "pick-and-place"},
        "F-2": {"mechanic_class": "optics"},
        "F-3": {"mechanic_class": "toppling-cascade"},
        "F-4": {"mechanic_class": "optics"},
        "F-5": {"mechanic_class": "pick-and-place"},
    }
    pkts = varying(*families)
    on = A.allocate(families, pkts, settings, pool=3, banned=set())
    off = A.allocate(families, pkts, settings, pool=3, banned=set(), diversity=False)
    assert on["stats"]["settings_assigned"] == off["stats"]["settings_assigned"]
    assert on["stats"]["families_short"] == off["stats"]["families_short"]
    # and the invariant the whole allocator exists for survives the reordering
    got = [p["domain_tag"] for f in on["allocation"].values() for p in f["pool"]]
    assert len(got) == len(set(got))


def test_the_allocation_is_deterministic() -> None:
    """Same inputs, same output -- the preference reads held state, never a random draw."""
    settings = [
        setting(f"s{i:02d}", ["optics"], f"a {'brick' if i % 2 else 'pole'} unit, {i} mm.")
        for i in range(9)
    ]
    families = {f"F-{i}": {"mechanic_class": "optics"} for i in range(3)}
    pkts = varying(*families)
    first = A.allocate(families, pkts, settings, pool=3, banned=set())
    second = A.allocate(families, pkts, settings, pool=3, banned=set())
    assert first == second
