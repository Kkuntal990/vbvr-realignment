"""O-52 training design: the eval "Street signal countdown" (card ``O-52-S1``), generalised.

Transferred from the eval builder ``review_street_signals.scene``: the daylight street
intersection (asphalt, raised corner sidewalks with paving joints and granite curbs, double
yellow centrelines, zebra crossings, stop lines, three facades with windows, shopfronts,
awnings and downpipes, two street trees with grates, the signal controller cabinet, the
OAK STREET name sign, the four sedans), the eval traffic signal (galvanised mast, black
backplate, weatherproof housing, prismatic lenses with Fresnel mouldings and deep sun
visors, the countdown display case with glass, hood and LED digits, and an identification
plate), the leadenhall HDRI at 0.75, the outdoor sun that replaces the studio lights, and
the grey-blue sky behind camera rays. The construction is copied (not imported) because
the eval builder hard-codes two red/green signals and a car narrative keyed to A's switch.

Deviations from the eval card, all forced by the training parameters (the five bench
samples were the two-signal red/green task; training clips are the 2-4 signal, three-colour
cycle with countdowns on every light):

* **2-4 signals, one per active direction**, at the four arms of the crossing in the eval's
  pinwheel (north head over the north arm on a mast from the NE corner, east from the SE
  corner, ...); inactive directions have no signal, as the source draws none.
* **Three lit states.** The eval keyed red/green only and kept amber dark; here red, amber
  and green follow the record frame by frame. Lit colours must read as their colour at
  512^2: AgX washes bright emissive lenses to pastel (O-37 lesson), so the scene uses the
  Standard view at ``EXPOSURE_EV`` with the sun raised to keep the street's brightness.
* **Countdown always shown** (1-4, as the source shows it); the eval hid it after switching.
* **Direction plates "N", "E", "S", "W"** replace the eval's "A"/"B" plates (the v8 prompt
  names lights by direction; the plate binds each name to a signal), enlarged to be legible.
* **Larger heads, tighter camera.** At the eval camera and 512^2 the lenses span ~11 px and
  the digits ~14 px. Heads are scaled by ``HEAD_SCALE``, the digits fill more of the display
  (``DIGIT_EM``), the heads hang 5.0 m from the centre, and the camera is a long lens from
  the eval's south-west quarter (``CAMERA``), chosen by a projection search so no head,
  display, plate, pole or mast arm overlaps another head and the smallest digit is ~33 px
  tall. Every head turns to face the camera; each mast stands on the corner sidewalk next to
  its head (``pole_xy``). Lit "yellow" is a yellow amber (245, 185, 15) rather than the
  eval's orange amber, so it is not read as orange beside the red.
* **Cars parked/waiting, not driving**: the eval drove the northbound car when A turned
  green; with up to four independent cycles that narrative has no single trigger, and a car
  moving against a red light would be a physical contradiction.
* The street name sign moved from the NW corner (where the west mast now stands) to the
  SW corner.

Nuisance variation (seeded): camera azimuth/distance jitter, sun direction, facade tints,
car paint.
"""

from __future__ import annotations

import math

import bpy
import render_designs as b
import stage as st
from mathutils import Vector
from review_objects import surface
from review_street_signals import sedan

from think_gen.blender_train.blender.common import Built, DesignContext, jitter, phrase_map
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-52"
VERSION = "o52-v2"
CARD = "O-52-S1"
HEAD_SCALE = 1.25
HEAD_Z = 5.4  # world height of the head assembly's centre (eval 4.6, scaled about it)
EVAL_CENTRE_Z = 4.6
HEAD_R, HEAD_L = 5.0, 2.2  # head 5.0 m out along its arm, 2.2 m to the side (pinwheel)
DIGIT_EM = 1.2  # eval 0.86; the display glass grows from 0.92 to 0.98 m to hold it
# Long lens from the south-west (the eval camera sits at azimuth 233 deg): az 228 deg,
# elevation 26 deg, 46 m from (0, 0, target z). o52-probe1 (az 276, el 20) put the east and
# south masts in front of other heads; this pose is the one a projection search found where
# no head, display, plate, pole or arm overlaps another head under the camera jitter.
CAMERA = {"azimuth": 228.0, "elevation": 26.0, "distance": 46.0, "lens": 120.0, "target_z": 5.0}
EXPOSURE_EV = -1.0
SUN_SCALE = 2.0  # Standard at -1 EV with the sun doubled keeps the street at eval brightness
LAMP_STRENGTH = 2.3  # the eval's lit emission
DIGIT_STRENGTH = 1.6
LAMPS = (("red", 0.56, (237, 22, 12)), ("yellow", 0.0, (245, 185, 15)),
         ("green", -0.56, (28, 215, 68)))  # fmt: skip  # z offset from the lamp-stack centre
