"""G-195 training design (new, no bench samples): tile offcuts under a layout laser.

**Task.** 3-5 axis-aligned rectangles (80-220 px a side, 12 vivid colours); a red circle
grows from the centre of the one whose long side is nearest twice its short side, frames
7-35, and stays (``adapters/g195.py``). Nothing moves.

**Three candidate concepts** (plan 6.3, step 2; Appendix B seed "bricks or timber offcuts",
setting S10 renovation materials staging):

1. *Glazed ceramic tile offcuts on a bathroom floor being retiled* (chosen). A tiler cuts
   wall and floor tiles to fit, so offcuts of any width and height pile up; picking the
   one closest to a 2:1 strip for a gap is a real tiling question. Glazes come in every
   colour, so each offcut keeps the source rectangle's colour as its glaze; cut edges show
   the unglazed biscuit. The circle is drawn by the red line of a tripod layout laser (the
   projectors that draw plans on site floors), growing from the chosen offcut's centre
   exactly as the source circle does. Offcuts lie flat and still on the protected floor;
   the circle needs no mover; a projected line may cross a neighbouring offcut (1,856 of
   10,000 clips) where a physical ring could not.
2. *Timber or plywood offcuts on a renovation staging floor* (the seed). Rejected: raw
   timber cannot carry the 12 identity colours, and painted flat boards are the kit of the
   Out-of-Domain G-223 design (painted boards on a workshop bench); grain also suggests a
   "length" direction the task does not have.
3. *Bricks or fired pavers* (the seed). Rejected: bricks and pavers come in a few fixed
   formats (215 x 102.5, 200 x 100 mm), so footprints such as 136 x 180 or 123 x 149 px are
   not real bricks, and their pigments are earthy, not pink, turquoise or violet.

Chosen: 1. **Separation check** against the 50 Out-of-Domain cards (``cards.json``): the near
twin G-168 (picture frames with glazing on a workshop bench, expanding red ring), G-223
(painted boards on a workshop bench), G-160 / G-135 (cartons on a warehouse floor), O-46
(shaped cakes), G-250 (acrylic templates), G-147 / G-219 (kitchen counter). No
Out-of-Domain card uses ceramic tiles, a bathroom or a layout laser.

**Scene.** A bathroom being retiled: cement screed covered with brown protection board
(seams outside the view), the lowest courses of white wall tiles at the back; the offcuts lie on the
board where the source rectangles are. Context props are placed per clip by a small layout
solver in the visible free floor round the task envelope: a lidded bucket of tile adhesive
with a notched trowel on it, tile nippers, a few tile spacers, a tape measure, a round
floor drain. No flat rectangular props (a sponge or a level would read as one more
rectangle). One softbox centred over the offcuts, Standard view at ``EXPOSURE_EV``.

**Camera.** Near top-down (``CAM_ELEV`` = 74 deg): an oblique view foreshortens depth by
sin(elevation), and the answer is a ratio of width to depth (at 65 deg the nearest-2:1
rectangle would change on 64 of 10,000 clips by plan arithmetic alone, at 70 deg on none).
The design measures every offcut's projected top face in the fitted camera and refuses the
clip if the apparent nearest-2:1 offcut is not the record's answer or the apparent margin
to the runner-up falls under ``MIN_APPARENT_MARGIN`` (plan arithmetic at 74 deg: no clip of
10,000 changes answer and the smallest margin is 0.195, so no refusal is expected; the
8 probe clips measured 0.28-0.75). The framing is fixed (``FRAME_BOX``: the canvas plus
the farthest circle of all 10,000 clips), so the wall's first tile courses always close the
top of the picture and the bath panel its left side.

**Mapping.** 1 source px = ``S`` world units (1 mm; 10 cm per unit); canvas x right = world
+x, canvas y down = world -y. Each rectangle is an offcut of the record's exact width and
depth (10 mm thick, terracotta biscuit body, near-mirror hand-dipped glaze in the record
colour with uneven tone; factory edges cushioned, one or two seeded cut edges showing a
thin strip of bare biscuit where the cutter chipped the glaze). The circle is a draped
emissive band with the record's outer radius ``R * scale`` and stroke on every frame
(one mesh per growth state, switched per frame), visible from frame 7 (frame 6 is a
single source pixel); the first frame has no mark.

Entities: ``rect_i`` -> offcut i (glaze + body); ``ring`` -> the laser band. Anchors (from
the record): each offcut's top-face centre; the near crest of the full circle.
"""

