"""G-26 training design: two glazed plates swapped by a sushi-bar conveyor.

New design (no bench samples, no eval card). The task (``adapters/g26.py``): two objects of
different shape, size and colour stand left and right; from frame 10 to 49 they exchange
places at one constant speed, both at once; from frame 56 an arrow fades in below the object
that started on the side the prompt names.

Concept choice (plan 6.3: three candidates; the owner asked for swaps done by a credible
device on a bar counter, with the identity carrier always visible from the camera). Two
solid objects cannot pass through each other on one line as the source draws it; the swap
needs two paths.

1. **Kaiten-sushi chain conveyor (chosen).** A sushi bar's conveyor is one closed loop of
   slats: its near and far runs move in opposite directions at one speed. A plate on each
   run is carried past the other and the two exchange left and right - both moving at
   once, at one constant speed, starting and stopping together, which is exactly the
   source motion; the runs are far enough apart that the plates never touch and neither
   hides the other. The identity carriers are the plates themselves (kaiten bars colour-
   code their plates), glazed in the record colours and cut in the record shapes (round,
   square, diamond, hexagonal, pentagonal and triangular dishes all exist in Japanese
   tableware). The arrow is an arrow lamp in the counter's lip in front of each place,
   present and unlit at both places from frame 0; the one below the named plate lights
   up over frames 56-64 (the source's fade-in).
2. **Lazy Susan turntable on a bar counter, rejected.** A half turn swaps two cups and
   keeps them on one line at start and end, but the path is a semicircle (x follows a
   cosine, not the source's constant speed), the cup on the far side passes behind the
   other (the identity carrier is hidden mid-swap), and a turntable carrying items is the
   kit of the Out-of-Domain O-85 cake-decorating turntables.
3. **Shell-game cups shuffled by a gantry, rejected.** A gantry can only lift one cup over
   the other, so the moves are sequential, not simultaneous; a cup hides what it covers
   (the owner asked for a visible identity carrier); and a gantry pick-up is the
   Out-of-Domain O-22 kit.

Separation rule: compared with the 50 Out-of-Domain cards; the kitchen-counter designs
(G-147 cutlery tray, G-174 ceramic prep bowls, G-219 mugs, O-56 food moulds), the bakery
designs (O-58/59/60 shortbread, G-161, G-193) and O-22 (gantry) / O-85 (turntables) use
other environments, kits and mechanisms; no card stages a restaurant bar or a conveyor.
Siblings: none named in Appendix B.

Scene (1 unit ~ 10 cm): a hinoki sushi-bar counter in front, the stainless conveyor behind
its lip with two runs of white slats ``LANE_SEP`` apart, a chef's prep counter with a
cutting board and a glass neta case beyond the far run, a slatted back wall with a noren;
on the counter, outside the plates' paths: a celadon tea cup, a hot-water tap, a soy-sauce
bottle, a pickled-ginger box and a chopstick box. One softbox over the conveyor, Standard
view at ``EXPOSURE_EV``; camera ``CAM_ELEV`` deg above the counter, 85 mm.

Mapping: canvas x -> world x at ``S`` units per px about the centre; each plate keeps the
record size (size px x ``S``) and outline (canvas up = away from the camera). Which object
rides the far run (the loop direction) is a seeded nuisance choice; the runs move by the
record displacement, so every plate is where its record says on every frame. Deviations
from the source, each forced by physics: the two plates travel on two runs ``LANE_SEP``
apart instead of one line (they never overlap in the image); the arrow is a fixed-size
lamp, not drawn at 0.8 x the object size. Anchors: plate centres from the record x and the
lane, the lit arrow's centre from the record's arrow x; never from the keyframes.
"""

from __future__ import annotations

import json
import math

from think_gen.blender_train.record import Entity, TaskRecord

