"""G-36 multiple occlusions (horizontal): a mask slides across in front of stationary objects.

Parameters (all 10,000 clips, profiled 2026-11-23): ``objects`` only -- 3 (4,988 clips) or
4 (5,012) objects, each ``shape`` (square 8,829 / triangle 8,770 / pentagram 8,736 / circle
8,677), ``color`` (an RGB triple), ``size`` 93..180, ``id`` (1..n, always in left-to-right
order) and ``position`` (x 5,726 distinct layouts on the right half; y always 512).
Neighbours are 10 px apart at most and overlap by up to 10 px (531 overlapping pairs);
no clip repeats a (shape, colour) pair. The mask is not in the parameters.

Measured from pixels (200 staged clips, ``outputs/blender-train-1m/source/G-36``):

* 35 frames at 16 fps; background (251, 253, 250); mask (46, 48, 45) drawn on top of the
  objects, columns 50..350 on frames 0-5 and rows ``512 -+ floor(0.85 * max size)`` (the
  mask is 1.7 times the largest object tall; the same in every frame of a clip);
* timing: the mask holds frames 0-5, then its left edge moves at a constant
  ``974 / 25 = 38.96`` px per frame, ``left = floor(50 + 38.96 (f - 5))`` exact on 1,200
  of 1,200 tracked frames (40 clips); it leaves the canvas after frame 29 and is absent on
  frames 30-34: frames = 6 + 24 + 5 = 35;
* shapes at size s, centred on the position (extents include the ~2 px black outline):
  circle diameter s; square side s; triangle isosceles, apex up, base and height 0.84 s
  (bbox +-0.42 s, measured median 0.422 over 176 isolated triangles); pentagram five points
  apex up, outer s / 2 (+-0.4755 s wide, -0.5 / +0.40 s tall), inner ``STAR_INNER`` of it;
* object fills equal the ``color`` parameter within ~7 RGB (codec); every object has a
  2-3 px black outline (raster edge band, not an entity);
* draw order where neighbours overlap: the later id on top (checked on 00001444);
* G1: the source floors the mask's left edge, so on the frame an object edge is crossed a
  1-2 px column of its black outline can remain; objects opt in to
  ``g1_skip_outline_sliver`` (no agreement on a frame whose visible part lies wholly inside
  the outline band; 59 of 200 staged clips failed on exactly this before the opt-in).

Occlusion is decided by columns alone (the mask is taller than every object), so
:func:`occlusion_table` gives clear / partial / hidden per object and frame, with a frame
marked ambiguous when moving the mask edges by ``AMBIGUOUS_PX`` changes the state; the
natural design must reproduce every unambiguous state. Key frames (``events``) are frames
on which every object is clear, hidden, or partial with a visible part at least
``KEY_VISIBLE_PX`` wide: the release, one frame per object in the middle of its hidden run
(when such a frame exists), the frame after the mask leaves (31), and the last frame.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, rgb, state

if TYPE_CHECKING:  # the design imports this module inside Blender, which has no pyarrow
    from think_gen.blender_train.params import SourceClip

FAMILY = "G-36"
FPS = 16.0
FRAMES = 35
BACKGROUND = (251, 253, 250)
MASK_COLOR = (46, 48, 45)
MASK_X0, MASK_W = 50.0, 300.0  # left edge on frames 0-5; columns x0 .. x0 + 300 inclusive
MASK_HALF_K = 0.85  # half height = floor(0.85 * largest object size)
HOLD = 5  # last frame before the slide
SPEED = 974 / 25  # px per frame
GONE = 30  # first frame without the mask
STAR_INNER = 0.4
TRI_HALF = 0.42  # triangle half base = height / 2, of the size
AMBIGUOUS_PX = 5.0
KEY_VISIBLE_PX = 60.0
SHAPES = ("square", "triangle", "pentagram", "circle")


def mask_left(f: int) -> float:
    """Left column of the mask on frame ``f`` (continuous; the source floors it)."""
    return MASK_X0 + SPEED * max(0, f - HOLD)


def shape_points(kind: str, size: float) -> list[tuple[float, float]] | None:
    """Local outline (y down) of a polygonal shape; None for a circle."""
    r = size / 2
    if kind == "square":
        return [(-r, -r), (r, -r), (r, r), (-r, r)]
    if kind == "triangle":
        h = TRI_HALF * size
        return [(0.0, -h), (h, h), (-h, h)]
    if kind == "pentagram":
        out = []
        for k in range(10):
            rad = r if k % 2 == 0 else r * STAR_INNER
            a = math.radians(90 - 36 * k)
            out.append((rad * math.cos(a), -rad * math.sin(a)))
        return out
    if kind == "circle":
        return None
    raise ValueError(f"unknown G-36 shape {kind!r}")


def shape_geom(kind: str, size: float) -> Geom:
    """Raster geometry of one object."""
    if kind == "circle":
        return Geom("circle", {"r": size / 2})
    pts = shape_points(kind, size)
    return Geom("poly", {"points": [[round(x, 3), round(y, 3)] for x, y in pts]})


def shape_cols(kind: str, size: float) -> tuple[float, float]:
    """Left and right extent (relative to the centre) of a shape."""
    pts = shape_points(kind, size)
    if pts is None:
        return -size / 2, size / 2
    xs = [p[0] for p in pts]
    return min(xs), max(xs)


def shape_rows(kind: str, size: float) -> tuple[float, float]:
    """Top and bottom extent (relative to the centre, y down) of a shape."""
    pts = shape_points(kind, size)
    if pts is None:
        return -size / 2, size / 2
    ys = [p[1] for p in pts]
    return min(ys), max(ys)


def coverage(c0: float, c1: float, left: float, right: float) -> str:
    """clear / partial / hidden of an object spanning columns [c0, c1] by [left, right]."""
    if right < c0 or left > c1:
        return "clear"
    if left <= c0 and right >= c1:
        return "hidden"
    return "partial"


def object_cols(e: Entity) -> tuple[float, float]:
    """Source columns spanned by an object entity."""
    a, b = shape_cols(e.attrs["shape"], e.attrs["size"])
    x = e.track[0]["x"]
    return x + a, x + b


def occlusion_table(rec: TaskRecord, margin: float = AMBIGUOUS_PX) -> dict[str, list[str]]:
    """Per object, per frame: ``clear``, ``partial``, ``hidden`` or ``ambiguous``."""
    mask = rec.entity("mask")
    out: dict[str, list[str]] = {}
    for e in rec.entities:
        if e.kind != "object":
            continue
        c0, c1 = object_cols(e)
        states = []
        for f in range(rec.frames):
            s = mask.state(f)
            if not s.get("visible", True):
                states.append("clear")
                continue
            left = s["x"] - MASK_W / 2
            opts = {coverage(c0, c1, left + d, left + MASK_W + d) for d in (-margin, 0.0, margin)}
            states.append(opts.pop() if len(opts) == 1 else "ambiguous")
        out[e.id] = states
    return out


def keyable(rec: TaskRecord, f: int, margin: float = AMBIGUOUS_PX) -> bool:
    """Every object clear, hidden, or partial with a visible part >= ``KEY_VISIBLE_PX``.

    States are taken with the mask edges moved by ``margin`` both ways; a partial object's
    visible width is measured with the mask grown by ``margin`` on both sides.
    """
    s = rec.entity("mask").state(f)
    if not s.get("visible", True):
        return True
    left = s["x"] - MASK_W / 2
    for e in rec.entities:
        if e.kind != "object":
            continue
        c0, c1 = object_cols(e)
        states = {coverage(c0, c1, left + d, left + MASK_W + d) for d in (-margin, 0.0, margin)}
        if states in ({"clear"}, {"hidden"}):
            continue
        runs = [(c0, min(c1, left - margin)), (max(c0, left + MASK_W + margin), c1)]
        if max(b - a for a, b in runs) < KEY_VISIBLE_PX:
            return False
    return True


def first_contact(rec: TaskRecord) -> int:
    """First frame on which any object is (unambiguously) not clear."""
    table = occlusion_table(rec)
    return min(
        f
        for f in range(rec.frames)
        if any(t[f] not in ("clear", "ambiguous") for t in table.values())
    )


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-36 record."""
    objs = sorted(clip.parameters["objects"], key=lambda o: o["id"])
    if [o["position"][0] for o in objs] != sorted(o["position"][0] for o in objs):
        raise ValueError(f"G-36 {clip.clip_id}: ids are not in left-to-right order")
    ents: list[Entity] = []
    for o in objs:
        if o["shape"] not in SHAPES:
            raise ValueError(f"G-36 {clip.clip_id}: unknown shape {o['shape']!r}")
        x, y = o["position"]
        ents.append(
            Entity(
                f"object_{o['id']}",
                "object",
                "task",
                shape_geom(o["shape"], o["size"]),
                rgb(o["color"]),
                constant_track(FRAMES, x=x, y=y),
                answer_dependent=False,
                attrs={
                    "shape": o["shape"],
                    "size": o["size"],
                    "color_rgb": list(rgb(o["color"])),
                    # The mask's floored edge leaves a 1-2 px sliver of the object's black
                    # outline, not its fill: no agreement on such frames (gate_g1 opt-in).
                    "g1_skip_outline_sliver": True,
                },
            )
        )
    smax = max(o["size"] for o in objs)
    half_h = math.floor(MASK_HALF_K * smax)
    mask_track = []
    for f in range(FRAMES):
        left = mask_left(f)
        mask_track.append(state(left + MASK_W / 2, 512.0, visible=f < GONE))
    mask = Entity(
        "mask",
        "occluder",
        "task",
        Geom("rect", {"w": MASK_W, "h": 2 * half_h}),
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
                    "shape": o["shape"],
                    "color": list(o["color"]),
                    "position": list(o["position"]),
                }
                for o in objs
            ],
            "unchanged": True,
        },  # fmt: skip
        background=BACKGROUND,
        scene={"mask_rows": [512 - half_h, 512 + half_h]},
    )
    table = occlusion_table(rec)
    for e in rec.entities:
        if e.kind == "object":
            for f, st in enumerate(table[e.id]):
                if st == "hidden":
                    e.track[f]["visible"] = False
    contact = first_contact(rec)
    if contact <= HOLD:
        raise RuntimeError(f"G-36 {clip.clip_id}: an object is covered before the release")
    events = [{"frame": HOLD, "type": "release"}]
    for e in rec.entities:
        if e.kind != "object":
            continue
        run = [f for f, st in enumerate(table[e.id]) if st == "hidden"]
        if not run:
            raise RuntimeError(f"G-36 {clip.clip_id}: {e.id} is never hidden")
        mid = (run[0] + run[-1]) / 2
        cands = sorted((f for f in run if keyable(rec, f)), key=lambda f: abs(f - mid))
        if cands:
            events.append({"frame": cands[0], "type": f"{e.id}_hidden"})
    # One frame after the source's last mask frame: on frame 30 the mask's left edge is at
    # 1024.0, exactly the frame edge, which a 3-D occluder cannot be held to.
    events.append({"frame": GONE + 1, "type": "mask_gone"})
    rec.events = sorted(events, key=lambda ev: ev["frame"])
    rec.scene["occlusion"] = {
        k: [f for f, s in enumerate(v) if s == "hidden"] for k, v in table.items()
    }
    rec.scene["first_contact"] = contact
    flags = []
    xs = sorted(object_cols(e) for e in rec.entities if e.kind == "object")
    if any(b[0] < a[1] for a, b in zip(xs, xs[1:])):
        flags.append("source_objects_overlap")
    if len(rec.events) < len([e for e in rec.entities if e.kind == "object"]) + 2:
        flags.append("object_without_hidden_key_frame")
    rec.flags = flags
    return rec
