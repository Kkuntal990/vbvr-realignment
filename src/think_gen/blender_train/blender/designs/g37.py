"""G-37 training design (new, no eval card): lit windows on a hotel facade at dusk.

The source: an N x N grid (N = 8-12) whose left half holds a random scatter of 5-15 filled
cells; every mirrored cell on the right half fades in at once over 2.4 s (frames 4.3-42.8 of
48). The natural scene must let something appear gradually in exactly the mirrored cells,
simultaneously, with no actor, while every candidate cell is present and blank from frame 0.

Concepts considered (plan 6.3; physical plausibility decides):

1. **Ceramic mosaic restoration (seed, setting S22).** Tesserae on a conservator's panel; the
   missing mirrored tesserae appear. Rejected: a tessera cannot appear by itself. Placing
   5-15 of them at once needs a hand or a manipulator (no hands; a pick-and-place head would
   cover the panel), and a tessera that fades in or drops in unsupported is an animation, not
   physics. "Virtual restoration" by projecting the missing colours onto neutral fills was
   also rejected: projected light on mortar never matches a glazed tessera (one paint would
   read as two) and the beam spills over the blank cells.
2. **Backlit glass-block feature wall.** RGB lamps behind glass blocks of a bar wall; the
   mirrored blocks' lamps dim up. Physically sound (a dimmer ramps every lamp linearly and
   together; unlit blocks are the blank carriers), but its look - a wall of glowing tiles -
   is the sibling's (G-38 lit floor panels), so the two families would not differ.
3. **Hotel facade at dusk (chosen).** An N-storey, N-bay brick hotel seen across the street
   at blue hour. Every grid cell is a window with drawn blinds; the scatter is the set of lit
   rooms on the left wing; the mirrored rooms' lights come on together on a dimmer (hotels
   light rooms to form facade patterns). Windows are real, every one is present and dark
   from frame 0, nothing moves, and a light fading up over 2.4 s is ordinary. A random
   scatter of lit rooms is exactly what a facade looks like.

Separation: the Out-of-Domain symmetry design O-49 is a Reversi board with black discs on a
workshop bench under a top-down camera; nothing here is a board, disc, bench or game. Other
Out-of-Domain cards checked for overlap (none use a building facade or street at dusk): O-56
metal pattern board in a kitchen, G-250 quilting templates, G-221 framed canvas, G-206
birdhouse front, G-169 lawn yard. Sibling G-38 is an LED stage floor in a television studio
(indoor, a floor seen from above, theatre hardware), not a building.

Mapping (record -> world, metres): bay pitch ``P`` both ways, so grid cells stay square; cell
``[r, c]`` is the window of bay ``c`` (x = (c + 0.5 - N/2) P) on storey ``N - 1 - r`` above the
ground floor; the mirror axis is x = 0, the building's centre line (central entrance and
canopy below, a raised parapet panel above; for odd N the centre bay, which never holds a
lit room in 10,000 clips, is the bay on the axis). The record's diagram furniture (grid
lines, dashed axis) has no counterpart; the axis is the facade's own symmetry.

Colour: every lit window glows in the clip colour's hue at fixed lamp brightness (the colour
scaled so its largest channel is ``LAMP_MAX``): a lamp has a colour and a brightness, and a
dark source colour (min channel 50) would otherwise read as an unlit window at dusk. All lit
windows share one emission, so they keep one identity; the Standard view keeps the displayed
colour on the emission (no AgX desaturation). Unlit windows are dark blinds behind glass.

Camera: a horizontal view from across the street with an architectural shift lens (verticals
stay vertical), yawed ``YAW_DEG`` to one side (seeded sign), fitted so the grid plus the
ground-floor top and the parapet fill the frame; at N = 12 a window spans about 28 px at 512^2.
Street lamps, trees and neighbouring buildings stand beyond the facade's edges; parked cars and
the entrance canopy below the first storey, so nothing covers a window.

Nuisance variation (seeded): yaw side and size, camera height, brick tint, sky tint.

Probe findings, fixed: g37-probe1 framed the facade one storey too low (the lens shift was
applied with Blender's opposite sign, so the top storeys left the frame); one clip's lit
windows read 0.035 apart in chromaticity (the bound) because the afterglow and sky lit a
grey blind under the emission - every pane now has a near-black base (``PANE_BASE``); the
ground-floor glazing read as beige panels and got bronze shopfront frames. g37-probe2: 8/8.
"""

