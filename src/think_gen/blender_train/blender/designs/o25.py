"""O-25 training design: the eval "Separate LEGO brick assembly" (card ``O-25-S1``,
``lego_assembly``).

Transferred from ``review_motion.lego_assembly`` plus its closure repairs: wood LEGO
worktable, every brick a separate moulded ABS body (two side walls, two end walls and a
top plate around an open underside, moulded studs with a "BRICK" stamp) so bodies never
fuse, the eval LEGO colour table, the "BRICK ASSEMBLY" instruction booklet, a green
destination guide outlining the incoming brick's footprint at its seat height (closure
r1: raised to the seat, 0.035 bevel), an orthographic camera fitted to every brick over
every frame with a 0.055 margin (closure ``fit_objects``), the ``art_studio_2k`` studio
light plus the close-up softbox. Scale 0.53 world units per stud, 1.2 studs per brick.

The brick contract comes from the parameters (the eval recovered static parts, incoming
part and a tracked trajectory from each bench video; ``recover_modular.py``):

* static parts = every ``objects`` entry with ``is_new`` false, at ``position`` (studs x,
  studs y, plates z; 3 plates per brick) with ``size``; the incoming part = the ``is_new``
  brick, seated at its ``position``;
* the eval's poses were per-frame tracks; here they are keyframes from the record's timing
  (source: moves on frames 8..27 with smoothstep): lift (8..12), carry (12..23, smoothstep)
  above the model, lower (23..27), seated from frame 27;
* the camera looks from the training source's side (+x, +y of the grid; the eval's
  ``camera_backward_world`` was calibrated on the bench videos, which are drawn from the
  mirrored side), so the model is on the right and the start on the left, as the prompt
  says.

Deviations from the eval card, each for a stated reason:

* **Start on a parts card** (eval flag ``render_missing_element`` on 5/5 bench samples: no
  incoming brick or callout in the first frame, the brick appeared mid-air). The brick
  starts on a white parts card up and left of the model (the source callout's quarter;
  :func:`start_grid`), printed like the callout ("2x4  x1"); the booklet lies above it. Not
  at the source's fixed canvas spot: that left a wide empty band and shrank the bricks
  (o25-probe1: a 1x1 cue spanned 18 px at 512^2).
* **Guide as a wire box** (eval flag ``render_extra_cue``: green outline plus a vertical
  guide pane next to the model). The v8 prompt names the cue, so it stays, as the eval's
  green outline completed to the 12 edges of the destination box (the source's red dashed
  wire box); the rails / guide pane of the eval fixture are not built.
* **Baseplate.** 7,579 of the 10,000 new bricks go on the table beside the model, not on a
  brick; on a bare table they would not attach to anything. The model stands on a grey
  LEGO baseplate (model footprint plus one stud), so every brick seats on studs.
* **Orange** is not in the eval colour table (no bench sample had it); 21 % of training
  bricks are orange: LEGO bright orange (232, 112, 24). Black (4 new bricks) uses the
  eval's black.
* The source's selection glow, red arrow, dashed wire box, step badge and frame are
  diagram furniture; the arrow's job (where to attach) is done by the green guide, which,
  like the arrow and wire box, goes away on frame 18.
"""

from __future__ import annotations

import json

from think_gen.blender_train.record import TaskRecord

FAMILY = "O-25"
VERSION = "o25-v3"
CARD = "O-25-S1"
S = 0.53  # world units per stud (eval)
BRICK_H = 1.2 * S  # one brick (3 plates)
PLATE_T = 0.1  # baseplate thickness
BASE_Z = PLATE_T + 0.02  # brick bottoms on the baseplate (eval adds 0.02 above the table)
TABLE_Z = 0.02 + 0.025  # loose brick bottom on the parts card
START_GAP = 1.0  # screen offset (studs) of the parts card from the model, up and left
CARD_CLEAR = 0.3  # world gap between the parts card and the baseplate
LIFT0, CARRY0, CARRY1, SEAT = 8, 12, 23, 27
CUE_END = 18
CLEAR = 0.45  # carry height above the tallest brick top
COLORS = {
    "red": (202, 29, 23),
    "blue": (27, 81, 175),
    "black": (29, 32, 35),
    "white": (221, 220, 207),
    "yellow": (239, 184, 21),
    "green": (36, 141, 66),
    "orange": (232, 112, 24),
}
PROMPT_RULES = [
    (
        "a partial model on the right and a brick on the left in a callout box",
        "a partially built LEGO model on a baseplate on the right and a loose LEGO brick on "
        "the left on a parts card",
    ),
    ("at the position indicated by the red arrow", "at the position outlined in green"),
    ("from the callout to its destination", "from the parts card to its destination"),
]


