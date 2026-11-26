"""O-33 training design: the eval lighting showroom (card ``O-33-S1``, ``counting_lights``).

Transferred: the eval builder ``review_continued.counting_lights`` - a warm plaster
showroom wall seen straight on (90 deg camera), frosted wall lamps in brass trims with two
bezel screws, tinted lenses lit softly, a black count display - run through :mod:`.review`
with the eval card's camera fill and lights. The construction is copied here
(``scene``) because the eval builder read its lamps from objects recovered from the five
bench videos (``initial_objects`` with ``area > 150``) and the count onsets from yellow
pixels of those videos.

Generalised: lamps come from the record (2-10 per clip, positions and colours from the
parameters); the lens takes the object's shape (round, square, triangular, five-point
star) instead of a disc for every object.

Deviations for the eval's open flags and confirmed defects (D5, checked on r2 frames):

* ``render_attribute_mismatch`` (O-33 00001, 00003, 00004): every object was a round
  lamp even when the source drew squares or stars. Lenses and trims now follow the
  source shape;
* the eval lit the whole lens warm yellow (252, 212, 85) for the rest of the clip; an
  orange lamp (255, 200, 100) then does not change at all (r2 00000: the peach lamps look
  identical before and after their count). The source highlights the object's BORDER, for
  5 frames, one object at a time; here the lamp's trim lights yellow for exactly its
  record window (a separate glow ring, hidden outside the window);
* ``gt_extra_marks``: the eval printed a running count number on every lamp and a running
  TOTAL that the source and the v8 prompt do not have (and the numbers were ~6 px tall at
  512^2). Removed. The display is present and dark from frame 0 and shows "Count: N" from
  the record's count frame, as the source's caption;
* the display sat at y -5.55, inside the area training lamps occupy (centres reach canvas
  y 974); it now sits below the canvas area (y -6.75) and the camera bounds include it.

Framing: lamp size is ``72 + 0.56 (size - 50)`` source px (sizes 50-100 -> 72-100) so the
smallest lamp spans at least 24 px at 512^2; centres are at least 140 px apart, so two
100 px lamps still leave 40 px of wall between them. Lamp size carries nothing in this task.

Colour: Standard view at ``EXPOSURE_EV`` with matte, faintly emissive lenses (lens =
identity part). o33-probe1 (-1.0 EV, lens emission 0.7 as the eval) clipped the bright
tints toward 255 by position under the softbox (one paint rendered chroma 0.04-0.08 apart,
orange read yellow) and the per-channel plaster jitter tinted walls pink or green; v2 uses
-1.5 EV, emission 0.25, one brightness factor for the plaster, a dark bronze trim (the
eval copper read as a yellow rim, too close to the lit highlight) and a brighter, wider
highlight glow.
"""

from __future__ import annotations

import math

import bpy
import kits as K
import render_designs as b
import review_continued as rcont
from review_objects import S, surface, xy

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-33"
VERSION = "o33-v3"
CARD = "O-33-S1"
EXPOSURE_EV = -1.5
LENS_Z = 0.20
LENS_T = 0.03
TRIM_W = 0.09
GLOW_W = 0.12
DISPLAY = (0.0, -6.75)
BOUNDS = (-6.25, -7.3, 6.25, 6.25, 0.3)
CIRCLE_N = 48
# Plaster albedo: the eval (192, 184, 168) under AgX read light; at -1.5 EV Standard it read
# a dull grey-brown (o33-probe2), so the albedo is raised to keep the eval's light wall.
PLASTER = (228, 220, 204)
PROMPT_RULES = [
    (
        "The scene displays various geometric objects scattered across the image.",
        "The scene displays various shaped wall lamps scattered across a showroom wall.",
    ),
    ("count all visible objects in the scene", "count all visible wall lamps in the scene"),
    (
        "Count each object exactly once, highlighting its border when counting that object.",
        "Count each lamp exactly once, lighting its border trim when counting that lamp.",
    ),
    (
        "display 'Count: N' in the center of the image",
        "display 'Count: N' on the count display below the lamps",
    ),
    ("total number of objects found", "total number of lamps found"),
]


def lamp_size(size: float) -> float:
    """Rendered lamp size (source px) for a source ``size`` of 50-100."""
    return 72.0 + 0.56 * (size - 50.0)