from __future__ import annotations

import math

import bpy
import render_designs as b
import stage as st
from review_objects import surface
from review_street_signals import sedan

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-37"
VERSION = "g37-v1"
P = 3.0  # bay pitch = storey height (m)
OPEN_W, OPEN_H = 2.4, 2.3  # window opening
WALL_D = 0.45
PANE_Y = 0.24
GROUND = 4.5  # ground-floor height (top of the string course)
END = 1.5  # end piers beyond the outer bays
LAMP_MAX = 235  # sRGB value of the largest channel of a lit window
LAMP_STRENGTH = 0.92  # emission strength; Standard view at 0 EV displays ~ the lamp colour
# Every pane (unlit, lit, on the dimmer) shares this near-black base and low specular, so a
# lit window shows its emission alone: g37-probe1 measured lit windows of one colour 0.035
# apart in chromaticity (bound 0.035) where the afterglow and sky added to a brighter base.
# The mirrored panes differ from unlit ones only in emission, so frame 0 shows no answer.
PANE_BASE = (10, 11, 13)
PANE_SPECULAR = 0.12
LENS = 50.0
SENSOR = 36.0
YAW_DEG = 10.0
# Share of the frame the fitted region fills: N = 12 needs the whole frame for a 24 px
# window; smaller grids leave room for the surroundings.
FILL = {8: 0.76, 9: 0.8, 10: 0.84, 11: 0.89, 12: 0.94}
PROMPT_RULES = [
    (
        "a grid with a random scatter pattern on the left half",
        "a hotel facade at dusk whose windows form a grid; lit windows make a random scatter "
        "pattern on the left half",
    ),
    ("across the vertical axis", "across the building's vertical centre line"),
]


def lamp_rgb(color: list[int] | tuple[int, ...]) -> tuple[int, int, int]:
    """The clip colour's hue at lamp brightness (largest channel ``LAMP_MAX``)."""
    k = LAMP_MAX / max(max(color), 1)
    return tuple(int(round(min(255, v * k))) for v in color[:3])  # type: ignore[return-value]


def cell_xz(r: int, c: int, n: int) -> tuple[float, float]:
    """World x, z of the centre of grid cell ``[r, c]`` (row 0 = top storey)."""
    return (c + 0.5 - n / 2) * P, GROUND + (n - 1 - r + 0.5) * P


def facade_top(n: int) -> float:
    """Height of the top of the window zone (start of the cornice)."""
    return GROUND + n * P


def roi(n: int) -> list[tuple[float, float, float]]:
    """World points the camera must contain: grid, ground-floor top, parapet."""
    half = n * P / 2 + 0.6
    z0, z1 = GROUND - 2.6, facade_top(n) + 2.3
    return [(x, 0.0, z) for x in (-half, half) for z in (z0, z1)]


def project(
    p: tuple[float, float, float],
    cam: tuple[float, float, float],
    yaw: float,
    shift: tuple[float, float],
    size: int = 512,
) -> tuple[float, float]:
    """Pixel (x right, y down) of world point ``p`` for the level, yawed shift camera.

    The camera looks along (-sin yaw, cos yaw, 0) with z up; Blender's square sensor fit.
    """
    vx, vy, vz = p[0] - cam[0], p[1] - cam[1], p[2] - cam[2]
    right = (math.cos(yaw), math.sin(yaw))
    fwd = (-math.sin(yaw), math.cos(yaw))
    xc = vx * right[0] + vy * right[1]
    zc = vx * fwd[0] + vy * fwd[1]
    k = LENS / SENSOR
    # Blender's lens shift moves the frustum: a positive shift moves the picture the other way.
    u = 0.5 + k * xc / zc - shift[0]
    v = 0.5 + k * vz / zc - shift[1]
    return u * size, (1 - v) * size


def fit_camera(n: int, yaw: float, z_cam: float) -> tuple[tuple[float, float, float], tuple]:
    """Camera location and lens shift that fit :func:`roi` to ``FILL`` of the frame."""
    pts = roi(n)
    d = 3.0 * n * P
    shift = (0.0, 0.0)
    for _ in range(12):
        cam = (d * math.sin(yaw), -d * math.cos(yaw), z_cam)
        uv = [project(p, cam, yaw, shift, 1) for p in pts]
        us, vs = [q[0] for q in uv], [1 - q[1] for q in uv]
        span = max(max(us) - min(us), max(vs) - min(vs))
        d *= span / FILL[n]
        shift = (
            shift[0] + ((max(us) + min(us)) / 2 - 0.5),
            shift[1] + ((max(vs) + min(vs)) / 2 - 0.5),
        )
    cam = (d * math.sin(yaw), -d * math.cos(yaw), z_cam)
    return cam, shift


