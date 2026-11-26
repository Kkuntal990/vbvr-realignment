"""G-50 suppress spurious edges: fade out an irregular curve drawn over one straight edge.

Parameters (all 10,000 clips): ``shapes`` (1-3; 3,302 / 3,377 / 3,321 clips), each with
``type`` (triangle, quadrilateral, pentagon, 10-vertex five-point star), ``vertices``
([x, y] canvas px, inside 0-1023), ``fill_color`` (light blue (173, 216, 230), light grey
(200, 200, 200), pink (255, 182, 193)), ``outline_color`` (black, dark blue (0, 0, 139),
dark grey (50, 50, 50)), ``edge_index`` (the edge from vertex ``i`` to ``i + 1`` that the
curve lies over; every index of every type occurs), ``spline_type`` (``wave`` 10,182 /
``zigzag`` 9,837 shapes) and ``spline_points`` (always 51 points, which may leave the canvas).
Shapes never touch (outlines >= 31 px apart). The v8 prompt is one of two constant strings.

Drawing, measured 2026-11-23 on the staged clips:

* background (251, 253, 250); each shape is filled with ``fill_color`` and outlined with a
  2 px ``outline_color`` stroke (integrated profile 2.1-3.1 px);
* the curve is the straight polyline through the 51 ``spline_points`` (no smoothing: every
  kink sits on a point), a 2 px stroke in the shape's ``outline_color`` drawn over the shape;
* the curve fades by alpha blending over the unchanged picture, every curve at once:
  ``alpha(f) = clip(1 - (f - 5) / 38, 0, 1)`` (integrated ink along 32 curves, relative to
  frame 0: one at frame 5.6, zero at 43.1, slope 1 / 37.6 per frame; residual <= 0.015 on
  frames 6-42); 48 frames at 16 fps.

Entities per shape ``k``: ``tile_k`` (filled polygon), ``border_k`` (the 2 px outline as a
closed ``outline`` loop) and ``streak_k`` (the curve: the ``outline`` geometry with one
2-point loop per polyline segment, local to its first point, with a per-frame ``alpha`` and
hidden once fully faded). All are task entities; the curve is answer-dependent (it is what
must go).

G1 and the 2 px strokes. The standard agreement cannot score a 2 px stroke: the 3 x 3
erosion empties its mask ("never visible") and, kept whole, the thin-stroke 1 px dilation
lets the background beside it match, so a curve delayed by the late control scored 1.0.
And a straight edge that faded with its curve lies inside the tile's boundary band, which
G1 explains whatever its colour. So borders and curves are ``g1_explain_only`` (they still
explain their pixels; ``g1_open_px`` = 2 keeps a missing 2 px stroke in the unexplained
map) and the answer is read from the source by ``g1_check``:

* every polygon edge is present on the last frame exactly when the record's border draws
  it (ink darker than halfway between the outline and the fill or background, by luma, on
  >= ``EDGE_PRESENT`` of its middle);
* every curve's opacity on ``CHECK_FRAMES`` (median over its own pixels, away from borders
  and other curves, of the ink projected between the source's curve-free last frame and the
  outline colour) equals the record's alpha within ``ALPHA_TOL``.

``scripts/blender_train/g50_answer_control.py`` runs the wrong answers (curve kept, edge
faded with the curve, half fade, late fade) through G1.

Source defects (register, 10,000 clips): the singular v8 prompt (3,302 clips, every
one-shape clip) says "Keep the shapes fixed"; the natural prompt maps it to the singular
object. Curve points outside the canvas: rendered as the source draws them (the canvas
clips them); counted in ``flags`` as ``curve_leaves_canvas``. Nothing is excluded.
"""

from __future__ import annotations

import cv2
import numpy as np

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import entity_mask
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-50"
FRAMES, FPS = 48, 16.0
BACKGROUND = (251, 253, 250)
OUTLINE_W = 2
CURVE_W = 2
FADE_START, FADE_FRAMES = 5, 38
FADE_END = FADE_START + FADE_FRAMES  # first frame with every curve gone (43)
MID_FRAME = 24  # half faded: the curve must still be on screen
G1_OPEN_PX = 2
CHECK_FRAMES = (0, 6, 12, 18, 24, 30, 36, 42, 47)
EDGE_PRESENT = 0.7
ALPHA_TOL = 0.15
MIN_CONTRAST = 80.0  # RGB distance between the curve-free picture and the ink colour
MIN_CURVE_PX = 30


