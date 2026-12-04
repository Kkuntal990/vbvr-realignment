"""Natural gate, report: freeze labels, view map, then scorer-vs-review agreement.

Protocol: ``docs/analysis/quality-gate-natural-2026-11-30.md`` (Amendments 1-7). Stages, run
in order; each refuses to run before its prerequisite exists:

``freeze``      final consensus = reviewer consensus + adjudication pair (agreeing pair decides,
                otherwise ``unresolved``); writes ``review/final-consensus.json`` and
                ``review/LABELS-FROZEN``. A second call only verifies the existing receipt.
``reliability`` labels only: Krippendorff's alpha across the four streams and test-retest
                alpha per model family, with family-clustered bootstrap bounds, and per-family
                four-vote unanimity (the reviewer ceiling). Writes ``reliability.json``.
``owner``       labels only, after the owner labels are exported (A1.5, A1.7, reviewer bar 3):
                owner vs AI consensus, confusion counts, P(Codex wrong | Claude wrong), Kish
                effective votes and the owner-anchor decision. Writes ``owner.json``.
``viewmap``     reads ONLY the files that hold the reference arms (``scores/<d>/scores.jsonl``
                and ``scores/<d>-g3/scores.jsonl``; aborts if either holds a model row) and
                publishes ``view-map.json`` atomically (A1.2), with the hashes of every input it
                binds. Its SHA-256 goes into the protocol.
``agreement``   requires ``--view-map-sha256`` to equal the map's hash AND to appear in the
                protocol; re-verifies every bound input before any model file is opened; then
                per domain: coverage, metrics at tau 0.85 and 0.5 with family-clustered
                bounds, the A1.6 tier combined with the recomputed reviewer bars and the owner
                anchor, diagnostic arms, minimal pairs, unanimous items, discriminant
                regression and the held-out threshold. Writes ``report.json``.
``transfer``    after ``agreement``: re-verifies the map inputs and every model file against
                the agreement receipt (A1.8, A4.2, A5.6): per gate 1 twin, (natural pass -
                abstract pass) - (natural solved - abstract solved), and exact McNemar on
                identical key sets. Writes ``transfer.json``.

Exactness (A6, A7): scores keep their written JSON decimal (``parse_float=Decimal``) and every
threshold test on them is done in exact rationals; point estimates use integer counts;
bootstrap percentiles are compared after rounding to 12 decimals. Every file is read once:
its digest and its parsed content come from the same bytes.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import math
import os
import random
import tempfile
from collections import Counter, defaultdict
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import numpy as np

REF_ARMS = ("self", "campaign_format", "campaign_format_native")
DIAG_ARMS = (
    "self",
    "campaign_format",
    "campaign_format_native",
    "frozen",
    "next_instance",
    "reversed",
    "half_hold",
)
CFG = "wan-vbvr-step6252"
MODEL_ARMS = (f"model:{CFG}", f"model_native:{CFG}")
# score files per domain and the arms each one holds (scores-groups.txt)
GROUP_FILES = {
    "": ("self", "frozen", "next_instance"),
    "-g2": ("reversed", "half_hold"),
    "-g3": ("campaign_format", "campaign_format_native"),
    "-g4": MODEL_ARMS,
}
REF_GROUPS = ("", "-g3")
STATUSES = {"scored", "unmeasurable", "evaluator_error", "reference_invalid", "skipped"}
OUTCOMES = {"correct", "partial", "incorrect", "unjudgeable"}
DOMAINS = ("blender", "photoreal")
OWNER_PAIRS = 30
PROTOCOL = Path(__file__).resolve().parents[2] / "docs/analysis/quality-gate-natural-2026-11-30.md"
TAU = Fraction(85, 100)


# ----------------------------------------------------------------------------- helpers
def read_hashed(path: Path) -> tuple[str, str]:
    """Text and SHA-256 of the same bytes (one read)."""
    b = path.read_bytes()
    return b.decode(), hashlib.sha256(b).hexdigest()


def sha256(path: Path) -> str:
    return read_hashed(path)[1]


def num(x: object) -> float | None:
    """JSON-safe number: NaN / inf become null."""
    if x is None:
        return None
    x = float(x)
    return x if math.isfinite(x) else None


def ge(x: float, bar: float) -> bool:
    """Bound comparison rule (A6): round to 12 decimals, then compare."""
    return round(float(x), 12) >= bar


def le(x: float, bar: float) -> bool:
    return round(float(x), 12) <= bar


def frac(x: float) -> Fraction:
    """A threshold written in the protocol, as an exact rational."""
    return Fraction(repr(x))


def is_score(v: object) -> bool:
    """A score as written: a JSON integer or decimal token in [0, 1] (never a binary float)."""
    if isinstance(v, bool) or not isinstance(v, (int, Decimal)):
        return False
    if isinstance(v, Decimal) and not v.is_finite():
        return False
    return 0 <= v <= 1


def exact(v: object) -> Fraction:
    if not is_score(v):
        raise SystemExit(f"not a written score: {v!r}")
    return Fraction(v)


def measurable(r: dict) -> bool:
    """Only rows marked ``scored`` with a valid written score; never zero-fill."""
    return r.get("status") == "scored" and is_score(r.get("score"))


def load_scores(
    path: Path,
    arms: tuple[str, ...],
    domain: str | None,
    backend: str,
    forbid_model: bool = False,
    expect_sha: str | None = None,
) -> tuple[dict[tuple[str, str], dict], str]:
    """(arm, record_id) -> row, validated; also the SHA-256 of the bytes parsed."""
    text, h = read_hashed(path)
    if expect_sha is not None and h != expect_sha:
        raise SystemExit(f"{path} changed since it was bound ({h} != {expect_sha})")
    out: dict[tuple[str, str], dict] = {}
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        if forbid_model and ('"model:' in line or '"model_native:' in line):
            raise SystemExit(f"{path}:{n} holds a model row; refusing to read it before unblinding")
        r = json.loads(line, parse_float=Decimal)
        if r["control"] not in arms:
            raise SystemExit(f"{path}:{n} unexpected arm {r['control']!r}")
        if r.get("backend") != backend:
            raise SystemExit(f"{path}:{n} backend {r.get('backend')!r} != {backend!r}")
        if domain is not None and r.get("domain") != domain:
            raise SystemExit(f"{path}:{n} domain {r.get('domain')!r} != {domain!r}")
        if r.get("status") not in STATUSES:
            raise SystemExit(f"{path}:{n} unknown status {r.get('status')!r}")
        if r["status"] == "scored" and not is_score(r.get("score")):
            raise SystemExit(f"{path}:{n} scored row with invalid score")
        key = (r["control"], r["record_id"])
        if key in out:
            raise SystemExit(f"{path}:{n} duplicate row for {key}")
        out[key] = r
    return out, h


def score_path(g: Path, domain: str, suffix: str) -> Path:
    return g / "scores" / f"{domain}{suffix}" / "scores.jsonl"


# ----------------------------------------------------------------------------- snapshots
class Bound:
    """Bound metadata, each file read once; ``objs`` parsed from the bytes whose digest is in
    ``sha``."""

    def __init__(self, g: Path, decl_dir: Path) -> None:
        files = {
            "review/LABELS-FROZEN": g / "review" / "LABELS-FROZEN",
            "review/mapping.json": g / "review" / "mapping.json",
            "control-key/control-key.json": g / "control-key" / "control-key.json",
            "owner-check/pairs.json": g / "owner-check" / "pairs.json",
            "decl/reference-invalid.json": decl_dir / "reference-invalid.json",
            "decl/unsupported.json": decl_dir / "unsupported.json",
        }
        for d in DOMAINS:
            files[f"manifests/{d}/manifest.bound.json"] = (
                g / "manifests" / d / "manifest.bound.json"
            )
        self.sha: dict[str, str] = {}
        self.objs: dict[str, object] = {}
        for k, p in files.items():
            text, h = read_hashed(p)
            self.sha[k] = h
            self.objs[k] = json.loads(text)

    def verify(self, recorded: dict[str, str]) -> None:
        for k, h in self.sha.items():
            if recorded.get(k) != h:
                raise SystemExit(f"bound input changed or missing: {k}")

    def records(self, domain: str) -> dict[str, dict]:
        m = self.objs[f"manifests/{domain}/manifest.bound.json"]
        ids = [r["record_id"] for r in m["records"]]
        if len(ids) != len(set(ids)):
            raise SystemExit(f"{domain}: duplicate record ids in the manifest")
        return {r["record_id"]: r for r in m["records"]}

    def declared(self) -> tuple[set, set]:
        bad_items, bad_cells = set(), set()
        for name in ("decl/reference-invalid.json", "decl/unsupported.json"):
            for d in self.objs[name]:
                if d.get("samples"):
                    bad_items |= {(d["domain"], d["family"], s) for s in d["samples"]}
                else:
                    bad_cells.add((d["domain"], d["family"]))
        return bad_items, bad_cells


class Frozen:
    """The frozen labels: every listed file read once and checked against the receipt."""

    def __init__(self, g: Path, receipt_text: str | None = None) -> None:
        review = g / "review"
        if receipt_text is None:
            receipt_text, _ = read_hashed(review / "LABELS-FROZEN")
        self.receipt_sha = hashlib.sha256(receipt_text.encode()).hexdigest()
        receipt = json.loads(receipt_text)
        if "final-consensus.json" not in receipt:
            raise SystemExit("label receipt lacks final-consensus.json")
        self.text: dict[str, str] = {}
        for rel, h in receipt.items():
            text, hh = read_hashed(review / rel)
            if hh != h:
                raise SystemExit(f"frozen label file changed: {rel}")
            self.text[rel] = text
        on_disk = {str(f.relative_to(review)) for f in (review / "labels").glob("*.jsonl")}
        on_disk |= {str(f.relative_to(review)) for f in (review / "adjudication").glob("*.jsonl")}
        listed = {k for k in receipt if k != "final-consensus.json"}
        if on_disk != listed:
            raise SystemExit(
                f"label files differ from the frozen set: {sorted(on_disk ^ listed)[:5]}"
            )
        self.final_sha = receipt["final-consensus.json"]
        self.final = json.loads(self.text["final-consensus.json"])

    def labels(self, prefix: str) -> dict[str, dict]:
        """Labels of one stream (``labels/<prefix>-<k>.jsonl``); a packet labelled twice aborts."""
        out = {}
        for rel in sorted(self.text):
            if not fnmatch.fnmatch(rel, f"labels/{prefix}-*.jsonl"):
                continue
            for x in self.text[rel].splitlines():
                if x.strip():
                    lab = json.loads(x)
                    if lab["packet_id"] in out:
                        raise SystemExit(
                            f"stream {prefix}: packet {lab['packet_id']} labelled twice"
                        )
                    if lab.get("outcome") not in OUTCOMES:
                        raise SystemExit(f"stream {prefix}: bad outcome {lab.get('outcome')!r}")
                    out[lab["packet_id"]] = lab
        return out


def frozen_with_bound(g: Path, bound: Bound) -> Frozen:
    """Frozen labels whose receipt is the one bound (same bytes)."""
    fz = Frozen(g)
    if fz.receipt_sha != bound.sha["review/LABELS-FROZEN"]:
        raise SystemExit("label receipt changed between reads")
    return fz


def domain_scores(
    g: Path,
    bound: Bound,
    domain: str,
    groups: tuple[str, ...],
    expect: dict[str, str] | None = None,
) -> tuple[dict[tuple[str, str], dict], dict[str, str]]:
    """Rows of the given group files, complete against the manifest; hashes of what was read."""
    recs = bound.records(domain)
    rows: dict[tuple[str, str], dict] = {}
    hashes = {}
    for suffix in groups:
        arms = GROUP_FILES[suffix]
        f = score_path(g, domain, suffix)
        rel = str(f.relative_to(g))
        part, h = load_scores(
            f,
            arms,
            domain,
            "hybrid-natural",
            forbid_model=not any(a.startswith("model") for a in arms),
            expect_sha=None if expect is None or rel not in expect else expect[rel],
        )
        missing = [(a, rid) for a in arms for rid in recs if (a, rid) not in part]
        extra = [k for k in part if k[1] not in recs]
        if missing or extra:
            raise SystemExit(f"{rel}: {len(missing)} missing, {len(extra)} unexpected rows")
        rows.update(part)
        hashes[rel] = h
    return rows, hashes


def read_viewmap(g: Path, expected: str | None, protocol: Path) -> tuple[dict, str]:
    """Parse exactly the bytes whose digest matches --view-map-sha256 and the protocol."""
    if not expected:
        raise SystemExit("--view-map-sha256 is required")
    text, h = read_hashed(g / "view-map.json")
    if h != expected:
        raise SystemExit(f"view-map.json hash {h} != --view-map-sha256 {expected}")
    if expected not in protocol.read_text():
        raise SystemExit("the view-map hash is not recorded in the protocol yet")
    return json.loads(text), h


def verify_refs(g: Path, vm: dict) -> None:
    """The four reference score files must still be the ones the map was built from."""
    for d in DOMAINS:
        for suffix in REF_GROUPS:
            rel = str(score_path(g, d, suffix).relative_to(g))
            if sha256(score_path(g, d, suffix)) != vm["inputs"].get(rel):
                raise SystemExit(f"reference score file changed since the view map: {rel}")


def publish_exclusive(path: Path, text: str) -> None:
    """Write fully to a uniquely, exclusively created temp file in the same folder, then
    hard-link it into place; fails if ``path`` exists. The digest of ``text`` is the digest
    of the published bytes."""
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(text.encode())
            fh.flush()
            os.fsync(fh.fileno())
        if read_hashed(tmp)[0] != text:
            raise SystemExit("staged view map does not match what was built")
        try:
            os.link(tmp, path)
        except FileExistsError:
            raise SystemExit(f"{path.name} exists; a frozen file is never replaced") from None
    finally:
        tmp.unlink()


def verdict(lab: dict | None) -> bool | None:
    if not lab or lab.get("outcome") == "unjudgeable":
        return None
    return lab["outcome"] == "correct"


def model_packets(mapping: dict, domain: str | None = None) -> list[str]:
    return [
        p
        for p, m in mapping.items()
        if m["configuration"] == CFG
        and "retest_of" not in m
        and (domain is None or m["domain"] == domain)
    ]


# ----------------------------------------------------------------------------- freeze
def stage_freeze(g: Path) -> None:
    review = g / "review"
    if (review / "LABELS-FROZEN").exists():
        Frozen(g)
        print(json.dumps({"already_frozen": True, "verified": True}))
        return
    rv = json.loads((review / "analysis" / "reviews.json").read_text())
    adj, adj_sha = {}, {}
    for who in ("claude", "codex"):
        f = review / "adjudication" / f"{who}.jsonl"
        text, adj_sha[f"adjudication/{who}.jsonl"] = read_hashed(f)
        adj[who] = {
            json.loads(x)["packet_id"]: json.loads(x) for x in text.splitlines() if x.strip()
        }
    queue = [
        q["packet_id"] for q in json.loads((review / "adjudication" / "queue.json").read_text())
    ]
    missing = [p for p in queue if p not in adj["claude"] or p not in adj["codex"]]
    if missing:
        raise SystemExit(f"adjudication incomplete: {len(missing)} packets")
    final = {}
    for pid, c in rv["consensus"].items():
        if c["solved"] is not None:
            final[pid] = {**c, "source": "reviewers"}
            continue
        a, b = adj["claude"][pid], adj["codex"][pid]
        sa = None if a["outcome"] == "unjudgeable" else a["outcome"] == "correct"
        sb = None if b["outcome"] == "unjudgeable" else b["outcome"] == "correct"
        if sa is not None and sa == sb:
            strict = sa and a["process"] != "violation" and b["process"] != "violation"
            final[pid] = {**c, "solved": sa, "strict": strict, "source": "adjudication"}
        else:
            final[pid] = {**c, "solved": None, "strict": None, "source": "unresolved"}
    out = review / "final-consensus.json"
    final_text = json.dumps(final, indent=1)
    out.write_text(final_text)
    hashes = {
        str(f.relative_to(review)): sha256(f)
        for f in sorted(
            list((review / "labels").glob("*.jsonl"))
            + list((review / "adjudication").glob("*.jsonl"))
        )
    }
    for rel, h in adj_sha.items():  # the adjudication bytes actually used
        if hashes.get(rel) != h:
            raise SystemExit(f"{rel} changed while freezing")
    hashes["final-consensus.json"] = hashlib.sha256(final_text.encode()).hexdigest()
    (review / "LABELS-FROZEN").write_text(json.dumps(hashes, indent=0))
    print(
        json.dumps(
            {
                "final": dict(Counter(v["source"] for v in final.values())),
                "unresolved": sum(v["solved"] is None for v in final.values()),
            }
        )
    )


# ----------------------------------------------------------------------------- viewmap
def stage_viewmap(g: Path, decl_dir: Path) -> None:
    if not (g / "review" / "LABELS-FROZEN").exists():
        raise SystemExit("freeze labels first")
    if (g / "view-map.json").exists():
        raise SystemExit("view-map.json exists; a frozen map is never rebuilt in place")
    bound = Bound(g, decl_dir)
    frozen_with_bound(g, bound)
    inputs = dict(bound.sha)
    vmap = {}
    for domain in DOMAINS:
        rows, hashes = domain_scores(g, bound, domain, REF_GROUPS)  # aborts on any model row
        inputs.update(hashes)
        recs = bound.records(domain)
        for fam in sorted({r["family"] for r in recs.values()}):
            ids = [rid for rid, r in recs.items() if r["family"] == fam]
            common = [
                {a: exact(rows[(a, rid)]["score"]) for a in REF_ARMS}
                for rid in ids
                if all(measurable(rows[(a, rid)]) for a in REF_ARMS)
            ]
            n = len(common)
            cell: dict = {"items": len(ids), "common_items": n}
            if n < 3:
                # A1.2 fallback view; format flags need the same minimum support (A5.3)
                cell.update(view="campaign", flag="fewer than 3 common measurable items")
            else:
                dc = [v["campaign_format"] - v["self"] for v in common]
                dn = [v["campaign_format_native"] - v["self"] for v in common]
                ac, an = sum(abs(x) for x in dc), sum(abs(x) for x in dn)
                sc_, sn_ = sum(dc), sum(dn)
                cell.update(
                    abs_campaign=float(ac / n),
                    abs_native=float(an / n),
                    signed_campaign=float(sc_ / n),
                    signed_native=float(sn_ / n),
                )
                # exact rational sums against threshold x n (A6, A7)
                if abs(ac - an) < Fraction(1, 100) * n:
                    cell.update(view="campaign", flag="tie (< 0.01)")
                else:
                    cell["view"] = "native" if an < ac else "campaign"
                if sc_ < Fraction(-1, 10) * n and sn_ < Fraction(-1, 10) * n:
                    cell["format_limited"] = True
                if sc_ > Fraction(1, 10) * n or sn_ > Fraction(1, 10) * n:
                    cell["inflated"] = True
            vmap[f"{domain}:{fam}"] = cell
    text = json.dumps({"inputs": inputs, "cells": vmap}, indent=1, sort_keys=True)
    publish_exclusive(g / "view-map.json", text)
    views = Counter((k.split(":")[0], v["view"]) for k, v in vmap.items())
    print(
        json.dumps(
            {
                "sha256": hashlib.sha256(text.encode()).hexdigest(),
                "views": {f"{a}:{b}": n for (a, b), n in sorted(views.items())},
                "flags": {k: v["flag"] for k, v in sorted(vmap.items()) if v.get("flag")},
                "format_limited": sorted(k for k, v in vmap.items() if v.get("format_limited")),
                "inflated": sorted(k for k, v in vmap.items() if v.get("inflated")),
            },
            indent=1,
        )
    )


# ----------------------------------------------------------------------------- metrics
def table(y: np.ndarray, s: np.ndarray) -> tuple[int, int, int, int]:
    """(solved&pass, solved&fail, notsolved&pass, notsolved&fail)."""
    return (
        int(np.sum(y & s)),
        int(np.sum(y & ~s)),
        int(np.sum(~y & s)),
        int(np.sum(~y & ~s)),
    )


def kappa_frac(a: int, b: int, c: int, d: int) -> Fraction | None:
    den = (a + b) * (b + d) + (a + c) * (c + d)
    return None if den == 0 else Fraction(2 * (a * d - b * c), den)


def kappa(y: np.ndarray, s: np.ndarray) -> float:
    k = kappa_frac(*table(y, s))
    return float("nan") if k is None else float(k)


def scott_pi(y: np.ndarray, s: np.ndarray) -> float:
    if len(y) == 0:
        return float("nan")
    po = float(np.mean(y == s))
    p = (np.mean(y) + np.mean(s)) / 2
    pe = float(p * p + (1 - p) * (1 - p))
    return float("nan") if pe == 1 else (po - pe) / (1 - pe)


def ranks(ex: list[Fraction]) -> np.ndarray:
    """Dense integer ranks of exact scores (exact ordering for AUC)."""
    order = {v: i for i, v in enumerate(sorted(set(ex)))}
    return np.array([order[v] for v in ex], dtype=float)


def auc(y: np.ndarray, rk: np.ndarray) -> float:
    pos, neg = rk[y], rk[~y]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    gt = (pos[:, None] > neg[None, :]).sum() + 0.5 * (pos[:, None] == neg[None, :]).sum()
    return float(gt / (len(pos) * len(neg)))


def passes(ex: list[Fraction], tau: float) -> np.ndarray:
    """score >= tau on the written decimals, exactly."""
    t = frac(tau)
    return np.array([x >= t for x in ex], dtype=bool)


def metrics(y: np.ndarray, ex: list[Fraction], tau: float) -> dict:
    s = passes(ex, tau)
    a, b, c, d = table(y, s)
    return {
        "n": int(len(y)),
        "table": {"solved_pass": a, "solved_fail": b, "notsolved_pass": c, "notsolved_fail": d},
        "kappa": kappa(y, s),
        "false_accept": c / (c + d) if (c + d) else float("nan"),
        "false_reject": b / (a + b) if (a + b) else float("nan"),
        "p_pos": 2 * a / (2 * a + b + c) if (2 * a + b + c) else float("nan"),
        "p_neg": 2 * d / (2 * d + b + c) if (2 * d + b + c) else float("nan"),
        "scott_pi": scott_pi(y, s),
        "scorer_pass_rate": float(np.mean(s)) if len(s) else float("nan"),
    }


def bootstrap(
    fams: np.ndarray, y: np.ndarray, ex: list[Fraction], tau: float, draws: int, seed: int
) -> dict:
    rng = np.random.default_rng(seed)
    uniq = np.unique(fams)
    keys = ("kappa", "false_accept", "false_reject", "auc")
    if len(uniq) == 0:
        return {k: {"ci95": None, "defined_draws": 0} for k in keys}
    idx = {f: np.where(fams == f)[0] for f in uniq}
    s_all = passes(ex, tau)
    rk = ranks(ex)
    acc: dict = {k: [] for k in keys}
    for _ in range(draws):
        pick = np.concatenate([idx[f] for f in rng.choice(uniq, size=len(uniq), replace=True)])
        yy, ss = y[pick], s_all[pick]
        a, b, c, d = table(yy, ss)
        k = kappa_frac(a, b, c, d)
        acc["kappa"].append(float("nan") if k is None else float(k))
        acc["false_accept"].append(c / (c + d) if (c + d) else float("nan"))
        acc["false_reject"].append(b / (a + b) if (a + b) else float("nan"))
        acc["auc"].append(auc(yy, rk[pick]))
    out = {}
    for k, v in acc.items():
        v = np.array(v, dtype=float)
        ok = v[np.isfinite(v)]
        out[k] = {
            "ci95": [float(np.percentile(ok, 2.5)), float(np.percentile(ok, 97.5))]
            if len(ok)
            else None,
            "defined_draws": int(len(ok)),
        }
    return out


def clean(m: dict) -> dict:
    return {k: (num(v) if isinstance(v, float) else v) for k, v in m.items()}


def block(items: list[dict], tau: float = 0.85) -> dict:
    return clean(
        metrics(
            np.array([i["solved"] for i in items], dtype=bool), [i["score"] for i in items], tau
        )
    )


# ----------------------------------------------------------------------------- reviewer bars
def control_hit(outcome: str, expected: str) -> bool:
    if expected == "correct":
        return outcome == "correct"
    return outcome not in ("correct", "unjudgeable")


def reviewer_bars(g: Path, bound: Bound, fz: Frozen) -> dict:
    """Bars 1-2 recomputed from the frozen labels and the control key; bar 3 from owner.json."""
    mapping = bound.objs["review/mapping.json"]
    key = bound.objs["control-key/control-key.json"]
    streams = {s: fz.labels(s) for s in "ABCD"}
    kept = sorted(p for p, k in key.items() if k.get("keep"))
    controls = {}
    for s in "ABCD":
        missing = [p for p in kept if p not in streams[s]]
        if missing:
            raise SystemExit(f"stream {s} lacks {len(missing)} kept controls")
        hits = sum(control_hit(streams[s][p]["outcome"], key[p]["expected"]) for p in kept)
        controls[s] = {"hits": hits, "total": len(kept)}
    controls_ok = bool(kept) and all(10 * v["hits"] >= 9 * v["total"] for v in controls.values())
    out: dict = {"controls": controls, "controls_ok": controls_ok, "domains": {}}
    for d in DOMAINS:
        pairs = []
        for p in model_packets(mapping, d):
            ab = [verdict(streams[s].get(p)) for s in "AB"]
            cd = [verdict(streams[s].get(p)) for s in "CD"]
            if None in ab or None in cd or ab[0] != ab[1] or cd[0] != cd[1]:
                continue
            pairs.append((ab[0], cd[0]))
        y = np.array([a for a, _ in pairs], dtype=bool)
        s = np.array([b for _, b in pairs], dtype=bool)
        k = kappa_frac(*table(y, s))
        out["domains"][d] = {
            "cross_family_n": len(pairs),
            "cross_family_kappa": None if k is None else float(k),
            "cross_family_ok": k is not None and k >= Fraction(3, 5),
        }
    owner = g / "owner.json"
    if owner.exists():
        text, h = read_hashed(owner)
        o = json.loads(text)
        need = {
            "owner-check/pairs.json": bound.sha["owner-check/pairs.json"],
            "review/LABELS-FROZEN": fz.receipt_sha,
            "review/final-consensus.json": fz.final_sha,
        }
        for k, v in need.items():
            if o.get("inputs", {}).get(k) != v:
                raise SystemExit(f"owner.json was computed against a different {k}")
        out["owner_anchor"] = o["anchor"]
        out["owner_json_sha256"] = h
    else:
        out["owner_anchor"] = {"status": "pending", "reason": "owner labels not exported"}
    return out


def score_tier(tab: dict, ci: dict, meas: int, eligible: int, n_solved: int) -> tuple[str, list]:
    """A1.6 tier from the scorer numbers alone (FAIL > INCONCLUSIVE > PROVISIONAL > PASS)."""
    a, b = tab["solved_pass"], tab["solved_fail"]
    c, d = tab["notsolved_pass"], tab["notsolved_fail"]
    misses, undefined = [], []
    k = kappa_frac(a, b, c, d)
    if k is None:
        undefined.append("kappa")
    elif k < Fraction(3, 5):
        misses.append("kappa")
    if c + d == 0:
        undefined.append("false_accept")
    elif 100 * c > 15 * (c + d):
        misses.append("false_accept")
    if eligible == 0:
        undefined.append("coverage")
    elif 10 * meas < 9 * eligible:
        misses.append("coverage")
    fr_applies = n_solved >= 20
    if fr_applies and 4 * b > a + b:
        misses.append("false_reject")
    if misses:
        return "FAIL", misses
    if undefined:
        return "INCONCLUSIVE", [f"{u} undefined" for u in undefined]
    if not fr_applies:
        return "INCONCLUSIVE", ["fewer than 20 consensus-solved items"]
    bounds = []
    kc, fa, fr = ci["kappa"]["ci95"], ci["false_accept"]["ci95"], ci["false_reject"]["ci95"]
    if kc is None or not ge(kc[0], 0.6):
        bounds.append("kappa lower bound < 0.6")
    if fa is None or not le(fa[1], 0.15):
        bounds.append("false-accept upper bound > 0.15")
    if fr is None or not le(fr[1], 0.25):
        bounds.append("false-reject upper bound > 0.25")
    return ("PROVISIONAL", bounds) if bounds else ("PASS", [])


def final_tier(score: str, bars: dict, domain: str) -> tuple[str, list[str]]:
    why: list[str] = []
    if score == "FAIL":
        return "FAIL", why
    if not bars["controls_ok"]:
        why.append("a stream below 90 % on controls")
    if not bars["domains"][domain]["cross_family_ok"]:
        why.append("cross-family kappa < 0.6")
    anchor = bars["owner_anchor"]
    if anchor.get("status") == "fail":
        why.append("owner anchor < 0.8")
    if why or score == "INCONCLUSIVE":
        return "INCONCLUSIVE", why
    if anchor.get("status") != "pass":
        return f"PENDING owner anchor (score-only {score})", ["owner anchor pending"]
    return score, why


# ----------------------------------------------------------------------------- agreement
def lstsq_ok(X: np.ndarray, yv: np.ndarray) -> np.ndarray | None:
    if np.linalg.matrix_rank(X) < X.shape[1]:
        return None
    return np.linalg.lstsq(X, yv, rcond=None)[0]


def stage_agreement(
    g: Path,
    decl_dir: Path,
    draws: int,
    seed: int,
    vm_hash: str | None,
    protocol: Path,
) -> None:
    vm, h = read_viewmap(g, vm_hash, protocol)
    bound = Bound(g, decl_dir)
    bound.verify(vm["inputs"])
    fz = frozen_with_bound(g, bound)
    verify_refs(g, vm)  # before any model file is opened
    vmap = vm["cells"]
    bars = reviewer_bars(g, bound, fz)
    final = fz.final
    mapping = bound.objs["review/mapping.json"]
    labels: dict = {s: fz.labels(s) for s in "ABCD"}
    bad_items, bad_cells = bound.declared()
    report: dict = {
        "view_map_sha256": h,
        "inputs": dict(vm["inputs"]),
        "reviewer_bars": bars,
        "domains": {},
    }
    pooled_dis: dict = defaultdict(lambda: [0, 0])
    for di, domain in enumerate(DOMAINS):
        rows, hashes = domain_scores(g, bound, domain, tuple(GROUP_FILES), expect=vm["inputs"])
        report["inputs"].update(hashes)
        recs = bound.records(domain)
        pids = model_packets(mapping, domain)
        model_pk = {mapping[p]["record_id"]: p for p in pids}
        if len(model_pk) != len(pids) or set(model_pk) != set(recs):
            raise SystemExit(f"{domain}: review packets do not match the manifest one-to-one")
        flow: Counter = Counter()
        eligible, excluded = [], []
        for rid, pid in sorted(model_pk.items()):
            rec = recs[rid]
            fam, sample = rec["family"], rec["sample"]
            ck = f"{domain}:{fam}"
            if ck not in vmap:
                raise SystemExit(f"view map has no cell {ck}")
            cell = vmap[ck]
            c = final[pid]
            arm = MODEL_ARMS[1] if cell["view"] == "native" else MODEL_ARMS[0]
            r = rows[(arm, rid)]
            item = {
                "rid": rid,
                "pid": pid,
                "family": fam,
                "solved": c["solved"],
                "strict": c["strict"],
                "status": r["status"],
                "score": exact(r["score"]) if measurable(r) else None,
            }
            flow["total"] += 1
            if (domain, fam) in bad_cells or (domain, fam, sample) in bad_items:
                flow["excluded_declared"] += 1
                excluded.append({**item, "why": "declared"})
            elif cell.get("format_limited"):
                flow["excluded_format_limited"] += 1
                excluded.append({**item, "why": "format_limited"})
            else:
                eligible.append(item)
        # scorer coverage on the eligible inventory (review status plays no part)
        meas = [i for i in eligible if i["score"] is not None]
        crosstab = Counter(
            f"{'unresolved' if i['solved'] is None else 'resolved'}|{i['status']}" for i in eligible
        )
        agree = [i for i in meas if i["solved"] is not None]
        flow["eligible"] = len(eligible)
        flow["eligible_measurable"] = len(meas)
        flow["agreement_items"] = len(agree)
        y = np.array([i["solved"] for i in agree], dtype=bool)
        ex = [i["score"] for i in agree]
        sc = np.array([float(v) for v in ex], dtype=float)
        fams = np.array([i["family"] for i in agree])
        n_solved = int(y.sum())
        dom: dict = {
            "flow": dict(flow),
            "coverage": len(meas) / len(eligible) if eligible else None,
            "review_by_status": dict(crosstab),
            "n_solved": n_solved,
            "auc": num(auc(y, ranks(ex))),
        }
        for tau in (0.85, 0.5):
            m = metrics(y, ex, tau)
            m["bootstrap"] = bootstrap(fams, y, ex, tau, draws, seed)
            if n_solved < 20:
                m["false_reject_note"] = "fewer than 20 solved: reported, not judged"
            dom[f"tau={tau}"] = clean(m)
        t85 = dom["tau=0.85"]
        s_tier, s_why = score_tier(
            t85["table"], t85["bootstrap"], len(meas), len(eligible), n_solved
        )
        f_tier, f_why = final_tier(s_tier, bars, domain)
        dom["score_tier"] = {"tier": s_tier, "why": s_why}
        dom["verdict"] = {"tier": f_tier, "why": f_why}
        kc = t85["bootstrap"]["kappa"]["ci95"]
        if f_tier in ("PASS", "PROVISIONAL") and kc is not None:
            dom["use"] = (
                "solved rates"
                if ge(kc[0], 0.8)
                else ("rankings only" if ge(kc[0], 0.6) else "neither")
            )
        else:
            dom["use"] = "neither"
        # strict-success variant
        agree_s = [{**i, "solved": bool(i["strict"])} for i in agree if i["strict"] is not None]
        dom["strict_tau=0.85"] = block(agree_s)
        # per family disagreements at tau 0.85 (domain and pooled over both domains)
        p85 = passes(ex, 0.85)
        fam_dis: dict = defaultdict(lambda: [0, 0])
        for i, pp in zip(agree, p85):
            dis = int(bool(pp) != i["solved"])
            for tgt in (fam_dis, pooled_dis):
                tgt[i["family"]][0] += dis
                tgt[i["family"]][1] += 1
        dom["family_disagreements"] = {f: v for f, v in sorted(fam_dis.items()) if v[0]}
        # score bands, with cumulative share and not-solved share from the top band down
        bands = [(0.95, None), (0.85, 0.95), (0.7, 0.85), (0.5, 0.7), (0.3, 0.5), (0.0, 0.3)]
        dom["bands"] = {}
        for lo, hi in bands:
            cum = passes(ex, lo)
            inb = cum & ~passes(ex, hi) if hi is not None else cum
            dom["bands"][f"{lo}-{hi or 1.0}"] = {
                "n": int(inb.sum()),
                "solved_share": float(np.mean(y[inb])) if inb.any() else None,
                "cum_share_of_items": float(np.mean(cum)) if len(ex) else None,
                "cum_not_solved_share": float(1 - np.mean(y[cum])) if cum.any() else None,
            }
        # excluded items, reported separately (never dropped)
        ex_items = [i for i in excluded if i["score"] is not None and i["solved"] is not None]
        dom["excluded_items"] = {
            "n": len(excluded),
            "by_reason": dict(Counter(i["why"] for i in excluded)),
            "tau=0.85": block(ex_items),
        }
        dom["view_flags"] = {
            k: {kk: v.get(kk) for kk in ("view", "flag", "inflated", "format_limited") if v.get(kk)}
            for k, v in vmap.items()
            if k.startswith(domain + ":")
            and (v.get("flag") or v.get("inflated") or v.get("format_limited"))
        }
        # diagnostic arms and minimal pairs on the eligible inventory (A4.2, A5.4)
        keep = [i["rid"] for i in eligible]
        dom["arms_mean"] = {}
        for a in DIAG_ARMS:
            vals = [float(rows[(a, rid)]["score"]) for rid in keep if measurable(rows[(a, rid)])]
            dom["arms_mean"][a] = {"n": len(vals), "mean": float(np.mean(vals)) if vals else None}
        dom["minimal_pairs"] = {}
        for a in ("reversed", "half_hold", "frozen"):
            prs = [
                (exact(rows[("self", rid)]["score"]), exact(rows[(a, rid)]["score"]))
                for rid in keep
                if measurable(rows[("self", rid)]) and measurable(rows[(a, rid)])
            ]
            dom["minimal_pairs"][a] = {
                "n": len(prs),
                "mean_self_minus_arm": float(sum(x - z for x, z in prs) / len(prs))
                if prs
                else None,
                "share_arm_below_self": float(np.mean([z < x for x, z in prs])) if prs else None,
                "share_arm_passes_0.85": float(np.mean([z >= TAU for _, z in prs]))
                if prs
                else None,
            }
        # scorer vs review on unanimous items (four cast votes, all the same)
        unan = []
        for i in agree:
            v = [verdict(labels[s].get(i["pid"])) for s in "ABCD"]
            if None not in v and len(set(v)) == 1:
                unan.append(i)
        dom["unanimous_tau=0.85"] = block(unan)
        # discriminant validity (A1.9): score ~ solved + reviewer artifact terms
        cols: dict = {"solved": [], "visual_major": [], "first_frame_not_preserved": []}
        for i in agree:
            labs = [labels[s][i["pid"]] for s in "ABCD" if i["pid"] in labels[s]]
            cols["solved"].append(float(i["solved"]))
            cols["visual_major"].append(float(np.mean([x["visual"] == "major" for x in labs])))
            cols["first_frame_not_preserved"].append(
                float(np.mean([x["first_frame_preserved"] == "no" for x in labs]))
            )
        used = [k for k, v in cols.items() if len(v) and np.std(v) > 0]
        reg: dict = {"dropped": {k: "no variance in the labels" for k in cols if k not in used}}
        if agree:
            X = np.column_stack([np.ones(len(agree))] + [np.array(cols[k]) for k in used])
            coef = lstsq_ok(X, sc)
            if coef is None:
                reg["error"] = "design matrix not full rank"
            else:
                rng_b = np.random.default_rng(seed + di)
                uf = np.unique(fams)
                idx = {f: np.where(fams == f)[0] for f in uf}
                boots = []
                for _ in range(draws):
                    pick = np.concatenate([idx[f] for f in rng_b.choice(uf, size=len(uf))])
                    bc = lstsq_ok(X[pick], sc[pick])
                    if bc is not None:
                        boots.append(bc)
                boots = np.array(boots)
                reg["defined_draws"] = len(boots)
                for j, name in enumerate(["intercept"] + used):
                    reg[name] = {
                        "coef": float(coef[j]),
                        "ci95": [
                            float(np.percentile(boots[:, j], 2.5)),
                            float(np.percentile(boots[:, j], 97.5)),
                        ]
                        if len(boots)
                        else None,
                    }
        dom["discriminant_regression"] = reg
        # held-out threshold (A1.6): tau picked on a seeded half of the families
        uf = sorted(set(fams.tolist()))
        random.Random(f"{seed}:{domain}").shuffle(uf)
        dev = set(uf[: len(uf) // 2])
        dmask = np.array([f in dev for f in fams], dtype=bool)
        ex_dev = [v for v, m_ in zip(ex, dmask) if m_]
        test = [i for i, m_ in zip(agree, dmask) if not m_]
        grid = [round(0.3 + 0.05 * i, 2) for i in range(14)]
        kd = {t: kappa(y[dmask], passes(ex_dev, t)) for t in grid}
        finite = {t: k for t, k in kd.items() if math.isfinite(k)}
        best = max(finite, key=lambda t: finite[t]) if finite else None
        dom["heldout_threshold"] = {
            "dev_families": len(dev),
            "tau_dev": best,
            "reason": None if finite else "kappa undefined at every grid value",
            "test": block(test, best) if best is not None else None,
            "test_at_0.85": block(test),
        }
        report["domains"][domain] = dom
    report["families_flagged_pooled"] = sorted(f for f, (d, _) in pooled_dis.items() if d >= 3)
    report["family_disagreements_pooled"] = {f: v for f, v in sorted(pooled_dis.items()) if v[0]}
    out = g / "report.json"
    out.write_text(json.dumps(report, indent=1, default=num))
    for d, v in report["domains"].items():
        m = v["tau=0.85"]
        b = m["bootstrap"]
        print(
            d,
            json.dumps(
                {
                    "verdict": v["verdict"],
                    "score_tier": v["score_tier"],
                    "use": v["use"],
                    "coverage": v["coverage"],
                    "agreement_items": v["flow"]["agreement_items"],
                    "n_solved": v["n_solved"],
                    "auc": v["auc"],
                    "kappa": m["kappa"],
                    "kappa_ci": b["kappa"]["ci95"],
                    "FA": m["false_accept"],
                    "FA_ci": b["false_accept"]["ci95"],
                    "FR": m["false_reject"],
                    "FR_ci": b["false_reject"]["ci95"],
                },
                default=num,
            ),
        )


# ----------------------------------------------------------------------------- reliability
def alpha_nominal(units: list[list[bool]]) -> float:
    """Krippendorff's alpha (nominal) over units with at least two values."""
    units = [u for u in units if len(u) >= 2]
    if not units:
        return float("nan")
    n_c: Counter = Counter()
    d_o, n = 0.0, 0
    for u in units:
        m = len(u)
        c = Counter(u)
        n += m
        n_c.update(c)
        d_o += sum(c[a] * c[b] for a in c for b in c if a != b) / (m - 1)
    d_e = sum(n_c[a] * n_c[b] for a in n_c for b in n_c if a != b) / (n - 1)
    return float("nan") if d_e == 0 else 1 - d_o / d_e


