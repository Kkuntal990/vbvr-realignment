"""O-83 planar warp: a grid is perspective-warped so its four corners meet a red quadrilateral.

Parameters (all 10,000 clips): ``objects.source_quad`` (always the square 102.4..921.6),
``objects.target_quad`` (four corners on a 32 px lattice; 9,995 distinct), ``noise_points``
(6-18 dots, radius 2-5 px, five colours), ``occlusions`` (none in 6,079 clips, one in 3,921:
a box ``[x0, y0, x1, y1]`` and an RGBA colour), ``grid_rows`` = ``grid_cols`` = 8 and
``show_target_mesh`` = true in every clip. One v8 prompt for all 10,000 clips.

Facts measured 2026-11-23 on the 200 staged clips (``scripts/blender_train/o83_measure.py``):

* every clip is 28 frames at 16 fps;
* **timing**: the grid's corners hold on the source square for frames 0-4, then move on
  straight lines to the target corners at constant speed, ``s = (f - 4) / 18``, and hold
  from frame 22 (all four corners share ``s`` to 0.01: corner interpolation, not an
  interpolated homography); the interior lines are the perspective image of the grid under
  the homography square -> current quad;
* **the drawn grid is not ``grid_rows`` x ``grid_cols``**: the source draws 6-12 divisions
  per axis, chosen per clip and not stored (only 1 of 20 checked clips is 8 x 8); the
  record carries the parameters' 8 x 8 and :func:`calibrate` (G1 only) reads the drawn
  divisions from the first frame. Flag ``grid_divisions_not_in_parameters`` (every clip);
* grid lines blue (38, 105, 202): the outer border 3 px, inner lines 2 px; the grid's two
  centre lines (u = 0.5, v = 0.5) in orange (238, 118, 53), 2 px, warped with the grid;
* the target quad: a 3 px outline in (214, 69, 88) composited over whatever lies below, with
  a 6 px disc of the same paint on each corner, drawn over the grid; its opacity is 0.70
  while the grid holds, 0.50 while it moves and 0.58 after (``target_alpha``);
* while the grid moves the source resamples it: lines come out 1-2 px wide and greyed by
  4:2:0 chroma, so G1 scores the border's colour only on the hold frames (an explain-only
  ``grid_border_moving`` twin covers the moving frames) and the interior lines are
  explain-only throughout; all grid and target entities are ``translucent`` (patches are
  see-through in the source);
* ``show_target_mesh``: two faint lines joining the midpoints of opposite target edges (a
  bilinear "mesh", which a perspective warp of the grid does not follow);
* noise dots (drawn under the grid; 2 px dots explain-only, their colour is lost to the
  codec) and occlusion boxes are static; an occlusion box is composited with its own alpha
  (``color[3] / 255``) over everything else;
* background: a vertical gradient from one of four palettes (green, blue, warm grey, sand),
  not in the parameters; the record uses the mid green and :func:`calibrate` (G1 only)
  reads the clip's mid colour.
"""

from __future__ import annotations

import numpy as np

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-83"
FRAMES, FPS = 28, 16.0
HOLD = 4  # last frame on the source square
MOVE = 18  # frames from the square to the target
BACKGROUND = (209, 228, 216)
BLUE = (38, 105, 202)
ORANGE = (238, 118, 53)
RED = (214, 69, 88)
RED_ALPHA = 0.7
BORDER_W, LINE_W, CENTRE_W, QUAD_W = 3.0, 2.0, 2.0, 3.0
CORNER_R = 5.0  # drawn 6 px; the mask keeps off the anti-aliased rim
MESH_ALPHA = 0.35
SQUARE = [(102.4, 102.4), (921.6, 102.4), (921.6, 921.6), (102.4, 921.6)]


def progress(f: int) -> float:
    """Share of the way from the source square to the target on frame ``f``."""
    return min(1.0, max(0.0, (f - HOLD) / MOVE))


def quad_at(target: list[tuple[float, float]], f: int) -> list[tuple[float, float]]:
    """Grid corners (TL, TR, BR, BL) on frame ``f``: straight-line corner interpolation."""
    s = progress(f)
    return [(a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s) for a, b in zip(SQUARE, target)]