FAMILY = "G-26"
VERSION = "g26-v2"
S = 0.0075  # world units per canvas px
LANE_SEP = 2.45  # far-run centre minus near-run centre (> max s1 + s2 = 2.09)
LANE_W = 2.3
SLAT_PITCH = 0.36
PLATE_H = 0.14
LAMP_Y = -2.0  # arrow lamps in the counter lip, in front of the near run
LAMP_LEN, LAMP_W = 0.72, 0.42
LAMP_EMISSION = 40.0
COUNTER_Z = -0.04
CAM_ELEV = 40.0
CAM_DIST = 18.0
CAM_LENS = 85
CAM_TARGET = (0.0, 0.45, 0.0)
EXPOSURE_EV = -1.0
GLAZE_ROUGHNESS = 0.55
PROMPT_RULES = [
    ("two objects, one on the left", "two glazed plates on the sushi conveyor, one on the left"),
    ("left and right objects", "left and right plates"),
    ("draw an arrow below the object", "light the arrow lamp below the plate"),
]


def lanes(seed: int) -> dict[str, float]:
    """World y of the run each object rides: the loop direction is a seeded nuisance."""
    import random

    far = "object1" if random.Random(f"{seed}:loop").random() < 0.5 else "object2"
    near = "object2" if far == "object1" else "object1"
    return {far: LANE_SEP, near: 0.0}


def wx(x_px: float) -> float:
    """Canvas x -> world x."""
    return (x_px - 512.0) * S


def record_outline(e: Entity) -> list[tuple[float, float]]:
    """Outline (canvas px about the centre, y down) of an object entity, from the record.

    Not imported from ``adapters.g26``: the adapters package imports pyarrow, which
    Blender's Python does not have.
    """
    if e.geom.type == "circle":
        r = float(e.geom.params["r"])
        return [(r * math.cos(2 * math.pi * k / 96), -r * math.sin(2 * math.pi * k / 96))
                for k in range(96)]  # fmt: skip
    return [(float(x), float(y)) for x, y in e.geom.params["points"]]


def arrow_alpha(arrow: Entity, f: int) -> float:
    """Record opacity of the arrow on frame ``f`` (0 hidden, 1 opaque)."""
    st = arrow.state(f)
    if not st.get("visible", True):
        return 0.0
    return float(st.get("alpha", 1.0))


def plate_loops(points: list[tuple[float, float]]) -> list[tuple[float, float, list]]:
    """(scale, z, outline) loops of one plate, bottom to top, outline in world xy (y away)."""
    base = [(x * S, -y * S) for x, y in points]
    if len(base) <= 48:
        # Densify straight edges so the bevelled loops stay smooth under the camera.
        dense = []
        for i, a in enumerate(base):
            b = base[(i + 1) % len(base)]
            for k in range(6):
                t = k / 6
                dense.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
        base = dense
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(base, base[1:] + base[:1]))
    if area < 0:
        base.reverse()
    plan = [(0.70, 0.0), (0.70, 0.03), (0.84, 0.035), (0.97, 0.115), (1.0, PLATE_H),
            (0.95, PLATE_H + 0.012), (0.86, PLATE_H - 0.01), (0.80, 0.085)]  # fmt: skip
    return [(k, z, [(x * k, y * k) for x, y in base]) for k, z in plan]


def plate_mesh(points: list[tuple[float, float]]) -> tuple[list, list]:
    """Lofted plate: foot ring, flared wall, rolled rim, recessed well (closed mesh)."""
    loops = plate_loops(points)
    m = len(loops[0][2])
    verts = [(0.0, 0.0, 0.0)]
    for _, z, pts in loops:
        verts.extend((x, y, z) for x, y in pts)
    verts.append((0.0, 0.0, loops[-1][1]))
    top = len(verts) - 1
    faces = [(0, 1 + (j + 1) % m, 1 + j) for j in range(m)]
    for r in range(len(loops) - 1):
        o0, o1 = 1 + r * m, 1 + (r + 1) * m
        for j in range(m):
            j2 = (j + 1) % m
            faces.append((o0 + j, o0 + j2, o1 + j2, o1 + j))
    last = 1 + (len(loops) - 1) * m
    faces.extend((top, last + j, last + (j + 1) % m) for j in range(m))
    return verts, faces


