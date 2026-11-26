"""G-36 training design (new, no bench samples): a black flag wiping across candles in a studio.

Task: 3-4 stationary objects stand in a row on the right; a dark mask held on the left is
released and slides right across the frame, in front of them, until it leaves the frame
(``adapters/g36.py``). The source holds the mask for 6 frames, then moves it at a constant
38.96 canvas px per frame (2.4 frame widths per second); shapes square, triangle, pentagram,
circle, any colour.

Concept choice (plan 6.3: three candidates, physical plausibility first).

1. **Park maintenance vehicle passing garden ornaments** (the S13 seed: compact sweeper on a
   park path). Rejected: the occluder must be ~2 objects long and taller than every object,
   so at park scale it travels 4-5 m/s (15-18 km/h) and has to get there from standing in
   the source's release (0.3-0.6 s before it first covers an object), 8-15 m/s^2, which no
   service vehicle does; its cab glazing would also show the objects it is meant to hide.
2. **Carton on a belt conveyor passing a packing shelf.** Physically sound (a belt starts
   in a fraction of a second at small scale), but it is the same mechanism family and room
   type as the sibling G-11 design (gift boxes on a conveyor crossing), so the two families
   would not read as different places.
3. **Black flag on a motorised slider in a product-photography studio** (chosen). A
   "foreground wipe" is a standard product-video shot: a flag (black duvetyne stretched on
   a steel wire frame) is carried across in front of the products on a motion-control
   slider. At tabletop scale (candles 5.6-11 cm, flag 16 x 20 cm) the source speed is
   0.33 m/s and the release needs 1.3-3.3 m/s^2 for 2-10 frames, well inside what a slider
   carriage does; the flag is supported by the carriage, driven by the slider's belt and
   leaves the frame along the 1.8 m rail. The objects are hand-poured candles in the four
   outlines (sphere, cube, square pyramid, standing five-point star), wick on top, in the
   record's wax colour, on a white riser.

Sibling distinction (G-21: velvet drop curtain falling in front of glazed ceramics on a
theatre stage; G-11: gift box riding a conveyor crossing in a dispatch room): different
occluder (stretched flag on a slider vs cloth curtain / no occluder), direction (horizontal
vs vertical), objects (wax candles with wicks vs glazed vessels / paper boxes) and setting
(photo studio with a seamless sweep vs theatre / dispatch room). Separation rule: checked
against the 50 Out-of-Domain cards (``vendor_eval_r2/cards.json``); the nearest are G-136
(two-gobo stage lighting), O-11 (painting studio), G-221 / G-140 (painted canvases), O-9
(cookie photos on a bakery tablet) and O-16 (theatre lights). None uses a product studio, a
flag on a slider or candles.

Scene: a studio table with a white seamless sweep against a low backboard, a white riser
carrying the candles, the slider rail (aluminium extrusion, belt, carriage, end feet) on
the table in front of the riser with the flag on a grip stud; beyond the backboard the
studio: a softbox on a light stand, a foam-board V-flat, a C-stand, a paper-roll rack on the
wall and a cart with a closed laptop; a gaffer-tape roll and the slider controller on the
table in front. One softbox over the set, a large key softbox behind the camera for the
candles (g36-v2, below), art-studio HDRI at low strength, matte wax paints, Standard view
at ``EXPOSURE_EV``.

Candle key and identity faces (g36-v2). Bulk pilot ``bulk3`` (200 clips) passed 94.5 %:
all 11 failures were the identity check, different wax colours rendering 12-25 RGB apart
although the record puts them 27-94 apart (clip 175: 94.4 -> 14.7). Cause: the candles'
only direct light was the overhead softbox, whose centre (y 0.08) is behind the candles'
camera-facing faces (y -0.03 to -0.06), so the vertical fronts of cubes and stars got almost
no direct light while a pyramid's faces, tilted 26.6 deg up, faced it. Measured on the
pilot's audit frames (31 candles), rendered / record colour was 0.97 for pyramids, 0.82
spheres, 0.77 stars, 0.72 cubes (a 2x scene-linear spread), so a bright cube next to a
darker pyramid rendered nearly the same colour; a Lambertian model of the set fitted to
those 31 medians (mean error 5 RGB) reproduces the failures. Fix, the G-21 v2 pattern:

- *Light.* The candles no longer receive the overhead softbox or the wall wash (light
  linking; they still cast their shadows on the riser). Their direct light is one square
  softbox (``KEY_SIZE``) ``KEY_DIST`` from the row, ``KEY_ELEV_DEG`` above the camera axis,
  over and behind the camera, out of the frame. The key is diffuse only (``visible_glossy``
  off): from above the camera it sits near the mirror direction of a pyramid's front, and
  its sheen lifted dark pyramid channels by up to 19 RGB in the model. Only candle parts
  block the key (shadow linking): from over the camera the flag's shadow would land almost
  entirely behind the flag in the image, and without the link the box's soft fringe would
  darken a candle before the flag covers it (and, on the last frame, the rightmost candle
  from the flag parked past the frame edge), a cue the record does not have (G-21: the
  occluder never changes how the props look).
- *No riser bounce.* Probe ``g36-probe4`` (key at 45 deg, 16 clips, 15 pass) showed the
  next term: identity gain fell 0.025 (scene-linear) per cm of candle size, because the
  white riser top, lit hard by the overhead box, bounced light onto the candle fronts and a
  small candle's front has more riser in front of it and sits lower (fitted riser share
  0.10-0.42 of the light; stars, whose fronts sit furthest back, 0.09 above the rest). The
  riser is therefore invisible to diffuse rays (``visible_diffuse`` off: camera, shadows
  and its own shading unchanged; nothing receives its bounce), and the key comes down to
  20 deg, because that bounce had been what offset the 45 deg key's 1.3x bias toward the
  pyramid's 26.6 deg faces. Probe ``g36-probe5`` (same 16 clips) confirmed it: the size term
  vanished (0.000 per cm), the gain spread fell from sd 0.056 to 0.032, and every pair 30+
  RGB apart in the record rendered 30.3+ apart (probe4: 27.1). What was left was distance:
  cube and sphere fronts stand 3-4 cm nearer a key 1.3 m away than a star's front, 5 %
  more light. The key is now 2.6 m away at twice the size (same angular size and softness,
  half that gap) and bright enough that an identity face renders at about the record
  colour, so pairs just over 25 RGB apart in the record do not drop under the bound.
  ``g36-probe6`` (16 clips, 15 shared with probe4/5): 16/16, linear identity gain
  0.95-0.99 by shape with no size term, every pair 30+ RGB apart in the record rendered
  32.4+ apart (rendered / record 0.87-1.0, median 0.97); pairs 27-29 apart rendered
  26-27.
- *Identity face.* Identity is read on one orientation: a same-wax skin ``SKIN_OFFSET`` in
  front of every face whose normal is within ``IDENTITY_CONE_DEG`` of ``IDENTITY_ELEV_DEG``
  above the camera axis (the fronts of cube, pyramid and star, the sphere's front cap), not
  on tops and sides that see other light. It does not show as a separate part. Its wax has
  no subsurface lobe (an open sheet cannot hold a random walk; the body's 2-4 mm radius
  makes the two look alike).

The record, timing, flag track, candle layout and occlusion geometry are unchanged; G1
does not read the design.

Geometry. The camera is level (no pitch) with a vertical lens shift, so vertical edges
stay vertical and a world point's image column depends only on its x and depth: canvas
column ``u`` of a point at depth ``d`` (from the camera) is ``512 + K x / d``. Each candle is
calibrated (scale and x solved on its own vertices, :func:`calibrate`) so that its
silhouette spans exactly the record's columns of its shape; the flag's left and right edges
follow the record's mask columns mapped onto the flag plane. Occlusion therefore depends on
the same column comparison as the record, and the build re-derives every candle's clear /
partial / hidden state from the natural geometry and refuses the clip on any mismatch with
an unambiguous record state (G-21 pattern). Vertical: the flag spans image rows above the
tallest wick and below the candle bases (asserted per clip).

Deviations from the source (each forced by physics or recorded): candles stand on the riser
(bases level) instead of being centred on one row, so a smaller candle sits lower than its
abstract shape (rows are not task state here; columns are). The flag cannot start at full
speed: it holds until ``h`` and accelerates uniformly for ``T = 2 (5 - h)`` frames, which
puts it exactly on the record's track from frame ``h + T`` on; ``h = max(0, 10 - c)`` where
``c`` is the record's first unambiguous contact frame (7-10 over all 10,000 clips), so it is
on the record's track before it first touches a candle. Overlapping source neighbours (181
clips, up to 10 px) have their touching sides narrowed by at most ``AMBIGUOUS_PX`` (the
record's own ambiguity margin, so no unambiguous state changes); a pair still overlapping
after that (overlap above 9.4 px: 1 clip in 10,000) is refused.
"""