def alpha_boot(units: dict[str, list[bool]], fam: dict[str, str], draws: int, seed: int) -> list:
    rng = np.random.default_rng(seed)
    by_f = defaultdict(list)
    for k in units:
        by_f[fam[k]].append(k)
    uf = sorted(by_f)
    vals = []
    for _ in range(draws):
        pick = [k for f in rng.choice(uf, size=len(uf), replace=True) for k in by_f[f]]
        vals.append(alpha_nominal([units[k] for k in pick]))
    return [float(np.nanpercentile(vals, 2.5)), float(np.nanpercentile(vals, 97.5))]


def stage_reliability(g: Path, draws: int, seed: int) -> None:
    fz = Frozen(g)
    mapping = json.loads((g / "review" / "mapping.json").read_text())
    streams = {s: fz.labels(s) for s in "ABCD"}
    fam = {p: m["family"] for p, m in mapping.items()}
    out: dict = {"label_receipt_sha256": fz.receipt_sha, "domains": {}, "test_retest": {}}
    for d in DOMAINS:
        ids = model_packets(mapping, d)
        votes = {p: [verdict(streams[s].get(p)) for s in "ABCD"] for p in ids}
        units = {p: [x for x in v if x is not None] for p, v in votes.items()}
        units = {k: v for k, v in units.items() if len(v) >= 2}
        four = {p: None not in v and len(set(v)) == 1 for p, v in votes.items()}
        per_f = defaultdict(list)
        for p in ids:  # every packet counts toward its family's unanimity share
            per_f[fam[p]].append(four[p])
        out["domains"][d] = {
            "units": len(units),
            "alpha_4_streams": alpha_nominal(list(units.values())),
            "alpha_ci95": alpha_boot(units, fam, draws, seed),
            "four_vote_unanimous": sum(four.values()),
            "four_vote_unanimous_share": sum(four.values()) / len(ids),
            "families_below_0.8_unanimous": sorted(f for f, v in per_f.items() if np.mean(v) < 0.8),
        }
    for family, first, prefixes in (
        ("claude", "A", ("RA2", "RA3")),
        ("codex", "C", ("RC2", "RC3")),
    ):
        runs = [fz.labels(pre) for pre in prefixes]
        units = defaultdict(list)
        for pid, m in mapping.items():
            if "retest_of" not in m:
                continue
            v = verdict(runs[0 if m["retest_run"] == 2 else 1].get(pid))
            if v is not None:
                units[m["retest_of"]].append(v)
        for src in list(units):
            v = verdict(streams[first].get(src))
            if v is not None:
                units[src].append(v)
        units = {k: v for k, v in units.items() if len(v) >= 2}
        out["test_retest"][family] = {
            "units": len(units),
            "alpha": alpha_nominal(list(units.values())),
            "alpha_ci95": alpha_boot(units, fam, draws, seed),
        }
    (g / "reliability.json").write_text(json.dumps(out, indent=1, default=num))
    print(json.dumps(out, indent=1, default=lambda x: round(float(x), 3)))


