#!/usr/bin/env python3
"""Family-aware acceptance reporting for the endpoint-conditioning run (``endpoint-v1``).

``gate_ccnf.py`` polices the WHOLE frame across the WHOLE clip: G1 anchor, G2/G2b/G2c
background-chroma / camera-lock / intruder over every sampled frame, G3 the family readout
of the final state, G4 the answer colour.  That is the right instrument for a *dataset*
clip, because a released natural twin has to be believable end to end.

VBVR-EvalKit, however, does not read every frame.  The cluster audit of all 100 evaluators
(``/outputs/analysis/evaluator_audit.json``, schema ``vbvr-evaluator-audit/v1``) records per
family which frames ``_evaluate_task_specific`` actually touches -- ``final_frame_only`` /
``first_and_final`` / ``sampled_frames`` / ``all_frames`` -- and whether the score
differences raw pixels against the GT frame.  65 of 100 families never read an intermediate
frame at all.  For those families a mid-clip background wobble costs the benchmark score
nothing, so counting it as a rejection over-reports failure.

This module therefore emits **two verdicts side by side for every clip and never replaces
one with the other**:

* ``strict_verdict`` -- exactly what ``gate_ccnf.json`` says today, unchanged;
* ``scored_surface_verdict`` -- the same gate statuses restricted to the gates that bear on
  frames this family's evaluator actually reads.  G1 (the clip IS the twin of that plate),
  G3 (the final state equals the answer) and G4 (the answer colour survives) always count;
  the whole-clip gates G2 / G2b / G2c are demoted to **metadata** only for families whose
  ``frame_class`` is endpoint-only.

Every row carries the family's ``frame_class``, whether the relaxation was applied at all,
and the audit's SHA-256, so a reader can always see which rule produced which number.  When
the audit JSON is missing or unreadable the module degrades to strict-only: every clip is
marked ``audit_unavailable`` and the scored column is a copy of the strict one, never a
guess.

``report_passk``'s unbiased pass@k estimator is folded in over the endpoint arms, computed
twice -- once on the strict verdicts, once on the scored-surface verdicts -- because
best-of-N reads differently under the two rules whenever they disagree.

**Measured before this module shipped, and it bounds what the second column can say for
``endpoint-v1``: NONE of that run's three stagings sits on an endpoint-only evaluator.**
Against the audit at sha256 ``8fa0267023e89bfca55c3e5108eef7d672799880627e97241622ac1ff89ebbe2``
O-32 reads ``all_frames``, O-15 ``all_frames`` (and the GT clip), O-24 ``sampled_frames``.
The 65-of-100 endpoint-only census is a property of the corpus, not of the three families
this run happens to test, so the whole-clip gates stay decisive for every clip here and the
scored-surface column equals the strict column by construction.  The report says exactly
that in its headline rather than presenting a duplicated column as agreement.

Example:
    python scripts/natural_alt/report_endpoint.py \\
        --run-root /outputs/natural-alt/runs/endpoint-v1 \\
        --audit /outputs/analysis/evaluator_audit.json \\
        --controls /outputs/analysis/natural_alt_controls_restage.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import random
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))

import report_passk as passk  # noqa: E402
from ccnf_postprocess import (  # noqa: E402
    ARMS,
    GATE_ORDER,
    GateSummary,
    SeedDir,
    canonical_arm,
    read_gate,
    read_json,
)
from report_ccnf import read_controls, source_commit  # noqa: E402

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]

# The endpoint-conditioning arms.  ``endpoint`` pins first + last frame and leaves the
# generator to interpolate; ``endpoint_cause`` pins both frames AND keeps the Goal Force
# impulse, so the two separate "the endpoints did it" from "the endpoints plus the cause".
ENDPOINT_ARMS: tuple[str, ...] = ("endpoint", "endpoint_cause")

# The three stagings of run ``endpoint-v1``, in ``job-ccnf-endpoint.yaml`` index order.
# Index 0 and 1 are the two families cause conditioning could not land (restage-v1: O-32
# followed the rail and missed only the endpoint; O-15 is the frictionless-bounce family).
# Index 2, O-24, is the POSITIVE CONTROL -- it already produced 2/2 under plain cause
# conditioning, so endpoint conditioning breaking it is a red flag about the technique.
ENDPOINT_KEYS: tuple[str, ...] = ("O-32__physics_ramp", "O-15", "O-24")

DEFAULT_AUDIT_PATH = Path("/outputs/analysis/evaluator_audit.json")
AUDIT_SCHEMA = "vbvr-evaluator-audit/v1"

# Read out of the audit on 2026-08-28 for the three bench families of ``endpoint-v1``.  The
# report compares the live audit against this and flags any family whose class has MOVED, so
# a regenerated audit cannot quietly change which gates decide a verdict.
RECORDED_AUDIT_SHA256 = "8fa0267023e89bfca55c3e5108eef7d672799880627e97241622ac1ff89ebbe2"
RECORDED_FRAME_CLASSES: dict[str, str] = {
    "O-32": "all_frames",
    "O-15": "all_frames",
    "O-24": "sampled_frames",
}

# Frame classes under which EvalKit never reads an intermediate frame of the generated clip.
ENDPOINT_FRAME_CLASSES: frozenset[str] = frozenset(
    {"final_frame_only", "first_and_final", "first_frame_only"}
)
# G1 anchors frame 0 to the accepted plate: a clip that fails it is not this item at all,
# whatever the evaluator reads.  G3 is the final-state readout and G4 the answer colour on
# the final frame -- both land on frames every evaluator reads.
ALWAYS_SCORED_GATES: tuple[str, ...] = ("G1", "G3", "G4")
# Whole-clip scene gates.  Demoted to metadata only for endpoint-only families.
WHOLE_CLIP_GATES: tuple[str, ...] = ("G2", "G2b", "G2c")

ARM_LABELS = {
    "endpoint": "ENDPOINT",
    "endpoint_cause": "ENDPOINT+CAUSE",
    "cause": "CAUSE",
    "wrong": "WRONG-CAUSE",
    "nocause": "NO-CAUSE",
}
ARM_SORT = ENDPOINT_ARMS + ARMS
VERDICT_UNKNOWN = "UNKNOWN"


# --------------------------------------------------------------------------------------
# Run-tree walk (arm-tolerant: ccnf_postprocess.iter_seed_dirs only knows the three
# cause arms and would silently DROP every endpoint directory)
# --------------------------------------------------------------------------------------


def normalise_arm(name: str) -> str:
    """Map an arm directory name onto a canonical arm, keeping unknown arms intact.

    Args:
        name: Directory name as written by the generator.

    Returns:
        ``cause`` / ``wrong`` / ``nocause`` for the CCNF arms, the lower-cased
        underscore-joined name otherwise (so ``endpoint-cause`` and ``endpoint_cause``
        are one arm).
    """
    cleaned = name.strip().lower().replace("-", "_")
    if cleaned in ENDPOINT_ARMS:
        return cleaned
    return canonical_arm(name) or cleaned


def arm_order(arm: str) -> tuple[int, str]:
    """Sort key putting the endpoint arms first, then the CCNF arms, then the rest."""
    return (ARM_SORT.index(arm), "") if arm in ARM_SORT else (len(ARM_SORT), arm)


def iter_endpoint_seed_dirs(
    run_root: Path,
    families: Iterable[str] | None = None,
    arms: Iterable[str] | None = None,
) -> list[SeedDir]:
    """Enumerate ``<family>/<arm>/seed_<n>`` under a run root, for ANY arm name.

    Args:
        run_root: Run root, cluster (``/outputs/natural-alt/runs/<run>``) or local mirror.
        families: Optional whitelist of registry keys.
        arms: Optional whitelist of normalised arm names (default: every arm found).

    Returns:
        Seed directories sorted by family, arm (endpoint arms first) then seed.  Anything
        that is not a ``seed_<n>`` directory is ignored, so a partial run never breaks the
        walk.
    """
    from ccnf_postprocess import SEED_DIR_RE  # noqa: PLC0415 -- keep the regex in one place

    wanted_families = set(families) if families else None
    wanted_arms = {normalise_arm(a) for a in arms} if arms else None
    found: list[SeedDir] = []
    if not run_root.is_dir():
        return found
    for family_dir in sorted(p for p in run_root.iterdir() if p.is_dir()):
        family = family_dir.name
        if family.startswith((".", "_")) or (wanted_families and family not in wanted_families):
            continue
        for arm_dir in sorted(p for p in family_dir.iterdir() if p.is_dir()):
            arm = normalise_arm(arm_dir.name)
            if wanted_arms is not None and arm not in wanted_arms:
                continue
            for seed_dir in sorted(p for p in arm_dir.iterdir() if p.is_dir()):
                match = SEED_DIR_RE.match(seed_dir.name)
                if match is None:
                    continue
                found.append(SeedDir(family, arm, arm_dir.name, int(match.group(1)), seed_dir))
    found.sort(key=lambda s: (s.family, arm_order(s.arm), s.seed))
    return found


def bench_family(key: str) -> str:
    """Reduce a registry key to its VBVR bench family (``O-32__physics_ramp`` -> ``O-32``)."""
    return key.split("__", 1)[0]


# --------------------------------------------------------------------------------------
# The evaluator audit
# --------------------------------------------------------------------------------------


@dataclass
class AuditFamily:
    """What the EvalKit audit measured about one bench family's scorer."""

    family: str
    task_dir: str | None
    split: str | None
    frame_class: str
    frame_class_including_gt: str | None
    reads_gt_video: bool | None
    compares_whole_frame_pixels: bool | None
    colour_dependence: str | None
    bench_samples: int | None
    answer_bearing_surface: str | None

    @property
    def endpoint_only(self) -> bool:
        """The task score never reads an intermediate frame of the generated clip."""
        return self.frame_class in ENDPOINT_FRAME_CLASSES

    def to_dict(self) -> dict[str, Any]:
        """Serialise."""
        return {
            "family": self.family,
            "task_dir": self.task_dir,
            "split": self.split,
            "frame_class": self.frame_class,
            "frame_class_including_gt": self.frame_class_including_gt,
            "endpoint_only": self.endpoint_only,
            "reads_gt_video": self.reads_gt_video,
            "compares_whole_frame_pixels": self.compares_whole_frame_pixels,
            "colour_dependence": self.colour_dependence,
            "bench_samples": self.bench_samples,
            "answer_bearing_surface": self.answer_bearing_surface,
        }


