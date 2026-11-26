"""G-43 understand scene structure: draw a green box around the room of the asked type.

Parameters (all 10,000 clips): ``rooms`` (4, 6 or 9 rectangles ``[x0, y0, x1, y1]`` tiling
60..964 px as a 2x2, 3x2, 2x3 or 3x3 grid; types kitchen / living / bedroom / bathroom /
storage, repeats allowed), ``target_index`` and ``target_type``. The target type is unique in
its clip in 10,000 of 10,000 (storage is never a target). Room interiors are >= 220 px.

Facts measured 2026-11-21 on the staged clips (``scripts/blender_train/g43_measure.py``):

* every clip is 28 frames at 16 fps (200/200); nothing moves;
* background (249, 254, 248); each room rectangle is outlined 10 px *inward* in wall grey
  (56, 60, 55), so a partition between two rooms reads ~19-20 px; room floors are pastel
  tints within 15 RGB of the background (kitchen 255,250,238; bathroom 235,247,253; storage
  239,244,238; bedroom 244,247,254; living 249,243,238);
* the answer box is a 16 px band (68, 139, 67) just *outside* the target rectangle
  (pixels ``x0-16 .. x0-1`` and ``x1+1 .. x1+16``), drawn over the neighbouring rooms' walls;
* it fades in by alpha blending, opacity ``(f - 3.5) / 17.5`` clamped to [0, 1]: 0 up to
  frame 3, first drawn on frame 4 (0.03), opaque from frame 21 (20 clips, max deviation
  from the median curve 0.003; every frame of all 200 clips in G1).

Not in the parameters: the furniture icons, windows and door stubs the source draws in
every room. They are placed per clip by the lost generator (one template per room type,
scaled to the room) and are not task state, so the record does not carry the source's
icons. :func:`furniture` lays out the same template, from room type and rectangle only, for
the natural design (the eval builder's item schema); :func:`calibrate` (G1 only) masks the
source icons as ``g1_ignore`` cells so the gate still sees every wall and the box.
"""

from __future__ import annotations

import math
import random

import cv2
import numpy as np

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-43"
FRAMES, FPS = 28, 16.0
BACKGROUND = (249, 254, 248)
WALL = (56, 60, 55)
GREEN = (68, 139, 67)
WALL_PX = 9.5  # inward wall band: pixels x0 .. x0 + 9
BOX_OUT, BOX_IN = 16.0, 0.5  # box band: rect grown by 16 px outside, 0.5 px inside
FADE_START, FADE_FRAMES = 3.5, 17.5
FLOOR = {
    "kitchen": (255, 250, 238),
    "bathroom": (235, 247, 253),
    "storage": (239, 244, 238),
    "bedroom": (244, 247, 254),
    "living": (249, 243, 238),
}
IGNORE_CELL = 8  # px; calibrate masks source icons in cells of this size
MAX_HOLE_PX = 12000  # largest enclosed icon interior calibrate fills (a bathtub ~10,000)
MIN_OVER_WALL_PX = 20  # non-wall area inside a wall band that calibrate treats as an icon


def box_alpha(f: int) -> float:
    """Measured opacity of the green box on frame ``f``."""
    return round(min(max((f - FADE_START) / FADE_FRAMES, 0.0), 1.0), 4)


def first_box_frame() -> int:
    """First frame on which the box is drawn at all."""
    return next(f for f in range(FRAMES) if box_alpha(f) > 0)


def _band(outer: list[float], inner: list[float]) -> list[list[float]]:
    """Hollow rectangle as one polygon (outer ring, bridge, inner ring reversed)."""
    ox0, oy0, ox1, oy1 = outer
    ix0, iy0, ix1, iy1 = inner
    return [
        [ox0, oy0], [ox1, oy0], [ox1, oy1], [ox0, oy1], [ox0, iy0],
        [ix0, iy0], [ix0, iy1], [ix1, iy1], [ix1, iy0], [ox0, iy0],
    ]  # fmt: skip


def _local(pts: list[list[float]], cx: float, cy: float) -> list[list[float]]:
    return [[round(x - cx, 2), round(y - cy, 2)] for x, y in pts]


def interior(rect: list[float]) -> list[float]:
    """Room floor inside its walls as ``[x, y, w, h]`` (the eval builder's room bbox)."""
    x0, y0, x1, y1 = rect
    return [round(x0 + 10, 1), round(y0 + 10, 1), round(x1 - x0 - 20, 1), round(y1 - y0 - 20, 1)]


