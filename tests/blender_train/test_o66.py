"""O-66 animal colour sorting: record, timing, face library, schedule, controls and design."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o66
from think_gen.blender_train.blender.designs import o66 as design
from think_gen.blender_train.gate_g1 import perturb
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import render

sys.path.insert(0, str(Path(__file__).parents[2] / "scripts" / "blender_train"))
import o66_answer_control as ac  # noqa: E402

V8 = (
    "Colored animal faces are scattered at the top of the canvas, and containers with colored "
    "borders are at the bottom. Sort each animal into the container with the matching border "
    "color."
)


def _animal(i: int, t: str, name: str, rgb: list, start: list, target: list) -> dict:
    return {"symbol": f"animal_{i}", "index": i, "id": f"{name}_{t}_{i % 2}", "type": t,
            "color_name": name, "color_rgb": rgb, "size": 35, "initial_center": start,
            "target_center": target}  # fmt: skip


# Staged clip 00000019.
BROWN, ORANGE, OLIVE = [165, 90, 50], [255, 140, 0], [180, 180, 60]
PARAMS = {
    "num_colors": 3,
    "animals_per_color": 2,
    "animal_size": 35,
    "animals": [
        _animal(0, "cat", "brown", BROWN, [250, 143], [186, 914]),
        _animal(1, "dog", "brown", BROWN, [596, 420], [256, 914]),
        _animal(2, "rabbit", "orange", ORANGE, [275, 450], [477, 914]),
        _animal(3, "fox", "olive", OLIVE, [705, 156], [768, 914]),
        _animal(4, "panda", "orange", ORANGE, [505, 110], [547, 914]),
        _animal(5, "bear", "olive", OLIVE, [771, 502], [838, 914]),
    ],
    "containers": [
        {"symbol": "container_0", "index": 0, "color_name": "brown", "color_rgb": BROWN,
         "rect": [151, 874, 140, 120], "center": [221, 934]},
        {"symbol": "container_1", "index": 1, "color_name": "orange", "color_rgb": ORANGE,
         "rect": [442, 874, 140, 120], "center": [512, 934]},
        {"symbol": "container_2", "index": 2, "color_name": "olive", "color_rgb": OLIVE,
         "rect": [733, 874, 140, 120], "center": [803, 934]},
    ],
}  # fmt: skip


def clip(params: dict = PARAMS) -> SourceClip:
    return SourceClip("O-66", "00000019", "O-66_x/t/x_00000019/ground_truth.mp4", V8, params)


def test_g1_record_timing_and_answer() -> None:
    rec = o66.g1_record(clip())
    rec.validate()
    assert rec.frames == 41 and rec.fps == 10.0 and rec.background == (251, 253, 250)
    animals = [e for e in rec.entities if e.kind == "animal"]
    assert [e.attrs["type"] for e in animals] == ["cat", "dog", "rabbit", "fox", "panda", "bear"]
    a0 = animals[0]
    assert (a0.track[8]["x"], a0.track[8]["y"]) == (250, 143)  # still to frame 8
    assert (a0.track[32]["x"], a0.track[32]["y"]) == (186, 914)  # arrived on frame 32
    assert o66.progress(20) == pytest.approx(0.5)
    assert o66.progress(14) == pytest.approx(2 * (6 / 24) ** 2)
    assert rec.answer["bins"] == {
        "animal_0": "bin_0",
        "animal_1": "bin_0",
        "animal_2": "bin_1",
        "animal_3": "bin_2",
        "animal_4": "bin_1",
        "animal_5": "bin_2",
    }
    # Every face part follows its animal.
    for e in rec.entities:
        if e.attrs.get("part_of"):
            owner = rec.entity(e.attrs["part_of"])
            assert e.track == owner.track


def test_face_classes_follow_the_animal_colour() -> None:
    assert o66.class_color("dark155", (255, 140, 0)) == (100, 0, 0)
    assert o66.class_color("dark100", (180, 180, 60)) == (80, 80, 0)
    assert o66.class_color("light50", (50, 180, 180)) == (100, 230, 230)
    assert o66.class_color("ink", (1, 2, 3)) == (40, 40, 40)
    lib = o66.faces()["types"]
    assert set(lib) == {"cat", "dog", "rabbit", "fox", "panda", "bear"}
    assert {p["class"] for p in lib["panda"]["parts"]} >= {"dark155", "white"}
    assert {p["class"] for p in lib["fox"]["parts"]} >= {"dark100", "white"}


def test_raster_draws_six_faces_and_three_bins() -> None:
    rec = o66.g1_record(clip())
    im = np.asarray(render(rec, 0)).astype(int)
    for c in (BROWN, ORANGE, OLIVE):
        assert (np.abs(im - np.asarray(c)).sum(-1) < 10).sum() > 2 * 2500


def test_schedule_keeps_clearance_and_key_frames() -> None:
    rec = adapters.build(clip())
    assert "rescheduled" in rec.flags
    animals = [e for e in rec.entities if e.kind == "animal"]
    prof = rec.scene["progress"]
    pos = {}
    for e in animals:
        p = prof[e.id]
        assert p[0] == 0.0 and p[-1] == 1.0
        assert all(b >= a for a, b in zip(p, p[1:]))  # never reverses
        (sx, sy), (gx, gy) = e.attrs["start"], e.attrs["target"]
        pos[e.id] = [(sx + (gx - sx) * u, sy + (gy - sy) * u) for u in p]
    ids = list(pos)
    worst = min(math.dist(pos[a][t], pos[b][t]) for i, a in enumerate(ids) for b in ids[i + 1 :]
                for t in range(len(pos[a])))  # fmt: skip
    assert worst >= o66.CLEAR
    for e in animals:  # design == record on the key frames
        for f in (0, 8, 32, 40):
            a, z = design.xy(*e.attrs["start"]), design.xy(*e.attrs["target"])
            x, y, yaw, _ = design.robot_state(a, z, prof[e.id], f)
            ex, ey = design.xy(e.track[f]["x"], e.track[f]["y"])
            assert (x, y) == pytest.approx((ex, ey), abs=1e-6) and yaw == pytest.approx(0.0)


def test_slot_options_swap_within_a_bin_only() -> None:
    targets = [a["target_center"] for a in PARAMS["animals"]]
    bins = [a["color_name"] for a in PARAMS["animals"]]
    opts = o66.slot_options(targets, bins)
    assert len(opts) == 8 and opts[0] == targets
    for opt in opts:
        for i, t in enumerate(opt):
            j = targets.index(t)
            assert bins[i] == bins[j]


def test_plan_refuses_an_impossible_layout() -> None:
    # Two movers that must swap places along the same line cannot pass each other.
    assert o66.plan([[100, 500], [300, 500]], [[300, 500], [100, 500]]) is None


def test_answer_controls_change_the_destination() -> None:
    rec = o66.g1_record(clip())
    wb = ac.wrong_answer(clip(), "wrong_bin")
    assert wb.entity("animal_0").track[-1]["x"] == 186 + ac.BIN_PITCH
    sw = ac.wrong_answer(clip(), "swap_bins")
    assert sw.entity("animal_0").track[-1]["x"] != rec.entity("animal_0").track[-1]["x"]
    for kind in ("drop", "shift", "late", "recolor"):
        assert perturb(rec, kind).to_json() != rec.to_json()


def test_design_geometry_and_prompt() -> None:
    assert design.ROBOT_R == pytest.approx(o66.ROBOT_R * design.S)
    assert design.BASE_R <= design.ROBOT_R and 2 * design.ROBOT_R <= o66.CLEAR * design.S
    assert design.front_y(0.0, design.SHELL_Z) == pytest.approx(-design.SHELL[1])
    text = V8
    for old, new in design.PROMPT_RULES:
        assert old in text
        text = text.replace(old, new)
    assert text == (
        "Colored animal robots are scattered at the far end of a classroom play mat, and "
        "charging docks with colored borders are at the near end. Sort each animal robot into "
        "the charging dock with the matching border color."
    )
