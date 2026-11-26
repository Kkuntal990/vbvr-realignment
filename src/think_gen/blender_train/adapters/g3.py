"""G-3 stable sort: group six shapes by type, sort each group small to large, one row.

Parameters (all 10,000 clips): ``groups`` = two groups of three objects (``type`` in
circle / square / triangle, ``size``, ``color``, ``initial_position``, ``final_position``)
and ``type_order``. Every clip has exactly six objects; each group has one colour (the two
groups share a colour in 1,996 clips); sizes 60..225 px; final positions all on ``y = 512``.

Facts measured 2026-11-21 on the staged clips (``outputs/omni-train/train-r1/source/G-3``):
96 frames at 12 fps; background ``BACKGROUND`` (232, 234, 231); each shape is a flat fill
with a thin dark outline (explained by gate G1's boundary band); ``square`` is a ``size`` x
``size`` square, ``circle`` a disc of diameter ``size`` and ``triangle`` an isosceles
triangle with base = height = ``size``, apex up, centred on its bounding box (clip
00000034: size 216 spans x 241..457, y 528..743 around centre (349, 635)). All six shapes
move at once in a straight line at constant speed: a per-shape 1-D fit along the
start -> end line (clip 00000051) gives t = (f - 18) / 59 on frames 18..77 (0.203 on
frame 30, 0.508 on 48, 0.881 on 70, 0.983 on 76) and holds at both ends, the same as the
per-frame paths in the eval inputs (first change at frame 19, last at 77). A first guess
of 18..78 failed G1 on 8 of 20 clips (up to 12 px late at frame 76).

Draw order is parameter order (group 0, then group 1, each in listed order): on frames
18..78 of 5 clips, parameter order left no unexplained blob, while size-descending left
1,197-7,030 px blobs on 4 of them and final-x, initial-y or group-reversed orders up to
7,954 px. Where a
shape is almost wholly covered by a later one, what remains visible is its own dark
outline, so its fill colour cannot be scored on that frame (``g1_skip_outline_sliver``,
gate G1); clips 00000299 and 00000698 failed on exactly that before the opt-in.

The natural design (eval card ``G-3-S1``, a bakery pan-sorting gantry) cannot move six
rigid dishes at once without collisions, so it moves them one at a time
(:func:`pick_and_place_plan`). That changes the timing, not the answer: the record keeps the
source timing (it is what gate G1 checks), and the design's per-dish motion is a planned
re-timing over the same straight routes and the same start and end positions.
"""

from __future__ import annotations

import math
from itertools import combinations, permutations
from typing import TYPE_CHECKING, Any

from think_gen.blender_train.record import Entity, Geom, TaskRecord, state

if TYPE_CHECKING:  # the design loads this module inside Blender, which has no pyarrow
    from think_gen.blender_train.params import SourceClip

FAMILY = "G-3"
FRAMES, FPS = 96, 12.0
MOVE_START, MOVE_END = 18, 77
BACKGROUND = (232, 234, 231)
SHAPES = ("circle", "square", "triangle")


def _geom(kind: str, size: float) -> Geom:
    h = size / 2
    if kind == "circle":
        return Geom("circle", {"r": h})
    if kind == "square":
        return Geom("rect", {"w": size, "h": size})
    if kind == "triangle":
        return Geom("poly", {"points": [[-h, h], [h, h], [0.0, -h]]})
    raise ValueError(f"unknown G-3 shape {kind!r}")


