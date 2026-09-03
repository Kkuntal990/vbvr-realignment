"""Every declared variant must have an entry in every table the renderer hard-indexes.

Three of the renderer's per-variant tables are looked up with ``[]``, not ``.get()``:
``VARIANT_LABELS``, ``TEXTURE_FOR_VARIANT`` and ``SURFACE_FOR_VARIANT`` — and
``DOMINO_STAGING`` for O-24. A missing key there is a ``KeyError`` several minutes into a
cluster render, after image pull, Blender download and scene build, discovered from a log
read some time later. Offline it is a parse.

The renderer imports ``bpy`` at module scope, so the tables are read out of the AST rather
than by importing the module.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

RENDERER = (
    Path(__file__).resolve().parents[1] / "scripts" / "themes" / "render_real_variants_blender.py"
)

# Looked up with [] somewhere in the renderer, so a missing key is a hard failure.
HARD_INDEXED = ("VARIANT_LABELS", "TEXTURE_FOR_VARIANT", "SURFACE_FOR_VARIANT")


def _tables() -> tuple[dict[str, list[str]], dict[str, set[str]]]:
    """Return (family -> variants, table name -> its keys) read from the source.

    Returns:
        The FAMILY_VARIANTS mapping and every module-level dict literal's key set.
    """
    tree = ast.parse(RENDERER.read_text())
    tables: dict[str, set[str]] = {}
    families: dict[str, list[str]] = {}
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        name = next((t.id for t in targets if isinstance(t, ast.Name)), None)
        if name is None or not isinstance(node.value, ast.Dict):
            continue
        tables[name] = {k.value for k in node.value.keys if isinstance(k, ast.Constant)}
        if name == "FAMILY_VARIANTS":
            for key, value in zip(node.value.keys, node.value.values):
                families[key.value] = [e.value for e in value.elts]
    return families, tables


def _affordances() -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """Return (family -> required capabilities, variant -> provided capabilities).

    Read from the AST like the tables above. The values are frozenset(...) calls rather
    than literals, so the set contents come out of the call's argument.

    Returns:
        The FAMILY_REQUIRES and VARIANT_PROVIDES mappings.
    """
    tree = ast.parse(RENDERER.read_text())
    out: dict[str, dict[str, set[str]]] = {"FAMILY_REQUIRES": {}, "VARIANT_PROVIDES": {}}
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        name = next((t.id for t in targets if isinstance(t, ast.Name)), None)
        if name not in out or not isinstance(node.value, ast.Dict):
            continue
        for key, value in zip(node.value.keys, node.value.values):
            items: set[str] = set()
            if isinstance(value, ast.Call) and value.args:
                arg = value.args[0]
                if isinstance(arg, (ast.Set, ast.List, ast.Tuple)):
                    items = {e.value for e in arg.elts if isinstance(e, ast.Constant)}
            out[name][key.value] = items
    return out["FAMILY_REQUIRES"], out["VARIANT_PROVIDES"]


FAMILIES, TABLES = _tables()
REQUIRES, PROVIDES = _affordances()
DECLARED = sorted({variant for variants in FAMILIES.values() for variant in variants})


def test_families_and_variants_were_found() -> None:
    """The AST read itself has to be working, or every assertion below passes vacuously."""
    assert FAMILIES, "FAMILY_VARIANTS not found in the renderer"
    assert len(DECLARED) > 50, f"only {len(DECLARED)} variants parsed; the read is wrong"


def test_no_duplicate_variant_names_across_families() -> None:
    """A variant name is a global key in every table, so two families cannot share one.

    ``chalk_pitch`` and ``workshop_ply`` are deliberate exceptions: G-167 and G-218 stage
    the same physical scene for two different annotation tasks, and they share a row in
    every table on purpose.
    """
    shared_by_design = {"chalk_pitch", "workshop_ply"}
    seen: dict[str, str] = {}
    clashes: list[str] = []
    for family, variants in FAMILIES.items():
        for variant in variants:
            if variant in shared_by_design:
                continue
            if variant in seen:
                clashes.append(f"{variant}: {seen[variant]} and {family}")
            seen[variant] = family
    assert not clashes, f"variant names reused across families: {clashes}"


@pytest.mark.parametrize("table", HARD_INDEXED)
def test_hard_indexed_table_covers_every_variant(table: str) -> None:
    """A variant missing here is a KeyError mid-render, not a fallback."""
    missing = sorted(set(DECLARED) - TABLES.get(table, set()))
    assert not missing, f"{table} is missing {missing}"


def test_domino_staging_covers_every_o24_variant() -> None:
    """build_o24 opens with ``DOMINO_STAGING[variant]``."""
    missing = sorted(set(FAMILIES.get("O-24", [])) - TABLES.get("DOMINO_STAGING", set()))
    assert not missing, f"DOMINO_STAGING is missing {missing}"


def test_tables_have_no_entries_for_undeclared_variants() -> None:
    """A table entry no family declares is dead weight, and usually a typo.

    Checked on the hard-indexed tables only: the optional ones legitimately carry keys for
    things that are not variants at all.
    """
    tree = ast.parse(RENDERER.read_text())
    retired: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        if any(isinstance(t, ast.Name) and t.id == "RETIRED_VARIANTS" for t in targets):
            retired = {k.value for k in node.value.keys if isinstance(k, ast.Constant)}
    orphans: dict[str, list[str]] = {}
    for table in HARD_INDEXED:
        # Retired variants keep their table entries on purpose: the staging code still
        # works, so the withdrawal stays reviewable and reversible.
        extra = sorted(TABLES.get(table, set()) - set(DECLARED) - retired)
        if extra:
            orphans[table] = extra
    assert not orphans, f"table entries for variants neither declared nor retired: {orphans}"


# ---------------------------------------------------------------------------
# Physical affordances.
#
# The check that would have caught `lego_arena`: O-15's ball travels in straight lines and
# rebounds specularly, and a studded LEGO baseplate permits neither. That staging rendered
# cleanly and passed every existing gate, because they all ask whether the ANSWER survived,
# not whether the scene could physically produce it.
# ---------------------------------------------------------------------------


def test_affordance_tables_were_found() -> None:
    """Guard against the AST read silently returning nothing."""
    assert REQUIRES, "FAMILY_REQUIRES not found"
    assert PROVIDES, "VARIANT_PROVIDES not found"
    assert all(REQUIRES.values()), f"a family declares no requirement: {REQUIRES}"


@pytest.mark.parametrize("family", sorted(REQUIRES))
def test_every_variant_covers_its_family_requirements(family: str) -> None:
    """A staging whose domain cannot host the dynamics is not a re-skin, it is wrong."""
    missing: dict[str, list[str]] = {}
    for variant in FAMILIES.get(family, []):
        gap = REQUIRES[family] - PROVIDES.get(variant, set())
        if gap:
            missing[variant] = sorted(gap)
    assert not missing, (
        f"{family} variants that cannot physically host its dynamics: {missing}. "
        "Either the staging is wrong or VARIANT_PROVIDES is overclaiming."
    )


@pytest.mark.parametrize("family", sorted(REQUIRES))
def test_gated_families_ship_ten_variants(family: str) -> None:
    """The five smoke families are held at ten distinct domains each.

    Not an arbitrary round number: below ten the set is too small to separate a domain
    effect from a per-variant one, and above ten the marginal variant is always a re-skin
    of one already present.
    """
    count = len(FAMILIES.get(family, []))
    assert count == 10, f"{family} ships {count} variants, expected 10"


def test_retired_variants_are_not_shipped() -> None:
    """A variant withdrawn for physical incoherence must not be back in the render set."""
    tree = ast.parse(RENDERER.read_text())
    retired: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        if any(isinstance(t, ast.Name) and t.id == "RETIRED_VARIANTS" for t in targets):
            retired = {k.value for k in node.value.keys if isinstance(k, ast.Constant)}
    assert retired, "RETIRED_VARIANTS not found"
    back = sorted(retired & set(DECLARED))
    assert not back, f"retired variants are being rendered again: {back}"
