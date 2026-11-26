"""G-198 training design (new, no bench samples): cut steel plates under a layout laser.

**Task.** 4-10 triangles (1-3 of them right-angled, the rest acute, obtuse or thin wedges)
lie scattered on a white canvas; a red circle fades in round every right triangle (frames
11-39, all at once) and stays.

**Three candidate concepts** (plan 6.3, step 2):

1. *Set squares on a drafting table* (the Appendix B seed). Rejected: a set square is a
   right triangle by definition (45/45/90 or 30/60/90), so the object class itself would
   give the answer away, and the 50-90 % of triangles that are not right-angled (acute,
   obtuse, wedges up to 100:1) are not drawing instruments at all; tinted acrylic drafting
   templates are also the Out-of-Domain G-250 kit (``acrylic_templates``).
2. *Plasma-cut steel plates on a fabrication shop's layout table, checked under a layout
   laser* (chosen). Gusset plates, brackets and offcut wedges are cut to any triangle, so
   every source shape (including 245 clips' thin wedges) is a real part; they lie flat on
   the steel table and nothing moves. The circles are red rings drawn by a laser
   projector on a stand at the back of the table (fabrication shops use laser projectors
   to mark parts on a table); the projector is in the frame and dark at frame 0, and its
   rings brighten together over frames 11-39 as the source circles fade in. Physically
   sound: plates cannot move or deform, and a laser can draw any circle on the table.
3. *Tiles or glass pieces at a mosaic / stained-glass bench*. Rejected: those settings are
   the training designs of G-37/G-38 (S22 mosaic) and G-132 (S20 stained glass), glass and
   glaze shift the hue, and a 1-3 mm sliver of glass or tile does not survive cutting.

**Separation check** against the 50 Out-of-Domain cards (``cards.json``): the triangle and
angle near twins G-218 (cheesecake slice on a plate, ``bakery_bench``), G-250 (acrylic
templates), G-206/G-212 (signs), G-167 (ventilation baffle, ``blocks``), G-248 (iced
biscuits) and G-136 (gobos / LEGO): none uses steel plates, a fabrication table, a layout
laser or a metal shop.

**Scene.** A fabrication shop: a heavy steel layout table (matte ground top, thick edge,
legs) under one softbox; the plates in the record's colours (shop
primer / powder coat, every plate in its own paint); behind the table a corrugated steel
wall, a bar-stock rack and a green welding screen. Context props on the back of the table,
outside the plates and rings: an angle grinder with its cord, an F-clamp, a tape measure and
a carton of welding rods; the laser projector on its stand at the back right. Standard view
at ``EXPOSURE_EV``; the camera is an oblique perspective (``CAM_ELEV``) fitted per clip to
the plates, the rings and the projector head, so the table's back and the shop wall show
above the plates.

**Mapping.** 1 source px = ``S`` world units (1 mm at 1 unit = 10 cm); canvas x -> world x,
canvas y down -> world -y (away from the camera is up the canvas). Each plate's outline is
the record's triangle exactly, ``PLATE_T`` thick, with a dark plasma-cut edge, a
``TINT_PX`` heat-tinted border on the top face (the source's black outline; a wedge
narrower than twice that reads all dark, as the source draws it black) and, where the
inradius allows, a drilled bolt hole at the incentre (``HOLE_*``; placed by size alone,
never by the answer). Construction features: plate thickness with a cut edge, heat-tint
border, painted face with an orange-peel texture, bolt hole. Ring k is a band of laser
light ``RING_W`` px wide at the source circle's centre and outer radius, draped on the table
and on the plate top where it crosses its own plate's far corner, opacity keyed per frame
from the record (``alpha``), hidden before frame 11.

**Size floor.** A plate whose projected span is under ``MIN_SPAN_PX`` at 512^2 (a 15-40 px
source triangle, 60 of 10,000 clips under 40 px) is scaled up about its centroid as a
similar triangle (angles, and therefore the answer, unchanged) to that span, if it then
stays ``CLEAR_PX`` clear of every other plate and every ring; otherwise the clip is refused.
A grown right plate's circle is redrawn by the source rule (same centre, through the
farthest vertex) and must clear every other plate. The scale is recorded in the audit. Over
all 10,000 clips (``scripts/blender_train/g198_size_floor.py``, nominal camera) this grows a
plate in about a quarter of the clips (median factor ~1.15) and refuses the few where a
plate needs more than ``MAX_GROW`` or would touch a neighbour.

**Probe history.** g198-probe1 (v1) 8/8, but the Metal007 scan read as a brass table with a
softbox glare patch over the plates and the shop wall rendered black; v2 uses a matte ground
steel top, a higher, larger softbox, lighter cladding and a lower bar-stock rack.

**Refusals.** Adapter flags ``zero_area`` (5) and ``overlap`` (5) are refused (raise), see
``adapters/g198.py``. Entities: ``tri_i`` -> plate i (identity part: none - colour carries no
task information and the prompt names none); ``circle_k`` -> laser ring k. Anchors: a point on
each plate's top face between incentre and farthest vertex (never in the bolt hole), a point
on each ring's band away from its plate, from the record geometry.
"""

