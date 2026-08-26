#!/usr/bin/env python3
"""Aggregate a CCNF+ run into ``outputs/analysis/natural_alt_<run>.json`` and a table.

Walks ``<run-root>/<family>/<arm>/seed_<n>/`` reading ``gen_report.json`` (provenance),
``gate_ccnf.json`` (verdicts) and ``postprocess.json`` (contract clip) per seed, and
aggregates per family x arm: seeds generated / gated / accepted, the per-gate failure
histogram, median G3 residuals, elapsed time, GPU products and torch versions.

It then applies the pre-registered decisions of ``docs/natural-route-alt.md`` sections 5
and 8, evaluated on acceptance RATES because the arms have different sizes (8 / 4 / 4):

* **PROMOTE** — CAUSE accepted >= 2 (of 8) with WRONG strictly lower and NO-CAUSE strictly
  lower than CAUSE on that family, and the controls file 100 % correct.
* **K0** — controls not 100 % correct (or missing): nothing is judged.
* **K1** — 0 / 16 CAUSE candidates PASS G3 across O-24 + O-32 once all 16 are gated (the
  spec's rule is on the readout, not the full stack: a batch G2 rejects wholesale must not
  close the route 'as a class'); the full-ACCEPT count is reported alongside.
* **K2** — WRONG >= CAUSE on a family with non-zero CAUSE acceptance voids that family;
  WRONG accepted while CAUSE accepts nothing is K2_SUSPECT (readout-blindness signature)
  and K1's detail cites it.  A WRONG arm whose caption differs from CAUSE is reported as a
  caption confound on every K2 / PROMOTE reason.
* **K3** — CAUSE does not exceed NO-CAUSE on every family with data.

Partial runs are reported as such (``complete: false``, kills ``PENDING``); nothing is
extrapolated.
"""

from __future__ import annotations

import argparse
import json
import logging
import statistics
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ccnf_postprocess import (  # noqa: E402
    ARMS,
    GATE_ORDER,
    GateSummary,
    SeedDir,
    canonical_arm,
    iter_seed_dirs,
    read_gate,
    read_json,
)

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
EXPECTED_SEEDS = {"cause": 8, "wrong": 4, "nocause": 4}
K1_FAMILIES = ("O-24", "O-32")
K1_CAUSE_TOTAL = 16
PROMOTE_MIN_ACCEPTED = 2
ARM_LABELS = {"cause": "CAUSE", "wrong": "WRONG-CAUSE", "nocause": "NO-CAUSE"}


# --------------------------------------------------------------------------------------
# Records
# --------------------------------------------------------------------------------------


@dataclass
class SeedRecord:
    """Everything known about one seed directory."""

    seed: SeedDir
    gen: dict[str, Any] | None
    gate: GateSummary | None
    post: dict[str, Any] | None

    @property
    def generated(self) -> bool:
        """The generator produced a clip (or at least its report)."""
        return self.seed.source.is_file() or self.gen is not None

    @property
    def elapsed(self) -> float | None:
        """Generation wall time in seconds, when recorded."""
        if self.gen and isinstance(self.gen.get("elapsed_s"), (int, float)):
            return float(self.gen["elapsed_s"])
        return None

    def field(self, key: str) -> str | None:
        """A string field of ``gen_report.json``."""
        if self.gen and self.gen.get(key) is not None:
            return str(self.gen[key])
        return None

    def to_dict(self) -> dict[str, Any]:
        """Compact per-seed row for the report."""
        return {
            "seed": self.seed.seed,
            "key": self.seed.key,
            "generated": self.generated,
            "contract": self.seed.contract.is_file(),
            "verdict": self.gate.verdict if self.gate else None,
            "first_failure": self.gate.first_failure if self.gate else None,
            "statuses": dict(self.gate.statuses) if self.gate else {},
            "numbers": dict(self.gate.numbers) if self.gate else {},
            "elapsed_s": self.elapsed,
            "gpu_product": self.field("gpu_product"),
            "torch_version": self.field("torch_version"),
            "controlnet": self.gen.get("controlnet") if self.gen else None,
            "spliced": self.post.get("spliced") if self.post else None,
            "frame0_psnr_vs_plate": self.post.get("frame0_psnr_vs_plate") if self.post else None,
        }