def homography(quad: list[tuple[float, float]]) -> np.ndarray:
    """3 x 3 map from grid coordinates (u, v) in [0, 1]^2 to canvas pixels."""
    src = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    a = []
    for (u, v), (x, y) in zip(src, quad):
        a.append([u, v, 1, 0, 0, 0, -x * u, -x * v, -x])
        a.append([0, 0, 0, u, v, 1, -y * u, -y * v, -y])
    _, _, vt = np.linalg.svd(np.asarray(a, float))
    h = vt[-1].reshape(3, 3)
    return h / h[2, 2]


def warp(h: np.ndarray, u: float, v: float) -> tuple[float, float]:
    """Grid point (u, v) -> canvas pixel."""
    p = h @ np.array([u, v, 1.0])
    return float(p[0] / p[2]), float(p[1] / p[2])


def grid_lines(quad: list[tuple[float, float]], rows: int, cols: int) -> dict[str, list]:
    """Canvas segments of the warped grid: ``inner`` lines, ``centre`` lines, ``border``."""
    h = homography(quad)
    inner, centre = [], []
    for k in range(1, rows):
        inner.append([warp(h, 0, k / rows), warp(h, 1, k / rows)])
    for k in range(1, cols):
        inner.append([warp(h, k / cols, 0), warp(h, k / cols, 1)])
    centre.append([warp(h, 0, 0.5), warp(h, 1, 0.5)])
    centre.append([warp(h, 0.5, 0), warp(h, 0.5, 1)])
    return {"inner": inner, "centre": centre, "border": [list(quad)]}


def _loops_state(loops: list, cx: float, cy: float, **extra) -> dict:
    s = state(cx, cy, **extra)
    s["loops"] = [[[round(x - cx, 2), round(y - cy, 2)] for x, y in lp] for lp in loops]
    return s


def target_alpha(f: int) -> float:
    """Opacity of the target overlay (outline, corner discs, mesh): 0.70 while the grid holds,
    0.50 while it moves, 0.58 after (disc and outline colours on 2 clips x 28 frames:
    (222, 112, 133) / (230, 151, 158) / (218, 138, 150) over a (232, 228, 215) ground)."""
    if f <= HOLD:
        return RED_ALPHA
    return 0.50 if f < HOLD + MOVE else 0.58


def target_corners(p: dict) -> list[tuple[float, float]]:
    """Target quad corners in vertex-index order (TL, TR, BR, BL)."""
    vs = sorted(p["objects"]["target_quad"]["vertices"], key=lambda v: v["index"])
    return [(float(v["position"][0]), float(v["position"][1])) for v in vs]


def grid_entities(target: list, rows: int, cols: int) -> list[Entity]:
    """The grid as three entities: border (first task entity), inner lines, centre lines.

    The border is the colour-scored entity (3 px, its blue survives the codec), so the G1
    ``drop`` and ``recolor`` controls act on it; the inner and centre lines are parts of it
    (``part_of``) and are ``g1_explain_only``: warped 1-2 px lines lose their chroma to 4:2:0
    subsampling (blue (38, 105, 202) reads as (113, 136, 163) on the last frame), so their
    colour is not measurable, while their presence and position are still enforced by the
    unexplained-pixel check (``g1_open_px`` = 1 keeps 1 px lines).
    """
    tracks: dict[str, list] = {"inner": [], "centre": [], "border": [], "border_moving": []}
    for f in range(FRAMES):
        q = quad_at(target, f)
        cx, cy = sum(x for x, _ in q) / 4, sum(y for _, y in q) / 4
        lines = grid_lines(q, rows, cols)
        lines["border_moving"] = lines["border"]
        moving = HOLD < f < HOLD + MOVE
        for k in tracks:
            # The border is colour-scored only while it holds still (crisp 3 px blue); while it
            # moves the source draws it resampled, 1-2 px and greyed by 4:2:0 chroma (frame 20
            # of clip 00000353: agreement 0.14), so a ``border_moving`` twin explains it then.
            vis = {"border": not moving, "border_moving": moving}.get(k, True)
            # alpha 1.0 (opaque) on the border: its colour is scored against the composited
            # raster, which matters where the target outline lies over it.
            extra = {"alpha": 1.0} if k == "border" else {}
            tracks[k].append(_loops_state(lines[k], cx, cy, s=round(progress(f), 4),
                                          visible=vis, **extra))  # fmt: skip
    out = []
    for kind, color, w in (("border", BLUE, BORDER_W), ("border_moving", BLUE, BORDER_W),
                           ("inner", BLUE, LINE_W), ("centre", ORANGE, CENTRE_W)):  # fmt: skip
        # ``translucent``: occlusion patches are see-through in the source, so the lines are
        # measured (and explain their pixels) under a patch too, not only where visible.
        # ``translucent``: occlusion patches are see-through in the source, so every grid
        # line is measured (and explains its pixels) under a patch too (clip 00000699: the
        # border 1 px off under a patch left a 113 px unexplained sliver).
        attrs: dict = (
            {"rows": rows, "cols": cols, "translucent": True}
            if kind == "border"
            else {"part_of": "grid_border", "g1_explain_only": True, "translucent": True}
        )
        out.append(
            Entity(
                f"grid_{kind}",
                f"grid_{kind}",
                "task",
                Geom("outline", {"points": [[0, 0], [0, 0]], "width": w}),
                color,
                tracks[kind],
                attrs=attrs,
            )
        )
    return out


