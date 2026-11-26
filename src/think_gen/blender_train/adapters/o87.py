"""O-87 fluid diffusion: a drop of ink falls into a vessel of water and spreads through it.

Parameters (all 10,000 clips): ``objects.beaker`` (``shape`` one of cone_up / bulb /
cylinder / hourglass / cone_down / rectangle, ``bounds``, ``water_surface_y``),
``objects.droplet.initial_position`` (y = 176 always; x = vessel centre +
``position_ratio`` x 0.35 x width, ratio -0.5..0.5) and ``ink_color_rgb`` (30 colours).
Constant in every clip: 128 frames at 16 fps, ``final_concentration`` 0.8,
``temperature_factor``, droplet ``volume_ml`` 0.5. ``diffusion_coefficient`` (1.71-2.01)
and ``ink_to_water_ratio`` do not measurably change the source's spread (correlation with
the fitted front speed -0.25 / 0.20 over 200 clips). One v8 prompt for all 10,000 clips.

Facts measured 2026-11-23 on the 200 staged clips
(``scripts/blender_train/o87_measure.py``):

* **Drawing.** Background (227, 229, 226); water (217, 233, 242) fills the vessel below
  ``water_surface_y``; thin blue-grey walls; a base plate (177, 198, 219) under the vessel
  floor (rows ``bottom`` .. ``bottom + 9``); a tan bench (197, 177, 157) from row
  ``bottom + 11`` down. The vessel outline is a per-shape profile of the normalised height,
  identical across clips (``PROFILE``, 51 rows, median of 24 clips per shape, spread < 0.02).
* **Drop.** A ~6 px dot in the ink colour falls from rest at y = 176:
  ``y = 176 + 0.9 f + 0.3 f^2`` (discrete constant acceleration 0.6 px/frame^2, 200/200
  clips), and vanishes on the first frame ``f`` with ``0.3 f^2 + 0.9 f >= h - 1.5``
  (``h = water_surface_y - 176``; 200/200).
* **Spread.** From that frame the dyed water is one flat colour, water + 0.507 (ink - water)
  (p5-p95 0.501-0.520), filling the water inside a half-disc about the entry point
  ``(x, water_surface_y)`` whose radius grows linearly: ``r = 14.4 + 4.82 (f - entry)``
  (per-clip slope p5-p95 4.52-5.17 px/frame). The front is lobed: IoU of the disc model
  with the dyed region median 0.91, p5 0.81. The last frame is fully dyed in only 39 of
  200 clips; 46 are under 90 % dyed (tall water columns).

Gate G1 (:func:`g1_record`): the dye is modelled as the region above with a tolerance band
only along its free arc (walls, floor and surface bound it exactly), growing with the front
(``g1_out``: 18 px + 0.11 r, at most 60 px; the clip's own speed spread and lobes); a
colour-scored core and rim inside the arc; two explain-only blend-colour twins of the band
(the source front is feathered); and per-clip tight colour tolerances (``g1_explain_tol``,
``g1_near_tol``, ``g1_agree_tol`` = 0.6 x the dye's distance to background / water, 8-60
RGB), without which a pale dye (e.g. (255, 218, 185): 16 RGB from the background) is
invisible to G1. The drop (a ~6 px dot) and the water are explain-only.

The source's fall (0.6 px/frame^2) is about 1/850 of gravity at the natural scale
(0.075 mm per canvas px); no real drop falls like that. The shipped record therefore stages
it physically (``staged_drop``): the drop hangs from a burette tip at the source's start
point and falls under real gravity to reach the surface on the source's entry frame.
:func:`g1_record` keeps the source's own fall for gate G1.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-87"
FRAMES, FPS = 128, 16.0
BACKGROUND = (227, 229, 226)
WATER = (217, 233, 242)
TABLE = (197, 177, 157)
BASE = (177, 198, 219)
WALL = (150, 170, 190)
DYE_BLEND = 0.507
DROP_Y0 = 176.0
DROP_V, DROP_A = 0.9, 0.3  # y = y0 + V f + A f^2
DROP_R_SRC = 2.0  # the ~6 px dot; a 2 px disc keeps the mask off its codec-blurred rim
ENTRY_SLACK = 1.5
FRONT_R0, FRONT_V = 14.4, 4.82
BASE_H, TABLE_GAP = 10.0, 11.0
MM_PER_PX = 0.075  # natural scale: a 1024 px canvas is 7.7 cm (vessels 3.8-5.4 cm tall)
G_MM_S2 = 9810.0
DROP_MM = 5.6  # natural pendant drop diameter at release (0.09 ml)
# G1 dye-front representation (measured on the 200 staged clips, scripts/blender_train/
# o87_measure.py): the source's lobed front reaches beyond the modelled arc by up to ~60 px
# (largest blob beyond r + 48 + 9 over 200 clips: 1-5 clips over 150 px depending on the
# front model; beyond r + 32: 61 clips; G1 run 2 at G1_OUT 48: 7 clips with a lobe 10 px
# past the band), so only the free arc - never the walls, floor or surface, which bound the
# dye exactly - gets a tolerance band. G1_IN / G1_RIM: the colour-scored core stops G1_IN
# inside the arc, and its outer G1_RIM px are scored as their own entity so a front modelled
# too far out is caught. A 40 px shift of the dye is still caught at the walls.
G1_IN, G1_OUT, G1_RIM = 26.0, 60.0, 36.0
# The outer band grows with the front: a young cloud's lobes are small (so the entry point is
# checked to ~20 px on the first frames after entry), an old front carries the accumulated
# spread of the clip's own speed (sd 0.15 px/frame) and its lobes.
G1_OUT_BASE, G1_OUT_SLOPE = 18.0, 0.11
RIM_MIN_LEN = 160.0
BAND_W = 12.0


def g1_out(r: float) -> float:
    """Outer tolerance (px) beyond a modelled front of radius ``r``."""
    return min(G1_OUT, G1_OUT_BASE + G1_OUT_SLOPE * r)


# Outer half-width / (width / 2) at 51 evenly spaced heights, top (0) to bottom (1); the
# water reaches 0.015 less (the wall line). Measured on frame 0 of 24 clips per shape.
PROFILE: dict[str, list[float]] = {
    "cone_up": [0.6967, 0.6892, 0.6967, 0.7043, 0.7093, 0.7183, 0.7237, 0.7311, 0.7362, 0.7439,
                0.7503, 0.7578, 0.7544, 0.7594, 0.7686, 0.7744, 0.7794, 0.7895, 0.7945, 0.7995,
                0.8095, 0.8145, 0.8198, 0.8296, 0.8355, 0.8423, 0.8496, 0.8582, 0.8634, 0.8697,
                0.8778, 0.8847, 0.89, 0.8984, 0.9048, 0.9126, 0.9192, 0.9267, 0.9348, 0.9398,
                0.9474, 0.954, 0.9599, 0.9687, 0.9752, 0.9846, 1.005, 1.01, 1.0198, 1.0251, 1.0301],
    "bulb": [0.6047, 0.6326, 0.6663, 0.6977, 0.7256, 0.75, 0.7773, 0.7995, 0.818, 0.8359, 0.8528,
             0.8697, 0.8802, 0.889, 0.902, 0.9127, 0.922, 0.9289, 0.9375, 0.9434, 0.9449, 0.9499,
             0.95, 0.9535, 0.9545, 0.9545, 0.9536, 0.9517, 0.9499, 0.9455, 0.9422, 0.9364,
             0.9298, 0.9227, 0.9136, 0.9045, 0.8933, 0.8818, 0.8683, 0.8558, 0.8391, 0.8195,
             0.8043, 0.7814, 0.7591, 0.7364, 0.709, 0.6793, 0.65, 0.614, 0.5867],
    "rectangle": [1.0348] + [1.0261] * 50,
    "hourglass": [1.0382, 1.0286, 1.0248, 1.0191, 1.0048, 0.995, 0.9775, 0.96, 0.939, 0.9186,
                  0.895, 0.8739, 0.8519, 0.8296, 0.8095, 0.79, 0.7702, 0.7494, 0.7327, 0.7193,
                  0.7041, 0.691, 0.6823, 0.6742, 0.6692, 0.6667, 0.669, 0.6742, 0.6797, 0.6899,
                  0.7022, 0.7173, 0.733, 0.7511, 0.7707, 0.7899, 0.8091, 0.8311, 0.8516, 0.8727,
                  0.8942, 0.9148, 0.9321, 0.9495, 0.966, 0.9804, 1.0095, 1.0191, 1.0239, 1.0286,
                  1.029],
    "cone_down": [1.0373, 1.0191, 1.0138, 1.0046, 0.9956, 0.988, 0.9761, 0.9689, 0.957, 0.9475,
                  0.9375, 0.9262, 0.918, 0.9092, 0.8993, 0.8906, 0.8789, 0.863, 0.8581, 0.8466,
                  0.8413, 0.8307, 0.8201, 0.8095, 0.8, 0.7911, 0.7831, 0.773, 0.7637, 0.7539,
                  0.746, 0.7354, 0.7279, 0.7177, 0.7111, 0.7018, 0.6914, 0.6823, 0.6741, 0.6658,
                  0.655, 0.6455, 0.6374, 0.6289, 0.6186, 0.6092, 0.6038, 0.5938, 0.5835, 0.5752,
                  0.5767],
    "cylinder": [1.0364] + [1.0283] * 50,
}  # fmt: skip
WALL_LINE = 0.015
SHAPE_NAMES = {
    "cone_up": "wide-based conical flask",
    "bulb": "round-bellied jar",
    "cylinder": "tall beaker",
    "hourglass": "waisted vessel",
    "cone_down": "conical measure",
    "rectangle": "rectangular tank",
}


class Vessel:
    """Canvas geometry of one clip's vessel (x right, y down, px)."""

    def __init__(self, p: dict[str, Any]) -> None:
        bk = p["objects"]["beaker"]
        b = bk["bounds"]
        self.shape = bk["shape"]
        self.left, self.right = float(b["left"]), float(b["right"])
        self.top, self.bottom = float(b["top"]), float(b["bottom"])
        self.cx = (self.left + self.right) / 2
        self.hw = (self.right - self.left) / 2
        self.h = self.bottom - self.top
        self.ws = float(bk["water_surface_y"])
        self._prof = np.asarray(PROFILE[self.shape], float)

    def outer(self, y: float | np.ndarray) -> np.ndarray:
        """Outer half-width (px) at canvas row ``y``."""
        v = np.clip((np.asarray(y, float) - self.top) / self.h, 0.0, 1.0)
        k = np.linspace(0.0, 1.0, len(self._prof))
        return np.interp(v, k, self._prof) * self.hw

    def inner(self, y: float | np.ndarray) -> np.ndarray:
        """Water half-width (px) at canvas row ``y``."""
        return self.outer(y) - WALL_LINE * self.hw

    def water_polygon(self, n: int = 64) -> list[tuple[float, float]]:
        """Closed outline of the water (canvas px), surface first, clockwise on screen."""
        ys = np.linspace(self.ws, self.bottom, n)
        right = [(self.cx + float(self.inner(y)), float(y)) for y in ys]
        left = [(self.cx - float(self.inner(y)), float(y)) for y in ys[::-1]]
        return right + left

    def wall_polylines(self, n: int = 64) -> list[list[tuple[float, float]]]:
        """Left and right wall centre lines, rim to floor."""
        ys = np.linspace(self.top, self.bottom, n)
        w = self.outer(ys) - 0.0075 * self.hw
        return [[(self.cx - float(a), float(y)) for a, y in zip(w, ys)],
                [(self.cx + float(a), float(y)) for a, y in zip(w, ys)]]  # fmt: skip


