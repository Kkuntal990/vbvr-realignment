"""G-37 symmetry (random scatter): record, timing, convention, design geometry and prompt."""

from __future__ import annotations

import ast
import copy
import importlib
import math
import sys
from pathlib import Path
from unittest import mock

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g37
from think_gen.blender_train.gate_g1 import check_clip, perturb
from think_gen.blender_train.params import SourceClip

ROOT = Path(__file__).parents[2]
DESIGN = ROOT / "src/think_gen/blender_train/blender/designs/g37.py"
SOURCE = ROOT / "outputs/omni-train/train-r1/source/G-37"
V8 = (
    "The scene shows a grid with a random scatter pattern on the left half. Expand the scatter "
    "pattern symmetrically to the right half by mirroring it across the vertical axis, "
    "creating a complete symmetric pattern."
)
# Staged clip 00000451 (12 x 12, magenta).
SCATTER = [[2, 1], [2, 4], [3, 1], [3, 2], [4, 0], [4, 2], [5, 1], [6, 1], [6, 2], [6, 3],
           [7, 3], [8, 2], [9, 5], [10, 0], [11, 1]]  # fmt: skip
PARAMS = {"color": [248, 101, 252], "grid_size": 12, "scatter_size": 15, "initial_scatter": SCATTER}
BLENDER_STUBS = (
    "bpy", "mathutils", "render_designs", "stage", "review_objects", "review_street_signals",
)  # fmt: skip


def clip(params: dict = PARAMS, cid: str = "00000451") -> SourceClip:
    v = f"G-37_symmetry_random_data-generator/symmetry_random_task/symmetry_random_{cid}/x.mp4"
    return SourceClip("G-37", cid, v, V8, params)


