"""O-19 (mirror reflection): a silvered bench mirror seen from the side.

Owner review 2026-09-25: "the mirror itself is not very clear". The old staging laid the
diagram on the table top and viewed it from above, so a mirror standing on the source's
mirror line always showed its BACK to the camera (the rays come from the image top, which
is the far side of any upright oblique view). Here the source diagram is staged in the
vertical plane y = 0 instead: the mirror lies face-up on a bench (exactly the source's
hatched-below mirror symbol), the laser comes down from above, and an ortho camera looks
at that plane from 30 degrees above the bench. World z is stretched by 1/cos(elevation),
so every point of the beam plane lands on its source pixel exactly: the mirror line, the
incident ray, the hit point and the reflected ray keep their source image positions and
the reflected ray keeps its source growth timing.
"""

from __future__ import annotations

import math

import bpy
import numpy as np
import render_designs as b
from review_objects import S, surface

ELEVATION = math.radians(30.0)
Z0 = 1.6  # world height of the image centre on the beam plane


def _z(py: float) -> float:
    return Z0 + (512 - py) * S / math.cos(ELEVATION)


def _world(p) -> np.ndarray:
    return np.array([(p[0] - 512) * S, 0.0, _z(p[1])])


def _pixel(p) -> tuple[float, float]:
    """Image position (1024 space) of a world point under the ortho camera."""
    v = p[1] * math.sin(ELEVATION) + (p[2] - Z0) * math.cos(ELEVATION)
    return 512 + p[0] / S, 512 - v / S


def _capped(ob):
    ob.data.use_fill_caps = True
    return ob


def _beam(name, a, c, mat):
    ob = _capped(b.tube(name, [tuple(a), tuple(c)], 0.035, mat))
    # A laser trace is drawn, not reflected: keep it out of the mirror and shadow-free
    # so no extra blue/red streak appears below the mirror line.
    ob.visible_glossy = False
    ob.visible_shadow = False
    return ob


def _laser_mat(name, rgb):
    """Pure emission: no lit base colour, so the beam keeps its hue under AgX."""
    mat = b.mat(name, (0, 0, 0), 1.0)
    node = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    node.inputs["Emission Color"].default_value = b.rgba(rgb)
    node.inputs["Emission Strength"].default_value = 2.0
    node.inputs["Specular IOR Level"].default_value = 0.0
    return mat


def _no_light_glints(scene, *_):
    # The studio area lights are added after the builder; a flat mirror would show the
    # fill light's disk as a white blob, so lights are kept out of glossy rays.
    for ob in scene.objects:
        if ob.type == "LIGHT":
            ob.visible_glossy = False


def _geometry(P):
    """Source rays in 1024-px space; the hit is where start and end are mirror-consistent.

    The recovered ray_hit comes from the arrowhead polygon and sits 4-28 px left of where
    the source's blue and red lines actually meet the mirror; ray_start, ray_end and the
    boundary row agree with a line fit of the source video, so the hit is derived from them.
    """
    row = 2.0 * P["boundary"][1]
    sx, sy = P["ray_start"]
    ex, ey = P["ray_end"]
    my = 2 * row - ey  # the ray end mirrored below the mirror line
    t = (row - sy) / (my - sy)
    return (sx, sy), (sx + t * (ex - sx), row), (ex, ey), row


def _tank(m, x, y, zt):
    w, d, h = 3.2, 1.4, 1.6
    glass = b.mat("O-19 aquarium glass", (214, 232, 230), 0.03, transmission=1)
    for dx in (-w / 2, w / 2):
        b.box("Aquarium glass side", (x + dx, y, zt + h / 2), (0.05, d, h), glass, bevel=0.008)
    for dy in (-d / 2, d / 2):
        b.box("Aquarium glass wall", (x, y + dy, zt + h / 2), (w, 0.05, h), glass, bevel=0.008)
    b.box("Aquarium black trim", (x, y, zt + 0.06), (w + 0.08, d + 0.08, 0.12), m["black_ptd"])
    b.box("Aquarium top trim", (x, y, zt + h - 0.03), (w + 0.08, d + 0.08, 0.06), m["black_ptd"])
    water = b.mat("O-19 aquarium water", (170, 212, 206), 0.03, transmission=1)
    b.box("Aquarium water", (x, y, zt + 0.72), (w - 0.1, d - 0.1, 1.2), water, bevel=0)
    gravel = surface("O-19 aquarium gravel", (132, 116, 90), 0.93, 130, 0.035)
    b.box("Aquarium gravel", (x, y, zt + 0.2), (w - 0.1, d - 0.1, 0.22), gravel, bevel=0.03)
    for k, px in enumerate((-1.0, -0.2, 0.9)):
        for j in range(4):
            b.sphere(
                "Aquarium plant leaf",
                (x + px + 0.08 * math.sin(j + k), y + 0.25, zt + 0.45 + 0.2 * j),
                0.14,
                m["green"],
                scale=(0.45, 1, 0.3),
            )
    for fx, fz, col in ((-0.6, 0.95, (221, 117, 35)), (0.5, 0.75, (226, 180, 52))):
        fish = b.mat(f"O-19 fish {col}", col, 0.45)
        b.sphere("Aquarium fish", (x + fx, y - 0.2, zt + fz), 0.16, fish, scale=(1.6, 0.55, 1))
        b.mesh(
            "Aquarium fish tail",
            [
                (x + fx - 0.22, y - 0.2, zt + fz),
                (x + fx - 0.45, y - 0.2, zt + fz + 0.15),
                (x + fx - 0.45, y - 0.2, zt + fz - 0.15),
            ],
            [(0, 1, 2)],
            fish,
        )


