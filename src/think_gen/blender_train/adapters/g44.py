"""G-44 breadth-first search on a tree: move the agent from the root to the target leaf, one node
per step.

Parameters (all 10,000 clips): ``nodes`` (9..25 entries ``{"id", "level", "center": [x, y]}``,
canvas px, x 100..924, y 134..924; level 0 is the root, one row of nodes per level),
``edges`` (``[parent, child]`` pairs, child one level below its parent, ``len(nodes) - 1``
edges: a tree on 10,000/10,000), ``start_id`` (always the root 0) and ``end_id`` (a leaf on
the deepest level, 4..6 levels down). The route is not a parameter (Appendix B "NS"); the
solver is the unique tree path, found by walking parents up from ``end_id``
(:func:`tree_path`). It reproduces the tracked agent on 200/200 staged clips (gate G1).

Facts measured 2026-11-23 on staged clips:

* 1024^2, 16 fps, background (251, 253, 250);
* stop motion: ``frames = 6 + 6 * moves`` (4 -> 30, 5 -> 36, 6 -> 42 on 200/200); the agent
  sits on route node ``k`` for frames ``6k .. 6k + 5`` and jumps to the next node between
  two frames, with no in-between position (tracked yellow centroid, clip 00000042: constant
  to 0.2 px within each hold, jumps on frames 6, 12, ...);
* nodes are 20 px discs: a ~4 px dark outline (63, 71, 70) round a 16 px fill, plain
  (107, 138, 194), start (83, 153, 84), end (205, 68, 70); edges are ~5 px light-green
  (110, 175, 120) lines between node centres, drawn under the nodes;
* the agent is a yellow (252, 254, 0) smiley: a 24 px disc with a ~4 px dark (71, 67, 58)
  rim, two 5.5 px eyes at (+-8, -1.5) and a smile (lower half annulus, radii 11..15, centred 9 px
  below the face centre), centred 38 px above its node and drawn
  over it.

Source drawing defect (counted over all 10,000): ``edge_under_node`` - an edge passes within
the 20 px disc of a node it does not join, so the disc hides it and the drawing suggests an
adjacency the tree does not have: 1,981 clips. The edges never cross (0 / 10,000).

Natural-design register (``scripts/blender_train/g44_register.py``, all 10,000 clips): the
tube layout (:func:`tube_plan`) detours round a foreign dock in 4,357 clips (this resolves
``edge_under_node``) and is refused in 719 clips (7.2 %), where two tubes of one dock leave it
nearly collinear (the source's lines overlap there too) or two tubes of different docks run
closer than a tube apart; the design raises on those clips.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np

from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

if TYPE_CHECKING:  # params imports pyarrow, absent from Blender's Python
    from think_gen.blender_train.params import SourceClip

FAMILY = "G-44"
FPS = 16.0
HOLD = 6  # frames per node
NODE_R, NODE_FILL_R = 20.0, 16.0
EDGE_W = 5.0
AGENT_DY = -38.0  # agent centre above its node
AGENT_R, AGENT_RIM_R, AGENT_RIM_W = 24.0, 28.0, 4.0  # PIL rings are drawn inward
EYE_R, EYE_DX, EYE_DY = 5.5, 8.0, -1.5
BACKGROUND = (251, 253, 250)
EDGE = (110, 175, 120)
OUTLINE = (63, 71, 70)
PLAIN, START, END = (107, 138, 194), (83, 153, 84), (205, 68, 70)
AGENT, FACE = (252, 254, 0), (71, 67, 58)


def frame_count(moves: int) -> int:
    """Source frame count for a route of ``moves`` steps."""
    return HOLD * (moves + 1)


def tree_path(edges: list, start: int, end: int) -> list[int]:
    """The unique root-to-leaf path: walk parents up from ``end``."""
    parent: dict[int, int] = {}
    for a, b in edges:
        if b in parent:
            raise ValueError(f"node {b} has two parents")
        parent[b] = a
    path = [end]
    while path[-1] != start:
        if path[-1] not in parent:
            raise ValueError("end node is not below the start node")
        path.append(parent[path[-1]])
    return path[::-1]


def smile_points() -> list[list[float]]:
    """Closed band of the smile: the lower half of an annulus centred 9 px below the face
    centre, radii 11..15 (fitted on clip 00000042: arc ends at (+-12.5, 9), lowest at y 22)."""
    outer = [(15.0 * math.cos(math.radians(a)), 9.0 + 15.0 * math.sin(math.radians(a)))
             for a in range(0, 181, 15)]  # fmt: skip
    inner = [(11.0 * math.cos(math.radians(a)), 9.0 + 11.0 * math.sin(math.radians(a)))
             for a in range(180, -1, -15)]  # fmt: skip
    return [[round(x, 2), round(y, 2)] for x, y in outer + inner]


def seg_point_dist(p: list[float], a: list[float], b: list[float]) -> float:
    """Distance from ``p`` to segment ``ab``."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(a[0] + t * dx - p[0], a[1] + t * dy - p[1])


