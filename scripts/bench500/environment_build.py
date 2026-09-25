"""Blender-side builders for a resolved real-v2 environment kit (SPEC section 7, engine).

Everything geometric is decided in ``cue_kinds`` / ``environments`` (numpy only); this module
turns those primitive dicts into pass-index-free Blender objects and kit materials. ``bpy`` and
``archetypes`` are imported lazily inside the functions so the module still imports under
pytest, where only the pure helpers (``_find_blend``) are exercised.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import cue_kinds as ck
import engine_geometry as eg
import numpy as np
from environments import FLAT_VARIATION, srgb_to_linear

# --------------------------------------------------------------------------------------------
# Blender-side builders (lazy imports keep this module importable under pytest)
# --------------------------------------------------------------------------------------------


def kit_material(ctx: Any, material: dict[str, Any], name: str) -> Any:
    """A cue material from a resolved kit material spec (scan or flat colour)."""
    import archetypes as arch

    if material.get("pbr"):
        built = arch.pbr_material(
            ctx, name, material["pbr"], tile_world=material.get("tile_world"),
            tint_linear=material.get("tint_linear"),
        )  # fmt: skip
        if built is not None:
            return built
    return arch.solid_material(
        name,
        material.get("base_rgb") or [150, 150, 150],
        roughness=float(material.get("roughness") or 0.55),
        variation=float(
            material.get("variation") if material.get("variation") is not None else FLAT_VARIATION
        ),  # fmt: skip
    )


def attach_normal_map(
    material: Any,
    pbr_root: Path | None,
    set_name: str,
    tile_world: float | None,
    strength: float = 0.6,
) -> bool:
    """Wire a scan's ``NormalGL`` map into a flat material (relief without its colour).

    Returns:
        Whether a normal map was found and attached.
    """
    import bpy

    if pbr_root is None:
        return False
    folder = Path(pbr_root) / set_name
    if not folder.is_dir():
        return False
    normal = next(
        (
            p
            for p in sorted(folder.iterdir())
            if not p.name.startswith(".")
            and "_normalgl" in p.name.lower()
            and p.stat().st_size > 1024
        ),
        None,
    )
    if normal is None or material.node_tree is None:
        return False
    tree = material.node_tree
    bsdf = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None or bsdf.inputs["Normal"].is_linked:
        return False
    coord = tree.nodes.new("ShaderNodeTexCoord")
    mapping = tree.nodes.new("ShaderNodeMapping")
    scale = 1.0 / max(float(tile_world or 1.0), 1e-3)
    mapping.inputs["Scale"].default_value = (scale, scale, scale)
    tree.links.new(coord.outputs["UV"], mapping.inputs["Vector"])
    image = tree.nodes.new("ShaderNodeTexImage")
    image.image = bpy.data.images.load(str(normal.resolve()), check_existing=True)
    image.image.colorspace_settings.name = "Non-Color"
    image.extension = "REPEAT"
    tree.links.new(mapping.outputs["Vector"], image.inputs["Vector"])
    node = tree.nodes.new("ShaderNodeNormalMap")
    node.inputs["Strength"].default_value = float(strength)
    tree.links.new(image.outputs["Color"], node.inputs["Color"])
    tree.links.new(node.outputs["Normal"], bsdf.inputs["Normal"])
    material["normal_from"] = set_name
    return True


def build_primitive(
    ctx: Any,
    name: str,
    prim: dict[str, Any],
    material: Any,
    transform: Any = None,
    *,
    assets_root: Path | None = None,
) -> list[Any]:
    """Build one primitive of any kind as pass-index-free objects parented to the plane root.

    ``transform`` (``cue_kinds.floor_frame``) maps standing-frame vertices onto a side view's
    floor slab. ``model`` primitives lift the rendering-route builders (``make_car``,
    ``book_template``) with the PILOT ``fix_on_lift`` notes applied: colours are linearised
    before ``rgb()`` divides by 255, and parts are parented with
    ``matrix_parent_inverse = parent.matrix_world.inverted()``.

    Returns:
        The objects created (empty when the primitive is degenerate or a model is missing).
    """
    import archetypes as arch
    import bpy
    from mathutils import Matrix, Vector

    kind = prim["kind"]
    if kind == "model":
        return _build_model(ctx, name, prim, material, transform, assets_root)
    if kind == "box":
        lo, hi = prim["lo"], prim["hi"]
        if min(top - bottom for top, bottom in zip(hi, lo)) <= 0:
            return []
        ring = np.array([[lo[0], lo[1]], [hi[0], lo[1]], [hi[0], hi[1]], [lo[0], hi[1]]])
        verts, faces = arch.extrude_rings([ring], lo[2], hi[2], None)
        offset = np.zeros(3)
        smooth = False
    elif kind == "polygon":
        rings = [np.asarray(r, dtype=np.float64) for r in prim["rings"]]
        n0 = float(prim["n0"])
        built = arch.extrude_rings(rings, n0, n0 + float(prim["height"]), None)
        if built is None:
            return []
        verts, faces = built
        offset = np.zeros(3)
        smooth = False
    elif kind == "rod":
        p0, p1 = np.asarray(prim["p0"], dtype=np.float64), np.asarray(prim["p1"], dtype=np.float64)
        seg = np.array([[p0[0], p0[1], p1[0], p1[1]]])
        verts, faces = arch.tube_geometry(seg, float(prim["radius"]), float(p0[2]), sides=16,
                                          joints=False)  # fmt: skip
        if len(verts) == 0:
            return []
        offset = np.zeros(3)
        smooth = True
    elif kind == "lathe":
        verts, faces = eg.lathe_geometry(np.asarray(prim["profile"], dtype=np.float64),
                                         ck.LATHE_SEGMENTS)  # fmt: skip
        offset = np.array([prim["centre"][0], prim["centre"][1], prim["n0"]], dtype=np.float64)
        smooth = bool(prim.get("smooth", True))
    else:
        if kind == "cylinder":
            verts, faces = arch.cylinder_geometry(float(prim["radius"]), float(prim["depth"]))
        elif kind == "torus":
            verts, faces = arch.torus_geometry(float(prim["major"]), float(prim["minor"]))
        else:
            verts, faces = arch.sphere_geometry(float(prim["radius"]))
            verts = verts.copy()
            verts[:, 2] = (verts[:, 2] - verts[:, 2].min()) * (
                float(prim["height"]) / max(float(np.ptp(verts[:, 2])), 1e-6)
            )
        offset = np.array([prim["centre"][0], prim["centre"][1], prim["n0"]], dtype=np.float64)
        smooth = kind != "cylinder"
    verts = np.asarray(verts, dtype=np.float64) + offset
    if transform is not None:
        verts = transform(verts)
    mesh = arch.make_mesh(
        name, verts, faces, smooth=smooth, sharp_angle_deg=40.0 if smooth else None
    )
    mesh.materials.append(material)
    obj = arch.new_object(ctx, name, mesh)
    if prim.get("bevel"):
        arch.add_bevel(obj, float(prim["bevel"]))
    del Matrix, Vector, bpy
    return [obj]


def _build_model(
    ctx: Any,
    name: str,
    prim: dict[str, Any],
    material: Any,
    transform: Any,
    assets_root: Path | None,
) -> list[Any]:
    import bpy
    import render_real_variants_blender as rr
    from mathutils import Euler, Matrix, Vector

    builder = str(prim.get("builder") or "make_car")
    length, width = (float(v) for v in prim["size"])
    parts: list[Any] = []
    scale_z = 1.0
    if builder in ("make_car", "toy_car"):
        rgb = prim.get("rgb") or [96, 104, 112]
        # PILOT fix_on_lift: rr.rgb() divides by 255 without linearising, so feed it the
        # linear value scaled back to 0-255.
        colour = [255.0 * c for c in srgb_to_linear(rgb)]
        parts = rr.make_car(name, colour, length, width)
        scale_z = length / ck.CAR_REFERENCE_LENGTH
    elif builder == "book_template":
        template = rr.book_template(material, length)
        count = int(prim.get("count") or 6)
        for i in range(count):
            parts.append(
                rr.instance_of(
                    template,
                    f"{name}_{i}",
                    ((i - (count - 1) / 2) * length * 0.1, 0.0, length * 0.13),
                )
            )
        parts.append(template)
    elif builder == "blend":
        asset_id = str(prim.get("asset_id") or "")
        blend = _find_blend(assets_root, asset_id)
        if blend is None:
            ctx.note("environment", f"model {asset_id!r}: no .blend under {assets_root}; skipped")
            return []
        with bpy.data.libraries.load(str(blend), link=False) as (data_from, data_to):
            wanted = [n for n in data_from.objects if n == asset_id] or data_from.objects[:1]
            data_to.objects = wanted
        for obj in data_to.objects:
            if obj is None:
                continue
            bpy.context.scene.collection.objects.link(obj)
            obj.pass_index = 0
            parts.append(obj)
        if not parts:
            return []
        span = max(max(o.dimensions.x, o.dimensions.y) for o in parts)
        if span > 1e-6:
            factor = length / span
            for obj in parts:
                obj.scale = (factor, factor, factor)
    else:
        return []
    anchor = bpy.data.objects.new(f"{name}_anchor", None)
    bpy.context.scene.collection.objects.link(anchor)
    anchor.parent = ctx.root
    ca, cb, n0 = float(prim["centre"][0]), float(prim["centre"][1]), float(prim["n0"])
    if transform is not None:
        base = transform(np.array([[ca, cb, n0]]))[0]
        rot = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))  # standing frame -> floor frame
        local = Matrix.Translation(Vector(base.tolist())) @ rot.to_4x4()
    else:
        local = Matrix.Translation(Vector((ca, cb, n0)))
    yaw = Euler((0.0, 0.0, math.radians(float(prim.get("yaw_deg") or 0.0)))).to_matrix().to_4x4()
    anchor.matrix_parent_inverse = Matrix.Identity(4)
    anchor.matrix_basis = local @ yaw @ Matrix.Diagonal((1.0, 1.0, scale_z, 1.0))
    for obj in parts:
        obj.pass_index = 0
        obj.parent = anchor
        obj.matrix_parent_inverse = Matrix.Identity(4)
    return [anchor, *parts]


def _find_blend(assets_root: Path | None, asset_id: str) -> Path | None:
    if not assets_root or not asset_id:
        return None
    for base in (Path(assets_root) / "models", Path(assets_root).parent / "models"):
        if base.is_dir():
            hits = sorted(base.rglob(f"{asset_id}.blend"))
            if hits:
                return hits[0]
    return None


def floor_roughness(material: Any, floor: float) -> float:
    """Clamp a scan's roughness map from below (Marble006 honed to 0.6: kills the glossy hazard).

    Returns:
        The floor applied (0 when the material has no linked roughness).
    """
    tree = material.node_tree
    bsdf = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        return 0.0
    socket = bsdf.inputs["Roughness"]
    if not socket.is_linked:
        socket.default_value = max(float(socket.default_value), float(floor))
        return float(floor)
    source = socket.links[0].from_socket
    clamp = tree.nodes.new("ShaderNodeMath")
    clamp.operation = "MAXIMUM"
    clamp.inputs[1].default_value = float(floor)
    tree.links.new(source, clamp.inputs[0])
    tree.links.new(clamp.outputs["Value"], socket)
    return float(floor)


def set_light_temperature(light: Any, kelvin: float) -> str:
    """Give a lamp a colour temperature (Blender 4.3 temperature mode, else a black-body RGB).

    Returns:
        ``"temperature"`` or ``"rgb"`` naming which route was taken.
    """
    from environments import cct_to_rgb

    if hasattr(light, "use_temperature") and hasattr(light, "temperature"):
        light.use_temperature = True
        light.temperature = float(kelvin)
        return "temperature"
    light.color = cct_to_rgb(kelvin)
    return "rgb"
