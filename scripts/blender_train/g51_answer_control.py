"""Family controls for G-51 and G-31 (gate G1 supplement).

The four standard G1 perturbations act on the first task entity only. These controls aim at
what the families' answers are, and must all be rejected by G1:

* G-51 ``wrong_answer`` - the revealed fifth shape gets another colour of the clip: the
  longer cycle's prediction where the clip is ambiguous, else the sequence colour farthest
  from the answer (pairs under the gate's 60 RGB colour tolerance are skipped: G1 cannot
  tell them apart by construction);
* G-51 ``drop_low_contrast`` - a lavender shape (35 RGB from the background, inside the
  colour tolerance) is removed: only its thin dark outline is left to catch it. This control
  found the gap closed by the adapter's ``g1_open_px = 2`` (8/8 wrongly passed before);
* G-31 ``wrong_route`` - the agent follows another start->end route: the shortest other
  simple path (a tied minimum route where the clip has one), skipped if there is none.

Measured 2026-11-21 on the 200 staged clips of each family: ``wrong_route`` 0/73 wrongly
passed; ``wrong_answer`` 0/191 and ``drop_low_contrast`` 0/8 with ``g1_open_px = 2``
(before it: 1/191, clip 00000012 whose wrong colour is 62.6 RGB from the answer, and 8/8).

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g51_answer_control.py \
        --family G-51 --limit 200 [--workers 4]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g31, g51
from think_gen.blender_train.gate_g1 import COLOR_TOL, check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord, state

logger = logging.getLogger(__name__)


def g51_wrong_answer(rec: TaskRecord) -> TaskRecord | None:
    """The record with the revealed shape in a wrong colour of the clip (None if too close)."""
    r = copy.deepcopy(rec)
    ans = r.entity("answer")
    seq = [tuple(r.entity(f"seq_{k}").color) for k in range(4)]
    alts = [c for c in g51.cycle_answers(seq).values() if c != ans.color]
    wrong = alts[0] if alts else max(seq, key=lambda c: np.linalg.norm(np.subtract(c, ans.color)))
    if np.linalg.norm(np.subtract(wrong, ans.color)) <= COLOR_TOL:
        return None
    ans.color = tuple(wrong)
    return r


def g51_drop_low_contrast(rec: TaskRecord) -> TaskRecord | None:
    """The record without its first lavender shape (None if the clip has none)."""
    r = copy.deepcopy(rec)
    lav = next((e for e in r.entities if e.attrs.get("name") == "lavender"), None)
    if lav is None:
        return None
    r.entities.remove(lav)
    return r


def _all_routes(n: int, edges: list, s: int, t: int, limit: int = 9) -> list[list[int]]:
    """Simple directed paths from ``s`` to ``t`` with at most ``limit`` nodes."""
    adj: dict[int, list[int]] = {i: [] for i in range(n)}
    for a, b in edges:
        adj[a].append(b)
    out, stack = [], [[s]]
    while stack:
        p = stack.pop()
        if p[-1] == t:
            out.append(p)
            continue
        if len(p) < limit:
            stack += [p + [v] for v in adj[p[-1]] if v not in p]
    return out


def g31_wrong_route(rec: TaskRecord) -> TaskRecord | None:
    """The record with the agent on another start->end route (None if there is none)."""
    sc = rec.scene
    route = rec.answer["route"]
    others = [
        p
        for p in _all_routes(len(sc["nodes"]), sc["edges"], sc["start_node"], sc["end_node"])
        if p != route
    ]
    if not others:
        return None
    best = min(others, key=lambda p: (len(p), p))  # a tie when one has the same length
    r = copy.deepcopy(rec)
    pts = [sc["nodes"][k] for k in best]
    frames = g31.frame_count(len(best) - 1)
    track = [state(x, y) for x, y in g31.agent_track(pts, frames)]
    # Keep the clip length: pad with the final hold or cut, so only the route differs.
    track = (track + [track[-1]] * r.frames)[: r.frames]
    r.entity("agent").track = track
    return r


CONTROLS = {
    "G-51": {"wrong_answer": g51_wrong_answer, "drop_low_contrast": g51_drop_low_contrast},
    "G-31": {"wrong_route": g31_wrong_route},
}


def _one(args: tuple) -> dict:
    family, clip, video = args
    rec = adapters.build(clip)
    out = {"clip": clip.clip_id}
    for name, fn in CONTROLS[family].items():
        bad = fn(rec)
        if bad is None:
            continue
        res = check_clip(bad, video)
        out[name] = {"wrongly_passed": res.passed, "reasons": res.reasons[:2]}
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--family", required=True, choices=sorted(CONTROLS))
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / a.family
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family(a.family, ids=set(ids))}
    jobs = [(a.family, clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    summary = {}
    for name in CONTROLS[a.family]:
        checked = [r for r in rows if name in r]
        summary[name] = {
            "checked": len(checked),
            "wrongly_passed": [r["clip"] for r in checked if r[name]["wrongly_passed"]],
        }
    logger.info(json.dumps({"family": a.family, **summary}))
    for r in rows:
        for name in CONTROLS[a.family]:
            if name in r and r[name]["wrongly_passed"]:
                logger.info(json.dumps(r))


if __name__ == "__main__":
    main()
