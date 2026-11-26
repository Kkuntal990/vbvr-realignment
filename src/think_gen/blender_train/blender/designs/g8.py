"""G-8 training design: the eval "Craft-room object tracking" (card ``G-8-S1``).

Eval review scene ``craft_placement``.

The r2 release used card ``G-8-S1`` (``workshop_bench`` / ``familiar_objects`` /
``craft_placement``); ``G-8-S3`` (``blocks`` kit, 38 deg, no review scene) was not released.

Transferred unchanged: the eval builder ``review_settings.placement_scene`` (maple craft
counter, studio props, familiar craft objects - rubber play ball for a circle, gift box for a
square, hardcover sketchbook for a rectangle, triangular zip pencil pouch for a triangle -
painted in the object's colour, a green frame riding on top of the moving object, a red star
on the reference object, ``art_studio_2k`` HDRI, top-down "tilt" orthographic camera over
the whole canvas) run through :mod:`.review`; ``P`` is synthesised from the task record.

Generalised / fixed (deviations from the eval card, each for a stated reason):

* **Ten shapes, not three.** The bench clips the eval was built for contain only squares,
  rectangles and circles with a rectangular green frame; the training generator draws ten
  shapes (adds triangle, diamond, pentagon, hexagon, heptagon, octagon, star) and a border
  that follows the shape. Triangles use the eval's own pencil-pouch branch with the record
  outline. A "diamond" is drawn by the source as an axis-aligned square of side 1.41 s, so
  it is the eval gift box at that size. Pentagons, hexagons, heptagons, octagons and stars
  become a gift box cut to the record outline (body, overhanging lid, ribbon band and bow
  in the eval gift box's paint and proportions; no bow on the starred reference, where the
  bow hid the star in g8-probe2) - registered for the build by wrapping
  ``review_settings.familiar_object``; the four eval branches are called unchanged.
* **Tracking frame follows the outline.** The eval's green rectangle is replaced by a
  tube along the record's border outline (the shape's outline offset outward, in world
  units plus ``FRAME_CLEAR`` so it clears bevels), at the eval's height above the object.
  Tube radius ``FRAME_R`` instead of 0.027: at 512^2 the eval tube is 2 px wide.
* **Reference star at a legible size.** The eval star (radius 0.20) spans ~15 px at
  512^2, under the verifier's 24 px floor; it is ``STAR_R`` world units (source 23 px ->
  36 px), same shape (five points, inner 0.45), same height above the object. Probe
  g8-probe1 at 0.36 measured a 23 px mask span (the sharp tips drop out of the
  unantialiased mask); 0.42 still sits inside the smallest target (circle radius 0.47).
* **Every distractor is staged (eval flags G-8 00002, 00004).** The eval recovered objects
  from bench pixels and dropped grey ones; here every object comes from the parameters.
* **Props kept off the task** as in :mod:`.g5`: a prop group that meets any object's
  footprint (the mover's swept one) is removed for that clip.

Not changed: objects that overlap in the source are staged overlapping, i.e. they
interpenetrate (flag ``objects_overlap``, 917 of 10,000 clips), and the mover slides through
any object in its way (``mover_passes_through``, 683). No nuisance variation yet.
"""

from __future__ import annotations

import math
from contextlib import contextmanager

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.blender.designs.g5 import clear_props, ordered, swept_capsules, xy
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-8"
VERSION = "g8-v4"
CARD = "G-8-S1"
S = 12 / 1024
TRACKING_GREEN = (0, 198, 0)  # the eval's ``tracking_color``
FRAME_R = 0.042
FRAME_CLEAR = 0.04  # world units added to the source border offset
FRAME_LIFT = 0.045  # eval: frame at object height + 0.045
STAR_R = 0.42  # world units (source 23 px -> 36 px)
STAR_INNER = 0.45
STAR_Z = (0.025, 0.04)  # eval: star prism between height + 0.025 and + 0.04
EVAL_SHAPES = {"circle": "disc", "square": "square", "diamond": "square", "rectangle": "rect",
               "triangle": "triangle"}  # fmt: skip
PAINTED = (
    "Rubber play ball", "Book cover", "Bound book spine", "Square gift box", "Gift box lid",
    "Triangular zip pencil pouch", "Shaped gift box", "Shaped gift box lid",
)  # fmt: skip
PROMPT_RULES = [
    ("The object marked with a green border", "The craft item marked with a green frame"),
    ("is the only object that moves", "is the only item on the craft table that moves"),
    ("below the object with a red star at its center",
     "below the item with a red star at its center"),
    ("with the green border as the object moves", "with the green frame as the item moves"),
]  # fmt: skip