# ---------------------------------------------------------------- furniture layout


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _bb(x: float, y: float, w: float, h: float) -> list[float]:
    return [round(x, 1), round(y, 1), round(w, 1), round(h, 1)]


def _storage(ix, iy, iw, ih, j):
    def rack(x, y, w, h, wall, nbins):
        bw, bh = (w - 10) / 2.4, (w - 10) / 2.4 * 0.68
        slots = [(x + 2, y + 4), (x + bw + 7, y + 4), (x + 2, y + bh + 9)]
        pal = [(175, 160, 140), (160, 179, 161), (141, 158, 174)]
        bins = [{"bbox": _bb(sx, sy, bw, bh), "rgb": list(pal[k])}
                for k, (sx, sy) in enumerate(slots[:nbins])]  # fmt: skip
        return {"type": "rack", "bbox": _bb(x, y, w, h), "bins": bins, "wall": wall}

    rw = _clamp(0.22 * iw * j(), 50, 112)
    rh = _clamp(0.52 * ih * j(), 130, 266)
    return [
        rack(ix + 8, iy + 8, rw, rh, "left", 3),
        rack(ix + iw - rw - 8, iy + ih - rh - 8, rw, rh * 0.95, "right", 2),
    ]


def _bedroom(ix, iy, iw, ih, j):
    bw = _clamp(0.5 * iw * j(), 85, 280)
    bd = _clamp(0.32 * ih * j(), 90, 125)
    ns = _clamp(0.11 * iw * j(), 24, 60)
    ww = _clamp(0.15 * iw * j(), 32, 70)
    wh = _clamp(0.36 * ih * j(), 90, 184)
    return [
        {"type": "bed", "bbox": _bb(ix + 10, iy + 10, bw, bd), "head": "top", "pillows": 2},
        {
            "type": "nightstand",
            "bbox": _bb(ix + 10 + bw + 10, iy + 12, ns, ns * 0.85),
            "lamp": True,
        },  # fmt: skip
        {
            "type": "wardrobe",
            "bbox": _bb(ix + iw - ww - 10, iy + ih - wh - 10, ww, wh),
            "wall": "right",
        },  # fmt: skip
    ]


def _kitchen(ix, iy, iw, ih, j):
    d = _clamp(0.12 * min(iw, ih) + 14, 40, 56)
    run = _clamp(0.45 * iw * j(), 120, 230)
    leg = _clamp(0.38 * ih * j(), 60, 170)
    x0, y0 = ix + 6, iy + 6
    sw = _clamp(0.28 * run, 38, 70)
    hw = _clamp(0.38 * run, 52, 100)
    fw = _clamp(0.12 * iw * j(), 30, 60)
    fh = _clamp(0.36 * ih * j(), 92, 184)
    aw = d * 0.8
    return [
        {"type": "counter", "bbox": _bb(x0, y0, run, d), "wall": "top"},
        {"type": "counter", "bbox": _bb(x0 + run - d, y0 + d, d, leg), "wall": "left"},
        {"type": "sink", "bbox": _bb(x0 + 6, y0 + d * 0.15, sw, d * 0.7)},
        {"type": "hob", "bbox": _bb(x0 + run - hw - 4, y0 + 3, hw, d - 6)},
        {
            "type": "appliance",
            "bbox": _bb(x0 + run - d + (d - aw) / 2, y0 + d + 8, aw, aw * 0.8),
            "embedded": True,
        },  # fmt: skip
        {
            "type": "fridge",
            "bbox": _bb(ix + iw - fw - 6, iy + ih - fh - 6, fw, fh),
            "wall": "right",
        },  # fmt: skip
    ]