def outline_world(e, size_px: float) -> list[tuple[float, float]]:
    """Lamp outline of record entity ``e`` at ``size_px`` (world units, x right, y up,
    centred, counter-clockwise). Non-circles scale the record's own outline (canvas px)."""
    if e.geom.type == "circle":
        r = size_px / 2
        pts = [
            (r * math.cos(math.tau * j / CIRCLE_N), -r * math.sin(math.tau * j / CIRCLE_N))
            for j in range(CIRCLE_N)
        ]
    else:
        k = size_px / e.attrs["size"]
        pts = [(x * k, y * k) for x, y in e.geom.params["points"]]
    w = [(x * S, -y * S) for x, y in pts]
    area = sum(w[i][0] * w[i - 1][1] - w[i - 1][0] * w[i][1] for i in range(len(w)))
    return w if area < 0 else w[::-1]


def offset(pts: list[tuple[float, float]], d: float) -> list[tuple[float, float]]:
    """Offset a counter-clockwise polygon outward by ``d`` (mitred, mitre capped at 3 d)."""
    n = len(pts)
    out = []
    for i in range(n):
        p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % n]
        n1 = _normal(p0, p1)
        n2 = _normal(p1, p2)
        bx, by = n1[0] + n2[0], n1[1] + n2[1]
        bl = math.hypot(bx, by) or 1.0
        cos_half = max((bx * n1[0] + by * n1[1]) / bl, 1 / 3)
        k = d / cos_half
        out.append((p1[0] + bx / bl * k, p1[1] + by / bl * k))
    return out


def _normal(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy)
    return (dy / L, -dx / L)  # outward for a counter-clockwise loop


def ring(name, outer, inner, z0, z1, material):
    """A flat band between two loops of equal length, ``z0``..``z1`` thick."""
    n = len(outer)
    loops = [
        [(x, y, z0) for x, y in outer],
        [(x, y, z1) for x, y in outer],
        [(x, y, z1) for x, y in inner],
        [(x, y, z0) for x, y in inner],
    ]
    verts = [v for loop in loops for v in loop]
    faces = []
    for i in range(4):
        base, nxt = i * n, ((i + 1) % 4) * n
        faces += [(base + j, base + (j + 1) % n, nxt + (j + 1) % n, nxt + j) for j in range(n)]
    return b.mesh(name, verts, faces, material)


