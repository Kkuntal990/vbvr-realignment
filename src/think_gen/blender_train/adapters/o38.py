"""O-38 majority colour: every object not of the most frequent colour fades out.

Parameters (all 10,000 clips): exactly 15 ``objects``, each with ``type`` (circle / ellipse /
rectangle / triangle, ~25 % each), ``color`` (5 pure colours: red, green, blue, yellow,
magenta), ``center`` (canvas px), ``size`` (30-104 px) and ``is_majority``;
``majority_color`` and ``majority_count`` (8, 9 or 10). The v8 prompt is one constant string.

Drawing, measured 2026-11-22 on 80 staged first frames (foreground bounding boxes of 336
isolated objects, ``scripts/blender_train/o38_measure.py``):

* background (251, 253, 250); objects drawn in parameter order (later on top), each with a
  ~2 px black outline;
* circle: diameter ``size`` (fit 0.999 s + 0.5); rectangle: square of side ``size``;
  triangle: apex up, base ``size``, height ``size``, its box centred on ``center``
  (area 0.50 s^2); ellipse: width ``size``, height ``0.7 size`` (fit 0.702 s - 0.2). All
  boxes centred on ``center`` within 0.5 px.

Timing (fitted on 40 clips, 38 isolated non-majority objects; confirmed by G1 on 200): 40
frames at 16 fps; the clip is a **cross-dissolve of two whole pictures**, all 15 objects
(frame 0) and the majority objects alone (the final frame), with the first picture's
weight ``1 - (f - 10) / 19`` from frame 10 to 0 on frame 29 (measured medians within
0.012). A dissolve, not per-object fading: an object hidden under another fading object
stays hidden throughout (per-object alpha compositing showed it through the cover and
failed G1 on 38/200 clips), while a majority object hidden under a fading one appears.
The record uses the raster's crossfade opt-in: fading objects are ``xfade: before``;
majority objects are G1 ``translucent`` (they show through the dissolving cover, outline
included) and objects the source never shows beyond an outline sliver are G1
``g1_explain_only`` (``mark_unmeasurable``).

Natural staging (``natural_layout``, stored in ``scene["natural_layout"]``): sweets never
overlap there, so the design's per-sweet fade is the same picture as the dissolve.
Register over all 10,000 clips (``objects_overlap`` 7,933; ``hidden_object`` 2,376;
``hidden_majority`` 1,497; ``visible_majority_differs`` 2; layout converged 10,000/10,000;
a sweet moves 0 px median, 49 px p90, 261 px max; the most-moved sweet of a clip 70 px
median, 171 px p99).

Source facts kept as flags (the overlap register, plan 5.3 / D6), from the source footprints
(``overlap_census``):

* ``objects_overlap`` - two source shapes share pixels (physical sweets cannot);
* ``hidden_object`` - an object shows less than half of its area on frame 0;
* ``hidden_majority`` - a majority object shows less than half its area on frame 0, so the
  first frame understates the majority count (the eval flag on bench 00002);
* ``visible_majority_differs`` - counting only objects at least half visible on frame 0
  gives a different (or tied) majority colour than the parameters.
"""

from __future__ import annotations

import math

import numpy as np

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-38"
FRAMES, FPS = 40, 16.0
FADE_START, FADE_END = 10, 29
BACKGROUND = (251, 253, 250)
ELLIPSE_H = 0.7
HALF_VISIBLE = 0.5


def alpha(f: int) -> float:
    """Alpha of a fading (non-majority) object on frame ``f``."""
    return max(0.0, min(1.0, 1.0 - (f - FADE_START) / (FADE_END - FADE_START)))


def fading_track(cx: float, cy: float, frames: int = FRAMES) -> list[dict]:
    """Track of a fading object: a member of the first picture of the cross-dissolve."""
    out = []
    for f in range(frames):
        a = alpha(f)
        out.append(state(cx, cy, visible=a > 0.0, alpha=round(a, 4), xfade_t=round(1 - a, 4)))
    return out


