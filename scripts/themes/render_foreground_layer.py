#!/usr/bin/env python3
"""Render a clean appearance plate and exact task-authoritative RGBA layer.

This is the general form of the O-39 Arm C construction.  A neural image editor is
allowed to change only ``clean_plate.png``.  All task-bearing motion is rendered by the
analytic family builder and written as ``foreground_XXXX.png`` over transparent film.
The edited plate can therefore become photographic without asking a video model to
reconstruct trajectories, colours, reflections, or refraction angles.

The default ``dynamic`` scope discovers motion from rendered world transforms and
visibility across the timeline.  The stricter ``task`` scope also moves static
reasoning-critical geometry into the analytic layer: arena boundaries, grid topology,
colour carriers, optical interfaces, and maze walls.  An image editor may then change
only scenery which cannot alter the task.

Run through Blender::

    blender --background --python-exit-code 1 \
      --python scripts/themes/render_foreground_layer.py -- \
      --input-root outputs/theme-smoke/review-v2 \
      --manifest render_manifest.json --assets-root assets/theme-real-v3/textures \
      --hdri-root assets/theme-real-v3/hdri --pbr-root assets/theme-real-v3/pbr \
      --output-dir out/layer --device optix
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Sequence

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import render_real_variants_blender as rrv  # noqa: E402

logger = logging.getLogger(__name__)


SEMANTIC_FOREGROUND_PREFIXES: dict[str, tuple[str, ...]] = {
    # The incident ray is a static problem given, whereas the refracted ray is animated.
    # Keeping the complete optical annotation in one analytic layer prevents an image
    # editor from shifting the entry point or incident angle by a few pixels.
    "O-18": ("incident_laser", "laser_emitter", "interface_glow"),
}

# Static objects whose geometry or identity participates in the reasoning problem.  This
# is deliberately family-wide rather than tied to one smoke-test variant: future plates
# must not become less safe merely because a new staging is selected.  Descendants of a
# matching Empty are included automatically, which is how reward and agent assemblies are
# carried without enumerating every mesh part.
TASK_FOREGROUND_PREFIXES: dict[str, tuple[str, ...]] = {
    "G-12": (
        "start_docking_pad",
        "end_docking_pad",
        "reward_root_",
        "cell_wall",
        "pv_module",
        "module_frame",
        "cup_wall",
        "shelf_rail",
        "shelf_divider",
        "bed_edging",
        "floor_seam",
        "floor_pedestal",
        "grid_line",
    ),
    "O-15": (
        "table_bed",
        "table_rail",
        "rail",
        "end_rail",
        "cushion",
        "pocket_",
        "goal_mouth",
    ),
    # O-17's three colour carriers all move or change visibility, so dynamic discovery
    # already owns every task-bearing pixel.
    "O-17": (),
    "O-18": (
        "optical_medium",
        "interface_edge",
        "interface_rim",
        "incident_laser",
        "refracted_laser",
        "laser_emitter",
        "normal_tick",
        "interface_glow",
    ),
    "O-39": (
        "hedge_core",
        "hedge_leaf",
        "hedge_flank",
        "hay_bale",
        "bale_twine",
        "rack_frame",
        "rack_beam",
        "stored_pallet",
        "corn_stalk",
        "corn_tassel",
        "snow_bank",
        "snow_heap",
        "stack_end",
        "shelf_board",
        "book_spine",
        "solder_mask",
        "copper_pour",
        "pcb_pad_",
        "pcb_hole_",
        "rack_leg",
        "process_pipe_",
        "pipe_flange_",
        "pen_rail",
        "pen_post_",
        "pen_straw",
        "shipping_container",
        "container_door",
        "start_marker",
        "goal_marker",
        "goal_flag",
        "navigation_agent_root",
        "garden_path_light_",
        "floor_led_",
        "field_stake_",
        "yard_chevron_",
        "road_marker_",
    ),
}


def blender_args() -> list[str]:
    """Return arguments after Blender's ``--`` separator."""
    return sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []


