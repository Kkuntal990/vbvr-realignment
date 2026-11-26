"""G-199 training design (new, no bench samples): cords pinned across a wall map.

**Task.** 3-6 straight segments (4-7 px strokes, 467-768 px long) cross on a white canvas; a
red circle appears on every intersection point, one per frame from frame 9, and all stay.

**Three candidate concepts** (plan 6.3, step 2):

1. *Coloured cords pinned across a wall map in a mountain-rescue control room* (the
   Appendix B seed "crossed cords on a map board"). Each segment is a braided cord tied to
   a map pin at each end and pulled taut across a topographic map on a cork board, the way
   bearing lines and search legs are strung on a planning map; a later cord lies over an
   earlier one where they cross (the source's draw order), riding over it in a straight taut
   line. The marks are red rings of light from the ultra-short-throw projector on its wall
   arm above the board (the board is a projection map wall); the projector is in the frame
   and dark from frame 0, and it draws one ring per frame, exactly the source's schedule.
   Physically sound: a taut cord between two pins is straight and stays put, and a
   projector can draw a ring anywhere on the board without anything moving.
2. *String lines on stakes over a building plot*. Rejected by the separation rule: twisted
   rope between stakes on a lawn, circled where two lines cross, is the Out-of-Domain G-169
   design (``lawn_yard`` / ``signs``, "Foundation corner string intersection") - the named
   near twin of this family.
3. *Pick-up sticks or dowels on a table*. Rejected: a stick lying across another rests on
   it and tilts, so a pile of 3-6 sticks with 2-9 crossings cannot stay flat and straight
   (the source lines are exactly straight and coplanar), sticks have one length while the
   source lengths vary 467-768 px, and nothing could put a circle on a crossing.

Chosen: 1. **Separation check** against the 50 Out-of-Domain cards (``cards.json``): G-169
(ropes on stakes on a lawn, the near twin), G-250 (acrylic templates on paper), G-222 (rubber
balls), G-136 (gobos / LEGO on a bench), G-212 / G-206 (signs) and O-18 (office optics
worksheet): no Out-of-Domain card uses a wall map, cords on pins, a cork board, a projector or
a control room. The setting is indoors and vertical (a wall), the twin's is an outdoor lawn
seen from above.

**Scene.** A rescue team's control room: a cork board in an aluminium frame on a painted
wall, a topographic map sheet on it (cream paper, woodland tint, pale lakes and faint brown
contour lines, all procedural; no straight printed lines, which would read as extra
segments), the cords on pearl-headed map pins, the projector clamped to the board's top rail
above the map, and up to three planning notes pinned to the map (a ruled index card, a
yellow note, a photo print) where they clear every cord, pin and ring by ``NOTE_CLEAR`` px.
One softbox centred in front of the board, a dim studio HDRI, Standard view at
``EXPOSURE_EV``. Camera: perspective, from the front-left (``CAM_YAW``) and slightly above
(``CAM_ELEV``), fitted tightly to every pin, every ring and the projector body (probe 1
framed the whole map and the desk below it: cords rendered 1.3-2.3 px wide and three
rings spanned 23 px, under the verifier's 24 px floor).

**Mapping.** 1 source px = ``S`` world units (1 mm at 1 unit = 10 cm) on the board plane
(canvas x -> world x, canvas y down -> world z down); "height" is the distance off the paper
toward the room (-y). A cord's diameter is its stroke width (4-7 mm); it runs from the pin at
``start`` to the pin at ``end``. Cords are laid in list order, each one a taut polyline over
every earlier cord it overlaps (the upper convex hull of its pins and the tops of the cords
beneath), so cords never interpenetrate and nothing sags. Ring ``k`` is a band of red light
(outer radius ``RING_OUT``, larger than the source's 17 px so that it spans the verifier's
24 px floor at 512^2; the source radius carries no task information) centred on recorded
point ``k``, draped over the paper and the cord tops beneath it; hidden before frame 9 + k,
lit from then on.

**Register (D6).** Clips flagged ``touch_uncircled`` by the adapter (121 of 10,000: two
cords touch side by side at a shallow angle and the source leaves them uncircled) are
refused here (raise); ``end_on_stroke`` clips (787) are followed: the cord end lies on the
other cord and the source circles it. See ``adapters/g199.py``.

**Probe history.** g199-probe1 (v1) framed the whole map sheet and a desk with props below
it: cords rendered 1.3-2.3 px wide (their colours lost) and three rings spanned 23 px, under
the verifier's 24 px floor. v2 fits the camera tightly to the pins, rings and projector (the
projector moved onto the board's top rail so it stays in frame), drops the out-of-frame
desk, pins planning notes into the free map area and fades the contours: g199-probe2 8/8.
v3 enlarges the map-pin heads (4.2 -> 5.5 mm) so the pins read at 512^2.

Entities: ``line_i`` -> cord i with its two pins and knots; ``circle_k`` -> ring k.
Anchors: a point on each cord's axis away from every ring and crossing, and a point on each
ring's band away from the other rings, both from the record geometry.
"""