LETTER = {"north": "N", "east": "E", "south": "S", "west": "W"}
PROMPT_RULES = [
    ("This scene shows a crossroad with ",
     "This scene shows a city street crossroad, seen from its south-west corner, with "),
    (" traffic lights. Each light independently",
     " traffic lights hanging from mast arms; each has a countdown display below its lamps "
     "and a plate beneath that with its direction letter (N, S, E or W). Each light "
     "independently"),
]  # fmt: skip


def head_xy(direction: str) -> tuple[float, float]:
    """World position of a direction's signal head (pinwheel around the crossing)."""
    r, s = HEAD_R, HEAD_L
    return {"north": (s, r), "east": (r, -s), "south": (-s, -r), "west": (-r, s)}[direction]


def pole_xy(direction: str) -> tuple[float, float]:
    """World position of the mast pole on the corner sidewalk behind the head's arm."""
    c = 5.0
    return {"north": (c, c), "east": (c, -c), "south": (-c, -c), "west": (-c, c)}[direction]


def camera_location(rng) -> tuple[float, float, float]:  # noqa: ANN001
    """Camera position with seeded jitter (azimuth +-1.5 deg, distance +-2 %)."""
    az = math.radians(CAMERA["azimuth"] + rng.uniform(-1.5, 1.5))
    el = math.radians(CAMERA["elevation"] + rng.uniform(-1.0, 1.0))
    d = jitter(rng, CAMERA["distance"], 0.02)
    return (d * math.cos(el) * math.cos(az), d * math.cos(el) * math.sin(az),
            CAMERA["target_z"] + d * math.sin(el))  # fmt: skip


def _rel(z: float) -> float:
    """Eval head height -> local height about the head centre (before scaling)."""
    return z - EVAL_CENTRE_Z


def _lamp_material(label: str, lamp: str, color: tuple, lit: list[bool]):  # noqa: ANN202
    m = b.mat(f"Signal {label} {lamp}", color, 0.22)
    node = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    node.inputs["Emission Color"].default_value = b.rgba(color)
    for f, on in enumerate(lit, 1):
        node.inputs["Base Color"].default_value = b.rgba(
            color if on else tuple(int(v * 0.13) for v in color)
        )
        node.inputs["Emission Strength"].default_value = LAMP_STRENGTH if on else 0.0
        node.inputs["Base Color"].keyframe_insert("default_value", frame=f)
        node.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)
    return m