def entry_frame(ws: float, y0: float = DROP_Y0) -> int:
    """First frame on which the source's drop has reached the water (dye appears)."""
    h = ws - y0
    return next(f for f in range(FRAMES) if DROP_A * f * f + DROP_V * f >= h - ENTRY_SLACK)


def source_drop_y(f: int, y0: float = DROP_Y0) -> float:
    """The source's drawn drop height on frame ``f``."""
    return y0 + DROP_V * f + DROP_A * f * f


def staged_drop(ws: float, entry: int, y0: float = DROP_Y0) -> tuple[int, list[float]]:
    """Physical drop: hangs at ``y0`` until it detaches, then falls under real gravity.

    Returns (detach frame, y per frame up to entry - 1). The drop is released so that its
    centre reaches the surface exactly at frame ``entry``: fall time ``sqrt(2 h / g)`` at
    the natural scale (``MM_PER_PX``).
    """
    h_mm = (ws - y0) * MM_PER_PX
    t_fall = math.sqrt(2 * h_mm / G_MM_S2) * FPS  # frames
    release = entry - t_fall
    ys = []
    for f in range(entry):
        t = max(0.0, f - release)
        ys.append(y0 + 0.5 * G_MM_S2 / MM_PER_PX * (t / FPS) ** 2)
    return int(math.floor(release)), ys


