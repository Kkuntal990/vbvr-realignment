#!/usr/bin/env python3
"""Compile VBVR metadata into a state-preserving natural-rendering contract.

The contract deliberately separates *appearance authority* from *task authority*:

* a neural image editor may create only the empty natural plate and safe effects;
* simulator/analytic layers own topology, identity, text, colour, and motion; and
* invariants are emitted from the same latent state used to render the clip.

This is the shared seam for the four-family pilot.  Renderers may still be
family-specific, but they must consume the same :class:`NaturalSceneSpec` and may not
silently move task-bearing state into a neural layer.

Example::

    python scripts/themes/natural_scene_spec.py \
      --family O-39 --metadata path/to/metadata.json --output scene_spec.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

SCHEMA_VERSION = "vbvr-natural-scene/v1"
IMAGE_SIZE = 1024.0


class SceneSpecError(ValueError):
    """Raised when source metadata cannot produce a trustworthy scene spec."""


@dataclass(frozen=True)
class EntitySpec:
    """One stable task entity tracked from source metadata through rendering."""

    entity_id: str
    role: str
    kind: str
    answer_bearing: bool
    attributes: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class LayerSpec:
    """A render layer and the system allowed to author it."""

    layer_id: str
    authority: str
    entity_ids: tuple[str, ...] = ()
    description: str = ""


@dataclass(frozen=True)
class OperationSpec:
    """A deterministic temporal or state-changing operation."""

    operation: str
    subject_ids: tuple[str, ...]
    parameters: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class InvariantSpec:
    """A value that a renderer or validation gate must preserve."""

    name: str
    expected: Any
    comparator: str = "exact"
    tolerance: float | None = None


@dataclass(frozen=True)
class NaturalSceneSpec:
    """Family-independent scene contract consumed by natural render backends."""

    family: str
    task_id: str
    archetype: str
    carrier: str
    source_parameter_hash: str
    source_parameters_sha256: str
    backends: tuple[str, ...]
    entities: tuple[EntitySpec, ...]
    layers: tuple[LayerSpec, ...]
    operations: tuple[OperationSpec, ...]
    invariants: tuple[InvariantSpec, ...]
    editor_exclusions: tuple[str, ...]
    schema_version: str = SCHEMA_VERSION

    def validate(self) -> None:
        """Reject an internally inconsistent or unsafe render contract."""

        if self.schema_version != SCHEMA_VERSION:
            raise SceneSpecError(f"Unsupported scene schema: {self.schema_version}")
        if not self.family or not self.task_id:
            raise SceneSpecError("family and task_id are required")

        ids = [entity.entity_id for entity in self.entities]
        if len(ids) != len(set(ids)):
            raise SceneSpecError("entity_id values must be unique")
        known = set(ids)

        valid_authorities = {"neural", "simulator", "analytic", "asset"}
        for layer in self.layers:
            if layer.authority not in valid_authorities:
                raise SceneSpecError(
                    f"Layer {layer.layer_id!r} has unknown authority {layer.authority!r}"
                )
            unknown = set(layer.entity_ids) - known
            if unknown:
                raise SceneSpecError(
                    f"Layer {layer.layer_id!r} refers to unknown entities {sorted(unknown)}"
                )
            if layer.authority == "neural":
                protected = [
                    entity_id
                    for entity_id in layer.entity_ids
                    if next(e for e in self.entities if e.entity_id == entity_id).answer_bearing
                ]
                if protected:
                    raise SceneSpecError(
                        f"Neural layer {layer.layer_id!r} contains answer-bearing entities: "
                        f"{protected}"
                    )

        for operation in self.operations:
            unknown = set(operation.subject_ids) - known
            if unknown:
                raise SceneSpecError(
                    f"Operation {operation.operation!r} refers to unknown entities "
                    f"{sorted(unknown)}"
                )

        invariant_names = [item.name for item in self.invariants]
        if len(invariant_names) != len(set(invariant_names)):
            raise SceneSpecError("invariant names must be unique")

        # Fail early if a spec contains objects that cannot be persisted in its JSON sidecar.
        try:
            json.dumps(self.to_dict(), sort_keys=True)
        except TypeError as exc:
            raise SceneSpecError(f"Scene spec is not JSON serializable: {exc}") from exc

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PilotFamily:
    """Rendering policy for one selected pilot family."""

    family: str
    archetype: str
    carrier: str
    variants: tuple[str, ...]
    backends: tuple[str, ...]
    existing_entrypoints: tuple[str, ...]


PILOT_FAMILIES: dict[str, PilotFamily] = {
    "O-39": PilotFamily(
        family="O-39",
        archetype="navigation_topology",
        carrier="overhead corn or hedge maze",
        variants=("corn_maze", "hedge_maze", "warehouse_aisles"),
        backends=("edited_clean_plate", "analytic_compositor", "blender_contact_layer"),
        existing_entrypoints=("compose_natural_clip.py", "render_agent_layer.py"),
    ),
    "O-15": PilotFamily(
        family="O-15",
        archetype="physical_dynamics",
        carrier="overhead billiards or air-hockey table",
        variants=("billiards_table", "air_hockey_table", "marble_tray"),
        backends=("edited_clean_plate", "blender_rigid_body_layer"),
        existing_entrypoints=("render_real_variants_blender.py",),
    ),
    "O-25": PilotFamily(
        family="O-25",
        archetype="rigid_3d_manipulation",
        carrier="photoreal construction workbench",
        variants=("lego_workbench", "classroom_build_table", "maker_bench"),
        backends=("edited_clean_plate", "blender_asset_layer"),
        existing_entrypoints=(),
    ),
    "O-45": PilotFamily(
        family="O-45",
        archetype="abstract_relational",
        carrier="photographed puzzle card with physical tokens",
        variants=("puzzle_card", "magnetic_board", "activity_book"),
        backends=("edited_clean_plate", "analytic_2d_compositor"),
        existing_entrypoints=("render_natural_pilot_2d.py",),
    ),
}


def _canonical(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _canonical(value[key]) for key in sorted(value)}
    if isinstance(value, (list, tuple)):
        return [_canonical(item) for item in value]
    if isinstance(value, float):
        return round(value, 8)
    return value


def _sha256(value: Any) -> str:
    payload = json.dumps(
        _canonical(value), ensure_ascii=False, separators=(",", ":"), sort_keys=True
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _require(mapping: Mapping[str, Any], key: str, context: str) -> Any:
    if key not in mapping:
        raise SceneSpecError(f"{context} is missing required field {key!r}")
    return mapping[key]


def _common(metadata: Mapping[str, Any], family: str) -> dict[str, Any]:
    parameters = _require(metadata, "parameters", family)
    if not isinstance(parameters, Mapping):
        raise SceneSpecError(f"{family} parameters must be an object")
    return {
        "task_id": str(_require(metadata, "task_id", family)),
        "parameters": parameters,
        "source_parameter_hash": str(metadata.get("param_hash", _sha256(parameters)[:16])),
        "source_parameters_sha256": _sha256(parameters),
    }


def _o15_bounce_polyline(parameters: Mapping[str, Any]) -> list[list[float]]:
    """Reconstruct O-15's exact collision polyline from source latent state."""

    objects = _require(parameters, "objects", "O-15 parameters")
    if not isinstance(objects, list) or len(objects) != 1:
        raise SceneSpecError("O-15 requires exactly one moving object")
    obj = objects[0]
    x, y = map(float, _require(obj, "initial_center", "O-15 ball"))
    direction = float(_require(obj, "direction", "O-15 ball"))
    dx, dy = math.cos(direction), math.sin(direction)
    radius = float(_require(obj, "radius", "O-15 ball"))
    left, right = 60 + radius, IMAGE_SIZE - 60 - radius
    top, bottom = 60 + radius, IMAGE_SIZE - 60 - radius
    points = [[x, y]]
    for _ in range(int(_require(parameters, "num_bounces", "O-15 parameters"))):
        tx = ((right - x) / dx) if dx > 0 else ((left - x) / dx) if dx < 0 else math.inf
        ty = ((bottom - y) / dy) if dy > 0 else ((top - y) / dy) if dy < 0 else math.inf
        positive = [value for value in (tx, ty) if value > 1e-7]
        if not positive:
            raise SceneSpecError("O-15 trajectory has no positive boundary intersection")
        travel = min(positive)
        x += dx * travel
        y += dy * travel
        if abs(travel - tx) < 1e-5:
            x = right if dx > 0 else left
            dx = -dx
        if abs(travel - ty) < 1e-5:
            y = bottom if dy > 0 else top
            dy = -dy
        points.append([x, y])
    return points


