"""G-19 supplementary G1 controls: the objects end in the wrong order or on the wrong axis.

The standard four controls (drop, shift, late, recolor) never put an object in another
object's slot, so they cannot show that G1 sees a wrong sort. Each control here rebuilds the
record from edited parameters, keeping the source timing:

* ``reverse``       every object goes to the slot of its mirror rank (the other sort order);
* ``swap_adjacent`` the two objects closest in size exchange targets (the hardest swap:
                    sizes differ by as little as x1.2, and 1,944 clips repeat a colour);
* ``transpose``     a row becomes a column through the same centre and vice versa.

G1 must reject every one on every clip. Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g19_answer_control.py \
        --source outputs/blender-train-1m/source [--limit 20] [--workers 8]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip, iter_family

logger = logging.getLogger(__name__)
FAMILY = "G-19"
CONTROLS = ("reverse", "swap_adjacent", "transpose")


def mutate(clip: SourceClip, kind: str) -> SourceClip:
    """The clip with its targets reassigned by control ``kind``."""
    c = copy.deepcopy(clip)
    obs = c.parameters["objects"]
    by_size = sorted(obs, key=lambda o: o["size"])
    targets = [list(o["target_position"]) for o in by_size]
    if kind == "reverse":
        for o, t in zip(by_size, reversed(targets)):
            o["target_position"] = t
    elif kind == "swap_adjacent":
        k = min(range(len(by_size) - 1), key=lambda i: by_size[i + 1]["size"] / by_size[i]["size"])
        a, b = by_size[k], by_size[k + 1]
        a["target_position"], b["target_position"] = b["target_position"], a["target_position"]
    elif kind == "transpose":
        for o in obs:
            x, y = o["target_position"]
            o["target_position"] = [y, x]
    else:
        raise ValueError(kind)
    return c


def _one(args: tuple) -> dict:
    clip, video = args
    out = {"clip": clip.clip_id, "repeated_colour": None}
    for kind in CONTROLS:
        rec = adapters.build(mutate(clip, kind))
        out[kind] = check_clip(rec, video).passed
        out["repeated_colour"] = "repeated_colour" in rec.flags
    return out


def _one_thread() -> None:
    import cv2

    cv2.setNumThreads(1)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/blender-train-1m/source"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path, default=Path("outputs/blender-train-1m/g1"))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / FAMILY
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family(FAMILY, ids=set(ids))}
    jobs = [(clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers, initializer=_one_thread) as ex:
        rows = list(ex.map(_one, jobs))
    report = {
        "family": FAMILY,
        "controls": list(CONTROLS),
        "checked": len(rows),
        "wrongly_passed": {k: sum(bool(r[k]) for r in rows) for k in CONTROLS},
        "repeated_colour_clips": sum(bool(r["repeated_colour"]) for r in rows),
        "rows": rows,
    }
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / f"{FAMILY}_answer_control.json").write_text(json.dumps(report, indent=1) + "\n")
    logger.info(json.dumps({k: v for k, v in report.items() if k != "rows"}))


if __name__ == "__main__":
    main()