def _living(ix, iy, iw, ih, j):
    items = []
    tw = _clamp(0.25 * iw * j(), 56, 123)
    td = _clamp(0.12 * ih, 40, 56)
    items.append({"type": "tv_unit", "bbox": _bb(ix + iw - tw - 8, iy + 6, tw, td), "wall": "top"})
    sd = _clamp(0.17 * ih, 47, 70)
    sw = _clamp(0.5 * iw * j(), 120, 265)
    sofa_y = iy + ih - sd - 6
    items.append({"type": "sofa", "bbox": _bb(ix + 8, sofa_y, sw, sd), "wall": "bottom",
                  "seats": 3 if sw >= 150 else 2})  # fmt: skip
    bw = _clamp(0.07 * iw, 18, 40)
    bh = _clamp(0.26 * ih * j(), 64, 130)
    items.append({"type": "bookshelf", "bbox": _bb(ix + 6, iy + 10, bw, bh), "wall": "left",
                  "shelves": 4})  # fmt: skip
    ac = _clamp(0.12 * min(iw, ih), 34, 56)
    if iy + 10 + bh + 8 + ac < sofa_y - 8:
        items.append({"type": "armchair", "bbox": _bb(ix + 6, iy + 10 + bh + 8, ac, ac),
                      "wall": "left"})  # fmt: skip
    # Dining set in the free middle: a table with chairs above and below, on a rug.
    left = ix + 6 + max(bw, ac) + 14
    right = ix + iw - 10
    top = iy + 6 + td + 10
    bottom = sofa_y - 10
    cx, cy = (left + right) / 2, (top + bottom) / 2
    n = 3 if right - left >= 150 else 2
    pitch = 36
    tab_w = (n - 1) * pitch + 30
    tab_h = _clamp(0.12 * ih, 28, 44)
    items.append({"type": "rug", "bbox": _bb(left, top, right - left, bottom - top)})
    items.append({"type": "table", "bbox": _bb(cx - tab_w / 2, cy - tab_h / 2, tab_w, tab_h),
                  "centrepiece": True})  # fmt: skip
    for k in range(n):
        px = cx - (n - 1) * pitch / 2 + k * pitch
        for sy in (-1, 1):
            py = cy + sy * (tab_h / 2 + 15)
            items.append({"type": "chair", "bbox": _bb(px - 9, py - 9, 18, 18)})
    return items


def _bathroom(ix, iy, iw, ih, j):
    tw = _clamp(0.16 * iw * j(), 50, 68)
    th = _clamp(0.2 * ih * j(), 55, 66)
    vw = _clamp(0.17 * iw * j(), 42, 90)
    vd = 24
    vx = ix + iw - vw - 10
    bs = _clamp(0.12 * iw, 30, 42)
    tbw = _clamp(0.5 * iw * j(), 120, 260)
    tbd = _clamp(0.24 * ih, 60, 70)
    tub_y = iy + ih - tbd - 3
    return [
        {"type": "toilet", "bbox": _bb(ix + 4, iy + 4, tw, th), "cistern": "top"},
        {"type": "vanity", "bbox": _bb(vx, iy + 4, vw, vd), "wall": "top"},
        {"type": "mirror", "bbox": _bb(vx + 4, iy - 12, vw - 8, 14)},
        {"type": "basin", "bbox": _bb(vx - bs - 8, iy + 4, bs, bs)},
        {"type": "towel_rail", "bbox": _bb(ix + iw - 34, iy + 4 + vd + 14, 26, 42)},
        {
            "type": "bathtub",
            "bbox": _bb(ix + 3, tub_y, tbw, tbd),
            "wall": "bottom",
            "drain": [round(ix + 3 + tbw * 0.8, 1), round(tub_y + tbd / 2, 1)],
        },  # fmt: skip
    ]


LAYOUTS = {
    "storage": _storage,
    "bedroom": _bedroom,
    "kitchen": _kitchen,
    "living": _living,
    "bathroom": _bathroom,
}
# Items allowed to overlap another item of the same room (they sit on or under it).
STACKED = {"sink", "hob", "appliance", "rug", "table", "chair", "mirror"}


def furniture(rooms: list[dict], key: str) -> list[dict]:
    """Per-room furniture in the eval builder's schema, from room type and rectangle only.

    The source's own icon template, scaled to the room, with a deterministic +-8 % size
    jitter seeded by ``key`` (nuisance variation; the icons are not task state).
    """
    out = []
    for i, r in enumerate(rooms):
        rng = random.Random(f"{FAMILY}:{key}:{i}")

        def j(rng: random.Random = rng) -> float:
            return 1 + rng.uniform(-0.08, 0.08)

        ix, iy, iw, ih = interior(r["rect"])
        items = LAYOUTS[r["type"]](ix, iy, iw, ih, j)
        out.append({"bbox": [ix, iy, iw, ih], "kind": r["type"], "items": items})
    return out


