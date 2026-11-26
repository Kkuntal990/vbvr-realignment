"""G-2 training design (new, no bench samples): two pick-and-place arms swap two tea tins.

**Task.** 3-6 objects (hexagon, square, triangle, "cylinder" = a 2 x 1.58 rectangle,
circle; six colours; one size per count) stand in a row at fixed slots. The two named
partners hold for 6 frames, slide straight towards each other's slot at constant speed
(frames 6-24), passing through every object between them and through each other, and stay.

**Three candidate concepts** (plan 6.3, step 2):

1. *Books on a bookshop display* (the Appendix B seed, setting S06). Rejected: every book
   is a rectangle, so the five shape classes - the only thing that tells two same-coloured
   objects apart (1,676 of 10,000 swaps involve a same-coloured partner) - are lost; and a
   book cannot move itself, while the brief forbids hands: nothing would credibly move it.
2. *Self-driving delivery robots swapping parking bays.* Rejected: credible movers, but a
   vehicle's kind would only stand in for the shape class, the swap takes 1.2 s (vehicles
   would need 10-30 m/s) and G-1 already uses a drive-base robot.
3. *Tea-caddy packing cell with two SCARA pick-and-place arms.* Tins really come with round,
   square, hexagonal, triangular and rectangular footprints, in any lacquer colour, so the
   source's shape and colour carry over literally (a "cylinder" is drawn as a cylinder's
   side view, a 2 x 1.58 rectangle, so it is the rectangular caddy). Swapping two tins in a
   kitting row is a routine pick-and-place job, and SCARA arms do a pick-move-place in
   about a second, the source's timing. Two arms are needed because both partners move at
   once, and they work at two heights so they can pass: arm A, a ceiling-type SCARA hung
   from the cell's overhead beam, lifts the left partner over the row on its Z slide; arm
   B, a table-mounted Z-column SCARA behind the row, carries the right partner just above
   the table through a lane behind the row, under arm A's links. Supported by the arms,
   moved by them, set down at the slot: physically sound.

Chosen: 3. **Separation check** against the 50 Out-of-Domain cards (``cards.json``),
especially the order/sorting ones: G-174 (ceramic prep bowls, kitchen counter), G-161
(cake-tin order sizing, ``bakeware``), G-219 (coffee mugs), O-65 (plush animals), O-5 /
O-58-O-61 (toy silhouettes, iced shortbread, climbing holds), G-135 (parcel boxes on a
warehouse floor) and O-22 (gantry crane pickup): none uses lidded tea caddies, a packing
table or SCARA arms. The In-Domain G-3 port uses an overhead gantry over bakeware.

**Scene.** A tea company's packing room: a stainless packing table with a grey anti-slip
mat; the tins stand in a row at the record's slots (body and lid in the record colour,
rolled lid seam, cream paper label band, tinplate foot bead); an aluminium cell frame (two
posts and an overhead beam) carrying white SCARA arm A (shoulder flange, two links, Z slide
with a chrome rod and a black vacuum cup); white SCARA arm B on a Z column behind the row.
Context (front band low and flat, back band outside arm B's sweep; never between camera and
row): flat-packed gift boxes, a digital scale, an order clipboard, a wooden tea chest with
a scoop, a tape dispenser, the robot controller with a green stack light, and a wall shelf
of kraft cartons. One softbox centred over the row; Standard view at ``EXPOSURE_EV``. The
camera is the same for every clip (fitted to the widest row, the lane and both arms).

**Motion (record x replayed exactly, the rest staged in the hold frames).** Frames 0-3: both
arms come from a fixed home behind the row (answer-blind: the home does not depend on the
swap) and their cups settle on the two lids. Frames 3-5 (the source holds): A lifts its tin
``LIFT_CLEAR`` above the row; B lifts ``B_LIFT`` and draws its tin straight back into the
lane. Frames 6-24: both tins follow the record x frame by frame (A over the row on the
row line, B in the lane). Frames 24-26: A lowers, B pushes back into the slot and sets down.
Frames 26-29: the arms return home. So A's path is the source's straight line (lifted), B's
is the shortest path that does not cross the row; both arrive on the source's frame.
Every frame is checked for collisions (``plan``) and a clip that would collide is refused.

Entities: ``obj_k`` -> tin k (identity part: its lid top). Anchors: lid-top centres from the
record x on the table (key frames are the first and last, when every tin stands on it).

Source defect ``swap_identical`` (320 clips): two identical tins change places; rendered as
recorded (the swap is visible while they move).
"""

from __future__ import annotations

import math

from think_gen.blender_train.record import TaskRecord