# ----------------------------------------------------------------------------- transfer
GATE1_FORMAT_LIMITED = {"G-13", "G-194", "G-223", "G-9", "O-24"}  # gate 1 Amendment 2


def load_gate1_labels(review: Path, prefix: str) -> dict[str, dict]:
    out = {}
    for f in sorted((review / "labels").glob(f"{prefix}-*.jsonl")):
        for x in f.read_text().splitlines():
            if x.strip():
                lab = json.loads(x)
                if lab["packet_id"] in out:
                    raise SystemExit(f"gate 1 stream {prefix}: packet labelled twice")
                out[lab["packet_id"]] = lab
    return out


def gate1_consensus(g1: Path) -> dict[str, dict]:
    """Gate 1 final consensus per model packet, same rule as ``quality_gate_report.py``."""
    review = g1 / "review"
    mapping = json.loads((review / "mapping.json").read_text())
    order = {"incorrect": 0, "partial": 1, "correct": 2}

    def success(lab: dict) -> bool | None:
        if lab["outcome"] == "unjudgeable":
            return None
        return lab["outcome"] == "correct" and lab["process"] != "violation"

    A, B = load_gate1_labels(review, "A"), load_gate1_labels(review, "B")
    adj = {}
    f = review / "adjudication.jsonl"
    if f.is_file():
        for x in f.read_text().splitlines():
            if x.strip():
                lab = json.loads(x)
                adj[lab["packet_id"]] = lab
    out = {}
    for pid in set(A) & set(B):
        if mapping[pid]["configuration"].startswith("control:"):
            continue
        a, b = A[pid], B[pid]
        sa, sb = success(a), success(b)
        if pid in adj:
            out[pid] = adj[pid]
        elif sa == sb and sa is not None and a["outcome"] == b["outcome"]:
            out[pid] = a
        elif sa == sb and sa is not None:
            out[pid] = a if order.get(a["outcome"], 0) <= order.get(b["outcome"], 0) else b
    return out


