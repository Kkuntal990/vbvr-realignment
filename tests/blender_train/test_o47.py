"""O-47 adapter and design invariants (route from parameters, slide timing, tracked ties)."""

from __future__ import annotations

import ast
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o47
from think_gen.blender_train.params import SourceClip

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/o47.py"
V8 = (
    "Complete this sliding puzzle. The goal is to arrange the numbered tiles in sequential order "
    "(filling each row from left to right, with rows from top to bottom), with the blank space at "
    "the bottom-right corner.\n\nRules: Only tiles adjacent to the blank space can be moved. Slide "
    "one tile per move into the blank space.\n\nComplete in exactly 9 moves.\n\nDo not make extra "
    "moves. Keep the camera view fixed and maintain the grid structure unchanged."
)
# Staged clip 00000131 (3 x 3, 9 moves, green): initial layout, blank at [0, 1].
START = {(0, 0): 1, (1, 1): 2, (0, 2): 3, (1, 2): 4, (2, 0): 5, (2, 2): 6, (1, 0): 7, (2, 1): 8,
         (0, 1): 0}  # fmt: skip
TRACKED = [(0, 1), (1, 1), (1, 2), (2, 2), (2, 1), (2, 0), (1, 0), (1, 1), (2, 1), (2, 2)]


def params(start: dict, n: int, moves: int, theme: str = "green") -> dict:
    goal = {v: c for c, v in o47.solved_layout(n).items()}
    return {
        "size": n, "min_moves": 3, "max_moves": 10, "solution_length": moves,
        "tile_color_theme": theme, "generation_method": "random",
        "objects": [{"symbol": f"tile_{v}" if v else "blank", "value": v,
                     "initial_position": list(c), "target_position": list(goal[v]),
                     "color": None if v == 0 else theme} for c, v in start.items()],
    }  # fmt: skip


def clip(p: dict, cid: str = "00000131") -> SourceClip:
    return SourceClip("O-47", cid, f"O-47_x/t/x_{cid}/ground_truth.mp4", V8, p)


def design_constant(name: str):
    for node in ast.parse(DESIGN.read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise KeyError(name)


def test_unique_route_matches_tracked_source() -> None:
    rec = adapters.build(clip(params(START, 3, 9)))
    assert [tuple(c) for c in rec.answer["blank_path"]] == TRACKED
    assert rec.answer["route_source"] == "unique" and rec.answer["n_move_walks"] == 1
    assert rec.frames == 10 + 6 * 9 == 64
    assert rec.flags == []


def test_slide_timing_smoothstep() -> None:
    rec = adapters.build(clip(params(START, 3, 9)))
    # Move 0: tile 2 slides from [1, 1] up to [0, 1] over frames 5..10.
    t2 = rec.entity("tile_2")
    y0, y1 = o47.centre((1, 1), 3)[1], o47.centre((0, 1), 3)[1]
    prog = [(t2.state(f)["y"] - y0) / (y1 - y0) for f in range(4, 12)]
    assert [round(v, 3) for v in prog] == [0.0, 0.0, 0.104, 0.352, 0.648, 0.896, 1.0, 1.0]
    # Tiles rest on the target layout at the end, numbers ride with their tiles.
    last = rec.frames - 1
    for v in range(1, 9):
        x, y = o47.centre(((v - 1) // 3, (v - 1) % 3), 3)
        t = rec.entity(f"tile_{v}").state(last)
        assert (round(t["x"], 2), round(t["y"], 2)) == (round(x, 2), round(y, 2))
        num = rec.entity(f"number_{v}")
        assert num.attrs["part_of"] == f"tile_{v}" and num.state(last)["x"] == t["x"]


def test_first_task_entity_moves_first() -> None:
    rec = adapters.build(clip(params(START, 3, 9)))
    first = next(e for e in rec.entities if e.role == "task")
    assert first.id == "tile_2"


def test_tied_clip_uses_tracked_route_and_fallback_flags() -> None:
    table = o47.tracked_routes()
    assert table, "data/o47_routes.json is missing"
    # A tie built without a tracked route falls back and is flagged.
    start = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 0): 4, (1, 1): 0, (1, 2): 8, (2, 0): 7,
             (2, 1): 6, (2, 2): 5}  # fmt: skip
    ws = o47.walks(start, o47.solved_layout(3), 3, 6)
    assert len(ws) == 2  # the 2 x 2 block cycles either way round (optimum 6)
    rec = adapters.build(clip(params(start, 3, 6), cid="99999999"))
    assert "tied_routes" in rec.flags and "route_tie_untracked" in rec.flags


def test_geometry_constants() -> None:
    assert [o47.tile_side(n) for n in (3, 4, 5)] == [296.0, 222.0, 176.8]
    assert o47.cell_px(3) == 328.0


def test_design_prompt_rules_match_v8() -> None:
    for old, _new in design_constant("PROMPT_RULES"):
        assert old in V8
