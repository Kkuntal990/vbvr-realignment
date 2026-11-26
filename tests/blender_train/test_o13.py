"""O-13 record, geometry and design-constant tests."""

from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o13
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render
from think_gen.blender_train.record import TaskRecord

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/o13.py"
V8 = (
    "The scene shows an analogy A→B→C :: D→?→? with two rows of shapes and arrows. On the top "
    "row, the star undergoes a two-step transformation. On the bottom row, the arrow starts in "
    "the same style. Apply the same two-step transformation to the bottom row, keeping its "
    "shape and size the same while only the style and position change."
)


def params(top: str, bottom: str, s_from: str, s_to: str, move: str) -> dict:
    col = [45, 76, 229]
    dy = o13.OFFSETS[move]
    objs = []
    for row, (sym, y) in enumerate(((top, 341), (bottom, 682))):
        for k, x in enumerate(o13.COL_X):
            objs.append(
                {
                    "symbol": sym,
                    "center": [float(x), y + (dy if k == 2 else 0)],
                    "color": col,
                    "style": s_from if k == 0 else s_to,
                    "movement": move if k == 2 else "center",
                }
            )
    return {
        "transformation_type": "outline_then_move",
        "style_from": s_from,
        "style_to": s_to,
        "move_from": "center" if move != "center" else "up",
        "move_to": move,
        "objects": objs,
    }


def clip(p: dict) -> SourceClip:
    return SourceClip("O-13", "00000081", "O-13_x/t/x_00000081/ground_truth.mp4", V8, p)


def design_constant(name: str):
    """A module-level constant of the design (it imports bpy, so it is parsed, not run)."""
    tree = ast.parse(DESIGN.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == name:
                    return ast.literal_eval(node.value)
    raise KeyError(name)


def visible_frames(rec: TaskRecord, eid: str) -> list[int]:
    return [f for f, s in enumerate(rec.entity(eid).track) if s.get("visible", True)]


def test_timing_and_answer() -> None:
    rec = adapters.build(clip(params("star", "arrow", "thick_outline", "outline", "up_huge")))
    rec.validate()
    assert rec.frames == 64 and rec.fps == 16.0
    assert visible_frames(rec, "cell_E_fill") == list(range(12, 22))
    assert visible_frames(rec, "cell_E") == list(range(22, 64))
    assert visible_frames(rec, "cell_F")[0] == 32
    ys = [s["y"] for s in rec.entity("cell_F").track]
    # y = 682 + floor(dy * (f - 32) / 19), measured on staged clips (-6 at 33, -100 at 51)
    assert ys[32] == 682 and ys[33] == 682 - 6 and ys[51] == 582 and ys[63] == 582
    assert rec.entity("cell_E_fill").geom.type == "poly"
    assert rec.entity("cell_E").geom.params["width"] == 4
    assert rec.answer == {"symbol": "arrow", "style": "outline", "width": 4, "dy": -100}
    assert visible_frames(rec, "question_E") == list(range(12))
    assert visible_frames(rec, "question_F") == list(range(32))


def test_filled_target_blinks_thin_until_final_hold() -> None:
    rec = adapters.build(clip(params("plus", "crescent", "outline", "filled", "down")))
    assert visible_frames(rec, "cell_E_blink") == list(range(22, 52))
    assert visible_frames(rec, "cell_E") == list(range(52, 64))
    assert visible_frames(rec, "cell_F_blink") == list(range(32, 52))
    assert rec.entity("cell_F_blink").attrs["style"] == "thin_outline"
    assert rec.entity("cell_F").geom.type == "poly"


def test_thin_first_cell_is_not_the_control_target() -> None:
    rec = adapters.build(clip(params("square", "heart", "thin_outline", "thick_outline", "up")))
    first = next(e for e in rec.entities if e.role == "task")
    assert not first.attrs["g1_explain_only"]


def test_no_move_flag() -> None:
    rec = adapters.build(clip(params("square", "heart", "filled", "outline", "center")))
    assert rec.flags == ["no_visible_move"]


def test_source_boxes() -> None:
    """Bounding boxes measured on source frames (inclusive pixels at half-size 80)."""
    for sym, (w, h) in {"square": (161, 161), "rectangle": (225, 113), "minus": (161, 41),
                        "oval": (225, 113), "L_shape": (161, 161)}.items():  # fmt: skip
        m = o13.fill_region(sym)
        ys, xs = np.nonzero(m)
        assert (xs.max() - xs.min() + 1) / o13.SS == pytest.approx(w, abs=0.5)
        assert (ys.max() - ys.min() + 1) / o13.SS == pytest.approx(h, abs=0.5)


def test_profiles_cover_every_symbol() -> None:
    for sym in o13.SYMBOLS:
        prof = o13.profile(sym, o13.HALF, o13.DIE_INSETS)
        assert len(prof["loops"]) == (2 if sym == "crescent" else 1)
        for lp in prof["loops"]:
            assert lp["holes"]["steel"], sym
        assert prof["fill_inset"]["insert"], sym


def test_raster_draws_the_moved_answer() -> None:
    rec = adapters.build(clip(params("circle", "square", "filled", "thick_outline", "down_huge")))
    im = np.asarray(render(rec, 63)).astype(int)
    assert (np.abs(im[782 - 80 + 2, 764] - [45, 76, 229]).sum()) < 10  # top stroke of F
    assert (np.abs(im[682 - 80 + 2, 764] - list(o13.BACKGROUND)).sum()) < 10


def test_prompt_rules_match_template() -> None:
    rules = design_constant("PROMPT_RULES")
    for old, _ in rules:
        assert V8.count(old) == 1
    out = V8
    for old, new in rules:
        out = out.replace(old, new)
    assert "steel cutting dies" in out and "the star die undergoes" in out
    assert "the arrow die starts" in out


def test_round_trip() -> None:
    rec = adapters.build(clip(params("T_shape", "oval", "filled", "thin_outline", "up_tiny")))
    again = TaskRecord.from_dict(rec.to_dict())
    assert again.to_json() == rec.to_json()
