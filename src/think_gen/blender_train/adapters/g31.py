"""G-31 directed graph navigation: move the agent from the start node to the end node along a
minimum-step directed path.

Parameters (all 10,000 clips): ``num_nodes`` 4..8, ``positions`` (canvas x, y in 100..924,
node centres at least 147 px apart), ``edges`` as directed ``[a, b]`` pairs (3..12), ``start_node``,
``end_node`` and ``shortest_path`` (node list, 2..7 moves).

Facts measured 2026-11-21 on the staged clips (``outputs/omni-train/train-r1/source``):

* 1024^2, 10 fps (eval ``input.json``), background (251, 253, 250);
* ``frames = 10 + 10 * moves`` on 200/200 clips (2 moves -> 30, 3 -> 40, ... 6 -> 70);
* the agent holds on the start node for frames 0..5, then each move takes 10 frames: nine
  frames of linear motion reaching the next node on frame ``14 + 10 m`` (fraction
  ``(f - 5 - 10 m) / 9``) and one hold frame; after the last arrival it holds 5 frames.
  Tracked blue centroids match this to < 1 px (clips 00000060, 00000085, 00000162);
* nodes are 39.5 px discs with a ~2 px black outline (plain nodes white = background, start
  (0, 126, 0), end (250, 0, 0)); edges are ~2 px black lines from the source disc's rim
  to the target disc's rim, ending in a filled arrowhead 22 px long and 14 px wide whose tip
  touches the target rim; the agent is a (0, 0, 250) upward triangle, 25 px wide and 26 px
  high, apex 12 px above the node centre (blue bbox x -13..+12, y -12..+15 on 3/3 clips),
  drawn over the edges: arriving, it covers most of the travelled edge's arrowhead.

Route: ``shortest_path`` is in the parameters. The generator's tie-break is reproduced by a
breadth-first search that scans edges in parameter order (:func:`bfs_route`): it returns the
recorded path on 9,997 of 10,000 clips, including all 1,171 clips with several minimum-step
paths (``tied_routes``). The other 3 (00002892, 00004421, 00008952) record a 2-step path
although a direct start->end edge exists, which contradicts "the path with the minimum
number of steps"; per D6 they are re-solved under the stated rule (BFS route, frame count
from the re-solved route, flag ``resolved_not_minimum``). One clip (00008952) also has an
antiparallel edge pair drawn on top of each other (flag ``antiparallel_edges``).
"""

from __future__ import annotations

import math
from collections import deque

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-31"
FPS = 10.0
HOLD_START, PER_MOVE, MOVE_FRAMES, HOLD_END = 6, 10, 9, 5
NODE_R = 39.5
OUTLINE = 2.0
EDGE_W = 2.0
ARROW_LEN, ARROW_HALF = 22.0, 7.0
AGENT_POLY = [[0.0, -12.0], [-12.5, 14.5], [12.5, 14.5]]
BACKGROUND = (251, 253, 250)
BLACK = (0, 0, 0)
START, END, AGENT = (0, 126, 0), (250, 0, 0), (0, 0, 250)


def frame_count(moves: int) -> int:
    """Source frame count for a route of ``moves`` steps."""
    return HOLD_START + PER_MOVE * moves - 1 + HOLD_END


def bfs_route(n: int, edges: list, start: int, end: int, directed: bool = True) -> list[int]:
    """Generator BFS: neighbours in edge-list order, parent fixed at first discovery."""
    adj: dict[int, list[int]] = {i: [] for i in range(n)}
    for a, b in edges:
        adj[a].append(b)
        if not directed:
            adj[b].append(a)
    parent = {start: None}
    q = deque([start])
    while q:
        u = q.popleft()
        if u == end:
            break
        for v in adj[u]:
            if v not in parent:
                parent[v] = u
                q.append(v)
    if end not in parent:
        raise ValueError("end node unreachable")
    path = [end]
    while parent[path[-1]] is not None:
        path.append(parent[path[-1]])
    return path[::-1]


def count_shortest(n: int, edges: list, start: int, end: int, directed: bool = True) -> int:
    """Number of minimum-step paths from ``start`` to ``end``."""
    adj: dict[int, list[int]] = {i: [] for i in range(n)}
    for a, b in edges:
        adj[a].append(b)
        if not directed:
            adj[b].append(a)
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
    return cnt.get(end, 0)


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


def edge_entities(i: int, a: list, b: list, frames: int, directed: bool = True) -> list[Entity]:
    """A drawn edge: rim-to-rim line plus (directed) an arrowhead touching the target rim."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = math.hypot(dx, dy)
    ux, uy = dx / d, dy / d
    sx, sy = a[0] + ux * NODE_R, a[1] + uy * NODE_R
    tip = (b[0] - ux * NODE_R, b[1] - uy * NODE_R)
    end = (tip[0] - ux * ARROW_LEN, tip[1] - uy * ARROW_LEN) if directed else tip
    ang = math.degrees(math.atan2(-uy, ux))
    out = [
        Entity(
            f"edge_{i}",
            "road",
            "static",
            Geom("segment", {"length": math.hypot(end[0] - sx, end[1] - sy), "width": EDGE_W}),
            BLACK,
            constant_track(frames, x=sx, y=sy, angle=round(ang, 3)),
            attrs={"a": a, "b": b},
        )
    ]
    if directed:
        px, py = -uy, ux
        pts = [
            [0.0, 0.0],
            [-ux * ARROW_LEN + px * ARROW_HALF, -uy * ARROW_LEN + py * ARROW_HALF],
            [-ux * ARROW_LEN - px * ARROW_HALF, -uy * ARROW_LEN - py * ARROW_HALF],
        ]
        out.append(
            Entity(
                f"arrow_{i}",
                "direction_arrow",
                "static",
                Geom("poly", {"points": [[round(x, 2), round(y, 2)] for x, y in pts]}),
                BLACK,
                constant_track(frames, x=tip[0], y=tip[1]),
                # The agent passes over the arrowhead of the edge it travels; the sliver left
                # visible lies in the agent's anti-aliased edge (G-3 opt-in, see gate_g1).
                attrs={"g1_skip_outline_sliver": True},
            )
        )
    return out


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-31 record."""
    p = clip.parameters
    n, pos = p["num_nodes"], p["positions"]
    edges = [tuple(e) for e in p["edges"]]
    s, t = p["start_node"], p["end_node"]
    flags = []
    route = list(p["shortest_path"])
    bfs = bfs_route(n, edges, s, t)
    if len(route) != len(bfs):
        flags.append("resolved_not_minimum")
        route = bfs
    ties = count_shortest(n, edges, s, t)
    if ties > 1:
        flags.append("tied_routes")
    eset = set(edges)
    if any((b, a) in eset for a, b in edges):
        flags.append("antiparallel_edges")
    moves = len(route) - 1
    frames = frame_count(moves)
    ents: list[Entity] = []
    for i, (a, b) in enumerate(edges):
        ents += edge_entities(i, pos[a], pos[b], frames)
    for i, (x, y) in enumerate(pos):
        if i in (s, t):
            continue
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
            "nodes": [list(q) for q in pos],
            "edges": [list(e) for e in edges],
            "directed": True,
            "start_node": s,
            "end_node": t,
            "tied_routes": ties,
        },
        events=[{"frame": HOLD_START - 1, "type": "depart"}]
        + [{"frame": f, "type": "arrive", "node": route[m + 1]} for m, f in enumerate(arrivals)],
        flags=flags,
    )
