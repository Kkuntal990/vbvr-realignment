"""O-37 wrong-answer controls for gate G1: lamps ending in a wrong pattern must be rejected.

The standard controls drop, move, delay or recolour a lamp. The O-37 answer is which lamps
end lit, so the matching wrong answers keep the row, the colour and the fade timing and change
only the final pattern:

* ``hold_changing`` - one lamp that changes in the source keeps its initial state;
* ``flip_static``   - one lamp that does not change fades to the opposite state;
* ``off_by_one``    - the whole final pattern shifted one lamp along the row (a counting
                      error), skipped when the shift leaves the pattern unchanged.

Each must be rejected by :func:`gate_g1.check_clip`.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o37_answer_control.py --limit 20
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from unittest import mock

from think_gen.blender_train.adapters import o37
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip, iter_family
from think_gen.blender_train.record import TaskRecord

KINDS = ("hold_changing", "flip_static", "off_by_one")


def wrong(clip: SourceClip, kind: str) -> TaskRecord | None:
    """The record of ``clip`` with a wrong final pattern, or None when ``kind`` cannot apply."""
    p = dict(clip.parameters)
    a, b = list(p["initial_states"]), list(p["final_states"])
    changing = [i for i in range(len(a)) if a[i] != b[i]]
    static = [i for i in range(len(a)) if a[i] == b[i]]
    if kind == "hold_changing":
        if not changing:
            return None
        b[changing[0]] = a[changing[0]]
    elif kind == "flip_static":
        if not static:
            return None
        b[static[0]] = 1 - b[static[0]]
    else:
        shifted = b[-1:] + b[:-1]
        if shifted == b:
            return None
        b = shifted
    p["final_states"] = b
    bad = SourceClip(clip.family, clip.clip_id, clip.video, clip.prompt, p)
    with mock.patch.object(o37, "solve", lambda q: q["final_states"]):
        return o37.build(bad)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=20)
    a = ap.parse_args()
    root = a.source / "O-37"
    ids = sorted(p.name for p in root.iterdir())[: a.limit]
    out = {"clips": 0, "true_passed": 0, "checked": dict.fromkeys(KINDS, 0),
           "wrongly_passed": dict.fromkeys(KINDS, 0)}  # fmt: skip
    for clip in iter_family("O-37", ids=set(ids)):
        video = root / clip.clip_id / "ground_truth.mp4"
        out["clips"] += 1
        out["true_passed"] += check_clip(o37.build(clip), video).passed
        for k in KINDS:
            rec = wrong(clip, k)
            if rec is None:
                continue
            out["checked"][k] += 1
            out["wrongly_passed"][k] += check_clip(rec, video).passed
    print(json.dumps(out))


if __name__ == "__main__":
    main()
