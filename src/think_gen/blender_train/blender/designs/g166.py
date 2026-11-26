"""G-166 training design (new, no bench samples): pencils under a laser marker's red preview.

**Task.** 5-15 straight black lines, each horizontal or vertical (length 123-369 px,
thickness 4-12 px); a red ellipse grows round every horizontal line from frame 5 to frame
29 and stays (``adapters/g166.py``). Nothing moves.

**Three candidate concepts** (plan 6.3, step 2):

1. *Pencils on the jig board of a laser-marking machine* (Appendix B seed "pencils";
   chosen). A pencil-personalising workshop: black lacquered pencils lie on a birch-ply
   engraving jig on the slotted work table of a fibre-laser marker. Laser markers project
   a red pilot-laser preview of the job before they fire (a visible diode trace, drawn by
   the galvo mirrors fast enough to read as a closed line), so a red outline that appears
   on the bed and grows round chosen pencils is what the machine really does; the pencils
   lie still on a flat board, so support and rest are trivial. Pencils come in every
   length from new (190 mm) to stub, so the source's 123-369 px lengths map to real
   pencils at one scale (0.515 mm per source px).
2. *Steel rails or T-slot extrusions on a laser-guided kitting table* (seed "rails").
   Physically sound (industrial laser projectors do outline parts to pick), but a bare
   rod or extrusion reads at 512^2 as a grey stick with no construction features, and
   straight wooden or painted bars on a workbench are the Out-of-Domain G-223 design
   (painted bow-stave boards standing on a workshop bench, card ``G-223-S1``).
3. *Fluorescent tubes on a lamp-recycling floor*. The source's proportions match T5-T12
   tubes exactly, but nothing in a recycling bay draws rings round tubes, and a 3.5 m
   floor makes every tube thinner on screen than a pencil at desk scale. Rejected.

Chosen: 1. **Separation check** against the 50 Out-of-Domain cards (``cards.json``): the
near twin G-223 (``workshop_bench`` + ``blocks``: painted boards standing on a walnut
bench, red circles), G-169 (rope lines on a lawn), G-240 (leather edge paint), G-136
(gobos on a bench), G-167 (baffle on a bench). No Out-of-Domain card uses pencils, a
laser-marking machine, an engraving jig or this workshop.

**Scene.** The aluminium work table of a laser marker (dark anodised, tapped-hole grid,
engraved edge scale, laser-warning label) on a workbench; on it a birch-ply jig board held
by four clamp screws; the pencils on the board where the source lines are. The camera
looks from the front at ``CAM_ELEV`` and frames the task envelope (never tighter than
``MIN_ENVELOPE``) in the lower part of the picture; the top band shows the machine: its
column, the laser head tilted at the bed (placed per clip at the highest height that keeps
it inside the band and above every task point, so it hides nothing), and a fume extractor
with its hose. Context props are placed per clip by a small layout solver in the visible
free space round the task objects (never on a pencil or inside a laser ellipse, never
where their height could hide one): a coffee mug, a desk sharpener, a small taped pencil
carton, a roll of masking tape; the controller (E-stop, key switch) stands beside the
machine. No elongated props: a ruler or a fence would read as one more line. One softbox
centred over the board, Standard view at ``EXPOSURE_EV``.

**Mapping.** 1 source px = ``S`` world units (10 cm per unit, so 0.515 mm); canvas x right
= world +x, canvas y down = world -y (towards the camera). A line is a pencil of the
record's length along the record's axis: horizontal lines lie left-right, vertical lines
point front-to-back; the sharpened end and the eraser are nuisance (seeded). The source
thickness (4-12 px = 2-6 mm) is thinner than any pencil, so the pencil's across-flats
size is ``pencil_d(t)`` (6.6-9.4 mm, thicker line -> thicker pencil, order kept).
Pencils whose footprints overlap (the 26 crossing clips, plus 2 that touch only once the
pencils are thicker than the lines) are stacked in source draw order: the later pencil
rests on the board at its far end and on the earlier pencil at the crossing (tilted in
its own vertical plane, so its plan direction is unchanged). No two parallel pencils
touch on any of the 10,000 clips (checked offline).

**Mark.** Each answer ellipse is the laser preview line: an emissive red band with the
record's outer semi-axes ``rx``, ``ry`` on every frame (state ``rx``/``ry``), draped on whatever
is under it (board or pencil tops), visible from frame 6 (the source's frame 5 is a 1 px
line). Two legibility deviations, both found by probe g166-probe1: the band is never
narrower than ``MIN_BAND`` (2.6 mm; the source's 3 px stroke is 1.5 mm, one aliased pixel
at 512^2), and round thin pencils the full ellipse is offset outward by ``ring_offset``
(up to ~5 mm, grown with the ellipse so the start and timing stay the source's), because
the source ellipse round a 4-7 px line lies inside the strip of board its own pencil hides
from the camera, so its back half vanished. One mesh per growth state, switched per frame;
the first frame carries no mark (answer-blind).

Entities: ``line_i`` -> pencil i; ``ring_i`` -> its laser band. Anchors (from the record,
not the animation): the top of each pencil at its midpoint; the near crest of each band.
"""

from __future__ import annotations

import math

from think_gen.blender_train.record import TaskRecord

