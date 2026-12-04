"""Recognizable round construction for exact-disc task identities.

All top-view extents stay inside the measured disc. Mechanical detail is inset,
shares the object's ID, and cannot become another counted source object.
"""

from __future__ import annotations

import math

import archetypes as arch
import numpy as np
import real_objects as real

CATEGORY_ACTORS = {
    "round pot-spacing carriers": "pot_carrier",
    "robot vacuum cleaners": "detailed_vacuum",
    "magnetic tabletop game pieces": "magnetic_piece",
    "wooden service tokens": "service_token",
    "electrical terminal posts": "terminal_post",
    "archive-map pins": "map_pin",
    "fluid manifold ports": "fluid_port",
    "audio patch sockets": "patch_socket",
    "electronic control-panel modules": "signal_lamp",
    "audio-console signal lamps": "signal_lamp",
    "horticultural controller indicators": "signal_lamp",
    "loading-bay signal lamps": "signal_lamp",
    "instrument status lights": "signal_lamp",
}


class RoundActor(real._RealDisc):
    """Use the inherited footprint protocol, with independently constructed hardware."""

    key = "robot_vacuum"  # Catalogue used only for inherited footprint acceptance.
    material_slots = 7

    def __init__(self, kind):
        super().__init__()
        self.natural_kind = kind
        self.name = "natural:" + kind

    def depth(self, fp, spec):
        ratios = {
            "pot_carrier": 0.44,
            "detailed_vacuum": 0.40,
            "magnetic_piece": 0.36,
            "service_token": 0.18,
            "terminal_post": 0.83,
            "map_pin": 0.78,
            "fluid_port": 0.60,
            "patch_socket": 0.26,
            "signal_lamp": 0.29,
            "control_knob": 0.32,
        }
        return fp.radius * ratios[self.natural_kind]

    def materials(self, ctx, spec):
        from actors import material

        wood = self.natural_kind in {"magnetic_piece", "service_token"}
        return [
            material(spec.layer + "_round_identity", spec.base_rgb, 0.29, pattern="glaze"),
            material(spec.layer + "_round_dark", (28, 32, 34), 0.58, pattern="rubber"),
            material(spec.layer + "_round_alloy", (163, 170, 175), 0.27, 0.75, pattern="metal"),
            material(
                spec.layer + "_round_construction",
                (172, 124, 66) if wood else (222, 218, 194),
                0.58 if wood else 0.35,
                pattern="wood" if wood else "glaze",
                pbr_root=ctx.pbr_root,
            ),
            material(spec.layer + "_round_lens", (30, 58, 68), 0.17, pattern="glass"),
            material(spec.layer + "_round_copper", (177, 118, 54), 0.29, 0.78),
            material(spec.layer + "_round_green", (67, 91, 66), 0.80, pattern="weave"),
        ]

    def mesh(self, ctx, fp, spec, depth, n0, taper, name):
        from actors import Geometry

        g = Geometry()
        r, d = fp.radius, depth
        kind = self.natural_kind

        def disc(rad, z, height, slot=0, x=0, y=0, sides=64):
            g.cylinder((x * r, y * r, z * d), rad * r, height * d, slot, steps=sides)

        def rim(rad, z, thick, slot):
            # Closed annular profile; no open cylinders or fake dark hole discs.
            inner = max(0.0, rad - thick)
            profile = np.array(
                [
                    [inner * r, (z - thick) * d],
                    [rad * r, (z - thick) * d],
                    [rad * r, z * d],
                    [inner * r, z * d],
                    [inner * r, (z - thick) * d],
                ]
            )
            import engine_geometry as eg

            vertices, faces = eg.lathe_geometry(profile, 64)
            g.add(vertices, faces, slot)

        def screw(x, y, z, size=0.055):
            disc(size, z, 0.035, 2, x, y, 20)
            g.box((x * r, y * r, (z + 0.02) * d), (size * r * 1.4, size * r * 0.22, d * 0.014), 1)

        if kind in {"pot_carrier", "detailed_vacuum"}:
            disc(1.0, 0.28, 0.32, 1)
            disc(0.95, 0.56, 0.60, 0)
            disc(0.87, 0.88, 0.06, 0)
            rim(0.90, 0.91, 0.024, 2)
            for x in (-0.64, 0.64):
                g.cylinder((x * r, 0, d * 0.15), d * 0.15, r * 0.16, 1, axis=0, steps=24)
            if kind == "pot_carrier":
                # Visible load pads and crosswise deck rails distinguish a pot shuttle.
                for x in (-0.43, 0.43):
                    g.box((x * r, 0, d * 0.96), (r * 0.17, r * 1.12, d * 0.065), 1)
                    for y in (-0.5, 0.5):
                        screw(x, y, 1.015, 0.045)
                disc(0.14, 0.96, 0.12, 4, 0, -0.63)
                g.box((0, r * 0.56, d * 0.955), (r * 0.46, r * 0.12, d * 0.075), 3)
            else:
                disc(0.23, 1.00, 0.22, 1, 0.0, 0.34)
                disc(0.19, 1.12, 0.04, 0, 0.0, 0.34)
                disc(0.055, 0.94, 0.035, 4, 0.0, -0.28)
                for y in np.linspace(-0.28, 0.20, 6):
                    g.box((r * 0.58, y * r, d * 0.923), (r * 0.14, r * 0.022, d * 0.018), 1)
                for x in (-0.52, 0.52):
                    screw(x, -0.46, 0.925, 0.035)
        elif kind in {"magnetic_piece", "service_token"}:
            disc(0.95, 0.06, 0.12, 6)
            disc(1.0, 0.49, 0.84, 3)
            disc(0.88, 0.94, 0.06, 0)
            rim(0.94, 0.96, 0.025, 5 if kind == "service_token" else 3)
            if kind == "magnetic_piece":
                rim(0.62, 0.984, 0.035, 3)
                disc(0.09, 0.996, 0.02, 2)
            else:
                # Unnumbered mint witness; never add a numeric task label.
                for angle in np.linspace(0, math.tau, 24, endpoint=False):
                    x, y = math.cos(angle), math.sin(angle)
                    g.line(
                        (x * r * 0.82, y * r * 0.82, d * 0.988),
                        (x * r * 0.87, y * r * 0.87, d * 0.988),
                        r * 0.005,
                        3,
                    )
        elif kind == "map_pin":
            disc(1.0, 0.13, 0.26, 0)
            disc(0.56, 0.45, 0.5, 0)
            disc(0.82, 0.82, 0.24, 0)
            disc(0.70, 0.965, 0.05, 0)
            rim(0.76, 0.965, 0.018, 3)
        elif kind == "terminal_post":
            disc(1.0, 0.12, 0.24, 0)
            disc(0.72, 0.28, 0.12, 2, sides=6)
            disc(0.52, 0.50, 0.42, 0)
            disc(0.66, 0.78, 0.22, 0)
            disc(0.37, 0.94, 0.11, 5)
            screw(0, 0, 1.01, 0.22)
            for a in np.linspace(0, math.tau, 18, endpoint=False):
                disc(0.024, 0.76, 0.20, 1, math.cos(a) * 0.65, math.sin(a) * 0.65, 8)
        elif kind == "fluid_port":
            disc(1.0, 0.12, 0.24, 0)
            disc(0.78, 0.31, 0.18, 2, sides=6)
            rim(0.63, 0.94, 0.20, 2)
            disc(0.41, 0.37, 0.01, 1)
            for z in np.linspace(0.55, 0.89, 4):
                rim(0.65, z, 0.034, 5)
        elif kind == "patch_socket":
            disc(1.0, 0.16, 0.32, 0)
            rim(0.75, 0.90, 0.17, 2)
            disc(0.57, 0.36, 0.02, 1)
            rim(0.37, 0.60, 0.08, 5)
            screw(-0.76, 0, 0.37, 0.085)
            screw(0.76, 0, 0.37, 0.085)
        elif kind == "control_knob":
            disc(1.0, 0.15, 0.30, 1)
            disc(0.93, 0.56, 0.70, 0)
            disc(0.84, 0.94, 0.06, 0)
            rim(0.88, 0.95, 0.024, 2)
            for a in np.linspace(0, math.tau, 24, endpoint=False):
                disc(0.023, 0.56, 0.46, 2, math.cos(a) * 0.92, math.sin(a) * 0.92, 8)
        elif kind == "signal_lamp":
            disc(1.0, 0.14, 0.28, 1)
            rim(0.98, 0.57, 0.13, 2)
            disc(0.80, 0.53, 0.66, 0)
            disc(0.71, 0.89, 0.06, 0)
            for x in np.linspace(-0.5, 0.5, 7):
                h = math.sqrt(0.68**2 - x * x)
                g.line((x * r, -h * r, 0.925 * d), (x * r, h * r, 0.925 * d), r * 0.007, 0)
        else:
            raise ValueError(kind)
        vertices = np.asarray(g.v, dtype=float)
        vertices[:, 2] *= depth / float(vertices[:, 2].max())
        g.v = vertices.tolist()
        return g.mesh(fp, n0, taper, name, centre=fp.centre)

    def configure(self, ctx, obj, fp, depth):
        arch.add_bevel(obj, min(fp.k * 0.6, fp.radius * 0.008), segments=2)
        obj["natural_actor"] = self.natural_kind
        obj["construction"] = "single identity; inset functional hardware and layered materials"

    def parts(self, ctx, fp, spec, depth, n0, taper, relative):
        return []


def register():
    for kind in sorted(set(CATEGORY_ACTORS.values()) | {"control_knob"}):
        obj = RoundActor(kind)
        arch.REGISTRY[obj.name] = obj