def footprint(kind: str, size: float) -> Geom:
    """Source geometry of one object (canvas px, centred on its ``center``)."""
    h = size / 2
    if kind == "circle":
        return Geom("circle", {"r": h})
    if kind == "rectangle":
        return Geom("rect", {"w": float(size), "h": float(size)})
    if kind == "triangle":
        return Geom("poly", {"points": [[0.0, -h], [h, h], [-h, h]]})
    if kind == "ellipse":
        # A 24-gon ellipse: the raster has circles, not ellipses.
        t = np.linspace(0, 2 * np.pi, 48, endpoint=False)
        pts = np.stack([h * np.cos(t), ELLIPSE_H * h * np.sin(t)], 1)
        return Geom("poly", {"points": np.round(pts, 2).tolist()})
    raise ValueError(f"unknown object type {kind}")


def _box(o: dict) -> tuple[float, float, float, float]:
    """Source bounding box (x0, y0, x1, y1) of one object."""
    (cx, cy), h = o["center"], o["size"] / 2
    hy = ELLIPSE_H * h if o["type"] == "ellipse" else h
    return cx - h, cy - hy, cx + h, cy + hy


def _inside(o: dict, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """Which pixel centres ``(xs, ys)`` the source shape covers."""
    (cx, cy), h = o["center"], o["size"] / 2
    u, v = xs - cx, ys - cy
    if o["type"] == "circle":
        return u * u + v * v <= h * h
    if o["type"] == "ellipse":
        return (u / h) ** 2 + (v / (ELLIPSE_H * h)) ** 2 <= 1
    if o["type"] == "rectangle":
        return (np.abs(u) <= h) & (np.abs(v) <= h)
    # apex (0, -h), base corners (+-h, h): |u| <= (v + h) / 2
    return (v <= h) & (np.abs(u) <= (v + h) / 2)


def _grid(x0: float, y0: float, x1: float, y1: float) -> tuple[np.ndarray, np.ndarray]:
    xs = np.arange(np.floor(x0), np.ceil(x1) + 1) + 0.5
    ys = np.arange(np.floor(y0), np.ceil(y1) + 1) + 0.5
    return np.meshgrid(xs, ys)


def _meets(a: tuple, b: tuple) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def overlap_census(objects: list[dict]) -> dict:
    """Overlap facts of one clip from the source footprints (parameter order = draw order)."""
    boxes = [_box(o) for o in objects]
    n = len(objects)
    pairs = 0
    for i in range(n):
        for j in range(i + 1, n):
            if not _meets(boxes[i], boxes[j]):
                continue
            a, b = boxes[i], boxes[j]
            X, Y = _grid(max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3]))
            if (_inside(objects[i], X, Y) & _inside(objects[j], X, Y)).any():
                pairs += 1
    visible = []
    for i in range(n):
        X, Y = _grid(*boxes[i])
        # Only the part on the canvas counts as the object's area.
        own = _inside(objects[i], X, Y) & (X >= 0) & (X < 1024) & (Y >= 0) & (Y < 1024)
        area = int(own.sum())
        cover = np.zeros_like(own)
        for j in range(i + 1, n):
            if _meets(boxes[i], boxes[j]):
                cover |= _inside(objects[j], X, Y)
        visible.append(float((own & ~cover).sum()) / area if area else 0.0)
    counts: dict[str, int] = {}
    for o, v in zip(objects, visible):
        if v >= HALF_VISIBLE:
            counts[o["color_name"]] = counts.get(o["color_name"], 0) + 1
    top = max(counts.values()) if counts else 0
    leaders = [c for c, n in counts.items() if n == top]
    return {
        "pairs": pairs,
        "visible": [round(v, 3) for v in visible],
        "visible_leaders": leaders,
    }


