"""G-21 record, occlusion table and design-geometry tests."""

from __future__ import annotations

import numpy as np

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g21
from think_gen.blender_train.blender.designs import g21 as design
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import entity_mask, visible_masks

V8 = (
    "The scene shows {n} stationary objects arranged in a horizontal line in the center of "
    "the frame, with a dark rectangular mask initially positioned above them. The mask is "
    "released and falls vertically until it leaves the frame, passing in front of the "
    "objects. Determine the resulting scene throughout this motion."
)
XS = {2: [296, 728], 6: [296, 382, 468, 555, 641, 728]}


def clip(types: list[str], colors: list[str] | None = None) -> SourceClip:
    n = len(types)
    colors = colors or ["#E5D772", "#E58172", "#463599", "#1E8E99", "#994C85", "#35995E"][:n]
    objs = [
        {"id": i + 1, "type": t, "color": c, "size": 100, "position": [x, 511]}
        for i, (t, c, x) in enumerate(zip(types, colors, XS[n]))
    ]
    return SourceClip("G-21", "00000022", "G-21_x/t/x_00000022/ground_truth.mp4",
                      V8.format(n=n), {"objects": objs})  # fmt: skip


def test_record_timing_and_mask_track() -> None:
    rec = adapters.build(clip(["hexagon", "triangle"]))
    assert rec.frames == 58 and rec.fps == 16.0
    mask = rec.entity("mask")
    assert rec.entities[-1] is mask  # drawn on top of every object
    # Measured top rows (floor) on staged clips.
    measured = {0: 30, 5: 30, 6: 51, 12: 178, 19: 326, 27: 495, 40: 770, 51: 1002}
    for f, top in measured.items():
        assert int(mask.track[f]["y"] - g21.MASK_H / 2) == top
    assert [s["visible"] for s in mask.track].index(False) == g21.GONE == 52
    assert [e["frame"] for e in rec.events] == [5, 19, 22, 25, 31, 52]


def test_occlusion_states() -> None:
    rec = adapters.build(clip(["star", "square"]))
    t = g21.occlusion_table(rec)
    star, square = t["object_1"], t["object_2"]
    assert "".join(s[0] for s in square) == "c" * 14 + "p" * 5 + "h" * 7 + "p" * 4 + "a" + "c" * 27
    # The star's points end 10 px higher: hidden from 18 (3.9 px margin -> ambiguous), clear at 30.
    assert star[18] == "ambiguous" and star[19] == "hidden" and star[30] == "clear"
    for e in rec.entities[:2]:
        hidden = [f for f, s in enumerate(e.track) if s.get("visible") is False]
        assert hidden == list(range(19, 26))


def test_hidden_objects_are_fully_under_the_mask() -> None:
    rec = adapters.build(clip(["circle", "diamond"]))
    for f in range(19, 26):
        m = entity_mask(rec, rec.entity("mask"), f)
        for e in rec.entities[:2]:
            e2 = adapters.build(clip(["circle", "diamond"])).entity(e.id)
            e2.track[f]["visible"] = True
            assert not (entity_mask(rec, e2, f) & ~m).any()
    assert visible_masks(rec, 0)["object_1"].sum() > 7000


def test_shapes_measured_geometry() -> None:
    # Isolated silhouettes measured on staged first frames (bbox relative to the centre).
    assert g21.shape_rows("star", 100) == (-50.0, np.float64(50 * np.sin(np.radians(54))))
    hexagon = np.array(g21.shape_points("hexagon", 100))
    assert np.allclose([hexagon[:, 0].min(), hexagon[:, 0].max()], [-43.3, 43.3], atol=0.05)
    star = np.array(g21.shape_points("star", 100))
    assert abs(np.hypot(*star[1]) - 20.0) < 1e-6  # inner radius 0.4 R


def test_overlap_and_identity_flags() -> None:
    six = adapters.build(clip(["circle"] * 6, ["#E5D772"] * 6))
    assert {"source_objects_overlap", "repeated_object_identity"} <= set(six.flags)
    assert adapters.build(clip(["circle", "square"])).flags == []


def test_prompt_rules_match_every_object_count() -> None:
    for n in (2, 3, 4, 5, 6):
        out = V8.format(n=n)
        for old, new in design.PROMPT_RULES:  # common.phrase_map semantics (needs bpy)
            assert old in out
            out = out.replace(old, new)
        assert "mask" not in out and "objects" not in out and f"{n} stationary" in out


def test_mapping_and_curtain_track() -> None:
    cam = design.camera(101)
    # The eval camera frames the canvas at the prop plane: rows map nearly 1:1 near props.
    for r in (461.0, 511.0, 561.0):
        assert abs(design.canvas_row(r, 561, cam) - r) < 4
    # Batten follows the record from release + EASE, starts at rest, never overtakes it.
    for f in range(58):
        t = design.batten_canvas_top(f)
        assert t <= g21.mask_top(f) + 1e-9 or f >= g21.HOLD + design.EASE
        if f >= g21.HOLD + design.EASE:
            assert t == g21.mask_top(f)
    speeds = np.diff([design.batten_canvas_top(f) for f in range(5, 14)])
    assert speeds[0] < 0.6 * g21.SPEED and max(speeds) < 1.4 * g21.SPEED


def test_natural_state_rules() -> None:
    cols, rows = (100.0, 150.0), (460.0, 560.0)
    hem_low = [(c, 570.0) for c in range(90, 160, 5)]
    assert design.natural_state(cols, rows, 450.0, hem_low) == "hidden"
    wavy = [(c, 570.0 if c % 10 else 555.0) for c in range(90, 160, 5)]
    assert design.natural_state(cols, rows, 450.0, wavy) == "partial"
    assert design.natural_state(cols, rows, 565.0, hem_low) == "clear"
    assert design.natural_state(cols, rows, 30.0, [(c, 455.0) for c in range(90, 160, 5)]) == (
        "clear"
    )
