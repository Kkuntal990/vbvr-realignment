"""O-24 physics refusal rate: run only the design's Bullet simulation and outcome check.

The O-24 design refuses a clip (raises) when the simulated cascade differs from the record.
This measures how often that happens on a seeded sample of the 10,000 records without
rendering anything: one CPU-only Job runs Blender headless over the sample, calling
``designs.o24.layout``, ``simulate`` and ``check_outcome`` per record.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o24_sim_check.py submit \
        --run o24-sim1 --n 200 --parallel 4
    PYTHONPATH=src .venv/bin/python scripts/blender_train/o24_sim_check.py fetch --run o24-sim1

``fetch`` prints the refusal rate and reasons and writes
``outputs/blender-train-1m/sim/<run>.json``; delete the Job afterwards
(``kubectl delete job -n svcl-self-improve bt-<run>``).
"""

from __future__ import annotations

import argparse
import collections
import json
import logging
import random
import subprocess
from pathlib import Path

from think_gen.blender_train import adapters, cluster
from think_gen.blender_train.params import iter_family

logger = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[2]
REMOTE = f"{cluster.REMOTE}/sim"

# Runs inside Blender: one result line per record (refused or not, with the reason).
DRIVER = r"""
import json, sys, time, traceback
sys.path.insert(0, "/tmp/bt/src/src")
from think_gen.blender_train.blender import runtime
from think_gen.blender_train.blender.designs import o24
from think_gen.blender_train.record import TaskRecord
jobs, out = sys.argv[sys.argv.index("--") + 1 :]
M = {"maple": None, "black": None}
with open(out, "w") as fh:
    for line in open(jobs):
        rec = TaskRecord.from_dict(json.loads(line))
        runtime.reset_scene()
        t0 = time.time()
        row = {"clip": rec.clip_id, "answer": rec.answer["last_fallen_index"],
               "pieces": len(rec.scene["xs"])}
        try:
            pos = o24.layout(rec)
            poses, onset = o24.simulate(rec, pos, M)
            row["tilt_final"] = {p: round(o24.tilt_deg(poses[-1][p][1]), 1) for p in pos}
            row["onset"] = onset
            row.update(o24.check_outcome(rec, pos, poses, onset))
            row["ok"] = True
        except Exception as e:  # noqa: BLE001
            row["ok"] = False
            row["reason"] = repr(e)[:300]
        row["seconds"] = round(time.time() - t0, 2)
        fh.write(json.dumps(row) + "\n")
        fh.flush()
        print("SIM", row["clip"], row["ok"], row.get("reason", ""), flush=True)
"""

POD_SCRIPT = """set -euo pipefail
W=/tmp/bt; mkdir -p $W/blender $W/src
echo "$BUNDLE_SHA  $REMOTE_ROOT/bundle/$BUNDLE_SHA/src.tar.gz" | sha256sum -c - >/dev/null
tar -xzf $REMOTE_ROOT/bundle/$BUNDLE_SHA/src.tar.gz -C $W/src
echo "$LIBS_SHA  $LIBS_TAR" | sha256sum -c - >/dev/null
tar -xzf $LIBS_TAR -C / && ldconfig
tar -xJf $BLENDER_TAR -C $W/blender --strip-components=1
printf '%s' "$DRIVER" > $W/driver.py
I=${JOB_COMPLETION_INDEX}
mkdir -p $SIM_DIR/results
$W/blender/blender -b -t 2 --python-exit-code 1 --python $W/driver.py -- \
    $SIM_DIR/jobs/$(printf %05d $I).jsonl $SIM_DIR/results/$(printf %05d $I).jsonl
"""


