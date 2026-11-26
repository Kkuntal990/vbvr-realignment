"""G-40 training design (new, no bench samples): cement tiles dry-laid onto marked outlines.

Task (``adapters/g40.py``): two to four shapes start touching on the left; each turns about
its own centre (frames 3-15), then slides right (15-33) into its dashed outline. Circles are
two-tone so that their turn shows; the "triangle" is an obtuse 30-30-120 triangle that
turns about its circumcentre, which lies outside it.

Concept choice (plan 6.3: three candidates, physical plausibility first):

1. **Anodised machined plates on a kitting mat** (round flange, gusset, hex plate, ...).
   Rejected on the separation rule: a coloured metal plate turning into a white outline on a
   dark mat is the Out-of-Domain O-6 design (``rigid_pivot_bracket``), and tools on a mat
   with dashed outlines are G-24 / G-25 (``tools`` / ``spaced_tools``).
2. **Magnetic classroom shapes on a whiteboard** with dashed marker outlines. Rejected: the
   objects would be literal geometric primitives (owner 2026-09-16: primitives in real
   materials are "flat diagrams"), and a whiteboard is a vertical diagram surface.
3. **Encaustic cement tiles dry-laid on a screeded floor** (chosen). Before a floor is
   tiled, the tiler dry-lays the pattern: each tile is turned to its orientation and slid
   onto the outline marked on the screed. Hexagon, square, triangle and pentagon cement
   tiles exist, and a round tile with a two-colour half pattern is a stock encaustic design,
   so the circle's two-tone split is the tile's own inlaid pattern, not a painted cue.
   Matte pigment faces suit colour identity. Physical limits, stated rather than hidden:
   this is an arranged (stop-motion) demonstration with no visible hands, like the accepted
   G-25 eval design; the obtuse triangle tile turns about the outline's circumcentre, i.e.
   it is carried round an arc, exactly as the source moves it; where two tiles would pass
   through each other (3,388 of 10,000 clips get a lift; the adapter's ``objects_overlap``
flag, computed from the unrounded parameters, counts 3,410), the tile the source draws
   on top is lifted just over the other one while their footprints overlap (the G-24 / G-25
   remedy), so tiles slide over, never through.

Sibling distinction (G-25, hand tools onto a shadow board on a dark mechanic's mat, top-down
orthographic): different object class (flat cement tiles vs tools), place (renovation floor
vs workbench), marks (white paint-marker dashes on screed vs yellow painted outlines) and an
oblique perspective camera. Separation rule: checked against the 50 Out-of-Domain cards in
``vendor_eval_r2/cards.json``; nearest are G-24 (tools / spaced_tools), O-6 (metal bracket
on a mat), O-46 (shaped cakes onto outlines on a wooden board), O-85 (cake-decorating
turntables), O-27 (air-hockey pucks to marked targets) and G-189 (LEGO alignment). None uses
tiles, a screed floor or a renovation site.

Scene: a cement screed floor (``Concrete033``) in a room being renovated -- a fibre-cement
board wall with screw heads and taped joints at the back; context outside the task
envelope, between the outlines and the wall: a mortar bucket with a margin trowel, a
notched trowel, a manual tile cutter, a rubber mallet, a stack of tile cartons and a spirit
level at the foot of the wall. One softbox centred over the task area, the
art-studio HDRI at low strength, matte pigments, Standard view at ``EXPOSURE_EV``.

Geometry: ``S`` metres per source canvas px (canvas y up = away from the camera). A tile's
pigment face is the record outline (circumradius ``size``; square half-side ``size``), on a
grey cement body ``T_BODY`` thick with a small chamfer; the circle's face is the record's
two halves inside a charcoal border ring (the source's dark rim). Targets are white
paint-marker dashes centred on the outline at the target pose. Camera: perspective, fitted
per clip to the clip's task envelope (all start and target outlines) plus a border, with the
look-at point moved back until the envelope's near edge meets the bottom of the frame
(``fit_camera_low``): the outlines span the whole canvas width, so a centred camera left a
third of the frame as bare screed in front of the tiles (g40-probe1); the spare height now
shows the tiler's kit and the wall behind the outlines. Tiles are 20 mm thick (probe 1:
12 + 4 mm read as flat cut-outs) and the pigment has no specular layer.
Anchors come from the record (track x, y, angle and the tile outline's centroid) plus the
lift plan, never from the animation.

Prompt: the v8 text is constant over all 10,000 clips; :data:`PROMPT_RULES` names the tiles
and the floor and leaves the task wording unchanged.
"""

