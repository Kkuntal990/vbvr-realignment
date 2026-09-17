"""Contract tests for the ideation -> registry join.

The assembler is the last check that costs nothing.  Everything after it spends: the runner
is idempotent, so a registry that is right for 97 families and wrong for 3 gets 97 families'
worth of plate and video calls paid for before anyone reads the error.  So the contract under
test is not "reports problems" but **writes nothing at all when anything is wrong**, and every
case below asserts the output file's absence, not just the return code.

The bench root is synthesised under ``tmp_path`` rather than read from ``outputs/``: these
tests must not depend on a PVC mirror being present, and a two-family bench makes a duplicate
``domain_tag`` across families expressible in four lines.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "natural_alt"))

import bench500_assemble as ASM  # noqa: E402

FAMILIES = ("G-1", "O-2")


@pytest.fixture
def bench(tmp_path: Path) -> Path:
    """A two-family bench root: one In-Domain family, one Out-of-Domain, one sample each."""
    root = tmp_path / "vbvr-bench"
    for fam, dom in zip(FAMILIES, ("In-Domain_50", "Out-of-Domain_50"), strict=True):
        sample = root / dom / f"{fam}_some_task_data-generator" / "00000"
        sample.mkdir(parents=True)
        (sample / "ground_truth.mp4").touch()  # list_items skips a sample without one
    return root


def staging(fam: str, i: int) -> dict:
    """One complete staging: every field the runner reads, and a distinct domain."""
    slug = fam.lower().replace("-", "")
    return {
        "key": f"{slug}_v{i}",
        "domain_tag": f"{slug}_domain{i}",
        "scene": f"a workshop bench, staging {i}",
        "camera": "from directly above, fixed",
        "ground_abstract": "a plain white field",
        "ground": "a scuffed steel worktop",
        "elements": [{"abstract": "the red dot", "real": "a red enamel mug", "kind": "mover"}],
        "motion": "the mug slides to the far edge and stops",
    }


def ideation(tmp_path: Path, docs: dict[str, dict]) -> Path:
    """Write one ideation file per family and return the directory."""
    d = tmp_path / "ideation"
    d.mkdir(exist_ok=True)
    for name, doc in docs.items():
        (d / f"{name}.json").write_text(json.dumps(doc, indent=1))
    return d


def good() -> dict[str, dict]:
    """Three stagings for each of the two families, all distinct."""
    return {f: {"family": f, "variants": [staging(f, i) for i in range(3)]} for f in FAMILIES}


def assemble(tmp_path: Path, bench: Path, docs: dict[str, dict]) -> tuple[int, Path]:
    """Run the assembler over ``docs`` and return its exit code and the output path."""
    out = tmp_path / "natural_variants_v3.json"
    rc = ASM.main(
        [
            "--ideation",
            str(ideation(tmp_path, docs)),
            "--out",
            str(out),
            "--bench-root",
            str(bench),
            "--variants",
            "3",
            "--expect",
            str(len(FAMILIES)),
        ]
    )
    return rc, out


# --- the happy path ---------------------------------------------------------------------


def test_a_good_set_is_written_in_the_shape_the_runner_loads(tmp_path: Path, bench: Path) -> None:
    """Six stagings in, one registry out, keyed by family under a 'variants' list."""
    rc, out = assemble(tmp_path, bench, good())
    assert rc == 0
    reg = json.loads(out.read_text())
    assert sorted(reg) == ["G-1", "O-2"]
    assert [len(v["variants"]) for v in reg.values()] == [3, 3]
    assert reg["G-1"]["family"] == "G-1"
    assert reg["G-1"]["variants"][0]["key"] == "g1_v0"


# --- the refusals -----------------------------------------------------------------------


def test_a_domain_tag_shared_across_two_families_refuses_to_write(
    tmp_path: Path, bench: Path
) -> None:
    """Two stagings on one domain are one staging counted twice; the 300 must be distinct."""
    docs = good()
    docs["G-1"]["variants"][0]["domain_tag"] = "shared_yard"
    docs["O-2"]["variants"][2]["domain_tag"] = "shared_yard"
    rc, out = assemble(tmp_path, bench, docs)
    assert rc == 1
    assert not out.exists()


def test_a_family_with_two_stagings_refuses_to_write(tmp_path: Path, bench: Path) -> None:
    """The campaign is three stagings per family; two is a plan that is not finished."""
    docs = good()
    docs["O-2"]["variants"] = docs["O-2"]["variants"][:2]
    rc, out = assemble(tmp_path, bench, docs)
    assert rc == 1
    assert not out.exists()


def test_a_staging_missing_motion_refuses_to_write(tmp_path: Path, bench: Path) -> None:
    """``motion`` is read without a default; missing, it is a blank video prompt at spend time."""
    docs = good()
    del docs["G-1"]["variants"][1]["motion"]
    rc, out = assemble(tmp_path, bench, docs)
    assert rc == 1
    assert not out.exists()


def test_a_refusal_leaves_an_earlier_good_registry_exactly_as_it_was(
    tmp_path: Path, bench: Path
) -> None:
    """Re-running over a broken plan must not half-overwrite the registry already on disk."""
    rc, out = assemble(tmp_path, bench, good())
    assert rc == 0
    before = out.read_bytes()
    broken = good()
    del broken["G-1"]["variants"][1]["motion"]
    assert assemble(tmp_path, bench, broken)[0] == 1
    assert out.read_bytes() == before


def test_a_missing_domain_tag_is_reported_not_folded_onto_the_key(
    tmp_path: Path, bench: Path
) -> None:
    """A staging with no domain sat out the distinctness check entirely; now it fails."""
    docs = good()
    del docs["O-2"]["variants"][0]["domain_tag"]
    rc, out = assemble(tmp_path, bench, docs)
    assert rc == 1
    assert not out.exists()


def test_two_files_claiming_one_family_refuse_rather_than_one_replacing_the_other(
    tmp_path: Path, bench: Path
) -> None:
    """A repair file saved beside the original used to win a dict assignment in silence."""
    docs = good()
    docs["G-1-repair"] = {"family": "G-1", "variants": [staging("G-1", i) for i in (7, 8, 9)]}
    rc, out = assemble(tmp_path, bench, docs)
    assert rc == 1
    assert not out.exists()


def test_a_file_that_is_not_json_refuses_cleanly(tmp_path: Path, bench: Path) -> None:
    """A truncated write from a planner must be a message and an exit code, not a traceback."""
    d = ideation(tmp_path, good())
    (d / "G-1.json").write_text("{ not json at all")
    out = tmp_path / "reg.json"
    rc = ASM.main(
        ["--ideation", str(d), "--out", str(out), "--bench-root", str(bench), "--expect", "2"]
    )
    assert rc == 1
    assert not out.exists()


def test_an_element_missing_its_kind_refuses(tmp_path: Path, bench: Path) -> None:
    """The runner defaults ``kind`` to "static", so a mover written without it is paid for."""
    docs = good()
    del docs["G-1"]["variants"][0]["elements"][0]["kind"]
    rc, out = assemble(tmp_path, bench, docs)
    assert rc == 1
    assert not out.exists()


def test_a_family_the_bench_has_but_no_one_planned_refuses(tmp_path: Path, bench: Path) -> None:
    """Missing families are the failure mode the --expect count alone would not catch."""
    docs = good()
    del docs["O-2"]
    rc, out = assemble(tmp_path, bench, docs)
    assert rc == 1
    assert not out.exists()