# --- natural-design layout (pure Python, shared by the design and the tests) -----------------
# The natural design (``designs/g44.py``) mounts a capsule dock on every node of a wall panel
# and joins parent and child docks with a pneumatic tube that runs along the panel behind the
# docks, on the source edge (centre to centre), so tube spacing is the source's line spacing.
# Where the straight run would pass behind a dock it does not serve (the source's
# ``edge_under_node``: the disc hides the line and the drawing suggests an adjacency the tree
# does not have) the tube is routed round that dock, as real tube runs are. The capsule never
# travels visibly along a tube (the source jumps between frames), so tube shape does not touch
# the agent's track. Sizes are canvas px.
DOCK_HW, DOCK_HW_END, DOCK_HH = 24.0, 30.0, 12.0
TUBE_R = 3.5
DOCK_CLEAR = 5.0  # tube surface to a foreign dock
TUBE_GAP = 2.5  # tube surface to tube surface
DETOUR_PAD = 5.0  # extra room for a detour corner (corner cutting stays outside the dock)


def dock_half_width(scene: dict, k: int) -> float:
    """Half width of node ``k``'s dock (start and goal docks are a little wider)."""
    return DOCK_HW_END if k in (scene["start_node"], scene["end_node"]) else DOCK_HW


def dock_rect(scene: dict, k: int, pad: float = 0.0) -> tuple[float, float, float, float]:
    """Axis-aligned dock rectangle ``(x0, y0, x1, y1)`` grown by ``pad``."""
    x, y = scene["nodes"][str(k)]
    hw, hh = dock_half_width(scene, k) + pad, DOCK_HH + pad
    return (x - hw, y - hh, x + hw, y + hh)


def _seg_rect(a: tuple, b: tuple, r: tuple) -> bool:
    """Does segment ``ab`` meet the axis-aligned rectangle ``r = (x0, y0, x1, y1)``?"""
    x0, y0, x1, y1 = r
    (ax, ay), (bx, by) = a, b
    t0, t1 = 0.0, 1.0
    dx, dy = bx - ax, by - ay
    for p, q in ((-dx, ax - x0), (dx, x1 - ax), (-dy, ay - y0), (dy, y1 - ay)):
        if p == 0:
            if q < 0:
                return False
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return False
    return True


def _hits(path: list, rects: dict) -> list:
    """Rect keys a polyline meets, in order along the path."""
    out = []
    for a, b in zip(path, path[1:]):
        for k, r in rects.items():
            if k not in out and _seg_rect(a, b, r):
                out.append(k)
    return out


def _smooth(path: list, rounds: int = 2) -> list:
    """Chaikin corner cutting that keeps both end points (rounded tube bends)."""
    for _ in range(rounds):
        if len(path) < 3:
            return path
        out = [path[0]]
        for a, b in zip(path[:-1], path[1:]):
            out.append((0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]))
            out.append((0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1]))
        out.append(path[-1])
        path = [out[0]] + out[2:-2] + [out[-1]]
    return path


def _length(path: list) -> float:
    return sum(math.dist(p, q) for p, q in zip(path, path[1:]))