from __future__ import annotations

import math

from think_gen.blender_train.record import TaskRecord

FAMILY = "G-195"
VERSION = "g195-v2"  # v1 = g195-probe2; v2 = glossy mottled glaze, terracotta body (unrendered)
# Timing copied from ``adapters/g195.py`` (Blender's Python lacks pyarrow);
# ``tests/blender_train/test_g195.py`` asserts the two agree.
RING_START, RING_FULL = 6, 35
RING_VISIBLE = RING_START + 1
S = 0.01  # world units (10 cm) per source px: 1 mm
EXPOSURE_EV = -1.0
TILE_T = 0.10  # 10 mm offcut
GLAZE_T = 0.012
CHIP = 0.015  # exposed biscuit strip along a cut edge (glaze chipped back by the cutter)
LASER_RGB = (255, 22, 12)
LASER_EMISSION = 6.0
LASER_LIFT = 0.004
RING_SAMPLES = 180
CAM_ELEV = 74.0
CAM_LENS = 50.0
FRAME_MARGIN = 0.07
MIN_APPARENT_MARGIN = 0.1
# Canvas plus the farthest circle over all 10,000 clips (-54 .. 1079 px), world x0, x1, y0, y1.
FRAME_BOX = (-5.72, 5.72, -5.72, 5.72)
PROMPT_RULES = [
    (
        "The scene shows several rectangles with different widths and heights.",
        "The floor holds several rectangular tile offcuts with different widths and depths.",
    ),
    (
        "A rectangle matches a 2:1 aspect ratio if its longer side is about twice its "
        "shorter side, regardless of orientation.",
        "An offcut matches a 2:1 aspect ratio if its longer side is about twice its shorter "
        "side, regardless of orientation.",
    ),
    (
        "First compare all rectangles and determine which single rectangle is closest to a "
        "2:1 aspect ratio, then draw one red circle around that rectangle.",
        "First compare all offcuts and determine which single offcut is closest to a 2:1 "
        "aspect ratio, then draw one red laser circle around that offcut.",
    ),
    ("Do not circle any other rectangles.", "Do not circle any other offcuts."),
]


def ring_scale(f: int) -> float:
    """Radius share of the ring on frame ``f`` (adapter copy)."""
    return min(1.0, max(0.0, (f - RING_START) / (RING_FULL - RING_START)))


def xy(x: float, y: float) -> tuple[float, float]:
    """Source canvas px -> world xy (canvas up = world +y, away from the camera)."""
    return (x - 512.0) * S, (512.0 - y) * S


def ratio_error(w: float, h: float) -> float:
    """``|long/short - 2|`` (adapter copy)."""
    return abs(max(w, h) / min(w, h) - 2.0)


def apparent_answer(quads: list[list[tuple[float, float]]]) -> tuple[int, float, list[float]]:
    """Nearest-2:1 index, margin to the runner-up and errors of projected top faces.

    Each quad is the four projected corners (x0y0, x1y0, x1y1, x0y1) of a top face; its
    apparent width and depth are the means of its opposite edges.
    """
    errs = []
    for q in quads:

        def d(a: tuple[float, float], b_: tuple[float, float]) -> float:
            return math.hypot(a[0] - b_[0], a[1] - b_[1])

        w = (d(q[0], q[1]) + d(q[3], q[2])) / 2
        h = (d(q[0], q[3]) + d(q[1], q[2])) / 2
        errs.append(ratio_error(w, h))
    order = sorted(range(len(errs)), key=errs.__getitem__)
    margin = errs[order[1]] - errs[order[0]] if len(errs) > 1 else float("inf")
    return order[0], margin, errs


