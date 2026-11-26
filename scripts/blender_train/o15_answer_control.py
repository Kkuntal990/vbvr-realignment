"""O-15 wrong-answer controls for gate G1: a ball on a wrong route must be rejected.

The standard controls move or delay the whole ball. The O-15 answer is the route, so the
matching wrong answers keep the start, the arrow and the clip timing and change only the
route: the start direction off by 2 deg (``aim+2``, ``aim-2``; every bounce point moves),
one bounce fewer (``early_stop``) or one more (``late_stop``), each replayed over the
record's moving frames. Each must be rejected by :func:`gate_g1.check_clip`.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o15_answer_control.py --limit 20
"""

from __future__ import annotations

import argparse
import copy
import json
import math
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o15
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord, state

KINDS = ("aim+2", "aim-2", "early_stop", "late_stop")


def wrong(rec: TaskRecord, kind: str) -> TaskRecord:
    """A copy of ``rec`` whose ball follows a wrong route in the same frames."""
    r = copy.deepcopy(rec)
    x0, y0, speed, angle = o15.draws()[rec.clip_id]
    bounces = len(rec.answer["walls"])
    if kind.startswith("aim"):
        angle += math.radians(2.0 if kind == "aim+2" else -2.0)
    else:
        bounces += -1 if kind == "early_stop" else 1
    traj, _ = o15.trajectory(x0, y0, speed * math.cos(angle), speed * math.sin(angle), bounces)
    n = rec.scene["moving_frames"]
    total = traj[-1][2]
    times = [i / (n - 1) * total for i in range(n - 1)] + [total]
    pts = [o15.position(traj, t) for t in times] + [o15.position(traj, total)] * o15.HOLD
    r.entity("ball").track = [state(x, y) for x, y in pts]
    return r


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=20)
    a = ap.parse_args()
    root = a.source / "O-15"
    ids = sorted(p.name for p in root.iterdir())[: a.limit]
    out = {"clips": 0, "true_passed": 0, "wrongly_passed": dict.fromkeys(KINDS, 0)}
    for clip in iter_family("O-15", ids=set(ids)):
        rec = adapters.build(clip)
        video = root / clip.clip_id / "ground_truth.mp4"
        out["clips"] += 1
        out["true_passed"] += check_clip(rec, video).passed
        for k in KINDS:
            if k == "early_stop" and len(rec.answer["walls"]) < 2:
                continue
            out["wrongly_passed"][k] += check_clip(wrong(rec, k), video).passed
    print(json.dumps(out))


if __name__ == "__main__":
    main()
