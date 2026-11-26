"""O-75 training design: the eval "Glass manifold calibration bench" (card ``O-75-S1``).

Kept from the eval builder (``review_o75_vessels.bind`` / ``frame``, run through
``render_any``'s ``manometer`` layout): the ``lab_bench`` environment, glass tubes fused
into one horizontal glass manifold (refractive shell that stays clear to shadow rays), dyed
liquid columns replaying the record's levels frame by frame, a turned wooden plinth, an
enamel graduation board behind the tubes (1 cm ticks, numerals every 5 cm, "cm" by the
first scale), the tiled splashback with a wall socket, the taped parameter sheet, an empty
beaker / wash bottle where the frame has room, and a LEVEL 100 mm camera on which the plane
of the tube axes maps onto the image like the abstract canvas (1 abstract cm = 1 real cm).
The construction is copied here because the eval module hard-codes the bench geometry.

Generalised to the training parameters (deviations from the eval card):

* **Geometry from the training source**, not the bench clips: 10 px per cm (bench 20), tube
  floor at canvas y 880, rims at 229 (65 cm tubes; bench 25 cm), bore 91 px (9.1 cm),
  2-5 tubes on a 234 px pitch (bench: three), channel under the tubes 880-971. The
  graduation runs 0-60 cm.
* **Five-tube clips show all five tubes.** The source draws tube 0 of a five-tube system
  off the canvas (adapter flag ``tube0_off_canvas``, 2,552 of 10,000 clips) although the
  prompt says five vessels and the panel lists five levels. The camera window is widened
  (and the canvas re-centred) so the whole apparatus is in frame; for 2-4 tubes the image is
  the canvas exactly, as in the eval.
* **Sheet text = the training source's panel** (``System``, ``Liquid: Colour (type)``,
  ``Levels``, ``Viscosity (k)``, ``Gravity ... (Earth)``) where the eval printed its own
  wording; the damping constant is printed exactly as the v8 prompt writes it.
* **Liquid colours** for the four ``liquid_color`` names (the eval saw blue and yellow
  only): dye base colours chosen to read as the named colour under AgX (eval calibration
  for yellow kept).
* **Mask pass**: the flat Workbench pass draws glass opaque, so each liquid column carries a
  child "mask window" in front of its glass (transparent to Cycles) that moves with the
  column's own keys; it is the entity object, not an identity part (identity samples the
  beauty frame inside it, i.e. the liquid seen through the glass).

Lighting: the studio side lights are replaced by one wide softbox above the bench (even
light along the row of tubes; same-liquid columns otherwise render different chroma).

Nuisance variation: none yet (the eval builder has no seed); the clip seed is recorded.
"""

from __future__ import annotations

import math
import re

import bpy
import render_designs as b
import stage as st
from review_o75_vessels import glass, shell

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-75"
VERSION = "o75-v5"
CARD = "O-75-S1"
PX_PER_CM = 10.0  # canvas px per cm (training source)
CM = 1.0 / 18.0  # world units per cm (the lab bench's own scale, as eval)
FLOOR_Y = 880.0  # canvas y of level 0 (tube floor = manifold roof)
RIM_Y = 229.0
BORE_PX = 45.5  # inner radius (the abstract's 91 px bore)
WALL_PX = 6.0  # 6 mm glass wall at this scale
GROUND_Y = 978.0  # plinth top (just under the manifold's outer wall)
PLINTH_CM = 2.4
LENS_MM, SENSOR_MM = 100.0, 36.0
BOARD_GAP_CM = 0.6
BOARD_TOP_Y = RIM_Y - 23.0  # 2.3 cm above the rims, as eval
UPSTAND_Y = 1.0
SHEET = (14.0, 8.0, 360.0, 176.0)  # window px (x0, y0, x1, y1) at a 1024 px window
TOP_CM = 60
# Dye base colours: what reads as the named colour after AgX (eval: yellow pushed to full
# chroma; blue kept at its measured value).
DYE = {
    "blue": (73, 74, 253),
    "yellow": (255, 200, 0),
    "orange": (255, 112, 0),
    "maroon": (84, 10, 18),  # o75-probe3: (128, 14, 22) read plain red
}
# Even light along the row of tubes (G-51 / O-37 precedent): o75-probe2 rendered the same
# liquid darker from left to right (chromaticity 0.039-0.052 apart, over the verifier's
# same-paint 0.035) because the studio "Large window" / "Soft fill" lights sit near one end.
# They are replaced by one wide softbox above and in front of the apparatus.
SIDE_LIGHTS = ("Large window", "Soft fill")
CLAMP_INDIRECT = 2.0
SOFTBOX = {"location": (0.0, -4.0, 8.0), "target": (0.0, 0.0, 2.2), "size": (26.0, 6.0),
           "energy": 2600.0}  # fmt: skip
