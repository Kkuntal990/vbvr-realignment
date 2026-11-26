"""G-133 training design (new, no bench samples): a graduated pillar-candle set to complete.

Task (``adapters/g133.py``): three items of one shape and colour shrink by a constant step;
of four candidates (the answer, a wrong-colour, a wrong-shape and a wrong-size decoy) the
one that continues the sequence gets a red ring from frame 5.

Concept choice (plan 6.3: three candidates, physical plausibility first):

1. **Nesting baking tins on a bakery bench** (the sibling G-131 design with new tins).
   Rejected on the separation rule: the Out-of-Domain G-161 (cake-tin order sizing) and
   G-193 (piped confectionery medallion row, the "next sized shape" task) both use the
   bakery bench with the bakeware kit, and O-58..O-60 stage iced shortbread in a bakery.
2. **Wooden shape blocks on a nursery shelf.** Rejected: toy blocks are the Out-of-Domain
   kit of O-64 / O-65 (blocks on a sorter) and O-5 (wooden toy silhouettes), and a block is
   a primitive in a real material.
3. **Pillar candles at a candle maker's bench** (chosen). Candles are sold as graduated
   sets of one shape and colour in decreasing sizes, which is the sequence; round, square,
   triangular, pentagonal, hexagonal and star pillar candles are all stock moulds (a
   "diamond" is the square pillar turned 45 deg, at the source's smaller size), and dyed
   wax comes in every one of the 30 source colours, black included. Candles stand by
   themselves; nothing moves, so there is no physical limit to stage. The red circle is a
   physical carrier on every candidate from frame 0: each choice candle stands on a round
   display coaster with an unlit frosted light ring; from frame 5 the answer's ring glows
   red (the source ring appears at frame 5 and grows until 29; the light comes on whole at
   frame 5, as the G-131 port draws its ring whole).

Sibling distinction (G-131: open enamel baking tins on a bakery bench, red paint ring):
different object class (solid wax pillars with wicks vs open tins), place (candle maker's
workshop vs bakery) and mark (ring light in a display coaster vs painted ring). Separation
rule: checked against the 50 Out-of-Domain cards (``vendor_eval_r2/cards.json``); nearest
are G-161 / G-193 (bakeware), O-58..O-61 (pastry, river stones), O-64 / O-65 (blocks),
G-174 (ceramic bowls), G-219 (mugs), O-33 is In-Domain showroom lights. None uses candles,
display coasters or a candle workshop.

Geometry (from the record, never from pixels): the G-131 layout (sequence slots
``x = 241 + 180.5 i``, candidates ``x = 166 + 230 i``) at ``S`` metres per px, the sequence
row restaged ``ROW_SHIFT`` px towards the candidates (the eval G-131 card restages its rows
the same way). Drawn sizes get the G-131 port's common size offset (``MIN_EFF``), which
keeps order, equality and the constant step; a candle is the record's exact outline at
that size, ``HEIGHT`` x as tall. Each coaster is sized to its own candle (ring centre line
``COASTER_CLEAR`` outside the candle's outline, as the source ring sits outside the answer),
so a carrier says nothing that the candle on it does not; the lit ring is the answer's own
coaster ring. Near-black wax is lifted to ``DARK_FLOOR`` (G-131 rule). Identity is read on
each candle's top face. The wax has no specular layer: in g133-probe1 a 0.1 specular level
reflected a different part of the room into each row, and navy (0, 0, 139) tops read 0.04
apart in chromaticity between the rows (same-paint tolerance 0.035).

Refused clips (raise in build): a wrong-colour decoy under ``NEAR_REFUSE`` RGB from the
sequence colour -- dark orange / orange (25 RGB) and dim grey / grey (26 RGB), 47 of 10,000
clips (the adapter's ``near_colour_decoy`` flag, < 50 RGB, covers 71). Rendered, those two
waxes come out ~23 RGB apart (g133-probe1, clip 00000705), under the verifier's 25 RGB
identity floor: the decoy would not read as a different colour, so the clip cannot carry its
own answer. The 24 azure / dodger-blue clips (34 RGB) are kept. Owner decision pending (the
same near-colour question as G-131).

Scene: maple workbench against a plaster wall with a shelf of finished jar candles; the
sequence stands on a walnut display board, the choices on a white oak coaster board; props
outside both rows: a wax pouring pitcher on a hot plate, a wick spool, a bag of wax flakes
and a thermometer (probe 2's wick trimmer read as a printed letter and was removed). One
softbox centred over the task area, the art-studio HDRI at low strength, matte wax, Standard
view at ``EXPOSURE_EV``. Camera: perspective at ``ELEVATION``, fitted per clip to both rows
and their coasters, aimed low (``fit_camera_low``) so that the spare frame height shows the
workshop behind the rows rather than the bench edge in front.

Prompt: the v8 text is constant over all 10,000 clips; :data:`PROMPT_RULES` maps areas to
rows and shapes to candles and keeps every task clause.
"""

