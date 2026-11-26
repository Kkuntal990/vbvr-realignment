"""G-40 wrong-answer controls for gate G1: each must be rejected by :func:`check_clip`.

The answer is each shape's final pose: its outline's orientation and its outline's place.
Each control rebuilds the record with only the objects' motion changed (the dashed targets
stay the true ones) and checks it against the ORIGINAL source video:

* ``turn``  every object ends half a symmetry period off its target angle (triangle and
  circle 180 deg -- the circle's two-tone split flips --, square 45, pentagon 36,
  hexagon 30): the most wrong orientation, under which the outline does not fit;
* ``swap``  the objects slide to each other's targets (each still turned to its own angle);
* ``short`` every slide stops a fifth of the way short of its target.

The standard G1 agreement tolerance (60 RGB) accepts the circle's light half as its dark
colour (they are 33-59 RGB apart for five of the six palette colours), so the record opts
into the stricter agreement tolerance ``scene["g1_agree_tol"]`` (adapter ``AGREE_TOL``).

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g40_answer_control.py \
        --source outputs/blender-train-1m/source --limit 20
"""

from __future__ import annotations

import argparse
import copy
import json
from dataclasses import replace
from pathlib import Path

from think_gen.blender_train.adapters import g40
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip, iter_family

KINDS = ("turn", "swap", "short")
HALF_PERIOD = {"triangle": 180, "circle": 180, "square": 45, "pentagon": 36, "hexagon": 30}


def wrong(clip: SourceClip, kind: str):  # noqa: ANN201 - TaskRecord
    """The record of ``clip`` with its objects' motion made wrong, true targets kept."""
    true = g40.build(clip)
    p = copy.deepcopy(clip.parameters)
    obs = p["objects"]
    if kind == "turn":
        for o in obs:
            o["target_angle"] += HALF_PERIOD[o["shape"]]
    elif kind == "swap":
        xs = [o["target_center"][0] for o in obs]
        for o, x in zip(obs, xs[1:] + xs[:1]):
            o["target_center"] = [x, o["target_center"][1]]
    elif kind == "short":
        for o in obs:
            x0, x1 = o["start_center"][0], o["target_center"][0]
            o["target_center"] = [x1 - 0.2 * (x1 - x0), o["target_center"][1]]
    else:
        raise ValueError(kind)
    rec = g40.build(replace(clip, parameters=p))
    rec.entities = [true.entity(e.id) if e.kind == "dashed_target" else e for e in rec.entities]
    return rec


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=20)
    a = ap.parse_args()
    root = a.source / "G-40"
    ids = sorted(p.name for p in root.iterdir())[: a.limit]
    out = {"clips": 0, "true_passed": 0, "wrongly_passed": dict.fromkeys(KINDS, 0), "passed": {}}
    for clip in iter_family("G-40", ids=set(ids)):
        video = root / clip.clip_id / "ground_truth.mp4"
        out["clips"] += 1
        out["true_passed"] += check_clip(g40.build(clip), video).passed
        for k in KINDS:
            ok = check_clip(wrong(clip, k), video).passed
            out["wrongly_passed"][k] += ok
            if ok:
                out["passed"].setdefault(k, []).append(clip.clip_id)
    print(json.dumps(out))


if __name__ == "__main__":
    main()
