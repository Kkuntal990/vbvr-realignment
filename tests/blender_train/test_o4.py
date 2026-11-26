"""O-4 adapter and design invariants (the bordered symbol is replaced in place)."""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o4
from think_gen.blender_train.params import DEFAULT_PARQUET, SourceClip, iter_family
from think_gen.blender_train.raster import render

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/o4.py"
V8 = (
    "The scene shows a horizontal sequence of colored geometric symbols arranged from left to "
    "right. Each symbol is a distinct geometric shape with a specific color, and exactly one "
    "symbol is marked as the substitution target by a red rectangular border surrounding it. "
    "First identify the symbol marked with the red border, then replace it with a red square "
    "while all other symbols remain unchanged."
)
RGB = {"cyan": [50, 200, 200], "orange": [255, 140, 50], "pink": [255, 100, 150],
       "purple": [180, 50, 180], "blue": [50, 100, 220], "red": [220, 50, 50]}  # fmt: skip


def sym(shape: str, color: str) -> dict:
    return {"shape": shape, "color": color, "color_rgb": RGB[color]}


# Staged clip 00000497: six symbols, the orange diamond (index 2) becomes a red square.
P497 = {"symbols": [sym("square", "cyan"), sym("hexagon", "orange"), sym("diamond", "orange"),
                    sym("circle", "pink"), sym("hexagon", "purple"), sym("triangle", "blue")],
        "target_index": 2, "new_symbol": sym("square", "red")}  # fmt: skip


def clip(p: dict, cid: str = "00000497") -> SourceClip:
    return SourceClip("O-4", cid, f"O-4_x/t/x_{cid}/ground_truth.mp4", V8, p)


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
        spec = importlib.util.spec_from_file_location("o4_design_under_test", DESIGN)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        yield mod
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


def test_layout_dissolve_and_border() -> None:
    rec = adapters.build(clip(P497))
    assert rec.frames == 46 and rec.fps == 16.0
    assert [rec.entity(f"sym_{i}").track[0]["x"] for i in range(6)] == [
        112.0, 272.0, 432.0, 592.0, 752.0, 912.0]  # fmt: skip
    old, new, border = rec.entity("sym_2"), rec.entity("new_symbol"), rec.entity("border")
    assert old.state(7).get("alpha") is None and old.state(22)["alpha"] == pytest.approx(0.5)
    assert old.state(37)["visible"] is False
    assert new.state(7)["visible"] is False and new.state(22)["alpha"] == pytest.approx(0.5)
    assert new.state(37).get("visible", True) and new.state(37).get("alpha") is None
    assert border.state(21).get("visible", True) and border.state(22)["visible"] is False
    assert rec.answer["final_row"][2] == "red square"
    assert "repeated_shape" in rec.flags and "row_off_canvas" not in rec.flags


def test_raster_matches_measured_dissolve_weights() -> None:
    rec = adapters.build(clip(P497))
    u = o4.fade(15)
    px = render(rec, 15).getpixel((432, 512))  # diamond centre, inside the new square
    old, new, bg = RGB["orange"], RGB["red"], o4.BACKGROUND
    want = [(1 - u) ** 2 * a + u * b + u * (1 - u) * c for a, b, c in zip(old, new, bg)]
    assert all(abs(p - w) <= 2 for p, w in zip(px, want))
    # Border: 8 px red stroke whose outer edge is cx - 76.
    im = render(rec, 0)
    assert im.getpixel((356, 512)) == o4.BORDER and im.getpixel((363, 512)) == o4.BORDER
    assert im.getpixel((354, 512)) == o4.BACKGROUND


def test_seven_symbols_run_off_the_canvas() -> None:
    p = {"symbols": [sym(s, c) for s, c in (("square", "cyan"), ("star", "orange"),
                                            ("circle", "pink"), ("diamond", "blue"),
                                            ("hexagon", "red"), ("triangle", "purple"),
                                            ("square", "blue"))],
         "target_index": 0, "new_symbol": sym("star", "red")}  # fmt: skip
    rec = adapters.build(clip(p))
    assert rec.entity("sym_0").track[0]["x"] == 32.0 and "row_off_canvas" in rec.flags


def test_half_prints_split_at_the_hinge(design) -> None:  # noqa: ANN001
    rec = adapters.build(clip(P497))
    for e in [rec.entity(f"sym_{i}") for i in range(6)] + [rec.entity("new_symbol")]:
        pts = design.symbol_outline(e)
        up, low = design.clip_half(pts, True), design.clip_half(pts, False)
        assert up and low
        assert min(z for _, z in up) == pytest.approx(design.GAP / 2)
        assert max(z for _, z in low) == pytest.approx(-design.GAP / 2)

        def area(p: list) -> float:
            return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1]))) / 2

        # The two halves are the symbol less the hinge stripe.
        width = max(x for x, _ in pts) - min(x for x, _ in pts)
        assert area(pts) - width * design.GAP * 1.001 <= area(up) + area(low) <= area(pts)
    # The printed symbol fits a flap with margin; modules keep the source's 160 px pitch.
    assert 120 * design.SYM < design.FLAP_W and 60 * design.SYM < design.FLAP_H
    assert design.PITCH == pytest.approx(o4.PITCH * design.S)
    assert design.BEZEL_W < design.PITCH


@pytest.mark.skipif(not DEFAULT_PARQUET.exists(), reason="VBVR parquet not staged")
def test_prompt_rule_matches_all_v8_prompts(design) -> None:  # noqa: ANN001
    n = misses = 0
    for c in iter_family("O-4"):
        n += 1
        try:
            out = phrase_map(c.prompt, design.PROMPT_RULES)
        except ValueError:
            misses += 1
            continue
        assert "red rectangular border" in out
    assert n == 10_000 and misses == 0
