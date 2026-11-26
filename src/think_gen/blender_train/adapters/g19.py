"""G-19 sort by rule: move 2-4 same-shape objects into a row or column ordered by size.

Parameters (all 10,000 clips): ``objects`` (2: 3,247 / 3: 3,375 / 4: 3,378 clips), each with
``shape`` (one shape per clip: square, triangle, diamond, circle, star), ``color`` (16 colour
names; two objects of one clip share a name in 1,944 clips), ``size`` (fraction of the canvas,
0.050-0.280; adjacent sizes differ by at least x1.20), ``initial_position`` and
``target_position`` (canvas fractions); ``arrange`` (``top-down`` / ``left-right``) and ``sort``
(``big-small`` / ``small-big``), 2,451-2,543 clips per combination. Every clip's targets lie on
one line (x = 0.5 for a column, y = 0.5 for a row) in the stated size order (10,000 / 10,000,
also the 1M audit), and no two start footprints overlap.

Facts measured 2026-11-23 on staged source clips (fit on the 20 clips in
``outputs/omni-train/train-r1/source/G-19``; confirmed by gate G1 on the 200 clips in
``outputs/blender-train-1m/source``):

* 64 frames at 16 fps; background (251, 253, 250); ``size`` is the drawn extent in canvas
  fractions (x 1024 px).
* Outlines (outer extents of 69 objects, scratch ``g19_measure.py``): square side = size,
  axis-aligned; diamond = the square turned 45 deg with half-diagonal size / 2; circle
  diameter = size; triangle equilateral with side = size, apex up, centred on its bounding
  box (top -0.431 size, bottom +0.432 size); star five-pointed, apex up, outer radius
  size / 2, inner radius size / 4. A black outline 4 px wide lies inside the edge.
* Colours (frame 0 fill medians): CSS values except ``green`` = (0, 255, 0) and ``lime`` =
  (50, 205, 50) (the generator's table, not matplotlib's), ``COLORS``.
* Motion: every object moves at once on the straight line from its start to its target,
  ``u = smoothstep((f - 8) / 47)`` on frames 8..55, holding before and after (median of 48
  tracked objects within 0.002 of the model on every frame).

Defect register (all 10,000 clips): none in the clip data. The raw VBVR prompt said
"vertical column" on 4,927 ``left-right`` clips of the 1M; v8 already fixed that, so the
prompts used here agree with ``arrange`` on all 10,000. Not a defect but a staging fact: in
5,323 clips two objects overlap part-way through the simultaneous slide (inscribed-circle
test), which a solid object cannot do; the natural design therefore re-times the moves (see
:func:`plan`). The record keeps the source timing: that is what gate G1 checks.
"""

from __future__ import annotations

import math
from itertools import combinations, permutations
from typing import TYPE_CHECKING, Any

from think_gen.blender_train.record import Entity, Geom, TaskRecord, state

if TYPE_CHECKING:  # the design imports this module inside Blender (no pyarrow there)
    from think_gen.blender_train.params import SourceClip

FAMILY = "G-19"
FRAMES, FPS = 64, 16.0
MOVE_START, MOVE_END = 8, 55
BACKGROUND = (251, 253, 250)
COLORS = {
    "blue": (0, 0, 255),
    "brown": (165, 42, 42),
    "cyan": (0, 255, 255),
    "gray": (128, 128, 128),
    "green": (0, 255, 0),
    "lime": (50, 205, 50),
    "magenta": (255, 0, 255),
    "maroon": (128, 0, 0),
    "navy": (0, 0, 128),
    "olive": (128, 128, 0),
    "orange": (255, 165, 0),
    "pink": (255, 192, 203),
    "purple": (128, 0, 128),
    "red": (255, 0, 0),
    "teal": (0, 128, 128),
    "yellow": (255, 255, 0),
}
SHAPES = ("square", "triangle", "diamond", "circle", "star")
OUTLINE = 4.0  # px, black outline drawn inside the edge
# v8 vocabulary -> the natural design's objects; each rule matches all 10,000 v8 prompts of
# the family (checked offline: 0 misses, four templates).
PROMPT_RULES = [
    ("objects of different sizes", "chocolates of different sizes"),
    ("Arrange the objects", "Arrange the chocolates"),
]


