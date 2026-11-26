"""G-34 object packing: put the objects into the container one at a time, in a colour order.

Parameters: ``object_size`` (81 on every clip), ``objects`` (``color`` name, ``shape``,
``position``, ``final_position``), ``container`` (``position`` (716, 512), ``size`` 307 on
every clip) and ``color_order`` (the order of placement; every object colour once).

Facts measured 2026-11-23 on staged source clips (``outputs/blender-train-1m/source``):

* canvas 1024^2, 16 fps; background (251, 253, 250);
* objects: flat fills with a 1-2 px black outline, all ``object_size`` = 81 px across
  (half extent R = 40.5): circle; square; triangle apex up ``(0,-R), (+-R, R)``; diamond
  ``(0,+-R), (+-R, 0)``; regular pentagon point up; regular hexagon pointy-top; five-point
  star with one point to the right (+x) and inner radius ``STAR_INNER`` x R (0.49, best IoU 0.97 on
  three isolated first-frame stars). Colours
  (pixel-measured): brown (162, 39, 37), red (250, 0, 0), green (0, 254, 0), blue
  (0, 0, 248), yellow (253, 254, 0), orange (252, 162, 0), purple (127, 0, 126), pink
  (252, 190, 200), cyan (0, 254, 252). No colour repeats within a clip;
* container: a grey (207, 209, 206) square of 307 px at (716, 512) with a 3 px black border
  and a 2 px outlined "lip" strip along its top edge (thin lines, removed by G1's opening);
* layout over all 10,000 clips: 2-5 objects (1,933 / 2,674 / 2,645 / 2,748) on a left-hand
  grid (x in 102 ... 347, y 409 / 614, 122 px apart in a row); slots in the container are
  assigned in list order, a 2 x 2 grid at 102 px pitch for up to 4 objects and a 3 + 2 grid
  at 76 px pitch for 5 (objects 81 px across, so 5-object slots overlap by up to 5 px);
* timing (fitted per frame on tracked centroids): T = ceil(18 / n) frames per move
  (9 / 6 / 5 / 4 for 2 / 3 / 4 / 5 objects); the k-th object in ``color_order`` moves in a
  straight line from ``position`` to ``final_position`` over frames ``s_k .. s_k + T``,
  ``s_k = 1 + k (T + 1)``; clip length ``1 + (n + 1)(T + 1)`` frames (31 / 29 / 31 / 31);
* draw order: container first, then objects in list order (a moving object passes under the
  later-listed ones: clip 00000364 frame 2).

Natural timing (shipped record, :func:`build`): the source moves the next object one frame
after the previous lands, which no single manipulator can do (it must travel back to the
next object). Each object's cycle keeps the source ARRIVAL frame and the placement order;
the robot uses the first ``P - C`` frames of the cycle (P = T + 1) to reach the object and
carries it in the last ``C = ceil(P / 2)`` frames. :func:`g1_record` keeps the source timing
for gate G1.

Gate G1 (2026-11-23, 200 PVC-staged clips): 198/200, 0 of 80 standard controls passed;
answer controls in ``scripts/blender_train/g34_answer_control.py``. The two residual clips
(00000235, 00001498) fail on one frame where a moving part passes under a later-listed one
and only fragments of it show (worst-frame agreement 0.26 / 0.29 against 0.3).

Source-defect register (D6, all 10,000 clips): ``slots_overlap`` - with 5 objects the
76 px slot pitch is under the 81 px object size, so neighbouring objects overlap in the
container by up to 5 px (2,748 clips). FOLLOWED: slots unchanged; the design makes parts
smaller than a slot pitch so they lie side by side. ``moves_overlap_parts`` - straight
paths cross other objects (drawn over or under them): not a defect for a lifted part, which
passes above. Refused: none.
"""

from __future__ import annotations

import math

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-34"
FPS = 16.0
BACKGROUND = (251, 253, 250)
CONTAINER_RGB = (207, 209, 206)
PALETTE = {
    "brown": (162, 39, 37),
    "red": (250, 0, 0),
    "green": (0, 254, 0),
    "blue": (0, 0, 248),
    "yellow": (253, 254, 0),
    "orange": (252, 162, 0),
    "purple": (127, 0, 126),
    "pink": (252, 190, 200),
    "cyan": (0, 254, 252),
}
STAR_INNER = 0.49


def move_frames(n: int) -> int:
    """Frames per move for ``n`` objects (source fit)."""
    return math.ceil(18 / n)


def clip_frames(n: int) -> int:
    """Clip length for ``n`` objects."""
    return 1 + (n + 1) * (move_frames(n) + 1)


