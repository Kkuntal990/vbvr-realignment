"""G-21 multiple occlusions (vertical): a mask falls in front of stationary objects.

Parameters (all 10,000 clips, profiled 2026-11-21): ``objects`` only -- 2-6 objects, each
``type`` (circle, square, triangle, diamond, hexagon, star; ~6,700 each), ``color`` (a
40-colour hex palette), ``size`` 100 and ``position``. Every object sits on row y = 511;
x is spread evenly from 296 to 728 (one layout per count, 6 objects at a 86.4 px pitch, so
neighbours OVERLAP by ~14 px). 290 clips repeat a (type, colour) pair. The mask is not in
the parameters at all: it is the same in every clip.

Measured from pixels (200 staged clips; 58 frames at 16 fps in 200/200):

* background (251, 253, 250); mask (206, 208, 205), drawn ON TOP of the objects; mask
  rows 30..280 and columns 102..921 on frame 0 (one track in 40/40 tracked clips);
* timing: the mask holds frames 0-5, then falls at a constant 994/47 = 21.149 px per frame
  (top row = floor(30 + 21.149 (f - 5)), exact on all 46 moving frames), leaves the canvas
  after frame 51 and is absent on frames 52-57: frames = 6 + 46 + 6 = 58;
* shapes, size s = 100 (R = 50): circle r = R; square 2R; triangle apex up, base on
  y + R; diamond (rhombus) R to each vertex; hexagon pointy-top, circumradius R; star five
  points apex up, outer R, inner 0.4 R (fitted on the mean silhouette of 49 isolated stars:
  0.40 -> 53 px mismatch, 0.382 -> 162, 0.42 -> 97). The star's lowest points are at
  y + 0.81 R (rows 461..551), every other shape spans rows 461..561;
* object colours equal the hex parameter within 5 RGB (codec);
* draw order where neighbours overlap: later object on top (id order), checked by G1.

Occlusion states follow from the record: an object is ``visible: false`` on frames where
the mask covers its whole raster (frames 19-25, star 18-25). :func:`occlusion_table`
gives the clear / partial / hidden state per object and frame, with a frame marked
ambiguous when moving the mask edges by ``AMBIGUOUS_PX`` changes the state (frame 30: the
mask's top edge is 2.3 px above the bottom of every non-star shape). The natural design
must reproduce every unambiguous state exactly.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np

from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, rgb, state

if TYPE_CHECKING:  # the design imports this module inside Blender, which has no pyarrow
    from think_gen.blender_train.params import SourceClip

FAMILY = "G-21"
FPS = 16.0
FRAMES = 58
BACKGROUND = (251, 253, 250)
MASK_COLOR = (206, 208, 205)
MASK_X0, MASK_X1 = 102, 921  # inclusive columns
MASK_Y0, MASK_H = 30, 250  # top row on frames 0-5; rows y0 .. y0 + 250 inclusive
HOLD = 5  # last frame before the fall
SPEED = 994 / 47  # px per frame
GONE = 52  # first frame without the mask
STAR_INNER = 0.4
AMBIGUOUS_PX = 5.0


def mask_top(f: int) -> float:
    """Top row of the mask on frame ``f`` (continuous; the source floors it)."""
    return MASK_Y0 + SPEED * max(0, f - HOLD)


def shape_points(kind: str, size: float) -> list[tuple[float, float]] | None:
    """Local outline (y down) of a polygonal shape; None for a circle or a square."""
    r = size / 2
    if kind == "triangle":
        return [(0.0, -r), (r, r), (-r, r)]
    if kind == "diamond":
        return [(0.0, -r), (r, 0.0), (0.0, r), (-r, 0.0)]
    if kind == "hexagon":
        return [
            (r * math.cos(math.radians(90 + 60 * k)), -r * math.sin(math.radians(90 + 60 * k)))
            for k in range(6)
        ]
    if kind == "star":
        out = []
        for k in range(10):
            rad = r if k % 2 == 0 else r * STAR_INNER
            a = math.radians(90 - 36 * k)
            out.append((rad * math.cos(a), -rad * math.sin(a)))
        return out
    return None


def shape_geom(kind: str, size: float) -> Geom:
    """Raster geometry of one object."""
    if kind == "circle":
        return Geom("circle", {"r": size / 2})
    if kind == "square":
        return Geom("rect", {"w": size, "h": size})
    pts = shape_points(kind, size)
    if pts is None:
        raise ValueError(f"unknown G-21 shape {kind!r}")
    return Geom("poly", {"points": [[round(x, 3), round(y, 3)] for x, y in pts]})


def shape_rows(kind: str, size: float) -> tuple[float, float]:
    """Top and bottom extent (relative to the centre, y down) of a shape."""
    pts = shape_points(kind, size)
    if pts is None:
        return -size / 2, size / 2
    ys = [p[1] for p in pts]
    return min(ys), max(ys)


def _coverage(kind: str, size: float, cy: float, top: float, bottom: float) -> str:
    """clear / partial / hidden of one object by a full-width band ``[top, bottom]``.

    The mask spans every object column (102..921 against objects within 246..778), so
    coverage is decided by rows alone.
    """
    t, b = shape_rows(kind, size)
    t, b = cy + t, cy + b
    if bottom < t or top > b:
        return "clear"
    if top <= t and bottom >= b:
        return "hidden"
    return "partial"


def occlusion_table(rec: TaskRecord, margin: float = AMBIGUOUS_PX) -> dict[str, list[str]]:
    """Per object, per frame: ``clear``, ``partial``, ``hidden`` or ``ambiguous``.

    A state is ambiguous when shifting both mask edges by ``margin`` px up or down changes
    it: at that distance a 1024 px edge is within 2.5 px at 512^2, which neither a render
    nor a viewer can resolve.
    """
    mask = rec.entity("mask")
    out: dict[str, list[str]] = {}
    for e in rec.entities:
        if e.kind != "object":
            continue
        kind, size, cy = e.attrs["shape"], e.attrs["size"], e.track[0]["y"]
        states = []
        for f in range(rec.frames):
            s = mask.state(f)
            if not s.get("visible", True):
                states.append("clear")
                continue
            top = s["y"] - MASK_H / 2
            bottom = s["y"] + MASK_H / 2
            options = {
                _coverage(kind, size, cy, top + d, bottom + d) for d in (-margin, 0.0, margin)
            }
            states.append(options.pop() if len(options) == 1 else "ambiguous")
        out[e.id] = states
    return out


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-21 record."""
    objs = sorted(clip.parameters["objects"], key=lambda o: o["id"])
    ents: list[Entity] = []
    for o in objs:
        x, y = o["position"]
        ents.append(
            Entity(
                f"object_{o['id']}",
                "object",
                "task",
                shape_geom(o["type"], o["size"]),
                rgb(o["color"]),
                constant_track(FRAMES, x=x, y=y),
                answer_dependent=False,
                attrs={"shape": o["type"], "size": o["size"], "color_hex": o["color"]},
            )
        )
    mask_track = []
    for f in range(FRAMES):
        top = mask_top(f)
        mask_track.append(state((MASK_X0 + MASK_X1) / 2, top + MASK_H / 2, visible=f < GONE))
    mask = Entity(
        "mask",
        "occluder",
        "task",
        Geom("rect", {"w": MASK_X1 - MASK_X0, "h": MASK_H}),
        MASK_COLOR,
        mask_track,
        attrs={"speed_px_per_frame": round(SPEED, 4), "hold_until": HOLD, "gone_from": GONE},
    )
    ents.append(mask)  # drawn last: the mask passes in front of every object
    rec = TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "objects": [
                {
                    "id": f"object_{o['id']}",
                    "type": o["type"],
                    "color": o["color"],
                    "position": list(o["position"]),
                }
                for o in objs
            ],
            "unchanged": True,
        },  # fmt: skip
        background=BACKGROUND,
        scene={"mask_rows_frame0": [MASK_Y0, MASK_Y0 + MASK_H]},
    )
    table = occlusion_table(rec)
    for e in rec.entities:
        if e.kind == "object":
            for f, st in enumerate(table[e.id]):
                if st == "hidden":
                    e.track[f]["visible"] = False
    hidden = [f for f in range(FRAMES) if all(t[f] == "hidden" for t in table.values())]
    clear_after = next(
        f for f in range(max(hidden), FRAMES) if all(t[f] == "clear" for t in table.values())
    )
    # Key frames avoid partial occlusion: a sliver of a triangle's apex is a few pixels.
    rec.events = [
        {"frame": HOLD, "type": "release"},
        {"frame": min(hidden), "type": "all_hidden"},
        {"frame": (min(hidden) + max(hidden)) // 2, "type": "hidden_mid"},
        {"frame": max(hidden), "type": "last_all_hidden"},
        {"frame": clear_after, "type": "all_clear"},
        {"frame": GONE, "type": "mask_gone"},
    ]
    rec.scene["occlusion"] = {
        k: [f for f, s in enumerate(v) if s == "hidden"] for k, v in table.items()
    }
    flags = []
    pairs = [(o["type"], o["color"]) for o in objs]
    if len(set(pairs)) < len(pairs):
        flags.append("repeated_object_identity")
    xs = [o["position"][0] for o in objs]
    if len(xs) > 1 and min(np.diff(sorted(xs))) < max(o["size"] for o in objs):
        flags.append("source_objects_overlap")
    rec.flags = flags
    return rec
