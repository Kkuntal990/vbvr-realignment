#!/usr/bin/env python3
"""Split render units into disjoint, independently sharded unit files for parallel job lanes.

``units.json`` shards every render unit for one job. When two lanes run at once (a CPU Job and
a GPU Job, or a verification slice before production), each needs its own unit file so no unit
is ever rendered by two pods: this tool filters render units, assigns them to lanes by cost
share, re-shards each lane with greedy largest-first balancing, and writes one file per lane.
The ``state`` section is copied unchanged.

Selection filters apply before splitting: ``--families``, ``--samples``, ``--domains``,
``--exclude-units`` (a file of unit ids, one per line, e.g. already verified) and ``--max-units``.

Example:
    python scripts/bench500/split_units.py --units outputs/bench500-blender/units/units.json \
        --lane cpu=0.8:100 --lane gpu=0.2:24 --out-dir outputs/bench500-blender/units
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def shard(units: list[dict[str, Any]], k: int) -> tuple[list[dict[str, Any]], list[float]]:
    """Assign units to k shards, largest cost first to the least-loaded shard.

    Args:
        units: Render units with a ``cost`` field.
        k: Number of shards.

    Returns:
        The units with ``shard`` set, and the per-shard cost totals.
    """
    loads = [0.0] * k
    out = []
    for u in sorted(units, key=lambda x: -x["cost"]):
        i = min(range(k), key=lambda j: loads[j])
        loads[i] += u["cost"]
        out.append({**u, "shard": i})
    return out, loads


def parse_lane(text: str) -> tuple[str, float, int]:
    """Parse ``name=share:shards``.

    Args:
        text: Lane spec such as ``cpu=0.8:100``.

    Returns:
        Lane name, cost share and shard count.
    """
    name, rest = text.split("=", 1)
    share, shards = rest.split(":", 1)
    return name, float(share), int(shards)


def main() -> None:
    """Write one unit file per lane."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--units", type=Path, required=True)
    ap.add_argument("--lane", action="append", required=True, help="name=share:shards")
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--prefix", default="units-")
    ap.add_argument("--families", default="")
    ap.add_argument("--samples", default="")
    ap.add_argument("--domains", default="")
    ap.add_argument("--exclude-units", type=Path)
    ap.add_argument("--max-units", type=int, default=0)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    doc = json.loads(args.units.read_text())
    units = doc["render"]["units"]
    if args.families:
        keep = set(args.families.split(","))
        units = [u for u in units if u["family"] in keep]
    if args.samples:
        keep = set(args.samples.split(","))
        units = [u for u in units if u["sample"] in keep]
    if args.domains:
        keep = {int(d) for d in args.domains.split(",")}
        units = [u for u in units if int(u["domain_index"]) in keep]
    if args.exclude_units and args.exclude_units.exists():
        drop = {
            line.strip() for line in args.exclude_units.read_text().splitlines() if line.strip()
        }
        units = [u for u in units if u["id"] not in drop]
    if args.max_units:
        units = sorted(units, key=lambda u: u["id"])[: args.max_units]

    lanes = [parse_lane(t) for t in args.lane]
    total_share = sum(s for _, s, _ in lanes)
    total_cost = sum(u["cost"] for u in units)
    # Hand units to lanes largest first, each to the lane furthest below its cost target.
    targets = {n: total_cost * s / total_share for n, s, _ in lanes}
    got: dict[str, list[dict[str, Any]]] = {n: [] for n, _, _ in lanes}
    spent = {n: 0.0 for n, _, _ in lanes}
    for u in sorted(units, key=lambda x: -x["cost"]):
        name = max(targets, key=lambda n: targets[n] - spent[n])
        got[name].append(u)
        spent[name] += u["cost"]

    args.out_dir.mkdir(parents=True, exist_ok=True)
    for name, _share, k in lanes:
        sharded, loads = shard(got[name], k)
        lane_doc = dict(doc)
        lane_doc["render"] = {
            **{key: val for key, val in doc["render"].items() if key != "units"},
            "units": sharded,
            "num_shards": k,
            "units_total": len(sharded),
            "cost_total": sum(loads),
            "shard_costs": loads,
            "shard_units": [sum(1 for u in sharded if u["shard"] == i) for i in range(k)],
            "max_over_mean": (max(loads) / (sum(loads) / k)) if sum(loads) else 0.0,
        }
        lane_doc["lane"] = {"name": name, "filters": vars(args) | {"units": str(args.units)}}
        lane_doc["lane"]["filters"] = {
            key: str(val) for key, val in lane_doc["lane"]["filters"].items()
        }
        path = args.out_dir / f"{args.prefix}{name}.json"
        path.write_text(json.dumps(lane_doc))
        logger.info(
            "%s: %d units, %d shards, cost %.3g, max/mean %.3f -> %s",
            name,
            len(sharded),
            k,
            sum(loads),
            lane_doc["render"]["max_over_mean"],
            path,
        )


if __name__ == "__main__":
    main()