def outline(shape: str, size: float) -> Geom:
    """Footprint of one object (canvas px, y down), centred on its position."""
    r = size / 2
    if shape == "circle":
        return Geom("circle", {"r": r})
    if shape == "square":
        return Geom("rect", {"w": size, "h": size})
    if shape == "triangle":
        pts = [[0, -r], [r, r], [-r, r]]
    elif shape == "diamond":
        pts = [[0, -r], [r, 0], [0, r], [-r, 0]]
    elif shape == "pentagon":
        pts = [_polar(r, 90 + 72 * k) for k in range(5)]
    elif shape == "hexagon":
        pts = [_polar(r, 90 + 60 * k) for k in range(6)]
    elif shape == "star":
        pts = [_polar(r if k % 2 == 0 else r * STAR_INNER, 36 * k) for k in range(10)]
    else:
        raise ValueError(f"unknown G-34 shape {shape!r}")
    return Geom("poly", {"points": pts})


def _polar(r: float, deg: float) -> list[float]:
    """Point at ``r`` and angle ``deg`` (counter-clockwise, y up) as canvas offsets (y down)."""
    a = math.radians(deg)
    return [round(r * math.cos(a), 3), round(-r * math.sin(a), 3)]


def natural_windows(n: int) -> list[tuple[int, int]]:
    """(departure, arrival) frame of each placement under the natural timing."""
    t = move_frames(n)
    p = t + 1
    carry = math.ceil(p / 2)
    out = []
    for k in range(n):
        arrive = 1 + k * p + t
        out.append((arrive - carry, arrive))
    return out


def source_windows(n: int) -> list[tuple[int, int]]:
    """(departure, arrival) frame of each placement as the source draws it."""
    t = move_frames(n)
    return [(1 + k * (t + 1), 1 + k * (t + 1) + t) for k in range(n)]


def _record(clip: SourceClip, natural: bool) -> TaskRecord:
    p = clip.parameters
    objs = p["objects"]
    n = len(objs)
    frames = clip_frames(n)
    size = float(p["object_size"])
    order = list(p["color_order"])
    windows = natural_windows(n) if natural else source_windows(n)
    cont = p["container"]
    ents = [
        Entity(
            "container",
            "container",
            "static",
            Geom("rect", {"w": cont["size"], "h": cont["size"]}),
            CONTAINER_RGB,
            constant_track(frames, x=cont["position"][0], y=cont["position"][1]),
            attrs={"size": cont["size"]},
        )
    ]
    for o in objs:
        k = order.index(o["color"])
        d0, d1 = windows[k]
        (x0, y0), (x1, y1) = o["position"], o["final_position"]
        track = []
        for f in range(frames):
            u = min(max((f - d0) / (d1 - d0), 0.0), 1.0)
            track.append(state(x0 + (x1 - x0) * u, y0 + (y1 - y0) * u))
        ents.append(
            Entity(
                f"part_{o['color']}",
                o["shape"],
                "task",
                outline(o["shape"], size),
                PALETTE[o["color"]],
                track,
                answer_dependent=True,
                attrs={
                    # G1 opt-ins (shared gate, O-12 / G-3 precedents): every source shape has a
                    # thin black outline, and a part passing under a later-listed one can be
                    # covered down to a sliver thinner than the boundary band (a hexagon under
                    # a square leaves 1 px), whose colour is outline and anti-aliasing: no
                    # agreement score on such a frame (15 of 200 clips read 0.0-0.25 there).
                    "outlined": True,
                    "g1_skip_outline_sliver": True,
                    "color_name": o["color"],
                    "shape": o["shape"],
                    "size": size,
                    "rank": k,
                    "depart": d0,
                    "arrive": d1,
                },
            )
        )
    events = []
    for k, c in enumerate(order):
        d0, d1 = windows[k]
        events.append({"frame": d0, "type": "pick", "entity": f"part_{c}"})
        events.append({"frame": d1, "type": "place", "entity": f"part_{c}"})
    flags = ["slots_overlap"] if n == 5 else []
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "order": [f"part_{c}" for c in order],
            "slots": {f"part_{o['color']}": list(o["final_position"]) for o in objs},
        },
        background=BACKGROUND,
        scene={
            "objects": n,
            "move_frames": move_frames(n),
            "windows": windows,
            "container": {"position": list(cont["position"]), "size": cont["size"]},
            "natural": natural,
        },
        events=events,
        flags=flags,
    )


def build(clip: SourceClip) -> TaskRecord:
    """The shipped record: placement order and arrival frames of the source, natural cycles."""
    return _record(clip, natural=True)


def g1_record(clip: SourceClip) -> TaskRecord:
    """The record as the source draws it, for gate G1."""
    return _record(clip, natural=False)