from __future__ import annotations

import math

import numpy as np

from think_gen.blender_train.record import TaskRecord

FAMILY = "G-133"
VERSION = "g133-v3"
S = 0.0011  # metres per source canvas px: drawn sizes 72..151 px are 7.9..16.6 cm candles
MIN_EFF = 72.0  # canvas px, smallest drawn size after the common offset (G-131 port: 60)
ROW_SHIFT = 200.0  # canvas px the sequence row is moved towards the candidates
HEIGHT = 1.25  # candle height / drawn size (pillars stand taller than wide)
DARK_FLOOR = 45
NEAR_REFUSE = 30.0  # RGB: a wrong-colour decoy this close to the sequence colour is refused
WICK_R, WICK_H = 0.0019, 0.016
TOP_CHAMFER = 0.003
COASTER_CLEAR = 0.010  # metres between the candle's outline and the ring centre line
COASTER_RIM = 0.007  # coaster beyond the ring
RING_W = 0.006  # light ring width (metres)
COASTER_T = 0.008
BOARD_T = 0.018
ELEVATION, AZIMUTH, LENS = 54.0, 0.0, 50.0
PAD = (0.06, 0.06, 0.08, 0.22)  # left, right, front, back (metres)
EXPOSURE_EV = -1.0
HDRI_STRENGTH = 0.3
SOFTBOX_W, SOFTBOX_SIZE, SOFTBOX_H = 40.0, 1.4, 1.5
WAX_ROUGHNESS, WAX_SPECULAR = 0.65, 0.0  # G-131 enamel: no specular layer
RING_RED = (255, 24, 18)
RING_EMISSION = 6.0
PROMPT_RULES = [
    ("The scene has two separated areas: a top SEQUENCE area and a bottom CHOICES area.",
     "Pillar candles stand on a candle maker's bench in two separated rows: a back SEQUENCE "
     "row on a display board and a front CHOICES row on display coasters."),
    ("In the SEQUENCE area, the shapes form a sequence.",
     "In the SEQUENCE row, the candles form a sequence."),
    ("in the CHOICES area", "in the CHOICES row"),
    ("Circle the correct option with a red circle",
     "Circle the correct option with the red light ring of its coaster"),
]  # fmt: skip
CIRCLE_N = 64


# --------------------------------------------------------------------------- geometry
def items(rec: TaskRecord) -> list:
    """Sequence and candidate entities, in record order."""
    return [e for e in rec.entities if e.kind in ("sequence", "candidate")]


def size_offset(rec: TaskRecord) -> float:
    """Canvas px added to every drawn size (``adapters.g131.size_offset`` rule)."""
    return max(0.0, MIN_EFF - min(e.attrs["eff"] for e in items(rec)))


def world_xy(x: float, y: float, kind: str) -> tuple[float, float]:
    """Canvas px -> bench metres (y away from the camera), sequence row restaged."""
    if kind == "sequence":
        y = y + ROW_SHIFT
    return (x - 512.0) * S, (600.0 - y) * S


def unit_outline(e, n: int = CIRCLE_N) -> list[tuple[float, float]]:  # noqa: ANN001
    """The entity's outline in units of its drawn size, y UP, counter-clockwise."""
    if e.geom.type == "circle":
        return [(0.5 * math.cos(math.tau * k / n), 0.5 * math.sin(math.tau * k / n))
                for k in range(n)]  # fmt: skip
    eff = e.attrs["eff"]
    pts = [(x / eff, -y / eff) for x, y in e.geom.params["points"]]
    area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1]))
    return pts if area > 0 else pts[::-1]


def size_m(e, add: float) -> float:  # noqa: ANN001
    """Drawn size of an entity after the common offset, metres."""
    return (e.attrs["eff"] + add) * S


def reach(e) -> float:  # noqa: ANN001
    """Largest distance of the unit outline from its centre."""
    return max(math.hypot(x, y) for x, y in unit_outline(e))


