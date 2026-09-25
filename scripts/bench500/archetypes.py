#!/usr/bin/env python3
"""Blender-side builders for every archetype in the bench500 vocabulary (interface doc §3).

Each archetype turns a :class:`Footprint` -- the bound state layer's exact pixel footprint,
already mapped to the plane-local frame ``(a, b, n)`` -- into geometry whose silhouette seen by
the engine's camera is that footprint. Two placement modes:

* **absolute** (static layers, non-rigid tracks): vertices are built in plane coordinates at
  ``n in [n0, n0 + depth]`` and ray-compensated per vertex, so every vertex lands on the camera
  ray through its footprint point. Walls are therefore edge-on to the camera and the top face
  projects exactly onto the footprint; perspective cannot narrow a maze corridor.
* **relative** (rigid tracks, and the parametric archetypes everywhere): the mesh is built about
  the footprint centre at ``n in [0, depth]``; the engine places and rotates the object and
  ray-compensates its translation by the centroid height.

Materials come from the rendering-route realism stack (``rr.mat_pbr``, ``rr.mat_principled``,
``rr.mat_beam``) with a keep-hue wrapper; generated image textures are never used.

This module imports ``bpy`` and only runs inside Blender.
"""

from __future__ import annotations

import logging
import math
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Callable, Sequence

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils import geometry as mgeometry

HERE = Path(__file__).resolve().parent
for _path in (HERE, HERE.parent / "themes"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import engine_geometry as eg  # noqa: E402
import render_real_variants_blender as rr  # noqa: E402

logger = logging.getLogger(__name__)

DECAL_DEPTH = 0.0015
CARD_THICKNESS = 0.006
KEEP_EXACT_EMISSION = 0.85
# Mask-image level of a mark's halo ring (ink is 1.0, nothing 0.0).
HALO_LEVEL = 0.5
DEFAULT_TILE_WORLD = 1.0
DARK_ALBEDO = 0.03  # linear; below this a solid body gets a thin coat (``add_dark_sheen``)
DARK_SHEEN_COAT = 0.25
CIRCULARITY_MIN = 0.8
RECT_FILL_MIN = 0.85
PAPER_RGB = (238, 234, 222)
# Printed ink is matte: at roughness 0.35 and the default F0 a near-black glyph mirrors the
# bright zenith and displays as a grey (G-13 d3 read (38,35,28) for (7,5,4) ink).
PRINT_INK_ROUGHNESS = 0.8
PRINT_INK_SPECULAR = 0.2
# The state mask of an antialiased glyph keeps only its core (G-13's digits: 2.8 px strokes that
# read ~4 px in the abstract), and the pixel filter thins it again; strokes at most this thick
# are printed one pixel bolder on each side so the glyph keeps its weight and stays legible.
PRINT_BOLD_MAX_PX = 4.0
# A 1-2 px painted line or groove (a lattice, grout, a seam) disappears under the pixel filter and
# the denoiser; such strokes are laid one pixel wider on each side (centre line unchanged).
LINE_BOLD_MAX_PX = 2.0
LINE_SHAPE_CLASSES = frozenset({"line", "polyline", "curve", "grid", "arrow"})
HOUSING_RGB = (34, 34, 36)
GLASS_RGB = (238, 244, 248)
FOLIAGE_RGB = (46, 78, 34)

ARCHETYPE_NAMES = (
    "extruded_slab",
    "ball",
    "stone_puck",
    "coin_token",
    "peg",
    "block",
    "tile",
    "prism",
    "ring_hoop",
    "rope_line",
    "rod_rail",
    "wall_strip",
    "groove",
    "decal_paint",
    "decal_print",
    "emissive_light",
    "liquid_fill",
    "glass_block",
    "beam",
    "foliage",
)


# --------------------------------------------------------------------------------------------
# Data carried into the builders
# --------------------------------------------------------------------------------------------


@dataclass
class Footprint:
    """One layer's footprint at one frame (or its union), in plane coordinates.

    Attributes:
        rings: Outer rings and holes, pixel-EDGE exact, plane ``(a, b)``.
        centre: Footprint centre ``(a, b)`` (the state centroid).
        area: Area in world units squared (mask pixel count x k^2).
        segments: ``(M, 4)`` centre-line segments ``a1, b1, a2, b2``.
        thickness: Stroke thickness in world units (line-like classes).
        mask: Full-frame boolean mask, or None.
        mapping: Plane mapping.
        shape_class: State shape class.
        shift: Plane offset already subtracted (relative mode), ``(0, 0)`` when absolute.
    """

    rings: list[np.ndarray]
    centre: tuple[float, float]
    area: float
    segments: np.ndarray
    thickness: float
    mask: np.ndarray | None
    mapping: eg.PlaneMapping
    shape_class: str = "polygon"
    shift: tuple[float, float] = (0.0, 0.0)
    hole_flags: list[bool] | None = None
    crop_box: tuple[int, int, int, int] | None = None
    is_union: bool = False
    from_boxes: bool = False
    source: str = "mask_trace"

    @property
    def k(self) -> float:
        """World units per pixel."""
        return self.mapping.k

    @property
    def radius(self) -> float:
        """Equivalent-disc radius."""
        return math.sqrt(max(self.area, 0.0) / math.pi)

    @property
    def holes(self) -> list[bool]:
        """Hole flag per ring (explicit for box-derived rings, else from nesting)."""
        if self.hole_flags is not None and len(self.hole_flags) == len(self.rings):
            return list(self.hole_flags)
        return eg.ring_nesting(self.rings)

    def outer_points(self) -> np.ndarray:
        """All vertices of all non-hole rings."""
        pts = [r for r, hole in zip(self.rings, self.holes) if not hole]
        return np.vstack(pts) if pts else np.zeros((0, 2))

    def polygon_area(self) -> float:
        """Even-odd area of the rings."""
        return float(
            sum(
                -abs(eg.ring_signed_area(r)) if hole else abs(eg.ring_signed_area(r))
                for r, hole in zip(self.rings, self.holes)
            )
        )

    def circularity(self) -> float:
        """Disc-likeness: area over the area of the centred disc reaching the outline.

        1.0 for a disc, 0.67 for a square, lower for elongated shapes. Unlike ``4 pi A / P^2``
        it is insensitive to the staircase perimeter of a pixel-traced outline; specks, a small
        highlight hole and a single spur do not count against it (``eg.disc_circularity``).
        """
        return eg.disc_circularity(self.rings, self.holes, self.centre, self.area)

    def hole_area(self) -> float:
        """Total area of hole rings."""
        return float(sum(abs(eg.ring_signed_area(r)) for r, h in zip(self.rings, self.holes) if h))

    def crop(self) -> tuple[int, int, int, int] | None:
        """Inclusive pixel bbox of the mask (or the fixed crop a non-rigid decal uses)."""
        if self.crop_box is not None:
            return self.crop_box
        return None if self.mask is None else eg.mask_bbox(self.mask)

    def relative(self) -> "Footprint":
        """Copy expressed about its own centre (relative mode)."""
        ca, cb = self.centre
        segs = self.segments.copy()
        if len(segs):
            segs[:, [0, 2]] -= ca
            segs[:, [1, 3]] -= cb
        return replace(
            self,
            rings=[r - np.array([ca, cb]) for r in self.rings],
            segments=segs,
            centre=(0.0, 0.0),
            shift=(self.shift[0] + ca, self.shift[1] + cb),
        )

    def line_segments(self) -> np.ndarray:
        """Centre-line segments, or a PCA line through the outer points when none are given."""
        if len(self.segments):
            return self.segments
        pts = self.outer_points()
        if len(pts) < 2:
            return np.zeros((0, 4))
        start, end, _ = eg.pca_line(pts)
        return np.array([[start[0], start[1], end[0], end[1]]])

    def stroke_width(self) -> float:
        """Stroke thickness, from the state or ``area / centre-line length``."""
        if self.thickness > 0:
            return self.thickness
        segs = self.line_segments()
        length = float(np.hypot(segs[:, 2] - segs[:, 0], segs[:, 3] - segs[:, 1]).sum())
        if length <= 0:
            return 2 * self.radius
        return max(self.area / length, 1.5 * self.k)


@dataclass
class BuildSpec:
    """One plan binding, normalised."""

    layer: str
    element: str | None
    archetype: str
    pass_index: int
    base_rgb: tuple[int, int, int]
    colour_rule: str = "keep_hue"
    pbr: str | None = None
    height_world: float | None = None
    roughness: float | None = None
    requested_archetype: str | None = None
    tint_linear: tuple[float, float, float] | None = None
    tile_world: float | None = None
    plan_tint: bool = False
    expected_rgb: tuple[int, int, int] | None = None
    description: str = ""
    answer_bearing: bool = False
    presentation: dict[str, Any] | None = None

    def halo(self) -> tuple[tuple[int, int, int], int] | None:
        """``(rgb, px)`` of a mark halo or a clash outline, when the plan asks for one."""
        pres = self.presentation or {}
        ring = pres.get("halo") or pres.get("outline")
        if not isinstance(ring, dict) or int(ring.get("px") or 0) <= 0:
            return None
        rgb = ring.get("rgb") or [236, 232, 220]
        return (int(rgb[0]), int(rgb[1]), int(rgb[2])), int(ring["px"])

    def emission(self) -> float:
        """Emission strength of a lit mark ink (0 for plain ink)."""
        pres = self.presentation or {}
        if pres.get("ink") != "emissive":
            return 0.0
        return float(pres.get("emission_strength") or 0.0)


@dataclass
class BuildContext:
    """Scene-wide services handed to every builder."""

    mapping: eg.PlaneMapping
    camera_centre: np.ndarray
    root: bpy.types.Object
    pbr_root: Path | None
    asset_index: dict[str, Any]
    rng: np.random.Generator
    others_mask: Callable[[str], np.ndarray]
    ground_material: bpy.types.Material | None = None
    notes: dict[str, list[str]] = field(default_factory=dict)

    def note(self, layer: str, message: str) -> None:
        """Record a build note for ``render.json``."""
        self.notes.setdefault(layer, []).append(message)
        logger.info("%s: %s", layer, message)


@dataclass
class Part:
    """An object an archetype created besides the primary mesh."""

    obj: bpy.types.Object
    role: str  # "primary" (carries the pass index), "support" or "light"


# --------------------------------------------------------------------------------------------
# Mesh construction
# --------------------------------------------------------------------------------------------


def make_mesh(
    name: str,
    verts: np.ndarray,
    faces: Sequence[Sequence[int]],
    *,
    material_indices: Sequence[int] | None = None,
    smooth: bool = False,
    sharp_angle_deg: float | None = None,
    uv_tile: float = DEFAULT_TILE_WORLD,
    uv_origin: tuple[float, float] = (0.0, 0.0),
) -> bpy.types.Mesh:
    """Build a mesh with box-projected, world-unit UVs in its own coordinates.

    UVs come from the vertex positions in the object's own frame, so a rigid object's texture
    rides with it and a static one is fixed in the world.

    Args:
        name: Mesh name.
        verts: ``(N, 3)`` plane-local vertices.
        faces: Vertex index lists.
        material_indices: Per face material slot.
        smooth: Smooth shading.
        sharp_angle_deg: Mark edges sharper than this as sharp (with ``smooth``).
        uv_tile: World units per UV unit.
        uv_origin: ``(a, b)`` subtracted before scaling.

    Returns:
        The mesh.
    """
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(np.asarray(verts, dtype=np.float64).tolist(), [], [list(f) for f in faces])
    mesh.update(calc_edges=True)
    n_poly = len(mesh.polygons)
    if n_poly == 0:
        return mesh
    if material_indices is not None:
        mesh.polygons.foreach_set("material_index", np.asarray(material_indices, dtype=np.int32))
    if smooth:
        mesh.polygons.foreach_set("use_smooth", np.ones(n_poly, dtype=bool))
        if sharp_angle_deg is not None and hasattr(mesh, "set_sharp_from_angle"):
            mesh.set_sharp_from_angle(angle=math.radians(sharp_angle_deg))
    n_loops = len(mesh.loops)
    loop_vert = np.empty(n_loops, dtype=np.int32)
    mesh.loops.foreach_get("vertex_index", loop_vert)
    totals = np.empty(n_poly, dtype=np.int32)
    mesh.polygons.foreach_get("loop_total", totals)
    normals = np.empty(n_poly * 3, dtype=np.float32)
    mesh.polygons.foreach_get("normal", normals)
    normals = np.abs(normals.reshape(-1, 3))
    axis = np.repeat(np.argmax(normals, axis=1), totals)
    pos = np.asarray(verts, dtype=np.float64)[loop_vert]
    a = pos[:, 0] - uv_origin[0]
    b = pos[:, 1] - uv_origin[1]
    n = pos[:, 2]
    uv = np.where(
        (axis == 2)[:, None],
        np.stack([a, b], axis=1),
        np.where((axis == 0)[:, None], np.stack([b, n], axis=1), np.stack([a, n], axis=1)),
    )
    layer = mesh.uv_layers.new(name="UVMap")
    layer.data.foreach_set("uv", (uv / max(uv_tile, 1e-6)).astype(np.float32).ravel())
    return mesh


def shift_world_uvs(mesh: bpy.types.Mesh, da: float, db: float, uv_tile: float = 1.0) -> None:
    """Translate a ``make_mesh`` box projection by ``(da, db)`` plane units.

    Faces projected along ``n`` use ``(a, b)``, faces facing ``a`` use ``(b, n)`` and faces
    facing ``b`` use ``(a, n)``; only the in-plane components move, so the texture travels with
    a translating non-rigid shape without sliding up its sides.
    """
    if not mesh.uv_layers or (abs(da) < 1e-12 and abs(db) < 1e-12):
        return
    n_poly = len(mesh.polygons)
    totals = np.empty(n_poly, dtype=np.int32)
    mesh.polygons.foreach_get("loop_total", totals)
    normals = np.empty(n_poly * 3, dtype=np.float32)
    mesh.polygons.foreach_get("normal", normals)
    axis = np.repeat(np.argmax(np.abs(normals.reshape(-1, 3)), axis=1), totals)
    data = mesh.uv_layers[0].data
    uv = np.empty(len(data) * 2, dtype=np.float32)
    data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    scale = 1.0 / max(uv_tile, 1e-6)
    uv[axis == 2, 0] -= da * scale
    uv[axis == 2, 1] -= db * scale
    uv[axis == 0, 0] -= db * scale
    uv[axis == 1, 0] -= da * scale
    data.foreach_set("uv", uv.ravel())


def extrude_rings(
    rings: Sequence[np.ndarray],
    n0: float,
    n1: float | Callable[[np.ndarray], np.ndarray],
    taper: np.ndarray | None,
    *,
    with_bottom: bool = True,
    holes: Sequence[bool] | None = None,
    area_check: bool = False,
) -> tuple[np.ndarray, list[list[int]]] | None:
    """Extrude even-odd rings between ``n0`` and ``n1`` (or a per-vertex top function).

    Args:
        rings: Rings in plane coordinates.
        n0: Bottom ``n``.
        n1: Top ``n`` or a function of the ``(M, 2)`` ring points returning top ``n``.
        taper: Camera centre for per-vertex ray compensation, or None.
        with_bottom: Emit the bottom cap (closed mesh; needed for transmission).
        holes: Explicit hole flag per ring (else derived from nesting).
        area_check: Return None when the cap triangulation's area disagrees with the rings'
            even-odd area by more than 1% (a scanfill failure the caller routes around).

    Returns:
        ``(verts, faces)``, or None when ``area_check`` fails.
    """
    flags = list(holes) if holes is not None and len(holes) == len(rings) else None
    kept = []
    for index, ring in enumerate(rings):
        ring = eg.clean_ring(ring)
        if len(ring) >= 3 and abs(eg.ring_signed_area(ring)) > 1e-12:
            kept.append((ring, flags[index] if flags is not None else False))
    if not kept:
        return np.zeros((0, 3)), []
    rings = [ring for ring, _ in kept]
    holes = [flag for _, flag in kept] if flags is not None else eg.ring_nesting(rings)
    pts2 = np.vstack(rings)
    m = len(pts2)
    top_n = n1(pts2) if callable(n1) else np.full(m, float(n1))
    verts = np.zeros((2 * m, 3))
    verts[:m, :2] = pts2
    verts[:m, 2] = n0
    verts[m:, :2] = pts2
    verts[m:, 2] = top_n
    faces: list[list[int]] = []
    tris = mgeometry.tessellate_polygon(
        [[Vector((float(x), float(y), 0.0)) for x, y in r] for r in rings]
    )
    tri_area = 0.0
    for i, j, kk in tris:
        p0, p1, p2 = pts2[i], pts2[j], pts2[kk]
        cross = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0])
        if abs(cross) < 1e-14:
            continue
        tri_area += abs(cross) / 2.0
        if cross < 0:
            j, kk = kk, j
        faces.append([m + i, m + j, m + kk])
        if with_bottom:
            faces.append([kk, j, i])
    if area_check:
        expected = sum(
            -abs(eg.ring_signed_area(r)) if hole else abs(eg.ring_signed_area(r))
            for r, hole in zip(rings, holes)
        )
        if abs(tri_area - expected) > 0.01 * max(abs(expected), 1e-9):
            return None
    start = 0
    for ring, hole in zip(rings, holes):
        count = len(ring)
        solid_left = (eg.ring_signed_area(ring) > 0) != hole
        for i in range(count):
            bi, bj = start + i, start + (i + 1) % count
            quad = [bi, bj, bj + m, bi + m] if solid_left else [bj, bi, bi + m, bj + m]
            faces.append(quad)
        start += count
    if taper is not None:
        verts = eg.ray_compensate(verts, taper)
    return verts, faces


