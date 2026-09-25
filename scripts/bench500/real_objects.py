#!/usr/bin/env python3
"""Procedural real objects for the bench500 real-v2 staging layer (SPEC sections 1, 4.3; D11, D15).

Every object here is an :class:`archetypes.Archetype` registered under ``proc:<key>`` (D15: one
registry, one build path), composed from the v1 primitives plus at most a few features (studs,
finger holes, trims, a number spot), so the v1 engine drives it exactly like a ``stone_puck``:
footprint from the layer, centroid ray compensation for solids (D3), paint-order stacking for
flat items, the emissive-ink path for lights and ``decal_paint`` for marks. Two invariants the
tests and the Blender smoke check enforce:

* **Nothing leaves the footprint** at any resolution -- the widest band of a solid *is* the disc
  or rect the state gave (the v1 ``_Cylinder`` rule, SPEC D2), so the silhouette gate keeps its
  exact bar.
* **Every part carries the element's ``pass_index``** (PILOT invariant): studs, trims, finger
  holes and carriers are either faces of the primary mesh or ``Part`` objects of role
  ``primary`` parented to it with ``matrix_parent_inverse``; nothing hidden survives a build
  (boolean cutters are baked through the depsgraph and deleted).

Engine seams: a plan binding whose ``archetype`` is ``proc:<key>`` resolves through
``archetypes.resolve``; the v2 compiler may pass ``presentation.real = {size_m, camera,
descriptor, carrier, predicted_delta_l, predicted_de00}`` and each builder reads it through
:func:`real_params` (falling back to the catalogue's nominal size and the mapping's view).
:func:`build` is the standalone per-object entry point the engine's ``model:``/``proc:`` loader
can call without a plan. This module imports ``bpy`` and only runs inside Blender.
"""

from __future__ import annotations

