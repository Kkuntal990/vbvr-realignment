"""O-3 adapter and design invariants (symbols move to the slot their label names)."""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o3
from think_gen.blender_train.params import DEFAULT_PARQUET, SourceClip, iter_family
from think_gen.blender_train.raster import render

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/o3.py"
V8_ROW = (
    "The scene shows a sequence of 5 geometric shapes arranged horizontally from left to "
    "right. Position labels (0 to 4) are shown below each symbol, indicating the target "
    "position where each symbol should move to. The reordering rule is: first identify each "
    "symbol's current position in the sequence (from left to right, starting at position 0), "
    "then read the target position label below the symbol to determine where it should move, "
    "then move the symbol horizontally to that target position. Animate each symbol moving "
    "smoothly from its current position to its target position, ensuring all symbols reach "
    "their exact final locations as specified by the position labels."
)
ROW5 = [(120, 512), (346, 512), (572, 512), (798, 512), (904, 512)]
SHAPE_COLOR = {"heart": [255, 100, 150], "square": [200, 100, 100], "star": [255, 200, 50],
               "diamond": [200, 200, 100], "pentagon": [100, 150, 200]}  # fmt: skip


def clip(symbol_type: str, symbols: list[str], initial: list[int], slots: list, color=None,
         cid: str = "00003050") -> SourceClip:  # fmt: skip
    objs = [
        {"symbol": s, "initial_center": list(slots[i]), "target_center": list(slots[initial[i]]),
         "color": color or SHAPE_COLOR[s]}
        for i, s in enumerate(symbols)
    ]  # fmt: skip
    p = {"symbol_type": symbol_type, "initial_sequence": initial,
         "target_sequence": list(range(len(symbols))), "objects": objs}  # fmt: skip
    return SourceClip("O-3", cid, f"O-3_x/t/x_{cid}/ground_truth.mp4", V8_ROW, p)


# Staged clip 00003050 (shapes, 5 in a row).
C3050 = clip("shapes", ["heart", "square", "star", "diamond", "pentagon"], [4, 3, 1, 0, 2], ROW5)


def phrase_map(text: str, rules: list) -> str:
    """The runtime's ``common.phrase_map`` (every rule must match)."""
    for old, new in rules:
        if old not in text:
            raise ValueError(f"prompt rule did not match: {old!r}")
        text = text.replace(old, new)
    return text


@pytest.fixture(scope="module")
def design():  # noqa: ANN201 - the design module with Blender stubbed out
    """Load the design's pure helpers without Blender (``bpy`` is only on the pods)."""
    stubs = ["bpy", "render_designs", "v2_assets", "think_gen.blender_train.blender.common"]
    saved = {k: sys.modules.get(k) for k in stubs}
    for k in stubs[:-1]:
        sys.modules[k] = types.ModuleType(k)
    sys.modules[stubs[-1]] = types.SimpleNamespace(Built=None, DesignContext=None, jitter=None,
                                                   phrase_map=phrase_map)  # fmt: skip
    try:
        spec = importlib.util.spec_from_file_location("o3_design_under_test", DESIGN)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        yield mod
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