def extrude_footprint(
    fp: "Footprint",
    n0: float,
    n1: float | Callable[[np.ndarray], np.ndarray],
    taper: np.ndarray | None,
) -> tuple[np.ndarray, list[list[int]]]:
    """Extrude a footprint, falling back to exact mask boxes if triangulation misbehaves.

    Box-derived footprints (``from_boxes``) are extruded one box at a time.
    """
    if fp.from_boxes:
        verts, faces, _ = concat_geometry([extrude_rings([r], n0, n1, taper) for r in fp.rings])
        return verts, faces
    result = extrude_rings(fp.rings, n0, n1, taper, holes=fp.holes, area_check=True)
    if result is not None:
        return result
    logger.warning("triangulation area mismatch; extruding exact mask boxes instead")
    if fp.mask is None:
        return extrude_rings(fp.rings, n0, n1, taper, holes=fp.holes)
    rings = box_rings_from_pixels(fp.mapping, eg.mask_to_boxes(fp.mask))
    if fp.shift != (0.0, 0.0):
        rings = [r - np.array(fp.shift) for r in rings]
    verts, faces, _ = concat_geometry([extrude_rings([r], n0, n1, taper) for r in rings])
    return verts, faces


def cylinder_geometry(radius: float, depth: float, segments: int = 64) -> tuple[np.ndarray, list]:
    """Closed cylinder about the ``n`` axis, ``n in [0, depth]``."""
    theta = np.linspace(0, 2 * math.pi, segments, endpoint=False)
    ring = np.stack([radius * np.cos(theta), radius * np.sin(theta)], axis=1)
    verts = np.zeros((2 * segments, 3))
    verts[:segments, :2] = ring
    verts[segments:, :2] = ring
    verts[segments:, 2] = depth
    faces = [list(range(segments - 1, -1, -1)), list(range(segments, 2 * segments))]
    for i in range(segments):
        j = (i + 1) % segments
        faces.append([i, j, segments + j, segments + i])
    return verts, faces


