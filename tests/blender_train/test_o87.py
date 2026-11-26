"""O-87 adapter and design invariants (drop timing, staged fall, front model, simulation)."""

from __future__ import annotations

import math

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o87
from think_gen.blender_train.blender.designs import o87 as design
from think_gen.blender_train.gate_g1 import perturb
from think_gen.blender_train.params import SourceClip


def phrase_map(text: str, rules: list) -> str:
    """``blender.common.phrase_map`` (that module imports bpy): every rule must match."""
    for old, new in rules:
        assert old in text, old
        text = text.replace(old, new)
    return text


V8 = (
    "An ink droplet falls from above the center of a glass beaker filled with water. Simulate "
    "the ink's motion and final state in the water."
)
# Staged clip 00000037 (flask-shaped, entry on frame 34).
P37 = {
    "ink_color_rgb": [255, 99, 71], "ink_color_name": "colored", "ink_to_water_ratio": 0.003968,
    "final_concentration": 0.8, "diffusion_coefficient": 1.79611, "temperature_factor": 1.06708,
    "video_duration_seconds": 8.0, "total_frames": 128, "fps": 16,
    "objects": {
        "beaker": {"symbol": "beaker", "type": "container", "shape": "cone_up",
                   "shape_name": "flask-shaped",
                   "bounds": {"left": 282, "right": 742, "top": 256, "bottom": 931},
                   "width": 460, "height": 675, "water_surface_y": 539, "water_fill_ratio": 0.63,
                   "water_volume_ml": 126.0},
        "droplet": {"symbol": "droplet", "type": "ink_droplet", "color": [255, 99, 71],
                    "color_name": "colored", "initial_position": [507.975, 176.0],
                    "position_ratio": -0.025, "volume_ml": 0.5},
    },
}  # fmt: skip


def clip() -> SourceClip:
    return SourceClip("O-87", "00000037", "O-87_x/t/x_00000037/ground_truth.mp4", V8, P37)


def test_source_drop_and_entry_frame() -> None:
    assert o87.entry_frame(539.0) == 34  # measured
    assert o87.entry_frame(566.0) == 35
    assert o87.entry_frame(356.0) == 23  # 0.3 f^2 + 0.9 f reaches h - 1.5 on frame 23
    assert math.isclose(o87.source_drop_y(10), 176 + 9 + 30)


def test_staged_drop_reaches_surface_on_entry() -> None:
    rec = adapters.build(clip())
    entry = rec.scene["entry_frame"]
    drop = rec.entity("drop")
    assert drop.state(0)["y"] == 176.0 and drop.state(entry - 2)["y"] <= 539.0
    assert drop.state(entry)["visible"] is False and drop.state(entry - 1)["visible"] is True
    detach, ys = o87.staged_drop(539.0, entry)
    assert all(y == 176.0 for y in ys[: detach + 1])
    # the free fall from release to the surface takes sqrt(2 h / g) at the natural scale
    t = math.sqrt(2 * (539 - 176) * o87.MM_PER_PX / o87.G_MM_S2) * o87.FPS
    release = entry - t
    assert detach == math.floor(release)
    # extrapolated to the entry frame, the free fall lands exactly on the surface
    y_entry = 176 + 0.5 * o87.G_MM_S2 / o87.MM_PER_PX * ((entry - release) / o87.FPS) ** 2
    assert math.isclose(y_entry, 539.0, abs_tol=1e-6)
    assert math.isclose(rec.entity("drop").geom.params["r"] * 2 * o87.MM_PER_PX, o87.DROP_MM)


def test_front_model_and_region() -> None:
    rec = adapters.build(clip())
    entry = rec.scene["entry_frame"]
    assert o87.front_radius(entry, entry) == o87.FRONT_R0
    assert math.isclose(o87.front_radius(entry + 10, entry), 14.4 + 48.2)
    v = o87.Vessel(P37)
    assert v.inner(800) < v.outer(800)
    pts = o87.region_polygon(v, 507.975, 100.0)
    assert all(539.0 <= y <= 931.0 for _, y in pts)
    assert 0 < o87.region_fraction(v, 507.975, 100.0) < o87.region_fraction(v, 507.975, 300.0) <= 1
    assert rec.answer["dyed_color"] == list(o87.dye_color((255, 99, 71)))


def test_g1_record_controls_target_the_dye() -> None:
    rec = o87.g1_record(clip())
    tasks = [e for e in rec.entities if e.role == "task"]
    assert tasks[0].id == "dye_core"
    parts = {e.id for e in rec.entities if e.attrs.get("part_of") == "dye_core"}
    assert parts == {"dye_rim", "dye_front", "dye_front_blend1", "dye_front_blend2"}
    dropped = perturb(rec, "drop")
    assert not parts & {e.id for e in dropped.entities}
    # the band grows with the front and is capped; tolerances tighten for a pale dye
    assert o87.g1_out(50.0) < o87.g1_out(300.0) <= o87.G1_OUT
    assert rec.scene["g1_explain_tol"] == rec.scene["g1_near_tol"] == rec.scene["g1_agree_tol"]
    pale = dict(P37, ink_color_rgb=[255, 218, 185])
    pale_rec = o87.g1_record(SourceClip("O-87", "00000037", clip().video, V8, pale))
    assert pale_rec.scene["g1_explain_tol"] < 12
    # only the free arc gets a band: an arc clipped by the floor has fewer segments
    v = o87.Vessel(P37)
    assert len(o87.arc_segments(v, 507.975, 600.0)) < len(o87.arc_segments(v, 507.975, 100.0))


def test_simulation_is_normalised_and_checked() -> None:
    rec = adapters.build(clip())
    old = design.N_PART
    design.N_PART = 6000
    try:
        sim = design.simulate(rec, 37)
    finally:
        design.N_PART = old
    last = sim["density"][rec.frames - 1]
    assert math.isclose(float(last[sim["inside"]].mean()), 1.0, rel_tol=1e-3)
    assert float(last[~sim["inside"]].max()) == 0.0
    chk = design.outcome_check(rec, sim)
    assert set(chk) == {rec.scene["entry_frame"] + 16, rec.scene["entry_frame"] + 48, 127}


def test_absorption_and_prompt() -> None:
    col, dens = design.absorption((0.85, 0.38, 0.33), 4.0)
    for c, t in zip(col, (0.85, 0.38, 0.33)):
        assert math.isclose(math.exp(-dens * (1 - c) * 4.0), t, rel_tol=1e-6)
    text = phrase_map(
        V8,
        [
            ("An ink droplet falls from above", "An ink droplet falls from a burette tip above"),
            ("a glass beaker filled with water", "a glass vessel filled with water"),
        ],
    )
    assert text.startswith(
        "An ink droplet falls from a burette tip above the center of a glass "
        "vessel filled with water."
    )
