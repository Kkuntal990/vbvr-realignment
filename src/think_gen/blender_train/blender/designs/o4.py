"""O-4 training design (new, no eval design): a split-flap symbol display on a lobby sideboard.

Concept selection (plan 6.3; the source cross-dissolves the marked symbol into the new one
in place over frames 7-37 and drops the red border at the midpoint, frame 22):

1. **Split-flap display (chosen).** A row of split-flap modules, each showing one coloured
   symbol across its two flaps. A module changes its symbol in place by itself: the upper
   flap is released, falls about the hinge under gravity and shows the next symbol (its top
   half on the next flap, its bottom half on the back of the falling flap). The new symbol
   is on hidden flap faces from frame 0, so the first frame does not show it; the position
   never changes, as in the source. The red border is a red light ring that every module
   carries (unlit) around its window; the target's is lit from frame 0 and switches off at
   the source's frame 22, when its flap is released.
2. **Fridge magnets on a fridge door (seed concept).** Rejected: a magnet cannot dissolve or
   swap itself; the replacement needs a hand to pull one magnet off and press another on,
   and the source shows no motion to stage that with. Sliding them on their own would
   invent a trajectory, and a pop-in is not physical.
3. **Wood type in a composing stick (seed concept).** Rejected for the same reason: a type
   block has to be lifted out and another dropped in, with nothing in the scene to do it;
   wood type is also inked in one colour, so eight colour identities would not be natural.

Separation rule: the Out-of-Domain symbol-edit designs are wooden shape-sorter pieces with
knobs on a workshop bench seen top-down, the target in a red frame (O-5), iced shortbread on a
bakery counter (O-58/59/60) and climbing holds on a gym wall (O-61). This design shares
neither environment (brick-walled lobby, walnut sideboard) nor object kit (split-flap modules
with printed flaps, a light ring as the mark), and the view is frontal on a vertical
display. Its sibling O-3 is game tiles lying flat on a baize table, seen from above.

Construction (world units, 1 canvas px = ``S``; canvas x -> world X, canvas y -> -Z; the
display faces -Y):

* one module per symbol at the source's slot x (160 px pitch), black powder-coated bezel,
  a recessed window with two matt black flaps split at the hinge line, hinge pins, an
  unlit smoked light ring around the window;
* symbols printed across both flaps at ``SYM`` world units per source px (the source's
  120 px symbol is 1.06 units), the split leaving a ``GAP`` stripe as on real flap displays;
* the case stands on feet on a walnut sideboard against a brick wall, between a potted plant
  and a stack of books with a brass desk bell; a wall clock without numerals and a wall
  sconce hang above;
* Standard view at ``EXPOSURE_EV``, matte prints, one softbox facing the display; perspective
  camera (50 mm) 14 deg to the side and 5 deg above, its view ``FRAME_PAD`` wider than the
  case (3-7 modules), at least ``FRAME_MIN``.

Timing: frames 0-21 the target's ring is lit; on frame 22 it goes dark and the upper flap is
released, falling through 180 deg by frame 26 (gravity: angle ~ t^2). The record's events
(frames 7 and 37, the dissolve's ends) bracket the flip, so every key frame shows a settled
module. This replaces the source's dissolve, which no flap, magnet or block can do; the
position, the symbols before and after, the event order and the border timing are kept.

Render cull: a print that the physical flaps fully cover (the old symbol after the flap
lands, the new one before the release) is hidden from the render, so modelling gaps at the
hinge cannot leak a sliver of it (o4-probe1).

Source quirk: with 7 symbols the source puts the end symbols 28 px off its canvas; the display
here shows every module whole.

Prompt: the v8 text with the setting named in its first sentence (``PROMPT_RULES``); the red
rectangular border, the new symbol's colour and shape and the rule are unchanged.
"""

from __future__ import annotations

import math