import logging
import math
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any, Callable, Sequence

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
for _path in (HERE, HERE.parent / "themes"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import archetypes as arch  # noqa: E402
import engine_geometry as eg  # noqa: E402
import real_object_shapes as shapes  # noqa: E402
import rich_geometry as rg  # noqa: E402

logger = logging.getLogger(__name__)

PROC_PREFIX = shapes.PROC_PREFIX
# Emissive ink strength of a ``light`` when the plan's presentation carries none: the
# compiler's own default (interface doc section 4, "Answer marks": emissive, strength 1.5).
LIGHT_EMISSION = 1.5
# A flat item is sub-pixel thick: thick enough to sit above the ground without z-fighting,
# thin enough that a card never reads as a block from an oblique camera.
FLAT_DEPTH_PX = 0.75
HOLE_RGB = (16, 16, 18)
GLASS_RGB = (34, 44, 54)
TYRE_RGB = (26, 26, 28)
TRIM_RGB = (188, 192, 198)
BUMPER_RGB = (52, 54, 58)
DOUGH_RGB = (206, 158, 96)
FOAM_BACKING_RGB = (38, 36, 34)
SIGN_BACK_RGB = (122, 124, 128)
SPOT_RGB = (236, 232, 222)


# --------------------------------------------------------------------------------------------
# Lifted from scripts/themes/render_real_variants_blender.py (copied, not imported: the source
# is a 10k-line script whose ``rgb()`` divides by 255 without linearising -- PILOT fix_on_lift)
# --------------------------------------------------------------------------------------------


def srgb(values: Sequence[float], alpha: float = 1.0) -> tuple[float, float, float, float]:
    """sRGB 0-255 to a linear RGBA socket value (the corrected ``rr.rgb``)."""
    r, g, b = shapes.srgb_to_linear(values)
    return (r, g, b, float(alpha))


def mat_principled(
    name: str,
    color: Sequence[float],
    *,
    roughness: float = 0.55,
    metallic: float = 0.0,
    transmission: float = 0.0,
    alpha: float = 1.0,
    emission: Sequence[float] | None = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    """``rr.mat_principled`` with the colour converted sRGB -> linear."""
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    material.diffuse_color = srgb(color, alpha)
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = srgb(color, alpha)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
    if emission is not None:
        bsdf.inputs["Emission Color"].default_value = srgb(emission)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    if alpha < 1.0:
        material.surface_render_method = "DITHERED"
    return material


def assign_material(obj: bpy.types.Object, material: bpy.types.Material) -> None:
    """Append a material slot."""
    if obj.data and hasattr(obj.data, "materials"):
        obj.data.materials.append(material)


def _new_mesh_object(
    name: str, verts: np.ndarray, faces: Sequence[Sequence[int]], *, smooth: bool = False
) -> bpy.types.Object:
    """Object from numpy geometry, linked to the scene collection (no ``bpy.ops``)."""
    mesh = arch.make_mesh(name, verts, faces, smooth=smooth)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def add_box(
    name: str,
    location: Sequence[float],
    size: Sequence[float],
    material: bpy.types.Material,
    *,
    bevel: float = 0.05,
) -> bpy.types.Object:
    """``rr.add_box`` built from geometry rather than ``bpy.ops`` (context-free in ``-b``)."""
    verts, faces = shapes.box_geometry((0.0, 0.0, 0.0), size)
    obj = _new_mesh_object(name, verts, faces)
    obj.location = tuple(float(v) for v in location)
    assign_material(obj, material)
    if bevel > 0:
        modifier = obj.modifiers.new("soft_edges", "BEVEL")
        modifier.width = bevel
        modifier.segments = 3
        modifier.use_clamp_overlap = True
    return obj


def add_cylinder(
    name: str,
    location: Sequence[float],
    radius: float,
    depth: float,
    material: bpy.types.Material,
    *,
    vertices: int = 48,
) -> bpy.types.Object:
    """``rr.add_cylinder``: axis along the local z, centred, with rr's soft-edge bevel."""
    verts, faces = arch.cylinder_geometry(radius, depth, vertices)
    verts[:, 2] -= depth / 2.0
    obj = _new_mesh_object(name, verts, faces)
    obj.location = tuple(float(v) for v in location)
    assign_material(obj, material)
    modifier = obj.modifiers.new("soft_edges", "BEVEL")
    modifier.width = min(radius * 0.14, depth * 0.2)
    modifier.segments = 3
    modifier.use_clamp_overlap = True
    return obj


def add_sphere(
    name: str,
    location: Sequence[float],
    radius: float,
    material: bpy.types.Material,
    *,
    scale: Sequence[float] = (1.0, 1.0, 1.0),
) -> bpy.types.Object:
    """``rr.add_sphere``: a smooth UV sphere centred at ``location``."""
    verts, faces = arch.sphere_geometry(radius, 40, 24)
    verts[:, 2] -= radius
    obj = _new_mesh_object(name, verts, faces, smooth=True)
    obj.location = tuple(float(v) for v in location)
    obj.scale = tuple(float(v) for v in scale)
    assign_material(obj, material)
    return obj


def lego_material(
    name: str, colour: Sequence[int], *, transmissive: bool = False
) -> bpy.types.Material:
    """Moulded ABS: roughness 0.35 and a 0.1 coat (SPEC section 1 catalogue; rr had 0.22)."""
    if transmissive:
        return mat_principled(name, colour, roughness=0.10, transmission=0.86)
    material = mat_principled(name, colour, roughness=shapes.ROUGHNESS_FLOOR)
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = shapes.COAT_MAX
    return material


def add_lego_studs(
    name: str,
    centre: Sequence[float],
    top_z: float,
    span: Sequence[float],
    material: bpy.types.Material,
    pitch: float,
    *,
    max_studs: int = 600,
) -> list[bpy.types.Object]:
    """``rr.add_lego_studs``: studs on the real pitch across a top face (dressing/baseplates).

    rr coarsened the pitch past ``max_studs`` and warned; here the grid is truncated to the
    cap instead so a baseplate's pitch always matches the bricks standing on it -- the one
    proportion that makes the domain read as LEGO -- and a partial edge is a lesser defect
    than a mismatched pitch (rr's own measured O-24 note).
    """
    count_u = max(1, int(round(span[0] / pitch)))
    count_v = max(1, int(round(span[1] / pitch)))
    if count_u * count_v > max_studs:
        logger.warning("%s: %dx%d studs truncated to %d", name, count_u, count_v, max_studs)
    radius = pitch * shapes.LEGO_STUD_RADIUS_RATIO
    height = pitch * shapes.LEGO_STUD_HEIGHT_RATIO
    studs: list[bpy.types.Object] = []
    for iu in range(count_u):
        u = centre[0] - pitch * (count_u - 1) / 2 + pitch * iu
        for iv in range(count_v):
            if len(studs) >= max_studs:
                return studs
            v = centre[1] - pitch * (count_v - 1) / 2 + pitch * iv
            studs.append(
                add_cylinder(
                    f"{name}_stud_{iu}_{iv}",
                    (u, v, top_z + height / 2),
                    radius,
                    height,
                    material,
                    vertices=12,
                )
            )
    return studs


def mat_billiard_ball(
    name: str, color: Sequence[float], *, stripe: bool = False
) -> bpy.types.Material:
    """Phenolic ball: satin 0.35, no coat (D11); rr's white band only on request (``free``).

    rr's version was gloss 0.08 with a 0.9 coat and always striped; a stripe is a pattern on
    an answer surface, so it is off unless a caller building a ``free`` dressing ball asks.
    """
    material = mat_principled(name, color, roughness=shapes.BILLIARD_ROUGHNESS)
    if not stripe:
        return material
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    coord = nodes.new("ShaderNodeTexCoord")
    separate = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coord.outputs["Object"], separate.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = srgb(color)
    ramp.color_ramp.elements[1].position = 0.44
    ramp.color_ramp.elements[1].color = srgb(SPOT_RGB)
    ramp.color_ramp.elements.new(0.56).color = srgb(color)
    band = nodes.new("ShaderNodeMath")
    band.operation = "ADD"
    band.inputs[1].default_value = 0.5
    links.new(separate.outputs["Z"], band.inputs[0])
    links.new(band.outputs["Value"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    return material


def parent_keep(child: bpy.types.Object, parent: bpy.types.Object) -> None:
    """Parent without moving the child (``matrix_parent_inverse`` -- PILOT fix_on_lift)."""
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()


def make_car(
    name: str, color: Sequence[float], length: float, width: float
) -> list[bpy.types.Object]:
    """``rr.make_car``: a top-down-legible car, every part inside the ``length x width`` rect.

    Returns the body first; every other part is parented to it. The paint is a matte wrap
    (D7 / vocabulary: clear coat is a measured hue-drift cause), not rr's 0.35 metallic.
    """
    materials = {
        shapes.CAR_SLOT_PAINT: mat_principled(f"{name}_paint", color, roughness=0.4),
        shapes.CAR_SLOT_GLASS: mat_principled(f"{name}_glass", GLASS_RGB, roughness=0.1),
        shapes.CAR_SLOT_TYRE: mat_principled(f"{name}_tyre", TYRE_RGB, roughness=0.85),
        shapes.CAR_SLOT_TRIM: mat_principled(f"{name}_trim", TRIM_RGB, roughness=0.35),
    }
    objects: list[bpy.types.Object] = []
    for part in shapes.car_layout(length, width):
        if isinstance(part, shapes.Box):
            obj = add_box(
                f"{name}_{part.name}",
                part.centre,
                part.size,
                materials[part.slot],
                bevel=0.03 * length if part.slot == shapes.CAR_SLOT_PAINT else 0.0,
            )
        else:
            verts, faces = shapes.wheel_geometry((0.0, 0.0, 0.0), part.radius, part.width)
            obj = _new_mesh_object(f"{name}_{part.name}", verts, faces)
            obj.location = part.centre
            assign_material(obj, materials[part.slot])
        objects.append(obj)
    for obj in objects[1:]:
        parent_keep(obj, objects[0])
    return objects


from real_objects_base import (  # noqa: E402
    RealObject,
    RealParams,
    RectFit,
    face_centroids,
    face_normals,
    lathe,
    place,
    real_params,
    real_surface,
    rect_of,
    slots_by_height,
    stand_on_edge,
    trim_material,
)

# --------------------------------------------------------------------------------------------
# Solids
# --------------------------------------------------------------------------------------------


class _RealDisc(RealObject):
    """Disc-footprint solids: accept a disc by circularity, as the v1 ``_Disc`` does."""

    def accepts(self, fp):  # noqa: D102
        if fp.area <= 0:
            return "empty footprint"
        circ = fp.circularity()
        if fp.rings and circ < arch.CIRCULARITY_MIN:
            return f"circularity {circ:.2f} < {arch.CIRCULARITY_MIN}"
        return None


class _RealSphere(_RealDisc):
    """A sphere of the footprint radius; ``height_world`` never changes a ball (v1 ``Ball``)."""

    segments = 64
    rings = 32

    def depth(self, fp, spec):  # noqa: D102
        return 2.0 * fp.radius

    def mesh_options(self):  # noqa: D102
        return {"smooth": True}

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        verts, faces = arch.sphere_geometry(depth / 2.0, self.segments, self.rings)
        return verts, faces, None


class BilliardBall(_RealSphere):
    """Phenolic ball, satin 0.35, no coat, no number spot on an answer colour (D11)."""

    key = "billiard_ball"

    def _spot(self, spec: arch.BuildSpec) -> bool:
        # D11 says "no number spot on keep_hue"; a keep_exact ball is an answer surface too
        # (dE00 <= 8 over its pixels), so the spot exists only on a free ball.
        return spec.colour_rule == "free"

    def materials(self, ctx, spec):  # noqa: D102
        shell = real_surface(
            ctx, spec, f"{spec.layer}_billiard", roughness=shapes.BILLIARD_ROUGHNESS, coat_max=0.0
        )
        if not self._spot(spec):
            return [shell]
        return [shell, trim_material(f"{spec.layer}_spot", SPOT_RGB, 0.4)]

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        verts, faces, _ = super().build_mesh(ctx, fp, spec, depth, params)
        if not self._spot(spec):
            return verts, faces, None
        radius = depth / 2.0
        axis, half_angle = shapes.number_spot_axis(params.camera, radius, params.size_m)
        normals = face_centroids(verts, faces) - np.array([0.0, 0.0, radius])
        slots = shapes.cap_faces(normals, axis, half_angle).astype(int).tolist()
        return verts, faces, slots


class PlainBall(_RealSphere):
    """Matte plastic ball, the default colourable sphere for any hue."""

    key = "plain_ball"


class BowlingBall(_RealSphere):
    """Sphere with three finger holes 30 deg off the view axis, baked through the depsgraph.

    The holes are booleans so their walls are real geometry the ID pass sees as the ball; the
    cutters never survive the build -- a hidden cutter returned as a part would have its
    ``hide_render`` keyframed visible by the engine's rigid-track path.
    """

    key = "bowling_ball"

    def materials(self, ctx, spec):  # noqa: D102
        shell = real_surface(ctx, spec, f"{spec.layer}_bowling", roughness=0.35, coat_max=0.0)
        return [shell, trim_material(f"{spec.layer}_holes", HOLE_RGB, 0.9)]

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        radius = depth / 2.0
        verts, faces = arch.sphere_geometry(radius, self.segments, self.rings)
        holes = shapes.finger_holes(radius, size_m=params.size_m)
        return bake_holes(f"{spec.layer}_bowling_bake", verts, faces, radius, holes)


def bake_holes(
    name: str,
    verts: np.ndarray,
    faces: list[list[int]],
    radius: float,
    holes: Sequence[shapes.FingerHole],
) -> tuple[np.ndarray, list[list[int]], list[int]]:
    """Cut cylindrical holes into a sphere resting on ``n = 0`` and return plain geometry.

    Returns:
        ``(verts, faces, material_indices)`` with the hole walls on slot 1.
    """
    shell_mat = bpy.data.materials.new(f"{name}_shell_tmp")
    hole_mat = bpy.data.materials.new(f"{name}_hole_tmp")
    base = _new_mesh_object(name, verts, faces, smooth=True)
    base.data.materials.append(shell_mat)
    cutters = []
    for i, hole in enumerate(holes):
        length = 2.0 * hole.depth
        cv, cf = arch.cylinder_geometry(hole.radius, length, 32)
        cv[:, 2] -= length / 2.0
        cutter = _new_mesh_object(f"{name}_cut_{i}", cv, cf)
        cutter.data.materials.append(hole_mat)
        d = np.asarray(hole.direction, dtype=np.float64)
        cutter.rotation_mode = "QUATERNION"
        cutter.rotation_quaternion = Vector((0.0, 0.0, 1.0)).rotation_difference(Vector(d.tolist()))
        mouth = d * radius  # the cutter is centred on the surface: depth in, depth out
        cutter.location = (float(mouth[0]), float(mouth[1]), float(mouth[2]) + radius)
        modifier = base.modifiers.new(f"hole_{i}", "BOOLEAN")
        modifier.operation = "DIFFERENCE"
        modifier.solver = "EXACT"
        modifier.object = cutter
        if hasattr(modifier, "material_mode"):
            modifier.material_mode = "TRANSFER"
        cutters.append(cutter)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    baked = bpy.data.meshes.new_from_object(base.evaluated_get(depsgraph), depsgraph=depsgraph)
    count = len(baked.vertices)
    out_verts = np.empty(count * 3, dtype=np.float64)
    baked.vertices.foreach_get("co", out_verts)
    out_faces = [list(p.vertices) for p in baked.polygons]
    slots = [int(p.material_index) for p in baked.polygons]
    # Slot 1 is whichever slot the hole material landed in; normalise to shell 0 / hole 1.
    hole_index = next((i for i, m in enumerate(baked.materials) if m == hole_mat), 1)
    slots = [1 if s == hole_index else 0 for s in slots]
    for obj in [base, *cutters]:
        mesh = obj.data
        bpy.data.objects.remove(obj)
        bpy.data.meshes.remove(mesh)
    bpy.data.meshes.remove(baked)
    bpy.data.materials.remove(shell_mat)
    bpy.data.materials.remove(hole_mat)
    return out_verts.reshape(-1, 3), out_faces, slots


class HockeyPuck(_RealDisc):
    """Vulcanised rubber puck: the v1 ``puck`` lathe at the real 25/76 height; rect in side view."""

    key = "hockey_puck"

    def _standing(self, fp: arch.Footprint) -> RectFit | None:
        if fp.mapping.view != "side":
            return None
        return rect_of(fp) if fp.circularity() < arch.CIRCULARITY_MIN else None

    def accepts(self, fp):  # noqa: D102
        if self._standing(fp) is not None:
            return None
        return super().accepts(fp)

    def depth(self, fp, spec):  # noqa: D102
        rect = self._standing(fp)
        if rect is not None:
            return rect.long  # a standing puck's extent along n is its diameter
        return super().depth(fp, spec)

    def mesh_options(self):  # noqa: D102
        return {"smooth": True, "sharp_angle_deg": 35.0}

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        rect = self._standing(fp)
        if rect is not None:
            radius, thickness = rect.long / 2.0, rect.short
            verts, faces = lathe(eg.turned_profile("puck", radius, thickness))
            verts = stand_on_edge(verts, thickness, radius)
            return (
                place(verts, np.subtract(rect.centre, fp.centre), 0.0, None, angle=rect.angle),
                faces,
                None,
            )
        verts, faces = lathe(eg.turned_profile("puck", fp.radius, depth))
        return verts, faces, None


class _RealBox(RealObject):
    """Rect-footprint solids built on the min-area rect (v1 ``Block``), bevel in millimetres."""

    bevel_mm = 2.0

    def accepts(self, fp):  # noqa: D102
        if rect_of(fp) is None:
            return f"rect fill < {arch.RECT_FILL_MIN}"
        return None

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        rect = rect_of(fp)
        verts, faces = arch.extrude_rings([rect.ring() - np.asarray(fp.centre)], 0.0, depth, None)
        return verts, faces, None

    def configure(self, ctx, obj, fp, depth):  # noqa: D102
        super().configure(ctx, obj, fp, depth)
        params = self.current_params(fp)
        arch.add_bevel(
            obj,
            min(self.mm(fp, params, self.bevel_mm), 0.3 * depth, 0.25 * self.short_side(fp)),
            segments=3,
        )


class WoodBlock(_RealBox):
    """Painted wooden block: a cube on a square, a brick on a rect, 2 mm edge bevel."""

    key = "wood_block"


class StageCrate(_RealBox):
    """Road case: laminate body inset under twelve flush aluminium edge extrusions."""

    key = "stage_crate"
    bevel_mm = 4.0

    def materials(self, ctx, spec):  # noqa: D102
        body = real_surface(ctx, spec, f"{spec.layer}_crate", roughness=0.5)
        return [body, trim_material(f"{spec.layer}_crate_trim", TRIM_RGB, 0.35)]

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        rect = rect_of(fp)
        trim = 0.05 * rect.short
        boxes = shapes.crate_layout(rect.long, rect.short, depth, trim)
        verts, faces, owner = arch.concat_geometry(
            [shapes.box_geometry(b.centre, b.size) for b in boxes]
        )
        slots = [boxes[o].slot for o in owner]
        verts = place(verts, np.subtract(rect.centre, fp.centre), 0.0, None, angle=rect.angle)
        return verts, faces, slots


class LegoBrick(_RealBox):
    """Bevelled ABS brick with a stud grid fitted to the rect (SPEC section 1)."""

    key = "lego_brick"
    bevel_mm = 0.3

    def depth(self, fp, spec):  # noqa: D102
        if spec.height_world and spec.height_world > 0:
            return float(spec.height_world)
        params = self.params(fp, spec)
        return max(
            shapes.LEGO_BRICK_HEIGHT_MM * shapes.mm_scale(self.extent(fp), params.size_m),
            self.min_depth_px * fp.k,
        )

    def materials(self, ctx, spec):  # noqa: D102
        return [real_surface(ctx, spec, f"{spec.layer}_abs", roughness=shapes.ROUGHNESS_FLOOR)]

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        rect = rect_of(fp)
        pitch = shapes.LEGO_STUD_PITCH_MM * shapes.mm_scale(rect.short, params.size_m)
        studs = shapes.stud_layout(rect.long, rect.short, pitch)
        pieces = [shapes.box_geometry((0.0, 0.0, depth / 2.0), (rect.long, rect.short, depth))]
        for x, y in studs.positions:
            sv, sf = arch.cylinder_geometry(studs.radius, studs.height, 16)
            sv[:, 0] += x
            sv[:, 1] += y
            sv[:, 2] += depth
            pieces.append((sv, sf))
        verts, faces, _ = arch.concat_geometry(pieces)
        verts = place(verts, np.subtract(rect.centre, fp.centre), 0.0, None, angle=rect.angle)
        return verts, faces, None


class ToyCar(_RealBox):
    """Die-cast car: chassis, cabin, glazing, lamps, four tyres, all inside the rect (D7)."""

    key = "toy_car"
    bevel_mm = 3.0

    def accepts(self, fp):  # noqa: D102
        rect = rect_of(fp)
        if rect is None:
            return f"rect fill < {arch.RECT_FILL_MIN}"
        if rect.long < 1.4 * rect.short:
            return f"aspect {rect.long / rect.short:.2f} < 1.4"
        return None

    def depth(self, fp, spec):  # noqa: D102
        rect = rect_of(fp)
        return max(self.catalogue.height_ratio * rect.long, self.min_depth_px * fp.k)

    def materials(self, ctx, spec):  # noqa: D102
        paint = real_surface(ctx, spec, f"{spec.layer}_paint", roughness=0.4)
        return [
            paint,
            trim_material(f"{spec.layer}_glass", GLASS_RGB, 0.35),
            trim_material(f"{spec.layer}_tyre", TYRE_RGB, 0.85),
            trim_material(f"{spec.layer}_trim", TRIM_RGB, 0.35),
        ]

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        rect = rect_of(fp)
        layout = shapes.car_layout(rect.long, rect.short)
        pieces = []
        for part in layout:
            if isinstance(part, shapes.Box):
                pieces.append(shapes.box_geometry(part.centre, part.size))
            else:
                pieces.append(shapes.wheel_geometry(part.centre, part.radius, part.width))
        verts, faces, owner = arch.concat_geometry(pieces)
        slots = [layout[o].slot for o in owner]
        verts = place(verts, np.subtract(rect.centre, fp.centre), 0.0, None, angle=rect.angle)
        return verts, faces, slots

    def configure(self, ctx, obj, fp, depth):  # noqa: D102
        super().configure(ctx, obj, fp, depth)
        rect = rect_of(fp)
        # The heading rule (SPEC section 4.2 blocked_heading) belongs to the compiler/engine;
        # the geometry's front is +long-axis at this angle, recorded for whoever turns it.
        obj["heading_axis_deg"] = math.degrees(rect.angle) if rect else 0.0


class RobotVacuum(_RealDisc):
    """Round robot: bumper band at the full radius, stepped lid, a sensor turret forward."""

    key = "robot_vacuum"

    def materials(self, ctx, spec):  # noqa: D102
        lid = real_surface(ctx, spec, f"{spec.layer}_lid", roughness=0.45)
        return [lid, trim_material(f"{spec.layer}_bumper", BUMPER_RGB, 0.5)]

    def mesh_options(self):  # noqa: D102
        return {"smooth": True, "sharp_angle_deg": 35.0}

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        radius = fp.radius
        body = lathe(shapes.vacuum_profile(radius, depth))
        tv, tf = arch.cylinder_geometry(0.18 * radius, 0.12 * depth, 32)
        tv[:, 0] += 0.25 * radius
        tv[:, 2] += depth
        verts, faces, owner = arch.concat_geometry([body, (tv, tf)])
        slots = slots_by_height(verts, faces, 0.45 * depth)
        return verts, faces, slots


class PushPin(_RealDisc):
    """Push-pin head (the pin is in the board): flange, waist, domed cap."""

    key = "push_pin"

    def depth(self, fp, spec):  # noqa: D102
        return max(self.catalogue.height_ratio * 2.0 * fp.radius, self.min_depth_px * fp.k)

    def mesh_options(self):  # noqa: D102
        return {"smooth": True, "sharp_angle_deg": 35.0}

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        verts, faces = lathe(shapes.pin_head_profile(fp.radius, depth))
        return verts, faces, None


class _RealTorus(RealObject):
    """Ring-footprint solids: torus radii from the ring and its hole (v1 ``RingHoop``)."""

    default_inner = 0.64
    smooth = True

    def radii(self, fp: arch.Footprint) -> tuple[float, float]:
        """``(major, minor)`` from the ring's outer radius and hole."""
        outer = fp.radius
        hole = fp.hole_area()
        if hole <= 0 and fp.mask is not None and fp.rings:
            hole = max(0.0, fp.polygon_area() - fp.area)
        if hole > 0.05 * math.pi * outer**2:
            outer = math.sqrt((fp.area + hole) / math.pi)
            inner = math.sqrt(hole / math.pi)
        else:
            inner = outer * self.default_inner
        major = (outer + inner) / 2.0
        minor = max((outer - inner) / 2.0, 0.5 * fp.k)
        return major, minor

    def accepts(self, fp):  # noqa: D102
        return None if fp.area > 0 else "empty footprint"

    def depth(self, fp, spec):  # noqa: D102
        return 2.0 * self.radii(fp)[1]

    def mesh_options(self):  # noqa: D102
        return {"smooth": True}

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        major, minor = self.radii(fp)
        verts, faces = arch.torus_geometry(major, minor)
        return verts, faces, None


class ORing(_RealTorus):
    """Nylon / silicone O-ring, matte 0.6."""

    key = "o_ring"


class Hoop(_RealTorus):
    """Silicone / rubber hoop (a promoted answer ring, SPEC section 4.3 (1))."""

    key = "hoop"


class Donut(_RealTorus):
    """Glazed ring doughnut: icing on every face the camera sees, pale dough below."""

    key = "donut"
    default_inner = 0.35

    def materials(self, ctx, spec):  # noqa: D102
        icing = real_surface(ctx, spec, f"{spec.layer}_icing", roughness=0.4)
        return [icing, trim_material(f"{spec.layer}_dough", DOUGH_RGB, 0.75)]

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        verts, faces, _ = super().build_mesh(ctx, fp, spec, depth, params)
        # Faces with any upward component are icing: the silhouette edge from above sits on
        # the equator, so nothing the top-down colour gate samples is dough.
        normals = face_normals(verts, faces)
        slots = [0 if n[2] >= -0.15 * np.linalg.norm(n) else 1 for n in normals]
        return verts, faces, slots


class Rod(RealObject):
    """Round painted dowel along the line's centre line, square ends (v1 ``rod_rail`` extent)."""

    key = "rod"
    centred = False

    def accepts(self, fp):  # noqa: D102
        return None if len(fp.line_segments()) else "no centre line"

    def depth(self, fp, spec):  # noqa: D102
        return fp.stroke_width()

    def mesh_options(self):  # noqa: D102
        return {"smooth": True, "sharp_angle_deg": 35.0}

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):  # noqa: D102
        self.params(fp, spec)
        radius = fp.stroke_width() / 2.0
        verts, faces = shapes.bar_geometry(fp.line_segments(), radius, n0 + radius)
        if taper is not None and len(verts):
            verts = eg.ray_compensate(verts, taper)
        return arch.make_mesh(name, verts, faces, uv_origin=fp.shift, **self.mesh_options())


# --------------------------------------------------------------------------------------------
# Flat items (exact footprint, sub-pixel thick; stacking by the engine's paint order, D9)
# --------------------------------------------------------------------------------------------


class _Flat(RealObject):
    """Exact-footprint slab of a fixed pixel thickness."""

    centred = False
    depth_px = FLAT_DEPTH_PX

    def accepts(self, fp):  # noqa: D102
        if fp.rings:
            return None
        return None if len(fp.line_segments()) else "no polygon rings"

    def depth(self, fp, spec):  # noqa: D102
        return self.depth_px * fp.k

    def rings_of(self, fp: arch.Footprint) -> list[np.ndarray] | None:
        """Rings to extrude, or None to use the exact footprint."""
        return None

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):  # noqa: D102
        self.params(fp, spec)
        rings = self.rings_of(fp)
        if rings is None:
            verts, faces = arch.extrude_footprint(fp, n0, n0 + depth, taper)
        else:
            verts, faces, _ = arch.concat_geometry(
                [arch.extrude_rings([r], n0, n0 + depth, taper) for r in rings]
            )
        return arch.make_mesh(name, verts, faces, uv_origin=fp.shift)


class TapeStrip(_Flat):
    """Gaffer / floor tape: a promoted line (SPEC section 4.3 (1)), matte vinyl 0.55."""

    key = "tape_strip"

    def rings_of(self, fp):  # noqa: D102
        if fp.rings and fp.shape_class not in arch.LINE_SHAPE_CLASSES:
            return None
        segs = fp.line_segments()
        return arch.segment_rectangles(segs, fp.stroke_width()) if len(segs) else None


class LabelCard(_Flat):
    """Paper card: the min-area rect when the footprint fills one, else the exact outline."""

    key = "label_card"

    def rings_of(self, fp):  # noqa: D102
        rect = rect_of(fp)
        return [rect.ring()] if rect is not None else None

    def materials(self, ctx, spec):  # noqa: D102
        if spec.colour_rule == "free" and not spec.pbr:
            return [
                arch.solid_material(
                    f"{spec.layer}_card", arch.PAPER_RGB, roughness=0.8, variation=0.03
                )
            ]
        return [real_surface(ctx, spec, f"{spec.layer}_card", roughness=0.7)]


# --------------------------------------------------------------------------------------------
# Marks and lights (decal paths + carriers, SPEC section 4.3)
# --------------------------------------------------------------------------------------------


def _mark_params(fp: arch.Footprint, spec: arch.BuildSpec, key: str) -> RealParams:
    return real_params(fp, spec, key)


def rim_footprint(fp: arch.Footprint, others: np.ndarray, px: int) -> arch.Footprint | None:
    """The rim ring around a mark's mask: grown mask minus the ink, never over another layer."""
    if fp.mask is None or not fp.mask.any():
        return None
    grown = eg.grow_mask(fp.mask, px)
    rim = grown & ~fp.mask & ~eg.dilate(others, 1)
    crop = fp.crop()
    crop = eg.grow_box(crop, px, fp.mask.shape) if crop is not None else None
    return replace(fp, mask=rim, crop_box=crop)


class _CarrierMixin:
    """Rim and plate carriers shared by marks and lights."""

    key = ""

    def rim_key(self, spec: arch.BuildSpec) -> str:
        """Layer-image key of the rim mask."""
        return f"{spec.layer}_rim"

    def refresh_rim(
        self, ctx: arch.BuildContext, fp: arch.Footprint, spec: arch.BuildSpec, params: RealParams
    ) -> int:
        """Write the rim mask for this frame; returns the rim width in pixels (0 = none)."""
        if params.carrier not in ("rim", "band") or fp.mask is None:
            return 0
        px = shapes.rim_px(fp.stroke_width() / fp.k)
        rim = rim_footprint(fp, ctx.others_mask(spec.layer), px)
        if rim is None or rim.crop() is None:
            return 0
        x0, y0, x1, y1 = rim.crop()
        arch.set_layer_mask(self.rim_key(spec), rim.mask[y0 : y1 + 1, x0 : x1 + 1])
        return px

    def rim_part(
        self,
        ctx: arch.BuildContext,
        fp: arch.Footprint,
        spec: arch.BuildSpec,
        n: float,
        taper: np.ndarray | None,
        params: RealParams,
        emit: Callable[..., arch.Part],
    ) -> list[arch.Part]:
        """A matte quad of the opposite lightness under the ink, sharing the pass index.

        The quad covers the rim's crop, so a growing mark (non-rigid) only needs its rim image
        refreshed per frame (``refresh_rim`` runs inside ``mesh()``), never a new quad.
        """
        if params.carrier not in ("rim", "band") or fp.mask is None:
            return []
        px = shapes.rim_px(fp.stroke_width() / fp.k)
        rim = rim_footprint(fp, ctx.others_mask(spec.layer), px)
        if rim is None or rim.crop() is None:
            ctx.note(spec.layer, "carrier rim dropped: no free ground around the mark")
            return []
        ground = (spec.presentation or {}).get("ground_rgb")
        rgb = shapes.rim_rgb(spec.base_rgb, ground)
        key = self.rim_key(spec)
        rim_spec = replace(spec, layer=key, presentation=None, base_rgb=rgb)
        mesh = arch.decal_quad_mesh(ctx, rim, rim_spec, n, taper, f"{key}_quad")
        material = arch.decal_material(
            f"{key}_paint", arch.ensure_layer_image(key), rgb, roughness=0.7, specular=0.2
        )
        part = emit(ctx, spec, None, key, mesh, [material], carrier="rim")
        part.obj.visible_shadow = False
        part.obj["carrier_px"] = px
        ctx.note(spec.layer, f"carrier rim {px}px {rgb}")
        return [part]

    def plate_part(
        self,
        ctx: arch.BuildContext,
        fp: arch.Footprint,
        spec: arch.BuildSpec,
        n0: float,
        taper: np.ndarray | None,
        relative: bool,
        rgb: Sequence[int],
        roughness: float,
        emit: Callable[..., arch.Part],
    ) -> list[arch.Part]:
        """An opaque backing card under the glyph crop (DecalPrint's margin rule, pass-tagged)."""
        box = fp.crop()
        if box is None or fp.mask is None:
            return []
        x0, y0, x1, y1 = box
        h, w = fp.mask.shape
        others = ctx.others_mask(spec.layer)
        margin = shapes.plate_margin_px(box)
        while margin > 0:
            cx0, cy0 = max(0, x0 - margin), max(0, y0 - margin)
            cx1, cy1 = min(w - 1, x1 + margin), min(h - 1, y1 + margin)
            if not others[cy0 : cy1 + 1, cx0 : cx1 + 1].any():
                break
            margin -= 1
        if margin <= 0:
            ctx.note(spec.layer, "carrier plate dropped: would cover another layer")
            return []
        rings = arch.box_rings_from_pixels(fp.mapping, [(cx0, cy0, cx1, cy1)])
        if relative:
            rings = [r - np.array(fp.shift) for r in rings]
        verts, faces = arch.extrude_rings(
            rings, n0, n0 + arch.CARD_THICKNESS, None if relative else taper
        )
        mesh = arch.make_mesh(f"{spec.layer}_plate", verts, faces, uv_origin=fp.shift)
        material = arch.pbr_material(ctx, f"{spec.layer}_plate", spec.pbr) if spec.pbr else None
        material = material or arch.solid_material(
            f"{spec.layer}_plate", rgb, roughness=roughness, variation=0.03
        )
        part = emit(ctx, spec, None, f"{spec.layer}_plate", mesh, [material], carrier="plate")
        part.obj["carrier_px"] = margin
        ctx.note(spec.layer, f"carrier plate margin {margin}px")
        return [part]


class RealMark(_CarrierMixin, arch.DecalPaint):
    """A drawn mark (``decal_paint``) with the SPEC section 4.3 rim carrier as its own geometry."""

    key = ""
    ink_roughness = 0.9
    ink_specular = 0.15

    def __init__(self) -> None:
        self.catalogue = shapes.CATALOGUE[self.key]
        self.name = self.catalogue.archetype

    @property
    def kind(self) -> str:
        """Object kind."""
        return self.catalogue.kind

    def emission(self, spec: arch.BuildSpec) -> float:
        """Ink emission (plain ink for a mark)."""
        return spec.emission()

    def materials(self, ctx, spec):  # noqa: D102
        image = arch.ensure_layer_image(spec.layer)
        halo = spec.halo()
        return [
            arch.decal_material(
                f"{spec.layer}_{self.key}",
                image,
                spec.base_rgb,
                exact=spec.colour_rule == "keep_exact",
                roughness=self.ink_roughness,
                specular=self.ink_specular,
                emission=self.emission(spec),
                halo_rgb=halo[0] if halo else None,
            )
        ]

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):  # noqa: D102
        fp = arch.bold_line(fp)
        self.refresh_rim(ctx, fp, spec, _mark_params(fp, spec, self.key))
        return arch.decal_quad_mesh(ctx, fp, spec, n0 + depth, taper, name)

    def configure(self, ctx, obj, fp, depth):  # noqa: D102
        obj.visible_shadow = False
        obj["real_object"] = self.key
        obj["real_kind"] = self.kind

    def emit(self, ctx, spec, primary, name, mesh, materials, *, role="primary", carrier=None):
        """Part creation for carriers (absolute build: parent is the plane root)."""
        return RealObject.emit(
            self, ctx, spec, primary, name, mesh, materials, role=role, carrier=carrier
        )

    def parts(self, ctx, fp, spec, depth, n0, taper, relative):  # noqa: D102
        fp = arch.bold_line(fp)
        params = _mark_params(fp, spec, self.key)
        if params.carrier == "plate":
            lit = self.emission(spec) > 0
            return self.plate_part(
                ctx,
                fp,
                spec,
                n0,
                taper,
                relative,
                shapes.plate_rgb(spec.base_rgb, lit=lit),
                0.5 if lit else 0.8,
                self.emit,
            )
        return self.rim_part(ctx, fp, spec, n0 + 0.5 * depth, taper, params, self.emit)


class ChalkTrail(RealMark):
    """Chalk shed behind a ball: matte, no specular."""

    key = "chalk_trail"


class ChalkDot(RealMark):
    """Chalk transferred at a contact point."""

    key = "chalk_dot"


class ChalkArrow(RealMark):
    """A chalk arrow (first frame only in O-15; not answer-bearing)."""

    key = "chalk_arrow"


class MarkerTrail(RealMark):
    """Felt-tip stroke: satin ink."""

    key = "marker_trail"
    ink_roughness = 0.5
    ink_specular = 0.3


class PaintRing(RealMark):
    """Line-marking paint: matte with a little sheen."""

    key = "paint_ring"
    ink_roughness = 0.6
    ink_specular = 0.25


class RealLight(RealMark):
    """A ``light``: the existing emissive-ink path, always lit (SPEC section 4.3 (2))."""

    ink_roughness = 0.5
    ink_specular = 0.3

    def emission(self, spec):  # noqa: D102
        return spec.emission() or LIGHT_EMISSION


class LedRing(RealLight):
    """Projected / LED ring."""

    key = "led_ring"


class LedDot(RealLight):
    """LED pixel."""

    key = "led_dot"


class LedLine(RealLight):
    """LED tape / laser line."""

    key = "led_line"


class LightPool(RealLight):
    """Spot / gobo pool."""

    key = "light_pool"


class LedSign(RealLight):
    """Lit glyphs on a dark housing plate (the plate carries the pass index)."""

    key = "led_sign"

    def depth(self, fp, spec):  # noqa: D102
        return arch.CARD_THICKNESS + arch.DECAL_DEPTH  # later layers stack above the plate

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):  # noqa: D102
        return arch.decal_quad_mesh(ctx, arch.bold_print(fp), spec, n0 + depth, taper, name)