from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path
from types import ModuleType

from think_gen.blender_train.record import TaskRecord


def _load_adapter() -> ModuleType:
    """``adapters/g36.py`` by path (the ``adapters`` package imports pyarrow, which Blender's
    Python does not have)."""
    name = "think_gen.blender_train.adapters.g36"
    if name in sys.modules:
        return sys.modules[name]
    path = Path(__file__).resolve().parents[2] / "adapters" / "g36.py"
    spec = importlib.util.spec_from_file_location("think_gen_blender_train_g36_adapter", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rec_g36 = _load_adapter()
FAMILY = "G-36"
VERSION = "g36-v2"

RES = 1024
SENSOR = 36.0
LENS = 64.0
CAM_Y, CAM_Z = -1.1, 0.20  # camera at x = 0, looking along +y, level
Z_MID = 0.10  # height on the candle plane that lands on the image's centre row
K = LENS / SENSOR * RES  # canvas px per unit of x / depth
Z_RISE = 0.05  # riser top
RISER = (-0.12, 0.34, -0.10, 0.09)  # x0, x1, y0, y1
Y_FLAG = -0.135  # flag cloth plane
FLAG_Z = (0.045, 0.25)  # flag bottom and top
CLOTH_T = 0.004
ROD_R = 0.0035
CARRIAGE_TOP = 0.034
RAIL = (-0.95, 0.95)
WICK_H = 0.011
FLAME_H = 0.024  # lit candles: flame above the wick tip
CLEAR_PX = 0.6  # silhouettes of neighbours at least this far apart (canvas px)
EXPOSURE_EV = -1.0
HDRI_STRENGTH = 0.15
SOFTBOX_W, SOFTBOX_SIZE = 26.0, 0.6
SOFTBOX_AT = (0.1, 0.08, 0.85)
BACK_WASH_W = 120.0
WAX_SPECULAR = 0.2
# The candles' only direct light (g36-v2, module docstring): a square softbox KEY_DIST from
# KEY_AIM (the row's middle), KEY_ELEV_DEG above the camera axis (centre y -2.44, z 0.99:
# wholly behind the camera). Energy: an identity face renders at about the record colour
# under EXPOSURE_EV (g36-probe5: 0.75-0.80 scene-linear at 0.9 m / 1.3 m / 26 W, scaled).
KEY_AIM = (0.12, 0.0, 0.10)
KEY_ELEV_DEG = 20.0
KEY_DIST = 2.6
KEY_SIZE = 1.8
KEY_W = 136.0
IDENTITY_ELEV_DEG = 12.0  # between a vertical front (0 deg) and a pyramid face (26.6 deg)
IDENTITY_CONE_DEG = 25.0
SKIN_OFFSET = 0.0002  # m (0.33 px at the candles at 1024 px)
PROMPT_RULES = [
    ("stationary objects arranged horizontally on the right side of the frame",
     "stationary candles standing in a row on a riser on the right side of a product-photo "
     "table"),
    ("with a dark rectangular mask initially positioned on the left side",
     "with a black flag on a motorised slider initially positioned on the left side"),
    ("The mask is released", "The flag is released"),
    ("passing in front of the objects", "passing in front of the candles"),
]  # fmt: skip


# ----------------------------------------------------------------------------- camera
def shift_y() -> float:
    """Blender lens shift that puts height ``Z_MID`` on the candle plane at the centre row."""
    return LENS / SENSOR * (Z_MID - CAM_Z) / (0.0 - CAM_Y)


def project(p) -> tuple[float, float]:
    """World point -> canvas pixel (x right, y down) of the level, shifted camera."""
    d = p[1] - CAM_Y
    u = RES / 2 + K * p[0] / d
    v = RES / 2 - RES * (LENS / SENSOR * (p[2] - CAM_Z) / d - shift_y())
    return u, v


def x_at(u: float, y: float) -> float:
    """World x on depth plane ``y`` that projects to canvas column ``u``."""
    return (u - RES / 2) * (y - CAM_Y) / K


def key_location() -> tuple[float, float, float]:
    """Candle key centre: ``KEY_DIST`` from ``KEY_AIM``, ``KEY_ELEV_DEG`` up, toward the camera."""
    e = math.radians(KEY_ELEV_DEG)
    ax, ay, az = KEY_AIM
    return ax, ay - KEY_DIST * math.cos(e), az + KEY_DIST * math.sin(e)


def identity_direction() -> tuple[float, float, float]:
    """World direction the identity faces turn toward: the camera axis, ``IDENTITY_ELEV_DEG`` up."""
    e = math.radians(IDENTITY_ELEV_DEG)
    return 0.0, -math.cos(e), math.sin(e)


# ------------------------------------------------------------------------------ candles
def candle_mesh(kind: str, n: int = 48) -> tuple[list, list, list]:
    """Unit candle (front width 1) at the origin, base on z = 0.

    Returns (verts, faces, front_outline) where ``front_outline`` is the silhouette polygon
    in the x-z plane used to place anchors.
    """
    verts: list = []
    faces: list = []
    if kind == "circle":  # sphere candle with a small flat base
        r = 0.5
        zc = r * 0.94
        rings = 16
        bottom = math.acos(-0.94)  # polar angle (from +z) where z = 0
        for i in range(rings + 1):
            th = bottom * i / rings
            for j in range(n):
                ph = 2 * math.pi * j / n
                verts.append((r * math.sin(th) * math.cos(ph), r * math.sin(th) * math.sin(ph),
                              zc + r * math.cos(th)))  # fmt: skip
        top = len(verts)
        verts.append((0.0, 0.0, zc + r))
        for i in range(rings):
            for j in range(n):
                a, b2 = i * n + j, i * n + (j + 1) % n
                faces.append((a, b2, b2 + n, a + n))
        # ring 0 is the top pole ring (th = 0): collapse into the pole vertex
        faces = [f for f in faces if f[0] >= n] + [(top, (j + 1) % n + n, j + n) for j in range(n)]
        base = len(verts)
        verts.append((0.0, 0.0, 0.0))
        last = rings * n
        faces += [(base, last + j, last + (j + 1) % n) for j in range(n)]
        ts = [2 * math.pi * k / 64 for k in range(64)]
        outline = [(r * math.cos(t), zc + r * math.sin(t)) for t in ts if zc + r * math.sin(t) >= 0]
        return verts, faces, outline
    if kind == "square":  # cube candle
        h = 0.5
        verts = [(x, y, z) for z in (0.0, 1.0) for y in (-h, h) for x in (-h, h)]
        faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        return verts, faces, [(-h, 0.0), (h, 0.0), (h, 1.0), (-h, 1.0)]
    if kind == "triangle":  # square pyramid, base 1 x 1, height 1
        verts = [
            (-0.5, -0.5, 0.0),
            (0.5, -0.5, 0.0),
            (0.5, 0.5, 0.0),
            (-0.5, 0.5, 0.0),
            (0, 0, 1.0),
        ]
        faces = [(0, 3, 2, 1), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]
        return verts, faces, [(-0.5, 0.0), (0.5, 0.0), (0.0, 1.0)]
    if kind == "pentagram":  # standing star, outer radius 0.5, on its two lower points
        r = 0.5
        zc = r * math.cos(math.radians(36))
        pts = []
        for k in range(10):
            rad = r if k % 2 == 0 else r * rec_g36.STAR_INNER
            a = math.radians(90 - 36 * k)
            pts.append((rad * math.cos(a), zc + rad * math.sin(a)))
        t = 0.32 * r
        m = len(pts)
        verts = [(x, -t / 2, z) for x, z in pts] + [(x, t / 2, z) for x, z in pts]
        verts += [(0.0, -t / 2, zc), (0.0, t / 2, zc)]
        faces = [(i, (i + 1) % m, m + (i + 1) % m, m + i) for i in range(m)]
        faces += [(2 * m, (i + 1) % m, i) for i in range(m)]
        faces += [(2 * m + 1, m + i, m + (i + 1) % m) for i in range(m)]
        return verts, faces, pts
    raise ValueError(kind)


def placed(verts: list, scale: float, x: float, y: float) -> list:
    """Unit-candle vertices scaled and moved to (x, y) on the riser top."""
    return [(x + scale * a, y + scale * b, Z_RISE + scale * c) for a, b, c in verts]


def calibrate(kind: str, target: tuple[float, float], y: float) -> tuple[float, float]:
    """(scale, x) so the candle's projected silhouette spans canvas columns ``target``."""
    verts, _, _ = candle_mesh(kind)
    c0, c1 = target
    scale = (c1 - c0) / K * (y - CAM_Y)
    x = x_at((c0 + c1) / 2, y)
    for _ in range(12):
        us = [project(p)[0] for p in placed(verts, scale, x, y)]
        u0, u1 = min(us), max(us)
        if abs(u0 - c0) < 0.02 and abs(u1 - c1) < 0.02:
            break
        scale *= (c1 - c0) / (u1 - u0)
        x += x_at((c0 + c1) / 2, y) - x_at((u0 + u1) / 2, y)
    us = [project(p)[0] for p in placed(verts, scale, x, y)]
    if abs(min(us) - c0) > 0.3 or abs(max(us) - c1) > 0.3:
        raise RuntimeError(f"{kind} calibration columns {min(us):.2f}/{max(us):.2f} != {target}")
    return scale, x


def target_columns(rec: TaskRecord) -> dict[str, tuple[float, float]]:
    """Record columns per object, neighbours narrowed on touching sides (<= AMBIGUOUS_PX)."""
    objs = [e for e in rec.entities if e.kind == "object"]
    cols = {e.id: list(rec_g36.object_cols(e)) for e in objs}
    m = rec_g36.AMBIGUOUS_PX
    for a, b in zip(objs, objs[1:]):
        need = cols[a.id][1] - cols[b.id][0] + CLEAR_PX
        if need > 0:
            cut = need / 2
            if cut > m:
                raise RuntimeError(f"{a.id}/{b.id} overlap {need - CLEAR_PX:.1f} px > 2 x {m}")
            cols[a.id][1] -= cut
            cols[b.id][0] += cut
    return {k: (v[0], v[1]) for k, v in cols.items()}


def layout(rec: TaskRecord) -> dict[str, dict]:
    """Per object: kind, calibrated (scale, x), depth y, columns, image rows of base / top."""
    out = {}
    for eid, cols in target_columns(rec).items():
        e = rec.entity(eid)
        kind = e.attrs["shape"]
        y = 0.0
        scale, x = calibrate(kind, cols, y)
        verts, _, outline = candle_mesh(kind)
        pts = placed(verts, scale, x, y)
        vs = [project(p)[1] for p in pts]
        top = Z_RISE + scale * max(v[2] for v in verts) + WICK_H + FLAME_H
        out[eid] = {
            "kind": kind, "scale": scale, "x": x, "y": y, "cols": cols,
            "rows": (min(min(vs), project((x, y, top))[1]), max(vs)),
            "outline": outline,
        }  # fmt: skip
    return out


def flag_columns(left: float) -> tuple[float, float]:
    """World x of the flag's left and right edges for a record mask left column."""
    return x_at(left, Y_FLAG), x_at(left + rec_g36.MASK_W, Y_FLAG)


def flag_rows() -> tuple[float, float]:
    """Canvas rows of the flag cloth's top and bottom edges, the inner (binding) ones.

    Both edges are taken at the back of the cloth: below the camera a farther point images
    higher, above it lower, so the back edges bound the band the flag surely covers.
    """
    y = Y_FLAG + CLOTH_T / 2
    return project((0.0, y, FLAG_Z[1] - ROD_R))[1], project((0.0, y, FLAG_Z[0] + ROD_R))[1]


def ease(rec: TaskRecord) -> tuple[int, int]:
    """(h, T): hold until ``h``, accelerate uniformly for ``T`` frames, then on the record."""
    c = rec.scene["first_contact"]
    h = max(0, 10 - c)
    return h, 2 * (rec_g36.HOLD - h)


def flag_left(rec: TaskRecord, f: int) -> float:
    """Canvas left column of the flag on frame ``f`` (the record's, eased at the release)."""
    h, t = ease(rec)
    x0, v = rec_g36.MASK_X0, rec_g36.SPEED
    if f <= h:
        return x0
    if f < h + t:
        return x0 + v / (2 * t) * (f - h) ** 2
    return rec_g36.mask_left(f)


def natural_states(rec: TaskRecord, lay: dict) -> dict[str, list[str]]:
    """clear / partial / hidden of every candle on every frame, from the natural geometry."""
    out = {}
    top, bottom = flag_rows()
    for eid, p in lay.items():
        if p["rows"][0] < top or p["rows"][1] > bottom:
            raise RuntimeError(f"{eid} rows {p['rows']} not inside the flag rows {top, bottom}")
        states = []
        for f in range(rec.frames):
            left = flag_left(rec, f)
            states.append(rec_g36.coverage(p["cols"][0], p["cols"][1], left, left + rec_g36.MASK_W))
        out[eid] = states
    return out


def check_states(rec: TaskRecord, lay: dict) -> list[str]:
    """Frames where a candle's natural state differs from an unambiguous record state."""
    want = rec_g36.occlusion_table(rec)
    got = natural_states(rec, lay)
    return [
        f"{eid} frame {f}: natural {g}, record {w}"
        for eid in lay
        for f, (g, w) in enumerate(zip(got[eid], want[eid]))
        if w != "ambiguous" and g != w
    ]


def anchor_point(p: dict, run: tuple[float, float] | None) -> tuple[float, float, float]:
    """A point on the candle's front silhouette inside canvas columns ``run`` (or anywhere).

    Grid samples inside the unit outline (the body's cross-section through its centre plane,
    so every sample is inside the body and projects inside its silhouette) are mapped to
    world; the sample nearest the run's centre column (then mid-height) is returned.
    """
    outline = p["outline"]
    xs = [q[0] for q in outline]
    zs = [q[1] for q in outline]
    yf = p["y"]  # the outline is the body's cross-section through its centre plane
    best, key = None, None
    zmid = (min(zs) + max(zs)) / 2
    for i in range(41):
        for j in range(41):
            a = min(xs) + (max(xs) - min(xs)) * i / 40
            c = min(zs) + (max(zs) - min(zs)) * j / 40
            if not _inside(a, c, outline):
                continue
            w = (p["x"] + p["scale"] * a, yf, Z_RISE + p["scale"] * c)
            u = project(w)[0]
            if run is not None and not run[0] + 2 <= u <= run[1] - 2:
                continue
            centre = (run[0] + run[1]) / 2 if run is not None else (p["cols"][0] + p["cols"][1]) / 2
            k = (abs(u - centre), abs(c - zmid))
            if key is None or k < key:
                best, key = w, k
    if best is None:
        raise RuntimeError(f"no anchor sample in run {run}")
    return best


def _inside(x: float, z: float, poly: list) -> bool:
    inside = False
    n = len(poly)
    for i in range(n):
        x1, z1 = poly[i]
        x2, z2 = poly[(i + 1) % n]
        if (z1 > z) != (z2 > z) and x < x1 + (z - z1) * (x2 - x1) / (z2 - z1):
            inside = not inside
    return inside


def visible_run(p: dict, left: float) -> tuple[float, float] | None:
    """Wider visible column run of a candle beside the flag (None when fully hidden)."""
    c0, c1 = p["cols"]
    runs = [(c0, min(c1, left)), (max(c0, left + rec_g36.MASK_W), c1)]
    runs = [r for r in runs if r[1] - r[0] > 0]
    return max(runs, key=lambda r: r[1] - r[0]) if runs else None


# ------------------------------------------------------------------------------- Blender
def _wax(rgb, subsurface: bool = True):
    """Candle wax of one record colour; ``subsurface=False`` for the identity skin."""
    import render_designs as b

    c = tuple(int(v) for v in rgb)
    m = b.mat(f"Candle wax {c}" if subsurface else f"Candle wax face {c}", c, 0.5)
    bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Specular IOR Level"].default_value = WAX_SPECULAR
    bs.inputs["Subsurface Weight"].default_value = 0.08 if subsurface else 0.0
    bs.inputs["Subsurface Radius"].default_value = (0.004, 0.003, 0.002)
    return m


def _identity_skin(name: str, body, material):
    """Same-wax skin over the faces of ``body`` that face the identity direction.

    Built in world space from the evaluated mesh (bevel applied), every vertex pushed
    ``SKIN_OFFSET`` out along its normal so the skin sits just in front of the body (the
    G-21 construction).
    """
    import bpy
    from mathutils import Vector

    d = Vector(identity_direction())
    cos_min = math.cos(math.radians(IDENTITY_CONE_DEG))
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg)
    me = ev.to_mesh()
    mw = ev.matrix_world.copy()
    nm = mw.to_3x3().inverted().transposed()
    verts, faces, smooth, index = [], [], [], {}
    for poly in me.polygons:
        if (nm @ poly.normal).normalized().dot(d) < cos_min:
            continue
        face = []
        for vi in poly.vertices:
            if vi not in index:
                v = me.vertices[vi]
                n = (nm @ v.normal).normalized()
                index[vi] = len(verts)
                verts.append(tuple(mw @ v.co + n * SKIN_OFFSET))
            face.append(index[vi])
        faces.append(face)
        smooth.append(poly.use_smooth)
    ev.to_mesh_clear()
    if not faces:
        raise RuntimeError(f"{name}: no face within {IDENTITY_CONE_DEG} deg of the camera axis")
    skin = bpy.data.meshes.new(name)
    skin.from_pydata(verts, [], faces)
    skin.update()
    for poly, s in zip(skin.polygons, smooth):
        poly.use_smooth = s
    skin.materials.append(material)
    ob = bpy.data.objects.new(name, skin)
    bpy.context.collection.objects.link(ob)
    return ob


