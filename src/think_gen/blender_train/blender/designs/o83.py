"""O-83 training design: a projector's test grid is corner-pinned onto a taped outline.

Scene: a projection-mapping workshop. A matte white primed wall carries the task plane
(the 1024 px canvas = 2.40 m of wall). A red gaffer-tape quadrilateral with a round red
sticker on each corner marks the target (the source's red outline and corner discs); the
source's coloured dots are round dot stickers and its grey patches dark-grey felt panels
fixed to the wall. An ultra-short-throw projector hangs on a wall boom arm above the task
area and throws a blue 8 x 8 alignment grid with an orange centre cross onto the wall. A
laptop on the platform of a stepladder beside the wall, cabled to the projector through
white trunking, shows the projector output with four corner-pin handles. Over the source's
18 frames the corner-pin warp moves the four projected corners on straight lines to the
tape corners; the wall, tape, stickers and panels never move. Context: the boom arm and its
cables, the stepladder, cable trunking, a flight case with a roll of the same red tape and
a tape measure on its lid, a skirting board and a double socket.

Concept choice (three candidates, by physical plausibility):

1. **Projection-mapping alignment (chosen).** A projector's four-corner geometry correction
   warps its output by a homography, which is what projection-mapping technicians do to fit
   a test pattern to a taped target, so every target quad in the 10,000 clips is reachable
   exactly, the straight-line corner motion is the software's corner-pin moving, and the
   cause is in view: the light comes from the projector and the laptop driving it shows the
   corner pins moving. The projected grid is light, so it is rendered as the projector's
   illumination of every wall-mounted surface (wall, tape, stickers, panels), not as an
   object stuck on the wall.
2. **Robot-held projector re-aimed with motorised zoom and lens shift** (honest optics, no
   digital warp). Solving pinhole pose + zoom + shift for the targets of 1,000 clips needs
   the projector to travel 1-2 m and turn ~30 deg in the 1.1 s warp, with lens shift of
   median 150 % and up to 3,500 % of the image height and 5 % of clips less than 0.4 m from
   the wall. Physically implausible or impossible: rejected.
3. **Point-lamp shadow of a wire grid frame (gobo)** onto the wall. Same 9-degree-of-
   freedom geometry as 2 (lamp and frame would have to fly about a metre), and the grid
   would be dark shadow lines, not the prompt's blue grid: rejected. (A rigid printed grid
   board tilted in 3-D was also checked: 3,838 of 10,000 target quads are not the
   perspective image of any rectangle under a centred camera.)

Separation rule: no Out-of-Domain card uses a projector on a wall. Compared against G-136
(stage gobo check: workshop bench + LEGO kit, LEGO bricks inside taped polygons on a
table), G-140 and G-221 (studio-wall canvases), O-9 (bakery tablet screen) and G-169
(lawn foundation strings). The In-Domain O-14 tailoring projector projects onto linen on a
table; this scene is a wall, a boom-arm projector and a mapping grid.

Deviations from the source, each for a stated reason:

* **Grid divisions 8 x 8** (``grid_rows`` / ``grid_cols``): the source draws 6-12 per axis,
  chosen per clip and not stored (adapter flag ``grid_divisions_not_in_parameters``).
* **Target mesh not staged**: the source's two faint bilinear midlines are diagram
  furniture that a perspective-warped grid does not follow (flag
  ``target_mesh_is_bilinear``); the prompt does not name them.
* **Sizes for legibility**: projected lines 18 mm (inner, centre) and 26 mm (border) wide,
  tape 30 mm, dot stickers 2.6 x the source radius (min 12 mm); positions are exact. Felt
  panels take the source patch colour as composited over its pale ground (alpha blend).
* The projector term is the Lambertian reflection of the projector's irradiance
  (albedo x slide colour x gain), evaluated in each wall-mounted material from the same
  pinhole that drew the slide; nothing stands between the projector and the wall.
* **Felt panels are thin sheets under everything stuck on the wall** (v2). The source's
  patches are translucent: its outline, corner discs, dots and grid show through them
  (clips 00000104, 00001002). Each panel is a felt sheet whose face is ``FELT_FRONT`` =
  0.15 mm proud of the wall (its body is modelled inside the wall), so the tape, the corner
  and dot stickers (0.2-1.0 mm, unchanged) lie over it, the projector lights its face
  0.15 mm off the record's wall plane, and the grid's mask proxies (2-3 mm, unchanged)
  stand in front of it. v1's 8 mm panel hid the tape under it (a target corner invisible in
  5.1 % of the 10,000 clips, an outline edge cut in 22 %) and hid the grid's mask proxies
  although the beauty pass shows the grid lit on the panel's face: the bulk3 pilot's 11
  anchor failures, every failing anchor inside a panel box. Clips without a panel (61 %)
  build exactly as in v1.
"""

from __future__ import annotations

import math
import os
import tempfile

import numpy as np

from think_gen.blender_train.record import TaskRecord