FAMILY = "G-166"
VERSION = "g166-v2"  # g166-probe2 (later edits lint and formatting only)
# Timing copied from ``adapters/g166.py`` (the adapter package imports pyarrow, which
# Blender's Python lacks); ``tests/blender_train/test_g166.py`` asserts the two agree.
RING_START, RING_FULL = 5, 29
RING_VISIBLE = RING_START + 1
S = 0.00515  # world units (10 cm) per source px: 0.515 mm
EXPOSURE_EV = -1.0
BOARD = (-3.05, 3.55, -3.0, 3.0)  # jig board x0, x1, y0, y1 (world)
TABLE = (-4.7, 5.2, -4.6, 4.3)  # marker work table x0, x1, y0, y1
BOARD_T = 0.12
TABLE_T = 0.22
LASER_RGB = (255, 22, 12)
LASER_EMISSION = 6.0
LASER_LIFT = 0.004  # band height above the surface under it (0.4 mm)
RING_SAMPLES = 240
MIN_BAND = 0.026  # 2.6 mm
MIN_ENVELOPE = 0.6 * 1024 * 0.00515  # framing never tighter than 60 % of the canvas side
CAM_ELEV = 48.0
CAM_LENS = 50.0
MARGINS = (0.04, 0.04, 0.04, 0.27)  # left, right, bottom, top (machine band)
CONE_LEN = 0.17  # sharpened wood cone (17 mm)
TIP_LEN = 0.035
TIP_R = 0.0055
FERRULE_LEN = 0.085
ERASER_LEN = 0.06
PROMPT_RULES = [
    (
        "The image contains several straight lines, including horizontal and vertical lines.",
        "The jig board of the laser marker holds several pencils, some lying horizontally "
        "(left to right) and some vertically (front to back).",
    ),
    ("Circle every horizontal line.", "Circle every horizontal pencil with the red laser."),
    ("Do not circle any vertical line.", "Do not circle any vertical pencil."),
]


def ring_scale(f: int) -> float:
    """Growth share of every ellipse on frame ``f`` (adapter copy)."""
    return min(1.0, max(0.0, (f - RING_START) / (RING_FULL - RING_START)))


def pencil_d(thickness: float) -> float:
    """Across-flats size (world) of the pencil standing in for a line of ``thickness`` px."""
    return (6.6 + 0.35 * (float(thickness) - 4.0)) * 0.01


def band_width(stroke_px: float) -> float:
    """World width of the laser band: the record stroke, but never under ``MIN_BAND`` (a
    1.5 mm line is one aliased pixel at 512^2 and broke apart in the mask pass)."""
    return max(float(stroke_px) * S, MIN_BAND)


def ring_offset(thickness: float, stroke_px: float) -> float:
    """Outward offset (world) added to the full ellipse so its far side clears the pencil.

    Seen from ``CAM_ELEV`` a pencil of height d hides the board up to d / tan(elevation)
    behind its far top edge; the source's ellipse round a thin line (PAD_Y = 13 px = 6.7 mm)
    lies inside that shadow, so the back half of the mark vanished behind its own pencil
    (probe g166-probe1). The offset grows with the ellipse (times the growth share), so the
    start and the timing are the source's; thick lines need none.
    """
    d = pencil_d(thickness)
    side = d / math.sqrt(3)  # half the hex's top face is side / 2
    need = side / 2 + d / math.tan(math.radians(CAM_ELEV)) + 0.01 + band_width(stroke_px)
    pad_y = max(13.0, 3.0 * float(thickness)) * S
    return max(0.0, need - pad_y)


def xy(x: float, y: float) -> tuple[float, float]:
    """Source canvas px -> world xy (canvas up = world +y, away from the camera)."""
    return (x - 512.0) * S, (512.0 - y) * S


class Pencil:
    """Plan geometry and resting pose of one pencil (pure Python, testable)."""

    def __init__(self, eid: str, x: float, y: float, length: float, thickness: float,
                 horizontal: bool) -> None:  # fmt: skip
        self.id = eid
        self.horizontal = horizontal
        self.a = pencil_d(thickness) / 2  # apothem (half across-flats)
        self.length = length * S
        x0, y0 = xy(x, y)
        # Axis start and unit direction in the world plane (+x for horizontal lines; canvas
        # down = world -y for vertical lines).
        self.p0 = (x0, y0)
        self.dir = (1.0, 0.0) if horizontal else (0.0, -1.0)
        self.tip_at_start = True
        self.eraser = True
        # Resting pose: axis height above the board at the start and slope along the axis.
        self.z0 = self.a
        self.slope = 0.0

    def footprint(self, pad: float = 0.0) -> tuple[float, float, float, float]:
        """World axis-aligned footprint (x0, x1, y0, y1) of the pencil body."""
        r = self.a * 1.16 + pad  # hex corner radius
        (x0, y0), (dx, dy) = self.p0, self.dir
        x1, y1 = x0 + dx * self.length, y0 + dy * self.length
        return min(x0, x1) - (r if dy else pad), max(x0, x1) + (r if dy else pad), \
            min(y0, y1) - (r if dx else pad), max(y0, y1) + (r if dx else pad)  # fmt: skip

    def local(self, x: float, y: float) -> tuple[float, float]:
        """(u along the axis from the start, v across it) of a world point."""
        (x0, y0), (dx, dy) = self.p0, self.dir
        u = (x - x0) * dx + (y - y0) * dy
        v = -(x - x0) * dy + (y - y0) * dx
        return u, v

    def point(self, u: float, v: float = 0.0) -> tuple[float, float]:
        """World xy of local (u, v)."""
        (x0, y0), (dx, dy) = self.p0, self.dir
        return x0 + dx * u - dy * v, y0 + dy * u + dx * v

    def axis_z(self, u: float) -> float:
        """Height of the axis above the board top at ``u``."""
        return self.z0 + self.slope * u

    def radius(self, u: float) -> float:
        """Profile radius at ``u``: the hex body, narrowing along the sharpened cone."""
        w = u if self.tip_at_start else self.length - u
        if w < TIP_LEN:
            return TIP_R * max(w, 0.0) / TIP_LEN
        if w < CONE_LEN:
            return TIP_R + (self.a - TIP_R) * (w - TIP_LEN) / (CONE_LEN - TIP_LEN)
        return self.a

    def top_z(self, x: float, y: float) -> float | None:
        """Height of the pencil's upper surface above board point (x, y); None if not over it."""
        u, v = self.local(x, y)
        if u < 0 or u > self.length:
            return None
        r = self.radius(u)
        av = abs(v)
        if r < self.a - 1e-9:  # round cone
            if av >= r:
                return None
            return self.axis_z(u) + math.sqrt(r * r - v * v)
        side = 2 * self.a / math.sqrt(3)  # hex lying on a flat face, corners at +-side
        if av >= side:
            return None
        if av <= side / 2:
            return self.axis_z(u) + self.a
        return self.axis_z(u) + self.a - (av - side / 2) * math.sqrt(3)