def design_constant(name: str):
    tree = ast.parse(DESIGN.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return eval(compile(ast.Expression(node.value), str(DESIGN), "eval"))  # noqa: S307
    raise KeyError(name)


def design_module(name: str = "g37"):
    """Import a design module with Blender stubbed (pure geometry functions only)."""
    with mock.patch.dict(sys.modules, {k: mock.MagicMock() for k in BLENDER_STUBS}):
        mod = f"think_gen.blender_train.blender.designs.{name}"
        sys.modules.pop(mod, None)
        out = importlib.import_module(mod)
        sys.modules.pop(mod, None)
        return out


def test_record_cells_mirror_and_draw_order() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 48 and rec.fps == 16.0
    cells = [e for e in rec.entities if e.kind == "cell"]
    assert len(cells) == 30
    left = [e for e in cells if not e.answer_dependent]
    right = [e for e in cells if e.answer_dependent]
    cell = 1024 / 12
    e0 = left[0]  # [row 2, col 1]
    assert e0.track[0]["x"] == pytest.approx(1.5 * cell, abs=0.01)
    assert e0.track[0]["y"] == pytest.approx(2.5 * cell, abs=0.01)
    assert [(e.attrs["row"], e.attrs["col"]) for e in right] == [(r, 11 - c) for r, c in SCATTER]
    assert rec.answer["mirrored"] == [[r, 11 - c] for r, c in SCATTER]
    # Mirrored cells under the grid, left cells over it, the axis on top (G-37).
    ids = [e.id for e in rec.entities]
    assert ids.index("mirror_14") < ids.index("grid") < ids.index("cell_0")
    assert ids[-1] == "axis"


def test_fade_timing() -> None:
    rec = adapters.build(clip())
    m = next(e for e in rec.entities if e.answer_dependent).track
    assert [s["lit"] for s in m[:5]] == [0.0] * 5 and m[5]["lit"] > 0
    assert m[42]["lit"] < 1.0 and m[43]["lit"] == 1.0 and m[-1]["color"] == [248, 101, 252]
    assert m[0]["color"] == list(g37.BACKGROUND)
    # Measured on 00000451: half-way at frame ~23.6.
    assert m[23]["lit"] == pytest.approx(0.486, abs=0.02)
    kinds = [ev["type"] for ev in rec.events]
    assert kinds == ["fade_start", "fade_half", "fade_end"]


def test_axis_dashes() -> None:
    # Measured: N = 8 33 on / 64 period, 9 29/56, 10 26/50, 11 24/46, 12 22/42.
    for n, on, period in ((8, 33, 64), (9, 29, 56), (10, 26, 50), (11, 24, 46), (12, 22, 42)):
        dashes = g37.axis_dashes(g37.STYLE, n)
        assert dashes[0] == [[0.0, 0.0], [0.0, on - 1.0]] and dashes[1][0][1] == period


def test_rejects_cells_outside_left_half() -> None:
    with pytest.raises(ValueError):
        adapters.build(clip(dict(PARAMS, initial_scatter=[[0, 6], [1, 1]])))
    with pytest.raises(ValueError):
        adapters.build(clip(dict(PARAMS, initial_scatter=[[1, 1], [1, 1]])))


def test_low_contrast_flag() -> None:
    assert adapters.build(clip()).flags == []
    pale = adapters.build(clip(dict(PARAMS, color=[230, 240, 225])))
    assert pale.flags == ["low_contrast_source"]


def test_connected() -> None:
    assert g37.connected([(0, 0), (0, 1), (1, 1)])
    assert not g37.connected([(0, 0), (1, 1)])


def test_prompt_rules_match_v8() -> None:
    text = V8
    for old, new in design_constant("PROMPT_RULES"):
        assert old in text
        text = text.replace(old, new)
    assert "grid with a random" not in text and "hotel facade" in text
    assert "vertical axis" not in text and "centre line" in text


def test_lamp_colour_keeps_hue() -> None:
    d = design_module()
    assert d.lamp_rgb([50, 100, 25]) == (118, 235, 59)
    assert max(d.lamp_rgb([248, 101, 252])) == 235


def test_every_window_spans_24px_at_512() -> None:
    d = design_module()
    for n in (8, 12):
        for yaw_deg in (-11.5, 11.5):
            yaw = math.radians(yaw_deg)
            for zf in (0.38, 0.5):
                cam, shift = d.fit_camera(n, yaw, d.GROUND + n * d.P * zf)
                for r in range(n):
                    for c in range(n):
                        parts = d.window_parts(*d.cell_xz(r, c, n))
                        pts = []
                        for boxes in parts.values():
                            for cx, cy, cz, sx, sy, sz in boxes:
                                for k in range(8):
                                    p = (cx + (k & 1 or -1) * sx / 2,
                                         cy + (k & 2 and 1 or -1) * sy / 2,
                                         cz + (k & 4 and 1 or -1) * sz / 2)  # fmt: skip
                                    pts.append(d.project(p, cam, yaw, shift))
                        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
                        assert max(max(xs) - min(xs), max(ys) - min(ys)) >= 26
                        assert 10 < min(xs) and max(xs) < 502 and 10 < min(ys) and max(ys) < 502


@pytest.mark.skipif(not (SOURCE / "00000451").exists(), reason="staged source not present")
def test_g1_passes_and_late_control_rejected() -> None:
    video = SOURCE / "00000451" / "ground_truth.mp4"
    rec = adapters.build(clip())
    assert check_clip(rec, video).passed
    assert not check_clip(perturb(rec, "late"), video).passed
    # Transposed coordinates ([col, row]) must fail: the convention is asserted.
    t = clip(dict(PARAMS, initial_scatter=[[c, r] for r, c in SCATTER if c < 6 and r < 6]))
    assert not check_clip(adapters.build(t), video).passed


TOP_ROW = "00000046"  # 8 x 8, cells in row 0: mirrored cells on the top border line
TOP_DIR = ROOT / "outputs/blender-train-1m/source/G-37"


@pytest.mark.skipif(not (TOP_DIR / TOP_ROW).exists(), reason="staged source not present")
def test_top_row_mirror_cells_drawn_under_the_grid() -> None:
    from think_gen.blender_train.params import iter_family

    video = TOP_DIR / TOP_ROW / "ground_truth.mp4"
    rec = adapters.build(next(iter_family("G-37", ids={TOP_ROW})))
    assert any(e.attrs["row"] == 0 for e in rec.entities if e.answer_dependent)
    assert check_clip(rec, video).passed
    # Drawn over the grid in background colour (the first version), the record hid the top
    # border line of row 0 and G1 reported a 236 px blob at frame 0.
    bad = copy.deepcopy(rec)
    mirrors = [e for e in bad.entities if e.answer_dependent]
    bad.entities = [e for e in bad.entities if not e.answer_dependent]
    bad.entities[1:1] = mirrors  # after the grid
    assert not check_clip(bad, video).passed