def sample_ids(n: int, seed: int) -> list[str]:
    """A seeded sample of clip ids, stratified over the answer (2-10)."""
    by_answer: dict[int, list[str]] = collections.defaultdict(list)
    for c in iter_family("O-24"):
        by_answer[int(c.parameters["answer"])].append(c.clip_id)
    rng = random.Random(seed)
    per = max(1, n // len(by_answer))
    ids = []
    for a in sorted(by_answer):
        ids += rng.sample(by_answer[a], min(per, len(by_answer[a])))
    return sorted(ids)


def manifest(run: str, sha: str, parallel: int) -> dict:
    """CPU-only Indexed Job (no GPU, no priority class, no tolerations)."""
    env = {
        "REMOTE_ROOT": cluster.REMOTE,
        "SIM_DIR": f"{REMOTE}/{run}",
        "BUNDLE_SHA": sha,
        "BLENDER_TAR": cluster.BLENDER_TAR,
        "LIBS_TAR": cluster.LIBS_TAR,
        "LIBS_SHA": cluster.LIBS_SHA,
        "DRIVER": DRIVER,
    }
    res = {"cpu": "2", "memory": "4Gi", "ephemeral-storage": "8Gi"}
    return {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {"name": f"bt-{run}"[:63], "namespace": cluster.NS},
        "spec": {
            "completionMode": "Indexed",
            "completions": parallel,
            "parallelism": parallel,
            "backoffLimit": 2,
            "activeDeadlineSeconds": 3 * 3600,
            "ttlSecondsAfterFinished": 3 * 24 * 3600,
            "template": {
                "metadata": {"labels": {"app": "blender-train-sim", "run": run}},
                "spec": {
                    "restartPolicy": "Never",
                    "affinity": {
                        "nodeAffinity": {
                            "requiredDuringSchedulingIgnoredDuringExecution": {
                                "nodeSelectorTerms": [
                                    {
                                        "matchExpressions": [
                                            {
                                                "key": "kubernetes.io/hostname",
                                                "operator": "NotIn",
                                                "values": cluster.BAD_HOSTS,
                                            }
                                        ]
                                    }
                                ]
                            }
                        }
                    },
                    "containers": [
                        {
                            "name": "sim",
                            "image": "pytorch/pytorch:2.4.0-cuda12.4-cudnn9-devel",
                            "command": ["bash", "-lc", POD_SCRIPT],
                            "env": [{"name": k, "value": v} for k, v in env.items()],
                            "resources": {"requests": res, "limits": res},
                            "volumeMounts": [{"name": "outputs", "mountPath": "/outputs"}],
                        }
                    ],
                    "volumes": [
                        {
                            "name": "outputs",
                            "persistentVolumeClaim": {"claimName": "think-gen-outputs-pvc"},
                        }
                    ],
                },
            },
        },
    }


def submit(a: argparse.Namespace) -> None:
    """Build the sample's records, stage them and the bundle, start the Job."""
    ids = sample_ids(a.n, a.seed)
    recs = [adapters.build(c).to_dict() for c in iter_family("O-24", ids=set(ids))]
    shards = [recs[i :: a.parallel] for i in range(a.parallel)]
    sha = cluster.stage_bundle(ROOT)
    for i, shard in enumerate(shards):
        body = "\n".join(json.dumps(r, separators=(",", ":")) for r in shard) + "\n"
        cluster.pvc_write(f"{REMOTE}/{a.run}/jobs/{i:05d}.jsonl", body.encode())
    m = manifest(a.run, sha, a.parallel)
    subprocess.run(
        ["kubectl", "apply", "-f", "-"], input=json.dumps(m).encode(), check=True
    )  # namespace is in the manifest
    logger.info("submitted %s: %d records in %d shards", a.run, len(recs), len(shards))


def fetch(a: argparse.Namespace) -> None:
    """Collect results and report the refusal rate."""
    text = cluster.kubectl(
        "exec", cluster.POD, "--", "sh", "-c", f"cat {REMOTE}/{a.run}/results/*.jsonl"
    )
    rows = [json.loads(x) for x in text.splitlines() if x.strip()]
    refused = [r for r in rows if not r["ok"]]
    reasons = collections.Counter(r["reason"].split(":")[0][:80] for r in refused)
    by_answer = collections.Counter((r["answer"], r["ok"]) for r in rows)
    report = {
        "run": a.run,
        "records": len(rows),
        "refused": len(refused),
        "refusal_rate": round(len(refused) / max(1, len(rows)), 4),
        "reasons": dict(reasons),
        "by_answer": {f"{k[0]}:{'ok' if k[1] else 'refused'}": v for k, v in by_answer.items()},
        "min_gap_clearance": min((r["gap_clearance"] for r in rows if r["ok"]), default=None),
        "seconds_mean": round(sum(r["seconds"] for r in rows) / max(1, len(rows)), 2),
        "refused_clips": [[r["clip"], r["reason"]] for r in refused],
    }
    out = ROOT / "outputs/blender-train-1m/sim" / f"{a.run}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({**report, "rows": rows}, indent=1) + "\n")
    print(json.dumps(report, indent=1))


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["submit", "fetch"])
    ap.add_argument("--run", required=True)
    ap.add_argument("--n", type=int, default=180)
    ap.add_argument("--seed", type=int, default=20261122)
    ap.add_argument("--parallel", type=int, default=4)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    submit(a) if a.action == "submit" else fetch(a)


if __name__ == "__main__":
    main()
