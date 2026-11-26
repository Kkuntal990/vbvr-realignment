"""G-38 training design (new, no eval card): an LED stage floor in a television studio.

The source: an N x N grid (N = 8-12) whose left half holds one 4-connected shape of 5-15
filled cells; every mirrored cell fades in at once over 2.3 s (frames 5.6-43.0 of 49). As in
sibling G-37, something must appear gradually in exactly the mirrored cells, all at once,
with no actor, while every candidate cell is present and blank from frame 0.

Concepts considered (plan 6.3; physical plausibility decides):

1. **Tile inlay (seed): coloured resin poured into routed pockets of a wooden board.**
   Rejected: every cell needs an identical empty pocket from frame 0 (else the board shows
   the answer), and filling only the mirrored pockets at once needs a nozzle over each of
   them - a dispensing head over the board, or resin appearing from nowhere. A pour also
   fills cell by cell along the flow, not uniformly in 2.3 s.
2. **Electronic parcel lockers whose doors pop open on the mirrored compartments.** Doors
   are real and open themselves, but a swinging door sweeps over its neighbours, an open
   locker shows its contents rather than a colour, and a connected "shape" of open doors
   reads as clutter, not as a shape. Rejected for legibility.
3. **LED stage floor in a television studio (chosen).** A raised stage whose floor is an
   N x N grid of frosted LED panels in an aluminium frame, as on game-show and talent-show
   sets. A lighting desk drives every panel; the shape is a group of panels lit in one colour
   on the left half; the mirrored panels fade up together on the desk's crossfade. Unlit
   panels are the blank carriers from frame 0; a panel's own LEDs light it, so nothing moves
   and nothing is placed. The mirror axis is the stage's taped centre line (white gaffer tape,
   as stage managers mark centre), the record's dashed axis.

Separation: Out-of-Domain O-49 is a Reversi board with discs on a workshop bench; here there
is no board game, disc or bench. Out-of-Domain cards with stage or light themes were checked:
G-136 (gobo check, a Lego kit on a workshop bench) and none uses a studio stage or LED floor;
O-56 (metal pattern board, kitchen) and G-250 (quilting templates) share nothing either.
Sibling G-37 is a hotel facade at dusk (windows of a building, seen from the street).

Mapping (record -> world, metres): panel pitch ``Q``; cell ``[r, c]`` is the panel at
x = (c + 0.5 - N/2) Q, y = (N/2 - r - 0.5) Q (row 0 = the back of the stage); the camera
looks from the front, so the source's left/right and top/bottom are the stage's left/right
and back/front. The centre tape runs along x = 0 (the seam between the two middle columns
for even N, the middle of the centre column - never lit in 10,000 clips - for odd N).

Colour: lit panels glow in the clip colour's hue at fixed brightness (largest channel
``g37.LAMP_MAX``), one emission for every lit panel (one identity); Standard view.

Camera: a crane shot from the audience side, ``ELEV_DEG`` above the stage, yawed by up to
``YAW_DEG`` (seeded side), fitted so the LED floor and a strip of the rim fill ``FILL[N]`` of
the frame (at N = 12 a back-row panel spans about 27 px at 512^2; smaller grids show more of
the studio). The podium, backdrop and speaker cabinets stand behind the back edge, the
pedestal cameras beside the stage and the monitor wedges on the front rim corners, so no prop
lies between the camera and a panel.

Nuisance variation (seeded): yaw side and size, elevation, backdrop strip colour.

Probe findings, fixed: g38-probe1 cut off the front rows (lens shift sign, as G-37) and the
concrete studio floor read as a beige room; the floor is now black studio paint and Fresnel
lanterns on stands stand behind the back corners. g38-probe2: 8/8.
"""

from __future__ import annotations

import math

