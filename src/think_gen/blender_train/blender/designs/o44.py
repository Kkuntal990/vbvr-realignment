"""O-44 training design: the eval wooden pipe puzzle (card ``O-44-S1``, ``wood_pipe_puzzle``).

Transferred unchanged: the eval builder ``review_final.pipes`` (carpentry workbench, walnut
base board, four separate maple tiles each carrying one rigid enamel elbow with steel
mounting clamps and two retaining screws, "CONNECT ALL FOUR ELBOWS" note card, spare pipe,
overhead camera) run through :mod:`.review`. The builder already assumes the fixed 2 x 2
layout, which all 10,000 training clips use (verified in the adapter), so nothing about the
layout is generalised.

Synthesised input: ``P["rotors"]["angles_image_clockwise_deg"]`` per frame from the record.
The builder draws one base elbow (legs left + top) on every tile, so each tile's angle is
the record's clockwise screen angle plus the turn that makes the base elbow into that tile's
pattern (record attr ``base_offset_cw``).

Deviations from the eval card:

* the elbows take the clip's ``pipe_color`` (20 values) instead of the eval's fixed blue
  enamel - the eval's bench samples were blue in the source, so this follows the source the
  same way; the colour carries no task information;
* the square tiles stay still and each elbow turns on an inlaid maple disc (walnut rim seam)
  carried by the tile's turning root: the eval turned the whole square, which works for its
  quarter turns but makes neighbouring squares cut into each other at the training clips'
  arbitrary angles (o44-probe1 sheet). The source keeps its squares axis-aligned and turns
  only the pipe, so this also follows the source;
* motion: the eval replayed quarter-turn stop-motion recovered from the bench videos; the
  training clips turn all tiles at once by arbitrary angles with the source's quadratic ease
  (frames 16-80), keyed per frame (constant interpolation, as the eval).
"""

from __future__ import annotations

import math

import bpy
import render_designs as b

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-44"
VERSION = "o44-v2"
CARD = "O-44-S1"
PROMPT_RULES = [
    ("Each square can be rotated", "Each wooden tile can be rotated"),
    ("Rotate the squares", "Rotate the tiles"),
    ("maintain all square positions", "maintain all tile positions"),
]
# Builder geometry (world units): tile centres in index order TL, TR, BL, BR; elbow legs run
# from the tile centre 1.5 units to the tile edge, tube centreline at z 0.46.
CENTRES = [(-1.5, 1.5), (1.5, 1.5), (-1.5, -1.5), (1.5, -1.5)]
LEG, PIPE_Z = 1.5, 0.46
# Anchor: the point of the elbow centreline (corner, or 0.9 along a leg) furthest to the
# right on screen. A shifted anchor control then always lands off the elbow.
TIP = 0.9
# Turntable disc under each elbow: inside the 2.91 square and clear of its corner screws.
DISC_R = 1.36


def eval_angles(rec: TaskRecord) -> list[list[float]]:
    """Per-frame clockwise angle of each tile's base elbow, as the eval builder takes it."""
    pipes = sorted(
        (e for e in rec.entities if e.kind == "pipe_elbow"), key=lambda e: e.attrs["index"]
    )
    offs = [e.attrs["base_offset_cw"] for e in pipes]
    return [
        [round(-e.track[f]["angle"] + off, 4) for e, off in zip(pipes, offs)]
        for f in range(rec.frames)
    ]


def centreline(tile: int, cw_deg: float) -> list[tuple[float, float]]:
    """World xy of the base elbow's corner and its two leg points at ``TIP`` for one tile."""
    cx, cy = CENTRES[tile]
    a = math.radians(cw_deg)
    pts = [(cx, cy)]
    # Base legs left (-1, 0) and top (0, 1) in world xy (y up), turned clockwise as seen from
    # above, i.e. by -a about +z (the builder's ``rotation_euler.z = -radians(a)``).
    for lx, ly in ((-1.0, 0.0), (0.0, 1.0)):
        x = lx * math.cos(a) + ly * math.sin(a)
        y = -lx * math.sin(a) + ly * math.cos(a)
        pts.append((cx + TIP * LEG * x, cy + TIP * LEG * y))
    return pts


def fix_square_tile(root: bpy.types.Object, i: int) -> None:
    """Keep the square tile and its screws still; the elbow turns on an inlaid disc.

    The eval builder turns the whole square (fine for its quarter turns); at the training
    clips' arbitrary angles a turning 2.91-unit square on a 3.0 pitch cuts into its
    neighbours (o44-probe1). The source keeps its squares axis-aligned and turns only the
    pipe, so the square and screws are detached from the turning root at rest pose and a
    maple disc with a walnut rim seam, carried by the root, holds the elbow.
    """
    x, y = CENTRES[i]
    fixed = [o for o in root.children if o.name.startswith(("Separate square puzzle tile",
                                                              "Tile retaining screw"))]  # fmt: skip
    if len(fixed) != 3:
        raise RuntimeError(f"tile {i}: expected the square and two screws, found {len(fixed)}")
    tile = next(o for o in fixed if o.name.startswith("Separate square puzzle tile"))
    maple = tile.active_material
    walnut = bpy.data.objects["Pipe puzzle hardwood base"].active_material
    for o in fixed:
        lx, ly, lz = o.location
        o.parent = None
        o.location = (x + lx, y + ly, lz)
    top = 0.19 + 0.11  # tile centre z + half its 0.22 height
    b.cyl("Pipe tile turntable disc", (0, 0, top + 0.012), DISC_R, 0.024, maple, root)
    b.torus("Pipe tile turntable seam", (0, 0, top + 0.004), DISC_R, 0.018, walnut, root)


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    c = review.card(CARD)
    angles = eval_angles(rec)
    P = {
        "family": rec.family,
        "sample": "0",
        "frames": rec.frames,
        "fps": rec.fps,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "rotors": {
            "angles_image_clockwise_deg": angles,
            "centres_px": [[e.state(0)["x"], e.state(0)["y"]] for e in rec.entities
                           if e.kind == "pipe_elbow"],
        },
    }  # fmt: skip
    cam, audit = review.build(P, c)
    pipes = sorted(
        (e for e in rec.entities if e.kind == "pipe_elbow"), key=lambda e: e.attrs["index"]
    )
    paint = b.mat("Painted rigid pipe enamel " + str(tuple(pipes[0].color)), pipes[0].color, 0.32)
    entity_objects, identity_objects = {}, {}
    for i, e in enumerate(pipes):
        root = bpy.data.objects["Wooden square pipe tile " + str(i + 1)]
        tube = [o for o in root.children if o.name.startswith("Blue rigid elbow pipe")]
        clamps = [o for o in root.children if o.name.startswith("Pipe mounting clamp")]
        if len(tube) != 1 or len(clamps) != 2:
            raise RuntimeError(f"tile {i}: {len(tube)} elbows, {len(clamps)} clamps")
        tube[0].data.materials[0] = paint
        fix_square_tile(root, i)
        entity_objects[e.id] = tube + clamps
        identity_objects[e.id] = tube

    def anchor(i: int):
        def at(f: int) -> tuple[float, float, float]:
            x, y = max(centreline(i, angles[f][i]), key=lambda q: q[0])
            return (x, y, PIPE_Z)

        return at

    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors={e.id: anchor(i) for i, e in enumerate(pipes)},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=identity_objects,
        audit={
            "card": CARD,
            "identity_entities": [e.id for e in pipes],
            "pipe_rgb": list(pipes[0].color),
            "final_angles": audit.get("final_angles"),
        },
        state_key=lambda f: ",".join(f"{a:.3f}" for a in angles[f]),
    )
