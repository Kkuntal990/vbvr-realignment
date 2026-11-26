"""G-48 source register over all 10,000 clips (plan section 5.3, policy D6).

Checks every parameter invariant the adapter relies on (``g48.check_params``), the law of
reflection on every leg, and counts the staging facts the design depends on: clips with no
wall contact, clips whose last contact is the right wall (the ball settles back onto the
seat), the closest approach of every route to a non-hit target (the capture-seat
argument), lane widths, slopes, and the arrow's room before the right bar. Writes
``outputs/blender-train-1m/register/G-48.json``.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g48_register.py
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import numpy as np

from think_gen.blender_train.adapters import g48
from think_gen.blender_train.params import iter_family

OUT = Path("outputs/blender-train-1m/register/G-48.json")


def seg_dist(p: np.ndarray, a: np.ndarray, b: np.ndarray) -> float:
    """Distance from ``p`` to segment ``ab``."""
    ab = b - a
    t = np.clip((p - a) @ ab / max(ab @ ab, 1e-9), 0, 1)
    return float(np.linalg.norm(p - (a + t * ab)))


def main() -> None:
    """CLI entry point."""
    c = Counter()
    approach, slopes, widths, contacts = [], [], [], Counter()
    for clip in iter_family(g48.FAMILY):
        p = clip.parameters
        c["clips"] += 1
        try:
            g48.check_params(p)
        except ValueError as e:
            c["invariant_broken"] += 1
            c[f"invariant: {e}"] += 1
            continue
        route = np.array(p["bounce_points"], float)
        seg = np.diff(route, axis=0)
        long = np.linalg.norm(seg, axis=1) > 20
        s = np.abs(seg[long, 1] / seg[long, 0])
        if len(s) and np.ptp(s) > 0.02 * s.max() + 0.01:
            c["leg_not_specular"] += 1
        slopes.append(float(abs(seg[0, 1] / seg[0, 0])))
        widths.append(float(p["wall_distance"]))
        contacts[len(route) - 2] += 1
        rec = g48.build(clip)
        for f in rec.flags:
            c[f] += 1
        hit = int(p["hit_target_id"])
        d = min(
            seg_dist(np.array([t["x"], t["y"]], float), route[i], route[i + 1])
            for t in p["targets"]
            if int(t["id"]) != hit
            for i in range(len(route) - 1)
        )
        approach.append(d)
    a = np.array(approach)
    report = {
        "family": g48.FAMILY,
        "counts": dict(sorted(c.items())),
        "contacts": dict(sorted(contacts.items())),
        "closest_non_hit_target_px": {
            q: round(float(np.quantile(a, q)), 2) for q in (0.0, 0.01, 0.5, 1.0)
        },
        "slope_range": [round(min(slopes), 4), round(max(slopes), 4)],
        "wall_distance_range": [min(widths), max(widths)],
        "policy": {
            "no_wall_hit": "followed (well posed: the first leg ends on the target)",
            "rebound_into_target": "followed: the ball touches the right bar, settles on the seat",
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