def sphere_geometry(radius: float, segments: int = 48, rings: int = 24) -> tuple[np.ndarray, list]:
    """UV sphere resting on ``n = 0`` (centre at ``n = radius``)."""
    verts = [(0.0, 0.0, 0.0)]
    for r in range(1, rings):
        phi = math.pi * r / rings
        z = radius - radius * math.cos(phi)
        rr_ = radius * math.sin(phi)
        for s in range(segments):
            theta = 2 * math.pi * s / segments
            verts.append((rr_ * math.cos(theta), rr_ * math.sin(theta), z))
    verts.append((0.0, 0.0, 2 * radius))
    faces: list[list[int]] = []
    top = len(verts) - 1
    for s in range(segments):
        faces.append([0, 1 + (s + 1) % segments, 1 + s])
    for r in range(rings - 2):
        base0 = 1 + r * segments
        base1 = base0 + segments
        for s in range(segments):
            t = (s + 1) % segments
            faces.append([base0 + s, base0 + t, base1 + t, base1 + s])
    last = 1 + (rings - 2) * segments
    for s in range(segments):
        faces.append([last + s, last + (s + 1) % segments, top])
    return np.asarray(verts), faces


def torus_geometry(major: float, minor: float, seg_u: int = 64, seg_v: int = 16) -> tuple:
    """Torus about the ``n`` axis resting on ``n = 0``."""
    verts = []
    for i in range(seg_u):
        u = 2 * math.pi * i / seg_u
        for j in range(seg_v):
            v = 2 * math.pi * j / seg_v
            radial = major + minor * math.cos(v)
            verts.append((radial * math.cos(u), radial * math.sin(u), minor + minor * math.sin(v)))
    faces = []
    for i in range(seg_u):
        for j in range(seg_v):
            a = i * seg_v + j
            b = ((i + 1) % seg_u) * seg_v + j
            c = ((i + 1) % seg_u) * seg_v + (j + 1) % seg_v
            d = i * seg_v + (j + 1) % seg_v
            faces.append([a, b, c, d])
    return np.asarray(verts), faces


def tube_geometry(
    segments: np.ndarray, radius: float, n_centre: float, *, sides: int = 12, joints: bool = True
) -> tuple[np.ndarray, list]:
    """Swept circle along each in-plane segment, with ball joints at the ends."""
    all_verts: list[np.ndarray] = []
    all_faces: list[list[int]] = []
    offset = 0
    theta = np.linspace(0, 2 * math.pi, sides, endpoint=False)
    for seg in np.asarray(segments, dtype=np.float64).reshape(-1, 4):
        p = np.array([seg[0], seg[1]])
        q = np.array([seg[2], seg[3]])
        length = float(np.hypot(*(q - p)))
        if length < 1e-9:
            continue
        d = (q - p) / length
        side = np.array([-d[1], d[0], 0.0])
        up = np.array([0.0, 0.0, 1.0])
        circle = radius * (np.cos(theta)[:, None] * side + np.sin(theta)[:, None] * up)
        start = np.array([p[0], p[1], n_centre]) + circle
        end = np.array([q[0], q[1], n_centre]) + circle
        verts = np.vstack([start, end])
        faces = [list(range(sides - 1, -1, -1)), list(range(sides, 2 * sides))]
        for i in range(sides):
            j = (i + 1) % sides
            faces.append([i, j, sides + j, sides + i])
        all_verts.append(verts)
        all_faces.extend([[offset + v for v in f] for f in faces])
        offset += len(verts)
        if joints:
            for centre in (p, q):
                sv, sf = sphere_geometry(radius, 12, 6)
                sv = sv + np.array([centre[0], centre[1], n_centre - radius])
                all_verts.append(sv)
                all_faces.extend([[offset + v for v in f] for f in sf])
                offset += len(sv)
    if not all_verts:
        return np.zeros((0, 3)), []
    return np.vstack(all_verts), all_faces


def segment_rectangles(segments: np.ndarray, width: float) -> list[np.ndarray]:
    """Rectangles of the given width around each segment, extended by half a width."""
    rings = []
    for seg in np.asarray(segments, dtype=np.float64).reshape(-1, 4):
        p = np.array([seg[0], seg[1]])
        q = np.array([seg[2], seg[3]])
        length = float(np.hypot(*(q - p)))
        if length < 1e-9:
            d = np.array([1.0, 0.0])
        else:
            d = (q - p) / length
        nrm = np.array([-d[1], d[0]]) * width / 2
        p2, q2 = p - d * width / 2, q + d * width / 2
        rings.append(np.array([p2 - nrm, q2 - nrm, q2 + nrm, p2 + nrm]))
    return rings


def box_rings_from_pixels(
    mapping: eg.PlaneMapping, boxes: Sequence[tuple[int, int, int, int]]
) -> list[np.ndarray]:
    """Inclusive pixel boxes to plane rectangles on pixel edges."""
    rings = []
    for x0, y0, x1, y1 in boxes:
        a0, b0 = mapping.edge_to_plane(x0, y0)
        a1, b1 = mapping.edge_to_plane(x1 + 1, y1 + 1)
        rings.append(np.array([[a0, b1], [a1, b1], [a1, b0], [a0, b0]], dtype=np.float64))
    return rings


def concat_geometry(parts: Sequence[tuple[np.ndarray, list]]) -> tuple[np.ndarray, list, list]:
    """Concatenate ``(verts, faces)`` pairs; returns verts, faces and per-face part index."""
    verts, faces, owner = [], [], []
    offset = 0
    for index, (v, f) in enumerate(parts):
        if len(v) == 0:
            continue
        verts.append(np.asarray(v))
        faces.extend([[offset + i for i in face] for face in f])
        owner.extend([index] * len(f))
        offset += len(v)
    if not verts:
        return np.zeros((0, 3)), [], []
    return np.vstack(verts), faces, owner


def add_bevel(
    obj: bpy.types.Object, width: float, segments: int = 2, angle_deg: float = 40.0
) -> None:
    """Angle-limited bevel: rounds edges without moving the outer silhouette."""
    if width <= 0:
        return
    modifier = obj.modifiers.get("fillet") or obj.modifiers.new("fillet", "BEVEL")
    modifier.width = width
    modifier.segments = segments
    modifier.limit_method = "ANGLE"
    modifier.angle_limit = math.radians(angle_deg)
    modifier.use_clamp_overlap = True


def new_object(ctx: BuildContext, name: str, data: Any) -> bpy.types.Object:
    """Create an object parented to the plane root."""
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = ctx.root
    return obj


# --------------------------------------------------------------------------------------------
# Materials
# --------------------------------------------------------------------------------------------


def _principled(material: bpy.types.Material) -> Any:
    return next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def _output(material: bpy.types.Material) -> Any:
    return next(n for n in material.node_tree.nodes if n.type == "OUTPUT_MATERIAL")


def linear(rgb255: Sequence[float]) -> tuple[float, float, float, float]:
    """sRGB 0-255 to a linear RGBA socket value."""
    r, g, b = eg.srgb_to_linear(rgb255)
    return (r, g, b, 1.0)


def pbr_tile(ctx: BuildContext, set_name: str) -> float:
    """Life-size tile width of a PBR set from the asset index, else the default."""
    for entry in ctx.asset_index.get("pbr", []) or []:
        if entry.get("name") == set_name and entry.get("tile_world"):
            return float(entry["tile_world"])
    return DEFAULT_TILE_WORLD


def pbr_mean_luminance(ctx: BuildContext, set_name: str) -> float:
    """Mean linear albedo luminance of a PBR set (0.2 when unknown)."""
    for entry in ctx.asset_index.get("pbr", []) or []:
        if entry.get("name") == set_name and entry.get("albedo_linear"):
            r, g, b = entry["albedo_linear"]
            return max(0.02, 0.2126 * r + 0.7152 * g + 0.0722 * b)
    return 0.2


def solid_material(
    name: str,
    rgb255: Sequence[float],
    *,
    roughness: float = 0.5,
    metallic: float = 0.0,
    transmission: float = 0.0,
    ior: float | None = None,
    variation: float = 0.05,
) -> bpy.types.Material:
    """Principled material in the given sRGB colour with a slight value variation."""
    material = rr.mat_principled(name, (0, 0, 0), roughness=roughness, metallic=metallic)
    bsdf = _principled(material)
    colour = linear(rgb255)
    bsdf.inputs["Base Color"].default_value = colour
    material.diffuse_color = colour
    if transmission > 0 and "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    if ior is not None and "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = ior
    if variation > 0:
        tree = material.node_tree
        coord = tree.nodes.new("ShaderNodeTexCoord")
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 2.5
        noise.inputs["Detail"].default_value = 6.0
        tree.links.new(coord.outputs["UV"], noise.inputs["Vector"])
        value = tree.nodes.new("ShaderNodeMapRange")
        value.inputs["To Min"].default_value = 1.0 - variation
        value.inputs["To Max"].default_value = 1.0 + variation
        tree.links.new(noise.outputs["Fac"], value.inputs["Value"])
        hsv = tree.nodes.new("ShaderNodeHueSaturation")
        hsv.inputs["Color"].default_value = colour
        tree.links.new(value.outputs["Result"], hsv.inputs["Value"])
        tree.links.new(hsv.outputs["Color"], bsdf.inputs["Base Color"])
    return material


def exact_material(name: str, rgb255: Sequence[float]) -> bpy.types.Material:
    """Emission-dominant material that displays the exact sRGB colour under Standard view.

    Emission of a linear colour at strength 1 displays as that sRGB value; a small principled
    lobe keeps shading cues. Used for ``colour_rule: keep_exact`` only.
    """
    material = rr.mat_principled(name, (0, 0, 0), roughness=0.5)
    tree = material.node_tree
    bsdf = _principled(material)
    colour = linear(rgb255)
    bsdf.inputs["Base Color"].default_value = colour
    material.diffuse_color = colour
    emission = tree.nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = colour
    emission.inputs["Strength"].default_value = 1.0
    mix = tree.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = 1.0 - KEEP_EXACT_EMISSION
    tree.links.new(emission.outputs["Emission"], mix.inputs[1])
    tree.links.new(bsdf.outputs["BSDF"], mix.inputs[2])
    tree.links.new(mix.outputs["Shader"], _output(material).inputs["Surface"])
    material["keep_exact"] = True
    return material


