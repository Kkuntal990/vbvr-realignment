"""G-7 return to correct bin: move each item into the bin of its colour, one at a time.

Parameters (all 10,000 clips): ``bins`` (2 bins at x 341 / 682 in 4,925 clips, 3 at
256 / 512 / 768 in 5,075; ``y`` 204 always; ``color`` a free RGB triple) and ``items`` (2-6;
``shape`` circle / square / triangle, ``size`` 60 always, ``color`` = its bin's colour on
37,749 / 37,749 items, ``bin_index``, ``initial_x/y`` (x 60-964, y 371-964) and ``final_x/y``
inside the bin). Items are listed grouped by bin (10,000 / 10,000), every bin receives at
least one item and at most two. One constant v8 prompt.

Facts measured 2026-11-23 on the 200 staged clips (``outputs/blender-train-1m/source/G-7``):

* frames = ``10 + 8 n`` (n items) at 16 fps on 200/200; background (251, 253, 250);
* a bin is a cylinder drawn in outline in its colour, 4 px strokes: top and bottom ellipses
  centred 90 px above and below ``(x, y)`` (bounding boxes 168 x 22 px), joined by two
  vertical sides at ``x +- 82`` (column and row profiles of 160 bins agree to 1 px);
* an item is a flat fill of its colour with a 2 px black (0, 0-4, 0) outline on its edge
  (pixels 29-30 px from the centre of a square or circle): circle of diameter 60, 60 px
  square, isosceles triangle with base and height 60 (apex up, bounding box centred on the
  item's position; the fill centroid sits 9.9 px below it). :func:`g1_record` carries the
  outline as its own entity (``item_<k>_outline``, ``part_of`` the item): a pale item (every
  channel above ~200) is within G1's 60 RGB tolerance of the background, and without the
  black outline such an item put in the wrong bin passed G1 (clips 00000262, 00000373,
  00001645 of the 200 in ``scripts/blender_train/g7_answer_control.py``);
* item ``k`` (list order) moves in a straight line from its start to its final position at
  constant speed: ``t = clamp((f - 5 - 8 k) / 7, 0, 1)`` (median tracked progress 0.142,
  0.285, 0.428, 0.571, 0.714, 0.857 on frames 6..11 + 8 k over 20 clips, p10-p90 within
  0.02), so it leaves on frame ``6 + 8 k`` and lands on ``12 + 8 k``;
* draw order: bins, then items in list order.

Design re-solve (not a source defect): the source's final positions put the two items of a
bin 27-40 px apart, i.e. overlapping (60 px items, all 12,674 same-bin pairs). A staged tote
holds two tubs side by side, so :func:`build` ships the items' final positions as fixed tote
slots (one item: ``(x, y + 5)``; two items, in arrival order: ``(x -+ SLOT_DX, y + 5)``);
start, bin, order and timing are the source's. :func:`g1_record` keeps the source's final
positions so gate G1 tests the record against the video.

Source-defect register (plan 5.3, D6), over all 10,000 clips:

* ``near_colour_bins`` - 159 clips whose two closest bins are under ``NEAR_RGB`` = 35 RGB apart
  (101 under 30, 60 under 25, 4 under 10). The abstract video tells them apart only by exact
  pixel values; in the natural render a paint difference shrinks to about 0.8x (sRGB curve
  and exposure; g7-probe1: 26 RGB -> 23; g7-probe2: 31 RGB -> 24.4) while the verifier needs
  distinct paints >= 25 RGB apart, so such bins are not reliably distinguishable in a natural
  rendering. The clip is not well posed there and :func:`build` refuses it (raises).
  0 others excluded.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

if TYPE_CHECKING:  # the design loads this module inside Blender, which has no pyarrow
    from think_gen.blender_train.params import SourceClip

FAMILY = "G-7"
FPS = 16.0
BACKGROUND = (251, 253, 250)
ITEM = 60.0
HOLD0, PER_ITEM, MOVE = 5, 8, 7  # item k: t = (f - 5 - 8k) / 7
BIN_RX, BIN_RY, BIN_DY = 81.5, 9.0, 90.0  # stroke centre lines of the drawn cylinder
BIN_SIDE_X = 82.0
BIN_STROKE = 4.0
OUTLINE_W = 3.0  # g1_record item outline (see outline_geom)
SLOT_DX, SLOT_DY = 40.0, 5.0
NEAR_RGB = 35.0
REGISTER = {"near_colour_bins": 159}


class Refused(ValueError):
    """A clip that the register excludes (raised by :func:`build`)."""


def frames_for(n_items: int) -> int:
    """Frame count of a clip with ``n_items`` items."""
    return 10 + PER_ITEM * n_items


def progress(f: int, k: int) -> float:
    """Path fraction of item ``k`` on frame ``f``."""
    return max(0.0, min(1.0, (f - HOLD0 - PER_ITEM * k) / MOVE))


def land_frame(k: int) -> int:
    """First frame on which item ``k`` rests at its final position."""
    return HOLD0 + PER_ITEM * k + MOVE


def bin_geom() -> Geom:
    """The drawn cylinder: two ellipses and two sides, as stroked loops."""
    loops = []
    for cy in (-BIN_DY, BIN_DY):
        loops.append(
            [
                [round(BIN_RX * math.cos(a), 2), round(cy + BIN_RY * math.sin(a), 2)]
                for a in (2 * math.pi * k / 48 for k in range(48))
            ]
        )
    for sx in (-BIN_SIDE_X, BIN_SIDE_X):
        loops.append([[sx, -BIN_DY], [sx, BIN_DY]])
    return Geom("outline", {"points": loops[0], "loops": loops, "width": BIN_STROKE})


def item_geom(shape: str) -> Geom:
    """An item's footprint centred on its position (bounding-box centre)."""
    h = ITEM / 2
    if shape == "circle":
        return Geom("circle", {"r": h})
    if shape == "square":
        return Geom("rect", {"w": ITEM, "h": ITEM})
    if shape == "triangle":
        return Geom("poly", {"points": [[-h, h], [h, h], [0.0, -h]]})
    raise ValueError(f"unknown G-7 shape {shape!r}")