def front_radius(f: int, entry: int, r0: float = FRONT_R0, v: float = FRONT_V) -> float:
    """Radius (px) of the modelled dye front about the entry point on frame ``f``."""
    return r0 + v * (f - entry) if f >= entry else 0.0


def dye_color(ink: tuple[int, int, int]) -> tuple[int, int, int]:
    """The source's flat dyed-water colour."""
    return tuple(int(round(w + DYE_BLEND * (i - w))) for w, i in zip(WATER, ink))  # type: ignore[return-value]


def region_polygon(v: Vessel, x0: float, r: float, n: int = 96) -> list[tuple[float, float]]:
    """Outline of water ∩ disc((x0, ws), r): the modelled dyed region (canvas px)."""
    if r <= 0:
        return []
    pts: list[tuple[float, float]] = []
    # walk the disc boundary below the surface, clipped to the water walls and floor
    for k in range(n + 1):
        a = math.pi * k / n  # 0 -> right along the surface, pi -> left
        x = x0 + r * math.cos(a)
        y = v.ws + r * math.sin(a)
        y = min(y, v.bottom)
        hw = float(v.inner(y))
        x = min(max(x, v.cx - hw), v.cx + hw)
        pts.append((x, y))
    out = [(min(max(x0 + r, v.cx - float(v.inner(v.ws))), v.cx + float(v.inner(v.ws))), v.ws)]
    out += pts
    out.append((min(max(x0 - r, v.cx - float(v.inner(v.ws))), v.cx + float(v.inner(v.ws))), v.ws))
    return out