def layout_problems(rooms: list[dict]) -> list[str]:
    """Containment and overlap faults of a furniture layout (empty when clean)."""
    bad = []

    def inside(b, room, pad=0.0):
        x, y, w, h = b
        rx, ry, rw, rh = room
        return x >= rx - pad and y >= ry - pad and x + w <= rx + rw + pad and y + h <= ry + rh + pad

    def hit(a, b):
        return not (a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or
                    a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1])  # fmt: skip

    for k, room in enumerate(rooms):
        items = room["items"]
        for it in items:
            if it["type"] != "mirror" and not inside(it["bbox"], room["bbox"]):
                bad.append(f"room {k}: {it['type']} outside the room")
            if min(it["bbox"][2:]) <= 0:
                bad.append(f"room {k}: {it['type']} has no size")
            for bn in it.get("bins", []):
                if not inside(bn["bbox"], it["bbox"], 0.5):
                    bad.append(f"room {k}: bin outside its rack")
        solid = [it for it in items if it["type"] not in STACKED]
        for a in range(len(solid)):
            for b in range(a + 1, len(solid)):
                if hit(solid[a]["bbox"], solid[b]["bbox"]):
                    pair = (solid[a]["type"], solid[b]["type"])
                    if pair in (("counter", "counter"),):
                        continue
                    bad.append(f"room {k}: {pair[0]} overlaps {pair[1]}")
        kinds = {it["type"] for it in items}
        if room["kind"] == "living":
            rug = next(it for it in items if it["type"] == "rug")["bbox"]
            others = [it for it in items if it["type"] in ("table", "chair")]
            for it in others:
                if not inside(it["bbox"], rug):
                    bad.append(f"room {k}: {it['type']} off the rug")
            for it in solid:
                if hit(it["bbox"], rug):
                    bad.append(f"room {k}: rug under {it['type']}")
        if room["kind"] == "kitchen":
            on = [it for it in items if it["type"] in ("sink", "hob")]
            if hit(on[0]["bbox"], on[1]["bbox"]):
                bad.append(f"room {k}: sink overlaps hob")
            if not {"sink", "hob", "fridge"} <= kinds:
                bad.append(f"room {k}: kitchen incomplete")
    return bad


