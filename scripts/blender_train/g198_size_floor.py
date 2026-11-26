"""Count G-198 clips the design refuses at its size floor (all 10,000, no Blender).

Replays the design's camera fit (``designs/g198.py``: elevation ``CAM_ELEV``, azimuth 0, lens
``CAM_LENS`` on a 36 mm sensor, fitted to the plates, the rings and the projector head with
``FRAME_MARGIN``, then centred) with a pinhole model, projects every plate at 512^2 and applies
the design's growth rule (scale a plate under ``MIN_SPAN_PX`` about its centroid, at most
``MAX_GROW``, keeping ``CLEAR_PX`` from every other plate and ring). The per-clip camera jitter
(+-1.5 deg elevation, +-4 deg azimuth) is left at its nominal value, so counts are close to,
not identical with, the render-time decisions.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g198_size_floor.py --out <json>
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
from think_gen.blender_train.blender.designs import g198 as design
from think_gen.blender_train.params import iter_family

logger = logging.getLogger(__name__)
SIZE = 512


class Cam:
    """Look-along camera with Blender's square-sensor perspective projection."""

    def __init__(self, direction: np.ndarray) -> None:
        self.d = direction / np.linalg.norm(direction)
        f = -self.d
        right = np.cross(f, [0.0, 0.0, 1.0])
        self.right = right / np.linalg.norm(right)
        self.up = np.cross(self.right, f)
        self.f = f
        self.k = design.CAM_LENS / 36.0

    def view(self, loc: np.ndarray, p: np.ndarray) -> np.ndarray:
        """(x, y) in [0, 1] view coordinates and depth, like ``world_to_camera_view``."""
        v = p - loc
        z = v @ self.f
        return np.stack([0.5 + (v @ self.right) / z * self.k, 0.5 + (v @ self.up) / z * self.k, z],
                        axis=-1)  # fmt: skip


def fit(cam: Cam, pts: np.ndarray, target: np.ndarray) -> tuple[np.ndarray, float]:
    """The design's fit: distance by bisection, then pan to centre, four rounds."""
    m = design.FRAME_MARGIN

    def ok(dist: float, tgt: np.ndarray) -> bool:
        v = cam.view(tgt + cam.d * dist, pts)
        return bool(np.all((v[:, 0] >= m) & (v[:, 0] <= 1 - m) & (v[:, 1] >= m) &
                           (v[:, 1] <= 1 - m) & (v[:, 2] > 0)))  # fmt: skip

    hi = 60.0
    for _ in range(4):
        lo, hi = 3.0, 90.0
        for _ in range(36):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if ok(mid, target) else (mid, hi)
        v = cam.view(target + cam.d * hi, pts)
        dx = (v[:, 0].min() + v[:, 0].max()) / 2 - 0.5
        dy = (v[:, 1].min() + v[:, 1].max()) / 2 - 0.5
        width = hi * 36.0 / design.CAM_LENS
        shift = cam.right * (dx * width) + cam.up * (dy * width)
        shift[2] = 0.0
        target = target + shift
    return target + cam.d * hi, hi


