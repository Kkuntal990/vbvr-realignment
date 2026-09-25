#!/usr/bin/env python3
"""Deterministic best-of-5 selection, reviewer ingestion and the selection manifest (§7).

Three modes:

* **deterministic** (default) — for every sample with gate files: drop candidates with any
  hard-gate FAIL. 0 survivors → ``status: none`` (queued for a re-render, with each domain's
  failed gates), or ``status: not_rendered`` when every gate file has verdict
  ``not_rendered`` (plan needs a plugin / sample blocked: nothing to re-render with fixes);
  1 survivor → ``status: selected`` with ``reviewer: "not needed"``; ≥ 2 →
  ``status: review`` with a pre-ranking by soft metrics. A sample whose five gate files are
  not all present is ``incomplete`` unless ``--allow-partial``. A real-v2 survivor whose
  gate record carries ``unexpected_pass`` (a measured pass further from its prediction than
  the noise column, SPEC §4.1) stays a survivor but ranks after every clean pass.
* ``--apply-review`` — ingest ``bench500-blender-reviewer`` JSON (``review/<F>/<S>/review.json``
  by default) into ``selection/<F>/<S>.json``. The reviewer can pick among gate survivors or
  veto them all; it can never select a candidate the gates rejected.
* ``--manifest`` — ``selection/manifest.json`` over every sample (bench listing and/or output
  dirs), with counts by status. Both other modes rebuild it unless ``--no-manifest``.

Example:
    python scripts/bench500/select_best.py --root outputs/bench500-blender
    python scripts/bench500/select_best.py --root outputs/bench500-blender --apply-review
    python scripts/bench500/select_best.py --root outputs/bench500-blender --manifest \
        --bench outputs/bench500/vbvr-bench
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import re
import sys
import time
from pathlib import Path
from typing import Any, Sequence

logger = logging.getLogger(__name__)

SCHEMA = "bench500-selection/v1"
MANIFEST_SCHEMA = "bench500-selection-manifest/v1"
REVIEWER = "bench500-blender-reviewer"
EXPECTED_DOMAINS = 5
NOT_RENDERED = "not_rendered"  # gate verdict for a plan the engine does not render
DEFAULT_BENCH = Path(__file__).resolve().parents[2] / "outputs" / "bench500" / "vbvr-bench"
SPLITS = ("In-Domain_50", "Out-of-Domain_50")
SAMPLE_RE = re.compile(r"^\d{5}$")
FAMILY_RE = re.compile(r"^([A-Z]+)-(\d+)$")

# Soft metrics used for the pre-ranking: (key, mode, target). Lower flatness reads less like a
# diagram; more ground texture and dressing read more like a place; saturation is scored by
# distance from a photographic p90 rather than maximised (pure diagram colours sit near 1.0).
SOFT_RANKING: tuple[tuple[str, str, float], ...] = (
    ("flatness", "asc", 0.0),
    ("ground_texture_energy", "desc", 0.0),
    ("saturation_p90", "target", 0.55),
    ("dressing_count", "desc", 0.0),
)


def family_key(family: str) -> tuple[str, int, str]:
    """Natural sort key for family ids (``G-2`` before ``G-12``)."""
    m = FAMILY_RE.match(family)
    return (m.group(1), int(m.group(2)), family) if m else (family, 0, family)


def load_json(path: Path) -> dict[str, Any] | None:
    """Read JSON or return None."""
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def write_json(path: Path, payload: dict[str, Any]) -> None:
    """Atomically write JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2))
    tmp.replace(path)


def load_gates(root: Path, family: str, sample: str) -> dict[int, dict[str, Any]]:
    """Gate records of one sample keyed by domain index."""
    out: dict[int, dict[str, Any]] = {}
    for path in sorted((root / "gates" / family / sample).glob("*.json")):
        if not path.stem.isdigit():
            continue
        rec = load_json(path)
        if rec is not None:
            out[int(path.stem)] = rec
    return out


def gated_samples(root: Path) -> list[tuple[str, str]]:
    """Every ``(family, sample)`` with a gates directory."""
    pairs = []
    for fam_dir in (root / "gates").glob("*"):
        for s_dir in fam_dir.glob("*"):
            if s_dir.is_dir() and SAMPLE_RE.match(s_dir.name):
                pairs.append((fam_dir.name, s_dir.name))
    return sorted(pairs, key=lambda p: (family_key(p[0]), p[1]))