def arc_segments(v: Vessel, x0: float, r: float, n: int = 96) -> list[list[tuple[float, float]]]:
    """Segments of the free arc of water ∩ disc((x0, ws), r): boundary points the walls or
    the floor did not clip."""
    if r <= 0:
        return []
    pts = []
    for k in range(n + 1):
        a = math.pi * k / n
        x, y = x0 + r * math.cos(a), v.ws + r * math.sin(a)
        free = y <= v.bottom and abs(x - v.cx) <= float(v.inner(min(y, v.bottom)))
        pts.append((x, y, free))
    return [[(a[0], a[1]), (b[0], b[1])] for a, b in zip(pts, pts[1:]) if a[2] and b[2]]


def _segments_state(segs: list, **extra: Any) -> dict[str, Any]:
    if not segs or extra.get("visible") is False:
        extra = {k: v for k, v in extra.items() if k != "visible"}
        out = state(0, 0, visible=False, **extra)
        out["loops"] = [[[0, 0], [0, 0]]]
        return out
    pts = [p for sg in segs for p in sg]
    cx = sum(x for x, _ in pts) / len(pts)
    cy = sum(y for _, y in pts) / len(pts)
    s = state(cx, cy, **extra)
    s["loops"] = [[[round(x - cx, 2), round(y - cy, 2)] for x, y in sg] for sg in segs]
    return s


def region_fraction(v: Vessel, x0: float, r: float, step: float = 4.0) -> float:
    """Share of the water area inside the modelled front (front view, canvas px)."""
    ys = np.arange(v.ws + step / 2, v.bottom, step)
    xs = np.arange(v.cx - v.hw * 1.1, v.cx + v.hw * 1.1, step)
    xx, yy = np.meshgrid(xs, ys)
    water = np.abs(xx - v.cx) <= v.inner(yy)
    dyed = water & (np.hypot(xx - x0, yy - v.ws) <= r)
    return float(dyed.sum() / max(water.sum(), 1))