FAMILY = "O-83"
VERSION = "o83-v2"
SCALE = 2.40 / 1024  # metres of wall per canvas px
CANVAS_Z0 = 1.80  # wall height (m) of the canvas centre
WALL_H, WALL_W = 3.7, 9.0
SLIDE_W, SLIDE_H = 1600, 1200
LINE_MM = {"border": 26.0, "inner": 18.0, "centre": 18.0}
SLIDE_RGB = {"border": (0.10, 0.36, 1.0), "inner": (0.10, 0.36, 1.0), "centre": (1.0, 0.42, 0.06)}
PROJ_GAIN = 1.2
PROJ_BLACK = 0.012  # projector black level (the native frame glows faintly)
PROJECTOR = (0.0, -0.75, 3.35)  # lens centre (m): ultra-short-throw on a wall boom arm
CAMERA = (1.10, -4.30, 1.75)
CAMERA_TARGET = (-0.12, 0.0, 1.95)
LENS_MM = 36.0
EXPOSURE_EV = 0.0
# A dim workshop (projection needs it): the softbox gives the wall a radiance of ~0.07
# (P = E pi d^2, E ~ 0.28 at ~3 m), the projector adds albedo x slide x PROJ_GAIN on top.
ROOM_SOFTBOX_W = 9.0
WORLD_STRENGTH = 0.03
WORK_LIGHT_W = 18.0
TAPE_W, TAPE_T = 0.030, 0.0004
# Face of a felt panel (m in front of the wall): behind every sticker and tape strip (their
# faces are 0.4-1.0 mm proud) and the grid's mask proxies (2-3 mm), so none is hidden by it.
FELT_FRONT = 0.00015
FELT_BODY = 0.002  # the rest of the sheet lies inside the wall box
CORNER_R = 0.018
DOT_GAIN, DOT_MIN = 2.6, 0.012
PROXY_W = 0.022
FELT_GROUND = (205, 212, 206)  # mask proxy strip width (m)
PROMPT_RULES = [
    ("Transform the blue grid", "Transform the blue grid projected on the wall"),
    ("the red quadrilateral", "the red-taped quadrilateral"),
    ("the red outline", "the red tape outline"),
    ("colored dots", "colored dot stickers"),
    ("gray patches", "gray felt panels"),
]


# --------------------------------------------------------------------------- geometry
def wall_point(x: float, y: float, depth: float = 0.0) -> tuple[float, float, float]:
    """Canvas px -> world point on the wall plane (y = -depth, facing -Y)."""
    return ((x - 512.0) * SCALE, -depth, CANVAS_Z0 + (512.0 - y) * SCALE)


class Pinhole:
    """The projector: a pinhole at ``PROJECTOR`` aimed at the canvas centre, 16:10 slide."""

    def __init__(self) -> None:
        c = np.asarray(PROJECTOR, float)
        target = np.asarray(wall_point(512, 512))
        fwd = target - c
        fwd /= np.linalg.norm(fwd)
        right = np.cross(fwd, [0.0, 0.0, 1.0])
        right /= np.linalg.norm(right)
        up = np.cross(right, fwd)
        self.c, self.f, self.r, self.u = c, fwd, right, up
        # The slide spans the canvas's bounding box in the projector's tangent plane with a
        # 4 % margin (lens shift): no slide pixels are wasted on wall the task never uses.
        tx, ty = [], []
        for x, y in ((0, 0), (1024, 0), (1024, 1024), (0, 1024)):
            d = np.asarray(wall_point(x, y)) - c
            z = d @ fwd
            tx.append(d @ right / z)
            ty.append(d @ up / z)
        mx, my = 0.04 * (max(tx) - min(tx)), 0.04 * (max(ty) - min(ty))
        self.kx = 1.0 / (max(tx) - min(tx) + 2 * mx)  # slide u per unit tangent
        self.bx = -(min(tx) - mx) * self.kx
        self.ky = 1.0 / (max(ty) - min(ty) + 2 * my)  # slide v (up) per unit tangent
        self.by = -(min(ty) - my) * self.ky

    def slide(self, p: np.ndarray) -> np.ndarray:
        """World points (..., 3) -> slide pixel coords (x right, y down) at SLIDE_W x SLIDE_H."""
        d = np.asarray(p, float) - self.c
        z = d @ self.f
        u = (d @ self.r) / z * self.kx + self.bx
        v = 1.0 - ((d @ self.u) / z * self.ky + self.by)  # image rows run down
        return np.stack([u * SLIDE_W, v * SLIDE_H], -1)

    def mm_per_slide_px_at(self, a: tuple, b: tuple) -> float:
        """Wall millimetres per slide pixel across a canvas segment, at its midpoint."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        mid, d = (a + b) / 2, b - a
        n = np.array([-d[1], d[0]]) / (np.linalg.norm(d) or 1.0)
        step = 10.0 / 1000.0 / SCALE  # 10 mm in canvas px
        p0 = self.slide(np.asarray(wall_point(*(mid - n * step))))
        p1 = self.slide(np.asarray(wall_point(*(mid + n * step))))
        return 20.0 / max(float(np.linalg.norm(p1 - p0)), 1e-6)


def canvas_segments(rec: TaskRecord, f: int) -> dict[str, list]:
    """Canvas segments of the projected grid on frame ``f`` (from the record's own loops)."""
    out = {}
    for kind in ("border", "inner", "centre"):
        s = rec.entity(f"grid_{kind}").track[f]
        segs = []
        for lp in s["loops"]:
            pts = [(s["x"] + x, s["y"] + y) for x, y in lp]
            if len(pts) == 2:
                segs.append((pts[0], pts[1]))
            else:
                segs.extend((pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts)))
        out[kind] = segs
    return out


