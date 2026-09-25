#!/usr/bin/env python3
"""Base layer of the real-v2 procedural objects: helpers, plan parameters, the archetype base.

Split out of ``real_objects.py`` so each module stays readable; nothing here is registered on
its own. ``real_objects`` holds the lifted ``rr`` builders, every concrete object, the registry
and the standalone ``build()``. This module imports ``bpy`` and only runs inside Blender.
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

import bpy
import numpy as np
from mathutils import Matrix

HERE = Path(__file__).resolve().parent
for _path in (HERE, HERE.parent / "themes"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import archetypes as arch  # noqa: E402
import engine_geometry as eg  # noqa: E402
import real_object_shapes as shapes  # noqa: E402

PROC_PREFIX = shapes.PROC_PREFIX


# --------------------------------------------------------------------------------------------
# Shared geometry helpers
# --------------------------------------------------------------------------------------------


@dataclass
class RectFit:
    """Min-area rect of a footprint: ``long`` along ``angle``, ``short`` across it."""

    centre: tuple[float, float]
    long: float
    short: float
    angle: float  # radians, direction of the long side

    def ring(self) -> np.ndarray:
        """The rect's four corners, counter-clockwise."""
        c, s = math.cos(self.angle), math.sin(self.angle)
        ex = np.array([c, s]) * self.long / 2
        ey = np.array([-s, c]) * self.short / 2
        centre = np.asarray(self.centre)
        return np.array([centre - ex - ey, centre + ex - ey, centre + ex + ey, centre - ex + ey])


def rect_of(fp: arch.Footprint) -> RectFit | None:
    """Rect fit when the footprint fills ``RECT_FILL_MIN`` of its min-area rect, else None."""
    pts = fp.outer_points()
    if len(pts) < 3:
        return None
    (cx, cy), (w, h), angle = eg.min_area_rect(pts)
    if w * h <= 0 or abs(fp.polygon_area()) / (w * h) < arch.RECT_FILL_MIN:
        return None
    if w >= h:
        return RectFit((float(cx), float(cy)), float(w), float(h), float(angle))
    return RectFit((float(cx), float(cy)), float(h), float(w), float(angle) + math.pi / 2)


def place(
    verts: np.ndarray,
    centre: Sequence[float],
    n0: float,
    taper: np.ndarray | None,
    *,
    angle: float = 0.0,
) -> np.ndarray:
    """Rotate object-frame vertices about ``n`` by ``angle``, move to ``centre``/``n0``, compensate.

    Every ``mesh()`` in this module builds about its own origin and ends here, so the same
    code is exact whether the engine treats the archetype as centred (relative footprint,
    ``n0 = 0``, no taper) or absolute (footprint in plane coordinates, ray compensation per
    vertex -- the v1 flat-item path).
    """
    v = np.asarray(verts, dtype=np.float64).reshape(-1, 3).copy()
    if angle:
        c, s = math.cos(angle), math.sin(angle)
        a, b = v[:, 0].copy(), v[:, 1].copy()
        v[:, 0] = c * a - s * b
        v[:, 1] = s * a + c * b
    v[:, 0] += float(centre[0])
    v[:, 1] += float(centre[1])
    v[:, 2] += float(n0)
    if taper is not None and len(v):
        v = eg.ray_compensate(v, taper)
    return v


def face_centroids(verts: np.ndarray, faces: Sequence[Sequence[int]]) -> np.ndarray:
    """``(F, 3)`` face centroids."""
    v = np.asarray(verts, dtype=np.float64)
    return np.array([v[list(f)].mean(axis=0) for f in faces]) if faces else np.zeros((0, 3))


def face_normals(verts: np.ndarray, faces: Sequence[Sequence[int]]) -> np.ndarray:
    """``(F, 3)`` unnormalised face normals (Newell)."""
    v = np.asarray(verts, dtype=np.float64)
    out = np.zeros((len(faces), 3))
    for i, f in enumerate(faces):
        p = v[list(f)]
        q = np.roll(p, -1, axis=0)
        out[i] = np.cross(p, q).sum(axis=0)
    return out


