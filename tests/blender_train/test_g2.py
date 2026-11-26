"""G-2 adapter and design invariants (two SCARA arms swap two tea tins in a row)."""

from __future__ import annotations

import itertools
import math

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import g2
from think_gen.blender_train.blender.designs import g2 as design
from think_gen.blender_train.params import SourceClip

LAYOUT = {
    3: ([296, 511, 726], 71),
    4: ([253, 425, 597, 769], 68),
    5: ([224, 367, 510, 653, 796], 57),
    6: ([204, 327, 450, 573, 696, 819], 49),
}
SHAPES = ("hexagon", "square", "triangle", "cylinder", "circle")
ORD = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th", 5: "5th", 6: "6th"}


def v8(i: int, j: int) -> str:
    return (
        "The scene contains multiple objects arranged in a horizontal line. Keep all other "
        f"objects unchanged. Swap the positions of the {ORD[i + 1]} and {ORD[j + 1]} objects from "
        "the left using shortest paths."
    )


def clip(
    n: int,
    swap: tuple[int, int],
    shapes: list[str] | None = None,
    colors: list[list[int]] | None = None,
) -> SourceClip:
    xs, size = LAYOUT[n]
    shapes = shapes or [SHAPES[k % 5] for k in range(n)]
    colors = (
        colors
        or [
            [52, 152, 219],
            [230, 126, 34],
            [46, 204, 113],
            [155, 89, 182],
            [241, 196, 15],
            [234, 84, 85],
        ][:n]
    )
    objs = [
        {"shape": s, "color": c, "pos": [x, 512], "size": size}
        for s, c, x in zip(shapes, colors, xs)
    ]
    p = {"num_objects": n, "objects": objs, "swap_indices": list(swap)}
    return SourceClip("G-2", "00000005", "G-2_x/t/x_00000005/ground_truth.mp4", v8(*swap), p)


def phrase_map(text: str, rules: list[tuple[str, str]]) -> str:
    for old, new in rules:
        assert old in text, old
        text = text.replace(old, new)
    return text


def test_staged_clip_record() -> None:
    # Staged clip 00000005: hexagon, triangle, hexagon; swap 1st and 3rd.
    rec = adapters.build(clip(3, (0, 2), ["hexagon", "triangle", "hexagon"]))
    assert rec.frames == 30 and rec.fps == 16.0
    a, mid, b = (rec.entity(f"obj_{k}") for k in range(3))
    assert (a.state(0)["x"], a.state(29)["x"]) == (296, 726)
    assert (b.state(0)["x"], b.state(29)["x"]) == (726, 296)
    assert all(s["x"] == 511 for s in mid.track)
    assert rec.answer == {"swap": [0, 2], "final_order": [2, 1, 0]}
    assert rec.flags == []


def test_linear_timing() -> None:
    # Measured: hold 0-5, p(f) = (f - 5) / 19, arrive on 24, hold to 29.
    rec = adapters.build(clip(3, (0, 2)))
    a = rec.entity("obj_0")
    for f, u in ((0, 0), (5, 0), (6, 1 / 19), (15, 10 / 19), (24, 1), (29, 1)):
        assert a.state(f)["x"] == pytest.approx(296 + 430 * u, abs=0.01)


def test_footprints() -> None:
    assert g2.shape_geom("circle", 71).params == {"r": 71.0}
    assert g2.shape_geom("cylinder", 50).params == {"w": 100.0, "h": 79.0}
    tri = g2.shape_geom("triangle", 10).params["points"]
    assert tri == [[0.0, -10.0], [10.0, 10.0], [-10.0, 10.0]]
    hexa = g2.shape_geom("hexagon", 100).params["points"]
    assert max(p[0] for p in hexa) == pytest.approx(88.0)  # flat-top, circumradius 0.88 s


def test_identical_swap_flag() -> None:
    rec = adapters.build(
        clip(
            4,
            (1, 3),
            ["square", "circle", "triangle", "circle"],
            [[1, 2, 3], [9, 9, 9], [4, 5, 6], [9, 9, 9]],
        )
    )
    assert rec.flags == ["swap_identical"]