class PrintedCard(RealMark):
    """Printed ink on a paper plate (SPEC section 4.3 (3) ``plate`` carrier)."""

    key = "printed_card"
    ink_roughness = arch.PRINT_INK_ROUGHNESS
    ink_specular = arch.PRINT_INK_SPECULAR

    def depth(self, fp, spec):  # noqa: D102
        return arch.CARD_THICKNESS + arch.DECAL_DEPTH

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):  # noqa: D102
        return arch.decal_quad_mesh(ctx, arch.bold_print(fp), spec, n0 + depth, taper, name)


# --------------------------------------------------------------------------------------------
# Kits and their members (SPEC section 2.1: member resolved per bound layer's shape_class)
# --------------------------------------------------------------------------------------------


class _KitPiece(RealObject):
    """Exact-footprint kit piece: extruded outline, bevel, top-face material split."""

    centred = False
    bevel_mm = 1.0
    top_slot_from = 0.0  # faces at or above this fraction of the depth take slot 0

    def depth(self, fp, spec):  # noqa: D102
        if spec.height_world and spec.height_world > 0:
            return float(spec.height_world)
        return max(self.catalogue.height_ratio * self.short_side(fp), self.min_depth_px * fp.k)

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):  # noqa: D102
        self.params(fp, spec)
        verts, faces = arch.extrude_footprint(fp, n0, n0 + depth, None)
        slots = slots_by_height(verts, faces, n0 + self.top_slot_from * depth)
        if taper is not None and len(verts):
            verts = eg.ray_compensate(verts, taper)
        return arch.make_mesh(name, verts, faces, material_indices=slots, uv_origin=fp.shift)

    def configure(self, ctx, obj, fp, depth):  # noqa: D102
        super().configure(ctx, obj, fp, depth)
        params = self.current_params(fp)
        arch.add_bevel(
            obj, min(self.mm(fp, params, self.bevel_mm), 0.35 * depth, 1.0 * fp.k), segments=3
        )