def pbr_material(
    ctx: BuildContext,
    name: str,
    set_name: str | None,
    *,
    hue_rgb: Sequence[float] | None = None,
    tile_world: float | None = None,
    tint_linear: Sequence[float] | None = None,
) -> bpy.types.Material | None:
    """Scanned PBR set via ``rr.mat_pbr`` at life size.

    Meshes carry UVs in world units (``make_mesh`` with ``uv_tile = 1``), so a mapping scale of
    ``1 / tile_world`` repeats the scan once per ``tile_world`` world units.

    Two tint paths. ``tint_linear`` is the compiler's per-channel linear multiplier over the
    colour map (interface doc section 4, "Engine contract for bindings") and is applied exactly
    as ``mat_pbr(tint=255 * t)``. ``hue_rgb`` is the engine's own fallback for plans without a
    compiled tint: the scan's colour becomes ``luminance(scan) / mean_luminance x hue``, so the
    grain and value structure survive while the hue becomes the abstract layer's.
    """
    if not set_name or ctx.pbr_root is None:
        return None
    folder = Path(ctx.pbr_root) / set_name
    tile = tile_world or pbr_tile(ctx, set_name)
    tint = [255.0 * float(t) for t in tint_linear] if tint_linear is not None else None
    material = rr.mat_pbr(name, folder, scale=1.0 / max(tile, 1e-3), tint=tint)
    if material is None:
        return None
    material["tile_world"] = float(tile)
    bsdf = _principled(material)
    if set_name.lower().startswith(("metal", "corrugatedsteel")):
        bsdf.inputs["Metallic"].default_value = 1.0
    if tint is None and hue_rgb is not None and bsdf.inputs["Base Color"].is_linked:
        tree = material.node_tree
        source = bsdf.inputs["Base Color"].links[0].from_socket
        bw = tree.nodes.new("ShaderNodeRGBToBW")
        tree.links.new(source, bw.inputs["Color"])
        scale = tree.nodes.new("ShaderNodeMapRange")
        mean = pbr_mean_luminance(ctx, set_name)
        scale.inputs["From Min"].default_value = 0.0
        scale.inputs["From Max"].default_value = mean
        scale.inputs["To Min"].default_value = 0.0
        scale.inputs["To Max"].default_value = 1.0
        clamp = tree.nodes.new("ShaderNodeClamp")
        clamp.inputs["Min"].default_value = 0.55
        clamp.inputs["Max"].default_value = 1.45
        tree.links.new(bw.outputs["Val"], scale.inputs["Value"])
        tree.links.new(scale.outputs["Result"], clamp.inputs["Value"])
        tint = tree.nodes.new("ShaderNodeMixRGB")
        tint.blend_type = "MULTIPLY"
        tint.inputs["Fac"].default_value = 1.0
        tint.inputs["Color1"].default_value = linear(hue_rgb)
        tree.links.new(clamp.outputs["Result"], tint.inputs["Color2"])
        tree.links.new(tint.outputs["Color"], bsdf.inputs["Base Color"])
        material.diffuse_color = linear(hue_rgb)
    return material


def surface_for(
    ctx: BuildContext,
    spec: BuildSpec,
    name: str,
    *,
    roughness: float = 0.5,
    metallic: float = 0.0,
) -> bpy.types.Material:
    """The binding's main surface material, honouring its colour rule."""
    if spec.colour_rule == "keep_exact":
        return exact_material(name, spec.base_rgb)
    if spec.plan_tint:
        # A compiled plan resolved the tint against the scan's statistics; apply it verbatim.
        material = pbr_material(
            ctx, name, spec.pbr, tile_world=spec.tile_world, tint_linear=spec.tint_linear
        )
    else:
        hue = spec.base_rgb if spec.colour_rule == "keep_hue" else None
        material = pbr_material(ctx, name, spec.pbr, hue_rgb=hue, tile_world=spec.tile_world)
    if material is None:
        material = solid_material(
            name,
            spec.base_rgb,
            roughness=spec.roughness if spec.roughness is not None else roughness,
            metallic=metallic,
        )
    albedo = (
        max(spec.tint_linear) * pbr_mean_luminance(ctx, spec.pbr)
        if spec.plan_tint and spec.tint_linear is not None and spec.pbr
        else max(eg.srgb_to_linear(spec.base_rgb))
    )
    if albedo < DARK_ALBEDO:
        add_dark_sheen(material)
    return material


