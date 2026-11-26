"""Wrong-answer controls for G-163 (gate G1 supplement).

G1's standard controls drop, shift, delay and recolour entities; none of them circles the
wrong digit or misreads one. This script makes wrong records and requires G1 (with the
adapter's ``calibrate`` and ``g1_check``) to reject every one:

* ``ring_moved``    the circle round 9 is drawn round a non-target digit instead;
* ``ring_missing``  the circle round 9 is left out (only 1 is circled);
* ``extra_ring``    a third circle is drawn round a non-target digit;
* ``value_swap``    the digit 1 is recorded as a digit absent from the clip (as another digit
                    of the clip when all nine are present); its circle stays;
* ``position_swap`` digit 1 and a non-target digit exchange places (the circle follows 1).

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g163_answer_control.py \
        --source outputs/blender-train-1m/source --limit 200 [--workers 8] [--out PATH]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g163
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import iter_family
from think_gen.blender_train.record import TaskRecord

logger = logging.getLogger(__name__)
KINDS = ("ring_moved", "ring_missing", "extra_ring", "value_swap", "position_swap")


def _ring_round(r: TaskRecord, ring_id: str, digit_value: int) -> None:
    """Re-centre ring ``ring_id`` on the position of ``digit_value`` (same radius schedule)."""
    pos = next(n["position"] for n in r.scene["numbers"] if n["value"] == digit_value)
    ring = r.entity(ring_id)
    for s in ring.track:
        s["x"], s["y"] = float(pos[0]), float(pos[1])
    ring.attrs["target"] = f"digit_{digit_value}"


def wrong(rec: TaskRecord, kind: str) -> TaskRecord:
    """A copy of ``rec`` with a wrong answer of ``kind``."""
    r = copy.deepcopy(rec)
    values = [n["value"] for n in r.scene["numbers"]]
    other = next(v for v in values if v not in (1, 9))
    if kind == "ring_moved":
        _ring_round(r, "ring_9", other)
        r.entity("ring_9").id = f"ring_{other}"
    elif kind == "ring_missing":
        r.entities = [e for e in r.entities if e.id != "ring_9"]
    elif kind == "extra_ring":
        extra = copy.deepcopy(r.entity("ring_1"))
        extra.id = f"ring_{other}"
        r.entities.append(extra)
        _ring_round(r, extra.id, other)
    elif kind == "value_swap":
        # A digit absent from the clip; a nine-digit clip has none, so 1 is read as ``other``.
        absent = next((v for v in range(2, 9) if v not in values), other)
        d = r.entity("digit_1")
        d.geom.params["text"] = str(absent)
        d.attrs["value"] = absent
        d.id = f"digit_{absent}" if absent != other else f"digit_{absent}_misread"
        for n in r.scene["numbers"]:
            if n["value"] == 1:
                n["value"] = absent
        r.entity("ring_1").attrs["target"] = d.id
        r.entity("ring_1").id = f"ring_{absent}"
    elif kind == "position_swap":
        # Exchange the parameter positions of 1 and ``other`` and rebuild the record from them.
        nums = r.scene["numbers"]
        a = next(n for n in nums if n["value"] == 1)
        b = next(n for n in nums if n["value"] == other)
        a["position"], b["position"] = b["position"], a["position"]
        r.entities = g163.entities(nums, r.scene["targets"], int(r.scene["font_size"]))
    else:
        raise ValueError(kind)
    return r


def _one(args: tuple) -> dict:
    import cv2

    cv2.setNumThreads(1)
    clip, video = args
    rec = adapters.build(clip)
    out = {"clip": clip.clip_id}
    for kind in KINDS:
        res = check_clip(wrong(rec, kind), video, g163.calibrate, g163.g1_check)
        out[kind] = {"wrongly_passed": res.passed, "reasons": res.reasons[:2]}
    return out


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / "G-163"
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family("G-163", ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_one, jobs))
    blind = {k: [r["clip"] for r in rows if r[k]["wrongly_passed"]] for k in KINDS}
    summary = {"family": "G-163", "checked": len(rows), "wrongly_passed": blind}
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps({**summary, "rows": rows}, indent=1) + "\n")
    logger.info(json.dumps(summary))


if __name__ == "__main__":
    main()