@dataclass
class EvaluatorAudit:
    """The parsed ``evaluator_audit.json``, or a clearly-marked absence of one."""

    path: Path | None
    present: bool
    sha256: str | None = None
    schema: str | None = None
    generated_from: dict[str, Any] = field(default_factory=dict)
    families: dict[str, AuditFamily] = field(default_factory=dict)
    frame_class_counts: dict[str, int] = field(default_factory=dict)
    unavailable_reason: str | None = None

    def get(self, key: str) -> AuditFamily | None:
        """Look up a run family key (``O-32__physics_ramp``) by its bench family."""
        return self.families.get(bench_family(key))

    def to_dict(self) -> dict[str, Any]:
        """Serialise; the per-family rows are added by the report, not here."""
        return {
            "path": str(self.path) if self.path else None,
            "present": self.present,
            "sha256": self.sha256,
            "schema": self.schema,
            "n_families": len(self.families),
            "frame_class_counts": dict(self.frame_class_counts),
            "evalkit_file_sha256": self.generated_from.get("file_sha256", {}),
            "evalkit_root": self.generated_from.get("evalkit_root"),
            "entry_method": self.generated_from.get("entry_method"),
            "unavailable_reason": self.unavailable_reason,
        }


def _sha256(path: Path) -> str | None:
    """SHA-256 of a file, or None when it cannot be read."""
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1 << 20), b""):
                digest.update(block)
    except OSError as exc:  # pragma: no cover -- unreadable file after an is_file() check
        logger.warning("cannot hash %s: %s", path, exc)
        return None
    return digest.hexdigest()


