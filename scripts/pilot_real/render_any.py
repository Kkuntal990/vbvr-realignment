"""Render any VBVR family from its recovered state plus a staging card.

    Blender -b --python scripts/pilot_real/render_any.py -- \
        --design G-131-S1 --family G-131 --sample 00000 --out <dir> [--probe]

The card (`configs/pilot_real/cards.json`) names an environment and an object kit; this
module does the binding that is the same for every family: read the recovered objects,
give each one a real object of its own footprint and colour, replay its recovered path,
size and per-frame presence, and draw the recovered annotation as a real mark in the
scene. Nothing here decides where an object is, how big it is, what colour it is, or when
it exists — all four come from `input.json`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import sys
import time
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/design_previews"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import kits as K  # noqa: E402
import render_designs as b  # noqa: E402
import stage as st  # noqa: E402

CANVAS = 1024.0
PLAY = 10.0
S = PLAY / CANVAS
TARGET_SPAN = 7.2  # nominal world units a task occupies
MIN_ELEMENT = 1.05  # world units the median element should reach, for legibility
MAX_SPAN = 11.5  # world units a task may occupy on a bench before it overruns it
MAX_SPAN_OPEN = 42.0  # a corridor, yard or warehouse floor is long; a bench is not
CENTRE = [CANVAS / 2, CANVAS / 2]
HEIGHTS: dict[str, float] = {}
BUILT_W: list[float] = []


def px(p):
    """Canvas pixel (x, y-down) -> world (x, y-up), centred on the task."""
    return ((p[0] - CENTRE[0]) * S, -(p[1] - CENTRE[1]) * S)


def lattice(P: dict) -> dict | None:
    """Recover the grid a family's `cells` sit on, or None when it cannot be confirmed.

    Seven families record cells as bare row/col indices with neither a per-cell `bbox`
    nor a top-level `grid_bounds`, so every one of their cells was dropped and the
    marked squares, the start and the destination never reached the render. The lattice
    fills the canvas; we only draw it once the agent's own first position lands on a
    cell that carries a mark, which is what confirms the geometry is right.
    """
    cells = P.get("cells") or []
    if not cells or not all("row" in c and "col" in c for c in cells):
        return None
    rows = max(c["row"] for c in cells) + 1
    cols = max(c["col"] for c in cells) + 1
    if P.get("grid_bounds"):
        gx0, gy0, gx1, gy1 = P["grid_bounds"]
    else:
        gx0, gy0, gx1, gy1 = 0.0, 0.0, float(P["width"]), float(P["height"])
    pw, ph = (gx1 - gx0) / cols, (gy1 - gy0) / rows
    path = (P.get("objects") or [{}])[0].get("path") or []
    if not path:
        return None
    col0 = int((path[0][0] - gx0) // pw)
    row0 = int((path[0][1] - gy0) // ph)
    if not (0 <= row0 < rows and 0 <= col0 < cols):
        return None
    plain = _plain_rgb(cells)
    start = next((c for c in cells if c["row"] == row0 and c["col"] == col0), None)
    if start is None or tuple(start.get("rgb") or plain) == plain:
        return None  # the agent does not begin on a marked cell: geometry unconfirmed
    return dict(rows=rows, cols=cols, x0=gx0, y0=gy0, pw=pw, ph=ph, plain=plain, start=(row0, col0))


def _plain_rgb(cells: list) -> tuple:
    """The colour most cells share is the floor; everything else is a mark."""
    counts: dict = {}
    for c in cells:
        k = tuple(c.get("rgb") or ())
        counts[k] = counts.get(k, 0) + 1
    return max(counts, key=counts.get) if counts else ()


def waypoint_roles(P: dict, lat: dict) -> dict:
    """Name each marked cell: where the run starts, where it ends, and the stops in order.

    The numerals the abstract video prints on the stops are not in the recovered state,
    but the order they must be visited is — `input_audit.cell_path` walks them. Reading
    the numbering off that path is what lets a natural staging label its stations 1..n
    without inventing an answer.
    """
    plain = lat["plain"]
    marked = {
        (c["row"], c["col"]): tuple(c.get("rgb") or ())
        for c in (P.get("cells") or [])
        if tuple(c.get("rgb") or ()) != plain and c.get("rgb")
    }
    if not marked:
        return {}
    walk = [tuple(rc) for rc in ((P.get("input_audit") or {}).get("cell_path") or [])]
    roles = {}
    start = lat["start"]
    roles[start] = dict(role="start", label="")
    end = walk[-1] if walk else None
    if end and end in marked and end != start:
        roles[end] = dict(role="goal", label="")
    # Whatever is marked, is visited on the way, and is neither end, is a numbered stop.
    n = 0
    for rc in walk:
        if rc in marked and rc not in roles:
            n += 1
            roles[rc] = dict(role="stop", label=str(n))
    for rc in marked:  # marked but never walked: still show it
        roles.setdefault(rc, dict(role="stop", label=""))
    return roles


def calibrate(P: dict, open_ground: bool = False, min_element: float | None = None) -> dict:
    """Scale and centre the canvas so every task spans the same width in the world.

    Recovered extents run from 1.5 to 8 world units at the fixed canvas scale, against
    environments built ~15 units across. Left alone, a small task is a few specks on an
    empty bench and a large one overruns the furniture. Normalising the task — never its
    internal proportions — lets one environment and one camera preset serve every family.
    """
    global S
    S = PLAY / CANVAS
    x0, y0, x1, y1 = play_extent(P)
    span = max(x1 - x0, y1 - y0, 1e-6)
    sizes = [max(footprint(o, 0)) for o in P.get("objects", []) if max(footprint(o, 0)) > 0]
    if P.get("points"):
        # The scattered items are the thing being judged; size the shot by them, not by
        # the far larger regions they sit inside.
        sizes = [26.0 * S]
    for c in P.get("cells", []) or []:
        if c.get("bbox"):
            sizes.append(max(c["bbox"][2], c["bbox"][3]) * S)
    med = float(np.median(sizes)) if sizes else span
    # Two demands: an element must be big enough to read (a courier robot on a corridor
    # floor is otherwise ~8 px), and the whole task must still fit on the furniture.
    # Element legibility wins until the task would overrun the bench.
    # A long travelling task (a courier crossing a corridor, a crane running a bay) cannot
    # be both legible and confined to a table: on an open floor let the span run out to the
    # room, which is what those settings are for.
    ceiling = MAX_SPAN_OPEN if open_ground else MAX_SPAN
    want = MIN_ELEMENT if min_element is None else float(min_element)
    factor = min(want / max(med, 1e-6), ceiling / span)
    factor = min(max(factor, 0.35), 6.0)
    S *= factor
    CENTRE[0] = (x0 + x1) / 2 / (PLAY / CANVAS) + CANVAS / 2
    CENTRE[1] = CANVAS / 2 - (y0 + y1) / 2 / (PLAY / CANVAS)
    return {
        "raw_span": round(span, 2),
        "median_element_raw": round(med, 2),
        "scale_factor": round(factor, 3),
        "scaled_span": round(span * factor, 2),
        "scaled_median_element": round(med * factor, 2),
        "units_per_px": round(S, 6),
    }


def shape_of(o: dict) -> str:
    """The element's shape class: stated if the extractor recorded one, else measured."""
    if o.get("shape"):
        return {"circle": "disc"}.get(o["shape"], o["shape"])
    poly = o.get("polygon")
    if not poly:
        return "square"
    pts = np.asarray(poly, float)
    n = len(pts)
    w = pts[:, 0].max() - pts[:, 0].min()
    h = pts[:, 1].max() - pts[:, 1].min()
    aspect = w / max(h, 1e-6)
    area = 0.5 * abs(
        np.dot(pts[:, 0], np.roll(pts[:, 1], 1)) - np.dot(pts[:, 1], np.roll(pts[:, 0], 1))
    )
    fill = area / max(w * h, 1e-6)
    if n >= 12 and fill > 0.7:
        return "disc" if 0.8 < aspect < 1.25 else "disc"
    if n <= 3:
        return "triangle"
    if fill < 0.62:
        return "triangle"
    if n <= 8 and fill < 0.86:
        return "polygon"
    return "square" if 0.82 < aspect < 1.22 else "rect"


