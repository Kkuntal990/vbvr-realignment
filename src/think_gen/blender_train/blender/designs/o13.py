"""O-13 training design: the eval leather cutting-die analogy (card ``O-13-S1``).

Transferred: the eval builder ``review_die_studio.scene`` (``leather_cutting_die_analogy``):
maple leather bench and cutting mat, hide roll, mallet, ruler, awl block, thread spools,
mug, strop and offcuts; six walnut presentation boards with cork backing, each carrying a
hollow steel cutting die with knurled grip bands and a coloured protective lip (thin or
thick as the source outline), a dyed leather insert pressed into the die for the filled
style; chalk arrows between the columns; rails beside the right column, whose boards slide
by the source displacement; 55 deg perspective camera, the eval lights. The construction
code is copied here (``scene``) because the eval builder read every input it generalises
from a per-sample table, and run through :mod:`.review` (camera, studio lighting).

Generalised (the eval indexed ``review_analogy_profiles.shapes`` / ``styles`` by sample
number and recovered states from the five bench videos):

* die outlines come from the record (``scene["profiles"]``, all 20 symbols): the union
  outline, the crescent's two circles as nested dies; walls, lips and the insert are true
  insets of the outline (``o13.DIE_INSETS``) instead of the eval's scaling about the box
  centre, which crosses itself on L, T and arrow shapes;
* three lip weights, 0.05 / 0.10 / 0.15 for thin / outline / thick (the source's 1:2:3;
  the eval had two, so ``outline`` and ``thick_outline`` were indistinguishable);
* per-frame style, birth and position come from the record timing (E filled from 12 and
  ``style_to`` from 22; F from 32, sliding to its shift by 51; a filled target shows the
  thin lip until 52);
* shape size: source px x 0.015 (the eval's 0.02 x 0.75; bench shapes were 104 px, training
  shapes 160 px, and the 225 px rectangle must fit its 4.03 board); the slide is the same
  0.015 per px, so the displacement keeps its source proportion to the shape (the eval used
  12/1024 per px, 59 % of it).

Deviations, each for the verifier or a confirmed defect:

* a new board lands on the source's birth frame (lowered over the two frames before it)
  instead of starting to lower there, so key frames show it settled;
* each record phase of a board (E filled / E target, F thin / F filled) has its own lip and
  insert objects; these colour-carrying parts are the entity masks, the steel and the board
  are props;
* no "?" (the eval had none either);
* colour (probe o13-probe1, identity failures on 5 of 8): lips and inserts share one matte
  paint (the eval's glossy lip and pale leather insert of one colour rendered 0.04-0.075
  apart in chroma), under the Standard view at -1.4 EV (-1.0 still clipped the red channel of the
  palette's (255, 69, 0) on the brighter bottom row, o13-probe3) with the softbox centred over the
  boards (the O-12 lighting fix); thin-lip cells are not identity entities (their ~2 px lip
  is below the verifier's colour sampling, o13-probe2);
* anchors sit on the right-most outer vertex (a top-left anchor let the verifier's shift
  control land on the die's own top lip).
"""

from __future__ import annotations

import json

import bmesh
import bpy
import kits as K
import render_designs as b
import review_die_studio as rds
from mathutils import Vector
from mathutils import geometry as mg
from review_kitchen_motion import smooth
from review_objects import surface

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-13"
VERSION = "o13-v4"
CARD = "O-13-S1"
S = 0.015  # world units per source px
EXPOSURE_EV = -1.4
COL_X = {0: -4.65, 1: 0.0, 2: 4.65}
ROW_Y = {0: 3.55, 1: -2.85}
ROW_SRC_Y = {0: 341, 1: 682}
LIP_LOW, LIP_HIGH = 1.13, 1.20
STEEL_LOW, STEEL_HIGH = 0.233, 1.16
LIFT = 1.2  # height a board is lowered from
PROMPT_RULES = [
    (
        "with two rows of shapes and arrows.",
        "with two rows of steel cutting dies on wooden boards, chalk arrows between them, on a "
        "leather-craft bench.",
    ),
    ("undergoes a two-step transformation", "die undergoes a two-step transformation"),
    ("starts in the same style", "die starts in the same style"),
]


