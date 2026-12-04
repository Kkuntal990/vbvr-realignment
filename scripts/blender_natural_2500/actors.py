"""Explicit, multipart task actors for the natural-2500 Blender campaign.

The measured silhouette remains authoritative for inspection/shape tasks. Construction
is added in depth (backing, edge laminations, seams, stitches, grooves), rather than by
changing the answer-bearing outline. Free movers use independently built mechanisms.
No unknown actor is replaced by a generic slab.
"""

from __future__ import annotations

import inspect
import math
from dataclasses import replace

import archetypes as arch
import bpy
import engine_geometry as eg
import numpy as np
from real_objects_base import rect_of

CUTOUTS = {
    "ceramic_cutout": (0.11, 0.24, (158, 114, 78), "glaze"),
    "fabric_patch": (0.018, 0.92, (94, 83, 72), "weave"),
    "rubber_gasket": (0.065, 0.73, (34, 35, 36), "rubber"),
    "metal_blank": (0.035, 0.33, (108, 115, 123), "metal"),
    "leather_patch": (0.035, 0.61, (130, 81, 48), "leather"),
    "soap_cutout": (0.19, 0.37, (221, 216, 196), "soap"),
    "wax_cutout": (0.16, 0.42, (228, 211, 173), "wax"),
    "glass_piece": (0.045, 0.19, (131, 102, 67), "glass"),
    "circuit_plate": (0.035, 0.45, (176, 151, 82), "circuit"),
    "book": (0.19, 0.63, (230, 220, 193), "book"),
    "wafer": (0.27, 0.45, (202, 165, 102), "wafer"),
    "phone": (0.12, 0.30, (47, 49, 53), "phone"),
    "soap_bar": (0.26, 0.37, (225, 215, 195), "soap"),
    "timber_offcut": (0.28, 0.69, (149, 107, 62), "wood"),
    "foam_cutout": (0.14, 0.94, (93, 91, 88), "foam"),
    "iced_biscuit": (0.13, 0.41, (176, 119, 57), "cookie"),
}
VEHICLES = ("camera_dolly", "pool_cleaner", "workboat", "road_sweeper")
SCAN_MEANS = {}


def split_footprint_islands(fp):
    """Partition every exterior and its immediate holes without deleting any source pixel."""
    outers = [i for i, hole in enumerate(fp.holes) if not hole]
    if len(outers) <= 1:
        return [fp]
    groups = {i: [i] for i in outers}
    for i, hole in enumerate(fp.holes):
        if not hole:
            continue
        owners = [j for j in outers if eg.point_in_ring(fp.rings[i][:1], fp.rings[j])[0]]
        if not owners:
            raise ValueError(f"Source hole {i} has no containing exterior")
        owner = min(owners, key=lambda j: abs(eg.ring_signed_area(fp.rings[j])))
        groups[owner].append(i)
    pixels = None
    if fp.mask is not None:
        ys, xs = np.nonzero(fp.mask)
        a, b = fp.mapping.uv_to_plane(xs, ys)
        pixels = np.column_stack([a - fp.shift[0], b - fp.shift[1]])
        ownership = np.zeros(len(xs), np.uint16)
    children = []
    for outer in outers:
        indices = groups[outer]
        rings = [fp.rings[i].copy() for i in indices]
        flags = [False] + [True] * (len(indices) - 1)
        areas = [abs(eg.ring_signed_area(r)) for r in rings]
        signed = np.asarray(areas) * np.array([1] + [-1] * (len(indices) - 1))
        area = float(signed.sum())
        if area <= 0:
            raise ValueError("Source island has nonpositive area after subtracting holes")
        centre = sum(np.asarray(eg.ring_centroid(r)) * w for r, w in zip(rings, signed)) / area
        mask = None
        if pixels is not None:
            selected = eg.point_in_ring(pixels, rings[0])
            for ring in rings[1:]:
                selected &= ~eg.point_in_ring(pixels, ring)
            ownership += selected
            if not selected.any():
                raise ValueError("Source exterior contains no authoritative mask pixels")
            mask = np.zeros_like(fp.mask)
            mask[ys[selected], xs[selected]] = True
            area = int(selected.sum()) * fp.k**2
            centre = pixels[selected].mean(axis=0)
        children.append(
            replace(
                fp,
                rings=rings,
                hole_flags=flags,
                centre=tuple(float(v) for v in centre),
                area=area,
                mask=mask,
                segments=np.zeros((0, 4)),
                crop_box=None,
            )
        )
    if pixels is not None and not np.all(ownership == 1):
        raise ValueError(
            f"Island partition loses {int((ownership == 0).sum())} pixels and "
            f"duplicates {int((ownership > 1).sum())}; refusing geometry substitution"
        )
    return children


