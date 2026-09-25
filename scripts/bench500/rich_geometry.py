#!/usr/bin/env python3
"""Rich-construction helpers ported from the approved design previews (route A).

Source: ``../vbvr-realignment/scripts/design_previews/`` -- ``v2_assets.py`` (``bevel``,
``rounded``, ``recesses``, ``surface``, ``wood``, ``paper``) and ``render_designs.py``
(``lathe``, ``tube``, ``text``, ``rgba``). ``docs/natural-2500/builder-inventory.md`` section 6
measured why bench500's objects read flat against them; this module is the fix for causes
1-4, 6 and 9:

* **rounded rectangles, not bevelled boxes** -- :func:`rounded_outline` / :func:`rounded_prism`;
  the corner radius is independent of the thin axis, which a BEVEL modifier can never be.
* **BEVEL always paired with WEIGHTED_NORMAL** -- :func:`bevel`. bench500 had zero
  weighted-normal modifiers anywhere, so every bevel shaded as a faceted ring.
* **real recesses cut with one EXACT boolean** -- :func:`recesses`, baked through the
  depsgraph and with its temporaries deleted the way ``real_objects.bake_holes`` already is.
* **real text as extruded FONT curves** -- :func:`text`. bench500 had zero FONT objects.
* **grain that drives a bump** -- :func:`surface`, :func:`wood`, :func:`cells`,
  :func:`add_grain`; bench500's whole procedural-surface budget was a +-5 % *value* noise
  that never touched the normal.

Colour goes through :func:`srgb`, i.e. ``engine_geometry.srgb_to_linear`` -- never ``rr.rgb``,
which divides by 255 without linearising.

Pure-numpy generators (everything that makes vertices) import no ``bpy`` and are unit-tested
outside Blender; the material, curve, modifier and boolean helpers need ``bpy`` and raise a
clear error when it is missing.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Sequence

import engine_geometry as eg
import numpy as np

try:  # the numpy half of this module is imported by the Blender-free tests
    import bpy
except ImportError:  # pragma: no cover - exercised only outside Blender
    bpy = None  # type: ignore[assignment]

ARC_POINTS = 9  # points per corner arc: A's `rounded` makes a 36-point outline
LATHE_SEGMENTS = 48  # A's `lathe` default
BEVEL_SEGMENTS = 3


def _require_bpy() -> Any:
    if bpy is None:  # pragma: no cover - exercised only outside Blender
        raise RuntimeError("this helper needs Blender; import rich_geometry inside bpy")
    return bpy


# --------------------------------------------------------------------------------------------
# Colour
# --------------------------------------------------------------------------------------------


def srgb(rgb255: Sequence[float], alpha: float = 1.0) -> tuple[float, float, float, float]:
    """8-bit sRGB to a linear RGBA socket value (A's ``rgba``, not ``rr.rgb``)."""
    r, g, b = eg.srgb_to_linear(rgb255)
    return (r, g, b, float(alpha))


def shade(rgb255: Sequence[float], factor: float) -> tuple[int, int, int]:
    """A darker/lighter sRGB triple, clamped -- the ramp stops ``surface`` and ``wood`` use."""
    return tuple(int(max(0, min(255, round(v * factor)))) for v in rgb255)  # type: ignore[return-value]


# --------------------------------------------------------------------------------------------
# Pure-numpy geometry
# --------------------------------------------------------------------------------------------


def rounded_outline(
    width: float, height: float, radius: float, arc: int = ARC_POINTS
) -> np.ndarray:
    """A rounded-rectangle outline, counter-clockwise, centred on the origin.

    Ported from ``v2_assets.rounded``: four quarter arcs of ``arc`` points each, the corner
    radius clamped to ``min(radius, 0.48 w, 0.48 h)`` and -- the point of the helper --
    independent of the extrusion thickness, which a bevel modifier can never be.

    Args:
        width: Extent along the first axis.
        height: Extent along the second axis.
        radius: Requested corner radius.
        arc: Points per corner arc.

    Returns:
        ``(4 * arc, 2)`` outline points.
    """
    w, h = float(width), float(height)
    r = max(0.0, min(float(radius), w * 0.48, h * 0.48))
    pts: list[tuple[float, float]] = []
    for cx, cy, start in (
        (w / 2 - r, h / 2 - r, 0.0),
        (-w / 2 + r, h / 2 - r, 90.0),
        (-w / 2 + r, -h / 2 + r, 180.0),
        (w / 2 - r, -h / 2 + r, 270.0),
    ):
        for a in np.linspace(start, start + 90.0, arc):
            t = math.radians(a)
            pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    return np.asarray(pts, dtype=np.float64)


def rounded_prism(
    size: Sequence[float],
    radius: float,
    *,
    centre: Sequence[float] = (0.0, 0.0, 0.0),
    axis: int = 2,
    arc: int = ARC_POINTS,
    top_crown: float = 0.0,
) -> tuple[np.ndarray, list[list[int]]]:
    """A rounded-rectangle outline extruded along one axis (A's ``rounded``, generalised).

    Args:
        size: ``(x, y, z)`` extents.
        radius: Corner radius in the plane normal to ``axis``.
        centre: Centre of the prism.
        axis: Extrusion axis, ``0 | 1 | 2``.
        arc: Points per corner arc.
        top_crown: Extra rise at the centre of the ``+axis`` face (a cushioned, crowned
            face -- a glazed tile or a domino face is never dead flat).

    Returns:
        ``(verts, faces)``, outward-facing.
    """
    size = [float(v) for v in size]
    others = [i for i in (0, 1, 2) if i != axis]
    outline = rounded_outline(size[others[0]], size[others[1]], radius, arc)
    n = len(outline)
    half = size[axis] / 2.0
    verts = np.zeros((2 * n, 3))
    for row, level in ((0, -half), (1, half)):
        block = verts[row * n : (row + 1) * n]
        block[:, others[0]] = outline[:, 0]
        block[:, others[1]] = outline[:, 1]
        block[:, axis] = level
    if top_crown:
        half_u = max(size[others[0]] / 2.0, 1e-9)
        half_v = max(size[others[1]] / 2.0, 1e-9)
        top = verts[n:]
        fall = (top[:, others[0]] / half_u) ** 2 + (top[:, others[1]] / half_v) ** 2
        top[:, axis] += float(top_crown) * np.clip(1.0 - fall, 0.0, 1.0)
    verts += np.asarray(centre, dtype=np.float64)
    faces: list[list[int]] = [list(range(n - 1, -1, -1)), list(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append([i, j, n + j, n + i])
    if axis == 1:  # (x, z, y) is left-handed; (y, z, x) and (x, y, z) are not
        faces = [list(reversed(f)) for f in faces]
    return verts, faces


def lathe(profile: Any, segments: int = LATHE_SEGMENTS) -> tuple[np.ndarray, list[list[int]]]:
    """Revolve an open ``[r, n]`` profile about ``n`` (A's ``lathe``; both ends capped)."""
    return eg.lathe_geometry(profile, segments)


def revolve(
    profile: Any, segments: int = LATHE_SEGMENTS, *, radii: Any = None, axial: Any = None
) -> tuple[np.ndarray, list[list[int]]]:
    """Revolve a **closed** ``[r, n]`` section about ``n`` -- a solid with a bore.

    ``lathe`` caps its two ends on the axis, so it cannot make a washer, a screw band or a
    beaker wall. Here the profile is a closed polygon in the ``(r, n)`` half-plane and the
    surface wraps it, giving a watertight torus-topology solid with no caps to fake.

    Args:
        profile: ``(M, 2)`` closed ``(r, n)`` polygon; the closing edge is implicit.
        segments: Vertices per ring.
        radii: Optional ``(segments,)`` or ``(M, segments)`` multiplier on ``r`` -- a knurl, a
            milled rim, or a formed spout that belongs to one profile point only.
        axial: Optional ``(segments,)`` or ``(M, segments)`` offset added to ``n`` -- the lift
            of a poured lip, a warped rim, a crowned face.

    Returns:
        ``(verts, faces)``, outward-facing.
    """
    prof = np.asarray(profile, dtype=np.float64).reshape(-1, 2)
    if len(prof) < 3:
        raise ValueError("a closed revolve profile needs at least three points")
    m = len(prof)
    theta = np.linspace(0.0, 2.0 * math.pi, segments, endpoint=False)
    scale = _per_ring(radii, m, segments, 1.0)
    lift = _per_ring(axial, m, segments, 0.0)
    cos_t, sin_t = np.cos(theta), np.sin(theta)
    rings = [
        np.stack(
            [prof[i, 0] * scale[i] * cos_t, prof[i, 0] * scale[i] * sin_t, prof[i, 1] + lift[i]],
            axis=1,
        )
        for i in range(m)
    ]
    verts = np.concatenate(rings, axis=0)
    area = float(
        np.sum(prof[:, 0] * np.roll(prof[:, 1], -1) - np.roll(prof[:, 0], -1) * prof[:, 1])
    )
    faces: list[list[int]] = []
    for i in range(m):
        k = (i + 1) % m
        lo, hi = i * segments, k * segments
        for j in range(segments):
            jj = (j + 1) % segments
            quad = [lo + j, lo + jj, hi + jj, hi + j]
            faces.append(quad if area > 0 else list(reversed(quad)))
    return verts, faces


def _per_ring(value: Any, rows: int, segments: int, default: float) -> np.ndarray:
    """Broadcast None / ``(segments,)`` / ``(rows, segments)`` to ``(rows, segments)``."""
    if value is None:
        return np.full((rows, segments), float(default))
    array = np.asarray(value, dtype=np.float64)
    if array.shape == (segments,):
        return np.tile(array, (rows, 1))
    if array.shape == (rows, segments):
        return array
    raise ValueError(f"expected ({segments},) or ({rows}, {segments}), got {array.shape}")


def helix(
    radius: float, n0: float, n1: float, turns: float, points_per_turn: int = 24
) -> np.ndarray:
    """A helical polyline about ``n`` -- thread crests, coils, springs, bound seams."""
    count = max(4, int(round(abs(turns) * points_per_turn)))
    t = np.linspace(0.0, 2.0 * math.pi * turns, count)
    return np.stack([radius * np.cos(t), radius * np.sin(t), np.linspace(n0, n1, count)], axis=1)


def inset_ring(ring: Any, distance: float) -> np.ndarray:
    """Shrink a convex ring towards its centroid by ``distance`` (a chamfer or a draft step)."""
    pts = np.asarray(ring, dtype=np.float64).reshape(-1, 2)
    centre = pts.mean(axis=0)
    radial = pts - centre
    reach = np.linalg.norm(radial, axis=1)
    inradius = float(reach.min())
    if inradius <= 1e-12:
        return pts.copy()
    factor = max(0.0, 1.0 - float(distance) / inradius)
    return centre + radial * factor


def paper_sheet(
    width: float, depth: float, *, thickness: float = 0.0, grid: int = 14
) -> tuple[np.ndarray, list[list[int]]]:
    """A ``grid x grid`` sheet with the edge-weighted curl of A's ``paper`` (``v2_assets:948``).

    The curl is zero in the middle and grows as the fifth power of the normalised distance to
    each edge, so the sheet lies flat where it is held down and lifts at the corners.
    """
    n = int(grid)
    i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1), indexing="ij")
    x = (i / n - 0.5) * float(width)
    y = (j / n - 0.5) * float(depth)
    edge = (np.abs(x) / (width / 2)) ** 5 + (np.abs(y) / (depth / 2)) ** 5
    z = float(thickness) + (0.012 * np.sin(i * 1.8 + j * 0.7) + 0.008 * np.cos(j * 2.2)) * edge
    verts = np.stack([x.ravel(), y.ravel(), z.ravel()], axis=1)
    faces = [
        [
            a * (n + 1) + b,
            a * (n + 1) + b + 1,
            (a + 1) * (n + 1) + b + 1,
            (a + 1) * (n + 1) + b,
        ]
        for a in range(n)
        for b in range(n)
    ]
    return verts, faces


def knurl(segments: int, count: int, depth_fraction: float, *, phase: float = 0.0) -> np.ndarray:
    """Per-segment radius multipliers for ``count`` inward flutes (a milled or knurled band).

    Inward only: the widest band of the object stays exactly the footprint (the ``_Cylinder``
    rule), so a knurl can never push geometry outside the silhouette.
    """
    theta = np.linspace(0.0, 2.0 * math.pi, segments, endpoint=False)
    wave = 0.5 * (1.0 + np.cos(count * theta + phase))
    return 1.0 - float(depth_fraction) * wave


@dataclass(frozen=True)
class Well:
    """One spherical recess to cut: a mouth of ``radius`` and ``depth`` at ``centre``.

    Attributes:
        centre: The point on the surface the well is cut into.
        direction: Outward unit normal of that surface.
        radius: Mouth radius.
        depth: Depth below the surface.
    """

    centre: tuple[float, float, float]
    direction: tuple[float, float, float]
    radius: float
    depth: float

    def sphere(self) -> tuple[np.ndarray, float]:
        """The cutting sphere: ``(centre, radius)`` such that it leaves exactly this mouth."""
        m, t = float(self.radius), float(self.depth)
        if t <= 0 or m <= 0:
            raise ValueError(f"a well needs positive radius and depth, got {m}, {t}")
        big_r = (m * m + t * t) / (2.0 * t)
        d = np.asarray(self.direction, dtype=np.float64)
        d = d / max(float(np.linalg.norm(d)), 1e-12)
        return np.asarray(self.centre, dtype=np.float64) + d * (big_r - t), big_r


def concave_cap(
    well: Well, *, rings: int = 6, segments: int = 24, clearance: float = 0.02
) -> tuple[np.ndarray, list[list[int]]]:
    """The dark concave inlay that sits inside a cut well (A's hand-built spherical cap).

    A boolean alone leaves a bare wall; A adds a 6-ring / 24-segment cap just inside it so the
    well reads as an inlaid pip rather than a hole. Pure numpy, so it is testable.
    """
    centre, big_r = well.sphere()
    d = np.asarray(well.direction, dtype=np.float64)
    d = d / max(float(np.linalg.norm(d)), 1e-12)
    helper = np.array([1.0, 0.0, 0.0]) if abs(d[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    e1 = np.cross(d, helper)
    e1 /= max(float(np.linalg.norm(e1)), 1e-12)
    e2 = np.cross(d, e1)
    # The cap is a slightly smaller sphere about the same centre, so it sits just in front of
    # the boolean wall (visible, no z-fight) and its rim lands exactly on the mouth plane.
    r_in = big_r * (1.0 - clearance)
    a_max = math.acos(max(-1.0, min(1.0, (big_r - well.depth) / r_in)))
    verts = [centre - d * r_in]
    for j in range(1, rings + 1):
        a = a_max * j / rings
        axial, radial = r_in * math.cos(a), r_in * math.sin(a)
        for t in np.linspace(0.0, 2.0 * math.pi, segments, endpoint=False):
            verts.append(centre - d * axial + (e1 * math.cos(t) + e2 * math.sin(t)) * radial)
    # Normals point up and inward: the dish reads as a recess, not a bubble.
    faces: list[list[int]] = [[0, 1 + k, 1 + (k + 1) % segments] for k in range(segments)]
    for j in range(rings - 1):
        for k in range(segments):
            a = 1 + j * segments + k
            b = 1 + j * segments + (k + 1) % segments
            faces.append([a, a + segments, b + segments, b])
    return np.asarray(verts, dtype=np.float64), faces


def sphere_cutter(well: Well, segments: int = 24, rings: int = 16) -> tuple[np.ndarray, list]:
    """The cutting sphere of one well as geometry (joined with the others before the boolean)."""
    centre, big_r = well.sphere()
    verts, faces = uv_sphere(big_r, segments, rings)
    return verts + centre, faces


def uv_sphere(radius: float, segments: int, rings: int) -> tuple[np.ndarray, list[list[int]]]:
    """A closed UV sphere about the origin (a local copy so this module stays bpy-free)."""
    phi = np.linspace(0.0, math.pi, rings + 1)[1:-1]
    theta = np.linspace(0.0, 2.0 * math.pi, segments, endpoint=False)
    pts = [np.array([0.0, 0.0, radius])]
    for p in phi:
        pts.extend(
            np.stack(
                [
                    radius * math.sin(p) * np.cos(theta),
                    radius * math.sin(p) * np.sin(theta),
                    np.full(segments, radius * math.cos(p)),
                ],
                axis=1,
            )
        )
    pts.append(np.array([0.0, 0.0, -radius]))
    verts = np.asarray(pts, dtype=np.float64)
    faces: list[list[int]] = []
    band = len(phi)
    for j in range(segments):
        k = (j + 1) % segments
        faces.append([0, 1 + k, 1 + j])
        faces.append([len(verts) - 1, 1 + (band - 1) * segments + j, 1 + (band - 1) * segments + k])
    for i in range(band - 1):
        for j in range(segments):
            k = (j + 1) % segments
            lo, hi = 1 + i * segments, 1 + (i + 1) * segments
            faces.append([lo + j, hi + j, hi + k, lo + k])
    return verts, faces


# --------------------------------------------------------------------------------------------
# Blender-side helpers
# --------------------------------------------------------------------------------------------


def bevel(
    obj: Any, width: float, segments: int = BEVEL_SEGMENTS, *, angle_deg: float = 40.0
) -> Any:
    """A fine manufactured edge: BEVEL **and WEIGHTED_NORMAL** (A pairs them; bench500 never did).

    Without the weighted normal the bevel shades as a faceted ring -- cause 2 of the flat
    look, measured at zero occurrences across the whole bench500 stack.
    """
    _require_bpy()
    if width <= 0:
        return obj
    modifier = obj.modifiers.get("fillet") or obj.modifiers.new("fillet", "BEVEL")
    modifier.width = float(width)
    modifier.segments = int(segments)
    modifier.limit_method = "ANGLE"
    modifier.angle_limit = math.radians(angle_deg)
    modifier.use_clamp_overlap = True
    if not obj.modifiers.get("weighted_normals"):
        obj.modifiers.new("weighted_normals", "WEIGHTED_NORMAL")
    return obj


def weighted_normals(obj: Any) -> Any:
    """Add the WEIGHTED_NORMAL a BEVEL must never ship without (flat-look cause 2).

    For objects whose bevel comes from ``archetypes.add_bevel``; :func:`bevel` does both.
    """
    _require_bpy()
    if not obj.modifiers.get("weighted_normals"):
        obj.modifiers.new("weighted_normals", "WEIGHTED_NORMAL")
    return obj


def _principled(material: Any) -> Any:
    return next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def _base_material(
    name: str,
    colour: Sequence[float],
    *,
    roughness: float,
    metallic: float = 0.0,
    transmission: float = 0.0,
    ior: float | None = None,
) -> Any:
    b = _require_bpy()
    material = b.data.materials.new(name)
    material.use_nodes = True
    bsdf = _principled(material)
    bsdf.inputs["Base Color"].default_value = srgb(colour)
    bsdf.inputs["Roughness"].default_value = float(roughness)
    bsdf.inputs["Metallic"].default_value = float(metallic)
    if transmission and "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = float(transmission)
    if ior is not None and "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = float(ior)
    material.diffuse_color = srgb(colour)
    return material


def add_grain(
    material: Any,
    *,
    pattern: str = "noise",
    scale: float = 80.0,
    detail: float = 3.0,
    strength: float = 0.10,
    distance: float = 0.006,
    coords: str | None = None,
    axis: Sequence[float] | None = None,
) -> Any:
    """Add a noise or cell bump micro-relief to an existing material (A's ``surface``, cause 6).

    ``pattern="cells"`` gives Voronoi facets -- retroreflective sheeting, knurls, mouldings.

    Leaves Base Color alone, so it is safe on the colourable answer slot that
    ``real_surface`` built: the tint the gate measures does not move, only the normal.
    """
    _require_bpy()
    tree = material.node_tree
    bsdf = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None or bsdf.inputs["Normal"].is_linked:
        return material
    if pattern == "cells":
        noise = tree.nodes.new("ShaderNodeTexVoronoi")
        noise.feature = "DISTANCE_TO_EDGE"
        noise.inputs["Scale"].default_value = float(scale)
        height = noise.outputs["Distance"]
    else:
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = float(scale)
        noise.inputs["Detail"].default_value = float(detail)
        height = noise.outputs["Fac"]
    if coords or axis is not None:
        coord = tree.nodes.new("ShaderNodeTexCoord")
        source = coord.outputs[coords or "Object"]
        if axis is not None:
            stretch = tree.nodes.new("ShaderNodeVectorMath")
            stretch.operation = "MULTIPLY"
            stretch.inputs[1].default_value = tuple(float(v) for v in axis)
            tree.links.new(source, stretch.inputs[0])
            source = stretch.outputs["Vector"]
        tree.links.new(source, noise.inputs["Vector"])
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = float(strength)
    bump.inputs["Distance"].default_value = float(distance)
    tree.links.new(height, bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return material


def surface(
    name: str,
    colour: Sequence[float],
    roughness: float,
    *,
    scale: float = 80.0,
    strength: float = 0.10,
    metallic: float = 0.0,
    transmission: float = 0.0,
    ior: float | None = None,
) -> Any:
    """Procedural grain that drives Base Color **and a bump** (``v2_assets.surface``).

    Noise -> ColorRamp between ``0.82 x colour`` and ``colour`` -> Base Color, and the same
    ``Fac`` -> Bump. Used for aged cream, stoneware, glaze, rubber, foil, plaster, biscuit.
    """
    _require_bpy()
    material = _base_material(
        name, colour, roughness=roughness, metallic=metallic, transmission=transmission, ior=ior
    )
    tree = material.node_tree
    bsdf = _principled(material)
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = float(scale)
    noise.inputs["Detail"].default_value = 3.0
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.18
    ramp.color_ramp.elements[0].color = srgb(shade(colour, 0.82))
    ramp.color_ramp.elements[1].position = 0.84
    ramp.color_ramp.elements[1].color = srgb(colour)
    tree.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.006
    bump.inputs["Strength"].default_value = float(strength)
    tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return material


def wood(
    name: str,
    colour: Sequence[float] = (85, 49, 26),
    *,
    axis: Sequence[float] = (5.0, 5.0, 0.32),
    roughness: float = 0.42,
) -> Any:
    """Anisotropic wood grain (``v2_assets.wood``).

    The non-uniform ``axis`` multiply on the generated coordinate is what makes it *grain*
    rather than blobs; end grain is the same call with ``axis=(5, 1, 5)``.
    """
    _require_bpy()
    material = _base_material(name, colour, roughness=roughness)
    tree = material.node_tree
    bsdf = _principled(material)
    coord = tree.nodes.new("ShaderNodeTexCoord")
    stretch = tree.nodes.new("ShaderNodeVectorMath")
    stretch.operation = "MULTIPLY"
    stretch.inputs[1].default_value = tuple(float(v) for v in axis)
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 5.0
    noise.inputs["Detail"].default_value = 4.0
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = srgb(shade(colour, 0.42))
    ramp.color_ramp.elements[1].color = srgb(colour)
    tree.links.new(coord.outputs["Generated"], stretch.inputs[0])
    tree.links.new(stretch.outputs["Vector"], noise.inputs["Vector"])
    tree.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.13
    bump.inputs["Distance"].default_value = 0.009
    tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return material


def cells(
    name: str,
    colour: Sequence[float],
    roughness: float,
    *,
    scale: float = 90.0,
    strength: float = 0.25,
    metallic: float = 0.0,
) -> Any:
    """A Voronoi cell relief: retroreflective microprism sheeting, knurls, textured mouldings.

    The same noise -> bump idea as :func:`surface` with a cell pattern instead of noise, so the
    cells read as facets at delivery size rather than as a printed texture.
    """
    _require_bpy()
    material = _base_material(name, colour, roughness=roughness, metallic=metallic)
    tree = material.node_tree
    bsdf = _principled(material)
    voronoi = tree.nodes.new("ShaderNodeTexVoronoi")
    voronoi.feature = "DISTANCE_TO_EDGE"
    voronoi.inputs["Scale"].default_value = float(scale)
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = srgb(shade(colour, 0.88))
    ramp.color_ramp.elements[1].position = 0.35
    ramp.color_ramp.elements[1].color = srgb(colour)
    tree.links.new(voronoi.outputs["Distance"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = float(strength)
    bump.inputs["Distance"].default_value = 0.004
    tree.links.new(voronoi.outputs["Distance"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return material


def tube(
    name: str,
    coords: Sequence[Sequence[float]],
    radius: float,
    *,
    resolution: int = 3,
) -> Any:
    """A POLY curve with a bevel depth (``render_designs.tube``), returned as curve **data**.

    The workhorse for cables, coils, threads, bristles, seams and scoring marks -- bench500
    had no curve geometry at all, so every one of those was either missing or a box. Data,
    not an object, so a builder hands it to ``RealObject.emit`` and the part carries the
    element's pass index like any other.
    """
    b = _require_bpy()
    pts = np.asarray(coords, dtype=np.float64).reshape(-1, 3)
    if len(pts) < 2:
        raise ValueError("a tube needs at least two points")
    curve = b.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 1
    curve.bevel_depth = float(radius)
    curve.bevel_resolution = int(resolution)
    spline = curve.splines.new("POLY")
    spline.points.add(len(pts) - 1)
    for point, value in zip(spline.points, pts):
        point.co = (float(value[0]), float(value[1]), float(value[2]), 1.0)
    return curve


GLYPH_ASPECT = 0.58  # mean advance width of a glyph as a fraction of the font size
GLYPH_CAP = 0.78  # cap height as a fraction of the font size


def text_size_to_fit(body: str, size: float, fit: Sequence[float] | None) -> float:
    """Largest font size at or below ``size`` whose string fits a ``(width, height)`` box.

    Analytic rather than measured: a FONT curve only reports its dimensions after a depsgraph
    update, and a builder that needs one cannot run inside ``mesh()``. The estimate is
    conservative, so a legend never leaves the face it is printed on.
    """
    if fit is None:
        return float(size)
    chars = max(len(str(body)), 1)
    width, height = float(fit[0]), float(fit[1])
    return float(min(size, width / max(GLYPH_ASPECT * chars, 1e-9), height / max(GLYPH_CAP, 1e-9)))


def text(
    name: str,
    body: str,
    size: float,
    *,
    extrude: float = 0.0,
    align_x: str = "CENTER",
    align_y: str = "CENTER",
    fit: Sequence[float] | None = None,
) -> Any:
    """A real extruded FONT curve (``render_designs.text``), returned as curve **data**.

    bench500 had zero FONT objects: key legends, batch codes, brand marks, graduations,
    file/rank letters and house numerals were binary mask decals on a quad or simply absent.

    Args:
        name: Curve name.
        body: The string.
        size: Font size in world units, before fitting.
        extrude: Extrusion depth; 0 for print that lies in a surface.
        align_x: Horizontal alignment.
        align_y: Vertical alignment.
        fit: ``(width, height)`` the string must fit inside -- see :func:`text_size_to_fit`.

    Returns:
        The FONT curve data.
    """
    b = _require_bpy()
    curve = b.data.curves.new(name, "FONT")
    curve.body = str(body)
    curve.size = text_size_to_fit(body, size, fit)
    curve.align_x = align_x
    curve.align_y = align_y
    curve.extrude = float(extrude)
    return curve


def recesses(
    name: str,
    verts: np.ndarray,
    faces: Sequence[Sequence[int]],
    wells: Sequence[Well],
    *,
    slots: Sequence[int] | None = None,
    body_slot: int = 0,
    well_slot: int = 1,
    smooth: bool = False,
) -> tuple[np.ndarray, list[list[int]], list[int]]:
    """Cut real spherical wells with ONE exact boolean, then inlay a concave cap in each.

    Ported from ``v2_assets.recesses`` but built the way ``real_objects.bake_holes`` is: the
    N cutters are joined as **geometry** into a single mesh (no ``bpy.ops``), differenced
    once with the EXACT solver, baked through the depsgraph, and every temporary object, mesh
    and material deleted -- a surviving cutter would be keyframed visible by the engine's
    rigid-track path. The body's own material slots survive the bake (the boolean transfers
    them), so a two-layer body keeps its layers.

    Args:
        name: Base name for the temporaries.
        verts: Body vertices.
        faces: Body faces.
        wells: The recesses to cut.
        slots: Material slot per input face; None for a single-slot body.
        body_slot: Slot of the body when ``slots`` is None.
        well_slot: Slot of the cut walls and the concave caps.
        smooth: Shade the body smooth before the bake.

    Returns:
        ``(verts, faces, material_indices)``.
    """
    b = _require_bpy()
    import archetypes as arch  # local: this module must stay importable without bpy

    in_slots = [int(s) for s in slots] if slots is not None else [body_slot] * len(faces)
    if len(in_slots) != len(faces):
        raise ValueError("one slot per face")
    if not wells:
        return np.asarray(verts, dtype=np.float64), [list(f) for f in faces], in_slots
    order = sorted(set(in_slots) | {well_slot})
    temp = {value: b.data.materials.new(f"{name}_slot{value}_tmp") for value in order}
    base_mesh = arch.make_mesh(
        name + "_base",
        verts,
        faces,
        material_indices=[order.index(s) for s in in_slots],
        smooth=smooth,
    )
    for value in order:
        base_mesh.materials.append(temp[value])
    base = b.data.objects.new(f"{name}_base", base_mesh)
    b.context.scene.collection.objects.link(base)
    cut_verts, cut_faces, _ = arch.concat_geometry([sphere_cutter(w) for w in wells])
    cutter_mesh = arch.make_mesh(f"{name}_cutter", cut_verts, cut_faces)
    cutter_mesh.materials.append(temp[well_slot])
    cutter = b.data.objects.new(f"{name}_cutter", cutter_mesh)
    b.context.scene.collection.objects.link(cutter)
    modifier = base.modifiers.new("wells", "BOOLEAN")
    modifier.operation = "DIFFERENCE"
    modifier.solver = "EXACT"
    modifier.object = cutter
    if hasattr(modifier, "material_mode"):
        modifier.material_mode = "TRANSFER"
    depsgraph = b.context.evaluated_depsgraph_get()
    baked = b.data.meshes.new_from_object(base.evaluated_get(depsgraph), depsgraph=depsgraph)
    out = np.empty(len(baked.vertices) * 3, dtype=np.float64)
    baked.vertices.foreach_get("co", out)
    out_verts = out.reshape(-1, 3)
    out_faces = [list(p.vertices) for p in baked.polygons]
    back = {}
    for index, material in enumerate(baked.materials):
        for value, temp_material in temp.items():
            if material == temp_material:
                back[index] = value
    baked_slots = [back.get(int(p.material_index), body_slot) for p in baked.polygons]
    for obj in (base, cutter):
        mesh = obj.data
        b.data.objects.remove(obj)
        b.data.meshes.remove(mesh)
    b.data.meshes.remove(baked)
    for material in temp.values():
        b.data.materials.remove(material)
    pieces = [(out_verts, out_faces)] + [concave_cap(w) for w in wells]
    all_verts, all_faces, owner = arch.concat_geometry(pieces)
    running = _face_index(owner)
    all_slots = [baked_slots[i] if o == 0 else well_slot for o, i in zip(owner, running)]
    return all_verts, all_faces, all_slots


def _face_index(owner: Sequence[int]) -> list[int]:
    """Running index of each face within its own part (so baked slots line up)."""
    counts: dict[int, int] = {}
    out = []
    for o in owner:
        out.append(counts.get(o, 0))
        counts[o] = counts.get(o, 0) + 1
    return out


def flute(
    verts: np.ndarray,
    radius: float,
    count: int,
    depth: float,
    *,
    n_range: Sequence[float] | None = None,
    band: float = 0.06,
    phase: float = 0.0,
) -> np.ndarray:
    """Press ``count`` inward flutes into the outer band of a solid of revolution.

    A milled chip rim, a knurled screw band, spanner marks on a nut flat. Inward only, and
    only for vertices already within ``band`` of ``radius``, so the widest band of the object
    stays exactly the footprint (the ``_Cylinder`` rule) whatever the flute depth.

    Args:
        verts: ``(N, 3)`` vertices about the axis.
        radius: The outer radius the flutes are cut into.
        count: Number of flutes around the circumference.
        depth: Flute depth in world units.
        n_range: ``(n0, n1)`` height window; None for the whole height.
        band: Radial window as a fraction of ``radius``.
        phase: Angular phase.

    Returns:
        A new ``(N, 3)`` array.
    """
    v = np.asarray(verts, dtype=np.float64).reshape(-1, 3).copy()
    r = np.hypot(v[:, 0], v[:, 1])
    theta = np.arctan2(v[:, 1], v[:, 0])
    window = np.clip((r - radius * (1.0 - band)) / max(radius * band, 1e-12), 0.0, 1.0)
    if n_range is not None:
        inside = (v[:, 2] >= n_range[0]) & (v[:, 2] <= n_range[1])
        window = window * inside
    cut = float(depth) * window * 0.5 * (1.0 + np.cos(count * theta + phase))
    scale = np.where(r > 1e-12, np.clip((r - cut) / np.maximum(r, 1e-12), 0.0, 1.0), 1.0)
    v[:, 0] *= scale
    v[:, 1] *= scale
    return v