def _candle(eid: str, p: dict, rgb, m: dict):
    """One candle: wax body, wick, and a construction detail per shape. Returns (root, body)."""
    import bmesh
    import render_designs as b

    root = b.root(f"Candle {eid}", (p["x"], p["y"], Z_RISE))
    verts, faces, _ = candle_mesh(p["kind"])
    s = p["scale"]
    body = b.mesh(f"Candle wax body {eid}", [(a * s, c * s, d * s) for a, c, d in verts], faces,
                  _wax(rgb), root)  # fmt: skip
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(body.data)
    bm.free()
    if p["kind"] == "circle":
        for poly in body.data.polygons:
            poly.use_smooth = True
    else:
        bev = body.modifiers.new("Moulded edges", "BEVEL")
        bev.width, bev.segments, bev.limit_method = 0.0012, 2, "ANGLE"
    wick = b.mat("Cotton wick", (24, 21, 19), 0.85)
    if p["kind"] == "circle":
        top = (0.0, 0.0, s * (0.5 * 0.94 + 0.5))
    elif p["kind"] in ("square", "triangle"):
        top = (0.0, 0.0, s)
    else:
        top = (0.0, 0.0, s * (0.5 * math.cos(math.radians(36)) + 0.5))
    wx, wy, wz = top
    wick_pts = [(wx, wy, wz - 0.004), (wx, wy, wz + 0.007), (wx + 0.0018, wy, wz + WICK_H)]
    b.tube("Candle wick", wick_pts, 0.0011, wick, root)
    # Lit: a teardrop flame with a blue root above the wick (emission, part of the candle).
    flame = b.mat("Candle flame", (255, 190, 90), 0.5, emission=14)
    core = b.mat("Flame root", (120, 150, 255), 0.5, emission=4)
    b.sphere("Candle flame", (wx + 0.0018, wy, wz + WICK_H + 0.4 * FLAME_H), FLAME_H * 0.22,
             flame, root, scale=(1.0, 1.0, 2.6))  # fmt: skip
    b.sphere("Candle flame root", (wx + 0.0018, wy, wz + WICK_H + 0.003), 0.0022, core, root,
             scale=(1.0, 1.0, 1.4))  # fmt: skip
    # Named per colour: ``b.mat`` caches by name, so one name gave every pool the first
    # candle's colour (g36-v1).
    pc = tuple(max(0, int(v * 0.72)) for v in rgb)
    pool = b.mat(f"Melted wax pool {pc}", pc, 0.12)
    if p["kind"] in ("circle", "square"):  # a glossy melt pool round the wick
        b.cyl("Candle melt pool", (wx, wy, wz - 0.0006), 0.17 * s, 0.0014, pool, root, vertices=24)
    return root, body