def glaze_material(b, name: str, rgb: tuple, seed: float):  # noqa: ANN001, ANN201
    """Glossy ceramic glaze in the record colour: a near-mirror finish (the room reflects in
    it), the uneven tone of a hand-dipped glaze (value 0.84-1.04 of the colour in broad and
    fine patches, hue unchanged) and a faint orange-peel ripple."""
    m = b.mat(name, rgb, 0.07)
    n, links = m.node_tree.nodes, m.node_tree.links
    bs = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord")
    tone = None
    for scale, w in ((3.0, 0.6), (14.0, 0.4)):
        noise = n.new("ShaderNodeTexNoise")
        noise.noise_dimensions = "4D"  # before "W": the socket exists only in 4D
        noise.inputs["Scale"].default_value = scale
        noise.inputs["Detail"].default_value = 3.0
        noise.inputs["W"].default_value = seed
        links.new(tc.outputs["Object"], noise.inputs["Vector"])
        part = n.new("ShaderNodeMath")
        part.operation = "MULTIPLY"
        part.inputs[1].default_value = w
        links.new(noise.outputs["Fac"], part.inputs[0])
        if tone is None:
            tone = part
        else:
            add = n.new("ShaderNodeMath")
            add.operation = "ADD"
            links.new(tone.outputs[0], add.inputs[0])
            links.new(part.outputs[0], add.inputs[1])
            tone = add
    ramp = n.new("ShaderNodeMapRange")
    ramp.inputs["From Min"].default_value = 0.3
    ramp.inputs["From Max"].default_value = 0.7
    ramp.inputs["To Min"].default_value = 0.84
    ramp.inputs["To Max"].default_value = 1.04
    links.new(tone.outputs[0], ramp.inputs["Value"])
    mix = n.new("ShaderNodeVectorMath")
    mix.operation = "SCALE"
    mix.inputs[0].default_value = b.rgba(rgb)[:3]
    links.new(ramp.outputs["Result"], mix.inputs[3])
    links.new(mix.outputs["Vector"], bs.inputs["Base Color"])
    bs.inputs["Coat Weight"].default_value = 0.6
    bs.inputs["Coat Roughness"].default_value = 0.04
    ripple = n.new("ShaderNodeTexNoise")
    ripple.inputs["Scale"].default_value = 140.0
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.05
    links.new(tc.outputs["Object"], ripple.inputs["Vector"])
    links.new(ripple.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


Band = list[tuple[tuple[float, float], tuple[float, float]]]


def band_points(cx: float, cy: float, r: float, w: float, n: int = RING_SAMPLES) -> Band:
    """(outer, inner) points of a PIL circle outline band of outer radius r, stroke w."""
    ri = max(r - w, 0.0)
    out = []
    for k in range(n):
        t = 2 * math.pi * k / n
        c, s_ = math.cos(t), math.sin(t)
        out.append(((cx + r * c, cy + r * s_), (cx + ri * c, cy + ri * s_)))
    return out


def build(rec: TaskRecord, ctx):  # noqa: ANN001, ANN201, C901 - Blender types
    """Build the scene for one record."""
    import bpy
    import kits as K
    import render_any as ra
    import render_designs as b
    import stage as st
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    from think_gen.blender_train.blender.common import Built, phrase_map

    rng = ctx.rng("props")
    trng = ctx.rng("tiles")
    m = st.mats()
    rects = [e for e in rec.entities if e.kind == "rectangle"]
    ring = rec.entity("ring")
    target_id = ring.attrs["target"]
    z0 = 0.0  # protection board top

    # ---------------------------------------------------------------- room
    screed = b.pbr("Concrete034", (150, 150, 143), 1.0)
    b.box("Cement screed", (0, 0, -0.26), (60, 60, 0.5), screed, bevel=0)  # below the board
    board = b.mat("Floor protection board", (150, 116, 78), 0.9, noise=0.25)
    tape = b.mat("Board seam tape", (196, 190, 170), 0.5)
    for x in (-17.0, 0.0, 17.0):  # 1.7 m wide sheets: the seams fall outside the view
        b.box("Protection board sheet", (x, 0.0, z0 - 0.004), (16.96, 30.0, 0.008), board,
              bevel=0)  # fmt: skip
    for x in (-8.5, 8.5):
        b.box("Seam tape", (x, 0.0, z0 + 0.0005), (0.5, 30.0, 0.001), tape, bevel=0)
    wall_y = FRAME_BOX[3] + 0.35  # just beyond the farthest circle, at the top of the frame
    cem = b.mat("Cement backer board", (176, 176, 168), 0.85, noise=0.2)
    b.box("Back wall", (0, wall_y + 0.15, 10), (60, 0.3, 20), cem, bevel=0)
    white = b.mat("White wall tile glaze", (236, 236, 230), 0.2)
    grout = b.mat("Grout grey", (150, 150, 146), 0.8)
    b.box("Grout bed", (0, wall_y - 0.02, 1.2), (60, 0.04, 2.4), grout, bevel=0)
    b.box("Skirting trim", (0, wall_y - 0.1, 0.06), (60, 0.04, 0.12), b.mat("Trim aluminium",
          (190, 192, 194), 0.3, 0.8), bevel=0.005)  # fmt: skip
    # Bath panel along the left, beyond the farthest circle.
    tub = b.mat("Acrylic bath white", (240, 240, 236), 0.25)
    b.box("Bath panel", (FRAME_BOX[0] - 0.45 - 4.0, 2.0, 2.8), (8.0, 17.0, 5.6), tub, bevel=0.08)
    b.box("Bath rim", (FRAME_BOX[0] - 0.45 - 4.0, 2.0, 5.65), (8.4, 17.4, 0.12), tub, bevel=0.05)
    for row in range(3):
        for col in range(-8, 9):
            b.box("Wall tile", (col * 1.52 + (0.76 if row % 2 else 0), wall_y - 0.06,
                  0.4 + row * 0.77), (1.48, 0.06, 0.73), white, bevel=0.01)  # fmt: skip

    # ---------------------------------------------------------------- offcuts
    bisque = b.mat("Tile biscuit terracotta", (178, 106, 72), 0.85, noise=0.3)
    tiles, tops = {}, {}
    footprints = []
    for e in rects:
        s0 = e.track[0]
        cx, cy = xy(s0["x"], s0["y"])
        w, d = e.geom.params["w"] * S, e.geom.params["h"] * S
        root = b.root(f"Tile offcut {e.id}", (cx, cy, z0))
        b.box(f"{e.id} biscuit body", (0, 0, (TILE_T - GLAZE_T) / 2), (w, d, TILE_T - GLAZE_T),
              bisque, root, bevel=0.004)  # fmt: skip
        # Cut edges (seeded, 1-2 sides) run the glaze to the edge; factory edges are cushioned
        # and glazed down, so the glaze is inset there and keeps a soft bevel.
        cut = trng.sample(["x0", "x1", "y0", "y1"], trng.choice((1, 2)))
        ins = 0.004
        gx0 = -w / 2 + (CHIP if "x0" in cut else ins)
        gx1 = w / 2 - (CHIP if "x1" in cut else ins)
        gy0 = -d / 2 + (CHIP if "y0" in cut else ins)
        gy1 = d / 2 - (CHIP if "y1" in cut else ins)
        glaze = glaze_material(b, f"Glaze {e.id} {tuple(e.color)}", tuple(e.color),
                               trng.uniform(0, 100))  # fmt: skip
        b.box(f"{e.id} glaze", ((gx0 + gx1) / 2, (gy0 + gy1) / 2, TILE_T - GLAZE_T / 2),
              (gx1 - gx0, gy1 - gy0, GLAZE_T), glaze, root, bevel=0.01)  # fmt: skip
        tiles[e.id] = root
        tops[e.id] = (cx, cy, z0 + TILE_T)
        footprints.append((cx - w / 2, cx + w / 2, cy - d / 2, cy + d / 2))

    def surface(x: float, y: float) -> float:
        for x0, x1, y0, y1 in footprints:
            if x0 <= x <= x1 and y0 <= y <= y1:
                return TILE_T
        return 0.0

    # ---------------------------------------------------------------- laser circle
    laser_mat = b.mat("Layout laser red", LASER_RGB, 0.5, emission=LASER_EMISSION)
    s_full = ring.track[RING_FULL]
    rcx, rcy = xy(s_full["x"], s_full["y"])
    big_r = ring.geom.params["r"] * S
    w_band = ring.geom.params["width"] * S
    bands = []
    for f in range(RING_VISIBLE, RING_FULL + 1):
        r = big_r * ring_scale(f)
        verts, faces, zs = [], [], []
        pts = band_points(rcx, rcy, r, w_band)
        for (ox, oy), (ix, iy) in pts:
            zo, zi = surface(ox, oy), surface(ix, iy)
            verts += [(ox, oy, z0 + zo + LASER_LIFT), (ix, iy, z0 + zi + LASER_LIFT)]
            zs.append((zo, zi))
        n = len(pts)
        for k in range(n):
            j = (k + 1) % n
            hs = [*zs[k], *zs[j]]
            if max(hs) - min(hs) > 0.01:  # an offcut edge: the light lies on top or below
                continue
            faces.append((2 * k, 2 * j, 2 * j + 1, 2 * k + 1))
        ob = b.mesh(f"Laser circle f{f}", verts, faces, laser_mat)
        ra.set_visible(ob, False, 1)
        ra.set_visible(ob, True, f + 1)
        if f < RING_FULL:
            ra.set_visible(ob, False, f + 2)
        bands.append(ob)
    for ob in bpy.context.scene.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT"

    # ---------------------------------------------------------------- framing
    # Fixed framing: every clip frames the canvas plus the farthest circle of all 10,000
    # clips (``FRAME_BOX``), so the room composes the same way and offcuts keep one scale.
    pts = [Vector((x, y, z0)) for x in FRAME_BOX[:2] for y in FRAME_BOX[2:]]
    for x0, x1, y0, y1 in footprints:
        for x in (x0, x1):
            for y in (y0, y1):
                pts += [Vector((x, y, z0)), Vector((x, y, z0 + TILE_T))]
    for k in range(36):
        t = 2 * math.pi * k / 36
        pts.append(Vector((rcx + big_r * math.cos(t), rcy + big_r * math.sin(t), z0)))
    ex0, ex1 = min(v.x for v in pts), max(v.x for v in pts)
    ey0, ey1 = min(v.y for v in pts), max(v.y for v in pts)
    centre = ((ex0 + ex1) / 2, (ey0 + ey1) / 2)

    world = bpy.data.worlds.new("Bathroom environment")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.44, 0.44, 0.43, 1)
    bg.inputs["Strength"].default_value = 0.3 * (1 + rng.uniform(-0.08, 0.08))
    hdri = b.ASSETS / "hdri" / "art_studio_2k.hdr"
    if hdri.exists():
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri), check_existing=True)
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    b.area("Overhead softbox", (centre[0], centre[1], 16.0), 2600 * (1 + rng.uniform(-0.06, 0.06)),
           12.0, (centre[0], centre[1], 0), (1, 0.98, 0.95))  # fmt: skip
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV

    target = Vector((centre[0], centre[1], z0))
    el = math.radians(CAM_ELEV)
    direction = Vector((0.0, -math.cos(el), math.sin(el)))
    cam = b.camera(tuple(target + direction * 20), tuple(target), CAM_LENS)
    cam.data.sensor_width = 36
    cam.data.clip_end = 400
    scene = bpy.context.scene

    def fits(dist: float) -> bool:
        cam.location = target + direction * dist
        bpy.context.view_layer.update()
        for v in pts:
            q = world_to_camera_view(scene, cam, v)
            if not (FRAME_MARGIN <= q.x <= 1 - FRAME_MARGIN and FRAME_MARGIN <= q.y <=
                    1 - FRAME_MARGIN and q.z > 0):  # fmt: skip
                return False
        return True

    lo, hi = 2.0, 120.0
    assert fits(hi), "task envelope does not fit the frame"
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if fits(mid) else (mid, hi)
    fits(hi)
    bpy.context.view_layer.update()

    # Aspect ratios as the camera sees them must keep the record's answer.
    quads = []
    for x0, x1, y0, y1 in footprints:
        q = []
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            v = world_to_camera_view(scene, cam, Vector((x, y, z0 + TILE_T)))
            q.append((v.x * ctx.size, v.y * ctx.size))
        quads.append(q)
    seen, margin, errs = apparent_answer(quads)
    want = [e.id for e in rects].index(target_id)
    if seen != want or margin < MIN_APPARENT_MARGIN:
        raise ValueError(
            f"apparent nearest-2:1 offcut {seen} (margin {margin:.3f}) != record {want}"
        )

    # ---------------------------------------------------------------- context props
    keepout = list(footprints) + [(rcx - big_r, rcx + big_r, rcy - big_r, rcy + big_r)]
    placed = place_props(b, K, m, rng, keepout, z0, scene, cam)

    # ---------------------------------------------------------------- anchors
    anchors = {}
    for eid, (cx, cy, z) in tops.items():
        anchors[eid] = (lambda q: lambda f: q)((cx, cy, z))
    ax, ay = rcx, rcy - (big_r - w_band / 2)
    ring_pt = (ax, ay, z0 + surface(ax, ay) + LASER_LIFT)
    anchors["ring"] = lambda f: ring_pt

    def key(f: int) -> str:
        if f < RING_VISIBLE:
            return "off"
        return "r%02d" % min(f, RING_FULL)

    return Built(
        camera=cam,
        entity_objects={**{eid: [r] for eid, r in tiles.items()}, "ring": bands},
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            "identity_entities": [],
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "scale_world_per_px": S,
            "camera_elevation_deg": CAM_ELEV,
            "camera_distance": round(hi, 3),
            "target": target_id,
            "apparent_ratio_error": [round(v, 4) for v in errs],
            "apparent_margin": round(margin, 4),
            "props": placed,
        },
        state_key=key,
    )