def build(clip: SourceClip) -> TaskRecord:
    """Task record for one O-83 clip."""
    p = clip.parameters
    o = p["objects"]
    target = target_corners(p)
    rows, cols = int(p["grid_rows"]), int(p["grid_cols"])
    ents: list[Entity] = []
    # Target mesh: bilinear midlines of the target quad (faint, under everything).
    nxt = [target[(i + 1) % 4] for i in range(4)]
    mid = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(target, nxt)]
    tcx, tcy = sum(x for x, _ in target) / 4, sum(y for _, y in target) / 4
    mesh = [[mid[0], mid[2]], [mid[3], mid[1]]]
    ents.append(
        Entity(
            "target_mesh",
            "target_mesh",
            "static",
            Geom("outline", {"points": [[0, 0], [0, 0]], "width": 1.0}),
            RED,
            [
                _loops_state(
                    mesh, tcx, tcy, alpha=round(MESH_ALPHA * target_alpha(f) / RED_ALPHA, 4)
                )
                for f in range(FRAMES)
            ],
        )  # fmt: skip
    )
    # Noise dots are background: the grid and the target are drawn over them.
    for n in sorted(o.get("noise_points", []), key=lambda d: d["index"]):
        ents.append(
            Entity(
                f"dot_{n['index']}",
                "noise_dot",
                "static",
                Geom("circle", {"r": float(n["radius"])}),
                tuple(n["color"][:3]),
                constant_track(FRAMES, x=n["position"][0], y=n["position"][1]),
                # a 2 px dot is 13 px of 4:2:0 chroma: its colour is not measurable
                # (clip 00000028 dot_10: 0.19 of its mask within 60 RGB on frame 25)
                attrs={"g1_explain_only": True} if float(n["radius"]) <= 2 else {},
            )  # fmt: skip
        )
    ents.extend(grid_entities(target, rows, cols))
    ents.append(
        Entity(
            "target_quad",
            "target_quad",
            "marker",
            Geom("outline", {"points": [[0, 0], [0, 0]], "width": QUAD_W}),
            RED,
            [_loops_state([target], tcx, tcy, alpha=target_alpha(f)) for f in range(FRAMES)],
            attrs={"corners": target, "translucent": True},
        )  # fmt: skip
    )
    for i, (x, y) in enumerate(target):
        ents.append(
            Entity(
                f"corner_{i}",
                "corner_dot",
                "marker",
                Geom("circle", {"r": CORNER_R}),
                RED,
                [state(x, y, alpha=target_alpha(f)) for f in range(FRAMES)],
                attrs={"part_of": "target_quad", "translucent": True},
            )  # fmt: skip
        )
    for occ in sorted(o.get("occlusions", []), key=lambda d: d["index"]):
        x0, y0, x1, y1 = (float(v) for v in occ["box"])
        rgba = occ["color"]
        ents.append(
            Entity(
                f"patch_{occ['index']}",
                "occlusion_patch",
                "static",
                Geom("rect", {"w": x1 - x0, "h": y1 - y0}),
                tuple(rgba[:3]),
                [
                    state((x0 + x1) / 2, (y0 + y1) / 2, alpha=round(rgba[3] / 255, 4))
                    for _ in range(FRAMES)
                ],
                attrs={"box": [x0, y0, x1, y1]},
            )  # fmt: skip
        )
    flags = ["grid_divisions_not_in_parameters", "target_mesh_is_bilinear"]
    if any(not (0 <= x <= 1024 and 0 <= y <= 1024) for x, y in target):
        flags.append("target_outside_canvas")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"corners": [list(c) for c in target]},
        background=BACKGROUND,
        scene={
            "source_square": [list(c) for c in SQUARE],
            "rows": rows,
            "cols": cols,
            "g1_open_px": 1,
        },
        events=[{"frame": HOLD, "type": "warp_start"}, {"frame": HOLD + MOVE, "type": "warp_end"}],
        flags=flags,
    )