from __future__ import annotations

import json
import math

import numpy as np

from think_gen.blender_train.record import TaskRecord

FAMILY = "G-40"
VERSION = "g40-v3"
S = 0.0015  # metres per source canvas px: a 80..120 px circumradius is a 24..36 cm tile
T_BODY = 0.016  # grey cement body under the pigment layer (20 mm tile)
T_FACE = 0.004  # pigment (wear) layer
T_TILE = T_BODY + T_FACE
CHAMFER = 0.0015
WALL_GAP = 0.80  # metres from the envelope's back edge to the wall
RIM_PX = 6.0  # charcoal border ring of a round tile (the source's 6 px rim)
OVERLAP_PX = 2.0  # same tolerance as the adapter's ``objects_overlap`` flag
LIFT_CLEAR = 0.003
LIFT_RAMP = 3  # frames either side of an overlap
DASH, GAP, DASH_W = 0.024, 0.014, 0.008  # paint-marker dashes (metres)
LIGHT_GAIN = 1.2
ELEVATION, AZIMUTH, LENS = 56.0, 0.0, 45.0  # degrees, degrees, mm (36 mm sensor)
PAD = (0.05, 0.05, 0.10, 0.30)  # metres kept around the task envelope: left, right, front, back
EXPOSURE_EV = -1.0
HDRI_STRENGTH = 0.3
SOFTBOX_W, SOFTBOX_SIZE, SOFTBOX_H = 60.0, 1.6, 1.9
PIGMENT_ROUGHNESS, PIGMENT_SPECULAR = 0.7, 0.0  # no specular layer (G-131, g133-probe1)
SCREED = (80, 76, 66)
MARKER = (232, 232, 224)
CHARCOAL = (56, 58, 58)
CEMENT = (150, 148, 142)
POLY = {
    "triangle": ((30.0, 90.0, 150.0), 1.0),
    "pentagon": (tuple(90.0 + 72.0 * k for k in range(5)), 1.0),
    "hexagon": (tuple(60.0 * k for k in range(6)), 1.0),
    "square": (tuple(45.0 + 90.0 * k for k in range(4)), math.sqrt(2.0)),
}
CIRCLE_N = 64
PROMPT_RULES = [
    ("The scene shows objects on the left side and dashed target outlines on the right side.",
     "The scene shows cement floor tiles on the left side of a screeded floor and dashed "
     "target outlines marked on the right side."),
    ("For each object", "For each tile"),
]  # fmt: skip


# --------------------------------------------------------------------------- geometry
def world_xy(x: float, y: float) -> tuple[float, float]:
    """Source canvas px -> floor metres (x right, y away from the camera)."""
    return (x - 512.0) * S, (512.0 - y) * S


def local_outline(shape: str, size: float, n: int = CIRCLE_N) -> list[tuple[float, float]]:
    """Tile outline in tile-local metres (y up, counter-clockwise) at angle 0."""
    if shape == "circle":
        r = size * S
        return [(r * math.cos(math.tau * k / n), r * math.sin(math.tau * k / n)) for k in range(n)]
    angles, k = POLY[shape]
    r = k * size * S
    return [(r * math.cos(math.radians(t)), r * math.sin(math.radians(t))) for t in angles]


def centroid(pts: list[tuple[float, float]]) -> tuple[float, float]:
    """Area centroid of a simple polygon."""
    a = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        c = x0 * y1 - x1 * y0
        a += c
        cx += (x0 + x1) * c
        cy += (y0 + y1) * c
    return cx / (3 * a), cy / (3 * a)