def stack(pencils: list[Pencil]) -> list[tuple[str, str]]:
    """Rest every pencil on the board or, where it crosses earlier pencils, across them.

    Source draw order decides which pencil lies on top. A pencil that crosses earlier ones
    rests on the board at the end that keeps its centre of mass between that end and the
    crossing, and on the highest crossing (tilted in its own vertical plane). Returns the
    (upper, lower) pairs. Parallel pencils never overlap (checked on all 10,000 clips);
    if two did, the clip is refused.
    """
    pairs = []
    for j, pj in enumerate(pencils):
        supports = []
        for pi in pencils[:j]:
            a, b_ = pj.footprint(0.0006), pi.footprint(0.0006)
            if not (a[0] < b_[1] and b_[0] < a[1] and a[2] < b_[3] and b_[2] < a[3]):
                continue
            if pi.horizontal == pj.horizontal:
                raise ValueError(f"parallel pencils {pi.id} and {pj.id} overlap")
            # crossing point: on pj's axis, at pi's axis line
            cx, cy = (pi.p0[0], pj.p0[1]) if pj.horizontal else (pj.p0[0], pi.p0[1])
            u, _ = pj.local(cx, cy)
            ui, _ = pi.local(cx, cy)
            ui = min(max(ui, 0.0), pi.length)
            top = pi.axis_z(ui) + pi.radius(ui)
            supports.append((min(max(u, 0.0), pj.length), top))
            pairs.append((pj.id, pi.id))
        if not supports:
            continue
        best = None
        for end in (0.0, pj.length):
            # bottom of pj touches the board at ``end`` (axis at height a) and must clear
            # every support: axis height at u >= support top + a.
            need = max((top + pj.a - pj.a) / max(abs(u - end), 0.02) for u, top in supports)
            if best is None or need < best[0]:
                best = (need, end)
        need, end = best
        if end == 0.0:
            pj.z0, pj.slope = pj.a, need
        else:
            pj.z0, pj.slope = pj.a + need * pj.length, -need
    return pairs


def surface_z(pencils: list[Pencil], x: float, y: float) -> float:
    """Height above the board top of whatever a vertical laser ray hits at (x, y)."""
    z = 0.0
    for p in pencils:
        t = p.top_z(x, y)
        if t is not None and t > z:
            z = t
    return z


Band = list[tuple[tuple[float, float], tuple[float, float]]]


def ring_band(cx: float, cy: float, rx: float, ry: float, w: float, n: int = RING_SAMPLES) -> Band:
    """(outer, inner) world points of a PIL ellipse outline band (outer semi-axes rx, ry).

    The inner ellipse is the outer one shrunk by the stroke on both axes (PIL draws the
    stroke inward); a flat ellipse collapses its inner edge to the long axis (filled).
    """
    out = []
    ix, iy = max(rx - w, 0.0), max(ry - w, 0.0)
    for k in range(n):
        t = 2 * math.pi * k / n
        c, s_ = math.cos(t), math.sin(t)
        out.append(((cx + rx * c, cy + ry * s_), (cx + ix * c, cy + iy * s_)))
    return out