# --- Natural staging layout (used by the design; pure Python, also runs in Blender) -------
# World units of the eval builder: canvas px * S, origin at the canvas centre, y up.
S = 12 / 1024
# Sweet size floor (verifier span >= 24 px at 512^2): the source size range 30-104 px maps
# affinely onto 60-116 px, keeping the size order (a 30 px sweet would span ~13 px).
SIZE_LO, SIZE_HI, EFF_LO, EFF_HI = 30.0, 104.0, 60.0, 116.0
# Footprint of the eval's wrapped sweet: body ellipsoid semi-axes 0.36 w x 0.425 h, twisted
# wrapper ends out to 0.49 w; plus a clearance gap.
FOOT_X, FOOT_Y, GAP = 0.49, 0.43, 0.06
FIELD = 5.9  # sweets stay inside |x|, |y| <= FIELD (camera frames +-6.25)
# Props of ``review_new_scenes.bakery_props`` as world AABBs (x0, y0, x1, y1), with margin.
PROPS = (
    (-5.85, 4.90, -3.15, 5.90),  # folded tea towel
    (0.78, 5.20, 4.22, 5.80),  # rolling pin with handles
    (4.65, 4.65, 5.75, 5.75),  # flour bowl
    (-5.70, -5.85, -4.15, -5.05),  # bench scraper and grip
    (2.75, -5.97, 5.05, -4.83),  # recipe sheet
)


def sweet_size(o: dict) -> tuple[float, float]:
    """World (w, h) of the natural sweet for one source object (see ``SIZE_LO``)."""
    s = EFF_LO + (o["size"] - SIZE_LO) * (EFF_HI - EFF_LO) / (SIZE_HI - SIZE_LO)
    return s * S, s * S * (ELLIPSE_H if o["type"] == "ellipse" else 1.0)


def natural_layout(objects: list[dict], step: float = 0.02, reach: float = 6.0) -> dict:
    """Non-overlapping sweet positions near the source centres (overlap policy, D6).

    Physical sweets cannot interpenetrate, and a sweet hidden under another would leave the
    first frame unable to show the count the answer depends on. Sweets are placed one at a
    time, largest first (ties in parameter order); each takes its source centre when its
    footprint (an axis-aligned box around the wrapped sweet plus ``GAP``) is free of the
    sweets already placed, the props and the field edge, else the nearest free point on
    rings of radius ``step``, ``2 step``, ... (64 directions each). Deterministic.

    Returns ``{"xy": [(x, y)...] world, "size": [(w, h)...] world, "moved_px": [...]}``;
    raises ``ValueError`` if a sweet finds no free point within ``reach``.
    """
    size = [sweet_size(o) for o in objects]
    half = [(FOOT_X * w + GAP / 2, FOOT_Y * h + GAP / 2) for w, h in size]
    start = [((o["center"][0] - 512) * S, (512 - o["center"][1]) * S) for o in objects]
    placed: list[tuple[float, float, float, float]] = []
    pos: list[tuple[float, float] | None] = [None] * len(objects)

    def free(x: float, y: float, hx: float, hy: float) -> bool:
        if abs(x) > FIELD - hx or abs(y) > FIELD - hy:
            return False
        for x0, y0, x1, y1 in PROPS:
            if x + hx > x0 and x - hx < x1 and y + hy > y0 and y - hy < y1:
                return False
        return all(abs(x - px) >= hx + qx or abs(y - py) >= hy + qy for px, py, qx, qy in placed)

    dirs = [(math.cos(2 * math.pi * k / 64), math.sin(2 * math.pi * k / 64)) for k in range(64)]
    order = sorted(range(len(objects)), key=lambda i: (-size[i][0] * size[i][1], i))
    for i in order:
        (x, y), (hx, hy) = start[i], half[i]
        found = (x, y) if free(x, y, hx, hy) else None
        r = step
        while found is None and r <= reach:
            for dx, dy in dirs:
                if free(x + r * dx, y + r * dy, hx, hy):
                    found = (x + r * dx, y + r * dy)
                    break
            r += step
        if found is None:
            raise ValueError("no free place for a sweet")
        pos[i] = found
        placed.append((found[0], found[1], hx, hy))
    return {
        "xy": [(round(p[0], 4), round(p[1], 4)) for p in pos],
        "size": [(round(w, 4), round(h, 4)) for w, h in size],
        "moved_px": [round(math.dist(p, q) / S, 1) for p, q in zip(pos, start)],
    }