def test_record_moves_every_symbol_to_its_label_slot() -> None:
    rec = adapters.build(C3050)
    assert rec.frames == 40 and rec.fps == 16.0
    syms = [e for e in rec.entities if e.kind == "symbol"]
    assert [e.attrs["label"] for e in syms] == [4, 3, 1, 0, 2]
    for e in syms:
        x0, y0 = e.track[0]["x"], e.track[0]["y"]
        assert (e.track[o3.MOVE_START]["x"], e.track[o3.MOVE_START]["y"]) == (x0, y0)
        tx, ty = ROW5[e.attrs["label"]]
        assert (e.track[-1]["x"], e.track[-1]["y"]) == (tx, ty)
        # Constant speed between frame 10 and 39.
        mid = e.track[(o3.MOVE_START + o3.MOVE_END) // 2]
        assert mid["x"] == pytest.approx(x0 + (tx - x0) * 14 / 29, abs=0.01)
    assert rec.answer["final_order"] == ["diamond", "star", "pentagon", "square", "heart"]
    assert {"last_slot_clamped", "slots_overlap", "paths_cross"} <= set(rec.flags)
    assert [e.id for e in rec.entities if e.kind == "glyph"] == []  # shapes carry no text


def test_text_placement_matches_the_generator() -> None:
    p = clip("letters", ["A", "M", "Q", "Z"], [1, 2, 3, 0],
             [(120, 512), (421, 512), (722, 512), (904, 512)], [100, 150, 250])  # fmt: skip
    rec = adapters.build(p)
    assert rec.entity("sym_0").geom.type == "circle"
    lab, gl = rec.entity("label_0"), rec.entity("glyph_0")
    w, h = o3.text_box("1", o3.LABEL_SIZE)
    assert (lab.track[0]["x"], lab.track[0]["y"]) == pytest.approx((120 - w / 2, 601 - h / 2))
    assert gl.geom.params["text"] == "A" and gl.color == o3.WHITE
    # The disc is the letter colour; the label sits below it.
    im = render(rec, 0)
    assert im.getpixel((120, 512 - 45)) == (100, 150, 250)
    assert im.getpixel((120, 582)) == o3.BACKGROUND  # between the disc and its label


def test_g1_twins_only_on_rest_frames_and_not_where_bodies_touch() -> None:
    rec = o3.g1_record(C3050)
    rec.validate()
    twins = {e.id: e for e in rec.entities if e.id.endswith("_check")}
    assert set(twins) == {f"{k}_{i}_check" for k in ("sym", "label") for i in range(5)}
    for k, e in twins.items():
        cap = o3.BODY_MAX_PX if k.startswith("sym_") else o3.GLYPH_MAX_PX
        assert e.attrs["g1_glyph_max_px"] == cap and e.attrs["g1_explain_only"]
        assert not any(e.track[f].get("visible", True) for f in range(11, 39))
    # Slots 3 and 4 overlap at rest: the diamond and pentagon start there, the square and the
    # heart end there, so their body twins are off on those rest frames.
    vis = {k: [f for f, s in enumerate(e.track) if s.get("visible", True)]
           for k, e in twins.items()}  # fmt: skip
    assert vis["sym_3_check"] == [39] and vis["sym_4_check"] == [39]
    assert vis["sym_0_check"] == list(range(11)) and vis["sym_1_check"] == list(range(11))
    assert vis["sym_2_check"] == list(range(11)) + [39]
    assert all(vis[f"label_{i}_check"] == list(range(11)) + [39] for i in range(5))


@pytest.mark.parametrize("st", ["letters", "numbers", "shapes", "colors", "mixed"])
def test_prompt_rules_every_type(design, st: str) -> None:  # noqa: ANN001
    old = design.TYPE_NOUN[st][0]
    for two_rows in (False, True):
        text = V8_ROW.replace("geometric shapes", old)
        if two_rows:
            text = (text.replace("arranged horizontally from left to right", "arranged in two rows")
                    .replace("(from left to right, starting", "(counting left to right, top row "
                             "first, starting")
                    .replace("move the symbol horizontally to", "move the symbol to"))  # fmt: skip
        rec = types.SimpleNamespace(scene={"symbol_type": st, "rows": 2 if two_rows else 1})
        out = phrase_map(text, design.prompt_rules(rec))
        assert "lying on a games table" in out and "symbol's current" not in out
        assert "Position labels (0 to 4) are shown below each symbol" in out


@pytest.mark.skipif(not DEFAULT_PARQUET.exists(), reason="VBVR parquet not staged")
def test_prompt_rules_match_all_v8_prompts(design) -> None:  # noqa: ANN001
    misses = 0
    n = 0
    for c in iter_family("O-3"):
        p = c.parameters
        rows = len({o["initial_center"][1] for o in p["objects"]})
        rec = types.SimpleNamespace(scene={"symbol_type": p["symbol_type"], "rows": rows})
        try:
            phrase_map(c.prompt, design.prompt_rules(rec))
        except ValueError:
            misses += 1
        n += 1
    assert n == 10_000 and misses == 0


def test_lift_plan_lets_the_later_tile_ride_over(design) -> None:  # noqa: ANN001
    rec = adapters.build(C3050)
    lift = design.lift_plan(rec)
    syms = [e for e in rec.entities if e.kind == "symbol"]
    assert all(v[0] == 0 and v[-1] == 0 for v in lift)
    over = design.overlap_frames(rec)
    assert over  # heart (0 -> 4) and pentagon (4 -> 2) cross the middle of the row
    for (i, j), fs in over.items():
        for f in fs:
            assert lift[j][f] >= design.TILE_T  # the later tile is above the earlier one
    # Tiles never overlap at rest with the 0.94 tile (slots 106 px apart at the closest).
    assert design.TILE_W < (ROW5[4][0] - ROW5[3][0]) * design.S
    assert len(syms) == 5


def test_symbol_outline_scales_the_source(design) -> None:  # noqa: ANN001
    rec = adapters.build(C3050)
    pts = design.symbol_outline(rec.entity("sym_1"))  # square, side 120 px
    xs = [p[0] for p in pts]
    assert max(xs) - min(xs) == pytest.approx(120 * design.SYM)
    heart = design.symbol_outline(rec.entity("sym_0"))
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(heart, heart[1:] + heart[:1]))
    assert area > 0  # counter-clockwise (top face up)