def slots_by_height(
    verts: np.ndarray,
    faces: Sequence[Sequence[int]],
    threshold: float,
    *,
    above: int = 0,
    below: int = 1,
) -> list[int]:
    """Material slot per face: ``above`` for faces whose centroid is at or above ``threshold``."""
    if not faces:
        return []
    z = face_centroids(verts, faces)[:, 2]
    return [above if zz >= threshold else below for zz in z]


def lathe(profile: np.ndarray, segments: int = 72) -> tuple[np.ndarray, list[list[int]]]:
    """Revolve a profile about ``n``."""
    return eg.lathe_geometry(profile, segments)


def stand_on_edge(verts: np.ndarray, thickness: float, radius: float) -> np.ndarray:
    """Turn a lathe about ``n`` (axis ``n in [0, thickness]``) into one whose axis is ``b``.

    The cylinder then rests on ``n = 0`` and spans ``n in [0, 2 radius]`` -- a puck seen from
    the side, whose silhouette is the rect the side-view state gives.
    """
    v = np.asarray(verts, dtype=np.float64).reshape(-1, 3)
    out = np.empty_like(v)
    out[:, 0] = v[:, 0]
    out[:, 1] = v[:, 2] - thickness / 2.0
    out[:, 2] = radius - v[:, 1]
    return out


