"""O-21 wrong-answer controls for gate G1: each must be rejected by :func:`check_clip`.

The standard G1 controls perturb whole tracks; the O-21 answer lives in small marks and in
which shape lands in the gap, so these controls change only that:

* ``swap_marks``  the check goes on the previous candidate's card and a cross on the match
                  (clips whose match is not the first candidate);
* ``no_check``    the check mark on the match is never drawn;
* ``wrong_piece`` the piece that lands is the first candidate of a different shape, laid at
                  the gap's corner on the same timing;
* ``wrong_cell``  the right piece lands one grid cell to the right.

G1 alone passes ``no_check`` (the 5 px check glyph is ~120 px, under the 150 px blob floor);
:func:`marks_explained` is the family check that closes it (reported as
``with_mark_check``).

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o21_answer_control.py --limit 20
"""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

from think_gen.blender_train.adapters import o21
from think_gen.blender_train.gate_g1 import check_clip, decode
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import Entity, Geom, TaskRecord, state

KINDS = ("swap_marks", "no_check", "wrong_piece", "wrong_cell")


def _mark(rec: TaskRecord, k: int, kind: str, frames_from: int) -> Entity:
    cx = o21.card_x(k)
    vis = [f >= frames_from for f in range(rec.frames)]
    if kind == "check":
        ax, ay = o21.CHECK_PTS[0]
        return Entity(f"mark_{k}", "check_mark", "marker",
                      Geom("poly", {"points": o21._check_poly(cx)}), o21.CHECK,
                      [state(cx + ax, ay, visible=v) for v in vis])  # fmt: skip
    return Entity(f"mark_{k}", "cross_mark", "marker",
                  Geom("cross", {"size": o21.CROSS_SIZE, "width": o21.MARK_W}), o21.CROSS,
                  [state(cx + o21.CROSS_AT[0], o21.CROSS_AT[1], visible=v)
                   for v in vis])  # fmt: skip


def wrong(rec: TaskRecord, kind: str) -> TaskRecord | None:
    """A copy of ``rec`` with a wrong answer, or None when the clip cannot carry ``kind``."""
    r = copy.deepcopy(rec)
    c = r.answer["match"]
    sc = r.scene
    if kind == "swap_marks":
        if c == 0:
            return None
        idx = {e.id: i for i, e in enumerate(r.entities)}
        for k, mark in ((c, "cross"), (c - 1, "check")):
            at = sc["check_start"] + sc["per_candidate"] * k + sc["result_offset"]
            r.entities[idx[f"mark_{k}"]] = _mark(r, k, mark, at)
        return r
    if kind == "no_check":
        r.entities = [e for e in r.entities if e.id != f"mark_{c}"]
        return r
    moving = [e for e in r.entities if e.kind == "moving_cell"]
    if kind == "wrong_cell":
        for e in moving:
            for f, s in enumerate(e.track):
                u = min(max((f - sc["move_start"]) / sc["move_frames"], 0.0), 1.0)
                s["x"] += o21.PITCH * u
        return r
    if kind == "wrong_piece":
        gap = o21.norm(sc["gap"])
        other = next((k for k, q in enumerate(sc["candidates"]) if o21.norm(q) != gap), None)
        if other is None:
            return None
        gmx = min(a for a, _ in sc["gap"])
        gmy = min(b for _, b in sc["gap"])
        cells = o21.norm(sc["candidates"][other])
        proto = moving[0]
        r.entities = [e for e in r.entities if e.kind != "moving_cell"]
        for i, (a, b) in enumerate(cells):
            x1, y1 = o21.cell_xy(gmx + a, gmy + b)
            x0, y0 = proto.track[0]["x"], proto.track[0]["y"]
            track = []
            for f in range(r.frames):
                u = min(max((f - sc["move_start"]) / sc["move_frames"], 0.0), 1.0)
                s = dict(proto.track[f])
                s["x"], s["y"] = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
                track.append(s)
            e = copy.deepcopy(proto)
            e.id, e.track = f"move_{i}", track
            r.entities.insert(next(j for j, q in enumerate(r.entities) if q.id == "rule"), e)
        return r
    raise ValueError(kind)


MARK_BOX = 18  # px half-size of the verdict-mark region around a card's mark position
MARK_FLOOR = 40  # source mark-coloured px in that region that the record must explain


def marks_explained(rec: TaskRecord, frames: list) -> bool:
    """Family check: every verdict mark the source shows is a record mark of that colour.

    G1's 150 px blob floor cannot see a missing 5 px check glyph (about 120 px), so on the
    last frame each card's mark region is scanned for check-green and cross-red source
    pixels; more than ``MARK_FLOOR`` of a colour needs a visible record mark of that kind
    on that card.
    """
    import numpy as np

    f = rec.frames - 1
    src = frames[min(f, len(frames) - 1)].astype(np.float32)
    marks = {
        int(e.id.split("_")[1]): e.kind
        for e in rec.entities
        if e.kind in ("check_mark", "cross_mark") and e.state(f).get("visible", True)
    }
    for k in range(4):
        x, y = int(o21.card_x(k) + o21.CROSS_AT[0]), int(o21.CROSS_AT[1])
        box = src[y - MARK_BOX : y + MARK_BOX, x - MARK_BOX : x + MARK_BOX]
        for kind, col in (("check_mark", o21.CHECK), ("cross_mark", o21.CROSS)):
            n = int((np.linalg.norm(box - np.asarray(col, np.float32), axis=-1) < 50).sum())
            if n > MARK_FLOOR and marks.get(k) != kind:
                return False
    return True


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=20)
    a = ap.parse_args()
    root = a.source / "O-21"
    ids = sorted(p.name for p in root.iterdir())[: a.limit]
    out = {
        "clips": 0,
        "true_passed": 0,
        "checked": dict.fromkeys(KINDS, 0),
        "wrongly_passed": dict.fromkeys(KINDS, 0),
        "with_mark_check": {"true_passed": 0, "wrongly_passed": dict.fromkeys(KINDS, 0)},
    }
    for clip in iter_family("O-21", ids=set(ids)):
        rec = o21.g1_record(clip)
        video = root / clip.clip_id / "ground_truth.mp4"
        out["clips"] += 1
        frames = decode(video)
        ok = check_clip(rec, video).passed
        out["true_passed"] += ok
        out["with_mark_check"]["true_passed"] += ok and marks_explained(rec, frames)
        for k in KINDS:
            w = wrong(rec, k)
            if w is None:
                continue
            out["checked"][k] += 1
            bad = check_clip(w, video).passed
            out["wrongly_passed"][k] += bad
            out["with_mark_check"]["wrongly_passed"][k] += bad and marks_explained(w, frames)
    print(json.dumps(out))


if __name__ == "__main__":
    main()