def _poly_state(pts: list[tuple[float, float]], **extra: Any) -> dict[str, Any]:
    if not pts or extra.get("visible") is False:
        extra = {k: v for k, v in extra.items() if k != "visible"}
        out = state(0, 0, visible=False, **extra)
        out["points"] = [[0, 0], [0, 0], [0, 0]]
        return out
    cx = sum(x for x, _ in pts) / len(pts)
    cy = sum(y for _, y in pts) / len(pts)
    s = state(cx, cy, **extra)
    s["points"] = [[round(x - cx, 2), round(y - cy, 2)] for x, y in pts]
    return s


def _outline_state(pts: list[tuple[float, float]], **extra: Any) -> dict[str, Any]:
    if not pts or extra.get("visible") is False:
        extra = {k: v for k, v in extra.items() if k != "visible"}
        out = state(0, 0, visible=False, **extra)
        out["loops"] = [[[0, 0], [0, 0]]]
        return out
    cx = sum(x for x, _ in pts) / len(pts)
    cy = sum(y for _, y in pts) / len(pts)
    s = state(cx, cy, **extra)
    s["loops"] = [[[round(x - cx, 2), round(y - cy, 2)] for x, y in pts]]
    return s


def _static(rec_frames: int, eid: str, kind: str, geom: Geom, color, x: float, y: float,
            **attrs) -> Entity:  # fmt: skip
    return Entity(eid, kind, "static", geom, color, constant_track(rec_frames, x=x, y=y),
                  attrs=attrs)  # fmt: skip


def _scenery(v: Vessel) -> list[Entity]:
    """Bench, base plate, water and walls (static, drawn under the dye)."""
    tb = v.bottom + TABLE_GAP
    # Bench and base plate are measured over their whole outlines (``translucent``): the dye
    # front's tolerance band runs along the floor and its strokes overlap the base rows in
    # the raster (G1 run 4: 8 px base-plate strips unexplained under the tight tolerance).
    ents = [
        _static(FRAMES, "bench", "bench", Geom("rect", {"w": 1100.0, "h": 1024 - tb + 40}),
                TABLE, 512.0, (tb + 1064) / 2, translucent=True),
        _static(FRAMES, "base_plate", "base_plate",
                Geom("rect", {"w": 2 * float(v.outer(v.bottom)), "h": BASE_H}), BASE, v.cx,
                v.bottom + BASE_H / 2, translucent=True),
    ]  # fmt: skip
    wp = v.water_polygon()
    wx = sum(x for x, _ in wp) / len(wp)
    wy = sum(y for _, y in wp) / len(wp)
    ents.append(
        _static(FRAMES, "water", "water",
                Geom("poly", {"points": [[x - wx, y - wy] for x, y in wp]}), WATER, wx, wy,
                # under the dye (explain-only: its colour is the background's), measured over
                # its whole outline: where the source front lags the model, the clear water it
                # shows inside the modelled dye region is still water
                g1_explain_only=True, translucent=True)
    )  # fmt: skip
    for i, line in enumerate(v.wall_polylines()):
        lx = sum(x for x, _ in line) / len(line)
        ly = sum(y for _, y in line) / len(line)
        ents.append(
            _static(FRAMES, f"wall_{i}", "wall",
                    Geom("outline", {"points": [[x - lx, y - ly] for x, y in line], "width": 2.0}),
                    WALL, lx, ly, g1_explain_only=True)
        )  # fmt: skip
    return ents


def _common(clip: SourceClip) -> dict[str, Any]:
    p = clip.parameters
    v = Vessel(p)
    ink = tuple(int(c) for c in p["ink_color_rgb"])
    x0, y0 = (float(c) for c in p["objects"]["droplet"]["initial_position"])
    entry = entry_frame(v.ws, y0)
    return {"p": p, "v": v, "ink": ink, "x0": x0, "y0": y0, "entry": entry}