def load_audit(path: Path | None) -> EvaluatorAudit:
    """Load the evaluator audit, degrading gracefully when it is not there.

    Args:
        path: ``evaluator_audit.json``, or None to skip the load entirely.

    Returns:
        An :class:`EvaluatorAudit`.  ``present`` is False -- with a human-readable
        ``unavailable_reason`` -- when the file is missing, unreadable, carries an
        unexpected schema, or lists no families.  Nothing is inferred in that case.
    """
    if path is None:
        return EvaluatorAudit(None, False, unavailable_reason="no audit path given")
    if not path.is_file():
        return EvaluatorAudit(path, False, unavailable_reason=f"audit not found at {path}")
    data = read_json(path)
    if data is None:
        return EvaluatorAudit(
            path, False, unavailable_reason=f"audit at {path} is not readable JSON"
        )
    schema = data.get("schema")
    rows = data.get("families")
    if not isinstance(rows, list) or not rows:
        return EvaluatorAudit(
            path,
            False,
            sha256=_sha256(path),
            schema=str(schema) if schema else None,
            unavailable_reason=f"audit at {path} carries no families list",
        )
    families: dict[str, AuditFamily] = {}
    for row in rows:
        if not isinstance(row, dict) or not row.get("family"):
            continue
        frame_class = str(row.get("frame_class") or "unknown")
        families[str(row["family"])] = AuditFamily(
            family=str(row["family"]),
            task_dir=row.get("task_dir"),
            split=row.get("split"),
            frame_class=frame_class,
            frame_class_including_gt=row.get("frame_class_including_gt"),
            reads_gt_video=row.get("reads_gt_video"),
            compares_whole_frame_pixels=row.get("compares_whole_frame_pixels"),
            colour_dependence=row.get("colour_dependence"),
            bench_samples=row.get("bench_samples"),
            answer_bearing_surface=row.get("answer_bearing_surface"),
        )
    corpus = data.get("corpus") if isinstance(data.get("corpus"), dict) else {}
    counts = corpus.get("frame_class_counts") if isinstance(corpus, dict) else None
    audit = EvaluatorAudit(
        path=path,
        present=True,
        sha256=_sha256(path),
        schema=str(schema) if schema else None,
        generated_from=data.get("generated_from") or {},
        families=families,
        frame_class_counts=dict(counts) if isinstance(counts, dict) else {},
    )
    if schema != AUDIT_SCHEMA:
        # Readable and usable, but say so loudly: the field names this module reads are the
        # v1 ones and a different schema may have moved them.
        audit.unavailable_reason = (
            f"audit schema is {schema!r}, expected {AUDIT_SCHEMA!r}; fields read as v1"
        )
    return audit