def draw_slide(rec: TaskRecord, f: int, pin: Pinhole) -> np.ndarray:
    """The projector's slide on frame ``f`` (float RGB, SLIDE_H x SLIDE_W, row 0 = top)."""
    img = np.zeros((SLIDE_H, SLIDE_W, 3), np.float32)
    for kind, segs in canvas_segments(rec, f).items():
        col = np.asarray(SLIDE_RGB[kind], np.float32)
        for a, b in segs:
            pa = pin.slide(np.asarray(wall_point(*a)))
            pb = pin.slide(np.asarray(wall_point(*b)))
            half = LINE_MM[kind] / 2.0 / pin.mm_per_slide_px_at(a, b)
            _stroke(img, pa, pb, half, col)
    return img


def _stroke(img: np.ndarray, a: np.ndarray, b: np.ndarray, half: float, col: np.ndarray) -> None:
    """Anti-aliased thick segment painted over ``img`` (in place)."""
    x0 = int(max(0, math.floor(min(a[0], b[0]) - half - 2)))
    x1 = int(min(img.shape[1], math.ceil(max(a[0], b[0]) + half + 3)))
    y0 = int(max(0, math.floor(min(a[1], b[1]) - half - 2)))
    y1 = int(min(img.shape[0], math.ceil(max(a[1], b[1]) + half + 3)))
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32) + 0.5
    d = b - a
    L2 = float(d @ d) or 1e-9
    t = np.clip(((xx - a[0]) * d[0] + (yy - a[1]) * d[1]) / L2, 0.0, 1.0)
    dist = np.hypot(xx - (a[0] + t * d[0]), yy - (a[1] + t * d[1]))
    cover = np.clip(half + 0.5 - dist, 0.0, 1.0)[..., None]
    win = img[y0:y1, x0:x1]
    win[:] = win * (1 - cover) + col * cover


def laptop_image(slide: np.ndarray, rec: TaskRecord, f: int, pin: Pinhole) -> np.ndarray:
    """Laptop screen: the projector output (downsampled) with four white corner-pin handles."""
    small = slide[::4, ::4].copy()
    ui = np.full((small.shape[0] + 24, small.shape[1] + 16, 3), 0.11, np.float32)
    ui[:14] = 0.2  # title bar
    ui[18 : 18 + small.shape[0], 8 : 8 + small.shape[1]] = small
    s = rec.entity("grid_border").track[f]
    for x, y in s["loops"][0]:
        q = pin.slide(np.asarray(wall_point(s["x"] + x, s["y"] + y))) / 4.0
        cx, cy = int(q[0]) + 8, int(q[1]) + 18
        ui[max(0, cy - 3) : cy + 4, max(0, cx - 3) : cx + 4] = 1.0
    return ui


# --------------------------------------------------------------------------- blender side
def _save(img: np.ndarray, path: str) -> None:
    """Write a float RGB image (row 0 = top) as an 8-bit sRGB PNG through Blender."""
    import bpy

    h, w = img.shape[:2]
    im = bpy.data.images.new(os.path.basename(path), w, h, alpha=False)
    rgba = np.ones((h, w, 4), np.float32)
    rgba[..., :3] = np.clip(img, 0, 1) ** (1 / 2.2)
    im.pixels.foreach_set(rgba[::-1].ravel())
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def _sequence(paths_first: str, frames: int):
    import bpy

    im = bpy.data.images.load(paths_first, check_existing=False)
    im.source = "SEQUENCE"
    im.colorspace_settings.name = "sRGB"
    return im


def _seq_node(nodes, image, frames: int):
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.extension = "CLIP"
    tex.interpolation = "Linear"
    tex.image_user.frame_duration = frames
    tex.image_user.frame_start = 1
    tex.image_user.frame_offset = 0
    tex.image_user.use_auto_refresh = True
    tex.image_user.use_cyclic = False
    return tex


