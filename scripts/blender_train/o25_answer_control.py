"""O-25 wrong-answer controls for gate G1: each must be rejected by :func:`check_clip`.

The answer is where the new brick is seated. Each control rebuilds the record from
parameters in which only the new brick's seat changed, and checks it against the ORIGINAL
source video: one stud along x (``seat_x``), one stud along y (``seat_y``), one brick
higher (``seat_up``), or a different brick shape at the same seat (``shape``: 1x1 <-> 2x2).

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o25_answer_control.py --limit 20
"""

from __future__ import annotations

import argparse
import copy
import json
from dataclasses import replace
from pathlib import Path

from think_gen.blender_train.adapters import o25
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip, iter_family

KINDS = ("seat_x", "seat_y", "seat_up", "shape")


def wrong(clip: SourceClip, kind: str) -> SourceClip:
    """A copy of ``clip`` whose new brick is seated (or shaped) wrongly."""
    p = copy.deepcopy(clip.parameters)
    new = next(o for o in p["objects"] if o["is_new"])
    dx, dy, dz = {"seat_x": (1, 0, 0), "seat_y": (0, 1, 0), "seat_up": (0, 0, 3)}.get(
        kind, (0, 0, 0)
    )
    if kind == "shape":
        new["size"] = [2, 2, 3] if new["size"][:2] == [1, 1] else [1, 1, 3]
    new["position"] = [new["position"][0] + dx, new["position"][1] + dy, new["position"][2] + dz]
    w, d, h = new["size"]
    x, y, z = new["position"]
    new["center_3d"] = [x + w / 2, y + d / 2, z + h / 2]
    return replace(clip, parameters=p)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=20)
    a = ap.parse_args()
    root = a.source / "O-25"
    ids = sorted(p.name for p in root.iterdir())[: a.limit]
    out = {"clips": 0, "true_passed": 0, "wrongly_passed": dict.fromkeys(KINDS, 0)}
    for clip in iter_family("O-25", ids=set(ids)):
        video = root / clip.clip_id / "ground_truth.mp4"
        out["clips"] += 1
        out["true_passed"] += check_clip(o25.build(clip), video).passed
        for k in KINDS:
            out["wrongly_passed"][k] += check_clip(o25.build(wrong(clip, k)), video).passed
    print(json.dumps(out))


if __name__ == "__main__":
    main()
