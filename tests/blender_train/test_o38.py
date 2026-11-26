"""O-38 adapter and design invariants (non-majority objects fade from frame 10 to 29)."""

from __future__ import annotations

import ast
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o38
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/o38.py"
V8 = (
    "The image shows multiple colored objects. Count how many objects are of each color. "
    "Identify the majority color (the color with the most objects). Then make all objects of "
    "other colors vanish, while the majority color objects remain stationary."
)
RED, BLUE, GREEN = (255, 0, 0), (0, 0, 255), (0, 255, 0)
TYPES = ("circle", "ellipse", "rectangle", "triangle")


def params() -> dict:
    """15 objects: 8 red (majority), 4 blue, 3 green; object 1 hides under object 14."""
    objs = []
    for k in range(15):
        col, name = (RED, "red") if k < 8 else ((BLUE, "blue") if k < 12 else (GREEN, "green"))
        objs.append(
            {
                "symbol": "shape",
                "index": k,
                "type": TYPES[k % 4],
                "color": list(col),
                "color_name": name,
                "center": [90 + 60 * k, 120 + 50 * (k % 5)],
                "size": 40 + 4 * k,
                "is_majority": k < 8,
            }  # fmt: skip
        )
    objs[1]["center"] = [700, 700]
    objs[1]["size"] = 40
    objs[14]["center"] = [700, 700]
    objs[14]["size"] = 96
    objs[14]["type"] = "rectangle"
    return {"majority_color": list(RED), "majority_color_name": "red", "majority_count": 8,
            "objects": objs}  # fmt: skip


def clip() -> SourceClip:
    return SourceClip("O-38", "00000001", "O-38_x/t/x_00000001/ground_truth.mp4", V8, params())


def design_constant(name: str):
    for node in ast.parse(DESIGN.read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise KeyError(name)


def test_record_fade_timing() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 40 and rec.fps == 16.0
    keep, fade = rec.entity("object_0"), rec.entity("object_8")
    assert keep.state(39) == keep.state(0) and keep.attrs["translucent"]
    assert fade.state(10)["xfade_t"] == 0.0 and fade.attrs["xfade"] == "before"
    assert abs(fade.state(20)["alpha"] - (1 - 10 / 19)) < 1e-3
    assert not fade.state(29)["visible"] and fade.answer_dependent
    assert o38.alpha(10) == 1.0 and o38.alpha(29) == 0.0
    assert rec.answer["kept"] == [f"object_{k}" for k in range(8)]


def test_overlap_flags_and_geometry() -> None:
    rec = adapters.build(clip())
    assert {"objects_overlap", "hidden_object", "hidden_majority"} <= set(rec.flags)
    assert rec.entity("object_1").attrs["visible0"] == 0.0
    # The hidden red square reappears when the green square above it has faded.
    assert render(rec, 0).getpixel((700, 700)) == GREEN
    assert render(rec, 39).getpixel((700, 700)) == RED
    # A dissolve of two pictures, not per-object fades: half way, green over red blends.
    mid = render(rec, 20).getpixel((700, 700))
    w = o38.alpha(20)
    assert all(abs(m - (w * g + (1 - w) * r)) <= 1 for m, g, r in zip(mid, GREEN, RED))
    ell = rec.entity("object_1").geom  # ellipse: width size, height 0.7 size
    ys = [p[1] for p in ell.params["points"]]
    assert abs(max(ys) - 0.7 * 20) < 0.1


def test_natural_layout_separates_every_sweet() -> None:
    lay = o38.natural_layout(params()["objects"])
    boxes = [
        (x, y, o38.FOOT_X * w + o38.GAP / 2, o38.FOOT_Y * h + o38.GAP / 2)
        for (x, y), (w, h) in zip(lay["xy"], lay["size"])
    ]
    for i, a in enumerate(boxes):
        assert abs(a[0]) + a[2] <= o38.FIELD + 1e-6 and abs(a[1]) + a[3] <= o38.FIELD + 1e-6
        for b in boxes[i + 1 :]:
            assert abs(a[0] - b[0]) >= a[2] + b[2] - 1e-6 or abs(a[1] - b[1]) >= a[3] + b[3] - 1e-6
        for x0, y0, x1, y1 in o38.PROPS:
            assert not (a[0] + a[2] > x0 and a[0] - a[2] < x1 and a[1] + a[3] > y0
                        and a[1] - a[3] < y1)  # fmt: skip
    # Size floor: the smallest source size (30 px) maps to 60 px.
    assert abs(o38.sweet_size({"size": 30, "type": "circle"})[0] - 60 * o38.S) < 1e-9


def test_prompt_rules_cover_template() -> None:
    text = V8
    for old, new in design_constant("PROMPT_RULES"):
        assert old in text, old
        text = text.replace(old, new)
    assert "objects" not in text and "sweets" in text