def world(pts: list[list[float]]) -> list[tuple[float, float]]:
    """Source px (centre-relative, y down) -> board-local world xy."""
    return [(x * S, -y * S) for x, y in pts]


def region(name: str, outer, holes, low: float, high: float, material, parent):
    """A closed extrusion of ``outer`` minus ``holes`` (world xy loops)."""
    loops = [lp for lp in [outer, *holes] if len(lp) >= 3]
    flat = [p for lp in loops for p in lp]
    tris = mg.tessellate_polygon([[Vector((x, y, 0.0)) for x, y in lp] for lp in loops])
    n = len(flat)
    verts = [(x, y, low) for x, y in flat] + [(x, y, high) for x, y in flat]
    faces = [(c, bb, a) for a, bb, c in tris] + [(a + n, bb + n, c + n) for a, bb, c in tris]
    o = 0
    for lp in loops:
        m = len(lp)
        faces += [(o + i, o + (i + 1) % m, o + (i + 1) % m + n, o + i + n) for i in range(m)]
        o += m
    ob = b.mesh(name, verts, faces, material, parent)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def board_phases(rec: TaskRecord) -> dict[tuple[int, int], list[dict]]:
    """Per board (row, col): the record entities that draw it, with style and frames."""
    out: dict[tuple[int, int], list[dict]] = {}
    for e in rec.entities:
        if e.kind != "analogy_shape":
            continue
        shown = [f for f, s in enumerate(e.track) if s.get("visible", True)]
        out.setdefault((e.attrs["row"], e.attrs["col"]), []).append(
            {"id": e.id, "style": e.attrs["style"], "shown": set(shown), "first": shown[0]}
        )
    for v in out.values():
        v.sort(key=lambda p: p["first"])
    return out


