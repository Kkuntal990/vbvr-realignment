"""G-32 undirected graph navigation: move the agent from the start node to the end node along a
minimum-step path over undirected edges.

Parameters (all 10,000 clips): ``num_nodes`` 4..8, ``nodes`` ``{id: [x, y]}`` (canvas px,
120..904, centres at least 240 px apart), ``edges`` an adjacency dict ``{id: [neighbours]}``
(symmetric on 10,000/10,000; 3..13 undirected edges), ``start_node`` (always 0), ``end_node``
and ``path`` (node list, 1..7 moves). ``path`` is a valid walk and a minimum-step route on
10,000/10,000 clips; 1,348 clips have several minimum-step routes (``tied_routes``) and the
clip's agent follows ``path`` (checked by gate G1 on every staged clip, the wrong-route
controls in ``scripts/blender_train/g32_answer_control.py``).

Facts measured 2026-11-23 on staged clips:

* 1024^2, 16 fps, background (251, 253, 250);
* ``frames = 10 + 15 * moves``: the agent holds on the start node for frames 0..5, then each
  move takes 15 frames: 14 frames of linear motion reaching the next node on frame
  ``19 + 15 m`` (fraction ``(f - 5 - 15 m) / 14``) and one hold frame; after the last
  arrival it holds 5 frames (tracked purple centroid within 1 px, clips 00001289, 00002529);
* nodes are 60 px discs with a ~2 px black outline (plain nodes filled with the background,
  start (0, 254, 0), end (253, 0, 0)), drawn over the edges; edges are ~5 px black lines
  between node centres, so an edge that passes through a non-incident node is hidden inside
  that node's disc and reads as two edges meeting there (``edge_through_node``, below);
* the agent is a (128, 0, 127) upward triangle with a thin dark outline, apex 27 px above
  the node centre, base 14 px below, 48 px wide (purple bbox x -22..+20, y -25..+13).

Drawing defects of the source (counted over all 10,000 clips; the natural design resolves or
refuses them, see :func:`road_plan`):

* ``edge_through_node`` - an edge passes within the 60 px disc of a node it does not join:
  5,546 clips (1,302 within 10 px of the centre). The source shows an adjacency that the
  parameters do not have;
* ``crossing_edges`` - two edges without a common node cross: 7,877 clips (median 2
  crossings, up to 29). A road network shows a crossing as a junction unless one road
  bridges the other.

Natural-design register (``scripts/blender_train/g32_register.py``, all 10,000 clips, default
planner constants): a road plan exists for 8,811 clips; 1,189 (11.9 %) are refused
(``no_road_plan``: fans of roads too tight at a junction, pass-throughs too close to a junction
centre or to a road end to bridge, or three roads crossing each other pairwise) and the
design raises on them. Of the planned clips 2,470 need no bridge, 3,197 one, 2,033 two to
three, 586 four or more (up to 7); 2,988 use offset road mouths and 3,876 at least one
curved road (5,486 curved roads in all).
"""

from __future__ import annotations

import itertools
import math
from collections import deque
from typing import TYPE_CHECKING

from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

if TYPE_CHECKING:  # params imports pyarrow, absent from Blender's Python
    from think_gen.blender_train.params import SourceClip

FAMILY = "G-32"
FPS = 16.0
HOLD_START, PER_MOVE, MOVE_FRAMES, HOLD_END = 6, 15, 14, 5
NODE_R = 60.0
OUTLINE = 2.0
EDGE_W = 5.0
AGENT_POLY = [[0.0, -27.0], [-24.0, 14.0], [24.0, 14.0]]
BACKGROUND = (251, 253, 250)
BLACK = (0, 0, 0)
START, END, AGENT = (0, 254, 0), (253, 0, 0), (128, 0, 127)


def frame_count(moves: int) -> int:
    """Source frame count for a route of ``moves`` steps."""
    return HOLD_START + PER_MOVE * moves - 1 + HOLD_END


def graph(p: dict) -> tuple[dict[int, list[float]], list[tuple[int, int]], dict[int, list[int]]]:
    """(positions, sorted undirected edges, adjacency in parameter order) of a clip."""
    pos = {int(k): [float(v[0]), float(v[1])] for k, v in p["nodes"].items()}
    adj = {int(k): [int(x) for x in v] for k, v in p["edges"].items()}
    edges = sorted({(min(a, b), max(a, b)) for a, bs in adj.items() for b in bs})
    return pos, edges, adj