def smoothstep(t: float) -> float:
    """Cubic ease, clamped to [0, 1]."""
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def progress(f: int) -> float:
    """Source slide progress on frame ``f``."""
    return smoothstep((f - MOVE_START) / (MOVE_END - MOVE_START))


def outline(shape: str, s: float) -> list[tuple[float, float]] | None:
    """Local outline (y down, centred on the object position) for extent ``s``; None = disc."""
    h = s / 2
    if shape == "circle":
        return None
    if shape == "square":
        return [(-h, -h), (h, -h), (h, h), (-h, h)]
    if shape == "diamond":
        return [(0.0, -h), (h, 0.0), (0.0, h), (-h, 0.0)]
    if shape == "triangle":
        t = s * math.sqrt(3) / 4
        return [(0.0, -t), (h, t), (-h, t)]
    if shape == "star":
        pts = []
        for k in range(10):
            r = h if k % 2 == 0 else h / 2
            a = math.radians(90 + 36 * k)
            pts.append((r * math.cos(a), -r * math.sin(a)))
        return pts
    raise ValueError(f"unknown G-19 shape {shape!r}")


def inset_poly(pts: list[tuple[float, float]], d: float) -> list[tuple[float, float]]:
    """A simple polygon with every edge moved ``d`` px inward (consecutive offset lines
    intersected; also right at the star's reflex vertices for offsets this small)."""
    n = len(pts)
    area = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]))
    sign = 1.0 if area > 0 else -1.0
    lines = []
    for i in range(n):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        ex, ey = x1 - x0, y1 - y0
        ln = math.hypot(ex, ey)
        nx, ny = -sign * ey / ln, sign * ex / ln  # inward normal
        lines.append(((x0 + nx * d, y0 + ny * d), (ex, ey)))
    out = []
    for i in range(n):
        (p, r), (q, s) = lines[i - 1], lines[i]
        den = r[0] * s[1] - r[1] * s[0]
        u = ((q[0] - p[0]) * s[1] - (q[1] - p[1]) * s[0]) / den
        out.append((p[0] + r[0] * u, p[1] + r[1] * u))
    return out


def geom(shape: str, s: float) -> Geom:
    """Raster geometry of one object: its coloured fill, i.e. the drawn extent ``s`` less the
    ``OUTLINE`` px black outline that lies inside the edge. The outline band is explained by
    gate G1's boundary band (3 px) and dark-outline rule (``outlined``); scoring the fill
    alone keeps agreement meaningful on the smallest objects, where a 4 px band is half the
    drawn area (first G1 sanity run: a 51 px triangle scored 0.598 against 0.6)."""
    pts = outline(shape, s)
    if pts is None:
        return Geom("circle", {"r": s / 2 - OUTLINE})
    fill = inset_poly(pts, OUTLINE)
    return Geom("poly", {"points": [[round(x, 3), round(y, 3)] for x, y in fill]})


def outline_geom(shape: str, s: float) -> Geom:
    """Raster geometry of the black outline band (``OUTLINE`` px inside the drawn edge)."""
    pts = outline(shape, s)
    if pts is None:
        return Geom("ring", {"r": s / 2, "width": OUTLINE})
    mid = inset_poly(pts, OUTLINE / 2)
    return Geom("outline", {"points": [[round(x, 3), round(y, 3)] for x, y in mid],
                            "width": OUTLINE})  # fmt: skip