def footprint(o: dict, f: int = 0):
    """Recovered (width, height) in world units at frame f."""
    if o.get("sizes"):
        s = o["sizes"][min(f, len(o["sizes"]) - 1)]
        return s[0] * S, s[1] * S
    if o.get("size"):
        return o["size"][0] * S, o["size"][1] * S
    if o.get("bbox"):
        return o["bbox"][2] * S, o["bbox"][3] * S
    poly = np.asarray(o.get("polygon", [[0, 0], [10, 10]]), float)
    return (poly[:, 0].ptp() or 10) * S, (poly[:, 1].ptp() or 10) * S


def centre(o: dict, f: int = 0):
    if o.get("path"):
        return o["path"][min(f, len(o["path"]) - 1)]
    if o.get("center"):
        return o["center"]
    poly = np.asarray(o["polygon"], float)
    return [poly[:, 0].mean(), poly[:, 1].mean()]


def present(o: dict, f: int) -> bool:
    """Whether the element exists at frame f, from whichever record the extractor wrote."""
    if o.get("visible") is not None:
        v = o["visible"]
        return bool(v[min(f, len(v) - 1)])
    if o.get("alpha") is not None:
        al = o["alpha"]
        return float(al[min(f, len(al) - 1)]) > 0.08
    birth, death = o.get("birth"), o.get("death")
    if birth is not None and f < birth:
        return False
    if death is not None and f > death:
        return False
    return True


def set_visible(ob, on: bool, frame: int):
    ob.hide_render = not on
    ob.hide_viewport = not on
    ob.keyframe_insert("hide_render", frame=frame)
    ob.keyframe_insert("hide_viewport", frame=frame)