FAMILY = "G-2"
VERSION = "g2-v2"
# Timing and footprints copied from ``adapters/g2.py`` (the adapter package imports pyarrow,
# which Blender's Python lacks); ``tests/blender_train/test_g2.py`` asserts they agree.
MOVE_START, MOVE_END = 5, 24
HEX_R, CYL_H = 0.88, 0.79
S = 0.006  # world units per source px (1 unit = 10 cm; a size-71 tin is 8.5 cm across)
EXPOSURE_EV = -1.0
TIN_H = 2.0  # tin height / size (world: TIN_H * size * S)
LIFT_CLEAR = 0.32  # A's tin bottom above the row's lids while it travels
B_LIFT = 0.10  # B's tin bottom above the table while it travels
LANE_GAP = 0.06  # clearance between B's tin and the row in the back lane
CUP_H, STEM_B = 0.08, 0.30  # vacuum cup; B's short quill
LINK2_H, LINK1_H = 0.18, 0.22
LINK_W = 0.38  # link width (plan)
# Arm A: ceiling-type SCARA hanging from the cell's overhead beam; links at a fixed height,
# a long Z quill reaches down to the lids. Arm B: table-mounted Z-column SCARA behind the row.
BASE_A, BASE_B = (0.0, 1.0), (0.0, 3.0)
LINKS = {"A": (1.6, 1.6), "B": (2.0, 2.0)}
A_LINK2_Z = 3.0  # underside of arm A's link 2
BEAM_Z = A_LINK2_Z + LINK2_H + LINK1_H + 0.35  # underside of the overhead beam
POST_X, POST_Y = 3.3, 1.0  # the beam's two posts (table-mounted)
COLUMN_R = 0.34
COL_B_H = 1.85
HOME_A, HOME_B = (-0.8, 1.55), (0.8, 1.55)
HOME_A_DZ, HOME_B_DZ = 0.95, 0.10  # home cup height above the lids (A passes over B)
Z_HOUSING = 0.5  # arm A's Z slide housing under link 2
ROW_X = 2.2  # half-width of the widest row incl. its end tins (world units)
ELBOW_A, ELBOW_B = 1.0, -1.0
CAM_ELEV = 50.0
CAM_LENS = 50.0
FRAME_MARGIN = 0.04
PROMPT_RULES = [
    (
        "The scene contains multiple objects arranged in a horizontal line.",
        "The scene contains multiple tea tins arranged in a horizontal line on a packing "
        "table, with two pick-and-place robot arms behind them.",
    ),
    ("Keep all other objects unchanged.", "Keep all other tins unchanged."),
    ("objects from the left using shortest paths", "tins from the left using shortest paths"),
]


class Refused(ValueError):
    """The staged swap would collide; the clip is not rendered."""


def wx(x: float) -> float:
    """Source canvas x -> world x."""
    return (x - 512.0) * S


def footprint(shape: str, size: float) -> list[tuple[float, float]] | None:
    """Tin footprint in world units about its centre, counter-clockwise (None = circle).

    Canvas y is flipped (the triangle's apex points away from the camera, as it points up
    in the source).
    """
    s = size * S
    if shape == "circle":
        return None
    if shape == "square":
        return [(-s, -s), (s, -s), (s, s), (-s, s)]
    if shape == "cylinder":
        h = CYL_H * s
        return [(-s, -h), (s, -h), (s, h), (-s, h)]
    if shape == "triangle":
        return [(-s, -s), (s, -s), (0.0, s)]
    if shape == "hexagon":
        r = HEX_R * s
        return [
            (r * math.cos(math.radians(60 * k)), r * math.sin(math.radians(60 * k)))
            for k in range(6)
        ]
    raise ValueError(f"unknown G-2 shape {shape!r}")


def half_depth(shape: str, size: float) -> float:
    """Largest |y| of a footprint (world units)."""
    pts = footprint(shape, size)
    return size * S if pts is None else max(abs(p[1]) for p in pts)


def bound_r(shape: str, size: float) -> float:
    """Radius of the footprint's bounding circle (world units)."""
    pts = footprint(shape, size)
    return size * S if pts is None else max(math.hypot(*p) for p in pts)


def smooth(u: float) -> float:
    """Smoothstep on [0, 1]."""
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def ik(
    base: tuple[float, float], p: tuple[float, float], elbow: float, links: tuple[float, float]
) -> tuple[float, float]:
    """SCARA joint angles (shoulder yaw, elbow) reaching plan point ``p``; ``elbow`` +-1."""
    L1, L2 = links
    dx, dy = p[0] - base[0], p[1] - base[1]
    r = math.hypot(dx, dy)
    if not abs(L1 - L2) + 1e-3 < r < L1 + L2 - 1e-3:
        raise Refused(f"point {p} out of reach of base {base} (r={r:.3f})")
    c2 = (r * r - L1 * L1 - L2 * L2) / (2 * L1 * L2)
    t2 = elbow * math.acos(max(-1.0, min(1.0, c2)))
    t1 = math.atan2(dy, dx) - math.atan2(L2 * math.sin(t2), L1 + L2 * math.cos(t2))
    return t1, t2


def joints(
    base: tuple[float, float], t1: float, t2: float, links: tuple[float, float]
) -> tuple[tuple, tuple]:
    """Plan positions of the elbow and the tool for joint angles."""
    L1, L2 = links
    e = (base[0] + L1 * math.cos(t1), base[1] + L1 * math.sin(t1))
    t = (e[0] + L2 * math.cos(t1 + t2), e[1] + L2 * math.sin(t1 + t2))
    return e, t


