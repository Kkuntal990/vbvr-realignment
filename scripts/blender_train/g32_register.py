"""G-32 defect register and road-plan census over all 10,000 clips (run on a cluster CPU pod).

Counts the source drawing defects (``edge_through_node``, ``crossing_edges``), tied routes,
and the clips the natural design refuses because no road plan exists
(:func:`think_gen.blender_train.adapters.g32.road_plan`), plus the bridges, offset and curved
roads the plans use. ``--set NAME=VALUE`` overrides a planner constant for a what-if census.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/cluster_run.py --name g32-reg \
        --cpu 8 -- .venv/bin/python scripts/blender_train/g32_register.py --workers 8 \
        --out <scratch>/g32_register.json
"""

from __future__ import annotations

import argparse
import collections
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train.adapters import g32
from think_gen.blender_train.params import iter_family

OVERRIDES: dict = {}


def _init(over: dict) -> None:
    for k, v in over.items():
        setattr(g32, k, v)


def one(clip) -> dict:  # noqa: ANN001
    """Census row for one clip."""
    rec = g32.build(clip)
    plan = g32.road_plan(rec.scene)
    return {
        "id": clip.clip_id,
        "flags": rec.flags,
        "moves": rec.answer["moves"],
        "plan": plan is not None,
        "bridges": sum(v[3] for v in plan.values()) if plan else None,
        "offset_roads": sum(v[0] == "straight" and (v[1] or v[2]) for v in plan.values())
        if plan
        else None,
        "curved_roads": sum(v[0] == "curve" for v in plan.values()) if plan else None,
    }


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int, default=10000)
    ap.add_argument("--set", action="append", default=[], help="NAME=VALUE planner override")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    over = {}
    for kv in a.set:
        k, v = kv.split("=", 1)
        over[k] = tuple(float(x) for x in v.split(",")) if "," in v else float(v)
    clips = list(iter_family("G-32"))[: a.limit]
    with ProcessPoolExecutor(a.workers, initializer=_init, initargs=(over,)) as ex:
        rows = list(ex.map(one, clips, chunksize=20))
    flags: collections.Counter = collections.Counter(f for r in rows for f in r["flags"])
    planned = [r for r in rows if r["plan"]]
    out = {
        "clips": len(rows),
        "overrides": over,
        "flags": dict(flags),
        "refused_no_road_plan": len(rows) - len(planned),
        "bridges": dict(collections.Counter(r["bridges"] for r in planned)),
        "clips_with_offset_roads": sum(r["offset_roads"] > 0 for r in planned),
        "clips_with_curved_roads": sum(r["curved_roads"] > 0 for r in planned),
        "curved_roads": sum(r["curved_roads"] for r in planned),
        "refused_ids": [r["id"] for r in rows if not r["plan"]],
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k != "refused_ids"}))


if __name__ == "__main__":
    main()
