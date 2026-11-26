"""G-14 adapter and design invariants (colour order, end cell avoided, robot-ball geometry)."""

from __future__ import annotations

import ast
import importlib.util
import itertools
import math
import sys
import types
from pathlib import Path

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g14, grid
from think_gen.blender_train.params import SourceClip

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g14.py"
COLOURS = {"blue": [0, 0, 255], "yellow": [255, 255, 0], "orange": [255, 165, 0]}


def v8(order: list[str]) -> str:
    a, b_, c = order
    return (
        "The scene shows a 10x10 grid with a green start point, a red end point, and colored "
        f"cells ({a}, {b_}, and {c}). A purple circular agent is positioned at the green start "
        "point. The agent can move to adjacent cells (up, down, left, right). Starting from "
        f"the green start point, the agent must visit the colored cells in order ({a}, then "
        f"{b_}, then {c}), taking the shortest path between each consecutive pair of colored "
        "cells. The agent is allowed to pass through the red end point when visiting the "
        "colored cells if needed. After visiting all colored cells in sequence, the agent "
        "must reach the red end point, also following the shortest path."
    )


def clip(start, end, stops: list[tuple[str, list[int]]], cid: str = "00000075") -> SourceClip:
    params = {
        "start": start,
        "end": end,
        "color_stops": [
            {"order": i + 1, "position": pos, "color": COLOURS[name]}
            for i, (name, pos) in enumerate(stops)
        ],
    }
    return SourceClip("G-14", cid, f"G-14_x/t/x_{cid}/ground_truth.mp4",
                      v8([n for n, _ in stops]), params)  # fmt: skip