from __future__ import annotations

import math

from think_gen.blender_train.record import TaskRecord

FAMILY = "G-199"
VERSION = "g199-v3"
# Copied from ``adapters/g199.py`` (the adapter package imports pyarrow, which Blender's
# Python lacks); ``tests/blender_train/test_g199.py`` asserts the copies agree.
FIRST_CIRCLE = 9
S = 0.01  # world units per source px
BOARD_Z = 14.0  # world z of the canvas centre (1.4 m)
CORK_FRONT = -0.15  # cork face (the wall face is y = 0)
PAPER_Y = -0.153  # map sheet face; heights grow toward -y
PAPER_HALF = 5.6  # map sheet half size (canvas 1024 px = 10.24 units)
CORK_HALF = 6.4
PIN_HEAD_R, PIN_HEAD_H = 0.055, 0.13  # map pin head radius, head centre off the paper
PROJ_GAP = 40.0  # projector underside above the canvas top (px)
NOTE_SPAN, NOTE_CLEAR = 60.0, 45.0  # notes: search box around the cords; clearance (px)
KNOT_K = 1.35  # knot radius as a share of the cord radius
RING_OUT, RING_IN = 0.40, 0.33  # projected ring band (world units)
RING_N = 160
LASER_RGB = (255, 22, 14)
RING_EMISSION = 9.0
DRAPE = 0.0012  # light band sits this far off whatever surface it lands on
EXPOSURE_EV = -1.0
CAM_YAW, CAM_ELEV, CAM_LENS = -12.0, 4.0, 50.0
FRAME_MARGIN = 0.035
PROMPT_RULES = [
    (
        "Circle all intersection points of the line segments with red circles.",
        "Circle all intersection points of the cords pinned across the wall map with red "
        "rings of projector light.",
    ),
]


def to_world(x: float, y: float, h: float = 0.0) -> tuple[float, float, float]:
    """Canvas px (+ height off the paper, world units) -> world point on the board."""
    return ((x - 512.0) * S, PAPER_Y - h, BOARD_Z + (512.0 - y) * S)