def seg_dist(p: tuple, a: tuple, b: tuple) -> float:
    """Distance from point ``p`` to segment ``ab`` (plan)."""
    ax, ay = b[0] - a[0], b[1] - a[1]
    t = ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / max(ax * ax + ay * ay, 1e-12)
    t = min(max(t, 0.0), 1.0)
    return math.hypot(p[0] - a[0] - t * ax, p[1] - a[1] - t * ay)


def seg_seg(a: tuple, b: tuple, c: tuple, d: tuple) -> float:
    """Distance between segments ``ab`` and ``cd`` (plan)."""

    def cross(o, p, q):  # noqa: ANN001, ANN202
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])

    if (cross(a, b, c) * cross(a, b, d) < 0) and (cross(c, d, a) * cross(c, d, b) < 0):
        return 0.0
    return min(seg_dist(a, c, d), seg_dist(b, c, d), seg_dist(c, a, b), seg_dist(d, a, b))


def plan(rec: TaskRecord) -> dict:
    """Per-frame staging of the swap: tin positions, cup positions and joint angles.

    Returns ``{"tins": {eid: [(x, y, z_bottom)]}, "arms": {"A"|"B": [dict]}, "carried": ...}``
    and raises :class:`Refused` if any frame would collide or an arm cannot reach.
    """
    sc = rec.scene
    i, j = sc["swap"]
    left, right = (i, j) if i < j else (j, i)
    size = float(sc["size"])
    ents = {e.id: e for e in rec.entities}
    shapes = {e.id: e.attrs["shape"] for e in rec.entities}
    T = TIN_H * size * S
    lane = max(half_depth(shapes[f"obj_{left}"], size), half_depth(shapes[f"obj_{right}"], size))
    rowd = max(half_depth(sh, size) for sh in shapes.values())
    w = rowd + lane + LANE_GAP  # B's lane: centre line behind the row
    frames = rec.frames
    tins = {}
    for e in rec.entities:
        tins[e.id] = [(wx(e.track[f]["x"]), 0.0, 0.0) for f in range(frames)]
    pa, pb = f"obj_{left}", f"obj_{right}"
    xa = [wx(ents[pa].track[f]["x"]) for f in range(frames)]
    xb = [wx(ents[pb].track[f]["x"]) for f in range(frames)]
    z_a_top = T + LIFT_CLEAR
    arms = {"A": [], "B": []}
    for f in range(frames):
        # --- A: lift over the row on the row line
        if f <= 3:
            u = smooth(f / 2.0)
            cup = (
                HOME_A[0] + (xa[0] - HOME_A[0]) * u,
                HOME_A[1] * (1 - u),
                T + HOME_A_DZ * (1 - smooth((f - 1) / 2.0)),
            )
            za = 0.0
        elif f <= 26:
            if f <= MOVE_START:
                za = z_a_top * smooth((f - 3) / 2.0)
            elif f < MOVE_END - 1:
                za = z_a_top
            elif f == MOVE_END - 1:  # last travel frame: just above the neighbouring lids
                za = min(z_a_top, T + 0.06)
            elif f == MOVE_END:  # over its slot, which is free: descending
                za = 0.45 * T
            else:  # set down, before arm B swings back past it
                za = 0.0
            cup = (xa[f], 0.0, za + T)
        else:
            u = smooth((f - 26) / 2.0)
            cup = (
                xa[f] + (HOME_A[0] - xa[f]) * smooth((f - 27) / 2.0),
                HOME_A[1] * smooth((f - 27) / 2.0),
                T + HOME_A_DZ * u,
            )
            za = 0.0
        if 3 <= f <= 26:
            tins[pa][f] = (xa[f], 0.0, za)
        arms["A"].append({"cup": cup})
        # --- B: draw back into the lane just above the table; it returns into the slot one
        # frame after arm A has set its tin down (frames 25-27) and goes home in two frames.
        if f <= 3:
            u = smooth(f / 2.0)
            cup = (
                HOME_B[0] + (xb[0] - HOME_B[0]) * u,
                HOME_B[1] * (1 - u),
                T + HOME_B_DZ * (1 - smooth((f - 1) / 2.0)),
            )
            tb = None
        elif f <= 27:
            if f <= MOVE_START:
                y = w * smooth((f - 3) / 2.0)
                z = B_LIFT * smooth(f - 3.0)
            elif f <= MOVE_END + 1:
                y, z = w, B_LIFT
            else:
                y = w * (1 - smooth((f - MOVE_END - 1) / 2.0))
                z = B_LIFT * (1 - smooth(f - MOVE_END - 2.0))
            tb = (xb[f], y, z)
            cup = (xb[f], y, z + T)
        else:
            u = smooth((f - 27) / 2.0)
            cup = (
                xb[f] + (HOME_B[0] - xb[f]) * u,
                HOME_B[1] * u,
                T + HOME_B_DZ,
            )
            tb = None
        if tb is not None:
            tins[pb][f] = tb
        arms["B"].append({"cup": cup})
    # Joint angles and link heights. A's links hang at a fixed height under the beam; B's
    # whole arm rides its column so that its short quill reaches the lid.
    for name, base, elbow in (("A", BASE_A, ELBOW_A), ("B", BASE_B, ELBOW_B)):
        for st in arms[name]:
            t1, t2 = ik(base, st["cup"][:2], elbow, LINKS[name])
            e, t = joints(base, t1, t2, LINKS[name])
            z2 = A_LINK2_Z if name == "A" else st["cup"][2] + CUP_H + STEM_B  # link-2 underside
            st.update(
                t1=t1,
                t2=t2,
                elbow=e,
                tool=t,
                z_link2=z2,
                z_carriage=z2 + LINK2_H,
                z_top=z2 + LINK2_H + LINK1_H,
            )
    _check(rec, tins, arms, T, size, shapes, pa, pb)
    return {"tins": tins, "arms": arms, "carried": {"A": pa, "B": pb}, "T": T, "lane": w}


