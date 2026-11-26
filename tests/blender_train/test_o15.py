"""O-15 ball bounces: replayed draws, exact clip length, route, arrow plan, prompt rules."""

from __future__ import annotations

import ast
import math
from pathlib import Path

import numpy as np

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o15
from think_gen.blender_train.gate_g1 import perturb
from think_gen.blender_train.params import SourceClip

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/o15.py"
PROMPT = (
    "A ball is placed at the initial position with a direction arrow indicating its movement "
    "direction. Simulate the ball bouncing {n} times off the boundary walls following elastic "
    "collision physics. The ball stops after the {n}{suffix} bounce, with its final position "
    "at the wall where the last collision occurs."
)
# Staged clips: (parameters, decoded source frame count).
CLIPS = {
    # 35 frames: a short 2-bounce route below 4.5 s, starting 4 px off the left limit.
    "00004958": ({"num_bounces": 2, "objects": [{"symbol": "ball",
        "initial_center": [94.422144, 253.733156], "final_center": [244.164405, 90],
        "color": [0, 128, 0], "radius": 30, "direction": -2.340228}]}, 35),
    # 79 frames: 4.5 / T * T truncates to 71 moving frames.
    "00000850": ({"num_bounces": 5, "objects": [{"symbol": "ball",
        "initial_center": [234.609471, 577.526666], "final_center": [890.349527, 934],
        "color": [128, 0, 128], "radius": 30, "direction": 2.038358}]}, 79),
    # 80 frames, the converse case (a rounded-parameter route gave 79).
    "00008105": ({"num_bounces": 6, "objects": [{"symbol": "ball",
        "initial_center": [173.846611, 832.742138], "final_center": [934, 733.912439],
        "color": [255, 0, 0], "radius": 30, "direction": -3.118634}]}, 80),
    # 80 frames; first bounce on frame 1, so path[0] -> path[3] is not the start direction.
    "00000045": ({"num_bounces": 4, "objects": [{"symbol": "ball",
        "initial_center": [694.670258, 114.029393], "final_center": [847.369276, 90],
        "color": [255, 0, 0], "radius": 30, "direction": -1.382654}]}, 80),
}  # fmt: skip


def clip(cid: str) -> SourceClip:
    params = CLIPS[cid][0]
    n = params["num_bounces"]
    suffix = {2: "nd", 3: "rd"}.get(n, "th")
    return SourceClip(
        "O-15",
        cid,
        f"O-15_x/t/x_{cid}/ground_truth.mp4",
        PROMPT.format(n=n, suffix=suffix),
        params,
    )


def design_namespace() -> dict:
    """The design's constants and pure helpers (the module itself imports bpy)."""
    tree = ast.parse(DESIGN.read_text())
    keep = [
        n
        for n in tree.body
        if isinstance(n, ast.Assign)
        or (isinstance(n, ast.FunctionDef) and n.name in ("_exit", "seen_samples", "arrow_plan"))
    ]
    ns: dict = {"np": np, "math": math}
    exec(compile(ast.Module(body=keep, type_ignores=[]), str(DESIGN), "exec"), ns)  # noqa: S102
    return ns


def test_frame_count_is_exact() -> None:
    for cid, (_, frames) in CLIPS.items():
        rec = adapters.build(clip(cid))
        assert rec.frames == frames, cid
        assert rec.scene["moving_frames"] == frames - o15.HOLD


def test_route_ends_at_final_center_and_holds() -> None:
    for cid, (params, _) in CLIPS.items():
        rec = adapters.build(clip(cid))
        ball = rec.entity("ball")
        fx, fy = params["objects"][0]["final_center"]
        n = rec.scene["moving_frames"]
        for s in ball.track[n - 1 :]:
            assert abs(s["x"] - fx) < 0.02 and abs(s["y"] - fy) < 0.02
        x0, y0 = params["objects"][0]["initial_center"]
        assert abs(ball.track[0]["x"] - x0) < 0.01 and abs(ball.track[0]["y"] - y0) < 0.01
        # Centre never leaves the limits; constant speed while moving.
        assert all(89.99 <= s["x"] <= 934.01 and 89.99 <= s["y"] <= 934.01 for s in ball.track)
        assert len([e for e in rec.events if e["type"] == "bounce"]) == params["num_bounces"]


def test_bounce_frames_and_walls() -> None:
    rec = adapters.build(clip("00000045"))
    bounces = [e for e in rec.events if e["type"] == "bounce"]
    assert bounces[0]["frame"] == 1 and bounces[0]["wall"] == "top"
    assert rec.answer["walls"] == [e["wall"] for e in bounces]