class CookieCutout(_KitPiece):
    """Iced biscuit of any outline: icing over the top and the rolled edge, dough sides."""

    key = "cookie_cutout"
    material_slots = 2
    bevel_mm = 3.0
    top_slot_from = 0.5

    def materials(self, ctx, spec):  # noqa: D102
        icing = real_surface(ctx, spec, f"{spec.layer}_icing", roughness=0.4)
        return [icing, trim_material(f"{spec.layer}_dough", DOUGH_RGB, 0.75)]

    def configure(self, ctx, obj, fp, depth):  # noqa: D102
        super().configure(ctx, obj, fp, depth)
        modifier = obj.modifiers.get("fillet")
        if modifier is not None:
            modifier.material = 0  # the rolled edge is icing


class CookieRing(CookieCutout):
    """Ring biscuit (the outline keeps its hole)."""

    key = "cookie_ring"


class CookieRound(_RealDisc):
    """Round iced biscuit: a domed lathe whose visible top is icing."""

    key = "cookie_round"
    material_slots = 2
    centred = False

    def depth(self, fp, spec):  # noqa: D102
        if spec.height_world and spec.height_world > 0:
            return float(spec.height_world)
        return max(self.catalogue.height_ratio * 2.0 * fp.radius, self.min_depth_px * fp.k)

    def materials(self, ctx, spec):  # noqa: D102
        icing = real_surface(ctx, spec, f"{spec.layer}_icing", roughness=0.4)
        return [icing, trim_material(f"{spec.layer}_dough", DOUGH_RGB, 0.75)]

    def mesh_options(self):  # noqa: D102
        return {"smooth": True, "sharp_angle_deg": 35.0}

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        verts, faces = lathe(shapes.biscuit_profile(fp.radius, depth))
        return verts, faces, slots_by_height(verts, faces, 0.35 * depth)