def inradius(shape: str, s: float) -> float:
    """Distance from the plate centre to its nearest edge (world units)."""
    k = {"circle": 1.0, "square": 1.0, "diamond": math.sqrt(0.5),
         "hexagon": math.cos(math.radians(30)), "pentagon": math.cos(math.radians(36)),
         "triangle": 1 / (2 * math.sqrt(3))}[shape]  # fmt: skip
    return k * s * S


def arrow_outline() -> list[tuple[float, float]]:
    """Arrow lamp lens in world xy about its centre, pointing away from the camera (+y)."""
    h, w, sw = LAMP_LEN, LAMP_W, LAMP_W * 0.34
    head = h * 0.42
    y0, y1 = -h / 2, h / 2
    return [(0, y1), (-w / 2, y1 - head), (-sw / 2, y1 - head), (-sw / 2, y0), (sw / 2, y0),
            (sw / 2, y1 - head), (w / 2, y1 - head)]  # fmt: skip


def build(rec: TaskRecord, ctx):  # noqa: ANN001, ANN201, C901 - Blender types
    """Build the scene for one record."""
    import bpy
    import render_designs as b
    import stage as st

    from think_gen.blender_train.blender.common import Built, phrase_map

    m = st.mats()
    rng = ctx.rng("light")
    frames = rec.frames
    lane_y = lanes(ctx.seed)
    o1, o2, arrow = rec.entity("object1"), rec.entity("object2"), rec.entity("arrow")

    def set_visible(ob, on: bool, frame: int) -> None:  # noqa: ANN001
        ob.hide_render = not on
        ob.hide_viewport = not on
        ob.keyframe_insert("hide_render", frame=frame)
        ob.keyframe_insert("hide_viewport", frame=frame)

    # ------------------------------------------------------------------ room
    hinoki = b.mat("Hinoki counter wood", (214, 184, 140), 0.55, noise=0.12)
    dark_wood = b.mat("Stained cedar", (92, 64, 42), 0.6, noise=0.15)
    steel = m["steel"]
    b.box("Restaurant floor", (0, 0, -9.2), (40, 40, 0.2), m["tile"], bevel=0)
    b.box("Back wall", (0, 9.0, 4.0), (40, 0.3, 26), b.mat("Lime plaster", (222, 214, 196),
          0.9, noise=0.08), bevel=0)  # fmt: skip
    for k in range(14):
        b.box("Wall cedar slat", (-6.5 + k * 1.0, 8.8, 4.5), (0.5, 0.1, 9.0), dark_wood,
              bevel=0.01)  # fmt: skip
    noren = b.mat("Indigo noren cloth", (38, 52, 92), 0.95, noise=0.2)
    for k in range(3):
        b.box("Noren panel", (-1.3 + k * 1.3, 8.55, 5.4), (1.2, 0.04, 2.2), noren, bevel=0.01)
    b.cyl("Noren rod", (0, 8.55, 6.55), 0.04, 4.2, dark_wood, axis="X")

    # ------------------------------------------------------------------ counter (customer side)
    b.box("Sushi bar counter top", (0, -3.1, COUNTER_Z - 0.2), (14, 3.2, 0.4), hinoki,
          bevel=0.06)  # fmt: skip
    b.box("Counter front panel", (0, -4.65, -4.6), (14, 0.2, 8.8), dark_wood, bevel=0.02)
    # Arrow lamps: housing, unlit frosted lens at both places, lit lens at the answer.
    housing = b.mat("Black lamp housing", (30, 31, 33), 0.5)
    # g26-probe1: a frosted white lens lit amber read as pale cream next to the unlit one.
    # Smoked lenses stay dark until lit; the lit lens glows saturated amber.
    frosted = b.mat("Smoked acrylic lens", (70, 68, 64), 0.3)
    # The lit lens is the frosted lens plus an amber glow that ramps up with the source's
    # fade-in (opacity (f - 55) / 9 on frames 56-63), like a lamp on a dimmer.
    lit = b.mat("Lit arrow lens", (70, 68, 64), 0.3, emission=LAMP_EMISSION)
    lit_bsdf = lit.node_tree.nodes["Principled BSDF"]
    lit_bsdf.inputs["Emission Color"].default_value = b.rgba((255, 120, 20))
    arrow_pts = arrow_outline()
    lens_faces = [tuple(range(len(arrow_pts)))]
    places = {"left": rec.scene["x_left"], "right": rec.scene["x_right"]}
    ax_px = arrow.state(frames - 1)["x"]
    answer_side = min(places, key=lambda k: abs(places[k] - ax_px))
    if abs(places[answer_side] - ax_px) > 0.5:
        raise ValueError(f"{rec.clip_id}: arrow x {ax_px} is at neither place {places}")
    lit_obj = None
    for side, xp in places.items():
        x = wx(xp)
        b.box(f"Arrow lamp housing {side}", (x, LAMP_Y, COUNTER_Z + 0.005),
              (LAMP_W + 0.16, LAMP_LEN + 0.16, 0.03), housing, bevel=0.03)  # fmt: skip
        b.mesh(f"Unlit arrow lens {side}",
               [(x + px, LAMP_Y + py, COUNTER_Z + 0.022) for px, py in arrow_pts], lens_faces,
               frosted)  # fmt: skip
        if side == answer_side:
            lit_obj = b.mesh("Lit arrow lens",
                             [(x + px, LAMP_Y + py, COUNTER_Z + 0.028) for px, py in arrow_pts],
                             lens_faces, lit)  # fmt: skip
    prev = None
    for f in range(frames):
        v = bool(arrow.state(f).get("visible", True))
        if v != prev:
            set_visible(lit_obj, v, f + 1)
            prev = v
        glow = lit_bsdf.inputs["Emission Strength"]
        glow.default_value = LAMP_EMISSION * arrow_alpha(arrow, f)
        glow.keyframe_insert("default_value", frame=f + 1)

    # ------------------------------------------------------------------ conveyor
    belt_white = b.mat("Conveyor slat white polymer", (226, 228, 224), 0.4)
    b.box("Conveyor stainless trough", (0, LANE_SEP / 2, -0.3), (16, LANE_SEP + LANE_W + 0.4,
          0.5), steel, bevel=0.03)  # fmt: skip
    for yy in (-LANE_W / 2 - 0.08, LANE_SEP + LANE_W / 2 + 0.08):
        b.box("Conveyor guide rail", (0, yy, 0.02), (16, 0.1, 0.12), steel, bevel=0.02)
    b.box("Run divider rail", (0, LANE_SEP / 2, 0.02), (16, 0.12, 0.1), steel, bevel=0.02)
    # Displacement of each run on frame f: the plate it carries moves by its record delta.
    disp = {}
    for e in (o1, o2):
        x0 = e.state(0)["x"]
        disp[e.id] = [wx(e.state(f)["x"]) - wx(x0) for f in range(frames)]
    lane_roots = {}
    for e in (o1, o2):
        y = lane_y[e.id]
        root = b.root(f"Conveyor run carrying {e.id}")
        lane_roots[e.id] = root
        n = int(16 / SLAT_PITCH) + 8
        for k in range(n):
            x = -8.0 - 1.4 + k * SLAT_PITCH
            b.box("Conveyor top slat", (x, y, -0.03), (SLAT_PITCH - 0.03, LANE_W, 0.06),
                  belt_white, root, bevel=0.015)  # fmt: skip
        for f in range(frames):
            root.location = (disp[e.id][f], 0.0, 0.0)
            root.keyframe_insert("location", frame=f + 1)

    # ------------------------------------------------------------------ plates
    rice = b.mat("Sushi rice", (240, 238, 228), 0.75, noise=0.4)
    fish = b.mat("Salmon slice", (238, 122, 78), 0.35, noise=0.15)
    fat = b.mat("Salmon fat line", (250, 214, 190), 0.4)
    entity_objects: dict = {}
    identity_objects: dict = {}
    anchors: dict = {}
    for e in (o1, o2):
        shape, s = e.attrs["shape"], e.attrs["size"]
        x0 = wx(e.state(0)["x"])
        y = lane_y[e.id]
        root = b.root(f"Plate {e.id}", (x0, y, 0.0), lane_roots[e.id])
        glaze = b.mat(f"Plate glaze {e.id} {tuple(e.color)}", tuple(e.color), GLAZE_ROUGHNESS)
        glaze.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.2
        verts, faces = plate_mesh(record_outline(e))
        plate = b.mesh(f"Glazed {shape} plate {e.id}", verts, faces, glaze, root)
        bev = plate.modifiers.new("Glaze edge", "BEVEL")
        bev.width, bev.segments = 0.008, 2
        # One nigiri, scaled to the dish so it never reaches the rim.
        L = min(0.5, 1.1 * inradius(shape, s))
        nig = b.root("Nigiri", (0, 0, 0.085), root)
        b.box("Nigiri rice", (0, 0, 0.05 * L / 0.5), (L, 0.45 * L, 0.2 * L), rice, nig,
              bevel=0.08 * L)  # fmt: skip
        b.box("Nigiri salmon slice", (0, 0, 0.225 * L), (1.08 * L, 0.5 * L, 0.05 * L), fish,
              nig, bevel=0.02 * L)  # fmt: skip
        for k in (-0.3, 0.0, 0.3):
            fl = b.box("Salmon fat line", (k * L, 0, 0.252 * L), (0.035 * L, 0.48 * L, 0.004 * L),
                       fat, nig, bevel=0)  # fmt: skip
            fl.rotation_euler.z = 0.5
        entity_objects[e.id] = [root]
        identity_objects[e.id] = [plate]
        anchors[e.id] = lambda f, e=e, y=y: (wx(e.state(f)["x"]), y, PLATE_H)
    ax = wx(arrow.state(frames - 1)["x"])
    entity_objects["arrow"] = [lit_obj]
    anchors["arrow"] = lambda f, ax=ax: (ax, LAMP_Y, COUNTER_Z + 0.028)

    # ------------------------------------------------------------------ counter props
    celadon = b.mat("Celadon glaze", (150, 182, 160), 0.3)
    cup = b.root("Yunomi tea cup", (-2.25, -3.2, COUNTER_Z))
    b.lathe("Yunomi tea cup body", [(0.0, 0.0), (0.02, 0.2), (0.55, 0.24), (0.6, 0.25),
            (0.6, 0.2), (0.08, 0.17)], celadon, cup)  # fmt: skip
    b.cyl("Green tea", (0, 0, 0.5), 0.2, 0.02, b.mat("Green tea", (150, 150, 70), 0.1), cup)
    tap = b.root("Hot water tap", (-2.75, -1.8, COUNTER_Z))
    b.cyl("Tap base", (0, 0, 0.05), 0.12, 0.1, m["chrome"], tap)
    b.cyl("Tap column", (0, 0, 0.35), 0.05, 0.6, m["chrome"], tap)
    b.cyl("Tap spout", (0, -0.15, 0.6), 0.035, 0.32, m["chrome"], tap, axis="Y")
    b.box("Tap push button", (0, 0.02, 0.7), (0.12, 0.1, 0.05), m["black"], tap, bevel=0.01)
    soy = b.root("Soy sauce bottle", (2.3, -3.05, COUNTER_Z))
    b.lathe("Soy bottle glass", [(0.0, 0.0), (0.02, 0.16), (0.32, 0.17), (0.42, 0.1),
            (0.5, 0.07)], b.mat("Soy bottle glass", (60, 40, 30), 0.15), soy)  # fmt: skip
    b.cyl("Soy bottle cap", (0, 0, 0.55), 0.08, 0.1, m["red"], soy)
    b.cyl("Soy bottle spout", (0.07, 0, 0.6), 0.02, 0.1, m["red"], soy, axis="X")
    gari = b.root("Pickled ginger box", (2.8, -2.2, COUNTER_Z))
    b.box("Ginger box", (0, 0, 0.14), (0.55, 0.55, 0.28), dark_wood, gari, bevel=0.02)
    b.box("Ginger box lid", (0, 0, 0.3), (0.58, 0.58, 0.05), dark_wood, gari, bevel=0.015)
    b.cyl("Ginger box knob", (0, 0, 0.35), 0.05, 0.06, m["black"], gari)
    chop = b.root("Chopstick box", (0.9, -3.85, COUNTER_Z))
    b.box("Chopstick box body", (0, 0, 0.12), (1.0, 0.32, 0.24), hinoki, chop, bevel=0.02)
    for k in range(4):
        b.box("Chopsticks", (0, -0.1 + k * 0.06, 0.26), (0.95, 0.03, 0.03),
              b.mat("Bamboo", (206, 172, 112), 0.6), chop, bevel=0.005)  # fmt: skip

    # ------------------------------------------------------------------ chef side
    b.box("Chef prep counter", (0, 5.6, -0.6), (14, 2.6, 0.3), steel, bevel=0.02)
    b.box("Hinoki cutting board", (-1.6, 5.4, -0.38), (2.6, 1.3, 0.14), hinoki, bevel=0.03)
    case = b.root("Glass neta case", (1.7, 5.6, -0.45))
    b.box("Neta case base", (0, 0, 0.08), (3.2, 1.1, 0.16), steel, case, bevel=0.02)
    b.box("Neta case glass", (0, 0, 0.5), (3.2, 1.1, 0.7), m["glassy"], case, bevel=0.02)
    fish_colors = ((222, 98, 70), (196, 40, 52), (238, 214, 180))
    for k, c in enumerate(fish_colors):
        b.box("Fish block on ice", (-1.0 + k * 1.0, 0, 0.3), (0.7, 0.45, 0.22),
              b.mat(f"Neta fish {k}", c, 0.4), case, bevel=0.04)  # fmt: skip
    b.box("Crushed ice bed", (0, 0, 0.18), (3.0, 0.9, 0.04), m["white"], case, bevel=0.01)

    # ------------------------------------------------------------------ camera, light
    el = math.radians(CAM_ELEV)
    tx, ty, tz = CAM_TARGET
    cam = b.camera((tx, ty - CAM_DIST * math.cos(el), tz + CAM_DIST * math.sin(el)),
                   CAM_TARGET, CAM_LENS)  # fmt: skip
    cam.data.clip_end = 300
    b.studio("art_studio_2k.hdr", 0.55 * (1 + rng.uniform(-0.08, 0.08)))
    b.area("Close-up softbox", (0.0, LANE_SEP / 2, 9.0), 1400 * (1 + rng.uniform(-0.08, 0.08)),
           9.0, (0.0, LANE_SEP / 2, 0.0), (1, 0.97, 0.92))  # fmt: skip
    scene = bpy.context.scene
    view = scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV
    for ob in scene.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT"
    bpy.context.view_layer.update()

    def state_key(f: int) -> str:
        return json.dumps([o1.state(f)["x"], round(arrow_alpha(arrow, f), 4)])

    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            "identity_entities": ["object1", "object2"],
            "lanes": {k: ("far" if v else "near") for k, v in lane_y.items()},
            "arrow_place": "right" if ax > 0 else "left",
            "hdri": "art_studio_2k.hdr",
            "unstaged": ["same-line pass-through (two conveyor runs instead)",
                         "arrow drawn at 0.8 x object size (fixed lamp instead)"],
        },
        state_key=state_key,
        identity_objects=identity_objects,
    )