def _check(rec, tins, arms, T, size, shapes, pa, pb) -> None:  # noqa: ANN001, C901
    """Refuse the clip if any two solids meet on any frame."""
    half_w = LINK_W / 2
    for f in range(rec.frames):
        a, b = arms["A"][f], arms["B"][f]
        if a["z_link2"] < max(b["z_top"], COL_B_H) + 0.03:
            raise Refused(f"frame {f}: arm A's links not above arm B and its column")
        if b["z_carriage"] + LINK1_H > COL_B_H:
            raise Refused(f"frame {f}: arm B's carriage above its column")
        if a["cup"][2] + CUP_H + 0.08 > A_LINK2_Z - Z_HOUSING - 0.1:
            raise Refused(f"frame {f}: arm A's rod retracted into its Z slide")
        segs_b = [(BASE_B, b["elbow"]), (b["elbow"], b["tool"])]
        for s0, s1 in segs_b:
            for post in ((-POST_X, POST_Y), (POST_X, POST_Y)):
                if seg_dist(post, s0, s1) < COLUMN_R + half_w + 0.03:
                    raise Refused(f"frame {f}: arm B meets a beam post")
        # Tins: every pair of tins apart in plan or in height.
        ids = list(tins)
        for k, e1 in enumerate(ids):
            x1, y1, z1 = tins[e1][f]
            for e2 in ids[k + 1 :]:
                x2, y2, z2 = tins[e2][f]
                apart_z = z1 >= z2 + T + 0.01 or z2 >= z1 + T + 0.01
                if not apart_z and _overlap(shapes[e1], (x1, y1), shapes[e2], (x2, y2), size):
                    raise Refused(f"frame {f}: {e1} meets {e2}")
        # Arm B's links vs arm A's carried tin (A's tin is the only thing in B's height band).
        xa, ya, za = tins[pa][f]
        if za + T > b["z_link2"] - 0.02 and za < b["z_top"]:
            poly = _poly(shapes[pa], size, (xa, ya))
            for s0, s1 in segs_b:
                gap = min(
                    seg_seg(s0, s1, poly[k], poly[(k + 1) % len(poly)]) for k in range(len(poly))
                )
                if gap < half_w + 0.02 or _dist_to_poly(s0, shapes[pa], (xa, ya), size) == 0:
                    raise Refused(f"frame {f}: arm B's link meets the lifted tin")
        # Arm B's quill and cup (vertical, at its tool, from its cup to its links) vs A's tin.
        qb = b["tool"]
        if za + T > b["cup"][2] and za < b["z_link2"]:
            if _dist_to_poly(qb, shapes[pa], (xa, ya), size) < 0.13 + 0.02:
                raise Refused(f"frame {f}: arm B's quill meets the lifted tin")
        # Arm A's quill (vertical, at its tool, from its cup up to its links) vs B's tin
        # and B's links.
        qa = a["tool"]
        xb, yb, zb = tins[pb][f]
        if zb + T > a["cup"][2] and _dist_to_poly(qa, shapes[pb], (xb, yb), size) < 0.06:
            raise Refused(f"frame {f}: arm A's quill meets tin {pb}")
        for s0, s1 in segs_b:
            if seg_dist(qa, s0, s1) < half_w + 0.06 and b["z_top"] > a["cup"][2]:
                raise Refused(f"frame {f}: arm A's quill meets arm B's link")


def _dist_to_poly(p: tuple, shape: str, c: tuple, size: float) -> float:
    """Plan distance from ``p`` to a footprint (0 inside)."""
    poly = _poly(shape, size, c)
    inside = all(
        (poly[(k + 1) % len(poly)][0] - poly[k][0]) * (p[1] - poly[k][1])
        - (poly[(k + 1) % len(poly)][1] - poly[k][1]) * (p[0] - poly[k][0])
        >= 0
        for k in range(len(poly))
    )
    if inside:
        return 0.0
    return min(seg_dist(p, poly[k], poly[(k + 1) % len(poly)]) for k in range(len(poly)))


def _poly(shape: str, size: float, c: tuple[float, float]) -> list[tuple[float, float]]:
    pts = footprint(shape, size)
    if pts is None:
        r = size * S
        pts = [
            (r * math.cos(k * math.tau / 24), r * math.sin(k * math.tau / 24)) for k in range(24)
        ]
    return [(x + c[0], y + c[1]) for x, y in pts]


