#!/usr/bin/env python3
"""Render O-39's navigation agent as a transparent RGBA layer for a photoreal plate.

The natural-domain clip for O-39 is built by compositing: a frontier image editor turns
one Blender render into a photoreal aerial corn maze, and that still is animated by
stamping the agent along the simulator's true path.  Lifting the agent out of the edited
plate as a 2D sprite is where that pipeline stops being convincing -- a 28-pixel cut-out
has no cast shadow, no lighting response, no 3D form, and the ground it crosses is never
disturbed.

This script renders only the moving part, in Blender, under the SAME camera, HDRI and key
lights the plate was rendered with: the vehicle, the shadow it casts on the tilled earth,
and the tyre ruts it lays down behind it, over a transparent film.  The background stays
neural, the geometry and trajectory stay exact (nothing is regenerated), and the moving
object finally gets real shading and real ground contact.

Run through Blender, for example::

    blender --background --python-exit-code 1 --python scripts/themes/render_agent_layer.py -- \
      --metadata metadata.json --manifest render_manifest.json \
      --output-dir out/agent --hdri-root assets/theme-real-v3/hdri \
      --pbr-root assets/theme-real-v3/pbr \
      --assets-root assets/theme-real-v3/textures --samples 48 --device optix

Output contract, consumed by ``compose_natural_clip.py --agent-layer DIR``:

* one ``agent_%04d.png`` per clip frame, ZERO-BASED, matching the compositor's frame index;
* RGBA at the manifest's resolution, STRAIGHT (un-premultiplied) alpha;
* transparent everywhere except the vehicle, its cast shadow, and the ruts laid so far.

Known limitation: the maze walls are deliberately absent.  They already exist in the plate
with their own baked shadows, and re-introducing them here -- even as shadow catchers --
would darken the corn a second time.  The cost is that the vehicle is lit as if the
corridor walls cast no ambient occlusion on it, which is a shading nuance, not a
trajectory error.
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import render_real_variants_blender as rrv  # noqa: E402

logger = logging.getLogger(__name__)

FAMILY = "O-39"

# build_o39 budgets its hold/step schedule against a literal 96 frames regardless of the
# clip length it is finally truncated to.  compose_natural_clip.py carries the same
# constant; all three have to agree frame-for-frame or the ruts, the plate and the layer
# desynchronise.
TIMELINE_BUDGET_FRAMES = 96
INITIAL_HOLD_SECONDS = 0.4
FINAL_HOLD_SECONDS = 0.6

# Rut geometry, in cell fractions, taken from build_o39_vehicle: the wheels sit at
# +-cell * 0.16 in y with radius cell * 0.075, so the ruts track those wheel lines and are
# a little wider than the tyre that cuts them.
RUT_OFFSET_CELLS = 0.16
RUT_WIDTH_CELLS = 0.15
RUT_HEIGHT_ABOVE_GROUND = 0.006
RUT_THICKNESS = 0.012
# World-space noise frequency for the rut alpha.  At 1024 px over an ortho_scale of ~11.2
# one world unit is ~91 px, so a scale of 26 puts the grain at roughly 3-4 px: fine enough
# to read as disturbed soil rather than a painted stripe.
RUT_NOISE_SCALE = 26.0
RUT_NOISE_DETAIL = 6.0
RUT_NOISE_ROUGHNESS = 0.65
# Near-black, deliberately. A "dark soil" albedo of (46, 34, 24) is not dark once it is
# LIT: measured on the first full render, the ruts came back at RGB (105, 94, 86) against
# a plate whose earth is (96, 79, 58), so the tracks LIFTED the soil into a grey dust path
# instead of pressing it. The layer's lighting is calibrated to our render, but the plate
# is the editor's darker reinterpretation of it, and no albedo tuned against the former
# will land on the latter. An albedo this low cannot reflect enough to brighten anything,
# whatever the sky is doing, so the rut can only ever darken -- which is the one thing a
# compressed tyre track is guaranteed to do.
RUT_SOIL_RGB = (10, 8, 6)
RUT_ROUGHNESS = 0.96


@dataclass
class AgentLayerReport:
    """Everything needed to reproduce or audit one agent-layer render.

    Attributes:
        family: VBVR family id.
        variant_id: Natural variant the plate was staged in.
        sample_index: Sample index within the family.
        frame_count: Frames written.
        fps: Clip frame rate.
        resolution: Square render resolution in pixels.
        ortho_scale: Orthographic scale of the camera, matched to the plate.
        samples: Cycles samples per frame.
        shutter: Motion-blur shutter as a fraction of a frame.
        motion_blur: Whether Cycles motion blur was enabled.
        path_length: Number of cells in the route.
        headings: Per-frame agent heading in radians from +X, unwrapped.
        ruts_enabled: Whether tyre ruts were built.
        vehicle_visible: Whether the vehicle body was photographed. False means the
            layer carries only shadow and ruts, and the compositor must supply the
            body from the plate.
        rut_alpha: Peak alpha of the rut material.
        rut_pairs: Path segments that got a rut pair.
        rut_count: Rut objects built (two per pair).
        rut_pairs_never_revealed: Rut pairs whose reveal frame fell outside the clip.
        ground_top_z: World z of the shadow-catcher ground's top face.
        source: Identifying fields copied from the plate's render manifest.
        blender_version: Blender build that produced the layer.
        enabled_devices: Cycles devices actually enabled.
    """

    family: str
    variant_id: str
    sample_index: int
    frame_count: int
    fps: int
    resolution: int
    ortho_scale: float
    samples: int
    shutter: float
    motion_blur: bool
    path_length: int
    headings: list[float]
    ruts_enabled: bool
    vehicle_visible: bool
    rut_alpha: float
    rut_pairs: int
    rut_count: int
    rut_pairs_never_revealed: int
    ground_top_z: float
    source: dict[str, Any]
    blender_version: str
    enabled_devices: list[str]

    def to_dict(self) -> dict[str, Any]:
        """Serialise the report.

        Returns:
            A JSON-ready dict.
        """
        return {
            "family": self.family,
            "variant_id": self.variant_id,
            "sample_index": self.sample_index,
            "frame_count": self.frame_count,
            "fps": self.fps,
            "resolution": self.resolution,
            "ortho_scale": self.ortho_scale,
            "samples": self.samples,
            "shutter": self.shutter,
            "motion_blur": self.motion_blur,
            "path_length": self.path_length,
            "headings": [round(value, 6) for value in self.headings],
            "ruts_enabled": self.ruts_enabled,
            "vehicle_visible": self.vehicle_visible,
            "rut_alpha": self.rut_alpha,
            "rut_pairs": self.rut_pairs,
            "rut_count": self.rut_count,
            "rut_pairs_never_revealed": self.rut_pairs_never_revealed,
            "ground_top_z": round(self.ground_top_z, 6),
            "source": self.source,
            "blender_version": self.blender_version,
            "enabled_devices": list(self.enabled_devices),
        }


def parse_args() -> argparse.Namespace:
    """Parse the arguments Blender forwards after the ``--`` separator.

    Returns:
        The parsed namespace.
    """
    parser = argparse.ArgumentParser(description="Render O-39's agent as an RGBA overlay.")
    parser.add_argument("--metadata", type=Path, required=True, help="Source VBVR metadata.json.")
    parser.add_argument(
        "--manifest", type=Path, required=True, help="render_manifest.json of the plate."
    )
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--assets-root", type=Path, required=True, help="Directory of fallback surface textures."
    )
    parser.add_argument("--hdri-root", type=Path, default=None, help="Defaults to the manifest.")
    parser.add_argument("--pbr-root", type=Path, default=None, help="Defaults to the manifest.")
    parser.add_argument(
        "--samples", type=int, default=0, help="Cycles samples; 0 takes the manifest's value."
    )
    parser.add_argument(
        "--device",
        choices=("optix", "cuda", "cpu"),
        default=None,
        help="Defaults to the manifest's requested_device.",
    )
    parser.add_argument(
        "--rut-alpha",
        type=float,
        default=0.32,
        help="Peak alpha of the tyre ruts; they darken the plate rather than replacing it. "
        "Paired with a near-black rut albedo, this is the depth of the track: 0.32 over the "
        "corn plate's (96, 79, 58) earth presses it to about (69, 58, 43).",
    )
    parser.add_argument("--no-ruts", action="store_true", help="Ablate the tyre ruts.")
    parser.add_argument(
        "--hide-vehicle",
        action="store_true",
        help="Cast the vehicle's shadow but do not photograph its body, so the layer carries "
        "only shadow and ruts and the plate's own photoreal vehicle supplies the appearance.",
    )
    parser.add_argument(
        "--max-frames",
        type=int,
        default=0,
        help="Render only the first N frames, for a smoke test; 0 renders the whole clip. "
        "The scene, keyframes and reveal schedule are unchanged, so a short run exercises "
        "every Blender call the full run makes.",
    )
    parser.add_argument(
        "--real-geometry",
        action="store_true",
        help="Mirror the main renderer's --real-geometry flag; see set_module_globals.",
    )
    parser.add_argument(
        "--camera-tolerance",
        type=float,
        default=1e-3,
        help="Allowed absolute deviation from the manifest's camera matrix and ortho scale.",
    )
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    return parser.parse_args(argv)


def verify_grid_axes(size: int) -> None:
    """Confirm which world axes the grid's rows and columns run along.

    The heading of the vehicle is derived from grid cells, so the row/column-to-world
    mapping is load-bearing: get the sign wrong and the agent drives its route facing
    backwards, which is the exact defect this layer exists to fix.  Rather than trust a
    comment, measure grid_to_world.

    Args:
        size: Grid dimension.

    Raises:
        RuntimeError: If columns do not run along +X or rows do not run along -Y.
    """
    origin = rrv.grid_to_world((1, 1), size)
    next_col = rrv.grid_to_world((1, 2), size)
    next_row = rrv.grid_to_world((2, 1), size)
    if not (next_col[0] > origin[0] and abs(next_col[1] - origin[1]) < 1e-9):
        raise RuntimeError(f"grid columns do not run along +X: {origin} -> {next_col}")
    if not (next_row[1] < origin[1] and abs(next_row[0] - origin[0]) < 1e-9):
        raise RuntimeError(f"grid rows do not run along -Y: {origin} -> {next_row}")


def recover_path(metadata: dict[str, Any], manifest: dict[str, Any]) -> list[tuple[int, int]]:
    """Read the route the plate was rendered with, and check it against the manifest.

    Args:
        metadata: Source VBVR metadata.
        manifest: The plate's render manifest.

    Returns:
        The route's cells, start to goal inclusive.

    Raises:
        RuntimeError: If the recorded route disagrees with the manifest's verification
            block, i.e. this metadata is not the one that produced the plate.
    """
    objects = {item["symbol"]: item for item in metadata["parameters"]["objects"]}
    path = [(int(point[0]), int(point[1])) for point in objects["path"]["positions"]]
    expected = int(manifest["verification"]["path_length"])
    if len(path) != expected:
        raise RuntimeError(
            f"metadata carries a {len(path)}-cell route but the manifest records {expected}; "
            "this metadata did not produce that plate"
        )
    final_cell = list(manifest["verification"]["computed_final_cell"])
    if list(path[-1]) != final_cell:
        raise RuntimeError(f"route ends at {list(path[-1])}, manifest records {final_cell}")
    return path


def build_timeline(path_length: int, frame_count: int, fps: int) -> list[int]:
    """Reproduce build_o39's frame-to-path-index schedule.

    Args:
        path_length: Number of cells in the route.
        frame_count: Frames in the clip.
        fps: Clip frame rate.

    Returns:
        One path index per frame; -1 means the agent is still holding on the start cell.
    """
    initial_hold = int(fps * INITIAL_HOLD_SECONDS)
    final_hold = int(fps * FINAL_HOLD_SECONDS)
    available = TIMELINE_BUDGET_FRAMES - initial_hold - final_hold
    frames_per_step = max(1, available // path_length)
    actual = initial_hold + frames_per_step * path_length + final_hold
    if actual > TIMELINE_BUDGET_FRAMES:
        frames_per_step = 1
        remaining = TIMELINE_BUDGET_FRAMES - path_length
        initial_hold = max(1, int(remaining * 0.4))
        final_hold = max(1, remaining - initial_hold)
    timeline: list[int] = [-1] * initial_hold
    for index in range(path_length):
        timeline.extend([index] * frames_per_step)
    timeline.extend([path_length - 1] * final_hold)
    return (timeline + [path_length - 1] * frame_count)[:frame_count]


def segment_heading(source: Sequence[int], target: Sequence[int], size: int) -> float:
    """Heading of a path segment, in radians measured from +X.

    Derived through grid_to_world rather than from the row/column indices directly, so the
    projection used here is by construction the one the plate was rendered with.

    Args:
        source: Cell being left.
        target: Cell being entered.
        size: Grid dimension.

    Returns:
        The heading in radians.
    """
    source_x, source_y = rrv.grid_to_world(source, size)
    target_x, target_y = rrv.grid_to_world(target, size)
    return math.atan2(target_y - source_y, target_x - source_x)


def unwrap(headings: Sequence[float]) -> list[float]:
    """Remove 2*pi discontinuities from a heading sequence.

    Cycles interpolates the keyframed rotation across the shutter interval.  A raw atan2
    heading can jump from +pi to -pi between two frames, and the interpolation then spins
    the vehicle the long way round through an entire turn during a single exposure, which
    smears the agent into a ring.  Accumulating the shortest signed delta instead keeps
    every consecutive pair within pi.

    Args:
        headings: Raw headings in radians.

    Returns:
        The unwrapped headings, same length.
    """
    result: list[float] = []
    previous = 0.0
    for index, heading in enumerate(headings):
        if index == 0:
            previous = heading
        else:
            delta = heading - previous
            delta = (delta + math.pi) % (2.0 * math.pi) - math.pi
            previous = previous + delta
        result.append(previous)
    return result


def frame_headings(
    path: Sequence[Sequence[int]], size: int, timeline: Sequence[int]
) -> list[float]:
    """Heading for every clip frame, unwrapped.

    The vehicle's long axis is +X (the body is cell * 0.42 in x against cell * 0.30 in y),
    so the heading is exactly the yaw applied to the agent root.  While the schedule holds
    on the start cell the first move's heading is used, so the agent is already pointing
    down its route at frame 0 rather than at an arbitrary direction.

    Args:
        path: Route cells.
        size: Grid dimension.
        timeline: Path index per frame, -1 while holding on the start.

    Returns:
        One heading in radians per frame.
    """
    opening = segment_heading(path[0], path[1], size) if len(path) > 1 else 0.0
    per_index = [opening]
    for index in range(1, len(path)):
        per_index.append(segment_heading(path[index - 1], path[index], size))
    return unwrap([per_index[max(index, 0)] for index in timeline])


def set_module_globals(args: argparse.Namespace, manifest: dict[str, Any]) -> None:
    """Point the imported renderer at the plate's camera, lighting and geometry settings.

    Args:
        args: Parsed CLI arguments.
        manifest: The plate's render manifest.

    Raises:
        RuntimeError: If the plate was not rendered with an orthographic camera, or the
            HDRI it was lit by cannot be found under the supplied root.
    """
    renderer = manifest["renderer"]
    lighting = renderer["lighting"]
    camera = renderer["camera"]
    variant = manifest["variant_id"]
    if camera.get("mode") != "ortho":
        raise RuntimeError(
            f"plate camera mode is {camera.get('mode')!r}; the agent layer only aligns "
            "with an orthographic plate"
        )
    rrv.CAMERA.mode = "ortho"
    rrv.CAMERA.scene_detail = camera.get("scene_detail", "real")
    rrv.CAMERA.family = manifest["family"]
    manifest_hdri_root = Path(lighting["hdri_root"]) if lighting.get("hdri_root") else None
    manifest_pbr_root = Path(lighting["pbr_root"]) if lighting.get("pbr_root") else None
    hdri_root = args.hdri_root or manifest_hdri_root
    pbr_root = args.pbr_root or manifest_pbr_root
    rrv.LIGHTING.hdri_root = hdri_root
    rrv.LIGHTING.pbr_root = pbr_root
    rrv.LIGHTING.hdri_strength = float(lighting["hdri_strength"])
    rrv.LIGHTING.key_energy = float(lighting["key_energy"])
    # setup_world_hdri falls back to a flat world with a WARNING when the map is missing.
    # For a layer that has to match a plate's lighting exactly that fallback is silent
    # corruption, so refuse it here instead.
    expected_hdri = rrv.HDRI_FOR_VARIANT.get(variant)
    if expected_hdri != renderer.get("hdri"):
        raise RuntimeError(
            f"variant {variant} maps to HDRI {expected_hdri!r} but the plate recorded "
            f"{renderer.get('hdri')!r}"
        )
    if expected_hdri is not None:
        if hdri_root is None or not (Path(hdri_root) / expected_hdri).is_file():
            raise RuntimeError(
                f"HDRI {expected_hdri} not found under {hdri_root}; the layer would be lit "
                "by a flat world and would not match the plate"
            )
    # main() sets REAL_GEOMETRY from its own --real-geometry store_true flag; it is NOT
    # derived from --scene-detail, and the manifest does not record it.  Mirror that
    # exactly.  For O-39 the flag only swaps the maize-plant wall template, which the
    # agent layer never builds, so this is set for parity rather than for effect.
    rrv.REAL_GEOMETRY = bool(args.real_geometry or renderer.get("real_geometry", False))


def configure_render(args: argparse.Namespace, manifest: dict[str, Any]) -> list[str]:
    """Apply the plate's render settings, then the agent layer's transparency overrides.

    Args:
        args: Parsed CLI arguments.
        manifest: The plate's render manifest.

    Returns:
        The Cycles devices that were enabled.

    Raises:
        RuntimeError: If the plate was not rendered in Cycles, was not square, or the
            bounce budget cannot be reproduced.
    """
    renderer = manifest["renderer"]
    if renderer.get("engine") != "CYCLES":
        raise RuntimeError(
            f"plate engine is {renderer.get('engine')!r}; shadow catchers and a transparent "
            "film need Cycles"
        )
    width, height = (int(value) for value in renderer["resolution"])
    if width != height:
        raise RuntimeError(f"non-square plate resolution {width}x{height} is not supported")
    samples = args.samples or int(renderer["samples"])
    device = args.device or str(renderer.get("requested_device", "cuda"))
    # Reuse the main renderer's configuration wholesale: it carries the bounce budget, the
    # denoiser selection and -- importantly -- the guard that refuses to fall back to CPU
    # when a GPU backend enables nothing.
    enabled_devices = rrv.configure_render(
        argparse.Namespace(resolution=width, engine="cycles", samples=samples, device=device)
    )
    scene = bpy.context.scene
    bounces = renderer.get("bounces", {})
    actual = {
        "max": scene.cycles.max_bounces,
        "diffuse": scene.cycles.diffuse_bounces,
        "glossy": scene.cycles.glossy_bounces,
        "transmission": scene.cycles.transmission_bounces,
    }
    mismatched = {
        key: {"plate": value, "layer": actual[key]}
        for key, value in bounces.items()
        if key in actual and actual[key] != value
    }
    if mismatched:
        raise RuntimeError(f"bounce budget differs from the plate: {mismatched}")

    scene.view_settings.view_transform = renderer.get("view_transform", "AgX")
    try:
        scene.view_settings.look = renderer.get("view_look", "AgX - Medium High Contrast")
    except TypeError:
        # Older Blender builds name the looks without the transform prefix.  Same handling
        # as rrv.configure_render, so the layer tone-maps the way the plate did.
        scene.view_settings.look = "Medium High Contrast"
    scene.render.image_settings.color_depth = str(renderer.get("color_depth", "8"))

    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = True
    scene.render.use_file_extension = True

    scene.render.use_motion_blur = bool(renderer.get("motion_blur", False))
    scene.cycles.motion_blur_position = "CENTER"
    scene.render.motion_blur_shutter = float(renderer.get("shutter", 0.5))

    scene.frame_start = 1
    scene.frame_end = int(renderer["frame_count"])
    return enabled_devices


def leave_alpha_conversion_to_the_png_writer() -> None:
    """Write the render result untouched, because PNG already carries straight alpha.

    Cycles renders a transparent film as PREMULTIPLIED alpha, so it is tempting to insert
    an Alpha Convert (CompositorNodePremulKey, PREMUL_TO_STRAIGHT) node before the
    Composite output.  That is wrong here, and it was in this file until it was measured:
    Blender's 8-bit PNG writer already unassociates alpha on the way out -- it saves
    through OIIO with ``oiio:UnassociatedAlpha = 1``, and the float-to-byte conversion
    feeding it predivides when the buffer's alpha affects RGB.  The file is therefore
    straight before any node exists, and adding the node divides colour by coverage a
    SECOND time, blowing out the vehicle's antialiased rim and the soft edge of its
    shadow.  A double unpremultiply is exactly as wrong as none.

    The compositor is left disabled so the render result reaches the writer unmodified.
    """
    bpy.context.scene.use_nodes = False


def add_shadow_catcher_ground(variant: str, texture: Path) -> tuple[list[bpy.types.Object], float]:
    """Build the plate's real ground and turn it into a shadow catcher.

    The ground is built for real, with its scanned tilled-earth material, so the vehicle
    picks up the correct bounce light off it -- a matte grey proxy would give the underside
    of the quad the wrong colour.  Marking it a shadow catcher then makes Cycles render it
    transparent everywhere except where shadow falls, which is precisely the contact
    shadow that has to composite over the photoreal plate.

    Args:
        variant: Variant id, selecting the surface material.
        texture: Fallback base-colour image.

    Returns:
        The ground objects, and the world z of their top face.

    Raises:
        RuntimeError: If the call created no objects to mark.
    """
    before = set(bpy.context.scene.objects)
    rrv.add_ground(variant, texture, span=40.0)
    created = [obj for obj in bpy.context.scene.objects if obj not in before]
    if not created:
        raise RuntimeError("add_ground created no objects; nothing to mark as a shadow catcher")
    top = -math.inf
    for obj in created:
        obj.is_shadow_catcher = True
        for corner in obj.bound_box:
            top = max(top, (obj.matrix_world @ Vector(tuple(corner))).z)
    logger.info("shadow catcher: %d object(s), top face at z=%.4f", len(created), top)
    return created, top


def rut_material(alpha: float) -> bpy.types.Material:
    """Build the disturbed-soil material the tyre ruts are cut from.

    Semi-transparent on purpose: composited over the plate at partial alpha the rut
    DARKENS the photoreal earth underneath instead of replacing it with a flat stripe, so
    the plate's own grain still shows through the track.  A world-space noise texture
    drives the alpha so the edges break up and consecutive ruts do not repeat -- object or
    generated coordinates would give every box an identical pattern.

    Args:
        alpha: Peak alpha where the noise is strongest.

    Returns:
        The material.
    """
    material = rrv.mat_principled(
        "tyre_rut_soil", RUT_SOIL_RGB, roughness=RUT_ROUGHNESS, alpha=alpha
    )
    tree = material.node_tree
    bsdf = tree.nodes.get("Principled BSDF")
    geometry = tree.nodes.new("ShaderNodeNewGeometry")
    geometry.location = (-900, -200)
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.location = (-700, -200)
    noise.inputs["Scale"].default_value = RUT_NOISE_SCALE
    noise.inputs["Detail"].default_value = RUT_NOISE_DETAIL
    noise.inputs["Roughness"].default_value = RUT_NOISE_ROUGHNESS
    coverage = tree.nodes.new("ShaderNodeMapRange")
    coverage.location = (-500, -200)
    coverage.clamp = True
    coverage.inputs["From Min"].default_value = 0.30
    coverage.inputs["From Max"].default_value = 0.72
    coverage.inputs["To Min"].default_value = alpha * 0.30
    coverage.inputs["To Max"].default_value = alpha
    tree.links.new(geometry.outputs["Position"], noise.inputs["Vector"])
    tree.links.new(noise.outputs["Fac"], coverage.inputs["Value"])
    tree.links.new(coverage.outputs["Result"], bsdf.inputs["Alpha"])
    return material


def build_ruts(
    path: Sequence[Sequence[int]],
    size: int,
    ground_top_z: float,
    material: bpy.types.Material,
    timeline: Sequence[int],
) -> tuple[list[bpy.types.Object], int, int]:
    """Lay a pair of tyre ruts under every path segment, revealed as the agent drives.

    Each pair is keyframed hidden until the frame the vehicle ENTERS the segment's
    destination cell, then stays visible for the rest of the clip -- so the track builds up
    behind the agent instead of being present from frame 0.  Visibility is keyed with
    CONSTANT interpolation; anything else fades a rut in over several frames.

    Args:
        path: Route cells.
        size: Grid dimension.
        ground_top_z: World z of the ground's top face, so the ruts sit ON it.
        material: Shared rut material.
        timeline: Path index per frame.

    Returns:
        The rut objects, the number of segments given a pair, and the number of pairs
        whose reveal frame fell outside the clip.
    """
    cell = rrv.WORLD_SIZE / size
    width = cell * RUT_WIDTH_CELLS
    offset = cell * RUT_OFFSET_CELLS
    z = ground_top_z + RUT_HEIGHT_ABOVE_GROUND
    ruts: list[bpy.types.Object] = []
    never_revealed = 0
    for index in range(len(path) - 1):
        source_x, source_y = rrv.grid_to_world(path[index], size)
        target_x, target_y = rrv.grid_to_world(path[index + 1], size)
        heading = math.atan2(target_y - source_y, target_x - source_x)
        length = math.hypot(target_x - source_x, target_y - source_y)
        centre = ((source_x + target_x) / 2.0, (source_y + target_y) / 2.0)
        # The vehicle is at path[index + 1] on the first frame the timeline reaches that
        # index; ">=" rather than "==" so a truncated schedule that skips an index still
        # reveals the rut rather than silently dropping it.
        reveal = next((frame for frame, value in enumerate(timeline) if value >= index + 1), None)
        if reveal is None:
            never_revealed += 1
        for side, label in ((1.0, "l"), (-1.0, "r")):
            # Forward is (cos h, sin h), so the left-hand normal is (-sin h, cos h); the
            # two ruts straddle it at the wheel spacing.
            lateral = (-math.sin(heading) * offset * side, math.cos(heading) * offset * side)
            rut = rrv.add_box(
                f"tyre_rut_{index:03d}_{label}",
                (centre[0] + lateral[0], centre[1] + lateral[1], z),
                # Overlap the neighbours by one rut width so a 90-degree turn does not
                # leave a notch of clean soil at the cell centre where two ruts meet.
                (length + width, width, RUT_THICKNESS),
                material,
                bevel=0.0,
            )
            rut.rotation_euler = (0.0, 0.0, heading)
            # A rut is a mark IN the ground, not an object above it.  Letting these
            # millimetre-thick slabs cast shadows would stamp a second, offset stripe onto
            # the shadow catcher and read as a doubled track.
            try:
                rut.visible_shadow = False
            except AttributeError as exc:  # Blender builds differ on ray-visibility flags.
                logger.warning("visible_shadow unavailable on %s: %s", rut.name, exc)
            _key_reveal(rut, reveal)
            ruts.append(rut)
    return ruts, len(path) - 1, never_revealed


def _key_reveal(obj: bpy.types.Object, reveal_frame: int | None) -> None:
    """Keyframe an object hidden until a frame, then visible for the rest of the clip.

    Both hide_render and hide_viewport are keyed: the render flag is what Cycles reads,
    the viewport flag is what the dependency graph reads, and keying only one leaves the
    object half-present.

    Args:
        obj: Object to key.
        reveal_frame: Zero-based clip frame at which it appears, or None to keep it hidden
            for the whole clip.
    """
    steps: list[tuple[bool, int]] = [(True, 1)]
    if reveal_frame is not None:
        # Blender frames are 1-based; a rut revealed on clip frame 0 is simply never
        # hidden, so its single key overwrites the one above at the same frame.
        steps.append((False, max(1, reveal_frame + 1)))
    for hidden, frame in steps:
        obj.hide_render = hidden
        obj.hide_viewport = hidden
        obj.keyframe_insert(data_path="hide_render", frame=frame)
        obj.keyframe_insert(data_path="hide_viewport", frame=frame)
    # CONSTANT, or a rut fades up over the frames between the two keys instead of
    # appearing the instant the wheel reaches the cell.
    _set_interpolation(obj, "CONSTANT")


def _set_interpolation(obj: bpy.types.Object, interpolation: str) -> None:
    """Force one interpolation mode across every f-curve on an object.

    Args:
        obj: Animated object.
        interpolation: Blender keyframe interpolation name.
    """
    action = obj.animation_data.action if obj.animation_data else None
    if action is None:
        return
    for curve in action.fcurves:
        for point in curve.keyframe_points:
            point.interpolation = interpolation


def keyframe_agent(
    root: bpy.types.Object,
    path: Sequence[Sequence[int]],
    size: int,
    timeline: Sequence[int],
    headings: Sequence[float],
) -> None:
    """Keyframe the agent's position and yaw on every frame.

    Cycles derives motion blur by sampling animated transforms inside the shutter
    interval, so imperatively posing the object before each render would leave nothing to
    sample and the blur would silently do nothing.  Keying both location and rotation on
    every frame, with LINEAR interpolation, gives the shutter a real transform to sweep --
    which is what makes the vehicle read as moving rather than as a stack of stamps.

    Args:
        root: The agent's parent empty.
        path: Route cells.
        size: Grid dimension.
        timeline: Path index per frame, -1 while holding on the start.
        headings: Unwrapped heading per frame.
    """
    scene = bpy.context.scene
    for frame, index in enumerate(timeline):
        cell = path[0] if index < 0 else path[index]
        x, y = rrv.grid_to_world(cell, size)
        # frame_set first: it re-evaluates the animation system and would otherwise
        # overwrite the pose just computed with the value read back from the curves
        # written on earlier frames.
        scene.frame_set(frame + 1)
        root.location = (x, y, 0.0)
        root.rotation_euler = (0.0, 0.0, headings[frame])
        root.keyframe_insert(data_path="location", frame=frame + 1)
        root.keyframe_insert(data_path="rotation_euler", frame=frame + 1)
    _set_interpolation(root, "LINEAR")


def verify_camera(manifest: dict[str, Any], tolerance: float) -> None:
    """Refuse to render if the camera does not reproduce the plate's.

    A silent camera mismatch shifts the vehicle relative to the maze it is solving, which
    is an answer-affecting defect rather than a cosmetic one: the agent would be shown
    driving through corn.

    Args:
        manifest: The plate's render manifest.
        tolerance: Allowed absolute deviation.

    Raises:
        RuntimeError: If the camera type, matrix or orthographic scale disagree.
    """
    renderer = manifest["renderer"]
    camera = bpy.context.scene.camera
    if camera is None or camera.data.type != "ORTHO":
        raise RuntimeError("no orthographic camera in the scene")
    expected_matrix = [[float(value) for value in row] for row in renderer["camera_matrix_world"]]
    actual_matrix = [[float(value) for value in row] for row in camera.matrix_world]
    worst = max(
        abs(actual - expected)
        for expected_row, actual_row in zip(expected_matrix, actual_matrix)
        for expected, actual in zip(expected_row, actual_row)
    )
    if worst > tolerance:
        raise RuntimeError(
            f"camera matrix differs from the plate by {worst:.6g} (> {tolerance:g}); "
            f"expected {expected_matrix}, got {actual_matrix}"
        )
    expected_scale = float(renderer["ortho_scale"])
    delta = abs(camera.data.ortho_scale - expected_scale)
    if delta > tolerance:
        raise RuntimeError(
            f"ortho_scale is {camera.data.ortho_scale!r}, plate recorded {expected_scale!r}"
        )
    logger.info(
        "camera verified against the plate: ortho_scale=%.6f, worst matrix delta=%.3g",
        camera.data.ortho_scale,
        worst,
    )


def render_frames(output_dir: Path, frame_count: int, max_frames: int = 0) -> None:
    """Render every clip frame to a zero-based agent_%04d.png.

    Args:
        output_dir: Destination directory.
        frame_count: Frames in the clip.
        max_frames: Render only this many frames when positive, for a smoke test.

    Raises:
        RuntimeError: If Blender did not write an expected file.
    """
    scene = bpy.context.scene
    if max_frames > 0:
        frame_count = min(frame_count, max_frames)
        logger.warning(
            "SMOKE TEST: rendering %d frames only; this layer is NOT compositable", frame_count
        )
    for frame_index in range(frame_count):
        # Blender frames are 1-based and every keyframe above was written at frame + 1;
        # the FILENAME stays zero-based because that is what the compositor indexes by.
        scene.frame_set(frame_index + 1)
        scene.render.filepath = str(output_dir / f"agent_{frame_index:04d}")
        bpy.ops.render.render(write_still=True)
        written = output_dir / f"agent_{frame_index:04d}.png"
        if not written.is_file():
            raise RuntimeError(f"Blender reported success but did not write {written}")
        if frame_index % 10 == 0 or frame_index == frame_count - 1:
            logger.info("rendered %d/%d frames", frame_index + 1, frame_count)
    # A shorter re-run into a populated directory leaves the tail of the previous render
    # behind, and the compositor indexes by filename -- it would happily read those stale
    # frames as this clip's ending.
    stale = sorted(
        path.name
        for path in output_dir.glob("agent_*.png")
        if path.stem[len("agent_") :].isdigit() and int(path.stem[len("agent_") :]) >= frame_count
    )
    if stale:
        logger.warning("%d stale frame(s) left from an earlier run: %s", len(stale), stale[:5])


def main() -> None:
    """Render the O-39 agent layer described by the CLI arguments."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    args = parse_args()
    manifest = json.loads(args.manifest.read_text())
    metadata = json.loads(args.metadata.read_text())
    renderer = manifest["renderer"]
    family = manifest["family"]
    if family != FAMILY:
        raise RuntimeError(f"this renderer builds {FAMILY}'s agent, manifest says {family}")
    variant = manifest["variant_id"]
    resolution = int(renderer["resolution"][0])
    frame_count = int(renderer["frame_count"])
    fps = int(renderer["fps"])
    if fps != rrv.FPS:
        logger.warning("plate fps %d differs from the renderer's FPS %d", fps, rrv.FPS)

    size = int(metadata["parameters"]["grid_size"])
    if size != int(manifest["verification"]["grid_size"]):
        raise RuntimeError("metadata grid size disagrees with the manifest")
    verify_grid_axes(size)
    path = recover_path(metadata, manifest)
    timeline = build_timeline(len(path), frame_count, fps)
    headings = frame_headings(path, size, timeline)
    logger.info(
        "route: %d cells, %s -> %s; timeline holds %d frames before the first move",
        len(path),
        path[0],
        path[-1],
        timeline.count(-1),
    )

    texture = args.assets_root / rrv.TEXTURE_FOR_VARIANT[variant]
    if not texture.is_file():
        raise RuntimeError(f"surface texture not found: {texture}")
    if texture.name != Path(manifest["texture"]).name:
        raise RuntimeError(
            f"texture {texture.name} is not the {Path(manifest['texture']).name} the plate used"
        )

    set_module_globals(args, manifest)
    rrv.reset_scene()
    enabled_devices = configure_render(args, manifest)
    logger.info("cycles devices: %s", enabled_devices or ["default/cpu"])

    ground, ground_top_z = add_shadow_catcher_ground(variant, texture)
    rrv.setup_camera_and_lights(variant=variant, ortho_scale=float(renderer["ortho_scale"]))
    verify_camera(manifest, args.camera_tolerance)

    cell = rrv.WORLD_SIZE / size
    # Rebuilt verbatim from build_o39, names included.  These are the two materials the
    # plate's vehicle was shaded with -- the body is faintly emissive -- and the layer has
    # to land on top of a frame that already shows that exact object.
    red = rrv.mat_principled(
        "goal_red", (215, 38, 38), roughness=0.4, emission=(180, 20, 20), emission_strength=0.8
    )
    dark = rrv.mat_principled("vehicle_dark", (35, 40, 45), roughness=0.35, metallic=0.6)
    vehicle = rrv.build_o39_vehicle(variant, cell, red, dark)
    root = bpy.data.objects.new("navigation_agent_root", None)
    bpy.context.collection.objects.link(root)
    for obj in vehicle:
        obj.parent = root
    if args.hide_vehicle:
        # Cast the shadow, photograph nothing. The plate's vehicle is a photoreal tractor
        # an image editor painted; ours is what build_o39 actually builds -- a bevelled red
        # box on four flat discs, faintly emissive, with metallic wheels that mirror an
        # overcast sky. Rendering it faithfully and compositing it over a photoreal field
        # replaces a convincing tractor with a pale toy, which is a step backwards from the
        # sprite it was meant to beat. So the body is hidden from camera rays while its
        # shadow rays are left alone: Blender contributes the contact shadow and the ruts,
        # which is what the sprite could never have, and the plate keeps supplying the
        # vehicle's appearance. Rotating that sprite is exact rather than approximate here,
        # because the camera is orthographic and straight down -- an in-plane rotation is
        # precisely what a vehicle turning beneath it does.
        for obj in vehicle:
            try:
                obj.visible_camera = False
            except AttributeError as exc:  # pragma: no cover - depends on the Blender build
                logger.warning("visible_camera unavailable on %s: %s", obj.name, exc)
    logger.info(
        "agent: %d mesh part(s) on %s (visible to camera: %s)",
        len(vehicle),
        root.name,
        not args.hide_vehicle,
    )

    ruts: list[bpy.types.Object] = []
    rut_pairs = 0
    never_revealed = 0
    if not args.no_ruts:
        ruts, rut_pairs, never_revealed = build_ruts(
            path, size, ground_top_z, rut_material(args.rut_alpha), timeline
        )
        logger.info(
            "ruts: %d objects over %d segments (%d never revealed)",
            len(ruts),
            rut_pairs,
            never_revealed,
        )
        if never_revealed:
            logger.warning(
                "%d rut pairs never appear; the clip is shorter than the route", never_revealed
            )

    keyframe_agent(root, path, size, timeline, headings)
    leave_alpha_conversion_to_the_png_writer()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    render_frames(args.output_dir, frame_count, args.max_frames)

    report = AgentLayerReport(
        family=family,
        variant_id=variant,
        sample_index=int(manifest.get("sample_index", 0)),
        frame_count=frame_count,
        fps=fps,
        resolution=resolution,
        ortho_scale=float(bpy.context.scene.camera.data.ortho_scale),
        samples=int(bpy.context.scene.cycles.samples),
        shutter=float(bpy.context.scene.render.motion_blur_shutter),
        motion_blur=bool(bpy.context.scene.render.use_motion_blur),
        path_length=len(path),
        headings=list(headings),
        ruts_enabled=not args.no_ruts,
        vehicle_visible=not args.hide_vehicle,
        rut_alpha=float(args.rut_alpha),
        rut_pairs=rut_pairs,
        rut_count=len(ruts),
        rut_pairs_never_revealed=never_revealed,
        ground_top_z=ground_top_z,
        source={
            "family": family,
            "sample_index": manifest.get("sample_index"),
            "variant_id": variant,
            "source_metadata_sha256": manifest.get("source_metadata_sha256"),
            "source_parameter_hash": manifest.get("source_parameter_hash"),
            "texture_sha256": manifest.get("texture_sha256"),
            "grid_sha256": manifest["verification"].get("grid_sha256"),
            "grid_size": manifest["verification"].get("grid_size"),
            "path_length": manifest["verification"].get("path_length"),
            "computed_final_cell": manifest["verification"].get("computed_final_cell"),
            "shadow_catcher_objects": [obj.name for obj in ground],
        },
        blender_version=bpy.app.version_string,
        enabled_devices=enabled_devices,
    )
    sidecar = args.output_dir / "agent_layer.json"
    sidecar.write_text(json.dumps(report.to_dict(), indent=2) + "\n")
    logger.info("wrote %d frames and %s", frame_count, sidecar)


if __name__ == "__main__":
    main()
