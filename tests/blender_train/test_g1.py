"""G-1 adapter and design invariants (holonomic robot parks in a dashed tape bay)."""

from __future__ import annotations

import math

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g1
from think_gen.blender_train.blender.designs import g1 as design
from think_gen.blender_train.params import SourceClip

V8 = (
    "The scene contains an object and a dashed target position (indicated by a dashed outline "
    "of the same shape). Keep the dashed target position unchanged. Move the object to the "
    "dashed target position along the shortest path, ensuring it completely overlaps with the "
    "target."
)
# Staged clip 00000000 (64 frames).
STAGED = {
    "start_pos": [288, 877],
    "end_pos": [835, 629],
    "ball_color": "#4a44c0",
    "shape": "triangle",
}
SHAPES = ("circle", "square", "triangle", "diamond")


def clip(params: dict, cid: str = "00000000") -> SourceClip:
    return SourceClip("G-1", cid, f"G-1_x/t/x_{cid}/ground_truth.mp4", V8, params)


def phrase_map(text: str, rules: list[tuple[str, str]]) -> str:
    """Same contract as ``blender.common.phrase_map`` (every rule must match)."""
    for old, new in rules:
        assert old in text, old
        text = text.replace(old, new)
    return text


def test_staged_record() -> None:
    rec = adapters.build(clip(STAGED))
    assert rec.frames == 64 and rec.fps == 16.0
    obj, tgt = rec.entity("object"), rec.entity("target")
    assert obj.color == (0x4A, 0x44, 0xC0) and tgt.color == (0, 0, 0)
    assert (obj.state(0)["x"], obj.state(0)["y"]) == (288, 877)
    assert (obj.state(63)["x"], obj.state(63)["y"]) == (835, 629)
    assert rec.events == [{"frame": 15, "type": "move_start"}, {"frame": 47, "type": "arrive"}]
    assert [e.id for e in rec.entities] == ["target", "object"]  # outline drawn first
    assert rec.flags == []


def test_constant_speed_timing() -> None:
    # Measured: hold 0-15, p(f) = (f - 15) / 32, arrive on 47, hold to 63 (12 tracked clips).
    rec = adapters.build(clip(STAGED))
    obj = rec.entity("object")
    for f, u in ((0, 0), (15, 0), (16, 1 / 32), (31, 0.5), (47, 1), (63, 1)):
        assert obj.state(f)["x"] == pytest.approx(288 + (835 - 288) * u, abs=0.01)
        assert obj.state(f)["y"] == pytest.approx(877 + (629 - 877) * u, abs=0.01)


@pytest.mark.parametrize("shape", SHAPES)
def test_footprints(shape: str) -> None:
    g = g1.shape_geom(shape)
    if shape == "circle":
        assert g.params == {"r": 70.0}
        return
    pts = g.params["points"]
    ys = [p[1] for p in pts]
    assert min(ys) == pytest.approx(-70.0 if shape == "square" else -84.0)
    if shape == "triangle":  # equilateral, centroid at the origin
        assert sum(p[0] for p in pts) == pytest.approx(0, abs=1e-6)
        assert sum(p[1] for p in pts) == pytest.approx(0, abs=1e-6)
        sides = {round(math.dist(pts[k], pts[(k + 1) % 3]), 2) for k in range(3)}
        assert len(sides) == 1


def test_dash_pattern() -> None:
    # Square: 140 px edges dashed every 10 px from each vertex -> 14 dashes per edge.
    assert len(g1.dash_segments("square")) == 56
    assert g1.dash_segments("square")[0] == [[-70.0, -70.0], [-65.0, -70.0]]
    # Circle: 43 arcs of 3 chords.
    assert len(g1.dash_segments("circle")) == 43 * 3


def test_off_canvas_flag() -> None:
    rec = adapters.build(clip({**STAGED, "start_pos": [80, 500], "shape": "diamond"}))
    assert rec.flags == ["partly_off_canvas"]