PROMPT_RULES = [("equal-diameter vertical tubes", "equal-diameter vertical glass tubes")]
K_TEXT = re.compile(r"k=([0-9]+(?:\.[0-9]+)?)")


class View:
    """Canvas -> world on the plane of the tube axes, for one square canvas window."""

    def __init__(self, cx: float, cy: float, w: float) -> None:
        self.cx, self.cy, self.w = cx, cy, w

    def x(self, x: float) -> float:
        return (x - self.cx) / PX_PER_CM * CM

    def z(self, y: float) -> float:
        return (GROUND_Y - y) / PX_PER_CM * CM + PLINTH_CM * CM

    def depth(self) -> float:
        return self.w / PX_PER_CM * CM * LENS_MM / SENSOR_MM

    def eye(self) -> float:
        return self.z(self.cy)

    def on_plane(self, x: float, y: float, plane_y: float) -> tuple[float, float, float]:
        """World point on the plane at depth ``plane_y`` projecting onto canvas (x, y)."""
        f = (self.depth() + plane_y) / self.depth()
        return (self.x(x) * f, plane_y, self.eye() + (self.z(y) - self.eye()) * f)

    @property
    def x0(self) -> float:
        return self.cx - self.w / 2

    @property
    def y0(self) -> float:
        return self.cy - self.w / 2


def window(cs: list[float]) -> View:
    """The canvas window the camera shows: the canvas itself unless the apparatus spills."""
    px0 = cs[0] - BORE_PX - WALL_PX - 104
    px1 = cs[-1] + BORE_PX + WALL_PX + 64
    if px0 >= 0 and px1 <= 1024:
        return View(512.0, 512.0, 1024.0)
    w = (px1 - px0) * 1.08
    bottom = 1024 + (w - 1024) * 0.25
    return View((px0 + px1) / 2, bottom - w / 2, w)


def k_text(prompt: str) -> str:
    """The damping constant exactly as the v8 prompt writes it."""
    m = K_TEXT.search(prompt)
    if m is None:
        raise ValueError("prompt states no damping constant")
    return m.group(1)


def sheet_lines(rec: TaskRecord) -> list[str]:
    """The source's text panel, with k as the prompt prints it."""
    lines = list(rec.scene["panel"])
    k = k_text(rec.prompt)
    if f"Viscosity (k): {rec.scene['k_text']}" != lines[3] or float(k) != float(
        rec.scene["decay_constant"]
    ):
        raise ValueError(f"panel k {lines[3]!r} disagrees with prompt k={k}")
    lines[3] = f"Viscosity (k): {k}"
    return lines


def liquid(name: str) -> bpy.types.Material:
    """Dyed liquid in the named colour (eval material: subsurface-tinted matte liquid)."""
    rgb = DYE[name]
    m = b.mat(f"O-75 dyed liquid {name}", rgb, 0.12)
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Subsurface Weight"].default_value = 0.25
    bs.inputs["Subsurface Radius"].default_value = (0.02, 0.02, 0.02)
    return m