def outline_geom(shape: str) -> Geom:
    """The source's 2 px black outline on an item's edge, drawn 3 px wide.

    3 px, not the source's 2: gate G1 erodes any mask over 400 px by 3 x 3 before scoring
    agreement, which erased a 2 px square outline (480 px) entirely ("never visible" on 125
    of 200 clips); a 3 px stroke keeps its 1 px centre line, which G1 scores with its 1 px
    thin-stroke tolerance.
    """
    h = ITEM / 2
    if shape == "circle":
        return Geom("ring", {"r": h + 1, "width": OUTLINE_W})
    pts = [[-h, -h], [h, -h], [h, h], [-h, h]] if shape == "square" else [[-h, h], [h, h], [0.0, -h]]
    return Geom("outline", {"points": pts, "width": OUTLINE_W})


def slots(p: dict) -> list[tuple[float, float]]:
    """Shipped final position of every item: fixed tote slots, in arrival order."""
    bins = {b["id"]: b for b in p["bins"]}
    count: dict[int, int] = {}
    for it in p["items"]:
        count[it["bin_index"]] = count.get(it["bin_index"], 0) + 1
    seen: dict[int, int] = {}
    out = []
    for it in p["items"]:
        b = bins[it["bin_index"]]
        j = seen.get(it["bin_index"], 0)
        seen[it["bin_index"]] = j + 1
        dx = 0.0 if count[it["bin_index"]] == 1 else (-SLOT_DX if j == 0 else SLOT_DX)
        out.append((float(b["x"]) + dx, float(b["y"]) + SLOT_DY))
    return out


def min_bin_distance(p: dict) -> float:
    """RGB distance between the two closest bins."""
    cs = [b["color"] for b in p["bins"]]
    return min(math.dist(cs[i], cs[j]) for i in range(len(cs)) for j in range(i + 1, len(cs)))


def _record(clip: SourceClip, follow_source: bool) -> TaskRecord:
    p = clip.parameters
    items = p["items"]
    n = len(items)
    frames = frames_for(n)
    ents: list[Entity] = []
    for b in sorted(p["bins"], key=lambda b: b["id"]):
        ents.append(
            Entity(f"bin_{b['id']}", "bin", "marker", bin_geom(), tuple(b["color"]),
                   constant_track(frames, x=float(b["x"]), y=float(b["y"])),
                   attrs={"bin": b["id"]})
        )  # fmt: skip
    ends = (
        [(float(it["final_x"]), float(it["final_y"])) for it in items]
        if follow_source
        else slots(p)
    )
    for k, it in enumerate(items):
        ax, ay = float(it["initial_x"]), float(it["initial_y"])
        bx, by = ends[k]
        track = []
        for f in range(frames):
            t = progress(f, k)
            track.append(state(ax + (bx - ax) * t, ay + (by - ay) * t))
        ents.append(
            Entity(f"item_{k}", it["shape"], "task", item_geom(it["shape"]), tuple(it["color"]),
                   track, answer_dependent=True,
                   attrs={"bin": it["bin_index"], "order": k, "shape": it["shape"]})
        )  # fmt: skip
        if follow_source:
            ents.append(
                Entity(f"item_{k}_outline", "item_outline", "task", outline_geom(it["shape"]),
                       (0, 0, 0), [dict(s) for s in track], answer_dependent=True,
                       attrs={"part_of": f"item_{k}"})
            )  # fmt: skip
    near = min_bin_distance(p)
    flags = ["near_colour_bins"] if near < NEAR_RGB else []
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"bins": {f"item_{k}": f"bin_{it['bin_index']}" for k, it in enumerate(items)}},
        background=BACKGROUND,
        scene={"bins": len(p["bins"]), "items": n, "min_bin_rgb": round(near, 1)},
        events=[{"frame": land_frame(k), "type": "land", "item": k} for k in range(n)],
        flags=flags,
    )


def build(clip: SourceClip) -> TaskRecord:
    """The shipped record (tote slots); refuses clips whose bins cannot be told apart."""
    if min_bin_distance(clip.parameters) < NEAR_RGB:
        raise Refused(f"{clip.clip_id}: two bins {min_bin_distance(clip.parameters):.1f} RGB apart")
    return _record(clip, follow_source=False)


def g1_record(clip: SourceClip) -> TaskRecord:
    """The record as the source draws it (source final positions), for gate G1."""
    return _record(clip, follow_source=True)