def g1_solved(c: dict | None) -> bool | None:
    return None if c is None or c["outcome"] == "unjudgeable" else c["outcome"] == "correct"


def mcnemar(b: int, c: int) -> float:
    """Exact two-sided McNemar p-value on the discordant counts."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2**n)


def gate1_rows(g1: Path) -> tuple[dict, dict[str, str]]:
    """Gate 1 hybrid model rows of the target checkpoint, validated, and the file hashes."""
    rows: dict = {}
    hashes = {}
    for f, arm in (
        (g1 / "scores" / "scores.jsonl", MODEL_ARMS[0]),
        (g1 / "scores-native" / "scores.jsonl", MODEL_ARMS[1]),
    ):
        text, h = read_hashed(f)
        hashes[str(f)] = h
        for n, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            r = json.loads(line, parse_float=Decimal)
            if r["control"] != arm or r.get("backend") != "hybrid":
                continue
            if r.get("status") not in STATUSES:
                raise SystemExit(f"{f}:{n} unknown status {r.get('status')!r}")
            if r["status"] == "scored" and not is_score(r.get("score")):
                raise SystemExit(f"{f}:{n} scored row with invalid score")
            key = (arm, r["record_id"])
            if key in rows:
                raise SystemExit(f"gate 1 duplicate row {key}")
            rows[key] = r
    return rows, hashes


def stage_transfer(
    g: Path,
    g1: Path,
    decl_dir: Path,
    draws: int,
    seed: int,
    vm_hash: str | None,
    protocol: Path,
) -> None:
    vm, h = read_viewmap(g, vm_hash, protocol)
    text, _ = read_hashed(g / "report.json")
    rep = json.loads(text)
    if rep["view_map_sha256"] != h:
        raise SystemExit("report.json was built from a different view map")
    bound = Bound(g, decl_dir)
    bound.verify(vm["inputs"])
    fz = frozen_with_bound(g, bound)
    verify_refs(g, vm)  # before any gate 1 or natural model file is opened (A6.2)
    vmap = vm["cells"]
    final = fz.final
    mapping = bound.objs["review/mapping.json"]
    # abstract side (gate 1, hybrid backend only)
    g1_map = json.loads((g1 / "review" / "mapping.json").read_text())
    g1_cons = gate1_consensus(g1)
    g1_view = json.loads((g1 / "view-choice.json").read_text())
    g1r, g1_hashes = gate1_rows(g1)
    abstract = {}
    for pid, m in g1_map.items():
        if m["configuration"] != CFG:
            continue
        rid, fam_ = m["record_id"], m["family"]
        for arm in MODEL_ARMS:
            if (arm, rid) not in g1r:
                raise SystemExit(f"gate 1 score row missing: {arm} {rid}")
        if fam_ not in g1_view:
            raise SystemExit(f"gate 1 view choice missing for {fam_}")
        r = g1r[(MODEL_ARMS[1] if g1_view[fam_] == "native" else MODEL_ARMS[0], rid)]
        abstract[rid.split("/", 2)[2]] = {
            "family": fam_,
            "solved": g1_solved(g1_cons.get(pid)),
            "pass": exact(r["score"]) >= TAU if measurable(r) else None,
            "excluded": "abstract family format-limited (gate 1 A2)"
            if fam_ in GATE1_FORMAT_LIMITED
            else None,
        }
    bad_items, bad_cells = bound.declared()
    natural: dict = {}
    for domain in DOMAINS:
        rel = str(score_path(g, domain, "-g4").relative_to(g))
        rows, _ = domain_scores(g, bound, domain, ("-g4",), expect={rel: rep["inputs"][rel]})
        natural[domain] = {}
        for pid in model_packets(mapping, domain):
            m = mapping[pid]
            key = m["paired_item_id"]
            if key not in abstract:
                continue
            cell = vmap[f"{domain}:{m['family']}"]
            arm = MODEL_ARMS[1] if cell["view"] == "native" else MODEL_ARMS[0]
            r = rows[(arm, m["record_id"])]
            excl = None
            if (domain, m["family"]) in bad_cells or (
                domain,
                m["family"],
                m["sample"],
            ) in bad_items:
                excl = f"{domain} item declared"
            elif cell.get("format_limited"):
                excl = f"{domain} cell format-limited"
            natural[domain][key] = {
                "solved": final[pid]["solved"],
                "pass": exact(r["score"]) >= TAU if measurable(r) else None,
                "excluded": excl,
            }
    sides = {"abstract": abstract, **natural}

    def usable(keys: list[str], names: tuple[str, ...]) -> tuple[list[str], list[dict]]:
        ok, lost = [], []
        for k in keys:
            why = None
            for nm in names:
                s = sides[nm].get(k)
                if s is None:
                    why = f"no {nm} twin"
                elif s["excluded"]:
                    why = s["excluded"]
                elif s["solved"] is None:
                    why = f"{nm} review unresolved"
                elif s["pass"] is None:
                    why = f"{nm} unmeasurable"
                if why:
                    break
            if why:
                lost.append({"item": k, "reason": why})
            else:
                ok.append(k)
        return ok, lost

    keys = sorted(abstract)
    out: dict = {
        "view_map_sha256": h,
        "gate1_inputs": g1_hashes,
        "twins": len(keys),
        "domains": {},
        "mcnemar": {},
        "mcnemar_review_only": {},
    }
    for domain in DOMAINS:
        ok, lost = usable(keys, ("abstract", domain))
        a, n = sides["abstract"], sides[domain]
        rows_ = [
            {
                "item": k,
                "family": a[k]["family"],
                "d": (int(n[k]["pass"]) - int(a[k]["pass"]))
                - (int(n[k]["solved"]) - int(a[k]["solved"])),
                "score_gap": int(n[k]["pass"]) - int(a[k]["pass"]),
                "review_gap": int(n[k]["solved"]) - int(a[k]["solved"]),
            }
            for k in ok
        ]
        dv = np.array([r["d"] for r in rows_], dtype=float)
        fa = np.array([r["family"] for r in rows_])
        ci = None
        if rows_:
            rng = np.random.default_rng(seed)
            uf = np.unique(fa)
            idx = {f: np.where(fa == f)[0] for f in uf}
            boots = [
                float(np.mean(dv[np.concatenate([idx[f] for f in rng.choice(uf, size=len(uf))])]))
                for _ in range(draws)
            ]
            ci = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]
        out["domains"][domain] = {
            "n": len(rows_),
            "mean_d": float(dv.mean()) if rows_ else None,
            "ci95": ci,
            "equivalent_within_0.10": bool(ci and ge(ci[0], -0.10) and le(ci[1], 0.10)),
            "mean_score_gap": float(np.mean([r["score_gap"] for r in rows_])) if rows_ else None,
            "mean_review_gap": float(np.mean([r["review_gap"] for r in rows_])) if rows_ else None,
            "lost_by_reason": dict(Counter(x["reason"] for x in lost)),
            "lost": lost,
            "rows": rows_,
        }
    for x, y in (("abstract", "blender"), ("abstract", "photoreal"), ("blender", "photoreal")):
        ok, lost = usable(keys, (x, y))
        b = sum(sides[x][k]["solved"] and not sides[y][k]["solved"] for k in ok)
        c = sum(sides[y][k]["solved"] and not sides[x][k]["solved"] for k in ok)
        out["mcnemar"][f"{x}_vs_{y}"] = {
            "n": len(ok),
            f"solved_{x}": float(np.mean([sides[x][k]["solved"] for k in ok])) if ok else None,
            f"solved_{y}": float(np.mean([sides[y][k]["solved"] for k in ok])) if ok else None,
            f"pass_{x}": float(np.mean([sides[x][k]["pass"] for k in ok])) if ok else None,
            f"pass_{y}": float(np.mean([sides[y][k]["pass"] for k in ok])) if ok else None,
            "discordant_solved": [int(b), int(c)],
            "p_exact": mcnemar(int(b), int(c)) if ok else None,
            "lost_by_reason": dict(Counter(z["reason"] for z in lost)),
            "lost": lost,
        }
        # reviewer side only (a model property; no scorer and no scorer exclusion involved)
        ro, ro_lost = [], []
        for k in keys:
            miss = [nm for nm in (x, y) if k not in sides[nm] or sides[nm][k]["solved"] is None]
            if miss:
                ro_lost.append({"item": k, "reason": f"{'/'.join(miss)} missing or unresolved"})
            else:
                ro.append(k)
        b2 = sum(sides[x][k]["solved"] and not sides[y][k]["solved"] for k in ro)
        c2 = sum(sides[y][k]["solved"] and not sides[x][k]["solved"] for k in ro)
        out["mcnemar_review_only"][f"{x}_vs_{y}"] = {
            "n": len(ro),
            f"solved_{x}": float(np.mean([sides[x][k]["solved"] for k in ro])) if ro else None,
            f"solved_{y}": float(np.mean([sides[y][k]["solved"] for k in ro])) if ro else None,
            "discordant_solved": [int(b2), int(c2)],
            "p_exact": mcnemar(int(b2), int(c2)) if ro else None,
            "lost": ro_lost,
        }
    (g / "transfer.json").write_text(json.dumps(out, indent=1, default=num))
    summary = {
        d: {k: v for k, v in o.items() if k not in ("lost", "rows")}
        for d, o in out["domains"].items()
    }
    mc = {k: {kk: vv for kk, vv in v.items() if kk != "lost"} for k, v in out["mcnemar"].items()}
    ro_ = {
        k: {kk: vv for kk, vv in v.items() if kk != "lost"}
        for k, v in out["mcnemar_review_only"].items()
    }
    print(
        json.dumps(
            {"domains": summary, "mcnemar": mc, "mcnemar_review_only": ro_}, indent=1, default=num
        )
    )


# ----------------------------------------------------------------------------- owner
def stage_owner(g: Path, owner_labels: Path, g1: Path) -> None:
    """Owner vs AI on the owner pairs (reviewer bar 3, A1.7) and correlated errors (A1.5)."""
    fz = Frozen(g)
    pairs_text, pairs_sha = read_hashed(g / "owner-check" / "pairs.json")
    pairs = json.loads(pairs_text)
    ids = [p["pair_id"] for p in pairs]
    tuples = [(p["natural"]["packet_id"], p["abstract"]["packet_id"]) for p in pairs]
    if len(ids) != OWNER_PAIRS or len(set(ids)) != OWNER_PAIRS:
        raise SystemExit(f"pairs.json must hold {OWNER_PAIRS} distinct pairs, has {len(set(ids))}")
    nat_ids = [t[0] for t in tuples]
    abs_ids = [t[1] for t in tuples]
    if len(set(nat_ids)) != OWNER_PAIRS or len(set(abs_ids)) != OWNER_PAIRS:
        raise SystemExit("pairs.json repeats an underlying natural or abstract packet")
    final = fz.final
    for npid in nat_ids:
        if npid not in final:
            raise SystemExit(f"owner pair packet {npid} is not a frozen model packet")
    streams = {s: fz.labels(s) for s in "ABCD"}
    g1_map = json.loads((g1 / "review" / "mapping.json").read_text())
    for apid in abs_ids:
        if g1_map.get(apid, {}).get("configuration") != CFG:
            raise SystemExit(f"owner pair abstract packet {apid} is not a gate 1 {CFG} packet")
    g1_cons = gate1_consensus(g1)
    export_text, export_sha = read_hashed(owner_labels)
    owner = json.loads(export_text)  # {pair_id: {"natural": {...}, "abstract": {...}}}
    unknown = sorted(set(owner) - set(ids))
    if unknown:
        raise SystemExit(f"owner export has unknown pair ids: {unknown[:5]}")
    rows = []
    for p in pairs:
        o = owner.get(p["pair_id"])
        if not o:
            continue
        for side in ("natural", "abstract"):
            s = o.get(side) or {}
            if s.get("outcome") not in OUTCOMES:
                raise SystemExit(f"{p['pair_id']}: bad {side} outcome {s.get('outcome')!r}")
            if s.get("packet_id") != p[side]["packet_id"]:
                raise SystemExit(f"{p['pair_id']}: {side} packet id missing or mismatched")
        npid, apid = p["natural"]["packet_id"], p["abstract"]["packet_id"]
        fc = final[npid]
        rows.append(
            {
                "pair_id": p["pair_id"],
                "domain": p["natural"]["domain"],
                "owner_nat": o["natural"]["outcome"],
                "owner_nat_process": o["natural"].get("process"),
                "owner_abs": o["abstract"]["outcome"],
                "ai_nat_final_solved": fc.get("solved"),
                "ai_nat_modal_outcome4": fc.get("outcome4"),
                "ai_abs_solved": g1_solved(g1_cons.get(apid)),
                "streams": {s: verdict(streams[s].get(npid)) for s in "ABCD"},
            }
        )
    ai_pos = sum(final[n].get("solved") is True for n in nat_ids)
    out: dict = {
        "inputs": {
            "owner-check/pairs.json": pairs_sha,
            "review/LABELS-FROZEN": fz.receipt_sha,
            "review/final-consensus.json": fz.final_sha,
            "owner_export": export_sha,
        },
        "labelled": len(rows),
        "of": len(pairs),
        "ai_positive_natural_items": ai_pos,
        "second_sample_due": ai_pos < 8,
    }

    def agree(key_o: str, key_ai: str, sub: list[dict]) -> dict:
        z = [
            (r[key_o] == "correct", r[key_ai])
            for r in sub
            if r[key_o] != "unjudgeable" and r[key_ai] is not None
        ]
        res = {
            "owner_unjudgeable": sum(r[key_o] == "unjudgeable" for r in sub),
            "ai_unresolved": sum(r[key_ai] is None for r in sub),
            "n": len(z),
        }
        if not z:
            return res
        yv = np.array([a for a, _ in z], dtype=bool)
        sv = np.array([b for _, b in z], dtype=bool)
        k = int(sum(a == b for a, b in z))
        res.update(
            agree=k,
            raw=k / len(z),
            kappa=num(kappa(yv, sv)),
            owner_solved_ai_not=int(sum(a and not b for a, b in z)),
            ai_solved_owner_not=int(sum(b and not a for a, b in z)),
        )
        return res

    out["natural"] = {"all": agree("owner_nat", "ai_nat_final_solved", rows)}
    for d in DOMAINS:
        out["natural"][d] = agree(
            "owner_nat", "ai_nat_final_solved", [r for r in rows if r["domain"] == d]
        )
    out["abstract"] = agree("owner_abs", "ai_abs_solved", rows)
    out["confusion_natural"] = {
        d: dict(
            Counter(
                f"owner={r['owner_nat']}|ai_modal={r['ai_nat_modal_outcome4']}"
                for r in rows
                if r["domain"] == d
            )
        )
        for d in DOMAINS
    }
    # reviewer bar 3: decided only once all pairs are labelled; raw agreement >= 0.8, exact
    nat = out["natural"]["all"]
    if len(rows) < OWNER_PAIRS:
        out["anchor"] = {"status": "pending", "reason": f"{len(rows)}/{OWNER_PAIRS} pairs labelled"}
    elif nat.get("n", 0) == 0:
        out["anchor"] = {"status": "pending", "reason": "no comparable natural items"}
    else:
        ok = 5 * nat["agree"] >= 4 * nat["n"]
        out["anchor"] = {"status": "pass" if ok else "fail", "raw": nat["raw"], "n": nat["n"]}
    # correlated errors, owner as truth, natural side
    wrong: dict = {s: [] for s in "ABCD"}
    for r in rows:
        if r["owner_nat"] == "unjudgeable":
            continue
        t = r["owner_nat"] == "correct"
        for s in "ABCD":
            v = r["streams"][s]
            wrong[s].append(None if v is None else v != t)
    cond = []
    for a in "AB":
        for c in "CD":
            z = [(x, w) for x, w in zip(wrong[a], wrong[c]) if x is not None and w is not None]
            cw = [w for x, w in z if x]
            cond.append(
                {
                    "pair": a + c,
                    "n": len(z),
                    "p_codex_wrong": float(np.mean([w for _, w in z])) if z else None,
                    "n_claude_wrong": len(cw),
                    "p_codex_wrong_given_claude_wrong": float(np.mean(cw)) if cw else None,
                }
            )
    out["conditional_errors"] = cond
    pairs6, rhos, undefined = {}, [], []
    for i, a in enumerate("ABCD"):
        for c in "ABCD"[i + 1 :]:
            z = np.array(
                [(x, w) for x, w in zip(wrong[a], wrong[c]) if x is not None and w is not None],
                dtype=float,
            )
            if len(z) < 3 or z[:, 0].std() == 0 or z[:, 1].std() == 0:
                pairs6[a + c] = {
                    "n": int(len(z)),
                    "rho": None,
                    "reason": "fewer than 3 items or no error variance",
                }
                undefined.append(a + c)
            else:
                rho = float(np.corrcoef(z[:, 0], z[:, 1])[0, 1])
                pairs6[a + c] = {"n": int(len(z)), "rho": rho}
                rhos.append(rho)
    out["error_correlations"] = pairs6
    if undefined:
        out["kish_effective_votes"] = None
        out["kish_note"] = f"undefined: {len(undefined)} of 6 stream pairs have no estimable rho"
    else:
        rho_bar = min(1.0, max(0.0, float(np.mean(rhos))))
        out["error_correlation_mean"] = float(np.mean(rhos))
        out["kish_effective_votes"] = 4 / (1 + 3 * rho_bar)
    out["rows"] = rows
    (g / "owner.json").write_text(json.dumps(out, indent=1, default=num))
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1, default=num))


def main() -> None:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument(
        "stage", choices=["freeze", "reliability", "owner", "viewmap", "agreement", "transfer"]
    )
    p.add_argument("--gate", type=Path, required=True)
    p.add_argument(
        "--declarations",
        type=Path,
        default=Path("/mnt/win2/kkokate/svcl-projects/VBVR-EvalKit-natural/docs/natural-adapters"),
    )
    p.add_argument("--gate1", type=Path, default=None, help="gate 1 folder (default: sibling)")
    p.add_argument("--owner-labels", type=Path, default=None)
    p.add_argument("--view-map-sha256", default=None)
    p.add_argument("--protocol", type=Path, default=PROTOCOL, help=argparse.SUPPRESS)
    p.add_argument("--draws", type=int, default=2000)
    p.add_argument("--seed", type=int, default=20261130)
    args = p.parse_args()
    g1 = args.gate1 or args.gate.parent / "gate1"
    if args.stage == "freeze":
        stage_freeze(args.gate)
    elif args.stage == "reliability":
        stage_reliability(args.gate, args.draws, args.seed)
    elif args.stage == "owner":
        if args.owner_labels is None:
            raise SystemExit("--owner-labels is required")
        stage_owner(args.gate, args.owner_labels, g1)
    elif args.stage == "viewmap":
        stage_viewmap(args.gate, args.declarations)
    elif args.stage == "agreement":
        stage_agreement(
            args.gate, args.declarations, args.draws, args.seed, args.view_map_sha256, args.protocol
        )
    else:
        stage_transfer(
            args.gate,
            g1,
            args.declarations,
            args.draws,
            args.seed,
            args.view_map_sha256,
            args.protocol,
        )


if __name__ == "__main__":
    main()
