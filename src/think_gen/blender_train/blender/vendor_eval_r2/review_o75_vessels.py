"""O-75 (communicating vessels): a glass communicating-vessel apparatus on a lab bench,
staged 1:1 with the abstract frame.

Review flags on the round-3 clips (meta/O-75.jsonl `render_flags`, all five samples):
the tubes stood separately with no connecting channel; the heights were not proportional
(bind_manometer put the tube floor at the LOWEST level ever reached, so every column was
shown 5-9 cm short and the lowest tubes looked empty); there was no graduation or scale
(the abstract has a scale beside every tube and a text panel of the levels); and 00004's
liquid was yellow where the abstract's is blue (its recovered `fluid_color` is wrong; the
measured `objects[0].rgb` is right).

Measured on the abstract clips (10 px per cm at 512, i.e. 20 canvas px per cm): the tube
floor (0 cm) is canvas y = 848, the rims y = 346, the bore 68 px, the channel under the
tubes 848..916 and the ground line 924. `fluid_columns[i].levels_y` reproduce the abstract
levels with 0.0 cm error in every frame.

Staging: real scale (1 world unit = 18 cm, the lab bench's own scale). The tube axes stand
in the plane y = 0; one abstract cm is one real cm. A LEVEL camera with a 100 mm lens sits
on the canvas centre, so the plane y = 0 maps onto the image exactly as the centred canvas
does (1 canvas px = 1 image px at 1024): the liquid levels are the abstract levels, in the
same image rows, in the same frames. The graduation (on a board just behind the tubes) and
the parameter sheet (on the bench upstand) are placed on their planes so they project onto
the same image rows as the canvas point they stand for.
"""

from __future__ import annotations

import math

import bmesh
import bpy
import render_designs as b

CANVAS = 1024.0
PX_PER_CM = 20.0  # canvas px per abstract cm
CM = 1.0 / 18.0  # world units per cm
FLOOR_Y = 848.0  # canvas y of 0 cm: the tube floor, i.e. the manifold's roof
GROUND_Y = 924.0  # canvas y of the abstract ground line: the plinth top
RIM_Y = 346.0  # canvas y of the tube rims
BORE_PX = 34.0  # inner radius (the abstract's 68 px bore)
WALL_PX = 6.0  # glass wall, 3 mm
PLINTH_CM = 2.4
LENS_MM = 100.0
SENSOR_MM = 36.0
BOARD_GAP_CM = 0.6
BOARD_TOP_Y = 300.0
UPSTAND_Y = 1.0  # world units behind the tube axes
CALIBRATED = {"Yellow": (255, 200, 0)}  # base colours set by probe (see `liquid`)
SHEET = (34.0, 74.0, 404.0, 290.0)  # canvas x0, y0, x1, y1 of the parameter sheet


def span() -> float:
    """World width of the plane y = 0 that the frame shows (the whole canvas)."""
    return CANVAS / PX_PER_CM * CM


def depth() -> float:
    return span() * LENS_MM / SENSOR_MM


def x_of(x: float) -> float:
    return (x - CANVAS / 2) / PX_PER_CM * CM


def z_of(y: float) -> float:
    return (GROUND_Y - y) / PX_PER_CM * CM + PLINTH_CM * CM


def eye() -> float:
    return z_of(CANVAS / 2)


def on_plane(x: float, y: float, plane_y: float) -> tuple[float, float, float]:
    """World point on the plane at depth `plane_y` that projects onto canvas (x, y)."""
    f = (depth() + plane_y) / depth()
    return (x_of(x) * f, plane_y, eye() + (z_of(y) - eye()) * f)


def colour_name(rgb) -> str:
    return "Blue" if rgb[2] > max(rgb[0], rgb[1]) else "Yellow"


