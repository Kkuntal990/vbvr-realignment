"""O-29 ball-cluster absorption: layout, labels, merge timing, record states, natural staging."""

from __future__ import annotations

import ast
import copy
import math
from pathlib import Path

import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o29
from think_gen.blender_train.params import SourceClip

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/o29.py"
PROMPT = (
    "In the scene, there are 3 ball clusters with different numbers of balls, and a global "
    "TOTAL label. Control the red cluster A to absorb other clusters. You can only absorb "
    "clusters that are smaller than the red cluster. Find the correct sequence to absorb all "
    "clusters step by step until all balls become red."
)


def cluster(i: int, size: int, centre: list[float], colour: str, rgb: list[int]) -> dict:
    return {"symbol": "cluster", "cluster_id": i, "cluster_id_letter": "ABCD"[i],
            "color": colour, "color_rgb": rgb, "initial_size": size, "initial_center": centre,
            "ball_radius": 26}  # fmt: skip


# Staged clip 00000070 (76 frames): A (7) absorbs B (2), then C (6); A passes C on leg 0.
PARAMS = {
    "total_count": 15,
    "red_cluster_idx": 0,
    "merge_sequence": [
        {"from": 0, "to": 1, "from_size": 7, "to_size": 2},
        {"from": 0, "to": 2, "from_size": 9, "to_size": 6},
    ],
    "objects": [
        cluster(0, 7, [879.81, 162.63], "red", [255, 50, 50]),
        cluster(1, 2, [386.7, 737.85], "mint", [152, 251, 152]),
        cluster(2, 6, [612.3, 392.39], "indigo", [75, 0, 130]),
    ],
}


def clip(params: dict = PARAMS, cid: str = "99999999") -> SourceClip:
    """A clip id with no tracked merge frames, so the timing rule is used."""
    return SourceClip("O-29", cid, f"O-29_x/t/x_{cid}/ground_truth.mp4", PROMPT, params)


def design_constant(name: str):
    tree = ast.parse(DESIGN.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return eval(compile(ast.Expression(node.value), str(DESIGN), "eval"), {})  # noqa: S307
    raise KeyError(name)


def test_grid_layout() -> None:
    # 6 balls: 2 columns x 3 rows at pitch 2.5 r, centred (staged clip 00000047, r = 27).
    pts = o29.layout(6, 27, 250.2, 362.01)
    assert [round(p[0], 2) for p in pts[:2]] == [216.45, 283.95]
    assert round(pts[0][1], 2) == round(362.01 - 67.5, 2) and round(pts[4][1], 2) == 429.51
    # 5 balls: the short last row is left-aligned and the grid stays centred on 3 rows.
    assert o29.layout(5, 27, 0, 0)[4] == (-33.75, 67.5)
    assert [len({p[0] for p in o29.layout(n, 20, 0, 0)}) for n in (2, 3, 7, 11, 13, 17)] == [
        1, 2, 3, 3, 4, 4,
    ]  # fmt: skip
    assert math.isclose(o29.bound_radius(6, 27), math.hypot(0.5, 1) * 67.5 + 27)


def test_label_switches_side_at_the_canvas_edge() -> None:
    x0, y0, x1, y1 = o29.label_box(6, 27, 250.2, 362.01)
    assert x0 == pytest.approx(250.2 + o29.bound_radius(6, 27) + 2) and x1 - x0 == 113
    assert y0 == pytest.approx(357.51) and y1 - y0 == 43
    x0, _, x1, _ = o29.label_box(5, 27, 877.88, 734.12)
    assert x1 == pytest.approx(877.88 - o29.bound_radius(5, 27) - 2)
    assert o29.label_box(11, 27, 300, 300)[2] - o29.label_box(11, 27, 300, 300)[0] == 150


def test_rule_timing() -> None:
    p = copy.deepcopy(PARAMS)
    assert o29.rule_legs(p) == [39, 21]  # floor(757.7 / 18.75) - 1, floor(412.6 / 18.75) - 1
    assert o29.merges_from_legs([39, 21]) == [44, 71]
    rec = adapters.build(clip())
    assert rec.frames == 76 and rec.answer["merge_frames"] == [44, 71]
    assert rec.flags == ["merge_frames_from_rule"]


def test_tracked_merge_frames_override_the_rule() -> None:
    o29.tracked.cache_clear()
    table = o29.tracked()
    if "00000628" not in table:
        pytest.skip("tracked table not built")
    assert table["00000628"] == [32, 57, 75]  # rule: [36, 64, 85]


def test_record_states() -> None:
    rec = adapters.build(clip())
    a0, b0, c0 = rec.entity("A0"), rec.entity("B0"), rec.entity("C0")
    assert a0.state(4) == a0.state(0) and a0.state(5) != a0.state(0)
    # On the frame before the merge A's centre is at bounding-circle contact (+ gap).
    s43, grid = a0.state(43), o29.layout(7, 26, 0, 0)
    d = math.dist((s43["x"] - grid[0][0], s43["y"] - grid[0][1]), (386.7, 737.85))
    assert d == pytest.approx(o29.bound_radius(7, 26) + o29.bound_radius(2, 26) + 2, abs=0.05)
    # Merge frame: one 9-ball grid at B's centre, B's balls red, B's label gone.
    merged = o29.layout(9, 26, 386.7, 737.85)
    assert (rec.entity("A0").state(44)["x"], rec.entity("A0").state(44)["y"]) == (
        round(merged[0][0], 2), round(merged[0][1], 2),
    )  # fmt: skip
    assert b0.state(43)["color"] == [152, 251, 152] and b0.state(44)["color"] == [255, 50, 50]
    assert rec.entity("label_B").state(44)["visible"] is False
    assert rec.entity("label_A").state(44)["n"] == 9
    assert c0.state(71)["color"] == [255, 50, 50]
    assert rec.entity("label_A").state(75)["n"] == 15


def test_staging_detours_and_never_interpenetrates() -> None:
    rec = adapters.build(clip())
    plan = o29.staging_plan(rec)
    assert plan["detours"] == [0]  # the straight approach to B crosses C
    assert plan["minimum_clearance"] == pytest.approx(o29.CONTACT_EPS, abs=1e-6)
    assert plan["counts"][43] == 7 and plan["counts"][44] == 9 and plan["counts"][-1] == 15
    # B and C never move before they are absorbed.
    b = next(i for i, x in enumerate(plan["balls"]) if x["id"] == "B0")
    assert plan["paths"][b][0] == plan["paths"][b][44]
    # A is in contact with B on the merge frame.
    gap = min(
        math.dist(plan["paths"][i][44], plan["paths"][j][44]) - 2 * plan["radius"]
        for i, x in enumerate(plan["balls"]) if x["group"] == 0
        for j, y in enumerate(plan["balls"]) if y["group"] == 1
    )  # fmt: skip
    assert gap == pytest.approx(o29.CONTACT_EPS, abs=1e-6)


def test_staging_refuses_overlapping_groups() -> None:
    p = copy.deepcopy(PARAMS)
    p["objects"][2]["initial_center"] = [879.81, 200.0]
    with pytest.raises(ValueError, match="overlap"):
        o29.staging_plan(adapters.build(clip(p)))


def test_prompt_rules() -> None:
    rules = design_constant("PROMPT_RULES")
    out = PROMPT
    for old, new in rules:  # ``common.phrase_map`` (imports bpy): every rule must match
        assert old in out
        out = out.replace(old, new)
    assert "cluster" not in out and "label" not in out
    assert out.startswith("In the scene, there are 3 groups of billiard balls")
    assert "until all balls become red." in out