def _track(a: list[float], b: list[float]) -> list[dict[str, Any]]:
    out = []
    for f in range(FRAMES):
        u = min(max((f - MOVE_START) / (MOVE_END - MOVE_START), 0.0), 1.0)
        out.append(state(a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u))
    return out


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-3 record."""
    p = clip.parameters
    ents = []
    for g, grp in enumerate(p["groups"]):
        for k, o in enumerate(grp):
            ents.append(
                Entity(
                    f"dish_{g}{k}",
                    "baking_dish",
                    "task",
                    _geom(o["type"], float(o["size"])),
                    tuple(int(v) for v in o["color"]),
                    _track(o["initial_position"], o["final_position"]),
                    answer_dependent=True,
                    attrs={
                        "shape": o["type"],
                        "size": o["size"],
                        "group": g,
                        # Dark source outline: see the draw-order note in the docstring.
                        "g1_skip_outline_sliver": True,
                    },
                )
            )
    row = sorted(ents, key=lambda e: e.track[-1]["x"])
    flags = []
    if len({e.color for e in ents}) == 1:
        flags.append("both_groups_same_colour")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "row": [[e.attrs["shape"], e.attrs["size"]] for e in row],
            "type_order": list(p["type_order"]),
        },
        background=BACKGROUND,
        scene={"move_start": MOVE_START, "move_end": MOVE_END},
        events=[],
        flags=flags,
    )


# --------------------------------------------------------------------------- natural motion
# A generalisation of the eval planner ``review_bakeware_motion.plan`` (vendored, used by the
# eval builder ``sort_bakeware_scene``). It is pure Python so it can be checked offline on all
# 10,000 clips; the design injects it into the builder.

S = 12 / 1024  # world units per canvas px (eval builder constant)
CLEARANCE = 0.045  # eval constant
HOME = (0.0, 0.0)  # gripper rest position at frame 0 (answer-blind; eval: over dish 1)
TOP = 3.6
# Where a parked dish may stand (world, dish footprint): inside the camera bounds, in front
# of the rolling pin / sorter plate row and inside the gantry columns.
PARK_X = (-6.0, 6.0)
PARK_Y = (-6.3, 4.95)
PARK_STEP_PX = 16
PARK_MARGIN = 0.12  # extra clearance around a parked dish


def xy(q: list[float] | tuple[float, float]) -> tuple[float, float]:
    """Canvas px -> builder world xy (``review_bakeware_motion.xy``)."""
    return ((q[0] - 512) * S, (512 - q[1]) * S)


def eval_shape(kind: str) -> str:
    """Record shape name -> the eval builder's (``circle`` is ``disc``)."""
    return "disc" if kind == "circle" else kind


# Counter props of the eval builder as world boxes (x0, x1, y0, y1), from its construction.
LINEN = (-4.8, -5.4, 1.6, 0.7)  # centre x, y and footprint w, h ("Folded baker's linen")
LINEN_ALT_Y = -6.85  # front strip, outside every dish footprint (|y| <= 6.26)
PIN = (3.7, 5.4)  # rolling pin centre (body 2.1 long + two 0.5 handles, radius 0.15)
PIN_HALF = (1.55, 0.15)
PIN_ALT_Y = -6.85  # front strip, right of the linen
COLUMN_BOXES = [
    (sx * 6.25 - 0.08, sx * 6.25 + 0.08, sy * 5.4 - 0.08, sy * 5.4 + 0.08)
    for sx in (-1, 1)
    for sy in (-1, 1)
]
# Fixed back-of-counter props (never moved): oven and the two canisters.
BACK_BOXES = [(-5.3, -2.3, 6.075, 7.025), (2.52, 3.48, 6.02, 6.98), (3.82, 4.78, 6.02, 6.98)]


def box_of(cx: float, cy: float, w: float, h: float) -> tuple[float, float, float, float]:
    """Centre + footprint -> (x0, x1, y0, y1)."""
    return (cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2)


def eval_objects(rec: TaskRecord) -> list[dict]:
    """The eval builder's ``P["objects"]`` for this record (``sort_bakeware_scene`` input)."""
    out = []
    for e in rec.entities:
        if e.kind != "baking_dish":
            continue
        s = float(e.attrs["size"])
        out.append(
            {
                "id": e.id,
                "rgb": list(e.color),
                "shape": eval_shape(e.attrs["shape"]),
                "size": [s, s],
                "path": [[t["x"], t["y"]] for t in e.track],
            }
        )
    return out