def bricks(scene: dict) -> list[dict]:
    """Static parts and the incoming part (last) in world units: min corner and size."""
    out = []
    for b in scene["bricks"]:
        x, y, z = b["position"]
        w, d, h = b["size"]
        out.append(
            {
                "corner": (x * S, -y * S, BASE_Z + z / 3 * BRICK_H),
                "size": (w * S, d * S, h / 3 * BRICK_H),
                "studs": (int(w), int(d)),
                "color": b["color"],
                "is_new": b["is_new"],
                "brick_type": b["brick_type"],
            }
        )
    out.sort(key=lambda q: q["is_new"])
    return out


def card_size(new_size: list) -> tuple[float, float]:
    """World size of the parts card under a brick of ``new_size`` studs."""
    return max(new_size[0] * S + 0.7, 1.6), new_size[1] * S + 1.0


def start_grid(scene: dict) -> tuple[float, float]:
    """Grid centre of the incoming brick at the start: up and left of the model on screen
    (screen axes a = x - y right, b = x + y down), the source callout's quarter; moved
    further left until its card clears the baseplate. A diagonal placement keeps the frame
    square, so bricks stay large at 512^2 (a row placement shrank 1x1 cues to 18 px)."""
    corners = [
        (x, y)
        for q in scene["bricks"]
        for x in (q["position"][0], q["position"][0] + q["size"][0])
        for y in (q["position"][1], q["position"][1] + q["size"][1])
    ]
    a = [x - y for x, y in corners]
    bb = [x + y for x, y in corners]
    new = next(q for q in scene["bricks"] if q["is_new"])
    w, d, _ = new["size"]
    sa = min(a) - (w + d) / 2 - START_GAP
    sb = min(bb) - (w + d) / 2 - 2 * START_GAP
    px0, py0, px1, py1 = baseplate(scene)
    cw, cd = card_size(new["size"])
    for _ in range(80):
        gx, gy = (sa + sb) / 2, (sb - sa) / 2
        cx, cy = gx * S, -gy * S
        if (cx + cw / 2 < px0 - CARD_CLEAR or cx - cw / 2 > px1 + CARD_CLEAR
                or cy + cd / 2 < py0 - CARD_CLEAR or cy - cd / 2 > py1 + CARD_CLEAR):  # fmt: skip
            break
        sa -= 0.5
    return (gx, gy)


def start_corner(scene: dict, new: dict) -> tuple[float, float, float]:
    """World min corner of the incoming brick on the parts card."""
    w, d, _ = new["size"]
    gx, gy = start_grid(scene)
    return (gx * S - w / 2, -gy * S + d / 2, TABLE_Z)


def motion(scene: dict, f: int) -> tuple[float, float, float]:
    """Incoming brick root location (its eval root corner: min x, max y, bottom) at ``f``."""
    bs = bricks(scene)
    new = bs[-1]
    x0, y0, z0 = start_corner(scene, new)
    x1, y1, z1 = new["corner"][0], new["corner"][1], new["corner"][2]
    top = max([q["corner"][2] + q["size"][2] for q in bs[:-1]] + [z1, z0])
    zc = top + CLEAR
    if f <= LIFT0:
        return (x0, y0, z0)
    if f <= CARRY0:
        return (x0, y0, z0 + (zc - z0) * (f - LIFT0) / (CARRY0 - LIFT0))
    if f <= CARRY1:
        u = (f - CARRY0) / (CARRY1 - CARRY0)
        u = u * u * (3 - 2 * u)
        return (x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, zc)
    if f <= SEAT:
        return (x1, y1, zc + (z1 - zc) * (f - CARRY1) / (SEAT - CARRY1))
    return (x1, y1, z1)


def baseplate(scene: dict) -> tuple[float, float, float, float]:
    """Baseplate rectangle (x0, y0, x1, y1) in world units: model footprint + one stud."""
    xs, ys = [], []
    for b in scene["bricks"]:
        x, y, _ = b["position"]
        w, d, _ = b["size"]
        xs += [x, x + w]
        ys += [y, y + d]
    return ((min(xs) - 1) * S, -(max(ys) + 1) * S, (max(xs) + 1) * S, -(min(ys) - 1) * S)