def source_circle_fit(fp):
    """Explicit circle fit in native source pixels; never relax the global circularity gate."""
    failure = {"accepted": False, "max_error_px": None, "rms_error_px": None}
    if fp.source != "mask_trace" or fp.mask is None or fp.shape_class not in {"disc", "circle"}:
        return {**failure, "reason": "requires an authoritative traced disc-class source mask"}
    if len(fp.rings) != 1 or any(fp.holes):
        return {**failure, "reason": "a solid circle cannot remove islands or fill source holes"}
    ring = np.asarray(fp.rings[0], float)
    closed = np.vstack([ring, ring[:1]])
    length = np.linalg.norm(np.diff(closed, axis=0), axis=1)
    distance = np.r_[0.0, np.cumsum(length)]
    if distance[-1] <= 0:
        return {**failure, "reason": "empty boundary"}
    arc = np.linspace(0, distance[-1], max(360, int(distance[-1] / fp.k * 4)), endpoint=False)
    points = np.column_stack([np.interp(arc, distance, closed[:, i]) for i in (0, 1)]) / fp.k
    origin = points.mean(axis=0)
    local = points - origin
    coeff, _, rank, _ = np.linalg.lstsq(
        np.column_stack([2 * local, np.ones(len(local))]), (local * local).sum(axis=1), rcond=None
    )
    if rank < 3:
        return {**failure, "reason": "degenerate circle fit"}
    centre = coeff[:2] + origin
    radius = math.sqrt(max(0, coeff[2] + float(coeff[:2] @ coeff[:2])))
    # Include every polygon vertex and each edge's closest point to the centre.
    # These are the radial extrema, so max_error is a boundary bound rather than
    # an optimistic sampled percentile.
    boundary = ring / fp.k
    edge = np.roll(boundary, -1, axis=0) - boundary
    t = np.clip(
        np.sum((centre - boundary) * edge, axis=1) / np.maximum((edge * edge).sum(axis=1), 1e-12),
        0,
        1,
    )
    extremes = np.vstack([points, boundary, boundary + edge * t[:, None]])
    residual = np.abs(np.linalg.norm(extremes - centre, axis=1) - radius)
    maximum = float(residual.max())
    accepted = maximum <= 1.25 and radius >= 2.0
    return {
        "accepted": accepted,
        "max_error_px": maximum,
        "rms_error_px": float(np.sqrt(np.mean(residual**2))),
        "centre": (centre * fp.k).tolist(),
        "radius": radius * fp.k,
        "radius_px": radius,
        "source_pixels": int(fp.mask.sum()),
        "reason": None if accepted else "circle residual exceeds 1.25px or radius is below 2px",
    }


