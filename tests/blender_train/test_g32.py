"""G-32 adapter, road planner and design invariants (undirected graph, minimum-step route)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g32
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g32.py"
V8 = (
    "The scene shows a network of nodes connected by undirected edges with a green starting "
    "node, a red ending node, and a purple triangular agent positioned at the green starting "
    "node. The agent can move along any edge, traversing it from one end to the other in "
    "either direction, moving from one node to an adjacent node each step. Move the purple "
    "triangular agent from the green starting node to the red ending node along the path with "
    "the minimum number of steps."
)
# Staged clip 00001289 (tracked purple centroid: 711,341 -> 629,657 on frame 19 -> 213,324 on
# frame 34 -> 413,129 on frame 49; 55 frames).
P1289 = {
    "nodes": {"0": [711, 341], "1": [259, 790], "2": [855, 755], "3": [629, 657],
              "4": [213, 324], "5": [413, 129]},
    "edges": {"0": [1, 3], "1": [0, 2], "2": [1, 3, 4], "3": [2, 4, 0], "4": [3, 5, 2],
              "5": [4]},
    "start_node": 0,
    "end_node": 5,
    "path": [0, 3, 4, 5],
    "num_nodes": 6,
}  # fmt: skip


def clip(params: dict = P1289, cid: str = "00001289") -> SourceClip:
    return SourceClip("G-32", cid, f"G-32_x/t/x_{cid}/ground_truth.mp4", V8, params)


def design_constant(name: str):
    for node in ast.parse(DESIGN.read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise KeyError(name)


def test_frame_count_formula() -> None:
    # Staged clips: 1 move -> 25, 2 -> 40, 3 -> 55, 7 -> 115 frames.
    assert [g32.frame_count(m) for m in (1, 2, 3, 7)] == [25, 40, 55, 115]


def test_staged_clip_track() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 55 and rec.fps == 16.0
    a = rec.entity("agent")
    assert a.state(5) == {"x": 711.0, "y": 341.0}
    # Tracked: (705.0, 362.7) on frame 6, the next node on frames 19-20.
    assert a.state(6)["x"] == pytest.approx(711 + (629 - 711) / 14, abs=0.01)
    assert a.state(19) == a.state(20) == {"x": 629.0, "y": 657.0}
    assert a.state(54) == {"x": 413.0, "y": 129.0}
    assert [e["frame"] for e in rec.events] == [5, 19, 34, 49]
    assert rec.answer == {"route": [0, 3, 4, 5], "moves": 3}


def test_record_rasterises_source_colours() -> None:
    rec = adapters.build(clip())
    im = render(rec, 0)
    assert im.getpixel((711, 300)) == g32.START  # start disc above the agent
    assert im.getpixel((711, 341)) == g32.AGENT
    assert im.getpixel((413, 129)) == g32.END
    assert im.getpixel((259, 790)) == g32.BACKGROUND  # plain node interior


def test_tied_routes_and_minimum() -> None:
    adj = {0: [1, 2], 1: [0, 3], 2: [0, 3], 3: [1, 2]}
    assert g32.count_shortest(adj, 0, 3) == (2, 2)
    assert sorted(g32.shortest_routes(adj, 0, 3)) == [[0, 1, 3], [0, 2, 3]]


def test_non_minimum_path_is_rejected() -> None:
    p = dict(P1289, path=[0, 1, 2, 4, 5])
    with pytest.raises(ValueError):
        g32.build(clip(p))


def test_crossing_roads_get_one_bridge() -> None:
    scene = {
        "nodes": {"0": [200.0, 200.0], "1": [800.0, 800.0], "2": [800.0, 200.0],
                  "3": [200.0, 800.0]},
        "edges": [[0, 1], [2, 3]],
        "start_node": 0,
        "end_node": 1,
    }  # fmt: skip
    plan = g32.road_plan(scene)
    assert plan is not None
    assert sorted(v[3] for v in plan.values()) == [0, 1]


def test_road_through_a_junction_is_bridged_or_offset() -> None:
    scene = {
        "nodes": {"0": [200.0, 500.0], "1": [800.0, 500.0], "2": [500.0, 505.0],
                  "3": [500.0, 850.0]},
        "edges": [[0, 1], [2, 3]],
        "start_node": 0,
        "end_node": 1,
    }  # fmt: skip
    plan = g32.road_plan(scene)
    assert plan is not None
    assert plan["0"][3] == 1 or plan["0"][0] == "curve"  # bridged over or curved round 2


def test_car_arrives_on_source_frames_and_pivots_in_place() -> None:
    rec = adapters.build(clip())
    plan = g32.road_plan(rec.scene)
    assert plan is not None
    roads = g32.road_geometry(rec.scene, plan)
    tr = g32.car_track(rec.scene, rec.answer["route"], rec.frames, roads)
    agent = rec.entity("agent")
    for e in rec.events:
        f = e["frame"]
        assert tr[f]["x"] == pytest.approx(agent.state(f)["x"], abs=0.01)
        assert tr[f]["y"] == pytest.approx(agent.state(f)["y"], abs=0.01)
        assert tr[f]["z"] == 0.0
    for f in range(19, 19 + g32.PIVOT + 1):  # stationary while turning at the first junction
        assert tr[f]["x"] == pytest.approx(tr[19]["x"], abs=1e-6)
        assert tr[f]["y"] == pytest.approx(tr[19]["y"], abs=1e-6)
    assert tr[19]["heading"] != tr[19 + g32.PIVOT]["heading"]


def test_prompt_rules_cover_template() -> None:
    text = V8
    for old, new in design_constant("PROMPT_RULES"):
        assert old in text, old
        text = text.replace(old, new)
    for word in ("node", "edge", "agent", "triangular"):
        assert word not in text


def test_town_blocks_stay_clear_of_roads_and_plazas() -> None:
    rec = adapters.build(clip())
    plan = g32.road_plan(rec.scene)
    roads = g32.road_geometry(rec.scene, plan)
    town = g32.town_spots(rec.scene, roads)
    assert len(town["buildings"]) >= 3
    for cx, cy, w, d in town["buildings"]:
        corners = [(cx + sx * w / 2, cy + sy * d / 2) for sx in (-1, 0, 1) for sy in (-1, 0, 1)]
        for x, y in corners:
            for p in rec.scene["nodes"].values():
                assert ((x - p[0]) ** 2 + (y - p[1]) ** 2) ** 0.5 > g32.PLAZA_R
            for r in roads:
                for p, q in zip(r["pts"], r["pts"][1:]):
                    assert g32.seg_point_dist([x, y], p, q)[0] > g32.ROAD_HALF