def real_surface(
    ctx: arch.BuildContext,
    spec: arch.BuildSpec,
    name: str,
    *,
    roughness: float,
    coat_max: float = shapes.COAT_MAX,
) -> bpy.types.Material:
    """The binding's colourable surface with the real-v2 finish limits applied.

    ``surface_for`` already honours the colour rule (``keep_exact`` emission, compiled PBR
    tints, the dark-solid sheen). SPEC section 1 then caps the clear coat at 0.1 -- 0 for the
    billiard ball (D11) -- and floors a flat roughness at 0.35, the gate's mechanical floor.
    """
    material = arch.surface_for(ctx, spec, name, roughness=max(roughness, shapes.ROUGHNESS_FLOOR))
    bsdf = next((n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        return material
    if "Coat Weight" in bsdf.inputs and bsdf.inputs["Coat Weight"].default_value > coat_max:
        bsdf.inputs["Coat Weight"].default_value = coat_max
        material["dark_sheen"] = coat_max
    rough = bsdf.inputs["Roughness"]
    if not rough.is_linked and rough.default_value < shapes.ROUGHNESS_FLOOR:
        rough.default_value = shapes.ROUGHNESS_FLOOR
    return material


def trim_material(name: str, rgb: Sequence[int], roughness: float) -> bpy.types.Material:
    """A non-colourable part (tyre, glass, trim, dough, hole): flat colour, metallic 0."""
    return arch.solid_material(name, rgb, roughness=roughness, variation=0.02)


# --------------------------------------------------------------------------------------------
# Parameters a builder reads from the plan (v2 seam) or the catalogue
# --------------------------------------------------------------------------------------------


@dataclass
class RealParams:
    """Everything beyond the v1 ``BuildSpec`` a real object needs.

    Attributes:
        key: Catalogue key.
        size_m: Real size along the catalogue's ``size_axis`` (metres).
        camera: ``top_down | oblique_low | side``.
        carrier: ``none | rim | band | plate | halo`` (``halo`` = the plan's own v1 halo).
        descriptor: The object descriptor dict when the plan carried one.
        colour_rule: The binding's colour rule.
    """

    key: str
    size_m: float
    camera: str
    carrier: str
    descriptor: dict[str, Any] | None
    colour_rule: str

    def to_dict(self) -> dict[str, Any]:
        """Record for ``render.json.objects[]``."""
        return {
            "key": self.key,
            "archetype": PROC_PREFIX + self.key,
            "size_m": self.size_m,
            "camera": self.camera,
            "carrier": self.carrier,
            "colour_rule": self.colour_rule,
        }


def real_params(fp: arch.Footprint, spec: arch.BuildSpec, key: str) -> RealParams:
    """Resolve size, camera and carrier for one binding.

    Precedence: ``spec.presentation["real"]`` (the v2 compiler's block), then attributes a
    future ``BuildSpec`` may grow, then the descriptor, then the catalogue and the mapping.
    A carrier is waived when the plan's predicted separation clears SPEC section 4.3, and
    reads ``halo`` when the plan already carries a v1 halo (never two carriers).
    """
    catalogue = shapes.CATALOGUE[key]
    pres = spec.presentation or {}
    real = pres.get("real") if isinstance(pres.get("real"), dict) else {}
    descriptor = real.get("descriptor") or getattr(spec, "descriptor", None)
    descriptor = descriptor if isinstance(descriptor, dict) else None
    size_m = real.get("size_m") or getattr(spec, "size_m", None)
    if not size_m and descriptor:
        size_m = (descriptor.get("size_m") or {}).get("nominal")
    size_m = float(size_m) if size_m else float(catalogue.size_m)
    camera = real.get("camera") or getattr(spec, "camera", None)
    if not camera:
        camera = "side" if fp.mapping.view == "side" else "top_down"
    carrier = real.get("carrier") or getattr(spec, "carrier", None)
    if not carrier and descriptor:
        carrier = (descriptor.get("colour") or {}).get("contrast_carrier")
    carrier = str(carrier or catalogue.carrier)
    if spec.halo() is not None:
        carrier = "halo"
    elif carrier in ("rim", "band") and shapes.carrier_waived(
        real.get("predicted_delta_l", pres.get("predicted_delta_l")),
        real.get("predicted_de00", pres.get("predicted_de00")),
    ):
        carrier = "none"
    return RealParams(key, size_m, str(camera), carrier, descriptor, spec.colour_rule)


# --------------------------------------------------------------------------------------------
# Base class
# --------------------------------------------------------------------------------------------


class RealObject(arch.Archetype):
    """A procedural real object: the v1 archetype protocol plus catalogue-driven sizing.

    Subclasses set ``key`` and implement :meth:`build_mesh` (geometry about the origin, resting
    on ``n = 0``, returning ``(verts, faces, material_indices)``) and optionally
    :meth:`build_parts`. Solids are ``centred`` (the engine ray-compensates their centroid,
    D3); flat items, marks and kits are not (they keep the v1 per-vertex path).
    """

    key = ""
    centred = True
    min_depth_px = 1.0
    material_slots = 1  # how many materials materials() returns (kits pick the widest member)

    def __init__(self) -> None:
        self.catalogue = shapes.CATALOGUE[self.key]
        self.name = self.catalogue.archetype
        self._primary: bpy.types.Object | None = None
        self._params: RealParams | None = None

    @property
    def kind(self) -> str:
        """Object kind."""
        return self.catalogue.kind

    # -- sizing -----------------------------------------------------------------------------

    def extent(self, fp: arch.Footprint) -> float:
        """Footprint measure ``size_m`` describes (world units)."""
        axis = self.catalogue.size_axis
        if axis in ("short", "long"):
            rect = rect_of(fp)
            if rect is not None:
                return rect.short if axis == "short" else rect.long
        if axis == "stroke":
            return fp.stroke_width()
        return 2.0 * fp.radius

    def short_side(self, fp: arch.Footprint) -> float:
        """Footprint short side (rect) or diameter (else)."""
        rect = rect_of(fp)
        return rect.short if rect is not None else 2.0 * fp.radius

    def mm(self, fp: arch.Footprint, params: RealParams, value_mm: float) -> float:
        """A real-millimetre feature in world units, scaled by the footprint (D6)."""
        return value_mm * shapes.mm_scale(max(self.extent(fp), 1e-9), params.size_m)

    def depth(self, fp: arch.Footprint, spec: arch.BuildSpec) -> float:
        """Height along ``n``: the plan's ``height_world`` else the catalogue ratio."""
        if spec.height_world and spec.height_world > 0:
            return float(spec.height_world)
        return max(self.catalogue.height_ratio * self.short_side(fp), self.min_depth_px * fp.k)

    def params(self, fp: arch.Footprint, spec: arch.BuildSpec) -> RealParams:
        """Resolve the real-v2 parameters of this binding (remembered for ``configure``)."""
        self._params = real_params(fp, spec, self.key)
        return self._params

    def current_params(self, fp: arch.Footprint) -> RealParams:
        """The parameters ``mesh()`` resolved, else the catalogue defaults for this footprint."""
        if self._params is not None:
            return self._params
        blank = arch.BuildSpec(
            layer="", element=None, archetype=self.name, pass_index=0, base_rgb=(0, 0, 0)
        )
        return real_params(fp, blank, self.key)

    # -- the v1 protocol --------------------------------------------------------------------

    def accepts(self, fp: arch.Footprint) -> str | None:
        return None if fp.area > 0 and fp.rings else "empty footprint"

    def materials(self, ctx: arch.BuildContext, spec: arch.BuildSpec) -> list:
        return [
            real_surface(
                ctx,
                spec,
                f"{spec.layer}_{self.key}",
                roughness=self.catalogue.roughness,
                coat_max=self.catalogue.coat_max,
            )
        ]

    def build_mesh(
        self,
        ctx: arch.BuildContext,
        fp: arch.Footprint,
        spec: arch.BuildSpec,
        depth: float,
        params: RealParams,
    ) -> tuple[np.ndarray, list[list[int]], list[int] | None]:
        """Geometry about the origin resting on ``n = 0``; must stay inside the footprint."""
        raise NotImplementedError

    def mesh_options(self) -> dict[str, Any]:
        """Keyword arguments for ``make_mesh``."""
        return {}

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):  # noqa: D102
        params = self.params(fp, spec)
        verts, faces, slots = self.build_mesh(ctx, fp, spec, depth, params)
        verts = place(verts, fp.centre, n0, taper)
        return arch.make_mesh(
            name, verts, faces, material_indices=slots, uv_origin=fp.shift, **self.mesh_options()
        )

    def configure(self, ctx, obj, fp, depth):  # noqa: D102
        # Stashed for parts(): the engine parents parts to the primary only on rigid tracks,
        # and a static solid's studs must ride its ray-compensated origin just the same.
        self._primary = obj
        obj["real_object"] = self.key
        obj["real_kind"] = self.kind

    def parts(self, ctx, fp, spec, depth, n0, taper, relative):  # noqa: D102
        primary, self._primary = self._primary, None
        try:
            return self.build_parts(ctx, fp, spec, depth, n0, taper, relative, primary)
        finally:
            self._primary = None

    def build_parts(
        self,
        ctx: arch.BuildContext,
        fp: arch.Footprint,
        spec: arch.BuildSpec,
        depth: float,
        n0: float,
        taper: np.ndarray | None,
        relative: bool,
        primary: bpy.types.Object | None,
    ) -> list[arch.Part]:
        """Extra objects; every one carries ``spec.pass_index`` (see :meth:`emit`)."""
        return []

    def emit(
        self,
        ctx: arch.BuildContext,
        spec: arch.BuildSpec,
        primary: bpy.types.Object | None,
        name: str,
        mesh: bpy.types.Mesh,
        materials: Sequence[bpy.types.Material],
        *,
        role: str = "primary",
        carrier: str | None = None,
    ) -> arch.Part:
        """Create a part object tagged with the element's pass index.

        A centred object's parts are built about the primary's origin and parented to it with
        an identity ``matrix_parent_inverse`` (the engine's own rigid convention, so a later
        re-parent is a no-op); an absolute build's parts sit in plane coordinates under the
        plane root, as v1 flat-item supports do.
        """
        for material in materials:
            mesh.materials.append(material)
        obj = arch.new_object(ctx, name, mesh)
        if primary is not None and self.centred:
            obj.parent = primary
            obj.matrix_parent_inverse = Matrix.Identity(4)
        obj.pass_index = spec.pass_index
        obj["real_object"] = self.key
        obj["real_part"] = name
        if carrier:
            obj["carrier"] = carrier
        return arch.Part(obj, role)