def build(rec: TaskRecord, ctx):  # noqa: ANN001, ANN201, C901 - Blender types
    """Build the scene for one record."""
    import bpy
    import render_any as ra
    import render_designs as b
    import stage as st
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    from think_gen.blender_train.blender.common import Built, phrase_map

    rng = ctx.rng("props")
    m = st.mats()
    lines = [e for e in rec.entities if e.kind == "line"]
    rings = [e for e in rec.entities if e.kind == "answer_ellipse"]

    # ---------------------------------------------------------------- task geometry
    pencils = []
    prng = ctx.rng("pencils")
    for e in lines:
        s0 = e.track[0]
        p = Pencil(e.id, s0["x"], s0["y"], e.attrs["length"], e.attrs["thickness"],
                   e.attrs["horizontal"])  # fmt: skip
        p.tip_at_start = prng.random() < 0.5
        p.eraser = prng.random() < 0.7
        pencils.append(p)
    stack(pencils)

    # ---------------------------------------------------------------- room and bench
    floor = b.pbr("Concrete033", (128, 126, 120), 0.5)
    z_board = 0.0
    z_table = z_board - BOARD_T
    z_bench = z_table - TABLE_T - 0.9
    b.box("Workshop floor", (0, 0, z_bench - 8.6), (80, 80, 0.2), floor, bevel=0)
    wall = b.mat("Painted plaster wall", (190, 192, 186), 0.85, noise=0.2)
    b.box("Back wall", (0, 11.5, z_bench + 6), (80, 0.3, 40), wall, bevel=0)
    steel = m["steel"]
    bench_top = b.pbr("Wood051", (150, 112, 74), 0.6)
    b.box("Workbench top", (0.2, 1.0, z_bench - 0.2), (13.0, 10.5, 0.4), bench_top, bevel=0.03)
    frame_paint = b.mat("Bench frame grey", (64, 68, 72), 0.5, 0.3)
    for x in (-6.0, 6.4):
        for y in (-4.0, 6.0):
            b.box("Bench leg", (x, y, z_bench - 4.6), (0.4, 0.4, 8.4), frame_paint, bevel=0.02)

    # Laser marker: cabinet base with the slotted work table, column and galvo head.
    anod = b.mat("Marker table anodised", (46, 48, 52), 0.42, 0.65)
    base_dark = b.mat("Marker base enamel", (58, 62, 66), 0.5, 0.2)
    tx0, tx1, ty0, ty1 = TABLE
    b.box("Marker base", ((tx0 + tx1) / 2, (ty0 + ty1) / 2 + 0.2, z_table - TABLE_T - 0.45),
          (tx1 - tx0 + 0.2, ty1 - ty0 + 0.6, 0.9), base_dark, bevel=0.05)  # fmt: skip
    b.box("Marker work table", ((tx0 + tx1) / 2, (ty0 + ty1) / 2, z_table - TABLE_T / 2),
          (tx1 - tx0, ty1 - ty0, TABLE_T), anod, bevel=0.02)  # fmt: skip
    hole = b.mat("Tapped hole shadow", (14, 14, 16), 0.7)
    for i in range(-7, 9):
        for j in range(-7, 7):
            hx, hy = 0.25 + i * 0.6, -0.1 + j * 0.6
            if not (tx0 + 0.15 < hx < tx1 - 0.15 and ty0 + 0.15 < hy < ty1 - 0.15):
                continue
            if BOARD[0] - 0.1 < hx < BOARD[1] + 0.1 and BOARD[2] - 0.1 < hy < BOARD[3] + 0.1:
                continue
            b.cyl("Tapped hole", (hx, hy, z_table + 0.001), 0.04, 0.004, hole, vertices=12)
    scale = b.mat("Engraved scale white", (220, 222, 218), 0.6)
    for k in range(25):
        x = tx0 + 0.4 + k * 0.36
        tick = (0.01, 0.12 if k % 5 else 0.22, 0.002)
        b.box("Scale tick", (x, ty0 + 0.08, z_table + 0.002), tick, scale, bevel=0)
    warn = b.root("Laser warning label", (tx0 + 1.2, ty0 + 0.35, z_table + 0.002))
    tri = [(0.0, 0.2), (-0.175, -0.1), (0.175, -0.1)]
    b.mesh("Warning border", [(x, y, 0.0) for x, y in tri], [(0, 1, 2)], m["black_ptd"], warn)
    inner = [(x * 0.8, y * 0.8 - 0.004, 0.0005) for x, y in tri]
    b.mesh("Warning triangle", inner, [(0, 1, 2)], b.mat("Warning yellow", (236, 196, 24), 0.5),
           warn)  # fmt: skip
    for k in range(8):
        a_ = 2 * math.pi * k / 8
        b.box(
            "Warning starburst ray",
            (0.05 * math.cos(a_), 0.05 * math.sin(a_) + 0.0, 0.001),
            (0.07, 0.008, 0.001),
            m["black_ptd"],
            warn,
            bevel=0,
        ).rotation_euler.z = a_
    ply = b.pbr("Wood048", (214, 190, 150), 0.9)
    bx0, bx1, by0, by1 = BOARD
    b.box("Engraving jig board", ((bx0 + bx1) / 2, (by0 + by1) / 2, z_board - BOARD_T / 2),
          (bx1 - bx0, by1 - by0, BOARD_T), ply, bevel=0.01)  # fmt: skip
    for x in (bx0 + 0.3, bx1 - 0.3):
        for y in (by0 + 0.3, by1 - 0.3):
            b.cyl("Board clamp screw", (x, y, z_board + 0.006), 0.07, 0.012, steel, vertices=16)

    # ---------------------------------------------------------------- pencils
    lacquer = b.mat("Pencil black lacquer", (22, 22, 24), 0.28)
    cedar = b.mat("Pencil cedar", (196, 150, 104), 0.7, noise=0.15)
    graphite = b.mat("Pencil graphite", (52, 52, 56), 0.35, 0.6)
    ferrule = b.mat("Pencil ferrule", (176, 168, 150), 0.3, 0.85)
    eraser = b.mat("Pencil eraser", (226, 120, 124), 0.75, noise=0.2)
    roots = {}
    for p in pencils:
        roots[p.id] = pencil_object(b, p, lacquer, cedar, graphite, ferrule, eraser)

    # ---------------------------------------------------------------- laser bands
    laser_mat = b.mat("Laser preview red", LASER_RGB, 0.5, emission=LASER_EMISSION)
    ring_objs: dict[str, list] = {}
    anchors_ring = {}
    offsets: dict[str, float] = {}
    for e in rings:
        s_full = e.track[RING_FULL]
        cx, cy = xy(s_full["x"], s_full["y"])
        w = band_width(e.geom.params["width"])
        line = rec.entity(e.attrs["target"])
        grow = ring_offset(line.attrs["thickness"], e.geom.params["width"])
        offsets[e.id] = grow
        objs = []
        for f in range(RING_VISIBLE, RING_FULL + 1):
            st_ = e.track[f]
            rx = st_["rx"] * S + grow * ring_scale(f)
            ry = st_["ry"] * S + grow * ring_scale(f)
            ob = band_object(b, f"Laser band {e.id} f{f}", ring_band(cx, cy, rx, ry, w),
                             pencils, z_board, laser_mat)  # fmt: skip
            objs.append(ob)
            last = f == RING_FULL
            ra.set_visible(ob, False, 1)
            ra.set_visible(ob, True, f + 1)
            if not last:
                ra.set_visible(ob, False, f + 2)
        ring_objs[e.id] = objs
        # Near crest of the full band (camera side), on whatever is under it.
        rx1, ry1 = s_full["rx"] * S + grow, s_full["ry"] * S + grow
        ax, ay = cx, cy - (ry1 - w / 2)
        anchors_ring[e.id] = (ax, ay, z_board + surface_z(pencils, ax, ay) + LASER_LIFT)
    for ob in bpy.context.scene.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT"

    # ---------------------------------------------------------------- task envelope
    pts = []
    for p in pencils:
        for u in (0.0, p.length):
            px_, py_ = p.point(u)
            pts.append(Vector((px_, py_, z_board + p.axis_z(u) + p.a)))
            pts.append(Vector((px_, py_, z_board)))
    for e in rings:
        s_full = e.track[RING_FULL]
        cx, cy = xy(s_full["x"], s_full["y"])
        rx1, ry1 = s_full["rx"] * S + offsets[e.id], s_full["ry"] * S + offsets[e.id]
        for k in range(24):
            t = 2 * math.pi * k / 24
            pts.append(Vector((cx + rx1 * math.cos(t), cy + ry1 * math.sin(t), z_board)))
    ex0 = min(v.x for v in pts)
    ex1 = max(v.x for v in pts)
    ey0 = min(v.y for v in pts)
    ey1 = max(v.y for v in pts)

    # ---------------------------------------------------------------- light and view
    world = bpy.data.worlds.new("Workshop environment")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.42, 0.43, 0.44, 1)
    bg.inputs["Strength"].default_value = 0.3 * (1 + rng.uniform(-0.08, 0.08))
    hdri = b.ASSETS / "hdri" / "art_studio_2k.hdr"
    if hdri.exists():
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri), check_existing=True)
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    centre = ((ex0 + ex1) / 2, (ey0 + ey1) / 2)
    b.area("Overhead softbox", (centre[0], centre[1], 9.0), 900 * (1 + rng.uniform(-0.06, 0.06)),
           7.0, (centre[0], centre[1], 0), (1, 0.98, 0.95))  # fmt: skip
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV

    # Camera: oblique from the front. The task envelope (never less than the canvas, so
    # every clip frames the same bed) fills the lower part of the frame; the top band shows
    # the machine behind the board. A short search over the aim point picks the closest
    # camera that keeps every margin.
    mx0, mx1 = min(v.x for v in pts), max(v.x for v in pts)
    my0, my1 = min(v.y for v in pts), max(v.y for v in pts)
    hx_ = max(MIN_ENVELOPE, mx1 - mx0) / 2
    hy_ = max(MIN_ENVELOPE, my1 - my0) / 2
    for x in ((mx0 + mx1) / 2 - hx_, (mx0 + mx1) / 2 + hx_):
        for y in ((my0 + my1) / 2 - hy_, (my0 + my1) / 2 + hy_):
            pts.append(Vector((x, y, z_board)))
    el = math.radians(CAM_ELEV)
    direction = Vector((0.0, -math.cos(el), math.sin(el)))
    cam = b.camera((0.0, -10.0, 10.0), (0.0, 0.0, 0.0), CAM_LENS)
    cam.data.sensor_width = 36
    cam.data.clip_end = 300
    scene = bpy.context.scene
    ml, mr, mb, mt = MARGINS

    def fits(target, dist: float) -> bool:  # noqa: ANN001
        cam.location = target + direction * dist
        cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        for v in pts:
            q = world_to_camera_view(scene, cam, v)
            if not (ml <= q.x <= 1 - mr and mb <= q.y <= 1 - mt and q.z > 0):
                return False
        return True

    def closest(target) -> float | None:  # noqa: ANN001
        lo, hi = 2.0, 80.0
        if not fits(target, hi):
            return None
        for _ in range(32):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if fits(target, mid) else (mid, hi)
        return hi

    cxe = (min(v.x for v in pts) + max(v.x for v in pts)) / 2
    cye = (min(v.y for v in pts) + max(v.y for v in pts)) / 2
    best = None
    for k in range(14):
        tgt = Vector((cxe, cye + 0.25 * k, z_board))
        d = closest(tgt)
        if d is not None and (best is None or d < best[0]):
            best = (d, tgt)
    assert best is not None, "task envelope does not fit the frame"
    hi, target = best
    fits(target, hi)
    bpy.context.view_layer.update()
    head_z = place_head(b, m, scene, cam, z_table, pts)

    # ---------------------------------------------------------------- context props
    keepout = [p.footprint() for p in pencils]
    for e in rings:
        s_full = e.track[RING_FULL]
        cx, cy = xy(s_full["x"], s_full["y"])
        rx1, ry1 = s_full["rx"] * S + offsets[e.id], s_full["ry"] * S + offsets[e.id]
        keepout.append((cx - rx1, cx + rx1, cy - ry1, cy + ry1))
    placed = place_props(b, m, rng, keepout, z_table, z_board, scene, cam)

    # ---------------------------------------------------------------- anchors
    def pencil_anchor(p: Pencil):
        u = p.length / 2
        px_, py_ = p.point(u)
        point = (px_, py_, z_board + p.axis_z(u) + p.a)
        return lambda f: point

    anchors = {p.id: pencil_anchor(p) for p in pencils}
    for rid, pt in anchors_ring.items():
        anchors[rid] = (lambda q: lambda f: q)(pt)

    def key(f: int) -> str:
        if f < RING_VISIBLE:
            return "off"
        return "g%02d" % min(f, RING_FULL)

    return Built(
        camera=cam,
        entity_objects={
            **{p.id: [roots[p.id]] for p in pencils},
            **{rid: objs for rid, objs in ring_objs.items()},
        },  # fmt: skip
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            "identity_entities": [],
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "scale_world_per_px": S,
            "camera_elevation_deg": CAM_ELEV,
            "camera_distance": round(hi, 3),
            "laser_head_z": head_z,
            "ring_offset_mm": {k: round(v * 100, 2) for k, v in offsets.items()},
            "horizontal": [e.attrs["target"] for e in rings],
            "stacked": [p.id for p in pencils if p.slope != 0.0],
            "pencil_d_mm": {p.id: round(p.a * 200, 2) for p in pencils},
            "props": placed,
        },
        state_key=key,
    )