def ring_radius(e, add: float) -> float:  # noqa: ANN001
    """Light-ring centre-line radius of the coaster under candidate ``e`` (metres)."""
    return reach(e) * size_m(e, add) + COASTER_CLEAR


def coaster_radius(e, add: float) -> float:  # noqa: ANN001
    """Outer radius of the coaster under candidate ``e`` (metres)."""
    return ring_radius(e, add) + RING_W / 2 + COASTER_RIM


def wax_rgb(rgb) -> tuple[int, int, int]:  # noqa: ANN001
    """Near-black paint lifted to ``DARK_FLOOR`` (shading noise dominates true black)."""
    rgb = [int(v) for v in rgb]
    if max(rgb) < DARK_FLOOR:
        rgb = [v + DARK_FLOOR - max(rgb) for v in rgb]
    return tuple(rgb)  # type: ignore[return-value]


def near_decoy(rec: TaskRecord) -> float | None:
    """RGB distance of a wrong-colour decoy closer than ``NEAR_REFUSE`` to the sequence colour."""
    base = next(e.color for e in items(rec) if e.kind == "sequence")
    for e in items(rec):
        if e.kind == "candidate" and tuple(e.color) != tuple(base):
            d = math.dist(e.color, base)
            if d < NEAR_REFUSE:
                return d
    return None


def envelope(rec: TaskRecord) -> tuple[float, float, float, float]:
    """World bbox of both rows: every candle and every coaster."""
    add = size_offset(rec)
    xs, ys = [], []
    for e in items(rec):
        x, y = world_xy(e.track[0]["x"], e.track[0]["y"], e.kind)
        h = coaster_radius(e, add) if e.kind == "candidate" else reach(e) * size_m(e, add)
        xs += [x - h, x + h]
        ys += [y - h, y + h]
    return min(xs), min(ys), max(xs), max(ys)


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
    """Framing box corners (envelope + ``PAD``, up to the tallest candle) and look-at point."""
    x0, y0, x1, y1 = envelope(rec)
    left, right, front, back = PAD
    box = (x0 - left, y0 - front, x1 + right, y1 + back)
    add = size_offset(rec)
    top = max(HEIGHT * size_m(e, add) for e in items(rec)) + BOARD_T + WICK_H
    pts = np.array(
        [[x, y, z] for x in (box[0], box[2]) for y in (box[1], box[3]) for z in (0.0, top)]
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
    edge sits on the bottom margin: the rows span the frame's width, so the spare height
    goes to the workshop behind them instead of to the bench edge in front (g133-probe2).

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


# --------------------------------------------------------------------------- materials
def wax(rgb):  # noqa: ANN001, ANN201
    """Matte dyed wax, one uniquely named material per colour."""
    import render_designs as b

    c = wax_rgb(rgb)
    m = b.mat(f"Dyed candle wax {c}", c, WAX_ROUGHNESS, noise=0.03)
    m.node_tree.nodes.get("Principled BSDF").inputs[
        "Specular IOR Level"
    ].default_value = WAX_SPECULAR
    return m


# --------------------------------------------------------------------------- objects
def inset(pts: list[tuple[float, float]], d: float) -> list[tuple[float, float]]:
    """Polygon (CCW) moved ``d`` towards its centroid along each vertex ray (star-safe)."""
    out = []
    for x, y in pts:
        r = math.hypot(x, y)
        k = max(0.0, (r - d) / r) if r > 0 else 0.0
        out.append((x * k, y * k))
    return out


def candle(name: str, e, add: float, m: dict, base_z: float) -> tuple:  # noqa: ANN001
    """One pillar candle: wax body, chamfered top face, wick with a charred tip.

    Returns (root, top face). Root origin is the candle's centre on its support.
    """
    import render_designs as b

    root = b.root(name)
    d = size_m(e, add)
    h = HEIGHT * d
    pts = [(x * d, y * d) for x, y in unit_outline(e)]
    top = inset(pts, TOP_CHAMFER)
    n = len(pts)
    mat = wax(e.color)
    zc = h - TOP_CHAMFER
    verts = [(x, y, 0.0) for x, y in pts] + [(x, y, zc) for x, y in pts]
    verts += [(x, y, h) for x, y in top]
    faces = [tuple(reversed(range(n)))]
    faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    faces += [(n + i, n + (i + 1) % n, 2 * n + (i + 1) % n, 2 * n + i) for i in range(n)]
    b.mesh("Candle wax body", verts, faces, mat, root)
    # The top face as its own mesh (identity is sampled here, away from the wick).
    face = b.mesh("Candle top face", [(x, y, h) for x, y in top], [tuple(range(n))], mat, root)
    # Mould seam: a faint pour line a third of the way up.
    seam = b.mat("Candle pour line", tuple(int(v * 0.86) for v in wax_rgb(e.color)), 0.7)
    ring = [(x * 1.002, y * 1.002) for x, y in pts]
    zs = h * 0.33
    sv = [(x, y, zs) for x, y in ring] + [(x, y, zs + 0.0012) for x, y in ring]
    b.mesh("Candle pour line", sv, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)],
           seam, root)  # fmt: skip
    b.cyl("Cotton wick", (0, 0, h + WICK_H / 2), WICK_R, WICK_H, m["wick"], root, vertices=8)
    b.cyl("Charred wick tip", (0, 0, h + WICK_H - 0.0015), WICK_R * 1.3, 0.003, m["char"], root,
          vertices=8)  # fmt: skip
    root.location.z = base_z
    return root, face