def upper_hull(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Upper convex hull of (s, h) points sorted by s: the path of a taut cord over them."""
    pts = sorted(points)
    merged: list[tuple[float, float]] = []
    for s, h in pts:
        if merged and abs(merged[-1][0] - s) < 1e-9:
            merged[-1] = (s, max(merged[-1][1], h))
        else:
            merged.append((s, h))
    hull: list[tuple[float, float]] = []
    for p in merged:
        while len(hull) >= 2:
            (s0, h0), (s1, h1) = hull[-2], hull[-1]
            # keep a strictly concave (upper) chain
            if (s1 - s0) * (p[1] - h0) - (h1 - h0) * (p[0] - s0) >= 0:
                hull.pop()
            else:
                break
        hull.append(p)
    return hull


def hull_height(hull: list[tuple[float, float]], s: float) -> float:
    """Height of a taut cord's centre at arc length ``s`` (piecewise linear)."""
    if s <= hull[0][0]:
        return hull[0][1]
    for (s0, h0), (s1, h1) in zip(hull, hull[1:]):
        if s <= s1:
            return h0 + (h1 - h0) * (s - s0) / max(s1 - s0, 1e-12)
    return hull[-1][1]


def cord_frame(line: dict) -> tuple[tuple[float, float], tuple[float, float], float]:
    """(start canvas px, unit direction in canvas px, length in world units)."""
    (x0, y0), (x1, y1) = line["start"], line["end"]
    L = math.hypot(x1 - x0, y1 - y0)
    return (x0, y0), ((x1 - x0) / L, (y1 - y0) / L), L * S


def closest_on(line: dict, px: float, py: float) -> tuple[float, float]:
    """(arc length in world units, perpendicular distance in world units) of a canvas point."""
    (x0, y0), (ux, uy), L = cord_frame(line)
    t = (px - x0) * ux + (py - y0) * uy
    t = max(0.0, min(L / S, t))
    cx, cy = x0 + t * ux, y0 + t * uy
    return t * S, math.hypot(px - cx, py - cy) * S


def seg_closest_pair(a: dict, b_: dict) -> tuple[float, float, float]:
    """Closest approach of two cords' axes: (arc length on a, arc length on b, distance), world."""
    best = None
    (ax, ay), (aux, auy), la = cord_frame(a)
    n = max(8, int(la / S / 4))
    for k in range(n + 1):
        t = la / S * k / n
        px, py = ax + aux * t, ay + auy * t
        sb, d = closest_on(b_, px, py)
        if best is None or d < best[2]:
            best = (t * S, sb, d)
    # refine around the best sample
    t0 = best[0] / S
    step = la / S / n
    for _ in range(30):
        cands = [t0 - step, t0, t0 + step]
        scored = []
        for t in cands:
            t = max(0.0, min(la / S, t))
            px, py = ax + aux * t, ay + auy * t
            sb, d = closest_on(b_, px, py)
            scored.append((d, t, sb))
        d, t0, sb = min(scored)
        step /= 2
    return t0 * S, sb, d


def lay_cords(lines: list[dict]) -> list[list[tuple[float, float]]]:
    """Taut profile (arc length, centre height) of every cord, laid in list order."""
    hulls: list[list[tuple[float, float]]] = []
    for i, ln in enumerate(lines):
        r = ln["thickness"] * S / 2
        L = cord_frame(ln)[2]
        pts = [(0.0, r), (L, r)]
        for j in range(i):
            rj = lines[j]["thickness"] * S / 2
            si, sj, d = seg_closest_pair(ln, lines[j])
            if d >= r + rj:
                continue
            top = hull_height(hulls[j], sj) + rj
            # Clearance over the lower cord where the axes come closest (they cross there).
            need = top - rj + math.sqrt(max((r + rj) ** 2 - d * d, 0.0))
            pts.append((si, max(need, r)))
        hulls.append(upper_hull(pts))
    return hulls


def surface_height(lines: list[dict], hulls: list, px: float, py: float) -> float:
    """Height of the highest surface (paper or a cord top) at a canvas point."""
    h = 0.0
    for ln, hull in zip(lines, hulls):
        r = ln["thickness"] * S / 2
        s, d = closest_on(ln, px, py)
        if d < r:
            h = max(h, hull_height(hull, s) + math.sqrt(r * r - d * d))
    return h


def build(rec: TaskRecord, ctx):  # noqa: ANN001, ANN201, C901 - Blender types
    """Build the control-room map wall for one record."""
    import bpy
    import render_any as ra
    import render_designs as b
    import stage as st
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    from think_gen.blender_train.blender.common import Built, phrase_map

    if "touch_uncircled" in rec.flags:
        raise ValueError(f"{rec.clip_id}: refused (D6 touch_uncircled: cords touch uncircled)")
    rng = ctx.rng("props")
    m = st.mats()
    cords_e = [e for e in rec.entities if e.kind == "segment"]
    rings_e = [e for e in rec.entities if e.kind == "answer_ring"]
    lines = [
        {"start": e.attrs["start"], "end": e.attrs["end"], "thickness": e.attrs["thickness"]}
        for e in cords_e
    ]
    hulls = lay_cords(lines)

    # ---------------------------------------------------------------- room, wall, board
    wall = b.mat("Painted plaster wall", (206, 202, 192), 0.85, noise=0.12)
    b.box("Control room wall", (0, 0.4, 12.0), (60, 0.8, 30), wall, bevel=0)
    b.box("Floor", (0, -15, -0.1), (60, 32, 0.2), b.pbr("Concrete048", (120, 118, 112), 0.5),
          bevel=0)  # fmt: skip
    cork = b.mat("Cork board", (172, 128, 84), 0.9, noise=0.55)
    b.box("Cork board", (0, CORK_FRONT / 2, BOARD_Z), (2 * CORK_HALF, -CORK_FRONT,
          2 * CORK_HALF), cork, bevel=0.005)  # fmt: skip
    alu = m["alu"]
    fw, fd = 0.16, 0.24
    for sx in (-1, 1):
        b.box("Board frame side", (sx * (CORK_HALF + fw / 2), -fd / 2, BOARD_Z),
              (fw, fd, 2 * CORK_HALF + 2 * fw), alu, bevel=0.02)  # fmt: skip
        b.box("Board frame rail", (0, -fd / 2, BOARD_Z + sx * (CORK_HALF + fw / 2)),
              (2 * CORK_HALF + 2 * fw, fd, fw), alu, bevel=0.02)  # fmt: skip
    paper = b.mesh(
        "Topographic map sheet",
        [(-PAPER_HALF, PAPER_Y, BOARD_Z - PAPER_HALF), (PAPER_HALF, PAPER_Y, BOARD_Z - PAPER_HALF),
         (PAPER_HALF, PAPER_Y, BOARD_Z + PAPER_HALF), (-PAPER_HALF, PAPER_Y, BOARD_Z + PAPER_HALF)],
        [(0, 1, 2, 3)], map_material(rng),
    )  # fmt: skip
    for cx, cz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):  # corner pins holding the sheet
        x, z = cx * (PAPER_HALF - 0.12), BOARD_Z + cz * (PAPER_HALF - 0.12)
        b.sphere("Sheet corner pin", (x, PAPER_Y - 0.05, z), 0.035, m["chrome"])
    del paper

    # ---------------------------------------------------------------- cords and pins
    pin_head = b.mat("Map pin head pearl", (236, 234, 226), 0.3)
    steel = m["steel"]
    cord_objs: dict[str, list] = {}
    for e, ln, hull in zip(cords_e, lines, hulls):
        r = ln["thickness"] * S / 2
        (x0, y0), (ux, uy), L = cord_frame(ln)
        braid = cord_material(f"Braided cord {e.id} {tuple(e.color)}", tuple(e.color))
        coords = []
        ss = sorted({0.0, L, *[p[0] for p in hull]} | {L * k / 24 for k in range(25)})
        for s in ss:
            t = s / S
            coords.append(to_world(x0 + ux * t, y0 + uy * t, hull_height(hull, s)))
        cord = b.tube(f"Cord {e.id}", coords, r, braid)
        parts = [cord]
        for s, end in ((0.0, ln["start"]), (L, ln["end"])):
            h = hull_height(hull, s)
            parts.append(b.sphere(f"Cord knot {e.id}", to_world(end[0], end[1], h), r * KNOT_K,
                                  braid))  # fmt: skip
            shank = b.cyl(f"Pin shank {e.id}", to_world(end[0], end[1], PIN_HEAD_H / 2), 0.006,
                          PIN_HEAD_H, steel, axis="Y", vertices=10)  # fmt: skip
            head = b.sphere(f"Pin head {e.id}", to_world(end[0], end[1], max(PIN_HEAD_H,
                            h + r + PIN_HEAD_R * 0.6)), PIN_HEAD_R, pin_head)  # fmt: skip
            parts += [shank, head]
        cord_objs[e.id] = parts

    # ---------------------------------------------------------------- projected rings
    ring_objs: dict[str, object] = {}
    for k, e in enumerate(rings_e):
        cx, cy = e.track[0]["x"], e.track[0]["y"]
        verts, faces = [], []
        for j in range(RING_N):
            a = 2 * math.pi * j / RING_N
            for rr in (RING_OUT, RING_IN):
                px, py = cx + rr / S * math.cos(a), cy + rr / S * math.sin(a)
                h = surface_height(lines, hulls, px, py) + DRAPE * (1 + 0.15 * k)
                verts.append(to_world(px, py, h))
        for j in range(RING_N):
            n = (j + 1) % RING_N
            faces.append((2 * j, 2 * n, 2 * n + 1, 2 * j + 1))
        ob = b.mesh(f"Projected ring {e.id}", verts, faces, ring_material())
        ob.visible_shadow = False
        appear = int(e.attrs["appears"])
        ra.set_visible(ob, False, 1)
        ra.set_visible(ob, True, appear + 1)
        ring_objs[e.id] = ob
    for ob in ring_objs.values():
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT"

    # ---------------------------------------------------------------- projector on its arm
    # An ultra-short-throw projector clamped to the board's top rail, hanging just above the
    # map area (its underside ``PROJ_GAP`` px above the canvas top), so it stays in the frame
    # when the camera is fitted tightly to the cords.
    top = BOARD_Z + CORK_HALF + fw
    proj = b.root("Short-throw projector")
    pz0 = BOARD_Z + 5.12 + PROJ_GAP * S  # underside of the body
    shell = b.mat("Projector shell", (226, 226, 222), 0.4)
    b.box("Projector rail clamp", (0, -0.36, top - fw / 2), (0.7, 0.3, 0.34), m["black_ptd"],
          proj, bevel=0.03)  # fmt: skip
    b.box("Projector arm", (0, -0.6, (top - fw / 2 + pz0 + 0.9) / 2), (0.24, 0.2,
          top - fw / 2 - pz0 - 0.9 + 0.2), m["black_ptd"], proj, bevel=0.02)  # fmt: skip
    body_c = (0.0, -1.75, pz0 + 0.45)
    b.box("Projector body", body_c, (3.6, 2.4, 0.9), shell, proj, bevel=0.12)
    b.box("Projector lens window", (0, -0.54, pz0 + 0.5), (1.4, 0.05, 0.42),
          b.mat("Projector lens glass", (24, 26, 30), 0.08), proj, bevel=0.02)  # fmt: skip
    for k in range(8):
        b.box("Projector vent", (-1.2 + 0.12 * k, -2.96, pz0 + 0.5), (0.05, 0.02, 0.5),
              m["black_ptd"], proj, bevel=0)  # fmt: skip
    b.tube("Projector cable", [(1.8, -1.6, pz0 + 0.5), (2.3, -1.2, pz0 + 0.7),
           (2.6, -0.3, top), (2.6, -0.1, top + 3.0)], 0.035, m["black_ptd"])  # fmt: skip
    body_pts = [Vector((body_c[0] + sx * 1.8, body_c[1] + sy * 1.2, body_c[2] + sz * 0.45))
                for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]  # fmt: skip

    # ---------------------------------------------------------------- notes pinned to the map
    # Planning notes pinned where they clear every cord, pin and ring by ``NOTE_CLEAR`` px,
    # inside the region the camera will show (the cords' box grown by ``NOTE_SPAN``).
    ex = [p for ln in lines for p in (ln["start"], ln["end"])]
    nx0 = min(p[0] for p in ex) - NOTE_SPAN
    nx1 = max(p[0] for p in ex) + NOTE_SPAN
    ny0 = min(p[1] for p in ex) - NOTE_SPAN
    ny1 = max(p[1] for p in ex) + NOTE_SPAN
    note_kinds = [
        ("Ruled index card", (240, 238, 230), (150, 100)),
        ("Yellow planning note", (238, 214, 120), (95, 95)),
        ("Pinned photo print", (70, 84, 72), (140, 95)),
    ]
    placed_notes = []
    head_blue = b.mat("Note pin head blue", (40, 70, 150), 0.35)
    ring_c = [(e.track[0]["x"], e.track[0]["y"]) for e in rings_e]

    def note_free(cx: float, cy: float, w: float, h: float) -> bool:
        if not (-30 < cx - w / 2 and cx + w / 2 < 1054 and 10 < cy - h / 2 and
                cy + h / 2 < 1054):  # fmt: skip
            return False
        half = math.hypot(w, h) / 2
        for ln in lines:
            if closest_on(ln, cx, cy)[1] / S < half + NOTE_CLEAR:
                return False
        for px, py in ex + ring_c:
            if math.hypot(px - cx, py - cy) < half + NOTE_CLEAR + RING_OUT / S:
                return False
        return all(math.hypot(cx - qx, cy - qy) > half + qh + 20 for qx, qy, qh in placed_notes)

    for k, (label, rgb, (w, h)) in enumerate(note_kinds):
        cand = [(x, y) for x in range(int(nx0), int(nx1) + 1, 20)
                for y in range(int(ny0), int(ny1) + 1, 20)]  # fmt: skip
        rng.shuffle(cand)
        spot = next(((x, y) for x, y in cand if note_free(x, y, w, h)), None)
        if spot is None:
            continue
        x, y = spot
        placed_notes.append((x, y, math.hypot(w, h) / 2))
        tilt = math.radians(rng.uniform(-6, 6))
        note = b.root(label, to_world(x, y, 0.004))
        note.rotation_euler.y = tilt
        b.box(f"{label} sheet", (0, 0, 0), (w * S, 0.006, h * S),
              b.mat(f"{label} paper", rgb, 0.85, noise=0.1), note, bevel=0)  # fmt: skip
        if k == 0:
            for r in range(5):
                zr = (h / 2 - 22 - 15 * r) * S
                rule = b.mat("Card rule grey", (150, 156, 170), 0.9)
                dims = (w * 0.8 * S, 0.002, 0.012)
                b.box("Card rule", (0, -0.004, zr), dims, rule, note, bevel=0)
        if k == 2:
            b.box("Photo image", (0, -0.004, 0), ((w - 10) * S, 0.002, (h - 10) * S),
                  photo_material(rng), note, bevel=0)  # fmt: skip
        b.sphere(f"{label} pin", (0, -0.05, (h / 2 - 8) * S), 0.035, head_blue, note)

    # ---------------------------------------------------------------- light and view
    world = bpy.data.worlds.new("Control room environment")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.42, 0.43, 0.45, 1)
    bg.inputs["Strength"].default_value = 0.35 * (1 + rng.uniform(-0.08, 0.08))
    hdri = b.ASSETS / "hdri" / "art_studio_2k.hdr"
    if hdri.exists():
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri), check_existing=True)
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    # One softbox centred in front of the map, aimed at its centre.
    b.area("Front softbox", (0, -12.0, BOARD_Z + 2.0), 1700 * (1 + rng.uniform(-0.06, 0.06)),
           9.0, (0, 0, BOARD_Z), (1, 0.98, 0.95))  # fmt: skip
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV

    # Tight framing: every pin, every ring and the projector body (cords render ~2-3.5 px).
    pin = PIN_HEAD_R / S + 4
    pts = [Vector(to_world(x + dx, y + dy, PIN_HEAD_H)) for x, y in ex
           for dx, dy in ((pin, 0), (-pin, 0), (0, pin), (0, -pin))]  # fmt: skip
    pts += [Vector(to_world(cx + dx, cy + dy)) for cx, cy in ring_c
            for dx, dy in ((RING_OUT / S, 0), (-RING_OUT / S, 0), (0, RING_OUT / S),
                           (0, -RING_OUT / S))]  # fmt: skip
    pts += body_pts
    yaw, el = math.radians(CAM_YAW), math.radians(CAM_ELEV)
    direction = Vector((math.sin(yaw) * math.cos(el), -math.cos(yaw) * math.cos(el),
                        math.sin(el)))  # fmt: skip
    target = Vector((0.0, PAPER_Y, BOARD_Z + 0.5))
    cam = b.camera(tuple(target + direction * 30), tuple(target), CAM_LENS)
    cam.data.sensor_width = 36
    cam.data.clip_end = 300
    scene = bpy.context.scene

    def fits(dist: float) -> bool:
        cam.location = target + direction * dist
        bpy.context.view_layer.update()
        for p in pts:
            v = world_to_camera_view(scene, cam, p)
            if not (FRAME_MARGIN <= v.x <= 1 - FRAME_MARGIN and FRAME_MARGIN <= v.y <= 1 -
                    FRAME_MARGIN and v.z > 0):  # fmt: skip
                return False
        return True

    for _ in range(4):  # fit the distance, then centre the points' projected box
        lo, hi = 3.0, 120.0
        assert fits(hi), "board does not fit the frame"
        for _ in range(36):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if fits(mid) else (mid, hi)
        fits(hi)
        vs = [world_to_camera_view(scene, cam, p) for p in pts]
        dx = (min(v.x for v in vs) + max(v.x for v in vs)) / 2 - 0.5
        dy = (min(v.y for v in vs) + max(v.y for v in vs)) / 2 - 0.5
        width = hi * cam.data.sensor_width / cam.data.lens
        right = cam.matrix_world.to_3x3() @ Vector((1, 0, 0))
        up = cam.matrix_world.to_3x3() @ Vector((0, 1, 0))
        target = target + right * (dx * width) + up * (dy * width)
        cam.location = target + direction * hi
        cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    fits(hi)
    bpy.context.view_layer.update()

    # ---------------------------------------------------------------- anchors
    centres = [(e.track[0]["x"], e.track[0]["y"]) for e in rings_e]
    anchors = {}
    for e, ln, hull in zip(cords_e, lines, hulls):
        (x0, y0), (ux, uy), L = cord_frame(ln)
        best = None
        for k in range(5, 96):
            t = L / S * k / 100
            px, py = x0 + ux * t, y0 + uy * t
            clear = min([math.hypot(px - cx, py - cy) for cx, cy in centres] or [1e9])
            for o in lines:
                if o is not ln:
                    clear = min(clear, closest_on(o, px, py)[1] / S + 30)
            if best is None or clear > best[0]:
                best = (clear, px, py, hull_height(hull, t * S))
        pt = to_world(best[1], best[2], best[3])
        anchors[e.id] = (lambda p: lambda f: p)(pt)
    for e, (cx, cy) in zip(rings_e, centres):
        best = None
        for j in range(72):
            a = 2 * math.pi * j / 72
            rr = (RING_OUT + RING_IN) / 2 / S
            px, py = cx + rr * math.cos(a), cy + rr * math.sin(a)
            clear = min([math.hypot(px - ox, py - oy) for ox, oy in centres if (ox, oy) !=
                         (cx, cy)] or [1e9])  # fmt: skip
            if best is None or clear > best[0]:
                best = (clear, px, py)
        pt = to_world(best[1], best[2], surface_height(lines, hulls, best[1], best[2]) + DRAPE)
        anchors[e.id] = (lambda p: lambda f: p)(pt)

    def key(f: int) -> str:
        return "rings:%d" % sum(1 for e in rings_e if f >= int(e.attrs["appears"]))

    return Built(
        camera=cam,
        entity_objects={
            **{k: v for k, v in cord_objs.items()},
            **{k: [v] for k, v in ring_objs.items()},
        },  # fmt: skip
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            "identity_entities": [],
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "scale_world_per_px": S,
            "camera": {
                "yaw": CAM_YAW,
                "elevation": CAM_ELEV,
                "lens": CAM_LENS,
                "distance": round(hi, 3),
            },  # fmt: skip
            "ring_radius_px": [RING_IN / S, RING_OUT / S],
            "cord_lift_max_mm": round(max(max(h for _, h in hull) for hull in hulls) / S, 2),
            "register_flags": list(rec.flags),
        },
        state_key=key,
    )