def test_design_constants_match_adapter() -> None:
    assert design.MOVE_START == g2.MOVE_START
    assert design.MOVE_END == g2.MOVE_START + g2.MOVE_FRAMES
    assert (design.HEX_R, design.CYL_H) == (g2.HEX_R, g2.CYL_H)


@pytest.mark.parametrize("n", sorted(LAYOUT))
def test_every_swap_is_staged_without_collision(n: int) -> None:
    for swap in itertools.permutations(range(n), 2):
        for shapes in (["square"] * n, ["cylinder"] * n, [SHAPES[k % 5] for k in range(n)]):
            rec = adapters.build(clip(n, swap, shapes))
            plan = design.plan(rec)  # raises Refused on any collision
            i, j = swap
            pa, pb = plan["carried"]["A"], plan["carried"]["B"]
            assert {pa, pb} == {f"obj_{i}", f"obj_{j}"}
            for eid, track in plan["tins"].items():
                e = rec.entity(eid)
                # The staged plan replays the record x on every frame and is on the table
                # (z = 0, row line) on the first and last frames.
                for f in range(rec.frames):
                    assert track[f][0] == pytest.approx(design.wx(e.track[f]["x"]))
                assert track[0][1:] == (0.0, 0.0) and track[-1][1:] == (0.0, 0.0)
            # A travels over the row on the row line, lifted above every lid.
            T = plan["T"]
            for f in range(design.MOVE_START, design.MOVE_END - 1):
                assert plan["tins"][pa][f][1] == 0.0
                assert plan["tins"][pa][f][2] >= T + design.LIFT_CLEAR - 1e-9
                assert plan["tins"][pb][f][1] == pytest.approx(plan["lane"])


def test_arms_are_home_on_key_frames() -> None:
    rec = adapters.build(clip(6, (0, 5)))
    plan = design.plan(rec)
    for name, home in (("A", design.HOME_A), ("B", design.HOME_B)):
        for f in (0, rec.frames - 1):
            cup = plan["arms"][name][f]["cup"]
            assert (round(cup[0], 6), round(cup[1], 6)) == home
            # Home is behind the row, clear of every tin footprint.
            assert cup[1] - 0.13 > max(design.half_depth(s, 71) for s in SHAPES)


def test_home_does_not_depend_on_the_answer() -> None:
    a = design.plan(adapters.build(clip(5, (0, 1))))
    b = design.plan(adapters.build(clip(5, (2, 4))))
    for name in ("A", "B"):
        assert a["arms"][name][0]["cup"][:2] == b["arms"][name][0]["cup"][:2]


def test_prompt_rules_match_every_v8_prompt() -> None:
    for n in LAYOUT:
        for i, j in itertools.permutations(range(n), 2):
            out = phrase_map(v8(i, j), design.PROMPT_RULES)
            assert "object" not in out and "tins from the left" in out
            assert f"{ORD[i + 1]} and {ORD[j + 1]}" in out


def test_ik_reaches_and_round_trips() -> None:
    for p in ((1.85, 0.0), (-1.85, 0.0), (0.0, 0.9), design.HOME_A, design.HOME_B):
        for name, base, elbow in (
            ("A", design.BASE_A, design.ELBOW_A),
            ("B", design.BASE_B, design.ELBOW_B),
        ):
            t1, t2 = design.ik(base, p, elbow, design.LINKS[name])
            _, tool = design.joints(base, t1, t2, design.LINKS[name])
            assert math.dist(tool, p) < 1e-6


def test_camera_window_holds_every_row() -> None:
    for n, (xs, size) in LAYOUT.items():
        half = max(design.bound_r(s, size) for s in SHAPES)
        assert (
            max(abs(design.wx(x)) for x in xs) + design.half_depth("square", size) <= design.ROW_X
        )
        assert half > 0