from __future__ import annotations

import math

from think_gen.blender_train.record import TaskRecord

FAMILY = "G-198"
VERSION = "g198-v3"
# Copied from ``adapters/g198.py`` (the adapter package imports pyarrow, which Blender's
# Python lacks); ``tests/blender_train/test_g198.py`` asserts the copies agree.
FADE_START, FADE_FRAMES = 10, 29
RING_W = 5.0
S = 0.01  # world units per source px
PLATE_T = 0.05  # 5 mm plate
TINT_PX = 1.6  # heat-tinted border on the top face (px = mm)
HOLE_MIN_INRADIUS = 16.0  # px: plates at least this round get a bolt hole
HOLE_SHARE, HOLE_MAX = 0.3, 8.0  # hole radius: share of the inradius, capped (px)
TABLE_Z = 0.0
DRAPE = 0.0012
LASER_RGB = (255, 24, 12)
LASER_EMISSION = 8.0
EXPOSURE_EV = -1.0
CAM_ELEV, CAM_LENS = 54.0, 50.0
FRAME_MARGIN = 0.05
MIN_SPAN_PX = 28.0  # projected span every plate must reach at 512^2 (verifier floor 24)
MAX_GROW = 3.0
CLEAR_PX = 3.0
PROMPT_RULES = [
    (
        "The scene shows multiple triangles on a white background.",
        "The scene shows multiple triangular steel plates laid out on a fabrication table.",
    ),
    (
        "Identify every triangle that has a right angle (90°)",
        "Identify every plate that has a right angle (90°)",
    ),
    ("mark each one with a red circle;", "mark each one with a red circle of laser light;"),
    (
        "enclose only that right-angled triangle, not any other shape.",
        "enclose only that right-angled plate, not any other plate.",
    ),
]


def ring_alpha(f: int) -> float:
    """Opacity of every ring on frame ``f`` (adapter copy)."""
    return min(max((f - FADE_START) / FADE_FRAMES, 0.0), 1.0)


def xy(x: float, y: float) -> tuple[float, float]:
    """Canvas px -> world xy (canvas up = world +y, away from the camera)."""
    return (x - 512.0) * S, (512.0 - y) * S


def incircle(v: list) -> tuple[float, float, float]:
    """(incentre x, incentre y, inradius), canvas px (adapter copy)."""
    a, b_, c = math.dist(v[1], v[2]), math.dist(v[2], v[0]), math.dist(v[0], v[1])
    p = a + b_ + c
    ar = abs((v[1][0] - v[0][0]) * (v[2][1] - v[0][1]) - (v[2][0] - v[0][0]) * (v[1][1] - v[0][1]))
    if p == 0:
        return v[0][0], v[0][1], 0.0
    return ((a * v[0][0] + b_ * v[1][0] + c * v[2][0]) / p,
            (a * v[0][1] + b_ * v[1][1] + c * v[2][1]) / p, ar / p)  # fmt: skip


def scaled(v: list, k: float) -> list:
    """Triangle ``v`` scaled by ``k`` about its centroid (a similar triangle)."""
    cx, cy = sum(p[0] for p in v) / 3, sum(p[1] for p in v) / 3
    return [[cx + k * (p[0] - cx), cy + k * (p[1] - cy)] for p in v]


def inside(p: tuple, v: list) -> bool:
    """Point in (or on) triangle, canvas px."""
    (x0, y0), (x1, y1), (x2, y2) = v

    def s(ax: float, ay: float, bx: float, by: float) -> float:
        return (bx - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax)

    d = (s(x0, y0, x1, y1), s(x1, y1, x2, y2), s(x2, y2, x0, y0))
    return not (min(d) < 0 < max(d))