def scene(rec: TaskRecord, ctx: DesignContext, m: dict, api) -> tuple:
    """The showroom wall, one lamp per record object, the count display."""
    rng = ctx.rng("o33")
    gain = 1 + rng.uniform(-0.04, 0.04)  # one factor: brightness only, never a hue shift
    tone = [round(v * gain) for v in PLASTER]
    b.box("Warm plaster lighting showroom wall", (0, -0.6, -0.13), (16, 16.4, 0.26),
          surface("Warm plaster", tuple(tone), 0.9, 45, 0.015), bevel=0.02)  # fmt: skip
    cf = rec.scene["count_frame"]
    parts: dict[str, list] = {}
    lenses: dict[str, list] = {}
    glows: dict[str, list] = {}
    anchors: dict[str, tuple] = {}
    objs = [e for e in rec.entities if e.kind == "counted_object"]
    bronze = b.mat("Dark bronze lamp trim", (96, 70, 42), 0.38, metal=0.8)
    glow_mat = b.mat("Lit lamp trim LED yellow", (255, 205, 0), 0.4, emission=10.0)
    for e in objs:
        k = e.attrs["order"]
        s0 = e.state(0)
        x, y = xy((s0["x"], s0["y"]))
        size = lamp_size(e.attrs["size"])
        lens_pts = [(x + px, y + py) for px, py in outline_world(e, size)]
        trim_pts = offset(lens_pts, TRIM_W)
        glow_in = offset(lens_pts, 0.005)
        glow_out = offset(lens_pts, GLOW_W)
        lens_mat = b.mat(f"Frosted lamp lens {k} {tuple(e.color)}", tuple(e.color), 0.6,
                         emission=0.25)  # fmt: skip
        lens = K.prism(f"Frosted wall lamp lens {k}", lens_pts, 0.0, LENS_Z + LENS_T, lens_mat)
        trim = ring(f"Bronze wall lamp trim {k}", trim_pts, lens_pts, 0.0, LENS_Z + 0.02,
                    bronze)  # fmt: skip
        screws = []
        for j in (0, len(trim_pts) // 2):
            px = (trim_pts[j][0] + lens_pts[j][0]) / 2
            py = (trim_pts[j][1] + lens_pts[j][1]) / 2
            screws.append(b.cyl(f"Lamp trim screw {k}", (px, py, LENS_Z + 0.03), 0.018, 0.02,
                                m["steel"]))  # fmt: skip
        glow = ring(f"Lit trim glow {k}", glow_out, glow_in, LENS_Z + 0.025, LENS_Z + 0.04,
                    glow_mat)  # fmt: skip
        a, bwin = rec.entity(f"highlight_{k}").attrs["window"]
        api.set_visible(glow, False, 1)
        api.set_visible(glow, True, a + 1)
        api.set_visible(glow, False, bwin + 1)
        parts[e.id] = [lens, trim, *screws]
        lenses[e.id] = [lens]
        glows[f"highlight_{k}"] = [glow]
        anchors[e.id] = (x, y, LENS_Z + LENS_T)
        # A point on the glow band: midway across it, at the middle of the first edge.
        nx, ny = _normal(lens_pts[0], lens_pts[1])
        mid = (0.005 + GLOW_W) / 2
        mx = (lens_pts[0][0] + lens_pts[1][0]) / 2 + nx * mid
        my = (lens_pts[0][1] + lens_pts[1][1]) / 2 + ny * mid
        anchors[f"highlight_{k}"] = (mx, my, LENS_Z + 0.04)
    dx, dy = DISPLAY
    b.box("Showroom count display housing", (dx, dy, 0.08), (5.2, 0.95, 0.16), m["black_ptd"],
          bevel=0.05)  # fmt: skip
    b.box("Count display dark glass", (dx, dy, 0.165), (4.9, 0.72, 0.01),
          b.mat("Count display smoked glass", (22, 24, 26), 0.25), bevel=0)  # fmt: skip
    ink = b.mat("Count display lit digits", (236, 240, 232), 0.5, emission=2.0)
    txt = b.text("Count display reading", rec.entity("caption").attrs["text"],
                 (dx, dy, 0.175), 0.48, ink)  # fmt: skip
    api.set_visible(txt, False, 1)
    api.set_visible(txt, True, cf + 1)
    parts["caption"] = [txt]
    anchors["caption"] = (dx, dy, 0.175)
    audit = {
        "camera_plane": "top",  # the eval's orthographic top camera (``result``)
        "frame_cache": "all",
        "_parts": parts,
        "_lenses": lenses,
        "_glows": glows,
        "_anchors": anchors,
    }
    return BOUNDS, audit, "art_studio_2k.hdr", 0.65


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    c = review.card(CARD)
    holder: dict = {}

    def builder(P, m, api):
        out = scene(rec, ctx, m, api)
        holder.update(out[1])
        return out

    saved = rcont.BUILDERS[c["review_scene"]]
    rcont.BUILDERS[c["review_scene"]] = builder
    try:
        cam, audit = review.build({"family": rec.family, "frames": rec.frames}, c)
    finally:
        rcont.BUILDERS[c["review_scene"]] = saved
    sc = bpy.context.scene
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = EXPOSURE_EV
    parts, lenses, glows, anchors = (holder[k] for k in ("_parts", "_lenses", "_glows",
                                                         "_anchors"))  # fmt: skip
    for k in ("_parts", "_lenses", "_glows", "_anchors"):
        audit.pop(k, None)
    objs = [e.id for e in rec.entities if e.kind == "counted_object"]
    cf = rec.scene["count_frame"]
    windows = {
        e.attrs["of"]: e.attrs["window"] for e in rec.entities if e.kind == "count_highlight"
    }

    def state_key(f: int) -> str:
        lit = [o for o, (a, bw) in windows.items() if a <= f < bw]
        return f"{lit}:{f >= cf}"

    return Built(
        camera=cam,
        entity_objects={**parts, **glows},
        anchors={k: (lambda f, p=p: p) for k, p in anchors.items()},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=lenses,
        state_key=state_key,
        audit={
            "card": CARD,
            "identity_entities": objs,
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
        },
    )