def bind_objects(P: dict, card: dict, m: dict) -> None:
    """One real object per recovered element, replaying its recovered track."""
    kit = card["kit"]
    frames = P["frames"]
    overrides = card.get("element_overrides", {})
    lat = lattice(P) if not any(c.get("bbox") for c in (P.get("cells") or [])) else None
    lat_cell = min(lat["pw"], lat["ph"]) * S if lat else 0.0
    for i, o in enumerate(P.get("objects", [])):
        shape = shape_of(o)
        w, h = footprint(o, 0)
        if w <= 0 or h <= 0:
            continue
        rgb = o.get("rgb") or o.get("rgb_path", [[180, 180, 180]])[0]
        # On a route lattice the mover is drawn at its recorded pixel footprint, which
        # is a few percent of a cell — measured at 0.41 world units against a 4.2-unit
        # cell, so it reads as a speck. A card may instead ask for it as a fraction of
        # the cell it travels through; only its apparent size changes, never its track.
        if card.get("element_cells") and lat_cell:
            want = float(card["element_cells"]) * lat_cell
            k = want / max(w, h, 1e-6)
            w, h = w * k, h * k
        root = b.root(f"Element {i}")
        over = dict(overrides.get(str(i), {}))
        if "hollow" in o and kit == "plumbing":
            over["hollow"] = bool(o["hollow"])
        height = K.build(kit, shape, root, w, h, rgb, m, seed=i, **over)
        HEIGHTS[str(o.get("id", i))] = round(height, 3)
        BUILT_W.append(round(max(w, h), 3))
        lift = card.get("lift", 0.0)
        # Position, scale and presence per frame — all recovered, none invented.
        base_w, base_h = w, h
        for f in range(frames):
            x, y = px(centre(o, f))
            root.location = (x, y, lift)
            root.keyframe_insert("location", frame=f + 1)
            if o.get("sizes"):
                fw, fh = footprint(o, f)
                if card.get("element_cells") and lat_cell:
                    fw, fh = fw * k, fh * k
                root.scale = (fw / max(base_w, 1e-6), fh / max(base_h, 1e-6), 1.0)
                root.keyframe_insert("scale", frame=f + 1)
            set_visible(root, present(o, f), f + 1)


def bind_canvas(P: dict, card: dict, m: dict) -> list:
    """Stage the recorded shapes as paint on a stretched canvas.

    The polygons keep their exact outlines and their recorded draw order — list order is
    painter's order, confirmed by G-140, whose last object is the one `top_rgb` names as
    topmost — so occlusion, and therefore the answer, is reproduced rather than restaged.
    """
    objs = [o for o in (P.get("objects") or []) if len(o.get("polygon") or []) >= 3]
    if not objs:
        return []
    xs = [q[0] for o in objs for q in o["polygon"]]
    ys = [q[1] for o in objs for q in o["polygon"]]
    (x0, y0), (x1, y1) = px([min(xs), min(ys)]), px([max(xs), max(ys)])
    built = K.canvas_ground(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1), m)
    frames = P["frames"]
    for i, o in enumerate(objs):
        xy = [px(q) for q in o["polygon"]]
        z = 0.05 + i * 0.010          # later in the list = painted later = on top
        built.append(K.paint_shape(xy, z, o.get("rgb", [200, 190, 170]), f"Paint {i}"))
        alpha = o.get("border_alpha")
        if isinstance(alpha, list) and alpha:
            built += K.paint_border(xy, z + 0.05, frames, alpha)
        elif o.get("has_border"):
            built += K.paint_border(xy, z + 0.05, frames, [1.0] * frames)
    return built


def bind_workpiece(P: dict, card: dict, m: dict) -> list:
    """Stage a recorded polygon as a real cut panel, keeping its outline exactly.

    G-167 asks which side is longest. Extruding the polygon's bounding box (what the
    `blocks` kit does) destroys the only property the task is about, so the edges are
    built from the polygon itself and banded so each cut length reads separately.
    """
    built = []
    for o in P.get("objects", []) or []:
        poly = o.get("polygon") or []
        if len(poly) < 3:
            continue
        xy = [px(q) for q in poly]
        built += K.panel(
            None, xy, float(card.get("stock_thickness", 16.0)) * S, o.get("rgb", [190, 180, 160]), m
        )
    return built


def bind_scatter(P: dict, card: dict, m: dict) -> list:
    """Build a real object at every scattered point the state records.

    A family whose task is "mark the items inside the region" carries the items as bare
    `points`; nothing consumed them, so the scene rendered with the regions and no items
    at all. Each point becomes one small real object from the card's kit.
    """
    pts = P.get("points") or []
    if not pts:
        return []
    size = float(card.get("scatter_size", 26.0)) * S
    built = []
    for i, p in enumerate(pts):
        x, y = px(p)
        root = b.root(f"Item {i}", (x, y, 0.0))
        rgb = SCATTER_RGB[i % len(SCATTER_RGB)]
        K.build(card["kit"], "square", root, size, size, rgb, m, seed=i)
        built.append(root)
    return built


SCATTER_RGB = [
    [196, 40, 44],
    [232, 148, 30],
    [246, 206, 52],
    [58, 150, 74],
    [42, 104, 186],
    [138, 74, 168],
    [236, 236, 232],
    [60, 62, 66],
]