def _compile_o15(metadata: Mapping[str, Any]) -> NaturalSceneSpec:
    common = _common(metadata, "O-15")
    parameters = common.pop("parameters")
    ball = parameters["objects"][0]
    points = _o15_bounce_polyline(parameters)
    expected_final = list(map(float, _require(ball, "final_center", "O-15 ball")))
    endpoint_error = math.dist(points[-1], expected_final)
    if endpoint_error >= 0.02:
        raise SceneSpecError(
            f"O-15 reconstructed endpoint differs from metadata by {endpoint_error:.4f}px"
        )
    entities = (
        EntitySpec(
            "arena_boundary",
            "collision boundary",
            "rectangle",
            True,
            {"inset_px": 60, "image_size": [1024, 1024]},
        ),
        EntitySpec(
            "ball",
            "moving object",
            "rigid body",
            True,
            {
                "initial_center": list(map(float, ball["initial_center"])),
                "final_center": expected_final,
                "radius": float(ball["radius"]),
                "color": ball["color"],
                "direction_radians": float(ball["direction"]),
            },
        ),
        EntitySpec(
            "launch_cue",
            "initial direction carrier",
            "natural implement",
            True,
            {"direction_radians": float(ball["direction"])},
        ),
    )
    spec = NaturalSceneSpec(
        family="O-15",
        archetype=PILOT_FAMILIES["O-15"].archetype,
        carrier=PILOT_FAMILIES["O-15"].carrier,
        backends=PILOT_FAMILIES["O-15"].backends,
        entities=entities,
        layers=(
            LayerSpec("clean_plate", "neural", description="Empty table and room"),
            LayerSpec("arena", "simulator", ("arena_boundary",)),
            LayerSpec("moving_object", "simulator", ("ball", "launch_cue")),
            LayerSpec("contact_effects", "analytic", description="Shadow and rolling cue"),
        ),
        operations=(
            OperationSpec(
                "follow_bounce_polyline",
                ("ball",),
                {"points_px": points, "constant_speed": True},
            ),
            OperationSpec("hide_after_launch", ("launch_cue",), {"after_frames": 2}),
        ),
        invariants=(
            InvariantSpec("bounce_count", int(parameters["num_bounces"])),
            InvariantSpec("final_center_px", expected_final, "euclidean", 0.02),
            InvariantSpec("ball_color", ball["color"]),
            InvariantSpec("ball_radius_px", float(ball["radius"]), "absolute", 0.5),
        ),
        editor_exclusions=(
            "ball",
            "direction arrow or launch implement",
            "rails or collision boundary",
            "targets and answer markers",
        ),
        **common,
    )
    spec.validate()
    return spec


