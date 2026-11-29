"""Which rendered clips ship in release r1 of the Blender 1M training set.

Stdlib only: imported by the cluster audit Job (``release_audit.py``), the upload Job
(``release_upload.py``) and ``tests/blender_train/test_release_select.py``.

A clip ships only if ALL of these hold:

1. its family is not held (:data:`HELD_FAMILIES`);
2. it comes from the family's **final design**: the ``design_version`` rendered by the latest
   run (:data:`RUN_ORDER`) that holds the family. Every design fix bumps ``VERSION``
   (``g4-v1`` -> ``g4-v2``), so an older pilot of a re-designed family never matches;
3. it is the canonical copy of ``(family, clip_id)``: among final-design rows the latest run
   wins (20 bulk1 stems were rendered again in bulk2);
4. ``status == "ok"`` and ``passed`` is true;
5. ``controls_wrongly_passed`` is empty (otherwise the clip is "blind": a negative control
   was wrongly accepted, so its verdict proves nothing).

The caller passes only rows of shards whose ``done`` marker exists, each tagged with its
``run``. Per-clip ``flags`` (source-defect register) are kept as metadata, never filtered on.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Any

#: Render runs, oldest first. A later run supersedes an earlier one for the same clip.
RUN_ORDER = ("bulk1", "bulk2", "bulk2l", "bulk3", "bulk3f", "bulk3g")
#: Plan (``bulk/<plan>/jobs``) each run's shards were staged from.
PLAN_OF_RUN = {
    "bulk1": "bulk1",
    "bulk2": "bulk1",
    "bulk2l": "bulk1",
    "bulk3": "bulk3",
    "bulk3f": "bulk3",
    "bulk3g": "bulk3",
}
#: Families withheld from upload, with the reason (owner sign-off pending).
HELD_FAMILIES = {
    "G-36": "lighting not physically realistic (light linking, no bounce light from the "
    "riser); awaits the owner's sign-off",
}
#: Known shortfalls that go in the dataset card and are not fixed in r1.
KNOWN_SHORTFALLS = {
    "O-30": "2 of 100 planned shards were never rendered (200 clips missing)",
    "G-9": "only about 89% of clips pass verification; the failing clips are excluded",
}
#: Planned shard indices a family may lack and still be released (documented shortfalls).
ALLOWED_MISSING = {"O-30": 2}
#: Exclusion reasons, in the order they are tested.
REASONS = ("held_family", "superseded_design", "duplicate", "refused", "failed", "blind")


def run_rank(run: str) -> int:
    """Position of ``run`` in :data:`RUN_ORDER` (raises ``ValueError`` for an unknown run)."""
    return RUN_ORDER.index(run)


def shard_index(stem: str) -> int:
    """``00098_O-83_000`` -> ``0``."""
    return int(stem.rsplit("_", 1)[1])


def shard_family(stem: str) -> str:
    """``00098_O-83_000`` -> ``O-83``."""
    return stem.split("_", 1)[1].rsplit("_", 1)[0]


@dataclass
class FinalDesign:
    """The design a family ships: what its latest run rendered."""

    family: str
    run: str
    design_version: str
    bundle: str
    #: every run that rendered this design_version for the family, oldest first
    runs: list[str] = field(default_factory=list)
    #: run -> {design_version: rows}, for the report
    by_run: dict[str, dict[str, int]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Plain-JSON view."""
        return asdict(self)


def run_designs(rows: list[dict[str, Any]]) -> dict[str, Counter]:
    """``run -> Counter(design_version)`` over rows that carry one (refused rows do not)."""
    out: dict[str, Counter] = {}
    for r in rows:
        dv = r.get("design_version")
        out.setdefault(r["run"], Counter())
        if dv:
            out[r["run"]][dv] += 1
    return out