def inset(pts: list[tuple[float, float]], d: float) -> list[tuple[float, float]]:
    """A convex counter-clockwise polygon with every edge moved ``d`` inwards."""
    n = len(pts)
    lines = []
    for i in range(n):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        ex, ey = x1 - x0, y1 - y0
        L = math.hypot(ex, ey)
        nx, ny = -ey / L, ex / L  # inward normal of a CCW polygon
        lines.append(((x0 + nx * d, y0 + ny * d), (ex, ey)))
    out = []
    for i in range(n):
        (p, u), (q, v) = lines[i - 1], lines[i]
        den = u[0] * v[1] - u[1] * v[0]
        t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / den
        out.append((p[0] + u[0] * t, p[1] + u[1] * t))
    return out


def rotate(pts: list[tuple[float, float]], deg: float) -> list[tuple[float, float]]:
    """Rotate local points counter-clockwise by ``deg``."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [(x * c - y * s, x * s + y * c) for x, y in pts]


def tiles(rec: TaskRecord) -> list:
    """The record's tile entities, in draw order."""
    return [e for e in rec.entities if e.kind == "spinning_object"]


def footprint(e, f: int) -> list[tuple[float, float]]:  # noqa: ANN001
    """World polygon of tile entity ``e`` on frame ``f`` (circle as a 36-gon)."""
    s = e.track[f]
    X, Y = world_xy(s["x"], s["y"])
    pts = rotate(local_outline(e.attrs["shape"], e.attrs["size"], 36), s["angle"])
    return [(X + x, Y + y) for x, y in pts]


def penetration(p: list, q: list) -> float:
    """Separating-axis overlap depth of two convex polygons (> 0 overlap, < 0 gap)."""
    best = math.inf
    for poly in (p, q):
        for i in range(len(poly)):
            (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
            nx, ny = y2 - y1, x1 - x2
            n = math.hypot(nx, ny)
            a = [(nx * x + ny * y) / n for x, y in p]
            b = [(nx * x + ny * y) / n for x, y in q]
            best = min(best, min(max(a), max(b)) - max(min(a), min(b)))
    return best


def overlap_frames(rec: TaskRecord) -> dict[tuple[int, int], list[int]]:
    """Frames on which tiles i < j overlap by more than ``OVERLAP_PX``."""
    obs = tiles(rec)
    out: dict[tuple[int, int], list[int]] = {}
    for i, a in enumerate(obs):
        for j in range(i + 1, len(obs)):
            b = obs[j]
            fs = [
                f
                for f in range(rec.frames)
                if penetration(footprint(a, f), footprint(b, f)) > OVERLAP_PX * S
            ]
            if fs:
                out[(i, j)] = fs
    return out


def lift_plan(rec: TaskRecord) -> list[list[float]]:
    """Per tile, per frame lift (metres): the later tile goes over while footprints overlap.

    Raises if two tiles overlap on frame 0 (never in the 10,000 source clips).
    """
    obs = tiles(rec)
    lift = [[0.0] * rec.frames for _ in obs]
    last = rec.frames - 1
    for (i, j), fs in sorted(overlap_frames(rec).items(), key=lambda kv: kv[0][1]):
        if 0 in fs:
            raise ValueError(f"tiles {i} and {j} overlap on frame 0")
        for f in range(rec.frames):
            d = min(abs(f - g) for g in fs)
            s = 1.0 if (last in fs and f >= max(fs)) else max(0.0, 1 - d / LIFT_RAMP)
            h = (lift[i][f] + T_TILE + LIFT_CLEAR) * s * s * (3 - 2 * s)
            lift[j][f] = round(max(lift[j][f], h), 5)
    return lift


def anchor_xyz(e, f: int, lift: float) -> tuple[float, float, float]:  # noqa: ANN001
    """A point on the tile's top face from the record: its outline centroid at frame ``f``."""
    s = e.track[f]
    X, Y = world_xy(s["x"], s["y"])
    cx, cy = rotate([centroid(local_outline(e.attrs["shape"], e.attrs["size"]))], s["angle"])[0]
    return (X + cx, Y + cy, T_TILE + lift)


def envelope(rec: TaskRecord) -> tuple[float, float, float, float]:
    """World bbox (x0, y0, x1, y1) of every tile at start and end and every target outline."""
    xs, ys = [], []
    for e in tiles(rec):
        for f in (0, rec.frames - 1):
            for x, y in footprint(e, f):
                xs.append(x)
                ys.append(y)
    pad = DASH_W
    return min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad


def cam_dir(elevation: float, azimuth: float) -> np.ndarray:
    """Unit vector from the target towards the camera (azimuth: right of the front, -y)."""
    el, az = math.radians(elevation), math.radians(azimuth)
    return np.array([math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)])