def photo_material(rng):  # noqa: ANN001, ANN201
    """A small landscape photo print: dark hillside, pale sky band (procedural)."""
    import bpy
    import render_designs as b

    m = bpy.data.materials.new("Photo print image")
    m.use_nodes = True
    n, links = m.node_tree.nodes, m.node_tree.links
    tc = n.new("ShaderNodeTexCoord")
    tex = n.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = 6.0 + rng.uniform(-1, 1)
    tex.inputs["Detail"].default_value = 6.0
    links.new(tc.outputs["Generated"], tex.inputs["Vector"])
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = b.rgba((46, 70, 52))
    ramp.color_ramp.elements[1].color = b.rgba((150, 170, 186))
    links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], n["Principled BSDF"].inputs["Base Color"])
    n["Principled BSDF"].inputs["Roughness"].default_value = 0.3
    return m


def ring_material():  # noqa: ANN201
    """Red projector light on the board (emission only, no shadows)."""
    import render_designs as b

    return b.mat("Projected ring light", LASER_RGB, 0.5, emission=RING_EMISSION)


def cord_material(name: str, rgb: tuple):  # noqa: ANN201
    """Braided polyester cord: the record colour with a fine diagonal braid relief."""
    import render_designs as b

    m = b.mat(name, rgb, 0.7)
    if m.node_tree.nodes.get("Braid relief") is not None:
        return m
    n, links = m.node_tree.nodes, m.node_tree.links
    tc = n.new("ShaderNodeTexCoord")
    wave = n.new("ShaderNodeTexWave")
    wave.name = "Braid relief"
    wave.wave_type = "BANDS"
    wave.bands_direction = "DIAGONAL"
    wave.inputs["Scale"].default_value = 90.0
    wave.inputs["Distortion"].default_value = 1.5
    links.new(tc.outputs["Object"], wave.inputs["Vector"])
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.45
    bump.inputs["Distance"].default_value = 0.004
    links.new(wave.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], n["Principled BSDF"].inputs["Normal"])
    return m