def load_records(run_root: Path, families: Iterable[str] | None = None) -> list[SeedRecord]:
    """Read every seed directory of a run."""
    records = []
    for seed in iter_seed_dirs(run_root, families):
        records.append(
            SeedRecord(
                seed=seed,
                gen=read_json(seed.gen_report),
                gate=read_gate(seed.gate),
                post=read_json(seed.post_report),
            )
        )
    return records


# --------------------------------------------------------------------------------------
# Aggregation
# --------------------------------------------------------------------------------------


@dataclass
class ArmStats:
    """Aggregate over the seeds of one family x arm."""

    family: str
    arm: str
    expected: int
    records: list[SeedRecord] = field(default_factory=list)

    @property
    def n_dirs(self) -> int:
        """Seed directories present."""
        return len(self.records)

    @property
    def n_generated(self) -> int:
        """Seeds with a generator output."""
        return sum(r.generated for r in self.records)

    @property
    def gated(self) -> list[SeedRecord]:
        """Seeds carrying a gate report."""
        return [r for r in self.records if r.gate is not None]

    @property
    def n_gated(self) -> int:
        """Seeds with a gate verdict."""
        return len(self.gated)

    @property
    def accepted(self) -> int:
        """Seeds whose verdict is ACCEPT."""
        return sum(r.gate.verdict == "ACCEPT" for r in self.gated if r.gate)

    @property
    def rejected(self) -> int:
        """Seeds whose verdict is REJECT."""
        return sum(r.gate.verdict == "REJECT" for r in self.gated if r.gate)

    def gate_passed(self, gate: str) -> int:
        """Seeds on which one gate reads PASS (whatever the other gates say)."""
        return sum(r.gate.status(gate) == "PASS" for r in self.gated if r.gate)

    def background_outside_median(self) -> float | None:
        """Median fraction of the frame the background gates actually judged."""
        values = [
            r.gate.numbers["G2.outside_fraction"]
            for r in self.gated
            if r.gate and "G2.outside_fraction" in r.gate.numbers
        ]
        return round(statistics.median(values), 4) if values else None

    def captions(self) -> set[str]:
        """Distinct captions the arm was generated with."""
        return {r.field("caption") or "" for r in self.records if r.field("caption")}

    @property
    def review(self) -> int:
        """Seeds whose verdict is neither ACCEPT nor REJECT."""
        return self.n_gated - self.accepted - self.rejected

    @property
    def rate(self) -> float | None:
        """Acceptance rate over gated seeds, or None when nothing is gated."""
        return self.accepted / self.n_gated if self.n_gated else None

    @property
    def complete(self) -> bool:
        """All expected seeds are gated."""
        return self.n_gated >= self.expected

    def failures_by_gate(self) -> dict[str, int]:
        """How many seeds FAIL each gate (a seed may fail several)."""
        counter: Counter[str] = Counter()
        for record in self.gated:
            assert record.gate is not None
            for gate, status in record.gate.statuses.items():
                if status == "FAIL":
                    counter[gate] += 1
        return {g: counter[g] for g in GATE_ORDER if counter[g]} | {
            g: c for g, c in counter.items() if g not in GATE_ORDER
        }

    def first_failures(self) -> dict[str, int]:
        """Histogram of the first failing gate per rejected seed."""
        counter: Counter[str] = Counter()
        for record in self.gated:
            assert record.gate is not None
            first = record.gate.first_failure
            if first:
                counter[first] += 1
        return dict(counter.most_common())

    def residual_medians(self) -> dict[str, float]:
        """Median of every G3 residual-like number across gated seeds."""
        values: dict[str, list[float]] = {}
        for record in self.gated:
            assert record.gate is not None
            for key, value in record.gate.numbers.items():
                if key.startswith("G3"):
                    values.setdefault(key, []).append(value)
        return {k: round(statistics.median(v), 4) for k, v in sorted(values.items())}

    def elapsed_median(self) -> float | None:
        """Median generation time in seconds."""
        times = [r.elapsed for r in self.records if r.elapsed is not None]
        return round(statistics.median(times), 1) if times else None

    def elapsed_total(self) -> float:
        """Total generation time in seconds."""
        return round(sum(r.elapsed for r in self.records if r.elapsed is not None), 1)

    def counter(self, key: str) -> dict[str, int]:
        """Histogram of a ``gen_report.json`` string field."""
        return dict(Counter(r.field(key) for r in self.records if r.field(key)).most_common())

    def to_dict(self) -> dict[str, Any]:
        """Serialise."""
        return {
            "family": self.family,
            "arm": self.arm,
            "expected": self.expected,
            "n_dirs": self.n_dirs,
            "n_generated": self.n_generated,
            "n_gated": self.n_gated,
            "accepted": self.accepted,
            "rejected": self.rejected,
            "review": self.review,
            "g3_passed": self.gate_passed("G3"),
            "background_outside_fraction_median": self.background_outside_median(),
            "rate": None if self.rate is None else round(self.rate, 4),
            "complete": self.complete,
            "failures_by_gate": self.failures_by_gate(),
            "first_failure_histogram": self.first_failures(),
            "g3_residual_medians": self.residual_medians(),
            "elapsed_median_s": self.elapsed_median(),
            "elapsed_total_s": self.elapsed_total(),
            "gpu_products": self.counter("gpu_product"),
            "torch_versions": self.counter("torch_version"),
            "seeds": [r.to_dict() for r in self.records],
        }