def bind_loops(P: dict, card: dict, m: dict) -> list:
    """Stage overlapping regions as real loops lying on the surface.

    The region polygons are the answer's geometry, so they are traced exactly; what
    changes is that a loop is a real hoop you can see through, not a filled slab that
    buries the items it is supposed to contain. A recorded region that lies inside two
    others is their intersection — it is drawn by the overlap itself, never as a third
    object on top.
    """
    objs = P.get("objects") or []
    polys = [o.get("polygon") or [] for o in objs]
    keep = []
    for i, poly in enumerate(polys):
        if not poly:
            continue
        others = [j for j in range(len(polys)) if j != i and polys[j]]
        if len(others) >= 2 and all(_inside(poly, polys[j]) for j in others):
            continue  # the intersection region: the two hoops already describe it
        keep.append(i)
    built = []
    r = float(card.get("loop_radius", 9.0)) * S
    for i in keep:
        o = objs[i]
        ring = [px(q) for q in o["polygon"]]
        coords = [(x, y, r) for x, y in ring] + [(ring[0][0], ring[0][1], r)]
        built.append(
            b.tube(f"Loop {i}", coords, r, st.tint(f"Loop {i}", o.get("rgb", [200, 80, 60]), 0.35))
        )
    return built


def _inside(inner: list, outer: list) -> bool:
    """Is every vertex of `inner` within `outer`? (ray cast, no shapely on the node)"""

    def hit(pt, poly):
        x, y = pt
        c = False
        for k in range(len(poly)):
            x1, y1 = poly[k]
            x2, y2 = poly[(k + 1) % len(poly)]
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-12) + x1:
                c = not c
        return c

    return all(hit(q, outer) for q in inner)


def bind_lattice(P: dict, lat: dict, card: dict, m: dict) -> list:
    """Paint the route as real floor markings and stand a real station on every mark."""
    built = []
    rows, cols, pw, ph = lat["rows"], lat["cols"], lat["pw"], lat["ph"]
    roles = waypoint_roles(P, lat)
    cw, ch = pw * S, ph * S
    line = st.tint("Lane paint", [196, 198, 200], 0.72, noise=0.12)

    def centre(r, c):
        return px([lat["x0"] + (c + 0.5) * pw, lat["y0"] + (r + 0.5) * ph])

    # Lane markings: one thin strip per grid line, not one panel per cell — a service
    # floor is painted, not tiled with a hundred lit squares.
    x_lo, y_lo = centre(0, 0)
    x_hi, y_hi = centre(rows - 1, cols - 1)
    w_all, h_all = abs(x_hi - x_lo) + cw, abs(y_hi - y_lo) + ch
    for c in range(cols + 1):
        x = min(x_lo, x_hi) - cw / 2 + c * cw
        built.append(
            b.box(
                "Lane line",
                (x, (y_lo + y_hi) / 2, 0.012),
                (cw * 0.035, h_all, 0.024),
                line,
                bevel=0,
            )
        )
    for r in range(rows + 1):
        y = min(y_lo, y_hi) - ch / 2 + r * ch
        built.append(
            b.box(
                "Lane line",
                ((x_lo + x_hi) / 2, y, 0.012),
                (w_all, ch * 0.035, 0.024),
                line,
                bevel=0,
            )
        )

    for c in P.get("cells") or []:
        if c.get("blocked"):
            x, y = centre(c["row"], c["col"])
            built += K.waypoint(card["kit"], "blocked", "", (x, y), min(cw, ch), m)

    for (r, c), spec in roles.items():
        x, y = centre(r, c)
        built += K.waypoint(
            card["kit"],
            spec["role"],
            spec["label"],
            (x, y),
            min(cw, ch),
            m,
            rgb=next(
                (
                    cc.get("rgb")
                    for cc in (P.get("cells") or [])
                    if cc["row"] == r and cc["col"] == c
                ),
                None,
            ),
        )
    return built


