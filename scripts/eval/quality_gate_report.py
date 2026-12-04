"""Quality gate, report: pipeline checks and scorer-vs-blind-review agreement.

Implements the metrics pre-registered in ``docs/analysis/quality-gate-2026-11-27.md``.
Inputs (all under ``--gate``):

- ``scores*/scores.jsonl``       rows from ``quality_gate_score.py`` (backend x control x item),
- ``review/mapping.json``        packet id -> configuration / record / family,
- ``review/labels/{A,B}-*.jsonl`` blind reviewer labels,
- ``review/adjudication.jsonl``  optional third blind pass for A/B disagreements,
- ``anchor/a14b-vbvr-100k_vbvr_results.json`` optional earlier per-item v1 scores.

Writes ``report.json`` and prints a readable summary. Pure stdlib.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

EVALKIT = Path("/mnt/win2/kkokate/svcl-projects/VBVR-EvalKit-natural")
TAU = 0.5
ORD = {"incorrect": 0, "partial": 1, "correct": 2}


def pro_tasks() -> set[str]:
    sys.path.insert(0, str(EVALKIT))
    from vbvr_bench.evaluators import PRO_EVAL_TASKS  # noqa: PLC0415

    return {t.split("_", 1)[0] for t in PRO_EVAL_TASKS}


def success(label: dict) -> bool | None:
    if label["outcome"] == "unjudgeable":
        return None
    return label["outcome"] == "correct" and label["process"] != "violation"


def kappa(pairs: list[tuple[bool, bool]]) -> float | None:
    n = len(pairs)
    if n == 0:
        return None
    po = sum(a == b for a, b in pairs) / n
    pa = sum(a for a, _ in pairs) / n
    pb = sum(b for _, b in pairs) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return None if pe == 1 else (po - pe) / (1 - pe)


def auc(pos: list[float], neg: list[float]) -> float | None:
    if not pos or not neg:
        return None
    wins = sum((p > q) + 0.5 * (p == q) for p in pos for q in neg)
    return wins / (len(pos) * len(neg))


def ranks(xs: list[float]) -> list[float]:
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(x: list[float], y: list[float]) -> float | None:
    if len(x) < 3:
        return None
    rx, ry = ranks(x), ranks(y)
    mx, my = mean(rx), mean(ry)
    sxy = sum((a - mx) * (b - my) for a, b in zip(rx, ry, strict=True))
    sx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    sy = math.sqrt(sum((b - my) ** 2 for b in ry))
    return None if sx == 0 or sy == 0 else sxy / (sx * sy)


def wilson(k: int, n: int) -> list[float] | None:
    if n == 0:
        return None
    z, p = 1.96, k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 3), round(c + h, 3)]


def load_labels(folder: Path, rater: str) -> dict[str, dict]:
    out = {}
    for path in sorted(folder.glob(f"{rater}-*.jsonl")):
        for line in path.read_text().splitlines():
            if line.strip():
                row = json.loads(line)
                out[row["packet_id"]] = row  # a re-labelled packet keeps the last line
    return out


def agreement_block(rows: list[dict]) -> dict:
    """rows: dicts with score (float), success (bool), ordinal (int)."""
    rows = [r for r in rows if r["score"] is not None and r["success"] is not None]
    pairs = [(r["score"] > TAU, r["success"]) for r in rows]
    fails = [r for r in rows if not r["success"]]
    succ = [r for r in rows if r["success"]]
    fa = sum(r["score"] > TAU for r in fails)
    fr = sum(r["score"] <= TAU for r in succ)
    acc = sum(a == b for a, b in pairs)
    return {
        "n": len(rows),
        "consensus_success": len(succ),
        "scorer_success_at_tau": sum(a for a, _ in pairs),
        "accuracy": round(acc / len(rows), 3) if rows else None,
        "accuracy_ci95": wilson(acc, len(rows)),
        "kappa": None if kappa(pairs) is None else round(kappa(pairs), 3),
        "false_accept_rate": round(fa / len(fails), 3) if fails else None,
        "false_accepts": fa,
        "false_reject_rate": round(fr / len(succ), 3) if succ else None,
        "false_rejects": fr,
        "auc": None
        if auc([r["score"] for r in succ], [r["score"] for r in fails]) is None
        else round(auc([r["score"] for r in succ], [r["score"] for r in fails]), 3),
        "spearman_ordinal": None
        if spearman([r["score"] for r in rows], [r["ordinal"] for r in rows]) is None
        else round(spearman([r["score"] for r in rows], [r["ordinal"] for r in rows]), 3),
        "mean_score": round(mean(r["score"] for r in rows), 4) if rows else None,
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--gate", type=Path, required=True)
    p.add_argument("--labels-only", action="store_true", help="reviewer agreement, no scores")
    p.add_argument(
        "--view",
        choices=["campaign", "native"],
        default="campaign",
        help="native = generated views and the format control re-encoded at reference geometry",
    )
    args = p.parse_args()
    review = args.gate / "review"
    mapping = json.loads((review / "mapping.json").read_text())
    A = load_labels(review / "labels", "A")
    B = load_labels(review / "labels", "B")
    adj = {}
    if (review / "adjudication.jsonl").is_file():
        for line in (review / "adjudication.jsonl").read_text().splitlines():
            if line.strip():
                row = json.loads(line)
                adj[row["packet_id"]] = row
    report: dict = {"labels": {"A": len(A), "B": len(B), "adjudicated": len(adj)}}

    # Hidden attention controls
    ctrl = {}
    for rater, labels in (("A", A), ("B", B)):
        hits, total = 0, 0
        for pid, m in mapping.items():
            if not m["configuration"].startswith("control:") or pid not in labels:
                continue
            expect = m["configuration"] == "control:campaign_format"
            total += 1
            hits += success(labels[pid]) == expect
        ctrl[rater] = f"{hits}/{total}"
    report["attention_controls"] = ctrl

    # Inter-reviewer agreement and consensus
    model_pids = [
        pid for pid, m in mapping.items() if not m["configuration"].startswith("control:")
    ]
    both = [pid for pid in model_pids if pid in A and pid in B]
    pairs = [
        (success(A[p]), success(B[p]))
        for p in both
        if success(A[p]) is not None and success(B[p]) is not None
    ]
    report["inter_reviewer"] = {
        "both_labelled": len(both),
        "comparable": len(pairs),
        "raw_agreement": round(sum(a == b for a, b in pairs) / len(pairs), 3) if pairs else None,
        "kappa_success": None if kappa(pairs) is None else round(kappa(pairs), 3),
        "outcome_agreement": round(
            sum(A[p]["outcome"] == B[p]["outcome"] for p in both) / len(both), 3
        )
        if both
        else None,
    }
    consensus, disagreements = {}, []
    for pid in both:
        a, b = A[pid], B[pid]
        sa, sb = success(a), success(b)
        if pid in adj:
            final = adj[pid]
        elif sa == sb and sa is not None and a["outcome"] == b["outcome"]:
            final = a
        elif sa == sb and sa is not None:
            final = a if ORD.get(a["outcome"], 0) <= ORD.get(b["outcome"], 0) else b
        else:
            disagreements.append(pid)
            continue
        consensus[pid] = final
    report["disagreements_pending"] = sorted(disagreements)
    report["first_frame_not_preserved"] = sorted(
        pid for pid, c in consensus.items() if c.get("first_frame_preserved") == "no"
    )
    report["consensus_counts"] = dict(
        Counter(
            (mapping[p]["configuration"], consensus[p]["outcome"], consensus[p]["process"])
            for p in consensus
        ).most_common()
    )
    report["consensus_counts"] = {"|".join(k): v for k, v in report["consensus_counts"].items()}
    FMT = "campaign_format_native" if args.view == "native" else "campaign_format"
    MODEL = "model_native:" if args.view == "native" else "model:"
    report["view"] = args.view
    if args.labels_only:
        print(json.dumps(report, indent=1))
        return

    # Scores
    scores = defaultdict(dict)  # (backend, control) -> record_id -> score
    status = defaultdict(Counter)
    lines = []
    for path in sorted(args.gate.glob("scores*/scores.jsonl")):  # scores/ and scores-v1/
        lines += path.read_text().splitlines()
    for line in lines:
        row = json.loads(line)
        key = (row["backend"], row["control"])
        status[key][row["status"]] += 1
        if row["status"] == "scored":
            scores[key][row["record_id"]] = row["score"]
    report["score_status"] = {f"{b}|{c}": dict(v) for (b, c), v in status.items()}

    # Part A: format control and discrimination
    fam_of = {}
    for m in mapping.values():
        fam_of[m["record_id"]] = m["family"]
    part_a = {}
    for backend in ("hybrid", "v1"):
        self_s, fmt = scores[(backend, "self")], scores[(backend, FMT)]
        common = sorted(set(self_s) & set(fmt))
        diffs = {rid: fmt[rid] - self_s[rid] for rid in common}
        by_fam = defaultdict(list)
        for rid, d in diffs.items():
            by_fam[rid.split("/")[-2].split("_")[0]].append(d)
        bad_fams = {f: round(mean(v), 3) for f, v in by_fam.items() if mean(v) < -0.15}
        within = sum(abs(d) <= 0.10 for d in diffs.values())
        margin = {}
        for f in by_fam:

            def fam_mean(ctrl: str, fam: str = f) -> float | None:
                vals = [
                    v
                    for rid, v in scores[(backend, ctrl)].items()
                    if rid.split("/")[-2].split("_")[0] == fam
                ]
                return mean(vals) if vals else None

            s, fz, ni = fam_mean("self"), fam_mean("frozen"), fam_mean("next_instance")
            if s is not None:
                margin[f] = round(s - max(x for x in (fz, ni, 0.0) if x is not None), 3)
        part_a[backend] = {
            "items": len(common),
            "format_within_0.10": f"{within}/{len(common)}",
            "format_within_share": round(within / len(common), 3) if common else None,
            "families_format_drop_gt_0.15": bad_fams,
            "items_format_drop_gt_0.10": sorted(
                (rid.split("/")[-2].split("_")[0] + "/" + rid.split("/")[-1], round(d, 3))
                for rid, d in diffs.items()
                if d < -0.10
            ),
            "self_mean": round(mean(self_s[r] for r in common), 4) if common else None,
            "format_mean": round(mean(fmt[r] for r in common), 4) if common else None,
            "families_low_margin_lt_0.2": sorted(f for f, v in margin.items() if v < 0.2),
        }
    report["part_a"] = part_a

    # Anchor: model means and earlier A14B per-item v1 scores
    anchor_path = args.gate / "anchor" / "a14b-vbvr-100k_vbvr_results.json"
    old = {}
    if anchor_path.is_file():
        for s in json.loads(anchor_path.read_text())["samples"]:
            old[f"{s['folder']}/{s['task_name']}/{s['video_file'][:-4]}"] = s["score"]
    anchor = {}
    cids = sorted(
        {m["configuration"] for m in mapping.values()}
        - {"control:campaign_format", "control:frozen"}
    )
    for cid in cids:
        entry = {}
        for backend in ("hybrid", "v1"):
            vals = scores[(backend, f"{MODEL}{cid}")]
            entry[f"{backend}_mean"] = round(mean(vals.values()), 4) if vals else None
            entry[f"{backend}_n"] = len(vals)
        v1 = scores[("v1", f"{MODEL}{cid}")]
        paired = [
            (v, old[rid.split("/", 2)[2]]) for rid, v in v1.items() if rid.split("/", 2)[2] in old
        ]
        if paired:
            entry["paired_n"] = len(paired)
            entry["paired_v1_mean_this"] = round(mean(a for a, _ in paired), 4)
            entry["paired_v1_mean_a14b_100k"] = round(mean(b for _, b in paired), 4)
            entry["paired_spearman"] = spearman([a for a, _ in paired], [b for _, b in paired])
        anchor[cid] = entry
    report["anchor"] = anchor

    # Part B: scorer vs consensus
    pro = pro_tasks()
    part_b = {}
    flagged = []
    for cid in [*cids, "all"]:
        for subset in ("all", "pro", "v1"):
            rows = []
            for pid, c in consensus.items():
                m = mapping[pid]
                if cid != "all" and m["configuration"] != cid:
                    continue
                if m["configuration"].startswith("control:"):
                    continue
                origin = "pro" if m["family"] in pro else "v1"
                if subset != "all" and origin != subset:
                    continue
                sc = scores[("hybrid", f"{MODEL}{m['configuration']}")].get(m["record_id"])
                rows.append(
                    {
                        "score": sc,
                        "success": success(c),
                        "ordinal": ORD.get(c["outcome"], 0),
                        "pid": pid,
                    }
                )
                if cid == "all" and subset == "all" and sc is not None and success(c) is not None:
                    if (sc > TAU) != success(c):
                        flagged.append(
                            {
                                "packet": pid,
                                "configuration": m["configuration"],
                                "family": m["family"],
                                "record_id": m["record_id"],
                                "score": round(sc, 3),
                                "consensus": c["outcome"] + "/" + c["process"],
                                "kind": "false_accept" if sc > TAU else "false_reject",
                                "note": c.get("note"),
                            }
                        )
            part_b[f"{cid}|{subset}"] = agreement_block(rows)
    report["part_b"] = part_b
    report["flagged"] = sorted(flagged, key=lambda f: (f["kind"], f["family"]))
    name = "report.json" if args.view == "campaign" else f"report-{args.view}.json"
    (args.gate / name).write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