def signal_head(direction: str, lamps: list[str], counts: list[int], cam: Vector, m: dict):
    """The eval signal head + countdown display + plate, facing ``cam``.

    Returns (root, lens objects by colour, digit objects by value).
    """
    label = LETTER[direction]
    x, y = head_xy(direction)
    root = b.root("Traffic signal head " + label, (x, y, HEAD_Z))
    # Local -Y faces the camera (the eval head faces -Y).
    root.rotation_euler.z = math.atan2(cam.y - y, cam.x - x) + math.pi / 2
    root.scale = (HEAD_SCALE,) * 3
    b.box("Traffic light backplate", (0, 0.10, _rel(5.20)), (1.04, 0.10, 2.14), m["black_ptd"],
          root, bevel=0.075)  # fmt: skip
    b.box("Weatherproof signal housing", (0, -0.09, _rel(5.20)), (0.75, 0.38, 1.92), m["black"],
          root, bevel=0.10)  # fmt: skip
    lenses = {}
    for lamp, dz, color in LAMPS:
        z = _rel(5.20) + dz
        mat = _lamp_material(label, lamp, color, [c == lamp for c in lamps])
        lenses[lamp] = b.cyl(f"Prismatic {lamp} signal lens", (0, -0.306, z), 0.237, 0.045, mat,
                             root, axis="Y", vertices=64)  # fmt: skip
        b.torus("Black signal lens rim", (0, -0.335, z), 0.252, 0.022, m["black"], root, axis="Y")
        for radius in (0.07, 0.13, 0.19):
            b.torus("Fresnel lens moulding", (0, -0.334, z), radius, 0.0035, mat, root, axis="Y")
        pts = []
        for vy in (-0.32, -0.48):
            pts.extend([(0.285 * math.cos(t * math.pi / 24), vy,
                         z + 0.285 * math.sin(t * math.pi / 24)) for t in range(25)])  # fmt: skip
        b.mesh("Deep traffic signal sun visor", pts,
               [(j, j + 1, j + 26, j + 25) for j in range(24)], m["black_ptd"], root)  # fmt: skip
    zc = _rel(3.74)
    b.box("Countdown display weatherproof case", (0, -0.09, zc), (1.52, 0.38, 1.10),
          m["black_ptd"], root, bevel=0.07)  # fmt: skip
    b.box("Countdown display glass", (0, -0.294, zc), (1.34, 0.026, 0.98), m["black"], root,
          bevel=0.020)  # fmt: skip
    b.box("Countdown display hood", (0, -0.20, _rel(4.32)), (1.52, 0.34, 0.07), m["black_ptd"],
          root, bevel=0.02)  # fmt: skip
    amber = b.mat("LED countdown amber " + label, (255, 176, 28), 0.35, emission=DIGIT_STRENGTH)
    digits = {}
    for v in sorted(set(counts)):
        ob = b.text(f"Signal {label} countdown {v}", str(v), (0, -0.318, zc), DIGIT_EM, amber,
                    root, plane="XZ")  # fmt: skip
        for f, n in enumerate(counts, 1):
            ob.hide_render = ob.hide_viewport = n != v
            ob.keyframe_insert("hide_render", frame=f)
            ob.keyframe_insert("hide_viewport", frame=f)
        digits[v] = ob
    # Direction plate under the display, on a short hanger (eval: a 0.44 x 0.36 "A"/"B").
    zp = _rel(2.78)
    b.cyl("Plate hanger rod", (0, -0.09, (zc - 0.55 + zp + 0.30) / 2), 0.02,
          (zc - 0.55) - (zp + 0.30) + 0.04, m["steel"], root)  # fmt: skip
    b.box("Signal direction plate", (0, -0.14, zp), (0.66, 0.08, 0.60), m["paperwhite"], root,
          bevel=0.02)  # fmt: skip
    b.text("Signal direction letter", label, (0, -0.186, zp), 0.52, m["black"], root,
           plane="XZ")  # fmt: skip
    return root, lenses, digits


def head_top_z() -> float:
    """World height of the top of a scaled head (backplate top)."""
    return HEAD_Z + HEAD_SCALE * (_rel(5.20) + 1.07)


def mast(direction: str, m: dict) -> None:
    """Galvanised pole on the corner sidewalk, arm out to the head, hanger down to it."""
    metal = surface("Galvanized signal mast", (103, 115, 116), 0.38, 90, 0.002)
    px, py = pole_xy(direction)
    hx, hy = head_xy(direction)
    top = head_top_z() + 0.30
    b.cyl("Signal pole", (px, py, top / 2), 0.11, top, metal, vertices=48)
    b.cyl("Anchored pole base", (px, py, 0.24), 0.24, 0.48, metal)
    for dx in (-0.13, 0.13):
        for dy in (-0.13, 0.13):
            b.cyl("Pole base anchor bolt", (px + dx, py + dy, 0.50), 0.03, 0.06, m["steel"],
                  vertices=6)  # fmt: skip
    b.tube("Signal mast arm", [(px, py, top - 0.15), (hx, hy, top - 0.15)], 0.08, metal)
    b.cyl("Signal head hanger", (hx, hy, (top - 0.15 + head_top_z()) / 2), 0.045,
          top - 0.15 - head_top_z() + 0.1, m["steel"])  # fmt: skip