def _flags(c: dict[str, Any]) -> list[str]:
    v, p = c["v"], c["p"]
    flags = ["source_fall_slower_than_gravity", "drop_drawn_smaller_than_volume"]
    ratio = abs(float(p["objects"]["droplet"].get("position_ratio", 0.0)))
    if ratio >= 0.25:
        flags.append("drop_off_centre_vs_prompt")
    if region_fraction(v, c["x0"], front_radius(FRAMES - 1, c["entry"])) < 0.97:
        flags.append("not_fully_mixed_at_end")
    return flags


def _record(clip: SourceClip, c: dict[str, Any], ents: list[Entity], scene: dict) -> TaskRecord:
    v = c["v"]
    r_end = front_radius(FRAMES - 1, c["entry"])
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "entry_frame": c["entry"],
            "entry_x": c["x0"],
            "final_front_radius": round(r_end, 2),
            "final_dyed_fraction": round(region_fraction(v, c["x0"], r_end), 4),
            "dyed_color": list(dye_color(c["ink"])),
        },
        background=BACKGROUND,
        scene={
            "shape": v.shape,
            "bounds": [v.left, v.top, v.right, v.bottom],
            "water_surface_y": v.ws,
            "ink": list(c["ink"]),
            "ink_name": c["p"].get("ink_color_name"),
            "drop_start": [c["x0"], c["y0"]],
            "front": {"r0": FRONT_R0, "v": FRONT_V},
            "profile": PROFILE[v.shape],
            "wall_line": WALL_LINE,
            "entry_frame": c["entry"],
            **scene,
        },
        # Key frames: the drop just before it reaches the water, and the dye well spread.
        # (On the entry frame itself the dye is a 2 mm bead, under the 24 px mask floor.)
        events=[
            {"frame": c["entry"] - 1, "type": "drop_before_entry"},
            {"frame": min(FRAMES - 1, c["entry"] + 48), "type": "spreading"},
        ],  # fmt: skip
        flags=_flags(c),
    )


def build(clip: SourceClip) -> TaskRecord:
    """Shipped record: the physically staged drop and the modelled dye region."""
    c = _common(clip)
    v, entry = c["v"], c["entry"]
    detach, ys = staged_drop(v.ws, entry, c["y0"])
    r_drop = DROP_MM / 2 / MM_PER_PX
    dye = dye_color(c["ink"])
    ents = _scenery(v)
    ents.append(
        Entity("dye", "dye_cloud", "task", Geom("poly", {"points": [[0, 0], [0, 0], [0, 0]]}), dye,
               [_poly_state(region_polygon(v, c["x0"], front_radius(f, entry)),
                            visible=f >= entry) for f in range(FRAMES)],
               answer_dependent=True)
    )  # fmt: skip
    ents.append(
        Entity("drop", "ink_drop", "task", Geom("circle", {"r": r_drop}), c["ink"],
               [state(c["x0"], ys[f], visible=True) if f < entry else
                state(c["x0"], v.ws, visible=False) for f in range(FRAMES)])
    )  # fmt: skip
    return _record(clip, c, ents, {"detach_frame": detach, "drop_mm": DROP_MM,
                                   "mm_per_px": MM_PER_PX})  # fmt: skip