def coaster(x: float, y: float, R: float, m: dict) -> None:
    """A round display coaster with an unlit frosted light ring at radius ``R``."""
    import kits as K
    import render_designs as b

    b.cyl("Display coaster base", (x, y, BOARD_T + COASTER_T / 2), R + RING_W / 2 + COASTER_RIM,
          COASTER_T, m["coaster"], vertices=64)  # fmt: skip
    z = BOARD_T + COASTER_T
    ring = K.annulus("Unlit light ring diffuser", R - RING_W / 2, R + RING_W / 2, z, z + 0.0006,
                     m["diffuser"], n=64)  # fmt: skip
    ring.location = (x, y, 0.0)


def bench_and_room(m: dict, env: tuple) -> list[str]:
    """Maple workbench against a plaster wall, a shelf of finished jar candles on the wall."""
    import render_designs as b
    import v2_assets as a

    x0, y0, x1, y1 = env
    cx = (x0 + x1) / 2
    b.box("Maple workbench top", (cx, (y0 + y1) / 2 + 0.2, -0.02), (2.4, 1.3, 0.04), m["maple"],
          bevel=0.006)  # fmt: skip
    b.box("Workshop floor", (cx, 0.0, -0.9), (8, 8, 0.02), m["walnut"], bevel=0)
    wall_y = (y0 + y1) / 2 + 0.2 + 0.65
    plaster = a.surface("Workshop plaster", (220, 214, 200), 0.92, 32, 0.06)
    b.box("Workshop wall", (cx, wall_y + 0.03, 0.6), (6, 0.06, 3.0), plaster, bevel=0)
    b.box("Candle shelf", (cx, wall_y - 0.1, 0.36), (1.6, 0.2, 0.025), m["walnut"], bevel=0.003)
    glass = b.mat("Jar glass", (205, 212, 210), 0.12, transmission=0.8)
    cream = b.mat("Cream jar wax", (232, 224, 204), 0.6)
    for k in range(6):
        jx = cx - 0.65 + 0.26 * k
        b.cyl("Jar candle glass", (jx, wall_y - 0.1, 0.42), 0.04, 0.09, glass)
        b.cyl("Jar candle wax", (jx, wall_y - 0.1, 0.41), 0.036, 0.07, cream)
        b.cyl("Jar candle lid", (jx, wall_y - 0.1, 0.472), 0.042, 0.008, m["steel"])
    return ["workbench", "plaster_wall", "jar_candle_shelf"]


def boards(m: dict, rec: TaskRecord) -> list[str]:
    """Walnut display board under the sequence, oak coaster board under the choices."""
    import render_designs as b

    add = size_offset(rec)
    out = []
    for kind, mat, name in (("sequence", m["walnut"], "Sequence display board"),
                            ("candidate", m["oak"], "Choice coaster board")):  # fmt: skip
        es = [e for e in items(rec) if e.kind == kind]
        pos = [world_xy(e.track[0]["x"], e.track[0]["y"], kind) for e in es]
        half = [coaster_radius(e, add) if kind == "candidate" else reach(e) * size_m(e, add)
                for e in es]  # fmt: skip
        x0 = min(p[0] - h for p, h in zip(pos, half)) - 0.03
        x1 = max(p[0] + h for p, h in zip(pos, half)) + 0.03
        hy = max(half) + 0.025
        y = pos[0][1]
        b.box(name, ((x0 + x1) / 2, y, BOARD_T / 2), (x1 - x0, 2 * hy, BOARD_T), mat, bevel=0.003)
        out.append(name)
    return out


