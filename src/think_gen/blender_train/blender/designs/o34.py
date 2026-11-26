"""O-34 training design: the eval numbered backyard sprinklers (card ``O-34-S1``).

Transferred: the eval builder ``review_backyard_irrigation.scene``
(``backyard_numbered_sprinklers``) - mown lawn with individual grass blades, limestone
patio, clapboard house rear with patio doors and windows, cedar fences, flower borders,
terracotta planters, a coiled hose; pop-up rotary sprinklers (black collar and barrel,
steel riser, blue numbered cap with grip ribs, brass nozzle, adjustment screw) with white
engraved numbers; red irrigation-plan annotation lines centre to centre; the 55 deg
perspective camera, farmland HDRI and afternoon sun of the eval card. The construction is
copied here (``scene``) because the eval read hand-recovered sprinkler centres, reviewed
digit labels and measured red-line reveal frames per bench sample
(``recover_sprinkler_anchors.py``).

Generalised: sprinklers, their numbers and the line reveal frames come from the record
(4-8 dots; parameter centres; line ``k`` appears whole on frame ``5 + 15k``).

Deviations (all for legibility at 512^2, the eval card's open flags concern the numbers):

* the eval caps (radius 0.30, number size 0.40) rendered the digits ~7 px tall at 512^2.
  Cap radius is now ``CAP_R`` (source dot radius 45 px = 0.53 world) and every part of
  the head scales with it; numbers are ``DIGIT_SIZE`` (about 14 px tall at 512^2);
* the camera bounds stop at the patio and the house's lower storey (y 9.4, top 1.6; eval
  10.25 / 2.0), so the lawn fills more of the frame;
* lines are 0.08 thick (eval 0.048) and 0.14 above the lawn (eval 0.115, inside the
  tallest grass blades), so a short visible run between two heads still covers the
  verifier's 40 px;
* grass seed and sun azimuth are per-clip nuisance (``ctx.rng``).

The open eval flag "numbers are white whereas the bench describes black numbers" (O-34
00000-00004) is a bench-prompt error, not a render defect: the source prints WHITE numbers
(with a 2 px black drop shadow) on every dot (measured on 241 numbers); the v8 training
prompt names no number colour. The numbers stay white.

The dots' fill colours are not rendered (all caps are the eval's blue): colour carries
nothing in this task and the eval design dropped it, so no entity is a colour-identity
entity.
"""

from __future__ import annotations

import math

import bpy
import render_designs as b
import review_backyard_irrigation as rbi
from review_objects import surface, xy

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-34"
VERSION = "o34-v1"
CARD = "O-34-S1"
CAP_R = 0.48
K = CAP_R / 0.30  # radial scale of the head relative to the eval head
DIGIT_SIZE = 0.66
LINE_Z = 0.14
LINE_R = 0.04
CAP_TOP = 0.775
BOUNDS = (-6.65, -6.5, 6.65, 9.4, 1.6)
PROMPT_RULES = [
    (
        "The scene shows numbered dots scattered across the image.",
        "The scene shows numbered sprinkler heads scattered across a backyard lawn.",
    ),
    ("Connect the dots in numerical order", "Connect the sprinkler heads in numerical order"),
]


def segment_anchor_t(a, b, others) -> float:
    """Parameter on ``a``-``b`` farthest from every head, the two it joins included (canvas px)."""
    best, best_t = -1.0, 0.5
    for i in range(21):
        t = 0.2 + 0.03 * i
        p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        # Heads occlude the lawn behind them (canvas -y is away from the camera).
        d = min(min(math.dist(p, c), math.dist(p, (c[0], c[1] - 40))) for c in others)
        if d > best:
            best, best_t = d, t
    return best_t