def _runs(mask: np.ndarray) -> list[float]:
    """Centres of the runs of True in a 1-D mask."""
    xs = np.flatnonzero(mask)
    if not len(xs):
        return []
    cuts = np.flatnonzero(np.diff(xs) > 1)
    starts = np.r_[xs[0], xs[cuts + 1]]
    ends = np.r_[xs[cuts], xs[-1]]
    return [float(a + b) / 2 for a, b in zip(starts, ends)]


def drawn_divisions(first_frame: np.ndarray, axis: int) -> int | None:
    """Divisions the source drew along ``axis`` (0: columns, from vertical lines).

    Blue line centres are read on 24 scan lines across the square; the division count whose
    inner-line positions (102.4 + k * 819.2 / n, the centre line excluded) best explain them
    wins. Scan lines crossed by the target outline or a patch only add misses, which every
    candidate pays alike.
    """
    im = first_frame.astype(np.float32)
    blue = np.linalg.norm(im - np.asarray(BLUE, np.float32), axis=-1) < 70
    lo, hi = 102.4, 921.6
    hits: list[float] = []
    for t in np.linspace(140, 880, 24):
        line = blue[int(t), 108:916] if axis == 0 else blue[108:916, int(t)]
        hits.extend(c + 108 for c in _runs(line))
    if len(hits) < 10:
        return None
    best, best_cost = None, None
    for n in range(4, 17):
        pos = np.array([lo + k * (hi - lo) / n for k in range(1, n)])
        if n % 2 == 0:
            pos = np.delete(pos, n // 2 - 1)  # the middle line is drawn orange
        d = np.abs(np.asarray(hits)[:, None] - pos[None, :]).min(1)
        cost = float(np.minimum(d, 12.0).mean())
        # every predicted line must be seen on most scan lines
        seen = (np.abs(np.asarray(hits)[:, None] - pos[None, :]) < 3).sum(0)
        if seen.min() < 6:
            continue
        if best_cost is None or cost < best_cost - 1e-6:
            best, best_cost = n, cost
    return best


def calibrate(rec: TaskRecord, first_frame: np.ndarray) -> TaskRecord:
    """G1 only: the clip's drawn grid divisions and background colour (not in parameters).

    The inner and centre lines are redrawn with the drawn divisions inside the quad that the
    record's own ``grid_border`` holds on each frame, so timing and geometry stay the
    record's (a perturbed record stays perturbed). Colours are untouched.
    """
    im = first_frame.astype(np.float32)
    strip = np.concatenate([im[:, :90].reshape(-1, 3), im[:, 934:].reshape(-1, 3)])
    rec.background = tuple(int(v) for v in np.median(strip, axis=0))
    cols = drawn_divisions(first_frame, 0)
    rows = drawn_divisions(first_frame, 1)
    ids = {e.id for e in rec.entities}
    if rows is None or cols is None or "grid_border" not in ids:
        return rec
    border = rec.entity("grid_border")
    for f, sb in enumerate(border.track):
        quad = [(sb["x"] + x, sb["y"] + y) for x, y in sb["loops"][0]]
        lines = grid_lines(quad, rows, cols)
        for kind in ("inner", "centre"):
            if f"grid_{kind}" in ids:
                st = rec.entity(f"grid_{kind}").track[f]
                st["loops"] = [
                    [[round(x - st["x"], 2), round(y - st["y"], 2)] for x, y in lp]
                    for lp in lines[kind]
                ]
    rec.scene["drawn_rows"], rec.scene["drawn_cols"] = rows, cols
    return rec
