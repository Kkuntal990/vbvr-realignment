"""O-14 training design: the eval projected tailoring-pattern analogy (card ``O-14-S1``).

Transferred: the eval builder ``review_pattern_projection.scene``
(``tailoring_pattern_projection``): maple cutting table, uncut linen sheet with selvages,
fabric roll, studio wall, the white pattern projector on its tilt foot, sewing machine,
steel ruler, dressmaker's scissors; coloured templates projected as light on the linen in
two rows of three, DESIGN / CHANGE SCALE / MATCH THE STENCIL labels, dark arrows between the
columns, a taped DESTINATION frame around the answer; 59 deg perspective camera and the eval
lights. The construction code is copied here (``scene``) because the eval builder read its
shapes and style rules from per-sample tables (``review_analogy_profiles.shapes`` /
``styles`` indexed by sample number), and run through :mod:`.review`.

Generalised: templates come from the record (all 20 symbols, the six scales, the four
styles; ``scene["templates"]``, the resizing middle template per frame in
``scene["e_frames"]``); size is source px x 0.019 (the eval used 0.018 on bench shapes of up
to 229 px; training shapes run 61-272 px); outline rings are true insets of the outline,
1.5 x the source stroke (3 / 6 / 9 px), so thin / outline / thick stay apart at 512^2; the
reveal timing is the record's (E from 20, resizing to 44; F filled from 45, ``style_to`` from
57, a filled target shown as a thin outline until 70), switched like a projector, not
cross-faded over 24 frames.

Deviations for the eval's open flags (D5, all confirmed on the r2 frames):

* ``render_extra_cue`` (O-14 00000-00004): the cut linen pieces under every template were
  present from frame 0 at the answer's size in the empty E and F slots. They are replaced
  by identical blank calico swatches, pinned at the corners, under all six templates, so
  an empty slot shows nothing about the answer;
* ``render_attribute_mismatch`` (00000-00004): the pieces were tinted with the template
  colour, so every outline read as a pale filled shape. The swatches are untinted; only the
  projected light carries colour, so an outline is a coloured ring on plain cloth;
* the resizing template keeps its stroke weight (per-frame geometry) instead of being a
  scaled object whose rim scaled with it; the pattern weights at the template centres are
  dropped (they covered small templates).

Framing (o14-probe2: tiny templates in the far row spanned 18-22 px at 512^2, under the
verifier's 24 px floor): size 0.019 per px (was 0.0152), the camera bounds cropped to the
linen and the front of the props (x +-7.9, y -5.7..8.4; eval +-8.65, -6.25..9.35);
swatches 4.6 x 3.9. The 272 px huge rectangle (5.2 world) now reaches past its swatch and
under the arrows.

v4 (bulk1 pilot, 21 of 200 clips failed; all numbers below from a pixel-centre replica of
the mask pass over the 200 pilot records, which reproduces the o14-probe3 masks exactly):

* ``visible`` (7 clips, tiny hearts 20-23 px, tiny rhombi 23 px in the far row): the
  camera fit used bounds 2.4 high, so the near corners at that height, where nothing
  stands, set the frame width and 47 px a side were empty. The fit now uses the table
  plane (bounds top 0.3; the props behind still show, the projector ~67 px from the top),
  and the elevation is 76 deg (was 64) so the far row is barely foreshortened. The heart is
  the only symbol the generator draws well inside its scale box (43 x 46 px of a 61 px tiny
  box, every other symbol >= 58 px), so it alone is drawn x ``SYMBOL_GAIN`` 1.2 about its
  own bounding-box centre, at every scale (``gained``): cell positions, where the heart
  sits in its cell, the scale ratios inside a row and the 1:2:3 ring weights are unchanged.
  (About the cell centre instead, x 1.25, o14-probe4 = an intermediate v3, the generator's
  low-drawn heart pushed a huge heart's tip onto the row label; about its own centre a huge
  heart, 163 x 175 px, ends 0.09 world above it.) Every symbol at tiny now spans >= 28 px
  in every cell (was 20);
* ``identity`` same paint (14 clips): (1) an outline ring (6 px) in the far row was
  2.5-2.8 px wide, the verifier's 3 x 3 erosion left < 10 px of it and it fell back to the
  edge pixels, which the pixel filter mixes with the calico (chroma 0.04-0.13 off). At the
  new framing every outline ring keeps >= 11 eroded px (all symbols, scales and cells; was
  0-9 on 38 pilot cells). (2) The templates were lit paint (diffuse + 0.6 emission) under a
  softbox above the bottom-centre cell, so E rendered x1.1-1.2 brighter than the rest and
  a saturated colour clipped there ((255, 69, 0) read as orange-yellow on E only). Projected
  light is now a pure emission (no diffuse, no specular) at ``LIGHT_STRENGTH``, so one
  record colour renders identically in every cell, at ~0.95 x the record value (no channel
  clips). Thin-ring cells stay out of the identity entities (a ~1.6 px ring is below the
  verifier's colour sampling).
"""