def _overlap(sa: str, ca: tuple, sb: str, cb: tuple, size: float) -> bool:
    """Separating-axis test of two convex footprints (touching does not count)."""
    a, b = _poly(sa, size, ca), _poly(sb, size, cb)
    for poly in (a, b):
        for k in range(len(poly)):
            (x0, y0), (x1, y1) = poly[k], poly[(k + 1) % len(poly)]
            nx, ny = y1 - y0, x0 - x1
            pa = [nx * x + ny * y for x, y in a]
            pb = [nx * x + ny * y for x, y in b]
            if max(pa) <= min(pb) + 1e-9 or max(pb) <= min(pa) + 1e-9:
                return False
    return True


def offset_polygon(pts: list[tuple[float, float]], d: float) -> list[tuple[float, float]]:
    """Counter-clockwise convex polygon with every edge moved outward by ``d`` (mitred)."""
    n = len(pts)
    lines = []
    for k in range(n):
        (x0, y0), (x1, y1) = pts[k], pts[(k + 1) % n]
        ex, ey = x1 - x0, y1 - y0
        ln = math.hypot(ex, ey)
        lines.append(((x0 + ey / ln * d, y0 - ex / ln * d), (ex, ey)))
    out = []
    for k in range(n):
        (p, u), (q, v) = lines[k - 1], lines[k]
        den = u[0] * v[1] - u[1] * v[0]
        t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / den
        out.append((p[0] + u[0] * t, p[1] + u[1] * t))
    return out


def _slab(name, shape, size, d, z0, z1, material, parent):  # noqa: ANN001, ANN202
    """A prism of the tin footprint grown by ``d`` (world units) between z0 and z1."""
    import kits as K
    import render_designs as b

    pts = footprint(shape, size)
    if pts is None:
        return b.cyl(
            name, (0, 0, (z0 + z1) / 2), size * S + d, z1 - z0, material, parent, vertices=64
        )
    return K.prism(name, list(reversed(offset_polygon(pts, d))), z0, z1, material, parent)


def tea_tin(name, shape, size, T, paint, m, parent=None):  # noqa: ANN001, ANN201
    """A lacquered tea caddy: foot bead, painted body, paper label band, lid with a rolled
    seam and a flat lid top (the identity part). Returns (root, lid_top)."""
    import render_designs as b

    root = b.root(name, parent=parent)
    tinplate = b.mat("Tinplate bead", (186, 188, 186), 0.35, 0.8)
    label = b.mat("Caddy label paper", (232, 222, 196), 0.85, noise=0.1)
    seam = b.mat("Lid seam shadow", (40, 38, 36), 0.6)
    _slab(f"{name} foot bead", shape, size, 0.008, 0.0, 0.035, tinplate, root)
    _slab(f"{name} body", shape, size, 0.0, 0.03, T - 0.12, paint, root)
    _slab(f"{name} label band", shape, size, 0.005, 0.30 * T, 0.64 * T, label, root)
    _slab(f"{name} lid seam", shape, size, 0.02, T - 0.135, T - 0.118, seam, root)
    _slab(f"{name} lid", shape, size, 0.016, T - 0.12, T - 0.006, paint, root)
    top = _slab(f"{name} lid top", shape, size, -0.035, T - 0.008, T, paint, root)
    return root, top