def glass() -> bpy.types.Material:
    """Borosilicate glass that does not black out what it holds.

    A refractive shell blocks direct light for the liquid inside it; shadow rays see the
    glass as clear, so the dyed liquid keeps its colour.
    """
    name = "O-75 borosilicate glass"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = b.rgba((246, 250, 250))
    bs.inputs["Roughness"].default_value = 0.02
    bs.inputs["IOR"].default_value = 1.47
    bs.inputs["Transmission Weight"].default_value = 1.0
    out = nt.nodes.get("Material Output")
    clear = nt.nodes.new("ShaderNodeBsdfTransparent")
    path = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(path.outputs["Is Shadow Ray"], mix.inputs[0])
    nt.links.new(bs.outputs[0], mix.inputs[1])
    nt.links.new(clear.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def liquid(rgb) -> bpy.types.Material:
    """Dyed water in the abstract's measured colour (never the prompt's colour word).

    AgX flattens a bright yellow: the measured (252, 225, 73) rendered at saturation 128
    against the abstract's 181 (probe r2), while the blue held (179 vs 181). The yellow's
    base colour is pushed to full chroma so the rendered liquid lands on the abstract hue
    and saturation; the blue keeps its measured value.
    """
    base = CALIBRATED.get(colour_name(rgb), tuple(int(v) for v in rgb))
    m = b.mat(f"O-75 dyed liquid {tuple(int(v) for v in rgb)}", base, 0.12)
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Subsurface Weight"].default_value = 0.25
    bs.inputs["Subsurface Radius"].default_value = (0.02, 0.02, 0.02)
    return m


def shell(
    name: str, ri: float, ro: float, length: float, mat, closed: bool, n: int = 48
) -> bpy.types.Object:
    """A glass tube along +Z from 0 to `length`: open (annular ends) or closed (end walls)."""
    bm = bmesh.new()
    wall = ro - ri

    def ring(z, r):
        return [
            bm.verts.new((r * math.cos(2 * math.pi * j / n), r * math.sin(2 * math.pi * j / n), z))
            for j in range(n)
        ]

    def band(a, c):
        return [bm.faces.new((a[j], a[(j + 1) % n], c[(j + 1) % n], c[j])) for j in range(n)]

    if closed:
        o0, o1 = ring(0.0, ro), ring(length, ro)
        i0, i1 = ring(wall, ri), ring(length - wall, ri)
        outer = band(o0, o1) + [bm.faces.new(list(reversed(o0))), bm.faces.new(o1)]
        inner = band(i1, i0) + [bm.faces.new(i0), bm.faces.new(list(reversed(i1)))]
        # Two closed shells: the outer faces out of the glass, the inner into the bore.
        bmesh.ops.recalc_face_normals(bm, faces=outer)
        bmesh.ops.recalc_face_normals(bm, faces=inner)
        bmesh.ops.reverse_faces(bm, faces=inner)
    else:
        o0, o1, i1, i0 = ring(0.0, ro), ring(length, ro), ring(length, ri), ring(0.0, ri)
        band(o0, o1)
        band(o1, i1)
        band(i1, i0)
        band(i0, o0)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    # Smooth the curved walls only: a wall face spans the whole tube, so a normal averaged
    # with the 90-degree rim or end wall bends the entire wall and the tube renders as a
    # solid glass lens (probe r1: black tubes, lens-shaped liquid).
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(40))
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    ob.data.materials.append(mat)
    return ob


def flat_marks(name: str, rects: list, plane_y: float, mat) -> bpy.types.Object:
    """Printed marks: canvas rectangles (x0, y0, x1, y1) as one mesh on a plane facing -y."""
    verts, faces = [], []
    for x0, y0, x1, y1 in rects:
        k = len(verts)
        for x, y in ((x0, y1), (x1, y1), (x1, y0), (x0, y0)):
            verts.append(on_plane(x, y, plane_y))
        faces.append((k, k + 1, k + 2, k + 3))
    return b.mesh(name, verts, faces, mat)


def printed(
    name: str,
    body: str,
    x: float,
    y: float,
    px_h: float,
    plane_y: float,
    mat,
    align: str = "CENTER",
) -> bpy.types.Object:
    """Text on a plane facing the camera; `px_h` is its cap height in canvas px."""
    f = (depth() + plane_y) / depth()
    size = px_h / 0.72 / PX_PER_CM * CM * f
    return b.text(name, body, on_plane(x, y, plane_y), size, mat, plane="XZ", align=align)