def _object_by_symbol(objects: Sequence[Mapping[str, Any]], symbol: str) -> Mapping[str, Any]:
    matches = [item for item in objects if item.get("symbol") == symbol]
    if len(matches) != 1:
        raise SceneSpecError(f"Expected exactly one {symbol!r} object, found {len(matches)}")
    return matches[0]


def _compile_o39(metadata: Mapping[str, Any]) -> NaturalSceneSpec:
    common = _common(metadata, "O-39")
    parameters = common.pop("parameters")
    grid = _require(parameters, "grid", "O-39 parameters")
    size = int(_require(parameters, "grid_size", "O-39 parameters"))
    if len(grid) != size or any(len(row) != size for row in grid):
        raise SceneSpecError("O-39 grid dimensions do not match grid_size")
    objects = _require(parameters, "objects", "O-39 parameters")
    start = _object_by_symbol(objects, "start")
    goal = _object_by_symbol(objects, "end")
    path_object = _object_by_symbol(objects, "path")
    path = [list(map(int, point)) for point in path_object["positions"]]
    if not path:
        raise SceneSpecError("O-39 path cannot be empty")
    start_position = list(map(int, start["position"]))
    goal_position = list(map(int, goal["position"]))
    if path[0] != start_position or path[-1] != goal_position:
        raise SceneSpecError("O-39 path endpoints disagree with start/end metadata")
    for index, point in enumerate(path):
        row, col = point
        if not (0 <= row < size and 0 <= col < size):
            raise SceneSpecError(f"O-39 path point {point} is outside the grid")
        if grid[row][col] != 1:
            raise SceneSpecError(f"O-39 path point {point} lies on a wall")
        if index and sum(abs(a - b) for a, b in zip(path[index - 1], point)) != 1:
            raise SceneSpecError("O-39 path contains a non-adjacent step")
    wall_cells = sum(value == 0 for row in grid for value in row)
    entities = (
        EntitySpec(
            "maze_topology",
            "navigation constraints",
            "occupancy grid",
            True,
            {"grid_size": size, "grid": grid},
        ),
        EntitySpec("start", "start marker", "marker", True, {"position": start_position}),
        EntitySpec("goal", "goal marker", "marker", True, {"position": goal_position}),
        EntitySpec(
            "agent",
            "navigation agent",
            "rigid body",
            True,
            {"initial_cell": start_position, "final_cell": goal_position},
        ),
        EntitySpec("route", "revealed solution", "discrete path", True, {"positions": path}),
    )
    spec = NaturalSceneSpec(
        family="O-39",
        archetype=PILOT_FAMILIES["O-39"].archetype,
        carrier=PILOT_FAMILIES["O-39"].carrier,
        backends=PILOT_FAMILIES["O-39"].backends,
        entities=entities,
        layers=(
            LayerSpec("clean_plate", "neural", description="Empty ground and surroundings"),
            LayerSpec("topology", "simulator", ("maze_topology",)),
            LayerSpec("landmarks", "analytic", ("start", "goal")),
            LayerSpec("agent", "asset", ("agent",)),
            LayerSpec("route", "analytic", ("route",)),
            LayerSpec("contact_effects", "analytic", description="Shadows and tyre ruts"),
        ),
        operations=(
            OperationSpec("follow_discrete_path", ("agent",), {"positions": path}),
            OperationSpec("reveal_path_prefix", ("route",), {"positions": path}),
        ),
        invariants=(
            InvariantSpec("grid_sha256", _sha256(grid)),
            InvariantSpec("wall_cell_count", wall_cells),
            InvariantSpec("path", path),
            InvariantSpec("final_cell", goal_position),
        ),
        editor_exclusions=(
            "maze walls or passages",
            "agent or vehicle",
            "start and goal markers",
            "route lights, lamps, arrows, trails, or answer path",
        ),
        **common,
    )
    spec.validate()
    return spec