def local_outline(e) -> list[list[float]] | None:  # noqa: ANN001
    """Record outline of an object, canvas px about its centre (None for a circle)."""
    return None if e.geom.type == "circle" else e.geom.params["points"]


def review_size(e) -> list[float]:  # noqa: ANN001
    """Footprint width and height in canvas px."""
    pts = local_outline(e)
    if pts is None:
        d = 2 * e.geom.params["r"]
        return [d, d]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return [max(xs) - min(xs), max(ys) - min(ys)]


def eval_input(rec: TaskRecord) -> dict:
    """The eval builder's ``P`` for this record (mover and reference unmarked: the frame and
    the star are built here, see the module docstring)."""
    objects = []
    for e in rec.entities:
        if not e.id.startswith("obj_"):
            continue
        s0 = e.track[0]
        x0, y0 = s0["x"], s0["y"]
        shape = e.attrs["shape"]
        pts = local_outline(e) or []
        o = {
            "id": e.id,
            "rgb": list(e.color),
            "center": [x0, y0],
            "moving": False,
            "reference": False,
            "review_shape": EVAL_SHAPES.get(shape, "shaped_box"),
            "review_size": review_size(e),
            "review_polygon": [[x0 + x, y0 + y] for x, y in pts] or None,
            "outline": pts,
            # The reference star sits where the bow would be (g8-probe2: the bow hid it).
            "bow": e.role != "marker",
        }
        if e.role == "task":
            o["path"] = [[s["x"], s["y"]] for s in e.track]
        objects.append(o)
    return {
        "family": rec.family,
        "sample": rec.clip_id,
        "width": 1024,
        "height": 1024,
        "fps": rec.fps,
        "frames": rec.frames,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "objects": objects,
        "regions": [],
        "tracking_color": list(TRACKING_GREEN),
    }


def _ccw(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1]))
    return pts if area > 0 else pts[::-1]


def _solid_prism(name: str, pts: list, z0: float, z1: float, material, parent):  # noqa: ANN001, ANN202
    """``kits.prism`` with outward normals."""
    import bmesh
    import kits as K

    ob = K.prism(name, pts, z0, z1, material, parent)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def _grow(pts: list[tuple[float, float]], d: float) -> list[tuple[float, float]]:
    """Mitred outward offset (world units) of a counter-clockwise polygon."""
    n = len(pts)
    out = []
    for i in range(n):
        a, p, c = pts[i - 1], pts[i], pts[(i + 1) % n]
        n1 = (p[1] - a[1], a[0] - p[0])
        n2 = (c[1] - p[1], p[0] - c[0])
        l1, l2 = math.hypot(*n1), math.hypot(*n2)
        n1, n2 = (n1[0] / l1, n1[1] / l1), (n2[0] / l2, n2[1] / l2)
        k = 1.0 + n1[0] * n2[0] + n1[1] * n2[1]
        out.append((p[0] + d * (n1[0] + n2[0]) / k, p[1] + d * (n1[1] + n2[1]) / k))
    return out


def shaped_gift_box(o: dict, root, m: dict) -> float:  # noqa: ANN001
    """The eval gift box (body 0.5, lid 0.075, ribbon 0.7 x paint) cut to an outline."""
    import render_designs as b
    import stage as st

    pts = _ccw([(x * S, -y * S) for x, y in o["outline"]])
    paint = st.tint("Object main color", o["rgb"], 0.48)
    ribbon = st.tint("Gift ribbon", [int(v * 0.7) for v in o["rgb"]], 0.6)
    _solid_prism("Shaped gift box", pts, 0.0, 0.5, paint, root)
    _solid_prism("Shaped gift box lid", _grow(pts, 0.012), 0.49, 0.565, paint, root)
    # Ribbon band around the body and a bow on the lid (the eval box's ribbon colour).
    _solid_prism("Gift ribbon band", _grow(pts, 0.006), 0.2, 0.3, ribbon, root)
    reach = min(math.hypot(x, y) for x, y in pts)
    if not o.get("bow", True):
        return 0.58
    for a in (35, -35):
        loop = b.torus("Gift ribbon bow loop", (0, 0, 0.6), reach * 0.16, reach * 0.045,
                       ribbon, root)  # fmt: skip
        loop.rotation_euler = (math.radians(90), 0, math.radians(a))
    b.sphere("Gift ribbon knot", (0, 0, 0.585), reach * 0.07, ribbon, root)
    return 0.58


@contextmanager
def shaped_objects(heights: dict):
    """Let ``placement_scene`` build ``shaped_box`` objects; record each object's height."""
    import review_settings as rs

    original = rs.familiar_object

    def familiar(o: dict, root, m: dict) -> float:  # noqa: ANN001
        if o["review_shape"] == "shaped_box":
            h = shaped_gift_box(o, root, m)
        else:
            h = original(o, root, m)
        heights[o["id"]] = h
        return h

    rs.familiar_object = familiar
    try:
        yield
    finally:
        rs.familiar_object = original