def gate_margin(gate: dict[str, Any]) -> float | None:
    """Smallest normalised slack across the measured hard gates (1 = far inside, 0 = on it).

    A v3 record splits its marks into an answer gate and an appearance report; selection ranks
    on BOTH (GATE-ADAPTATION §5.1: the report "measures and ranks but never rejects"), so the
    appearance block is merged in here even though it can never change a verdict.

    Args:
        gate: A ``bench500-gate/v1``, ``/v2`` or ``/v3`` record.

    Returns:
        The minimum slack, or None when nothing was measured.
    """
    hard = {**(gate.get("hard") or {}), **(gate.get("appearance") or {})}
    slacks = []
    for name in (
        "placement",
        "presence",
        "silhouette",
        "embodiment",
        "identity",
        "colour",
        "colour_decorative",
        "visibility",
        "stability",
    ):
        g = hard.get(name) or {}
        v, t = g.get("value"), g.get("threshold")
        if g.get("status") == "SKIP" or not isinstance(v, (int, float)):
            continue
        if not isinstance(t, (int, float)):
            continue
        if g.get("op") == ">=":
            slacks.append((v - t) / (1.0 - t) if t < 1.0 else 0.0)
        elif t > 0:
            slacks.append(1.0 - v / t)
    return round(min(slacks), 4) if slacks else None


def unexpected_count(candidate: dict[str, Any]) -> int:
    """How many gates of a candidate passed for a reason the plan did not design.

    ``gate_render`` (real-v2) lists them in ``unexpected_pass``; a v1 record has none.
    """
    flagged = candidate.get("unexpected_pass")
    return len(flagged) if isinstance(flagged, (list, tuple)) else 0


def rank_candidates(candidates: Sequence[dict[str, Any]]) -> list[int]:
    """Deterministic pre-ranking of gate survivors by soft metrics.

    Each soft metric ranks the survivors (ties share the mean rank, a missing value ranks
    last); candidates are ordered by mean rank, then by larger gate margin, then by index.
    Survivors carrying ``unexpected_pass`` (SPEC §4.1: a pass further from its predicted
    value than the noise column -- a hidden model whose footprint is fine, a body lit by
    something the plan does not know about) sort after every clean survivor, fewest flags
    first, and are never selected first.

    Args:
        candidates: Records with ``index``, ``verdict`` (or ``eligible``), ``soft``,
            optional ``margin`` and optional ``unexpected_pass`` (list of gate names).

    Returns:
        Survivor indices, best first.
    """
    elig = [c for c in candidates if c.get("eligible", c.get("verdict") == "PASS") and "index" in c]
    if not elig:
        return []
    n = len(elig)
    total = {c["index"]: 0.0 for c in elig}
    used = 0
    for key, mode, target in SOFT_RANKING:
        known = [
            (c["index"], float(c["soft"][key]))
            for c in elig
            if isinstance((c.get("soft") or {}).get(key), (int, float))
        ]
        if len(known) < 2:
            continue
        used += 1

        def score(v: float, mode: str = mode, target: float = target) -> float:
            return v if mode == "asc" else -v if mode == "desc" else abs(v - target)

        ordered = sorted(known, key=lambda iv: (score(iv[1]), iv[0]))
        ranks: dict[int, float] = {}
        i = 0
        while i < len(ordered):
            j = i
            while j + 1 < len(ordered) and score(ordered[j + 1][1]) == score(ordered[i][1]):
                j += 1
            for k in range(i, j + 1):
                ranks[ordered[k][0]] = (i + j) / 2.0 + 1.0
            i = j + 1
        for c in elig:
            total[c["index"]] += ranks.get(c["index"], float(n))
    margins = {c["index"]: c.get("margin") for c in elig}
    unexpected = {c["index"]: unexpected_count(c) for c in elig}
    return sorted(
        total,
        key=lambda i: (
            unexpected[i],
            total[i] / max(1, used),
            -(margins[i] if isinstance(margins[i], (int, float)) else -1.0),
            i,
        ),
    )