def g1_record(clip: SourceClip, front: tuple[float, float] | None = None,
              entry_x: float | None = None) -> TaskRecord:  # fmt: skip
    """The record as the source draws it (gate G1): its slow fall and its flat dye.

    The dye is three entities on the modelled region water ∩ disc(r):
    ``dye_core`` (water ∩ disc(r - G1_IN), colour-scored, the first task entity so the
    ``drop`` and ``recolor`` controls hit it), ``dye_rim`` (a G1_RIM px stroke along the
    free arc just inside the core's edge, colour-scored: a front modelled too far out puts
    it on clear water) and ``dye_front`` (``g1_explain_only``, the band G1_IN inside to
    G1_OUT outside the free arc, where the source's lobes may lie). Walls, floor and
    surface bound the dye exactly and get no band. ``front`` / ``entry_x`` exist for the
    family's wrong-answer controls.
    """
    c = _common(clip)
    v, entry = c["v"], c["entry"]
    r0, fv = front if front is not None else (FRONT_R0, FRONT_V)
    ex = c["x0"] if entry_x is None else entry_x
    dye = dye_color(c["ink"])
    ents = _scenery(v)
    core, rim, band = [], [], []
    for f in range(FRAMES):
        r = front_radius(f, entry, r0, fv)
        on = f >= entry
        core.append(_poly_state(region_polygon(v, ex, r - G1_IN), visible=on and r > G1_IN))
        rim_segs = arc_segments(v, ex, r - G1_IN - G1_RIM / 2)
        rim_len = sum(math.dist(a, b) for a, b in rim_segs)
        # a rim arc shorter than RIM_MIN_LEN is a corner pocket of the last undyed water
        # (clips 00000518, 00000845, last frame: 0.15 and 0.08 on a corner sliver), not a front
        rim.append(_segments_state(rim_segs, visible=on and r > G1_IN + G1_RIM
                                   and rim_len >= RIM_MIN_LEN))  # fmt: skip
        # the band as strokes on several radii, each clipped to the water on its own, so a
        # front that has reached the floor or a wall still has its band where it is free
        segs = []
        n = int(math.ceil((G1_IN + g1_out(r)) / BAND_W))
        for k in range(n):
            segs += arc_segments(v, ex, r - G1_IN + (k + 0.5) * BAND_W)
        band.append(_segments_state(segs, visible=on))
    ents.append(Entity("dye_core", "dye_cloud", "task", Geom("poly", {"points": [[0, 0]] * 3}),
                       dye, core))  # fmt: skip
    ents.append(
        Entity("dye_rim", "dye_rim", "task",
               Geom("outline", {"points": [[0, 0], [0, 0]], "width": G1_RIM}), dye, rim,
               attrs={"part_of": "dye_core"})
    )  # fmt: skip
    ents.append(
        Entity("dye_front", "dye_front", "task",
               Geom("outline", {"points": [[0, 0], [0, 0]], "width": BAND_W + 2}), dye,
               band, attrs={"part_of": "dye_core", "g1_explain_only": True, "translucent": True})
    )  # fmt: skip
    # The source front is feathered: pixels in the band blend water and dye. Two explain-only
    # twins of the band in the 1/3 and 2/3 blends cover that colour segment under the tight
    # tolerance below (clip 00000190: a 4,073 px blob of half-dyed front pixels without them).
    for k in (1, 2):
        mix = tuple(int(round(w + (dc - w) * k / 3)) for w, dc in zip(WATER, dye))
        ents.append(
            Entity(f"dye_front_blend{k}", "dye_front", "task",
                   Geom("outline", {"points": [[0, 0], [0, 0]], "width": BAND_W + 2}), mix,
                   [dict(st) for st in band],
                   attrs={"part_of": "dye_core", "g1_explain_only": True, "translucent": True})
        )  # fmt: skip
    ents.append(
        Entity("drop", "ink_drop", "task", Geom("circle", {"r": DROP_R_SRC}), c["ink"],
               [state(c["x0"], source_drop_y(f, c["y0"]), visible=f < entry)
                for f in range(FRAMES)],
               # a ~6 px dot: 4:2:0 chroma and blur leave its colour unmeasurable (G1 run 1:
               # median agreement 0.0-0.48 for every clip); its fall is checked through the
               # entry frame, where the dye must appear
               attrs={"g1_explain_only": True})
    )  # fmt: skip
    # Explain pixels within a colour distance the dye can be told apart at: 0.6 of its
    # distance to the background and to the water (pale inks: (255, 218, 185) dyes the water
    # 16 RGB from the background, so COLOR_TOL let a missing dye pass the drop control).
    # Source dye pixels lie within 2-5 RGB of the model colour for pale inks (p99).
    d = float(
        min(np.linalg.norm(np.subtract(dye, BACKGROUND)), np.linalg.norm(np.subtract(dye, WATER)))
    )
    tol = round(min(60.0, max(8.0, 0.6 * d)), 1)
    return _record(
        clip, c, ents, {"g1": True, "g1_explain_tol": tol, "g1_near_tol": tol, "g1_agree_tol": tol}
    )