import bpy
import render_designs as b
import stage as st
from review_objects import surface

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs.g37 import _box, boxes_mesh, lamp_rgb
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-38"
VERSION = "g38-v1"
Q = 0.6  # panel pitch (m)
PANEL = Q - 0.03  # lit top of one panel; the rest is aluminium frame
DECK = 0.6  # stage height
TOP = DECK + 0.05  # panel top surface
RIM = 0.7  # black stage deck around the LED floor
TAPE_W = 0.075
LAMP_STRENGTH = 0.92
LENS = 50.0
SENSOR = 36.0
ELEV_DEG = 64.0
ROI_MARGIN = 0.35  # stage rim kept in frame around the LED floor
YAW_DEG = 7.0
# Share of the frame the fitted region fills: N = 12 needs the whole frame for a 24 px
# window; smaller grids leave room for the surroundings.
FILL = {8: 0.74, 9: 0.78, 10: 0.82, 11: 0.87, 12: 0.92}
PROMPT_RULES = [
    (
        "a grid with a continuous shape on the left half",
        "the LED floor of a television studio stage, a grid of floor panels where lit panels "
        "form a continuous shape on the left half",
    ),
    ("across the vertical axis", "across the taped centre line"),
]


def cell_xy(r: int, c: int, n: int) -> tuple[float, float]:
    """World x, y of the centre of grid cell ``[r, c]`` (row 0 = back of the stage)."""
    return (c + 0.5 - n / 2) * Q, (n / 2 - r - 0.5) * Q


def roi(n: int) -> list[tuple[float, float, float]]:
    """World points the camera must contain: the LED floor and a strip of the stage rim."""
    h = n * Q / 2 + ROI_MARGIN
    return [(x, y, DECK) for x in (-h, h) for y in (-h, h)]


def basis(loc: tuple, target: tuple) -> tuple:
    """Camera right, up, forward (Blender ``to_track_quat('-Z', 'Y')`` look-at)."""
    f = [t - p for t, p in zip(target, loc)]
    nf = math.sqrt(sum(v * v for v in f))
    f = [v / nf for v in f]
    r = [f[1], -f[0], 0.0]  # f x z
    nr = math.hypot(r[0], r[1])
    r = [v / nr for v in r]
    u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]]
    return r, u, f


def project(p: tuple, loc: tuple, target: tuple, shift: tuple, size: int = 512) -> tuple:
    """Pixel (x right, y down) of world point ``p`` for a look-at camera with lens shift."""
    r, u, f = basis(loc, target)
    v = [a - b_ for a, b_ in zip(p, loc)]
    xc = sum(a * b_ for a, b_ in zip(v, r))
    yc = sum(a * b_ for a, b_ in zip(v, u))
    zc = sum(a * b_ for a, b_ in zip(v, f))
    k = LENS / SENSOR
    # Blender's lens shift moves the frustum: a positive shift moves the picture the other way.
    return (0.5 + k * xc / zc - shift[0]) * size, (1 - (0.5 + k * yc / zc - shift[1])) * size


def fit_camera(n: int, yaw: float, elev: float) -> tuple[tuple, tuple, tuple]:
    """Camera location, target and lens shift that fit :func:`roi` to ``FILL``."""
    pts = roi(n)
    target = (0.0, 0.0, DECK)
    d = 2.0 * n * Q
    shift = (0.0, 0.0)
    for _ in range(12):
        loc = (
            target[0] + d * math.cos(elev) * math.sin(yaw),
            target[1] - d * math.cos(elev) * math.cos(yaw),
            target[2] + d * math.sin(elev),
        )
        uv = [project(p, loc, target, shift, 1) for p in pts]
        us, vs = [q[0] for q in uv], [1 - q[1] for q in uv]
        span = max(max(us) - min(us), max(vs) - min(vs))
        d *= span / FILL[n]
        shift = (
            shift[0] + ((max(us) + min(us)) / 2 - 0.5),
            shift[1] + ((max(vs) + min(vs)) / 2 - 0.5),
        )
    loc = (
        target[0] + d * math.cos(elev) * math.sin(yaw),
        target[1] - d * math.cos(elev) * math.cos(yaw),
        target[2] + d * math.sin(elev),
    )
    return loc, target, shift


def panel_box(x: float, y: float) -> tuple:
    """The frosted acrylic top of one LED panel."""
    return _box(x, y, TOP - 0.012, PANEL, PANEL, 0.024)