# ---------------------------------------------------------------- record


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-43 record."""
    p = clip.parameters
    rooms = p["rooms"]
    ti = int(p["target_index"])
    ents: list[Entity] = []
    for i, r in enumerate(rooms):
        x0, y0, x1, y1 = (float(v) for v in r["rect"])
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        ents.append(
            Entity(
                f"floor_{i}",
                "room_floor",
                "static",
                Geom("poly", {"points": _local([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], cx, cy)}),
                FLOOR[r["type"]],
                constant_track(FRAMES, x=cx, y=cy),
                attrs={"room": i, "g1_explain_only": True},
            )
        )
    for i, r in enumerate(rooms):
        x0, y0, x1, y1 = (float(v) for v in r["rect"])
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        inner = [x0 + WALL_PX, y0 + WALL_PX, x1 - WALL_PX, y1 - WALL_PX]
        ents.append(
            Entity(
                f"room_{i}",
                "room",
                "task",
                Geom("poly", {"points": _local(_band([x0, y0, x1, y1], inner), cx, cy)}),
                WALL,
                constant_track(FRAMES, x=cx, y=cy),
                attrs={"type": r["type"], "rect": [round(float(v), 3) for v in r["rect"]]},
            )
        )
    x0, y0, x1, y1 = (float(v) for v in rooms[ti]["rect"])
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    outer = [x0 - BOX_OUT, y0 - BOX_OUT, x1 + BOX_OUT, y1 + BOX_OUT]
    inner = [x0 - BOX_IN, y0 - BOX_IN, x1 + BOX_IN, y1 + BOX_IN]
    ents.append(
        Entity(
            "box",
            "highlight_box",
            "task",
            Geom("poly", {"points": _local(_band(outer, inner), cx, cy)}),
            GREEN,
            [state(cx, cy, visible=box_alpha(f) > 0, alpha=box_alpha(f)) for f in range(FRAMES)],
            answer_dependent=True,
            attrs={"target": f"room_{ti}"},
        )
    )
    first = first_box_frame()
    n = len(rooms)
    cols = len({round(float(r["rect"][0])) for r in rooms})
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "target_index": ti,
            "target_type": p["target_type"],
            "target_rect": [round(float(v), 3) for v in rooms[ti]["rect"]],
        },
        background=BACKGROUND,
        scene={
            "room_rects": [[float(v) for v in r["rect"]] for r in rooms],
            "room_types": [r["type"] for r in rooms],
            "grid": [cols, n // cols],
            "furniture": furniture(rooms, clip.clip_id),
            "furniture_source": "room-type template (not in parameters)",
        },
        events=[
            {"frame": first - 1, "type": "before_box"},
            {"frame": first, "type": "box_appears"},
            {"frame": next(f for f in range(FRAMES) if box_alpha(f) >= 1.0), "type": "box_opaque"},
        ],
        flags=[],
    )


def calibrate(rec: TaskRecord, first_frame: np.ndarray) -> TaskRecord:
    """G1 only: mask the source's furniture icons, windows and door stubs (not task state).

    Icon pixels are the first frame's foreground except wall-coloured pixels in the wall
    bands of the *parameter* rectangles (``scene["room_rects"]``, never the record's own
    entity geometry), after a 3 x 3 opening that drops the walls' anti-aliased edges. They are
    added to ``g1_ignore`` as 8 px cells. Walls and the box (absent on frame 0) stay checked.
    """
    im = first_frame.astype(np.float32)
    fg = np.linalg.norm(im - np.asarray(BACKGROUND, np.float32), axis=-1) > 60
    dark = np.linalg.norm(im - np.asarray(WALL, np.float32), axis=-1) <= 60
    band = np.zeros(fg.shape, bool)
    for x0, y0, x1, y1 in rec.scene["room_rects"]:
        a0, b0 = max(int(math.floor(x0)) - 3, 0), max(int(math.floor(y0)) - 3, 0)
        a1, b1 = int(math.ceil(x1)) + 4, int(math.ceil(y1)) + 4
        band[b0:b1, a0:a1] = True
        band[int(y0) + 14 : int(y1) - 13, int(x0) + 14 : int(x1) - 13] = False
    icons = (fg & ~(band & dark)).astype(np.uint8)
    icons = cv2.morphologyEx(icons, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(icons, connectivity=8)
    keep = np.zeros(n, bool)
    keep[1:] = stats[1:, cv2.CC_STAT_AREA] >= 40
    icons = keep[lab]
    # An icon drawn across a wall (bathroom mirrors) has a pale interior, within 60 RGB of
    # the background, so it is not foreground; the box fades in over it. Inside the core of
    # a parameter wall band the source is wall grey unless an icon covers it, so every
    # non-wall pixel there is icon.
    core = np.zeros(fg.shape, bool)
    for x0, y0, x1, y1 in rec.scene["room_rects"]:
        a0, b0, a1, b1 = (int(round(v)) for v in (x0, y0, x1, y1))
        core[b0 + 1 : b1 - 1, a0 + 1 : a1 - 1] = True
        core[b0 + 9 : b1 - 9, a0 + 9 : a1 - 9] = False
    over = (core & ~dark).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(over, connectivity=8)
    keep = np.zeros(n, bool)
    keep[1:] = stats[1:, cv2.CC_STAT_AREA] >= MIN_OVER_WALL_PX
    icons = icons | keep[lab]
    # Window panes are pale blue about 60 RGB from the background, so codec noise moves
    # them in and out of the foreground from frame to frame: fill the small holes that
    # icon outlines and walls enclose. Room floors are holes too, but at least 220 x 220 px
    # less their furniture, far above the cap.
    solid = icons | (fg & band & dark)
    n, lab, stats, _ = cv2.connectedComponentsWithStats((~solid).astype(np.uint8), connectivity=4)
    small = stats[:, cv2.CC_STAT_AREA] < MAX_HOLE_PX
    small[0] = small[lab[0, 0]] = False
    icons = icons | small[lab]
    c = IGNORE_CELL
    h, w = icons.shape
    cells = icons[: h // c * c, : w // c * c].reshape(h // c, c, w // c, c).any(axis=(1, 3))
    rects = []
    for r in range(cells.shape[0]):
        row, x = cells[r], 0
        while x < row.size:
            if row[x]:
                x1 = x
                while x1 < row.size and row[x1]:
                    x1 += 1
                rects.append([x * c, r * c, x1 * c, (r + 1) * c])
                x = x1
            else:
                x += 1
    rec.scene["g1_ignore"] = rects
    rec.scene["g1_icon_px"] = int(icons.sum())
    return rec