def project(pts: np.ndarray, cam: np.ndarray, target: np.ndarray, lens: float) -> np.ndarray:
    """Pinhole projection matching Blender's camera (36 mm sensor, square frame): u, v, depth."""
    fwd = target - cam
    fwd = fwd / np.linalg.norm(fwd)
    r = np.cross(fwd, [0.0, 0.0, 1.0])
    r = r / np.linalg.norm(r)
    u = np.cross(r, fwd)
    v = pts - cam
    z = v @ fwd
    k = lens / 18.0
    return np.stack([(1 + (v @ r) / z * k) / 2, (1 - (v @ u) / z * k) / 2, z], -1)


def fit_points(rec: TaskRecord) -> tuple[np.ndarray, np.ndarray]:
    """Framing box corners (envelope + ``PAD``) and the look-at point."""
    x0, y0, x1, y1 = envelope(rec)
    left, right, front, back = PAD
    box = (x0 - left, y0 - front, x1 + right, y1 + back)
    pts = np.array(
        [[x, y, z] for x in (box[0], box[2]) for y in (box[1], box[3]) for z in (0.0, 0.04)]
    )
    target = np.array([(box[0] + box[2]) / 2, (box[1] + box[3]) / 2, 0.0])
    return pts, target


def fit_camera(
    pts: np.ndarray, target: np.ndarray, elevation: float, azimuth: float, lens: float,
    margin: float = 0.02,
) -> tuple[np.ndarray, float]:
    """Closest camera on the (elevation, azimuth) ray that keeps ``pts`` inside the margin."""
    d = cam_dir(elevation, azimuth)
    lo, hi = 0.05, 50.0
    for _ in range(60):
        mid = (lo + hi) / 2
        p = project(pts, target + mid * d, target, lens)
        inside = (p[:, 2] > 0).all() and (p[:, :2] > margin).all() and (p[:, :2] < 1 - margin).all()
        lo, hi = (lo, mid) if inside else (mid, hi)
    return target + hi * d, hi  # fmt: skip


def fit_camera_low(
    pts: np.ndarray, target: np.ndarray, elevation: float, azimuth: float, lens: float,
    margin: float = 0.02,
) -> tuple[np.ndarray, float, np.ndarray]:
    """:func:`fit_camera`, with the look-at point moved back until the framing box's near
    edge sits on the bottom margin: the task rows span the frame's width, so the spare
    height goes to the room behind them (props, wall) instead of to bare floor in front.

    Returns (camera position, distance, look-at point).
    """
    lo, hi = 0.0, 3.0
    for _ in range(40):
        mid = (lo + hi) / 2
        t = target + np.array([0.0, mid, 0.0])
        cam, _ = fit_camera(pts, t, elevation, azimuth, lens, margin)
        bottom = project(pts, cam, t, lens)[:, 1].max()
        lo, hi = (mid, hi) if bottom < 1 - margin - 0.004 else (lo, mid)
    t = target + np.array([0.0, lo, 0.0])
    cam, dist = fit_camera(pts, t, elevation, azimuth, lens, margin)
    return cam, dist, t


def dashes(pts: list[tuple[float, float]]) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """Dash segments (start, end) along a closed outline, evenly spread per outline."""
    segs = list(zip(pts, pts[1:] + pts[:1]))
    lengths = [math.dist(p, q) for p, q in segs]
    total = sum(lengths)
    n = max(4, round(total / (DASH + GAP)))
    period = total / n
    dash = period * DASH / (DASH + GAP)

    def at(s: float) -> tuple[float, float]:
        s %= total
        for (p, q), L in zip(segs, lengths):
            if s <= L:
                t = s / L
                return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
            s -= L
        return segs[-1][1]

    out = []
    for k in range(n):
        s0 = k * period
        # Split a dash at a corner so it follows the outline.
        cuts = [s0]
        acc = 0.0
        for L in lengths:
            acc += L
            if s0 < acc < s0 + dash:
                cuts.append(acc)
        cuts.append(s0 + dash)
        out.extend((at(a), at(b)) for a, b in zip(cuts, cuts[1:]) if b - a > 1e-4)
    return out