def design_constant(name: str):  # noqa: ANN201
    for node in ast.parse(DESIGN.read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise KeyError(name)


@pytest.fixture(scope="module")
def design():  # noqa: ANN201 - the design module with Blender stubbed out
    """Load the design's pure helpers without Blender (``bpy`` is only on the pods)."""
    stubs = ["bpy", "render_designs", "v2_assets", "mathutils",
             "think_gen.blender_train.blender.common"]  # fmt: skip
    saved = {k: sys.modules.get(k) for k in stubs}
    for k in stubs[:-1]:
        sys.modules[k] = types.ModuleType(k)
    sys.modules["mathutils"].Quaternion = object
    sys.modules["mathutils"].Vector = object
    sys.modules[stubs[-1]] = types.SimpleNamespace(Built=None, DesignContext=None,
                                                   phrase_map=None)  # fmt: skip
    try:
        spec = importlib.util.spec_from_file_location("g14_design_under_test", DESIGN)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        yield mod
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


def test_staged_clip_00000075_avoids_the_end_cell() -> None:
    # Tracked: start (3,6) -> blue (1,1) goes up column 2, not through the red end (1,3).
    rec = adapters.build(clip([3, 6], [1, 3], [("blue", [1, 1]), ("orange", [0, 3]),
                                               ("yellow", [1, 7])]))  # fmt: skip
    assert rec.frames == 77 and rec.answer["moves"] == 19
    assert rec.answer["route"][:8] == [[3, 6], [2, 6], [2, 5], [2, 4], [2, 3], [2, 2], [1, 2],
                                       [1, 1]]  # fmt: skip
    assert rec.answer["order"] == ["blue", "orange", "yellow"]
    assert [3, 6] != rec.answer["route"][-1] == [1, 3]
    assert [1, 3] not in rec.answer["route"][:-1]


def test_detour_hugs_the_blocking_stop_like_the_source() -> None:
    # Staged 00000437 (tracked): blue (7,2) is reached round yellow (3,2) by stepping
    # right first, up one cell before yellow, and back down at once (A*, not BFS).
    rec = adapters.build(clip([1, 2], [5, 1], [("blue", [7, 2]), ("yellow", [3, 2]),
                                               ("orange", [3, 0])], "00000437"))  # fmt: skip
    assert rec.answer["route"][:9] == [[1, 2], [2, 2], [2, 1], [3, 1], [4, 1], [4, 2], [5, 2],
                                       [6, 2], [7, 2]]  # fmt: skip
    assert rec.frames == 88 and "detour_leg" in rec.flags


def test_astar_equals_bfs_on_open_legs() -> None:
    for a, b_ in [((5, 5), (3, 3)), ((0, 9), (9, 0)), ((2, 7), (8, 7)), ((4, 1), (4, 8))]:
        assert g14.astar_path(a, b_, set()) == grid.bfs_path(a, b_, [], g14.BFS_ORDER)


def test_later_stops_are_blocked() -> None:
    # Yellow (2nd) sits on the straight line start -> blue (1st): the leg detours round it.
    rec = adapters.build(clip([0, 0], [9, 9], [("blue", [4, 0]), ("yellow", [2, 0]),
                                               ("orange", [5, 5])]))  # fmt: skip
    route = [tuple(c) for c in rec.answer["route"]]
    assert route.index((2, 0)) > route.index((4, 0))
    assert "detour_leg" in rec.flags and rec.answer["detour_legs"] == [0]


@pytest.mark.parametrize(
    ("moves", "frames", "hold", "k"),
    [(17, 88, 10, 4), (18, 74, 10, 3), (20, 80, 10, 3), (23, 80, 17, 2), (25, 80, 15, 2),
     (26, 72, 10, 2), (42, 104, 10, 2)],
)  # fmt: skip
def test_timing_formula_fitted_on_staged_clips(moves, frames, hold, k) -> None:
    assert g14.timing(moves) == (frames, hold, k)


def test_agent_track_holds_moves_at_constant_speed_and_stops() -> None:
    rec = adapters.build(clip([3, 6], [1, 3], [("blue", [1, 1]), ("orange", [0, 3]),
                                               ("yellow", [1, 7])]))  # fmt: skip
    t = rec.entity("agent").track
    h, k = rec.scene["hold"], rec.scene["per_cell"]
    assert (t[h - 1]["x"], t[h - 1]["y"]) == grid.centre((3, 6))
    assert t[h]["x"] == pytest.approx(grid.centre((3, 6))[0] - grid.CELL / k)
    assert (t[-1]["x"], t[-1]["y"]) == grid.centre((1, 3))
    stops = [e for e in rec.events if e["type"] == "stop"]
    assert [e["color"] for e in stops] == ["blue", "orange", "yellow"]


def test_prompt_rules_match_all_six_orders() -> None:
    rules = design_constant("PROMPT_RULES")
    for order in itertools.permutations(["blue", "yellow", "orange"]):
        text = v8(list(order))
        for old, new in rules:
            assert old in text, old
            text = text.replace(old, new)
        assert "agent" not in text and "cell" not in text and "point" not in text
        assert f"({order[0]}, then {order[1]}, then {order[2]})" in text


def test_ball_size_and_canvas_mapping(design) -> None:
    assert 0.85 <= 2 * design.BALL_R / design.CELL_M < 0.95
    one_cell = math.dist(design.world_xy(51.0, 51.0), design.world_xy(153.0, 51.0))
    assert one_cell == pytest.approx(design.CELL_M)
    assert design.world_xy(510.0, 510.0) == (0.0, 0.0)
    assert design.cell_xy((0, 0)) == pytest.approx(design.world_xy(51.0, 51.0))
    assert design.world_xy(51.0, 51.0)[1] > 0  # row 0 is the far side ("up")


def test_camera_fits_mat_and_ball_spans_24_px(design) -> None:
    for az in (design.AZIMUTH - 2, design.AZIMUTH + 2):
        cam, target, _ = design.fit_camera(design.fit_points(), design.ELEVATION, az, design.LENS)
        p = design.project(design.fit_points(), cam, target, design.LENS)
        assert (p[:, :2] > 0.029).all() and (p[:, :2] < 0.971).all()
        r = design.BALL_R
        worst = 1e9
        for c, rr in itertools.product(range(10), range(10)):
            x, y = design.cell_xy((c, rr))
            pts = np.array([[x + r * math.cos(a) * math.cos(e), y + r * math.sin(a) * math.cos(e),
                             r + r * math.sin(e)] for a in np.linspace(0, 6.2, 16)
                            for e in np.linspace(-1.5, 1.5, 7)])  # fmt: skip
            q = design.project(pts, cam, target, design.LENS) * 512
            worst = min(worst, max(np.ptp(q[:, 0]), np.ptp(q[:, 1])))
        assert worst >= 26.0


def test_square_anchor_is_inside_the_square_and_off_the_ball(design) -> None:
    half = design.SQUARE * design.CELL_M / 2
    r = design.BALL_R
    for az in (design.AZIMUTH - 2, design.AZIMUTH + 2):
        cam, target, _ = design.fit_camera(design.fit_points(), design.ELEVATION, az, design.LENS)
        for c, rr in itertools.product(range(10), range(10)):
            x, y = design.cell_xy((c, rr))
            ax, ay = design.mark_anchor_xy([c, rr], float(cam[0]))
            assert abs(ax - x) < half and abs(ay - y) < half
            # The line of sight from the anchor to the camera passes clear of the ball.
            p = np.array([ax, ay, design.MAT_T])
            centre = np.array([x, y, design.MAT_T + r])
            u = (cam - p) / np.linalg.norm(cam - p)
            t = max(float((centre - p) @ u), 0.0)
            assert np.linalg.norm(centre - (p + t * u)) > r + 0.01