def props(m: dict, env: tuple, rng) -> list[str]:  # noqa: ANN001
    """Candle-making kit outside both rows."""
    import render_designs as b

    x0, y0, x1, y1 = env
    names = []
    by = y1 + 0.13
    # Hot plate with a pouring pitcher, back left.
    hp = b.root("Hot plate", (x0 + 0.06, by + 0.04, 0.0))
    b.box("Hot plate body", (0, 0, 0.025), (0.22, 0.22, 0.05), m["black_ptd"], hp, bevel=0.01)
    b.cyl("Hot plate element", (0, 0, 0.051), 0.085, 0.004, m["iron"], hp)
    b.cyl("Hot plate knob", (0, -0.1, 0.025), 0.012, 0.02, m["steel"], hp, axis="Y")
    b.lathe("Pouring pitcher", [(0.0, 0.0), (0.0, 0.07), (0.15, 0.065), (0.152, 0.068),
                                (0.15, 0.062), (0.01, 0.066)], m["steel"], hp,
            center=(0, 0, 0.054))  # fmt: skip
    b.box("Pitcher spout", (0.07, 0.0, 0.2), (0.03, 0.03, 0.012), m["steel"], hp, bevel=0.004)
    b.tube("Pitcher handle", [(-0.066, 0, 0.17), (-0.11, 0, 0.15), (-0.11, 0, 0.09),
                              (-0.066, 0, 0.08)], 0.008, m["black_ptd"], hp)  # fmt: skip
    names.append("pitcher_on_hot_plate")
    # Wick spool, back middle.
    sp = b.root("Wick spool", ((x0 + x1) / 2 + 0.05, by + 0.02, 0.0))
    b.cyl("Spool flange", (0, 0, 0.004), 0.04, 0.008, m["spool"], sp)
    b.cyl("Spool wound wick", (0, 0, 0.03), 0.032, 0.045, m["wick"], sp)
    b.cyl("Spool flange", (0, 0, 0.056), 0.04, 0.008, m["spool"], sp)
    names.append("wick_spool")
    # Bag of wax flakes, back right.
    bg = b.root("Wax flake bag", (x1 - 0.1, by + 0.06, 0.0))
    bg.rotation_euler.z = math.radians(rng.uniform(-10, 10))
    b.box("Kraft wax bag", (0, 0, 0.07), (0.16, 0.09, 0.14), m["kraft"], bg, bevel=0.02)
    for k in range(10):
        a_ = k * 2.4
        b.sphere("Wax flake", (0.03 * math.cos(a_), 0.02 * math.sin(a_), 0.145 + 0.004 * (k % 3)),
                 0.008, m["flake"], bg, scale=(1, 1, 0.35))  # fmt: skip
    names.append("wax_flake_bag")
    # Candy thermometer at the right of the choice row.
    th = b.root("Candy thermometer", (x1 + 0.04, y0 + 0.12, 0.0))
    th.rotation_euler.z = math.radians(100 + rng.uniform(-5, 5))
    b.cyl("Thermometer stem", (0.1, 0, 0.006), 0.003, 0.2, m["steel"], th, axis="X")
    b.cyl("Thermometer dial", (0, 0, 0.012), 0.026, 0.012, m["steel"], th)
    b.cyl("Thermometer face", (0, 0, 0.0185), 0.023, 0.001, m["paperwhite"], th)
    names.append("thermometer")
    return names


def materials() -> dict:
    """Shared scene materials."""
    import render_designs as b
    import stage as st

    m = st.mats()
    m.update(
        oak=b.pbr("Wood048", (196, 160, 112), 0.9),
        coaster=b.mat("Coaster birch ply", (214, 196, 166), 0.6),
        diffuser=b.mat("Frosted light ring", (226, 228, 230), 0.35),
        wick=b.mat("Cotton wick", (228, 222, 206), 0.9),
        char=b.mat("Charred wick", (24, 22, 20), 0.9),
        spool=b.mat("Spool wood", (190, 150, 100), 0.6),
        flake=b.mat("Soy wax flake", (240, 236, 222), 0.5),
        glow=b.mat("Selection ring light", RING_RED, 0.4, emission=RING_EMISSION),
    )
    return m


