"""Copy planned shard files into a run's job folder on the PVC (run inside the cluster).

Usage::

    .venv/bin/python scripts/blender_train/stage_shards.py --plan bulk1 --run bulk2 \
        --families G-13,O-10 --shards 2-99 [--skip-done bulk1]

Copies ``outputs/blender-train-1m/bulk/<plan>/jobs/<stem>.jsonl.gz`` for the chosen families and
shard indices to ``/outputs/blender-train-1m/runs/<run>/jobs/``, skipping shards already done
in ``--skip-done`` runs, with a thread pool (CephFS copies are latency-bound).
"""

from __future__ import annotations

import argparse
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PLAN = Path("outputs/blender-train-1m/bulk")
RUNS = Path("/outputs/blender-train-1m/runs")


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--families", required=True)
    ap.add_argument("--shards", default="0-99")
    ap.add_argument("--skip-done", default="")
    ap.add_argument("--threads", type=int, default=32)
    a = ap.parse_args()
    lo, hi = (int(x) for x in a.shards.split("-"))
    done = set()
    for r in filter(None, a.skip_done.split(",")):
        done |= {p.stem for p in (RUNS / r / "done").glob("*.json")}
    src = PLAN / a.plan / "jobs"
    dst = RUNS / a.run / "jobs"
    dst.mkdir(parents=True, exist_ok=True)
    todo = []
    for fam in a.families.split(","):
        for f in src.glob(f"*_{fam}_*.jsonl.gz"):
            stem = f.name[: -len(".jsonl.gz")]
            if lo <= int(stem.rsplit("_", 1)[1]) <= hi and stem not in done:
                todo.append(f)

    def copy(f: Path) -> None:
        tmp = dst / (f.name + ".tmp")
        shutil.copyfile(f, tmp)
        tmp.replace(dst / f.name)

    with ThreadPoolExecutor(a.threads) as ex:
        list(ex.map(copy, todo))
    print(f"staged {len(todo)} shards to {dst} (skipped {len(done)} done stems)")


if __name__ == "__main__":
    main()