def street(m: dict, rng) -> None:  # noqa: ANN001, C901
    """``review_street_signals.scene`` environment, copied; cars parked, sign moved."""
    b.box("Continuous asphalt street surface", (0, 0, -0.10), (60, 60, 0.20), m["asphalt"],
          bevel=0)  # fmt: skip
    concrete = surface("Sidewalk concrete", (154, 157, 149), 0.92, 45, 0.009)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box("Raised corner sidewalk", (sx * 11.3, sy * 11.3, 0.085), (14, 14, 0.17),
                  concrete, bevel=0.035)  # fmt: skip
            for j in range(9):
                b.box("Concrete paving joint", (sx * (4.38 + j * 1.55), sy * 11.3, 0.174),
                      (0.014, 13.9, 0.003), m["walnut"], bevel=0)  # fmt: skip
                b.box("Concrete paving joint", (sx * 11.3, sy * (4.38 + j * 1.55), 0.174),
                      (13.9, 0.014, 0.003), m["walnut"], bevel=0)  # fmt: skip
            for axis in (0, 1):
                for j in range(13):
                    pos = ((sx * 4.33, sy * (4.6 + j * 1.0), 0.105) if axis == 0
                           else (sx * (4.6 + j * 1.0), sy * 4.33, 0.105))  # fmt: skip
                    b.box("Granite curb block", pos,
                          (0.20, 0.98, 0.25) if axis == 0 else (0.98, 0.20, 0.25),
                          m["pale_concrete"], bevel=0.015)  # fmt: skip
    white = surface("Weathered thermoplastic lane paint", (219, 220, 204), 0.86, 180, 0.004)
    yellow = surface("Street centreline yellow", (222, 178, 46), 0.88, 150, 0.003)
    for axis in (0, 1):
        for side in (-1, 1):

            def xy(a: tuple, c: tuple) -> tuple:
                return a if axis == 0 else c  # noqa: B023

            for lane in (-0.11, 0.11):
                b.box("Double yellow centreline", xy((lane, side * 12, 0.006),
                      (side * 12, lane, 0.006)), xy((0.075, 15, 0.01), (15, 0.075, 0.01)),
                      yellow, bevel=0)  # fmt: skip
            for j in range(8):
                pos = xy((-3.5 + j, side * 5.0, 0.007), (side * 5.0, -3.5 + j, 0.007))
                b.box("Zebra crossing stripe", pos, xy((0.56, 1.3, 0.013), (1.3, 0.56, 0.013)),
                      white, bevel=0)  # fmt: skip
            b.box("Traffic stop line", xy((side * 2.10, -side * 6.05, 0.01),
                  (-side * 6.05, -side * 2.10, 0.01)), xy((3.85, 0.19, 0.014),
                  (0.19, 3.85, 0.014)), white, bevel=0)  # fmt: skip
    for bx, by, w, d, height, color in [(-10, 11, 8, 7, 10, (181, 169, 148)),
                                        (10, 11, 8, 7, 14, (148, 164, 158)),
                                        (12, -11, 7, 8, 9, (172, 139, 111))]:  # fmt: skip
        tint = tuple(int(min(255, jitter(rng, c, 0.05))) for c in color)
        stucco = surface("Facade " + str((bx, by)), tint, 0.88, 40, 0.007)
        b.box("Street building", (bx, by, height / 2), (w, d, height), stucco, bevel=0.04)
        front = by - d / 2 - 0.03
        for level in range(1, int(height / 2.3)):
            for k in range(3):
                x = bx - w * 0.32 + k * w * 0.32
                z = level * 2.25 + 1.1
                b.box("Window stone surround", (x, front, z), (1.58, 0.14, 1.88), m["cream_ptd"],
                      bevel=0.02)  # fmt: skip
                b.box("Reflective building glazing", (x, front - 0.09, z), (1.35, 0.025, 1.61),
                      b.mat("Street window blue grey", (86, 111, 126), 0.12, 0.58))  # fmt: skip
                b.box("Window mullion", (x, front - 0.12, z), (0.045, 0.055, 1.65), m["alu"])
                b.box("Window projecting sill", (x, front - 0.16, z - 0.97), (1.70, 0.34, 0.10),
                      m["cream_ptd"])  # fmt: skip
        b.box("Shopfront glass", (bx, front - 0.03, 1.45), (w - 0.75, 0.07, 2.5),
              b.mat("Shopfront reflection", (72, 95, 105), 0.15, 0.48))  # fmt: skip
        for dx in (-w * 0.35, 0, w * 0.35):
            b.box("Shopfront frame", (bx + dx, front - 0.10, 1.5), (0.075, 0.07, 2.65),
                  m["black_ptd"])  # fmt: skip
        b.box("Shop awning", (bx, front - 0.55, 3.02), (w + 0.1, 1.1, 0.18), m["green"],
              bevel=0.03)  # fmt: skip
        b.cyl("Facade rainwater downpipe", (bx + w / 2 - 0.2, front - 0.11, height / 2), 0.055,
              height, m["steel"])  # fmt: skip
    leaves = surface("Urban tree leaves", (57, 86, 34), 0.94, 40, 0.10)
    for x, y in [(-6.5, 7.3), (7.2, 10.7)]:
        b.cyl("Street tree trunk", (x, y, 1.4), 0.16, 2.8, m["walnut"])
        for dx, dy, z, r in [(-0.6, 0, 3.1, 1.0), (0.55, 0.25, 3.35, 1.0), (0, -0.35, 3.8, 1.1)]:
            b.sphere("Street tree leafy crown", (x + dx, y + dy, z), r, leaves, scale=(1, 1, 1.2))
        b.box("Street tree grate", (x, y, 0.19), (1.25, 1.25, 0.025), m["black_ptd"], bevel=0.015)
    b.box("Signal controller cabinet", (6.8, 6.7, 0.79), (0.80, 0.62, 1.28), m["alu"], bevel=0.035)
    b.box("Controller cabinet door", (6.8, 6.365, 0.79), (0.70, 0.025, 1.14), m["steel"],
          bevel=0.015)  # fmt: skip
    b.cyl("Street sign pole", (-7.6, -4.9, 2.6), 0.050, 5.2, m["steel"])
    b.box("Street name sign", (-7.6, -4.9, 4.82), (1.8, 0.06, 0.34), m["green"], bevel=0.018)
    b.text("Street name", "OAK STREET", (-7.6, -4.942, 4.82), 0.16, m["paperwhite"], plane="XZ")
    paints = [(133, 149, 158), (119, 40, 36), (184, 179, 158), (47, 69, 91), (62, 64, 66),
              (168, 170, 172)]  # fmt: skip
    rng.shuffle(paints)
    sedan("Northbound waiting car", (1.75, -8.7, 0), math.pi / 2, paints[0], m)
    sedan("Eastbound waiting car", (-8.6, -1.75, 0), 0, paints[1], m)
    sedan("Waiting car behind", (1.75, -14.0, 0), math.pi / 2, paints[2], m)
    sedan("North street parked car", (-1.75, 13.5, 0), -math.pi / 2, paints[3], m)