def add_dark_sheen(material: bpy.types.Material) -> bool:
    """Give a near-black body a thin clear coat so its form reads under soft light.

    A black rubber disc under an overcast dome is a black hole in the frame: no diffuse
    shading, and a rough scan has no specular to show a fillet or a rim either. A weak glossy
    coat catches the environment on bevels and rims -- what makes a black puck read as a
    puck -- while adding only a few percent reflectance to the flat top the colour gates
    measure. Never used for ``keep_exact``.

    Returns:
        Whether a coat was added.
    """
    bsdf = next((n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None or "Coat Weight" not in bsdf.inputs or material.get("keep_exact"):
        return False
    bsdf.inputs["Coat Weight"].default_value = DARK_SHEEN_COAT
    bsdf.inputs["Coat Roughness"].default_value = 0.28
    material["dark_sheen"] = DARK_SHEEN_COAT
    return True


def decal_material(
    name: str,
    image: bpy.types.Image,
    rgb255: Sequence[float],
    *,
    exact: bool = False,
    roughness: float = 0.55,
    specular: float | None = None,
    emission: float = 0.0,
    halo_rgb: Sequence[float] | None = None,
) -> bpy.types.Material:
    """Image-masked paint: opaque colour where the mask is set, fully transparent elsewhere.

    The mask is sampled with Closest interpolation so its pixel edges survive unchanged, and
    the transparency is binary so the object-index pass (alpha threshold 0.5) reproduces it.
    A lit mark (``emission`` > 0) adds an emission of its own colour to the paint. With
    ``halo_rgb`` the mask image carries two levels -- 1.0 ink, HALO_LEVEL halo ring -- and the
    ring is a matte paint in the halo colour.
    """
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    tree = material.node_tree
    bsdf = _principled(material)
    colour = linear(rgb255)
    bsdf.inputs["Base Color"].default_value = colour
    bsdf.inputs["Roughness"].default_value = roughness
    if specular is not None and "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    material.diffuse_color = colour
    coord = tree.nodes.new("ShaderNodeTexCoord")
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.interpolation = "Closest"
    tex.extension = "CLIP"
    tree.links.new(coord.outputs["UV"], tex.inputs["Vector"])
    shader = bsdf.outputs["BSDF"]
    if exact:
        emission = tree.nodes.new("ShaderNodeEmission")
        emission.inputs["Color"].default_value = colour
        mix_e = tree.nodes.new("ShaderNodeMixShader")
        mix_e.inputs["Fac"].default_value = 1.0 - KEEP_EXACT_EMISSION
        tree.links.new(emission.outputs["Emission"], mix_e.inputs[1])
        tree.links.new(bsdf.outputs["BSDF"], mix_e.inputs[2])
        shader = mix_e.outputs["Shader"]
        material["keep_exact"] = True
    else:
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 40.0
        rough = tree.nodes.new("ShaderNodeMapRange")
        rough.inputs["To Min"].default_value = max(0.0, roughness - 0.12)
        rough.inputs["To Max"].default_value = min(1.0, roughness + 0.12)
        tree.links.new(noise.outputs["Fac"], rough.inputs["Value"])
        tree.links.new(rough.outputs["Result"], bsdf.inputs["Roughness"])
    if emission > 0.0:
        glow = tree.nodes.new("ShaderNodeEmission")
        glow.name = "mark_glow"
        glow.inputs["Color"].default_value = colour
        glow.inputs["Strength"].default_value = float(emission)
        add = tree.nodes.new("ShaderNodeAddShader")
        tree.links.new(shader, add.inputs[0])
        tree.links.new(glow.outputs["Emission"], add.inputs[1])
        shader = add.outputs["Shader"]
        material["emission"] = float(emission)
    transparent = tree.nodes.new("ShaderNodeBsdfTransparent")
    mix = tree.nodes.new("ShaderNodeMixShader")
    if halo_rgb is not None:
        ink = tree.nodes.new("ShaderNodeMath")
        ink.operation = "GREATER_THAN"
        ink.inputs[1].default_value = 0.5 * (1.0 + HALO_LEVEL)
        covered = tree.nodes.new("ShaderNodeMath")
        covered.operation = "GREATER_THAN"
        covered.inputs[1].default_value = 0.5 * HALO_LEVEL
        tree.links.new(tex.outputs["Color"], ink.inputs[0])
        tree.links.new(tex.outputs["Color"], covered.inputs[0])
        halo = tree.nodes.new("ShaderNodeBsdfPrincipled")
        halo.inputs["Base Color"].default_value = linear(halo_rgb)
        halo.inputs["Roughness"].default_value = 0.7
        if "Specular IOR Level" in halo.inputs:
            halo.inputs["Specular IOR Level"].default_value = 0.2
        ink_or_halo = tree.nodes.new("ShaderNodeMixShader")
        tree.links.new(ink.outputs["Value"], ink_or_halo.inputs["Fac"])
        tree.links.new(halo.outputs["BSDF"], ink_or_halo.inputs[1])
        tree.links.new(shader, ink_or_halo.inputs[2])
        shader = ink_or_halo.outputs["Shader"]
        tree.links.new(covered.outputs["Value"], mix.inputs["Fac"])
        material["halo_rgb"] = [int(c) for c in halo_rgb]
    else:
        tree.links.new(tex.outputs["Color"], mix.inputs["Fac"])
    tree.links.new(transparent.outputs["BSDF"], mix.inputs[1])
    tree.links.new(shader, mix.inputs[2])
    tree.links.new(mix.outputs["Shader"], _output(material).inputs["Surface"])
    return material


def mask_image(name: str, mask: np.ndarray) -> bpy.types.Image:
    """A Non-Color image holding a binary mask (row 0 of the mask at the image top)."""
    h, w = mask.shape
    image = bpy.data.images.new(name, width=w, height=h, alpha=False, float_buffer=False)
    image.colorspace_settings.name = "Non-Color"
    write_mask_image(image, mask)
    return image


def write_mask_image(image: bpy.types.Image, mask: np.ndarray) -> None:
    """Fill an image of the mask's size with the mask."""
    h, w = mask.shape
    flipped = np.asarray(mask, dtype=np.float32)[::-1]
    rgba = np.empty((h, w, 4), dtype=np.float32)
    rgba[..., 0] = flipped
    rgba[..., 1] = flipped
    rgba[..., 2] = flipped
    rgba[..., 3] = 1.0
    image.pixels.foreach_set(rgba.ravel())
    image.update()


# --------------------------------------------------------------------------------------------
# Archetypes
# --------------------------------------------------------------------------------------------


class Archetype:
    """Base archetype: an exact footprint extrusion."""

    name = "extruded_slab"
    centred = False
    decal = False
    on_surface = False
    transmissive = False
    uses_image = False

    def accepts(self, fp: Footprint) -> str | None:
        """Return a reason when this footprint cannot be built faithfully, else None."""
        if not fp.rings:
            return "no polygon rings"
        return None

    def depth(self, fp: Footprint, spec: BuildSpec) -> float:
        """Extent along ``n``."""
        if spec.height_world and spec.height_world > 0:
            return float(spec.height_world)
        return float(np.clip(0.15 * fp.radius, 2.0 * fp.k, 0.4))

    def centroid_height(self, depth: float) -> float:
        """Height of the visual centroid above the base."""
        return depth / 2.0

    def materials(self, ctx: BuildContext, spec: BuildSpec) -> list[bpy.types.Material]:
        """Material slots for the primary mesh."""
        return [surface_for(ctx, spec, f"{spec.layer}_{self.name}")]

    def mesh(
        self,
        ctx: BuildContext,
        fp: Footprint,
        spec: BuildSpec,
        depth: float,
        n0: float,
        taper: np.ndarray | None,
        name: str,
    ) -> bpy.types.Mesh:
        """Primary mesh for one footprint."""
        verts, faces = extrude_footprint(fp, n0, n0 + depth, taper)
        return make_mesh(name, verts, faces, uv_origin=fp.shift)

    def configure(
        self, ctx: BuildContext, obj: bpy.types.Object, fp: Footprint, depth: float
    ) -> None:
        """One-time object setup (modifiers)."""
        add_bevel(obj, min(0.25 * depth, 1.0 * fp.k))

    def parts(
        self,
        ctx: BuildContext,
        fp: Footprint,
        spec: BuildSpec,
        depth: float,
        n0: float,
        taper: np.ndarray | None,
        relative: bool,
    ) -> list[Part]:
        """Supporting objects built once (containers, cards, lights, clusters)."""
        return []


class ExtrudedSlab(Archetype):
    """Exact polygon, extruded -- the generic safe fallback."""

    name = "extruded_slab"


class Tile(Archetype):
    """Any polygon as a thin bevelled slab."""

    name = "tile"

    def depth(self, fp: Footprint, spec: BuildSpec) -> float:
        if spec.height_world and spec.height_world > 0:
            return float(spec.height_world)
        return float(np.clip(0.06 * fp.radius, 1.5 * fp.k, 0.05))

    def configure(
        self, ctx: BuildContext, obj: bpy.types.Object, fp: Footprint, depth: float
    ) -> None:
        add_bevel(obj, min(0.35 * depth, 1.0 * fp.k), segments=3)


class Prism(Archetype):
    """Triangle/polygon as a wedge whose top rises along the footprint's long axis."""

    name = "prism"

    def depth(self, fp: Footprint, spec: BuildSpec) -> float:
        if spec.height_world and spec.height_world > 0:
            return float(spec.height_world)
        return float(np.clip(0.5 * fp.radius, 2.0 * fp.k, 0.6))

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):  # noqa: D102
        pts = fp.outer_points()
        if len(pts) >= 2:
            start, end, _ = eg.pca_line(pts)
            axis = end - start
            span = float(np.dot(axis, axis)) or 1.0

            def top(ring_pts: np.ndarray) -> np.ndarray:
                t = np.clip(((ring_pts - start) @ axis) / span, 0.0, 1.0)
                return n0 + depth * (0.3 + 0.7 * t)

            verts, faces = extrude_footprint(fp, n0, top, taper)
        else:
            verts, faces = extrude_footprint(fp, n0, n0 + depth, taper)
        return make_mesh(name, verts, faces, uv_origin=fp.shift)


class Block(Archetype):
    """Rect/square as a bevelled box (exact extrusion when the footprint is not a rectangle)."""

    name = "block"

    def _rect(self, fp: Footprint) -> tuple[np.ndarray, float] | None:
        pts = fp.outer_points()
        if len(pts) < 3:
            return None
        (cx, cy), (w, h), angle = eg.min_area_rect(pts)
        if w * h <= 0:
            return None
        fill = abs(fp.polygon_area()) / (w * h)
        if fill < RECT_FILL_MIN:
            return None
        c, s = math.cos(angle), math.sin(angle)
        ex, ey = np.array([c, s]) * w / 2, np.array([-s, c]) * h / 2
        centre = np.array([cx, cy])
        ring = np.array([centre - ex - ey, centre + ex - ey, centre + ex + ey, centre - ex + ey])
        return ring, min(w, h)

    def depth(self, fp: Footprint, spec: BuildSpec) -> float:
        if spec.height_world and spec.height_world > 0:
            return float(spec.height_world)
        rect = self._rect(fp)
        short = rect[1] if rect else 2 * fp.radius
        return float(np.clip(0.6 * short, 2.0 * fp.k, 1.0))

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):  # noqa: D102
        rect = self._rect(fp)
        if rect:
            verts, faces = extrude_rings([rect[0]], n0, n0 + depth, taper)
        else:
            verts, faces = extrude_footprint(fp, n0, n0 + depth, taper)
        return make_mesh(name, verts, faces, uv_origin=fp.shift)

    def configure(self, ctx, obj, fp, depth):  # noqa: D102
        rect = self._rect(fp)
        short = rect[1] if rect else 2 * fp.radius
        add_bevel(obj, min(0.08 * short, 0.3 * depth, 2.0 * fp.k), segments=3)


class _Disc(Archetype):
    """Shared logic for the disc-footprint parametric archetypes."""

    centred = True

    def accepts(self, fp: Footprint) -> str | None:
        if fp.area <= 0:
            return "empty footprint"
        circ = fp.circularity()
        if fp.rings and circ < CIRCULARITY_MIN:
            return f"circularity {circ:.2f} < {CIRCULARITY_MIN}"
        return None


class Ball(_Disc):
    """Disc as a sphere of the same radius."""

    name = "ball"

    def depth(self, fp: Footprint, spec: BuildSpec) -> float:
        return 2.0 * fp.radius

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):  # noqa: D102
        verts, faces = sphere_geometry(depth / 2.0)
        verts[:, 2] += n0
        return make_mesh(name, verts, faces, smooth=True)

    def materials(self, ctx, spec):  # noqa: D102
        return [surface_for(ctx, spec, f"{spec.layer}_ball", roughness=0.18)]

    def configure(self, ctx, obj, fp, depth):  # noqa: D102
        return None


class _Cylinder(_Disc):
    """A turned solid whose widest band is exactly the footprint radius.

    The fillets, rims, recesses and domes are modelled in the lathe profile
    (``eg.turned_profile``) rather than left to a bevel modifier, so every detail stays inside
    the footprint disc and survives at any render resolution.
    """

    depth_ratio = 0.4
    min_depth_px = 1.0
    profile = "puck"
    segments = 72

    def depth(self, fp: Footprint, spec: BuildSpec) -> float:
        if spec.height_world and spec.height_world > 0:
            return float(spec.height_world)
        return max(self.depth_ratio * fp.radius, self.min_depth_px * fp.k)

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):  # noqa: D102
        verts, faces = eg.lathe_geometry(
            eg.turned_profile(self.profile, fp.radius, depth), self.segments
        )
        verts[:, 2] += n0
        return make_mesh(name, verts, faces, smooth=True, sharp_angle_deg=35.0)

    def configure(self, ctx, obj, fp, depth):  # noqa: D102
        return None


class StonePuck(_Cylinder):
    """Disc as a low turned stone: filleted rim, flat top with a machined recess."""

    name = "stone_puck"
    depth_ratio = 0.45
    profile = "puck"


class CoinToken(_Cylinder):
    """Disc as a thin token: chamfered edge, raised rim, recessed face."""

    name = "coin_token"
    depth_ratio = 0.12
    profile = "coin"

    def materials(self, ctx, spec):  # noqa: D102
        return [surface_for(ctx, spec, f"{spec.layer}_coin", roughness=0.3)]


class Peg(_Cylinder):
    """Disc as a tall post with a chamfered foot and a domed head."""

    name = "peg"
    depth_ratio = 2.5
    profile = "peg"