def aggregate(
    records: list[SeedRecord], expected: dict[str, int]
) -> dict[str, dict[str, ArmStats]]:
    """Group records into ``{family: {arm: ArmStats}}`` with every arm present."""
    families: dict[str, dict[str, ArmStats]] = {}
    for record in records:
        arms = families.setdefault(record.seed.family, {})
        stats = arms.setdefault(
            record.seed.arm,
            ArmStats(record.seed.family, record.seed.arm, expected.get(record.seed.arm, 0)),
        )
        stats.records.append(record)
    for family, arms in families.items():
        for arm in ARMS:
            arms.setdefault(arm, ArmStats(family, arm, expected.get(arm, 0)))
    return dict(sorted(families.items()))


# --------------------------------------------------------------------------------------
# Controls + decisions
# --------------------------------------------------------------------------------------


def read_controls(path: Path | None) -> dict[str, Any]:
    """Summarise ``natural_alt_controls.json`` tolerantly.

    Accepts ``all_correct`` (bool), ``status`` (OK/PASS), ``correct``/``total`` counts, or
    a ``results`` / ``controls`` list whose entries carry ``correct``/``ok``/``passed``
    booleans or a ``status``/``verdict`` string.

    Args:
        path: Controls report path, or None.

    Returns:
        ``{"path", "present", "correct", "total", "all_correct", "status"}`` where
        ``status`` is ``OK`` / ``FAIL`` / ``MISSING``.
    """
    summary: dict[str, Any] = {
        "path": str(path) if path else None,
        "present": False,
        "correct": None,
        "total": None,
        "all_correct": None,
        "status": "MISSING",
    }
    data = read_json(path) if path else None
    if data is None:
        return summary
    summary["present"] = True
    correct = total = None
    for key in ("results", "controls", "items"):
        items = data.get(key)
        if isinstance(items, list) and items:
            flags = []
            for item in items:
                if not isinstance(item, dict):
                    continue
                for flag_key in ("correct", "ok", "passed", "as_expected"):
                    if isinstance(item.get(flag_key), bool):
                        flags.append(item[flag_key])
                        break
                else:
                    status = str(item.get("status") or item.get("verdict") or "").upper()
                    flags.append(status in {"PASS", "OK", "CORRECT"})
            correct, total = sum(flags), len(flags)
            break
    if isinstance(data.get("correct"), int) and isinstance(data.get("total"), int):
        correct, total = data["correct"], data["total"]
    if isinstance(data.get("all_correct"), bool):
        all_correct = data["all_correct"]
    elif str(data.get("status", "")).upper() in {"OK", "PASS", "ALL_CORRECT"}:
        all_correct = True
    elif total is not None:
        all_correct = total > 0 and correct == total
    else:
        all_correct = False
    summary.update(
        {
            "correct": correct,
            "total": total,
            "all_correct": all_correct,
            "status": "OK" if all_correct else "FAIL",
        }
    )
    return summary