# --------------------------------------------------------------------------- materials
def pigment(name: str, rgb, rough: float = PIGMENT_ROUGHNESS):  # noqa: ANN001, ANN201
    """Matte cement-tile pigment: low specular, faint trowelled texture."""
    import render_designs as b

    m = b.mat(f"{name} {tuple(int(v) for v in rgb)}", tuple(int(v) for v in rgb), rough,
              noise=0.04)  # fmt: skip
    m.node_tree.nodes.get("Principled BSDF").inputs[
        "Specular IOR Level"
    ].default_value = PIGMENT_SPECULAR
    return m


# --------------------------------------------------------------------------- objects
def slab(name: str, pts: list, z0: float, z1: float, chamfer: float, material, parent):  # noqa: ANN001, ANN201
    """A prism over ``pts`` (CCW) from z0 to z1 with its top edge chamfered."""
    import render_designs as b

    top = inset(pts, chamfer) if chamfer > 0 else pts
    n = len(pts)
    zc = z1 - chamfer
    verts = (
        [(x, y, z0) for x, y in pts] + [(x, y, zc) for x, y in pts] + [(x, y, z1) for x, y in top]
    )
    faces = [tuple(reversed(range(n)))]
    faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    faces += [(n + i, n + (i + 1) % n, 2 * n + (i + 1) % n, 2 * n + i) for i in range(n)]
    faces.append(tuple(range(2 * n, 3 * n)))
    return b.mesh(name, verts, faces, material, parent)


def flat(name: str, pts: list, z: float, material, parent):  # noqa: ANN001, ANN201
    """A single flat polygon at height z (pigment inlays)."""
    import render_designs as b

    return b.mesh(name, [(x, y, z) for x, y in pts], [tuple(range(len(pts)))], material, parent)


def tile(i: int, e, m: dict) -> tuple:  # noqa: ANN001
    """One encaustic cement tile; returns (root, identity parts). Root origin = rotation centre."""
    import render_designs as b

    root = b.root(f"Cement tile {i}")
    shape, size = e.attrs["shape"], e.attrs["size"]
    pts = local_outline(shape, size)
    body = m["tile_cement"]
    slab("Tile cement body", pts, 0.0, T_BODY, 0.0, body, root)
    z_top = T_TILE + 0.0002
    if shape == "circle":
        slab("Tile pigment layer", pts, T_BODY, T_TILE, CHAMFER, m["tile_charcoal"], root)
        r_in = (size - RIM_PX) * S
        k = CIRCLE_N // 2
        dark = [(r_in * math.cos(math.pi * j / k), r_in * math.sin(math.pi * j / k))
                for j in range(k + 1)]  # fmt: skip
        light_half = [(-x, -y) for x, y in dark]
        face_mat = pigment("Tile pigment", e.color)
        light = tuple(min(255, round(v * LIGHT_GAIN)) for v in e.color)
        lite = pigment("Tile pigment light", light)
        ident = flat("Tile pigment half", dark, z_top, face_mat, root)
        flat("Tile pigment light half", light_half, z_top, lite, root)
        parts = [ident]
    else:
        face_mat = pigment("Tile pigment", e.color)
        ident = slab("Tile pigment layer", pts, T_BODY, T_TILE, CHAMFER, face_mat, root)
        parts = [ident]
    return root, parts