def _route(a: tuple, b: tuple, rects: dict, big: dict, depth: int = 0) -> list | None:
    """Shortest polyline from ``a`` to ``b`` missing ``rects``; detour corners sit outside
    ``big`` (the same rects grown by ``DETOUR_PAD``) so rounding the bends stays clear."""
    if not _hits([a, b], rects):
        return [a, b]
    if depth >= 3:
        return None
    k = _hits([a, b], rects)[0]
    x0, y0, x1, y1 = big[k]
    best = None
    for w in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
        p1 = _route(a, w, rects, big, depth + 1)
        p2 = _route(w, b, rects, big, depth + 1) if p1 else None
        if p1 and p2:
            cand = p1 + p2[1:]
            if best is None or _length(cand) < _length(best):
                best = cand
    return best


def _dense(path: list, step: float = 3.0) -> np.ndarray:
    """Points along a polyline every ~``step`` px."""
    out = []
    for a, b in zip(path, path[1:]):
        n = max(1, int(math.dist(a, b) / step))
        out += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
    return np.asarray(out + [path[-1]], float)


def _point_poly(pts: np.ndarray, q: list) -> np.ndarray:
    """Distance of every point in ``pts`` to the polyline ``q``."""
    a = np.asarray(q[:-1], float)
    d = np.asarray(q[1:], float) - a
    dd = np.maximum((d * d).sum(1), 1e-9)
    t = np.clip(((pts[:, None, :] - a[None]) * d[None]).sum(-1) / dd[None], 0.0, 1.0)
    near = a[None] + t[..., None] * d[None]
    return np.sqrt(((near - pts[:, None, :]) ** 2).sum(-1)).min(1)


def _outside(pts: np.ndarray, r: tuple) -> np.ndarray:
    x0, y0, x1, y1 = r
    return ~((pts[:, 0] >= x0) & (pts[:, 0] <= x1) & (pts[:, 1] >= y0) & (pts[:, 1] <= y1))


SHARED_PAD = 14.0  # px round a shared dock where its tubes may converge
FAN_DEG = 15.0  # tubes leaving one dock within this angle get separate, offset ports


def ports(scene: dict) -> dict[tuple[int, int], tuple[float, float]]:
    """Port point (behind the dock) of every tube end, keyed ``(node, other node)``.

    Tubes leaving one dock in nearly the same direction (consecutive angles within
    ``FAN_DEG``) would emerge side by side and read as one tube: they get ports offset across
    their mean direction by one tube pitch each (a group spans at most ``FAN_DEG``). Other
    tubes attach at the dock centre, on the source line.
    """
    pos = {int(k): tuple(v) for k, v in scene["nodes"].items()}
    nbrs: dict[int, list[int]] = {k: [] for k in pos}
    for a, b in scene["edges"]:
        nbrs[a].append(b)
        nbrs[b].append(a)
    pitch = 2 * TUBE_R + TUBE_GAP + 1.0
    out = {}
    for k, ns in nbrs.items():
        x, y = pos[k]
        ang = sorted((math.atan2(pos[n][1] - y, pos[n][0] - x), n) for n in ns)
        groups: list[list[tuple[float, int]]] = []
        for item in ang:
            if groups and math.degrees(item[0] - groups[-1][0][0]) < FAN_DEG:
                groups[-1].append(item)
            else:
                groups.append([item])
        if len(groups) > 1 and math.degrees(groups[0][-1][0] + 2 * math.pi - groups[-1][0][0]) < (
            FAN_DEG
        ):
            groups[0] = groups.pop() + groups[0]
        for g in groups:
            mx = sum(math.cos(t) for t, _ in g)
            my = sum(math.sin(t) for t, _ in g)
            m = math.atan2(my, mx)
            nx, ny = -math.sin(m), math.cos(m)
            # order across the fan: by the side each tube lies on relative to the mean
            g = sorted(g, key=lambda it: math.sin(it[0] - m))
            hw, hh = dock_half_width(scene, k) - 2.0, DOCK_HH - 2.0
            o_max = min(hw / max(abs(nx), 1e-6), hh / max(abs(ny), 1e-6))
            step = pitch if len(g) < 2 else min(pitch, 2 * o_max / (len(g) - 1))
            for i, (_, n) in enumerate(g):
                o = (i - (len(g) - 1) / 2) * step
                out[(k, n)] = (x + o * nx, y + o * ny)
    return out


