"""O-30 training design: the eval archive cartons (card ``O-30-S1``, ``separate_cartons``).

Transferred unchanged: the eval builder ``review_continued.cartons`` run through
:mod:`.review` - a maple archive sorting worktable, two walnut shelf planks, one upright
bar-shaped carton per book (board material in the book's colour, two walnut end seams, a
paper spine label with a printed number), the kraft "HEIGHT ORDER" index clipboard, the
eval's fixed orthographic camera (from (0, -17, 11) at (0, 0, 0.9), ortho scale 13.8) and
the review studio lighting. Carton sizes are the source book's drawn size (``width`` x
1.5 ``height`` px) mapped with the eval's ``S``; x positions are the record's.

Generalised / changed, each for a stated reason:

* motion: the eval builder used its own schedule (all incoming cartons sharing the clip by
  ``f / frames``, pull 18 % / travel 62 % / push 20 %). Here every carton follows the
  record frame by frame (path replay): x is the record's x, and the record's 12 px lift is
  the pull into the foreground lane (``LANE`` m at full lift), so the slide happens in the
  clear lane exactly on the source's frames;
* the source re-lays the finished row 26..30 px to the right on one frame (a generator
  re-centring, not a task event); the natural row stays where the cartons were seated
  (``record x - relayout shift`` from the re-layout frame on);
* carton numbers run left to right by starting position (existing cartons, then the
  waiting ones). Numbering in parameter order would have printed the answer: incoming books
  are listed in insertion order;
* the eval's "POSITIONS: ..." answer caption is removed: the training prompt does not ask
  for positions, and the caption would print the answer on the last frames;
* colour: the Standard view transform at ``EXPOSURE_EV`` (AgX desaturated the random book
  colours, and the prompt names the waiting cartons' colour).
"""

from __future__ import annotations

import json

import bpy

from think_gen.blender_train.blender.common import Built, DesignContext, constant_keys, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-30"
VERSION = "o30-v1"
CARD = "O-30-S1"
S = 12 / 1024
LANE = -1.4  # m toward the camera at full lift (eval foreground lane)
LIFT_PX = 12.0
CARTON_BASE = 0.10  # the builder stands cartons 0.10 m above the plank origin
EXPOSURE_EV = -1.0
PROMPT_RULES = [
    ("a bookshelf with a set of books already placed",
     "a shelf with a set of archive cartons already placed"),
    (" books waiting on the right", " archive cartons waiting on the right"),
    ("gaps between the books on the shelf", "gaps between the cartons on the shelf"),
    (" book into a gap where its height is closest to the surrounding books",
     " carton into a gap where its height is closest to the surrounding cartons"),
]  # fmt: skip


def natural_x(rec: TaskRecord, e, f: int) -> float:
    """Source x without the final re-layout jump (canvas px)."""
    sc = rec.scene
    return e.state(f)["x"] - (sc["relayout_shift_px"] if f >= sc["relayout_frame"] else 0.0)


def lane(e, f: int) -> float:
    """Foreground offset (m) from the record's lift."""
    return LANE * float(e.state(f).get("lift", 0.0)) / LIFT_PX


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    c = review.card(CARD)
    books = sorted((e for e in rec.entities if e.kind == "book"), key=lambda e: e.state(0)["x"])
    books.sort(key=lambda e: e.role == "task")  # shelved first, then the waiting ones
    cartons = [
        {
            "rgb": list(e.color),
            "size": [e.geom.params["w"], e.geom.params["h"]],
            "incoming": e.role == "task",
            "path": [[natural_x(rec, e, f), 512.0] for f in range(rec.frames)],
        }
        for e in books
    ]
    P = {
        "family": rec.family,
        "sample": "0",
        "frames": rec.frames,
        "fps": rec.fps,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "archive_cartons": cartons,
        "insertion_positions": rec.answer["insertion_positions"],
        "view_transform": "Standard",
    }
    cam, audit = review.build(P, c)
    scene = bpy.context.scene
    scene.view_settings.exposure = EXPOSURE_EV
    caption = bpy.data.objects.get("Insertion positions")
    if caption is not None:
        bpy.data.objects.remove(caption, do_unlink=True)
    roots = {}
    for i, e in enumerate(books):
        root = bpy.data.objects[f"Separate archival carton {i + 1}"]
        roots[e.id] = root
        root.animation_data_clear()
        for f in range(rec.frames):
            root.location = ((natural_x(rec, e, f) - 512) * S, lane(e, f), 0.0)
            root.keyframe_insert("location", frame=f + 1)
    constant_keys()
    bpy.context.view_layer.update()
    identity = {
        eid: [o for o in r.children if o.name.startswith("Rigid bar-shaped carton")]
        for eid, r in roots.items()
    }

    def anchor(e):
        half = e.geom.params["h"] * S / 2
        return lambda f: ((natural_x(rec, e, f) - 512) * S, lane(e, f), CARTON_BASE + half)

    moving = [e for e in books if e.role == "task"]

    def state_key(f: int) -> str:
        return json.dumps([[round(natural_x(rec, e, f), 2), round(lane(e, f), 4)] for e in moving])

    return Built(
        camera=cam,
        entity_objects={eid: [r] for eid, r in roots.items()},
        anchors={e.id: anchor(e) for e in books},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=identity,
        state_key=state_key,
        audit={
            "card": CARD,
            "identity_entities": [e.id for e in books],
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "camera_spec": audit.get("camera_spec"),
            "carton_numbers": {e.id: i + 1 for i, e in enumerate(books)},
        },
    )