from think_gen.blender_train.blender.common import Built, DesignContext, jitter, phrase_map
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-4"
VERSION = "o4-v1"
S = 0.01  # world units per canvas px
SYM = 0.0088  # world units per source px of a printed symbol (120 px -> 1.06)
PITCH = 1.60
BEZEL_W, BEZEL_H, BEZEL_D = 1.56, 1.84, 0.12
WIN_W, WIN_H = 1.34, 1.56
RING_IN = (1.40, 1.62)  # light ring inner size (w, h); stroke RING_W
RING_W = 0.06
FLAP_W, FLAP_H, FLAP_T = 1.28, 0.74, 0.012
GAP = 0.04  # split between the flaps (centred on the hinge line)
FRONT_Y = -0.34  # bezel front
HINGE_Y = -0.18  # hinge axis / falling flap plane
BACK_FLAP_Y = -0.15  # next flap and lower flap plane
PRINT_OFF = 0.0015
FALL_FRAMES = 4
EXPOSURE_EV = -1.0
PAINT_ROUGHNESS = 0.75
RING_RED = (255, 18, 10)
RING_EMISSION = 3.0
CAMERA = {"lens": 50.0, "azimuth": 14.0, "elevation": 5.0}
FRAME_PAD, FRAME_MIN = 2.6, 8.5  # frame width at the display = case width + pad (>= min)
TARGET_Z = -0.5
PROMPT_RULES = [
    (
        "The scene shows a horizontal sequence of colored geometric symbols arranged from left "
        "to right.",
        "The scene shows a split-flap display on a lobby sideboard, its flaps showing a "
        "horizontal sequence of colored geometric symbols arranged from left to right.",
    ),
]


def world_x(x: float) -> float:
    """Canvas x -> world X."""
    return (x - 512.0) * S


def symbol_outline(e) -> list[tuple[float, float]]:  # noqa: ANN001
    """The entity's source outline as (X, Z) offsets in world units, counter-clockwise."""
    g, p = e.geom.type, e.geom.params
    if g == "circle":
        r = p["r"] * SYM
        pts = [(r * math.cos(2 * math.pi * k / 48), r * math.sin(2 * math.pi * k / 48))
               for k in range(48)]  # fmt: skip
    elif g == "rect":
        w, h = p["w"] * SYM / 2, p["h"] * SYM / 2
        pts = [(-w, -h), (w, -h), (w, h), (-w, h)]
    else:
        pts = [(x * SYM, -y * SYM) for x, y in p["points"]]
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
    return pts if area > 0 else pts[::-1]


def clip_half(pts: list[tuple[float, float]], upper: bool) -> list[tuple[float, float]]:
    """Sutherland-Hodgman clip of a polygon to z >= GAP/2 (upper) or z <= -GAP/2."""
    lim = GAP / 2

    def inside(p: tuple[float, float]) -> bool:
        return p[1] >= lim if upper else p[1] <= -lim

    edge = lim if upper else -lim
    out = []
    for i, cur in enumerate(pts):
        prev = pts[i - 1]
        if inside(cur):
            if not inside(prev):
                t = (edge - prev[1]) / (cur[1] - prev[1])
                out.append((prev[0] + t * (cur[0] - prev[0]), edge))
            out.append(cur)
        elif inside(prev):
            t = (edge - prev[1]) / (cur[1] - prev[1])
            out.append((prev[0] + t * (cur[0] - prev[0]), edge))
    return out


def paint(name: str, rgb, rough: float = PAINT_ROUGHNESS):  # noqa: ANN001, ANN201
    """A matte print colour (no specular layer), one material per colour."""
    import render_designs as b

    m = b.mat(f"{name} {tuple(int(v) for v in rgb)}", tuple(int(v) for v in rgb), rough)
    m.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.0
    return m


def print_face(name: str, poly: list, y: float, material, parent, mirror: bool = False):  # noqa: ANN001, ANN201
    """A printed half-symbol: one flat face in the plane ``Y = y`` (local to ``parent``).

    ``mirror`` maps z -> -z (the back of the falling flap carries the next symbol's bottom
    half upside down, so it reads upright once the flap has turned through 180 deg).
    """
    import render_designs as b

    verts = [(x, y, -z if mirror else z) for x, z in poly]
    face = list(range(len(verts)))
    if mirror:
        face.reverse()
    return b.mesh(name, verts, [tuple(face)], material, parent)