def count_shortest(adj: dict[int, list[int]], start: int, end: int) -> tuple[int, int]:
    """(minimum steps, number of minimum-step routes) from ``start`` to ``end``."""
    dist, cnt = {start: 0}, {start: 1}
    q = deque([start])
    while q:
        u = q.popleft()
        for v in adj[u]:
            if v not in dist:
                dist[v], cnt[v] = dist[u] + 1, cnt[u]
                q.append(v)
            elif dist[v] == dist[u] + 1:
                cnt[v] += cnt[u]
    if end not in dist:
        raise ValueError("end node unreachable")
    return dist[end], cnt[end]


def shortest_routes(adj: dict[int, list[int]], start: int, end: int) -> list[list[int]]:
    """Every minimum-step route (used by the wrong-route controls)."""
    steps, _ = count_shortest(adj, start, end)
    out: list[list[int]] = []

    def walk(path: list[int]) -> None:
        if len(path) - 1 == steps:
            if path[-1] == end:
                out.append(list(path))
            return
        for v in adj[path[-1]]:
            if v not in path:
                walk(path + [v])

    walk([start])
    return out


def agent_track(points: list[list[float]], frames: int) -> list[tuple[float, float]]:
    """Per-frame agent centre for a node route (see the module docstring for the timing)."""
    out = []
    for f in range(frames):
        m, u = 0, 0.0
        k = f - (HOLD_START - 1)
        if k > 0:
            m, j = divmod(k - 1, PER_MOVE)
            u = min((j + 1) / MOVE_FRAMES, 1.0)
            if m >= len(points) - 1:
                m, u = len(points) - 2, 1.0
        (x0, y0), (x1, y1) = points[m], points[m + 1]
        out.append((x0 + (x1 - x0) * u, y0 + (y1 - y0) * u))
    return out


def seg_point_dist(p: list[float], a: list[float], b: list[float]) -> tuple[float, float]:
    """(distance from ``p`` to segment ``ab``, parameter of the closest point)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(a[0] + t * dx - p[0], a[1] + t * dy - p[1]), t


def segments_cross(a: list[float], b: list[float], c: list[float], d: list[float]) -> bool:
    """Proper intersection of segments ``ab`` and ``cd``."""

    def orient(p: list[float], q: list[float], r: list[float]) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    return (orient(a, b, c) > 0) != (orient(a, b, d) > 0) and (orient(c, d, a) > 0) != (
        orient(c, d, b) > 0
    )


def drawing_defects(pos: dict, edges: list) -> dict[str, int]:
    """Counts of the source drawing defects named in the module docstring."""
    through = sum(
        1
        for a, b in edges
        for k in pos
        if k not in (a, b) and seg_point_dist(pos[k], pos[a], pos[b])[0] < NODE_R
    )
    cross = sum(
        1
        for (a, b), (c, d) in itertools.combinations(edges, 2)
        if len({a, b, c, d}) == 4 and segments_cross(pos[a], pos[b], pos[c], pos[d])
    )
    return {"edge_through_node": through, "crossing_edges": cross}


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-32 record."""
    p = clip.parameters
    pos, edges, adj = graph(p)
    s, t = int(p["start_node"]), int(p["end_node"])
    route = [int(v) for v in p["path"]]
    if route[0] != s or route[-1] != t or any(b not in adj[a] for a, b in zip(route, route[1:])):
        raise ValueError(f"{clip.clip_id}: path is not a walk from start to end")
    steps, ties = count_shortest(adj, s, t)
    if steps != len(route) - 1:
        raise ValueError(f"{clip.clip_id}: path is not a minimum-step route")
    flags = []
    if ties > 1:
        flags.append("tied_routes")
    defects = drawing_defects(pos, edges)
    flags += [k for k, v in defects.items() if v]
    moves = len(route) - 1
    frames = frame_count(moves)
    ents: list[Entity] = []
    for i, (a, b) in enumerate(edges):
        (x0, y0), (x1, y1) = pos[a], pos[b]
        ang = math.degrees(math.atan2(-(y1 - y0), x1 - x0))
        ents.append(
            Entity(
                f"edge_{i}",
                "road",
                "static",
                Geom("segment", {"length": math.hypot(x1 - x0, y1 - y0), "width": EDGE_W}),
                BLACK,
                constant_track(frames, x=x0, y=y0, angle=round(ang, 3)),
                attrs={"a": a, "b": b},
            )
        )
    for i in sorted(pos):
        if i in (s, t):
            continue
        x, y = pos[i]
        # Plain nodes are filled with the background, hiding edges that pass under them.
        ents.append(
            Entity(
                f"node_fill_{i}",
                "junction_fill",
                "static",
                Geom("circle", {"r": NODE_R}),
                BACKGROUND,
                constant_track(frames, x=x, y=y),
                attrs={"node": i},
            )
        )
        ents.append(
            Entity(
                f"node_{i}",
                "junction",
                "static",
                Geom("ring", {"r": NODE_R, "width": OUTLINE}),
                BLACK,
                constant_track(frames, x=x, y=y),
                attrs={"node": i},
            )
        )
    for eid, kind, node, col in (("start", "start_node", s, START), ("goal", "end_node", t, END)):
        ents.append(
            Entity(
                eid,
                kind,
                "marker",
                Geom("circle", {"r": NODE_R}),
                col,
                constant_track(frames, x=pos[node][0], y=pos[node][1]),
                attrs={"node": node},
            )
        )
    pts = [pos[k] for k in route]
    ents.append(
        Entity(
            "agent",
            "agent",
            "task",
            Geom("poly", {"points": AGENT_POLY}),
            AGENT,
            [state(x, y) for x, y in agent_track(pts, frames)],
            answer_dependent=True,
        )
    )
    arrivals = [HOLD_START - 1 + PER_MOVE * m + MOVE_FRAMES for m in range(moves)]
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
            "nodes": {str(k): v for k, v in sorted(pos.items())},
            "edges": [list(e) for e in edges],
            "directed": False,
            "start_node": s,
            "end_node": t,
            "tied_routes": ties,
            "drawing_defects": defects,
        },
        events=[{"frame": HOLD_START - 1, "type": "depart"}]
        + [{"frame": f, "type": "arrive", "node": route[m + 1]} for m, f in enumerate(arrivals)],
        flags=flags,
    )