def build(rec: TaskRecord, ctx):  # noqa: ANN001, ANN201 - Blender types
    """Build the scene for one record."""
    if "excluded_d6" in rec.flags:
        raise ValueError(f"{rec.clip_id}: excluded by the D6 register ({rec.flags})")
    import bpy
    import render_any as ra
    import render_designs as b
    import stage as st
    from closure_repairs import fit_objects
    from mathutils import Vector
    from review_objects import rectangle, table

    from think_gen.blender_train.blender.common import Built, phrase_map

    sc = rec.scene
    m = st.mats()
    table(m, "LEGO worktable")
    bs = bricks(sc)
    roots = []

    def make_brick(name: str, q: dict) -> bpy.types.Object:
        w, depth, h = q["size"]
        mat = st.tint("Molded LEGO ABS", COLORS[q["color"]], 0.28)
        root = b.root(name)
        for x in [0.055, w - 0.055]:
            b.box("LEGO side wall", (x, -depth / 2, h / 2), (0.09, depth - 0.025, h - 0.025),
                  mat, root, bevel=0.012)  # fmt: skip
        for y in [-0.055, -depth + 0.055]:
            b.box("LEGO end wall", (w / 2, y, h / 2), (w - 0.18, 0.09, h - 0.025), mat, root,
                  bevel=0.012)  # fmt: skip
        b.box("LEGO top plate", (w / 2, -depth / 2, h - 0.065), (w - 0.025, depth - 0.025, 0.11),
              mat, root, bevel=0.013)  # fmt: skip
        for ix in range(q["studs"][0]):
            for iy in range(q["studs"][1]):
                b.cyl("Molded LEGO stud", ((ix + 0.5) * S, -(iy + 0.5) * S, h + 0.035), 0.145,
                      0.085, mat, root)  # fmt: skip
                b.text("Stud mold stamp", "BRICK", ((ix + 0.5) * S, -(iy + 0.5) * S, h + 0.080),
                       0.037, mat, root)  # fmt: skip
        return root

    for i, q in enumerate(bs[:-1]):
        r = make_brick(f"Separate LEGO brick base_{i}", q)
        r.location = q["corner"]
        roots.append(r)
    new = bs[-1]
    incoming = make_brick("Separate LEGO brick incoming", new)
    roots.append(incoming)
    for f in range(rec.frames):
        incoming.location = motion(sc, f)
        incoming.keyframe_insert("location", frame=f + 1)
    # Baseplate with studs.
    x0, y0, x1, y1 = baseplate(sc)
    grey = st.tint("LEGO baseplate grey", (160, 165, 169), 0.4)
    plate = b.box("LEGO baseplate", ((x0 + x1) / 2, (y0 + y1) / 2, 0.02 + PLATE_T / 2),
                  (x1 - x0, y1 - y0, PLATE_T), grey, bevel=0.01)  # fmt: skip
    occupied = set()
    for q in bs[:-1]:
        if q["corner"][2] <= BASE_Z + 1e-6:
            px, py = round(q["corner"][0] / S), round(-q["corner"][1] / S)
            sw, sd = q["studs"]
            occupied |= {(px + i, py + j) for i in range(sw) for j in range(sd)}
    for px in range(round(x0 / S), round(x1 / S)):
        for py in range(round(-y1 / S), round(-y0 / S)):
            if (px, py) not in occupied:
                b.cyl("Baseplate stud", ((px + 0.5) * S, -(py + 0.5) * S, BASE_Z + 0.035),
                      0.145, 0.07, grey)  # fmt: skip
    # Parts card under the start, printed like the source callout, and the booklet.
    sx, sy, _ = start_corner(sc, new)
    w, d, _ = new["size"]
    card_c = (sx + w / 2, sy - d / 2)
    card_w, card_d = card_size(new["studs"])
    card = b.box("Parts callout card", (*card_c, 0.0325), (card_w, card_d, 0.025), m["paperwhite"],
          bevel=0.006)  # fmt: skip
    b.text("Parts card label", f"{new['brick_type']}  x1",
           (card_c[0], card_c[1] - d / 2 - 0.3, 0.047), 0.2, m["black"])  # fmt: skip
    off = (card_w + card_d) / 4 + 1.0  # screen-up of the card (world -x, +y)
    bk = (card_c[0] - off, card_c[1] + off)
    booklet = b.box("Building instruction booklet", (*bk, 0.05), (2.3, 1.4, 0.10), m["paperwhite"],
          bevel=0.03)  # fmt: skip
    b.text("Instruction cover", "BRICK ASSEMBLY", (*bk, 0.11), 0.14, m["black"])
    # Destination guide: the eval's green outline (closure r1: at the seat, 0.035 bevel),
    # completed to the 12 edges of the destination box as the source's wire box is, so the
    # cue stays visible when the seat lies behind a model brick (o25-probe1/2: a ground-level
    # outline behind a brick showed 18 px).
    nx, ny, nz = new["corner"]
    gx, gy = nx + w / 2, ny - d / 2
    h = new["size"][2]
    guide = b.root("Assembly destination guide")
    z0, z1 = nz + 0.1, nz + h + 0.05
    for z in (z0, z1):
        b.tube("Destination guide outline", rectangle(gx, gy, w, d, z), 0.035, m["green"], guide)
    for ex in (gx - w / 2, gx + w / 2):
        for ey in (gy - d / 2, gy + d / 2):
            b.tube("Destination guide edge", [(ex, ey, z0), (ex, ey, z1)], 0.035, m["green"],
                   guide)  # fmt: skip
    gz = z1
    ent_guide = rec.entity("dest_wire")
    prev = None
    for f in range(rec.frames):
        v = bool(ent_guide.state(f).get("visible", True))
        if v != prev:
            for o in guide.children:
                ra.set_visible(o, v, f + 1)
            prev = v
    # Camera: the source's view direction, fitted to all bricks over all frames.
    back = Vector((1.0, -1.0, 1.0)).normalized()
    target = Vector(((x0 + x1) / 2, (y0 + y1) / 2, 0.5))
    cam = b.camera(tuple(target + back * 30), tuple(target), 50)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 4.0
    cam.data.clip_end = 300
    bpy.context.view_layer.update()
    bpy.data.objects["LEGO worktable"].location.xy = (
        ((x0 + x1) / 2 + card_c[0]) / 2,
        ((y0 + y1) / 2 + card_c[1]) / 2,
    )
    fit = fit_objects(cam, roots + [plate, card, booklet, guide], rec.frames)
    rng = ctx.rng("light")
    b.studio("art_studio_2k.hdr", 0.65 * (1 + rng.uniform(-0.08, 0.08)))
    b.area("Close-up softbox", (0, -3, 10), 1500 * (1 + rng.uniform(-0.08, 0.08)), 8,
           (0, 0, 0), (1, 0.97, 0.92))  # fmt: skip
    scene = bpy.context.scene
    for ob in scene.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT"
    bpy.context.view_layer.update()

    def seen(points: list, mine: set, frame: int) -> list:
        """The points not hidden from the (orthographic) camera by another object."""
        scene.frame_set(frame + 1)
        dg = bpy.context.evaluated_depsgraph_get()
        out = []
        for q in points:
            hit, _, _, _, ob, _ = scene.ray_cast(dg, Vector(q) + back * 0.08, back)
            if not hit or ob.name in mine:
                out.append(q)
        scene.frame_set(1)
        return out

    # Guide anchor: a point of the outline the camera sees on frame 0 (the guide is the
    # destination cue; part of it may stand behind taller model bricks). Taken from the
    # parameters' seat; fully hidden -> nearest-camera corner, and the verifier fails it.
    ring = []
    for t in range(40):
        u = t / 10
        k, r = int(u), u - int(u)
        cx = [gx - w / 2, gx + w / 2, gx + w / 2, gx - w / 2, gx - w / 2]
        cy = [gy - d / 2, gy - d / 2, gy + d / 2, gy + d / 2, gy - d / 2]
        ring.append((cx[k] + (cx[k + 1] - cx[k]) * r, cy[k] + (cy[k + 1] - cy[k]) * r, gz))
    corner = (gx + w / 2, gy - d / 2, gz)
    vis = seen(ring, {o.name for o in guide.children}, 0)
    guide_anchor = min(vis, key=lambda q: (q[0] - corner[0]) ** 2 + (q[1] - corner[1]) ** 2,
                       default=corner)  # fmt: skip
    mine = {o.name for o in [incoming, *incoming.children_recursive]}
    nx1, ny1, nz1 = new["corner"]
    top_pts = [
        (nx1 + w * i / 4, ny1 - d * j / 4, nz1 + h) for i in range(1, 4) for j in range(1, 4)
    ]
    seat_vis = seen(top_pts, mine, SEAT)
    seat_pt = min(seat_vis, key=lambda q: (q[0] - nx1 - w / 2) ** 2 + (q[1] - ny1 + d / 2) ** 2,
                  default=(nx1 + w / 2, ny1 - d / 2, nz1 + h))  # fmt: skip

    def anchor(f: int) -> tuple[float, float, float]:
        # Top centre of the incoming brick: the parts card before the lift and the seat from
        # the parameters once placed; in flight, the keyed path.
        if f <= LIFT0:
            x, y, z = start_corner(sc, new)
        elif f >= SEAT:
            return seat_pt  # a top-face point the camera sees once seated
        else:
            x, y, z = motion(sc, f)
        return (x + w / 2, y - d / 2, z + h)

    return Built(
        camera=cam,
        entity_objects={"incoming_top": [incoming], "dest_wire": [guide]},
        anchors={
            "incoming_top": anchor,
            "dest_wire": lambda f: guide_anchor,
        },
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            "card": CARD,
            "identity_entities": [],
            "scale": S,
            "baseplate": [x0, y0, x1, y1],
            "camera_backward": list(back),
            "ortho_scale": cam.data.ortho_scale,
            "fit": fit,
            "guide_points_seen": f"{len(vis)}/{len(ring)}",
            "seat_top_points_seen": f"{len(seat_vis)}/{len(top_pts)}",
            "hdri": "art_studio_2k.hdr",
        },
        state_key=lambda f: json.dumps(
            [motion(sc, f), bool(ent_guide.state(f).get("visible", True))]
        ),
    )
