"""G-35 bank shot: source timing, exact reflection re-solve, deceleration, register, prompt."""

from __future__ import annotations

import ast
import math
from pathlib import Path

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g35
from think_gen.blender_train.gate_g1 import perturb
from think_gen.blender_train.params import SourceClip

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/g35.py"
PROMPT = (
    "The scene shows a ball with an arrow indicating its initial direction, and several empty "
    "target positions (hollow circles) on the right side. Simulate the ball moving along this "
    "direction and bouncing off walls following the law of reflection. The ball will follow a "
    "complete trajectory and eventually align exactly with and completely overlap one of the "
    "target positions."
)
DIAG = [{"id": i + 1, "position": [614 + 47 * i, 256 + 47 * i]} for i in range(6)]
ROW = [{"id": i + 1, "position": [614 + 65 * i, 256]} for i in range(5)]
CLIPS = {
    # Two contacts, final leg bent 1.4 deg off the reflection (staged clip).
    "00000238": {"ball_x": 260, "ball_y": 434, "ball_color": [255, 140, 0], "angle": 78.39578,
                 "circles": DIAG[:4], "target_circle": 1,
                 "bounce_points": [[260, 434], [322.014875, 132], [478.420444, 892], [614, 256]]},
    # Starts on the top wall heading into it (zero-length first leg), six contacts.
    "00000457": {"ball_x": 181, "ball_y": 132, "ball_color": [32, 178, 170], "angle": 48.929352,
                 "circles": ROW, "target_circle": 1,
                 "bounce_points": [[181, 132], [181.0, 132], [846.589877, 892],
                                   [892, 841.330596], [275.684306, 132], [132, 295.439785],
                                   [649.767326, 892], [892, 615.475206], [614, 256]]},
    # No contact: the arrow points at the far diagonal target.
    "00000538": {"ball_x": 305, "ball_y": 699, "ball_color": [0, 128, 0], "angle": 19.16871,
                 "circles": DIAG, "target_circle": 6, "bounce_points": [[305, 699], [849, 491]]},
    # A generator fallback: the reflection route turns the arrow by -14.7 deg (excluded).
    "00001692": {"ball_x": 202, "ball_y": 329, "ball_color": [138, 43, 226], "angle": 54.238699,
                 "circles": ROW, "target_circle": 5,
                 "bounce_points": [[202, 329], [343.878708, 132], [892, 891.264487],
                                   [344.650669, 132], [132, 424.496367], [466.03978, 892],
                                   [892, 303.321197], [874, 256]]},
}  # fmt: skip


def clip(cid: str) -> SourceClip:
    return SourceClip("G-35", cid, f"G-35_x/t/x_{cid}/ground_truth.mp4", PROMPT, CLIPS[cid])


def test_source_timing_equal_time_legs() -> None:
    rec = g35.g1_record(clip("00000238"))
    ball = rec.entity("ball").track
    assert rec.frames == 80
    # Rest on frames 0-15, contacts at the leg boundaries (16 frames per leg), hold from 63.
    assert all((s["x"], s["y"]) == (260.0, 434.0) for s in ball[:16])
    bounces = [e["frame"] for e in rec.events if e["type"] == "bounce"]
    assert bounces == [31, 47]
    assert (ball[31]["x"], ball[31]["y"]) == (322.01, 132.0)
    assert all((s["x"], s["y"]) == (614.0, 256.0) for s in ball[63:])
    arrow = rec.entity("arrow_shaft").track
    assert arrow[15]["visible"] and not arrow[16]["visible"]


def legs_are_specular(route: np.ndarray) -> bool:
    for i in range(1, len(route) - 1):
        a, b, q = route[i] - route[i - 1], route[i + 1] - route[i], route[i]
        on_x = min(abs(q[0] - g35.LO), abs(q[0] - g35.HI)) < 1e-6
        spec = np.array([-a[0], a[1]]) if on_x else np.array([a[0], -a[1]])
        cos = spec @ b / (np.linalg.norm(spec) * np.linalg.norm(b))
        if cos < 1 - 1e-9:
            return False
    return True


def test_resolved_route_is_exact_reflection() -> None:
    for cid in ("00000238", "00000457", "00000538"):
        rec = adapters.build(clip(cid))
        route = np.array(rec.scene["route"])
        assert legs_are_specular(route), cid
        assert np.allclose(route[-1], rec.answer["target_center"])
        assert np.allclose(route[0], [CLIPS[cid]["ball_x"], CLIPS[cid]["ball_y"]])
        assert abs(rec.scene["arrow_turn_deg"]) < g35.MAX_TURN
    rec = adapters.build(clip("00000238"))
    assert "route_resolved" not in rec.flags or rec.scene["contacts_moved_px"] > 2
    assert abs(rec.scene["arrow_turn_deg"]) < 1.0


def test_starts_on_wall_bounces_at_once() -> None:
    rec = adapters.build(clip("00000457"))
    assert "starts_on_wall" in rec.flags
    route = np.array(rec.scene["route"])
    # The arrow points up into the top wall; the ball's first motion is downward.
    assert rec.scene["arrow_deg"] > 0 and route[1][1] > route[0][1]
    assert len([e for e in rec.events if e["type"] == "bounce"]) == len(route) - 2


def test_uniform_deceleration_no_speed_jump() -> None:
    rec = adapters.build(clip("00000457"))
    xy = np.array([[s["x"], s["y"]] for s in rec.entity("ball").track])
    _, arcs = g35.decel_track(np.array(rec.scene["route"]))
    moving = np.diff(arcs)[g35.REST : g35.REST + g35.MOVE]  # path length per frame
    # Speed along the path falls every frame, through every contact.
    assert np.all(np.diff(moving) < 0)
    assert moving[0] > 1.9 * moving.mean() and moving[-1] < 0.1 * moving.mean()
    for f, a in enumerate(arcs):
        assert np.allclose(g35.polyline_at(np.array(rec.scene["route"]), a), xy[f], atol=0.01)
    assert np.allclose(xy[g35.REST + g35.MOVE :], rec.answer["target_center"], atol=0.01)


def test_no_wall_hit_and_exclusion() -> None:
    rec = adapters.build(clip("00000538"))
    assert rec.flags == ["no_wall_hit"] and len(rec.scene["route"]) == 2
    with pytest.raises(ValueError, match="fallback"):
        adapters.build(clip("00001692"))
    g = g35.g1_record(clip("00001692"))  # G1 still tests the source drawing
    assert g.scene["time_law"] == "source_equal_time_legs"


def test_controls_break_the_record() -> None:
    rec = g35.g1_record(clip("00000238"))
    assert all(e.id != "ball" for e in perturb(rec, "drop").entities)
    assert perturb(rec, "recolor").entity("ball").color == (0, 115, 255)


def design_rules() -> list:
    tree = ast.parse(DESIGN.read_text())
    return next(
        eval(compile(ast.Expression(n.value), str(DESIGN), "eval"), {})  # noqa: S307
        for n in tree.body
        if isinstance(n, ast.Assign)
        and any(getattr(t, "id", "") == "PROMPT_RULES" for t in n.targets)
    )


def test_prompt_rules_match() -> None:
    text = PROMPT
    for old, new in design_rules():
        assert old in text
        text = text.replace(old, new)
    assert "walls" not in text and "cushions" in text and "target rings" in text
    assert "reflection" in text  # the rule stays; no outcome text added
    assert math.isclose(len(design_rules()), 4)
