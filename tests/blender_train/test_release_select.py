"""Release r1 clip-selection rule (scripts/blender_train/release_select.py)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _sel():
    path = ROOT / "scripts/blender_train/release_select.py"
    spec = importlib.util.spec_from_file_location("release_select_t", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["release_select_t"] = mod
    spec.loader.exec_module(mod)
    return mod


sel = _sel()


def row(run: str, cid: str, dv: str = "x-v1", fam: str = "G-99", **kw) -> dict:
    r = {
        "run": run,
        "family": fam,
        "clip_id": cid,
        "clip": f"{fam}_{cid}",
        "bundle": f"b-{run}",
        "shard": f"00001_{fam}_000",
        "status": "ok",
        "passed": True,
        "controls_wrongly_passed": [],
        "design_version": dv,
        "flags": [],
    }
    r.update(kw)
    return r


def reasons(excluded: list) -> dict:
    return {(r["run"], r["clip_id"]): why for r, why in excluded}


def test_final_design_is_latest_run_and_old_pilot_is_superseded() -> None:
    rows = [
        row("bulk3", "001", dv="g4-v1"),
        row("bulk3", "002", dv="g4-v1"),
        row("bulk3f", "001", dv="g4-v2"),
    ]
    shipped, excluded, fd = sel.classify("G-99", rows)
    assert (fd.run, fd.design_version, fd.runs) == ("bulk3f", "g4-v2", ["bulk3f"])
    assert [(r["run"], r["clip_id"]) for r in shipped] == [("bulk3f", "001")]
    # 002 only exists in the old design: it never ships, even with no newer copy
    assert reasons(excluded) == {
        ("bulk3", "001"): "superseded_design",
        ("bulk3", "002"): "superseded_design",
    }


def test_same_design_across_runs_ships_and_dedupes_to_later_run() -> None:
    rows = [
        row("bulk1", "001"),
        row("bulk1", "002"),
        row("bulk2", "002"),  # a bulk1 stem rendered again in bulk2
        row("bulk2", "003"),
    ]
    shipped, excluded, fd = sel.classify("G-99", rows)
    assert fd.runs == ["bulk1", "bulk2"]
    assert [(r["run"], r["clip_id"]) for r in shipped] == [
        ("bulk1", "001"),
        ("bulk2", "002"),
        ("bulk2", "003"),
    ]
    assert reasons(excluded) == {("bulk1", "002"): "duplicate"}


def test_later_copy_wins_even_when_it_failed() -> None:
    rows = [row("bulk1", "001"), row("bulk2", "001", status="failed", passed=False)]
    shipped, excluded, _ = sel.classify("G-99", rows)
    assert shipped == []
    assert sorted(reasons(excluded).values()) == ["duplicate", "failed"]


def test_failed_refused_and_blind_are_excluded() -> None:
    rows = [
        row("bulk2", "001"),
        row("bulk2", "002", status="failed", passed=False, reasons=["identity: x"]),
        {k: v for k, v in row("bulk2", "003", status="refused").items()
         if k not in ("passed", "design_version")},
        row("bulk2", "004", controls_wrongly_passed=["wrong_answer"]),
        row("bulk2", "005", status="failed", passed=False, controls_wrongly_passed=["x"]),
        row("bulk2", "006", status="ok", passed=False),
    ]  # fmt: skip
    shipped, excluded, fd = sel.classify("G-99", rows)
    assert [r["clip_id"] for r in shipped] == ["001"]
    assert {c: w for (_, c), w in reasons(excluded).items()} == {
        "002": "failed",
        "003": "refused",  # no design_version of its own: takes its run's only version
        "004": "blind",
        "005": "failed",
        "006": "failed",
    }
    assert all(sel.ships(r, fd) for r in shipped)


def test_flags_are_kept_not_filtered() -> None:
    rows = [row("bulk2", "001", flags=["tie", "source_defect"])]
    shipped, excluded, _ = sel.classify("G-99", rows)
    assert shipped[0]["flags"] == ["tie", "source_defect"] and not excluded


def test_held_family_ships_nothing() -> None:
    assert "G-36" in sel.HELD_FAMILIES
    rows = [row("bulk3f", "001", fam="G-36", dv="g36-v2")]
    shipped, excluded, _ = sel.classify("G-36", rows)
    assert shipped == [] and reasons(excluded) == {("bulk3f", "001"): "held_family"}
    shipped, _, _ = sel.classify("G-36", rows, held=False)
    assert len(shipped) == 1


def test_two_design_versions_in_the_final_run_is_an_error() -> None:
    with pytest.raises(ValueError, match="design versions"):
        sel.classify("G-99", [row("bulk2", "001", dv="a"), row("bulk2", "002", dv="b")])


def test_run_of_only_refused_rows_does_not_become_final() -> None:
    refused = {k: v for k, v in row("bulk3", "002", status="refused").items()
               if k not in ("passed", "design_version")}  # fmt: skip
    shipped, excluded, fd = sel.classify("G-99", [row("bulk2", "001"), refused])
    assert fd.run == "bulk2" and [r["clip_id"] for r in shipped] == ["001"]
    assert reasons(excluded) == {("bulk3", "002"): "superseded_design"}


def test_row_of_another_family_is_rejected() -> None:
    with pytest.raises(ValueError):
        sel.classify("G-99", [row("bulk2", "001", fam="G-98")])


def test_missing_shards_allows_only_the_documented_shortfall() -> None:
    assert sel.missing_shards({0, 1, 2}, {0, 1, 2}, "G-13") == ([], True)
    assert sel.missing_shards({0, 1, 2}, {0}, "G-13") == ([1, 2], False)
    assert sel.missing_shards({0, 1, 2}, {0}, "O-30") == ([1, 2], True)
    assert sel.missing_shards({0, 1, 2, 3}, {0}, "O-30") == ([1, 2, 3], False)


def test_stem_parsing() -> None:
    assert sel.shard_index("00098_O-83_000") == 0
    assert sel.shard_index("09912_G-131_099") == 99
    assert sel.shard_family("09912_G-131_099") == "G-131"