def scara(name, links, m, col_h=None):  # noqa: ANN001, ANN201
    """A SCARA arm: shoulder (a Z column for a table arm, a beam flange for the hanging arm),
    link 1, link 2 with its tool housing, and the Z part that carries the vacuum cup. Moving
    parts are posed per frame by the caller."""
    import render_designs as b

    l1_len, l2_len = links
    white = b.mat("Robot white", (226, 228, 226), 0.45)
    grey = b.mat("Robot joint grey", (70, 74, 80), 0.45, 0.3)
    rubber = b.mat("Vacuum cup rubber", (24, 24, 26), 0.75)
    hose = b.mat("Hose blue", (40, 90, 160), 0.5)
    base = b.root(f"{name} base")
    if col_h is not None:
        b.box(f"{name} base plate", (0, 0, 0.05), (1.0, 1.0, 0.1), grey, base, bevel=0.02)
        b.box(f"{name} column", (0, 0, col_h / 2), (0.56, 0.56, col_h), white, base, bevel=0.04)
        b.box(
            f"{name} column slot",
            (0, -0.285, col_h / 2),
            (0.12, 0.02, col_h - 0.3),
            grey,
            base,
            bevel=0,
        )
        b.box(
            f"{name} column cap", (0, 0, col_h + 0.04), (0.62, 0.62, 0.08), grey, base, bevel=0.02
        )
    car = b.root(f"{name} carriage")
    if col_h is not None:
        b.box(
            f"{name} carriage block",
            (0, 0, LINK1_H / 2),
            (0.7, 0.7, LINK1_H + 0.1),
            grey,
            car,
            bevel=0.03,
        )
    else:  # shoulder motor housing up to the beam flange
        top = BEAM_Z - (A_LINK2_Z + LINK2_H + LINK1_H)
        b.cyl(f"{name} shoulder housing", (0, 0, top / 2), 0.3, top, white, car, vertices=32)
        b.cyl(f"{name} beam flange", (0, 0, top - 0.04), 0.42, 0.08, grey, car, vertices=32)
    l1 = b.root(f"{name} link 1")
    b.box(
        f"{name} link 1 shell",
        (l1_len / 2, 0, LINK1_H / 2),
        (l1_len, LINK_W, LINK1_H),
        white,
        l1,
        bevel=0.06,
    )
    b.cyl(f"{name} elbow housing", (l1_len, 0, LINK1_H / 2), 0.26, LINK1_H + 0.04, grey, l1)
    l2 = b.root(f"{name} link 2")
    b.box(
        f"{name} link 2 shell",
        (l2_len / 2, 0, LINK2_H / 2),
        (l2_len, LINK_W * 0.9, LINK2_H),
        white,
        l2,
        bevel=0.05,
    )
    b.cyl(f"{name} tool housing", (l2_len, 0, LINK2_H / 2), 0.21, LINK2_H + 0.06, grey, l2)
    b.tube(
        f"{name} vacuum hose",
        [
            (l2_len - 0.1, 0.12, LINK2_H + 0.03),
            (l2_len * 0.6, 0.2, LINK2_H + 0.12),
            (0.3, 0.15, LINK2_H + 0.05),
        ],
        0.03,
        hose,
        l2,
    )
    if col_h is None:  # Z slide hanging under the tool housing
        b.box(
            f"{name} Z slide housing",
            (l2_len, 0, -Z_HOUSING / 2),
            (0.3, 0.3, Z_HOUSING),
            grey,
            l2,
            bevel=0.03,
        )
    quill = b.root(f"{name} quill")
    b.cyl(f"{name} cup mount", (0, 0, CUP_H + 0.04), 0.08, 0.08, m["steel"], quill, vertices=16)
    b.cyl(f"{name} vacuum cup", (0, 0, CUP_H / 2), 0.13, CUP_H, rubber, quill, vertices=24)
    rod = b.root(f"{name} rod")  # unit-length rod hanging from its origin, scaled per frame
    b.cyl(f"{name} rod chrome", (0, 0, -0.5), 0.05, 1.0, m["chrome"], rod, vertices=16)
    return {"base": base, "carriage": car, "link1": l1, "link2": l2, "quill": quill, "rod": rod}