def _pseg(p: tuple, a: list, b_: list) -> float:
    dx, dy = b_[0] - a[0], b_[1] - a[1]
    n = dx * dx + dy * dy
    t = 0.0 if n == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def tri_gap(v: list, w: list) -> float:
    """Distance between two triangles (0 if they touch or overlap), canvas px."""
    if any(inside(tuple(p), w) for p in v) or any(inside(tuple(p), v) for p in w):
        return 0.0
    d = min(_pseg(tuple(p), w[k], w[(k + 1) % 3]) for p in v for k in range(3))
    d = min(d, min(_pseg(tuple(p), v[k], v[(k + 1) % 3]) for p in w for k in range(3)))
    # edge crossings without a vertex inside
    for i in range(3):
        for j in range(3):
            a, b_, c, e = v[i], v[(i + 1) % 3], w[j], w[(j + 1) % 3]

            def o(p: list, q: list, r: list) -> float:
                return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

            if o(a, b_, c) * o(a, b_, e) < 0 and o(c, e, a) * o(c, e, b_) < 0:
                return 0.0
    return d


def ring_gap(v: list, ring: tuple[float, float, float]) -> float:
    """Distance from triangle ``v`` to a ring band (outer radius r, RING_W inward), px."""
    cx, cy, r = ring
    pts = []
    for k in range(3):
        a, b_ = v[k], v[(k + 1) % 3]
        pts += [(a[0] + (b_[0] - a[0]) * t / 12, a[1] + (b_[1] - a[1]) * t / 12) for t in range(12)]
    ds = [math.hypot(p[0] - cx, p[1] - cy) for p in pts]
    lo, hi = min(ds), max(ds)
    if lo <= r and hi >= r - RING_W:
        return 0.0
    return min(abs(lo - r), abs(hi - (r - RING_W)), abs(lo - (r - RING_W)), abs(hi - r))


def boundary_r(v: list, cx: float, cy: float, theta: float) -> float:
    """Distance from an interior point to the triangle boundary along angle ``theta`` (px)."""
    dx, dy = math.cos(theta), math.sin(theta)
    best = math.inf
    for k in range(3):
        (ax, ay), (bx, by) = v[k], v[(k + 1) % 3]
        ex, ey = bx - ax, by - ay
        den = dx * ey - dy * ex
        if abs(den) < 1e-12:
            continue
        t = ((ax - cx) * ey - (ay - cy) * ex) / den
        u = ((ax - cx) * dy - (ay - cy) * dx) / den
        if t > 1e-9 and -1e-9 <= u <= 1 + 1e-9:
            best = min(best, t)
    return best