def ring(name: str, x: float, y: float, material, parent=None):  # noqa: ANN001, ANN201
    """A rectangular ring (light guide) around a module window, in the plane ``Y = y``."""
    import render_designs as b

    wi, hi = RING_IN
    wo, ho = wi + 2 * RING_W, hi + 2 * RING_W
    outer = [(-wo / 2, -ho / 2), (wo / 2, -ho / 2), (wo / 2, ho / 2), (-wo / 2, ho / 2)]
    inner = [(-wi / 2, -hi / 2), (wi / 2, -hi / 2), (wi / 2, hi / 2), (-wi / 2, hi / 2)]
    verts = [(x + px, y, pz) for px, pz in outer + inner]
    faces = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return b.mesh(name, verts, faces, material, parent)


def module(x: float, m: dict) -> None:
    """One split-flap module's housing at world X ``x`` (no symbol prints)."""
    import render_designs as b

    side = (BEZEL_W - WIN_W) / 2
    top = (BEZEL_H - WIN_H) / 2
    yc = FRONT_Y + BEZEL_D / 2
    for dx in (-1, 1):
        b.box("Module bezel side", (x + dx * (WIN_W / 2 + side / 2), yc, 0),
              (side, BEZEL_D, BEZEL_H), m["bezel"], bevel=0.008)  # fmt: skip
    for dz in (-1, 1):
        b.box("Module bezel rail", (x, yc, dz * (WIN_H / 2 + top / 2)),
              (WIN_W, BEZEL_D, top), m["bezel"], bevel=0.008)  # fmt: skip
    b.box("Module cavity", (x, -0.105, 0), (WIN_W, 0.01, WIN_H), m["cavity"], bevel=0)
    for dx in (-1, 1):
        b.cyl("Flap hinge pin", (x + dx * (WIN_W / 2 - 0.02), HINGE_Y, 0), 0.028, 0.05,
              m["steel"], axis="X")  # fmt: skip
    b.cyl("Flap spindle", (x, BACK_FLAP_Y + 0.02, 0), 0.012, FLAP_W, m["cavity"], axis="X")
    ring("Unlit light ring", x, FRONT_Y - 0.001, m["ring_off"])
    for k in range(3):  # the flap stack behind the upper flap
        b.box("Stacked flap edge", (x, BACK_FLAP_Y + 0.017 + 0.009 * k, FLAP_H / 2 + GAP / 2),
              (FLAP_W, 0.006, FLAP_H - 0.01 * k), m["flap"], bevel=0)  # fmt: skip


def flap(name: str, x: float, y: float, upper: bool, m: dict, parent=None):  # noqa: ANN001, ANN201
    """A matt black flap card in the plane ``Y = y``."""
    import render_designs as b

    z = (FLAP_H / 2 + GAP / 2) * (1 if upper else -1)
    return b.box(name, (x, y, z), (FLAP_W, FLAP_T, FLAP_H), m["flap"], parent, bevel=0.004)


def materials() -> dict:
    """Scene materials."""
    import render_designs as b
    import stage as st
    import v2_assets as a

    m = st.mats()
    m.update(
        bezel=b.mat("Black powder coat", (34, 35, 38), 0.55),
        case=b.mat("Anodised graphite case", (52, 54, 58), 0.4, 0.6),
        cavity=b.mat("Module cavity", (12, 12, 13), 0.9),
        flap=paint("Matt black flap", (28, 28, 30), 0.6),
        ring_off=b.mat("Smoked light guide", (46, 40, 40), 0.25),
        ring_on=b.mat("Lit red light guide", RING_RED, 0.3, emission=RING_EMISSION),
        brick=b.pbr("Bricks031", (150, 82, 62), 0.22),
        sideboard=b.pbr("Wood062", (96, 62, 34), 0.35),
        brass=b.mat("Brass", (176, 134, 60), 0.3, 0.8),
        book_a=b.mat("Linen book cover", (60, 82, 104), 0.8),
        book_b=b.mat("Cloth book cover", (150, 120, 84), 0.8),
        book_c=b.mat("Paper book cover", (196, 188, 170), 0.8),
        pages=b.mat("Book pages", (232, 226, 210), 0.9),
        clock_face=b.mat("Clock dial", (236, 232, 222), 0.6),
        shade=a.surface("Sconce linen shade", (226, 214, 190), 0.9, 90, 0.05),
    )
    return m