class FoamCutout(_KitPiece):
    """5 mm EVA cut-out with a dark backing sheet (its lower edge)."""

    key = "foam_cutout"
    material_slots = 2
    bevel_mm = 0.5

    def materials(self, ctx, spec):  # noqa: D102
        foam = real_surface(ctx, spec, f"{spec.layer}_foam", roughness=0.7)
        return [foam, trim_material(f"{spec.layer}_backing", FOAM_BACKING_RGB, 0.8)]

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):  # noqa: D102
        self.params(fp, spec)
        split = n0 + 0.4 * depth
        lower = arch.extrude_footprint(fp, n0, split, None)
        upper = arch.extrude_footprint(fp, split, n0 + depth, None)
        verts, faces, owner = arch.concat_geometry([lower, upper])
        slots = [0 if o == 1 else 1 for o in owner]
        if taper is not None and len(verts):
            verts = eg.ray_compensate(verts, taper)
        return arch.make_mesh(name, verts, faces, material_indices=slots, uv_origin=fp.shift)


class SignBlank(_KitPiece):
    """Blank sign face laid flat: painted aluminium, grey back and edges."""

    key = "sign_blank"
    material_slots = 2
    bevel_mm = 6.0
    top_slot_from = 0.99

    def materials(self, ctx, spec):  # noqa: D102
        face = real_surface(ctx, spec, f"{spec.layer}_sign", roughness=0.45)
        return [face, trim_material(f"{spec.layer}_sign_back", SIGN_BACK_RGB, 0.4)]


class WoodenDisc(_RealDisc):
    """Turned wooden disc with chamfers, painted."""

    key = "wooden_disc"
    centred = False

    def mesh_options(self):  # noqa: D102
        return {"smooth": True, "sharp_angle_deg": 35.0}

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        verts, faces = lathe(shapes.wooden_disc_profile(fp.radius, depth))
        return verts, faces, None


class WoodenPlank(_KitPiece):
    """Painted wooden plank / flat block on a rect outline."""

    key = "wooden_plank"
    bevel_mm = 2.0


class WoodenWedge(_KitPiece):
    """Painted triangular / polygonal wooden block."""

    key = "wooden_wedge"
    bevel_mm = 2.0


class Kit(RealObject):
    """A kit: resolves the member for the footprint's shape class and delegates everything.

    Members are all absolute builds, so the dispatcher is too; ``resolve`` sees one archetype
    per plan binding and the member is chosen per footprint (stable within a layer).
    """

    centred = False

    def member(self, fp: arch.Footprint) -> RealObject | None:
        """The member archetype for this footprint (None when its class is uncovered)."""
        key = shapes.kit_member(self.key, fp.shape_class)
        if key is None:
            # A footprint whose state class is not in the kit still has a shape: a disc-like
            # outline goes to the disc member, anything else to the polygon member.
            disc_like = bool(fp.rings) and fp.circularity() >= arch.CIRCULARITY_MIN
            fallback = "disc" if disc_like else "polygon"
            key = shapes.kit_member(self.key, fallback)
        return REAL_REGISTRY.get(PROC_PREFIX + key) if key else None

    def accepts(self, fp):  # noqa: D102
        member = self.member(fp)
        if member is None:
            return f"{self.key}: no member for shape {fp.shape_class!r}"
        reason = member.accepts(fp)
        return None if reason is None else f"{member.key}: {reason}"

    def depth(self, fp, spec):  # noqa: D102
        return self.member(fp).depth(fp, spec)

    def centroid_height(self, depth):  # noqa: D102
        return depth / 2.0

    def materials(self, ctx, spec):  # noqa: D102
        # The engine asks for materials before the footprint reaches us; every member of one
        # kit shares the kit's finish (SPEC: "one material, several shapes"), so the member
        # whose slot layout is widest supplies them and the others use a prefix of the list.
        keys = sorted(set(shapes.KITS[self.key].values()))
        members = [REAL_REGISTRY[PROC_PREFIX + k] for k in keys]
        return max(members, key=lambda m: m.material_slots).materials(ctx, spec)

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):  # noqa: D102
        return self.member(fp).mesh(ctx, fp, spec, depth, n0, taper, name)

    def configure(self, ctx, obj, fp, depth):  # noqa: D102
        self.member(fp).configure(ctx, obj, fp, depth)
        obj["real_kit"] = self.key

    def parts(self, ctx, fp, spec, depth, n0, taper, relative):  # noqa: D102
        return self.member(fp).parts(ctx, fp, spec, depth, n0, taper, relative)


class CookieKit(Kit):
    """Iced biscuits / crackers / chips."""

    key = "cookie_kit"


class FoamCutoutKit(Kit):
    """EVA foam cut-outs."""

    key = "foam_cutout_kit"


class SignBlankKit(Kit):
    """Blank sign faces."""

    key = "sign_blank_kit"


class WoodenBlockKit(Kit):
    """Painted wooden blocks."""

    key = "wooden_block_kit"


# --------------------------------------------------------------------------------------------
# natural-2500 pilot objects: one per shape class, built to the catalogue's construction
# bullets rather than tinted to its silhouette (docs/natural-2500/BUILDER-BRIEF.md).
# --------------------------------------------------------------------------------------------

CHIP_INLAY_RGB = (238, 233, 224)
TILE_INK_RGB = (26, 24, 22)
TILE_GRAIN_RGB = (196, 158, 104)
EBONY_RGB = (40, 34, 30)
PIP_RGB = (18, 20, 20)
BRASS_RGB = (170, 124, 56)
SIGN_RED_RGB = (158, 46, 44)
ZINC_RGB = (198, 201, 207)
GRAPHITE_RGB = (44, 44, 48)
BARE_WOOD_RGB = (208, 178, 130)
FOIL_RGB = (214, 178, 96)
OIL_RGB = (188, 162, 104)
ENAMEL_RGB = (240, 239, 234)
ETCH_RGB = (208, 214, 216)
BOARD_DARK_RGB = (74, 46, 30)
LAPPED_RGB = (196, 199, 204)