def plate_mesh(name: str, v: list, mats: dict):  # noqa: ANN201
    """A cut plate: cut edge, heat-tinted top border, painted face, optional bolt hole.

    Built radially from the incentre (a triangle is star-shaped about it), so the hole, the
    border inset (a similar triangle about the incentre) and the outline share one ring of
    angles that contains the three vertex directions exactly (straight edges, sharp corners).
    """
    import render_designs as b

    ix, iy, r_in = incircle(v)
    t = PLATE_T
    inset = max(0.0, (r_in - TINT_PX) / r_in) if r_in > 0 else 0.0
    hole = min(HOLE_SHARE * r_in, HOLE_MAX) if r_in >= HOLE_MIN_INRADIUS else 0.0
    verts_a = [math.atan2(p[1] - iy, p[0] - ix) for p in v]
    fine = [2 * math.pi * k / 96 for k in range(96)]
    angles = sorted({round(a % (2 * math.pi), 9) for a in verts_a + (fine if hole else [])})
    if hole:
        rad = [boundary_r(v, ix, iy, a) for a in angles]
    else:
        # Only the three vertex directions: the exact vertex distances (robust for wedges
        # whose incentre lies a fraction of a px from two edges).
        by_angle = {round(math.atan2(p[1] - iy, p[0] - ix) % (2 * math.pi), 9): p for p in v}
        rad = [math.hypot(by_angle[a][0] - ix, by_angle[a][1] - iy) for a in angles]

    def P(a: float, r: float, z: float) -> tuple[float, float, float]:  # noqa: N802
        wx, wy = xy(ix + r * math.cos(a), iy + r * math.sin(a))
        return (wx, wy, TABLE_Z + z)

    m = len(angles)
    verts, faces, mat_idx = [], [], []

    def loop(rs: list, z: float) -> int:
        base = len(verts)
        verts.extend(P(a, r, z) for a, r in zip(angles, rs))
        return base

    def band(l0: int, l1: int, mi: int) -> None:
        for j in range(m):
            k = (j + 1) % m
            faces.append((l0 + j, l0 + k, l1 + k, l1 + j))
            mat_idx.append(mi)

    # material slots: 0 paint, 1 cut edge, 2 heat tint
    outer_b = loop(rad, 0.0)
    outer_t = loop(rad, t)
    band(outer_b, outer_t, 1)  # outside wall (winding checked by normals recalculation)
    if inset < 0.05:
        # A wedge narrower than twice the tint border: its whole top is heat-tinted (the
        # source draws such a wedge as a black line).
        faces.append(tuple(outer_t + j for j in range(m)))
        mat_idx.append(2)
        faces.append(tuple(outer_b + j for j in reversed(range(m))))
        mat_idx.append(1)
        hole = 0.0
        tint_t = None
    else:
        tint_t = loop([r * inset for r in rad], t)
        band(outer_t, tint_t, 2)
    if tint_t is None:
        pass
    elif hole:
        bore_t = loop([hole] * m, t)
        band(tint_t, bore_t, 0)
        bore_b = loop([hole] * m, 0.0)
        band(bore_t, bore_b, 1)
        band(bore_b, outer_b, 1)
    else:
        faces.append(tuple(tint_t + j for j in range(m)))
        mat_idx.append(0)
        faces.append(tuple(outer_b + j for j in reversed(range(m))))
        mat_idx.append(1)
    ob = b.mesh(name, verts, faces, None)
    for key in ("paint", "edge", "tint"):
        ob.data.materials.append(mats[key])
    for poly, mi in zip(ob.data.polygons, mat_idx):
        poly.material_index = mi
        poly.use_smooth = False
    import bmesh

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def laser_material(name: str, alphas: list[float]):  # noqa: ANN201
    """Red laser light on steel: emission mixed with transparency, keyed per frame."""
    import bpy
    import render_designs as b

    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    for n in list(nodes):
        nodes.remove(n)
    out = nodes.new("ShaderNodeOutputMaterial")
    emit = nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = b.rgba(LASER_RGB)
    emit.inputs["Strength"].default_value = LASER_EMISSION
    clear = nodes.new("ShaderNodeBsdfTransparent")
    mix = nodes.new("ShaderNodeMixShader")
    links.new(clear.outputs[0], mix.inputs[1])
    links.new(emit.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs["Surface"])
    for f, a in enumerate(alphas):
        mix.inputs[0].default_value = float(a)
        mix.inputs[0].keyframe_insert("default_value", frame=f + 1)
    ad = m.node_tree.animation_data
    if ad and ad.action:
        for fc in ad.action.fcurves:
            for key in fc.keyframe_points:
                key.interpolation = "CONSTANT"
    return m


