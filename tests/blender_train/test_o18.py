"""O-18 glass refraction: adapter geometry and timing, design input, prompt rules."""

from __future__ import annotations

import ast
import math
import re
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o18
from think_gen.blender_train.params import SourceClip

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/o18.py"
PROMPT = (
    "A light ray enters glass from air. The glass refractive index is 1.54, and the incident "
    "angle is 69.5 degrees. Predict how the light ray refracts as it enters the glass. Draw the "
    "refracted ray from the point where the incident ray hits the glass surface, extending to "
    "the image edge. Show the complete refracted ray path inside the glass."
)
# Staged clip 00000057.
PARAMS = {
    "n_glass": 1.542642, "n_air": 1.0,
    "theta_incident_degrees": 69.504928, "theta_refracted_degrees": 37.387794,
    "objects": [
        {"symbol": "ray", "start": [50, 339.310571], "end": [512, 512], "type": "incident",
         "angle_degrees": 69.504928},
        {"symbol": "ray", "start": [512, 512], "end": [865.069738, 974], "type": "refracted",
         "angle_degrees": 37.387794},
    ],
}  # fmt: skip


def clip(params: dict = PARAMS, prompt: str = PROMPT) -> SourceClip:
    return SourceClip("O-18", "00000057", "O-18_x/t/x_00000057/ground_truth.mp4", prompt, params)


def _params(theta: float, n: float) -> dict:
    """Synthetic parameters built the way the generator builds them."""
    t = math.radians(theta)
    r = math.asin(math.sin(t) / n)
    sx, sy = 512 - 462 * math.tan(t), 50.0
    if sx < 50:
        sx, sy = 50.0, 512 - 462 / math.tan(t)
    ex, ey = 512 + 462 * math.tan(r), 974.0
    if ex > 974:
        ex, ey = 974.0, 512 + 462 / math.tan(r)
    return {
        "n_glass": n, "n_air": 1.0, "theta_incident_degrees": theta,
        "theta_refracted_degrees": math.degrees(r),
        "objects": [
            {"symbol": "ray", "start": [sx, sy], "end": [512, 512], "type": "incident"},
            {"symbol": "ray", "start": [512, 512], "end": [ex, ey], "type": "refracted"},
        ],
    }  # fmt: skip


def design_rules() -> list[tuple[str, str]]:
    tree = ast.parse(DESIGN.read_text())
    return next(
        eval(compile(ast.Expression(n.value), str(DESIGN), "eval"), {})  # noqa: S307
        for n in tree.body
        if isinstance(n, ast.Assign)
        and any(getattr(t, "id", "") == "PROMPT_RULES" for t in n.targets)
    )


def test_timing_from_generator() -> None:
    assert o18.FRAMES == 70 and o18.LABEL_END == 26
    assert o18.grow(15) == 0.0 and abs(o18.grow(16) - 1 / 39) < 1e-12 and o18.grow(54) == 1.0
    rec = adapters.build(clip())
    ref = rec.entity("refracted_ray")
    assert not ref.state(15)["visible"] and ref.state(16)["visible"]
    tip = rec.entity("refracted_head_l").state(69)
    assert (tip["x"], tip["y"]) == (865.07, 974.0)
    assert [e["frame"] for e in rec.events] == [15, 34, 54]


def test_snell_in_the_record() -> None:
    rec = adapters.build(clip())
    a_ref = rec.entity("refracted_ray").state(69)["angle"]
    theta_r = 90 + a_ref  # angle from the downward normal
    assert abs(theta_r - PARAMS["theta_refracted_degrees"]) < 1e-3
    assert abs(math.sin(math.radians(PARAMS["theta_incident_degrees"]))
               - PARAMS["n_glass"] * math.sin(math.radians(theta_r))) < 2e-5  # fmt: skip


def test_label_text_and_box() -> None:
    rec = adapters.build(clip())
    assert rec.scene["angle_label"] == "θ = 70°"
    assert rec.scene["label_frames"] == [0, 26]
    assert rec.scene["g1_ignore"] == [o18.LABEL_BOX] and rec.scene["g1_open_px"] == 2


def test_flat_wings_and_bleeding_normal_are_explain_only() -> None:
    # theta 69.5: the incident left wing lies along the surface band (189.5 deg).
    rec = adapters.build(clip())
    assert rec.entity("incident_head_l").attrs.get("g1_explain_only")
    assert not rec.entity("incident_head_r").attrs.get("g1_explain_only")
    assert not rec.entity("normal").attrs.get("g1_explain_only")
    # A near-normal refracted ray runs over the 1 px normal.
    rec = adapters.build(clip(_params(8.0, 1.6)))
    assert rec.entity("normal").attrs.get("g1_explain_only")
    # End on the right margin (x = 974) for a steep refraction.
    rec = adapters.build(clip(_params(79.0, 1.31)))
    assert rec.answer["refracted_end"][0] == 974.0


def test_prompt_rules_and_note_value() -> None:
    text = PROMPT
    for old, new in design_rules():
        assert old in text
        text = text.replace(old, new)
    assert "image edge" not in text and "worksheet" in text
    assert 'r"refractive index is ([0-9]+\\.[0-9]+)"' in DESIGN.read_text()
    m = re.search(r"refractive index is ([0-9]+\.[0-9]+)", PROMPT)
    assert m and m.group(1) == "1.54"
    assert math.isclose(float(m.group(1)), PARAMS["n_glass"], abs_tol=0.005)