def map_material(rng):  # noqa: ANN001, ANN201
    """A topographic map sheet: cream paper, woodland tint, pale lakes, faint contours.

    Colours are composed with vector math (a * mask + b), never with straight printed
    lines: a grid or neat line would read as extra segments with their own crossings.
    """
    import bpy
    import render_designs as b

    m = bpy.data.materials.new("Topographic map paper")
    m.use_nodes = True
    n, links = m.node_tree.nodes, m.node_tree.links
    bs = n.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = 0.85
    tc = n.new("ShaderNodeTexCoord")
    off = n.new("ShaderNodeVectorMath")
    off.operation = "ADD"
    off.inputs[1].default_value = (rng.uniform(0, 50), rng.uniform(0, 50), rng.uniform(0, 50))
    links.new(tc.outputs["Object"], off.inputs[0])

    def noise(scale: float, detail: float):  # noqa: ANN202
        t = n.new("ShaderNodeTexNoise")
        t.inputs["Scale"].default_value = scale
        t.inputs["Detail"].default_value = detail
        links.new(off.outputs["Vector"], t.inputs["Vector"])
        return t

    def mask(src, k: float, t0: float, gain: float = 1.0):  # noqa: ANN001, ANN202
        mm = n.new("ShaderNodeMath")
        mm.operation = "MULTIPLY_ADD"
        mm.use_clamp = True
        links.new(src, mm.inputs[0])
        mm.inputs[1].default_value = k
        mm.inputs[2].default_value = -k * t0
        if gain == 1.0:
            return mm.outputs[0]
        g = n.new("ShaderNodeMath")
        g.operation = "MULTIPLY"
        links.new(mm.outputs[0], g.inputs[0])
        g.inputs[1].default_value = gain
        return g.outputs[0]

    def blend(base, msk, rgb: tuple):  # noqa: ANN001, ANN202
        """base + msk * (rgb - base)."""
        diff = n.new("ShaderNodeVectorMath")
        diff.operation = "SUBTRACT"
        diff.inputs[0].default_value = b.rgba(rgb)[:3]
        if isinstance(base, tuple):
            diff.inputs[1].default_value = base
        else:
            links.new(base, diff.inputs[1])
        out = n.new("ShaderNodeVectorMath")
        out.operation = "MULTIPLY_ADD"
        links.new(msk, out.inputs[0])
        links.new(diff.outputs["Vector"], out.inputs[1])
        if isinstance(base, tuple):
            out.inputs[2].default_value = base
        else:
            links.new(base, out.inputs[2])
        return out.outputs["Vector"]

    cream = b.rgba((236, 230, 210))[:3]
    wood = mask(noise(0.18, 3.0).outputs["Fac"], 10.0, 0.53, 0.8)
    col = blend(cream, wood, (196, 214, 168))
    lake = mask(noise(0.12, 2.0).outputs["Fac"], 14.0, 0.66)
    col = blend(col, lake, (176, 204, 222))
    hgt = noise(0.07, 2.0)
    bands = n.new("ShaderNodeMath")
    bands.operation = "MULTIPLY"
    links.new(hgt.outputs["Fac"], bands.inputs[0])
    bands.inputs[1].default_value = 14.0
    fr = n.new("ShaderNodeMath")
    fr.operation = "FRACT"
    links.new(bands.outputs[0], fr.inputs[0])
    line = n.new("ShaderNodeMath")
    line.operation = "LESS_THAN"
    links.new(fr.outputs[0], line.inputs[0])
    line.inputs[1].default_value = 0.035
    faint = n.new("ShaderNodeMath")
    faint.operation = "MULTIPLY"
    links.new(line.outputs[0], faint.inputs[0])
    faint.inputs[1].default_value = 0.3
    col = blend(col, faint.outputs[0], (176, 136, 98))
    links.new(col, bs.inputs["Base Color"])
    return m