def bind_extras(P: dict, card: dict, m: dict) -> list:
    """Payloads that carry the scene when `objects` is empty.

    Six families record no element list at all — their content lives in a structured
    payload (`cells`, `rooms`+`wall_rects`, `numbers`, `circles`, `hour_angles`,
    `levels`+`activation`). Three further families carry `cells` alongside objects. Each
    is replayed exactly as recorded; the kit only decides what the real object is.
    """
    built = []
    frames = P["frames"]
    # A route lattice recorded as bare row/col indices: painted lane markings on the
    # floor, with a real station at every cell the task marks. Without this the marked
    # squares and the destination are simply absent (measured: G-13 built 1 object).
    lat = lattice(P) if not any(c.get("bbox") for c in (P.get("cells") or [])) else None
    if lat and not P.get("grid_bounds"):
        built += bind_lattice(P, lat, card, m)
    # A lit grid: every cell is a real panel that switches with the recorded state.
    for c in P.get("cells", []) or []:
        if lat and not c.get("bbox"):
            continue  # already staged as lane markings above
        bbox = c.get("bbox")
        if bbox:
            x, y = px([bbox[0] + bbox[2] / 2, bbox[1] + bbox[3] / 2])
            w, h = bbox[2] * S, bbox[3] * S
        elif "row" in c and P.get("grid_bounds"):
            gx0, gy0, gx1, gy1 = P["grid_bounds"]
            rows, cols = P.get("grid_shape", [6, 6])
            w, h = (gx1 - gx0) / cols * S, (gy1 - gy0) / rows * S
            x, y = px(
                [
                    gx0 + (c["col"] + 0.5) * (gx1 - gx0) / cols,
                    gy0 + (c["row"] + 0.5) * (gy1 - gy0) / rows,
                ]
            )
        else:
            continue
        rgb = c.get("rgb", [210, 210, 205])
        body = b.box(
            "Grid panel",
            (x, y, 0.05),
            (w * 0.94, h * 0.94, 0.1),
            st.tint("Panel", rgb, 0.5),
            bevel=0.01,
        )
        face = b.box(
            "Panel face",
            (x, y, 0.105),
            (w * 0.8, h * 0.8, 0.02),
            b.mat(f"Panel lit {tuple(rgb)}", rgb, 0.3, emission=2.2),
            bevel=0,
        )
        on = c.get("on")
        if isinstance(on, list):
            for f in range(frames):
                set_visible(face, bool(on[min(f, len(on) - 1)]), f + 1)
        built += [body, face]
    # A floor plan: real partition walls and floor finishes, one per recorded rectangle.
    for r in P.get("rooms", []) or []:
        bx = r["bbox"]
        x, y = px([bx[0] + bx[2] / 2, bx[1] + bx[3] / 2])
        built.append(
            b.box(
                f"Room floor {r.get('kind', '')}",
                (x, y, 0.02),
                (bx[2] * S, bx[3] * S, 0.04),
                st.tint("Floor finish", r.get("rgb", [220, 220, 215]), 0.7, noise=0.15),
                bevel=0,
            )
        )
    for w_rect in P.get("wall_rects", []) or []:
        wx, wy, ww, wh = w_rect
        x, y = px([wx + ww / 2, wy + wh / 2])
        built.append(
            b.box(
                "Partition wall",
                (x, y, 0.32),
                (max(ww, 3) * S, max(wh, 3) * S, 0.64),
                m["cream_ptd"],
                bevel=0.01,
            )
        )
    # Numeric displays: a real instrument face carrying the recorded reading.
    for i, num in enumerate(P.get("numbers", []) or []):
        bx = num["bbox"]
        x, y = px([bx[0] + bx[2] / 2, bx[1] + bx[3] / 2])
        w, h = bx[2] * S, bx[3] * S
        if card.get("layout") == "weighing":
            built += K.scale(None, x, y, w, h, num.get("text", ""), num.get("rgb"), m, seed=i)
            continue
        built.append(
            b.box(
                "Display body", (x, y, 0.12), (w * 1.5, h * 1.6, 0.24), m["black_ptd"], bevel=0.02
            )
        )
        built.append(
            b.box(
                "Display face",
                (x, y, 0.245),
                (w * 1.25, h * 1.2, 0.02),
                b.mat("LCD face", (188, 206, 190), 0.35),
                bevel=0,
            )
        )
        built.append(
            b.text(f"Reading {i}", str(num.get("text", "")), (x, y, 0.26), h * 0.9, m["black"])
        )
    # Crossing lines: real rope or string lying on the surface. Nothing consumed
    # `segments` before, so these families rendered with their lines absent entirely.
    for i, seg in enumerate(P.get("segments", []) or []):
        (ax, ay), (bx, by) = px(seg[0]), px(seg[1])
        r = float(card.get("rope_radius", 7.0)) * S
        rgb = card.get("rope_rgb", [[214, 186, 130], [186, 92, 72]])[i % 2]
        # A laid rope sags and wanders a little; it is not a ruled line.
        pts = []
        for t in np.linspace(0, 1, 24):
            jx = math.sin(t * 7.0 + i) * r * 0.5
            jy = math.cos(t * 5.0 + i * 2) * r * 0.5
            pts.append((ax + (bx - ax) * t + jx, ay + (by - ay) * t + jy, r))
        built.append(b.tube(f"Rope {i}", pts, r, st.tint(f"Rope {i}", rgb, 0.85, noise=0.55)))
    # Sprinkler / coverage circles: a real wetted ring on the ground. Some families
    # record the SAME discs in both `objects` and `circles`; building both put a ring
    # on top of every lid and read as the objects merging into each other.
    obj_centres = {
        (round(o.get("center", [0, 0])[0]), round(o.get("center", [0, 0])[1]))
        for o in (P.get("objects") or [])
        if o.get("center")
    }
    for i, c in enumerate(P.get("circles", []) or []):
        if (round(c["center"][0]), round(c["center"][1])) in obj_centres:
            continue  # already built as a real object above
        # G-250 records a radius; G-174 records a measured blob with a size box.
        x, y = px(c["center"])
        r = (c.get("radius") or max(c.get("size", [40, 40])) / 2) * S
        built.append(
            b.torus(
                f"Coverage ring {i}", (x, y, 0.02), r, 0.05, b.mat("Wet ring", (86, 118, 140), 0.6)
            )
        )
    # A clock: real hands on the recorded angles.
    angles = P.get("hour_angles")
    if angles:
        b.cyl("Clock case", (0, 0, 0.06), 3.2, 0.12, m["cream_ptd"])
        b.cyl("Clock face", (0, 0, 0.125), 3.0, 0.02, m["paperwhite"])
        for k in range(12):
            t = math.tau * k / 12
            b.box(
                "Hour index",
                (2.6 * math.sin(t), 2.6 * math.cos(t), 0.14),
                (0.1, 0.32, 0.02),
                m["black"],
                bevel=0,
            )
        hand = b.box("Hour hand", (0, 1.0, 0.16), (0.16, 2.0, 0.03), m["black"], bevel=0)
        for f in range(frames):
            hand.rotation_euler.z = -float(angles[min(f, len(angles) - 1)])
            hand.keyframe_insert("rotation_euler", frame=f + 1)
        built.append(hand)
    # A level indicator that lights when the recorded activation turns on.
    lv = P.get("levels")
    if lv and P.get("activation") is not None:
        act = P["activation"]
        b.box("Fader track", (0, 0, 0.05), (1.2, 7.0, 0.1), m["black_ptd"], bevel=0.02)
        knob = b.box("Fader knob", (0, 0, 0.16), (1.6, 0.8, 0.22), m["alu"], bevel=0.04)
        glow = b.box(
            "Level lamp",
            (2.2, 0, 0.14),
            (0.7, 0.7, 0.14),
            b.mat("Level lamp lit", (255, 190, 90), 0.3, emission=4),
            bevel=0.02,
        )
        start, end = float(lv.get("start", 0)), float(lv.get("end", 1))
        for f in range(frames):
            t = f / max(frames - 1, 1)
            knob.location = (0, (start + (end - start) * t - 0.5) * 6.0, 0.16)
            knob.keyframe_insert("location", frame=f + 1)
            set_visible(glow, bool(act[min(f, len(act) - 1)]), f + 1)
        built += [knob, glow]
    return built