def objects(ents: list[Entity]) -> list[Entity]:
    """The task objects of a record (not their outline parts)."""
    return [e for e in ents if e.role == "task" and not e.attrs.get("part_of")]


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-19 record."""
    p = clip.parameters
    obs = p["objects"]
    ents = []
    for k, o in enumerate(obs):
        s = float(o["size"]) * 1024
        x0, y0 = (v * 1024 for v in o["initial_position"])
        x1, y1 = (v * 1024 for v in o["target_position"])
        track = []
        for f in range(FRAMES):
            u = progress(f)
            track.append(state(x0 + (x1 - x0) * u, y0 + (y1 - y0) * u))
        ents.append(
            Entity(f"object_{k}", f"{o['shape']}_object", "task", geom(o["shape"], s),
                   COLORS[o["color"]], track, answer_dependent=True,
                   attrs={"shape": o["shape"], "size": s, "color_name": o["color"],
                          "source_id": o["id"], "outlined": True,
                          # G-3 opt-in: a frame where all that is left visible of an object
                          # passing under a later one is a < 7 px sliver along that object's
                          # black outline is not scored (00000507 frame 34: 34 px between
                          # a star's arms); every other frame still is.
                          "g1_skip_outline_sliver": True})
        )  # fmt: skip
        # The black outline as its own part, drawn over its fill and under every later object,
        # as the source draws it: an object passing under a later one is covered by that
        # object's outline too (G1 on 200 clips: 5 failures were exactly a 4 px sliver of an
        # earlier object left uncovered next to a later object's fill). Explains pixels
        # only; dropped with its object by the ``drop`` control (``part_of``).
        ents.append(
            Entity(f"object_{k}_outline", "black_outline", "task", outline_geom(o["shape"], s),
                   (0, 0, 0), [dict(st) for st in track],
                   attrs={"part_of": f"object_{k}", "g1_explain_only": True})
        )  # fmt: skip
    axis = "y" if p["arrange"] == "top-down" else "x"
    order = sorted(objects(ents), key=lambda e: e.track[-1][axis])
    flags = []
    if len({o["color"] for o in obs}) < len(obs):
        flags.append("repeated_colour")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "arrange": p["arrange"],
            "sort": p["sort"],
            "order": [e.id for e in order],
            "sizes": [round(e.attrs["size"], 2) for e in order],
        },
        background=BACKGROUND,
        # Mid-grey objects: the inverse-colour control would be no change (128 -> 127).
        scene={"move_start": MOVE_START, "move_end": MOVE_END, "g1_recolor_corner": True},
        events=[],
        flags=flags,
    )


# --------------------------------------------------------------------------- natural motion
# The natural design moves one object at a time with a pick-and-place arm (solid objects
# cannot pass through each other as the source's simultaneous slide does in 5,323 clips).
# Pure Python so the plan can be checked offline on all 10,000 clips.

CLEARANCE = 4.0  # canvas px between a set-down footprint and any other footprint
PARK_STEP = 12.0  # canvas px grid for parking spots
PARK_BOX = (0.0, 1024.0, 0.0, 1024.0)  # where a parked object may stand (canvas px): in view


def footprint(shape: str, s: float, x: float, y: float, pad: float = 0.0) -> list:
    """Polygon (canvas px) of an object at (x, y), grown by ``pad``."""
    pts = outline(shape, s + 2 * pad)
    if pts is None:
        r = s / 2 + pad
        pts = [(r * math.cos(2 * math.pi * k / 32), r * math.sin(2 * math.pi * k / 32))
               for k in range(32)]  # fmt: skip
    return [(x + a, y + b) for a, b in pts]


def _sat(a: list, b: list) -> bool:
    """Convex polygons ``a`` and ``b`` overlap (separating-axis test)."""
    for poly in (a, b):
        n = len(poly)
        for i in range(n):
            x0, y0 = poly[i]
            x1, y1 = poly[(i + 1) % n]
            nx, ny = y0 - y1, x1 - x0
            pa = [nx * x + ny * y for x, y in a]
            pb = [nx * x + ny * y for x, y in b]
            if max(pa) < min(pb) or max(pb) < min(pa):
                return False
    return True


def _convex_parts(shape: str, poly: list) -> list[list]:
    """A star is concave: split it into its pentagon core and five tip triangles."""
    if shape != "star":
        return [poly]
    inner = [poly[k] for k in range(1, 10, 2)]
    tips = [[poly[(k - 1) % 10], poly[k], poly[(k + 1) % 10]] for k in range(0, 10, 2)]
    return [inner, *tips]


def overlap(shape: str, s1: float, p1: tuple, s2: float, p2: tuple, pad: float = 0.0) -> bool:
    """Footprints of two objects (same shape class) overlap, with ``pad`` px clearance."""
    if math.dist(p1, p2) > (s1 + s2) / 2 * 1.5 + 2 * pad:
        return False
    a = _convex_parts(shape, footprint(shape, s1, *p1, pad / 2))
    b = _convex_parts(shape, footprint(shape, s2, *p2, pad / 2))
    return any(_sat(x, y) for x in a for y in b)


def plan(rec: TaskRecord) -> dict[str, Any]:
    """Order of single-object moves (start -> target) such that nothing is set down on an
    object that is still in place. Same start and end states as the source.

    Chooses, among all orders with no conflict, the one with the shortest empty travel
    (ties: lowest order). When every order conflicts (a cycle: A's target is under B and
    B's under A), one object (or two) is first parked on the nearest free spot, as the G-3
    port does. Returns ``moves`` as ``[entity_id, (x, y) from, (x, y) to]`` in canvas px.
    Raises ``ValueError`` when no plan with at most two parking moves exists.
    """
    ents = objects(rec.entities)
    shape = ents[0].attrs["shape"]
    size = [e.attrs["size"] for e in ents]
    start = [(e.track[0]["x"], e.track[0]["y"]) for e in ents]
    end = [(e.track[-1]["x"], e.track[-1]["y"]) for e in ents]
    n = len(ents)

    def safe(moves: list) -> bool:
        where = list(start)
        for j, _a, b in moves:
            if any(overlap(shape, size[j], b, size[i], where[i], CLEARANCE)
                   for i in range(n) if i != j):  # fmt: skip
                return False
            where[j] = b
        return True

    def cost(moves: list) -> float:
        return sum(math.dist(m0[2], m1[1]) for m0, m1 in zip(moves, moves[1:]))

    best = None
    for order in permutations(range(n)):
        moves = [(i, start[i], end[i]) for i in order]
        if safe(moves):
            key = (round(cost(moves), 3), order)
            if best is None or key < best[0]:
                best = (key, moves)
    parked: list[int] = []
    if best is None:
        best = _with_parking(shape, size, start, end, safe, cost, parked)
    if best is None:
        raise ValueError(f"{rec.clip_id}: no placement order with at most two parking moves")
    return {
        "moves": [[ents[j].id, list(a), list(b)] for j, a, b in best[1]],
        "parked": [ents[j].id for j in parked],
    }


def _park_spot(shape, size, start, end, j, taken) -> tuple[float, float] | None:
    """The free spot for object ``j`` nearest to its own route: clear of every start and end
    footprint (its own start excepted) and of earlier parked objects; None if there is none."""
    x0, x1, y0, y1 = PARK_BOX
    s = size[j]
    nx = int((x1 - x0 - s) / PARK_STEP) + 1
    ny = int((y1 - y0 - s) / PARK_STEP) + 1
    grid = [(x0 + s / 2 + ix * PARK_STEP, y0 + s / 2 + iy * PARK_STEP)
            for ix in range(nx) for iy in range(ny)]  # fmt: skip
    grid.sort(key=lambda p: (math.dist(start[j], p) + math.dist(p, end[j]), p))
    pad = 3 * CLEARANCE
    for p in grid:
        if any(overlap(shape, s, p, size[i], q, pad)
               for i in range(len(start)) for q in (start[i], end[i])
               if not (i == j and q == start[i])):  # fmt: skip
            continue
        if any(overlap(shape, s, p, sq, q, pad) for q, sq in taken):
            continue
        return p
    return None


def _with_parking(shape, size, start, end, safe, cost, parked):
    """Best plan that first parks one object (or two) on free spots, then sorts."""
    n = len(start)
    for k in (1, 2):
        best = None
        for group in combinations(range(n), k):
            spots, taken = {}, []
            for j in group:
                spot = _park_spot(shape, size, start, end, j, taken)
                if spot is None:
                    break
                spots[j] = spot
                taken.append((spot, size[j]))
            else:
                first = [(j, start[j], spots[j]) for j in group]
                for order in permutations(range(n)):
                    moves = first + [(i, spots.get(i, start[i]), end[i]) for i in order]
                    if safe(moves):
                        c = cost(moves) + sum(math.dist(start[j], spots[j]) for j in group)
                        key = (round(c, 3), group, order)
                        if best is None or key < best[0]:
                            best = (key, moves, list(group))
        if best is not None:
            parked.extend(best[2])
            return best[0], best[1]
    return None


# --------------------------------------------------------------------------- arm timeline
# World units of the design (``designs/g19.py``): 12 per canvas (1024 px), canvas centred on
# the origin, y up; z above the marble slab. The arm is a SCARA robot behind the slab.
WORLD = 12 / 1024
BASE_XY = (0.0, 9.0)  # SCARA joint-1 axis
L1, L2 = 8.0, 8.0  # link lengths
REACH = (3.4, 15.9)  # usable cup distance from the joint-1 axis (elbow <= 155 deg)
PARK_XY = (-4.6, 8.2)  # cup rest position, behind the slab's back edge
TRAVEL_Z = 2.0  # cup contact height while travelling (and parked)
HOLD_START, HOLD_END = 2, 2  # parked frames at the clip start / end (at least)
DWELL = 1  # frames the cup rests on a chocolate to grip or release it
MIN_ARCH = 3  # frames of the shortest arch
LIFT_CLEAR = 0.05  # world units between a carried chocolate and anything it passes over


def world(x: float, y: float) -> tuple[float, float]:
    """Canvas px -> design world xy."""
    return ((x - 512) * WORLD, (512 - y) * WORLD)


def thickness(size_px: float) -> float:
    """Chocolate height (world units) for a drawn extent of ``size_px``."""
    return 0.16 + 0.11 * size_px * WORLD


def _arch(a: tuple, b: tuple, za: float, zb: float, tau: float) -> tuple[float, float, float]:
    """Cup position at ``tau`` in [0, 1] of a pick-and-place "jump": lift, travel, lower."""
    h = smoothstep((tau - 0.2) / 0.6)
    z = min(za + (TRAVEL_Z - za) * smoothstep(tau / 0.4),
            zb + (TRAVEL_Z - zb) * smoothstep((1 - tau) / 0.4))  # fmt: skip
    return (a[0] + (b[0] - a[0]) * h, a[1] + (b[1] - a[1]) * h, z)


def timeline(rec: TaskRecord, pl: dict[str, Any] | None = None) -> dict[str, Any]:
    """Per-frame cup position and chocolate positions for the planned moves.

    The cup leaves its rest position after ``HOLD_START`` frames, makes one arch to each
    pick, rests ``DWELL`` frames, carries the chocolate on an arch to its set-down point,
    rests again, and finally returns to rest at least ``HOLD_END`` frames before the clip
    ends. Arch lengths share the remaining frames in proportion to ``1 + distance / 3``
    (at least ``MIN_ARCH``). Raises ``ValueError`` when the frames do not suffice, the cup
    leaves the arm's reach, or a carried chocolate would pass through another one.
    """
    pl = pl or plan(rec)
    ents = {e.id: e for e in objects(rec.entities)}
    t = {k: thickness(e.attrs["size"]) for k, e in ents.items()}
    where = {k: (*world(e.track[0]["x"], e.track[0]["y"]), 0.0) for k, e in ents.items()}
    legs: list[tuple] = []  # (from xy, to xy, z_from, z_to, carried id or None)
    cup, cz = PARK_XY, TRAVEL_Z
    for eid, a, bxy in pl["moves"]:
        wa, wb = world(*a), world(*bxy)
        legs.append((cup, wa, cz, t[eid], None))
        legs.append((wa, wb, t[eid], t[eid], eid))
        cup, cz = wb, t[eid]
    legs.append((cup, PARK_XY, cz, TRAVEL_Z, None))
    dwell = DWELL * (2 * len(pl["moves"]))
    budget = rec.frames - HOLD_START - HOLD_END - dwell
    weights = [1 + math.dist(a, b) / 3 for a, b, *_ in legs]
    if MIN_ARCH * len(legs) > budget:
        raise ValueError(f"{rec.clip_id}: {len(legs)} arches do not fit {budget} frames")
    raw = [MIN_ARCH + (budget - MIN_ARCH * len(legs)) * w / sum(weights) for w in weights]
    n = [math.floor(v) for v in raw]
    for k in sorted(range(len(raw)), key=lambda k: n[k] - raw[k])[: budget - sum(n)]:
        n[k] += 1
    cups = [(*PARK_XY, TRAVEL_Z)] * HOLD_START
    objs = {k: [where[k]] * HOLD_START for k in ents}
    carry: list[str | None] = [None] * HOLD_START
    elbow = park_elbow()
    for leg, frames in zip(legs, n):
        a, b, za, zb, cid = leg
        qa, qb = scara_ik(*a, elbow), scara_ik(*b, elbow)
        qb = (qb[0] + 2 * math.pi * round((qa[0] - qb[0]) / (2 * math.pi)), qb[1])
        for k in range(1, frames + 1):
            c = _arch(a, b, za, zb, k / frames)
            if cid is None:
                # Empty moves are joint-interpolated, as a SCARA moves between points: the
                # cup swings round the arm axis instead of cutting past it (a straight line
                # from the rest position came within 2.7 units of the axis on 932 clips).
                h = smoothstep((k / frames - 0.2) / 0.6)
                q1 = qa[0] + (qb[0] - qa[0]) * h
                q2 = qa[1] + (qb[1] - qa[1]) * h
                c = (*scara_fk(q1, q2), c[2])
            if k == frames:  # land exactly (FK round-off would split identical states)
                c = (b[0], b[1], zb)
            cups.append(c)
            if cid is not None:
                where[cid] = (c[0], c[1], c[2] - t[cid])
            for j in ents:
                objs[j].append(where[j])
            carry.append(cid)
        if leg is not legs[-1]:
            for _ in range(DWELL):
                cups.append(cups[-1])
                for j in ents:
                    objs[j].append(where[j])
                carry.append(cid)
    while len(cups) < rec.frames:
        cups.append(cups[-1])
        for j in ents:
            objs[j].append(where[j])
        carry.append(None)
    if len(cups) != rec.frames:
        raise ValueError(f"{rec.clip_id}: timeline has {len(cups)} frames")
    _check(rec, ents, t, cups, objs)
    return {"cup": cups, "objects": objs, "carry": carry, "arch_frames": n,
            "moves": pl["moves"], "parked": pl["parked"]}  # fmt: skip


def _check(rec, ents, t, cups, objs) -> None:
    """Reach of every cup position; no carried chocolate through another; key frames equal
    the record's start and end states."""
    for c in cups:
        d = math.dist(c[:2], BASE_XY)
        if not REACH[0] <= d <= REACH[1]:
            raise ValueError(f"{rec.clip_id}: cup at {d:.2f} from the arm axis")
    shape = next(iter(ents.values())).attrs["shape"]
    size = {k: e.attrs["size"] for k, e in ents.items()}
    for f in range(rec.frames):
        for a in ents:
            za = objs[a][f][2]
            for b in ents:
                if a >= b:
                    continue
                zb = objs[b][f][2]
                pa = ((objs[a][f][0] / WORLD) + 512, 512 - objs[a][f][1] / WORLD)
                pb = ((objs[b][f][0] / WORLD) + 512, 512 - objs[b][f][1] / WORLD)
                if not overlap(shape, size[a], pa, size[b], pb):
                    continue
                lo, hi = (a, b) if za < zb else (b, a)
                if objs[hi][f][2] < objs[lo][f][2] + t[lo] + LIFT_CLEAR:
                    raise ValueError(f"{rec.clip_id}: {a} and {b} collide on frame {f}")
    for k, e in ents.items():
        for f in (0, rec.frames - 1):
            x, y = world(e.track[f]["x"], e.track[f]["y"])
            if math.dist((x, y), objs[k][f][:2]) > 1e-6 or objs[k][f][2] != 0.0:
                raise ValueError(f"{rec.clip_id}: {k} frame {f} differs from the record")


def scara_ik(x: float, y: float, elbow: int) -> tuple[float, float]:
    """Joint angles (radians: link 1 absolute, link 2 relative) placing the cup at (x, y)."""
    dx, dy = x - BASE_XY[0], y - BASE_XY[1]
    c2 = (dx * dx + dy * dy - L1 * L1 - L2 * L2) / (2 * L1 * L2)
    q2 = elbow * math.acos(max(-1.0, min(1.0, c2)))
    q1 = math.atan2(dy, dx) - math.atan2(L2 * math.sin(q2), L1 + L2 * math.cos(q2))
    return q1, q2


def scara_fk(q1: float, q2: float) -> tuple[float, float]:
    """Cup position (world xy) for joint angles ``q1`` (link 1) and ``q2`` (link 2)."""
    return (
        BASE_XY[0] + L1 * math.cos(q1) + L2 * math.cos(q1 + q2),
        BASE_XY[1] + L1 * math.sin(q1) + L2 * math.sin(q1 + q2),
    )


def park_elbow() -> int:
    """Elbow sign that keeps the arm behind the slab at rest (elbow further back)."""
    best = None
    for s in (1, -1):
        q1, _ = scara_ik(*PARK_XY, s)
        ey = BASE_XY[1] + L1 * math.sin(q1)
        if best is None or ey > best[0]:
            best = (ey, s)
    return best[1]