def test_design_constants_match_adapter() -> None:
    assert (design.CIRCLE_R, design.SQUARE_H, design.CORNER_R) == (
        g1.CIRCLE_R,
        g1.SQUARE_H,
        g1.CORNER_R,
    )
    for shape in ("square", "triangle", "diamond"):
        world = design.footprint(shape)
        canvas = [(x * design.S, -y * design.S) for x, y in g1.footprint(shape)]
        assert sorted(v for p in world for v in p) == pytest.approx(
            sorted(v for p in canvas for v in p), abs=1e-4
        )


def _seg_dist(p: tuple, a: tuple, b: tuple) -> float:
    ax, ay = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / (ax * ax + ay * ay)))
    return math.hypot(p[0] - a[0] - t * ax, p[1] - a[1] - t * ay)


@pytest.mark.parametrize("shape", SHAPES)
def test_tape_bay(shape: str) -> None:
    dashes = design.tape_dashes(shape)
    front = design.tape_front_point(shape)
    # The bay anchor (front point) lies on a tape piece's centre line.
    assert min(_seg_dist(front, a, b) for a, b in dashes) < 1e-6
    # Every tape piece clears the chassis outline by more than half the tape width.
    if shape == "circle":
        gap = min(math.hypot(*p) for a, b in dashes for p in (a, b)) - design.CIRCLE_R * design.S
        assert gap > design.TAPE_W / 2
    else:
        poly = design.footprint(shape)
        edges = list(zip(poly, poly[1:] + poly[:1]))
        for a, b in dashes:
            for p in (a, b, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)):
                assert min(_seg_dist(p, *e) for e in edges) > design.TAPE_W / 2
    # Corners of a polygon bay are taped (a piece starts at every corner).
    if shape != "circle":
        corners = design.offset_polygon(design.footprint(shape), design.TAPE_OFFSET)
        starts = [a for a, _ in dashes]
        for c in corners:
            assert min(math.dist(c, s) for s in starts) < 1e-6


def test_wheels_stay_inside_chassis() -> None:
    # Each wheel's plan rectangle (axle direction +-W/2, rolling direction +-R) lies under
    # the deck, so the chassis outline is the robot's outline from above.
    for shape in SHAPES:
        poly = design.footprint(shape)
        for w in design.wheel_layout(shape):
            (cx, cy), (ax, ay) = w["c"], w["axle"]
            for da in (-design.WHEEL_W / 2, design.WHEEL_W / 2):
                for dt in (-design.WHEEL_R, design.WHEEL_R):
                    p = (cx + ax * da - ay * dt, cy + ay * da + ax * dt)
                    if shape == "circle":
                        assert math.hypot(*p) < design.CIRCLE_R * design.S
                    else:
                        for k in range(len(poly)):
                            (x0, y0), (x1, y1) = poly[k], poly[(k + 1) % len(poly)]
                            assert (x1 - x0) * (p[1] - y0) - (y1 - y0) * (p[0] - x0) > 0


def test_wheel_spin_rolls_without_slip() -> None:
    # An omni wheel with outward axle +x rolls along +y: moving +y turns it by -d/R about +x.
    w = {"c": (1.0, 0.0), "axle": (1.0, 0.0), "kind": "omni"}
    assert design.wheel_spin(w, 0.0, 0.5) == pytest.approx(-0.5 / design.WHEEL_R)
    assert design.wheel_spin(w, 0.5, 0.0) == pytest.approx(0.0)
    fl = next(w for w in design.wheel_layout("square") if w["c"][0] < 0 and w["c"][1] > 0)
    fr = next(w for w in design.wheel_layout("square") if w["c"][0] > 0 and w["c"][1] > 0)
    # Strafing right: front-left and front-right mecanum wheels turn opposite ways in world.
    sl = design.wheel_spin(fl, 0.3, 0.0) * fl["axle"][0]
    sr = design.wheel_spin(fr, 0.3, 0.0) * fr["axle"][0]
    assert sl * sr < 0


def test_prompt_rules_match_v8() -> None:
    out = phrase_map(V8, design.PROMPT_RULES)
    assert "robot" in out and "object" not in out
    assert "completely overlaps with the target" in out
