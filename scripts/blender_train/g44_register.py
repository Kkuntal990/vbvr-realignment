"""G-44 defect register and layout census over all 10,000 clips (run on a cluster CPU pod).

Counts, per clip: the source drawing defect ``edge_under_node`` (an edge passes within a
node disc it does not join), routes of every length, and the natural design's tube-plan
problems (:func:`think_gen.blender_train.adapters.g44.tube_plan`), which the design refuses.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/cluster_run.py --name g44-reg \
        --cpu 8 -- .venv/bin/python scripts/blender_train/g44_register.py --workers 8 \
        --out <scratch>/g44_register.json
"""

from __future__ import annotations

import argparse
import collections
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train.adapters import g44
from think_gen.blender_train.params import iter_family


def one(clip) -> dict:  # noqa: ANN001
    """Census row for one clip."""
    rec = g44.build(clip)
    tubes, problems = g44.tube_plan(rec.scene)
    return {
        "id": clip.clip_id,
        "moves": rec.answer["moves"],
        "nodes": len(rec.scene["nodes"]),
        "edge_under_node": rec.scene["edge_under_node"],
        "detours": sum(len(p) > 2 for p in tubes.values()),
        "problems": problems,
    }


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int, default=10000)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    clips = list(iter_family("G-44"))[: a.limit]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(one, clips, chunksize=50))
    kinds: collections.Counter = collections.Counter()
    for r in rows:
        for p in r["problems"]:
            kinds[" ".join(w for w in p.split() if not any(c.isdigit() for c in w))] += 1
    refused = [r["id"] for r in rows if r["problems"]]
    out = {
        "clips": len(rows),
        "edge_under_node_clips": sum(r["edge_under_node"] > 0 for r in rows),
        "moves": dict(collections.Counter(r["moves"] for r in rows)),
        "clips_with_detour": sum(r["detours"] > 0 for r in rows),
        "refused": len(refused),
        "problem_kinds": dict(kinds),
        "refused_ids": refused,
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k != "refused_ids"}))


if __name__ == "__main__":
    main()