# --------------------------------------------------------------------------- build
def build(rec: TaskRecord, ctx):  # noqa: ANN001, ANN201 - DesignContext -> Built (bpy-only)
    """Build the scene for one record."""
    import bpy
    import kits as K
    import render_designs as b

    from think_gen.blender_train.blender.common import Built, phrase_map

    near = near_decoy(rec)
    if near is not None:
        raise ValueError(f"wrong-colour decoy {near:.1f} RGB from the sequence colour "
                         f"(< {NEAR_REFUSE}): not legible as a different wax colour")  # fmt: skip
    rng = ctx.rng("g133")
    m = materials()
    add = size_offset(rec)
    env = envelope(rec)
    bench_and_room(m, env)
    board_names = boards(m, rec)
    prop_names = props(m, env, rng)

    roots, faces, anchors = {}, {}, {}
    for e in items(rec):
        x, y = world_xy(e.track[0]["x"], e.track[0]["y"], e.kind)
        base = BOARD_T + (COASTER_T if e.kind == "candidate" else 0.0)
        if e.kind == "candidate":
            coaster(x, y, ring_radius(e, add), m)
        root, face = candle(f"Pillar candle {e.id}", e, add, m, base)
        root.location.x, root.location.y = x, y
        roots[e.id], faces[e.id] = root, [face]
        top = base + HEIGHT * size_m(e, add)
        # The top face beside the wick (the wick is part of the candle too).
        anchors[e.id] = lambda f, x=x, y=y, top=top: (x, y, top)

    mark = rec.entity("mark")
    on = next(f for f, s in enumerate(mark.track) if s.get("visible", True))
    target = rec.entity(mark.attrs["target"])
    tx, ty = world_xy(target.track[0]["x"], target.track[0]["y"], "candidate")
    R = ring_radius(target, add)
    z_ring = BOARD_T + COASTER_T + 0.0008
    glow = K.annulus("Lit selection ring", R - RING_W / 2, R + RING_W / 2, z_ring,
                     z_ring + 0.0008, m["glow"], n=64)  # fmt: skip
    glow.location = (tx, ty, 0.0)
    for f, hidden in ((1, True), (on, True), (on + 1, False)):
        glow.hide_render = glow.hide_viewport = hidden
        glow.keyframe_insert("hide_render", frame=f)
        glow.keyframe_insert("hide_viewport", frame=f)
    for fc in glow.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation = "CONSTANT"
    # The ring's point nearest the camera: always on the lit stroke.
    anchors["mark"] = lambda f: (tx, ty - R, z_ring)

    world = bpy.data.worlds.new("Workshop ambient")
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
    light = bpy.data.lights.new("Workshop softbox", "AREA")
    light.shape, light.size = "SQUARE", SOFTBOX_SIZE
    light.energy = SOFTBOX_W * (1 + rng.uniform(-0.08, 0.08))
    light.color = (1.0, 0.98, 0.95)
    lob = bpy.data.objects.new("Workshop softbox", light)
    bpy.context.collection.objects.link(lob)
    lob.location = ((x0 + x1) / 2, (y0 + y1) / 2, SOFTBOX_H)
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV

    az = AZIMUTH + rng.uniform(-2.0, 2.0)
    pts, look = fit_points(rec)
    cam_pos, dist, look = fit_camera_low(pts, look, ELEVATION, az, LENS)
    cam = b.camera(tuple(cam_pos), tuple(look), LENS)
    cam.data.sensor_width = 36.0
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.clip_start, cam.data.clip_end = 0.02, 50.0
    bpy.context.view_layer.update()

    ids = [e.id for e in items(rec)]
    return Built(
        camera=cam,
        entity_objects={**{eid: [roots[eid]] for eid in ids}, "mark": [glow]},
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=faces,
        audit={
            "identity_entities": ids,
            "size_offset_px": add,
            "answer_ring_radius_m": round(R, 4),
            "row_shift_px": ROW_SHIFT,
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "camera": {"elevation": ELEVATION, "azimuth": round(az, 3), "lens": LENS,
                       "distance": round(float(dist), 4)},  # fmt: skip
            "metres_per_px": S,
            "boards": board_names,
            "props": prop_names,
        },
        state_key=lambda f: "mark" if f >= on else "plain",
    )