def _box(cx: float, cy: float, cz: float, sx: float, sy: float, sz: float) -> tuple:
    return (cx, cy, cz, sx, sy, sz)


def boxes_mesh(name: str, boxes: list[tuple], material, parent=None):  # noqa: ANN001, ANN201
    """One mesh object made of many axis-aligned boxes (centre, size), outward normals."""
    verts, faces = [], []
    quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (3, 0, 4, 7), (1, 2, 6, 5)]
    for cx, cy, cz, sx, sy, sz in boxes:
        o = len(verts)
        for dz in (-1, 1):
            for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                verts.append((cx + dx * sx / 2, cy + dy * sy / 2, cz + dz * sz / 2))
        faces.extend(tuple(o + i for i in q) for q in quads)
    return b.mesh(name, verts, faces, material, parent)


def window_parts(x: float, z: float) -> dict[str, list[tuple]]:
    """Boxes of one window: pane (blind behind glass), frame bars, curtains, sill."""
    w, h = OPEN_W, OPEN_H
    t, fy = 0.08, PANE_Y - 0.05
    frame = [
        _box(x, fy, z + h / 2 - t / 2, w, 0.07, t),
        _box(x, fy, z - h / 2 + t / 2, w, 0.07, t),
        _box(x - w / 2 + t / 2, fy, z, t, 0.07, h),
        _box(x + w / 2 - t / 2, fy, z, t, 0.07, h),
        _box(x, fy, z, 0.07, 0.07, h),  # central mullion
        _box(x, fy, z + h * 0.22, w, 0.07, 0.06),  # transom under the top lights
    ]
    curtain_w = 0.3
    curtains = [
        _box(x - w / 2 + t + curtain_w / 2, PANE_Y - 0.02, z - 0.04, curtain_w, 0.03, h - 0.25),
        _box(x + w / 2 - t - curtain_w / 2, PANE_Y - 0.02, z - 0.04, curtain_w, 0.03, h - 0.25),
    ]
    return {
        "pane": [_box(x, PANE_Y, z, w, 0.02, h)],
        "frame": frame,
        "curtains": curtains,
        "sill": [_box(x, 0.02, z - h / 2 - 0.045, w + 0.26, 0.32, 0.09)],
    }


def pane_material(name: str, rgb: tuple[int, int, int] | None):  # noqa: ANN201
    """Drawn blind behind glass; ``rgb`` adds the room light (emission) in that colour."""
    m = b.mat(name, PANE_BASE, 0.38)
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Specular IOR Level"].default_value = PANE_SPECULAR
    if rgb is not None:
        bs.inputs["Emission Color"].default_value = b.rgba(rgb)
        bs.inputs["Emission Strength"].default_value = LAMP_STRENGTH
    return m


def sky_world(rng) -> None:  # noqa: ANN001
    """Blue-hour sky: warm horizon to deep blue zenith (world vector z)."""
    world = bpy.data.worlds.new("Blue hour sky")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    hue = rng.uniform(-0.03, 0.03)
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, (0.34 + hue, 0.17, 0.10, 1)
    els[1].position, els[1].color = 0.45, (0.010, 0.022, 0.085, 1)
    mid = els.new(0.12)
    mid.color = (0.11, 0.075, 0.16, 1)
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0


def dusk_lights(rng) -> None:  # noqa: ANN001
    """Afterglow from the front-left and a faint cool fill; values are irradiances (sun)."""
    for name, energy, rot, color in (
        ("Afterglow", 1.35, (math.radians(72), 0.0, math.radians(-28)), (1.0, 0.78, 0.66)),
        ("Sky fill", 0.35, (math.radians(35), 0.0, math.radians(40)), (0.62, 0.72, 1.0)),
    ):
        dat = bpy.data.lights.new(name, "SUN")
        dat.energy = energy * rng.uniform(0.92, 1.08)
        dat.color = color
        dat.angle = math.radians(8)
        ob = bpy.data.objects.new(name, dat)
        bpy.context.scene.collection.objects.link(ob)
        ob.rotation_euler = rot


