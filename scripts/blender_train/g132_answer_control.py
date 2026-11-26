"""Wrong-answer controls for G-132 (gate G1 supplement).

The four standard G1 perturbations never put the answer ring on a different candidate, and
never change which candidate fits the gap. Two family controls do, and G1 must reject every
one of them:

* ``slot``: the ring moved to each of the three other candidate slots (sized for that
  candidate, as if it were the answer);
* ``gap``: the cut-out drawn at the size of the decoy farthest in size from the answer (so
  that decoy would be the exact piece). A decoy 1-3 units from the answer differs by under
  4 px and is not a resolvable control; the farthest decoy is >= 25 units away on every
  clip of the 10,000.
* ``gap_near`` (a resolution read-out): the cut-out at the size of the nearest decoy at
  least ``NEAR_UNITS`` units from the answer.

Usage (through ``cluster_run.py``, see the family brief)::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g132_answer_control.py \
        --source outputs/blender-train-1m/source --limit 20 [--workers 8]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g132
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

logger = logging.getLogger(__name__)
FAMILY = "G-132"
NEAR_UNITS = 10  # resolution read-out: the nearest decoy at least this far in size


def wrong_slot(rec: TaskRecord, slot: int) -> TaskRecord:
    """The record with the answer ring around candidate ``slot`` instead."""
    r = copy.deepcopy(rec)
    mark = r.entity("mark")
    cand = r.entity(f"cand_{slot}")
    full = g132.mark_full_radius(cand.attrs["shape"], cand.attrs["size"])
    mark.attrs["target"] = cand.id
    mark.geom.params["r"] = round(full, 3)
    x = g132.MARK_X0 + g132.CAND_DX * slot
    for f, s in enumerate(mark.track):
        s["x"] = round(x, 2)
        rad = g132.mark_radius(f, full)
        if rad is not None:
            s["scale"] = round(rad / full, 4)
    return r


def wrong_gap(rec: TaskRecord, min_units: int | None = None) -> tuple[TaskRecord, int] | None:
    """The record with the cut-out at the size of the decoy farthest from the answer, or
    (``min_units``) of the nearest decoy at least that many size units away."""
    r = copy.deepcopy(rec)
    gap = r.entity("gap")
    ans = int(r.answer["correct_index"])
    decoys = [r.entity(f"cand_{i}") for i in range(4) if i != ans]
    if min_units is None:
        far = max(decoys, key=lambda e: abs(e.attrs["size"] - gap.attrs["size"]))
    else:
        ok = [e for e in decoys if abs(e.attrs["size"] - gap.attrs["size"]) >= min_units]
        if not ok:
            return None
        far = min(ok, key=lambda e: abs(e.attrs["size"] - gap.attrs["size"]))
    zoom = r.scene["zoom"]
    r_far = g132.hole_radius(gap.attrs["shape"], far.attrs["size"], zoom)
    gap.geom = g132.hole_geom(gap.attrs["shape"], r_far)
    r.entity("gap_edge").geom = g132.edge_geom(gap.attrs["shape"], r_far)
    return r, abs(far.attrs["size"] - gap.attrs["size"])


def _one(args: tuple) -> dict:
    clip, video = args
    rec = adapters.build(clip)
    ans = int(rec.answer["correct_index"])
    out = {"clip": clip.clip_id, "slot": {}, "gap": None}
    for s in range(4):
        if s != ans:
            res = check_clip(wrong_slot(rec, s), video)
            out["slot"][s] = {"passed": res.passed, "reasons": res.reasons[:2]}
    bad, units = wrong_gap(rec)
    res = check_clip(bad, video)
    out["gap"] = {"passed": res.passed, "units": units, "reasons": res.reasons[:2]}
    near = wrong_gap(rec, NEAR_UNITS)
    if near is not None:
        res = check_clip(near[0], video)
        out["gap_near"] = {"passed": res.passed, "units": near[1]}
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / FAMILY
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family(FAMILY, ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    slot_checked = sum(len(r["slot"]) for r in rows)
    slot_blind = [(r["clip"], s) for r in rows for s, v in r["slot"].items() if v["passed"]]
    gap_blind = [r["clip"] for r in rows if r["gap"]["passed"]]
    summary = {
        "family": FAMILY,
        "clips": len(rows),
        "slot_controls": slot_checked,
        "slot_wrongly_passed": slot_blind,
        "gap_controls": len(rows),
        "gap_wrongly_passed": gap_blind,
        "gap_units_min": min(r["gap"]["units"] for r in rows) if rows else None,
        "gap_near_controls": sum("gap_near" in r for r in rows),
        "gap_near_wrongly_passed": [
            (r["clip"], r["gap_near"]["units"]) for r in rows if r.get("gap_near", {}).get("passed")
        ],
    }
    logger.info(json.dumps(summary))
    if a.out:
        a.out.write_text(json.dumps({"summary": summary, "rows": rows}, indent=1) + "\n")


if __name__ == "__main__":
    main()
