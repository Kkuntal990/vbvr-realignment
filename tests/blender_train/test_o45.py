"""O-45 adapter and design invariants (a row that dissolves from "?" to the answer)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o45
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/o45.py"
V8 = (
    "The scene shows a sequence. The last position contains a question mark (?) indicating a "
    "missing element. Determine the element that should replace the question mark to complete "
    "the sequence according to the established pattern."
)
TEAL, TURQ, WHEAT = [72, 209, 204], [64, 224, 208], [245, 222, 179]


def objs(values: list, kind: str, extra: str | None = None) -> list[dict]:
    out = []
    for i, v in enumerate(values):
        o = {"symbol": f"element_{i}", "index": i, "position": i, "center": [0.0, 512.0],
             "type": kind, "value": v, "is_answer": i == len(values) - 1}  # fmt: skip
        if extra == "color":
            o["color"] = v
        if extra == "shape":
            o["shape"] = v
        if extra == "direction":
            o["direction"] = v
        out.append(o)
    return out


def clip(p: dict, cid: str = "00000005") -> SourceClip:
    return SourceClip("O-45", cid, f"O-45_x/t/x_{cid}/ground_truth.mp4", V8, p)


# Staged clip 00000005 (colour cycle of three, length 7).
P5 = {"task_type": "color_cycle", "task_type_id": 6, "sequence_length": 7, "answer_index": 6,
      "task_params": {"cycle": [TEAL, TURQ, WHEAT], "length": 7},
      "objects": objs([TEAL, TURQ, WHEAT, TEAL, TURQ, WHEAT, TEAL], "color", "color")}  # fmt: skip
# Staged clip 00002048 (fibonacci 3, 2, 5, 7, 12, 19, 31).
P2048 = {"task_type": "fibonacci", "task_type_id": 4, "sequence_length": 7, "answer_index": 6,
         "task_params": {"first": 3, "second": 2, "length": 7},
         "objects": objs([3, 2, 5, 7, 12, 19, 31], "number")}  # fmt: skip


def test_colour_record_and_dissolve() -> None:
    rec = adapters.build(clip(P5))
    assert rec.frames == 25 and rec.fps == 16.0
    assert rec.scene["kind"] == "color" and rec.scene["slots"][0] == pytest.approx(204.0)
    ans, q = rec.entity("answer"), rec.entity("question")
    assert not ans.state(5)["visible"] and ans.state(19)["alpha"] == 1.0
    assert q.state(5)["alpha"] == 1.0 and not q.state(19)["visible"]
    assert o45.xfade(12) == pytest.approx(0.5)
    # Last slot: background with a "?" before, the answer colour after, half way between.
    x = round(rec.scene["slots"][-1])
    assert render(rec, 0).getpixel((x, 470)) == o45.BACKGROUND
    assert render(rec, 24).getpixel((x, 470)) == tuple(TEAL)
    mid = render(rec, 12).getpixel((x, 470))
    assert all(abs(m - (a + b) / 2) <= 1 for m, a, b in zip(mid, o45.BACKGROUND, TEAL))
    assert "near_duplicate_colours" in rec.flags  # teal vs turquoise, 18 RGB
    assert "ambiguous_cycle" not in rec.flags  # every period that fits A B C A B C gives A


def test_number_layout_reflows() -> None:
    rec = adapters.build(clip(P2048, "00002048"))
    assert rec.scene["kind"] == "arithmetic"
    first = [rec.entity(f"num_{i}_before").state(0)["x"] for i in range(6)]
    final = [rec.entity(f"num_{i}").state(24)["x"] for i in range(6)]
    # Measured on the source: the row moves ~43 px left when "31" replaces "?".
    assert all(36 <= a - b <= 50 for a, b in zip(first, final))
    assert rec.entity("answer").geom.params["text"] == "31"
    # G1 compares the answer's glyphs where it is opaque (answer + 1 passed G1 without it).
    attrs = rec.entity("answer").attrs
    assert attrs["g1_glyph_max_px"] == o45.GLYPH_MAX_PX and attrs["g1_glyph_opaque_only"]


def test_number_rule_checked() -> None:
    bad = dict(P2048, objects=objs([3, 2, 5, 7, 12, 19, 30], "number"))
    with pytest.raises(ValueError):
        adapters.build(clip(bad, "00002048"))


@pytest.mark.parametrize("n", [5, 6, 7, 8])
def test_every_length_and_shape(n: int) -> None:
    cyc = ["◇", "star", "○", "□", "△"][: 3 + n % 2]
    vals = [cyc[i % len(cyc)] for i in range(n)]
    p = {"task_type": "shape_cycle", "task_type_id": 5, "sequence_length": n,
         "answer_index": n - 1, "task_params": {"cycle": cyc, "length": n},
         "objects": objs(vals, "shape", "shape")}  # fmt: skip
    rec = adapters.build(clip(p))
    assert len(rec.scene["slots"]) == n
    assert rec.scene["shapes"][1] == "pentagon" and "star_drawn_as_pentagon" in rec.flags
    attrs = rec.entity("answer").attrs
    assert attrs["g1_glyph_exclusive"] and attrs["g1_glyph_tol_px"] == 4


def test_direction_is_drawn_flipped() -> None:
    vals = ["top", "bottom", "left", "top", "bottom", "left", "top"]
    p = {"task_type": "direction_cycle", "task_type_id": 7, "sequence_length": 7,
         "answer_index": 6, "task_params": {"cycle": ["top", "bottom", "left"], "length": 7},
         "objects": objs(vals, "direction", "direction")}  # fmt: skip
    rec = adapters.build(clip(p))
    shaft = rec.entity("seq_0")
    assert shaft.state(0)["angle"] == pytest.approx(-90.0)  # "top" points down on screen
    assert rec.entity("seq_0_head1").attrs["part_of"] == "seq_0"


def test_center_direction_refused() -> None:
    vals = ["top", "center", "top", "center", "top"]
    p = {"task_type": "direction_cycle", "task_type_id": 7, "sequence_length": 5,
         "answer_index": 4, "task_params": {"cycle": ["top", "center"], "length": 5},
         "objects": objs(vals, "direction", "direction")}  # fmt: skip
    with pytest.raises(ValueError):
        adapters.build(clip(p))


def design_rules() -> dict:
    """``PROMPT_RULES`` of the design (it imports bpy, so evaluate its literals only)."""
    env: dict = {}
    for node in ast.parse(DESIGN.read_text()).body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in ("_ROUND", "_SHAPED", "PROMPT_RULES"):
                env[name] = eval(compile(ast.Expression(node.value), "<design>", "eval"), {}, env)
    return env["PROMPT_RULES"]


@pytest.mark.parametrize("kind", ["color", "arithmetic", "shape", "direction"])
def test_prompt_rules_cover_template(kind: str) -> None:
    text = V8
    for old, new in design_rules()[kind]:
        assert old in text, old
        text = text.replace(old, new)
    assert "porcelain palette" in text and "The scene shows a sequence." not in text
