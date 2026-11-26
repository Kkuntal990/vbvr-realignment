"""G-17 adapter and design invariants (BFS order, timing, delivery-robot geometry)."""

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
from think_gen.blender_train.adapters import g17, grid
from think_gen.blender_train.params import SourceClip

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g17.py"
V8 = (
    "The scene shows a 10x10 grid with a blue start square (containing an agent), a green "
    "end square, and multiple red filled rectangles indicating obstacles. Starting from the "
    "blue start square, the agent can move to adjacent cells (up, down, left, right). The "
    "goal is to move the agent to the green end square along the shortest path without "
    "entering any cells containing red filled rectangles."
)


def clip(start, end, obstacles, cid: str = "00000057") -> SourceClip:
    params = {"start": start, "end": end, "obstacles": obstacles}
    return SourceClip("G-17", cid, f"G-17_x/t/x_{cid}/ground_truth.mp4", V8, params)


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
    stubs = ["bpy", "render_designs", "v2_assets", "think_gen.blender_train.blender.common"]
    saved = {k: sys.modules.get(k) for k in stubs}
    for k in stubs[:-1]:
        sys.modules[k] = types.ModuleType(k)
    sys.modules[stubs[-1]] = types.SimpleNamespace(Built=None, DesignContext=None,
                                                   phrase_map=None)  # fmt: skip
    try:
        spec = importlib.util.spec_from_file_location("g17_design_under_test", DESIGN)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        yield mod
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


def test_staged_clip_00000057() -> None:
    # Tracked: straight up four cells, 40 frames.
    rec = adapters.build(clip([5, 5], [5, 1], [[5, 8], [7, 4], [7, 7], [7, 9], [8, 3], [8, 6]]))
    assert rec.frames == 40 and rec.answer["moves"] == 4
    assert rec.answer["route"] == [[5, 5], [5, 4], [5, 3], [5, 2], [5, 1]]
    t = rec.entity("agent").track
    assert (t[10]["x"], t[10]["y"]) == grid.centre((5, 5))
    assert t[11]["y"] == pytest.approx(grid.centre((5, 5))[1] - grid.CELL / 5)
    assert (t[-1]["x"], t[-1]["y"]) == grid.centre((5, 1))


def test_bfs_order_left_first_on_ties() -> None:
    # Start (5,5) -> end (3,3) open grid: L,U,D,R explores left first, so the route goes
    # left along row 5 before going up.
    rec = adapters.build(clip([5, 5], [3, 3], [[9, 9], [9, 8], [9, 7], [9, 6], [9, 5]]))
    assert g17.BFS_ORDER == "LUDR"
    assert rec.answer["route"][1] == [4, 5]
    assert "tied_routes" in rec.flags


def test_route_never_enters_an_obstacle_and_detours() -> None:
    obstacles = [[4, 2], [4, 3], [4, 4], [4, 5], [4, 6]]
    rec = adapters.build(clip([2, 4], [6, 4], obstacles))
    assert not {tuple(c) for c in rec.answer["route"]} & {tuple(o) for o in obstacles}
    assert rec.answer["moves"] > 4 and "detour" in rec.flags
    assert rec.frames == 20 + 5 * rec.answer["moves"]


def test_prompt_rules_match_the_v8_prompt() -> None:
    text = V8
    for old, new in design_constant("PROMPT_RULES"):
        assert old in text, old
        text = text.replace(old, new)
    for word in ("agent", "cell", "rectangle", "square,", "square (", "end square"):
        assert word not in text, word
    assert "yellow" not in text and "circular" not in text  # v8 removed the agent's look


def test_headings_follow_travel_and_pivot_at_corners(design) -> None:
    rec = adapters.build(clip([2, 2], [3, 1], [[9, 9], [9, 8], [9, 7], [9, 6], [9, 5]]))
    assert rec.answer["route"] == [[2, 2], [2, 1], [3, 1]]  # L,U,D,R: up before right
    yaw = design.headings(rec.entity("agent").track)
    assert yaw[0] == pytest.approx(math.pi / 2)  # first leg is "up" = +y
    assert yaw[-1] == pytest.approx(0.0)  # last leg is +x (right)
    corner = 10 + 5  # frame at the corner cell centre
    assert 0.0 < yaw[corner] < math.pi / 2
    assert all(abs(b - a) < math.pi / 4 for a, b in zip(yaw, yaw[1:]))


def test_wheels_spin_with_distance(design) -> None:
    rec = adapters.build(clip([2, 2], [3, 1], [[9, 9], [9, 8], [9, 7], [9, 6], [9, 5]]))
    spin = design.wheel_angles(rec.entity("agent").track)
    assert spin[-1] == pytest.approx(2 * design.CELL_M / design.WHEEL_R, rel=1e-3)


def test_camera_fits_field_and_robot_spans_24_px(design) -> None:
    for az in (design.AZIMUTH - 2, design.AZIMUTH + 2):
        cam, target, _ = design.fit_camera(design.fit_points(), design.ELEVATION, az, design.LENS)
        worst = 1e9
        for c, r in itertools.product(range(10), range(10)):
            x, y = design.cell_xy((c, r))
            w = design.ROBOT_W / 2
            pts = np.array([[x + sx * w, y + sy * w, z] for sx in (-1, 1) for sy in (-1, 1)
                            for z in (design.BODY_Z0, design.BODY_Z0 + design.BODY_H)])  # fmt: skip
            q = design.project(pts, cam, target, design.LENS) * 512
            worst = min(worst, max(np.ptp(q[:, 0]), np.ptp(q[:, 1])))
        assert worst >= 26.0


def test_bay_anchor_clear_of_the_robot_on_the_camera_side(design) -> None:
    cam, _, _ = design.fit_camera(design.fit_points(), design.ELEVATION, design.AZIMUTH,
                                  design.LENS)  # fmt: skip
    half_bay = design.CELL_M / 2 - design.BAY_INSET
    wheel_out = design.ROBOT_W / 2 + 0.01 + 0.0275
    for c in itertools.product(range(10), range(10)):
        x, y = design.cell_xy(c)
        ax, ay = design.mark_anchor_xy(list(c), float(cam[0]))
        assert abs(ax - x) < half_bay - 0.02 and abs(ay - y) < half_bay - 0.02
        assert min(abs(ax - x), abs(ay - y)) > wheel_out  # outside the footprint either heading
        assert ay < y and (ax - x) * (cam[0] - x) >= 0  # on the camera's side