def candidate_summary(root: Path, index: int, gate: dict[str, Any]) -> dict[str, Any]:
    """Compact per-candidate record for a selection file."""
    video = gate.get("video")
    return {
        "index": index,
        "domain_key": gate.get("domain_key"),
        "verdict": gate.get("verdict"),
        "failed": gate.get("failed", []),
        "not_rendered": (gate.get("not_rendered") or {}).get("reason") or "not rendered"
        if gate.get("verdict") == NOT_RENDERED
        else None,
        "summary": gate.get("summary"),
        "soft": {k: v for k, v in (gate.get("soft") or {}).items() if k != "frames_measured"},
        "margin": gate_margin(gate),
        "unexpected_pass": list(gate.get("unexpected_pass") or []),
        "video": rel(video, root),
        "gate": rel(
            root / "gates" / str(gate.get("family")) / str(gate.get("sample")) / f"{index}.json",
            root,
        ),
    }


def rel(path: Path | str | None, root: Path) -> str | None:
    """Path relative to ``root`` when inside it."""
    if path is None:
        return None
    p = Path(path)
    try:
        return str(p.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(p)


def deterministic(
    root: Path,
    family: str,
    sample: str,
    expect: int = EXPECTED_DOMAINS,
    allow_partial: bool = False,
) -> dict[str, Any]:
    """Deterministic selection stage for one sample; writes ``selection/<F>/<S>.json``.

    Args:
        root: Output root.
        family: Family id.
        sample: Sample id.
        expect: Domains per sample.
        allow_partial: Treat missing gate files as rejected candidates instead of waiting.

    Returns:
        The selection record.
    """
    gates = load_gates(root, family, sample)
    cands = [candidate_summary(root, d, g) for d, g in sorted(gates.items())]
    survivors = [c["index"] for c in cands if c["verdict"] == "PASS"]
    missing = [d for d in range(expect) if d not in gates]
    ranking = rank_candidates(cands)
    rec: dict[str, Any] = {
        "schema": SCHEMA,
        "family": family,
        "sample": sample,
        "status": None,
        "selected": None,
        "reviewer": None,
        "decided_by": None,
        "survivors": survivors,
        "pre_ranking": ranking,
        "expected_domains": expect,
        "gated_domains": sorted(gates),
        "missing_domains": missing,
        "candidates": cands,
        "rerender": None,
        "review": None,
        "flags": [],
        "sheet": f"review/{family}/{sample}/sheet.jpg",
        "candidates_file": f"review/{family}/{sample}/candidates.json",
        "updated": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    by_index = {c["index"]: c for c in cands}
    if missing and not allow_partial:
        rec["status"] = "incomplete"
    elif not survivors and cands and all(c["verdict"] == NOT_RENDERED for c in cands):
        rec["status"] = NOT_RENDERED
        rec["decided_by"] = "deterministic"
        rec["not_rendered"] = {str(c["index"]): c["not_rendered"] for c in cands}
    elif not survivors:
        rec["status"] = "none"
        rec["decided_by"] = "deterministic"
        rec["rerender"] = {
            "reason": "no candidate passed every hard gate",
            "failed_gates": {
                str(c["index"]): c["failed"] for c in cands if c["verdict"] != NOT_RENDERED
            },
            "not_rendered": {
                str(c["index"]): c["not_rendered"] for c in cands if c["verdict"] == NOT_RENDERED
            },
            "missing_domains": missing,
        }
    elif len(survivors) == 1:
        rec["status"] = "selected"
        rec["reviewer"] = "not needed"
        rec["decided_by"] = "deterministic"
        rec["selected"] = pick(by_index[survivors[0]])
    else:
        rec["status"] = "review"
        rec["reviewer"] = "pending"

    sel_path = root / "selection" / family / f"{sample}.json"
    prior = load_json(sel_path)
    if (
        prior
        and prior.get("decided_by") == "reviewer"
        and prior.get("review")
        and rec["status"] != "incomplete"
    ):
        # A reviewer decision survives a deterministic re-run only while the survivor set it
        # judged is unchanged; otherwise it is discarded and the sample is re-queued.
        if prior.get("survivors") == survivors:
            keep = ("status", "selected", "reviewer", "decided_by", "review", "flags", "rerender")
            for key in keep:
                rec[key] = prior.get(key)
        else:
            rec["flags"].append("stale_review_discarded")
    write_json(sel_path, rec)
    return rec


def pick(candidate: dict[str, Any]) -> dict[str, Any]:
    """The ``selected`` block for a chosen candidate."""
    return {
        "index": candidate["index"],
        "domain_key": candidate.get("domain_key"),
        "video": candidate.get("video"),
        "gate": candidate.get("gate"),
    }


def parse_review_text(text: str) -> dict[str, Any]:
    """Parse reviewer output, tolerating code fences or prose around one JSON object.

    Args:
        text: Raw reviewer output.

    Returns:
        The parsed object.

    Raises:
        ValueError: When no JSON object can be found.
    """
    text = text.strip()
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    while start != -1:
        depth = 0
        in_str = False
        esc = False
        for i in range(start, len(text)):
            ch = text[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        obj = json.loads(text[start : i + 1])
                    except json.JSONDecodeError:
                        break
                    if isinstance(obj, dict):
                        return obj
                    break
        start = text.find("{", start + 1)
    raise ValueError("no JSON object in reviewer output")


def _as_index(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        m = re.search(r"-?\d+", value)
        return int(m.group()) if m else None
    return None


def apply_review(
    root: Path,
    review_path: Path,
    family: str | None = None,
    sample: str | None = None,
    expect: int = EXPECTED_DOMAINS,
) -> dict[str, Any]:
    """Merge one reviewer verdict into ``selection/<F>/<S>.json``.

    Args:
        root: Output root.
        review_path: Reviewer JSON (``review/<F>/<S>/review.json`` layout gives F and S).
        family: Family override.
        sample: Sample override.
        expect: Domains per sample.

    Returns:
        The updated selection record (``review_error`` set when the review was rejected).
    """
    raw_text = review_path.read_text()
    try:
        review = parse_review_text(raw_text)
    except ValueError as exc:
        review = {}
        parse_error = str(exc)
    else:
        parse_error = None
    family = family or review.get("family") or review_path.parent.parent.name
    sample = sample or review.get("sample") or review_path.parent.name
    rec = deterministic(root, family, sample, expect, allow_partial=True)
    rec["flags"] = []  # flags describe the review being applied, not earlier ones
    survivors = rec["survivors"]
    by_index = {c["index"]: c for c in rec["candidates"]}
    error = parse_error
    best = _as_index(review.get("best")) if not error else None
    if not error and review.get("best") is not None and best not in survivors:
        error = f"best={review.get('best')!r} is not a gate survivor {survivors}"
    if error:
        rec["review_error"] = error
        rec["flags"] = sorted(set(rec["flags"]) | {"review_invalid"})
        write_json(root / "selection" / family / f"{sample}.json", rec)
        return rec

    acceptable = [
        i for i in (_as_index(x) for x in review.get("acceptable") or []) if i in survivors
    ]
    dropped = [x for x in review.get("acceptable") or [] if _as_index(x) not in survivors]
    if best is not None and best not in acceptable:
        acceptable.insert(0, best)
    ranking = [i for i in (_as_index(x) for x in review.get("ranking") or []) if i in survivors]
    ranking = list(dict.fromkeys(ranking))
    ranking += [i for i in rec["pre_ranking"] if i not in ranking]
    confidence = review.get("confidence")
    flags = set(rec["flags"])
    if isinstance(confidence, str) and confidence.strip().lower() == "low":
        flags.add("low_confidence")
    if isinstance(confidence, (int, float)) and confidence < 0.5:
        flags.add("low_confidence")
    if review.get("gate_disagreements"):
        flags.add("gate_disagreement")
    if dropped:
        flags.add("review_named_rejected_candidates")
    if best is not None and ranking and ranking[0] != best:
        flags.add("ranking_disagrees_with_best")

    rec["review"] = {
        "file": rel(review_path, root),
        "sha256": hashlib.sha256(raw_text.encode()).hexdigest(),
        "best": best,
        "acceptable": acceptable,
        "ranking": ranking,
        "confidence": confidence,
        "per_candidate": review.get("per_candidate", {}),
        "gate_disagreements": review.get("gate_disagreements", []),
        "family_note": review.get("family_note"),
        "ignored_acceptable": dropped,
    }
    rec["reviewer"] = REVIEWER
    rec["decided_by"] = "reviewer"
    if best is None:
        rec["status"] = "none"
        rec["selected"] = None
        rec["rerender"] = {
            "reason": "reviewer rejected every gate survivor",
            "failed_gates": {
                str(c["index"]): c["failed"]
                for c in rec["candidates"]
                if c["verdict"] != NOT_RENDERED
            },
            "reviewer_notes": review.get("per_candidate", {}),
        }
    else:
        rec["status"] = "selected"
        rec["selected"] = pick(by_index[best])
        rec["rerender"] = None
    rec["flags"] = sorted(flags)
    rec.pop("review_error", None)
    write_json(root / "selection" / family / f"{sample}.json", rec)
    return rec


def bench_samples(bench: Path) -> list[tuple[str, str, str]]:
    """``(family, sample, split)`` for every sample directory in a bench mirror."""
    out = []
    for split in SPLITS:
        for gen in (bench / split).glob("*_data-generator"):
            fam = gen.name.split("_", 1)[0]
            for s_dir in gen.iterdir():
                if s_dir.is_dir() and SAMPLE_RE.match(s_dir.name):
                    out.append((fam, s_dir.name, split))
    return out


def build_manifest(root: Path, bench: Path | None = None) -> dict[str, Any]:
    """Write ``selection/manifest.json`` covering every known sample.

    Samples are the union of the bench listing (when given) and anything under ``state``,
    ``plans``, ``renders``, ``gates`` and ``selection``; a sample with no selection file is
    ``pending``.

    Args:
        root: Output root.
        bench: Bench mirror root or None.

    Returns:
        The manifest.
    """
    splits: dict[tuple[str, str], str | None] = {}
    if bench is not None and bench.exists():
        for fam, sample, split in bench_samples(bench):
            splits[(fam, sample)] = split
    for sub in ("state", "plans", "renders", "gates", "review"):
        for fam_dir in (root / sub).glob("*"):
            if not fam_dir.is_dir():
                continue
            for s_dir in fam_dir.iterdir():
                if s_dir.is_dir() and SAMPLE_RE.match(s_dir.name):
                    splits.setdefault((fam_dir.name, s_dir.name), None)
    for path in (root / "selection").glob("*/*.json"):
        if SAMPLE_RE.match(path.stem):
            splits.setdefault((path.parent.name, path.stem), None)

    entries = []
    counts: dict[str, int] = {}
    by_decider: dict[str, int] = {}
    by_domain: dict[str, int] = {}
    flag_counts: dict[str, int] = {}
    for fam, sample in sorted(splits, key=lambda p: (family_key(p[0]), p[1])):
        sel = load_json(root / "selection" / fam / f"{sample}.json")
        status = sel.get("status") if sel else "pending"
        if splits[(fam, sample)] is None:
            state = load_json(root / "state" / fam / sample / "state.json")
            splits[(fam, sample)] = (state or {}).get("split")
        chosen = (sel or {}).get("selected") or {}
        entry = {
            "family": fam,
            "sample": sample,
            "split": splits[(fam, sample)],
            "status": status,
            "selected_index": chosen.get("index"),
            "domain_key": chosen.get("domain_key"),
            "video": chosen.get("video"),
            "reviewer": (sel or {}).get("reviewer"),
            "decided_by": (sel or {}).get("decided_by"),
            "confidence": ((sel or {}).get("review") or {}).get("confidence"),
            "survivors": len((sel or {}).get("survivors") or []),
            "flags": (sel or {}).get("flags", []),
        }
        entries.append(entry)
        counts[status] = counts.get(status, 0) + 1
        if entry["decided_by"]:
            by_decider[entry["decided_by"]] = by_decider.get(entry["decided_by"], 0) + 1
        if entry["selected_index"] is not None:
            key = str(entry["selected_index"])
            by_domain[key] = by_domain.get(key, 0) + 1
        for flag in entry["flags"]:
            flag_counts[flag] = flag_counts.get(flag, 0) + 1
    manifest = {
        "schema": MANIFEST_SCHEMA,
        "root": str(root),
        "bench": str(bench) if bench is not None else None,
        "samples": len(entries),
        "families": len({e["family"] for e in entries}),
        "counts_by_status": dict(sorted(counts.items())),
        "counts_by_decider": dict(sorted(by_decider.items())),
        "selected_by_domain_index": dict(sorted(by_domain.items())),
        "flags": dict(sorted(flag_counts.items())),
        "entries": entries,
        "updated": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    write_json(root / "selection" / "manifest.json", manifest)
    return manifest


def reseeded_samples(units_file: Path | None) -> dict[tuple[str, str], int]:
    """Samples that carry extra domains, mapped to how many they carry.

    The 2026-09-15 re-seed added domains 5..7 to 44 family CARDS but only rendered them for
    the 109 SAMPLES that had no acceptable candidate.  Expecting eight domains per family
    therefore marks the other 111 samples of those families incomplete and throws away
    selections that were already good -- expect has to be per sample, not per family.

    Args:
        units_file: A bench500 units file whose render units name the extra domains.

    Returns:
        ``{(family, sample): highest domain index + 1}`` for every sample in that file.
    """
    if units_file is None:
        return {}
    try:
        units = json.loads(units_file.read_text())["render"]["units"]
    except Exception:
        logger.warning("could not read extra-domain units from %s", units_file)
        return {}
    out: dict[tuple[str, str], int] = {}
    for u in units:
        key = (u["family"], u["sample"])
        out[key] = max(out.get(key, 0), int(u["domain_index"]) + 1)
    return out


def expect_for(extra: dict[tuple[str, str], int], family: str, sample: str, default: int) -> int:
    """Domains this sample is expected to have.

    Args:
        extra: Output of :func:`reseeded_samples`.
        family: Family id.
        sample: Sample id.
        default: Value of ``--expect``.

    Returns:
        ``default`` unless this sample was re-seeded with higher domain indices.
    """
    return max(default, extra.get((family, sample), 0))


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point.

    Args:
        argv: Arguments.

    Returns:
        0 on success, 1 when any review was rejected.
    """
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--family")
    ap.add_argument("--sample")
    ap.add_argument("--expect", type=int, default=EXPECTED_DOMAINS)
    ap.add_argument(
        "--extra-domain-units",
        type=Path,
        default=None,
        help="units file naming the samples that carry domains past --expect "
        "(the 2026-09-15 re-seed rendered 5..7 for 109 samples only)",
    )
    ap.add_argument("--allow-partial", action="store_true")
    ap.add_argument(
        "--apply-review",
        nargs="*",
        type=Path,
        default=None,
        help="reviewer JSON files or directories (default: every review/<F>/<S>/review.json)",
    )
    ap.add_argument("--manifest", action="store_true", help="only rebuild the manifest")
    ap.add_argument("--no-manifest", action="store_true")
    ap.add_argument(
        "--bench",
        type=Path,
        default=DEFAULT_BENCH if DEFAULT_BENCH.exists() else None,
        help="bench mirror listing every sample the manifest must cover",
    )
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    extra_domains = reseeded_samples(args.extra_domain_units)
    if extra_domains:
        logger.info("%d sample(s) carry extra domains", len(extra_domains))
    code = 0
    if args.manifest:
        pass
    elif args.apply_review is not None:
        paths: list[Path] = []
        targets = args.apply_review or [args.root / "review"]
        for t in targets:
            paths.extend(sorted(t.glob("*/*/review.json")) if t.is_dir() else [t])
        for path in paths:
            fam_hint, sample_hint = path.parent.parent.name, path.parent.name
            rec = apply_review(
                args.root,
                path,
                expect=expect_for(extra_domains, fam_hint, sample_hint, args.expect),
            )
            if rec.get("review_error"):
                logger.error("%s: review rejected: %s", path, rec["review_error"])
                code = 1
            else:
                logger.info(
                    "%s/%s: %s %s",
                    rec["family"],
                    rec["sample"],
                    rec["status"],
                    (rec.get("selected") or {}).get("index"),
                )
    else:
        pairs = gated_samples(args.root)
        if args.family:
            pairs = [p for p in pairs if p[0] == args.family]
        if args.sample:
            pairs = [p for p in pairs if p[1] == args.sample]
        for fam, sample in pairs:
            rec = deterministic(
                args.root,
                fam,
                sample,
                expect_for(extra_domains, fam, sample, args.expect),
                args.allow_partial,
            )
            logger.info(
                "%s/%s: %s survivors=%s pre-ranking=%s",
                fam,
                sample,
                rec["status"],
                rec["survivors"],
                rec["pre_ranking"],
            )
    if not args.no_manifest:
        m = build_manifest(args.root, args.bench)
        logger.info("manifest: %d samples, %s", m["samples"], m["counts_by_status"])
    return code


if __name__ == "__main__":
    sys.exit(main())