def tube_plan(scene: dict) -> tuple[dict[tuple[int, int], list], list[str]]:
    """Tube centre lines per edge (canvas px) and the problems that make a clip unbuildable.

    Problems: a tube that cannot be routed round foreign docks, and two tubes closer than
    ``2 * TUBE_R + TUBE_GAP`` outside the dock they share (they would read as one tube).
    """
    pos = {int(k): tuple(v) for k, v in scene["nodes"].items()}
    edges = [tuple(e) for e in scene["edges"]]
    clear = {k: dock_rect(scene, k, TUBE_R + DOCK_CLEAR) for k in pos}
    big = {k: dock_rect(scene, k, TUBE_R + DOCK_CLEAR + DETOUR_PAD) for k in pos}
    port = ports(scene)
    tubes, problems = {}, []
    for a, b in edges:
        others = {k: r for k, r in clear.items() if k not in (a, b)}
        pa, pb = port[(a, b)], port[(b, a)]
        path = _route(pa, pb, others, {k: big[k] for k in others})
        if path is None:
            problems.append(f"unroutable tube {a}-{b}")
            path = [pa, pb]
        smooth = _smooth(path)
        # Rounded bends where they clear every dock, else elbow fittings at the corners.
        path = smooth if not _hits(smooth, others) else path
        if _hits(path, others):
            problems.append(f"tube {a}-{b} grazes a dock")
        tubes[(a, b)] = path
    need = 2 * TUBE_R + TUBE_GAP
    dense = {e: _dense(p) for e, p in tubes.items()}
    keys = sorted(tubes)
    for i, e in enumerate(keys):
        for f in keys[i + 1 :]:
            pts = dense[e]
            shared = set(e) & set(f)
            for k in shared:
                pts = pts[_outside(pts, dock_rect(scene, k, SHARED_PAD))]
            # Tubes of one dock may run side by side out of it (a bundle), never through
            # each other; tubes of different docks keep a visible gap.
            lim = 2 * TUBE_R + 1.0 if shared else need
            if len(pts) and _point_poly(pts, tubes[f]).min() < lim:
                kind = "bundled" if shared else "separate"
                problems.append(f"{kind} tubes {e[0]}-{e[1]} and {f[0]}-{f[1]} touch")
    return tubes, problems


# Context props of the natural design and their footprints (canvas px, w x h).
PROP_SIZES = {
    "control_box": (96.0, 78.0),
    "pressure_gauge": (64.0, 64.0),
    "blower": (92.0, 92.0),
    "tube_coil": (84.0, 84.0),
}
PROP_CLEAR = 14.0  # px between a prop and any dock or tube
PROP_BOX = (60.0, 60.0, 964.0, 964.0)  # props stay inside the camera frame