def build(rec: TaskRecord, ctx):  # noqa: ANN001, ANN201, C901, PLR0915 - Blender types
    """Build the scene for one record (raises :class:`Refused` for a colliding swap)."""
    import bpy
    import render_designs as b
    import stage as st
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    from think_gen.blender_train.blender.common import Built, constant_keys, phrase_map

    P = plan(rec)
    rng = ctx.rng("g2")
    m = st.mats()
    T, size = P["T"], float(rec.scene["size"])
    tins = [e for e in rec.entities if e.id.startswith("obj_")]

    # ---------------------------------------------------------------- room and table
    b.box(
        "Packing room floor",
        (0, 0, -9.2),
        (80, 80, 0.2),
        b.pbr("Concrete033", (130, 128, 122), 0.5),
        bevel=0,
    )
    wall_y = 5.2
    b.box(
        "Packing room wall",
        (0, wall_y + 0.15, 2.0),
        (80, 0.3, 24),
        b.mat("Wall paint", (206, 204, 194), 0.85, noise=0.2),
        bevel=0,
    )
    b.box("Packing table top", (0, 0.7, -0.2), (14.0, 8.6, 0.4), m["steel"], bevel=0.03)
    for x in (-6.6, 6.6):
        for y in (-3.2, 4.6):
            b.box("Packing table leg", (x, y, -4.8), (0.35, 0.35, 8.8), m["steel"], bevel=0.02)
    b.box(
        "Anti-slip packing mat",
        (0, -0.1, 0.004),
        (6.4, 3.6, 0.008),
        b.pbr("Rubber004", (70, 74, 76), 2.5),
        bevel=0,
    )

    # ---------------------------------------------------------------- tins (task)
    roots, tops = {}, {}
    for e in tins:
        paint = b.mat(f"Tin lacquer {tuple(e.color)}", tuple(e.color), 0.55)
        root, top = tea_tin(f"Tea caddy {e.id}", e.attrs["shape"], size, T, paint, m)
        roots[e.id], tops[e.id] = root, top
        for f in range(rec.frames):
            root.location = P["tins"][e.id][f]
            root.keyframe_insert("location", frame=f + 1)

    # ---------------------------------------------------------------- arms
    alu = b.mat("Cell frame aluminium", (176, 180, 184), 0.32, 0.85)
    for x in (-POST_X, POST_X):
        b.box(
            "Cell frame post",
            (x, POST_Y, (BEAM_Z + 0.3) / 2),
            (0.3, 0.3, BEAM_Z + 0.3),
            alu,
            bevel=0.02,
        )
    b.box(
        "Cell overhead beam",
        (0, POST_Y, BEAM_Z + 0.15),
        (2 * POST_X + 0.3, 0.35, 0.3),
        alu,
        bevel=0.02,
    )
    arms = {}
    for name, base in (("A", BASE_A), ("B", BASE_B)):
        parts = scara(f"SCARA arm {name}", LINKS[name], m, None if name == "A" else COL_B_H)
        parts["base"].location = (base[0], base[1], 0.0)
        for f, st_ in enumerate(P["arms"][name]):
            parts["carriage"].location = (
                base[0],
                base[1],
                st_["z_carriage"] - (0.05 if name == "B" else -LINK1_H),
            )
            parts["link1"].location = (base[0], base[1], st_["z_carriage"])
            parts["link1"].rotation_euler.z = st_["t1"]
            parts["link2"].location = (st_["elbow"][0], st_["elbow"][1], st_["z_link2"])
            parts["link2"].rotation_euler.z = st_["t1"] + st_["t2"]
            tx, ty = st_["tool"]
            cz = st_["cup"][2]
            parts["quill"].location = (tx, ty, cz)
            if name == "A":  # rod from the Z slide housing down to the cup mount
                top = A_LINK2_Z - Z_HOUSING + 0.05
                parts["rod"].location = (tx, ty, top)
                parts["rod"].scale = (1.0, 1.0, top - (cz + CUP_H + 0.08))
            else:  # fixed quill from the cup mount up through link 2
                top = st_["z_link2"] + LINK2_H + 0.12
                parts["rod"].location = (tx, ty, top)
                parts["rod"].scale = (1.0, 1.0, top - (cz + CUP_H + 0.08))
            for ob, path in (
                (parts["carriage"], "location"),
                (parts["link1"], "location"),
                (parts["link1"], "rotation_euler"),
                (parts["link2"], "location"),
                (parts["link2"], "rotation_euler"),
                (parts["quill"], "location"),
                (parts["rod"], "location"),
                (parts["rod"], "scale"),
            ):
                ob.keyframe_insert(path, frame=f + 1)
        arms[name] = parts

    # ---------------------------------------------------------------- context props
    kraft = m["kraft"]
    # Front band: low, flat props only (nothing between the camera and the row). Back band:
    # taller props outside arm B's sweep (its links stay within 2.2 of x = 0).
    gb = b.root("Flat gift boxes", (-1.7 + rng.uniform(-0.1, 0.1), -1.3, 0.0))
    gb.rotation_euler.z = math.radians(rng.uniform(-8, 8))
    for k in range(3):
        b.box(
            "Flat-packed gift box",
            (rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), 0.03 + 0.06 * k),
            (1.3, 0.9, 0.05),
            kraft,
            gb,
            bevel=0.01,
        )
    scale = b.root("Digital scale", (1.75, -1.3 + rng.uniform(-0.05, 0.05), 0.0))
    b.box("Scale base", (0, 0, 0.08), (1.2, 1.0, 0.16), m["white"], scale, bevel=0.04)
    b.box("Scale pan", (0, 0.08, 0.18), (1.0, 0.75, 0.03), m["steel"], scale, bevel=0.02)
    b.box(
        "Scale display",
        (0, -0.45, 0.1),
        (0.5, 0.04, 0.08),
        b.mat("Scale LCD", (90, 110, 96), 0.3),
        scale,
        bevel=0,
    )
    tape = b.root("Tape dispenser", (-3.1, 2.0, 0.0))
    b.box(
        "Dispenser body",
        (0, 0, 0.25),
        (1.2, 0.5, 0.5),
        b.mat("Dispenser red", (160, 30, 30), 0.4),
        tape,
        bevel=0.08,
    )
    b.cyl(
        "Packing tape roll",
        (0.1, 0, 0.42),
        0.32,
        0.4,
        b.mat("Tape tan", (190, 160, 110), 0.3),
        tape,
        axis="Y",
    )
    chest = b.root("Tea chest", (-3.3, 3.7, 0.0))
    b.box("Tea chest box", (0, 0, 0.9), (1.6, 1.4, 1.8), m["ply"], chest, bevel=0.03)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box(
                "Chest corner iron",
                (sx * 0.78, sy * 0.68, 0.9),
                (0.08, 0.08, 1.82),
                m["iron"],
                chest,
                bevel=0,
            )
    b.box("Chest lid", (0, 0.15, 1.84), (1.65, 1.1, 0.08), m["ply"], chest, bevel=0.02)
    b.box("Tea scoop", (0.2, -0.4, 1.86), (0.7, 0.2, 0.06), m["brass"], chest, bevel=0.02)
    ctl = b.root("Robot controller", (3.3, 3.7, 0.0))
    b.box("Controller cabinet", (0, 0, 0.8), (1.6, 1.2, 1.6), m["black_ptd"], ctl, bevel=0.05)
    b.box("Controller vent", (0, -0.61, 0.5), (1.1, 0.02, 0.4), m["iron"], ctl, bevel=0)
    b.cyl("Stack light pole", (0.45, 0.25, 2.0), 0.05, 0.8, m["steel"], ctl, vertices=12)
    for k, (col, em) in enumerate(
        (((60, 200, 90), 3.0), ((230, 160, 40), 0.0), ((200, 40, 30), 0.0))
    ):
        b.cyl(
            "Stack light segment",
            (0.45, 0.25, 2.5 + 0.26 * k),
            0.13,
            0.24,
            b.mat(f"Stack light {k}", col, 0.35, emission=em),
            ctl,
            vertices=20,
        )
    b.box("Carton shelf", (0, wall_y - 0.8, 6.0), (12.0, 1.4, 0.12), m["walnut"], bevel=0.01)
    for k in range(6):
        b.box(
            "Kraft shipping carton",
            (-5.0 + 2.0 * k, wall_y - 0.8, 6.9),
            (1.7, 1.2, 1.6),
            kraft,
            bevel=0.02,
        )
    clip = b.root("Order clipboard", (-0.1, -1.45, 0.0))
    clip.rotation_euler.z = math.radians(rng.uniform(-10, 10))
    b.box("Clipboard board", (0, 0, 0.015), (1.4, 1.9, 0.03), m["kraft"], clip, bevel=0.01)
    b.box("Order sheet", (0, -0.06, 0.034), (1.25, 1.6, 0.004), m["paperwhite"], clip, bevel=0)
    for k in range(8):  # ruled lines, no legible text
        b.box(
            "Sheet rule",
            (0, 0.5 - k * 0.16, 0.037),
            (1.05, 0.01, 0.001),
            b.mat("Print grey", (120, 120, 120), 0.9),
            clip,
            bevel=0,
        )
    b.box("Clipboard clip", (0, 0.86, 0.06), (0.6, 0.14, 0.06), m["steel"], clip, bevel=0.015)

    # ---------------------------------------------------------------- light and view
    world = bpy.data.worlds.new("Packing room environment")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.42, 0.44, 0.46, 1)
    bg.inputs["Strength"].default_value = 0.35 * (1 + rng.uniform(-0.08, 0.08))
    hdri = b.ASSETS / "hdri" / "art_studio_2k.hdr"
    if hdri.exists():
        env = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri), check_existing=True)
        world.node_tree.links.new(env.outputs["Color"], bg.inputs["Color"])
    b.area(
        "Overhead softbox",
        (0, 0.4, 11.0),
        1500 * (1 + rng.uniform(-0.06, 0.06)),
        9.0,
        (0, 0.4, 0),
        (1, 0.98, 0.95),
    )
    view = bpy.context.scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV
    constant_keys()

    # Camera: oblique from the front, the same for every clip: fitted to the widest row (six
    # tins), the deepest lane, arm B's column and arm A's links. The beam carrying arm A
    # stays just above the frame: framed in (g2-probe4) it filled the top fifth of the image
    # and cut the tins from 59 to 47 px.
    pts = [Vector((x, y, z)) for x in (-ROW_X, ROW_X) for y in (-0.45, 1.45) for z in (0.0, 0.85)]
    pts += [Vector((x, BASE_B[1], z)) for x in (-0.5, 0.5) for z in (0.0, COL_B_H)]
    pts += [Vector((x, BASE_A[1], A_LINK2_Z + 0.2)) for x in (-1.0, 1.0)]
    target = Vector((0.0, 0.9, 0.6))
    el = math.radians(CAM_ELEV)
    direction = Vector((0.0, -math.cos(el), math.sin(el)))
    cam = b.camera(tuple(target + direction * 30), tuple(target), CAM_LENS)
    cam.data.sensor_width = 36
    cam.data.clip_end = 500
    scene = bpy.context.scene

    def fits(dist: float) -> bool:
        cam.location = target + direction * dist
        bpy.context.view_layer.update()
        for p in pts:
            v = world_to_camera_view(scene, cam, p)
            if not (
                FRAME_MARGIN <= v.x <= 1 - FRAME_MARGIN
                and FRAME_MARGIN <= v.y <= 1 - FRAME_MARGIN
                and v.z > 0
            ):
                return False
        return True

    lo, hi = 3.0, 200.0
    assert fits(hi), "packing cell does not fit the frame"
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if fits(mid) else (mid, hi)
    fits(hi)
    bpy.context.view_layer.update()

    # ---------------------------------------------------------------- anchors
    def anchor(e):  # noqa: ANN001, ANN202
        return lambda f: (wx(e.track[f]["x"]), 0.0, T)  # lid-top centre on the table

    def key(f: int) -> str:
        a, bb = P["arms"]["A"][f], P["arms"]["B"][f]
        parts = [P["tins"][e.id][f] for e in tins] + [a["cup"], bb["cup"]]
        return ";".join(",".join(f"{v:.4f}" for v in p) for p in parts)

    return Built(
        camera=cam,
        entity_objects={e.id: [roots[e.id]] for e in tins},
        anchors={e.id: anchor(e) for e in tins},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects={e.id: [tops[e.id]] for e in tins},
        audit={
            "identity_entities": [e.id for e in tins],
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "scale_world_per_px": S,
            "camera_elevation_deg": CAM_ELEV,
            "camera_distance": round(hi, 3),
            "tin_height": round(T, 4),
            "lane_y": round(P["lane"], 4),
            "carried": P["carried"],
            "flags": list(rec.flags),
        },
        state_key=key,
    )