def one(p: dict, cam: Cam) -> tuple[str, dict]:
    """The design's size-floor decision for one clip's parameters."""
    flags = g198.register(p)
    for f in ("zero_area", "overlap"):
        if f in flags:
            return f, {}
    tris = {f"tri_{i}": [list(map(float, q)) for q in t["vertices"]]
            for i, t in enumerate(p["triangles"])}  # fmt: skip
    rings, targets = {}, {}
    for k, i in enumerate(p["right_angled_indices"]):
        cx, cy, r = g198.circle_of(p["triangles"][i]["vertices"])
        rings[f"circle_{k}"] = (cx, cy, r + 0.5)
        targets[f"circle_{k}"] = f"tri_{i}"
    xs = [q[0] for v in tris.values() for q in v]
    ys = [q[1] for v in tris.values() for q in v]
    for cx, cy, r in rings.values():
        xs += [cx - r, cx + r]
        ys += [cy - r, cy + r]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    pw = design.xy(min(x1 + 110.0, 1010.0), y0 - 120.0)
    head = np.array([pw[0] - 0.9, pw[1] - 0.9, 4.6])
    pts = [[*design.xy(x, y), 0.0] for x in (x0, x1) for y in (y0, y1)]
    pts += [head + d for d in ((0.5, 0.4, 0.4), (-0.5, -0.4, -0.4), (0.5, -0.4, 0.4))]
    target = np.array([*design.xy((x0 + x1) / 2, (y0 + y1) / 2), 0.0])
    loc, _ = fit(cam, np.asarray(pts, float), target)

    def span(v: list) -> float:
        q = cam.view(loc, np.array([[*design.xy(*a), design.PLATE_T] for a in v]))
        return max(np.ptp(q[:, 0]), np.ptp(q[:, 1])) * SIZE

    grown = {}
    for eid, v in list(tris.items()):
        sp = span(v)
        if sp >= design.MIN_SPAN_PX:
            continue
        k = design.MIN_SPAN_PX / max(sp, 1e-6)
        if k > design.MAX_GROW:
            return "too_small", {"plate": eid, "span": round(sp, 1)}
        nv = design.scaled(v, k)
        for oid, w in tris.items():
            if oid != eid and design.tri_gap(nv, w) < design.CLEAR_PX:
                return "grow_touches_plate", {"plate": eid}
        for rid, ring in rings.items():
            if targets[rid] != eid and design.ring_gap(nv, ring) < design.CLEAR_PX:
                return "grow_touches_ring", {"plate": eid}
        tris[eid] = nv
        grown[eid] = round(k, 3)
    for rid, (cx, cy, r) in list(rings.items()):
        if targets[rid] in grown:
            v = tris[targets[rid]]
            rings[rid] = (cx, cy, max(r, max(math.hypot(q[0] - cx, q[1] - cy) for q in v) + 0.5))
    for rid, (cx, cy, r) in rings.items():
        for oid, w in tris.items():
            if oid == targets[rid]:
                continue
            if design.ring_gap(w, rings[rid]) < design.CLEAR_PX:
                return "ring_touches_plate", {"ring": rid, "plate": oid}
            if all(math.hypot(q[0] - cx, q[1] - cy) < r - design.RING_W for q in w):
                return "plate_inside_ring", {"ring": rid, "plate": oid}
    if any(targets[rid] in grown for rid in rings):
        return "grown_right", grown
    return ("grown" if grown else "ok"), grown


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--staged", type=Path, default=Path("outputs/blender-train-1m/source/G-198"))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    el = math.radians(design.CAM_ELEV)
    cam = Cam(np.array([0.0, -math.cos(el), math.sin(el)]))
    counts: Counter = Counter()
    examples: dict[str, list] = {}
    max_k = []
    staged = set()
    if a.staged and a.staged.exists():
        staged = {d.name for d in a.staged.iterdir()}
    staged_kinds: dict[str, list[str]] = {}
    for clip in iter_family("G-198"):
        kind, info = one(clip.parameters, cam)
        counts[kind] += 1
        if clip.clip_id in staged:
            staged_kinds.setdefault(kind, []).append(clip.clip_id)
        examples.setdefault(kind, [])
        if len(examples[kind]) < 10:
            examples[kind].append([clip.clip_id, info])
        if kind in ("grown", "grown_right"):
            max_k.append(max(info.values()))
    report = {
        "family": "G-198",
        "counts": dict(counts),
        "examples": examples,
        "staged_by_kind": {k: v for k, v in staged_kinds.items() if k != "ok"},
        "grow_factor_max_q": [round(float(np.percentile(max_k, q)), 2) for q in (50, 90, 100)]
        if max_k
        else [],
    }
    a.out.write_text(json.dumps(report, indent=1) + "\n")
    logger.info(json.dumps({k: v for k, v in report.items() if k != "examples"}))


if __name__ == "__main__":
    main()