def sky_behind_camera_rays(rgb: tuple[int, int, int]) -> None:
    """The eval's ``camera_background_rgb``: camera rays see a flat sky, lighting keeps the HDRI."""
    scene = bpy.context.scene
    nodes, links = scene.world.node_tree.nodes, scene.world.node_tree.links
    output = next(n for n in nodes if n.type == "OUTPUT_WORLD")
    original = output.inputs["Surface"].links[0].from_socket
    path = nodes.new("ShaderNodeLightPath")
    sky = nodes.new("ShaderNodeBackground")
    sky.inputs["Color"].default_value = b.rgba(rgb)
    sky.inputs["Strength"].default_value = 0.6
    mix = nodes.new("ShaderNodeMixShader")
    links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
    links.new(original, mix.inputs[1])
    links.new(sky.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], output.inputs["Surface"])


def outdoor_light(rng) -> None:  # noqa: ANN001
    """The eval's outdoor setup: studio lights removed, one sun (doubled for -1 EV)."""
    scene = bpy.context.scene
    for light in list(scene.objects):
        if light.type == "LIGHT":
            bpy.data.objects.remove(light, do_unlink=True)
    sun_data = bpy.data.lights.new("Afternoon sunlight", "SUN")
    sun_data.energy, sun_data.angle = 2.0 * SUN_SCALE, math.radians(12)
    sun = bpy.data.objects.new("Afternoon sunlight", sun_data)
    scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(28 + rng.uniform(-4, 4)), math.radians(-20),
                          math.radians(-35 + rng.uniform(-10, 10)))  # fmt: skip


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the street scene for one record."""
    rng = ctx.rng("o52")
    m = st.mats()
    lights = [e for e in rec.entities if e.kind == "signal_lamp"]
    digits = {(e.attrs["direction"], e.attrs["value"]): e for e in rec.entities
              if e.kind == "countdown_digit"}  # fmt: skip
    cam_loc = Vector(camera_location(rng))
    street(m, rng)
    heads, lens_of, digit_obs = {}, {}, {}
    for e in lights:
        d = e.attrs["direction"]
        lamps = [s["lamp"] for s in e.track]
        counts = [int(s["countdown"]) for s in e.track]
        root, lenses, dobs = signal_head(d, lamps, counts, cam_loc, m)
        mast(d, m)
        heads[e.id], lens_of[e.id] = root, lenses
        for v, ob in dobs.items():
            digit_obs[digits[(d, v)].id] = ob
    target = (0.0, 0.0, CAMERA["target_z"])
    cam = b.camera(tuple(cam_loc), target, CAMERA["lens"])
    cam.data.clip_end = 500
    b.studio("leadenhall_market_2k.hdr", 0.75)
    sky_behind_camera_rays((168, 184, 193))
    outdoor_light(rng)
    for ob in bpy.context.scene.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT"
    for ob in bpy.data.materials:
        ad = ob.node_tree.animation_data if ob.node_tree else None
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT"
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = EXPOSURE_EV
    bpy.context.view_layer.update()

    last = rec.frames - 1

    def lens_point(e):  # noqa: ANN001, ANN202
        def at(f: int) -> tuple[float, float, float]:
            lamp = e.track[min(f, last)]["lamp"]
            dz = next(dz for name, dz, _ in LAMPS if name == lamp)
            root = heads[e.id]
            local = Vector((0.0, -0.33, _rel(5.20) + dz))
            return tuple(root.matrix_world @ local)

        return at

    def digit_point(eid: str):  # noqa: ANN202
        ob = digit_obs[eid]
        root = ob.parent
        local = Vector((0.0, -0.33, _rel(3.74)))
        return lambda f: tuple(root.matrix_world @ local)

    entity_objects = {e.id: [heads[e.id]] for e in lights}
    entity_objects.update({eid: [ob] for eid, ob in digit_obs.items()})
    anchors = {e.id: lens_point(e) for e in lights}
    anchors.update({eid: digit_point(eid) for eid in digit_obs})
    identity = {e.id: [lens_of[e.id][e.track[last]["lamp"]]] for e in lights}

    def state_key(f: int) -> str:
        return ";".join(f"{e.track[f]['lamp']}{e.track[f]['countdown']}" for e in lights)

    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=identity,
        state_key=state_key,
        audit={
            "card": CARD,
            "identity_entities": [e.id for e in lights],
            "head_scale": HEAD_SCALE,
            "camera_location": list(cam_loc),
            "exposure_ev": EXPOSURE_EV,
        },
    )