def material(name, rgb, roughness=0.5, metal=0.0, pattern=None, pbr_root=None):
    """Colour-correct materials with construction-scale normal detail."""
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bs = nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (*eg.srgb_to_linear(rgb), 1)
    bs.inputs["Roughness"].default_value = roughness
    bs.inputs["Metallic"].default_value = metal
    if pattern in {"glaze", "soap", "wax", "glass", "phone", "cookie"}:
        bs.inputs["Coat Weight"].default_value = 0.22 if pattern != "phone" else 0.5
        bs.inputs["Coat Roughness"].default_value = 0.2
    if pattern in {"soap", "wax"}:
        bs.inputs["Subsurface Weight"].default_value = 0.14
    if pattern == "glass":
        bs.inputs["Transmission Weight"].default_value = 0.68
        bs.inputs["IOR"].default_value = 1.48
        bs.inputs["Coat Weight"].default_value = 0.45
    if pattern == "metal":
        bs.inputs["Anisotropic"].default_value = 0.65
    if pattern:
        tex = nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = {
            "weave": 145,
            "leather": 85,
            "wood": 26,
            "rubber": 110,
            "glaze": 75,
            "metal": 175,
            "foam": 92,
        }.get(pattern, 62)
        tex.inputs["Detail"].default_value = 2
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.34 if pattern in {"weave", "foam"} else 0.18
        bump.inputs["Distance"].default_value = (
            0.016 if pattern in {"weave", "foam", "leather"} else 0.008
        )
        links.new(tex.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bs.inputs["Normal"])
        if pattern == "weave":
            wave = nodes.new("ShaderNodeTexWave")
            wave.wave_type = "BANDS"
            wave.bands_direction = "DIAGONAL"
            wave.inputs["Scale"].default_value = 170
            links.new(wave.outputs["Color"], bump.inputs["Height"])
        # Visible, hue-preserving microstructure instead of a flat diffuse face.
        variation = nodes.new("ShaderNodeMapRange")
        variation.inputs["To Min"].default_value = (
            0.74 if pattern in {"weave", "foam", "leather"} else 0.88
        )
        variation.inputs["To Max"].default_value = 1.12
        links.new(tex.outputs["Fac"], variation.inputs["Value"])
        tint = nodes.new("ShaderNodeMixRGB")
        tint.blend_type = "MULTIPLY"
        tint.inputs[0].default_value = 1
        tint.inputs[1].default_value = (*eg.srgb_to_linear(rgb), 1)
        links.new(variation.outputs["Result"], tint.inputs[2])
        links.new(tint.outputs["Color"], bs.inputs["Base Color"])
        scan_key = {
            "weave": "Fabric049",
            "wood": "Wood062",
            "metal": "Metal007",
            "rubber": "Rubber004",
        }.get(pattern)
        if scan_key and pbr_root:
            folder = pbr_root / scan_key
            files = sorted(folder.glob("*_Color.*"))
            if files:
                coord = nodes.new("ShaderNodeTexCoord")
                scale = nodes.new("ShaderNodeVectorMath")
                scale.operation = "SCALE"
                scale.inputs[3].default_value = 2.5 if pattern == "weave" else 0.8
                links.new(coord.outputs["Object"], scale.inputs[0])

                def texture(path, noncolor=False):
                    node = nodes.new("ShaderNodeTexImage")
                    node.image = bpy.data.images.load(str(path), check_existing=True)
                    if noncolor:
                        node.image.colorspace_settings.name = "Non-Color"
                    node.projection = "BOX"
                    node.projection_blend = 0.15
                    links.new(scale.outputs["Vector"], node.inputs["Vector"])
                    return node

                scan = texture(files[0])
                key = str(files[0])
                if key not in SCAN_MEANS:
                    data = np.empty(len(scan.image.pixels), np.float32)
                    scan.image.pixels.foreach_get(data)
                    SCAN_MEANS[key] = max(0.005, float(data.reshape(-1, 4)[::127, :3].mean()))
                gray = nodes.new("ShaderNodeRGBToBW")
                links.new(scan.outputs["Color"], gray.inputs[0])
                norm = nodes.new("ShaderNodeMath")
                norm.operation = "DIVIDE"
                norm.inputs[1].default_value = SCAN_MEANS[key] * 2
                links.new(gray.outputs[0], norm.inputs[0])
                links.new(norm.outputs[0], variation.inputs["Value"])
                normal_files = sorted(folder.glob("*_NormalGL.*"))
                if normal_files:
                    normal = nodes.new("ShaderNodeNormalMap")
                    normal.inputs["Strength"].default_value = 0.65 if pattern == "weave" else 0.30
                    links.new(
                        texture(normal_files[0], True).outputs["Color"], normal.inputs["Color"]
                    )
                    links.new(normal.outputs["Normal"], bs.inputs["Normal"])
                rough_files = sorted(folder.glob("*_Roughness.*"))
                if rough_files:
                    links.new(
                        texture(rough_files[0], True).outputs["Color"], bs.inputs["Roughness"]
                    )
    return mat