def scene(rec: TaskRecord, ctx: DesignContext, m: dict, api) -> tuple:
    """The eval backyard, generalised to the record's sprinklers."""
    rng = ctx.rng("o34")
    dots = sorted((e for e in rec.entities if e.kind == "numbered_dot"),
                  key=lambda e: e.attrs["number"])  # fmt: skip
    centers = {e.attrs["number"]: (e.state(0)["x"], e.state(0)["y"]) for e in dots}
    grass = b.pbr("Grass004", (65, 97, 36), 1.2)
    b.box("Backyard lawn soil", (0, 0, -0.18), (17, 18, 0.36), m["walnut"])
    b.box("Mown lawn turf", (0, 0, 0.005), (14.4, 14.4, 0.04), grass, bevel=0)
    verts, faces = [], []
    clear = 0.34 * K + 0.04
    for _ in range(13500):
        x = rng.uniform(-7.15, 7.15)
        y = rng.uniform(-7.15, 7.15)
        if any(math.dist((x, y), xy(c)) < clear for c in centers.values()):
            continue
        z = 0.026
        h = rng.uniform(0.025, 0.085)
        w = rng.uniform(0.004, 0.011)
        angle = rng.random() * math.tau
        dx, dy = w * math.cos(angle), w * math.sin(angle)
        i = len(verts)
        tip = (x + 0.016 * math.cos(angle), y + 0.016 * math.sin(angle), z + h)
        verts.extend([(x - dx, y - dy, z), (x + dx, y + dy, z), tip])
        faces.append((i, i + 1, i + 2))
    b.mesh("Individual clipped grass blades", verts, faces,
           surface("Living grass blades", (57, 103, 29), 0.92, 170, 0.003))  # fmt: skip
    stone = surface("Weathered patio limestone", (164, 158, 143), 0.91, 80, 0.009)
    for ix in range(13):
        for iy in range(3):
            b.box("Patio paving slab", (-7.2 + ix * 1.2, 7.65 + iy * 1.15, 0.025),
                  (1.17, 1.12, 0.10), stone, bevel=0.018)  # fmt: skip
    siding = surface("Painted house clapboard", (193, 193, 178), 0.83, 65, 0.005)
    b.box("House rear wall", (0, 11.0, 3.1), (22, 0.4, 6.3), siding, bevel=0.02)
    for i in range(24):
        b.box("Horizontal clapboard seam", (0, 10.785, 0.18 + i * 0.25), (22, 0.035, 0.014),
              m["cream_ptd"], bevel=0)  # fmt: skip
    b.box("French patio door frame", (0, 10.70, 1.8), (2.65, 0.18, 3.6), m["paperwhite"],
          bevel=0.025)  # fmt: skip
    for x in (-0.61, 0.61):
        b.box("Patio door glass", (x, 10.59, 1.85), (1.10, 0.04, 3.20),
              b.mat("Window sky reflection", (121, 163, 177), 0.19, metal=0.35))  # fmt: skip
        for z in (0.84, 1.85, 2.86):
            b.box("Door glass muntin", (x, 10.55, z), (1.12, 0.05, 0.045), m["cream_ptd"])
        b.cyl("Door lever handle", (x * 0.16, 10.49, 1.67), 0.033, 0.21, m["brass"], axis="X")
    for x in (-5.4, 5.4):
        b.box("House window trim", (x, 10.66, 2.75), (2.45, 0.22, 2.10), m["paperwhite"],
              bevel=0.02)  # fmt: skip
        b.box("Reflective house window", (x, 10.51, 2.75), (2.19, 0.045, 1.85), m["glassy"])
        b.box("Window central mullion", (x, 10.46, 2.75), (0.06, 0.07, 1.88), m["cream_ptd"])
        b.box("Window sill", (x, 10.48, 1.66), (2.63, 0.40, 0.09), m["paperwhite"], bevel=0.02)
    for side in (-1, 1):
        for j in range(26):
            b.box("Cedar fence board", (side * 7.9, -6.8 + j * 0.67, 0.92), (0.10, 0.63, 1.9),
                  m["walnut"], bevel=0.012)  # fmt: skip
        for z in (0.45, 1.35):
            b.box("Fence support rail", (side * 7.81, 1.5, z), (0.12, 17, 0.10), m["maple"])
        b.box("Garden flowerbed soil", (side * 7.45, 1.0, 0.05), (0.48, 13, 0.12),
              surface("Garden dark soil", (69, 48, 30), 0.99, 90, 0.02))  # fmt: skip
        for j in range(17):
            x = side * 7.43
            y = -5.3 + j * 0.72
            for k in range(5):
                a = k * math.tau / 5
                at = (x + 0.16 * math.cos(a), y + 0.16 * math.sin(a), 0.20)
                leaf = b.sphere("Border plant leaf", at, 0.20, m["green"], scale=(0.4, 1, 0.20))
                leaf.rotation_euler.z = a
            col = [(184, 72, 97), (225, 199, 87), (179, 148, 198)][j % 3]
            b.sphere("Small garden flower", (x, y, 0.35), 0.075,
                     b.mat("Garden flower " + str(j % 3), col, 0.82))  # fmt: skip
    terracotta = surface("Terracotta garden pots", (158, 78, 44), 0.88, 85, 0.01)
    for x in (-3.35, 3.35):
        b.cyl("Patio terracotta planter", (x, 9.65, 0.40), 0.43, 0.78, terracotta)
        b.torus("Planter rolled rim", (x, 9.65, 0.80), 0.44, 0.055, terracotta)
        b.cyl("Dark planter soil", (x, 9.65, 0.78), 0.38, 0.05, m["walnut"])
        for j in range(12):
            a = j * math.tau / 12
            b.sphere("Planter leaves", (x + 0.27 * math.cos(a), 9.65 + 0.27 * math.sin(a), 1.01),
                     0.25, m["green"], scale=(0.4, 1, 0.22))  # fmt: skip
    for j in range(4):
        b.torus("Coiled garden hose", (5.9, 9.4, 0.085 + j * 0.04), 0.54 + j * 0.045, 0.036,
                m["green"])  # fmt: skip
    b.cyl("Garden hose brass connector", (6.6, 9.4, 0.12), 0.058, 0.22, m["brass"], axis="X")
    blue = surface("Blue sprinkler identification cap", (34, 73, 151), 0.44, 140, 0.004)
    parts: dict[str, list] = {}
    anchors: dict[str, tuple] = {}
    for e in dots:
        n = e.attrs["number"]
        x, y = xy(centers[n])
        obs = [
            b.cyl(f"Sprinkler recessed ground collar {n}", (x, y, 0.036), 0.34 * K, 0.06,
                  m["black"], vertices=64),
            b.cyl(f"Pop-up irrigation sprinkler barrel {n}", (x, y, 0.235), 0.22 * K, 0.42,
                  m["black_ptd"], vertices=48),
            b.cyl(f"Exposed sprinkler riser {n}", (x, y, 0.56), 0.10 * K, 0.29, m["steel"],
                  vertices=48),
            b.cyl(f"Numbered rotary sprinkler head {n}", (x, y, 0.72), CAP_R, 0.10, blue,
                  vertices=64),
            b.torus(f"Sprinkler head molded seal {n}", (x, y, 0.72), 0.294 * K, 0.016 * K,
                    m["black"]),
        ]  # fmt: skip
        for j in range(16):
            t = j * math.tau / 16
            at = (x + 0.284 * K * math.cos(t), y + 0.284 * K * math.sin(t), 0.715)
            obs.append(b.box(f"Sprinkler adjustment grip {n}", at, (0.023 * K, 0.023 * K, 0.09),
                             m["black_ptd"], bevel=0.004))  # fmt: skip
        obs.append(b.text(f"White engraved sprinkler number {n}", str(n), (x, y, CAP_TOP),
                          DIGIT_SIZE, m["paperwhite"]))  # fmt: skip
        obs.append(b.cyl(f"Brass directional spray nozzle {n}", (x, y - 0.29 * K, 0.725),
                         0.050 * K, 0.22, m["brass"], axis="Y"))  # fmt: skip
        obs.append(b.cyl(f"Dark sprinkler nozzle aperture {n}", (x, y - 0.29 * K - 0.119, 0.725),
                         0.025 * K, 0.009, m["black"], axis="Y"))  # fmt: skip
        parts[e.id] = obs
        anchors[e.id] = (x, y, CAP_TOP)
    red = b.mat("Irrigation-route annotation red", (226, 28, 22), 0.55, emission=0.28)
    all_c = list(centers.values())
    for e in rec.entities:
        if e.kind != "route_line":
            continue
        s, t = e.attrs["start"], e.attrs["end"]
        aa, bb = xy(centers[s]), xy(centers[t])
        line = b.tube(f"Numbered irrigation planning route {s}-{t}",
                      [(*aa, LINE_Z), (*bb, LINE_Z)], LINE_R, red)  # fmt: skip
        r = e.attrs["reveal"]
        api.set_visible(line, False, 1)
        api.set_visible(line, True, r + 1)
        parts[e.id] = [line]
        u = segment_anchor_t(centers[s], centers[t], all_c)
        anchors[e.id] = (aa[0] + (bb[0] - aa[0]) * u, aa[1] + (bb[1] - aa[1]) * u, LINE_Z)
    audit = dict(
        perspective_elevation=55,
        outdoor_landscape=True,
        frame_cache="all",
        _parts=parts,
        _anchors=anchors,
    )
    return BOUNDS, audit, "farmland_overcast_2k.hdr", 0.8


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    c = review.card(CARD)
    holder: dict = {}

    def builder(P, m, api):
        out = scene(rec, ctx, m, api)
        holder.update(out[1])
        return out

    saved = rbi.BUILDERS[c["review_scene"]]
    rbi.BUILDERS[c["review_scene"]] = builder
    try:
        cam, audit = review.build({"family": rec.family, "frames": rec.frames}, c)
    finally:
        rbi.BUILDERS[c["review_scene"]] = saved
    parts, anchors = holder["_parts"], holder["_anchors"]
    for k in ("_parts", "_anchors"):
        audit.pop(k, None)
    sun = bpy.data.objects.get("Afternoon sunlight")
    if sun is not None:
        sun.rotation_euler.z += math.radians(ctx.rng("sun").uniform(-8, 8))
    reveals = sorted(e.attrs["reveal"] for e in rec.entities if e.kind == "route_line")

    def state_key(f: int) -> str:
        return str(sum(f >= r for r in reveals))

    return Built(
        camera=cam,
        entity_objects=parts,
        anchors={k: (lambda f, p=p: p) for k, p in anchors.items()},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        state_key=state_key,
        audit={
            "card": CARD,
            "identity_entities": [],
            "outdoor_landscape": True,
        },
    )
