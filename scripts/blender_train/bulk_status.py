"""Progress and gate status of a bulk run, from the per-shard ``done`` summaries.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/bulk_status.py --run bulk1 [--json]

Per family: shards done / staged, clips passed / failed / refused, pass rate over rendered
clips, clips with a blind control, top failure reasons and refusals, seconds per clip, GPU
utilisation. Gate G4 (pilot = shards 0-1): pass rate >= 98 % of rendered clips and no clip
with a blind control. Gate G6 (bulk): rolling pass rate over the last 5 shards >= 98 %.
"""

from __future__ import annotations

import argparse
import io
import json
import tarfile
from collections import Counter, defaultdict

from think_gen.blender_train import cluster

G4_MIN = 0.98


def read_done(run: str) -> tuple[dict[str, dict], list[str]]:
    """``{stem: summary}`` of finished shards and the list of staged shard stems."""
    root = f"{cluster.REMOTE}/runs/{run}"
    sh = f"cd {root} && tar -cf - done 2>/dev/null; true"
    data = cluster_bytes(["exec", cluster.POD, "--", "sh", "-c", sh])
    done = {}
    if data:
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            for m in t.getmembers():
                if m.isfile() and m.name.endswith(".json"):
                    stem = m.name.split("/")[-1][: -len(".json")]
                    done[stem] = json.loads(t.extractfile(m).read())
    staged = cluster.kubectl("exec", cluster.POD, "--", "sh", "-c", f"ls {root}/jobs").split()
    return done, [s[: -len(".jsonl.gz")] for s in staged if s.endswith(".jsonl.gz")]


def cluster_bytes(args: list[str]) -> bytes:
    """kubectl output as bytes."""
    import subprocess

    r = subprocess.run(["kubectl", "-n", cluster.NS, *args], capture_output=True, check=False)
    return r.stdout


def summarise(done: dict[str, dict], staged: list[str]) -> dict[str, dict]:
    """Per-family aggregates and gate verdicts."""
    fam_staged: Counter = Counter(s.split("_")[1] for s in staged)
    by: dict[str, list[tuple[int, dict]]] = defaultdict(list)
    for stem, s in done.items():
        _, fam, idx = stem.split("_")
        by[fam].append((int(idx), s))
    out = {}
    for fam in sorted(set(fam_staged) | set(by)):
        rows = sorted(by.get(fam, []), key=lambda x: x[0])
        tot = Counter(
            {k: 0 for k in ("clips", "passed", "failed", "refused", "blind", "video_bytes")}
        )
        reasons, refusals = Counter(), Counter()
        secs, utils = [], []
        for _, s in rows:
            for k in ("clips", "passed", "failed", "refused", "blind", "video_bytes"):
                tot[k] += s.get(k, 0)
            reasons.update(s.get("reasons", {}))
            refusals.update(s.get("refusals", {}))
            if s.get("clip_seconds"):
                secs.append(s["clip_seconds"])
            if s.get("gpu_util_mean") is not None:
                utils.append(s["gpu_util_mean"])
        rendered = tot["passed"] + tot["failed"]
        pilot = [s for i, s in rows if i <= 1]
        p_pass = sum(s.get("passed", 0) for s in pilot)
        p_rend = sum(s.get("passed", 0) + s.get("failed", 0) for s in pilot)
        g4 = None
        if len(pilot) == min(2, fam_staged[fam] or 2) and p_rend:
            g4 = p_pass / p_rend >= G4_MIN and not sum(s.get("blind", 0) for s in pilot)
        last = rows[-5:]
        l_rend = sum(s.get("passed", 0) + s.get("failed", 0) for _, s in last)
        rolling = sum(s.get("passed", 0) for _, s in last) / l_rend if l_rend else None
        out[fam] = {
            "shards_done": len(rows),
            "shards_staged": fam_staged[fam],
            **tot,
            "pass_rate": round(tot["passed"] / rendered, 4) if rendered else None,
            "pilot_pass_rate": round(p_pass / p_rend, 4) if p_rend else None,
            "G4": g4,
            "rolling5": round(rolling, 4) if rolling is not None else None,
            "G6_ok": None if rolling is None else rolling >= G4_MIN,
            "top_reasons": reasons.most_common(4),
            "top_refusals": refusals.most_common(3),
            "clip_seconds": round(sum(secs) / len(secs), 1) if secs else None,
            "gpu_util": round(sum(utils) / len(utils), 1) if utils else None,
        }
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    done, staged = read_done(a.run)
    fams = summarise(done, staged)
    if a.json:
        print(json.dumps(fams, indent=1))
        return
    tot = Counter()
    for f, s in fams.items():
        if not s["shards_done"]:
            continue
        for k in ("shards_done", "shards_staged", "clips", "passed", "failed", "refused", "blind"):
            tot[k] += s.get(k, 0) if isinstance(s.get(k, 0), int) else 0
        print(
            f"{f:6s} shards {s['shards_done']:3d}/{s['shards_staged']:3d}  clips {s['clips']:5d}"
            f"  pass {s['passed']:5d} fail {s['failed']:4d} refused {s['refused']:4d}"
            f"  rate {s['pass_rate']}  G4 {s['G4']}  roll5 {s['rolling5']}  blind {s['blind']}"
            f"  s/clip {s['clip_seconds']}  gpu {s['gpu_util']}  {s['top_reasons'][:2]}"
            f"  {s['top_refusals'][:1]}"
        )
    print("TOTAL", dict(tot))


if __name__ == "__main__":
    main()
