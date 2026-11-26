"""O-52 wrong-answer controls for gate G1: lights ending in a wrong state must be rejected.

The standard controls drop, move, delay or recolour a whole light. The O-52 answer is each
light's final colour and countdown, so the matching wrong answers keep the scene and the
timing and change only that:

* ``wrong_colour``  - one light's lamp colour on the final second is another cycle colour
                      (countdown kept);
* ``wrong_count``   - one light's countdown on the final second is off by one (1 <-> 2,
                      4 -> 3), lamp kept: the digit must be read, not just its presence;
* ``yellow_to_green`` - the rule error the v8 prompt guards against: a light that starts
                      yellow goes to green instead of red (skipped when no light starts
                      yellow or it never switches within the clip).

Each must be rejected by :func:`gate_g1.check_clip`.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o52_answer_control.py --limit 20
"""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
from unittest import mock

from think_gen.blender_train.adapters import o52
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip, iter_family
from think_gen.blender_train.record import TaskRecord

KINDS = ("wrong_colour", "wrong_count", "yellow_to_green")
OTHER = {"red": "green", "yellow": "red", "green": "red"}


def _retrack(rec: TaskRecord, d: str, seq: list[tuple[str, int]]) -> TaskRecord:
    """``rec`` with light ``d`` showing ``seq`` (per second) on lamp and digits."""
    r = copy.deepcopy(rec)
    lamp = r.entity(f"light_{d}")
    per_frame = [seq[o52.second_of(f)] for f in range(r.frames)]
    for s, (c, n) in zip(lamp.track, per_frame):
        s["color"], s["lamp"], s["countdown"] = list(o52.COLORS[c]), c, n
    cx, cy = o52.POS[d]
    r.entities = [e for e in r.entities if not e.id.startswith(f"count_{d}_")]
    for v in sorted({n for _, n in per_frame}):
        r.entities.append(
            o52.Entity(
                f"count_{d}_{v}", "countdown_digit", "task",
                o52.Geom("text", {"text": str(v), "size": o52.DIGIT["size"],
                                  "anchor": o52.DIGIT["anchor"], "font": o52.DIGIT["font"]}),
                (0, 0, 0),
                [o52.state(cx, cy + o52.DIGIT["dy"], visible=n == v) for _, n in per_frame],
                attrs={"direction": d, "value": v, "part_of": f"light_{d}",
                       "g1_glyph_max_px": o52.GLYPH_MAX_PX},
            )
        )  # fmt: skip
    return r


def wrong(clip: SourceClip, kind: str) -> TaskRecord | None:
    """The record of ``clip`` with one wrong final state, or None when ``kind`` cannot apply."""
    rec = o52.build(clip)
    lights = rec.scene["lights"]
    d = next(iter(lights))
    seq = [tuple(s) for s in lights[d]["per_second"]]
    if kind == "wrong_colour":
        c, n = seq[-1]
        seq[-1] = (OTHER[c], n)
        return _retrack(rec, d, seq)
    if kind == "wrong_count":
        c, n = seq[-1]
        seq[-1] = (c, {1: 2, 2: 1, 3: 4, 4: 3}[n])
        return _retrack(rec, d, seq)
    for d, v in lights.items():
        if v["initial"][0] != "yellow":
            continue
        with mock.patch.dict(o52._NEXT, {"yellow_r": "green"}):
            seq = o52.simulate("yellow", v["initial"][1], rec.scene["time_elapsed"])
        if [list(s) for s in seq] != v["per_second"]:
            return _retrack(rec, d, seq)
    return None


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=20)
    a = ap.parse_args()
    root = a.source / "O-52"
    ids = sorted(p.name for p in root.iterdir())[: a.limit]
    out = {"clips": 0, "true_passed": 0, "checked": dict.fromkeys(KINDS, 0),
           "wrongly_passed": dict.fromkeys(KINDS, 0)}  # fmt: skip
    for clip in iter_family("O-52", ids=set(ids)):
        video = root / clip.clip_id / "ground_truth.mp4"
        out["clips"] += 1
        out["true_passed"] += check_clip(o52.build(clip), video).passed
        for k in KINDS:
            rec = wrong(clip, k)
            if rec is None:
                continue
            out["checked"][k] += 1
            out["wrongly_passed"][k] += check_clip(rec, video).passed
    print(json.dumps(out))


if __name__ == "__main__":
    main()