def build_facade(n: int, m: dict, brick, rng) -> dict:  # noqa: ANN001, C901
    """Wall, ground floor, cornice, parapet; returns key heights."""
    gw = n * P
    top = facade_top(n)
    piers, spandrels = [], []
    for k in range(n + 1):
        xk = (k - n / 2) * P
        x0, x1 = xk - (P - OPEN_W) / 2, xk + (P - OPEN_W) / 2
        if k == 0:
            x0 = xk - END
        if k == n:
            x1 = xk + END
        piers.append(_box((x0 + x1) / 2, WALL_D / 2, (GROUND + top) / 2, x1 - x0, WALL_D, gw))
    sp = (P - OPEN_H) / 2
    for c in range(n):
        xc = (c + 0.5 - n / 2) * P
        for j in range(n + 1):
            zj = GROUND + j * P
            z0, z1 = max(GROUND, zj - sp), min(top, zj + sp)
            spandrels.append(_box(xc, WALL_D / 2, (z0 + z1) / 2, OPEN_W, WALL_D, z1 - z0))
    boxes_mesh("Brick hotel facade piers and spandrels", piers + spandrels, brick)
    stone = b.mat("Cream cast stone", (196, 188, 168), 0.78)
    half = gw / 2 + END
    boxes_mesh(
        "Cast stone string course and cornice",
        [
            _box(0, WALL_D / 2 - 0.06, GROUND - 0.15, 2 * half + 0.2, WALL_D + 0.12, 0.3),
            _box(0, WALL_D / 2 - 0.18, top + 0.25, 2 * half + 0.5, WALL_D + 0.36, 0.5),
            _box(0, WALL_D / 2, top + 0.95, 2 * half, WALL_D, 0.9),  # parapet
            _box(0, WALL_D / 2 - 0.05, top + 1.75, 2 * P, WALL_D + 0.1, 0.7),  # centre panel
            _box(0, WALL_D / 2 - 0.12, top + 2.15, 2 * P + 0.3, WALL_D + 0.24, 0.12),
        ],
        stone,
    )
    b.box(
        "Hotel roof slab", (0, WALL_D + 6, top + 0.3), (2 * half, 12, 0.6), m["concrete"], bevel=0
    )
    b.box("Hotel building body", (0, WALL_D + 6.5, top / 2), (2 * half, 13, top), brick, bevel=0)
    # Ground floor: granite piers on the bay rhythm, warm lobby glazing, central entrance.
    granite = b.mat("Polished dark granite cladding", (58, 58, 62), 0.3)
    lobby = b.mat("Warm lobby glazing", (18, 17, 16), 0.12)
    bsdf = lobby.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Emission Color"].default_value = b.rgba((255, 206, 150))
    bsdf.inputs["Emission Strength"].default_value = 0.1
    gp, glass = [], []
    for k in range(n + 1):
        xk = (k - n / 2) * P
        if n % 2 == 0 and k == n // 2:
            continue  # the entrance bay straddles the axis
        x0 = xk - (END if k == 0 else 0.35)
        x1 = xk + (END if k == n else 0.35)
        gp.append(
            _box((x0 + x1) / 2, WALL_D / 2, (GROUND - 0.3) / 2, x1 - x0, WALL_D, GROUND - 0.3)
        )
    shopfront = []
    for c in range(n):
        xc = (c + 0.5 - n / 2) * P
        glass.append(_box(xc, WALL_D - 0.1, 1.9, P - 0.7, 0.05, 3.4))
        # Shopfront frame: transom and two mullions per bay, so the glazing reads as glass.
        shopfront.append(_box(xc, WALL_D - 0.14, 2.75, P - 0.7, 0.05, 0.08))
        for dx in (-0.4, 0.4):
            shopfront.append(_box(xc + dx, WALL_D - 0.14, 1.9, 0.07, 0.05, 3.4))
    if n % 2 == 0:
        glass.append(_box(0, WALL_D - 0.1, 1.9, 1.0, 0.05, 3.4))
    boxes_mesh("Granite ground-floor piers", gp, granite)
    boxes_mesh("Lobby and restaurant glazing", glass, lobby)
    boxes_mesh(
        "Bronze shopfront frames", shopfront, b.mat("Shopfront bronze", (46, 40, 34), 0.4, 0.5)
    )
    boxes_mesh(
        "Ground-floor fascia",
        [_box(0, WALL_D / 2 - 0.03, 3.9, 2 * half, WALL_D + 0.06, 0.6)],
        granite,
    )
    # Entrance canopy on the axis with two slim posts and revolving-door drum.
    canopy = b.mat("Bronze canopy", (70, 58, 44), 0.35, 0.6)
    b.box("Entrance canopy", (0, -1.6, 3.55), (5.4, 3.4, 0.22), canopy, bevel=0.05)
    for sx in (-1, 1):
        b.cyl("Canopy post", (sx * 2.4, -3.0, 1.75), 0.06, 3.5, canopy)
    b.cyl(
        "Revolving door drum",
        (0, 0.0, 1.35),
        1.1,
        2.7,
        b.mat("Door glass", (40, 48, 52), 0.08, 0.2),
        vertices=48,
    )
    b.cyl("Revolving door roof", (0, 0.0, 2.78), 1.16, 0.16, canopy, vertices=48)
    return {"top": top, "half": half}