# --------------------------------------------------------------------------------------
# Per-clip verdicts
# --------------------------------------------------------------------------------------


def combine_statuses(statuses: Mapping[str, str]) -> str:
    """Reduce gate statuses to a verdict exactly as ``gate_ccnf.combine`` does.

    Args:
        statuses: Gate name to status.

    Returns:
        ``REJECT`` on any FAIL, ``REVIEW`` on any AMBIGUOUS / UNMEASURABLE, ``ACCEPT``
        when every gate that ran is PASS (or SKIPPED), ``UNKNOWN`` when nothing ran.
    """
    values = list(statuses.values())
    if not values:
        return VERDICT_UNKNOWN
    if "FAIL" in values:
        return "REJECT"
    if any(v in {"AMBIGUOUS", "UNMEASURABLE"} for v in values):
        return "REVIEW"
    return "ACCEPT"


def first_failure(statuses: Mapping[str, str]) -> str | None:
    """First gate in canonical order that reads FAIL, if any."""
    for gate in GATE_ORDER:
        if statuses.get(gate) == "FAIL":
            return gate
    for gate, status in statuses.items():
        if status == "FAIL":
            return gate
    return None


def split_gates(
    statuses: Mapping[str, str], audit_family: AuditFamily | None
) -> tuple[list[str], list[str], bool]:
    """Split a clip's gates into scored and metadata-only by the family's frame class.

    Args:
        statuses: Gate name to status as recorded by ``gate_ccnf``.
        audit_family: The family's audit row, or None when the audit is unavailable or the
            family is not in it.

    Returns:
        ``(scored, metadata, relaxed)``.  ``relaxed`` is True only when the audit says this
        family's evaluator is endpoint-only AND the clip actually ran a whole-clip gate; in
        every other case the scored set is every gate that ran and the metadata set empty,
        so the scored verdict is the strict verdict by construction.
    """
    present = [g for g in GATE_ORDER if g in statuses] + [
        g for g in statuses if g not in GATE_ORDER
    ]
    if audit_family is None or not audit_family.endpoint_only:
        return present, [], False
    metadata = [g for g in present if g in WHOLE_CLIP_GATES]
    scored = [g for g in present if g not in WHOLE_CLIP_GATES]
    return scored, metadata, bool(metadata)


@dataclass
class ClipRow:
    """Both verdicts for one clip, plus everything needed to see which rule made them."""

    key: str
    family: str
    bench_family: str
    arm: str
    seed: int
    generated: bool
    gated: bool
    strict_verdict: str
    scored_verdict: str
    strict_recomputed: str
    statuses: dict[str, str]
    scored_gates: list[str]
    metadata_gates: list[str]
    metadata_statuses: dict[str, str]
    strict_first_failure: str | None
    scored_first_failure: str | None
    frame_class: str | None
    endpoint_only: bool | None
    relaxation_applied: bool
    audit_source: str
    notes: list[str] = field(default_factory=list)

    @property
    def verdicts_agree(self) -> bool:
        """The relaxation changed nothing for this clip."""
        return self.strict_verdict == self.scored_verdict

    def to_dict(self) -> dict[str, Any]:
        """Serialise."""
        return {
            "key": self.key,
            "family": self.family,
            "bench_family": self.bench_family,
            "arm": self.arm,
            "seed": self.seed,
            "generated": self.generated,
            "gated": self.gated,
            "strict_verdict": self.strict_verdict,
            "scored_surface_verdict": self.scored_verdict,
            "verdicts_agree": self.verdicts_agree,
            "strict_verdict_recomputed": self.strict_recomputed,
            "verdict_recompute_mismatch": self.gated
            and self.strict_recomputed != VERDICT_UNKNOWN
            and self.strict_recomputed != self.strict_verdict,
            "gate_statuses": dict(self.statuses),
            "scored_gates": list(self.scored_gates),
            "metadata_gates": list(self.metadata_gates),
            "metadata_gate_statuses": dict(self.metadata_statuses),
            "strict_first_failure": self.strict_first_failure,
            "scored_first_failure": self.scored_first_failure,
            "frame_class": self.frame_class,
            "endpoint_only": self.endpoint_only,
            "relaxation_applied": self.relaxation_applied,
            "audit_source": self.audit_source,
            "notes": list(self.notes),
        }


