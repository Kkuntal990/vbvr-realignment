"""G-21 wrong-answer controls for gate G1: the scene must be unchanged after the mask passes.

The standard G1 controls perturb whole tracks. The G-21 answer is "every object reappears
unchanged", so the matching wrong answers change an object only AFTER it has been hidden:
it reappears in another colour (``recolor_after``), does not reappear (``vanish_after``),
reappears 60 px to the side (``moved_after``), or two neighbours swap colours
(``swap_after``). Each must be rejected by :func:`gate_g1.check_clip`.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g21_answer_control.py --limit 20
"""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

AFTER = 26  # first frame the record shows the objects again (partially)


def wrong(rec: TaskRecord, kind: str) -> TaskRecord:
    """A copy of ``rec`` whose first object changes after the occlusion."""
    r = copy.deepcopy(rec)
    objs = [e for e in r.entities if e.kind == "object"]
    a = objs[0]
    for s in a.track[AFTER:]:
        if kind == "recolor_after":
            s["color"] = [255 - v for v in a.color]
        elif kind == "vanish_after":
            s["visible"] = False
        elif kind == "moved_after":
            s["x"] += 60
    if kind == "swap_after":
        b = objs[1]
        for sa, sb in zip(a.track[AFTER:], b.track[AFTER:]):
            sa["color"], sb["color"] = list(b.color), list(a.color)
    return r


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=20)
    a = ap.parse_args()
    root = a.source / "G-21"
    ids = sorted(p.name for p in root.iterdir())[: a.limit]
    kinds = ("recolor_after", "vanish_after", "moved_after", "swap_after")
    out = {"clips": 0, "true_passed": 0, "wrongly_passed": dict.fromkeys(kinds, 0), "swap_n": 0}
    for clip in iter_family("G-21", ids=set(ids)):
        rec = adapters.build(clip)
        video = root / clip.clip_id / "ground_truth.mp4"
        out["clips"] += 1
        out["true_passed"] += check_clip(rec, video).passed
        objs = [e for e in rec.entities if e.kind == "object"]
        for k in kinds:
            if k == "swap_after" and objs[0].color == objs[1].color:
                continue
            out["swap_n"] += k == "swap_after"
            out["wrongly_passed"][k] += check_clip(wrong(rec, k), video).passed
    print(json.dumps(out))


if __name__ == "__main__":
    main()
