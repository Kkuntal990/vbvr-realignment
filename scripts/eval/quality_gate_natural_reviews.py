"""Natural gate, review analysis (reads labels only, never scores).

Protocol: ``docs/analysis/quality-gate-natural-2026-11-30.md`` (Amendments 1-2).

- Hidden-control accuracy per stream and per batch, on controls the key kept (A2.1); a batch
  with any miss is listed for re-review by a fresh agent of the same stream (A1.5).
- Pairwise Cohen's kappa (answer-only solved vs not) per domain for every stream pair, and the
  cross-family kappa: Claude-pair vs Codex-pair verdict on packets where each pair agrees.
- Consensus per model packet (A1.4): ``unjudgeable`` abstains; solved / not solved by strict
  majority of non-abstaining votes with at least 3 votes and at least one per family;
  otherwise the packet goes to the adjudication queue (anonymised votes and notes).
- 4-way outcome consensus (most common, ties to the less favourable outcome) and strict
  success (``correct`` with process != ``violation``).
- Test-retest: Krippendorff's alpha (nominal, solved vs not) over runs 1-3 per family, with
  run 1 = stream A (Claude) or C (Codex) on the source packet.

Writes ``<review>/analysis/reviews.json`` and ``<review>/analysis/adjudication-queue.json``.
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

FAMILY = {"A": "claude", "B": "claude", "C": "codex", "D": "codex"}
ORD = {"incorrect": 0, "partial": 1, "correct": 2}


def load_stream(labels: Path, prefix: str) -> tuple[dict[str, dict], dict[str, str]]:
    """packet id -> label, and packet id -> batch name, for files ``<prefix>-<k>.jsonl``."""
    out, batch = {}, {}
    for f in sorted(labels.glob(f"{prefix}-*.jsonl")):
        for line in f.read_text().splitlines():
            if line.strip():
                x = json.loads(line)
                out[x["packet_id"]] = x
                batch[x["packet_id"]] = f.stem
    return out, batch


def solved(label: dict | None) -> bool | None:
    if not label or label.get("outcome") == "unjudgeable":
        return None
    return label["outcome"] == "correct"


def kappa(pairs: list[tuple[bool, bool]]) -> float | None:
    n = len(pairs)
    if n == 0:
        return None
    po = sum(a == b for a, b in pairs) / n
    pa = sum(a for a, _ in pairs) / n
    pb = sum(b for _, b in pairs) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return None if pe == 1 else (po - pe) / (1 - pe)


def alpha_nominal(units: list[list[bool]]) -> float | None:
    """Krippendorff's alpha, nominal, for units with >= 2 values each."""
    units = [u for u in units if len(u) >= 2]
    if not units:
        return None
    n_c = Counter()
    d_o = 0.0
    n = 0
    for u in units:
        m = len(u)
        c = Counter(u)
        n += m
        for v, k in c.items():
            n_c[v] += k
        d_o += sum(c[a] * c[b] for a in c for b in c if a != b) / (m - 1)
    d_e = sum(n_c[a] * n_c[b] for a in n_c for b in n_c if a != b) / (n - 1)
    return None if d_e == 0 else 1 - d_o / d_e


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--review", type=Path, required=True)
    p.add_argument("--control-key", type=Path, required=True)
    p.add_argument("--seed", type=int, default=20261130)
    args = p.parse_args()
    labels_dir = args.review / "labels"
    mapping = json.loads((args.review / "mapping.json").read_text())
    key = json.loads(args.control_key.read_text())
    streams, batches = {}, {}
    for s in FAMILY:
        streams[s], batches[s] = load_stream(labels_dir, s)
    report: dict = {"streams": {s: len(v) for s, v in streams.items()}}

    # 1. hidden controls
    ctrl, rereview = {}, defaultdict(list)
    for s, lab in streams.items():
        hits = total = 0
        for pid, k in key.items():
            if not k.get("keep") or pid not in lab:
                continue
            out = lab[pid]["outcome"]
            hit = (
                out == "correct"
                if k["expected"] == "correct"
                else out not in ("correct", "unjudgeable")
            )
            total += 1
            hits += hit
            if not hit:
                rereview[batches[s][pid]].append(pid)
        ctrl[s] = {"hits": hits, "total": total, "rate": round(hits / total, 3) if total else None}
    report["controls"] = ctrl
    report["rereview_batches"] = {b: len(v) for b, v in sorted(rereview.items())}

    # model packets (not controls, not retest copies)
    model = [
        pid
        for pid, m in mapping.items()
        if not m["configuration"].startswith("control:") and "retest_of" not in m
    ]
    domains = sorted({mapping[p]["domain"] for p in model})

    # 2. pairwise and cross-family kappa
    pair_k = {}
    names = list(FAMILY)
    for d in domains:
        ids = [p for p in model if mapping[p]["domain"] == d]
        for i, a in enumerate(names):
            for b in names[i + 1 :]:
                pairs = [(solved(streams[a].get(p)), solved(streams[b].get(p))) for p in ids]
                pairs = [(x, y) for x, y in pairs if x is not None and y is not None]
                pair_k[f"{d}:{a}{b}"] = {
                    "n": len(pairs),
                    "kappa": None if kappa(pairs) is None else round(kappa(pairs), 3),
                    "raw": round(sum(x == y for x, y in pairs) / len(pairs), 3) if pairs else None,
                }
        cross = []
        for p in ids:
            ab = [solved(streams[s].get(p)) for s in "AB"]
            cd = [solved(streams[s].get(p)) for s in "CD"]
            if None in ab or None in cd or ab[0] != ab[1] or cd[0] != cd[1]:
                continue
            cross.append((ab[0], cd[0]))
        pair_k[f"{d}:claude-vs-codex"] = {
            "n": len(cross),
            "kappa": None if kappa(cross) is None else round(kappa(cross), 3),
            "raw": round(sum(x == y for x, y in cross) / len(cross), 3) if cross else None,
        }
    report["kappa"] = pair_k

    # 3. consensus
    consensus, queue = {}, []
    rng = random.Random(args.seed)
    for p in model:
        votes = {s: solved(streams[s].get(p)) for s in FAMILY}
        cast = {s: v for s, v in votes.items() if v is not None}
        fams = {FAMILY[s] for s in cast}
        yes = sum(cast.values())
        no = len(cast) - yes
        decided = None
        if len(cast) >= 3 and fams == {"claude", "codex"} and yes != no:
            decided = yes > no
        outs = [streams[s][p]["outcome"] for s in FAMILY if p in streams[s]]
        outs = [o for o in outs if o != "unjudgeable"]
        c = Counter(outs)
        top = max(c.values()) if c else 0
        outcome4 = min((o for o in c if c[o] == top), key=lambda o: ORD[o]) if c else "unjudgeable"
        strict_votes = [
            streams[s][p]["outcome"] == "correct" and streams[s][p]["process"] != "violation"
            for s in cast
        ]
        # strict success: solved, and a strict majority of the cast votes also keep the rules
        strict = None if decided is None else bool(decided and 2 * sum(strict_votes) > len(cast))
        consensus[p] = {
            "solved": decided,
            "outcome4": outcome4,
            "strict": strict,
            "votes": len(cast),
        }
        if decided is None:
            items = [
                {k: streams[s][p].get(k) for k in ("outcome", "process", "confidence", "note")}
                for s in FAMILY
                if p in streams[s]
            ]
            rng.shuffle(items)  # anonymise stream identity
            queue.append({"packet_id": p, "verdicts": items})
    report["consensus_counts"] = {
        d: dict(
            Counter(
                "adjudicate"
                if consensus[p]["solved"] is None
                else ("solved" if consensus[p]["solved"] else "not_solved")
                for p in model
                if mapping[p]["domain"] == d
            )
        )
        for d in domains
    }

    # 4. test-retest (alpha over runs 1-3 per family)
    retest = {}
    for fam, first, prefixes in (("claude", "A", ("RA2", "RA3")), ("codex", "C", ("RC2", "RC3"))):
        runs = [load_stream(labels_dir, pre)[0] for pre in prefixes]
        units = defaultdict(list)
        for pid, m in mapping.items():
            if "retest_of" not in m:
                continue
            src = m["retest_of"]
            run = m["retest_run"]
            lab = runs[0 if run == 2 else 1].get(pid)
            v = solved(lab)
            if v is not None:
                units[src].append(v)
        for src in list(units):
            v = solved(streams[first].get(src))
            if v is not None:
                units[src].append(v)
        a = alpha_nominal(list(units.values()))
        retest[fam] = {"units": len(units), "alpha": None if a is None else round(a, 3)}
    report["test_retest"] = retest

    out = args.review / "analysis"
    out.mkdir(exist_ok=True)
    (out / "reviews.json").write_text(
        json.dumps({**report, "consensus": consensus, "rereview": rereview}, indent=1)
    )
    (out / "adjudication-queue.json").write_text(json.dumps(queue, indent=1))
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
