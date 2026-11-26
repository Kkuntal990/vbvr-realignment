"""O-30 bookshelf insertion: adapter geometry, per-N timing, re-layout, painter order, prompt."""

from __future__ import annotations

import ast
import math
from pathlib import Path

import numpy as np

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o30
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import visible_masks

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/o30.py"
PROMPT = (
    "In the scene, there is a bookshelf with a set of books already placed, and a few pink "
    "books waiting on the right. There are gaps between the books on the shelf. Place each "
    "pink book into a gap where its height is closest to the surrounding books. Show the "
    "insertion process step by step."
)
EXISTING = [  # staged clip 00000081 (79 frames, 3 new books)
    (72.78, 0), (77.68, 1), (87.97, 2), (93.52, 3), (99.71, 5), (107.86, 6), (117.09, 7),
    (120.66, 8), (127.65, 11), (131.75, 12), (143.87, 13), (149.27, 14), (156.07, 15),
    (169.11, 16), (180.66, 17), (182.7, 18),
]  # fmt: skip
NEW = [(93.52, 733.5, 174.5, 4), (131.75, 671.5, 329.5, 9), (131.75, 702.5, 360.5, 10)]


def params(new: list = NEW) -> dict:
    objs = [
        {"symbol": "book", "type": "existing", "height": h, "center": [50.5 + 31 * pos, 400.0],
         "position": pos, "color": [23, 132, 17], "width": 25}
        for h, pos in EXISTING
    ]  # fmt: skip
    objs += [
        {"symbol": "book", "type": "new", "height": h, "initial_center": [x0, 400.0],
         "final_center": [x1, 400.0], "insertion_position": pos, "color": [130, 15, 72],
         "color_name": "pink", "width": 25}
        for h, x0, x1, pos in new
    ]  # fmt: skip
    return {"num_existing": 16, "num_new": len(new), "objects": objs}


def clip(p: dict | None = None) -> SourceClip:
    return SourceClip("O-30", "00000081", "O-30_x/t/x_00000081/ground_truth.mp4", PROMPT,
                      p or params())  # fmt: skip


def design_constant(name: str):
    tree = ast.parse(DESIGN.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return eval(compile(ast.Expression(node.value), str(DESIGN), "eval"), {})  # noqa: S307
    raise KeyError(name)


def test_frames_and_relayout_follow_n() -> None:
    rec = adapters.build(clip())
    assert rec.frames == 79 and rec.fps == 16.0
    assert rec.scene["relayout_frame"] == 71
    # The re-laid row starts its first book's outer edge at x = 64.
    assert math.isclose(rec.scene["relayout_shift_px"], 64 + 12.5 - 50.5)
    b0 = rec.entity("shelved_00")
    assert b0.state(70)["x"] == 50.5 and b0.state(71)["x"] == 64 + 12.5
    for n, frames in ((2, 79), (4, 77), (5, 77)):
        extra = [(100.0 + i, 640.0 + 30 * i, 200.0 + 31 * i, 4 + i) for i in range(n)]
        assert adapters.build(clip(params(extra))).frames == frames


def test_slide_timing_and_lift() -> None:
    rec = adapters.build(clip())
    e = rec.entity("incoming_0")
    ph = o30.phases(3, 0)
    assert (ph["ms"], round(ph["me"], 2)) == (14.0, 23.01)
    assert e.state(10)["lift"] == 0.0 and e.state(11)["lift"] == 0.4  # lift from 10.9 to 13.9
    assert e.state(14)["lift"] == 12.0 and e.state(14)["x"] == 733.5
    assert e.state(18)["x"] == round(733.5 + (174.5 - 733.5) * 4 / 9.01, 2)
    assert e.state(23)["lift"] == 12.0 and e.state(27)["lift"] == 0.0
    assert e.state(30)["x"] == 174.5
    # Book 1 waits until its own slot (22 frames later).
    assert rec.entity("incoming_1").state(30)["x"] == 671.5
    assert rec.entity("incoming_1").state(46)["x"] == 329.5


def test_drawn_geometry() -> None:
    rec = adapters.build(clip())
    e = rec.entity("shelved_17")
    assert e.geom.params == {"w": 25.0, "h": 1.5 * 180.66}
    assert math.isclose(e.state(0)["y"] + 1.5 * 180.66 / 2, 512.0, abs_tol=0.01)
    assert rec.entity("shelf").geom.params["h"] == 13.0


def test_sliding_book_drawn_over_waiting_ones() -> None:
    rec = adapters.build(clip())
    ids = [e.id for e in rec.entities]
    assert ids.index("incoming_0") > ids.index("incoming_1") > ids.index("incoming_2")
    # Frame 16: book 0 slides over book 1's spot (x 671.5), lifted.
    m = visible_masks(rec, 16)
    assert m["incoming_0"].sum() > 0.9 * 25 * 1.5 * 93.52


def test_controls_target_the_incoming_books() -> None:
    rec = adapters.build(clip())
    tasks = [e for e in rec.entities if e.role == "task"]
    assert all(e.id.startswith("incoming_") for e in tasks)
    assert all(e.attrs["outlined"] for e in rec.entities if e.kind == "book")


def test_near_colour_flag() -> None:
    p = params()
    for o in p["objects"]:
        if o["type"] == "existing":
            o["color"] = [140, 20, 80]
    assert adapters.build(clip(p)).flags == ["existing_color_near_new"]
    assert adapters.build(clip()).flags == []


def test_calibrate_reads_shelf_colour() -> None:
    rec = adapters.build(clip())
    frame = np.full((1024, 1024, 3), 250, np.uint8)
    frame[512:525] = (91, 71, 41)
    assert o30.calibrate(rec, frame).entity("shelf").color == (91, 71, 41)


def test_prompt_rules_keep_every_referent() -> None:
    rules = design_constant("PROMPT_RULES")
    for colour in ("orange", "red", "green", "blue", "pink", "yellow", "purple"):
        out = PROMPT.replace("pink", colour)
        for old, new in rules:  # ``common.phrase_map`` (imports bpy): every rule must match
            assert old in out
            out = out.replace(old, new)
        assert "book" not in out
        assert f"a few {colour} archive cartons waiting on the right" in out
        assert f"Place each {colour} carton into a gap" in out
        assert "surrounding cartons" in out


def test_books_move_in_insertion_order() -> None:
    # Staged clip 00002693 lists the book for gap 10 before the one for gap 9.
    new = [(97.0, 802.0, 170.0, 4), (117.0, 742.0, 260.0, 7), (132.5, 832.0, 350.0, 10),
           (137.0, 772.0, 320.0, 9), (172.0, 712.0, 500.0, 15)]  # fmt: skip
    rec = adapters.build(clip(params(new)))
    order = [rec.entity(f"incoming_{k}").attrs["insertion_position"] for k in range(5)]
    assert order == [4, 7, 9, 10, 15]