def _proxy_material() -> bpy.types.Material:
    """Fully transparent surface: Cycles sees through it; the flat mask pass does not."""
    mat = bpy.data.materials.get("O-75 mask proxy (invisible)")
    if mat is None:
        mat = bpy.data.materials.new("O-75 mask proxy (invisible)")
        mat.use_nodes = True
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        out = next(n for n in nodes if n.type == "OUTPUT_MATERIAL")
        for node in list(nodes):
            if node.type != "OUTPUT_MATERIAL":
                nodes.remove(node)
        clear = nodes.new("ShaderNodeBsdfTransparent")
        links.new(clear.outputs[0], out.inputs["Surface"])
    return mat


def mask_window(col: bpy.types.Object, ri: float, ro: float) -> bpy.types.Object:
    """A flat silhouette of the liquid column just in front of its glass, for the mask pass.

    The flat Workbench pass draws the glass opaque, hiding the liquid inside it (probe
    o75-probe1: liquid masks empty). The window is a CHILD of the column, so it follows the
    column's own animated transform (its height keys), not the record: a column rendered at
    a wrong level shows up as a mask at the wrong level. Invisible to every Cycles ray.
    """
    y = -(ro + 0.004)
    verts = [(-ri, y, -0.5), (ri, y, -0.5), (ri, y, 0.5), (-ri, y, 0.5)]
    ob = b.mesh(f"{col.name} mask window", verts, [(0, 1, 2, 3)], _proxy_material(), parent=col)
    for attr in ("visible_shadow", "visible_diffuse", "visible_glossy",
                 "visible_transmission", "visible_volume_scatter"):  # fmt: skip
        setattr(ob, attr, False)
    return ob


def printed(v: View, name: str, body: str, x: float, y: float, px_h: float, plane_y: float,
            mat, align: str = "CENTER") -> bpy.types.Object:  # fmt: skip
    """Text facing the camera; ``px_h`` is its cap height in canvas px."""
    f = (v.depth() + plane_y) / v.depth()
    size = px_h / 0.72 / PX_PER_CM * CM * f
    return b.text(name, body, v.on_plane(x, y, plane_y), size, mat, plane="XZ", align=align)


def flat_marks(v: View, name: str, rects: list, plane_y: float, mat) -> bpy.types.Object:
    """Printed marks: canvas rectangles (x0, y0, x1, y1) as one mesh on a plane facing -y."""
    verts, faces = [], []
    for x0, y0, x1, y1 in rects:
        k = len(verts)
        for x, y in ((x0, y1), (x1, y1), (x1, y0), (x0, y0)):
            verts.append(v.on_plane(x, y, plane_y))
        faces.append((k, k + 1, k + 2, k + 3))
    return b.mesh(name, verts, faces, mat)