def footprints(objects: list[dict], which: tuple[int, ...] = (0, -1)) -> list[tuple]:
    """World boxes of every dish at its start (``0``) and/or end (``-1``)."""
    out = []
    for o in objects:
        w = h = o["size"][0] * S * (1.04 if o["shape"] == "disc" else 1)
        for k in which:
            out.append(box_of(*xy(o["path"][k]), w, h))
    return out


def _hits(a, b) -> bool:
    return a[0] < b[1] and b[0] < a[1] and a[2] < b[3] and b[2] < a[3]


def counter_layout(objects: list[dict]) -> dict:
    """Prop placement for this clip: the eval layout, with the linen and the rolling pin
    moved to the front strip of the counter only when a dish's START footprint needs their
    spot (decided from start positions alone, so the first frame stays answer-blind).
    Returns prop centres, obstacle boxes for parking, and conflicts (any dish footprint, start
    or end, still hitting a prop or a gantry column; the design refuses those clips).
    """
    starts = footprints(objects, (0,))
    lx, ly, lw, lh = LINEN
    linen = box_of(lx, ly, lw, lh)
    linen_moved = any(_hits(f, linen) for f in starts)
    if linen_moved:
        ly = LINEN_ALT_Y
        linen = box_of(lx, ly, lw, lh)
    px, py = PIN
    pin = box_of(px, py, 2 * PIN_HALF[0], 2 * PIN_HALF[1])
    pin_moved = any(_hits(f, pin) for f in starts)
    if pin_moved:
        py = PIN_ALT_Y
        pin = box_of(px, py, 2 * PIN_HALF[0], 2 * PIN_HALF[1])
    feet = footprints(objects)
    named = (("rolling_pin", [pin]), ("linen", [linen]), ("column", COLUMN_BOXES),
             ("back_props", BACK_BOXES))  # fmt: skip
    conflicts = [name for name, boxes in named if any(_hits(f, b) for f in feet for b in boxes)]
    return {
        "linen_xy": [lx, ly],
        "linen_moved": linen_moved,
        "pin_xy": [px, py],
        "pin_moved": pin_moved,
        "obstacles": [linen, pin, *COLUMN_BOXES, *BACK_BOXES],
        "conflicts": conflicts,
    }


def _boxes_overlap(a, sa, b, sb, clear: float) -> bool:
    return all(abs(a[k] - b[k]) < (sa[k] + sb[k]) / 2 + clear for k in (0, 1))