def lit_material(name: str, rgb, rough: float, slide, pin: Pinhole, frames: int,
                 bump: float = 0.0):  # fmt: skip
    """Matte surface that also reflects the projector's light (albedo x slide x gain)."""
    import bpy
    import render_designs as b

    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    n, ln = nt.nodes, nt.links
    bs = n.get("Principled BSDF")
    albedo = b.rgba(rgb)
    bs.inputs["Base Color"].default_value = albedo
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Specular IOR Level"].default_value = 0.25
    out = n.get("Material Output")
    if bump:
        tex = n.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = 260.0
        tex.inputs["Detail"].default_value = 4.0
        bm = n.new("ShaderNodeBump")
        bm.inputs["Strength"].default_value = bump
        bm.inputs["Distance"].default_value = 0.0008
        ln.new(tex.outputs["Fac"], bm.inputs["Height"])
        ln.new(bm.outputs["Normal"], bs.inputs["Normal"])
    geo = n.new("ShaderNodeNewGeometry")
    sub = n.new("ShaderNodeVectorMath")
    sub.operation = "SUBTRACT"
    sub.inputs[1].default_value = tuple(pin.c)
    ln.new(geo.outputs["Position"], sub.inputs[0])
    comps = []
    for axis in (pin.r, pin.u, pin.f):
        dot = n.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        dot.inputs[1].default_value = tuple(float(v) for v in axis)
        ln.new(sub.outputs[0], dot.inputs[0])
        comps.append(dot.outputs["Value"])

    def math_node(op, a, bval):
        mn = n.new("ShaderNodeMath")
        mn.operation = op
        for i, v in enumerate((a, bval)):
            if isinstance(v, (int, float)):
                mn.inputs[i].default_value = float(v)
            else:
                ln.new(v, mn.inputs[i])
        return mn.outputs[0]

    u = math_node(
        "ADD", math_node("MULTIPLY", math_node("DIVIDE", comps[0], comps[2]), pin.kx), pin.bx
    )
    v = math_node(
        "ADD", math_node("MULTIPLY", math_node("DIVIDE", comps[1], comps[2]), pin.ky), pin.by
    )
    uv = n.new("ShaderNodeCombineXYZ")
    ln.new(u, uv.inputs[0])
    ln.new(v, uv.inputs[1])
    tex = _seq_node(n, slide, frames)
    ln.new(uv.outputs[0], tex.inputs["Vector"])
    # Inside the native frame the black level glows faintly; outside, no projector light.
    inside = math_node(
        "MULTIPLY",
        math_node("MULTIPLY", math_node("GREATER_THAN", u, 0.0), math_node("LESS_THAN", u, 1.0)),
        math_node("MULTIPLY", math_node("GREATER_THAN", v, 0.0), math_node("LESS_THAN", v, 1.0)),
    )
    light = n.new("ShaderNodeMix")
    light.data_type = "RGBA"
    light.blend_type = "ADD"
    light.inputs["Factor"].default_value = 1.0
    ln.new(tex.outputs["Color"], light.inputs[6])
    gate = n.new("ShaderNodeCombineXYZ")
    for i in range(3):
        ln.new(inside, gate.inputs[i])
    light.inputs[7].default_value = (PROJ_BLACK, PROJ_BLACK, PROJ_BLACK, 1)
    gated = n.new("ShaderNodeMix")
    gated.data_type = "RGBA"
    gated.blend_type = "MULTIPLY"
    gated.inputs["Factor"].default_value = 1.0
    ln.new(light.outputs[2], gated.inputs[6])
    ln.new(gate.outputs[0], gated.inputs[7])
    tint = n.new("ShaderNodeMix")
    tint.data_type = "RGBA"
    tint.blend_type = "MULTIPLY"
    tint.inputs["Factor"].default_value = 1.0
    ln.new(gated.outputs[2], tint.inputs[6])
    tint.inputs[7].default_value = albedo
    em = n.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = PROJ_GAIN
    ln.new(tint.outputs[2], em.inputs["Color"])
    add = n.new("ShaderNodeAddShader")
    ln.new(bs.outputs[0], add.inputs[0])
    ln.new(em.outputs[0], add.inputs[1])
    ln.new(add.outputs[0], out.inputs["Surface"])
    return m


def _invisible(ob) -> None:
    for attr in ("visible_camera", "visible_shadow", "visible_diffuse", "visible_glossy",
                 "visible_transmission", "visible_volume_scatter"):  # fmt: skip
        setattr(ob, attr, False)


def _proxy_strips(name: str, segs: list, frame: int, frames: int, depth: float = 0.002):
    """Mask-pass proxy: flat strips ``depth`` in front of the wall, shown on one frame only."""
    import render_designs as b

    verts, faces = [], []
    for a, c in segs:
        pa, pc = np.asarray(wall_point(*a, depth=depth)), np.asarray(wall_point(*c, depth=depth))
        d = pc - pa
        n = np.array([-d[2], 0.0, d[0]])
        n = n / (np.linalg.norm(n) or 1.0) * PROXY_W / 2
        k = len(verts)
        verts += [tuple(pa - n), tuple(pc - n), tuple(pc + n), tuple(pa + n)]
        faces.append((k, k + 1, k + 2, k + 3))
    ob = b.mesh(name, verts, faces, None)
    _invisible(ob)
    for f in range(1, frames + 1):
        ob.hide_render = f != frame + 1
        ob.keyframe_insert("hide_render", frame=f)
    for fc in ob.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"
    return ob