def build(rec: TaskRecord, ctx: DesignContext) -> Built:  # noqa: C901 - one scene
    """Build the scene for one record."""
    sc = rec.scene
    n = int(sc["num_tubes"])
    xs = [float(c) for c in sc["centres"]]
    v = window(xs)
    s = v.w / 1024.0
    m = st.mats()
    cam, hdri, power = st.build_environment("lab_bench", m)
    ri, ro = BORE_PX / PX_PER_CM * CM, (BORE_PX + WALL_PX) / PX_PER_CM * CM
    wall = WALL_PX / PX_PER_CM * CM
    wet = liquid(sc["liquid_color"])
    gl = glass()
    # --- the manifold: one horizontal glass tube whose bore is the abstract's channel
    mc_y = FLOOR_Y + BORE_PX
    x_in0, x_in1 = xs[0] - BORE_PX, xs[-1] + BORE_PX
    length = v.x(x_in1) - v.x(x_in0) + 2 * wall
    man = shell("Glass manifold", ri, ro, length, gl, closed=True)
    man.rotation_euler = (0.0, math.pi / 2, 0.0)
    man.location = (v.x(x_in0) - wall, 0.0, v.z(mc_y))
    # 0.96 of the bore (eval 0.985): a liquid surface a hair inside the glass sparkled with
    # white fireflies along the manifold top at 32 spp (o75-probe3).
    b.cyl("Manifold liquid", ((v.x(x_in0) + v.x(x_in1)) / 2, 0.0, v.z(mc_y)), ri * 0.96,
          v.x(x_in1) - v.x(x_in0) - 0.002, wet, axis="X", vertices=48)  # fmt: skip
    # --- tubes fused into the manifold roof, and their liquid columns from the record
    z_join = v.z(FLOOR_Y) - wall
    columns: dict[str, bpy.types.Object] = {}
    tops: dict[str, list[float]] = {}
    base = v.z(mc_y)
    for i, cx in enumerate(xs):
        x = v.x(cx)
        tube = shell(f"Glass tube {chr(65 + i)}", ri, ro, v.z(RIM_Y) - z_join, gl, closed=False)
        tube.location = (x, 0.0, z_join)
        b.torus(f"Fire-polished rim {chr(65 + i)}", (x, 0.0, v.z(RIM_Y)), (ri + ro) / 2,
                      (ro - ri) * 0.62, gl)  # fmt: skip
        col = b.cyl(f"Liquid column {chr(65 + i)}", (x, 0.0, 0.0), ri * 0.985, 1.0, wet,
                    vertices=48)  # fmt: skip
        e = rec.entity(f"liquid_{i}")
        zs = []
        for f in range(rec.frames):
            top = v.z(FLOOR_Y - float(e.state(f)["level"]))
            h = max(0.002, top - base)
            col.scale = (1.0, 1.0, h)
            col.location = (x, 0.0, base + h / 2)
            col.keyframe_insert("scale", frame=f + 1)
            col.keyframe_insert("location", frame=f + 1)
            zs.append(top)
        columns[e.id] = mask_window(col, ri, ro)
        tops[e.id] = zs
    # --- a turned wooden plinth the manifold rests on
    wood = b.pbr("Wood062", (122, 82, 46), 0.6)
    px0, px1 = xs[0] - BORE_PX - WALL_PX - 104, xs[-1] + BORE_PX + WALL_PX + 64
    b.box("Apparatus plinth", ((v.x(px0) + v.x(px1)) / 2, 0.05, PLINTH_CM * CM / 2),
          (v.x(px1) - v.x(px0), 0.62, PLINTH_CM * CM), wood, bevel=0.012)  # fmt: skip
    # --- the graduated board behind the tubes: cm ticks and numerals beside each tube
    by = ro + BOARD_GAP_CM * CM
    enamel = b.mat("Scale board enamel", (238, 238, 232), 0.42)
    ink = b.mat("Scale ink", (22, 22, 24), 0.6)
    bx0, bx1 = v.on_plane(px0 + 18, 0, by)[0], v.on_plane(px1 - 18, 0, by)[0]
    bz0, bz1 = PLINTH_CM * CM, v.on_plane(0, BOARD_TOP_Y, by)[2]
    b.box("Scale board", ((bx0 + bx1) / 2, by + 0.02, (bz0 + bz1) / 2),
          (bx1 - bx0, 0.04, bz1 - bz0), enamel, bevel=0.004)  # fmt: skip
    alu = b.mat("Board frame aluminium", (176, 180, 184), 0.35, 0.8)
    for zz in (bz1, bz0 + 0.015):
        b.box("Board frame rail", ((bx0 + bx1) / 2, by + 0.005, zz), (bx1 - bx0 + 0.03, 0.05, 0.03),
              alu, bevel=0.004)  # fmt: skip
    for xx in (bx0, bx1):
        b.box("Board frame stile", (xx, by + 0.005, (bz0 + bz1) / 2), (0.03, 0.05, bz1 - bz0),
              alu, bevel=0.004)  # fmt: skip
    rects = []
    mark_y = by - 0.0015
    for i, cx in enumerate(xs):
        right = cx - BORE_PX - WALL_PX - 5
        for k in range(0, TOP_CM + 1):
            y = FLOOR_Y - k * PX_PER_CM
            major = k % 5 == 0
            ln, th = (24.0, 1.6) if major else (13.0, 1.0)
            rects.append((right - ln, y - th, right, y + th))
            if major:
                printed(v, f"Scale numeral {chr(65 + i)} {k}", str(k), right - ln - 5, y, 15.0,
                        mark_y, ink, align="RIGHT")  # fmt: skip
        if i == 0:
            printed(v, "Scale unit", "cm", right - 16, FLOOR_Y - (TOP_CM + 1.9) * PX_PER_CM,
                    14.0, mark_y, ink)  # fmt: skip
    flat_marks(v, "Scale ticks", rects, mark_y, ink)
    # --- splashback, socket and the taped parameter sheet in the window's top-left corner
    uy = UPSTAND_Y
    glaze = b.mat("Splashback tile glaze", (226, 230, 226), 0.28)
    grout = b.mat("Tile grout", (168, 170, 164), 0.9)
    b.box("Tiled splashback", (0.0, uy + 0.06, 4.5), (20.0, 0.12, 9.0), glaze, bevel=0)
    tile, gw = 15.0 * CM, 0.35 * CM
    verts, faces = [], []
    for k in range(-13, 14):
        x = k * tile
        verts += [(x - gw / 2, uy - 0.001, 0.0), (x + gw / 2, uy - 0.001, 0.0),
                  (x + gw / 2, uy - 0.001, 9.0), (x - gw / 2, uy - 0.001, 9.0)]  # fmt: skip
        faces.append(tuple(range(len(verts) - 4, len(verts))))
    for k in range(1, 11):
        z = k * tile
        verts += [(-10.0, uy - 0.001, z - gw / 2), (10.0, uy - 0.001, z - gw / 2),
                  (10.0, uy - 0.001, z + gw / 2), (-10.0, uy - 0.001, z + gw / 2)]  # fmt: skip
        faces.append(tuple(range(len(verts) - 4, len(verts))))
    b.mesh("Tile joints", verts, faces, grout)
    wx1 = v.x0 + v.w
    if wx1 - px1 > 110 * s:
        sk = v.on_plane((px1 + wx1) / 2, 470.0, uy - 0.015)
        b.box("Bench socket", sk, (0.26, 0.03, 0.15), b.mat("Socket plate", (236, 236, 230), 0.45),
              bevel=0.006)  # fmt: skip
    if px0 - v.x0 > 170 * s:
        bxw = v.on_plane((v.x0 + px0) / 2, GROUND_Y, 0.3)[0]
        wall_b = shell("Empty beaker", 0.19, 0.2, 0.54, gl, closed=False)
        wall_b.location = (bxw, 0.3, 0.0)
        b.cyl("Beaker base", (bxw, 0.3, 0.006), 0.195, 0.012, gl)
    if wx1 - px1 > 170 * s:
        wx = v.on_plane((px1 + wx1) / 2, GROUND_Y, 0.25)[0]
        ldpe = b.mat("Wash bottle LDPE", (236, 236, 228), 0.45)
        b.lathe("Wash bottle", [(0, 0.2), (0.78, 0.2), (0.9, 0.12), (0.95, 0.06)], ldpe,
                center=(wx, 0.25, 0.0))  # fmt: skip
        b.cyl("Wash bottle cap", (wx, 0.25, 0.99), 0.075, 0.09,
              b.mat("Wash bottle cap", (226, 226, 220), 0.5))  # fmt: skip
        b.tube("Wash bottle nozzle", [(wx, 0.25, 1.02), (wx, 0.25, 1.16), (wx - 0.18, 0.25, 1.22)],
               0.012, ldpe)  # fmt: skip
    paper = b.mat("Parameter sheet paper", (246, 246, 240), 0.8)
    sx0, sy0, sx1, sy1 = (v.x0 + SHEET[0] * s, v.y0 + SHEET[1] * s, v.x0 + SHEET[2] * s,
                          v.y0 + SHEET[3] * s)  # fmt: skip
    p0, p1 = v.on_plane(sx0, sy1, uy - 0.004), v.on_plane(sx1, sy0, uy - 0.004)
    b.box("Parameter sheet", ((p0[0] + p1[0]) / 2, uy - 0.004, (p0[2] + p1[2]) / 2),
          (p1[0] - p0[0], 0.004, p1[2] - p0[2]), paper, bevel=0)  # fmt: skip
    tape = b.mat("Masking tape", (222, 206, 160), 0.7)
    for tx, tz in ((p0[0], p1[2]), (p1[0], p1[2])):
        b.box("Sheet tape", (tx, uy - 0.008, tz), (0.22, 0.004, 0.08), tape, bevel=0)
    lines = sheet_lines(rec)
    for k, body in enumerate(lines):
        printed(v, f"Parameter line {k}", body, sx0 + 20 * s, sy0 + (32 + k * 30) * s, 17.0 * s,
                uy - 0.007, ink, align="LEFT")  # fmt: skip
    # --- level camera: the window maps onto the image
    d = v.depth()
    cam.data.type = "PERSP"
    cam.data.lens = LENS_MM
    cam.data.sensor_width = SENSOR_MM
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.shift_x = cam.data.shift_y = 0.0
    cam.data.clip_start = 0.05
    cam.data.clip_end = 400.0
    cam.location = (0.0, -d, v.eye())
    cam.rotation_euler = (math.pi / 2, 0.0, 0.0)
    b.studio(hdri, power)
    # Fireflies: at 32 spp the fused glass (tube walls inside the manifold roof) sparkled as
    # a white dotted band along the manifold top (o75-probe3/4; the eval rendered 96 spp).
    # Clamping indirect light and blurring glossy paths removes them without touching the
    # liquid colour (direct light is not clamped).
    bpy.context.scene.cycles.sample_clamp_indirect = CLAMP_INDIRECT
    bpy.context.scene.cycles.blur_glossy = 1.0
    for name in SIDE_LIGHTS:
        light = bpy.data.objects.get(name)
        if light is not None:
            bpy.data.objects.remove(light, do_unlink=True)
    from mathutils import Vector

    dat = bpy.data.lights.new("Apparatus softbox", "AREA")
    dat.shape, dat.energy = "RECTANGLE", SOFTBOX["energy"]
    dat.size, dat.size_y = SOFTBOX["size"]
    box = bpy.data.objects.new("Apparatus softbox", dat)
    bpy.context.collection.objects.link(box)
    box.location = SOFTBOX["location"]
    box.rotation_euler = (
        (Vector(SOFTBOX["target"]) - box.location).to_track_quat("-Z", "Y").to_euler()
    )
    for ob in bpy.context.scene.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT" if fc.data_path.startswith("hide_") else "LINEAR"
    bpy.context.view_layer.update()

    def anchor(eid: str, cx: float):
        x = v.x(cx)
        return lambda f: (x, -(ro + 0.004), tops[eid][f] - 0.004)

    ids = [f"liquid_{i}" for i in range(n)]
    levels = {e: [round(float(rec.entity(e).state(f)["level"]) * 2) / 2 for f in range(rec.frames)]
              for e in ids}  # fmt: skip
    return Built(
        camera=cam,
        entity_objects={e: [columns[e]] for e in ids},
        anchors={e: anchor(e, xs[i]) for i, e in enumerate(ids)},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        state_key=lambda f: ",".join(str(levels[e][f]) for e in ids),
        audit={
            "card": CARD,
            "builder": "review_o75_vessels (copied, generalised)",
            "hdri": hdri,
            "identity_entities": ids,
            "window": {"cx": v.cx, "cy": v.cy, "w": round(v.w, 2)},
            "sheet": lines,
            "liquid_dye": list(DYE[sc["liquid_color"]]),
            "flags": list(rec.flags),
        },
    )
