"""G-11 wrong-answer controls for gate G1: the object must come back, the same, the same way.

The standard G1 controls perturb whole tracks. The G-11 answer is "the object returns along
the same path to the centre, unchanged", so the matching wrong answers change the record
only AFTER the turning point (frame 31, always off-canvas): the object does not come back
(``vanish_after``), comes back from the opposite side (``other_side``), comes back 60 px
beside its path and stops there (``moved_after``), comes back in another colour
(``recolor_after``) or as another shape (``reshaped_after``). Each must be rejected by
:func:`gate_g1.check_clip`.

Clips whose colour is within ``adapters.g11.LOW_CONTRAST`` of the background are skipped and
counted (the source barely shows the object, so G1 cannot see any answer there).

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g11_answer_control.py \
        --source outputs/blender-train-1m/source --limit 40 --workers 8
"""

from __future__ import annotations

import argparse
import copy
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g11
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

KINDS = ("vanish_after", "other_side", "moved_after", "recolor_after", "reshaped_after")
# The replacement shape must differ by more than G1's tolerance: a circle drawn over a
# hexagon or octagon (83-90 % of the circle is the polygon's colour, nothing unexplained) is
# not a visible change at G1's thresholds, so every shape comes back as a star and the star
# as a square (the star covers ~30 % of its square).
OTHER_SHAPE = {"star": "square"}


def wrong(rec: TaskRecord, kind: str) -> TaskRecord:
    """A copy of ``rec`` whose object is wrong after the turning point."""
    r = copy.deepcopy(rec)
    e = r.entity("object")
    after = range(g11.PEAK + 1, r.frames)
    if kind == "reshaped_after":
        other = OTHER_SHAPE.get(e.attrs["shape"], "star")
        geom = g11.shape_geom(other, e.attrs["size"])
        # A per-state outline is only supported for polygons; draw the replacement as an
        # entity of its own that takes over after the turn.
        new = copy.deepcopy(e)
        new.id, new.geom = "object_reshaped", geom
        for f, s in enumerate(new.track):
            if f <= g11.PEAK:
                s["visible"] = False
        for f in after:
            e.track[f]["visible"] = False
        r.entities.append(new)
        return r
    dx, dy = g11.DIRS[e.attrs["direction"]]
    for f in after:
        s = e.track[f]
        if kind == "vanish_after":
            s["visible"] = False
        elif kind == "other_side":
            s["x"] = 2 * g11.CENTRE - s["x"]
            s["y"] = 2 * g11.CENTRE - s["y"]
            s["visible"] = g11._state_at(e.attrs["shape"], e.attrs["size"], s["x"], s["y"]) != "off"
        elif kind == "moved_after":
            s["x"] += 60 * abs(dy)
            s["y"] += 60 * abs(dx)
        elif kind == "recolor_after":
            s["color"] = [255 - v for v in e.color]
    return r


def _one(args: tuple) -> dict:
    clip, video = args
    import cv2

    cv2.setNumThreads(1)
    rec = adapters.build(clip)
    if "low_contrast_source" in rec.flags:
        return {"skipped": True}
    out = {"skipped": False, "true": check_clip(rec, video).passed}
    for k in KINDS:
        out[k] = check_clip(wrong(rec, k), video).passed
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=40)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    root = a.source / "G-11"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    jobs = [(c, root / c.clip_id / "ground_truth.mp4") for c in iter_family("G-11", ids=set(ids))]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    done = [r for r in rows if not r["skipped"]]
    report = {
        "clips": len(done),
        "skipped_low_contrast": len(rows) - len(done),
        "true_passed": sum(r["true"] for r in done),
        "wrongly_passed": {k: sum(r[k] for r in done) for k in KINDS},
    }
    print(json.dumps(report))
    if a.out:
        a.out.write_text(json.dumps(report, indent=1) + "\n")


if __name__ == "__main__":
    main()