def _compile_o25(metadata: Mapping[str, Any]) -> NaturalSceneSpec:
    common = _common(metadata, "O-25")
    parameters = common.pop("parameters")
    objects = _require(parameters, "objects", "O-25 parameters")
    if not isinstance(objects, list) or not objects:
        raise SceneSpecError("O-25 requires brick object metadata")
    new_objects = [item for item in objects if item.get("is_new")]
    if len(new_objects) != 1:
        raise SceneSpecError(f"O-25 requires exactly one new brick, found {len(new_objects)}")

    entities: list[EntitySpec] = []
    for index, brick in enumerate(objects):
        brick_id = f"brick_{int(brick.get('step_index', index))}"
        entities.append(
            EntitySpec(
                brick_id,
                "brick to place" if brick.get("is_new") else "assembled brick",
                str(_require(brick, "brick_type", f"O-25 brick {index}")),
                True,
                {
                    "color": _require(brick, "color", f"O-25 brick {index}"),
                    "position": _require(brick, "position", f"O-25 brick {index}"),
                    "center_3d": _require(brick, "center_3d", f"O-25 brick {index}"),
                    "center_2d": _require(brick, "center_2d", f"O-25 brick {index}"),
                    "rotation_degrees": _require(brick, "rotation", f"O-25 brick {index}"),
                    "size": _require(brick, "size", f"O-25 brick {index}"),
                    "is_new": bool(brick.get("is_new")),
                },
            )
        )
    new_index = next(index for index, item in enumerate(objects) if item.get("is_new"))
    new_id = entities[new_index].entity_id
    target = entities[new_index].attributes
    brick_ids = tuple(item.entity_id for item in entities)
    spec = NaturalSceneSpec(
        family="O-25",
        archetype=PILOT_FAMILIES["O-25"].archetype,
        carrier=PILOT_FAMILIES["O-25"].carrier,
        backends=PILOT_FAMILIES["O-25"].backends,
        entities=tuple(entities),
        layers=(
            LayerSpec("clean_plate", "neural", description="Empty construction workbench"),
            LayerSpec("assembled_model", "asset", brick_ids),
            LayerSpec("contact_effects", "analytic", description="Contact shadow and snap cue"),
        ),
        operations=(
            OperationSpec(
                "place_rigid_object",
                (new_id,),
                {
                    "source_slot": "parts_tray",
                    "target_position": target["position"],
                    "target_center_3d": target["center_3d"],
                    "target_rotation_degrees": target["rotation_degrees"],
                },
            ),
        ),
        invariants=(
            InvariantSpec("brick_count", len(entities)),
            InvariantSpec("new_brick_id", new_id),
            InvariantSpec("new_brick_type", entities[new_index].kind),
            InvariantSpec("new_brick_color", target["color"]),
            InvariantSpec("target_position", target["position"]),
            InvariantSpec("target_rotation_degrees", target["rotation_degrees"]),
            InvariantSpec(
                "brick_multiset_sha256",
                _sha256(
                    [
                        {
                            "type": item.kind,
                            "color": item.attributes["color"],
                            "position": item.attributes["position"],
                            "rotation": item.attributes["rotation_degrees"],
                        }
                        for item in entities
                    ]
                ),
            ),
        ),
        editor_exclusions=(
            "LEGO bricks or studs",
            "parts tray contents",
            "placement target",
            "instruction arrow",
        ),
        **common,
    )
    spec.validate()
    return spec