def final_design(family: str, rows: list[dict[str, Any]]) -> FinalDesign:
    """Derive the family's final design from its rows.

    Raises:
        ValueError: no rows, or the latest run rendered more or fewer than one design version.
    """
    designs = run_designs(rows)
    rendered = [x for x, c in designs.items() if c]  # a run of only refused rows has none
    if not rendered:
        raise ValueError(f"{family}: no rendered rows")
    run = max(rendered, key=run_rank)
    if len(designs[run]) != 1:
        raise ValueError(f"{family}: run {run} has design versions {dict(designs[run])}")
    (dv,) = designs[run]
    bundles = Counter(r["bundle"] for r in rows if r["run"] == run)
    if len(bundles) != 1:
        raise ValueError(f"{family}: run {run} has design bundles {dict(bundles)}")
    (bundle,) = bundles
    runs = sorted((x for x, c in designs.items() if dv in c), key=run_rank)
    return FinalDesign(
        family=family,
        run=run,
        design_version=dv,
        bundle=bundle,
        runs=runs,
        by_run={x: dict(designs[x]) for x in sorted(designs, key=run_rank)},
    )


def row_design(row: dict[str, Any], designs: dict[str, Counter]) -> str | None:
    """A row's design version; a refused row (no manifest) takes its run's only version."""
    dv = row.get("design_version")
    if dv:
        return dv
    c = designs.get(row["run"]) or Counter()
    return next(iter(c)) if len(c) == 1 else None


def verdict(row: dict[str, Any]) -> str:
    """``ok``, ``refused``, ``failed`` or ``blind`` from one row's verifier fields."""
    if row.get("status") == "refused":
        return "refused"
    if row.get("status") != "ok" or row.get("passed") is not True:
        return "failed"
    if row.get("controls_wrongly_passed"):
        return "blind"
    return "ok"


def classify(
    family: str, rows: list[dict[str, Any]], held: bool | None = None
) -> tuple[list[dict[str, Any]], list[tuple[dict[str, Any], str]], FinalDesign]:
    """Split a family's rows into shipped rows and ``(row, reason)`` exclusions.

    Args:
        family: the family every row belongs to.
        rows: rows of done shards, each with a ``run`` key.
        held: override :data:`HELD_FAMILIES` membership (``None`` = look it up).

    Returns:
        Shipped rows sorted by ``clip_id``, exclusions (reason from :data:`REASONS`), and the
        family's final design.
    """
    for r in rows:
        if r.get("family") != family:
            raise ValueError(f"row {r.get('clip')} is not family {family}")
    fd = final_design(family, rows)
    held = family in HELD_FAMILIES if held is None else held
    designs = run_designs(rows)
    excluded: list[tuple[dict[str, Any], str]] = []
    final_rows: list[dict[str, Any]] = []
    for r in rows:
        if held:
            excluded.append((r, "held_family"))
        elif row_design(r, designs) != fd.design_version:
            excluded.append((r, "superseded_design"))
        else:
            final_rows.append(r)
    canonical: dict[str, dict[str, Any]] = {}
    for r in sorted(final_rows, key=lambda x: run_rank(x["run"])):
        prev = canonical.get(r["clip_id"])
        if prev is not None:
            excluded.append((prev, "duplicate"))
        canonical[r["clip_id"]] = r
    shipped = []
    for cid in sorted(canonical):
        r = canonical[cid]
        v = verdict(r)
        if v == "ok":
            shipped.append(r)
        else:
            excluded.append((r, v))
    return shipped, excluded, fd


def ships(row: dict[str, Any], fd: FinalDesign) -> bool:
    """Re-check one shipped row against every rule (the audit asserts this on all of them)."""
    return (
        row.get("family") == fd.family
        and row["family"] not in HELD_FAMILIES
        and row.get("design_version") == fd.design_version
        and row.get("run") in fd.runs
        and verdict(row) == "ok"
    )


def missing_shards(planned: set[int], done_final: set[int], family: str) -> tuple[list[int], bool]:
    """Planned shard indices without a done final-design shard, and whether that is allowed.

    A family is finished when nothing is missing, or when it lacks no more shards than its
    documented shortfall (:data:`ALLOWED_MISSING`).
    """
    missing = sorted(planned - done_final)
    return missing, len(missing) <= ALLOWED_MISSING.get(family, 0)
