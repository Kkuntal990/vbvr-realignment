"""O-24 domino chain: frame count, fall timing and pivot, annotation phases, calibration
that keeps G1 controls broken, design layout scale and prompt rules."""

from __future__ import annotations

import ast
import math
from pathlib import Path

import numpy as np

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o24
from think_gen.blender_train.gate_g1 import perturb
from think_gen.blender_train.params import SourceClip

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/o24.py"
# The v8 prompt is one text for all 10,000 clips (checked 2026-11-22).
PROMPT = (
    "Analyze the domino chain to find which domino is the last to fall. Push the first "
    "domino and watch as each domino falls and turns red. The chain will stop when it "
    'reaches a gap that is too wide; that gap will be marked "TOO FAR!" in red. The last '
    "fallen domino will be circled in green as the answer."
)
# Staged clip 00000014: 9 pieces, gap after piece 2, 66 frames, yellow standing colour.
XS = [161, 245, 464, 520, 603, 684, 750, 816, 888]


def clip(xs: list[float] = XS, answer: int = 2, y: float = 653.5) -> SourceClip:
    objs = [
        {
            "symbol": "domino",
            "index": i + 1,
            "center": [x, y],
            "position": x,
            "color": [231, 76, 60] if i < answer else [241, 196, 15],
            "is_fallen": i < answer,
            "is_last_fallen": i == answer - 1,
        }
        for i, x in enumerate(xs)
    ]
    params = {"gap_after": answer - 1, "answer": answer, "last_fallen_index": answer - 1,
              "objects": objs}  # fmt: skip
    return SourceClip("O-24", "00000014", "O-24_x/t/x_00000014/ground_truth.mp4", PROMPT, params)


def test_frame_count_and_phases() -> None:
    for a in range(2, 11):
        assert o24.frame_count(a) == 54 + 6 * a
    rec = adapters.build(clip())
    assert rec.frames == 66
    assert rec.scene["phases"] == {"measure": 22, "too_far": 34, "ring": 46}
    assert rec.answer["fallen"] == ["domino_1", "domino_2"]
    assert rec.answer["standing"][0] == "domino_3"


def test_fall_timing_and_bottom_left_pivot() -> None:
    rec = adapters.build(clip())
    d1, d2, d3 = (rec.entity(f"domino_{i}") for i in (1, 2, 3))
    assert d1.state(9)["color"] == [241, 196, 15] and d1.state(9)["angle"] == 0.0
    assert d1.state(10)["color"] == [231, 76, 60] and d1.state(10)["angle"] == 0.0
    assert d1.state(11)["angle"] == -15.0 and d1.state(15)["angle"] == -75.0
    assert d1.state(65)["angle"] == -75.0
    assert d2.state(15)["angle"] == 0.0 and d2.state(16)["color"] == [231, 76, 60]
    assert d2.state(21)["angle"] == -75.0
    assert all(s["angle"] == 0.0 and s["color"] == [241, 196, 15] for s in d3.track)
    # Measured on the source (w 35, h 136): 15 deg puts the centre at (178.3, 660.3).
    x, y = o24.pose(161, 653.5, 35, 136, 15)
    assert abs(x - 178.0) < 0.5 and abs(y - 660.3) < 0.5
    # The bottom-left corner stays put at every tilt.
    for t in (0, 30, 75):
        cx, cy = o24.pose(161, 653.5, 35, 136, t)
        a = math.radians(t)
        bx = cx - 17.5 * math.cos(a) - 68 * math.sin(a)
        by = cy - 17.5 * math.sin(a) + 68 * math.cos(a)
        assert abs(bx - 143.5) < 1e-6 and abs(by - 721.5) < 1e-6


def test_annotations_visible_in_their_phase_only() -> None:
    rec = adapters.build(clip())
    vis = lambda eid, f: rec.entity(eid).state(f).get("visible", True)  # noqa: E731
    assert vis("push_label", 9) and not vis("push_label", 10)
    assert not vis("distance_label", 21) and vis("distance_label", 33)
    assert not vis("distance_label", 34)
    assert not vis("too_far", 33) and vis("too_far", 65)
    assert not vis("ring", 45) and vis("ring", 46)
    ring = rec.entity("ring").state(65)
    assert ring["x"] == 245 + o24.RING_DX


def test_calibration_keeps_controls_broken() -> None:
    """calibrate corrects states in place; a rebuild from parameters would undo a control."""
    rec = adapters.build(clip())
    frame = np.full((1024, 1024, 3), o24.BACKGROUND, np.uint8)
    # Draw piece 1 (36 px wide, top row 583) and the ground line.
    frame[653 - 70 : 653 + 70, 161 - 18 : 161 + 18] = (241, 196, 15)
    frame[722:726, :] = (99, 65, 33)
    for kind in ("shift", "late"):
        bad = perturb(rec, kind)
        ref = o24.calibrate(perturb(rec, kind), frame)
        good = o24.calibrate(adapters.build(clip()), frame)
        assert ref.scene["piece_size_px"] == [36.0, 141.0]  # h = 2 * (653.5 - 583)
        d_bad = bad.entity("domino_1").track
        d_ref = ref.entity("domino_1").track
        d_good = good.entity("domino_1").track
        assert d_ref != d_good, kind
        if kind == "shift":
            assert abs(d_ref[0]["x"] - d_good[0]["x"] - 40) < 1e-6
        else:  # the delayed state on frame 13 is still upright
            assert d_ref[13]["angle"] == 0.0 and d_good[13]["angle"] != 0.0
        assert len(d_bad) == len(d_ref)


def test_flags_off_canvas() -> None:
    xs = [200, 280, 360, 440, 520, 600, 680, 760, 840, 920, 1010, 1100]
    rec = adapters.build(clip(xs, answer=10))
    assert "pieces_outside_source_canvas" in rec.flags
    assert "gap_far_side_outside_source_canvas" not in rec.flags


def design_namespace() -> dict:
    """The design's constants (the module itself imports bpy)."""
    tree = ast.parse(DESIGN.read_text())
    keep = [n for n in tree.body if isinstance(n, ast.Assign)]
    ns: dict = {"np": np, "math": math}
    exec(compile(ast.Module(body=keep, type_ignores=[]), str(DESIGN), "exec"), ns)  # noqa: S102
    return ns


def test_world_scale_separates_gap_from_spacing() -> None:
    """Widest normal spacing topples (< H + depth); narrowest gap leaves open table."""
    ns = design_namespace()
    k = ns["H"] / ns["PX_PER_H"]
    widest, narrowest_gap = 95, 170  # px, over all 10,000 clips
    assert widest * k - ns["DEPTH"] < 0.75 * ns["H"]
    clearance = narrowest_gap * k - ns["DEPTH"] - ns["H"]
    assert clearance > ns["MIN_CLEAR"] + 0.25


def test_prompt_rules_match() -> None:
    rules = design_namespace()["PROMPT_RULES"]
    text = PROMPT
    for old, new in rules:
        assert old in text
        text = text.replace(old, new)
    assert "START" in text and "red back" in text and "green ring" in text