def prop_spots(scene: dict, tubes: dict) -> dict[str, tuple[float, float]]:
    """Centre (canvas px) of each context prop that fits clear of every dock and tube.

    Candidates lie on a 16 px grid over the panel; each prop takes the free candidate
    farthest from the panel centre and from props already placed (corners and edges first).
    A prop with no free spot is left out.
    """
    pts = np.concatenate([_dense(p, 6.0) for p in tubes.values()]) if tubes else np.zeros((0, 2))
    rects = [dock_rect(scene, int(k)) for k in scene["nodes"]]
    placed: dict[str, tuple[float, float]] = {}
    grid = np.arange(PROP_BOX[0], PROP_BOX[2] + 1, 16.0)
    for name, (w, h) in PROP_SIZES.items():
        best, best_score = None, -1.0
        for cx in grid:
            for cy in grid:
                x0, y0, x1, y1 = cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
                if x0 < PROP_BOX[0] or y0 < PROP_BOX[1] or x1 > PROP_BOX[2] or y1 > PROP_BOX[3]:
                    continue
                c = PROP_CLEAR
                if any(x0 - c < r[2] and r[0] < x1 + c and y0 - c < r[3] and r[1] < y1 + c
                       for r in rects):  # fmt: skip
                    continue
                if len(pts):
                    g = c + TUBE_R
                    inside = ((pts[:, 0] > x0 - g) & (pts[:, 0] < x1 + g)
                              & (pts[:, 1] > y0 - g) & (pts[:, 1] < y1 + g))  # fmt: skip
                    if inside.any():
                        continue
                if any(abs(cx - px) < (w + PROP_SIZES[n][0]) / 2 + 8
                       and abs(cy - py) < (h + PROP_SIZES[n][1]) / 2 + 8
                       for n, (px, py) in placed.items()):  # fmt: skip
                    continue
                score = math.hypot(cx - 512, cy - 512) + 0.5 * min(
                    (math.hypot(cx - px, cy - py) for px, py in placed.values()), default=0.0
                )
                if score > best_score:
                    best, best_score = (float(cx), float(cy)), score
        if best is not None:
            placed[name] = best
    return placed


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-44 record."""
    p = clip.parameters
    nodes = {int(n["id"]): n for n in p["nodes"]}
    pos = {k: [float(n["center"][0]), float(n["center"][1])] for k, n in nodes.items()}
    edges = [(int(a), int(b)) for a, b in p["edges"]]
    if len(edges) != len(nodes) - 1:
        raise ValueError(f"{clip.clip_id}: not a tree")
    s, t = int(p["start_id"]), int(p["end_id"])
    route = tree_path(edges, s, t)
    moves = len(route) - 1
    frames = frame_count(moves)
    flags = []
    under = sum(
        1
        for a, b in edges
        for k in pos
        if k not in (a, b) and seg_point_dist(pos[k], pos[a], pos[b]) < NODE_R
    )
    if under:
        flags.append("edge_under_node")
    ents: list[Entity] = []
    for i, (a, b) in enumerate(edges):
        (x0, y0), (x1, y1) = pos[a], pos[b]
        ents.append(
            Entity(
                f"edge_{i}",
                "tube",
                "static",
                Geom("segment", {"length": math.hypot(x1 - x0, y1 - y0), "width": EDGE_W}),
                EDGE,
                constant_track(frames, x=x0, y=y0, angle=round(math.degrees(
                    math.atan2(-(y1 - y0), x1 - x0)), 3)),  # fmt: skip
                attrs={"a": a, "b": b},
            )
        )
    for k in sorted(pos):
        x, y = pos[k]
        ents.append(
            Entity(
                f"node_rim_{k}",
                "node_rim",
                "static",
                Geom("circle", {"r": NODE_R}),
                OUTLINE,
                constant_track(frames, x=x, y=y),
                attrs={"node": k},
            )
        )
        eid, role, col = (
            ("start", "marker", START)
            if k == s
            else ("goal", "marker", END)
            if k == t
            else (f"node_{k}", "static", PLAIN)
        )
        ents.append(
            Entity(
                eid,
                "station",
                role,
                Geom("circle", {"r": NODE_FILL_R}),
                col,
                constant_track(frames, x=x, y=y),
                attrs={"node": k, "level": int(nodes[k]["level"])},
            )
        )
    track = []
    for f in range(frames):
        x, y = pos[route[min(f // HOLD, moves)]]
        track.append(state(x, y + AGENT_DY))
    ents.append(
        Entity(
            "agent", "agent", "task", Geom("circle", {"r": AGENT_R}), AGENT, track,
            answer_dependent=True,
        )
    )  # fmt: skip
    parts = [
        ("agent_rim", Geom("ring", {"r": AGENT_RIM_R, "width": AGENT_RIM_W}), 0.0, 0.0),
        ("agent_eye_l", Geom("circle", {"r": EYE_R}), -EYE_DX, EYE_DY),
        ("agent_eye_r", Geom("circle", {"r": EYE_R}), EYE_DX, EYE_DY),
        ("agent_smile", Geom("poly", {"points": smile_points()}), 0.0, 0.0),
    ]
    for eid, geom, dx, dy in parts:
        ents.append(
            Entity(
                eid,
                "agent_part",
                "task",
                geom,
                FACE,
                [state(st["x"] + dx, st["y"] + dy) for st in track],
                answer_dependent=True,
                attrs={"part_of": "agent"},
            )
        )
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"route": route, "moves": moves},
        background=BACKGROUND,
        scene={
            "nodes": {str(k): pos[k] for k in sorted(pos)},
            "levels": {str(k): int(nodes[k]["level"]) for k in sorted(nodes)},
            "edges": [list(e) for e in edges],
            "start_node": s,
            "end_node": t,
            "edge_under_node": under,
        },
        events=[{"frame": HOLD * m, "type": "arrive", "node": route[m]} for m in
                range(1, moves + 1)],  # fmt: skip
        flags=flags,
    )
