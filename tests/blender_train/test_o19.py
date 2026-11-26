"""O-19 mirror reflection: adapter geometry and timing, design input, prompt rules."""

from __future__ import annotations

import ast
import math
import re
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o19
from think_gen.blender_train.params import SourceClip

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/o19.py"
PROMPT = (
    "Given the mirror reflectivity = 0.93, predict the light reflection from the mirror "
    "surface. The reflected ray must extend all the way to the edge of the image."
)
# Staged clip 00000062 (theta 59.6 deg, start off-canvas).
PARAMS = {
    "reflectivity": 0.934717,
    "theta_incident_degrees": 59.640039,
    "theta_reflected_degrees": 59.640039,
    "objects": [
        {"symbol": "ray", "start": [-276.722219, 50], "end": [512, 512], "type": "incident",
         "angle_degrees": 59.640039},
        {"symbol": "ray", "start": [512, 512], "end": [1024, 212.092131], "type": "reflected",
         "angle_degrees": 59.640039},
    ],
}  # fmt: skip


def clip(params: dict = PARAMS, prompt: str = PROMPT) -> SourceClip:
    return SourceClip("O-19", "00000062", "O-19_x/t/x_00000062/ground_truth.mp4", prompt, params)


def design_constant(name: str):
    tree = ast.parse(DESIGN.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return eval(compile(ast.Expression(node.value), str(DESIGN), "eval"), {})  # noqa: S307
    raise KeyError(name)


def test_growth_timing() -> None:
    assert o19.grow(5) == 0.0 and o19.grow(29) == 1.0
    assert abs(o19.grow(6) - 1 / 24) < 1e-12 and abs(o19.grow(17) - 0.5) < 1e-12
    rec = adapters.build(clip())
    ref = rec.entity("reflected_ray")
    assert rec.frames == 35
    assert not ref.state(5)["visible"] and ref.state(6)["visible"]
    tip = rec.entity("reflected_head_l").state(34)
    assert (tip["x"], tip["y"]) == (1024.0, 212.09)


def test_visible_start_clips_to_canvas_and_keeps_the_line() -> None:
    sx, sy = o19.visible_start((-276.722219, 50.0))
    assert sx == 0.0
    # Still on the source line through the hit.
    slope = (512 - 50) / (512 + 276.722219)
    assert abs((sy - 50) - slope * 276.722219) < 1e-6
    assert o19.visible_start((300.0, 50.0)) == (300.0, 50.0)


def test_reflection_is_specular_in_the_record() -> None:
    rec = adapters.build(clip())
    a_inc = rec.entity("incident_ray").state(0)["angle"]
    a_ref = rec.entity("reflected_ray").state(34)["angle"]
    # Mirror is horizontal: the reflected direction is the incident one with y flipped.
    assert abs(a_ref + a_inc) < 1e-3
    assert abs((90 - a_ref) - PARAMS["theta_reflected_degrees"]) < 1e-3


def test_label_ignored_and_flagged() -> None:
    rec = adapters.build(clip())
    assert rec.scene["g1_ignore"] == [o19.LABEL_BOX]
    assert set(rec.flags) == {"angle_label_not_rendered", "arrowheads_not_rendered"}


def test_prompt_rules_and_placard_value() -> None:
    text = PROMPT
    for old, new in design_constant("PROMPT_RULES"):
        assert old in text
        text = text.replace(old, new)
    assert " ray" not in text and "laser beam" in text
    # The design's placard regex (compiled in the module, so repeated here verbatim).
    assert 'r"reflectivity = ([0-9]+(?:\\.[0-9]+)?)"' in DESIGN.read_text()
    m = re.search(r"reflectivity = ([0-9]+(?:\.[0-9]+)?)", PROMPT)
    assert m and m.group(1) == "0.93"
    assert math.isclose(float(m.group(1)), PARAMS["reflectivity"], abs_tol=0.005)


def _params(theta: float) -> dict:
    """Synthetic O-19 parameters for incidence ``theta`` (hit at (512, 512), start y = 50)."""
    t = math.radians(theta)
    sx = 512 - 462 * math.tan(t)
    if theta < 45:
        end = [512 + 512 * math.tan(t), 0.0]
    else:
        end = [1024.0, 512 - 512 / math.tan(t)]
    return {
        "reflectivity": 0.5,
        "theta_incident_degrees": theta,
        "theta_reflected_degrees": theta,
        "objects": [
            {"symbol": "ray", "start": [sx, 50], "end": [512, 512], "type": "incident"},
            {"symbol": "ray", "start": [512, 512], "end": end, "type": "reflected"},
        ],
    }


def test_coincident_wings_are_hidden_and_flat_wings_unscored() -> None:
    # theta 15: the incident right wing (60 + theta = 75 deg) lies on the reflected ray
    # (90 - theta = 75 deg) once the ray is longer than the wing.
    rec = adapters.build(clip(_params(15.0)))
    w = rec.entity("incident_head_r")
    assert w.state(0).get("visible", True) and not w.state(34)["visible"]
    # theta 30: that wing is vertical, on the normal: hidden on every frame.
    rec = adapters.build(clip(_params(30.0)))
    assert not any(s.get("visible", True) for s in rec.entity("incident_head_r").track)
    # theta 60: the reflected right wing (a_ref + 150 = 180 deg) is horizontal.
    rec = adapters.build(clip(_params(60.0)))
    assert rec.entity("reflected_head_r").attrs.get("g1_explain_only")
    assert not rec.entity("reflected_head_l").attrs.get("g1_explain_only")
    assert rec.scene["g1_open_px"] == 2


def test_normal_is_the_part_below_the_mirror() -> None:
    rec = adapters.build(clip())
    n = rec.entity("normal")
    s = n.state(0)
    assert s["y"] - n.geom.params["h"] / 2 >= o19.MIRROR_Y + o19.MIRROR_H / 2