@dataclass
class FamilyDecision:
    """Pre-registered decision for one family."""

    family: str
    status: str
    reasons: list[str] = field(default_factory=list)
    k2_void: bool = False
    k2_suspect: bool = False
    caption_confound: bool = False

    def to_dict(self) -> dict[str, Any]:
        """Serialise."""
        return {
            "family": self.family,
            "status": self.status,
            "k2_void": self.k2_void,
            "k2_suspect": self.k2_suspect,
            "caption_confound": self.caption_confound,
            "reasons": list(self.reasons),
        }


def _rate_text(stats: ArmStats) -> str:
    return f"{stats.accepted}/{stats.n_gated}" + ("" if stats.complete else "*")


def decide_family(arms: dict[str, ArmStats], controls_ok: bool) -> FamilyDecision:
    """Apply the section 5 / 8 rules to one family.

    Args:
        arms: Stats per canonical arm.
        controls_ok: Whether the control battery read 100 % correct.

    Returns:
        The decision, with the reasons that produced it.
    """
    cause, wrong, none = arms["cause"], arms["wrong"], arms["nocause"]
    family = cause.family
    reasons = [f"CAUSE {_rate_text(cause)}, WRONG {_rate_text(wrong)}, NO-CAUSE {_rate_text(none)}"]
    complete = cause.complete and wrong.complete and none.complete
    if not complete:
        reasons.append("not all expected seeds gated (*)")
    if cause.n_gated == 0:
        return FamilyDecision(family, "PENDING", reasons + ["no CAUSE seed gated yet"])

    # The WRONG arm is a pure counterfactual impulse only when its caption is the CAUSE
    # caption; a differing caption is a confound every K2 / PROMOTE reason must carry.
    confound = bool(wrong.captions() and cause.captions() and wrong.captions() != cause.captions())
    confound_note = " [caption confound: WRONG caption differs from CAUSE]" if confound else ""
    wrong_ge_cause = wrong.rate is not None and cause.rate is not None and wrong.rate >= cause.rate
    k2 = cause.accepted > 0 and wrong_ge_cause
    # CAUSE 0/8 with WRONG > 0/4 is the strongest readout-blindness signature and must not
    # be read as a mechanism null (K1); it is flagged regardless of CAUSE acceptance.
    k2_suspect = wrong.accepted > 0 and wrong_ge_cause
    if k2:
        reasons.append(
            "K2: WRONG-CAUSE rate >= CAUSE rate; acceptance voided until resolved" + confound_note
        )
    elif k2_suspect:
        reasons.append(
            "K2_SUSPECT: WRONG-CAUSE accepts while CAUSE does not (readout may be blind to "
            "the outcome)" + confound_note
        )
    if not controls_ok:
        reasons.append("K0: controls not 100 % correct; no candidate may be judged")
        return FamilyDecision(family, "K0_BLOCKED", reasons, k2, k2_suspect, confound)
    if cause.accepted < PROMOTE_MIN_ACCEPTED:
        status = "NO_PROMOTE" if complete else "PENDING"
        reasons.append(f"CAUSE accepted {cause.accepted} < {PROMOTE_MIN_ACCEPTED}")
        return FamilyDecision(family, status, reasons, k2, k2_suspect, confound)
    if k2:
        return FamilyDecision(family, "K2_VOID", reasons, True, k2_suspect, confound)
    assert cause.rate is not None
    if none.rate is None or none.rate >= cause.rate:
        reasons.append("NO-CAUSE rate not strictly below CAUSE (cause channel adds nothing)")
        return FamilyDecision(family, "NO_PROMOTE" if complete else "PENDING", reasons)
    if wrong.rate is None:
        reasons.append("WRONG-CAUSE arm not gated yet")
        return FamilyDecision(family, "PENDING", reasons)
    reasons.append("CAUSE >= 2 with WRONG and NO-CAUSE strictly lower; controls OK" + confound_note)
    return FamilyDecision(
        family,
        "PROMOTE" if complete else "PROMOTE_PROVISIONAL",
        reasons,
        False,
        k2_suspect,
        confound,
    )