def _studio(m: dict, rng) -> list[str]:
    """Table, sweep, riser, slider rail, and the studio beyond the backboard."""
    import render_designs as b
    import v2_assets as a

    names = []
    white = a.surface("Seamless paper white", (236, 236, 232), 0.9, 60, 0.02)
    table_top = a.surface("Studio table laminate", (66, 68, 72), 0.6, 40, 0.02)
    b.box("Studio table top", (0.0, -0.08, -0.02), (1.6, 1.1, 0.04), table_top, bevel=0.004)
    steel = b.mat("Table frame black", (40, 42, 44), 0.5, 0.4)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box("Studio table leg", (sx * 0.74, -0.08 + sy * 0.48, -0.42), (0.04, 0.04, 0.76),
                  steel, bevel=0.003)  # fmt: skip
    # Seamless sweep: flat sheet, curve, backboard.
    b.box("Seamless sweep floor", (0.0, 0.02, 0.0005), (1.1, 0.7, 0.001), white, bevel=0)
    rad, cy = 0.12, 0.37
    for k in range(8):
        t0 = math.pi / 2 * k / 8
        t1 = math.pi / 2 * (k + 1) / 8
        ya, za = cy + rad * math.sin(t0), rad - rad * math.cos(t0)
        yb, zb = cy + rad * math.sin(t1), rad - rad * math.cos(t1)
        seg = b.box("Seamless sweep curve", (0.0, (ya + yb) / 2, (za + zb) / 2),
                    (1.1, math.hypot(yb - ya, zb - za) + 0.002, 0.001), white, bevel=0)  # fmt: skip
        seg.rotation_euler.x = math.atan2(zb - za, yb - ya)
    b.box("Seamless sweep backboard", (0.0, cy + rad + 0.001, 0.12 + 0.07), (1.1, 0.002, 0.14),
          white, bevel=0)  # fmt: skip
    b.box("Sweep support board", (0.0, cy + rad + 0.02, 0.135), (1.12, 0.03, 0.27),
          b.mat("Backboard ply", (180, 150, 110), 0.7), bevel=0.003)  # fmt: skip
    # Riser.
    x0, x1, y0, y1 = RISER
    riser = b.box("Product riser", ((x0 + x1) / 2, (y0 + y1) / 2, Z_RISE / 2),
                  (x1 - x0, y1 - y0, Z_RISE), b.mat("White riser", (232, 232, 228), 0.6),
                  bevel=0.003)  # fmt: skip
    riser.visible_diffuse = False  # no bounce onto the candle fronts (module docstring)
    names.append("riser")
    # Slider rail on the table in front of the riser.
    alu = b.mat("Slider aluminium", (168, 172, 176), 0.35, 0.8)
    blk = b.mat("Slider black", (30, 30, 32), 0.6)
    r0, r1 = RAIL
    b.box("Slider rail", ((r0 + r1) / 2, Y_FLAG, 0.011), (r1 - r0, 0.045, 0.022), alu, bevel=0.002)
    b.box(
        "Slider rail slot", ((r0 + r1) / 2, Y_FLAG, 0.0222), (r1 - r0, 0.012, 0.001), blk, bevel=0
    )
    b.box("Slider belt", ((r0 + r1) / 2, Y_FLAG - 0.0235, 0.012), (r1 - r0, 0.002, 0.008), blk,
          bevel=0)  # fmt: skip
    for x in (r0 + 0.02, r1 - 0.02):
        b.box("Slider end cap", (x, Y_FLAG, 0.016), (0.04, 0.06, 0.032), blk, bevel=0.004)
    b.box("Slider motor", (r1 - 0.07, Y_FLAG - 0.045, 0.025), (0.06, 0.05, 0.05), blk, bevel=0.005)
    names.append("slider_rail")
    # Front of the table: gaffer tape and the slider controller.
    tape = b.root("Gaffer tape roll", (-0.22, -0.30, 0.0))
    b.cyl("Gaffer tape", (0, 0, 0.012), 0.048, 0.024, b.mat("Gaffer tape cloth", (40, 40, 42), 0.8),
          tape)  # fmt: skip
    b.cyl("Gaffer tape core", (0, 0, 0.0125), 0.035, 0.0255, m["kraft"], tape)
    ctl = b.root("Slider controller", (0.2, -0.31, 0.0))
    ctl.rotation_euler.z = math.radians(-8 + rng.uniform(-5, 5))
    b.box("Controller case", (0, 0, 0.012), (0.09, 0.06, 0.024), blk, ctl, bevel=0.005)
    b.cyl("Controller knob", (0.02, 0, 0.028), 0.01, 0.01, alu, ctl)
    b.box("Controller screen", (-0.018, 0, 0.0245), (0.035, 0.03, 0.001),
          b.mat("Controller LCD", (40, 70, 66), 0.2, emission=0.4), ctl, bevel=0)  # fmt: skip
    b.tube("Controller cable", [(0.2, -0.28, 0.004), (0.4, -0.24, 0.004), (0.62, -0.2, 0.004),
                                (r1 - 0.07, Y_FLAG - 0.07, 0.01)], 0.003, blk)  # fmt: skip
    names += ["gaffer_tape", "slider_controller"]
    # Studio beyond: floor, wall, paper rack, softbox, V-flat, C-stand, cart.
    b.box("Studio floor", (0, 2.0, -0.8), (8, 8, 0.02), b.pbr("Concrete033", (130, 128, 122), 1.0),
          bevel=0)  # fmt: skip
    wall = a.surface("Studio wall grey", (176, 178, 180), 0.9, 30, 0.03)
    b.box("Studio wall", (0, 3.6, 0.8), (8, 0.1, 3.4), wall, bevel=0)
    for i, (x, col) in enumerate(((-0.9, (238, 238, 234)), (-0.55, (70, 72, 76)),
                                  (-0.2, (150, 152, 156)), (0.15, (30, 30, 32)))):  # fmt: skip
        b.cyl("Backdrop paper roll", (x + 0.15, 3.45, 0.72), 0.06, 1.0 if i % 2 else 0.9,
              b.mat(f"Backdrop paper {i}", col, 0.85), axis="Y")  # fmt: skip
    for x in (-1.05, 0.45):
        b.box("Paper rack bracket", (x, 3.5, 0.72), (0.03, 0.12, 0.2), blk, bevel=0.003)
    # Softbox on a light stand (back right).
    sb = b.root("Background softbox", (0.95, 2.3, 0.0))
    sb.rotation_euler.z = math.radians(-25)
    for k in range(3):
        a3 = 2 * math.pi * k / 3
        b.tube("Light stand leg", [(0, 0, -0.1), (0.35 * math.cos(a3), 0.35 * math.sin(a3), -0.8)],
               0.008, blk, sb)  # fmt: skip
    b.cyl("Light stand column", (0, 0, 0.1), 0.012, 0.95, blk, sb)
    b.box("Softbox body", (0, 0.06, 0.55), (0.6, 0.25, 0.45), blk, sb, bevel=0.02)
    b.box("Softbox diffuser", (0, -0.075, 0.55), (0.56, 0.004, 0.41),
          b.mat("Softbox diffuser", (245, 244, 240), 0.9, emission=2.5), sb, bevel=0)  # fmt: skip
    # Foam-board V-flat (back left).
    foam = b.mat("Foam board", (240, 240, 236), 0.85)
    for k, ang in enumerate((25, -45)):
        pnl = b.box(
            "V-flat panel", (-1.05 + 0.32 * k, 2.6, 0.1), (0.6, 0.02, 1.8), foam, bevel=0.004
        )
        pnl.rotation_euler.z = math.radians(ang)
    # C-stand (back centre-left).
    cs = b.root("C-stand", (-0.45, 2.1, 0.0))
    for k in range(3):
        a3 = 2 * math.pi * k / 3 + 0.4
        foot = (0.3 * math.cos(a3), 0.3 * math.sin(a3), -0.8)
        b.tube("C-stand leg", [(0, 0, -0.65), foot], 0.007, m["steel"], cs)
    b.cyl("C-stand column", (0, 0, -0.05), 0.011, 1.5, m["steel"], cs)
    b.tube("C-stand arm", [(0, 0, 0.5), (0.5, -0.15, 0.52)], 0.008, m["steel"], cs)
    b.sphere("Grip head knob", (0, 0, 0.5), 0.025, blk, cs)
    b.box("C-stand spare flag", (0.5, -0.15, 0.4), (0.3, 0.01, 0.22), b.mat("Spare flag cloth",
          (20, 20, 22), 0.95), cs, bevel=0.002)  # fmt: skip
    # Cart with a closed laptop (back right of centre).
    ct = b.root("Tether cart", (0.35, 2.6, 0.0))
    b.box("Cart shelf", (0, 0, 0.45), (0.55, 0.4, 0.02), blk, ct, bevel=0.004)
    b.box("Cart lower shelf", (0, 0, -0.5), (0.55, 0.4, 0.02), blk, ct, bevel=0.004)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.cyl("Cart post", (sx * 0.25, sy * 0.18, -0.17), 0.01, 1.25, m["steel"], ct)
    b.box("Closed laptop", (0, 0, 0.475), (0.32, 0.22, 0.02), b.mat("Laptop grey", (120, 122, 126),
          0.4, 0.5), ct, bevel=0.006)  # fmt: skip
    names += ["softbox", "v_flat", "c_stand", "paper_rack", "tether_cart"]
    return names