def mark_unmeasurable(rec: TaskRecord) -> None:
    """Declare objects the source never shows away from an outline as G1 explain-only.

    An object covered by objects drawn after it, in every picture it belongs to (all
    objects for the first; the majority alone for the last), shows at most a sliver inside
    its own 3 px boundary band, where the source draws the cover's dark outline: its colour
    cannot be measured (G1 measured agreement 0.00-0.40 on such slivers, "never visible" on
    fully covered ones; 13 of 200 staged clips). The record keeps the object; G1 only stops
    scoring its colour (``g1_explain_only``), and ``hidden_object`` flags the clip.
    """
    import cv2

    from think_gen.blender_train.raster import visible_masks

    band = np.ones((2 * 3 + 1,) * 2, np.uint8)
    first = visible_masks(rec, 0)
    final = visible_masks(rec, rec.frames - 1)
    for e in rec.entities:
        pics = [first[e.id]] + ([final[e.id]] if e.attrs["majority"] else [])
        if not any(cv2.erode(m.astype(np.uint8), band).any() for m in pics):
            e.attrs["g1_explain_only"] = True


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-38 record."""
    p = clip.parameters
    objs = p["objects"]
    major = tuple(p["majority_color"])
    if [o["is_majority"] for o in objs] != [tuple(o["color"]) == major for o in objs]:
        raise ValueError(f"{clip.clip_id}: is_majority disagrees with majority_color")
    if sum(o["is_majority"] for o in objs) != p["majority_count"]:
        raise ValueError(f"{clip.clip_id}: majority_count disagrees with the objects")
    names: dict[str, int] = {}
    for o in objs:
        names[o["color_name"]] = names.get(o["color_name"], 0) + 1
    tops = sorted(names.values(), reverse=True)
    if len(tops) > 1 and tops[0] == tops[1]:
        raise ValueError(f"{clip.clip_id}: tied majority")
    census = overlap_census(objs)
    flags = []
    if census["pairs"]:
        flags.append("objects_overlap")
    if min(census["visible"]) < HALF_VISIBLE:
        flags.append("hidden_object")
    if any(v < HALF_VISIBLE for o, v in zip(objs, census["visible"]) if o["is_majority"]):
        flags.append("hidden_majority")
    if census["visible_leaders"] != [p["majority_color_name"]]:
        flags.append("visible_majority_differs")
    layout = natural_layout(objs)
    if max(layout["moved_px"]) > 0:
        flags.append("restaged_apart")
    ents = []
    for k, o in enumerate(objs):
        cx, cy = o["center"]
        if o["is_majority"]:
            # alpha 1.0 (no fade) makes G1 compare it with the dissolved raster, see below.
            track = constant_track(FRAMES, x=cx, y=cy, alpha=1.0)
        else:
            track = fading_track(cx, cy)
        ents.append(
            Entity(
                f"object_{k}",
                f"{o['type']}_object",
                "task",
                footprint(o["type"], o["size"]),
                tuple(o["color"]),
                track,
                answer_dependent=not o["is_majority"],
                attrs={
                    # A majority object belongs to both pictures of the dissolve, so it shows
                    # through every fading object drawn over it - outline included (the
                    # G1 edge band of an occluded boundary was missing: 00001396). G1
                    # ``translucent`` measures its whole outline against the dissolve.
                    **({"translucent": True} if o["is_majority"] else {"xfade": "before"}),
                    "type": o["type"],
                    "size": o["size"],
                    "color_name": o["color_name"],
                    "majority": bool(o["is_majority"]),
                    "visible0": census["visible"][k],
                },
            )
        )
    rec = TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "majority_color": list(major),
            "majority_name": p["majority_color_name"],
            "majority_count": p["majority_count"],
            "kept": [f"object_{k}" for k, o in enumerate(objs) if o["is_majority"]],
        },
        background=BACKGROUND,
        scene={
            "overlap_pairs": census["pairs"],
            "counts": names,
            "natural_layout": layout,
        },
        events=[
            {"frame": FADE_START, "type": "fade_start"},
            {"frame": (FADE_START + FADE_END) // 2, "type": "fade_midway"},
            {"frame": FADE_END, "type": "fade_end"},
        ],
        flags=flags,
    )
    mark_unmeasurable(rec)
    return rec