def polyline_frames(P: dict):
    """Per-frame annotation polylines, from whichever annotation record exists."""
    if P.get("annotation"):
        return P["annotation"]
    if P.get("red_annotations"):
        return P["red_annotations"]
    return None


def bind_annotation(P: dict, card: dict, m: dict) -> None:
    """The source's red annotation, drawn as a real mark in the scene's own idiom."""
    style = card.get("mark", "paint")
    red = b.mat("Marker red", (228, 32, 26), 0.45, emission=1.6 if style == "laser" else 0.0)
    frames = P["frames"]
    ann = polyline_frames(P)
    if ann:
        # Each stroke appears when the source first draws it and stays, as ink does.
        # Two extractor spellings: `annotation` frames hold point lists, `red_annotations`
        # frames hold dicts carrying the stroke under "polygon".
        strokes: dict[int, list] = {}
        for f, polys in enumerate(ann):
            for j, item in enumerate(polys or []):
                pl = item.get("polygon") if isinstance(item, dict) else item
                if not pl or len(pl) < 2:
                    continue
                strokes.setdefault(j, [f, pl])
                if len(pl) > len(strokes[j][1]):
                    strokes[j] = [strokes[j][0], pl]
        for j, (f0, pl) in strokes.items():
            pts = [px(p) for p in pl]
            if len(pts) < 2:
                continue
            tube = b.tube(
                f"Marker stroke {j}",
                [(x, y, 0.035) for x, y in pts] + [(pts[0][0], pts[0][1], 0.035)],
                0.055,
                red,
            )
            for f in range(frames):
                set_visible(tube, f >= f0, f + 1)
    for j, mk in enumerate(P.get("markers", []) or []):
        path = mk.get("path") or []
        if not path:
            continue
        ring = b.torus(f"Marker ring {j}", (0, 0, 0.04), 1.0, 0.045, red)
        for f in range(frames):
            k = path[min(f, len(path) - 1)]
            x, y = px(k.get("center", mk.get("center", [512, 512])))
            size = k.get("size") or mk.get("size") or [40, 40]
            r = max(size[0], size[1]) / 2 * S
            ring.location = (x, y, 0.04)
            ring.scale = (max(r, 0.01),) * 3
            ring.keyframe_insert("location", frame=f + 1)
            ring.keyframe_insert("scale", frame=f + 1)
            set_visible(ring, float(k.get("alpha", 1)) > 0.02, f + 1)
    if style == "laser":
        b.box("Laser head", (0, 0, 9.4), (0.5, 0.5, 0.3), m["black_ptd"], bevel=0.03)
        b.cyl("Laser stalk", (0, 0, 10.0), 0.04, 1.0, m["steel"])