class Geometry:
    """Small mesh accumulator; details share an actor's identity and animation."""

    def __init__(self):
        self.v, self.f, self.s = [], [], []

    def add(self, verts, faces, slot=0):
        offset = len(self.v)
        self.v.extend(np.asarray(verts).tolist())
        self.f.extend([[int(i) + offset for i in face] for face in faces])
        self.s.extend([slot] * len(faces))

    def box(self, centre, size, slot=0):
        x, y, z = centre
        a, b, c = np.array(size) / 2
        self.add(
            [
                (x + dx * a, y + dy * b, z + dz * c)
                for dx, dy, dz in [
                    (-1, -1, -1),
                    (1, -1, -1),
                    (1, 1, -1),
                    (-1, 1, -1),
                    (-1, -1, 1),
                    (1, -1, 1),
                    (1, 1, 1),
                    (-1, 1, 1),
                ]
            ],
            [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],
            slot,
        )

    def cylinder(self, centre, radius, height, slot=0, axis=2, steps=20):
        verts, faces = eg.lathe_geometry(
            np.array([[0, 0], [radius, 0], [radius, height], [0, height]]), steps
        )
        verts[:, 2] -= height / 2
        if axis != 2:
            verts[:, [axis, 2]] = verts[:, [2, axis]]
        self.add(verts + np.array(centre), faces, slot)

    def line(self, a, b, radius, slot=0):
        a, b = np.array(a), np.array(b)
        direction = b - a
        length = np.linalg.norm(direction)
        if length < 1e-9:
            return
        z = direction / length
        ref = np.array([0.0, 0.0, 1.0]) if abs(z[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        x = np.cross(z, ref)
        x /= np.linalg.norm(x)
        y = np.cross(z, x)
        theta = np.arange(8) * math.tau / 8
        circle = radius * (np.cos(theta)[:, None] * x + np.sin(theta)[:, None] * y)
        self.add(
            np.vstack([a + circle, b + circle]),
            [(i, (i + 1) % 8, (i + 1) % 8 + 8, i + 8) for i in range(8)],
            slot,
        )

    def mesh(self, fp, n0, taper, name, *, angle=0, centre=None):
        verts = np.array(self.v).reshape(-1, 3)
        if angle:
            c, s = math.cos(angle), math.sin(angle)
            verts[:, :2] = verts[:, :2] @ np.array([[c, s], [-s, c]])
        if centre is not None:
            verts[:, :2] += centre
        verts[:, 2] += n0
        if taper is not None:
            verts = eg.ray_compensate(verts, taper)
        return arch.make_mesh(name, verts, self.f, material_indices=self.s, uv_origin=fp.shift)


def inset_rings(fp, fraction=0.96):
    """Conservative inward accents, never changes the exterior task boundary."""
    for ring, hole in zip(fp.rings, fp.holes):
        if hole or len(ring) < 3:
            continue
        # Raster staircases are not fabric corners. Retain the measured exterior, but
        # remove subpixel zigzags when constructing an inset stitch loop.
        ring = eg.simplify_ring(ring, 1.25 * fp.k)
        hull = eg.convex_hull(ring)
        if abs(eg.ring_signed_area(ring)) >= 0.97 * abs(eg.ring_signed_area(hull)):
            ring = hull
        # Concave pieces retain their measured boundary and distinct edge laminations.
        diffs = np.roll(ring, -1, axis=0) - ring
        turns = np.cross(diffs, np.roll(diffs, -1, axis=0))
        if np.any(turns > 1e-6) and np.any(turns < -1e-6):
            continue
        centre = ring.mean(axis=0)
        yield centre + (ring - centre) * fraction


class DetailedCutout(arch.Archetype):
    """Actual shaped manufactured component with explicit layered construction."""

    def __init__(self, key):
        self.key = key
        self.name = "natural:" + key
        self.ratio, self.roughness, self.edge, self.finish = CUTOUTS[key]

    def depth(self, fp, spec):
        fit = rect_of(fp)
        short = fit.short if fit is not None else 2 * fp.radius
        return max(min(self.ratio * short, 0.55), fp.k * 1.2)

    def materials(self, ctx, spec):
        return [
            material(
                f"{spec.layer}_{self.key}_face",
                spec.base_rgb,
                self.roughness,
                0.55 if self.finish == "metal" else 0,
                self.finish,
                ctx.pbr_root,
            ),
            material(f"{spec.layer}_{self.key}_edge", self.edge, 0.6, 0, self.finish),
            material(f"{spec.layer}_{self.key}_detail", (206, 192, 166), 0.6),
            material(f"{spec.layer}_{self.key}_dark", (25, 28, 30), 0.45),
            material(f"{spec.layer}_{self.key}_copper", (171, 108, 47), 0.3, 0.7),
        ]

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):
        geo = Geometry()
        # Separate backing and face, with real cross-section rather than texture-only edges.
        if self.finish == "wafer":
            bands = 9
            for i in range(bands):
                verts, faces = arch.extrude_footprint(
                    fp, depth * i / bands, depth * (i + 1) / bands, None
                )
                geo.add(verts, faces, 1 if i % 2 == 0 else 0)
            # Source hue identifies the item group. A thin tinted confectionery
            # coating covers the top while the tan wafer layers remain on the edge.
            verts, faces = arch.extrude_footprint(fp, depth * 0.985, depth + fp.k * 0.12, None)
            geo.add(verts, faces, 0)
        else:
            verts, faces = arch.extrude_footprint(fp, 0, depth * 0.8, None)
            geo.add(verts, faces, 1)
            verts, faces = arch.extrude_footprint(fp, depth * 0.8, depth, None)
            geo.add(verts, faces, 0)
        for ring in inset_rings(fp, 0.95):
            for a, b in zip(ring, np.roll(ring, -1, axis=0)):
                if self.finish in {"weave", "leather"}:
                    count = max(1, int(np.linalg.norm(b - a) / max(fp.k * 4, 0.035)))
                    for i in range(min(count, 60)):
                        p = a + (b - a) * (i + 0.1) / count
                        q = a + (b - a) * (i + 0.62) / count
                        geo.line(
                            (*p, depth + 0.001),
                            (*q, depth + 0.001),
                            max(fp.k * 0.45, min(0.007, depth * 0.20)),
                            2,
                        )
                elif self.finish in {"glass", "rubber", "metal", "cookie"}:
                    geo.line(
                        (*a, depth + 0.001),
                        (*b, depth + 0.001),
                        max(fp.k * 0.7, min(0.018, depth * 0.18))
                        if self.finish == "cookie"
                        else min(0.007, depth * 0.18),
                        4 if self.finish == "glass" else 2 if self.finish == "cookie" else 1,
                    )
            if self.finish == "soap":
                centre = ring.mean(axis=0)
                directions = np.roll(ring, -1, axis=0) - ring
                distances = np.abs(np.cross(directions, centre - ring)) / np.maximum(
                    np.linalg.norm(directions, axis=1), 1e-8
                )
                radius = float(distances.min()) * 0.44
                if radius > fp.k * 4:
                    angles = np.linspace(0, math.tau, 29)
                    oval = centre + np.column_stack(
                        [np.cos(angles) * radius, np.sin(angles) * radius * 0.58]
                    )
                    for p, q in zip(oval[:-1], oval[1:]):
                        geo.line(
                            (*p, depth + 0.002),
                            (*q, depth + 0.002),
                            max(fp.k * 0.5, radius * 0.035),
                            1,
                        )
                    geo.line(
                        (centre[0] - radius * 0.5, centre[1], depth + 0.003),
                        (centre[0] + radius * 0.5, centre[1], depth + 0.003),
                        max(fp.k * 0.6, radius * 0.05),
                        1,
                    )
        fit = rect_of(fp)
        if fit is not None and self.finish in {"book", "phone", "wafer", "circuit", "wood", "soap"}:
            # Face details follow the measured rectangle's principal axes.
            small = Geometry()
            w, h = fit.long * 0.90, fit.short * 0.90
            if self.finish == "book":
                small.box((-w * 0.45, 0, depth + 0.005), (w * 0.065, h, depth * 0.035), 3)
                small.box((0, 0, depth + 0.006), (w * 0.40, h * 0.28, 0.006), 2)
                for y in [-0.075, 0, 0.075]:
                    small.box((0, h * y, depth + 0.012), (w * 0.29, h * 0.014, 0.004), 3)
            elif self.finish == "phone":
                small.box((0, 0, depth + 0.012), (w * 0.79, h * 0.79, 0.022), 3)
                small.box((0, 0, depth + 0.025), (w * 0.72, h * 0.70, 0.009), 0)
                small.box((w * 0.425, 0, depth + 0.03), (w * 0.018, h * 0.22, 0.012), 3)
                small.cylinder((-w * 0.425, 0, depth + 0.028), h * 0.035, 0.016, 3)
                for y in [-0.27, -0.18, -0.09, 0, 0.09, 0.18, 0.27]:
                    small.cylinder((w * 0.48, h * y, depth * 0.5), h * 0.017, 0.025, 3, axis=0)
            elif self.finish == "wafer":
                for x in np.linspace(-w * 0.42, w * 0.42, 6):
                    small.box((x, 0, depth + 0.003), (w * 0.018, h * 0.86, 0.006), 1)
                for y in np.linspace(-h * 0.4, h * 0.4, 4):
                    small.box((0, y, depth + 0.006), (w * 0.9, h * 0.022, 0.006), 1)
            elif self.finish == "circuit":
                for i in range(5):
                    y = h * (-0.36 + i * 0.18)
                    small.box((0, y, depth + 0.003), (w * 0.72, h * 0.012, 0.005), 4)
                    small.box(
                        (w * (0.12 if i % 2 else -0.12), y + h * 0.035, depth + 0.004),
                        (w * 0.012, h * 0.07, 0.005),
                        4,
                    )
                for x in [-w * 0.32, w * 0.32]:
                    for y in [-h * 0.32, h * 0.32]:
                        small.cylinder((x, y, depth + 0.005), h * 0.03, 0.006, 2)
            elif self.finish == "wood":
                for i in range(10):
                    y = h * (-0.43 + i * 0.095)
                    small.line(
                        (-w * 0.44, y, depth + 0.001),
                        (w * 0.44, y + h * 0.02, depth + 0.001),
                        0.0017,
                        1,
                    )
            elif self.finish == "soap":
                small.box((0, 0, depth + 0.004), (w * 0.31, h * 0.045, 0.006), 1)
                small.box((0, -h * 0.085, depth + 0.004), (w * 0.22, h * 0.026, 0.006), 1)
            if small.v:
                v = np.array(small.v)
                c, s = math.cos(fit.angle), math.sin(fit.angle)
                v[:, :2] = v[:, :2] @ np.array([[c, s], [-s, c]]) + np.array(fit.centre)
                offset = len(geo.v)
                geo.v.extend(v.tolist())
                geo.f.extend([[p + offset for p in face] for face in small.f])
                geo.s.extend(small.s)
        return geo.mesh(fp, n0, taper, name)

    def configure(self, ctx, obj, fp, depth):
        arch.add_bevel(obj, min(depth * 0.075, fp.k * 0.55), segments=2)
        obj["natural_actor"] = self.key
        obj["construction"] = (
            "layered material cross-section with category-specific geometric details"
        )


class Vehicle(arch.Archetype):
    """Multipart powered mover. Its trajectory is separate from its visible shell."""

    centred = True

    def __init__(self, key):
        self.key = key
        self.name = "natural:" + key

    def depth(self, fp, spec):
        return min(fp.radius * 0.95, 0.8)

    def materials(self, ctx, spec):
        return [
            material(spec.layer + "_body", spec.base_rgb, 0.34, pattern="glaze"),
            material(spec.layer + "_metal", (150, 157, 162), 0.28, 0.75),
            material(spec.layer + "_rubber", (23, 27, 30), 0.77, pattern="rubber"),
            material(spec.layer + "_glass", (48, 77, 91), 0.17, pattern="glass"),
            material(spec.layer + "_cream", (220, 210, 181), 0.56),
            material(spec.layer + "_lamp", (227, 192, 112), 0.27),
        ]

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):
        g = Geometry()
        r = fp.radius
        w, h = r * 1.65, r * 1.12
        d = depth
        if self.key == "workboat":
            ring = np.array(
                [
                    [-w * 0.5, 0],
                    [-w * 0.32, -h * 0.47],
                    [w * 0.42, -h * 0.47],
                    [w * 0.5, -h * 0.25],
                    [w * 0.5, h * 0.25],
                    [w * 0.42, h * 0.47],
                    [-w * 0.32, h * 0.47],
                ]
            )
            verts, faces = arch.extrude_rings([ring], 0, d * 0.35, None)
            g.add(verts, faces, 0)
            g.box((w * 0.1, 0, d * 0.5), (w * 0.49, h * 0.68, d * 0.53), 4)
            g.box((w * 0.1, 0, d * 0.8), (w * 0.52, h * 0.72, d * 0.08), 0)
            for y in [-h * 0.345, h * 0.345]:
                for x in [-w * 0.03, w * 0.13, w * 0.28]:
                    g.box((x, y, d * 0.54), (w * 0.1, h * 0.025, d * 0.2), 3)
                for x in [-w * 0.2, w * 0.3]:
                    g.cylinder((x, y * 1.4, d * 0.17), h * 0.05, d * 0.2, 2)
            g.cylinder((w * 0.2, 0, d * 0.87), h * 0.06, d * 0.07, 1)
        elif self.key == "camera_dolly":
            g.box((0, 0, d * 0.23), (w * 0.9, h * 0.92, d * 0.13), 1)
            g.cylinder((0, 0, d * 0.51), h * 0.12, d * 0.52, 2)
            g.box((0, 0, d * 0.83), (w * 0.42, h * 0.3, d * 0.27), 2)
            g.cylinder((-w * 0.25, 0, d * 0.83), h * 0.13, w * 0.22, 1, axis=0)
            g.cylinder((-w * 0.38, 0, d * 0.83), h * 0.115, w * 0.03, 3, axis=0)
            for x in [-w * 0.36, w * 0.36]:
                for y in [-h * 0.38, h * 0.38]:
                    g.cylinder((x, y, d * 0.13), d * 0.13, h * 0.14, 2, axis=1)
            g.line((w * 0.36, -h * 0.24, d * 0.3), (w * 0.4, -h * 0.24, d * 0.7), h * 0.025, 1)
            g.line((w * 0.36, h * 0.24, d * 0.3), (w * 0.4, h * 0.24, d * 0.7), h * 0.025, 1)
            g.line((w * 0.4, -h * 0.24, d * 0.7), (w * 0.4, h * 0.24, d * 0.7), h * 0.025, 2)
        elif self.key == "pool_cleaner":
            g.box((0, 0, d * 0.45), (w * 0.80, h * 0.7, d * 0.58), 0)
            g.box((0, 0, d * 0.78), (w * 0.51, h * 0.47, d * 0.09), 4)
            for y in [-h * 0.45, h * 0.45]:
                g.box((0, y, d * 0.28), (w * 0.93, h * 0.17, d * 0.40), 2)
                for x in np.linspace(-w * 0.38, w * 0.38, 8):
                    g.box((x, y, d * 0.5), (w * 0.038, h * 0.19, d * 0.035), 1)
                for x in [-w * 0.31, 0, w * 0.31]:
                    g.cylinder((x, y * 1.05, d * 0.26), d * 0.19, h * 0.18, 1, axis=1)
            for y in np.linspace(-h * 0.23, h * 0.23, 7):
                g.box((-w * 0.41, y, d * 0.39), (w * 0.024, h * 0.025, d * 0.20), 2)
        else:
            g.box((0, 0, d * 0.3), (w * 0.86, h * 0.72, d * 0.25), 0)
            g.box((-w * 0.18, 0, d * 0.62), (w * 0.40, h * 0.64, d * 0.50), 0)
            g.box((-w * 0.36, 0, d * 0.67), (w * 0.025, h * 0.52, d * 0.3), 3)
            g.box((w * 0.25, 0, d * 0.57), (w * 0.36, h * 0.68, d * 0.35), 4)
            for x in [-w * 0.27, w * 0.3]:
                for y in [-h * 0.39, h * 0.39]:
                    g.cylinder((x, y, d * 0.22), d * 0.21, h * 0.16, 2, axis=1)
                    g.cylinder((x, y * 1.15, d * 0.22), d * 0.09, h * 0.025, 1, axis=1)
            for y in [-h * 0.34, h * 0.34]:
                g.cylinder((-w * 0.48, y, d * 0.07), h * 0.24, d * 0.08, 2)
                for a in np.arange(16) * math.tau / 16:
                    g.line(
                        (-w * 0.48, y, d * 0.10),
                        (-w * 0.48 + math.cos(a) * h * 0.24, y + math.sin(a) * h * 0.24, d * 0.06),
                        h * 0.013,
                        2,
                    )
        return g.mesh(fp, n0, taper, name)

    def configure(self, ctx, obj, fp, depth):
        arch.add_bevel(obj, min(fp.k, 0.02), segments=2)
        obj["natural_actor"] = self.key


