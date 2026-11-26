"""G-198 source-defect register (plan 5.3, policy D6) and parameter profile, all 10,000 clips.

Counts the adapter's register flags (``zero_area_marked`` refused, ``sliver`` and
``near_right`` followed), checks that ``right_angled_indices`` are exactly the triangles with
a 90 deg angle, measures the design-relevant geometry (triangle overlaps, circles crossing
another triangle, smallest triangles, circles beyond the canvas) and lists the distinct v8
prompts (the design's phrase rules must match every one).

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g198_register.py --out <json>
"""

from __future__ import annotations

import argparse
import json
import logging
import math
from collections import Counter
from pathlib import Path

import numpy as np

from think_gen.blender_train.adapters import g198
from think_gen.blender_train.params import iter_family

logger = logging.getLogger(__name__)


def circle_hits(cx: float, cy: float, r: float, w: list, width: float) -> bool:
    """Whether the ring band (r - width .. r) touches triangle ``w``."""
    radii = (r - width, r - width / 2, r)
    angles = np.linspace(0, 2 * math.pi, 180)
    pts = [(cx + rr * math.cos(a), cy + rr * math.sin(a)) for rr in radii for a in angles]
    return any(g198._inside(p, w) for p in pts)


def q(a: list) -> list[float]:
    """Quantiles 0/1/5/50/95/99/100."""
    if not a:
        return []
    return [round(float(np.percentile(a, k)), 2) for k in (0, 1, 5, 50, 95, 99, 100)]


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    flags: Counter = Counter()
    examples: dict[str, list[str]] = {}
    prompts: Counter = Counter()
    n_tri: Counter = Counter()
    n_right: Counter = Counter()
    mismatch = []
    overlap_clips = []
    ring_hits = []
    ring_out = []
    maxedge, right_maxedge, ring_r, cols, alt = [], [], [], [], []
    sliver_right = []
    xs, ys = [], []
    n = 0
    for clip in iter_family("G-198"):
        n += 1
        prompts[clip.prompt] += 1
        p = clip.parameters
        tris = [t["vertices"] for t in p["triangles"]]
        right = set(p["right_angled_indices"])
        n_tri[len(tris)] += 1
        n_right[len(right)] += 1
        for f in g198.register(p):
            flags[f] += 1
            examples.setdefault(f, [])
            if len(examples[f]) < 12:
                examples[f].append(clip.clip_id)
        rec90 = {
            i
            for i, v in enumerate(tris)
            if any(abs(x - 90) < 0.5 for x in g198.angles(v) if x == x)
        }
        if rec90 != right:
            mismatch.append(clip.clip_id)
        for i, v in enumerate(tris):
            e = max(math.dist(v[k], v[(k + 1) % 3]) for k in range(3))
            maxedge.append(e)
            alt.append(g198.min_altitude(v))
            cols.append(p["triangles"][i]["color"])
            xs += [x for x, _ in v]
            ys += [y for _, y in v]
            if i in right:
                right_maxedge.append(e)
                if 0 < g198.area(v) < g198.SLIVER_AREA:
                    sliver_right.append(clip.clip_id)
        if "overlap" in g198.register(p):
            overlap_clips.append(clip.clip_id)
        for i in right:
            cx, cy, r = g198.circle_of(tris[i])
            ring_r.append(r)
            if any(circle_hits(cx, cy, r + 0.5, tris[j], g198.RING_W) for j in range(len(tris))
                   if j != i):  # fmt: skip
                ring_hits.append(clip.clip_id)
            ring_out.append(min(cx - r, cy - r, 1024 - cx - r, 1024 - cy - r))
    cols = np.asarray(cols)
    report = {
        "family": "G-198",
        "clips": n,
        "n_triangles": dict(sorted(n_tri.items())),
        "n_right": dict(sorted(n_right.items())),
        "flags": dict(flags),
        "examples": examples,
        "right_index_mismatch": len(mismatch),
        "overlap_clips": len(overlap_clips),
        "overlap_examples": overlap_clips[:12],
        "ring_touches_other_triangle_clips": len(set(ring_hits)),
        "ring_touch_examples": sorted(set(ring_hits))[:12],
        "ring_margin_to_canvas_q": q(ring_out),
        "ring_radius_q": q(ring_r),
        "max_edge_q": q(maxedge),
        "right_max_edge_q": q(right_maxedge),
        "min_altitude_q": q(alt),
        "sliver_right_clips": len(set(sliver_right)),
        "vertex_x_q": q(xs),
        "vertex_y_q": q(ys),
        "color_min": cols.min(0).tolist(),
        "color_max": cols.max(0).tolist(),
        "color_dist_bg_q": q(np.linalg.norm(cols - np.asarray(g198.BACKGROUND), axis=1).tolist()),
        "prompts": dict(prompts),
    }
    a.out.write_text(json.dumps(report, indent=1) + "\n")
    logger.info(json.dumps({k: v for k, v in report.items() if k != "examples"}))


if __name__ == "__main__":
    main()