from __future__ import annotations

import json

import bpy
import render_designs as b
import review_pattern_projection as rpp
from mathutils import Vector
from mathutils import geometry as mg
from review_objects import surface

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-14"
VERSION = "o14-v4"
CARD = "O-14-S1"
S = 0.019  # world units per source px
ELEVATION = 76
# Camera fit to the table plane (top 0.3): with top 2.4 the empty near corners at that
# height set the frame width (v2).
BOUNDS = (-7.9, -5.7, 7.9, 8.4, 0.3)
# The generator's heart is 43 x 46 px in a 61 px tiny box (every other symbol >= 58 px);
# it alone is drawn larger (about its own centre, at every scale) so a tiny heart spans
# >= 24 px at 512^2.
SYMBOL_GAIN = {"heart": 1.2}
COL_X = {0: -5.15, 1: 0.0, 2: 5.15}
ROW_Y = {0: 3.2, 1: -3.0}
SWATCH = (4.6, 3.9)
LIGHT_Z = 0.062
# Pure-emission projected light: display = sRGB(record_linear x LIGHT_STRENGTH x 2^EXPOSURE_EV)
# = ~0.95 x the record value, the same in every cell whatever the room light.
LIGHT_STRENGTH = 1.8
EXPOSURE_EV = -1.0
LABELS = ("DESIGN", "CHANGE SCALE", "MATCH THE STENCIL")
# One rule list per v8 template (3 templates over all 10,000 prompts).
PROMPT_RULES = [
    [
        (
            "Complete the analogy by revealing the shape",
            "Complete the analogy of pattern templates projected onto the linen on the tailoring "
            "table by revealing the template",
        ),
    ],
    [
        (
            "transformation to the second row, revealing the shape",
            "transformation to the second row of pattern templates projected onto the linen on the "
            "tailoring table, revealing the template",
        ),
    ],
]


def natural_prompt(text: str) -> str:
    """The v8 prompt with its template's rules applied (refuses unknown templates)."""
    for rules in PROMPT_RULES:
        if rules[0][0] in text:
            return phrase_map(text, rules)
    raise ValueError(f"no O-14 prompt template matches: {text!r}")


def world(pts: list[list[float]]) -> list[tuple[float, float]]:
    """Source px (centre-relative, y down) -> cell-local world xy."""
    return [(x * S, -y * S) for x, y in pts]


def gained(t: dict, symbol: str) -> dict:
    """Record template ``t`` scaled by the symbol's ``SYMBOL_GAIN`` about its own
    bounding-box centre (source px), so the shape stays where the record draws it."""
    g = SYMBOL_GAIN.get(symbol, 1.0)
    if g == 1.0:
        return t
    pts = [p for c in t["fill"] for p in c] if "fill" in t else [
        p for lp in t["loops"] for p in lp["outer"]
    ]  # fmt: skip
    cx = (min(p[0] for p in pts) + max(p[0] for p in pts)) / 2
    cy = (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2

    def f(loop: list) -> list[list[float]]:
        return [[cx + (x - cx) * g, cy + (y - cy) * g] for x, y in loop]

    if "fill" in t:
        return {"fill": [f(c) for c in t["fill"]]}
    return {"loops": [{"outer": f(lp["outer"]), "holes": [f(h) for h in lp["holes"]]}
                      for lp in t["loops"]]}  # fmt: skip


def projected_light(rgb: list[int]):
    """Pure-emission material for projected template light of record colour ``rgb``.

    No diffuse or specular term, so the room lighting cannot shift one cell's colour
    relative to another (v2's lit paint rendered the bottom-centre cell x1.2 brighter).
    """
    mat = bpy.data.materials.new("Projected template emission " + str(tuple(rgb)))
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    for n in list(nodes):
        nodes.remove(n)
    em = nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = b.rgba(rgb)
    em.inputs["Strength"].default_value = LIGHT_STRENGTH
    out = nodes.new("ShaderNodeOutputMaterial")
    links.new(em.outputs["Emission"], out.inputs["Surface"])
    mat.cycles.emission_sampling = "NONE"  # seen by the camera; not a light on the props
    return mat


def flat(name: str, outer, holes, z: float, material, parent):
    """A flat face of ``outer`` minus ``holes`` (world xy loops) at height ``z``."""
    loops = [lp for lp in [outer, *holes] if len(lp) >= 3]
    pts = [p for lp in loops for p in lp]
    tris = mg.tessellate_polygon([[Vector((x, y, 0.0)) for x, y in lp] for lp in loops])
    faces = []
    for a, bb, c in tris:
        (x0, y0), (x1, y1), (x2, y2) = pts[a], pts[bb], pts[c]
        up = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0) > 0
        faces.append((a, bb, c) if up else (a, c, bb))
    return b.mesh(name, [(x, y, z) for x, y in pts], faces, material, parent)