def pencil_object(b, p: Pencil, lacquer, cedar, graphite, ferrule, eraser):  # noqa: ANN001, ANN201
    """A hexagonal pencil along its axis: lacquered body, sharpened cedar cone with a
    graphite point, and (seeded) a crimped ferrule with an eraser, else a cut end."""
    a = p.a
    side = 2 * a / math.sqrt(3)
    # local (v, w) corners: at +-side on the axis, so a flat face lies down (w = -a)
    hexv = [(side * math.cos(math.radians(60 * k)), side * math.sin(math.radians(60 * k)))
            for k in range(6)]  # fmt: skip
    root = b.root(f"Pencil {p.id}")

    def place(u: float, v: float, w: float) -> tuple[float, float, float]:
        px_, py_ = p.point(u, v)
        return (px_, py_, p.axis_z(u) + w)

    cone0 = CONE_LEN if p.tip_at_start else 0.0
    cone1 = p.length if p.tip_at_start else p.length - CONE_LEN
    end_len = (FERRULE_LEN + ERASER_LEN) if p.eraser else 0.0
    if p.tip_at_start:
        body0, body1 = cone0, p.length - end_len
    else:
        body0, body1 = end_len, cone1
    # Lacquered hex body.
    verts = [place(u, v, w) for u in (body0, body1) for v, w in hexv]
    faces = [(k, (k + 1) % 6, 6 + (k + 1) % 6, 6 + k) for k in range(6)]
    body = b.mesh(f"Pencil {p.id} lacquered body", verts, faces, lacquer, root)
    # Sharpened cone: hex at the body end, round towards the point (scalloped look).
    n = 24
    tip_u = 0.0 if p.tip_at_start else p.length
    base_u = cone0 if p.tip_at_start else cone1
    sgn = 1.0 if p.tip_at_start else -1.0
    rings_ = []
    for frac in (0.0, 0.25, 0.55, 1.0):
        u = base_u - sgn * frac * (CONE_LEN - TIP_LEN)
        r = a + (TIP_R - a) * frac
        loop = []
        for k in range(n):
            t = 2 * math.pi * k / n
            # blend from the hex outline (frac 0) to a circle
            hx = _hex_radius(a, t) if frac == 0.0 else r
            loop.append(place(u, hx * math.cos(t), hx * math.sin(t)))
        rings_.append(loop)
    verts = [v for loop in rings_ for v in loop]
    faces = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k)
             for i in range(len(rings_) - 1) for k in range(n)]  # fmt: skip
    cone = b.mesh(f"Pencil {p.id} cedar cone", verts, faces, cedar, root)
    for poly in cone.data.polygons:
        poly.use_smooth = True
    # Graphite point.
    gverts = [place(base_u - sgn * (CONE_LEN - TIP_LEN), TIP_R * math.cos(2 * math.pi * k / 12),
                    TIP_R * math.sin(2 * math.pi * k / 12)) for k in range(12)]  # fmt: skip
    gverts.append(place(tip_u, 0.0, 0.0))
    gfaces = [(k, (k + 1) % 12, 12) for k in range(12)]
    b.mesh(f"Pencil {p.id} graphite point", gverts, gfaces, graphite, root)
    # Back end: ferrule + eraser, or a cut end showing the wood and the lead.
    back_u = p.length if p.tip_at_start else 0.0
    inward = -1.0 if p.tip_at_start else 1.0
    if p.eraser:
        f0 = back_u + inward * (FERRULE_LEN + ERASER_LEN)
        f1 = back_u + inward * ERASER_LEN
        _round(b, f"Pencil {p.id} ferrule", p, f0, f1, a * 1.02, ferrule, root, grooves=True)
        _round(b, f"Pencil {p.id} eraser", p, f1, back_u, a * 0.93, eraser, root)
    else:
        cap = [place(back_u, v, w) for v, w in hexv]
        b.mesh(f"Pencil {p.id} cut end", cap, [tuple(range(6))], cedar, root)
        core = [place(back_u + inward * -0.0005, 0.011 * math.cos(2 * math.pi * k / 10),
                      0.011 * math.sin(2 * math.pi * k / 10)) for k in range(10)]  # fmt: skip
        b.mesh(f"Pencil {p.id} lead end", core, [tuple(range(10))], graphite, root)
    del body
    return root