def _disc(name: str, center, r: float, depth: float, mat, verts: int = 32):
    import render_designs as b

    ob = b.cyl(name, (center[0], -depth / 2 - 0.0002, center[2]), r, depth, mat, axis="Y",
               vertices=verts)  # fmt: skip
    return ob


def _props(m: dict) -> None:
    """Boom-arm projector, stepladder with the laptop, cable trunking, flight case."""
    import render_designs as b

    pc = np.asarray(PROJECTOR)
    steel, black = m["steel"], m["black"]
    # --- ultra-short-throw projector hanging under a wall boom arm, window towards the wall
    b.box("Boom arm wall plate", (pc[0], -0.012, pc[2] + 0.12), (0.22, 0.024, 0.32), steel,
          bevel=0.006)  # fmt: skip
    for sx in (-0.07, 0.07):
        b.tube(
            "Boom arm tube",
            [(pc[0] + sx, -0.02, pc[2] + 0.2), (pc[0] + sx, pc[1] - 0.12, pc[2] + 0.2)],
            0.018,
            steel,
        )
        b.cyl("Boom arm clamp", (pc[0] + sx, -0.35, pc[2] + 0.2), 0.026, 0.05, black, axis="Y")
    b.box("Projector mount plate", (pc[0], pc[1] - 0.12, pc[2] + 0.17), (0.3, 0.3, 0.02), steel,
          bevel=0.004)  # fmt: skip
    proj = b.root("Ultra-short-throw projector", (pc[0], pc[1] - 0.12, pc[2] + 0.085))
    b.box("Projector housing", (0, 0, 0), (0.42, 0.36, 0.13), m["proj_body"], proj, bevel=0.02)
    b.box("Projector top grille", (0, 0.0, -0.066), (0.36, 0.3, 0.004), m["proj_dark"], proj,
          bevel=0.002)  # fmt: skip
    b.box("Projection window", (0, 0.178, -0.035), (0.3, 0.008, 0.05), m["lens"], proj, bevel=0.003)
    for i in range(9):
        b.box("Cooling vent slot", (0.211, -0.13 + i * 0.03, 0.0), (0.004, 0.012, 0.08),
              m["proj_dark"], proj, bevel=0.0)  # fmt: skip
        b.box("Cooling vent slot", (-0.211, -0.13 + i * 0.03, 0.0), (0.004, 0.012, 0.08),
              m["proj_dark"], proj, bevel=0.0)  # fmt: skip
    b.cyl("Status LED", (0.17, -0.181, 0.03), 0.005, 0.003, m["led"], proj, axis="Y")
    b.box("Rear connector panel", (0, -0.182, 0.0), (0.26, 0.004, 0.06), m["proj_dark"], proj,
          bevel=0.0)  # fmt: skip
    # --- cables: projector -> along the arm -> white trunking down the wall -> laptop
    tx = wall_point(0, 0)[0] - 0.22  # trunking just outside the canvas's left edge
    b.box("Cable trunking", (tx, -0.012, 2.4), (0.045, 0.024, 2.1), m["trunk"], bevel=0.003)
    b.box("Cable trunking top run", ((tx + pc[0]) / 2, -0.012, pc[2] + 0.36),
          (abs(pc[0] - tx), 0.024, 0.045), m["trunk"], bevel=0.003)  # fmt: skip
    b.tube("Projector HDMI cable", [(pc[0] - 0.05, pc[1] - 0.3, pc[2] + 0.1),
                                    (pc[0] - 0.05, -0.15, pc[2] + 0.33),
                                    (pc[0] - 0.12, -0.03, pc[2] + 0.36)], 0.006, black)  # fmt: skip
    # --- platform stepladder left of the task area, laptop on its top platform
    lx = tx - 0.42
    for side in (-1, 1):
        b.tube("Ladder stile", [(lx + side * 0.24, -0.2, 0.0), (lx + side * 0.2, -0.45, 1.6)],
               0.017, m["alu"])  # fmt: skip
        b.tube("Ladder rear leg", [(lx + side * 0.24, -1.0, 0.0), (lx + side * 0.2, -0.75, 1.6)],
               0.015, m["alu"])  # fmt: skip
        b.box("Ladder foot cap", (lx + side * 0.24, -0.2, 0.015), (0.06, 0.05, 0.03), black,
              bevel=0.006)  # fmt: skip
    for k in range(1, 5):
        t = k / 5.0
        b.box("Ladder tread", (lx, -0.2 - 0.25 * t, 1.6 * t), (0.42, 0.1, 0.022), m["alu"],
              bevel=0.003)  # fmt: skip
    b.box("Ladder top platform", (lx, -0.6, 1.62), (0.46, 0.38, 0.03), m["proj_dark"], bevel=0.008)
    b.tube("Ladder guard rail", [(lx - 0.2, -0.45, 1.62), (lx - 0.2, -0.45, 2.15),
                                 (lx + 0.2, -0.45, 2.15), (lx + 0.2, -0.45, 1.62)], 0.012,
           m["alu"])  # fmt: skip
    cam = np.asarray(CAMERA)
    yaw = math.atan2(cam[0] - lx, -(cam[1] + 0.6))
    lap = b.root("Laptop", (lx, -0.6, 1.637))
    lap.rotation_euler = (0.0, 0.0, yaw)
    b.box("Laptop base", (0, 0, 0.009), (0.33, 0.23, 0.018), m["alu"], lap, bevel=0.006)
    b.box("Laptop keyboard deck", (0, -0.02, 0.0185), (0.29, 0.11, 0.002), black, lap, bevel=0.0)
    lid = b.root("Laptop lid hinge", (0, 0.11, 0.018), lap)
    lid.rotation_euler = (math.radians(-14), 0, 0)
    b.box("Laptop lid", (0, 0.0, 0.11), (0.33, 0.012, 0.22), m["alu"], lid, bevel=0.006)
    b.box("Laptop display", (0, -0.0075, 0.115), (0.30, 0.002, 0.185), m["screen"], lid, bevel=0.0)
    b.tube("Laptop HDMI cable", [(lx + 0.15, -0.55, 1.64), (lx + 0.26, -0.4, 1.6),
                                 (tx - 0.01, -0.03, 1.4), (tx, -0.03, 1.36)], 0.005,
           black)  # fmt: skip
    # --- flight case on the floor, right foreground, with tape and a tape measure on its lid
    fx, fy = wall_point(1024, 0)[0] + 0.32, -1.15
    b.box("Flight case", (fx, fy, 0.24), (0.66, 0.44, 0.46), m["case"], bevel=0.01)
    for sx in (-1, 1):
        for sz in (0.02, 0.46):
            b.box("Case aluminium edge", (fx + sx * 0.33, fy, sz), (0.03, 0.46, 0.03), m["alu"],
                  bevel=0.004)  # fmt: skip
    for sx in (-0.18, 0.18):
        b.box("Case latch", (fx + sx, fy - 0.224, 0.41), (0.06, 0.012, 0.04), steel, bevel=0.003)
    b.box("Case handle", (fx, fy - 0.228, 0.3), (0.16, 0.014, 0.03), black, bevel=0.006)
    b.cyl("Gaffer tape roll", (fx - 0.12, fy + 0.02, 0.495), 0.06, 0.05, m["tape"])
    b.cyl("Tape roll core", (fx - 0.12, fy + 0.02, 0.497), 0.04, 0.052, m["card"])
    b.box("Tape measure case", (fx + 0.15, fy - 0.03, 0.51), (0.08, 0.04, 0.08), m["yellow"],
          bevel=0.01)  # fmt: skip
    # --- double socket low on the wall, right of the task area
    b.box("Double socket plate", (fx, -0.006, 0.3), (0.15, 0.012, 0.086), m["socket"], bevel=0.004)


