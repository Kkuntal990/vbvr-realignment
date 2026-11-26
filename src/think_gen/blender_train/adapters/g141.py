"""G-141 identify the polygon with the most sides: a black circle grows round it.

Facts measured 2026-11-23 on the staged source clips (``outputs/blender-train-1m/source``;
scratch measurements in the brief's scratch folder, re-checked by gate G1 on 200 clips):

* every clip is 36 frames at 16 fps; background (251, 253, 250); nothing moves;
* four regular polygons, always at canvas x = 204.8, 409.6, 614.4, 819.2 and y = 512
  (10,000/10,000), 3-9 sides, circumradius ``size`` (41.0-81.9 px), **one vertex straight
  up** (a square is a diamond), filled with the parameter colour (pastel, every channel
  150-230) and outlined by a ~1 px black line;
* the answer is a black ring centred on ``shapes[target_index]``: it is absent on frames
  0-7, appears on frame 8 and grows linearly, outer radius ``1.3 * size * (f - 7) / 12``
  (median stroke radius within 1 px of that minus half the stroke on 20/20 clips), full
  size ``1.3 * size`` from frame 19 to the end; stroke ``RING_W`` px, drawn inward from the
  outer radius (PIL ellipse outline).

Register (all 10,000 clips, ``params.iter_family``): the most-sided polygon is unique in
every clip (0 ties) and ``target_index`` always points at it (0 mismatches); there is no
source defect to follow or exclude. Colours carry no task information and can be nearly
identical (closest pair in a clip 1 RGB apart): nothing here relies on them.

G1 supplement (:func:`g1_check`): the pixel comparison cannot tell a heptagon from an
octagon of the same circumradius (their outlines differ by ~2 px, inside the edge band),
so every polygon's number of sides is also read from the source first frame by fitting
the regular n-gon boundary model (vertex up, size and centre free) to 360 rays, and the
record's ``num_edges`` must be the clear best fit. It also takes the shape inventory: 661 of
10,000 clips hold a polygon within 60 RGB of the background (G1's background tolerance), so a
record missing that polygon would pass G1's pixel test (the ``drop`` control passed once on
the first 20 staged clips before this was added).
"""

from __future__ import annotations

import math
from typing import Any

import cv2
import numpy as np

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-141"
FRAMES, FPS = 36, 16.0
BACKGROUND = (251, 253, 250)
INK = (0, 0, 0)
RING_GROW = 1.3  # full outer ring radius over the polygon's circumradius
RING_START, RING_FULL = 8, 19  # first visible frame; first full-size frame
RING_W = 5.0
CENTRES_X = (204.8, 409.6, 614.4, 819.2)
ROW_Y = 512.0


def ring_scale(f: int) -> float:
    """Outer ring radius on frame ``f`` as a share of its full radius (0 before it shows)."""
    if f < RING_START:
        return 0.0
    return min(1.0, (f - RING_START + 1) / (RING_FULL - RING_START + 1))