def _hex_radius(a: float, t: float) -> float:
    """Radius of a hexagon (apothem ``a``, a flat face at -w) along local angle ``t``."""
    step = math.pi / 3
    phi = (t - math.pi / 2) % step - step / 2
    return a / math.cos(phi)


def _round(b, name, p: Pencil, u0, u1, r, material, parent, grooves=False):  # noqa: ANN001, ANN201
    """A round sleeve along the pencil axis from u0 to u1 (ferrule or eraser)."""
    n = 20
    us = [u0, u1] if not grooves else [u0 + (u1 - u0) * k / 6 for k in range(7)]
    rr = [r if not grooves or k not in (2, 4) else r * 0.94 for k in range(len(us))]
    loops = []
    for u, rad in zip(us, rr):
        loop = []
        for k in range(n):
            t = 2 * math.pi * k / n
            px_, py_ = p.point(u, rad * math.cos(t))
            loop.append((px_, py_, p.axis_z(u) + rad * math.sin(t)))
        loops.append(loop)
    verts = [v for loop in loops for v in loop]
    faces = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k)
             for i in range(len(loops) - 1) for k in range(n)]  # fmt: skip
    faces += [tuple(range(n)), tuple(range((len(loops) - 1) * n, len(loops) * n))]
    ob = b.mesh(name, verts, faces, material, parent)
    for poly in ob.data.polygons:
        poly.use_smooth = len(poly.vertices) == 4
    return ob


def band_object(b, name, band, pencils, z_board, material):  # noqa: ANN001, ANN201
    """A draped emissive band: quads between the outer and inner edge points, each vertex at
    the height of the surface under it; quads that would bridge a height step (a pencil's
    flank) are left out, so the light lies on the board and on the pencil tops."""
    verts, faces = [], []
    zs = []
    for (ox, oy), (ix, iy) in band:
        zo = surface_z(pencils, ox, oy)
        zi = surface_z(pencils, ix, iy)
        verts.append((ox, oy, z_board + zo + LASER_LIFT))
        verts.append((ix, iy, z_board + zi + LASER_LIFT))
        zs.append((zo, zi))
    n = len(band)
    step = 0.012  # 1.2 mm: anything taller is a pencil flank, not a surface
    for k in range(n):
        j = (k + 1) % n
        zk, zj = zs[k], zs[j]
        hs = [zk[0], zk[1], zj[0], zj[1]]
        if max(hs) - min(hs) > step:
            continue
        faces.append((2 * k, 2 * j, 2 * j + 1, 2 * k + 1))
    return b.mesh(name, verts, faces, material)