def _compile_o45(metadata: Mapping[str, Any]) -> NaturalSceneSpec:
    common = _common(metadata, "O-45")
    parameters = common.pop("parameters")
    objects = _require(parameters, "objects", "O-45 parameters")
    if not isinstance(objects, list) or not objects:
        raise SceneSpecError("O-45 requires sequence element metadata")
    answer_index = int(_require(parameters, "answer_index", "O-45 parameters"))
    sequence_length = int(_require(parameters, "sequence_length", "O-45 parameters"))
    if len(objects) != sequence_length:
        raise SceneSpecError("O-45 sequence_length disagrees with objects")
    answers = [item for item in objects if item.get("is_answer")]
    if len(answers) != 1 or int(answers[0].get("index", -1)) != answer_index:
        raise SceneSpecError("O-45 answer metadata is inconsistent")

    entities: list[EntitySpec] = []
    for index, item in enumerate(objects):
        entity_id = f"element_{index}"
        attributes = {
            key: item[key]
            for key in (
                "index",
                "position",
                "center",
                "type",
                "value",
                "shape",
                "color",
                "direction",
            )
            if key in item
        }
        attributes["visible_in_first_frame"] = index != answer_index
        entities.append(
            EntitySpec(
                entity_id,
                "answer element" if index == answer_index else "sequence element",
                str(item.get("type", "unknown")),
                True,
                attributes,
            )
        )
    answer_id = f"element_{answer_index}"
    answer = entities[answer_index]
    all_ids = tuple(item.entity_id for item in entities)
    spec = NaturalSceneSpec(
        family="O-45",
        archetype=PILOT_FAMILIES["O-45"].archetype,
        carrier=PILOT_FAMILIES["O-45"].carrier,
        backends=PILOT_FAMILIES["O-45"].backends,
        entities=tuple(entities),
        layers=(
            LayerSpec("clean_plate", "neural", description="Empty puzzle card and surroundings"),
            LayerSpec("sequence_elements", "analytic", all_ids),
            LayerSpec("paper_effects", "neural", description="Safe paper grain outside tokens"),
        ),
        operations=(
            OperationSpec(
                "replace_placeholder",
                (answer_id,),
                {"index": answer_index, "transition": "masked_reveal"},
            ),
        ),
        invariants=(
            InvariantSpec("task_type", parameters.get("task_type")),
            InvariantSpec("sequence_length", sequence_length),
            InvariantSpec("answer_index", answer_index),
            InvariantSpec("answer_value", answer.attributes.get("value")),
            InvariantSpec(
                "ordered_elements_sha256",
                _sha256([item.attributes for item in entities]),
            ),
        ),
        editor_exclusions=(
            "sequence symbols, shapes, numbers, or colors",
            "question mark or answer slot",
            "token ordering and spacing",
            "answer element",
        ),
        **common,
    )
    spec.validate()
    return spec


