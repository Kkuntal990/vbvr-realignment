"""Per-pod utilisation of a bulk run against the Nautilus policy, from ``podstats/*.json``.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/bulk_podstats.py --run bulk2

Each running pod rewrites ``runs/<run>/podstats/<pod>.json`` every minute (bulk_worker.py):
whole-life and 20-min GPU utilisation, CPU cores and memory against its requests. A row is
flagged when GPU < 40 % or CPU/memory < 20 % of the request (the policy bars).
"""

from __future__ import annotations

import argparse
import json
import logging
import statistics as st

from think_gen.blender_train import cluster

logger = logging.getLogger(__name__)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--all", action="store_true", help="include pods that have exited")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    d = f"{cluster.REMOTE}/runs/{a.run}/podstats"
    raw = cluster.kubectl(
        "exec", cluster.POD, "--", "sh", "-c", f"cat {d}/*.json 2>/dev/null || true"
    )
    rows = [json.loads(x) for x in raw.splitlines() if x.strip()]
    if not a.all:
        rows = [r for r in rows if r["state"] not in ("exit",)]
    flagged = 0
    for r in sorted(rows, key=lambda r: r.get("gpu_util_window") or 0):
        bad = []
        for k, bar in (("gpu_util_lifetime", 40), ("gpu_util_window", 40)):
            if (r.get(k) or 0) < bar:
                bad.append(k.replace("gpu_util_", "gpu_"))
        for k in ("cpu_frac", "mem_frac"):
            if r.get(k) is not None and r[k] < 0.20:
                bad.append(k)
        flagged += bool(bad)
        print(
            f"{r['pod'][-14:]:>14} {r['gpu'][:22]:<22} {r['state']:<5} lanes {r['lanes']} "
            f"gpu life {r['gpu_util_lifetime']!s:>5} 20m {r['gpu_util_window']!s:>5} "
            f"cpu {r['cpu_frac']!s:>5} mem {r['mem_frac']!s:>5} "
            f"up {r['uptime_s'] // 60:>4}m {' '.join(bad)}"
        )
    life = [r["gpu_util_lifetime"] for r in rows if r.get("gpu_util_lifetime") is not None]
    if life:
        print(f"pods {len(rows)}  flagged {flagged}  gpu lifetime mean {st.mean(life):.1f} "
              f"min {min(life):.1f}")  # fmt: skip


if __name__ == "__main__":
    main()