def place_head(b, m, scene, cam, z_table, pts):  # noqa: ANN001, ANN201
    """The marker's column and laser head behind the board, in the frame's top band.

    The head sits behind the board's back edge, tilted down at the bed; its height is the
    highest of a few candidates whose projection lies inside the frame and above every
    task point (so it hides nothing). Returns the head height above the table (world).
    """
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    top_task = max(world_to_camera_view(scene, cam, v).y for v in pts)
    hx, hy = 0.0, BOARD[3] + 0.9
    chosen = None
    for hz in (4.2, 3.6, 3.0, 2.6, 2.2, 1.9, 1.6):
        corners = [Vector((hx + dx, hy + dy, z_table + hz + dz)) for dx in (-0.6, 0.6)
                   for dy in (-0.6, 0.6) for dz in (-0.55, 0.55)]  # fmt: skip
        qs = [world_to_camera_view(scene, cam, c) for c in corners]
        if all(0.02 < q.x < 0.98 and top_task + 0.01 < q.y < 0.985 for q in qs):
            chosen = hz
            break
    if chosen is None:
        chosen = 1.6
    col = b.mat("Column extrusion", (176, 180, 184), 0.35, 0.8)
    cx_ = hx - 2.4
    h_col = chosen + 1.4 + TABLE_T  # stands on the base cabinet behind the work table
    b.box("Marker column", (cx_, hy + 0.5, z_table - TABLE_T + h_col / 2), (0.6, 0.6, h_col), col,
          bevel=0.03)  # fmt: skip
    for k in range(int((chosen + 1.2) / 0.3)):
        b.box("Column slot", (cx_, hy + 0.19, z_table + 0.2 + k * 0.3), (0.12, 0.02, 0.18),
              m["black_ptd"], bevel=0)  # fmt: skip
    b.box("Lift carriage", (cx_, hy + 0.05, z_table + chosen), (0.8, 0.4, 0.9), m["black_ptd"],
          bevel=0.04)  # fmt: skip
    b.box("Head arm", (cx_ / 2, hy, z_table + chosen + 0.1), (abs(cx_) + 0.4, 0.45, 0.4),
          m["black_ptd"], bevel=0.04)  # fmt: skip
    head = b.root("Laser head", (hx, hy, z_table + chosen))
    head.rotation_euler.x = math.radians(-28)
    b.box("Galvo housing", (0, 0, 0), (1.1, 1.0, 0.9), m["black_ptd"], head, bevel=0.07)
    b.box("Housing label", (0, -0.501, 0.15), (0.5, 0.004, 0.18), b.mat("Warning yellow",
          (236, 196, 24), 0.5), head, bevel=0)  # fmt: skip
    b.cyl("F-theta lens", (0, -0.15, -0.55), 0.27, 0.22, m["chrome"], head, vertices=32)
    b.cyl("Lens ring", (0, -0.15, -0.68), 0.29, 0.06, m["black_ptd"], head, vertices=32)
    b.cyl("Pilot aperture", (0.38, -0.15, -0.47), 0.05, 0.05, b.mat("Pilot diode lens",
          (120, 20, 18), 0.1), head, vertices=16)  # fmt: skip
    cable = [(cx_, hy + 0.6, z_table + chosen + 0.6), (cx_ - 0.6, hy + 1.0, z_table + chosen * 0.5),
             (cx_ - 0.6, hy + 1.0, z_table + 0.05)]  # fmt: skip
    b.tube("Head cable", cable, 0.05, m["black"])
    # Fume extractor on the workbench behind the machine base, hose to the head.
    z_bench = z_table - TABLE_T - 0.9
    fx, fy = 2.2, TABLE[3] + 1.25
    b.box("Fume extractor", (fx, fy, z_bench + 1.1), (1.8, 1.1, 2.2), b.mat(
          "Extractor grey enamel", (150, 156, 160), 0.45), bevel=0.06)  # fmt: skip
    b.box("Extractor filter grille", (fx, fy - 0.56, z_bench + 1.3), (1.3, 0.02, 1.0),
          m["black_ptd"], bevel=0)  # fmt: skip
    b.cyl("Extractor switch", (fx + 0.6, fy - 0.57, z_bench + 1.9), 0.06, 0.04, m["red"],
          axis="Y")  # fmt: skip
    b.tube("Extraction hose", [(fx - 0.6, fy - 0.3, z_bench + 2.2), (fx - 1.2, fy - 0.6,
           z_bench + 2.6), (0.7, hy - 0.2, z_table + chosen + 0.3)], 0.13,
           b.mat("Hose grey", (96, 100, 104), 0.6, noise=0.4))  # fmt: skip
    return round(chosen, 2)