class RingHoop(Archetype):
    """Ring as a torus (outer/inner radius from the footprint and its hole)."""

    name = "ring_hoop"
    centred = True

    def _radii(self, fp: Footprint) -> tuple[float, float]:
        outer = fp.radius
        hole = fp.hole_area()
        if hole <= 0 and fp.mask is not None and fp.rings:
            hole = max(0.0, fp.polygon_area() - fp.area)
        if hole > 0.05 * math.pi * outer**2:
            outer = math.sqrt((fp.area + hole) / math.pi)
            inner = math.sqrt(hole / math.pi)
        else:
            inner = outer * 0.64
        major = (outer + inner) / 2.0
        minor = max((outer - inner) / 2.0, 0.5 * fp.k)
        return major, minor

    def accepts(self, fp: Footprint) -> str | None:
        return None if fp.area > 0 else "empty footprint"

    def depth(self, fp: Footprint, spec: BuildSpec) -> float:
        return 2.0 * self._radii(fp)[1]

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):  # noqa: D102
        major, minor = self._radii(fp)
        verts, faces = torus_geometry(major, minor)
        verts[:, 2] += n0
        return make_mesh(name, verts, faces, smooth=True)

    def configure(self, ctx, obj, fp, depth):  # noqa: D102
        return None


class RopeLine(Archetype):
    """Line/polyline/curve as a swept circle with ball joints."""

    name = "rope_line"

    def accepts(self, fp: Footprint) -> str | None:
        return None if len(fp.line_segments()) else "no centre line"

    def depth(self, fp: Footprint, spec: BuildSpec) -> float:
        return fp.stroke_width()

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):  # noqa: D102
        radius = depth / 2.0
        verts, faces = tube_geometry(fp.line_segments(), radius, n0 + radius)
        if taper is not None and len(verts):
            verts = eg.ray_compensate(verts, taper)
        return make_mesh(name, verts, faces, smooth=True, uv_origin=fp.shift)

    def materials(self, ctx, spec):  # noqa: D102
        return [surface_for(ctx, spec, f"{spec.layer}_rope", roughness=0.85)]

    def configure(self, ctx, obj, fp, depth):  # noqa: D102
        return None


class RodRail(Archetype):
    """Line/polyline as a swept square (one bevelled bar per segment)."""

    name = "rod_rail"

    def accepts(self, fp: Footprint) -> str | None:
        return None if len(fp.line_segments()) else "no centre line"

    def depth(self, fp: Footprint, spec: BuildSpec) -> float:
        if spec.height_world and spec.height_world > 0:
            return float(spec.height_world)
        return fp.stroke_width()

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):  # noqa: D102
        rings = segment_rectangles(fp.line_segments(), fp.stroke_width())
        parts = [extrude_rings([ring], n0, n0 + depth, taper) for ring in rings]
        verts, faces, _ = concat_geometry(parts)
        return make_mesh(name, verts, faces, uv_origin=fp.shift)

    def materials(self, ctx, spec):  # noqa: D102
        return [surface_for(ctx, spec, f"{spec.layer}_rail", roughness=0.4)]

    def configure(self, ctx, obj, fp, depth):  # noqa: D102
        add_bevel(obj, min(0.2 * fp.stroke_width(), 0.2 * depth, 1.0 * fp.k))


class WallStrip(Archetype):
    """Line/grid/structure mask as an extruded wall (exact footprint, rays-aligned walls)."""

    name = "wall_strip"

    def accepts(self, fp: Footprint) -> str | None:
        return None if fp.rings or len(fp.segments) else "no polygon or segments"

    def depth(self, fp: Footprint, spec: BuildSpec) -> float:
        if spec.height_world and spec.height_world > 0:
            return float(spec.height_world)
        return float(max(0.25, 2.0 * fp.k))

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):  # noqa: D102
        if fp.rings:
            verts, faces = extrude_footprint(fp, n0, n0 + depth, taper)
        else:
            rings = segment_rectangles(fp.segments, fp.stroke_width())
            verts, faces, _ = concat_geometry(
                [extrude_rings([r], n0, n0 + depth, taper) for r in rings]
            )
        return make_mesh(name, verts, faces, uv_origin=fp.shift)