def play_extent(P: dict) -> tuple[float, float, float, float]:
    """The world-space rectangle the recovered task actually occupies, over all frames."""
    xs, ys = [], []
    for o in P.get("objects", []):
        w, h = footprint(o, 0)
        path = o.get("path") or [centre(o, 0)]
        for p in path:
            x, y = px(p)
            xs += [x - w / 2, x + w / 2]
            ys += [y - h / 2, y + h / 2]
    for key in ("annotation", "red_annotations"):
        for frame in P.get(key) or []:
            for item in frame or []:
                pl = item.get("polygon") if isinstance(item, dict) else item
                for q in pl or []:
                    x, y = px(q)
                    xs.append(x)
                    ys.append(y)
    for mk in P.get("markers", []) or []:
        for k in mk.get("path") or []:
            x, y = px(k.get("center", [512, 512]))
            r = max(k.get("size", [40, 40])) / 2 * S
            xs += [x - r, x + r]
            ys += [y - r, y + r]
    for q in P.get("points") or []:
        x, y = px(q)
        xs.append(x)
        ys.append(y)
    lat = lattice(P) if not any(c.get("bbox") for c in (P.get("cells") or [])) else None
    if lat:
        for r, c in ((0, 0), (lat["rows"] - 1, lat["cols"] - 1)):
            x, y = px([lat["x0"] + (c + 0.5) * lat["pw"], lat["y0"] + (r + 0.5) * lat["ph"]])
            xs += [x - lat["pw"] * S / 2, x + lat["pw"] * S / 2]
            ys += [y - lat["ph"] * S / 2, y + lat["ph"] * S / 2]
    # Families with no element list are sized by whichever payload carries their scene.
    for c in P.get("cells", []) or []:
        if c.get("bbox"):
            bx = c["bbox"]
            x, y = px([bx[0] + bx[2] / 2, bx[1] + bx[3] / 2])
            xs += [x - bx[2] * S / 2, x + bx[2] * S / 2]
            ys += [y - bx[3] * S / 2, y + bx[3] * S / 2]
    if P.get("grid_bounds"):
        gx0, gy0, gx1, gy1 = P["grid_bounds"]
        for cx, cy in ((gx0, gy0), (gx1, gy1)):
            x, y = px([cx, cy])
            xs.append(x)
            ys.append(y)
    for r in P.get("rooms", []) or []:
        bx = r["bbox"]
        for cx, cy in ((bx[0], bx[1]), (bx[0] + bx[2], bx[1] + bx[3])):
            x, y = px([cx, cy])
            xs.append(x)
            ys.append(y)
    for c in P.get("circles", []) or []:
        x, y = px(c["center"])
        r = (c.get("radius") or max(c.get("size", [40, 40])) / 2) * S
        xs += [x - r, x + r]
        ys += [y - r, y + r]
    for num in P.get("numbers", []) or []:
        bx = num["bbox"]
        x, y = px([bx[0] + bx[2] / 2, bx[1] + bx[3] / 2])
        xs += [x - bx[2] * S, x + bx[2] * S]
        ys += [y - bx[3] * S, y + bx[3] * S]
    if not xs:
        return -PLAY / 2, -PLAY / 2, PLAY / 2, PLAY / 2
    return min(xs), min(ys), max(xs), max(ys)


def aim(cam, elevation_deg: float | None, P: dict, fill: float = 0.5, height: float = 0.0):
    """Place the camera at the family's elevation, framing the task AND its setting.

    `fill` is the share of the frame the task itself takes: at 0.5 the surrounding bench,
    walls and props stay visible, which is the whole point of the re-staging. The task
    has already been normalised to `TARGET_SPAN` by `calibrate`, so one value works for
    every family.
    """
    from mathutils import Vector

    x0, y0, x1, y1 = play_extent(P)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    span = max(x1 - x0, y1 - y0, 1.5)
    target = Vector((cx, cy, height))
    loc = np.array(cam.location)
    plan = loc[:2] / max(np.linalg.norm(loc[:2]), 1e-6)
    # Distance that makes `span` fill `fill` of the sensor at this lens.
    half_fov = math.atan(cam.data.sensor_width / (2 * cam.data.lens))
    radius = (span / 2) / max(math.tan(half_fov) * fill, 1e-6)
    elev = math.radians(elevation_deg if elevation_deg is not None else 38)
    cam.location = (
        cx + plan[0] * radius * math.cos(elev),
        cy + plan[1] * radius * math.cos(elev),
        height + radius * math.sin(elev),
    )
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    return {
        "play_extent": [round(v, 2) for v in (x0, y0, x1, y1)],
        "span": round(span, 2),
        "distance": round(radius, 2),
    }