def pick_and_place_plan(  # noqa: C901 - one planner, kept close to the eval original
    objects: list[dict], frames: int, obstacles: list[tuple[float, float, float, float]] = ()
) -> dict:
    """Sequential collision-free pick-and-place over the source routes.

    ``objects``: eval-builder objects (``shape``, ``size`` [w, h] px, ``path`` per frame in
    canvas px). ``obstacles``: world boxes ``(x0, x1, y0, y1)`` a parked dish must avoid.

    Same as the eval planner when some order places every dish directly onto a free
    destination (identical order choice, timing and arm path, except the gripper starts from
    ``HOME``). When no such order exists (a cycle: dish A's destination is under dish B and
    B's under A; 18 % of clips), one dish is first parked on a free spot of the counter and
    later carried from there to its destination. Raises ``ValueError`` when no plan with at
    most two parking moves exists or the swept-volume test fails.
    """
    n = len(objects)
    sizes = [
        [v * S * (1.04 if o["shape"] in ("disc", "circle") else 1) for v in o["size"]]
        for o in objects
    ]
    height = [max(o["size"]) * S * 0.33 for o in objects]
    start = [xy(o["path"][0]) for o in objects]
    end = [xy(o["path"][-1]) for o in objects]

    def safe(moves: list[tuple[int, tuple, tuple]]) -> bool:
        where = list(start)
        for j, _a, b in moves:
            if any(
                _boxes_overlap(b, sizes[j], where[i], sizes[i], CLEARANCE)
                for i in range(n)
                if i != j
            ):
                return False
            where[j] = b
        return True

    def cost(moves) -> float:
        return sum(math.dist(m0[2], m1[1]) for m0, m1 in zip(moves, moves[1:]))

    best = None
    for order in permutations(range(n)):
        moves = [(i, start[i], end[i]) for i in order]
        if safe(moves):
            c = cost(moves)
            if best is None or (c, order) < best[0]:
                best = ((c, order), moves)
    parked: list[int] = []
    if best is None:
        best = _with_parking(n, sizes, start, end, obstacles, safe, cost, parked)
    if best is None:
        raise ValueError("no safe placement order with at most two parking moves")
    moves = best[1]
    m = len(moves)
    slot = (frames - 12) / m
    lift_z = max(height) + 0.32
    dish_paths = [[None] * frames for _ in objects]
    arm = []
    for frame in range(frames):
        active = min(m - 1, max(0, int((frame - 5) / slot)))
        phase = (frame - 5 - active * slot) / slot
        where = list(start)
        for j, _a, b in moves[:active]:
            where[j] = b
        i, a0, b0 = moves[active]
        a, z = a0, TOP
        for j in range(n):
            q, dz = where[j], 0.02
            if j == i:
                if phase >= 0.82:
                    q = b0
                elif phase >= 0.38:
                    u = max(0.0, min(1.0, (phase - 0.38) / 0.32))
                    u = u * u * (3 - 2 * u)
                    q = (a0[0] + (b0[0] - a0[0]) * u, a0[1] + (b0[1] - a0[1]) * u)
                if 0.24 <= phase < 0.38:
                    dz += lift_z * (phase - 0.24) / 0.14
                elif 0.38 <= phase < 0.70:
                    dz += lift_z
                elif 0.70 <= phase < 0.82:
                    dz += lift_z * (1 - (phase - 0.70) / 0.12)
                a = q
                rim_z = dz + height[j] + 0.17
                if active == 0 and phase < 0.12:
                    # From HOME to the first dish over frames 0 .. 5 + 0.12 slot.
                    u = max(0.0, min(1.0, frame / (5 + 0.12 * slot)))
                    u = u * u * (3 - 2 * u)
                    a = tuple(HOME[k] * (1 - u) + a0[k] * u for k in (0, 1))
                elif phase < 0.12:
                    prev = moves[active - 1][2]
                    u = max(0.0, min(1.0, phase / 0.12))
                    a = tuple(prev[k] * (1 - u) + a0[k] * u for k in (0, 1))
                elif phase < 0.24:
                    u = (phase - 0.12) / 0.12
                    z = TOP * (1 - u) + rim_z * u
                elif phase <= 0.82:
                    z = rim_z
                else:
                    u = min(1.0, (phase - 0.82) / 0.18)
                    z = rim_z * (1 - u) + TOP * u
            dish_paths[j][frame] = [q[0], q[1], dz]
        arm.append({"position": [a[0], a[1], z], "dish": i, "engaged": 0.24 <= phase <= 0.82})
    minimum = _verify_sweeps(dish_paths, sizes, height, frames)
    return {
        "order": [mv[0] for mv in moves],
        "moves": [[mv[0], list(mv[1]), list(mv[2])] for mv in moves],
        "parked": parked,
        "dish_paths": dish_paths,
        "arm": arm,
        "lift_height": lift_z,
        "minimum_clearance": minimum,
        "extent": sizes,
        "heights": height,
        "timing_note": "Sequential supported lifts over the source's straight routes and "
        "endpoints; a dish whose destination is occupied in every order is parked first.",
    }