def build(rec: TaskRecord, ctx: DesignContext) -> Built:  # noqa: C901
    """Build the scene for one record."""
    import render_designs as b
    import stage as st

    c = review.card(CARD)
    P = eval_input(rec)
    heights: dict[str, float] = {}
    with shaped_objects(heights):
        cam, audit = review.build(P, c)
    roots = ordered("Familiar craft-room object")
    objs = [e for e in rec.entities if e.id.startswith("obj_")]
    if len(roots) != len(objs):
        raise RuntimeError(f"builder made {len(roots)} objects for {len(objs)}")
    root_of = dict(zip((e.id for e in objs), roots))
    mover = next(e for e in objs if e.role == "task")
    target = rec.entity(rec.entity("star").attrs["on"])

    # Tracking frame: the record's border outline (canvas px about the mover's centre).
    border = rec.entity("border")
    g = border.geom
    hm = heights[mover.id]
    if g.type == "ring":
        r = g.params["r"] * S + FRAME_CLEAR
        ring = [
            (r * math.cos(t * math.tau / 64), r * math.sin(t * math.tau / 64)) for t in range(64)
        ]
    else:
        ring = _grow(_ccw([(x * S, -y * S) for x, y in g.params["points"]]), FRAME_CLEAR)
    green = st.tint("Tracking green", TRACKING_GREEN, 0.5)
    frame = b.tube(
        "Green tracking frame",
        [(x, y, hm + FRAME_LIFT) for x, y in ring],
        FRAME_R,
        green,
        root_of[mover.id],
    )
    frame.data.splines[0].use_cyclic_u = True
    # Reference star on top of the target.
    ht = heights[target.id]
    tx, ty = xy(target.track[0]["x"], target.track[0]["y"])
    star_pts = []
    for i in range(10):
        r = STAR_R if i % 2 == 0 else STAR_R * STAR_INNER
        a = math.pi / 2 + i * math.pi / 5
        star_pts.append((tx + r * math.cos(a), ty + r * math.sin(a)))
    star = _solid_prism("Red reference star", star_pts, ht + STAR_Z[0], ht + STAR_Z[1],
                        st.tint("Reference star red", (214, 18, 18), 0.45), None)  # fmt: skip

    # Swept footprint of the mover and its frame, plus every resting object.
    caps = swept_capsules(rec)
    for e in objs:
        if e.role != "task":
            pts = local_outline(e)
            rad = e.geom.params["r"] if pts is None else max(math.hypot(*q) for q in pts)
            px, py = xy(e.track[0]["x"], e.track[0]["y"])
            caps.append((px, py, px, py, rad * S))
    removed = clear_props(caps)

    anchors = {}
    for e in objs:
        s = e.track
        h = heights[e.id]
        dy = 0.0
        if e.id == target.id:
            # Off the star (which hides the centre): towards the camera, inside the outline.
            dy = 0.75 * e.attrs["inradius"] * S

        def anchor(f: int, s=s, h=h, dy=dy) -> tuple[float, float, float]:
            x, y = xy(s[f]["x"], s[f]["y"])
            return (x, y - dy, h / 2)

        anchors[e.id] = anchor
    # The frame's anchor: the outline point with the largest x, on the tube's centre line.
    fx, fy = max(ring, key=lambda q: q[0])
    ms = mover.track
    anchors["border"] = lambda f: (xy(ms[f]["x"], ms[f]["y"])[0] + fx,
                                   xy(ms[f]["x"], ms[f]["y"])[1] + fy, hm + FRAME_LIFT)  # fmt: skip
    anchors["star"] = lambda f: (tx, ty, ht + STAR_Z[1])
    entity_objects = {e.id: [root_of[e.id]] for e in objs}
    entity_objects["border"] = [frame]
    entity_objects["star"] = [star]
    identity_objects = {
        e.id: [o for o in root_of[e.id].children_recursive if o.name.startswith(PAINTED)]
        for e in objs
    }
    identity_objects["border"] = [frame]
    identity_objects["star"] = [star]
    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=identity_objects,
        audit={
            "card": CARD,
            # The task cues; object colours are not part of the task and the source palette
            # has near-duplicates (min pair distance 18.8 RGB over the 10,000 clips).
            "identity_entities": ["border", "star"],
            "camera_plane": audit.get("camera_plane"),
            "frame_radius": FRAME_R,
            "star_radius": STAR_R,
            "props_removed": removed,
            "hdri": audit.get("hdri"),
        },
        state_key=lambda f: f"{ms[f]['x']:.2f}",
    )