# --- natural-design road plan (pure Python + numpy, shared by the design and the tests) -------
# The natural design (``designs/g32.py``) stages every node as a paved junction plaza and every
# edge as a single-lane road between two plazas. Real roads cannot do what the source's thin
# lines do: two roads that cross without a junction must be grade-separated, a road that
# passes a junction it does not join must bridge it or keep clear of it, and roads that leave
# one plaza at a small angle must leave by separate mouths or they merge into one carriageway.
# The plan chooses per road a shape - straight, with its mouths shifted sideways by
# ``ROAD_OFFSETS`` (preferred), or gently curved, leaving and entering the plazas
# ``CURVE_DEFLECT`` degrees off the straight line (only where no straight road fits) - and
# whether it is carried on a bridge (level 1: ramps of ``RAMP`` px up from both plazas, deck
# in between). A clip with no plan is refused by the design (defect register:
# ``no_road_plan``). Sizes are canvas px.
PLAZA_R = 60.0  # junction plaza radius = source node radius
ROAD_HALF = 12.0  # half width of the road band (asphalt + kerbs)
ROAD_GAP = 6.0  # verge between two road bands
ROAD_OFFSETS = (0.0, 20.0, -20.0, 40.0, -40.0)
CURVE_DEFLECT = (0.0, 20.0, -20.0, 40.0, -40.0)  # deg; 0/0 is the straight road again
CURVES = 1.0  # 0 disables curved roads (what-if census)
RAMP = 40.0  # plan length of a bridge ramp
MIN_CROSS_DEG = 12.0  # a bridge crosses a road at no shallower angle
SAMPLES = 40
SEARCH_BUDGET = 30000
PLAZA_BRIDGE = 1.0  # 1: a bridge may pass over a junction it does not join; 0: never
PLAZA_CORE = 30.0  # px: a bridge never passes closer than this to a junction centre (car stop)


def _arc(pts):  # noqa: ANN001, ANN202
    import numpy as np

    return np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])