def _tank_overlap(x, zt, rays):
    """Beam length (px) that would pass over the tank's image footprint at column x."""
    pts = [
        _pixel((x + sx * 1.64, y, z))
        for sx in (-1, 1)
        for y in (4.5, 5.9)
        for z in (zt, zt + 1.6)
    ]
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    total = 0.0
    for a, c in rays:
        for s in np.linspace(0, 1, 400):
            px, py = a[0] + s * (c[0] - a[0]), a[1] + s * (c[1] - a[1])
            total += (x0 <= px <= x1 and y0 <= py <= y1) * math.dist(a, c) / 400
    return total


def mirror_bench(P, m, api):
    start_px, hit_px, end_px, row = _geometry(P)
    start, hit, end = _world(start_px), _world(hit_px), _world(end_px)
    zs = _z(row)  # the mirror's silvered top face
    zt = zs - 0.13  # bench top
    coef = P["optical_coefficient"]

    # Bench, cabinet front and a tiled back wall.
    b.box("Optics bench maple top", (0, -0.75, zt - 0.25), (40, 16.5, 0.5), m["maple"], bevel=0.05)
    cab = b.mat("O-19 cabinet enamel", (88, 104, 100), 0.5)
    b.box("Optics bench cabinet", (0, -8.4, zt - 3.3), (40, 1.0, 6.0), cab, bevel=0.03)
    for x in (-8.4, -4.2, 0.0, 4.2, 8.4):
        b.box("Cabinet drawer front", (x, -8.93, zt - 1.35), (3.9, 0.06, 1.7), cab, bevel=0.04)
        b.box("Drawer pull", (x, -9.0, zt - 1.0), (1.2, 0.08, 0.1), m["steel"], bevel=0.03)
    b.box("Lab back wall tiles", (0, 7.9, 6), (40, 0.4, 24), m["tile"], bevel=0)
    # A window high on the back wall, above the top of the frame: the camera sees it only
    # as an upside-down reflection across the mirror, which is what makes the glass read
    # as a mirror rather than a grey strip.
    sky = b.mat("O-19 window daylight", (214, 228, 242), 0.5, emission=2.2)
    b.box("Back wall window light", (0, 7.66, 7.0), (10.0, 0.04, 3.4), sky, bevel=0)
    frame_mat = b.mat("O-19 window frame", (238, 236, 230), 0.5)
    for x in (-5.0, -1.7, 1.7, 5.0):
        b.box("Window mullion", (x, 7.6, 7.0), (0.22, 0.1, 3.5), frame_mat, bevel=0.01)
    for z in (5.3, 7.0, 8.7):
        b.box("Window transom", (0, 7.6, z), (10.2, 0.1, 0.2), frame_mat, bevel=0.01)

    # The mirror: silvered glass lying face-up in a walnut frame, spanning the whole
    # image width like the source's mirror line. Its top face is the mirror line.
    front, back = -2.2, 0.6
    yc, depth = (front + back) / 2, back - front
    b.box("Mirror walnut base", (0, yc, zt + 0.035), (15, depth + 0.36, 0.07), m["walnut"])
    silver = b.mat("O-19 silvered mirror glass", (236, 239, 241), 0.012, 1.0)
    b.box("Silvered mirror", (0, yc, zs - 0.03), (15, depth, 0.06), silver, bevel=0.022)
    rail_h = zs + 0.012 - zt
    for y in (front - 0.09, back + 0.09):
        b.box("Mirror frame rail", (0, y, zt + rail_h / 2), (15, 0.18, rail_h), m["walnut"], bevel=0.02)

    # Props standing on the mirror, behind the beam plane, so each shows its reflection.
    brass = b.mat("O-19 polished brass", (206, 164, 76), 0.22, 1.0)
    b.cyl("Brass calibration weight", (-5.0, 0.32, zs + 0.21), 0.2, 0.42, brass)
    b.cyl("Brass weight neck", (-5.0, 0.32, zs + 0.47), 0.07, 0.12, brass)
    b.sphere("Brass weight knob", (-5.0, 0.32, zs + 0.58), 0.1, brass)
    pawn = b.mat("O-19 white chess piece", (236, 232, 222), 0.3)
    b.lathe(
        "White chess pawn",
        [(0.0, 0.2), (0.08, 0.19), (0.12, 0.12), (0.4, 0.07), (0.46, 0.13), (0.5, 0.06), (0.55, 0.12), (0.72, 0.1), (0.8, 0.0)],
        pawn,
        center=(-4.35, 0.3, zs),
    )
    duck = b.mat("O-19 yellow rubber duck", (238, 196, 40), 0.35)
    b.sphere("Rubber duck body", (4.35, 0.3, zs + 0.2), 0.24, duck, scale=(1.35, 1, 0.85))
    b.sphere("Rubber duck head", (4.52, 0.3, zs + 0.5), 0.15, duck)
    b.sphere("Rubber duck bill", (4.68, 0.3, zs + 0.48), 0.07, b.mat("O-19 duck bill", (232, 128, 30), 0.4), scale=(1.3, 1, 0.5))
    vase = b.mat("O-19 sage glaze", (120, 150, 118), 0.3)
    b.lathe(
        "Small glazed vase",
        [(0.0, 0.16), (0.12, 0.22), (0.3, 0.2), (0.45, 0.1), (0.55, 0.08), (0.6, 0.1)],
        vase,
        center=(5.0, 0.32, zs),
    )
    # A slim normal pin at the hit point (the source's thin normal line); its reflection
    # continues it below the mirror line, as the source normal does.
    pin = b.mat("O-19 dark normal pin", (60, 62, 66), 0.4, 0.5)
    _capped(b.tube("Normal indicator pin", [(hit[0], 0.06, zs), (hit[0], 0.06, zs + 1.1)], 0.012, pin))
    b.cyl("Normal pin foot", (hit[0], 0.06, zs + 0.01), 0.05, 0.02, pin)

    # Laser module ending exactly at the source ray start, hung from a rod above.
    d = (hit - start) / np.linalg.norm(hit - start)
    body = m["black_ptd"]
    _capped(b.tube("Laser module body", [tuple(start - d * 1.4), tuple(start - d * 0.12)], 0.12, body))
    _capped(b.tube("Laser aperture", [tuple(start - d * 0.12), tuple(start)], 0.08, m["steel"]))
    mid = start - d * 0.85
    _capped(b.tube("Laser hanger rod", [tuple(mid), (mid[0], 0, mid[2] + 6)], 0.035, m["steel"]))
    b.box("Laser clamp", tuple(mid + np.array([0, 0, 0.12])), (0.22, 0.3, 0.2), m["steel"], bevel=0.03)

    # Reflectivity placard standing in front of the mirror, below the mirror line.
    b.box("Reflectivity placard", (-4.3, -3.6, zt + 0.34), (3.0, 0.04, 0.64), m["paperwhite"])
    b.text(
        "Reflectivity placard text",
        "MIRROR  R = " + str(coef),
        (-4.3, -3.63, zt + 0.34),
        0.3,
        m["black"],
        plane="XZ",
    )

    rays = [(start_px, hit_px), (hit_px, end_px)]
    tank_x = min((4.3, -4.3, 2.2, -2.2, 0.0), key=lambda x: (round(_tank_overlap(x, zt, rays)), abs(abs(x) - 4.3)))
    _tank(m, tank_x, 5.2, zt)

    incident = _laser_mat("O-19 incident laser", (15, 63, 234))
    reflected = _laser_mat("O-19 reflected laser", (235, 20, 22))
    if _no_light_glints not in bpy.app.handlers.render_pre:
        bpy.app.handlers.render_pre.append(_no_light_glints)
    _beam("Incident collimated light trace", start, hit, incident)
    beam = _beam("Growing outgoing ray", hit, end, reflected)
    for f in range(P["frames"]):
        # Source growth: first red at frame index 6, full length at 29 (measured).
        beam.data.bevel_factor_end = max(0, min(1, (f - 5) / (P["frames"] - 11)))
        beam.data.keyframe_insert("bevel_factor_end", frame=f + 1)
        api.set_visible(beam, f > 5, f + 1)

    incoming = (hit - start)[[0, 2]] / np.linalg.norm((hit - start)[[0, 2]])
    distance = 30.0
    cam_loc = [0, -distance * math.cos(ELEVATION), Z0 + distance * math.sin(ELEVATION)]
    audit = dict(
        natural_prompt=(
            "A silvered mirror lies face-up in a walnut frame on an optics bench beside a small "
            "aquarium. A laser beam comes down onto the mirror; show the reflected beam growing "
            "from the hit point with equal incidence and reflection angles. The placard gives "
            "the mirror reflectivity."
        ),
        optical_coefficient=coef,
        source_ray_start=P["ray_start"],
        source_ray_hit=P["ray_hit"],
        source_ray_end=P["ray_end"],
        derived_hit_px=list(hit_px),
        mirror_row_px=row,
        incident_direction=incoming.tolist(),
        outgoing_direction=[incoming[0], -incoming[1]],
        beam_plane="vertical y=0, world z = Z0 + (512 - py) * S / cos(elevation)",
        camera_elevation_deg=math.degrees(ELEVATION),
        units_per_px=S,
        tank_x=tank_x,
        medium="plane mirror",
        law="reflection",
        frame_cache="all",
        camera_spec=dict(location=cam_loc, target=[0, 0, Z0], ortho_scale=12.0),
    )
    return (-6.0, -6.0, 6.0, 6.0, 1.0), audit, "art_studio_2k.hdr", 0.65