class CompoundRealActor(arch.Archetype):
    """One complete category build per source island, merged without losing its details.

    Each member's materials, mesh, modifiers and primary parts are evaluated before
    assembly. Thus a colour layer containing six pins produces six real pin heads,
    while a moving singleton retains the same single mesh animation contract.
    """

    centred = False

    def __init__(self, base):
        self.base = base
        self.name = base.name
        self.key = getattr(base, "key", base.name)
        self._materials = []
        self._category_materials = {}
        self._last_components = []

    def members(self, fp):
        import real_objects as real

        result = []
        for child in split_footprint_islands(fp):
            if isinstance(self.base, real.Kit):
                # A holed wood piece is an exact polygonal wood cutout, never a
                # solid disc which would close its answer-bearing aperture.
                if any(child.holes):
                    child = replace(child, shape_class="polygon")
                member = self.base.member(child)
                if member is None:
                    raise ValueError(f"{self.name} has no declared member for {child.shape_class}")
            else:
                member = self.base
            reason = member.accepts(child)
            fit = None
            if reason and isinstance(member, real._RealDisc):
                fit = source_circle_fit(child)
                if fit["accepted"]:
                    child = replace(
                        child, centre=tuple(fit["centre"]), area=math.pi * fit["radius"] ** 2
                    )
                    reason = None
            if (
                reason
                and self.name == "proc:wooden_block_kit"
                and child.source == "mask_trace"
                and child.mask is not None
            ):
                # A wooden kit already declares an exact-outline polygon member.
                # Coarse state labels (notably "disc" and "dot") can also describe
                # ellipses, irregular pieces and disconnected edge fragments.
                # Select that declared member instead of forcing a lathed circle
                # or rectangular block. Retain every traced island and hole.
                polygon = replace(child, shape_class="polygon")
                exact_member = self.base.member(polygon)
                if exact_member is not None and exact_member.accepts(polygon) is None:
                    member, child, fit, reason = exact_member, polygon, None, None
            if reason:
                raise ValueError(f"{member.name} island {len(result)}: {reason}; circle fit={fit}")
            if isinstance(member, real._RealDisc) and any(child.holes):
                raise ValueError(f"{member.name} cannot fill a source island's hole")
            result.append((member, child, fit))
        return result

    def accepts(self, fp):
        try:
            self.members(fp)
            return None
        except ValueError as exc:
            return str(exc)

    def depth(self, fp, spec):
        return max(member.depth(child, spec) for member, child, _ in self.members(fp))

    def materials(self, ctx, spec):
        # The engine keeps this list until mesh() returns. Additional part materials
        # discovered during the complete category build extend this same list.
        self._materials = list(self.base.materials(ctx, spec))
        self._category_materials = {self.base.name: list(self._materials)}
        return self._materials

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):
        from real_objects_base import place

        vertices, faces, slots, smooth, uv_rows = [], [], [], [], []
        records = []
        for index, (member, child, fit) in enumerate(self.members(fp)):
            relative = child.relative()
            child_depth = member.depth(child, spec)
            built = []
            evaluated_meshes = []
            try:
                mesh = member.mesh(
                    ctx, relative, spec, child_depth, 0.0, None, f"{name}_island{index}"
                )
                if member.name not in self._category_materials:
                    self._category_materials[member.name] = list(member.materials(ctx, spec))
                for mat in self._category_materials[member.name]:
                    mesh.materials.append(mat)
                primary = arch.new_object(ctx, f"{name}_island{index}", mesh)
                built.append(primary)
                member.configure(ctx, primary, relative, child_depth)
                parts = member.parts(ctx, relative, spec, child_depth, 0.0, None, True)
                built.extend(part.obj for part in parts)
                if any(part.role != "primary" or part.obj.type != "MESH" for part in parts):
                    raise ValueError(
                        f"{member.name} has a non-primary part requiring "
                        "an explicit compound adapter"
                    )
                bpy.context.view_layer.update()
                graph = bpy.context.evaluated_depsgraph_get()
                for obj in built:
                    evaluated = obj.evaluated_get(graph)
                    baked = bpy.data.meshes.new_from_object(evaluated, depsgraph=graph)
                    evaluated_meshes.append(baked)
                    raw = np.empty(len(baked.vertices) * 3)
                    baked.vertices.foreach_get("co", raw)
                    matrix = np.asarray(ctx.root.matrix_world.inverted() @ obj.matrix_world)
                    coords = raw.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]
                    coords = place(coords, child.centre, n0, taper)
                    offset = len(vertices)
                    vertices.extend(coords.tolist())
                    material_map = []
                    for mat in baked.materials:
                        if mat not in self._materials:
                            self._materials.append(mat)
                        material_map.append(self._materials.index(mat))
                    for poly in baked.polygons:
                        faces.append([v + offset for v in poly.vertices])
                        slots.append(material_map[poly.material_index] if material_map else 0)
                        smooth.append(poly.use_smooth)
                    if baked.uv_layers.active:
                        values = np.empty(len(baked.loops) * 2, np.float32)
                        baked.uv_layers.active.data.foreach_get("uv", values)
                        uv_rows.extend(values.reshape(-1, 2).tolist())
                    else:
                        uv_rows.extend([[float("nan"), float("nan")]] * len(baked.loops))
                records.append(
                    {
                        "index": index,
                        "member": member.name,
                        "source_pixels": int(child.mask.sum()) if child.mask is not None else None,
                        "holes": sum(child.holes),
                        "depth": child_depth,
                        "primary_parts": len(built),
                        "circle_fit": fit,
                    }
                )
            finally:
                for obj in reversed(built):
                    data = obj.data
                    bpy.data.objects.remove(obj, do_unlink=True)
                    if data.users == 0:
                        bpy.data.meshes.remove(data)
                for mesh in evaluated_meshes:
                    bpy.data.meshes.remove(mesh)
        out = arch.make_mesh(
            name, np.asarray(vertices), faces, material_indices=slots, uv_origin=fp.shift
        )
        out.polygons.foreach_set("use_smooth", smooth)
        if out.uv_layers.active and uv_rows:
            values = np.empty(len(out.loops) * 2, np.float32)
            out.uv_layers.active.data.foreach_get("uv", values)
            values = values.reshape(-1, 2)
            source_uv = np.asarray(uv_rows)
            valid = np.isfinite(source_uv).all(axis=1)
            values[valid] = source_uv[valid]
            out.uv_layers.active.data.foreach_set("uv", values.ravel())
        self._last_components = records
        ctx.note(spec.layer, f"compound category build: {records}")
        return out

    def configure(self, ctx, obj, fp, depth):
        obj["real_object"] = self.key
        if hasattr(self.base, "natural_kind"):
            obj["natural_actor"] = self.base.natural_kind
        obj["source_islands"] = len(self._last_components)
        obj["construction"] = (
            "complete category builders, materials and parts per exact source island"
        )


