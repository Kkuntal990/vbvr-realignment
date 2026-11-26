"""G-133 adapter (G-131 layout, ring floor) and candle design invariants."""

from __future__ import annotations

import ast
import copy
from pathlib import Path

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g133
from think_gen.blender_train.blender.designs import g133 as design
from think_gen.blender_train.params import SourceClip

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g133.py"
V8 = (
    "The scene has two separated areas: a top SEQUENCE area and a bottom CHOICES area. In "
    "the SEQUENCE area, the shapes form a sequence. Select the one correct option (out of 4) "
    "in the CHOICES area that continues the same pattern. Circle the correct option with a "
    "red circle and show the full process step by step."
)
BLUE, PURPLE = [30, 144, 255], [138, 43, 226]


def item(shape: str, size: int, color: list = BLUE) -> dict:
    return {"shape": shape, "color": list(color), "size": size}


# Staged clip G-133/00000012.
G133 = {
    "sequence": [item("hexagon", 139), item("hexagon", 112), item("hexagon", 85)],
    "candidates": [
        item("hexagon", 112),
        item("hexagon", 58),
        item("hexagon", 58, PURPLE),
        item("triangle", 58),
    ],  # fmt: skip
    "correct_index": 1,
}
# A smallest answer (drawn 35.4 px): the ring stops at its floor.
SMALL = {
    "sequence": [item("star", 160), item("star", 124), item("star", 88)],
    "candidates": [item("star", 52), item("circle", 52), item("star", 88), item("star", 52,
                                                                              PURPLE)],
    "correct_index": 0,
}  # fmt: skip


def clip(params: dict) -> SourceClip:
    return SourceClip("G-133", "00000012", "G-133_x/t/x_00000012/ground_truth.mp4", V8, params)


def test_layout_is_g131_and_ring_rule_has_a_floor() -> None:
    rec = adapters.build(clip(G133))
    assert rec.family == "G-133" and rec.frames == 60 and rec.fps == 16.0
    assert rec.entity("can_1").track[0]["x"] == 396.0 and rec.entity("can_1").track[0]["y"] == 864
    eff = rec.entity("can_1").attrs["eff"]
    assert rec.entity("mark").geom.params["r"] == pytest.approx(0.78 * eff - 0.2, abs=0.01)
    small = adapters.build(clip(SMALL))
    assert small.entity("can_0").attrs["eff"] == pytest.approx(52 * 109 / 160, abs=1e-3)
    assert small.entity("mark").geom.params["r"] == g133.RING_FLOOR
    m = small.entity("mark")
    assert m.track[4].get("visible") is False and m.track[5]["scale"] == pytest.approx(
        6.0 / g133.RING_FLOOR, abs=1e-3
    )
    assert m.track[29]["scale"] == 1.0 and m.track[59]["scale"] == 1.0


def test_near_colour_decoy_flag() -> None:
    p = copy.deepcopy(G133)
    p["candidates"][2]["color"] = [0, 128, 255]  # 34 RGB from dodger blue
    assert "near_colour_decoy" in adapters.build(clip(p)).flags
    assert "near_colour_decoy" not in adapters.build(clip(G133)).flags


def test_prompt_rules_match_v8() -> None:
    tree = ast.parse(DESIGN.read_text())
    rules = next(
        ast.literal_eval(n.value) for n in tree.body
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "PROMPT_RULES"
    )  # fmt: skip
    out = V8
    for old, new in rules:
        assert old in out, old
        out = out.replace(old, new)
    assert "area" not in out and "shapes" not in out and "candles" in out
    assert "show the full process step by step" in out


def test_size_offset_keeps_constant_step_and_floor() -> None:
    rec = adapters.build(clip(SMALL))
    add = design.size_offset(rec)
    seq = [e for e in design.items(rec) if e.kind == "sequence"]
    sizes = [design.size_m(e, add) for e in seq]
    assert sizes[0] - sizes[1] == pytest.approx(sizes[1] - sizes[2], abs=1e-9)
    assert min(design.size_m(e, add) for e in design.items(rec)) == pytest.approx(
        design.MIN_EFF * design.S
    )


def test_carriers_do_not_depend_on_the_answer() -> None:
    a = adapters.build(clip(G133))
    p = copy.deepcopy(G133)
    p["correct_index"] = 3
    b = adapters.build(clip(p))
    add = design.size_offset(a)
    for ea, eb in zip(design.items(a), design.items(b)):
        assert ea.track[0] == eb.track[0]
        if ea.kind == "candidate":
            assert design.ring_radius(ea, add) == design.ring_radius(eb, add)
    assert design.envelope(a) == design.envelope(b)


def test_neighbouring_coasters_never_touch() -> None:
    # Largest candidate next to answer-sized ones: the wrong-size decoy is the only big one.
    rec = adapters.build(clip(G133))
    add = design.size_offset(rec)
    cands = [e for e in design.items(rec) if e.kind == "candidate"]
    for u, v in zip(cands, cands[1:]):
        gap = 230 * design.S - design.coaster_radius(u, add) - design.coaster_radius(v, add)
        assert gap > 0.02


def test_near_black_wax_is_lifted() -> None:
    assert design.wax_rgb((0, 0, 0)) == (45, 45, 45)
    assert design.wax_rgb((0, 0, 139)) == (0, 0, 139)


def test_near_colour_decoy_is_refused_under_30_rgb() -> None:
    p = copy.deepcopy(G133)
    p["candidates"][2]["color"] = [255, 140, 0]
    p["sequence"] = [dict(s, color=[255, 165, 0]) for s in p["sequence"]]
    for i in (0, 1, 3):
        p["candidates"][i]["color"] = [255, 165, 0]
    assert design.near_decoy(adapters.build(clip(p))) == pytest.approx(25.0)
    p["candidates"][2]["color"] = [0, 128, 255]
    p["sequence"] = [dict(s, color=[30, 144, 255]) for s in p["sequence"]]
    for i in (0, 1, 3):
        p["candidates"][i]["color"] = [30, 144, 255]
    assert design.near_decoy(adapters.build(clip(p))) is None  # 34 RGB: kept
    assert design.near_decoy(adapters.build(clip(G133))) is None