def place_props(b, K, m, rng, keepout, z0, scene, cam):  # noqa: ANN001, ANN201, C901
    """Context props on the floor, inside the camera view and clear of every task object.

    Candidate spots on a grid are kept when the prop's footprint and top project inside the
    frame and stay out of every keep-out box (offcut footprints and the full circle) by a
    pad that keeps the prop's height from hiding anything behind it; each prop takes a free
    spot near the work (a preferred gap, seeded tie-break). Returns the props placed.
    """
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    taken: list[tuple[float, float, float, float]] = []

    def spot(hw: float, hd: float, h: float) -> tuple[float, float] | None:
        pad = 0.25 + h / math.tan(math.radians(CAM_ELEV))
        best = None
        for i in range(-40, 41):
            for j in range(-40, 41):
                x, y = i * 0.25, j * 0.25
                box = (x - hw, x + hw, y - hd, y + hd)
                gap = min(max(k[0] - box[1], box[0] - k[1], k[2] - box[3], box[2] - k[3])
                          for k in keepout)  # fmt: skip
                if gap < pad or not (FRAME_BOX[0] - 1.5 < x < FRAME_BOX[1] + 1.5
                                     and y < FRAME_BOX[3]):  # fmt: skip
                    continue
                if any(not (box[1] < t[0] or box[0] > t[1] or box[3] < t[2] or box[2] > t[3])
                       for t in taken):  # fmt: skip
                    continue
                ok = True
                for cx in (box[0], box[1]):
                    for cy in (box[2], box[3]):
                        for cz in (z0, z0 + h):
                            q = world_to_camera_view(scene, cam, Vector((cx, cy, cz)))
                            if not (0.03 < q.x < 0.97 and 0.03 < q.y < 0.97):
                                ok = False
                if not ok:
                    continue
                score = -abs(gap - pad - 0.5) + rng.uniform(0, 0.4)
                if best is None or score > best[0]:
                    best = (score, x, y)
        if best is None:
            return None
        _, x, y = best
        taken.append((x - hw - 0.15, x + hw + 0.15, y - hd - 0.15, y + hd + 0.15))
        return x, y

    placed = []
    s = spot(1.6, 1.6, 2.6)
    if s:
        bucket = b.root("Adhesive bucket", (*s, z0))
        pail = b.mat("Bucket white plastic", (224, 224, 218), 0.5)
        b.lathe("Lidded bucket", [(0.0, 1.3), (0.05, 1.35), (2.4, 1.55), (2.5, 1.6)], pail,
                bucket)  # fmt: skip
        b.torus("Lid rim", (0, 0, 2.5), 1.6, 0.05, pail, bucket)
        b.cyl("Adhesive smear", (0.5, 0.4, 2.505), 0.35, 0.01, b.mat("Tile adhesive grey",
              (184, 184, 178), 0.9, noise=0.5), bucket)  # fmt: skip
        trowel = b.root("Notched trowel", (0.3, -0.2, 2.56), bucket)
        trowel.rotation_euler.z = math.radians(rng.uniform(-30, 30))
        b.box("Trowel blade", (0, 0, 0), (2.8, 1.2, 0.02), m["steel"], trowel, bevel=0.005)
        for k in range(9):
            b.box("Trowel notch", (-1.2 + k * 0.3, -0.62, 0), (0.12, 0.06, 0.021),
                  b.mat("Notch shadow", (30, 30, 30), 0.6), trowel, bevel=0)  # fmt: skip
        b.box("Trowel tang", (0, 0, 0.25), (0.15, 0.15, 0.5), m["steel"], trowel, bevel=0.01)
        b.cyl("Trowel handle", (0, 0, 0.6), 0.22, 1.2, b.mat("Trowel handle blue",
              (40, 80, 160), 0.5), trowel, axis="X")  # fmt: skip
        placed.append("adhesive bucket with notched trowel")
    s = spot(0.9, 0.5, 0.3)
    if s:
        nip = b.root("Tile nippers", (*s, z0))
        nip.rotation_euler.z = math.radians(rng.uniform(0, 360))
        red = b.mat("Nipper grip red", (180, 36, 30), 0.6)
        b.box("Nipper jaw", (0.75, 0, 0.12), (0.4, 0.3, 0.18), m["iron"], nip, bevel=0.04)
        b.cyl("Nipper pivot", (0.5, 0, 0.12), 0.1, 0.22, m["steel"], nip)
        for side in (-1, 1):
            h = b.cyl("Nipper handle", (-0.15, side * 0.18, 0.1), 0.07, 1.2, red, nip, axis="X")
            h.rotation_euler.z = math.radians(side * 10)
        placed.append("tile nippers")
    s = spot(0.45, 0.45, 0.05)
    if s:
        dish = b.root("Spacer heap", (*s, z0))
        sp = b.mat("Tile spacer white", (236, 236, 236), 0.5)
        for k in range(12):
            a_ = rng.uniform(0, 2 * math.pi)
            r_ = rng.uniform(0, 0.3)
            c = b.root("Spacer", (r_ * math.cos(a_), r_ * math.sin(a_), 0.016 + 0.03 * (k % 2)),
                       dish)  # fmt: skip
            c.rotation_euler.z = rng.uniform(0, math.pi)
            b.box("Spacer arm", (0, 0, 0), (0.18, 0.03, 0.03), sp, c, bevel=0)
            b.box("Spacer arm", (0, 0, 0), (0.03, 0.18, 0.03), sp, c, bevel=0)
        placed.append("tile spacers")
    s = spot(0.4, 0.4, 0.3)
    if s:
        tm = b.root("Tape measure", (*s, z0))
        tm.rotation_euler.z = math.radians(rng.uniform(0, 360))
        b.cyl("Tape case", (0, 0, 0.15), 0.32, 0.3, b.mat("Tape case yellow", (226, 182, 30),
              0.5), tm, vertices=40)  # fmt: skip
        b.cyl("Tape hub", (0, 0, 0.31), 0.12, 0.02, m["black"], tm)
        b.box("Tape hook", (0.34, 0, 0.05), (0.06, 0.12, 0.1), m["brass"], tm, bevel=0.005)
        placed.append("tape measure")
    s = spot(0.45, 0.45, 0.1)
    if s:
        dr = b.root("Floor drain", (*s, z0))
        b.cyl("Drain flange", (0, 0, 0.02), 0.42, 0.04, m["steel"], dr, vertices=48)
        K.annulus("Drain grate ring", 0.2, 0.36, 0.04, 0.05, m["steel"], dr, n=48)
        for k in range(8):
            a_ = math.pi * k / 8
            b.box("Grate bar", (0, 0, 0.045), (0.4, 0.03, 0.01), m["steel"], dr,
                  bevel=0).rotation_euler.z = a_  # fmt: skip
        placed.append("floor drain")
    return placed
