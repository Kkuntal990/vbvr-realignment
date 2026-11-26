"""O-75 adapter and design invariants (layout, exponential settling, frame formula, panel)."""

from __future__ import annotations

import ast
import math
import re
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o75
from think_gen.blender_train.params import SourceClip

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/o75.py"
V8 = (
    "A system of 5 communicating vessels with equal-diameter vertical tubes is filled with syrup "
    "(syrup-like (very high viscosity)), which appears maroon in color. The liquid levels in the "
    "tubes are as shown in the initial frame. Liquid can flow through the connecting channels at "
    "the bottom. Viscous damping coefficient is k=0.93. Simulate this settling process from the "
    "initial unbalanced state to the final stable equilibrium."
)
LEVELS = [(140.0, 14, 301.712766), (455.0, 45, 302.271277), (490.0, 49, 302.333333),
          (20.0, 2, 301.5), (405.0, 40, 302.182624)]  # fmt: skip
# Staged clip 00000309 (five tubes, 113 frames).
P309 = {
    "num_tubes": 5, "liquid_type": "syrup", "liquid_color": "maroon",
    "viscosity_description": "syrup-like (very high viscosity)", "decay_constant": 0.93,
    "gravity": 9.8, "gravity_body": "Earth", "total_time": 6.811886,
    "equilibrium_level": 302.0, "equilibrium_level_cm": 30,
    "tubes": [{"symbol": f"tube_{i}", "index": i, "initial_level": a, "initial_level_cm": b,
               "final_level": c, "final_level_cm": 30} for i, (a, b, c) in enumerate(LEVELS)],
}  # fmt: skip


def clip(params: dict, prompt: str = V8, cid: str = "00000309") -> SourceClip:
    return SourceClip("O-75", cid, f"O-75_x/t/x_{cid}/ground_truth.mp4", prompt, params)


def design_constant(name: str):
    for node in ast.parse(DESIGN.read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise KeyError(name)


def test_layout_and_offcanvas_tube() -> None:
    assert o75.centres(3) == [268.5, 502.5, 736.5]
    assert o75.centres(4)[0] == 151.5 and o75.centres(2) == [385.5, 619.5]
    assert o75.centres(5)[0] < 0 < o75.centres(5)[1] == 177.5
    rec = adapters.build(clip(P309))
    assert rec.flags == ["tube0_off_canvas"]
    # The first task entity (target of the drop / recolor controls) is on the canvas.
    first = next(e for e in rec.entities if e.role == "task")
    assert first.state(0)["x"] > 0
    tasks = [e for e in rec.entities if e.role == "task"]
    assert sorted(e.id for e in tasks) == sorted(
        [f"liquid_{i}" for i in range(5)] + [f"liquid_{i}_body" for i in range(5)]
    )
    # Surface band + body: the body is part of its band, so the drop control removes both.
    body = rec.entity("liquid_1_body")
    assert body.attrs["part_of"] == "liquid_1"
    band0 = [y for _, y in rec.entity("liquid_1").state(0)["points"]]
    assert (min(band0), max(band0)) == (-455.0, -455.0 + o75.SURFACE_BAND)
    # Tube 3 starts at 2 cm: its body does not exist until the surface rises past the band.
    assert rec.entity("liquid_3_body").state(0)["visible"] is False


def test_frame_formula_and_settling() -> None:
    rec = adapters.build(clip(P309))
    assert rec.frames == 5 + int(16 * 6.811886) == 113
    assert o75.frames_of(2.0) == 53  # at least 48 settling frames
    col = rec.entity("liquid_3")
    assert [col.state(f)["level"] for f in range(6)] == [20.0] * 6
    t = 7 / 16
    assert math.isclose(col.state(12)["level"], 302 - 282 * math.exp(-0.93 * t), abs_tol=1e-3)
    # The parameters' final_level is the curve at total_time.
    assert math.isclose(o75.level(20.0, 302.0, 0.93, 5) - 20.0, 0.0)
    assert math.isclose(302 - 282 * math.exp(-0.93 * 6.811886), 301.5, abs_tol=1e-3)
    # Surface row = 880 - level.
    pts = col.state(0)["points"]
    assert min(y for _, y in pts) == -20.0 and col.state(0)["y"] == 880.0


def test_panel_matches_prompt_numbers() -> None:
    rec = adapters.build(clip(P309))
    assert rec.scene["panel"] == [
        "System: 5-Tube Vessels",
        "Liquid: Maroon (syrup)",
        "Levels: [14, 45, 49, 2, 40] cm",
        "Viscosity (k): 0.93",
        "Gravity: 9.8 m/s² (Earth)",
    ]
    k = re.search(r"k=([0-9.]+)\.?\s", V8).group(1).rstrip(".")
    assert rec.scene["k_text"] == k == "0.93"


def test_design_prompt_rules_match_v8() -> None:
    for old, _new in design_constant("PROMPT_RULES"):
        assert old in V8
    assert set(design_constant("DYE")) == set(o75.LIQUID)