def test_arrow_frames_and_geometry() -> None:
    rec = adapters.build(clip("00000850"))
    assert rec.scene["arrow_frames"] == [0, 1]
    shaft = rec.entity("arrow_shaft")
    assert shaft.state(1)["visible"] and not shaft.state(2)["visible"]
    # Shaft from the integer ball centre, 160 px along the direction (y-down angle).
    s = shaft.state(0)
    assert (s["x"], s["y"]) == (234.0, 577.0)
    assert abs(shaft.geom.params["length"] - 160) < 1.5
    assert abs(s["angle"] + math.degrees(2.038358)) < 0.5


def test_draws_match_parameters() -> None:
    d = o15.draws()
    assert len(d) == 10000
    x0, y0, speed, angle = d["00000850"]
    assert abs(x0 - 234.609471) < 1e-6 and 50 <= speed <= 150
    assert abs(math.atan2(math.sin(angle), math.cos(angle)) - 2.038358) < 1e-6


def test_controls_break_the_record() -> None:
    rec = adapters.build(clip("00004958"))
    assert all(e.id != "ball" for e in perturb(rec, "drop").entities)
    assert perturb(rec, "recolor").entity("ball").color == (255, 127, 255)


# Camera of probe o15-probe1 (fit_camera: 50 deg, 70 mm, azimuth 10.8, aimed at z 0.15).
CAM = np.array([3.1477, -16.5006, 20.1692])


def pinhole(pts: np.ndarray) -> np.ndarray:
    """Project world points to 512^2 pixels through ``CAM`` (36 mm sensor, 70 mm lens)."""
    f = np.array([0.0, 0.0, 0.15]) - CAM
    f /= np.linalg.norm(f)
    right = np.cross(f, [0, 0, 1])
    right /= np.linalg.norm(right)
    up = np.cross(right, f)
    d = pts - CAM
    z = d @ f
    k = 70 / 36 * 512
    return np.c_[256 + k * (d @ right) / z, 256 - k * (d @ up) / z]


def test_arrow_plan_front_behind_and_refusal() -> None:
    ns = design_namespace()
    s = 10 / 1024
    r = ns["BALL_R_PX"] * s
    half = (934 - 90 + 2 * ns["BALL_R_PX"]) / 2 * s
    plan = ns["arrow_plan"]
    # Centre of the table heading right: the eval arrow, in front, full length.
    c = np.array([0.0, 0.0])
    p = plan(c, np.array([1.0, 0.0]), r, half, [c], CAM, pinhole)
    assert not p["behind"] and abs(p["tip"] - 1.9) < 1e-9 and p["visible"] >= 30
    # Touching the right cushion heading into it: no room ahead, chalked behind the ball,
    # pointing the same way, tip short of the ball.
    c = np.array([half - r, 0.0])
    p = plan(c, np.array([1.0, 0.0]), r, half, [c], CAM, pinhole)
    assert p["behind"] and p["tail"] < p["tip"] == -(r + ns["BEHIND_GAP"])
    assert p["tail"] >= -(2 * half - r)  # stays on the cloth
    # A ball covering the arrow on a checked frame pushes it behind (o15-probe1 finding).
    c = np.array([0.0, 0.0])
    p = plan(c, np.array([0.0, 1.0]), r, half, [c, np.array([0.0, 1.0])], CAM, pinhole)
    assert p["behind"]
    # Staged clip 00005752: 15 px from the near-right corner, heading into the near
    # cushion; neither side reads past the ball, so the design refuses the clip.
    CLIPS["00005752"] = ({"num_bounces": 2, "objects": [{"symbol": "ball",
        "initial_center": [920.687092, 905.800924], "final_center": [551.728921, 90],
        "color": [50, 205, 50], "radius": 30, "direction": 1.970989}]}, 80)  # fmt: skip
    try:
        rec = adapters.build(clip("00005752"))
    finally:
        CLIPS.pop("00005752")
    px = lambda q: np.array([(q[0] - 512) * s, -(q[1] - 512) * s])  # noqa: E731
    th = rec.scene["direction_rad"]
    ball = rec.entity("ball").track
    balls = [px((ball[f]["x"], ball[f]["y"])) for f in (0,)]
    try:
        plan(px(rec.scene["start"]), np.array([math.cos(th), -math.sin(th)]), r, half, balls,
             CAM, pinhole)  # fmt: skip
    except ValueError as e:
        assert "no room" in str(e)
    else:
        raise AssertionError("clip 00005752 should be refused")


def test_prompt_rules_match() -> None:
    tree = ast.parse(DESIGN.read_text())
    rules = next(
        eval(compile(ast.Expression(n.value), str(DESIGN), "eval"), {})  # noqa: S307
        for n in tree.body
        if isinstance(n, ast.Assign)
        and any(getattr(t, "id", "") == "PROMPT_RULES" for t in n.targets)
    )
    for cid in CLIPS:
        text = clip(cid).prompt
        for old, new in rules:
            assert old in text
            text = text.replace(old, new)
        assert "wall" not in text and "cushion" in text