class Foliage(WallStrip):
    """Structure mask as a hedge: exact body plus leaf clusters kept inside the footprint."""

    name = "foliage"

    def depth(self, fp: Footprint, spec: BuildSpec) -> float:
        if spec.height_world and spec.height_world > 0:
            return float(spec.height_world)
        return float(max(0.35, 2.0 * fp.k))

    def materials(self, ctx, spec):  # noqa: D102
        # Named "hedge_foliage" so rr.apply_foliage_translucency recognises it.
        if spec.colour_rule == "keep_exact":
            return [exact_material(f"{spec.layer}_hedge_foliage", spec.base_rgb)]
        hue = spec.base_rgb if spec.colour_rule == "keep_hue" else FOLIAGE_RGB
        material = pbr_material(
            ctx, f"{spec.layer}_hedge_foliage", spec.pbr or "Grass004", hue_rgb=hue
        )
        return [
            material
            or solid_material(f"{spec.layer}_hedge_foliage", hue, roughness=0.8, variation=0.15)
        ]

    def configure(self, ctx, obj, fp, depth):  # noqa: D102
        return None

    def parts(self, ctx, fp, spec, depth, n0, taper, relative):  # noqa: D102
        if relative or fp.mask is None or fp.is_union:
            return []
        thickness_px = fp.stroke_width() / fp.k if len(fp.segments) or fp.thickness else 8.0
        r_px = int(min(10, max(0, math.floor((thickness_px - 1) / 2))))
        if r_px < 2:
            ctx.note(spec.layer, f"foliage: stroke {thickness_px:.1f}px too thin for leaf clusters")
            return []
        core = eg.erode(fp.mask, r_px)
        ys, xs = np.nonzero(core)
        if len(xs) == 0:
            return []
        count = int(min(600, max(1, len(xs) // max(1, 2 * r_px * r_px))))
        pick = ctx.rng.choice(len(xs), size=min(count, len(xs)), replace=False)
        material = self.materials(ctx, spec)[0]
        template_mesh = bpy.data.meshes.new(f"{spec.layer}_leaf_cluster")
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        jitter = np.random.default_rng(int(ctx.rng.integers(1 << 30)))
        for vert in bm.verts:
            vert.co *= 1.0 + float(jitter.uniform(-0.18, 0.12))
        bm.to_mesh(template_mesh)
        bm.free()
        template_mesh.materials.append(material)
        if hasattr(template_mesh, "shade_smooth"):
            template_mesh.shade_smooth()
        radius = r_px * fp.k * 0.95
        a, b = fp.mapping.uv_to_plane(xs[pick], ys[pick])
        parts: list[Part] = []
        for i in range(len(pick)):
            n_c = n0 + depth - 0.25 * radius
            loc = eg.ray_compensate([[a[i], b[i], n_c]], ctx.camera_centre)[0]
            obj = new_object(ctx, f"{spec.layer}_leaf_{i:03d}", template_mesh)
            obj.location = (float(loc[0]), float(loc[1]), float(loc[2]))
            obj.rotation_euler = tuple(float(v) for v in ctx.rng.uniform(0, math.tau, 3))
            s = radius * float(ctx.rng.uniform(0.75, 1.0))
            obj.scale = (s, s, s * 0.8)
            parts.append(Part(obj, "primary"))
        ctx.note(
            spec.layer, f"foliage: {len(parts)} leaf clusters at r={r_px}px inside the footprint"
        )
        return parts


class Groove(Archetype):
    """Line/structure mask as a recessed channel: dark floor between raised ground-coloured lips."""

    name = "groove"
    uses_image = True
    on_surface = True

    def accepts(self, fp: Footprint) -> str | None:
        return None if fp.mask is not None and fp.mask.any() else "no mask"

    def depth(self, fp: Footprint, spec: BuildSpec) -> float:
        if spec.height_world and spec.height_world > 0:
            return float(spec.height_world)
        return float(max(0.03, 1.0 * fp.k))

    def materials(self, ctx, spec):  # noqa: D102
        image = ensure_layer_image(spec.layer)
        rgb = (
            [int(c * 0.7) for c in spec.base_rgb]
            if spec.colour_rule != "keep_exact"
            else spec.base_rgb
        )
        return [
            decal_material(
                f"{spec.layer}_groove_floor",
                image,
                rgb,
                exact=spec.colour_rule == "keep_exact",
                roughness=0.8,
            )
        ]

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):  # noqa: D102
        return decal_quad_mesh(ctx, bold_line(fp), spec, n0 + DECAL_DEPTH, taper, name)

    def configure(self, ctx, obj, fp, depth):  # noqa: D102
        obj.visible_shadow = False

    def parts(self, ctx, fp, spec, depth, n0, taper, relative):  # noqa: D102
        fp = bold_line(fp)
        if fp.mask is None:
            return []
        stroke_px = fp.thickness / fp.k if fp.thickness > 0 else 2.0
        lip_px = int(max(1, min(6, round(0.8 * stroke_px))))
        others = eg.dilate(ctx.others_mask(spec.layer), 1)
        lips = eg.dilate(fp.mask, lip_px) & ~fp.mask & ~others
        boxes = eg.mask_to_boxes(lips)
        if not boxes:
            return []
        rings = box_rings_from_pixels(fp.mapping, boxes)
        if relative:
            rings = [r - np.array(fp.shift) for r in rings]
        verts, faces, _ = concat_geometry(
            [extrude_rings([r], n0, n0 + depth, None if relative else taper) for r in rings]
        )
        mesh = make_mesh(f"{spec.layer}_groove_lips", verts, faces, uv_origin=fp.shift)
        material = ctx.ground_material or solid_material(f"{spec.layer}_lip", (150, 146, 140))
        mesh.materials.append(material)
        obj = new_object(ctx, f"{spec.layer}_groove_lips", mesh)
        return [Part(obj, "support")]


_LAYER_IMAGES: dict[str, bpy.types.Image] = {}
_RETIRED_IMAGES: list[bpy.types.Image] = []


def set_layer_mask(layer: str, mask: np.ndarray) -> bpy.types.Image:
    """Give a layer a NEW image datablock holding ``mask`` and repoint its texture nodes.

    Rewriting a generated image's pixels in place is not seen by Cycles after the first render
    (measured: a rising decal stayed at its frame-0 mask on every later frame), so a changed
    mask always gets a fresh datablock and the old one is freed.
    """
    old = ensure_layer_image(layer)
    h, w = mask.shape
    image = bpy.data.images.new(f"mask_{layer}", width=w, height=h, alpha=False, float_buffer=False)
    image.colorspace_settings.name = "Non-Color"
    write_mask_image(image, mask)
    for material in bpy.data.materials:
        if material.node_tree is None:
            continue
        for node in material.node_tree.nodes:
            if node.type == "TEX_IMAGE" and node.image == old:
                node.image = image
    _LAYER_IMAGES[layer] = image
    if old.users == 0:
        # Never free a mask mid-render. With persistent data Cycles keys its image cache by
        # datablock pointer, and Blender hands a freed pointer to the next new image, so a
        # later layer-frame sampled another layer's mask (pilot G-3: decals 100-320 px off on
        # isolated frames; reproduced 13/60 wrong layer-frames, 0/60 with retirement). The old
        # image shrinks to 1x1 and stays alive until reset_layer_images().
        old.scale(1, 1)
        _RETIRED_IMAGES.append(old)
    return image


def ensure_layer_image(layer: str) -> bpy.types.Image:
    """One mask image per layer, created as a placeholder and filled by set_layer_mask."""
    image = _LAYER_IMAGES.get(layer)
    if image is None or image.name not in bpy.data.images:
        image = bpy.data.images.new(f"mask_{layer}", width=4, height=4, alpha=False)
        image.colorspace_settings.name = "Non-Color"
        _LAYER_IMAGES[layer] = image
    return image


def reset_layer_images() -> None:
    """Forget cached mask images (new scene); retired masks are dropped with the scene."""
    _LAYER_IMAGES.clear()
    _RETIRED_IMAGES.clear()


def decal_quad_mesh(
    ctx: BuildContext,
    fp: Footprint,
    spec: BuildSpec,
    n: float,
    taper: np.ndarray | None,
    name: str,
    crop: tuple[int, int, int, int] | None = None,
) -> bpy.types.Mesh:
    """Quad over the mask's pixel crop at height ``n``; writes the crop into the layer image."""
    if fp.mask is None:
        raise ValueError(f"{spec.layer}: decal needs a mask")
    box = crop or fp.crop()
    if box is None:
        return make_mesh(name, np.zeros((0, 3)), [])
    halo = spec.halo()
    if halo is not None:
        # The halo ring lies outside the ink: the quad grows with it.
        box = eg.grow_box(box, halo[1], fp.mask.shape)
    x0, y0, x1, y1 = box
    crop_mask = fp.mask[y0 : y1 + 1, x0 : x1 + 1]
    if halo is not None:
        # The halo lies only on free ground: never over another layer's pixels (it would take
        # them from that layer in the object-index pass and hide its edge).
        levels = eg.halo_levels(crop_mask, halo[1], HALO_LEVEL)
        others = ctx.others_mask(spec.layer)[y0 : y1 + 1, x0 : x1 + 1]
        levels[(levels < 1.0) & others] = 0.0
        set_layer_mask(spec.layer, levels)
    else:
        set_layer_mask(spec.layer, crop_mask)
    a0, b0 = fp.mapping.edge_to_plane(x0, y0)
    a1, b1 = fp.mapping.edge_to_plane(x1 + 1, y1 + 1)
    sa, sb = fp.shift
    verts = np.array(
        [
            [a0 - sa, b1 - sb, n],
            [a1 - sa, b1 - sb, n],
            [a1 - sa, b0 - sb, n],
            [a0 - sa, b0 - sb, n],
        ],
        dtype=np.float64,
    )
    if taper is not None:
        verts = eg.ray_compensate(verts, taper)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts.tolist(), [], [[0, 1, 2, 3]])
    mesh.update()
    uv = mesh.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", np.array([0, 0, 1, 0, 1, 1, 0, 1], dtype=np.float32))
    return mesh


def bold_thin(fp: Footprint, max_px: float) -> Footprint:
    """A thin stroke's mask grown by one pixel (4-neighbour) so it keeps its weight on screen.

    Only strokes of at most ``max_px`` state pixels; the centroid is unchanged by the symmetric
    growth, and a fixed crop grows with the mask so the new edge is not clipped.
    """
    if fp.mask is None or fp.k <= 0 or fp.thickness <= 0:
        return fp
    if fp.thickness / fp.k > max_px:
        return fp
    crop = eg.grow_box(fp.crop_box, 1, fp.mask.shape)
    return replace(fp, mask=eg.bold_mask(fp.mask), crop_box=crop)


def bold_print(fp: Footprint) -> Footprint:
    """Printed glyphs of at most PRINT_BOLD_MAX_PX strokes, one pixel bolder."""
    return bold_thin(fp, PRINT_BOLD_MAX_PX)


def bold_line(fp: Footprint) -> Footprint:
    """Line-class masks of at most LINE_BOLD_MAX_PX strokes, one pixel wider on each side."""
    if fp.shape_class not in LINE_SHAPE_CLASSES:
        return fp
    return bold_thin(fp, LINE_BOLD_MAX_PX)


class DecalPaint(Archetype):
    """Exact mask as a painted layer lying on whatever is beneath it."""

    name = "decal_paint"
    decal = True
    on_surface = True
    uses_image = True

    def accepts(self, fp: Footprint) -> str | None:
        return None if fp.mask is not None and fp.mask.any() else "no mask"

    def depth(self, fp: Footprint, spec: BuildSpec) -> float:
        return DECAL_DEPTH

    def materials(self, ctx, spec):  # noqa: D102
        image = ensure_layer_image(spec.layer)
        halo = spec.halo()
        return [
            decal_material(
                f"{spec.layer}_paint",
                image,
                spec.base_rgb,
                exact=spec.colour_rule == "keep_exact",
                emission=spec.emission(),
                halo_rgb=halo[0] if halo else None,
            )
        ]

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):  # noqa: D102
        return decal_quad_mesh(ctx, bold_line(fp), spec, n0 + depth, taper, name)

    def configure(self, ctx, obj, fp, depth):  # noqa: D102
        obj.visible_shadow = False


class DecalPrint(DecalPaint):
    """Exact mask printed on a card, which is kept only where it cannot cover another layer."""

    name = "decal_print"

    def depth(self, fp: Footprint, spec: BuildSpec) -> float:
        return CARD_THICKNESS + DECAL_DEPTH

    def materials(self, ctx, spec):  # noqa: D102
        image = ensure_layer_image(spec.layer)
        return [
            decal_material(
                f"{spec.layer}_ink",
                image,
                spec.base_rgb,
                exact=spec.colour_rule == "keep_exact",
                roughness=PRINT_INK_ROUGHNESS,
                specular=PRINT_INK_SPECULAR,
                emission=spec.emission(),
                halo_rgb=spec.halo()[0] if spec.halo() else None,
            )
        ]

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):  # noqa: D102
        return decal_quad_mesh(ctx, bold_print(fp), spec, n0 + depth, taper, name)

    def parts(self, ctx, fp, spec, depth, n0, taper, relative):  # noqa: D102
        box = fp.crop()
        if box is None:
            return []
        x0, y0, x1, y1 = box
        h, w = fp.mask.shape
        others = ctx.others_mask(spec.layer)
        margin = int(np.clip(round(0.2 * min(x1 - x0 + 1, y1 - y0 + 1)), 2, 12))
        while margin > 0:
            cx0, cy0 = max(0, x0 - margin), max(0, y0 - margin)
            cx1, cy1 = min(w - 1, x1 + margin), min(h - 1, y1 + margin)
            if not others[cy0 : cy1 + 1, cx0 : cx1 + 1].any():
                break
            margin -= 1
        if margin <= 0:
            ctx.note(
                spec.layer, "decal_print: card would cover another layer; printed without card"
            )
            return []
        rings = box_rings_from_pixels(fp.mapping, [(cx0, cy0, cx1, cy1)])
        if relative:
            rings = [r - np.array(fp.shift) for r in rings]
        verts, faces = extrude_rings(rings, n0, n0 + CARD_THICKNESS, None if relative else taper)
        mesh = make_mesh(f"{spec.layer}_card", verts, faces, uv_origin=fp.shift)
        material = pbr_material(ctx, f"{spec.layer}_card", spec.pbr) if spec.pbr else None
        mesh.materials.append(
            material
            or solid_material(f"{spec.layer}_card", PAPER_RGB, roughness=0.8, variation=0.03)
        )
        obj = new_object(ctx, f"{spec.layer}_card", mesh)
        ctx.note(spec.layer, f"decal_print: card margin {margin}px")
        return [Part(obj, "support")]