def scene(rec: TaskRecord, m: dict, api) -> tuple:
    """The eval die-studio scene for one record (copied construction, record inputs)."""
    # ---- environment: unchanged from the eval builder
    b.box("Leatherworking maple bench", (0, 0, -0.24), (21, 22, 0.48), m["maple"], bevel=0.08)
    b.box("Leather studio plaster wall", (0, 11, 4), (30, 0.2, 9), m["cream_ptd"])
    leather = surface("Supple vegetable-tanned leather", (151, 95, 49), 0.82, 130, 0.010)
    b.box("Leather cutting mat", (0, 0, 0.017), (14.7, 14.8, 0.034),
          surface("Worn cutting board", (100, 126, 113), 0.89, 120, 0.004), bevel=0.04)  # fmt: skip
    b.cyl("Rolled leather hide", (-4, 8.4, 0.54), 0.53, 3.5, leather, axis="X")
    for x in (-5.76, -2.24):
        b.cyl("Leather roll hollow core", (x, 8.4, 0.54), 0.19, 0.014, m["walnut"], axis="X")
    b.box("Loose leather hide", (1.1, 8.5, 0.045), (2.7, 2.1, 0.06), leather, bevel=0.03)
    b.cyl("Leather mallet handle", (4.4, 8.1, 0.20), 0.095, 1.9, m["walnut"], axis="Y")
    b.cyl("Leatherworking rawhide mallet head", (4.4, 8.95, 0.30), 0.30, 0.96, m["cream_ptd"],
          axis="X")  # fmt: skip
    b.box("Steel cutting ruler", (-6.4, 7.7, 0.06), (0.32, 3.3, 0.06), m["steel"], bevel=0.008)
    for j in range(30):
        b.box("Ruler tick", (-6.42, 6.24 + j * 0.10, 0.094), (0.20 if j % 5 == 0 else 0.10, 0.01,
              0.003), m["black"], bevel=0)  # fmt: skip
    tool = b.root("Leatherworker tool block", (6.2, 7.4, 0))
    b.box("Awl block", (0, 0, 0.38), (1.5, 1.0, 0.76), m["walnut"], tool, bevel=0.05)
    for dx, h in [(-0.5, 1.5), (-0.18, 1.25), (0.16, 1.7), (0.5, 1.35)]:
        b.cyl("Awl handle", (dx, 0, 0.76 + h * 0.28), 0.075, h * 0.56, m["walnut"], tool)
        b.cyl("Awl steel shaft", (dx, 0, 0.76 + h * 0.72), 0.022, h * 0.5, m["steel"], tool)
    for j, col in enumerate([(158, 42, 44), (46, 72, 132), (196, 168, 72)]):
        b.cyl("Waxed thread spool", (-7.0 + j * 0.86, 5.3, 0.34), 0.30, 0.68,
              surface("Waxed linen thread", col, 0.86, 220, 0.012), axis="Z")  # fmt: skip
        b.cyl("Spool core", (-7.0 + j * 0.86, 5.3, 0.70), 0.10, 0.06, m["walnut"])
    b.box("Leather offcut", (3.0, -6.0, 0.045), (2.3, 1.3, 0.05), leather, bevel=0.03)
    b.box("Leather offcut", (3.6, -6.4, 0.10), (1.7, 1.0, 0.05), leather, bevel=0.03)
    b.cyl("Enamel mug", (-6.5, -5.6, 0.44), 0.42, 0.88, m["cream_ptd"])
    b.torus("Mug handle", (-6.02, -5.6, 0.50), 0.24, 0.045, m["cream_ptd"], axis="X")
    b.box("Bench edge strop", (-7.6, 0.4, 0.10), (0.9, 5.0, 0.12), leather, bevel=0.02)

    # ---- the six boards, from the record
    rgb = list(rec.entity("cell_D").color)
    # One matte paint for lips and inserts (probe o13-probe1: a glossy lip and a pale
    # leather insert of the same colour rendered 0.04-0.075 apart in chroma).
    pigment = surface("Matte dyed die lip and leather insert", rgb, 0.85, 160, 0.004)
    dye = pigment
    phases = board_phases(rec)
    track_of = {e.id: e.track for e in rec.entities}
    parts: dict[str, list] = {}
    anchors: dict[str, tuple[float, float, float]] = {}
    keyed: dict[str, list] = {}
    records = []
    for index, ((row, col), plist) in enumerate(sorted(phases.items())):
        prof = rec.scene["profiles"][str(row)]
        x, y0 = COL_X[col], ROW_Y[row]
        root = b.root("Rigid cutting die board " + str(index))
        b.box("Leatherworker presentation board", (0, 0, 0.10), (4.03, 3.55, 0.20), m["walnut"],
              root, bevel=0.045)  # fmt: skip
        cork = surface("Fine cork backing", (194, 161, 114), 0.94, 170, 0.009)
        b.box("Cork die backing", (0, 0, 0.214), (3.90, 3.42, 0.028), cork, root, bevel=0.016)
        for loop in prof["loops"]:
            ring = world(loop["outer"])
            steel = region("Hollow steel leather cutting die", ring,
                           [world(h) for h in loop["holes"]["steel"]], STEEL_LOW, STEEL_HIGH,
                           m["steel"], root)  # fmt: skip
            bev = steel.modifiers.new("Folded steel die edge", "BEVEL")
            bev.width, bev.segments = 0.006, 2
            closed = [(a, v) for a, v in ring + [ring[0]]]
            for k in range(7):
                z = 0.42 + k * 0.095
                b.tube("Knurled die grip band", [(a, v, z) for a, v in closed], 0.0075,
                       m["black_ptd"] if k % 2 else m["steel"], root)  # fmt: skip
            b.tube("Sharp polished cutting edge", [(a, v, 0.238) for a, v in closed], 0.008,
                   m["chrome"], root)  # fmt: skip
            b.tube("Die shoulder highlight", [(a, v, 1.205) for a, v in closed], 0.010,
                   m["chrome"], root)  # fmt: skip
        first = min(p["first"] for p in plist)
        board_key = []
        for p in plist:
            style = p["style"]
            lip_style = "thin_outline" if style == "filled" else style
            objs = []
            for loop in prof["loops"]:
                objs.append(
                    region(
                        "Colored protective die grip",
                        world(loop["outer"]),
                        [world(h) for h in loop["holes"][lip_style]],
                        LIP_LOW,
                        LIP_HIGH,
                        pigment,
                        root,
                    )  # fmt: skip
                )
            patch = None
            if style == "filled":
                patch = b.root("Pressed leather fill " + p["id"])
                patch.parent = root
                for body in prof["fill_inset"]["insert"]:
                    ins = region("Dyed leather die insert", world(body), [], STEEL_LOW, 1.10, dye,
                                 patch)  # fmt: skip
                    ib = ins.modifiers.new("Soft leather edges", "BEVEL")
                    ib.width, ib.segments = 0.014, 3
                    objs.append(ins)
            # Visibility per frame: the phase's own frames. A fill present when the board is
            # set down arrives with it; one that starts later drops in over three frames
            # from the source frame (the eval behaviour).
            landing = range(first - 2, first) if p["first"] == first and first > 0 else range(0)
            for f in range(rec.frames):
                on = f in p["shown"] or f in landing
                for ob in objs:
                    api.set_visible(ob, on, f + 1)
                if patch is not None:
                    u = 1.0 if p["first"] == first else min(1.0, (f - p["first"] + 1) / 3)
                    patch.location = (0, 0, 0.9 * (1 - u) if on else 0.9)
                    patch.keyframe_insert("location", frame=f + 1)
                    api.set_visible(patch, on, f + 1)
            parts[p["id"]] = objs
            board_key.append(p)
            # Anchor: the right-most outer vertex of the first loop, on the lip top, at the
            # record's position (independent of the animation below). Right-most, so the
            # verifier's rightward shift control always leaves the die (o13-probe1: a
            # rectangle's top-left corner shifted onto its own top lip).
            ax, ay = max(prof["loops"][0]["outer"], key=lambda q: (q[0], -abs(q[1])))
            tr = track_of[p["id"]]
            anchors[p["id"]] = (x + ax * S, ay, tr)
        # Board position: record centre (col 2 slides by the record's displacement); a board
        # born after frame 0 is lowered over the two frames before its birth.
        base_y = ROW_SRC_Y[row]
        path = []
        for f in range(rec.frames):
            tr = next(
                (track_of[p["id"]][f] for p in plist if f in p["shown"]),
                track_of[plist[0]["id"]][max(first, 0)],
            )
            shift = -(tr["y"] - base_y) * S
            if first == 0:
                lift, alive = 0.0, True
            else:
                k = f - (first - 3)
                alive = k >= 1
                lift = LIFT * (1.0 - smooth(k / 3)) if alive else LIFT
            pos = (x, y0 + shift, lift)
            root.location = pos
            root.keyframe_insert("location", frame=f + 1)
            path.append(pos)
            if first:
                for ob in [root, *root.children_recursive]:
                    if any(ob in v for v in parts.values()) or ob.name.startswith(
                        "Pressed leather fill"
                    ):
                        continue
                    api.set_visible(ob, alive, f + 1)
        keyed[str((row, col))] = path
        if col == 2:
            for side in (-1, 1):
                b.box("Board motion guide", (x + side * 2.09, y0, 0.045), (0.065, 7.0, 0.09),
                      m["alu"], bevel=0.014)  # fmt: skip
        if col < 2:
            ax = x + 2.325
            b.tube("Chalk comparison arrow", [(ax - 0.42, y0, 0.035), (ax + 0.30, y0, 0.035)],
                   0.035, m["paperwhite"])  # fmt: skip
            tip = [(ax + 0.42, y0), (ax + 0.22, y0 + 0.16), (ax + 0.22, y0 - 0.16)]
            K.prism("Chalk arrow tip", tip, 0.03, 0.04, m["paperwhite"])
        records.append({"row": row, "col": col, "phases": [p["id"] for p in plist],
                        "birth": first})  # fmt: skip
    b.area("Leather bench key light", (-5.5, -4.0, 11.0), 2200, 6, (0, 1.0, 0.4), (1, 0.95, 0.88))
    b.area("Leather bench rim light", (7.5, 6.5, 7.5), 700, 5, (0, 0, 0.4), (0.86, 0.90, 1))
    audit = {
        "perspective_elevation": 55,
        "frame_cache": "all",
        "physical_die_cells": records,
        "_parts": parts,
        "_anchors": anchors,
        "_paths": keyed,
    }
    return (-7.1, -6.8, 7.1, 9.3, 1.35), audit, "art_studio_2k.hdr", 0.34


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    c = review.card(CARD)
    holder: dict = {}

    def builder(P, m, api):
        out = scene(rec, m, api)
        holder.update(out[1])
        return out

    saved = rds.BUILDERS[c["review_scene"]]
    rds.BUILDERS[c["review_scene"]] = builder
    try:
        cam, audit = review.build({"family": rec.family, "frames": rec.frames}, c)
    finally:
        rds.BUILDERS[c["review_scene"]] = saved
    parts = holder["_parts"]
    lip_z = LIP_HIGH
    # Colour (probe o13-probe1): Standard view at -1.4 EV, the softbox centred over the play
    # area and enlarged (the O-12 fix), so the six same-paint parts render alike.
    sc = bpy.context.scene
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = EXPOSURE_EV
    box = bpy.data.objects.get("Close-up softbox")
    if box is not None:
        box.location = (0.0, 0.5, 12.0)
        box.rotation_euler = (0.0, 0.0, 0.0)
        box.data.size = 14.0

    def anchor(eid: str):
        x, ay, tr = holder["_anchors"][eid]
        row = next(e.attrs["row"] for e in rec.entities if e.id == eid)
        y0 = ROW_Y[row]

        def fn(f: int) -> tuple[float, float, float]:
            s = tr[min(f, len(tr) - 1)]
            return (x, y0 - (s["y"] - ROW_SRC_Y[row]) * S - ay * S, lip_z)

        return fn

    def state_key(f: int) -> str:
        vis = [
            e.id for e in rec.entities if e.kind == "analogy_shape" and e.track[f].get("visible")
        ]
        pos = {k: [round(v, 4) for v in p[f]] for k, p in holder["_paths"].items()}
        # inserts drop over three frames after a later filled phase starts
        drops = [
            e.id for e in rec.entities
            if e.attrs.get("style") == "filled" and 0 <= f - next(
                (g for g, s in enumerate(e.track) if s.get("visible")), 10**6) < 3
        ]  # fmt: skip
        return json.dumps([vis, pos, drops, f if drops else None])

    shapes = [e.id for e in rec.entities if e.kind == "analogy_shape"]
    for k in ("_parts", "_anchors", "_paths"):
        audit.pop(k, None)
    return Built(
        camera=cam,
        entity_objects={k: parts[k] for k in shapes},
        anchors={k: anchor(k) for k in shapes},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects={k: list(parts[k]) for k in shapes},
        state_key=state_key,
        audit={
            "card": CARD,
            # Thin-outline cells carry the paint only on a ~2 px lip, below what the identity
            # sampler (3 x 3 eroded mask) can measure; it mixes with what lies beside it
            # (o13-probe2: chroma 0.04-0.11 off on every thin cell, 0 on the others).
            "identity_entities": [
                k for k in shapes if rec.entity(k).attrs["style"] != "thin_outline"
            ],
            "camera_elevation": 55,
            "scale_world_per_px": S,
        },
    )
