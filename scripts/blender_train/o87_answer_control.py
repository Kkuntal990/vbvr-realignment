"""O-87 wrong-answer controls for gate G1: a dye that spreads wrongly must be rejected.

The standard controls drop, move, delay or recolour the dye. The O-87 answer is how the
dye spreads from where the drop entered and how much of the water it has reached at the
end, so these keep the vessel, the colour and the drop and change only the answer:

* ``frozen``   - the dye stays a bead at the entry point (no spreading);
* ``instant``  - the whole water is dyed on the entry frame (no gradual spread);
* ``slow``     - the front moves at 0.7 x the measured speed;
* ``fast``     - the front moves at 1.4 x the measured speed;
* ``centred``  - the dye spreads from the vessel's axis instead of the drop's entry point
                 (only where the drop entered at least 40 px off the axis).

Each must be rejected by :func:`gate_g1.check_clip`.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o87_answer_control.py \
        --source outputs/blender-train-1m/source --limit 20 --workers 8
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train.adapters import o87
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip, iter_family
from think_gen.blender_train.record import TaskRecord

KINDS = ("frozen", "instant", "slow", "fast", "centred")


def wrong(clip: SourceClip, kind: str) -> TaskRecord | None:
    """The G1 record of ``clip`` with a wrong answer, or None when ``kind`` cannot apply."""
    r0, v = o87.FRONT_R0, o87.FRONT_V
    if kind == "frozen":
        return o87.g1_record(clip, front=(r0 + o87.G1_IN, 0.0))
    if kind == "instant":
        return o87.g1_record(clip, front=(2000.0, 0.0))
    if kind == "slow":
        return o87.g1_record(clip, front=(r0, 0.7 * v))
    if kind == "fast":
        return o87.g1_record(clip, front=(r0, 1.4 * v))
    vessel = o87.Vessel(clip.parameters)
    x0 = float(clip.parameters["objects"]["droplet"]["initial_position"][0])
    if abs(x0 - vessel.cx) < 40:
        return None
    return o87.g1_record(clip, entry_x=vessel.cx)


def _one(job: tuple[SourceClip, Path]) -> dict:
    import cv2

    cv2.setNumThreads(1)
    clip, video = job
    out = {"true": check_clip(o87.g1_record(clip), video).passed}
    for k in KINDS:
        rec = wrong(clip, k)
        out[k] = None if rec is None else check_clip(rec, video).passed
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    root = a.source / "O-87"
    ids = sorted(p.name for p in root.iterdir())[: a.limit]
    jobs = [(c, root / c.clip_id / "ground_truth.mp4") for c in iter_family("O-87", ids=set(ids))]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    out = {
        "clips": len(rows),
        "true_passed": sum(r["true"] for r in rows),
        "checked": {k: sum(r[k] is not None for r in rows) for k in KINDS},
        "wrongly_passed": {k: sum(bool(r[k]) for r in rows) for k in KINDS},
    }
    print(json.dumps(out))


if __name__ == "__main__":
    main()