class EmissiveLight(Archetype):
    """Disc/rect as a lamp: dark housing with an emissive lens inset, plus a small point light."""

    name = "emissive_light"

    def depth(self, fp: Footprint, spec: BuildSpec) -> float:
        if spec.height_world and spec.height_world > 0:
            return float(spec.height_world)
        return float(max(0.3 * fp.radius, 2.0 * fp.k))

    def materials(self, ctx, spec):  # noqa: D102
        housing = solid_material(f"{spec.layer}_housing", HOUSING_RGB, roughness=0.35, metallic=0.3)
        if spec.colour_rule == "keep_exact":
            lens = exact_material(f"{spec.layer}_lens", spec.base_rgb)
        else:
            lens = rr.mat_principled(f"{spec.layer}_lens", (0, 0, 0), roughness=0.08)
            bsdf = _principled(lens)
            colour = linear(spec.base_rgb)
            peak = max(colour[:3]) or 1.0
            bsdf.inputs["Base Color"].default_value = colour
            bsdf.inputs["Emission Color"].default_value = tuple(c / peak for c in colour[:3]) + (
                1.0,
            )
            bsdf.inputs["Emission Strength"].default_value = 3.0
            lens.diffuse_color = colour
        return [housing, lens]

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):  # noqa: D102
        housing = extrude_footprint(fp, n0, n0 + depth * 0.9, taper)
        inset = [
            eg.offset_ring(r, 0.12 * fp.radius if hole else -0.12 * fp.radius)
            for r, hole in zip(fp.rings, fp.holes)
        ]
        lens = extrude_rings(inset, n0 + depth * 0.9, n0 + depth, taper)
        verts, faces, owner = concat_geometry([housing, lens])
        return make_mesh(name, verts, faces, material_indices=owner, uv_origin=fp.shift)

    def parts(self, ctx, fp, spec, depth, n0, taper, relative):  # noqa: D102
        data = bpy.data.lights.new(f"{spec.layer}_glow", type="POINT")
        colour = linear(spec.base_rgb)
        peak = max(colour[:3]) or 1.0
        data.color = tuple(c / peak for c in colour[:3])
        data.energy = float(np.clip(40.0 * fp.radius**2, 0.5, 60.0))
        data.shadow_soft_size = max(0.5 * fp.radius, fp.k)
        obj = new_object(ctx, f"{spec.layer}_glow", data)
        ca, cb = (0.0, 0.0) if relative else fp.centre
        obj.location = (ca, cb, n0 + depth + 0.6 * fp.radius)
        obj.visible_camera = False
        return [Part(obj, "light")]


class LiquidFill(Archetype):
    """Region as a liquid volume, held by thin glass walls placed outside its union footprint."""

    name = "liquid_fill"
    transmissive = True

    def depth(self, fp: Footprint, spec: BuildSpec) -> float:
        if spec.height_world and spec.height_world > 0:
            return float(spec.height_world)
        return float(max(0.1, 2.0 * fp.k))

    def materials(self, ctx, spec):  # noqa: D102
        if spec.colour_rule == "keep_exact":
            return [exact_material(f"{spec.layer}_liquid", spec.base_rgb)]
        return [
            solid_material(
                f"{spec.layer}_liquid",
                spec.base_rgb,
                roughness=0.04,
                transmission=0.25,
                ior=1.333,
                variation=0.0,
            )
        ]

    def configure(self, ctx, obj, fp, depth):  # noqa: D102
        return None

    def parts(self, ctx, fp, spec, depth, n0, taper, relative):  # noqa: D102
        box = fp.crop()
        if box is None:
            return []
        x0, y0, x1, y1 = box
        h, w = fp.mask.shape
        wall_px = int(max(2, round(0.015 / fp.k)))
        others = ctx.others_mask(spec.layer)
        side = fp.mapping.view == "side"
        candidates = {
            "left": (x0 - wall_px, y0 - (0 if side else wall_px), x0 - 1, y1 + wall_px),
            "right": (x1 + 1, y0 - (0 if side else wall_px), x1 + wall_px, y1 + wall_px),
            "bottom": (x0 - wall_px, y1 + 1, x1 + wall_px, y1 + wall_px),
        }
        if not side:
            candidates["top"] = (x0 - wall_px, y0 - wall_px, x1 + wall_px, y0 - 1)
        kept = []
        for label, (bx0, by0, bx1, by1) in candidates.items():
            cx0, cy0, cx1, cy1 = max(0, bx0), max(0, by0), min(w - 1, bx1), min(h - 1, by1)
            if cx0 > cx1 or cy0 > cy1:
                continue
            if others[cy0 : cy1 + 1, cx0 : cx1 + 1].any():
                ctx.note(
                    spec.layer, f"liquid_fill: {label} wall dropped (would cover another layer)"
                )
                continue
            kept.append((cx0, cy0, cx1, cy1))
        if not kept:
            return []
        rings = box_rings_from_pixels(fp.mapping, kept)
        if relative:
            rings = [r - np.array(fp.shift) for r in rings]
        lo, hi = (n0 - 0.02, n0 + depth + 0.02) if side else (n0, n0 + depth * 1.3)
        use_taper = None if relative else taper
        geo = [extrude_rings([r], lo, hi, use_taper) for r in rings]
        if side and not others[y0 : y1 + 1, x0 : x1 + 1].any():
            back = box_rings_from_pixels(fp.mapping, [box])
            if relative:
                back = [r - np.array(fp.shift) for r in back]
            geo.append(extrude_rings(back, lo - 0.015, lo, use_taper))
        verts, faces, _ = concat_geometry(geo)
        mesh = make_mesh(f"{spec.layer}_container", verts, faces)
        mesh.materials.append(
            solid_material(
                f"{spec.layer}_glass",
                GLASS_RGB,
                roughness=0.04,
                transmission=1.0,
                ior=1.5,
                variation=0.0,
            )
        )
        obj = new_object(ctx, f"{spec.layer}_container", mesh)
        return [Part(obj, "support")]


class GlassBlock(Archetype):
    """Polygon as a transmissive slab."""

    name = "glass_block"
    transmissive = True

    def depth(self, fp: Footprint, spec: BuildSpec) -> float:
        if spec.height_world and spec.height_world > 0:
            return float(spec.height_world)
        return float(np.clip(0.3 * fp.radius, 2.0 * fp.k, 0.5))

    def materials(self, ctx, spec):  # noqa: D102
        if spec.colour_rule == "keep_exact":
            return [exact_material(f"{spec.layer}_glass", spec.base_rgb)]
        rgb = spec.base_rgb if spec.colour_rule == "keep_hue" else GLASS_RGB
        tint = [255 - 0.75 * (255 - c) for c in rgb]
        material = solid_material(
            f"{spec.layer}_glass", tint, roughness=0.02, transmission=1.0, ior=1.5, variation=0.0
        )
        return [material]

    def configure(self, ctx, obj, fp, depth):  # noqa: D102
        add_bevel(obj, min(0.15 * depth, 1.0 * fp.k), segments=2)


class Beam(Archetype):
    """Line as an emissive ray: a glowing core plus faint, pass-transparent glow sleeves."""

    name = "beam"

    def accepts(self, fp: Footprint) -> str | None:
        return None if len(fp.line_segments()) else "no centre line"

    def depth(self, fp: Footprint, spec: BuildSpec) -> float:
        return fp.stroke_width()

    def materials(self, ctx, spec):  # noqa: D102
        if spec.colour_rule == "keep_exact":
            return [exact_material(f"{spec.layer}_beam", spec.base_rgb)]
        return [rr.mat_beam(f"{spec.layer}_beam", spec.base_rgb, 6.0)]

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):  # noqa: D102
        radius = depth / 2.0
        verts, faces = tube_geometry(fp.line_segments(), radius, n0 + radius)
        if taper is not None and len(verts):
            verts = eg.ray_compensate(verts, taper)
        return make_mesh(name, verts, faces, smooth=True, uv_origin=fp.shift)

    def configure(self, ctx, obj, fp, depth):  # noqa: D102
        obj.visible_shadow = False

    def parts(self, ctx, fp, spec, depth, n0, taper, relative):  # noqa: D102
        radius = depth / 2.0
        parts = []
        for index, (scale, alpha, strength) in enumerate(((1.5, 0.2, 3.0), (2.2, 0.07, 1.5))):
            verts, faces = tube_geometry(
                fp.line_segments(), radius * scale, n0 + radius, joints=False
            )
            if not relative and taper is not None and len(verts):
                verts = eg.ray_compensate(verts, taper)
            mesh = make_mesh(f"{spec.layer}_glow_{index}", verts, faces, smooth=True)
            mesh.materials.append(
                rr.mat_principled(
                    f"{spec.layer}_glow_mat_{index}",
                    spec.base_rgb,
                    roughness=1.0,
                    alpha=alpha,
                    emission=spec.base_rgb,
                    emission_strength=strength,
                )
            )
            obj = new_object(ctx, f"{spec.layer}_glow_{index}", mesh)
            obj.visible_shadow = False
            parts.append(Part(obj, "support"))
        return parts


REGISTRY: dict[str, Archetype] = {
    cls.name: cls()
    for cls in (
        ExtrudedSlab,
        Ball,
        StonePuck,
        CoinToken,
        Peg,
        Block,
        Tile,
        Prism,
        RingHoop,
        RopeLine,
        RodRail,
        WallStrip,
        Groove,
        DecalPaint,
        DecalPrint,
        EmissiveLight,
        LiquidFill,
        GlassBlock,
        Beam,
        Foliage,
    )
}
assert set(REGISTRY) == set(ARCHETYPE_NAMES), sorted(set(REGISTRY) ^ set(ARCHETYPE_NAMES))


def resolve(name: str, fp: Footprint) -> tuple[Archetype, str | None]:
    """Pick the builder for a requested archetype, falling back to an exact extrusion.

    Args:
        name: Requested archetype (may be ``custom:...`` or unknown).
        fp: Reference footprint.

    Returns:
        ``(archetype, fallback_reason)``; the reason is None when the request was honoured.
    """
    archetype = REGISTRY.get(name)
    if archetype is None:
        reason = f"archetype {name!r} not buildable (custom or unknown)"
    else:
        reason = archetype.accepts(fp)
        if reason is None:
            return archetype, None
        reason = f"{name}: {reason}"
    for fallback in ("extruded_slab", "decal_paint"):
        candidate = REGISTRY[fallback]
        if candidate.accepts(fp) is None:
            return candidate, reason
    return REGISTRY["decal_paint"], reason


# real-v2 (SPEC D15): the procedural real objects register under ``proc:<key>`` beside the 20
# v1 names, which stay exactly as above -- ``ARCHETYPE_NAMES`` is still the v1 vocabulary the
# tests and the engine fixture check, and ``resolve`` falls back the same way. The import sits
# last so ``real_objects`` sees a complete module: it subclasses ``Archetype`` and
# ``DecalPaint`` at import time.
import real_objects as _real_objects  # noqa: E402

_real_objects.register(REGISTRY)
