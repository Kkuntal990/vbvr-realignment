"""Contract tests for the four-family VBVR-Natural pilot."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest
from PIL import ImageChops

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "themes"))

import natural_scene_spec as nss  # noqa: E402
import render_natural_pilot_2d as pilot_2d  # noqa: E402


def wrap(generator: str, task_id: str, parameters: dict) -> dict:
    return {
        "task_id": task_id,
        "generator": generator,
        "parameters": parameters,
        "param_hash": "0123456789abcdef",
    }


O15 = wrap(
    "ball_bounces_given_time",
    "ball_bounces_given_time_00000000",
    {
        "num_bounces": 6,
        "objects": [
            {
                "symbol": "ball",
                "initial_center": [111.109077, 322.124745],
                "final_center": [376.336339, 90],
                "color": [0, 128, 0],
                "radius": 30,
                "direction": -1.6558,
            }
        ],
    },
)

O39 = wrap(
    "maze",
    "maze_00000000",
    {
        "grid_size": 3,
        "grid": [[1, 0, 0], [1, 1, 0], [0, 1, 1]],
        "objects": [
            {"symbol": "start", "position": [0, 0]},
            {"symbol": "end", "position": [2, 2]},
            {"symbol": "path", "positions": [[0, 0], [1, 0], [1, 1], [2, 1], [2, 2]]},
        ],
    },
)

O25 = wrap(
    "lego_construction_assembly",
    "lego_construction_assembly_00000000",
    {
        "step": 1,
        "model_type": "base_add",
        "objects": [
            {
                "symbol": "brick",
                "brick_type": "2x2",
                "color": "white",
                "position": [2, 2, 0],
                "center_3d": [3.0, 3.0, 1.5],
                "center_2d": [682, 772],
                "rotation": 0,
                "size": [2, 2, 3],
                "is_new": False,
                "step_index": 0,
            },
            {
                "symbol": "brick",
                "brick_type": "1x2",
                "color": "red",
                "position": [2, 2, 3],
                "center_3d": [2.5, 3.0, 4.5],
                "center_2d": [660, 702],
                "rotation": 90,
                "size": [1, 2, 3],
                "is_new": True,
                "step_index": 1,
            },
        ],
    },
)

O45 = wrap(
    "sequence_completion",
    "sequence_completion_00000000",
    {
        "task_type": "arithmetic",
        "task_type_id": 1,
        "sequence_length": 5,
        "answer_index": 4,
        "task_params": {"start": 2, "step": 2, "length": 5},
        "objects": [
            {
                "symbol": f"element_{index}",
                "index": index,
                "position": index,
                "center": [170.67 * (index + 1), 512],
                "type": "number",
                "value": 2 + 2 * index,
                "is_answer": index == 4,
            }
            for index in range(5)
        ],
    },
)


@pytest.mark.parametrize(
    ("metadata", "family"),
    [(O15, "O-15"), (O25, "O-25"), (O39, "O-39"), (O45, "O-45")],
)
def test_compiles_and_round_trips_as_json(metadata: dict, family: str) -> None:
    spec = nss.compile_scene_spec(metadata)

    assert spec.family == family
    assert spec.source_parameter_hash == metadata["param_hash"]
    assert json.loads(json.dumps(spec.to_dict()))["family"] == family
    assert all(
        not entity.answer_bearing
        for layer in spec.layers
        if layer.authority == "neural"
        for entity in spec.entities
        if entity.entity_id in layer.entity_ids
    )


def test_o15_reconstructs_the_exact_endpoint() -> None:
    spec = nss.compile_scene_spec(O15)
    trajectory = next(
        item for item in spec.operations if item.operation == "follow_bounce_polyline"
    )
    endpoint = trajectory.parameters["points_px"][-1]

    assert endpoint == pytest.approx(O15["parameters"]["objects"][0]["final_center"], abs=0.02)
    assert len(trajectory.parameters["points_px"]) == O15["parameters"]["num_bounces"] + 1


def test_o39_rejects_a_path_through_a_wall() -> None:
    broken = copy.deepcopy(O39)
    broken["parameters"]["objects"][2]["positions"][2] = [0, 1]

    with pytest.raises(nss.SceneSpecError, match="wall"):
        nss.compile_scene_spec(broken)


def test_o25_requires_exactly_one_new_brick() -> None:
    broken = copy.deepcopy(O25)
    broken["parameters"]["objects"][0]["is_new"] = True

    with pytest.raises(nss.SceneSpecError, match="exactly one new brick"):
        nss.compile_scene_spec(broken)


def test_o45_protects_the_answer_value_and_order() -> None:
    spec = nss.compile_scene_spec(O45)
    invariants = {item.name: item.expected for item in spec.invariants}

    assert invariants["answer_index"] == 4
    assert invariants["answer_value"] == 10
    assert (
        next(item for item in spec.entities if item.entity_id == "element_4").attributes[
            "visible_in_first_frame"
        ]
        is False
    )


def test_neural_layer_cannot_own_an_answer_bearing_entity() -> None:
    spec = nss.compile_scene_spec(O45)
    unsafe = nss.NaturalSceneSpec(
        **{
            **spec.__dict__,
            "layers": (nss.LayerSpec("unsafe", "neural", ("element_4",)),),
        }
    )

    with pytest.raises(nss.SceneSpecError, match="answer-bearing"):
        unsafe.validate()


def test_o45_renderer_changes_only_the_answer_tile() -> None:
    spec = nss.compile_scene_spec(O45)
    plate = pilot_2d.procedural_plate(1024, "puzzle_card", seed=42)
    first = pilot_2d.render_o45_frame(plate, spec, flip_progress=0.0)
    final = pilot_2d.render_o45_frame(plate, spec, flip_progress=1.0)
    answer = next(entity for entity in spec.entities if entity.role == "answer element")
    x, y = pilot_2d.mapped_center(answer, 1024)
    answer_box = (int(x - 60), int(y - 60), int(x + 60), int(y + 60))

    assert ImageChops.difference(first.crop(answer_box), final.crop(answer_box)).getbbox()
    first_without_answer = first.copy()
    final_without_answer = final.copy()
    first_without_answer.paste((0, 0, 0), answer_box)
    final_without_answer.paste((0, 0, 0), answer_box)
    assert ImageChops.difference(first_without_answer, final_without_answer).getbbox() is None