def frame_width(half_w: float) -> float:
    """Width of the view at the display plane for a case ``2 * half_w`` wide."""
    return max(2 * half_w + FRAME_PAD, FRAME_MIN)


def props(m: dict, half_w: float) -> None:
    """Sideboard, wall and context props around a display ``2 * half_w`` wide.

    The wall pieces sit at fixed fractions of the view (``frame_width``) so they stay in
    frame for 3 to 7 modules.
    """
    hv = frame_width(half_w) / 2
    import render_designs as b
    import v2_assets as a

    b.box("Brick wall", (0, 2.6, 4), (60, 0.3, 40), m["brick"], bevel=0)
    b.box("Walnut sideboard top", (0, 0.5, -1.75), (26, 3.8, 0.3), m["sideboard"], bevel=0.03)
    b.box("Sideboard carcass", (0, 0.6, -7.0), (25.4, 3.4, 10.2), m["sideboard"], bevel=0.02)
    for k in range(4):
        x = -9.45 + k * 6.3
        b.box("Sideboard door", (x, -1.13, -5.4), (6.1, 0.06, 6.6), m["sideboard"], bevel=0.02)
        b.cyl("Door knob", (x + (2.6 if k % 2 == 0 else -2.6), -1.25, -3.4), 0.12, 0.2,
              m["brass"], axis="Y")  # fmt: skip
    b.box("Floor", (0, 0, -12.2), (60, 60, 0.2), m["walnut"], bevel=0)
    # Plant left of the display, books and a desk bell to its right.
    a.plant((-(half_w + 1.75), 0.8, -1.6), scale=2.0)
    bx = half_w + 1.85
    for k, (mat, h, w) in enumerate(((m["book_a"], 0.42, 3.0), (m["book_b"], 0.36, 2.8),
                                     (m["book_c"], 0.3, 2.6))):  # fmt: skip
        z = -1.6 + 0.21 + sum((0.42, 0.36, 0.3)[:k])
        bk = b.box("Stacked hardback", (bx, 0.3, z), (w, 2.0, h), mat, bevel=0.02)
        bk.rotation_euler.z = math.radians((-4, 3, -2)[k])
        b.box("Book page block", (bx + 0.02, 0.24, z), (w - 0.12, 1.94, h * 0.8), m["pages"],
              bevel=0.005)  # fmt: skip
    bell = b.root("Brass desk bell", (bx + 0.3, 0.2, -1.6 + 1.08))
    b.cyl("Bell base", (0, 0, 0.05), 0.55, 0.1, m["bezel"], bell)
    b.sphere("Bell dome", (0, 0, 0.12), 0.48, m["brass"], bell, (1, 1, 0.75))
    b.cyl("Bell plunger", (0, 0, 0.55), 0.06, 0.2, m["brass"], bell)
    # Wall clock (stick indices, no numerals) and a sconce above.
    clock = b.root("Wall clock", (-0.55 * hv, 2.35, TARGET_Z + 0.62 * hv))
    clock.scale = (0.8,) * 3
    b.cyl("Clock rim", (0, 0, 0), 1.25, 0.2, m["bezel"], clock, axis="Y")
    b.cyl("Clock dial", (0, -0.11, 0), 1.12, 0.02, m["clock_face"], clock, axis="Y")
    for k in range(12):
        a_ = math.radians(30 * k)
        ob = b.box("Clock index", (0.92 * math.sin(a_), -0.13, 0.92 * math.cos(a_)),
                   (0.05, 0.01, 0.22 if k % 3 == 0 else 0.12), m["bezel"], clock, bevel=0)
        ob.rotation_euler.y = a_
    for ang, ln in ((50, 0.55), (160, 0.8)):
        ob = b.box("Clock hand", (0, -0.15, 0), (0.06, 0.01, ln), m["bezel"], clock, bevel=0)
        ob.rotation_euler.y = math.radians(ang)
        ob.location = (ln / 2 * math.sin(math.radians(ang)), -0.15,
                       ln / 2 * math.cos(math.radians(ang)))  # fmt: skip
    sc = b.root("Wall sconce", (0.62 * hv, 2.3, TARGET_Z + 0.5 * hv))
    b.cyl("Sconce plate", (0, 0, 0), 0.35, 0.08, m["brass"], sc, axis="Y")
    b.tube("Sconce arm", [(0, -0.05, 0), (0, -0.7, 0.2), (0, -0.9, 0.7)], 0.05, m["brass"], sc)
    b.lathe("Sconce shade", [(0.0, 0.5), (0.9, 0.38)], m["shade"], sc, (0, -0.9, 0.55))


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    import bpy
    import render_designs as b

    rng = ctx.rng("o4")
    m = materials()
    syms = [e for e in rec.entities if e.kind == "symbol" and e.id != "new_symbol"]
    new = rec.entity("new_symbol")
    border = rec.entity("border")
    t = int(rec.answer["target_index"])
    n = len(syms)
    xs = [world_x(e.track[0]["x"]) for e in syms]
    half_w = (xs[-1] - xs[0]) / 2 + BEZEL_W / 2 + 0.25
    # Case on feet, standing on the sideboard; modules recessed in its front.
    b.box("Display case back", (0, 0.2, 0), (2 * half_w, 0.6, BEZEL_H + 0.3), m["case"],
          bevel=0.05)  # fmt: skip
    for dz in (-1, 1):
        b.box("Display case rail", (0, -0.12, dz * (BEZEL_H / 2 + 0.1)),
              (2 * half_w, 0.5, 0.2), m["case"], bevel=0.04)  # fmt: skip
    for dx in (-1, 1):
        b.box("Display case end cap", (dx * (half_w - 0.06), -0.12, 0), (0.12, 0.5, BEZEL_H + 0.4),
              m["case"], bevel=0.03)  # fmt: skip
        b.box("Display foot", (dx * (half_w - 0.8), 0.1, -1.36), (0.5, 0.9, 0.48),
              m["bezel"], bevel=0.04)  # fmt: skip
    props(m, half_w)
    entity_objects, identity, anchors = {}, {}, {}
    # Release frame: the first frame after the border's last visible frame.
    release = max(f for f, s in enumerate(border.track) if s.get("visible", True)) + 1
    for i, e in enumerate(syms):
        x = xs[i]
        module(x, m)
        pts = symbol_outline(e)
        mat = paint("Flap print", e.color)
        flap(f"Lower flap {i}", x, BACK_FLAP_Y, False, m)
        low = print_face(f"Print bottom {e.id}", [(x + px, z) for px, z in clip_half(pts, False)],
                         BACK_FLAP_Y - FLAP_T / 2 - PRINT_OFF, mat, None)  # fmt: skip
        if i != t:
            flap(f"Upper flap {i}", x, HINGE_Y, True, m)
            up = print_face(f"Print top {e.id}", [(x + px, z) for px, z in clip_half(pts, True)],
                            HINGE_Y - FLAP_T / 2 - PRINT_OFF, mat, None)  # fmt: skip
            entity_objects[e.id] = [up, low]
            identity[e.id] = [up, low]
        else:
            # Falling flap: pivot on the hinge line; front = old top half, back = new bottom.
            pivot = b.root("Falling flap pivot", (x, HINGE_Y, 0.0))
            flap("Falling flap", 0.0, 0.0, True, m, pivot)
            up = print_face(f"Print top {e.id}", clip_half(pts, True),
                            -FLAP_T / 2 - PRINT_OFF, mat, pivot)  # fmt: skip
            npts = symbol_outline(new)
            nmat = paint("Flap print", new.color)
            new_low = print_face("Print bottom new_symbol", clip_half(npts, False),
                                 FLAP_T / 2 + PRINT_OFF, nmat, pivot, mirror=True)  # fmt: skip
            flap("Next flap", x, BACK_FLAP_Y, True, m)
            new_up = print_face("Print top new_symbol",
                                [(x + px, z) for px, z in clip_half(npts, True)],
                                BACK_FLAP_Y - FLAP_T / 2 - PRINT_OFF, nmat, None)  # fmt: skip
            pivot.rotation_mode = "XYZ"
            for f in range(rec.frames):
                u = min(max((f - release) / FALL_FRAMES, 0.0), 1.0)
                pivot.rotation_euler.x = math.pi * u * u
                pivot.keyframe_insert("rotation_euler", index=0, frame=f + 1)
            entity_objects[e.id] = [up, low]
            identity[e.id] = [up, low]
            # Render cull of fully covered prints: once the flap has landed the old symbol
            # lies under it (probe o4-probe1: a 2 px sliver of the old bottom half showed in
            # the hinge gap and failed the identity check); before the release the new one
            # lies behind the upper flap. Physically hidden either way.
            land = release + FALL_FRAMES
            for ob, on in ((up, lambda f: f < land), (low, lambda f: f < land),
                           (new_up, lambda f: f >= release), (new_low, lambda f: f >= release)):
                for f in range(rec.frames):
                    ob.hide_render = not on(f)
                    ob.keyframe_insert("hide_render", frame=f + 1)
            entity_objects["new_symbol"] = [new_up, new_low]
            identity["new_symbol"] = [new_up, new_low]
            lit = ring("Lit light ring", x, FRONT_Y - 0.004, m["ring_on"])
            for f, s in enumerate(border.track):
                lit.hide_render = not s.get("visible", True)
                lit.keyframe_insert("hide_render", frame=f + 1)
            entity_objects["border"] = [lit]
            ring_top = (x, FRONT_Y - 0.004, RING_IN[1] / 2 + RING_W / 2)
            anchors["border"] = lambda f, p=ring_top: p
        anchors[e.id] = lambda f, p=(x, HINGE_Y - 0.02, 0.0): p
    anchors["new_symbol"] = lambda f, p=(xs[t], HINGE_Y - 0.02, 0.0): p
    for ob in bpy.data.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for k in fc.keyframe_points:
                    k.interpolation = "CONSTANT"
    # Light and camera.
    b.studio("art_studio_2k.hdr", jitter(rng, 0.4, 0.1))
    for name in ("Large window", "Soft fill"):
        light = bpy.data.objects.get(name)
        if light is not None:
            bpy.data.objects.remove(light, do_unlink=True)
    b.area("Display softbox", (1.5, -10.0, 3.0), jitter(rng, 2400.0, 0.08), 12.0, (0, 0, 0),
           (1.0, 0.97, 0.92))  # fmt: skip
    c = CAMERA
    d = frame_width(half_w) / 2 / (18.0 / c["lens"])
    el, az = math.radians(c["elevation"]), math.radians(c["azimuth"])
    target = (0.0, 0.0, TARGET_Z)
    loc = (
        target[0] + d * math.sin(az) * math.cos(el),
        target[1] - d * math.cos(az) * math.cos(el),
        target[2] + d * math.sin(el),
    )
    cam = b.camera(loc, target, c["lens"])
    cam.data.clip_end = 300
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = EXPOSURE_EV

    def key(f: int) -> str:
        u = min(max((f - release) / FALL_FRAMES, 0.0), 1.0)
        return repr((round(u, 4), border.track[f].get("visible", True)))

    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            # The replaced symbol is gone on the identity (last) frame; declaring it let the
            # identity relabel control pick it and test nothing (o4-probe2, 3 clips).
            "identity_entities": [e.id for i, e in enumerate(syms) if i != t] + ["new_symbol"],
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "release_frame": release,
            "fall_frames": FALL_FRAMES,
            "modules": n,
        },
        state_key=key,
        identity_objects=identity,
    )