def configure(args, P):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.cycles.use_animated_seed = False
    scene.cycles.adaptive_threshold = 0.04
    scene.render.use_persistent_data = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.render.resolution_x = scene.render.resolution_y = args.size
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 6
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.fps = round(P["fps"])
    scene.frame_start, scene.frame_end = 1, P["frames"]
    devices = []
    if args.device != "cpu":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for backend in ["METAL"] if args.device == "metal" else ["OPTIX", "CUDA"]:
            try:
                prefs.compute_device_type = backend
                prefs.get_devices()
                for dev in prefs.devices:
                    dev.use = dev.type != "CPU"
                devices = [dev.name for dev in prefs.devices if dev.use]
                if devices:
                    scene.cycles.device = "GPU"
                    if backend == "OPTIX":
                        scene.cycles.denoiser = "OPTIX"
                    break
            except Exception:
                pass
        if not devices:
            raise RuntimeError("Requested GPU unavailable")
    return scene, devices


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--design", required=True)
    ap.add_argument("--family", required=True)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--cards", type=Path, default=ROOT / "configs/pilot_real/cards.json")
    ap.add_argument("--inputs", type=Path, default=ROOT / "outputs/selected-renders-20260921/input")
    ap.add_argument("--assets", type=Path, default=ROOT / "assets/theme-real-v3")
    ap.add_argument("--size", type=int, default=1024)
    ap.add_argument("--samples", type=int, default=96)
    ap.add_argument("--device", default="gpu", choices=["metal", "gpu", "cpu"])
    ap.add_argument("--probe", action="store_true")
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    b.ASSETS = args.assets
    P = json.loads((args.inputs / args.family / args.sample / "input.json").read_text())
    cards = json.loads(args.cards.read_text())
    card = cards["cards"][args.design]
    if card.get("review_scene"):
        from review_closeups import render

        render(args, P, card, sys.modules[__name__])
        return
    scene, devices = configure(args, P)
    started = time.time()
    env_spec = st.ENVIRONMENTS[card["environment"]]
    calibration = calibrate(
        P,
        env_spec.get("surface", "bench") in ("floor", "ground"),
        card.get("min_element"),
    )
    m = st.mats()
    cam, hdri, power = st.build_environment(card["environment"], m)
    # A card may say the recorded regions are loops to lie on the surface rather than
    # elements to extrude; then the region objects are staged here instead.
    loops = bind_loops(P, card, m) if card.get("layout") == "overlap_loops" else []
    work = bind_workpiece(P, card, m) if card.get("layout") == "workpiece" else []
    paint = bind_canvas(P, card, m) if card.get("layout") == "canvas" else []
    if not loops and not work and not paint:
        bind_objects(P, card, m)
    scatter = bind_scatter(P, card, m)
    extras = bind_extras(P, card, m) + loops + work + paint + scatter
    n = len([o for o in P.get("objects", []) if max(footprint(o, 0)) > 0])
    fill = card.get("fill", 0.72 if n <= 2 else 0.52)
    framing = aim(cam, card.get("elevation"), P, fill, card.get("camera_height", 0.0))
    framing.update(calibration)
    bind_annotation(P, card, m)
    b.studio(hdri, power)
    for ob in scene.objects:
        if ob.animation_data and ob.animation_data.action:
            for fc in ob.animation_data.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT" if fc.data_path.startswith("hide_") else "LINEAR"
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "frames").mkdir(exist_ok=True)
    report = {
        "schema": "pilot-real/v2",
        "design": args.design,
        "family": args.family,
        "sample": args.sample,
        "environment": card["environment"],
        "kit": card["kit"],
        "built_element_width": max(BUILT_W) if BUILT_W else None,
        "scatter_items": len(P.get("points") or []),
        "lattice_cells": len(P.get("cells") or []),
        "lattice_recovered": bool(
            lattice(P) if not any(c.get("bbox") for c in (P.get("cells") or [])) else None
        ),
        "mark": card.get("mark", "paint"),
        "source_prompt": P.get("source_prompt"),
        "source_sha256": P.get("source_sha256"),
        "frames": P["frames"],
        "fps": P["fps"],
        "width": scene.render.resolution_x,
        "height": scene.render.resolution_y,
        "renderer": bpy.app.version_string,
        "engine": "CYCLES",
        "samples": args.samples,
        "devices": devices or ["CPU"],
        "hdri": hdri,
        "world_units_per_px": S,
        "calibration": calibration,
        "elements": len(P.get("objects", [])),
        "shape_classes": [shape_of(o) for o in P.get("objects", [])],
        "camera": {
            "matrix_world": [list(r) for r in cam.matrix_world],
            "lens_mm": cam.data.lens,
            "sensor_width_mm": cam.data.sensor_width,
            "elevation_deg": round(
                math.degrees(
                    math.atan2(cam.location.z, math.hypot(cam.location.x, cam.location.y))
                ),
                1,
            ),
        },
        "object_heights": dict(HEIGHTS),
        "framing": framing,
        "extra_parts": len(extras),
        "source_code_sha256": hashlib.sha256(
            b"".join(
                Path(__file__).with_name(n).read_bytes()
                for n in ("render_any.py", "kits.py", "stage.py")
            )
        ).hexdigest(),
        "status": "started",
    }
    (args.out / "render.json").write_text(json.dumps(report, indent=2))
    frames = (
        [1, round(P["frames"] * 0.45), P["frames"]] if args.probe else range(1, P["frames"] + 1)
    )
    animated = [ob for ob in scene.objects if ob.animation_data]
    cache, reused = {}, 0
    for f in frames:
        scene.frame_set(f)
        scene.render.filepath = str(args.out / "frames" / f"frame_{f:04d}.png")
        pose = tuple(
            tuple(round(float(v), 5) for v in (*ob.location, *ob.rotation_euler, *ob.scale))
            + (ob.hide_render,)
            for ob in animated
        )
        if not Path(scene.render.filepath).exists():
            if pose in cache:
                shutil.copy2(cache[pose], scene.render.filepath)
                reused += 1
            else:
                bpy.ops.render.render(write_still=True)
        cache[pose] = scene.render.filepath
        print(f"ANY_FRAME {args.design} {args.sample} {f}/{P['frames']}", flush=True)
    report.update(
        status="probe" if args.probe else "frames_complete",
        elapsed_s=round(time.time() - started, 1),
        identical_pose_frames_reused=reused,
    )
    (args.out / "render.json").write_text(json.dumps(report, indent=2))
    print(f"ANY_COMPLETE {args.design} {args.sample} {report['elapsed_s']}s", flush=True)


if __name__ == "__main__":
    main()
