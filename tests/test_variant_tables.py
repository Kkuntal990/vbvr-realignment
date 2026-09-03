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


FAMILIES, TABLES = _tables()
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
    orphans: dict[str, list[str]] = {}
    for table in HARD_INDEXED:
        extra = sorted(TABLES.get(table, set()) - set(DECLARED))
        if extra:
            orphans[table] = extra
    assert not orphans, f"table entries for variants no family declares: {orphans}"