def panel_material(name: str, rgb: tuple[int, int, int] | None):  # noqa: ANN201
    """Smoked frosted acrylic over LEDs; ``rgb`` lights the panel in that colour."""
    m = b.mat(name, (20, 21, 24), 0.38)
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Specular IOR Level"].default_value = 0.3
    if rgb is not None:
        bs.inputs["Emission Color"].default_value = b.rgba(rgb)
        bs.inputs["Emission Strength"].default_value = LAMP_STRENGTH
    return m


def studio_world() -> None:
    """A dark studio: dim neutral world."""
    world = bpy.data.worlds.new("Dark studio")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.012, 0.013, 0.016, 1)
    bg.inputs["Strength"].default_value = 1.0


def area_light(name: str, loc: tuple, target: tuple, energy: float, size: float, color: tuple):
    """An area light aimed at ``target``."""
    from mathutils import Vector

    dat = bpy.data.lights.new(name, "AREA")
    dat.energy, dat.size, dat.color = energy, size, color
    ob = bpy.data.objects.new(name, dat)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


def build_stage(n: int, m: dict, rng) -> float:  # noqa: ANN001
    """Studio floor, stage deck, LED frame, tape, backdrop, podium, speakers, cameras."""
    h = n * Q / 2
    hr = h + RIM
    studio_floor = surface("Black painted studio floor", (34, 34, 37), 0.55, 30, 0.02)
    b.box("Studio floor", (0, 0, -0.05), (60, 60, 0.1), studio_floor, bevel=0)
    black = b.mat("Black stage paint", (40, 40, 43), 0.7)
    b.box("Stage deck", (0, 0, DECK / 2), (2 * hr, 2 * hr, DECK), black, bevel=0.02)
    fascia = b.mat("Black stage skirting", (14, 14, 16), 0.95)
    b.box("Stage front skirting", (0, -hr - 0.01, DECK / 2), (2 * hr, 0.02, DECK), fascia, bevel=0)
    alu = b.mat("Anodised LED floor frame", (120, 122, 126), 0.35, 0.8)
    frame = [_box(0, 0, DECK + 0.02, 2 * h + 0.04, 2 * h + 0.04, 0.04)]
    for k in range(n + 1):
        v = (k - n / 2) * Q
        frame.append(_box(v, 0, TOP - 0.004, 0.03, 2 * h + 0.03, 0.012))
        frame.append(_box(0, v, TOP - 0.004, 2 * h + 0.03, 0.03, 0.012))
    boxes_mesh("Aluminium LED floor frame", frame, alu)
    # Stage edge nosing: a steel strip along the front, as on real risers.
    b.box("Steel stage nosing", (0, -hr + 0.03, DECK + 0.005), (2 * hr, 0.06, 0.012), m["steel"])
    # Backdrop: dark flats with vertical light strips, behind the back edge.
    flat = b.mat("Charcoal set flat", (34, 36, 42), 0.8)
    strip_rgb = rng.choice([(200, 220, 255), (240, 240, 235), (170, 200, 255)])
    strip = b.mat("Backdrop light strip", strip_rgb, 0.5, emission=1.2)
    by = hr + 1.6
    b.box("Set backdrop wall", (0, by, 2.8), (2 * hr + 6, 0.2, 5.6), flat, bevel=0.02)
    for k in range(-6, 7):
        if k == 0:
            continue
        b.box(
            "Backdrop light strip", (k * (hr + 3) / 6.5, by - 0.12, 2.9), (0.08, 0.03, 4.6), strip
        )
    # Presenter podium on the centre line, behind the back edge.
    wood = st.mats()["walnut"]
    b.box("Presenter podium body", (0, hr + 0.55, DECK + 0.55), (1.1, 0.6, 1.1), wood, bevel=0.04)
    b.box("Podium top", (0, hr + 0.5, DECK + 1.13), (1.25, 0.72, 0.06), m["black_ptd"], bevel=0.02)
    b.box("Podium front panel", (0, hr + 0.24, DECK + 0.55), (0.9, 0.02, 0.8), m["alu"], bevel=0.01)
    # Speaker cabinets on the rim at the back corners, grilles towards the stage.
    for sx in (-1, 1):
        spk = b.root("Stage speaker cabinet", (sx * (h + RIM / 2), h + RIM / 2, DECK))
        b.box(
            "Speaker cabinet body", (0, 0, 0.5), (0.55, 0.42, 1.0), m["black_ptd"], spk, bevel=0.02
        )
        b.box("Speaker grille", (0, -0.215, 0.5), (0.5, 0.012, 0.94), m["iron"], spk, bevel=0.005)
        for z in (0.3, 0.72):
            b.cyl("Speaker driver cone", (0, -0.225, z), 0.17 if z < 0.5 else 0.09, 0.02,
                  m["black"], spk, axis="Y")  # fmt: skip
    # Fresnel lanterns on stands behind the back corners, aimed at the stage.
    for sx in (-1, 1):
        stand = b.root("Fresnel lantern on stand", (sx * (h + 0.2), hr + 0.9, 0))
        for k in range(3):
            a = k * math.tau / 3 + 0.5
            b.tube("Stand leg", [(0, 0, 1.0), (0.55 * math.cos(a), 0.55 * math.sin(a), 0)], 0.02,
                   m["black_ptd"], stand)  # fmt: skip
        b.cyl("Stand pole", (0, 0, 1.6), 0.025, 2.2, m["alu"], stand)
        b.cyl("Fresnel lantern body", (0, -0.1, 2.75), 0.17, 0.42, m["black_ptd"], stand, axis="Y")
        b.cyl("Fresnel lens", (0, -0.32, 2.75), 0.14, 0.02, m["glass"], stand, axis="Y")
        b.box("Lantern yoke", (0, -0.1, 2.6), (0.4, 0.04, 0.3), m["black_ptd"], stand)
    # Pedestal studio cameras beside the stage, facing it.
    for sx in (-1, 1):
        cam = b.root("Studio pedestal camera", (sx * (hr + 0.5), h * 0.3, 0))
        cam.rotation_euler.z = math.radians(-90 * sx)  # lens towards the stage
        b.cyl("Pedestal column", (0, 0, 0.75), 0.11, 1.5, m["steel"], cam)
        b.cyl("Pedestal base ring", (0, 0, 0.12), 0.45, 0.1, m["black_ptd"], cam)
        for k in range(3):
            a = k * math.tau / 3
            b.cyl("Pedestal wheel", (0.42 * math.cos(a), 0.42 * math.sin(a), 0.06), 0.06, 0.05,
                  m["black"], cam, axis="Y")  # fmt: skip
        b.box("Camera body", (0, 0.05, 1.62), (0.32, 0.55, 0.36), m["black_ptd"], cam, bevel=0.03)
        b.cyl("Camera lens barrel", (0, -0.36, 1.62), 0.11, 0.35, m["black"], cam, axis="Y")
        b.box("Camera viewfinder", (0, 0.2, 1.9), (0.26, 0.22, 0.18), m["black_ptd"], cam)
        b.box("Teleprompter hood", (0, -0.62, 1.66), (0.48, 0.24, 0.42), m["black_ptd"], cam)
        b.cyl("Pan bar", (0.22, 0.5, 1.5), 0.02, 0.6, m["alu"], cam, axis="Y")
    # Floor monitor wedges on the stage rim, front corners.
    for sx in (-1, 1):
        wedge = b.root("Floor monitor wedge", (sx * (h + RIM / 2), -h - RIM / 2, DECK))
        b.mesh(
            "Monitor wedge cabinet",
            [(-0.3, -0.2, 0), (0.3, -0.2, 0), (0.3, 0.2, 0), (-0.3, 0.2, 0),
             (-0.3, 0.12, 0.32), (0.3, 0.12, 0.32), (0.3, 0.2, 0.32), (-0.3, 0.2, 0.32)],
            [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)],
            m["black"],
            wedge,
        )  # fmt: skip
    cable = b.mat("Rubber cable", (16, 16, 18), 0.6)
    b.tube(
        "Camera cable run",
        [(-hr - 0.5, h * 0.3, 0.03), (-hr - 1.4, h * 0.6, 0.03), (-hr - 3.0, h + 1.5, 0.03)],
        0.02,
        cable,
    )
    # Tape centre line (the axis).
    gaffer = surface("White gaffer tape", (226, 224, 216), 0.85, 120, 0.02)
    tape = b.box("Gaffer tape centre line", (0, 0, TOP + 0.002), (TAPE_W, 2 * h + 0.5, 0.003),
                 gaffer, bevel=0)  # fmt: skip
    # Key lights from the front and a cool back light.
    area_light("Front key light", (0, -h - 6, 7), (0, 0, DECK), 2500, 4, (1, 0.96, 0.9))
    area_light("Side fill light", (-hr - 5, -2, 5), (0, 0, DECK), 800, 3, (0.85, 0.9, 1))
    area_light("Back light", (0, hr + 3, 6), (0, 0, DECK), 1000, 3, (0.8, 0.88, 1))
    return tape


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the LED stage scene for one record."""
    rng = ctx.rng("g38")
    n = int(rec.scene["grid_size"])
    m = st.mats()
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    studio_world()
    tape = build_stage(n, m, rng)
    lamp = lamp_rgb(rec.scene["color"])
    unlit = panel_material("Unlit LED panel", None)
    lit = panel_material("Lit LED panel", lamp)
    fading = panel_material("LED panel on the crossfade", lamp)
    cells = [e for e in rec.entities if e.kind == "cell"]
    taken = {(e.attrs["row"], e.attrs["col"]) for e in cells}
    rest = [panel_box(*cell_xy(r, c, n)) for r in range(n) for c in range(n) if (r, c) not in taken]
    if rest:
        boxes_mesh("Unlit LED floor panels", rest, unlit)
    entity_objects, identity_objects, anchors = {}, {}, {}
    for e in cells:
        x, y = cell_xy(e.attrs["row"], e.attrs["col"], n)
        mat = fading if e.answer_dependent else lit
        panel = boxes_mesh(f"LED floor panel {e.id}", [panel_box(x, y)], mat)
        entity_objects[e.id] = [panel]
        identity_objects[e.id] = [panel]
        anchors[e.id] = lambda f, x=x, y=y: (x, y, TOP)
    entity_objects["axis"] = [tape]
    anchors["axis"] = lambda f: (0.0, 0.0, TOP + 0.002)
    mirror = [e for e in cells if e.answer_dependent]
    lit_track = [s["lit"] for s in mirror[0].track] if mirror else [1.0] * rec.frames
    node = fading.node_tree.nodes.get("Principled BSDF").inputs["Emission Strength"]
    for f, u in enumerate(lit_track):
        node.default_value = LAMP_STRENGTH * u
        node.keyframe_insert("default_value", frame=f + 1)
    sign = 1 if rng.random() < 0.5 else -1
    yaw = math.radians(sign * YAW_DEG * rng.uniform(0.5, 1.0))
    elev = math.radians(ELEV_DEG + rng.uniform(-3, 3))
    loc, target, shift = fit_camera(n, yaw, elev)
    cam = b.camera(loc, target, LENS)
    cam.data.sensor_fit = "AUTO"
    cam.data.sensor_width = SENSOR
    cam.data.shift_x, cam.data.shift_y = shift
    cam.data.clip_end = 500
    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=identity_objects,
        audit={
            "identity_entities": sorted(e.id for e in cells),
            "lamp_rgb": list(lamp),
            "source_rgb": list(rec.scene["color"]),
            "view_transform": "Standard",
            "yaw_deg": round(math.degrees(yaw), 2),
            "elevation_deg": round(math.degrees(elev), 2),
            "camera_shift": [round(v, 4) for v in shift],
            "panel_pitch_m": Q,
        },
        state_key=lambda f: f"lit:{lit_track[f]:.4f}",
    )