def place_props(b, m, rng, keepout, z_table, z_board, scene, cam):  # noqa: ANN001, ANN201, C901
    """Context props on the board or marker table, inside the camera view and clear of every
    task object (pencil footprints and full laser ellipses, ``keepout``) by a pad that keeps
    their height from hiding anything behind them.

    A small layout solver: candidate spots on a grid, kept when the prop's whole footprint
    projects inside the frame, lies on one support (board or table) and stays out of every
    keep-out box; each prop takes a free spot near the work (a preferred gap to the nearest
    task object, seeded tie-break). No elongated props: a ruler or fence would read as one
    more line. Returns the props placed.
    """
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    bx0, bx1, by0, by1 = BOARD
    tx0, tx1, ty0, ty1 = TABLE
    taken: list[tuple[float, float, float, float]] = []

    def support(x: float, y: float) -> float | None:
        if bx0 + 0.05 < x < bx1 - 0.05 and by0 + 0.05 < y < by1 - 0.05:
            return z_board
        if tx0 + 0.05 < x < tx1 - 0.05 and ty0 + 0.05 < y < ty1 - 0.05:
            if bx0 - 0.05 < x < bx1 + 0.05 and by0 - 0.05 < y < by1 + 0.05:
                return None  # straddles the board edge
            return z_table
        return None

    def spot(hw: float, hd: float, h: float) -> tuple[float, float, float] | None:
        pad = 0.2 + h / math.tan(math.radians(CAM_ELEV))
        best = None
        for i in range(-30, 31):
            for j in range(-30, 31):
                x, y = i * 0.2, j * 0.2
                box = (x - hw, x + hw, y - hd, y + hd)
                gap = min(max(k[0] - box[1], box[0] - k[1], k[2] - box[3], box[2] - k[3])
                          for k in keepout)  # fmt: skip
                if gap < pad:
                    continue
                if any(not (box[1] < t[0] or box[0] > t[1] or box[3] < t[2] or box[2] > t[3])
                       for t in taken):  # fmt: skip
                    continue
                zs = {support(cx, cy) for cx in (box[0], box[1]) for cy in (box[2], box[3])}
                if len(zs) != 1 or None in zs:
                    continue
                z = zs.pop()
                ok = True
                for cx in (box[0], box[1]):
                    for cy in (box[2], box[3]):
                        for cz in (z, z + h):
                            q = world_to_camera_view(scene, cam, Vector((cx, cy, cz)))
                            if not (0.03 < q.x < 0.97 and 0.03 < q.y < 0.97):
                                ok = False
                if not ok:
                    continue
                score = -abs(gap - pad - 0.4) + rng.uniform(0, 0.3)
                if best is None or score > best[0]:
                    best = (score, x, y, z)
        if best is None:
            return None
        _, x, y, z = best
        taken.append((x - hw - 0.1, x + hw + 0.1, y - hd - 0.1, y + hd + 0.1))
        return x, y, z

    placed = []
    s = spot(0.5, 0.42, 0.95)
    if s:
        x, y, z = s
        mug = b.root("Coffee mug", (x, y, z))
        mug.rotation_euler.z = math.radians(rng.uniform(-40, 40))
        glaze = b.mat("Mug glaze", (40, 72, 110), 0.25)
        K = __import__("kits")
        K.annulus("Mug wall", 0.37, 0.42, 0.0, 0.95, glaze, mug, n=40)
        b.cyl("Mug base", (0, 0, 0.03), 0.4, 0.06, glaze, mug, vertices=40)
        b.cyl("Coffee", (0, 0, 0.8), 0.375, 0.01, b.mat("Coffee", (46, 28, 16), 0.15), mug,
              vertices=40)  # fmt: skip
        b.torus("Mug handle", (0.5, 0, 0.5), 0.2, 0.04, glaze, mug, axis="Y")
        placed.append("coffee mug")
    s = spot(0.28, 0.3, 0.36)
    if s:
        x, y, z = s
        sh = b.root("Desk sharpener", (x, y, z))
        b.box("Sharpener body", (0, 0, 0.18), (0.42, 0.48, 0.36), b.mat("Sharpener red enamel",
              (150, 34, 30), 0.4), sh, bevel=0.04)  # fmt: skip
        b.cyl("Sharpener crank", (0.26, 0, 0.26), 0.03, 0.12, m["steel"], sh, axis="X")
        b.cyl("Crank knob", (0.32, 0.1, 0.26), 0.04, 0.12, m["black"], sh, axis="Y")
        b.cyl("Sharpener mouth", (-0.22, 0, 0.2), 0.05, 0.02, m["black"], sh, axis="X")
        b.cyl("Shavings drawer pull", (0, -0.25, 0.08), 0.03, 0.03, m["chrome"], sh, axis="Y")
        placed.append("desk sharpener")
    s = spot(0.4, 0.33, 0.32)
    if s:
        x, y, z = s
        c = b.root("Pencil carton", (x, y, z))
        c.rotation_euler.z = math.radians(rng.uniform(-8, 8))
        b.box("Carton", (0, 0, 0.16), (0.75, 0.6, 0.32), m["kraft"], c, bevel=0.01)
        b.box("Carton label", (0, -0.301, 0.17), (0.42, 0.004, 0.16), m["paperwhite"], c, bevel=0)
        b.box("Carton tape", (0, 0, 0.321), (0.76, 0.1, 0.002), b.mat("Packing tape",
              (190, 150, 90), 0.3), c, bevel=0)  # fmt: skip
        placed.append("pencil carton")
    s = spot(0.3, 0.3, 0.05)
    if s:
        x, y, z = s
        t = b.root("Masking tape roll", (x, y, z))
        K = __import__("kits")
        K.annulus("Tape roll", 0.17, 0.28, 0.0, 0.18, b.mat("Masking tape crepe", (214, 196, 150),
                  0.8, noise=0.2), t, n=32)  # fmt: skip
        K.annulus("Tape core", 0.15, 0.17, 0.0, 0.18, m["kraft"], t, n=32)
        placed.append("masking tape")
    # Marker controller beside the machine (off the table): E-stop and key switch.
    c = b.root("Marker controller", (TABLE[1] + 0.7, 1.4, z_table - TABLE_T - 0.9))
    b.box("Controller case", (0, 0, 0.7), (0.9, 1.6, 1.4), m["black_ptd"], c, bevel=0.05)
    b.cyl("E-stop collar", (-0.46, -0.3, 1.0), 0.13, 0.06, b.mat("E-stop yellow", (230, 190, 30),
          0.45), c, axis="X")  # fmt: skip
    b.cyl("E-stop button", (-0.5, -0.3, 1.0), 0.09, 0.08, m["red"], c, axis="X")
    b.cyl("Key switch", (-0.46, 0.25, 1.0), 0.05, 0.04, m["chrome"], c, axis="X")
    b.cyl("Power lamp", (-0.46, 0.5, 1.0), 0.035, 0.03, b.mat("Power lamp green", (40, 200, 60),
          0.3, emission=3), c, axis="X")  # fmt: skip
    return placed