def build_street(n: int, half: float, m: dict, rng) -> None:  # noqa: ANN001
    """Sidewalk, road, street lamps, trees, parked cars and neighbouring buildings."""
    paving = b.pbr("PavingStones037", (120, 118, 112), 0.5)
    b.box("Hotel forecourt paving", (0, -4.0, -0.08), (2 * half + 60, 8.0, 0.16), paving, bevel=0)
    b.box(
        "Granite curb",
        (0, -8.05, -0.02),
        (2 * half + 60, 0.3, 0.28),
        m["pale_concrete"],
        bevel=0.02,
    )
    b.box("Asphalt street", (0, -20.0, -0.2), (2 * half + 80, 24.0, 0.2), m["asphalt"], bevel=0)
    lamp_glow = b.mat("Street lamp glass", (255, 214, 160), 0.3, emission=6)
    post = b.mat("Painted cast-iron lamp post", (34, 38, 36), 0.45, 0.4)
    for sx in (-1, 1):
        x = sx * (half + 1.4)
        b.cyl("Street lamp post", (x, -6.6, 3.0), 0.09, 6.0, post)
        b.cyl("Street lamp base", (x, -6.6, 0.35), 0.18, 0.7, post)
        b.box("Lamp lantern housing", (x, -6.6, 6.25), (0.55, 0.55, 0.12), post, bevel=0.02)
        b.box("Lamp lantern glass", (x, -6.6, 5.95), (0.42, 0.42, 0.5), lamp_glow, bevel=0.02)
        dat = bpy.data.lights.new("Street lamp light", "POINT")
        dat.energy, dat.color, dat.shadow_soft_size = 900, (1.0, 0.82, 0.6), 0.3
        ob = bpy.data.objects.new("Street lamp light", dat)
        bpy.context.scene.collection.objects.link(ob)
        ob.location = (x, -6.6, 5.6)
        tx = sx * (half + 5.0)
        b.cyl("Street tree trunk", (tx, -5.2, 1.5), 0.17, 3.0, m["walnut"])
        leaves = surface("Street tree leaves", (44, 62, 36), 0.94, 40, 0.10)
        for dx, dy, z, r in ((-0.7, 0, 3.6, 1.3), (0.6, 0.3, 3.9, 1.3), (0, -0.4, 4.6, 1.4)):
            b.sphere("Street tree crown", (tx + dx, -5.2 + dy, z), r, leaves, scale=(1, 1, 1.15))
        b.box("Tree grate", (tx, -5.2, 0.02), (1.3, 1.3, 0.03), m["black_ptd"], bevel=0.01)
    colors = [(128, 134, 140), (72, 30, 28), (40, 52, 70), (176, 170, 150)]
    rng.shuffle(colors)
    for i, x in enumerate((-half * 0.62, -half * 0.12, half * 0.38, half * 0.85)):
        sedan(f"Parked car {i}", (x, -9.3, 0), 0.0 if i % 2 else math.pi, colors[i], m)
    stucco = surface("Neighbour stucco", (150, 146, 136), 0.9, 40, 0.008)
    dark = b.mat("Neighbour dark window", (20, 22, 26), 0.25)
    height = facade_top(n) * 0.72
    for sx in (-1, 1):
        x0 = sx * (half + 0.3)
        x1 = sx * (half + 16.0)
        cx = (x0 + x1) / 2
        b.box(
            "Neighbouring building",
            (cx, 7.0, height / 2),
            (abs(x1 - x0), 13.0, height),
            stucco,
            bevel=0,
        )
        wins = []
        for row in range(1, int(height / 3.2)):
            for k in range(5):
                wx = cx + (k - 2) * 3.0
                wins.append(_box(wx, 0.45, row * 3.2 + 1.6, 1.3, 0.05, 1.7))
        boxes_mesh("Neighbour unlit windows", wins, dark)


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the facade scene for one record."""
    rng = ctx.rng("g37")
    n = int(rec.scene["grid_size"])
    m = st.mats()
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    tint = rng.uniform(0.9, 1.08)
    brick = b.pbr("Bricks031", (int(150 * tint), int(86 * tint), int(64 * tint)), 0.9)
    sky_world(rng)
    dusk_lights(rng)
    built = build_facade(n, m, brick, rng)
    build_street(n, built["half"], m, rng)
    lamp = lamp_rgb(rec.scene["color"])
    frame_mat = b.mat("Dark bronze window frame", (54, 48, 42), 0.42, 0.55)
    curtain_mat = b.mat("Lined curtain fabric", (70, 64, 58), 0.9)
    sill_mat = b.mat("Cast stone window sill", (190, 182, 164), 0.8)
    unlit = pane_material("Unlit room blind", None)
    lit = pane_material("Lit room blind", lamp)
    fading = pane_material("Room blind on the dimmer", lamp)
    cells = [e for e in rec.entities if e.kind == "cell"]
    taken = {(e.attrs["row"], e.attrs["col"]) for e in cells}
    rest: dict[str, list[tuple]] = {"pane": [], "frame": [], "curtains": [], "sill": []}
    for r in range(n):
        for c in range(n):
            if (r, c) in taken:
                continue
            for k, v in window_parts(*cell_xz(r, c, n)).items():
                rest[k].extend(v)
    boxes_mesh("Unlit hotel room windows", rest["pane"], unlit)
    boxes_mesh("Window frames", rest["frame"], frame_mat)
    boxes_mesh("Window curtains", rest["curtains"], curtain_mat)
    boxes_mesh("Window sills", rest["sill"], sill_mat)
    entity_objects, identity_objects, anchors = {}, {}, {}
    for e in cells:
        x, z = cell_xz(e.attrs["row"], e.attrs["col"], n)
        parts = window_parts(x, z)
        root = b.root(f"Hotel room window {e.id}")
        pane = boxes_mesh(
            f"Room blind {e.id}", parts["pane"], fading if e.answer_dependent else lit, root
        )
        boxes_mesh(f"Window frame {e.id}", parts["frame"], frame_mat, root)
        boxes_mesh(f"Window curtains {e.id}", parts["curtains"], curtain_mat, root)
        boxes_mesh(f"Window sill {e.id}", parts["sill"], sill_mat, root)
        entity_objects[e.id] = [root]
        identity_objects[e.id] = [pane]
        anchors[e.id] = lambda f, x=x, z=z: (x, PANE_Y - 0.02, z)
    mirror = [e for e in cells if e.answer_dependent]
    lit_track = [s["lit"] for s in mirror[0].track] if mirror else [1.0] * rec.frames
    node = fading.node_tree.nodes.get("Principled BSDF").inputs["Emission Strength"]
    for f, u in enumerate(lit_track):
        node.default_value = LAMP_STRENGTH * u
        node.keyframe_insert("default_value", frame=f + 1)
    sign = 1 if rng.random() < 0.5 else -1
    yaw = math.radians(sign * YAW_DEG * rng.uniform(0.85, 1.15))
    z_cam = GROUND + n * P * rng.uniform(0.38, 0.5)
    loc, shift = fit_camera(n, yaw, z_cam)
    cam = b.camera(loc, (loc[0] - math.sin(yaw), loc[1] + math.cos(yaw), loc[2]), LENS)
    cam.rotation_euler = (math.pi / 2, 0.0, yaw)
    cam.data.sensor_fit = "AUTO"
    cam.data.sensor_width = SENSOR
    cam.data.shift_x, cam.data.shift_y = shift
    cam.data.clip_end = 2000
    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=identity_objects,
        audit={
            "identity_entities": sorted(entity_objects),
            "lamp_rgb": list(lamp),
            "source_rgb": list(rec.scene["color"]),
            "view_transform": "Standard",
            "yaw_deg": round(math.degrees(yaw), 2),
            "camera_shift": [round(v, 4) for v in shift],
            "bay_pitch_m": P,
        },
        state_key=lambda f: f"lit:{lit_track[f]:.4f}",
    )