def floor_and_room(m: dict, env: tuple) -> list[str]:
    """Screed floor and the back wall of fibre-cement board; nothing in the task envelope."""
    import render_designs as b
    import v2_assets as a

    x0, y0, x1, y1 = env
    cx = (x0 + x1) / 2
    b.box("Cement screed floor", (cx, 0.0, -0.025), (9.0, 9.0, 0.05), m["screed"], bevel=0)
    wall_y = y1 + WALL_GAP
    board = a.surface("Fibre-cement board", (178, 178, 172), 0.9, 40, 0.05)
    b.box("Fibre-cement board wall", (cx, wall_y + 0.03, 1.3), (9.0, 0.06, 2.6), board, bevel=0)
    tape = b.mat("Joint tape", (214, 212, 204), 0.9)
    for k in range(-3, 4):
        jx = cx + 1.2 * k + 0.35
        b.box("Taped board joint", (jx, wall_y - 0.001, 1.3), (0.05, 0.002, 2.6), tape, bevel=0)
        for z in (0.15, 0.55, 0.95, 1.35, 1.75):
            for dx in (-0.04, 0.04):
                b.cyl("Board screw head", (jx + dx, wall_y - 0.002, z), 0.006, 0.002,
                      m["steel"], axis="Y")  # fmt: skip
    box_ = b.mat("Outlet box", (226, 226, 220), 0.5)
    b.box("Electrical back box", (cx + 0.55, wall_y - 0.01, 0.32), (0.08, 0.02, 0.08), box_,
          bevel=0.004)  # fmt: skip
    b.tube("Loose cable", [(cx + 0.55, wall_y - 0.02, 0.28), (cx + 0.58, wall_y - 0.04, 0.2),
                           (cx + 0.6, wall_y - 0.05, 0.12)], 0.004, m["black"])  # fmt: skip
    return ["screed_floor", "fibre_cement_wall"]


def props(m: dict, env: tuple, rng) -> list[str]:  # noqa: ANN001
    """Tiler's kit in the band between the outlines and the wall (never in front of a tile)."""
    import render_designs as b

    x0, y0, x1, y1 = env
    cx = (x0 + x1) / 2
    names = []
    # Mortar bucket with a margin trowel standing in it, back left.
    bucket = b.root("Mortar bucket", (x0 + 0.16, y1 + 0.30, 0.0))
    plastic = b.mat("Bucket plastic", (222, 222, 214), 0.45)
    b.lathe("Bucket shell", [(0.0, 0.0), (0.0, 0.135), (0.30, 0.155), (0.305, 0.163),
                             (0.29, 0.15), (0.02, 0.128)], plastic, bucket)  # fmt: skip
    b.cyl("Thinset mortar", (0, 0, 0.24), 0.142, 0.01, m["mortar"], bucket)
    b.tube("Bucket handle", [(-0.155, 0, 0.27), (-0.1, 0, 0.36), (0.1, 0, 0.36), (0.155, 0, 0.27)],
           0.004, m["steel"], bucket)  # fmt: skip
    b.box("Margin trowel blade", (0.03, 0.0, 0.23), (0.05, 0.003, 0.13), m["steel"], bucket,
          bevel=0.001)  # fmt: skip
    b.cyl("Margin trowel handle", (0.03, 0.0, 0.36), 0.013, 0.12, m["handle_wood"], bucket)
    names.append("mortar_bucket")
    # Notched trowel lying on the screed beside the bucket.
    tr = b.root("Notched trowel", (x0 + 0.48, y1 + 0.24, 0.0))
    tr.rotation_euler.z = math.radians(15 + rng.uniform(-8, 8))
    b.box("Trowel blade", (0, 0, 0.002), (0.28, 0.12, 0.003), m["steel"], tr, bevel=0.001)
    for k in range(9):
        b.box("Trowel notch", (-0.13 + 0.032 * k, -0.058, 0.0035), (0.012, 0.01, 0.0035),
              m["screed"], tr, bevel=0)  # fmt: skip
    b.box("Trowel handle post", (0, 0.0, 0.03), (0.02, 0.02, 0.05), m["steel"], tr, bevel=0.002)
    b.box("Trowel handle", (0, 0.0, 0.065), (0.13, 0.03, 0.03), m["handle_wood"], tr, bevel=0.01)
    names.append("notched_trowel")
    # Manual tile cutter, back middle: base plate, two rails, scoring handle.
    tc = b.root("Manual tile cutter", (cx + 0.05, y1 + 0.42, 0.0))
    tc.rotation_euler.z = math.radians(rng.uniform(-4, 4))
    b.box("Cutter base", (0, 0, 0.02), (0.72, 0.24, 0.04), m["cutter_blue"], tc, bevel=0.006)
    b.box("Cutter rubber bed", (0, 0, 0.042), (0.66, 0.2, 0.004), m["rubber"], tc, bevel=0.001)
    for y in (-0.03, 0.03):
        b.cyl("Cutter rail", (0, y, 0.09), 0.009, 0.7, m["chrome"], tc, axis="X")
    for x in (-0.35, 0.35):
        b.box("Cutter rail post", (x, 0, 0.065), (0.03, 0.09, 0.05), m["cutter_blue"], tc,
              bevel=0.004)  # fmt: skip
    b.box("Cutter carriage", (0.1, 0, 0.1), (0.07, 0.1, 0.04), m["steel"], tc, bevel=0.005)
    b.cyl("Cutter handle", (0.1, 0.0, 0.18), 0.012, 0.16, m["rubber"], tc)
    names.append("tile_cutter")
    # Stack of tile cartons, back right.
    st_ = b.root("Tile cartons", (x1 - 0.2, y1 + 0.36, 0.0))
    st_.rotation_euler.z = math.radians(rng.uniform(-6, 6))
    for k in range(3):
        b.box("Tile carton", (0.005 * (k % 2), 0.0, 0.035 + 0.07 * k), (0.34, 0.34, 0.068),
              m["kraft"], st_, bevel=0.004)  # fmt: skip
        b.box("Carton strap", (0.005 * (k % 2), 0.0, 0.035 + 0.07 * k), (0.02, 0.345, 0.07),
              m["strap"], st_, bevel=0.001)  # fmt: skip
    names.append("tile_cartons")
    # Rubber mallet lying in front of the cartons.
    ml = b.root("Rubber mallet", (x1 - 0.55, y1 + 0.22, 0.0))
    ml.rotation_euler.z = math.radians(-20 + rng.uniform(-6, 6))
    b.cyl("Mallet rubber head", (0.0, 0.0, 0.04), 0.04, 0.12, m["rubber"], ml, axis="Y")
    b.cyl("Mallet handle", (0.15, 0.0, 0.03), 0.014, 0.25, m["handle_wood"], ml, axis="X")
    names.append("rubber_mallet")
    # Spirit level lying along the foot of the wall.
    lv = b.root("Spirit level", (cx - 0.35, y1 + WALL_GAP - 0.05, 0.0))
    b.box("Level aluminium body", (0, 0, 0.0125), (0.8, 0.028, 0.025), m["alu"], lv, bevel=0.002)
    for x in (-0.4, 0.4):
        b.box("Level end cap", (x, 0, 0.0125), (0.02, 0.03, 0.027), m["level_cap"], lv,
              bevel=0.003)  # fmt: skip
    for x in (-0.25, 0.0):
        b.box("Level vial window", (x, 0, 0.026), (0.05, 0.016, 0.002), m["vial"], lv, bevel=0)
    names.append("spirit_level")
    return names