def _road_shape(pa: list, pb: list, oa: float, ob: float) -> tuple:
    """(centre-line samples, arc length) of a straight road leaving plaza ``a`` with mouth
    offset ``oa`` and entering plaza ``b`` with offset ``ob`` (offsets to the left of a->b)."""
    import numpy as np

    pa, pb = np.asarray(pa, float), np.asarray(pb, float)
    d = pb - pa
    u = d / np.linalg.norm(d)
    n = np.array([-u[1], u[0]])
    a = pa + oa * n + math.sqrt(PLAZA_R**2 - oa**2) * u
    b = pb + ob * n - math.sqrt(PLAZA_R**2 - ob**2) * u
    t = np.linspace(0.0, 1.0, SAMPLES)[:, None]
    pts = a + t * (b - a)
    return pts, _arc(pts)


def _curve_shape(pa: list, pb: list, da: float, db: float) -> tuple:
    """(samples, arc length) of a curved road: it leaves plaza ``a`` ``da`` deg off the
    straight line and enters plaza ``b`` ``db`` deg off it (a cubic Bezier between the mouths,
    tangent to those directions)."""
    import numpy as np

    pa, pb = np.asarray(pa, float), np.asarray(pb, float)
    ang = math.atan2(pb[1] - pa[1], pb[0] - pa[0])
    ea = ang + math.radians(da)
    eb = ang + math.pi - math.radians(db)
    ua = np.array([math.cos(ea), math.sin(ea)])
    ub = np.array([math.cos(eb), math.sin(eb)])
    a, b = pa + PLAZA_R * ua, pb + PLAZA_R * ub
    h = float(np.linalg.norm(b - a)) / 3
    t = np.linspace(0.0, 1.0, SAMPLES)[:, None]
    p1, p2 = a + h * ua, b + h * ub
    pts = (1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t**2 * p2 + t**3 * b
    return pts, _arc(pts)


def _shape_options(pa: list, pb: list) -> list[tuple]:
    """``(kind, p, q, samples, arc, cost)`` for every allowed shape of one road."""
    out = []
    for oa in ROAD_OFFSETS:
        for ob in ROAD_OFFSETS:
            if max(abs(oa), abs(ob)) + ROAD_HALF > PLAZA_R - 2:
                continue
            pts, s = _road_shape(pa, pb, oa, ob)
            cost = (oa != 0) + (ob != 0) + 0.5 * (abs(oa) > 20) + 0.5 * (abs(ob) > 20)
            out.append(("straight", oa, ob, pts, s, cost))
    if CURVES:
        for da in CURVE_DEFLECT:
            for db in CURVE_DEFLECT:
                if da == 0 and db == 0:
                    continue
                pts, s = _curve_shape(pa, pb, da, db)
                cost = 3 + (abs(da) > 20) + (abs(db) > 20) + 0.5 * (da != 0) * (db != 0)
                out.append(("curve", da, db, pts, s, cost))
    return out


def road_plan(scene: dict) -> dict | None:
    """Shape and level per road (``{"i": [kind, p, q, level, length]}``), or None if no plan.

    Constraints: a road band keeps ``ROAD_GAP`` from every plaza it does not join unless it
    bridges it; two roads of one plaza never overlap outside it; two roads without a common
    plaza that come within a band of each other cross on a bridge (exactly one at level 1,
    crossing at least ``MIN_CROSS_DEG``, the meeting inside the bridge deck); a curved road
    never re-enters its own plazas. Among valid plans the search prefers fewer bridges, then
    straight roads, then smaller offsets.
    """
    import numpy as np

    pos = {int(k): v for k, v in scene["nodes"].items()}
    edges = [tuple(e) for e in scene["edges"]]
    E = len(edges)
    shapes = [_shape_options(pos[a], pos[b]) for a, b in edges]
    cent = np.array([pos[k] for k in sorted(pos)])
    keys = sorted(pos)
    lim = 2 * ROAD_HALF + ROAD_GAP

    def flat(s: np.ndarray, z: tuple) -> bool:
        return z[0] >= RAMP and z[1] <= s[-1] - RAMP

    dom: list[list[tuple[int, int, float]]] = []
    for i, (a, b) in enumerate(edges):
        d = []
        for oi, (_, _, _, pts, s, cost_o) in enumerate(shapes[i]):
            dist = np.linalg.norm(pts[:, None, :] - cent[None], axis=2)
            mask = np.zeros(len(pts), bool)
            core = False
            for kk, k in enumerate(keys):
                if k not in (a, b):
                    mask |= dist[:, kk] < PLAZA_R + ROAD_HALF + ROAD_GAP
                    core |= bool((dist[:, kk] < PLAZA_CORE).any())
                elif (dist[2:-2, kk] < PLAZA_R - 1).any():
                    core = True  # a curve bending back into its own plaza
                    mask[:] = True
            z = (s[mask].min(), s[mask].max()) if mask.any() else None
            for lv in (0, 1):
                if lv == 1 and s[-1] < 2 * RAMP + 10:
                    continue
                if z is not None and (lv == 0 or not PLAZA_BRIDGE or core or not flat(s, z)):
                    continue
                d.append((oi, lv, lv * 10 + cost_o))
        if not d:
            return None
        dom.append(sorted(d, key=lambda v: v[2]))
    conf = {}
    for i, j in itertools.combinations(range(E), 2):
        shared = bool(set(edges[i]) & set(edges[j]))
        pi = np.stack([o[3] for o in shapes[i]])
        pj = np.stack([o[3] for o in shapes[j]])
        close = np.zeros((len(pi), len(pj), SAMPLES, SAMPLES), bool)
        for oi in range(len(pi)):  # chunked: keeps memory flat with curved options
            close[oi] = np.linalg.norm(pi[oi][None, :, None, :] - pj[:, None, :, :], axis=-1) < lim
        ui = np.subtract(pos[edges[i][1]], pos[edges[i][0]])
        uj = np.subtract(pos[edges[j][1]], pos[edges[j][0]])
        cos = abs(float(ui @ uj)) / float(np.linalg.norm(ui) * np.linalg.norm(uj))
        conf[i, j] = (shared, close.any(axis=(2, 3)), close, math.degrees(math.acos(min(1.0, cos))))

    def compat(i: int, vi: tuple, j: int, vj: tuple) -> bool:
        if i > j:
            i, vi, j, vj = j, vj, i, vi
        shared, anyc, close, ang = conf[i, j]
        if not anyc[vi[0], vj[0]]:
            return True
        if shared or vi[1] + vj[1] != 1 or ang < MIN_CROSS_DEG:
            return False
        c = close[vi[0], vj[0]]
        if vi[1] == 1:
            s, m = shapes[i][vi[0]][4], c.any(axis=1)
        else:
            s, m = shapes[j][vj[0]][4], c.any(axis=0)
        return flat(s, (s[m].min(), s[m].max()))

    best: list = [None, 1e9]
    count = [0]

    def dfs(assign: dict, doms: dict, cost: float) -> None:
        count[0] += 1
        if count[0] > SEARCH_BUDGET or cost >= best[1]:
            return
        free = [k for k in range(E) if k not in assign]
        if not free:
            best[0], best[1] = dict(assign), cost
            return
        i = min(free, key=lambda k: len(doms[k]))
        for v in doms[i]:
            if cost + v[2] >= best[1]:
                break
            nd, ok = {}, True
            for j in free:
                if j != i:
                    nd[j] = [w for w in doms[j] if compat(i, v, j, w)]
                    if not nd[j]:
                        ok = False
                        break
            if ok:
                assign[i] = v
                dfs(assign, {**doms, **nd}, cost + v[2])
                del assign[i]

    dfs({}, dict(enumerate(dom)), 0.0)
    if best[0] is None:
        return None
    out = {}
    for i, (oi, lv, _) in sorted(best[0].items()):
        kind, p, q, _, s, _ = shapes[i][oi]
        out[str(i)] = [kind, p, q, lv, round(float(s[-1]), 2)]
    return out


DECK_H = 0.22  # world units: bridge deck top above the plazas (design scale 12 / 1024)


def road_geometry(scene: dict, plan: dict) -> list[dict]:
    """Per road: end nodes, centre-line samples (canvas px, a -> b), arc lengths, level."""
    pos = {int(k): v for k, v in scene["nodes"].items()}
    out = []
    for i, (a, b) in enumerate(scene["edges"]):
        kind, p, q, lv, _ = plan[str(i)]
        shape = _road_shape if kind == "straight" else _curve_shape
        pts, s = shape(pos[a], pos[b], p, q)
        out.append({"i": i, "a": a, "b": b, "kind": kind, "pts": pts.tolist(),
                    "s": s.tolist(), "A": pts[0].tolist(), "B": pts[-1].tolist(),
                    "level": int(lv), "length": float(s[-1])})  # fmt: skip
    return out


def deck_height(level: int, s: float, length: float) -> float:
    """Height (world units) of a road at plan distance ``s`` from its first mouth."""
    if not level:
        return 0.0
    return DECK_H * max(0.0, min(1.0, s / RAMP, (length - s) / RAMP))


# Town blocks: buildings (w x d canvas px, largest first) packed into the free space between
# the roads, then trees in what is left, so the board reads as a small town, not a diagram.
BUILDING_SIZES = ((150.0, 100.0), (100.0, 150.0), (110.0, 80.0), (80.0, 110.0), (80.0, 64.0),
                  (64.0, 80.0), (56.0, 56.0))  # fmt: skip
TREE_SIZE = 40.0
TOWN_CLEAR = 14.0  # px between a building or tree and any road band or plaza
TOWN_BOX = (58.0, 58.0, 966.0, 966.0)  # inside the camera frame
MAX_BUILDINGS, MAX_TREES = 18, 14


def town_spots(scene: dict, roads: list[dict]) -> dict[str, list]:
    """Rectangles ``[cx, cy, w, d]`` for buildings and ``[cx, cy, size]`` for trees (canvas px),
    clear of every plaza and road band and of each other (deterministic greedy fill)."""
    import numpy as np

    pos = np.array([v for v in scene["nodes"].values()], float)
    segs = [(np.asarray(p, float), np.asarray(q, float)) for r in roads
            for p, q in zip(r["pts"], r["pts"][1:])]  # fmt: skip
    step = 12.0
    xs = np.arange(TOWN_BOX[0], TOWN_BOX[2] + 1, step)
    gx, gy = np.meshgrid(xs, xs)
    pts = np.stack([gx.ravel(), gy.ravel()], 1)
    # clearance of every grid point from the network
    clear = np.full(len(pts), 1e9)
    for c in pos:
        clear = np.minimum(clear, np.linalg.norm(pts - c, axis=1) - PLAZA_R)
    for p, q in segs:
        d = q - p
        t = np.clip(((pts - p) @ d) / max(float(d @ d), 1e-9), 0.0, 1.0)
        clear = np.minimum(clear, np.linalg.norm(p + t[:, None] * d - pts, axis=1) - ROAD_HALF)
    taken: list[tuple[float, float, float, float]] = []

    def fits(cx: float, cy: float, w: float, d: float) -> bool:
        x0, y0, x1, y1 = cx - w / 2, cy - d / 2, cx + w / 2, cy + d / 2
        if x0 < TOWN_BOX[0] or y0 < TOWN_BOX[1] or x1 > TOWN_BOX[2] or y1 > TOWN_BOX[3]:
            return False
        inside = (pts[:, 0] >= x0 - TOWN_CLEAR) & (pts[:, 0] <= x1 + TOWN_CLEAR) & (
            pts[:, 1] >= y0 - TOWN_CLEAR) & (pts[:, 1] <= y1 + TOWN_CLEAR)  # fmt: skip
        if (clear[inside] < TOWN_CLEAR + step * 0.71).any():
            return False
        return all(x1 + 10 < a0 or a1 + 10 < x0 or y1 + 10 < b0 or b1 + 10 < y0
                   for a0, b0, a1, b1 in taken)  # fmt: skip

    order = np.argsort(-clear, kind="stable")  # most open spots first
    buildings = []
    for w, d in BUILDING_SIZES:
        for i in order:
            if len(buildings) >= MAX_BUILDINGS:
                break
            cx, cy = pts[i]
            if fits(cx, cy, w, d):
                taken.append((cx - w / 2, cy - d / 2, cx + w / 2, cy + d / 2))
                buildings.append([float(cx), float(cy), w, d])
    trees = []
    for i in order:
        if len(trees) >= MAX_TREES:
            break
        cx, cy = pts[i]
        if fits(cx, cy, TREE_SIZE, TREE_SIZE):
            taken.append((cx - 20, cy - 20, cx + 20, cy + 20))
            trees.append([float(cx), float(cy), TREE_SIZE])
    return {"buildings": buildings, "trees": trees}


PIVOT = 3  # frames the robot car spends turning on the spot after each intermediate arrival
LOOK_AHEAD = 18.0  # px: heading follows the path this far ahead (smooth turn into a mouth)


def _path_point(path: list, s: float) -> tuple[float, float, int]:
    """Point at arc length ``s`` along a polyline and the segment index."""
    for k, (p, q) in enumerate(zip(path, path[1:])):
        d = math.dist(p[:2], q[:2])
        if s <= d or k == len(path) - 2:
            u = 0.0 if d == 0 else max(0.0, min(1.0, s / d))
            return (p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u, k)
        s -= d
    return (path[-1][0], path[-1][1], len(path) - 2)


def car_track(rec_scene: dict, route: list[int], frames: int, roads: list[dict]) -> list[dict]:
    """Per-frame robot-car pose: canvas ``x``, ``y``; world height ``z``; ``heading`` (deg,
    canvas angle, y down) and ``pitch`` (deg, nose up).

    Each move drives centre -> mouth -> along the road -> mouth -> centre at constant speed
    and arrives on the source's arrival frame ``19 + 15 m``; after each intermediate arrival
    the car turns on the spot for ``PIVOT`` frames (differential drive), then leaves. The first
    move leaves on the source's departure frame 5.
    """
    pos = {int(k): v for k, v in rec_scene["nodes"].items()}
    by_pair = {frozenset((r["a"], r["b"])): r for r in roads}
    legs = []
    for m, (u, v) in enumerate(zip(route, route[1:])):
        r = by_pair[frozenset((u, v))]
        fwd = r["a"] == u
        idx = range(len(r["pts"])) if fwd else range(len(r["pts"]) - 1, -1, -1)
        road = [(r["pts"][k][0], r["pts"][k][1],
                 deck_height(r["level"], r["s"][k], r["length"])) for k in idx]  # fmt: skip
        path = [(pos[u][0], pos[u][1], 0.0)] + road + [(pos[v][0], pos[v][1], 0.0)]
        arrive = HOLD_START - 1 + PER_MOVE * m + MOVE_FRAMES
        depart = HOLD_START - 1 if m == 0 else arrive - PER_MOVE + PIVOT
        legs.append((path, depart, arrive))

    def heading_at(path: list, s: float) -> float:
        total = sum(math.dist(p[:2], q[:2]) for p, q in zip(path, path[1:]))
        a = _path_point(path, min(s, total - 1e-6))
        b = _path_point(path, min(s + LOOK_AHEAD, total))
        if math.dist(a[:2], b[:2]) < 1e-6:
            b = _path_point(path, total)
            a = _path_point(path, max(0.0, total - LOOK_AHEAD))
        return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))

    def lerp_angle(a: float, b: float, t: float) -> float:
        d = (b - a + 180.0) % 360.0 - 180.0
        return a + d * t

    out = []
    for f in range(frames):
        m = 0
        while m + 1 < len(legs) and f > legs[m][2]:
            m += 1
        path, depart, arrive = legs[m]
        total = sum(math.dist(p[:2], q[:2]) for p, q in zip(path, path[1:]))
        if f <= depart:
            if m == 0:
                s, head = 0.0, heading_at(path, 0.0)
            else:
                prev = legs[m - 1][0]
                h_in = heading_at(prev, sum(math.dist(p[:2], q[:2])
                                            for p, q in zip(prev, prev[1:])))  # fmt: skip
                t = (f - legs[m - 1][2]) / PIVOT
                s, head = 0.0, lerp_angle(h_in, heading_at(path, 0.0), min(1.0, t))
        elif f >= arrive:
            s, head = total, heading_at(path, total)
        else:
            s = total * (f - depart) / (arrive - depart)
            head = heading_at(path, s)
        x, y, k = _path_point(path, s)
        p, q = path[k], path[k + 1]
        d = math.dist(p[:2], q[:2])
        u = 0.0 if d == 0 else math.dist(p[:2], (x, y)) / d
        z = p[2] + (q[2] - p[2]) * u
        pitch = 0.0 if d == 0 else math.degrees(math.atan2(q[2] - p[2], d * 12 / 1024))
        if f >= arrive or f <= depart:
            pitch = 0.0
        out.append({"x": x, "y": y, "z": z, "heading": head, "pitch": pitch})
    return out