def curve_alpha(f: int) -> float:
    """Measured opacity of every spurious curve on frame ``f``."""
    return min(max(1.0 - (f - FADE_START) / FADE_FRAMES, 0.0), 1.0)


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-50 record."""
    shapes = clip.parameters["shapes"]
    tiles: list[Entity] = []
    streaks: list[Entity] = []
    answer = []
    leaves = 0
    for k, s in enumerate(shapes):
        v = [[float(x), float(y)] for x, y in s["vertices"]]
        cx = sum(p[0] for p in v) / len(v)
        cy = sum(p[1] for p in v) / len(v)
        local = [[round(x - cx, 3), round(y - cy, 3)] for x, y in v]
        fill = tuple(int(c) for c in s["fill_color"])
        ink = tuple(int(c) for c in s["outline_color"])
        i = int(s["edge_index"])
        tiles.append(
            Entity(
                f"tile_{k}",
                "tile",
                "task",
                Geom("poly", {"points": local}),
                fill,
                constant_track(FRAMES, x=cx, y=cy),
                attrs={"shape": s["type"], "vertices": v},
            )
        )
        tiles.append(
            Entity(
                f"border_{k}",
                "border",
                "task",
                Geom("outline", {"points": local, "width": OUTLINE_W}),
                ink,
                constant_track(FRAMES, x=cx, y=cy),
                attrs={"shape": s["type"], "tile": f"tile_{k}", "g1_explain_only": True},
            )
        )
        pts = [[float(x), float(y)] for x, y in s["spline_points"]]
        x0, y0 = pts[0]
        lp = [[round(x - x0, 3), round(y - y0, 3)] for x, y in pts]
        leaves += any(not (0 <= x < 1024 and 0 <= y < 1024) for x, y in pts)
        streaks.append(
            Entity(
                f"streak_{k}",
                "spurious_curve",
                "task",
                Geom(
                    "outline",
                    {
                        "points": lp,
                        "loops": [[lp[j], lp[j + 1]] for j in range(len(lp) - 1)],
                        "width": CURVE_W,
                    },
                ),
                ink,
                [
                    state(
                        x0,
                        y0,
                        alpha=round(curve_alpha(f), 4),
                        visible=curve_alpha(f) > 0,
                    )
                    for f in range(FRAMES)
                ],
                answer_dependent=True,
                attrs={
                    "tile": f"tile_{k}",
                    "edge_index": i,
                    "edge": [v[i], v[(i + 1) % len(v)]],
                    "spline_type": s["spline_type"],
                    "points": pts,
                    "g1_explain_only": True,
                },
            )
        )
        answer.append({"shape": k, "edge_index": i, "curve": f"streak_{k}"})
    flags = ["curve_leaves_canvas"] if leaves else []
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        # Every curve is drawn over all shapes (curves cross neighbouring tiles on top).
        entities=tiles + streaks,
        answer={"faded_curves": answer},
        background=BACKGROUND,
        scene={"shape_count": len(shapes), "g1_open_px": G1_OPEN_PX},
        events=[
            {"frame": FADE_START, "type": "fade_start"},
            {"frame": MID_FRAME, "type": "half_faded"},
            {"frame": FADE_END, "type": "faded"},
        ],
        flags=flags,
    )


def _abs_loops(e: Entity, f: int) -> list[list[tuple[float, float]]]:
    """An outline entity's loops in canvas px on frame ``f`` (per-state loops win)."""
    s = e.state(f)
    loops = s.get("loops") or e.geom.params.get("loops") or [e.geom.params["points"]]
    return [[(s["x"] + x, s["y"] + y) for x, y in loop] for loop in loops]


def _edge_key(a: tuple, b: tuple) -> tuple:
    p, q = (round(a[0], 1), round(a[1], 1)), (round(b[0], 1), round(b[1], 1))
    return (p, q) if p <= q else (q, p)