COMPILERS: dict[str, Callable[[Mapping[str, Any]], NaturalSceneSpec]] = {
    "O-15": _compile_o15,
    "O-25": _compile_o25,
    "O-39": _compile_o39,
    "O-45": _compile_o45,
}

GENERATOR_TO_FAMILY = {
    "ball_bounces_given_time": "O-15",
    "lego_construction_assembly": "O-25",
    "maze": "O-39",
    "sequence_completion": "O-45",
}


def infer_family(metadata: Mapping[str, Any]) -> str:
    generator = str(metadata.get("generator", ""))
    try:
        return GENERATOR_TO_FAMILY[generator]
    except KeyError as exc:
        raise SceneSpecError(
            f"Cannot infer pilot family from generator {generator!r}; pass --family"
        ) from exc


def compile_scene_spec(
    metadata: Mapping[str, Any], family: str | None = None
) -> NaturalSceneSpec:
    """Compile and validate one of the four selected pilot families."""

    selected = family or infer_family(metadata)
    try:
        compiler = COMPILERS[selected]
    except KeyError as exc:
        raise SceneSpecError(
            f"Unsupported pilot family {selected!r}; choose one of {sorted(COMPILERS)}"
        ) from exc
    return compiler(metadata)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata", type=Path, help="Source generator metadata.json")
    parser.add_argument("--family", choices=sorted(COMPILERS))
    parser.add_argument("--output", type=Path, help="Destination scene_spec.json")
    parser.add_argument("--list-families", action="store_true")
    return parser


def main() -> None:
    args = _parser().parse_args()
    if args.list_families:
        print(json.dumps({key: asdict(value) for key, value in PILOT_FAMILIES.items()}, indent=2))
        return
    if args.metadata is None:
        raise SystemExit("--metadata is required unless --list-families is used")
    metadata = json.loads(args.metadata.read_text())
    spec = compile_scene_spec(metadata, args.family)
    output = json.dumps(spec.to_dict(), indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(output)
        print(f"Wrote {args.output}")
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