def _flag(m: dict) -> tuple:
    """Flag assembly at x = 0 (its centre): cloth, wire frame, grip stud, carriage."""
    import render_designs as b

    root = b.root("Flag on slider carriage")
    zb, zt = FLAG_Z
    w = rec_g36.MASK_W * (Y_FLAG - CAM_Y) / K
    h = zt - zb
    cloth = b.mat("Black duvetyne", (14, 14, 15), 0.95)
    b.box("Flag duvetyne", (0.0, Y_FLAG, (zb + zt) / 2), (w - 2 * ROD_R, CLOTH_T, h - 2 * ROD_R),
          cloth, root, bevel=0)  # fmt: skip
    rod = b.mat("Flag wire frame", (150, 154, 158), 0.35, 0.85)
    y = Y_FLAG
    xa, xb, za, zc = -w / 2 + ROD_R, w / 2 - ROD_R, zb + ROD_R, zt - ROD_R
    corners = [(xa, za), (xb, za), (xb, zc), (xa, zc)]
    b.tube("Flag wire frame", [(x, y, z) for x, z in corners + corners[:1]], ROD_R, rod, root)
    b.cyl("Flag stud", (0.0, y, (CARRIAGE_TOP + zb) / 2 + 0.002), 0.004, zb - CARRIAGE_TOP + 0.004,
          m["steel"], root)  # fmt: skip
    blk = b.mat("Carriage black", (34, 34, 36), 0.5)
    b.box("Slider carriage", (0.0, y, 0.028), (0.09, 0.07, 0.012), b.mat("Carriage plate",
          (150, 154, 158), 0.35, 0.8), root, bevel=0.002)  # fmt: skip
    b.box("Grip head", (0.0, y, CARRIAGE_TOP + 0.002), (0.03, 0.03, 0.01), blk, root, bevel=0.003)
    b.cyl("Grip knob", (0.0, y - 0.022, CARRIAGE_TOP), 0.008, 0.012, blk, root, axis="Y")
    return root, w