def build_clip_row(seed: SeedDir, gate: GateSummary | None, audit: EvaluatorAudit) -> ClipRow:
    """Judge one seed directory under both rules.

    Args:
        seed: The seed directory.
        gate: Its parsed gate report, or None when it has not been gated.
        audit: The evaluator audit (possibly unavailable).

    Returns:
        The row.  An ungated clip carries ``UNKNOWN`` under both rules -- it is never
        scored as a rejection.
    """
    family_audit = audit.get(seed.family) if audit.present else None
    if not audit.present:
        audit_source = "audit_unavailable"
    elif family_audit is None:
        audit_source = "family_not_in_audit"
    else:
        audit_source = "audit"
    notes: list[str] = []
    if audit_source == "audit_unavailable":
        notes.append(
            f"audit_unavailable: {audit.unavailable_reason or 'no audit loaded'}; the "
            "scored-surface column is a copy of the strict column, not a relaxed reading"
        )
    elif audit_source == "family_not_in_audit":
        notes.append(
            f"{bench_family(seed.family)} is not in the evaluator audit; no relaxation applied"
        )
    if gate is None:
        return ClipRow(
            key=seed.key,
            family=seed.family,
            bench_family=bench_family(seed.family),
            arm=seed.arm,
            seed=seed.seed,
            generated=seed.source.is_file() or seed.gen_report.is_file(),
            gated=False,
            strict_verdict=VERDICT_UNKNOWN,
            scored_verdict=VERDICT_UNKNOWN,
            strict_recomputed=VERDICT_UNKNOWN,
            statuses={},
            scored_gates=[],
            metadata_gates=[],
            metadata_statuses={},
            strict_first_failure=None,
            scored_first_failure=None,
            frame_class=family_audit.frame_class if family_audit else None,
            endpoint_only=family_audit.endpoint_only if family_audit else None,
            relaxation_applied=False,
            audit_source=audit_source,
            notes=notes + ["not gated"],
        )
    statuses = dict(gate.statuses)
    scored, metadata, relaxed = split_gates(statuses, family_audit)
    scored_statuses = {g: statuses[g] for g in scored}
    metadata_statuses = {g: statuses[g] for g in metadata}
    scored_verdict = combine_statuses(scored_statuses) if relaxed else gate.verdict
    if relaxed and metadata_statuses:
        notes.append(
            "whole-clip gates "
            + ", ".join(f"{g}={s}" for g, s in metadata_statuses.items())
            + " reported as metadata: this family's evaluator reads "
            + (family_audit.frame_class if family_audit else "endpoint frames only")
        )
    return ClipRow(
        key=seed.key,
        family=seed.family,
        bench_family=bench_family(seed.family),
        arm=seed.arm,
        seed=seed.seed,
        generated=True,
        gated=True,
        strict_verdict=gate.verdict,
        scored_verdict=scored_verdict,
        strict_recomputed=combine_statuses(statuses),
        statuses=statuses,
        scored_gates=scored,
        metadata_gates=metadata,
        metadata_statuses=metadata_statuses,
        strict_first_failure=gate.first_failure,
        scored_first_failure=first_failure(scored_statuses),
        frame_class=family_audit.frame_class if family_audit else None,
        endpoint_only=family_audit.endpoint_only if family_audit else None,
        relaxation_applied=relaxed,
        audit_source=audit_source,
        notes=notes,
    )


# --------------------------------------------------------------------------------------
# Aggregation
# --------------------------------------------------------------------------------------


def _failures(rows: Sequence[ClipRow], scored: bool) -> dict[str, int]:
    """Histogram of failing gates under one rule."""
    counter: Counter[str] = Counter()
    for row in rows:
        gates = row.scored_gates if scored else list(row.statuses)
        for gate in gates:
            if row.statuses.get(gate) == "FAIL":
                counter[gate] += 1
    ordered = {g: counter[g] for g in GATE_ORDER if counter[g]}
    ordered.update({g: c for g, c in counter.items() if g not in GATE_ORDER})
    return ordered


def summarise_arm(family: str, arm: str, rows: list[ClipRow]) -> dict[str, Any]:
    """Aggregate one family x arm under both rules."""
    gated = [r for r in rows if r.gated]
    strict_accepted = sum(r.strict_verdict == "ACCEPT" for r in gated)
    scored_accepted = sum(r.scored_verdict == "ACCEPT" for r in gated)
    changed = [r.key for r in gated if not r.verdicts_agree]
    n = len(gated)
    return {
        "family": family,
        "arm": arm,
        "n_dirs": len(rows),
        "n_generated": sum(r.generated for r in rows),
        "n_gated": n,
        "strict_accepted": strict_accepted,
        "scored_surface_accepted": scored_accepted,
        "strict_rate": round(strict_accepted / n, 4) if n else None,
        "scored_surface_rate": round(scored_accepted / n, 4) if n else None,
        "verdicts_changed": changed,
        "n_verdicts_changed": len(changed),
        "relaxation_applied": sum(r.relaxation_applied for r in gated),
        "strict_failures_by_gate": _failures(gated, scored=False),
        "scored_failures_by_gate": _failures(gated, scored=True),
        "seeds": [r.to_dict() for r in rows],
    }