def polygon(n: int, r: float) -> list[list[float]]:
    """Local vertices (canvas px, y down) of a regular ``n``-gon, circumradius ``r``, vertex up."""
    return [
        [
            round(r * math.cos(math.radians(90 + 360 * k / n)), 3),
            round(-r * math.sin(math.radians(90 + 360 * k / n)), 3),
        ]
        for k in range(n)
    ]


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-141 record."""
    p = clip.parameters
    shapes = p["shapes"]
    target = int(p["target_index"])
    ents = []
    for i, s in enumerate(shapes):
        x, y = s["center"]
        n, r = int(s["num_edges"]), float(s["size"])
        ents.append(
            Entity(
                f"shape_{i}",
                "polygon",
                "task",
                Geom("poly", {"points": polygon(n, r)}),
                tuple(int(v) for v in s["color"]),
                constant_track(FRAMES, x=x, y=y),
                attrs={"num_edges": n, "size": r},
            )
        )
    t = shapes[target]
    x, y = t["center"]
    ents.append(
        Entity(
            "ring",
            "answer_ring",
            "task",
            Geom("ring", {"r": round(RING_GROW * float(t["size"]), 3), "width": RING_W}),
            INK,
            [
                state(x, y, visible=f >= RING_START, scale=round(max(ring_scale(f), 1e-3), 4))
                for f in range(FRAMES)
            ],
            answer_dependent=True,
            attrs={"target": f"shape_{target}"},
        )
    )
    sides = [int(s["num_edges"]) for s in shapes]
    flags = []
    if sides.count(max(sides)) != 1:
        flags.append("tie")
    if sides[target] != max(sides):
        flags.append("target_not_most_sides")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"target_index": target, "num_edges": sides},
        background=BACKGROUND,
        events=[
            {"frame": RING_START - 1, "type": "before_ring"},
            {"frame": RING_START, "type": "ring_appears"},
            {"frame": RING_FULL, "type": "ring_full"},
        ],
        flags=flags,
    )


# ---------------------------------------------------------------------------- G1 supplement
# The number of sides read from the source picture (ported from the Omni training check
# ``omni_train/adapters/g141_shape.py``, here on the abstract frame's binary mask).

RAYS = 360
THETA = np.deg2rad(np.arange(RAYS, dtype=np.float64))  # image angle, y down
CANDIDATES = tuple(range(3, 13))
SCALE_BAND = 0.12  # the fitted circumradius may differ from the record's by this share
TRIM = 0.92  # share of the rays whose residual counts
CLEAR = 0.9  # the record's n must beat the runner-up's residual by this factor
FG_TOL = 30  # summed |RGB| from the background that counts as a drawn shape
MIN_SHAPE_PX = 300


def model(n: int, theta: np.ndarray) -> np.ndarray:
    """Boundary radius of a regular n-gon of circumradius 1, a vertex straight up."""
    step = 2 * np.pi / n
    phi = np.abs(np.mod(theta + np.pi / 2 + step / 2, step) - step / 2)
    return np.cos(np.pi / n) / np.cos(np.pi / n - phi)


def mask_boundary(mask: np.ndarray, centre: tuple[float, float], radius: float) -> np.ndarray:
    """Outermost mask pixel along each ray (px from ``centre``; NaN where none)."""
    radii = np.arange(0.4 * radius, 1.6 * radius, 0.25)
    xs = (centre[0] + np.cos(THETA)[:, None] * radii[None, :]).astype(np.float32)
    ys = (centre[1] + np.sin(THETA)[:, None] * radii[None, :]).astype(np.float32)
    samples = cv2.remap(mask.astype(np.float32), xs, ys, cv2.INTER_LINEAR)
    rho = np.full(RAYS, np.nan)
    for i in range(RAYS):
        above = np.flatnonzero(samples[i] > 0.5)
        if len(above) and above[-1] < len(radii) - 1:
            rho[i] = radii[above[-1]]
    return rho


def fit_sides(rho: np.ndarray, radius: float) -> dict[int, float] | None:
    """Trimmed RMS residual (px) of every candidate n; None if under 80 % of rays read."""
    ok = np.isfinite(rho)
    if ok.mean() < 0.80:
        return None
    theta, y = THETA[ok], rho[ok]
    out: dict[int, float] = {}
    for n in CANDIDATES:
        design = np.stack([model(n, theta), -np.cos(theta), -np.sin(theta)], axis=1)
        coef, *_ = np.linalg.lstsq(design, y, rcond=None)
        if abs(coef[0] / radius - 1) > SCALE_BAND:
            out[n] = float("inf")
            continue
        resid = np.sort((y - design @ coef) ** 2)[: int(TRIM * len(y))]
        out[n] = float(np.sqrt(resid.mean()))
    return out


def read_sides(frame: np.ndarray, centre: tuple[float, float], radius: float) -> dict[str, Any]:
    """Best-fitting side count of the shape under ``centre`` in a source RGB frame."""
    fg = (np.abs(frame.astype(np.int32) - np.asarray(BACKGROUND)).sum(-1) > 30).astype(np.uint8)
    _, lab, _, _ = cv2.connectedComponentsWithStats(fg, connectivity=8)
    k = lab[int(round(centre[1])), int(round(centre[0]))]
    if k == 0:
        return {"read": None, "why": "no shape under the centre"}
    fit = fit_sides(mask_boundary(lab == k, centre, radius), radius)
    if fit is None:
        return {"read": None, "why": "outline not measurable"}
    order = sorted(fit, key=fit.get)
    return {"read": order[0], "rmse": fit[order[0]], "next": order[1], "fit": fit}


def g1_check(rec: TaskRecord, frames: list[np.ndarray]) -> list[str]:
    """G1 supplement on the source first frame: the shape inventory and every side count.

    Inventory: G1's unexplained-pixel test treats a pixel within 60 RGB of the background as
    background, and some pastel polygons are that light (a clip whose first shape is
    (220, 225, 220) passed the ``drop`` control), so every source shape (a connected region
    more than ``FG_TOL`` from the background, outline included) must hold a record polygon's
    centre and every record polygon must sit on a source shape.
    """
    out = []
    fg = np.abs(frames[0].astype(np.int32) - np.asarray(BACKGROUND)).sum(-1) > FG_TOL
    n, lab, stats, cents = cv2.connectedComponentsWithStats(fg.astype(np.uint8), connectivity=8)
    shapes = [e for e in rec.entities if e.kind == "polygon"]
    held = set()
    for e in shapes:
        s = e.track[0]
        k = lab[int(round(s["y"])), int(round(s["x"]))]
        if k == 0:
            out.append(f"{e.id}: no source shape under its centre")
        held.add(k)
    for k in range(1, n):
        if stats[k, cv2.CC_STAT_AREA] >= MIN_SHAPE_PX and k not in held:
            x, y = cents[k]
            out.append(f"source shape at ({x:.0f}, {y:.0f}) missing from the record")
    for e in rec.entities:
        if e.kind != "polygon":
            continue
        n = len(e.geom.params["points"])
        s = e.track[0]
        r = max(math.hypot(px, py) for px, py in e.geom.params["points"])
        got = read_sides(frames[0], (s["x"], s["y"]), r)
        if got["read"] is None:
            out.append(f"{e.id}: sides unreadable ({got['why']})")
            continue
        fit = got["fit"]
        rival = min(v for k, v in fit.items() if k != n)
        if got["read"] != n or not fit[n] <= CLEAR * rival:
            out.append(f"{e.id}: sides read {got['read']}, record {n}")
    return out