def _park_spots(j, sizes, start, end, obstacles, taken):
    """Free counter spots for dish ``j`` (world xy), nearest to its route first."""
    w, h = sizes[j]
    out = []
    step = PARK_STEP_PX * S
    nx = int((PARK_X[1] - PARK_X[0] - w) / step) + 1
    ny = int((PARK_Y[1] - PARK_Y[0] - h) / step) + 1
    for ix in range(nx):
        for iy in range(ny):
            p = (PARK_X[0] + w / 2 + ix * step, PARK_Y[0] + h / 2 + iy * step)
            clear = CLEARANCE + PARK_MARGIN
            if any(
                _boxes_overlap(p, sizes[j], q, sizes[i], clear)
                for i in range(len(start))
                for q in ((start[i], end[i]) if i != j else (end[i],))
            ):
                continue
            if any(_boxes_overlap(p, sizes[j], q, s, clear) for q, s in taken):
                continue
            if any(
                p[0] + w / 2 > x0 and p[0] - w / 2 < x1 and p[1] + h / 2 > y0 and p[1] - h / 2 < y1
                for x0, x1, y0, y1 in obstacles
            ):
                continue
            out.append(p)
    out.sort(key=lambda p: (math.dist(start[j], p) + math.dist(p, end[j]), p))
    return out


def _with_parking(n, sizes, start, end, obstacles, safe, cost, parked):
    """Best plan that first parks one dish (or two) on free spots, then sorts."""
    for k in (1, 2):
        best = None
        for group in combinations(range(n), k):
            spots, taken = {}, []
            for j in group:
                cand = _park_spots(j, sizes, start, end, obstacles, taken)
                if not cand:
                    break
                spots[j] = cand[0]
                taken.append((cand[0], sizes[j]))
            else:
                first = [(j, start[j], spots[j]) for j in group]
                for order in permutations(range(n)):
                    moves = first + [(i, spots.get(i, start[i]), end[i]) for i in order]
                    if safe(moves):
                        c = cost(moves) + sum(math.dist(start[j], spots[j]) for j in group)
                        if best is None or (c, group, order) < best[0]:
                            best = ((c, group, order), moves)
        if best is not None:
            parked.extend(best[0][1])
            return best
    return None


def _verify_sweeps(dish_paths, sizes, height, frames) -> float:
    """The eval planner's exact slab test and sampled clearance; raise if dishes touch."""
    n = len(dish_paths)
    for f in range(frames - 1):
        for i, j in combinations(range(n), 2):
            low, high = 0.0, 1.0
            for axis in range(3):
                off = (height[i] - height[j]) / 2 if axis == 2 else 0.0
                d0 = dish_paths[i][f][axis] - dish_paths[j][f][axis] + off
                d1 = dish_paths[i][f + 1][axis] - dish_paths[j][f + 1][axis] + off
                radius = (
                    (height[i] + height[j]) / 2
                    if axis == 2
                    else (sizes[i][axis] + sizes[j][axis]) / 2
                )
                v = d1 - d0
                if abs(v) < 1e-10:
                    if abs(d0) >= radius:
                        low, high = 1.0, 0.0
                        break
                else:
                    t0, t1 = (-radius - d0) / v, (radius - d0) / v
                    low, high = max(low, min(t0, t1)), min(high, max(t0, t1))
            if low < high:
                raise ValueError(f"dishes {i},{j} intersect between frames {f},{f + 1}")
    minimum = float("inf")
    for f in range(frames - 1):
        for sub in range(11):
            u = sub / 10
            pos = [[a * (1 - u) + b * u for a, b in zip(p[f], p[f + 1])] for p in dish_paths]
            for i, j in combinations(range(n), 2):
                a, b = pos[i], pos[j]
                gaps = [abs(a[k] - b[k]) - (sizes[i][k] + sizes[j][k]) / 2 for k in (0, 1)]
                gaps.append(max(a[2] - (b[2] + height[j]), b[2] - (a[2] + height[i])))
                minimum = min(minimum, max(gaps))
    if minimum < 0.01:
        raise ValueError(f"unsafe dish sweep: clearance {minimum}")
    return minimum