def arm_seeds(rows: Sequence[ClipRow], family: str, arm: str, scored: bool) -> passk.ArmSeeds:
    """Build a :class:`report_passk.ArmSeeds` from clip rows under one rule.

    Args:
        rows: Clip rows of one family x arm, in seed order.
        family: Family key.
        arm: Normalised arm.
        scored: Use the scored-surface verdict instead of the strict one.

    Returns:
        The arm's verdicts in the shape ``report_passk``'s estimator expects.
    """
    seeds = passk.ArmSeeds(family=family, arm=arm)
    for row in rows:
        seeds.n_dirs += 1
        if not row.gated:
            seeds.n_ungated += 1
            continue
        verdict = row.scored_verdict if scored else row.strict_verdict
        seeds.seeds.append(row.seed)
        seeds.verdicts.append(verdict)
        seeds.accepted.append(verdict == "ACCEPT")
    return seeds


def passk_section(
    grouped: dict[str, dict[str, list[ClipRow]]],
    scored: bool,
    iterations: int,
    bootstrap_seed: int,
) -> dict[str, Any]:
    """pass@k over the run's arms under one verdict rule, reusing ``report_passk``.

    Args:
        grouped: ``{family: {arm: rows}}``.
        scored: Use the scored-surface verdicts.
        iterations: Bootstrap draws; 0 disables the CIs.
        bootstrap_seed: Bootstrap seed so the CI reproduces.

    Returns:
        A section shaped exactly like :func:`report_passk.build_passk_section`'s, so
        :func:`report_passk.passk_markdown` renders it unchanged.
    """
    rng = random.Random(bootstrap_seed)
    per_family = {
        family: {arm: arm_seeds(rows, family, arm, scored) for arm, rows in sorted(arms.items())}
        for family, arms in sorted(grouped.items())
    }
    arms_seen = sorted({arm for arms in per_family.values() for arm in arms}, key=arm_order)
    return {
        "run": "",  # filled in by the caller
        "rule": "scored_surface" if scored else "strict",
        "estimator": passk.ESTIMATOR_NOTE,
        "bootstrap": {"iterations": iterations, "seed": bootstrap_seed},
        "families": {
            family: {arm: passk.arm_passk(seeds, iterations, rng) for arm, seeds in arms.items()}
            for family, arms in per_family.items()
        },
        "aggregate": {
            arm: passk.aggregate_arm(per_family, arm, iterations, rng) for arm in arms_seen
        },
        "n_families": len(per_family),
        "n_gated_seeds": sum(s.n for arms in per_family.values() for s in arms.values()),
    }


# --------------------------------------------------------------------------------------
# Report
# --------------------------------------------------------------------------------------