def luma(c: tuple) -> float:
    """Rec. 601 luma of an RGB colour."""
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


def edge_ink(img: np.ndarray, a: tuple, b: tuple, color: tuple, base: float = 200.0) -> float:
    """Share of the middle 80 % of segment a-b whose 3 x 3 neighbourhood holds the ink.

    Ink is read by luma, halfway between the outline colour and ``base`` (the darker of the
    fill and the background): a 2 px stroke within a few degrees of horizontal loses its
    chroma to 4:2:0 subsampling (the first G1 run read the navy outline of 8 near-flat star
    edges as absent by RGB distance), but keeps its darkness.
    """
    thr = (luma(color) + base) / 2
    h, w = img.shape[:2]
    n = max(int(np.hypot(b[0] - a[0], b[1] - a[1])), 2)
    hits, tot = 0, 0
    for t in np.linspace(0.1, 0.9, n):
        x, y = int(round(a[0] + (b[0] - a[0]) * t)), int(round(a[1] + (b[1] - a[1]) * t))
        if not (1 <= x < w - 1 and 1 <= y < h - 1):
            continue
        patch = img[y - 1 : y + 2, x - 1 : x + 2].reshape(-1, 3).astype(np.float32)
        hits += bool(np.min(patch @ np.asarray([0.299, 0.587, 0.114], np.float32)) < thr)
        tot += 1
    return hits / tot if tot else 0.0


def curve_alpha_read(rec: TaskRecord, e: Entity, frames: list[np.ndarray], f: int) -> float | None:
    """The curve's opacity on frame ``f`` read from the source (None if unmeasurable)."""
    ref = frames[-1].astype(np.float32)
    m = entity_mask(rec, e, 0) if e.state(0).get("visible", True) else None
    if m is None or not m.any():
        return None
    other = np.zeros_like(m)
    for o in rec.entities:
        if o is e or o.kind not in ("border", "spurious_curve"):
            continue
        if o.state(0).get("visible", True):
            other |= entity_mask(rec, o, 0)
    other = cv2.dilate(other.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)
    m &= ~other
    ink = np.asarray(e.color, np.float32)
    d = ref - ink
    dd = (d * d).sum(-1)
    m &= dd >= MIN_CONTRAST**2
    if m.sum() < MIN_CURVE_PX:
        return None
    src = frames[f].astype(np.float32)
    proj = ((ref - src) * d).sum(-1)[m] / dd[m]
    return float(np.median(proj))


def g1_check(rec: TaskRecord, frames: list[np.ndarray]) -> list[str]:
    """G1 supplement: edges present where the record draws them; curve opacity per frame."""
    out = []
    last = len(frames) - 1
    for border in [e for e in rec.entities if e.kind == "border"]:
        try:
            tile = rec.entity(border.attrs["tile"])
        except KeyError:
            out.append(f"{border.id}: its tile is missing from the record")
            continue
        s = tile.state(last)
        poly = [(s["x"] + x, s["y"] + y) for x, y in tile.geom.params["points"]]
        drawn = set()
        if border.state(last).get("visible", True):
            for loop in _abs_loops(border, last):
                drawn |= {_edge_key(loop[i], loop[(i + 1) % len(loop)]) for i in range(len(loop))}
        col = tuple(border.state(last).get("color", border.color))
        for i in range(len(poly)):
            a, b = poly[i], poly[(i + 1) % len(poly)]
            base = min(luma(tile.state(last).get("color", tile.color)), luma(rec.background))
            src = edge_ink(frames[last], a, b, col, base) >= EDGE_PRESENT
            if src != (_edge_key(a, b) in drawn):
                out.append(f"{border.id}: edge {i} source {'drawn' if src else 'absent'}")
    for e in [e for e in rec.entities if e.kind == "spurious_curve"]:
        for f in CHECK_FRAMES:
            if f > last:
                continue
            got = curve_alpha_read(rec, e, frames, f)
            if got is None:
                break
            st = e.state(f)
            want = float(st.get("alpha", 1.0)) if st.get("visible", True) else 0.0
            if abs(got - want) > ALPHA_TOL:
                out.append(f"{e.id}: frame {f} source opacity {got:.2f}, record {want:.2f}")
                break
    return out
