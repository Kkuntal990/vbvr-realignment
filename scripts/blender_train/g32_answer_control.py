"""G-32 wrong-answer controls for gate G1: a wrong route must be rejected.

The standard controls drop, move, delay or recolour the agent. The answer of G-32 is the
route, so these keep the graph, the drawing and the timing model and change only the route:

* ``other_route`` - tied clips: another minimum-step route (right length, wrong roads);
* ``detour``      - a valid but longer route (one extra step), replayed on the same frames;
* ``short``       - the route stops one node early.

Each must be rejected by :func:`gate_g1.check_clip`.

Usage (cluster, see ``cluster_run.py``)::

    .venv/bin/python scripts/blender_train/g32_answer_control.py \
        --source outputs/blender-train-1m/source --limit 60 --workers 8 [--ties]
"""

from __future__ import annotations

import argparse
import copy
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train.adapters import g32
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip, iter_family
from think_gen.blender_train.record import TaskRecord, state

KINDS = ("other_route", "detour", "short")


def with_route(rec: TaskRecord, route: list[int]) -> TaskRecord:
    """``rec`` with its agent driven along ``route`` with the record's frame count.

    The route's moves are fitted into the record's frames with the source timing; a route
    with more moves than the record runs out of frames and stops where it is.
    """
    bad = copy.deepcopy(rec)
    pos = {int(k): v for k, v in bad.scene["nodes"].items()}
    pts = [pos[k] for k in route]
    track = g32.agent_track(pts, bad.frames)
    agent = bad.entity("agent")
    agent.track = [state(x, y) for x, y in track]
    return bad


def wrong(clip: SourceClip, kind: str) -> TaskRecord | None:
    """The record of ``clip`` with a wrong route, or None when ``kind`` cannot apply."""
    rec = g32.build(clip)
    route = rec.answer["route"]
    _, _, adj = g32.graph(clip.parameters)
    s, t = route[0], route[-1]
    if kind == "other_route":
        other = [r for r in g32.shortest_routes(adj, s, t) if r != route]
        return with_route(rec, other[0]) if other else None
    if kind == "detour":
        # first route one step longer: leave the start by a neighbour not on a shortest route
        steps = len(route) - 1
        dist = {t: 0}
        frontier = [t]
        while frontier:
            nxt = []
            for u in frontier:
                for v in adj[u]:
                    if v not in dist:
                        dist[v] = dist[u] + 1
                        nxt.append(v)
            frontier = nxt
        for v in adj[s]:
            if dist.get(v) == steps:  # one step further from the goal than a shortest move
                tail = [v]
                while tail[-1] != t:
                    tail.append(next(w for w in adj[tail[-1]] if dist.get(w) == dist[tail[-1]] - 1))
                return with_route(rec, [s] + tail)
        return None
    if len(route) < 3:
        return None
    return with_route(rec, route[:-1])


def _one(job: tuple[SourceClip, Path]) -> dict:
    import cv2

    cv2.setNumThreads(1)
    clip, video = job
    out = {"true": check_clip(g32.build(clip), video).passed}
    for k in KINDS:
        rec = wrong(clip, k)
        out[k] = None if rec is None else check_clip(rec, video).passed
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=60)
    ap.add_argument("--ties", action="store_true", help="only clips with tied routes")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    root = a.source / "G-32"
    ids = sorted(p.name for p in root.iterdir())
    clips = list(iter_family("G-32", ids=set(ids)))
    if a.ties:
        clips = [c for c in clips if "tied_routes" in g32.build(c).flags]
    clips = clips[: a.limit]
    jobs = [(c, root / c.clip_id / "ground_truth.mp4") for c in clips]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    out = {
        "clips": len(rows),
        "true_passed": sum(r["true"] for r in rows),
        "checked": {k: sum(r[k] is not None for r in rows) for k in KINDS},
        "wrongly_passed": {k: sum(bool(r[k]) for r in rows) for k in KINDS},
    }
    print(json.dumps(out))


if __name__ == "__main__":
    main()
