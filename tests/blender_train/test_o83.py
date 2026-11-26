"""O-83 adapter and design invariants (corner-pin timing, perspective grid, projector slide)."""

from __future__ import annotations

import numpy as np

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o83
from think_gen.blender_train.blender.designs import o83 as design
from think_gen.blender_train.params import SourceClip


def phrase_map(text: str, rules: list) -> str:
    """``blender.common.phrase_map`` (that module imports bpy): every rule must match."""
    for old, new in rules:
        assert old in text, old
        text = text.replace(old, new)
    return text


V8 = (
    "Transform the blue grid by aligning its four corners to the four corners of the red "
    "quadrilateral. Apply a perspective transformation so the grid matches the red outline. Keep "
    "all background elements, colored dots, and gray patches unchanged. Output the transformed "
    "grid."
)
TARGET = [(416.0, 352.0), (896.0, 352.0), (928.0, 640.0), (160.0, 608.0)]
PARAMS = {
    "task_type": "default", "grid_rows": 8, "grid_cols": 8, "show_target_mesh": True,
    "objects": {
        "source_quad": {"vertices": [{"index": i, "position": list(p)} for i, p in
                                     enumerate(o83.SQUARE)]},
        "target_quad": {"color": [214, 69, 88], "color_name": "red",
                        "vertices": [{"index": i, "position": list(p)} for i, p in
                                     enumerate(TARGET)]},
        "noise_points": [{"index": 0, "position": [8, 264], "radius": 2, "color": [255, 92, 92]},
                         {"index": 1, "position": [872, 312], "radius": 5,
                          "color": [80, 180, 255]}],
        "occlusions": [{"index": 0, "box": [652, 634, 788, 774], "color": [40, 70, 51, 165]}],
    },
}  # fmt: skip


def clip() -> SourceClip:
    return SourceClip("O-83", "00000172", "O-83_x/t/x_00000172/ground_truth.mp4", V8, PARAMS)


def test_timing_is_corner_interpolation() -> None:
    assert [o83.progress(f) for f in (0, 4, 13, 22, 27)] == [0.0, 0.0, 0.5, 1.0, 1.0]
    rec = adapters.build(clip())
    assert rec.frames == 28 and rec.fps == 16.0
    b = rec.entity("grid_border")
    for f in (0, 13, 27):
        s = b.track[f]
        quad = [(s["x"] + x, s["y"] + y) for x, y in s["loops"][0]]
        want = o83.quad_at(TARGET, f)
        assert np.allclose(quad, want, atol=0.02)
    end = rec.entity("grid_border").track[-1]
    assert np.allclose(
        [(end["x"] + x, end["y"] + y) for x, y in end["loops"][0]], TARGET, atol=0.02
    )


def test_grid_is_the_perspective_image_of_the_square() -> None:
    h = o83.homography(TARGET)
    for (u, v), p in zip([(0, 0), (1, 0), (1, 1), (0, 1)], TARGET):
        assert np.allclose(o83.warp(h, u, v), p, atol=1e-6)
    lines = o83.grid_lines(TARGET, 8, 8)
    assert len(lines["inner"]) == 14 and len(lines["centre"]) == 2
    # the centre cross meets at the image of (0.5, 0.5), not at the bilinear midpoint
    c = np.asarray(o83.warp(h, 0.5, 0.5))
    bil = np.mean(np.asarray(TARGET), axis=0)
    assert np.linalg.norm(c - bil) > 5


def test_entities_controls_and_flags() -> None:
    rec = adapters.build(clip())
    tasks = [e for e in rec.entities if e.role == "task"]
    assert tasks[0].id == "grid_border" and "g1_explain_only" not in tasks[0].attrs
    assert {e.attrs.get("part_of") for e in tasks[1:]} == {"grid_border"}
    assert rec.scene["g1_open_px"] == 1
    assert abs(rec.entity("patch_0").state(0)["alpha"] - 165 / 255) < 1e-3
    assert "grid_divisions_not_in_parameters" in rec.flags


def test_calibrate_reads_drawn_divisions() -> None:
    img = np.full((1024, 1024, 3), 220, np.uint8)
    for k in range(1, 11):  # 11 columns
        x = int(round(102.4 + k * 819.2 / 11))
        img[102:922, x : x + 2] = o83.BLUE
    for k in range(1, 6):  # 6 rows (middle row line drawn orange)
        y = int(round(102.4 + k * 819.2 / 6))
        img[y : y + 2, 102:922] = o83.ORANGE if k == 3 else o83.BLUE
    assert o83.drawn_divisions(img, 0) == 11
    assert o83.drawn_divisions(img, 1) == 6


def test_prompt_rules_and_projector_slide() -> None:
    text = phrase_map(V8, design.PROMPT_RULES)
    assert "projected on the wall" in text and "red-taped quadrilateral" in text
    pin = design.Pinhole()
    # every canvas corner lands inside the slide, and the shader formula agrees with slide()
    for x, y in ((0, 0), (1024, 0), (1024, 1024), (0, 1024), (512, 512)):
        p = np.asarray(design.wall_point(x, y))
        sx, sy = pin.slide(p)
        assert 0 < sx < design.SLIDE_W and 0 < sy < design.SLIDE_H
        d = p - pin.c
        u = (d @ pin.r) / (d @ pin.f) * pin.kx + pin.bx
        v = (d @ pin.u) / (d @ pin.f) * pin.ky + pin.by
        assert np.isclose(u * design.SLIDE_W, sx) and np.isclose((1 - v) * design.SLIDE_H, sy)
    rec = adapters.build(clip())
    slide = design.draw_slide(rec, 27, pin)
    # the warped border's corner 0 is lit in the slide
    sx, sy = pin.slide(np.asarray(design.wall_point(*TARGET[0])))
    assert slide[int(sy), int(sx)].sum() > 0.5


def test_felt_panel_face_lies_behind_everything_on_the_wall() -> None:
    """bulk3 pilot: an 8 mm felt panel hid the tape, the stickers and the grid's mask proxies.

    Visible faces in front of the wall (m): tape strips ``TAPE_T + 0.0002 * i``, corner
    stickers 0.0010, dot stickers 0.0008 (backs 0.0002), grid mask proxies 0.002 / 0.003.
    """
    faces = [design.TAPE_T + 0.0002 * i for i in range(4)] + [0.0010, 0.0008, 0.0002]
    assert 0 < design.FELT_FRONT < min(faces + [0.002, 0.003])
    # the sheet's body is inside the wall box (front face at y = 0, wall towards +y)
    assert design.FELT_BODY < 0.1