def build_report(
    run_root: Path,
    audit_path: Path | None,
    controls_path: Path | None = None,
    families: Iterable[str] | None = None,
    arms: Iterable[str] | None = None,
    commit: str | None = None,
    bootstrap: int = passk.DEFAULT_BOOTSTRAP,
    bootstrap_seed: int = passk.DEFAULT_BOOTSTRAP_SEED,
) -> dict[str, Any]:
    """Assemble the endpoint run report.

    Args:
        run_root: ``/outputs/natural-alt/runs/endpoint-v1`` or a local mirror.
        audit_path: ``evaluator_audit.json``; missing is handled, not fatal.
        controls_path: ``natural_alt_controls*.json``; reported, never overridden.
        families: Optional family whitelist.
        arms: Optional arm whitelist (default: every arm found under the run root).
        commit: Explicit source commit, or None to discover one.
        bootstrap: Bootstrap draws for the pass@k CIs; 0 disables them.
        bootstrap_seed: Bootstrap seed.

    Returns:
        The report dict.  ``strict`` numbers and ``scored_surface`` numbers appear side by
        side at every level; neither is ever dropped.
    """
    audit = load_audit(audit_path)
    seed_dirs = iter_endpoint_seed_dirs(run_root, families, arms)
    rows = [build_clip_row(s, read_gate(s.gate), audit) for s in seed_dirs]
    grouped: dict[str, dict[str, list[ClipRow]]] = {}
    for row in rows:
        grouped.setdefault(row.family, {}).setdefault(row.arm, []).append(row)

    gated = [r for r in rows if r.gated]
    changed = [r for r in gated if not r.verdicts_agree]
    relaxed = [r for r in gated if r.relaxation_applied]
    endpoint_only_families = sorted({r.bench_family for r in rows if r.endpoint_only})
    non_endpoint_families = sorted({r.bench_family for r in rows if r.endpoint_only is False})
    unknown_families = sorted({r.bench_family for r in rows if r.endpoint_only is None})

    if not audit.present:
        headline = (
            "AUDIT UNAVAILABLE: no clip was re-judged; the scored-surface column copies the "
            "strict column throughout."
        )
    elif not relaxed:
        classes = [
            f"{f}={audit.get(f).frame_class}"
            for f in non_endpoint_families
            if audit.get(f) is not None
        ]
        headline = (
            f"The relaxation applies to 0 of {len(gated)} gated clips: no family in this run "
            f"is endpoint-only ({', '.join(classes) or 'none classified'}). The scored-surface "
            "column equals the strict column BY CONSTRUCTION here -- it is not independent "
            "evidence."
        )
    else:
        headline = (
            f"{len(relaxed)} of {len(gated)} gated clips sit on an endpoint-only evaluator; "
            f"{len(changed)} verdict(s) differ between the two rules."
        )

    drift = []
    for family, recorded in sorted(RECORDED_FRAME_CLASSES.items()):
        live = audit.families.get(family)
        if live is not None and live.frame_class != recorded:
            drift.append({"family": family, "recorded": recorded, "measured": live.frame_class})

    section_strict = passk_section(grouped, False, bootstrap, bootstrap_seed)
    section_scored = passk_section(grouped, True, bootstrap, bootstrap_seed)
    section_strict["run"] = section_scored["run"] = run_root.name

    return {
        "schema": "ccnf-endpoint-report/v1",
        "run": run_root.name,
        "run_root": str(run_root),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_commit": source_commit(commit),
        "expected_stagings": list(ENDPOINT_KEYS),
        "endpoint_arms": list(ENDPOINT_ARMS),
        "missing_stagings": [k for k in ENDPOINT_KEYS if k not in grouped],
        "rules": {
            "strict": "gate_ccnf's own verdict: every gate that ran must PASS",
            "scored_surface": (
                "the same gate statuses restricted to gates bearing on frames the family's "
                f"EvalKit evaluator actually reads -- {'/'.join(ALWAYS_SCORED_GATES)} always, "
                f"{'/'.join(WHOLE_CLIP_GATES)} demoted to metadata only when frame_class is one "
                f"of {sorted(ENDPOINT_FRAME_CLASSES)}"
            ),
            "never_replaces": (
                "the strict verdict is emitted unchanged on every row; the scored-surface "
                "verdict is an ADDITIONAL column, never a substitute"
            ),
        },
        "audit": audit.to_dict()
        | {
            "recorded_sha256": RECORDED_AUDIT_SHA256,
            "sha256_matches_recorded": audit.sha256 == RECORDED_AUDIT_SHA256,
            "recorded_frame_classes": dict(RECORDED_FRAME_CLASSES),
            "frame_class_drift": drift,
        },
        "audit_families": {
            f: (audit.get(f).to_dict() if audit.get(f) else None) for f in sorted(grouped)
        },
        "controls": read_controls(controls_path),
        "summary": {
            "headline": headline,
            "n_seed_dirs": len(rows),
            "n_gated": len(gated),
            "n_relaxed": len(relaxed),
            "n_verdict_changes": len(changed),
            "verdict_changes": [r.key for r in changed],
            "strict_accepted": sum(r.strict_verdict == "ACCEPT" for r in gated),
            "scored_surface_accepted": sum(r.scored_verdict == "ACCEPT" for r in gated),
            "endpoint_only_families": endpoint_only_families,
            "non_endpoint_families": non_endpoint_families,
            "families_without_audit_row": unknown_families,
            "audit_unavailable": not audit.present,
        },
        "families": {
            family: {
                "bench_family": bench_family(family),
                "frame_class": (audit.get(family).frame_class if audit.get(family) else None),
                "arms": {
                    arm: summarise_arm(family, arm, arm_rows)
                    for arm, arm_rows in sorted(arms_.items(), key=lambda kv: arm_order(kv[0]))
                },
            }
            for family, arms_ in sorted(grouped.items())
        },
        "clips": [r.to_dict() for r in rows],
        "passk": {"strict": section_strict, "scored_surface": section_scored},
    }