def materials() -> dict:
    """Shared scene materials."""
    import render_designs as b
    import stage as st

    m = st.mats()
    m.update(
        screed=b.pbr("Concrete033", SCREED, 0.8),
        tile_cement=b.mat("Tile cement body", CEMENT, 0.85, noise=0.2),
        tile_charcoal=pigment("Tile pigment charcoal", CHARCOAL),
        marker=b.mat("Paint marker", MARKER, 0.75),
        mortar=b.mat("Grey thinset", (150, 150, 146), 0.9, noise=0.3),
        handle_wood=b.mat("Hardwood handle", (150, 104, 62), 0.5),
        level_cap=b.mat("Level end cap", (40, 40, 42), 0.6),
        vial=b.mat("Level vial", (190, 214, 120), 0.2),
        rubber=b.mat("Mallet rubber", (30, 30, 32), 0.75),
        strap=b.mat("Carton strap", (232, 232, 228), 0.5),
        cutter_blue=b.mat("Tile cutter enamel", (66, 70, 74), 0.45),
    )
    return m


# --------------------------------------------------------------------------- build
def build(rec: TaskRecord, ctx):  # noqa: ANN001, ANN201 - DesignContext -> Built (bpy-only)
    """Build the scene for one record."""
    import bpy
    import render_designs as b

    from think_gen.blender_train.blender.common import Built, phrase_map

    rng = ctx.rng("g40")
    m = materials()
    obs = tiles(rec)
    lift = lift_plan(rec)
    env = envelope(rec)
    floor_and_room(m, env)
    prop_names = props(m, env, rng)

    # Dashed target outlines, one mesh per target.
    for t in (e for e in rec.entities if e.kind == "dashed_target"):
        o = obs[t.attrs["object"]]
        s = t.track[0]
        X, Y = world_xy(s["x"], s["y"])
        pts = [(X + x, Y + y) for x, y in rotate(local_outline(o.attrs["shape"], o.attrs["size"]),
                                                  s["angle"])]  # fmt: skip
        verts, faces = [], []
        for (ax, ay), (bx, by) in dashes(pts):
            L = math.hypot(bx - ax, by - ay)
            nx, ny = -(by - ay) / L * DASH_W / 2, (bx - ax) / L * DASH_W / 2
            k = len(verts)
            verts += [(ax + nx, ay + ny, 0.0004), (ax - nx, ay - ny, 0.0004),
                      (bx - nx, by - ny, 0.0004), (bx + nx, by + ny, 0.0004)]  # fmt: skip
            faces.append((k, k + 1, k + 2, k + 3))
        b.mesh(f"Marker outline {t.id}", verts, faces, m["marker"])

    roots, identity = {}, {}
    for i, e in enumerate(obs):
        root, parts = tile(i, e, m)
        root.rotation_mode = "XYZ"
        for f, s in enumerate(e.track):
            X, Y = world_xy(s["x"], s["y"])
            root.location = (X, Y, lift[i][f])
            root.rotation_euler = (0.0, 0.0, math.radians(s["angle"]))
            root.keyframe_insert("location", frame=f + 1)
            root.keyframe_insert("rotation_euler", frame=f + 1)
        for fc in root.animation_data.action.fcurves:
            for key in fc.keyframe_points:
                key.interpolation = "CONSTANT"
        roots[e.id] = root
        identity[e.id] = parts

    # Light: dim studio HDRI for ambient, one softbox centred over the task area.
    world = bpy.data.worlds.new("Renovation ambient")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Strength"].default_value = HDRI_STRENGTH * (1 + rng.uniform(-0.1, 0.1))
    hdri = ctx.assets / "hdri" / "art_studio_2k.hdr"
    if hdri.exists():
        tex = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
        tex.image = bpy.data.images.load(str(hdri), check_existing=True)
        world.node_tree.links.new(tex.outputs["Color"], bg.inputs["Color"])
    x0, y0, x1, y1 = env
    light = bpy.data.lights.new("Work light softbox", "AREA")
    light.shape, light.size = "SQUARE", SOFTBOX_SIZE
    light.energy = SOFTBOX_W * (1 + rng.uniform(-0.08, 0.08))
    light.color = (1.0, 0.98, 0.95)
    lob = bpy.data.objects.new("Work light softbox", light)
    bpy.context.collection.objects.link(lob)
    lob.location = ((x0 + x1) / 2, (y0 + y1) / 2, SOFTBOX_H)
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV

    az = AZIMUTH + rng.uniform(-2.0, 2.0)
    pts, target = fit_points(rec)
    cam_pos, dist, target = fit_camera_low(pts, target, ELEVATION, az, LENS)
    cam = b.camera(tuple(cam_pos), tuple(target), LENS)
    cam.data.sensor_width = 36.0
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.clip_start, cam.data.clip_end = 0.02, 50.0
    bpy.context.view_layer.update()

    def anchor(i: int, e):  # noqa: ANN001, ANN202
        return lambda f: anchor_xyz(e, f, lift[i][f])

    def state_key(f: int) -> str:
        return json.dumps(
            [[e.track[f]["x"], e.track[f]["angle"], lift[i][f]] for i, e in enumerate(obs)]
        )

    ids = [e.id for e in obs]
    return Built(
        camera=cam,
        entity_objects={eid: [roots[eid]] for eid in ids},
        anchors={e.id: anchor(i, e) for i, e in enumerate(obs)},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=identity,
        audit={
            "identity_entities": ids,
            "lifted": {ids[i]: max(lf) for i, lf in enumerate(lift) if any(lf)},
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "camera": {"elevation": ELEVATION, "azimuth": round(az, 3), "lens": LENS,
                       "distance": round(float(dist), 4)},  # fmt: skip
            "metres_per_px": S,
            "props": prop_names,
        },
        state_key=state_key,
    )