def bind(P: dict, card: dict, m: dict) -> list:
    """Glass vessels fused into one manifold, replaying `fluid_columns` frame by frame."""
    cols = P.get("fluid_columns") or []
    if not cols:
        return []
    built = []
    frames = P["frames"]
    rgb = (P.get("objects") or [{}])[0].get("rgb") or P.get("fluid_color") or [73, 74, 253]
    xs = [float(c["x"]) for c in cols]
    ri, ro = BORE_PX / PX_PER_CM * CM, (BORE_PX + WALL_PX) / PX_PER_CM * CM
    wet = liquid(rgb)
    gl = glass()
    # --- the manifold: one horizontal glass tube whose bore is the abstract's channel
    mc_y = FLOOR_Y + BORE_PX  # canvas y of the manifold axis (channel 848..916)
    x_in0, x_in1 = xs[0] - BORE_PX, xs[-1] + BORE_PX
    wall = WALL_PX / PX_PER_CM * CM
    length = x_of(x_in1) - x_of(x_in0) + 2 * wall
    man = shell("Glass manifold", ri, ro, length, gl, closed=True)
    man.rotation_euler = (0.0, math.pi / 2, 0.0)
    man.location = (x_of(x_in0) - wall, 0.0, z_of(mc_y))
    built.append(man)
    fill = b.cyl(
        "Manifold liquid",
        ((x_of(x_in0) + x_of(x_in1)) / 2, 0.0, z_of(mc_y)),
        ri * 0.985,
        x_of(x_in1) - x_of(x_in0) - 0.002,
        wet,
        axis="X",
        vertices=48,
    )
    built.append(fill)
    # --- the vertical tubes, fused into the manifold roof, and their liquid columns
    z_join = z_of(FLOOR_Y) - wall  # tube glass starts just inside the manifold wall
    for i, c in enumerate(cols):
        x = x_of(c["x"])
        tube = shell(f"Glass tube {chr(65 + i)}", ri, ro, z_of(RIM_Y) - z_join, gl, closed=False)
        tube.location = (x, 0.0, z_join)
        built.append(tube)
        rim = b.torus(
            f"Fire-polished rim {chr(65 + i)}",
            (x, 0.0, z_of(RIM_Y)),
            (ri + ro) / 2,
            (ro - ri) * 0.62,
            gl,
        )
        built.append(rim)
        col = b.cyl(
            f"Liquid column {chr(65 + i)}", (x, 0.0, 0.0), ri * 0.985, 1.0, wet, vertices=48
        )
        base = z_of(mc_y)
        levels = c["levels_y"]
        for f in range(frames):
            top = z_of(levels[min(f, len(levels) - 1)])
            h = max(0.002, top - base)
            col.scale = (1.0, 1.0, h)
            col.location = (x, 0.0, base + h / 2)
            col.keyframe_insert("scale", frame=f + 1)
            col.keyframe_insert("location", frame=f + 1)
        built.append(col)
    # --- a turned wooden plinth the manifold rests on
    wood = b.pbr("Wood062", (122, 82, 46), 0.6)
    # The scale sits left of each tube, so the plinth and board reach further left.
    px0, px1 = xs[0] - BORE_PX - WALL_PX - 104, xs[-1] + BORE_PX + WALL_PX + 64
    pw = x_of(px1) - x_of(px0)
    built.append(
        b.box(
            "Apparatus plinth",
            ((x_of(px0) + x_of(px1)) / 2, 0.05, PLINTH_CM * CM / 2),
            (pw, 0.62, PLINTH_CM * CM),
            wood,
            bevel=0.012,
        )
    )
    # --- the graduated board just behind the tubes: cm ticks and numerals beside each tube
    by = ro + BOARD_GAP_CM * CM  # front face of the board
    enamel = b.mat("Scale board enamel", (238, 238, 232), 0.42)
    ink = b.mat("Scale ink", (22, 22, 24), 0.6)
    bx0, bx1 = on_plane(px0 + 18, 0, by)[0], on_plane(px1 - 18, 0, by)[0]
    bz0, bz1 = PLINTH_CM * CM, on_plane(0, BOARD_TOP_Y, by)[2]
    built.append(
        b.box(
            "Scale board",
            ((bx0 + bx1) / 2, by + 0.02, (bz0 + bz1) / 2),
            (bx1 - bx0, 0.04, bz1 - bz0),
            enamel,
            bevel=0.004,
        )
    )
    alu = b.mat("Board frame aluminium", (176, 180, 184), 0.35, 0.8)
    for zz, hh in ((bz1, 0.03), (bz0 + 0.015, 0.03)):
        built.append(
            b.box(
                "Board frame rail",
                ((bx0 + bx1) / 2, by + 0.005, zz),
                (bx1 - bx0 + 0.03, 0.05, hh),
                alu,
                bevel=0.004,
            )
        )
    for xx in (bx0, bx1):
        built.append(
            b.box(
                "Board frame stile",
                (xx, by + 0.005, (bz0 + bz1) / 2),
                (0.03, 0.05, bz1 - bz0),
                alu,
                bevel=0.004,
            )
        )
    rects = []
    mark_y = by - 0.0015
    for i, cx in enumerate(xs):
        right = cx - BORE_PX - WALL_PX - 5
        for k in range(0, 26):
            y = FLOOR_Y - k * PX_PER_CM
            major = k % 5 == 0
            ln, th = (24.0, 2.2) if major else (13.0, 1.4)
            rects.append((right - ln, y - th, right, y + th))
            if major:
                built.append(
                    printed(
                        f"Scale numeral {chr(65 + i)} {k}",
                        str(k),
                        right - ln - 5,
                        y,
                        15.0,
                        mark_y,
                        ink,
                        align="RIGHT",
                    )
                )
        if i == 0:
            built.append(
                printed(
                    "Scale unit", "cm", right - 16, FLOOR_Y - 25.9 * PX_PER_CM, 14.0, mark_y, ink
                )
            )
    built.append(flat_marks("Scale ticks", rects, mark_y, ink))
    # --- the bench's tiled splashback behind the apparatus, a wall socket, and the taped
    # parameter sheet in the abstract's text-panel corner. (Probe r3: a reagent shelf at
    # the top edge only showed bottle bases cut by the frame; the tiles run past it.)
    uy = UPSTAND_Y
    glaze = b.mat("Splashback tile glaze", (226, 230, 226), 0.28)
    grout = b.mat("Tile grout", (168, 170, 164), 0.9)
    built.append(
        b.box("Tiled splashback", (0.0, uy + 0.06, 2.5), (14.0, 0.12, 5.0), glaze, bevel=0)
    )
    tile, gw = 15.0 * CM, 0.35 * CM
    verts, faces = [], []
    for k in range(-9, 10):  # vertical joints
        x = k * tile
        verts += [
            (x - gw / 2, uy - 0.001, 0.0),
            (x + gw / 2, uy - 0.001, 0.0),
            (x + gw / 2, uy - 0.001, 5.0),
            (x - gw / 2, uy - 0.001, 5.0),
        ]
        faces.append(tuple(range(len(verts) - 4, len(verts))))
    for k in range(1, 7):  # horizontal joints
        z = k * tile
        verts += [
            (-7.0, uy - 0.001, z - gw / 2),
            (7.0, uy - 0.001, z - gw / 2),
            (7.0, uy - 0.001, z + gw / 2),
            (-7.0, uy - 0.001, z + gw / 2),
        ]
        faces.append(tuple(range(len(verts) - 4, len(verts))))
    built.append(b.mesh("Tile joints", verts, faces, grout))
    socket_plate = b.mat("Socket plate", (236, 236, 230), 0.45)
    sk = on_plane(944.0, 470.0, uy - 0.015)
    b.box("Bench socket", sk, (0.26, 0.03, 0.15), socket_plate, bevel=0.006)
    # Bench ware beside the apparatus where the frame has room (the 3-tube samples):
    # an empty beaker left, a wash bottle right. Neither holds dyed liquid, and the cap is
    # neutral: a blue cap would be a second blue body beside the blue liquid.
    beaker = gl
    if px0 > 170:
        bxw = on_plane(px0 / 2, GROUND_Y, 0.3)[0]
        # A thin-walled open shell with a base (a solid lathe rendered as a glass block).
        wall_b = shell("Empty beaker", 0.19, 0.2, 0.54, beaker, closed=False)
        wall_b.location = (bxw, 0.3, 0.0)
        built.append(wall_b)
        built.append(b.cyl("Beaker base", (bxw, 0.3, 0.006), 0.195, 0.012, beaker))
    if CANVAS - px1 > 170:
        wx = on_plane((px1 + CANVAS) / 2, GROUND_Y, 0.25)[0]
        ldpe = b.mat("Wash bottle LDPE", (236, 236, 228), 0.45)
        built.append(
            b.lathe(
                "Wash bottle",
                [(0, 0.2), (0.78, 0.2), (0.9, 0.12), (0.95, 0.06)],
                ldpe,
                center=(wx, 0.25, 0.0),
            )
        )
        built.append(
            b.cyl(
                "Wash bottle cap",
                (wx, 0.25, 0.99),
                0.075,
                0.09,
                b.mat("Wash bottle cap", (226, 226, 220), 0.5),
            )
        )
        built.append(
            b.tube(
                "Wash bottle nozzle",
                [(wx, 0.25, 1.02), (wx, 0.25, 1.16), (wx - 0.18, 0.25, 1.22)],
                0.012,
                ldpe,
            )
        )
    paper = b.mat("Parameter sheet paper", (246, 246, 240), 0.8)
    sx0, sy0, sx1, sy1 = SHEET
    p0, p1 = on_plane(sx0, sy1, uy - 0.004), on_plane(sx1, sy0, uy - 0.004)
    built.append(
        b.box(
            "Parameter sheet",
            ((p0[0] + p1[0]) / 2, uy - 0.004, (p0[2] + p1[2]) / 2),
            (p1[0] - p0[0], 0.004, p1[2] - p0[2]),
            paper,
            bevel=0,
        )
    )
    tape = b.mat("Masking tape", (222, 206, 160), 0.7)
    for tx, tz in ((p0[0], p1[2]), (p1[0], p1[2])):
        built.append(b.box("Sheet tape", (tx, uy - 0.008, tz), (0.22, 0.004, 0.08), tape, bevel=0))
    heights = P.get("heights_cm") or [round((FLOOR_Y - c["levels_y"][0]) / PX_PER_CM) for c in cols]
    lines = [
        f"System: {len(cols)}-Tube Vessels",
        "Levels: [" + ", ".join(f"{h:g}" for h in heights) + "] cm",
        f"Damping (k): {float(P.get('damping', 0)):g}",
        f"Gravity (g): {float(P.get('gravity', 9.8)):g} m/s²",
        f"Liquid: {colour_name(rgb)}",
    ]
    for k, body in enumerate(lines):
        built.append(
            printed(
                f"Parameter line {k}",
                body,
                sx0 + 22,
                sy0 + 34 + k * 40,
                17.0,
                uy - 0.007,
                ink,
                align="LEFT",
            )
        )
    return built


def frame(cam, P: dict) -> dict:
    """Level camera on the canvas centre: the plane y = 0 fills the frame as the canvas."""
    d = depth()
    cam.data.type = "PERSP"
    cam.data.lens = LENS_MM
    cam.data.sensor_width = SENSOR_MM
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.shift_x = cam.data.shift_y = 0.0
    cam.data.clip_start = 0.05
    cam.data.clip_end = 400.0
    cam.location = (0.0, -d, eye())
    cam.rotation_euler = (math.pi / 2, 0.0, 0.0)
    bpy.context.view_layer.update()
    return dict(
        plane="vertical",
        mapping="image == centred canvas at the tube axes (20 px per cm at 1024)",
        px_per_cm_canvas=PX_PER_CM,
        units_per_cm=round(CM, 6),
        floor_canvas_y=FLOOR_Y,
        depth=round(d, 4),
        eye_height=round(eye(), 4),
        lens_mm=LENS_MM,
    )
