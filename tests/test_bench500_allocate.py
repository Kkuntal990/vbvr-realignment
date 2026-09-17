"""Contract tests for the deterministic domain allocator."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "natural_alt"))

import bench500_allocate as A  # noqa: E402

ALL7 = {
    c: f"carried as {c}" for c in ("red", "orange", "yellow", "green", "cyan", "blue", "magenta")
}


def setting(tag: str, classes: list[str], carriers: dict | None = None) -> dict:
    return {
        "id": tag.upper(),
        "domain_tag": tag,
        "name": tag.replace("_", " "),
        "mechanic_classes": classes,
        "colour_carriers": ALL7 if carriers is None else carriers,
    }


def test_pools_are_disjoint_across_families() -> None:
    """No domain_tag may reach two families: that is the whole point of allocating centrally."""
    settings = [setting(f"s{i}", ["toppling-cascade"]) for i in range(24)]
    families = {f"F-{i}": {"mechanic_class": "toppling-cascade"} for i in range(4)}
    packets = {f: {"colour": "VARYING", "stable_hues": []} for f in families}
    res = A.allocate(families, packets, settings, pool=6, banned=set())
    tags = [p["domain_tag"] for f in res["allocation"].values() for p in f["pool"]]
    assert len(tags) == len(set(tags)) == 24
    assert res["unplaced"] == []


def test_mechanic_incompatible_settings_are_never_offered() -> None:
    """A refraction bench is not offered to a toppling family."""
    settings = [
        setting("optics_bench", ["refraction"]),
        *[setting(f"t{i}", ["toppling-cascade"]) for i in range(3)],
    ]
    families = {"F-1": {"mechanic_class": "toppling-cascade"}}
    packets = {"F-1": {"colour": "VARYING", "stable_hues": []}}
    res = A.allocate(families, packets, settings, pool=6, banned=set())
    assert "optics_bench" not in [p["domain_tag"] for p in res["allocation"]["F-1"]["pool"]]
    assert "optics_bench" in res["leftover"]


def test_a_fixed_colour_family_only_gets_settings_that_carry_its_hues() -> None:
    """Every tracked object keeps its abstract hue, so carriage is a hard constraint."""
    narrow = setting("wood_only", ["route-following"], {"red": "a red handle"})
    broad = setting("paint_shop", ["route-following"])
    families = {"F-1": {"mechanic_class": "route-following"}}
    # hue 90 is cyan, hue 120 blue: wood_only carries neither
    packets = {"F-1": {"colour": "FIXED", "stable_hues": [90, 120]}}
    res = A.allocate(families, packets, [narrow, broad], pool=6, banned=set())
    assert [p["domain_tag"] for p in res["allocation"]["F-1"]["pool"]] == ["paint_shop"]


def test_unknown_colour_carriers_count_as_none_not_all() -> None:
    """A setting silent on colour must not be handed a family whose hues are load-bearing."""
    silent = {"id": "S", "domain_tag": "silent", "mechanic_classes": ["route-following"]}
    families = {"F-1": {"mechanic_class": "route-following"}}
    packets = {"F-1": {"colour": "FIXED", "stable_hues": [0]}}
    res = A.allocate(families, packets, [silent], pool=6, banned=set())
    assert res["allocation"]["F-1"]["pool"] == []
    assert res["unplaced"][0]["reason"] == "no compatible setting in the library"


def test_the_scarcest_family_is_served_first() -> None:
    """A family with one option keeps it; a family with many gives way."""
    only = setting("niche", ["optics"])
    both = [setting(f"gen{i}", ["optics", "route-following"]) for i in range(3)]
    families = {
        "F-narrow": {"mechanic_class": "optics"},
        "F-wide": {"mechanic_class": "route-following"},
    }
    packets = {f: {"colour": "VARYING", "stable_hues": []} for f in families}
    res = A.allocate(families, packets, [only, *both], pool=2, banned=set())
    assert "niche" in [p["domain_tag"] for p in res["allocation"]["F-narrow"]["pool"]]


def test_the_used_ledger_bans_a_domain_outright() -> None:
    """A domain already spent by an earlier campaign is not reoffered."""
    settings = [
        setting("billiards", ["projectile-bounce"]),
        setting("bearing_rig", ["projectile-bounce"]),
    ]
    families = {"F-1": {"mechanic_class": "projectile-bounce"}}
    packets = {"F-1": {"colour": "VARYING", "stable_hues": []}}
    res = A.allocate(families, packets, settings, pool=6, banned={"billiards"})
    assert [p["domain_tag"] for p in res["allocation"]["F-1"]["pool"]] == ["bearing_rig"]


def test_a_library_that_repeats_a_domain_tag_is_rejected() -> None:
    """Two settings sharing a tag would silently collapse two stagings into one."""
    with pytest.raises(ValueError, match="repeats domain_tags"):
        A.settings_of([setting("twin", ["optics"]), setting("twin", ["route-following"])])


def test_short_families_are_reported_not_silently_shrunk() -> None:
    """Fewer than three settings means the family cannot ship three variants; say so."""
    settings = [setting("a", ["optics"]), setting("b", ["optics"])]
    families = {"F-1": {"mechanic_class": "optics"}}
    packets = {"F-1": {"colour": "VARYING", "stable_hues": []}}
    res = A.allocate(families, packets, settings, pool=6, banned=set())
    assert res["unplaced"] == [
        {
            "family": "F-1",
            "got": 2,
            "n_compatible": 2,
            "reason": "every compatible setting was already taken",
        }
    ]


def test_short_is_measured_against_pool_not_against_a_hardcoded_three() -> None:
    """At ``--pool 2`` a family holding its full two is not short, and one holding one is."""
    families = {"F-1": {"mechanic_class": "optics"}}
    packets = {"F-1": {"colour": "VARYING", "stable_hues": []}}
    full = A.allocate(
        families, packets, [setting("a", ["optics"]), setting("b", ["optics"])], 2, set()
    )
    assert full["unplaced"] == []
    assert full["stats"]["families_short"] == 0
    thin = A.allocate(families, packets, [setting("a", ["optics"])], 2, set())
    assert [u["got"] for u in thin["unplaced"]] == [1]


def test_the_pool_default_is_three_the_number_of_stagings_a_family_ships(tmp_path) -> None:
    """The real run is 100 families x 3 stagings; a default of 6 over-allocated the library."""
    lib = tmp_path / "lib.json"
    lib.write_text(json.dumps([setting(f"s{i}", ["optics"]) for i in range(4)]))
    mech = tmp_path / "mech.json"
    mech.write_text(json.dumps({"_note": "provenance", "G-1": {"mechanic_class": "optics"}}))
    pkts = tmp_path / "pkts.json"
    pkts.write_text(json.dumps({"G-1": {"colour": "VARYING", "stable_hues": []}}))
    out = tmp_path / "alloc.json"
    rc = A.main(
        [
            "--library",
            str(lib),
            "--mechanics",
            str(mech),
            "--packets",
            str(pkts),
            "--used",
            str(tmp_path / "nope.json"),
            "--out",
            str(out),
        ]
    )
    assert rc == 0
    res = json.loads(out.read_text())
    assert res["stats"]["pool_size"] == 3
    assert len(res["allocation"]["G-1"]["pool"]) == 3