def build(rec: TaskRecord, ctx):  # noqa: C901 - one scene, built in order
    """Build the scene for one record."""
    import bpy
    import render_designs as b
    import stage as st
    from mathutils import Vector

    from think_gen.blender_train.blender.common import Built, phrase_map

    rng = ctx.rng("g36")
    m = st.mats()
    lay = layout(rec)
    bad = check_states(rec, lay)
    if bad:
        raise RuntimeError(
            f"candle occlusion differs from the record: {bad[:6]} ({len(bad)} in all)"
        )
    x0, x1 = RISER[0], RISER[1]
    for eid, p in lay.items():
        half = 0.5 * p["scale"]
        if p["x"] - half < x0 + 0.005 or p["x"] + half > x1 - 0.005:
            raise RuntimeError(f"{eid} at x {p['x']:.3f} is off the riser")

    prop_names = _studio(m, rng)
    candles, bodies = {}, {}
    for eid, p in lay.items():
        candles[eid], bodies[eid] = _candle(eid, p, rec.entity(eid).color, m)
    bpy.context.view_layer.update()
    skins = {
        eid: _identity_skin(f"Candle {eid} camera-facing wax", bd,
                            _wax(rec.entity(eid).color, subsurface=False))
        for eid, bd in bodies.items()
    }  # fmt: skip
    flag, flag_w = _flag(m)
    for f in range(rec.frames):
        a, _ = flag_columns(flag_left(rec, f))
        flag.location = (a + flag_w / 2, 0.0, 0.0)
        flag.keyframe_insert("location", frame=f + 1)
    for fc in flag.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation = "CONSTANT"

    world = bpy.data.worlds.new("Studio ambient")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Strength"].default_value = HDRI_STRENGTH * (1 + rng.uniform(-0.1, 0.1))
    hdri = Path(ctx.assets) / "hdri" / "art_studio_2k.hdr"
    if hdri.exists():
        env = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri), check_existing=True)
        world.node_tree.links.new(env.outputs["Color"], bg.inputs["Color"])
    light = bpy.data.lights.new("Overhead softbox", "AREA")
    light.shape, light.size = "SQUARE", SOFTBOX_SIZE
    light.energy = SOFTBOX_W * (1 + rng.uniform(-0.08, 0.08))
    light.color = (1.0, 0.98, 0.95)
    lob = bpy.data.objects.new("Overhead softbox", light)
    bpy.context.collection.objects.link(lob)
    lob.location = SOFTBOX_AT
    # Back-wall wash: a one-sided area light behind the sweep facing the wall (+y), so the
    # studio reads without adding light on the candles.
    wash = bpy.data.lights.new("Studio wall wash", "AREA")
    wash.shape, wash.size, wash.energy = "SQUARE", 2.0, BACK_WASH_W
    wob = bpy.data.objects.new("Studio wall wash", wash)
    bpy.context.collection.objects.link(wob)
    wob.location = (0.0, 1.6, 1.4)
    wob.rotation_euler = (math.radians(70), 0.0, 0.0)  # local -Z -> (0, 0.94, -0.34)
    # Candle key (module docstring): the candles' only direct light, diffuse only, blocked
    # only by candle parts; the set lights above no longer reach the candles.
    kbox = bpy.data.lights.new("Candle key softbox", "AREA")
    kbox.shape, kbox.size = "SQUARE", KEY_SIZE
    kbox.energy = KEY_W * (1 + rng.uniform(-0.05, 0.05))
    kbox.color = (1.0, 0.98, 0.95)
    kob = bpy.data.objects.new("Candle key softbox", kbox)
    bpy.context.collection.objects.link(kob)
    kob.location = key_location()
    aim = Vector(KEY_AIM) - Vector(kob.location)
    kob.rotation_euler = aim.to_track_quat("-Z", "Y").to_euler()
    kob.visible_camera = False
    kob.visible_glossy = False
    candle_parts = {ob for r in candles.values() for ob in (r, *r.children_recursive)}
    candle_parts |= set(skins.values())
    candle_set = bpy.data.collections.new("Candle key receivers and blockers")
    set_set = bpy.data.collections.new("Studio light receivers")  # everything but candles
    for ob in bpy.data.objects:
        if ob.type in ("MESH", "CURVE", "SURFACE", "META"):
            (candle_set if ob in candle_parts else set_set).objects.link(ob)
    kob.light_linking.receiver_collection = candle_set
    kob.light_linking.blocker_collection = candle_set
    for ob in (lob, wob):
        ob.light_linking.receiver_collection = set_set
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV

    cam_ob = b.camera((0.0, CAM_Y, CAM_Z), (0.0, 0.0, CAM_Z), LENS)
    cam_ob.data.type = "PERSP"
    cam_ob.data.lens = LENS
    cam_ob.data.sensor_width = SENSOR
    cam_ob.data.sensor_fit = "HORIZONTAL"
    cam_ob.data.shift_y = shift_y()
    cam_ob.data.clip_start, cam_ob.data.clip_end = 0.05, 50.0
    bpy.context.view_layer.update()

    # Anchors: record geometry through the calibrated layout (no animation data).
    anchors = {}
    for eid, p in lay.items():

        def obj_anchor(f: int, p=p) -> tuple[float, float, float]:
            left = flag_left(rec, f)
            run = visible_run(p, left)
            if run is None or run == p["cols"]:
                return anchor_point(p, None)
            return anchor_point(p, run)

        anchors[eid] = obj_anchor
    zc = (FLAG_Z[0] + FLAG_Z[1]) / 2

    def flag_anchor(f: int) -> tuple[float, float, float]:
        # Centre of the flag's in-frame part (the record's columns, clipped 30 px inside).
        left = flag_left(rec, f)
        right = min(left + rec_g36.MASK_W, RES - 30)
        return (x_at((left + max(left, right)) / 2, Y_FLAG), Y_FLAG - CLOTH_T, zc)

    anchors["mask"] = flag_anchor
    h, t = ease(rec)

    def key(f: int) -> str:
        if f <= h:
            return "rest"
        if flag_left(rec, f) >= RES + 2:
            return "gone"
        return f"f{f}"

    return Built(
        camera=cam_ob,
        entity_objects={**{eid: [r] for eid, r in candles.items()}, "mask": [flag]},
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects={eid: [sk] for eid, sk in skins.items()},
        audit={
            "identity_entities": sorted(lay),
            "identity_record_sep": True,
            # Relabel the pair farthest apart (verify opt-in): neighbouring wax colours can be
            # 40 RGB apart, which the same-paint tolerance cannot resolve.
            "identity_control_farthest": True,
            "identity_part": (
                f"camera-facing skin, normals within {IDENTITY_CONE_DEG} deg of "
                f"{IDENTITY_ELEV_DEG} deg above the camera axis"
            ),
            "candle_key": {
                "location": [round(v, 3) for v in key_location()],
                "aim": list(KEY_AIM),
                "size": KEY_SIZE,
                "energy": round(kbox.energy, 2),
                "glossy": False,
                "receivers_blockers": "candle parts only",
            },  # fmt: skip
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "camera_spec": {"location": [0.0, CAM_Y, CAM_Z], "lens": LENS, "shift_y": shift_y()},
            "ease_hold_accel": [h, t],
            "flag_rows": [round(v, 1) for v in flag_rows()],
            "candles": {
                eid: {
                    "kind": p["kind"],
                    "scale_m": round(p["scale"], 4),
                    "x": round(p["x"], 4),
                    "rows": [round(v, 1) for v in p["rows"]],
                }
                for eid, p in lay.items()
            },  # fmt: skip
            "props": prop_names,
        },
        state_key=key,
    )