def set_metallic(material: bpy.types.Material, value: float) -> bpy.types.Material:
    """Set Metallic on a trim material (hardware and foil are never colourable answers)."""
    bsdf = next((n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        bsdf.inputs["Metallic"].default_value = float(value)
    return material


def path_in_plane(points: np.ndarray, centre: Sequence[float], angle: float) -> np.ndarray:
    """Rotate and translate a ``(N, 3)`` polyline in the plane, leaving ``n`` alone."""
    pts = np.asarray(points, dtype=np.float64).reshape(-1, 3)
    flat = place(
        np.column_stack([pts[:, 0], pts[:, 1], np.zeros(len(pts))]), centre, 0.0, None, angle=angle
    )
    flat[:, 2] = pts[:, 2]
    return flat


class PokerChip(_RealDisc):
    """Clay chip: a milled rim, moulded edge-spot inlays, a dished face and a label recess."""

    key = "poker_chip"
    material_slots = 3

    def mesh_options(self):  # noqa: D102
        return {"smooth": True, "sharp_angle_deg": 32.0}

    def materials(self, ctx, spec):  # noqa: D102
        body = real_surface(ctx, spec, f"{spec.layer}_chip", roughness=self.catalogue.roughness)
        rg.add_grain(body, scale=240.0, strength=0.14, distance=0.0006)
        inlay = trim_material(f"{spec.layer}_chip_spot", CHIP_INLAY_RGB, 0.45)
        # Slot 2 is the label recess: real geometry, printed in the chip's own clay, so the
        # keep_hue answer colour keeps the whole face instead of losing 38 % of it to a disc.
        return [body, inlay, body]

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        return shapes.poker_chip_geometry(fp.radius, depth, self.mm(fp, params, 1.0))

    def configure(self, ctx, obj, fp, depth):  # noqa: D102
        super().configure(ctx, obj, fp, depth)
        params = self.current_params(fp)
        rg.bevel(obj, min(self.mm(fp, params, 0.15), 0.08 * depth), segments=2)


class _RichBox(_RealBox):
    """A rect solid whose bevel is always paired with a weighted normal (flat-look cause 2)."""

    def configure(self, ctx, obj, fp, depth):  # noqa: D102
        super().configure(ctx, obj, fp, depth)
        rg.weighted_normals(obj)


class ScrabbleTile(_RichBox):
    """Letter tile: an eased edge, a routed face, an ink-filled letter, end grain on the sides."""

    key = "scrabble_tile"
    material_slots = 2
    bevel_mm = 0.2
    letters = (("Q", 10), ("E", 1), ("A", 1), ("T", 1), ("R", 1), ("N", 1), ("H", 4))

    def materials(self, ctx, spec):  # noqa: D102
        face = real_surface(ctx, spec, f"{spec.layer}_tile", roughness=self.catalogue.roughness)
        rg.add_grain(
            face, scale=70.0, strength=0.09, distance=0.0009, coords="Object", axis=(6.0, 0.7, 6.0)
        )
        end = rg.wood(
            f"{spec.layer}_tile_end", TILE_GRAIN_RGB, axis=(0.6, 6.0, 6.0), roughness=0.55
        )
        return [face, end]

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        rect = rect_of(fp)
        verts, faces, slots = shapes.scrabble_tile_geometry(
            rect.long, rect.short, depth, self.mm(fp, params, 1.0)
        )
        verts = place(verts, np.subtract(rect.centre, fp.centre), 0.0, None, angle=rect.angle)
        return verts, faces, slots

    def build_parts(self, ctx, fp, spec, depth, n0, taper, relative, primary):  # noqa: D102
        rect = rect_of(fp)
        params = self.current_params(fp)
        mm = self.mm(fp, params, 1.0)
        width, height = shapes.route_window(rect.long, rect.short, mm)
        route = min(shapes.TILE_ROUTE_DEPTH_MM * mm, 0.3 * depth)
        letter, value = self.letters[int(ctx.rng.integers(0, len(self.letters)))]
        ink = trim_material(f"{spec.layer}_tile_ink", TILE_INK_RGB, 0.5)
        offset = np.asarray(rect.centre) - np.asarray(fp.centre)
        parts = []
        glyphs = (
            (f"{spec.layer}_letter", letter, 0.60 * height, (0.0, 0.06 * height)),
            (f"{spec.layer}_value", str(value), 0.20 * height, (0.30 * width, -0.30 * height)),
        )
        for name, body, size, (lx, ly) in glyphs:
            curve = rg.text(
                name, body, size, extrude=0.3 * route, fit=(0.42 * width, 0.72 * height)
            )
            part = self.emit(ctx, spec, primary, name, curve, [ink])
            part.obj.rotation_euler = (0.0, 0.0, rect.angle)
            spin = np.array(
                [
                    lx * math.cos(rect.angle) - ly * math.sin(rect.angle),
                    lx * math.sin(rect.angle) + ly * math.cos(rect.angle),
                ]
            )
            part.obj.location = (
                float(offset[0] + spin[0]),
                float(offset[1] + spin[1]),
                float(depth - 0.85 * route),
            )
            parts.append(part)
        return parts


class HeritageDomino(_RichBox):
    """Bone face pinned to an ebony back: perimeter seam, drilled pips, groove, brass spinner."""

    key = "domino_tile_heritage"
    material_slots = 3
    bevel_mm = shapes.DOMINO_CHAMFER_MM

    def mesh_options(self):  # noqa: D102
        return {"smooth": False}

    def materials(self, ctx, spec):  # noqa: D102
        bone = real_surface(ctx, spec, f"{spec.layer}_bone", roughness=self.catalogue.roughness)
        rg.add_grain(bone, scale=150.0, strength=0.07, distance=0.0005)
        back = rg.wood(f"{spec.layer}_ebony", EBONY_RGB, axis=(6.0, 0.4, 5.0), roughness=0.4)
        pip = trim_material(f"{spec.layer}_pip", PIP_RGB, 0.32)
        return [bone, back, pip]

    def _values(self, ctx) -> tuple[int, int]:
        return int(ctx.rng.integers(0, 7)), int(ctx.rng.integers(0, 7))

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        rect = rect_of(fp)
        mm = self.mm(fp, params, 1.0)
        layer = shapes.domino_layers(rect.long, rect.short, depth, mm)
        verts, faces, slots = shapes.domino_body_stack(rect.long, rect.short, depth, mm)
        wells = [
            rg.Well((x, y, depth), (0.0, 0.0, 1.0), layer["pip_radius"], layer["pip_depth"])
            for x, y in shapes.domino_pip_centres(rect.long, rect.short, mm, self._values(ctx))
        ]
        verts, faces, slots = rg.recesses(
            f"{spec.layer}_domino", verts, faces, wells, slots=slots, well_slot=2
        )
        verts = place(verts, np.subtract(rect.centre, fp.centre), 0.0, None, angle=rect.angle)
        return verts, faces, slots

    def build_parts(self, ctx, fp, spec, depth, n0, taper, relative, primary):  # noqa: D102
        rect = rect_of(fp)
        params = self.current_params(fp)
        mm = self.mm(fp, params, 1.0)
        layer = shapes.domino_layers(rect.long, rect.short, depth, mm)
        offset = np.asarray(rect.centre) - np.asarray(fp.centre)
        parts = []
        # The layer seam: a fine dark line all the way round, flush inside the silhouette.
        seam_r = max(0.22 * mm, 0.004 * rect.short)
        outline = rg.rounded_outline(
            rect.long - 2.2 * seam_r, rect.short - 2.2 * seam_r, layer["corner"], 7
        )
        path = np.zeros((len(outline) + 1, 3))
        path[:-1, :2] = outline
        path[-1, :2] = outline[0]
        path[:, 2] = layer["seam"]
        path = path_in_plane(path, offset, rect.angle)
        seam_mat = trim_material(f"{spec.layer}_seam", PIP_RGB, 0.55)
        name = f"{spec.layer}_seam"
        parts.append(self.emit(ctx, spec, primary, name, rg.tube(name, path, seam_r), [seam_mat]))
        # The brass spinner pin: seated on the groove floor and standing proud of the FACE,
        # not of the floor it sits on -- measured from the floor it disappeared into the groove.
        pin_r = layer["pin_radius"]
        proud = depth - layer["groove_floor"] + layer["pin_proud"]
        pv, pf = rg.lathe(
            np.array(
                [
                    [0.0, 0.0],
                    [pin_r, 0.0],
                    [pin_r, 0.6 * proud],
                    [0.72 * pin_r, proud],
                    [0.0, proud],
                ]
            ),
            24,
        )
        pv = place(pv + np.array([0.0, 0.0, layer["groove_floor"]]), offset, 0.0, None)
        brass = set_metallic(trim_material(f"{spec.layer}_pin", BRASS_RGB, 0.3), 0.8)
        parts.append(
            self.emit(
                ctx,
                spec,
                primary,
                f"{spec.layer}_pin",
                arch.make_mesh(f"{spec.layer}_pin", pv, pf, smooth=True),
                [brass],
            )
        )
        return parts


class GiveWaySign(RealObject):
    """Yield sign resting on its channel bracket: hemmed rolled edge, prismatic face, red band."""

    key = "give_way_sign"
    material_slots = 3

    def accepts(self, fp):  # noqa: D102
        return None if fp.rings and fp.area > 0 else "no filled ring"

    def materials(self, ctx, spec):  # noqa: D102
        face = real_surface(ctx, spec, f"{spec.layer}_sign", roughness=self.catalogue.roughness)
        # Retroreflective microprismatic sheeting: a cell relief, not a printed texture.
        rg.add_grain(face, pattern="cells", scale=120.0, strength=0.22, distance=0.0012)
        band = rg.surface(f"{spec.layer}_band", SIGN_RED_RGB, 0.55, scale=60.0, strength=0.08)
        hardware = trim_material(f"{spec.layer}_bracket", TRIM_RGB, 0.45)
        return [face, band, hardware]

    def _ring(self, fp: arch.Footprint) -> np.ndarray:
        rings = [r for r, hole in zip(fp.rings, fp.holes) if not hole]
        return np.asarray(rings[0], dtype=np.float64) - np.asarray(fp.centre)

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        return shapes.give_way_geometry(self._ring(fp), depth, self.mm(fp, params, 1.0))

    def configure(self, ctx, obj, fp, depth):  # noqa: D102
        super().configure(ctx, obj, fp, depth)
        params = self.current_params(fp)
        rg.bevel(obj, min(self.mm(fp, params, 2.0), 0.08 * depth), segments=3)


class HexNut(RealObject):
    """M20-class nut: corner chamfers both ends, a real bore with a cut thread, spanner dents."""

    key = "hex_nut"
    material_slots = 2

    def accepts(self, fp):  # noqa: D102
        return None if fp.rings and fp.area > 0 else "no filled ring"

    def materials(self, ctx, spec):  # noqa: D102
        body = real_surface(ctx, spec, f"{spec.layer}_nut", roughness=self.catalogue.roughness)
        rg.add_grain(body, scale=320.0, strength=0.12, distance=0.0004)
        bore = trim_material(f"{spec.layer}_nut_bore", ZINC_RGB, 0.45)
        return [body, bore]

    def _ring(self, fp: arch.Footprint) -> np.ndarray:
        rings = [r for r, hole in zip(fp.rings, fp.holes) if not hole]
        return np.asarray(rings[0], dtype=np.float64) - np.asarray(fp.centre)

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        return shapes.hex_nut_geometry(self._ring(fp), depth, self.mm(fp, params, 1.0))

    def build_parts(self, ctx, fp, spec, depth, n0, taper, relative, primary):  # noqa: D102
        params = self.current_params(fp)
        mm = self.mm(fp, params, 1.0)
        inradius, _ = shapes.ring_reach(shapes.resample_ring(self._ring(fp), 60))
        bore = min(shapes.NUT_BORE_MM / 2.0 * mm, 0.62 * inradius)
        path = shapes.nut_thread_path(bore, depth, mm)
        crest = trim_material(f"{spec.layer}_thread", ZINC_RGB, 0.4)
        return [
            self.emit(
                ctx,
                spec,
                primary,
                f"{spec.layer}_thread",
                rg.tube(f"{spec.layer}_thread", path, min(0.45 * mm, 0.08 * bore)),
                [crest],
            )
        ]

    def configure(self, ctx, obj, fp, depth):  # noqa: D102
        super().configure(ctx, obj, fp, depth)
        params = self.current_params(fp)
        rg.bevel(obj, min(self.mm(fp, params, 0.3), 0.1 * depth), segments=2)


class JarBand(_RealTorus):
    """Preserving-jar screw band: a rolled top edge, a 40-flute knurl, a rolled thread inside."""

    key = "jar_band"
    material_slots = 2

    def depth(self, fp, spec):  # noqa: D102
        return RealObject.depth(self, fp, spec)

    def mesh_options(self):  # noqa: D102
        return {"smooth": True, "sharp_angle_deg": 30.0}

    def materials(self, ctx, spec):  # noqa: D102
        body = real_surface(ctx, spec, f"{spec.layer}_band", roughness=self.catalogue.roughness)
        rg.add_grain(body, scale=280.0, strength=0.10, distance=0.0004)
        return [body, trim_material(f"{spec.layer}_band_bore", ZINC_RGB, 0.5)]

    def _radii(self, fp: arch.Footprint) -> tuple[float, float]:
        major, minor = self.radii(fp)
        return major + minor, major - minor

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        outer, inner = self._radii(fp)
        return shapes.jar_band_geometry(outer, inner, depth, self.mm(fp, params, 1.0))

    def build_parts(self, ctx, fp, spec, depth, n0, taper, relative, primary):  # noqa: D102
        params = self.current_params(fp)
        mm = self.mm(fp, params, 1.0)
        _, inner = self._radii(fp)
        path = shapes.band_thread_path(inner, depth, mm)
        thread = trim_material(f"{spec.layer}_band_thread", ZINC_RGB, 0.45)
        return [
            self.emit(
                ctx,
                spec,
                primary,
                f"{spec.layer}_band_thread",
                rg.tube(f"{spec.layer}_band_thread", path, min(0.5 * mm, 0.09 * (inner))),
                [thread],
            )
        ]


class Pencil(_RichBox):
    """Hex pencil: six flats, a foil imprint, a sharpened cone, exposed graphite, a worn edge."""

    key = "pencil"
    material_slots = 3
    bevel_mm = 0.0

    def _across(self, fp: arch.Footprint, params: RealParams) -> float:
        rect = rect_of(fp)
        flats = self.mm(fp, params, shapes.PENCIL_ACROSS_FLATS_MM)
        return min(flats / math.sin(math.pi / 3.0), rect.short)

    def depth(self, fp, spec):  # noqa: D102
        params = self.params(fp, spec)
        return max(self._across(fp, params) * math.sin(math.pi / 3.0), self.min_depth_px * fp.k)

    def materials(self, ctx, spec):  # noqa: D102
        lacquer = real_surface(ctx, spec, f"{spec.layer}_pencil", roughness=0.4)
        wood = rg.wood(f"{spec.layer}_pencil_wood", BARE_WOOD_RGB, axis=(0.4, 6.0, 6.0))
        lead = trim_material(f"{spec.layer}_graphite", GRAPHITE_RGB, 0.45)
        return [lacquer, wood, lead]

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        rect = rect_of(fp)
        verts, faces, slots = shapes.pencil_geometry(
            rect.long, rect.short, self.mm(fp, params, 1.0)
        )
        verts = place(verts, np.subtract(rect.centre, fp.centre), 0.0, None, angle=rect.angle)
        return verts, faces, slots

    def build_parts(self, ctx, fp, spec, depth, n0, taper, relative, primary):  # noqa: D102
        rect = rect_of(fp)
        params = self.current_params(fp)
        mm = self.mm(fp, params, 1.0)
        offset = np.asarray(rect.centre) - np.asarray(fp.centre)
        across = self._across(fp, params)
        parts = []
        seam = path_in_plane(shapes.pencil_seam_path(rect.long, rect.short, mm), offset, rect.angle)
        glue = trim_material(f"{spec.layer}_glue", (152, 122, 84), 0.6)
        name = f"{spec.layer}_glue"
        parts.append(
            self.emit(
                ctx,
                spec,
                primary,
                name,
                rg.tube(name, seam, max(0.06 * mm, 0.015 * across)),
                [glue],
            )
        )
        foil = set_metallic(trim_material(f"{spec.layer}_foil", FOIL_RGB, 0.25), 0.7)
        imprint = min(self.mm(fp, params, shapes.PENCIL_IMPRINT_MM), 0.3 * rect.long)
        curve = rg.text(
            f"{spec.layer}_imprint",
            "HB 2",
            0.55 * across,
            extrude=0.02 * across,
            fit=(imprint, 0.5 * across),
        )
        part = self.emit(ctx, spec, primary, f"{spec.layer}_imprint", curve, [foil])
        anchor = place(
            np.array([[-0.18 * rect.long, 0.0, 0.0]]), offset, 0.0, None, angle=rect.angle
        )[0]
        part.obj.location = (
            float(anchor[0]),
            float(anchor[1]),
            float(across * math.sin(math.pi / 3.0) + 0.02 * across),
        )
        part.obj.rotation_euler = (0.0, 0.0, rect.angle)
        parts.append(part)
        return parts


class SteelWasher(_RealDisc):
    """Punched washer, burr face up: a rounded die roll below, a sharp burr lip at the bore."""

    key = "steel_washer"
    material_slots = 2

    def mesh_options(self):  # noqa: D102
        return {"smooth": True, "sharp_angle_deg": 32.0}

    def materials(self, ctx, spec):  # noqa: D102
        plate = real_surface(ctx, spec, f"{spec.layer}_washer", roughness=self.catalogue.roughness)
        rg.add_grain(plate, scale=380.0, strength=0.09, distance=0.0003)
        return [plate, trim_material(f"{spec.layer}_burr", ZINC_RGB, 0.32)]

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        return shapes.steel_washer_geometry(fp.radius, depth, self.mm(fp, params, 1.0))


class Chessboard(_RichBox):
    """Cased tournament board: a routed well, an inlaid 8x8 field, a printed file/rank legend."""

    key = "chessboard"
    material_slots = 2
    bevel_mm = 1.5

    def materials(self, ctx, spec):  # noqa: D102
        case = real_surface(ctx, spec, f"{spec.layer}_board", roughness=self.catalogue.roughness)
        rg.add_grain(
            case, scale=48.0, strength=0.07, distance=0.0012, coords="Object", axis=(6.0, 0.5, 6.0)
        )
        dark = rg.wood(f"{spec.layer}_board_dark", BOARD_DARK_RGB, axis=(5.0, 0.5, 5.0))
        return [case, dark]

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        rect = rect_of(fp)
        verts, faces, slots = shapes.chessboard_geometry(
            rect.long, rect.short, depth, self.mm(fp, params, 1.0)
        )
        verts = place(verts, np.subtract(rect.centre, fp.centre), 0.0, None, angle=rect.angle)
        return verts, faces, slots

    def build_parts(self, ctx, fp, spec, depth, n0, taper, relative, primary):  # noqa: D102
        rect = rect_of(fp)
        params = self.current_params(fp)
        mm = self.mm(fp, params, 1.0)
        legend = shapes.board_legend(rect.long, rect.short, mm)
        offset = np.asarray(rect.centre) - np.asarray(fp.centre)
        ink = trim_material(f"{spec.layer}_legend", BOARD_DARK_RGB, 0.55)
        parts = []
        rows = (
            ("files", "a  b  c  d  e  f  g  h", 0.0, -(legend["field_b"] / 2 + legend["inset"])),
            ("ranks", "1  2  3  4  5  6  7  8", 0.0, legend["field_b"] / 2 + legend["inset"]),
        )
        for name, body, lx, ly in rows:
            curve = rg.text(
                f"{spec.layer}_{name}",
                body,
                legend["size"],
                extrude=0.0,
                fit=(0.94 * legend["field_a"], 0.6 * legend["border"]),
            )
            part = self.emit(ctx, spec, primary, f"{spec.layer}_{name}", curve, [ink])
            anchor = place(np.array([[lx, ly, 0.0]]), offset, 0.0, None, angle=rect.angle)[0]
            part.obj.location = (float(anchor[0]), float(anchor[1]), float(depth + 0.15 * mm))
            part.obj.rotation_euler = (0.0, 0.0, rect.angle)
            parts.append(part)
        return parts


class HouseNumber(RealObject):
    """Cast numeral on two rear studs: a draft taper, a shadow gap, weathering below it."""

    key = "house_number"
    material_slots = 2

    def accepts(self, fp):  # noqa: D102
        return None if fp.rings and fp.area > 0 else "no filled ring"

    def materials(self, ctx, spec):  # noqa: D102
        body = real_surface(ctx, spec, f"{spec.layer}_numeral", roughness=self.catalogue.roughness)
        rg.add_grain(
            body, scale=90.0, strength=0.13, distance=0.0009, coords="Object", axis=(6.0, 0.4, 0.6)
        )
        return [body, trim_material(f"{spec.layer}_stud", TRIM_RGB, 0.5)]

    def _rings(self, fp: arch.Footprint) -> list[np.ndarray]:
        return [np.asarray(r, dtype=np.float64) - np.asarray(fp.centre) for r in fp.rings]

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        mm = self.mm(fp, params, 1.0)
        rings = self._rings(fp)
        holes = fp.holes
        gap = min(shapes.NUMERAL_GAP_MM * mm, 0.35 * depth)
        _, reach = shapes.ring_reach(np.vstack(rings))
        draft = min(shapes.NUMERAL_DRAFT_MM * mm, 0.06 * reach)
        shoulder = gap + 0.74 * (depth - gap)
        body = arch.extrude_rings(rings, gap, shoulder, None, holes=holes)
        crown = arch.extrude_rings(
            [shapes.scale_ring(r, 1.0 - draft / reach) for r in rings],
            shoulder,
            depth,
            None,
            holes=holes,
        )
        verts, faces, _ = arch.concat_geometry([body, crown])
        return verts, faces, [0] * len(faces)

    def build_parts(self, ctx, fp, spec, depth, n0, taper, relative, primary):  # noqa: D102
        params = self.current_params(fp)
        mm = self.mm(fp, params, 1.0)
        rings = self._rings(fp)
        gap = min(shapes.NUMERAL_GAP_MM * mm, 0.35 * depth)
        _, reach = shapes.ring_reach(np.vstack(rings))
        stud = min(shapes.NUMERAL_STUD_MM / 2.0 * mm, 0.12 * reach)
        anchors = shapes.interior_anchors(rings, 2, stud * 1.2)
        if not anchors:
            return []
        material = trim_material(f"{spec.layer}_stud_mat", TRIM_RGB, 0.5)
        pieces = []
        for x, y in anchors:
            sv, sf = arch.cylinder_geometry(stud, gap, 20)
            sv[:, 0] += x
            sv[:, 1] += y
            pieces.append((sv, sf))
        verts, faces, _ = arch.concat_geometry(pieces)
        return [
            self.emit(
                ctx,
                spec,
                primary,
                f"{spec.layer}_studs",
                arch.make_mesh(f"{spec.layer}_studs", verts, faces),
                [material],
            )
        ]


class BallBearing(_RealSphere):
    """Loose steel ball: a lapped mirror surface, one hammer flat, an oil film at the contact."""

    key = "ball_bearing"
    material_slots = 3

    def mesh_options(self):  # noqa: D102
        return {"smooth": True, "sharp_angle_deg": 28.0}

    def materials(self, ctx, spec):  # noqa: D102
        # A lapped ball is a mirror, but a colourable answer surface is metallic 0 and never
        # below the 0.35 roughness floor (BUILDER-BRIEF "Materials"): the ground finish reads
        # through a tight satin plus the flat and the oil film, which are secondary.
        steel = real_surface(ctx, spec, f"{spec.layer}_ball", roughness=0.35, coat_max=0.0)
        rg.add_grain(steel, scale=520.0, strength=0.06, distance=0.0002)
        lapped = trim_material(f"{spec.layer}_flat", LAPPED_RGB, 0.18)
        oil = trim_material(f"{spec.layer}_oil", OIL_RGB, 0.12)
        return [steel, lapped, oil]

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        return shapes.ball_bearing_geometry(depth / 2.0, self.mm(fp, params, 1.0))


class Beaker(_RealDisc):
    """250 ml beaker: a formed spout, a thickened rim, an enamel graduation block, an etch panel."""

    key = "beaker"
    material_slots = 3

    def mesh_options(self):  # noqa: D102
        return {"smooth": True, "sharp_angle_deg": 34.0}

    def materials(self, ctx, spec):  # noqa: D102
        glass = real_surface(ctx, spec, f"{spec.layer}_beaker", roughness=self.catalogue.roughness)
        rg.add_grain(glass, scale=200.0, strength=0.06, distance=0.0004)
        block = rg.surface(f"{spec.layer}_enamel", ENAMEL_RGB, 0.62, scale=140.0, strength=0.12)
        etch = rg.surface(f"{spec.layer}_etch", ETCH_RGB, 0.72, scale=320.0, strength=0.2)
        return [glass, block, etch]

    def build_mesh(self, ctx, fp, spec, depth, params):  # noqa: D102
        mm = self.mm(fp, params, 1.0)
        verts, faces = rg.lathe(shapes.beaker_profile(fp.radius, depth, mm), 96)
        verts, _ = shapes.beaker_spout(verts, depth, mm)
        return verts, faces, shapes.beaker_slots(verts, faces, fp.radius, depth, mm)

    def build_parts(self, ctx, fp, spec, depth, n0, taper, relative, primary):  # noqa: D102
        params = self.current_params(fp)
        mm = self.mm(fp, params, 1.0)
        radius = fp.radius
        ink = trim_material(f"{spec.layer}_graduations", (64, 66, 70), 0.6)
        parts = []
        for index, level in enumerate((0.30, 0.42, 0.54, 0.66)):
            span = math.radians(20.0 if index % 2 else 12.0)
            t = np.linspace(math.pi - span, math.pi + span, 9)
            path = np.stack(
                [
                    (radius + 0.25 * mm) * np.cos(t),
                    (radius + 0.25 * mm) * np.sin(t),
                    np.full(len(t), level * depth),
                ],
                axis=1,
            )
            name = f"{spec.layer}_tick_{index}"
            parts.append(
                self.emit(
                    ctx,
                    spec,
                    primary,
                    name,
                    rg.tube(name, path, max(0.18 * mm, 0.002 * radius)),
                    [ink],
                )
            )
        curve = rg.text(
            f"{spec.layer}_capacity",
            "250 mL",
            0.16 * radius,
            extrude=0.0,
            fit=(0.7 * radius, 0.2 * radius),
        )
        part = self.emit(ctx, spec, primary, f"{spec.layer}_capacity", curve, [ink])
        part.obj.location = (-(radius + 0.3 * mm), 0.0, 0.24 * depth)
        part.obj.rotation_euler = (math.pi / 2.0, 0.0, -math.pi / 2.0)
        parts.append(part)
        return parts


# --------------------------------------------------------------------------------------------
# Registry and the standalone build API
# --------------------------------------------------------------------------------------------

REAL_CLASSES: tuple[type, ...] = (
    BilliardBall,
    BowlingBall,
    PlainBall,
    HockeyPuck,
    WoodBlock,
    StageCrate,
    LegoBrick,
    ToyCar,
    RobotVacuum,
    PushPin,
    ORing,
    Hoop,
    Donut,
    Rod,
    TapeStrip,
    LabelCard,
    PrintedCard,
    ChalkTrail,
    ChalkDot,
    ChalkArrow,
    MarkerTrail,
    PaintRing,
    LedRing,
    LedDot,
    LedLine,
    LightPool,
    LedSign,
    CookieRound,
    CookieCutout,
    CookieRing,
    FoamCutout,
    SignBlank,
    WoodenDisc,
    WoodenPlank,
    WoodenWedge,
    CookieKit,
    FoamCutoutKit,
    SignBlankKit,
    WoodenBlockKit,
    PokerChip,
    ScrabbleTile,
    HeritageDomino,
    GiveWaySign,
    HexNut,
    JarBand,
    Pencil,
    SteelWasher,
    Chessboard,
    HouseNumber,
    BallBearing,
    Beaker,
)

REAL_REGISTRY: dict[str, arch.Archetype] = {cls().name: cls() for cls in REAL_CLASSES}
assert set(REAL_REGISTRY) == {PROC_PREFIX + k for k in shapes.CATALOGUE}, sorted(
    set(REAL_REGISTRY) ^ {PROC_PREFIX + k for k in shapes.CATALOGUE}
)


def register(registry: dict[str, arch.Archetype]) -> list[str]:
    """Add every ``proc:<key>`` archetype to an engine registry (never a v1 name).

    Returns:
        The names added.
    """
    added = []
    for name, archetype in REAL_REGISTRY.items():
        if name in registry and name not in REAL_REGISTRY:
            raise ValueError(f"{name} clashes with a v1 archetype")
        registry[name] = archetype
        added.append(name)
    return added


def describe(key: str) -> dict[str, Any]:
    """Catalogue record of one object for ``render.json.objects[]``."""
    return shapes.CATALOGUE[key].to_dict()


def footprint_of(layer: Any) -> arch.Footprint:
    """A ``Footprint`` from a footprint, or an engine layer exposing ``footprint(frame)``."""
    if isinstance(layer, arch.Footprint):
        return layer
    if hasattr(layer, "footprint"):
        return layer.footprint(0)
    raise TypeError(f"build() needs a Footprint or a layer with footprint(); got {type(layer)}")


def standalone_context(
    mapping: eg.PlaneMapping, root: bpy.types.Object, *, seed: int = 0
) -> arch.BuildContext:
    """A ``BuildContext`` for building outside the engine (smoke tests, fixture renders)."""
    return arch.BuildContext(
        mapping=mapping,
        camera_centre=np.array([0.0, 0.0, 1e9]),
        root=root,
        pbr_root=None,
        asset_index={},
        rng=np.random.default_rng(seed),
        others_mask=lambda _layer: np.zeros((mapping.height, mapping.width), dtype=bool),
    )


def build(
    layer: Any,
    descriptor: dict[str, Any] | str,
    colour_rgb: Sequence[int],
    size_m: float | None,
    pass_index: int,
    camera: str,
    *,
    colour_rule: str = "keep_hue",
    ctx: arch.BuildContext | None = None,
    name: str | None = None,
    carrier: str | None = None,
) -> list[bpy.types.Object]:
    """Build one real object from a footprint; every returned object carries ``pass_index``.

    The primary is first, built about the footprint centre and resting on ``n = 0``; the rest
    are parented to it with ``matrix_parent_inverse = primary.matrix_world.inverted()``, so
    moving the primary moves the object. The caller places it (an engine keyframes the
    primary; a smoke scene sets ``location``).

    Args:
        layer: An ``archetypes.Footprint`` (plane coordinates; it is used relative to its own
            centre) or an engine layer exposing ``footprint(frame)``.
        descriptor: The ``bench500-object/v1`` dict, or just its ``key``.
        colour_rgb: The layer's sRGB colour.
        size_m: Real size along the catalogue's size axis (None = descriptor / catalogue).
        pass_index: The element's pass index.
        camera: ``top_down | oblique_low | side``.
        colour_rule: ``keep_hue | keep_exact | free``.
        ctx: Build context; a standalone one is made when omitted.
        name: Object name (default ``L_<key>``).
        carrier: Override the descriptor's contrast carrier.

    Returns:
        ``[primary, *parts]``.
    """
    key = descriptor if isinstance(descriptor, str) else str(descriptor["key"])
    archetype = REAL_REGISTRY[PROC_PREFIX + key]
    fp = footprint_of(layer)
    fp = fp.relative() if archetype.centred else fp
    real: dict[str, Any] = {"camera": camera}
    if size_m:
        real["size_m"] = float(size_m)
    if isinstance(descriptor, dict):
        real["descriptor"] = descriptor
    if carrier:
        real["carrier"] = carrier
    layer_name = name or f"L_{key}"
    spec = arch.BuildSpec(
        layer=layer_name,
        element=None,
        archetype=archetype.name,
        pass_index=int(pass_index),
        base_rgb=(int(colour_rgb[0]), int(colour_rgb[1]), int(colour_rgb[2])),
        colour_rule=colour_rule,
        presentation={"real": real},
    )
    reason = archetype.accepts(fp)
    if reason is not None:
        raise ValueError(f"{archetype.name}: {reason}")
    primary = bpy.data.objects.new(layer_name, bpy.data.meshes.new(f"{layer_name}_placeholder"))
    bpy.context.scene.collection.objects.link(primary)
    if ctx is None:
        ctx = standalone_context(fp.mapping, primary)
    depth = archetype.depth(fp, spec)
    materials = archetype.materials(ctx, spec)
    n0, taper = 0.0, None  # outside the engine there is no camera to compensate for
    mesh = archetype.mesh(ctx, fp, spec, depth, n0, taper, layer_name)
    for material in materials:
        mesh.materials.append(material)
    placeholder = primary.data
    primary.data = mesh
    bpy.data.meshes.remove(placeholder)
    archetype.configure(ctx, primary, fp, depth)
    parts = archetype.parts(ctx, fp, spec, depth, n0, taper, archetype.centred)
    objects = [primary]
    for part in parts:
        parent_keep(part.obj, primary)
        objects.append(part.obj)
    for obj in objects:
        obj.pass_index = int(pass_index)
    primary["real_object"] = key
    primary["real_params"] = str(real_params(fp, spec, key).to_dict())
    return objects