def decide_kills(
    families: dict[str, dict[str, ArmStats]],
    decisions: dict[str, FamilyDecision],
    controls: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """Evaluate K0-K3 over the whole run."""
    kills: dict[str, dict[str, Any]] = {}
    kills["K0"] = {
        "status": "TRIGGERED" if controls["status"] != "OK" else "NOT_TRIGGERED",
        "detail": f"controls {controls['status']}"
        + (
            f" ({controls['correct']}/{controls['total']})"
            if controls.get("total") is not None
            else ""
        ),
    }

    # K1 is a G3 (readout) rule -- spec section 8: '0/16 CAUSE candidates pass G3'.  The
    # full-stack ACCEPT count is reported next to it but does not decide the kill.
    k1_gated = sum(families[f]["cause"].n_gated for f in K1_FAMILIES if f in families)
    k1_g3 = sum(families[f]["cause"].gate_passed("G3") for f in K1_FAMILIES if f in families)
    k1_accepted = sum(families[f]["cause"].accepted for f in K1_FAMILIES if f in families)
    suspects = [f for f, d in decisions.items() if d.k2_suspect]
    if k1_g3 > 0:
        k1 = "NOT_TRIGGERED"
    elif k1_gated >= K1_CAUSE_TOTAL:
        k1 = "TRIGGERED"
    else:
        k1 = "PENDING"
    k1_detail = (
        f"CAUSE G3-pass {k1_g3}/{k1_gated} gated (full ACCEPT {k1_accepted}) on "
        f"{'+'.join(K1_FAMILIES)} (rule: 0/{K1_CAUSE_TOTAL} pass G3)"
    )
    k1_suspects = [f for f in suspects if f in K1_FAMILIES]
    if k1 == "TRIGGERED" and k1_suspects:
        k1_detail += (
            f"; K2_SUSPECT on {', '.join(k1_suspects)}: WRONG accepts while CAUSE does not, "
            "so resolve readout blindness before reading this as a mechanism null"
        )
    kills["K1"] = {"status": k1, "detail": k1_detail}

    voided = [f for f, d in decisions.items() if d.k2_void]
    confounded = [f for f, d in decisions.items() if d.caption_confound]
    evaluable = [f for f, a in families.items() if a["cause"].accepted > 0]
    if evaluable and len(voided) == len(evaluable):
        k2_status = "TRIGGERED_ALL"
    elif voided:
        k2_status = "TRIGGERED"
    elif suspects:
        k2_status = "SUSPECT"
    else:
        k2_status = "NOT_TRIGGERED"
    kills["K2"] = {
        "status": k2_status,
        "detail": f"voided families: {', '.join(voided) or 'none'}; suspect "
        f"(WRONG accepts, CAUSE does not): {', '.join(suspects) or 'none'}"
        + (f"; caption confound on {', '.join(confounded)}" if confounded else ""),
    }

    k3_rows = [
        (f, a["cause"].rate, a["nocause"].rate)
        for f, a in families.items()
        if a["cause"].rate is not None and a["nocause"].rate is not None
    ]
    if not k3_rows:
        k3 = "PENDING"
    elif all(c <= n for _, c, n in k3_rows):
        k3 = (
            "TRIGGERED"
            if all(
                families[f]["cause"].complete and families[f]["nocause"].complete
                for f, _, _ in k3_rows
            )
            else "PENDING"
        )
    else:
        k3 = "NOT_TRIGGERED"
    kills["K3"] = {
        "status": k3,
        "detail": "; ".join(f"{f}: CAUSE {c:.2f} vs NO-CAUSE {n:.2f}" for f, c, n in k3_rows)
        or "no family has both arms gated",
    }
    return kills


# --------------------------------------------------------------------------------------
# Provenance + output
# --------------------------------------------------------------------------------------


def source_commit(explicit: str | None) -> str | None:
    """Best-effort commit of the source tree (explicit arg > git > SOURCE_COMMIT file)."""
    if explicit:
        return explicit
    try:
        return subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        pass
    for name in ("SOURCE_COMMIT", "COMMIT"):
        marker = ROOT / name
        if marker.is_file() and marker.read_text().strip():
            return marker.read_text().strip().splitlines()[0]
    return None


def provenance(records: list[SeedRecord]) -> dict[str, Any]:
    """Histograms of the provenance fields across every seed."""

    def hist(key: str) -> dict[str, int]:
        return dict(Counter(r.field(key) for r in records if r.field(key)).most_common())

    freeze = Counter(r.gate.freeze_commit for r in records if r.gate and r.gate.freeze_commit)
    return {
        "goal_force_commit": hist("goal_force_commit"),
        "ckpt_sha256": hist("ckpt_sha256"),
        "torch_version": hist("torch_version"),
        "gpu_product": hist("gpu_product"),
        "gate_freeze_commit": dict(freeze.most_common()),
    }


def build_report(
    run_root: Path,
    controls_path: Path | None,
    expected: dict[str, int],
    families: Iterable[str] | None,
    commit: str | None,
) -> dict[str, Any]:
    """Assemble the full report dict."""
    records = load_records(run_root, families)
    stats = aggregate(records, expected)
    controls = read_controls(controls_path)
    controls_ok = controls["status"] == "OK"
    decisions = {f: decide_family(arms, controls_ok) for f, arms in stats.items()}
    kills = decide_kills(stats, decisions, controls)
    return {
        "run": run_root.name,
        "run_root": str(run_root),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_commit": source_commit(commit),
        "expected_seeds": dict(expected),
        "gate_order": list(GATE_ORDER),
        "controls": controls,
        "n_seed_dirs": len(records),
        "families": {
            f: {
                "arms": {a: s.to_dict() for a, s in arms.items()},
                "decision": decisions[f].to_dict(),
            }
            for f, arms in stats.items()
        },
        "kills": kills,
        "provenance": provenance(records),
    }


def _fmt_residuals(medians: dict[str, float]) -> str:
    if not medians:
        return "-"
    return ", ".join(f"{k.split('.', 1)[-1]}={v:g}" for k, v in list(medians.items())[:3])


def markdown_table(report: dict[str, Any]) -> str:
    """Render the report as Markdown tables."""
    lines = [
        f"### CCNF+ run `{report['run']}` — controls {report['controls']['status']}",
        "",
        "| family | arm | gated/expected | accepted | rate | G3 pass | bg judged | first failure | "
        "median G3 residuals | median min | GPU |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for family, entry in report["families"].items():
        for arm in ARMS:
            a = entry["arms"][arm]
            rate = "-" if a["rate"] is None else f"{a['rate']:.2f}"
            first = ", ".join(f"{g}:{n}" for g, n in a["first_failure_histogram"].items()) or "-"
            minutes = "-" if a["elapsed_median_s"] is None else f"{a['elapsed_median_s'] / 60:.1f}"
            gpus = ", ".join(a["gpu_products"]) or "-"
            bg = a.get("background_outside_fraction_median")
            bg_text = "-" if bg is None else f"{bg:.2f}" + (" (near-vacuous)" if bg < 0.10 else "")
            lines.append(
                f"| {family} | {ARM_LABELS[arm]} | {a['n_gated']}/{a['expected']} | "
                f"{a['accepted']} | {rate} | {a.get('g3_passed', '-')} | {bg_text} | {first} | "
                f"{_fmt_residuals(a['g3_residual_medians'])} | {minutes} | {gpus} |"
            )
    lines += ["", "| family | decision | reasons |", "|---|---|---|"]
    for family, entry in report["families"].items():
        d = entry["decision"]
        lines.append(f"| {family} | **{d['status']}** | {'; '.join(d['reasons'])} |")
    lines += ["", "| kill | status | detail |", "|---|---|---|"]
    for name, kill in report["kills"].items():
        lines.append(f"| {name} | {kill['status']} | {kill['detail']} |")
    return "\n".join(lines)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument(
        "--controls",
        type=Path,
        default=None,
        help="natural_alt_controls.json (K0); MISSING blocks every decision",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="report path (default outputs/analysis/natural_alt_<run>.json)",
    )
    parser.add_argument(
        "--expected", default="8,4,4", help="expected seeds for cause,wrong,nocause"
    )
    parser.add_argument("--families", nargs="*", default=None)
    parser.add_argument("--source-commit", default=None)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """CLI entry point."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    counts = [int(x) for x in args.expected.split(",")]
    expected = {canonical_arm(a) or a: n for a, n in zip(ARMS, counts)}
    report = build_report(args.run_root, args.controls, expected, args.families, args.source_commit)
    out = args.out or ROOT / "outputs" / "analysis" / f"natural_alt_{args.run_root.name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2))
    logger.info("wrote %s", out)
    print(markdown_table(report))


if __name__ == "__main__":
    main()
