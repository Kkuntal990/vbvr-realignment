"""O-18 wrong-answer controls for gate G1: a refracted ray at a wrong angle must be rejected.

The answer is a 3 px stroke, which the standard controls only move or delay as a whole. The
matching wrong answers redraw the refracted ray with the generator's own end-point rule at
a wrong refraction angle: off by 1.5 deg or 4 deg either way (``+1.5``, ``-1.5``, ``+4``,
``-4``) and not refracted at all (``straight``: it continues the incident direction). Each
must be rejected by :func:`gate_g1.check_clip`.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o18_answer_control.py --limit 20
"""

from __future__ import annotations

import argparse
import copy
import json
import math
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip, iter_family

KINDS = ("+1.5", "-1.5", "+4", "-4", "straight")


def refracted_end(theta_r_deg: float) -> list[float]:
    """The generator's end point of the refracted ray for refraction angle ``theta_r``."""
    t = math.radians(theta_r_deg)
    x = 512 + 462 * math.tan(t)
    if 50 <= x <= 974:
        return [x, 974.0]
    if x > 974:
        return [974.0, min(512 + 462 / math.tan(t), 974.0)]
    return [50.0, min(512 + 462 / abs(math.tan(t)), 974.0)]


def wrong_clip(clip: SourceClip, kind: str) -> SourceClip:
    """``clip`` with its refracted ray at a wrong angle."""
    p = copy.deepcopy(clip.parameters)
    tr = p["theta_refracted_degrees"]
    tr = p["theta_incident_degrees"] if kind == "straight" else tr + float(kind)
    ref = next(o for o in p["objects"] if o["type"] == "refracted")
    ref["end"] = refracted_end(tr)
    p["theta_refracted_degrees"] = tr
    return SourceClip(clip.family, clip.clip_id, clip.video, clip.prompt, p)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=20)
    a = ap.parse_args()
    root = a.source / "O-18"
    ids = sorted(p.name for p in root.iterdir())[: a.limit]
    out = {"clips": 0, "true_passed": 0, "wrongly_passed": dict.fromkeys(KINDS, 0)}
    for clip in iter_family("O-18", ids=set(ids)):
        video = root / clip.clip_id / "ground_truth.mp4"
        out["clips"] += 1
        out["true_passed"] += check_clip(adapters.build(clip), video).passed
        for k in KINDS:
            out["wrongly_passed"][k] += check_clip(
                adapters.build(wrong_clip(clip, k)), video
            ).passed
    print(json.dumps(out))


if __name__ == "__main__":
    main()