def parse_args() -> argparse.Namespace:
    """Parse the foreground-layer command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--assets-root", type=Path, required=True)
    parser.add_argument("--hdri-root", type=Path, required=True)
    parser.add_argument("--pbr-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--device", choices=("optix", "cuda", "cpu"), default="optix")
    parser.add_argument("--max-frames", type=int, default=0)
    parser.add_argument(
        "--foreground-scope",
        choices=("dynamic", "task"),
        default="dynamic",
        help=(
            "dynamic keeps historical Arm-C behavior; task also removes static "
            "reasoning-critical geometry from the editable plate"
        ),
    )
    parser.add_argument(
        "--no-white-balance",
        action="store_true",
        help="Render the environment raw instead of balancing to its illuminant.",
    )
    parser.add_argument(
        "--asset-tier",
        choices=("v1", "v2"),
        default="v1",
        help="Which generation of object authoring the family builder should construct.",
    )
    parser.add_argument(
        "--contact",
        action="store_true",
        help=(
            "Render the moving object's contact shadow and let scattering media glow. "
            "Off by default so an existing layer reproduces byte-for-byte; the two "
            "settings are the A and B arms of a controlled comparison."
        ),
    )
    return parser.parse_args(blender_args())


def matrix_signature(obj: bpy.types.Object) -> tuple[Any, ...]:
    """Return the visible world-space state used to detect task dynamics."""
    matrix = tuple(round(float(value), 6) for row in obj.matrix_world for value in row)
    return matrix + (bool(obj.hide_render), bool(obj.hide_viewport))


def discover_dynamic_objects(
    state: rrv.RenderState, frame_count: int, foreground_scope: str = "dynamic"
) -> list[bpy.types.Object]:
    """Find temporal dynamics and, optionally, all task-authoritative objects."""
    scene = bpy.context.scene
    objects = list(scene.objects)
    probes = sorted(
        {0, 1, frame_count // 3, frame_count // 2, 2 * frame_count // 3, frame_count - 1}
    )
    signatures: list[list[tuple[Any, ...]]] = []
    for frame in probes:
        scene.frame_set(frame + 1)
        state.dynamic(frame)
        bpy.context.view_layer.update()
        signatures.append([matrix_signature(obj) for obj in objects])
    dynamic = [
        obj
        for index, obj in enumerate(objects)
        if any(sample[index] != signatures[0][index] for sample in signatures[1:])
    ]
    prefixes = SEMANTIC_FOREGROUND_PREFIXES.get(state.family, ())
    dynamic_names = {obj.name for obj in dynamic}
    for obj in objects:
        if prefixes and obj.name.startswith(prefixes) and obj.name not in dynamic_names:
            dynamic.append(obj)
            dynamic_names.add(obj.name)

    if foreground_scope == "task":
        task_prefixes = TASK_FOREGROUND_PREFIXES.get(state.family, ())
        task_roots = {
            obj.name for obj in objects if task_prefixes and obj.name.startswith(task_prefixes)
        }
        # Blender makes assembly roots Empties.  Selecting a root is insufficient because
        # the foreground staging hides individual non-selected meshes; walk parent chains
        # and promote every child explicitly.
        for obj in objects:
            parent = obj.parent
            inherited = False
            while parent is not None:
                if parent.name in task_roots:
                    inherited = True
                    break
                parent = parent.parent
            if (obj.name in task_roots or inherited) and obj.name not in dynamic_names:
                dynamic.append(obj)
                dynamic_names.add(obj.name)
    if not dynamic:
        raise RuntimeError("dynamic discovery found no moving or visibility-changing objects")
    logger.info("discovered %d dynamic objects out of %d", len(dynamic), len(objects))
    return dynamic


def configure_from_manifest(
    manifest: dict[str, Any], args: argparse.Namespace
) -> tuple[rrv.RenderState, dict[str, Any], list[str]]:
    """Rebuild the exact family scene recorded by a natural-v9 manifest."""
    family = str(manifest["family"])
    sample = int(manifest["sample_index"])
    variant = str(manifest["variant_id"])
    renderer = manifest["renderer"]
    camera = renderer["camera"]
    lighting = renderer["lighting"]
    resolution = int(renderer["resolution"][0])

    metadata_path = args.input_root / family / f"{sample:02d}" / "abstract" / "metadata.json"
    metadata = json.loads(metadata_path.read_text())
    source_video = args.input_root / family / f"{sample:02d}" / "abstract" / "ground_truth.mp4"
    frame_count = rrv.ffprobe_frames(source_video)
    texture_path = args.assets_root / rrv.TEXTURE_FOR_VARIANT[variant]
    if not texture_path.is_file():
        raise FileNotFoundError(texture_path)

    rrv.reset_scene()
    rrv.LIGHTING.hdri_root = args.hdri_root
    rrv.LIGHTING.pbr_root = args.pbr_root
    rrv.LIGHTING.hdri_strength = float(lighting["hdri_strength"])
    rrv.LIGHTING.key_energy = float(lighting["key_energy"])
    rrv.CAMERA.mode = str(camera["mode"])
    rrv.CAMERA.tilt_degrees = float(camera["tilt_degrees"])
    # A zero value asks the family table to derive the distance.  natural-v9 manifests
    # record that derived distance, and repeating the derivation recreates it exactly.
    rrv.CAMERA.distance = float(camera["distance"]) if camera.get("distance_explicit") else 0.0
    rrv.CAMERA.focal_mm = float(camera["focal_mm"])
    rrv.CAMERA.depth_of_field = bool(camera["depth_of_field"])
    rrv.CAMERA.scene_detail = str(camera["scene_detail"])
    rrv.REAL_GEOMETRY = True
    rrv.ASSET_TIER = str(args.asset_tier)
    rrv.WHITE_BALANCE = not args.no_white_balance

    render_args = SimpleNamespace(
        resolution=resolution,
        resolution_y=0,
        engine="cycles",
        device=args.device,
        samples=args.samples,
    )
    devices = rrv.configure_render(render_args)
    state = rrv.build_scene(family, variant, metadata, texture_path, frame_count)
    realism = renderer.get("realism") or {}
    if realism.get("sun"):
        rrv.add_sun(energy=float(realism.get("sun_energy") or 1.6))
    if realism.get("surface_wear"):
        rrv.apply_surface_wear(family)
    return state, metadata, devices


def configure_camera_response(enabled: bool) -> None:
    """Apply the same lens chain to the plate and RGBA foreground when requested."""
    scene = bpy.context.scene
    if not enabled:
        scene.use_nodes = False
        return
    scene.use_nodes = True
    tree = scene.node_tree
    tree.nodes.clear()
    layers = tree.nodes.new("CompositorNodeRLayers")
    composite = tree.nodes.new("CompositorNodeComposite")
    processed = rrv.build_camera_response(tree, layers.outputs["Image"])
    # Glare/lens-distortion nodes can return an opaque image even when Film Transparent
    # is enabled.  Reattach the renderer's analytic alpha explicitly; otherwise a black
    # RGB background becomes alpha=1 and hides the photographic plate at composition.
    set_alpha = tree.nodes.new("CompositorNodeSetAlpha")
    set_alpha.mode = "REPLACE_ALPHA"
    tree.links.new(processed, set_alpha.inputs["Image"])
    tree.links.new(layers.outputs["Alpha"], set_alpha.inputs["Alpha"])
    tree.links.new(set_alpha.outputs["Image"], composite.inputs["Image"])


def render_clean_plate(
    state: rrv.RenderState, dynamic: Sequence[bpy.types.Object], destination: Path
) -> None:
    """Render the static scene with every task-dynamic object removed."""
    scene = bpy.context.scene
    scene.frame_set(1)
    state.dynamic(0)
    previous = {obj.name: bool(obj.hide_render) for obj in dynamic}
    for obj in dynamic:
        obj.hide_render = True
    scene.render.film_transparent = False
    scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = str(destination)
    bpy.ops.render.render(write_still=True)
    for obj in dynamic:
        obj.hide_render = previous[obj.name]


def has_volume_shader(obj: bpy.types.Object) -> bool:
    """True if any of ``obj``'s materials drives the output's Volume input.

    A scattering medium is the reason a light beam is visible at all, so it has to be
    told apart from ordinary scenery before the foreground pass hides things.

    Args:
        obj: Object to inspect.

    Returns:
        Whether a volume shader is connected.
    """
    for slot in obj.material_slots:
        material = slot.material
        if material is None or not material.use_nodes:
            continue
        for node in material.node_tree.nodes:
            if node.type == "OUTPUT_MATERIAL" and node.inputs["Volume"].is_linked:
                return True
    return False


def stage_static_objects(
    scene: bpy.types.Scene, dynamic_names: set[str], contact: bool
) -> dict[str, list[str]]:
    """Decide how each non-dynamic mesh takes part in the foreground pass.

    The original rule made every non-dynamic mesh camera-invisible.  That is correct for
    scenery -- the plate already holds it -- but it also deletes the two things that make
    a composited object look present rather than pasted on: the surface that would receive
    its contact shadow, and the medium that would scatter its light.  Measured on the
    shipped layers, the foreground RGBA carried 0-183 dark soft-alpha pixels per frame,
    i.e. no contact shadow at all, and O-18's beam rendered as a bare emissive rod.

    With ``contact`` enabled, scenery becomes a Cycles **shadow catcher** instead: still
    absent from the image, but it now renders the shadow cast onto it into the alpha
    channel, which alpha-composites onto the plate correctly.  Catchers are also stopped
    from CASTING, because their own static shadows are already baked into the plate and
    compositing them a second time would darken it.

    Args:
        scene: Scene being staged.
        dynamic_names: Names of the task-dynamic objects, which stay fully visible.
        contact: Whether to enable shadow catching and scattering media.

    Returns:
        The names assigned to each role, for the layer manifest.
    """
    roles: dict[str, list[str]] = {"catcher": [], "volume": [], "hidden": []}
    for obj in scene.objects:
        if obj.type != "MESH" or obj.name in dynamic_names:
            continue
        if contact and has_volume_shader(obj):
            # Left camera-visible on purpose: with only the beam emitting, the medium
            # glows along the beam and stays clear elsewhere.
            obj.visible_camera = True
            roles["volume"].append(obj.name)
        elif contact:
            obj.is_shadow_catcher = True
            obj.visible_shadow = False
            roles["catcher"].append(obj.name)
        else:
            obj.visible_camera = False
            roles["hidden"].append(obj.name)
    return roles


def render_foreground(
    state: rrv.RenderState,
    dynamic: Sequence[bpy.types.Object],
    output_dir: Path,
    max_frames: int,
    contact: bool = False,
) -> tuple[int, dict[str, list[str]]]:
    """Render analytic task motion over transparent film."""
    scene = bpy.context.scene
    dynamic_names = {obj.name for obj in dynamic}
    roles = stage_static_objects(scene, dynamic_names, contact)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    try:
        scene.cycles.film_transparent_glass = True
    except AttributeError:
        pass

    count = state.frame_count if not max_frames else min(max_frames, state.frame_count)
    for frame in range(count):
        scene.frame_set(frame + 1)
        state.dynamic(frame)
        bpy.context.view_layer.update()
        scene.render.filepath = str(output_dir / f"foreground_{frame:04d}.png")
        bpy.ops.render.render(write_still=True)
    return count, roles


def main() -> None:
    """Build the plate/layer pair and write its identity sidecar."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args()
    manifest = json.loads(args.manifest.read_text())
    args.output_dir.mkdir(parents=True, exist_ok=True)
    state, metadata, devices = configure_from_manifest(manifest, args)
    dynamic = discover_dynamic_objects(state, state.frame_count, args.foreground_scope)
    realism = manifest["renderer"].get("realism") or {}
    lens_chain = (
        bool(realism.get("camera_response")) and state.family not in rrv.COLOUR_ANSWER_FAMILIES
    )
    configure_camera_response(lens_chain)
    render_clean_plate(state, dynamic, args.output_dir / "clean_plate.png")
    frames_written, roles = render_foreground(
        state, dynamic, args.output_dir, args.max_frames, contact=args.contact
    )

    source_hash = manifest.get("source_metadata_sha256")
    report = {
        "family": state.family,
        "sample_index": int(manifest["sample_index"]),
        "variant_id": state.variant,
        "frame_count": state.frame_count,
        "frames_written": frames_written,
        "fps": rrv.FPS,
        "resolution": int(manifest["renderer"]["resolution"][0]),
        "dynamic_objects": sorted(obj.name for obj in dynamic),
        "source_metadata_sha256": source_hash,
        "source_parameter_hash": metadata.get("param_hash"),
        "camera_matrix_world": manifest["renderer"].get("camera_matrix_world"),
        "camera_response": lens_chain,
        "samples": args.samples,
        "enabled_devices": devices,
        "construction": "edited safe plate + analytic task-authoritative RGBA foreground",
        "foreground_scope": str(args.foreground_scope),
        "asset_tier": str(args.asset_tier),
        "white_balance": {
            "applied": not args.no_white_balance,
            "gains": list(rrv.WHITE_BALANCE_GAINS.get(state.variant, ())),
        },
        "contact_shading": bool(args.contact),
        "static_roles": {role: len(names) for role, names in roles.items()},
        "shadow_catchers": roles["catcher"],
        "scattering_media": roles["volume"],
    }
    (args.output_dir / "layer_manifest.json").write_text(json.dumps(report, indent=2) + "\n")
    logger.info(
        "wrote %s/%02d/%s: clean plate + %d foreground frames",
        state.family,
        int(manifest["sample_index"]),
        state.variant,
        frames_written,
    )


if __name__ == "__main__":
    main()