def light(name: str, t: dict, material, parent) -> list:
    """The projected template ``t`` (a record template) as flat light meshes."""
    if "fill" in t:
        return [flat(name, world(c), [], LIGHT_Z, material, parent) for c in t["fill"]]
    return [
        flat(name, world(lp["outer"]), [world(h) for h in lp["holes"]], LIGHT_Z + 0.001 * i,
             material, parent)
        for i, lp in enumerate(t["loops"])
    ]  # fmt: skip


def top_point(t: dict) -> tuple[float, float]:
    """The right-most outline vertex of a template (source px): the verifier's rightward
    shift control then always leaves the template (a top-left anchor can land on its own
    top edge, o13-probe1)."""
    pts = [p for c in t["fill"] for p in c] if "fill" in t else t["loops"][0]["outer"]
    return tuple(max(pts, key=lambda q: (q[0], -abs(q[1]))))  # type: ignore[return-value]


def scene(rec: TaskRecord, m: dict, api) -> tuple:
    """The eval projection scene for one record (copied construction, record inputs)."""
    # ---- environment: unchanged from the eval builder
    b.box("Tailors cutting worktable", (0, 0.5, -0.25), (20, 21, 0.50), m["maple"], bevel=0.08)
    linen = surface("Uncut natural linen fabric", (221, 220, 199), 0.98, 210, 0.004)
    b.box("Linen laid flat for projected pattern", (0, 0, 0.028), (16, 12, 0.045), linen,
          bevel=0.015)  # fmt: skip
    for x in (-7.9, 7.9):
        b.tube("Fabric selvage", [(x, -6, 0.055), (x, 6, 0.055)], 0.009, m["paperwhite"])
    b.cyl("Remaining linen on fabric roll", (0, 6.75, 0.43), 0.43, 12.8, linen, axis="X",
          vertices=64)  # fmt: skip
    for x in (-6.42, 6.42):
        b.cyl("Fabric roll cardboard core", (x, 6.75, 0.43), 0.16, 0.025, m["walnut"], axis="X")
    b.box("Patternmaking studio wall", (0, 10.7, 4.5), (30, 0.18, 10), m["cream_ptd"])
    projector = b.root("Pattern projector housing", (-6.9, 7.9, 1.18))
    b.box("White optical projector", (0, 0, 0), (2.3, 1.35, 0.72), m["cream_ptd"], projector,
          bevel=0.10)  # fmt: skip
    b.cyl("Projector lens barrel", (0.55, -0.72, -0.04), 0.29, 0.22, m["black_ptd"], projector,
          axis="Y", vertices=48)  # fmt: skip
    lens = b.mat("Blue-lit projector lens", (133, 181, 209), 0.12, emission=0.7)
    b.cyl("Projector front lens", (0.55, -0.848, -0.04), 0.23, 0.012, lens, projector, axis="Y",
          vertices=48)  # fmt: skip
    for i in range(9):
        b.box("Projector cooling slot", (-0.84 + i * 0.09, -0.688, 0.03), (0.025, 0.025, 0.36),
              m["black"], projector, bevel=0.006)  # fmt: skip
    b.box("Projector tilt foot", (-6.9, 7.8, 0.45), (1.45, 0.9, 0.50), m["black"], bevel=0.06)
    b.text("Projector studio label", "PATTERN / SCALE", (-6.9, 7.9, 1.55), 0.13, m["black"])
    b.box("Sewing machine plinth", (5.45, 8.0, 0.18), (3.0, 1.55, 0.36), m["cream_ptd"],
          bevel=0.07)  # fmt: skip
    b.box("Sewing machine upright", (6.20, 8.18, 1.05), (0.65, 1.1, 1.9), m["cream_ptd"],
          bevel=0.12)  # fmt: skip
    b.box("Sewing machine arm", (5.4, 8.18, 1.90), (2.0, 0.95, 0.55), m["cream_ptd"], bevel=0.13)
    b.box("Sewing machine needle head", (4.47, 8.15, 1.37), (0.40, 0.8, 0.92), m["cream_ptd"],
          bevel=0.08)  # fmt: skip
    b.cyl("Sewing needle", (4.47, 7.84, 0.64), 0.012, 0.50, m["steel"])
    b.box("Presser foot", (4.47, 7.80, 0.40), (0.28, 0.38, 0.055), m["steel"])
    b.cyl("Machine hand wheel", (6.60, 8.18, 1.40), 0.35, 0.18, m["black"], axis="X")
    b.cyl("Thread spool", (5.6, 8.18, 2.39), 0.18, 0.38, m["cream_ptd"])
    b.tube("Thread through guides", [(5.6, 8.18, 2.52), (4.64, 7.80, 2.12), (4.47, 7.8, 0.91)],
           0.009, m["paperwhite"])  # fmt: skip
    b.box("Steel fabric ruler", (8.35, 0, 0.06), (0.32, 9.0, 0.05), m["steel"], bevel=0.008)
    for i in range(80):
        b.box("Dressmaker ruler mark", (8.35, -4 + i * 0.10, 0.09),
              (0.25 if i % 10 == 0 else 0.11, 0.009, 0.003), m["black"], bevel=0)  # fmt: skip
    for x in (-2.4, -1.75):
        b.torus("Dressmaker scissors finger loop", (x, 8.5, 0.08), 0.27, 0.058, m["black"])
    b.tube("Steel scissors blade", [(-2.35, 8.25, 0.08), (-1.74, 6.96, 0.08)], 0.045, m["steel"])
    b.tube("Steel scissors blade", [(-1.82, 8.25, 0.11), (-2.30, 6.96, 0.11)], 0.045, m["steel"])
    b.cyl("Scissors hinge", (-2.10, 7.78, 0.15), 0.07, 0.07, m["brass"])

    # ---- six templates from the record
    rgb = list(rec.entity("cell_D").color)
    glow = projected_light(rgb)
    calico = surface("Blank calico pattern swatch", (238, 234, 222), 0.97, 200, 0.006)
    temps = rec.scene["templates"]
    parts: dict[str, list] = {}
    tops: dict[str, list[tuple[float, float]]] = {}
    roots: dict[tuple[int, int], bpy.types.Object] = {}
    for e in rec.entities:
        if e.kind != "analogy_shape":
            continue
        row, col = e.attrs["row"], e.attrs["col"]
        root = roots.get((row, col))
        if root is None:
            root = b.root(f"Projected light template {row}{col}", (COL_X[col], ROW_Y[row], 0))
            roots[(row, col)] = root
        shown = [s.get("visible", True) for s in e.track]
        sym = e.attrs["symbol"]
        if e.id == "cell_E":
            objs: list = []
            per_frame = [gained(t, sym) for t in rec.scene["e_frames"]]
            first = next(f for f, v in enumerate(shown) if v)
            tops[e.id] = []
            for k, t in enumerate(per_frame):
                made = light("Projected resizing template", t, glow, root)
                last = k == len(per_frame) - 1
                for f in range(rec.frames):
                    on = shown[f] and (f == first + k or (last and f >= first + k))
                    for ob in made:
                        api.set_visible(ob, on, f + 1)
                objs += made
            for f in range(rec.frames):
                k = min(max(f - first, 0), len(per_frame) - 1)
                tops[e.id].append(top_point(per_frame[k]))
        else:
            t = gained(temps[e.id], sym)
            objs = light("Projected template " + e.id, t, glow, root)
            for f in range(rec.frames):
                for ob in objs:
                    api.set_visible(ob, shown[f], f + 1)
            tops[e.id] = [top_point(t)] * rec.frames
        parts[e.id] = objs
    for row in (0, 1):
        for col in (0, 1, 2):
            x, y = COL_X[col], ROW_Y[row]
            b.box("Blank calico pattern swatch", (x, y, 0.052), (*SWATCH, 0.008), calico,
                  bevel=0.004)  # fmt: skip
            for sx in (-1, 1):
                for sy in (-1, 1):
                    px, py = x + sx * (SWATCH[0] / 2 - 0.16), y + sy * (SWATCH[1] / 2 - 0.16)
                    b.cyl("Dressmaker pin shaft", (px, py, 0.060), 0.012, 0.012, m["steel"])
                    b.cyl("Dressmaker pin head", (px, py, 0.085), 0.055, 0.05, m["brass"])
            b.text("Pattern study label", LABELS[col], (x, y - 2.30, 0.058), 0.26, m["black_ptd"])
    for y in (3.2, -3.0):
        for x in (-2.55, 2.55):
            b.box("Arrow track", (x - 0.05, y, 0.065), (0.86, 0.10, 0.02), m["black_ptd"],
                  bevel=0.01)  # fmt: skip
            b.mesh("Pattern arrow head", [(x + 0.62, y, 0.070), (x + 0.22, y + 0.30, 0.070),
                                          (x + 0.22, y - 0.30, 0.070)], [(0, 1, 2)],
                   m["black_ptd"])  # fmt: skip
            b.mesh("Pattern arrow head shadowline", [(x + 0.62, y, 0.058),
                                                     (x + 0.22, y + 0.30, 0.058),
                                                     (x + 0.22, y - 0.30, 0.058)], [(0, 1, 2)],
                   m["steel"])  # fmt: skip
    ax, ay = COL_X[2], ROW_Y[1]
    tape = surface("Marking tape", (228, 186, 54), 0.72, 140, 0.004)
    for dx, dy, w, h in ((0, 2.1, 4.9, 0.10), (0, -2.1, 4.9, 0.10), (-2.45, 0, 0.10, 4.3),
                         (2.45, 0, 0.10, 4.3)):  # fmt: skip
        b.box("Destination tape", (ax + dx, ay + dy, 0.050), (w, h, 0.016), tape, bevel=0)
    b.text("Destination call", "DESTINATION", (ax, ay + 2.4, 0.056), 0.24,
           surface("Destination ink", (196, 132, 20), 0.6, 120, 0.002))  # fmt: skip
    audit = {
        "perspective_elevation": ELEVATION,
        "frame_cache": "all",
        "_parts": parts,
        "_tops": tops,
    }
    return BOUNDS, audit, "art_studio_2k.hdr", 0.40


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    c = review.card(CARD)
    holder: dict = {}

    def builder(P, m, api):
        out = scene(rec, m, api)
        holder.update(out[1])
        return out

    saved = rpp.BUILDERS[c["review_scene"]]
    rpp.BUILDERS[c["review_scene"]] = builder
    try:
        cam, audit = review.build({"family": rec.family, "frames": rec.frames}, c)
    finally:
        rpp.BUILDERS[c["review_scene"]] = saved
    parts, tops = holder["_parts"], holder["_tops"]
    # Colour: Standard view at -1.0 EV (the O-12 / O-13 fix; AgX washed one paint out
    # unevenly across thin rings and filled templates); the templates are pure emission.
    sc = bpy.context.scene
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = EXPOSURE_EV
    for k in ("_parts", "_tops"):
        audit.pop(k, None)
    shapes = [e.id for e in rec.entities if e.kind == "analogy_shape"]

    def anchor(eid: str):
        e = rec.entity(eid)
        x0, y0 = COL_X[e.attrs["col"]], ROW_Y[e.attrs["row"]]

        def fn(f: int) -> tuple[float, float, float]:
            tx, ty = tops[eid][min(f, rec.frames - 1)]
            return (x0 + tx * S, y0 - ty * S, LIGHT_Z)

        return fn

    def state_key(f: int) -> str:
        vis = [k for k in shapes if rec.entity(k).track[f].get("visible", True)]
        e = rec.entity("cell_E")
        first = next(g for g, s in enumerate(e.track) if s.get("visible"))
        k = min(max(f - first, 0), len(rec.scene["e_frames"]) - 1)
        return json.dumps([vis, k])

    return Built(
        camera=cam,
        entity_objects={k: parts[k] for k in shapes},
        anchors={k: anchor(k) for k in shapes},
        prompt=natural_prompt(rec.prompt),
        identity_objects={k: list(parts[k]) for k in shapes},
        state_key=state_key,
        audit={
            "card": CARD,
            # Thin-outline cells carry the paint only on a ~2 px ring, below what the identity
            # sampler (3 x 3 eroded mask) can measure; it mixes with what lies beside it
            # (o13-probe2: chroma 0.04-0.11 off on every thin cell, 0 on the others).
            "identity_entities": [
                k for k in shapes if rec.entity(k).attrs["style"] != "thin_outline"
            ],
            "camera_elevation": ELEVATION,
            "scale_world_per_px": S,
            "symbol_gain": SYMBOL_GAIN,
            "light_strength": LIGHT_STRENGTH,
        },
    )