def wrap_compound_registry():
    """Call after all round-category registration; upstream source remains unchanged."""
    import real_objects as real

    for name, actor in list(arch.REGISTRY.items()):
        if isinstance(actor, real._RealDisc) or name == "proc:wooden_block_kit":
            arch.REGISTRY[name] = CompoundRealActor(actor)


class ExactSourceInk(arch.DecalPaint):
    """Paint the measured mask directly; no extra card or stroke dilation."""

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):
        return arch.decal_quad_mesh(ctx, fp, spec, n0 + depth, taper, name)


def register():
    # The inherited exact-colour branch shadows its numeric emission argument with
    # a Blender node. Repair this isolated function in memory, leaving upstream files
    # and all material semantics unchanged.
    source = inspect.getsource(arch.decal_material)
    start = source.index("    if exact:\n")
    end = source.index("    else:\n", start)
    branch = source[start:end]
    if 'emission = tree.nodes.new("ShaderNodeEmission")' in branch:
        repaired = source[:start] + branch.replace("emission", "exact_emission_node") + source[end:]
        exec(compile(repaired, str(__file__) + ":decal_material_fix", "exec"), arch.__dict__)
    arch.REGISTRY["decal_paint"] = ExactSourceInk()
    for key in CUTOUTS:
        arch.REGISTRY["natural:" + key] = DetailedCutout(key)
    for key in VEHICLES:
        arch.REGISTRY["natural:" + key] = Vehicle(key)
    foam = DetailedCutout("foam_cutout")
    foam.name = "proc:foam_cutout_kit"
    arch.REGISTRY[foam.name] = foam
    biscuit = DetailedCutout("iced_biscuit")
    biscuit.name = "proc:cookie_kit"
    arch.REGISTRY[biscuit.name] = biscuit
    import round_actors

    round_actors.register()
    wrap_compound_registry()
