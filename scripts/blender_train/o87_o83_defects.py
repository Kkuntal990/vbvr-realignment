"""Defect register counts for O-87 and O-83 over all 10,000 clips (parameters only).

Usage (cluster): PYTHONPATH=src .venv/bin/python scripts/blender_train/o87_o83_defects.py
"""

from __future__ import annotations

import json
from collections import Counter

import numpy as np

from think_gen.blender_train.adapters import o83, o87
from think_gen.blender_train.params import iter_family


def convex(q: list) -> bool:
    """Whether the quad (TL, TR, BR, BL) is strictly convex with a consistent orientation."""
    s = []
    for i in range(4):
        a, b, c = np.asarray(q[i]), np.asarray(q[(i + 1) % 4]), np.asarray(q[(i + 2) % 4])
        s.append(float(np.cross(b - a, c - b)))
    return all(v > 0 for v in s) or all(v < 0 for v in s)


def main() -> None:
    """Count every flagged source quirk per family."""
    out: dict[str, dict] = {}
    flags: Counter = Counter()
    shapes: Counter = Counter()
    n = 0
    for clip in iter_family("O-87"):
        rec = o87.build(clip)
        n += 1
        flags.update(rec.flags)
        shapes[rec.scene["shape"]] += 1
    out["O-87"] = {"clips": n, "flags": dict(flags), "shapes": dict(shapes)}
    flags, n = Counter(), 0
    for clip in iter_family("O-83"):
        n += 1
        q = o83.target_corners(clip.parameters)
        if not convex(q):
            flags["target_not_convex"] += 1
        if any(not (0 <= x <= 1024 and 0 <= y <= 1024) for x, y in q):
            flags["target_outside_canvas"] += 1
        if clip.parameters["objects"].get("occlusions"):
            flags["has_grey_patch"] += 1
    out["O-83"] = {"clips": n, "flags": dict(flags)}
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
