"""G-35 source-defect register over all 10,000 clips (plan section 5.3, policy D6).

Counts every defect class the adapter handles and how many clips the shipped record
excludes; also the design-side arrow layout (front of the ball / behind it / none) from
pure geometry. Writes ``outputs/blender-train-1m/register/G-35.json``.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g35_register.py
"""

from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path

import numpy as np

from think_gen.blender_train.adapters import g35
from think_gen.blender_train.params import iter_family

BEND_DEG = 2.0
FALLBACK_PX = 40.0
OUT = Path("outputs/blender-train-1m/register/G-35.json")


def _angle(a: np.ndarray, b: np.ndarray) -> float:
    c = float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def _specular(prev: np.ndarray, q: np.ndarray) -> np.ndarray:
    """Reflect direction ``prev`` at contact point ``q``."""
    on_x = min(abs(q[0] - g35.LO), abs(q[0] - g35.HI)) < g35.WALL_TOL
    return np.array([-prev[0], prev[1]]) if on_x else np.array([prev[0], -prev[1]])


def bends(route: np.ndarray) -> list[float]:
    """Deviation (deg) of every leg after a contact from the specular continuation."""
    pts = [route[0]]
    for p in route[1:]:
        if np.linalg.norm(p - pts[-1]) > 0.5:
            pts.append(p)
    pts = np.array(pts)
    out = []
    for i in range(1, len(pts) - 1):
        out.append(_angle(_specular(pts[i] - pts[i - 1], pts[i]), pts[i + 1] - pts[i]))
    return out


def fallback_miss(route: np.ndarray) -> float:
    """Distance from the target to the specular continuation from the last contact."""
    if len(route) < 3:
        return 0.0
    q, prev = route[-2], route[-2] - route[-3]
    d = _specular(prev, q)
    d = d / np.linalg.norm(d)
    w = route[-1] - q
    return float(abs(w[0] * d[1] - w[1] * d[0])) if w @ d > 0 else float(np.linalg.norm(w))


def main() -> None:
    """CLI entry point."""
    c = Counter()
    turns, layouts = [], Counter()
    for clip in iter_family(g35.FAMILY):
        p = clip.parameters
        src = g35.source_points(p)
        c["clips"] += 1
        legs = np.linalg.norm(np.diff(src, axis=0), axis=1)
        legs = legs[legs > 0.5]
        if len(legs) > 1 and legs.max() / legs.min() > 1.05:
            c["speed_jump_equal_time_legs"] += 1
        b = bends(src)
        if b and b[-1] > BEND_DEG:
            c["final_leg_not_specular"] += 1
        if any(x > BEND_DEG for x in b[:-1]):
            c["interior_contact_not_specular"] += 1
        if fallback_miss(src) > FALLBACK_PX:
            c["fallback_last_leg"] += 1
        try:
            rec = g35.build(clip)
        except ValueError:
            c["excluded"] += 1
            continue
        for f in rec.flags:
            c[f] += 1
        turns.append(abs(rec.scene["arrow_turn_deg"]))
        layouts[rec.scene["layout"]] += 1
        route = np.array(rec.scene["route"])
        others = [
            np.array([e.track[0]["x"], e.track[0]["y"]])
            for e in rec.entities
            if e.kind == "target_circle" and e.attrs["target_id"] != rec.answer["target_id"]
        ]
        crosses = False
        for o in others:
            for a, bb in zip(route[:-1], route[1:]):
                ab = bb - a
                t = np.clip((o - a) @ ab / max(ab @ ab, 1e-9), 0, 1)
                if np.linalg.norm(a + t * ab - o) < g35.RING_R:
                    crosses = True
        c["rolls_over_another_ring"] += crosses
    t = np.array(turns)
    report = {
        "family": g35.FAMILY,
        "counts": dict(sorted(c.items())),
        "arrow_turn_deg_quantiles": {
            q: round(float(np.quantile(t, q)), 3) for q in (0.5, 0.9, 0.99, 1.0)
        },
        "layouts": dict(layouts),
        "policy": {
            "speed_jump_equal_time_legs": "re-timed: one uniform deceleration (all clips)",
            "final_leg_not_specular": "re-solved: exact reflection route, same contacts",
            "interior_contact_not_specular": "re-solved with the final leg",
            "fallback_last_leg": "re-solved; excluded where the arrow turns > MAX_TURN",
            "starts_on_wall": "followed: immediate bounce",
            "no_wall_hit": "followed",
            "rolls_over_another_ring": "staged: flat vinyl rings, the ball rolls over them",
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