def markdown_table(report: dict[str, Any]) -> str:
    """Render the report as Markdown."""
    audit = report["audit"]
    sha = (audit.get("sha256") or "-")[:16]
    lines = [
        f"### endpoint run `{report['run']}` — strict vs scored-surface acceptance",
        "",
        f"**{report['summary']['headline']}**",
        "",
        f"Audit: `{audit.get('path')}` sha256 `{sha}` schema `{audit.get('schema')}` "
        f"({audit.get('n_families')} families)"
        + (f" — {audit['unavailable_reason']}" if audit.get("unavailable_reason") else ""),
        f"Controls: {report['controls']['status']}"
        + (
            f" ({report['controls']['correct']}/{report['controls']['total']})"
            if report["controls"].get("total") is not None
            else ""
        ),
        "",
        "| family | frame class | endpoint-only | pixel-identity vs GT | arm | gated | "
        "strict ACCEPT | scored-surface ACCEPT | relaxed | first failure (strict) |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for family, entry in report["families"].items():
        row = report["audit_families"].get(family) or {}
        frame_class = row.get("frame_class") or "?"
        endpoint_only = row.get("endpoint_only")
        pixel = row.get("compares_whole_frame_pixels")
        for arm, arm_stats in entry["arms"].items():
            failures = (
                ", ".join(f"{g}:{n}" for g, n in arm_stats["strict_failures_by_gate"].items())
                or "-"
            )
            lines.append(
                f"| {family} | {frame_class} | {_yesno(endpoint_only)} | {_yesno(pixel)} | "
                f"{ARM_LABELS.get(arm, arm)} | {arm_stats['n_gated']}/{arm_stats['n_dirs']} | "
                f"{arm_stats['strict_accepted']} | {arm_stats['scored_surface_accepted']} | "
                f"{arm_stats['relaxation_applied']} | {failures} |"
            )
    for row in audit.get("frame_class_drift", []):
        lines += [
            "",
            f"**FRAME CLASS MOVED** — {row['family']} was recorded as `{row['recorded']}` and "
            f"this audit reads `{row['measured']}`; which gates decide a verdict has changed.",
        ]
    if report["missing_stagings"]:
        lines += ["", f"Missing stagings: {', '.join(report['missing_stagings'])}."]
    lines += [
        "",
        "| clip | strict | scored-surface | agree | frame class | scored gates | "
        "metadata gates | audit source |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for clip in report["clips"]:
        statuses = clip["gate_statuses"]
        meta = ", ".join(f"{g}={statuses.get(g, '?')}" for g in clip["metadata_gates"]) or "-"
        agree = "yes" if clip["verdicts_agree"] else "**NO**"
        lines.append(
            f"| {clip['key']} | {clip['strict_verdict']} | {clip['scored_surface_verdict']} | "
            f"{agree} | {clip['frame_class'] or '?'} | "
            f"{','.join(clip['scored_gates']) or '-'} | {meta} | {clip['audit_source']} |"
        )
    for rule in ("strict", "scored_surface"):
        section = report["passk"].get(rule)
        if section and section.get("n_gated_seeds"):
            label = "strict gate verdicts" if rule == "strict" else "scored-surface verdicts"
            lines += ["", f"**pass@k over the {label}**", "", passk.passk_markdown(section)]
    return "\n".join(lines)


def _yesno(value: bool | None) -> str:
    """Render a tri-state flag."""
    return "?" if value is None else ("yes" if value else "no")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument(
        "--audit",
        type=Path,
        default=DEFAULT_AUDIT_PATH,
        help="evaluator audit JSON; a missing file degrades the report to strict-only",
    )
    parser.add_argument(
        "--no-audit",
        action="store_true",
        help="ignore the audit entirely and report strict verdicts in both columns",
    )
    parser.add_argument(
        "--controls",
        type=Path,
        default=None,
        help="natural_alt_controls*.json; its status is reported, never overridden",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="report path (default outputs/analysis/natural_alt_endpoint_<run>.json)",
    )
    parser.add_argument("--families", nargs="*", default=None)
    parser.add_argument(
        "--arms",
        nargs="*",
        default=None,
        help="arm whitelist (default: every arm found; the endpoint arms are "
        f"{list(ENDPOINT_ARMS)})",
    )
    parser.add_argument("--source-commit", default=None)
    parser.add_argument("--bootstrap", type=int, default=passk.DEFAULT_BOOTSTRAP)
    parser.add_argument("--bootstrap-seed", type=int, default=passk.DEFAULT_BOOTSTRAP_SEED)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    report = build_report(
        run_root=args.run_root,
        audit_path=None if args.no_audit else args.audit,
        controls_path=args.controls,
        families=args.families,
        arms=args.arms,
        commit=args.source_commit,
        bootstrap=args.bootstrap,
        bootstrap_seed=args.bootstrap_seed,
    )
    out = (
        args.out
        or ROOT / "outputs" / "analysis" / f"natural_alt_endpoint_{args.run_root.name}.json"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2))
    logger.info("wrote %s", out)
    print(markdown_table(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