def build(rec: TaskRecord, ctx):  # noqa: ANN001, ANN201, C901 - Blender types
    """Build the fabrication table for one record."""
    import bpy
    import render_any as ra
    import render_designs as b
    import stage as st
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    from think_gen.blender_train.blender.common import Built, phrase_map

    for flag in ("zero_area", "overlap"):
        if flag in rec.flags:
            raise ValueError(f"{rec.clip_id}: refused (D6 {flag})")
    rng = ctx.rng("props")
    m = st.mats()
    plates_e = [e for e in rec.entities if e.kind == "triangle"]
    rings_e = [e for e in rec.entities if e.kind == "answer_ring"]
    tris = {e.id: [list(p) for p in e.attrs["vertices"]] for e in plates_e}
    rings = {e.id: (e.track[0]["x"], e.track[0]["y"], e.geom.params["r"] + 0.5) for e in rings_e}
    targets = {e.id: e.attrs["target"] for e in rings_e}

    # ---------------------------------------------------------------- camera (fit first)
    xs = [p[0] for v in tris.values() for p in v]
    ys = [p[1] for v in tris.values() for p in v]
    for cx, cy, r in rings.values():
        xs += [cx - r, cx + r]
        ys += [cy - r, cy + r]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    # Projector stand at the back right of the task area (canvas: right of x1, above y0).
    proj_c = (min(x1 + 110.0, 1010.0), y0 - 120.0)
    pw = xy(*proj_c)
    head = Vector((pw[0] - 0.9, pw[1] - 0.9, 4.6))
    fit = [Vector((*xy(x, y), TABLE_Z)) for x in (x0, x1) for y in (y0, y1)]
    fit += [head + Vector(d) for d in ((0.5, 0.4, 0.4), (-0.5, -0.4, -0.4), (0.5, -0.4, 0.4))]
    target = Vector((*xy((x0 + x1) / 2, (y0 + y1) / 2), TABLE_Z))
    el = math.radians(CAM_ELEV + rng.uniform(-1.5, 1.5))
    az = math.radians(rng.uniform(-4, 4))
    direction = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    cam = b.camera(tuple(target + direction * 25), tuple(target), CAM_LENS)
    cam.data.sensor_width = 36
    cam.data.clip_end = 300
    scene = bpy.context.scene

    def fits(dist: float) -> bool:
        cam.location = target + direction * dist
        bpy.context.view_layer.update()
        for p in fit:
            v = world_to_camera_view(scene, cam, p)
            if not (FRAME_MARGIN <= v.x <= 1 - FRAME_MARGIN and FRAME_MARGIN <= v.y <= 1 -
                    FRAME_MARGIN and v.z > 0):  # fmt: skip
                return False
        return True

    hi = 60.0
    for _ in range(4):
        lo, hi = 3.0, 90.0
        assert fits(hi), "plates do not fit the frame"
        for _ in range(36):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if fits(mid) else (mid, hi)
        fits(hi)
        vs = [world_to_camera_view(scene, cam, p) for p in fit]
        dx = (min(v.x for v in vs) + max(v.x for v in vs)) / 2 - 0.5
        dy = (min(v.y for v in vs) + max(v.y for v in vs)) / 2 - 0.5
        width = hi * cam.data.sensor_width / cam.data.lens
        right = cam.matrix_world.to_3x3() @ Vector((1, 0, 0))
        up = cam.matrix_world.to_3x3() @ Vector((0, 1, 0))
        shift = right * (dx * width) + up * (dy * width)
        shift.z = 0.0
        target = target + shift
        cam.location = target + direction * hi
    fits(hi)
    bpy.context.view_layer.update()
    size = ctx.size

    def span_px(v: list) -> float:
        pts = [world_to_camera_view(scene, cam, Vector((*xy(*p), TABLE_Z + PLATE_T))) for p in v]
        sx = (max(p.x for p in pts) - min(p.x for p in pts)) * size
        sy = (max(p.y for p in pts) - min(p.y for p in pts)) * size
        return max(sx, sy)

    # ---------------------------------------------------------------- size floor
    grown = {}
    for eid, v in list(tris.items()):
        sp = span_px(v)
        if sp >= MIN_SPAN_PX:
            continue
        k = MIN_SPAN_PX / max(sp, 1e-6)
        if k > MAX_GROW:
            raise ValueError(f"{rec.clip_id}: {eid} spans {sp:.1f} px, needs x{k:.2f}")
        nv = scaled(v, k)
        for oid, w in tris.items():
            if oid != eid and tri_gap(nv, w) < CLEAR_PX:
                raise ValueError(f"{rec.clip_id}: {eid} grown x{k:.2f} would touch {oid}")
        for rid, ring in rings.items():
            if targets[rid] != eid and ring_gap(nv, ring) < CLEAR_PX:
                raise ValueError(f"{rec.clip_id}: {eid} grown x{k:.2f} would touch {rid}")
        tris[eid] = nv
        grown[eid] = round(k, 3)
    # A grown right plate keeps the source rule for its circle (centred on the centroid,
    # through the farthest vertex), so the circle still encloses it.
    for rid, (cx, cy, r) in list(rings.items()):
        if targets[rid] in grown:
            v = tris[targets[rid]]
            rings[rid] = (cx, cy, max(r, max(math.hypot(p[0] - cx, p[1] - cy) for p in v) + 0.5))
    for rid, (cx, cy, r) in rings.items():
        for oid, w in tris.items():
            if oid == targets[rid]:
                continue
            if ring_gap(w, rings[rid]) < CLEAR_PX:
                raise ValueError(f"{rec.clip_id}: {rid} would touch {oid}")
            if all(math.hypot(p[0] - cx, p[1] - cy) < r - RING_W for p in w):
                raise ValueError(f"{rec.clip_id}: {oid} lies inside {rid}")

    # ---------------------------------------------------------------- shop, table
    floor = b.pbr("Concrete048", (118, 116, 110), 0.5)
    b.box("Shop floor", (0, 0, -8.6), (80, 80, 0.2), floor, bevel=0)
    wall_y = 9.5
    clad = b.mat("Corrugated wall cladding", (150, 156, 160), 0.6, 0.15)
    wn = clad.node_tree.nodes
    wave = wn.new("ShaderNodeTexWave")
    wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = 3.0
    bump = wn.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.6
    clad.node_tree.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    clad.node_tree.links.new(bump.outputs["Normal"], wn["Principled BSDF"].inputs["Normal"])
    b.box("Shop wall", (0, wall_y + 0.2, 4.0), (80, 0.4, 30), clad, bevel=0)
    # Ground steel, matte enough that the softbox leaves no hotspot (probe 1 used the
    # Metal007 scan: it read as brass, with a glare patch over the plates).
    top_mat = b.mat("Ground steel table top", (146, 150, 152), 0.55, 0.35, noise=0.12)
    tx0, tx1 = -7.6, 7.6
    ty0, ty1 = -7.2, 7.6
    b.box("Layout table top", ((tx0 + tx1) / 2, (ty0 + ty1) / 2, TABLE_Z - 0.3),
          (tx1 - tx0, ty1 - ty0, 0.6), top_mat, bevel=0.02)  # fmt: skip
    frame_paint = b.mat("Table frame blue-grey", (58, 70, 84), 0.5, 0.3)
    for x in (tx0 + 0.5, tx1 - 0.5):
        for y in (ty0 + 0.5, ty1 - 0.5):
            b.box("Table leg", (x, y, -4.4), (0.6, 0.6, 7.6), frame_paint, bevel=0.03)
    b.box("Table apron", ((tx0 + tx1) / 2, ty0 + 0.3, -0.9), (tx1 - tx0 - 0.4, 0.3, 0.6),
          frame_paint, bevel=0.02)  # fmt: skip
    # Bar-stock rack and welding screen on the wall.
    steel = m["steel"]
    for k in range(3):
        b.box("Rack arm", (-6 + 6 * k, wall_y - 0.8, 1.4), (0.2, 1.6, 0.2), frame_paint, bevel=0.01)
        b.box("Rack arm", (-6 + 6 * k, wall_y - 0.8, 3.0), (0.2, 1.6, 0.2), frame_paint, bevel=0.01)
        b.box("Rack upright", (-6 + 6 * k, wall_y - 0.05, 2.0), (0.25, 0.1, 6.0), frame_paint,
              bevel=0.01)  # fmt: skip
    for k in range(6):
        b.box("Flat bar stock", (0, wall_y - 1.0 + 0.24 * k, 1.62), (14.0, 0.18, 0.05), steel,
              bevel=0.005)  # fmt: skip
    for k in range(5):
        b.cyl("Round bar stock", (0, wall_y - 1.1 + 0.3 * k, 3.2), 0.09, 14.0, steel, axis="X")
    screen = b.mat("Welding screen green", (30, 92, 60), 0.4, transmission=0.3)
    b.box("Welding screen", (-12.5, wall_y - 1.5, 1.5), (4.5, 0.05, 9.0), screen, bevel=0)
    b.box("Screen frame", (-12.5, wall_y - 1.5, 6.1), (4.7, 0.12, 0.12), frame_paint, bevel=0)

    # ---------------------------------------------------------------- plates
    edge = b.mat("Plasma-cut edge oxide", (52, 50, 50), 0.75, 0.4, noise=0.4)
    tint = b.mat("Heat-tinted rim", (46, 40, 38), 0.6, 0.35)
    plate_objs = {}
    for e in plates_e:
        paint = b.mat(f"Primer coat {e.id} {tuple(e.color)}", tuple(e.color), 0.5, noise=0.08)
        plate_objs[e.id] = plate_mesh(f"Steel plate {e.id}", tris[e.id],
                                      {"paint": paint, "edge": edge, "tint": tint})  # fmt: skip

    # ---------------------------------------------------------------- laser rings
    def surface_z(px: float, py: float, own: str) -> float:
        return TABLE_Z + (PLATE_T if inside((px, py), tris[own]) else 0.0)

    ring_objs = {}
    for e in rings_e:
        cx, cy, r = rings[e.id]
        own = targets[e.id]
        verts, faces = [], []
        n = 192
        for j in range(n):
            a = 2 * math.pi * j / n
            for rr in (r, r - RING_W):
                px, py = cx + rr * math.cos(a), cy + rr * math.sin(a)
                verts.append((*xy(px, py), surface_z(px, py, own) + DRAPE))
        for j in range(n):
            k = (j + 1) % n
            faces.append((2 * j, 2 * k, 2 * k + 1, 2 * j + 1))
        ob = b.mesh(f"Laser ring {e.id}", verts, faces, None)
        alphas = [float(s.get("alpha", 0.0)) if s.get("visible", True) else 0.0 for s in e.track]
        ob.data.materials.append(laser_material(f"Layout laser light {e.id}", alphas))
        ob.visible_shadow = False
        first = next(f for f, s in enumerate(e.track) if s.get("visible", True))
        ra.set_visible(ob, False, 1)
        ra.set_visible(ob, True, first + 1)
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT"
        ring_objs[e.id] = ob

    # ---------------------------------------------------------------- laser projector
    stand = b.root("Layout laser stand")
    b.cyl("Stand base", (pw[0], pw[1], TABLE_Z + 0.04), 0.55, 0.08, m["black_ptd"], stand)
    b.cyl("Stand post", (pw[0], pw[1], TABLE_Z + 2.4), 0.07, 4.7, steel, stand)
    b.box("Stand boom", (pw[0] - 0.45, pw[1] - 0.45, 4.75), (1.3, 0.12, 0.12), steel, stand,
          bevel=0.01).rotation_euler.z = math.radians(45)  # fmt: skip
    hd = b.root("Laser projector head", tuple(head), stand)
    hd.parent = None
    hd.location = head
    hd.rotation_euler = (math.radians(35), 0, math.radians(-45))  # aperture (-y) down-front-left
    b.box("Projector housing", (0, 0, 0), (0.9, 0.7, 0.55), b.mat("Projector housing yellow",
          (214, 168, 40), 0.45), hd, bevel=0.06)  # fmt: skip
    b.cyl("Projector aperture", (0, -0.36, -0.05), 0.15, 0.05, b.mat("Laser aperture glass",
          (40, 18, 16), 0.1), hd, axis="Y")  # fmt: skip
    for k in range(5):
        b.box("Heat-sink fin", (-0.3 + 0.15 * k, 0, 0.32), (0.04, 0.6, 0.1), m["black_ptd"], hd,
              bevel=0)  # fmt: skip
    b.tube("Projector cable", [(head.x + 0.3, head.y + 0.2, head.z - 0.1),
           (pw[0] + 0.1, pw[1] + 0.1, 3.5), (pw[0] + 0.1, pw[1] + 0.1, TABLE_Z + 0.1),
           (pw[0] + 1.0, pw[1] + 1.4, TABLE_Z + 0.03)], 0.03, m["black_ptd"])  # fmt: skip

    # ---------------------------------------------------------------- context props
    # Back band of the table (beyond the plates' far edge), left of the projector stand;
    # each prop is placed where it clears every plate and ring by 40 px.
    tbl_x0, tbl_x1 = 512 + tx0 / S, 512 + tx1 / S  # table edges in canvas px
    tbl_y0 = 512 - ty1 / S  # back edge

    def free(cx: float, cy: float, rad: float) -> bool:
        if not (tbl_x0 + rad < cx < tbl_x1 - rad and cy > tbl_y0 + rad):
            return False
        for v in tris.values():
            if min(math.dist((cx, cy), p) for p in v) < rad + 40 or inside((cx, cy), v):
                return False
        for rx, ry, rr in rings.values():
            if math.hypot(cx - rx, cy - ry) < rr + rad + 40:
                return False
        return math.hypot(cx - proj_c[0], cy - proj_c[1]) > rad + 90

    spots = []
    for yy in range(int(y0) - 70, int(tbl_y0), -40):
        for xx in range(int(x0) - 250, int(x1) + 250, 40):
            spots.append((xx, yy))
    spots.sort(key=lambda s: abs(s[1] - (y0 - 120)) + 0.3 * abs(s[0] - 512))
    placed = []

    def place(rad: float) -> tuple[float, float] | None:
        for s in spots:
            if free(*s, rad) and all(math.dist(s, q) > rad + qr + 30 for q, qr in placed):
                placed.append((s, rad))
                return s
        return None

    sp = place(150)
    if sp is not None:  # angle grinder with cord
        g = b.root("Angle grinder", (*xy(*sp), TABLE_Z))
        g.rotation_euler.z = math.radians(rng.uniform(-30, 30))
        body = b.mat("Grinder body teal", (30, 110, 120), 0.45)
        b.cyl("Grinder motor body", (0.2, 0, 0.32), 0.3, 1.9, body, g, axis="X")
        b.cyl("Grinder gear head", (-0.95, 0, 0.36), 0.33, 0.45, steel, g, axis="X")
        b.cyl("Grinder disc", (-1.05, 0, 0.12), 0.6, 0.05, b.mat("Cutting disc", (70, 66, 60),
              0.8), g)  # fmt: skip
        b.cyl("Disc guard", (-1.05, 0.12, 0.2), 0.64, 0.06, steel, g)
        b.cyl("Side handle", (-0.95, -0.55, 0.36), 0.08, 0.7, m["black_ptd"], g, axis="Y")
        b.tube("Grinder cord", [(1.15, 0, 0.3), (1.8, 0.4, 0.05), (2.6, 0.2, 0.05),
               (3.2, 0.9, 0.05)], 0.05, m["black_ptd"], g)  # fmt: skip
    sp = place(110)
    if sp is not None:  # F-clamp
        c = b.root("F-clamp", (*xy(*sp), TABLE_Z))
        c.rotation_euler.z = math.radians(rng.uniform(-40, 40))
        b.box("Clamp bar", (0, 0, 0.08), (2.2, 0.16, 0.1), steel, c, bevel=0.01)
        b.box("Clamp fixed jaw", (-1.05, -0.35, 0.1), (0.16, 0.7, 0.16), steel, c, bevel=0.02)
        b.box("Clamp slide jaw", (0.4, -0.35, 0.1), (0.16, 0.7, 0.16), steel, c, bevel=0.02)
        b.cyl("Clamp handle", (0.4, -0.95, 0.1), 0.1, 0.6, b.mat("Clamp handle red-brown",
              (120, 52, 34), 0.6), c, axis="Y")  # fmt: skip
    sp = place(70)
    if sp is not None:  # tape measure
        t = b.root("Tape measure", (*xy(*sp), TABLE_Z))
        t.rotation_euler.z = math.radians(rng.uniform(0, 360))
        b.cyl("Tape case", (0, 0, 0.35), 0.38, 0.32, b.mat("Tape case yellow", (226, 186, 40),
              0.45), t, axis="Y")  # fmt: skip
        b.box("Tape blade", (0.6, 0, 0.03), (0.6, 0.12, 0.01), b.mat("Tape blade", (232, 210,
              80), 0.4), t, bevel=0)  # fmt: skip
        b.box("Tape belt clip", (0, 0.19, 0.4), (0.3, 0.03, 0.4), steel, t, bevel=0.01)
    sp = place(110)
    if sp is not None:  # carton of welding rods
        r_ = b.root("Welding rod carton", (*xy(*sp), TABLE_Z))
        r_.rotation_euler.z = math.radians(rng.uniform(-10, 10))
        b.box("Rod carton", (0, 0, 0.35), (1.8, 0.9, 0.7), m["kraft"], r_, bevel=0.02)
        for k in range(7):
            b.cyl("Welding rod", (-0.5 + 0.08 * k, 0.1, 0.9), 0.02, 1.0, steel, r_, axis="X")

    # ---------------------------------------------------------------- light and view
    world = bpy.data.worlds.new("Shop environment")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.42, 0.43, 0.45, 1)
    bg.inputs["Strength"].default_value = 0.32 * (1 + rng.uniform(-0.08, 0.08))
    hdri = b.ASSETS / "hdri" / "art_studio_2k.hdr"
    if hdri.exists():
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri), check_existing=True)
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    cx_w, cy_w = xy((x0 + x1) / 2, (y0 + y1) / 2)
    b.area("Overhead softbox", (cx_w, cy_w, 14.0), 2400 * (1 + rng.uniform(-0.06, 0.06)), 12.0,
           (cx_w, cy_w, 0), (1, 0.98, 0.95))  # fmt: skip
    light = bpy.data.objects["Overhead softbox"]
    light.rotation_euler = (0.0, 0.0, 0.0)
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV

    # ---------------------------------------------------------------- anchors
    anchors = {}
    for e in plates_e:
        v = tris[e.id]
        ix, iy, _ = incircle(v)
        far = max(v, key=lambda p: math.hypot(p[0] - ix, p[1] - iy))
        px, py = ix + 0.5 * (far[0] - ix), iy + 0.5 * (far[1] - iy)
        anchors[e.id] = (lambda p: lambda f: p)((*xy(px, py), TABLE_Z + PLATE_T))
    for e in rings_e:
        cx, cy, r = rings[e.id]
        own = tris[targets[e.id]]
        best = None
        for j in range(72):
            a = 2 * math.pi * j / 72
            px, py = cx + (r - RING_W / 2) * math.cos(a), cy + (r - RING_W / 2) * math.sin(a)
            d = min(math.hypot(px - q[0], py - q[1]) for q in own)
            if best is None or d > best[0]:
                best = (d, px, py)
        anchors[e.id] = (lambda p: lambda f: p)((*xy(best[1], best[2]), TABLE_Z + DRAPE))

    def key(f: int) -> str:
        return "a:%.4f" % ring_alpha(f)

    return Built(
        camera=cam,
        entity_objects={
            **{k: [v] for k, v in plate_objs.items()},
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
                "elevation": round(math.degrees(el), 2),
                "azimuth": round(math.degrees(az), 2),
                "lens": CAM_LENS,
                "distance": round(hi, 3),
            },  # fmt: skip
            "grown_plates": grown,
            "plate_span_px": {k: round(span_px(v), 1) for k, v in tris.items()},
            "props_placed": len(placed),
            "register_flags": list(rec.flags),
        },
        state_key=key,
    )