def build(rec: TaskRecord, ctx) -> object:  # noqa: C901 - one scene
    """Build the scene for one O-83 record."""
    import bpy
    import render_designs as b
    from mathutils import Vector

    from think_gen.blender_train.blender.common import Built, phrase_map

    frames = rec.frames
    pin = Pinhole()
    tmp = tempfile.mkdtemp(prefix=f"o83_{rec.clip_id}_")
    keys: dict[str, int] = {}
    for f in range(frames):
        k = f"{rec.entity('grid_border').track[f]['s']:.4f}"
        slide = draw_slide(rec, f, pin)
        _save(slide, os.path.join(tmp, f"slide_{f + 1:04d}.png"))
        _save(laptop_image(slide, rec, f, pin), os.path.join(tmp, f"laptop_{f + 1:04d}.png"))
        keys.setdefault(k, f)
    slide_seq = _sequence(os.path.join(tmp, "slide_0001.png"), frames)
    laptop_seq = _sequence(os.path.join(tmp, "laptop_0001.png"), frames)

    m = {
        "steel": b.mat("Brushed steel", (150, 156, 160), 0.35, 0.8),
        "black": b.mat("Black rubber", (24, 24, 26), 0.7),
        "alu": b.mat("Anodised aluminium", (176, 180, 184), 0.32, 0.85),
        "proj_body": b.mat("Projector housing white", (226, 226, 222), 0.42),
        "proj_dark": b.mat("Projector trim grey", (58, 60, 64), 0.5),
        "lens": b.mat("Projector lens glass", (150, 185, 255), 0.05, emission=2.0),
        "led": b.mat("Status LED green", (60, 255, 90), 0.3, emission=4.0),
        "tape": b.mat("Red gaffer tape", (176, 24, 30), 0.55),
        "card": b.mat("Cardboard core", (176, 140, 96), 0.8),
        "yellow": b.mat("Tape measure yellow", (230, 180, 20), 0.4),
        "case": b.mat("Flight case plywood black", (34, 34, 36), 0.6),
        "trunk": b.mat("PVC cable trunking", (232, 232, 226), 0.45),
        "socket": b.mat("Socket plate", (238, 238, 232), 0.4),
    }
    scr = bpy.data.materials.new("Laptop display output")
    scr.use_nodes = True
    sn = scr.node_tree.nodes
    for node in list(sn):
        if node.type != "OUTPUT_MATERIAL":
            sn.remove(node)
    tc = sn.new("ShaderNodeTexCoord")
    tex = _seq_node(sn, laptop_seq, frames)
    # Box mapping of the thin display box: generated coords on its front face
    sep = sn.new("ShaderNodeSeparateXYZ")
    comb = sn.new("ShaderNodeCombineXYZ")
    scr.node_tree.links.new(tc.outputs["Generated"], sep.inputs[0])
    scr.node_tree.links.new(sep.outputs[0], comb.inputs[0])
    scr.node_tree.links.new(sep.outputs[2], comb.inputs[1])
    scr.node_tree.links.new(comb.outputs[0], tex.inputs["Vector"])
    em = sn.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 0.8
    scr.node_tree.links.new(tex.outputs["Color"], em.inputs["Color"])
    scr.node_tree.links.new(em.outputs[0], sn.get("Material Output").inputs["Surface"])
    m["screen"] = scr

    # --- room: floor, wall (projector-lit), skirting, socket, side wall
    floor = b.pbr("Concrete034", (120, 120, 118), 0.4)
    b.box("Workshop floor", (0, -3.5, -0.01), (WALL_W, 9.0, 0.02), floor, bevel=0)
    wall_mat = lit_material("Primed projection wall", (226, 226, 220), 0.9, slide_seq, pin, frames,
                            bump=0.05)  # fmt: skip
    b.box("Projection wall", (0, 0.05, WALL_H / 2), (WALL_W, 0.1, WALL_H), wall_mat, bevel=0)
    b.box("Skirting board", (0, -0.008, 0.05), (WALL_W, 0.016, 0.1),
          b.mat("Skirting paint", (210, 208, 200), 0.5), bevel=0.003)  # fmt: skip
    b.box("Side wall", (-4.4, -3.0, WALL_H / 2), (0.1, 6.0, WALL_H),
          b.mat("Side wall paint", (196, 196, 190), 0.9), bevel=0)  # fmt: skip

    # --- target: red gaffer tape outline and corner stickers (projector-lit)
    tape_mat = lit_material("Red gaffer tape on wall", (205, 28, 36), 0.55, slide_seq, pin, frames)
    q = rec.entity("target_quad")
    corners = [(q.track[0]["x"] + x, q.track[0]["y"] + y) for x, y in q.track[0]["loops"][0]]
    tape_parts = []
    for i in range(4):
        a, c = np.asarray(wall_point(*corners[i])), np.asarray(wall_point(*corners[(i + 1) % 4]))
        d = c - a
        ln_ = float(np.linalg.norm(d))
        # each strip 0.2 mm proud of the last: overlapping corners must not be coplanar
        piece = b.box(f"Tape strip {i}",
                      tuple((a + c) / 2 - np.array([0, TAPE_T / 2 + 0.0002 * i, 0])),
                      (ln_ + TAPE_W * 0.6, TAPE_T, TAPE_W), tape_mat, bevel=0)  # fmt: skip
        piece.rotation_euler = (0.0, -math.atan2(d[2], d[0]), 0.0)
        tape_parts.append(piece)
    sticker_mat = lit_material("Red corner sticker", (190, 30, 40), 0.5, slide_seq, pin, frames)
    for i, (x, y) in enumerate(corners):
        tape_parts.append(
            _disc(f"Corner sticker {i}", wall_point(x, y), CORNER_R, 0.0008, sticker_mat)
        )
    # --- dot stickers and grey felt panels (static, projector-lit)
    for e in rec.entities:
        s = e.track[0]
        if e.kind == "noise_dot":
            r = max(DOT_MIN, e.geom.params["r"] * SCALE * DOT_GAIN)
            mat = lit_material(f"Dot sticker {tuple(e.color)}", e.color, 0.5, slide_seq, pin,
                               frames)  # fmt: skip
            _disc(f"Dot sticker {e.id}", wall_point(s["x"], s["y"]), r, 0.0006, mat)
        elif e.kind == "occlusion_patch":
            x0, y0, x1, y1 = e.attrs["box"]
            p0, p1 = wall_point(x0, y1), wall_point(x1, y0)
            # the source composites the patch colour at its alpha over a pale ground; the felt
            # takes that apparent grey, not the near-black raw colour
            a = float(s.get("alpha", 1.0))
            felt = tuple(int(round(c * a + g * (1 - a))) for c, g in zip(e.color, FELT_GROUND))
            mat = lit_material(f"Grey felt panel {e.id}", felt, 0.95, slide_seq, pin, frames,
                               bump=0.3)  # fmt: skip
            # a thin sheet: its face sits FELT_FRONT proud, under the tape and stickers
            b.box(f"Felt panel {e.id}",
                  ((p0[0] + p1[0]) / 2, (FELT_BODY - FELT_FRONT) / 2, (p0[2] + p1[2]) / 2),
                  (p1[0] - p0[0], FELT_BODY + FELT_FRONT, p1[2] - p0[2]), mat,
                  bevel=0)  # fmt: skip

    _props(m)

    # --- mask proxies for the projected grid on every key frame
    kf = sorted({0, frames - 1, *(int(e["frame"]) for e in rec.events)})
    # The border is not a mask entity: on the last frame it lies exactly on the tape, so one
    # of the two would hide the other in the flat pass. Inner and centre lines carry the grid.
    proxies: dict[str, list] = {"grid_inner": [], "grid_centre": []}
    for f in kf:
        segs = canvas_segments(rec, f)
        for kind in ("inner", "centre"):
            # the centre cross lies on the middle inner lines; it is drawn over them in the
            # slide, so its proxy stands 1 mm proud of the inner one
            proxies[f"grid_{kind}"].append(
                _proxy_strips(
                    f"Mask proxy {kind} {f}",
                    segs[kind],
                    f,
                    frames,
                    depth=0.003 if kind == "centre" else 0.002,
                )
            )

    # --- camera, world and lights: a dim workshop so the projection reads
    cam = b.camera(CAMERA, CAMERA_TARGET, LENS_MM)
    cam.data.sensor_width = 36
    cam.data.clip_end = 60
    world = bpy.data.worlds.new("Workshop ambience")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    hdri = ctx.assets / "hdri" / "art_studio_2k.hdr"
    if hdri.exists():
        env = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri), check_existing=True)
        world.node_tree.links.new(env.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = WORLD_STRENGTH
    dat = bpy.data.lights.new("Workshop ceiling softbox", "AREA")
    dat.shape, dat.size, dat.size_y, dat.energy = "RECTANGLE", 2.4, 1.2, ROOM_SOFTBOX_W
    soft = bpy.data.objects.new("Workshop ceiling softbox", dat)
    bpy.context.collection.objects.link(soft)
    soft.location = (0.6, -2.4, WALL_H - 0.05)
    soft.rotation_euler = (
        (Vector((0.0, -0.6, 1.0)) - soft.location).to_track_quat("-Z", "Y").to_euler()
    )
    # a work light clamped low on the ladder, aimed at the floor and the flight case
    wl = bpy.data.lights.new("Ladder work light", "SPOT")
    wl.energy, wl.spot_size, wl.spot_blend, wl.shadow_soft_size = (
        WORK_LIGHT_W,
        math.radians(70),
        0.4,
        0.05,
    )
    wlo = bpy.data.objects.new("Ladder work light", wl)
    bpy.context.collection.objects.link(wlo)
    wlo.location = (wall_point(0, 0)[0] - 0.4, -1.4, 1.3)
    wlo.rotation_euler = (
        (Vector((1.4, -1.6, 0.0)) - wlo.location).to_track_quat("-Z", "Y").to_euler()
    )
    scene = bpy.context.scene
    # The slide is an image sequence; persistent data could keep frame 1's image in Cycles.
    scene.render.use_persistent_data = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = EXPOSURE_EV
    bpy.context.view_layer.update()

    # Anchors sit at the right-hand END of a line (or the rightmost tape corner), computed from
    # the record: the verifier's shift control moves anchors right, and a point inside a
    # mesh of lines would land on another line of the same entity.
    def line_end_anchor(kind: str):
        def fn(f: int):
            (_, end) = canvas_segments(rec, f)[kind][0]
            return wall_point(end[0], end[1], depth=0.003 if kind == "centre" else 0.002)

        return fn

    right = max(corners, key=lambda p: p[0])
    anchors = {
        "grid_inner": line_end_anchor("inner"),
        "grid_centre": line_end_anchor("centre"),
        "target_quad": lambda f: wall_point(right[0], right[1], depth=0.001),
    }
    return Built(
        camera=cam,
        entity_objects={**proxies, "target_quad": tape_parts},
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects={},
        audit={
            "identity_entities": ["grid_inner", "target_quad"],
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "canvas_m": 1024 * SCALE,
            "projector": list(PROJECTOR),
            "slide": [SLIDE_W, SLIDE_H],
            "grid": [rec.scene.get("rows"), rec.scene.get("cols")],
            "flags": list(rec.flags),
        },
        state_key=lambda f: f"{rec.entity('grid_border').track[f]['s']:.4f}",
    )
