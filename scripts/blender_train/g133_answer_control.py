"""G-133 wrong-answer controls for gate G1: each must be rejected by :func:`check_clip`.

The answer is which candidate gets the red ring. Each control rebuilds the record from
parameters in which only ``correct_index`` changed -- the ring on each of the three other
candidates (``other_1`` .. ``other_3``: index + 1, + 2, + 3 mod 4; the three decoys are a
wrong colour, a wrong shape and a wrong size, in shuffled order) -- and checks it against
the ORIGINAL source video. G1's standard controls move or drop every task entity at once,
so none of them asks whether the ring sits on the right candidate.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g133_answer_control.py \
        --source outputs/blender-train-1m/source --limit 20
"""

from __future__ import annotations

import argparse
import copy
import json
from dataclasses import replace
from pathlib import Path

from think_gen.blender_train.adapters import g133
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip, iter_family

KINDS = ("other_1", "other_2", "other_3")


def wrong(clip: SourceClip, k: int) -> SourceClip:
    """A copy of ``clip`` whose ring goes on candidate ``correct_index + k`` (mod 4)."""
    p = copy.deepcopy(clip.parameters)
    p["correct_index"] = (int(p["correct_index"]) + k) % 4
    return replace(clip, parameters=p)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=20)
    a = ap.parse_args()
    root = a.source / "G-133"
    ids = sorted(p.name for p in root.iterdir())[: a.limit]
    out = {"clips": 0, "true_passed": 0, "wrongly_passed": dict.fromkeys(KINDS, 0)}
    for clip in iter_family("G-133", ids=set(ids)):
        video = root / clip.clip_id / "ground_truth.mp4"
        out["clips"] += 1
        out["true_passed"] += check_clip(g133.build(clip), video).passed
        for k, name in enumerate(KINDS, 1):
            out["wrongly_passed"][name] += check_clip(g133.build(wrong(clip, k)), video).passed
    print(json.dumps(out))


if __name__ == "__main__":
    main()
