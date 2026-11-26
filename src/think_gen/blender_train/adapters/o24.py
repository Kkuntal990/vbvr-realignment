"""O-24 domino chain with one gap: which domino is the last to fall.

Parameters (profiled over all 10,000 clips): 7-12 dominoes on one row (``center`` y is the
same for every piece), sorted by x; neighbour spacing 55-95 px except the single gap of
170-250 px after piece ``answer`` (1-based; ``gap_after`` == ``answer - 1``, 0-based);
pieces ``1..answer`` have ``is_fallen`` (answer 2-10). ``color`` is the clip's *final*
colour: fallen pieces carry the fall red (231, 76, 60), standing pieces one per-clip
colour from a 10-colour palette. 3,276 clips place pieces beyond x = 1024 (none of them
falls; 209 clips put the first standing piece, the gap's far side, off canvas).

Timing (measured 2026-11-22 per frame on staged clips; frame counts 200/200): domino
``k`` (0-based) turns red on frame ``10 + 6k`` while still upright, then rotates
clockwise about its bottom-left corner by 15 deg per frame on frames ``11 + 6k`` ..
``15 + 6k`` and rests at 75 deg (cartoon: it lies on its neighbour, not on the ground).
After the last fall: a distance annotation (orange bracket from the fallen tip to the next
piece plus a ``<float>px`` label) on frames ``T = 10 + 6*answer`` .. ``T + 11``, then a red
"TOO FAR!" bracket under the gap from ``T + 12`` and a green ellipse around the last fallen
piece from ``T + 24``; the clip ends 20 frames later: frames = ``54 + 6 * answer``.

Drawing: background (251, 253, 250); a 4 px brown ground line at ``cy + h/2``; a "PUSH ->"
label left of the first piece on frames 0-9; a title band (y < 100) whose text changes per
phase and ends by stating the answer ("Chain stopped at Domino #N") - not task content,
ignored by G1 and not staged. The green ellipse is 58 x 43 px (semi-axes, 3-4 px stroke)
centred 15 px right of the last fallen piece's centre and 20 px above the ground line.

Not in the parameters: piece width and height (random per clip, ~36-46 x 130-148 px
outer) and the ground colour. The record carries a nominal size; :func:`calibrate` reads
the true size and ground colour from the source's first frame for gate G1 only and
corrects the tracks (the pivot is a corner, so the centre path depends on the size).
"""

from __future__ import annotations

import math

import numpy as np

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import (
    Entity,
    Geom,
    TaskRecord,
    constant_track,
    rgb,
    state,
)

FAMILY = "O-24"
FPS = 16.0
FIRST_FALL, STEP, DEG_PER_FRAME, FALL_FRAMES = 10, 6, 15.0, 5
REST_DEG = DEG_PER_FRAME * FALL_FRAMES  # 75
ANNOTATION_GAP = 12  # frames between distance label, TOO FAR! and the green ellipse
TAIL = 20  # frames after the ellipse appears
NOMINAL_W, NOMINAL_H = 38.0, 138.0
BACKGROUND = (251, 253, 250)
FALL_RED = (231, 76, 60)
GROUND = (99, 65, 33)
GROUND_PX = 4
EDGE_SLIVER_PX = 12
LABEL_DARK = (31, 33, 30)
MEASURE_ORANGE = (243, 156, 18)
# The bracket is a 2 px orange line. When it straddles a 2 x 2 chroma block of the source's
# 4:2:0 encoding (half of the clips) it decodes as a half-chroma core flanked by a pale
# halo, both > 60 RGB from the drawn orange (measured on 00000233, 00000266).
MEASURE_CORE, MEASURE_HALO = (210, 167, 87), (255, 249, 168)
TOO_FAR_RED = (192, 57, 43)
RING_GREEN = (46, 204, 113)
RING_DX, RING_DY = 15.0, -20.0  # centre relative to (last fallen x, ground y)
RING_A, RING_B, RING_W = 58.0, 43.5, 3.5


def frame_count(answer: int) -> int:
    """Clip length: 54 + 6 * answer (200/200 staged clips)."""
    return FIRST_FALL + STEP * answer + 2 * ANNOTATION_GAP + TAIL


def phase_frames(answer: int) -> dict[str, int]:
    """First frame of each post-fall annotation phase."""
    t = FIRST_FALL + STEP * answer
    return {"measure": t, "too_far": t + ANNOTATION_GAP, "ring": t + 2 * ANNOTATION_GAP}


def onset(k: int) -> int:
    """Frame on which 0-based piece ``k`` turns red (it starts rotating one frame later)."""
    return FIRST_FALL + STEP * k


def fall_angle(k: int, frame: int) -> float:
    """Clockwise tilt in degrees of a falling piece ``k`` on ``frame``."""
    return min(max(frame - onset(k), 0), FALL_FRAMES) * DEG_PER_FRAME


def pose(cx: float, cy: float, w: float, h: float, tilt: float) -> tuple[float, float]:
    """Centre of a ``w x h`` piece tilted ``tilt`` deg clockwise about its bottom-left
    corner (canvas px, y down)."""
    a = math.radians(tilt)
    vx, vy = w / 2, -h / 2
    return (
        cx - w / 2 + vx * math.cos(a) - vy * math.sin(a),
        cy + h / 2 + vx * math.sin(a) + vy * math.cos(a),
    )


def ellipse_points(a: float, b: float, n: int = 72) -> list[list[float]]:
    """Closed ellipse outline around the origin."""
    return [
        [round(a * math.cos(t), 2), round(b * math.sin(t), 2)]
        for t in (2 * math.pi * i / n for i in range(n))
    ]


def _domino_tracks(rec: TaskRecord, w: float, h: float) -> None:
    """Per-frame piece states for piece size ``w x h`` (built from the parameters)."""
    cy, xs = rec.scene["row_y"], rec.scene["xs"]
    for e in rec.entities:
        if e.kind != "domino":
            continue
        k, cx = e.attrs["index"] - 1, xs[e.attrs["index"] - 1]
        e.geom.params.update(w=w, h=h)
        track = []
        for f in range(rec.frames):
            if e.attrs["falls"] and f >= onset(k):
                t = fall_angle(k, f)
                x, y = pose(cx, cy, w, h, t)
                track.append(state(x, y, angle=-t, color=list(FALL_RED)))
            else:
                track.append(state(cx, cy, angle=0.0, color=list(e.color)))
        e.track = track


def _edge_slivers(rec: TaskRecord) -> None:
    """A piece that overlaps the canvas by under ``EDGE_SLIVER_PX`` shows only its outline
    there: it explains its pixels in G1 but its colour is not scored."""
    for e in rec.entities:
        if e.kind == "domino":
            left = e.track[0]["x"] - e.geom.params["w"] / 2
            if 1024 - left < EDGE_SLIVER_PX:
                e.attrs["g1_explain_only"] = True


def _marker_tracks(rec: TaskRecord, w: float, h: float) -> None:
    """Ground line and annotation tracks for piece size ``w x h``."""
    ans = rec.answer["last_fallen_index"]
    ph = phase_frames(ans)
    cy = rec.scene["row_y"]
    ground = cy + h / 2
    xs = rec.scene["xs"]
    xl, xn = xs[ans - 1], xs[ans]
    for e in rec.entities:
        if e.id == "ground":
            e.track = constant_track(rec.frames, x=512, y=ground)
        elif e.id == "push_label":
            # "PUSH ->" sits left of the first piece, 25-46 px above its top, until it is pushed.
            x0, top = xs[0], cy - h / 2
            x_left = max(0.0, x0 - 175)
            e.geom.params.update(w=x0 - 22 - x_left, h=24)
            e.track = [
                state((x_left + x0 - 22) / 2, top - 35.5, visible=f < FIRST_FALL)
                for f in range(rec.frames)
            ]
        elif e.id == "distance_label":
            # Orange bracket from the fallen tip (top-left corner at rest) to the next piece's
            # centre, with a centred float label above it.
            tip = xl - w / 2 + h * math.sin(math.radians(REST_DEG))
            mid = (tip + xn) / 2
            x0, x1 = min(tip, mid - 80), max(xn, mid + 80)
            e.geom.params.update(w=x1 - x0, h=40)
            e.track = [
                state((x0 + x1) / 2, ground - 73, visible=ph["measure"] <= f < ph["too_far"])
                for f in range(rec.frames)
            ]
        elif e.id.startswith("distance_line"):
            tip = xl - w / 2 + h * math.sin(math.radians(REST_DEG))
            e.geom.params.update(w=xn - tip + 12, h=24)
            e.track = [
                state((tip + xn) / 2, ground - 71.5, visible=ph["measure"] <= f < ph["too_far"])
                for f in range(rec.frames)
            ]
        elif e.id == "too_far":
            mid = (xl + xn) / 2
            x0, x1 = min(xl, mid - 75), max(xn, mid + 75)
            e.geom.params.update(w=x1 - x0, h=44)
            e.track = [
                state((x0 + x1) / 2, ground + 39, visible=f >= ph["too_far"])
                for f in range(rec.frames)
            ]
        elif e.id == "ring":
            e.track = [
                state(xl + RING_DX, ground + RING_DY, visible=f >= ph["ring"])
                for f in range(rec.frames)
            ]


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-24 record."""
    p = clip.parameters
    objs = sorted(p["objects"], key=lambda o: o["index"])
    ans = int(p["answer"])
    xs = [float(o["center"][0]) for o in objs]
    cy = float(objs[0]["center"][1])
    frames = frame_count(ans)
    standing = [o for o in objs if not o["is_fallen"]]
    start_color = rgb(standing[0]["color"])
    ents: list[Entity] = [
        Entity(
            "ground",
            "ground_line",
            "static",
            Geom("rect", {"w": 1024, "h": GROUND_PX}),
            GROUND,
            [],
        ),
        Entity(
            "push_label",
            "push_label",
            "marker",
            Geom("rect", {"w": 100, "h": 24}),
            LABEL_DARK,
            [],
            attrs={"g1_explain_only": True},
        ),
    ]
    for o in objs:
        ents.append(
            Entity(
                f"domino_{o['index']}",
                "domino",
                "task",
                Geom("rect", {"w": NOMINAL_W, "h": NOMINAL_H}),
                start_color,
                [],
                answer_dependent=True,
                attrs={"index": o["index"], "falls": bool(o["is_fallen"])},
            )
        )
    ents += [
        Entity(
            "distance_label",
            "distance_label",
            "marker",
            Geom("rect", {"w": 100, "h": 40}),
            MEASURE_ORANGE,
            [],
            answer_dependent=True,
            attrs={"g1_explain_only": True, "translucent": True, "staged": False},
        ),
        *(
            Entity(
                f"distance_line_{name}",
                "distance_label",
                "marker",
                Geom("rect", {"w": 100, "h": 24}),
                color,
                [],
                answer_dependent=True,
                attrs={"g1_explain_only": True, "translucent": True, "staged": False},
            )
            for name, color in (("core", MEASURE_CORE), ("halo", MEASURE_HALO))
        ),
        Entity(
            "too_far",
            "too_far_mark",
            "marker",
            Geom("rect", {"w": 100, "h": 44}),
            TOO_FAR_RED,
            [],
            answer_dependent=True,
            attrs={"g1_explain_only": True, "translucent": True},
        ),
        Entity(
            "ring",
            "answer_ring",
            "marker",
            Geom("outline", {"points": ellipse_points(RING_A, RING_B), "width": RING_W}),
            RING_GREEN,
            [],
            answer_dependent=True,
        ),
    ]
    # The source draws its text annotations over the pieces. As explain-only boxes they are
    # drawn first (under the pieces) and marked translucent, so G1 explains annotation-
    # coloured pixels anywhere in the box without hiding the pieces behind it.
    ents = [e for e in ents if e.attrs.get("translucent")] + [
        e for e in ents if not e.attrs.get("translucent")
    ]
    ph = phase_frames(ans)
    flags = [
        "piece_size_not_in_parameters",
        "diagram_title_not_staged",
        "distance_label_not_staged",
        "fall_pose_is_cartoon",
    ]
    if xs[-1] > 1024:
        flags.append("pieces_outside_source_canvas")
    if xs[ans] > 1024:
        flags.append("gap_far_side_outside_source_canvas")
    rec = TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "last_fallen_index": ans,
            "fallen": [f"domino_{o['index']}" for o in objs if o["is_fallen"]],
            "standing": [f"domino_{o['index']}" for o in objs if not o["is_fallen"]],
        },
        background=BACKGROUND,
        scene={
            # The title band (question, phase captions, the final "Chain stopped at Domino
            # #N" and a "?" badge) is diagram furniture, not task content.
            "g1_ignore": [[0, 0, 1024, 100]],
            "xs": xs,
            "row_y": cy,
            "gap_after": ans - 1,
            "fall_onset": {f"domino_{k + 1}": onset(k) for k in range(ans)},
            "phases": ph,
            "start_color": list(start_color),
        },
        events=[
            {"frame": FIRST_FALL, "type": "push_start"},
            {"frame": onset(ans - 1) + FALL_FRAMES, "type": "last_fall"},
            {"frame": ph["too_far"], "type": "too_far"},
            {"frame": ph["ring"], "type": "ring"},
        ],
        flags=flags,
    )
    _domino_tracks(rec, NOMINAL_W, NOMINAL_H)
    _edge_slivers(rec)
    _marker_tracks(rec, NOMINAL_W, NOMINAL_H)
    return rec


def calibrate(rec: TaskRecord, first_frame: np.ndarray) -> TaskRecord:
    """Read piece size and ground colour from the source first frame (gate G1 only)."""
    x, y = int(round(rec.scene["xs"][0])), int(round(rec.scene["row_y"]))
    img = first_frame.astype(int)
    fg = np.abs(img - np.asarray(BACKGROUND)).sum(-1) > 60
    # Width: the contiguous foreground run through the first piece on a row above its white
    # number (the next piece can start 35 px away, so a fixed window would reach it).
    line = fg[y - 40]
    if not line[x]:
        return rec
    lo, hi = x, x
    while lo > 0 and line[lo - 1]:
        lo -= 1
    while hi < len(line) - 1 and line[hi + 1]:
        hi += 1
    col = np.nonzero(fg[max(0, y - 100) : y, x])[0]
    if hi - lo < 10 or len(col) < 10:
        return rec
    w = float(hi - lo + 1)
    h = 2.0 * (rec.scene["row_y"] - (max(0, y - 100) + col.min()))
    # Pieces: correct each existing state for the size change instead of rebuilding the
    # tracks from the parameters, so a perturbed record (G1 controls) stays perturbed. The
    # pivot is a corner, so the correction depends only on the state's tilt.
    for e in rec.entities:
        if e.kind != "domino":
            continue
        w0, h0 = e.geom.params["w"], e.geom.params["h"]
        # A delayed track (the "late" control) repeats one state object; correct it once.
        for s in {id(s): s for s in e.track}.values():
            t = -float(s.get("angle", 0.0))
            x1, y1 = pose(0.0, 0.0, w, h, t)
            x0, y0 = pose(0.0, 0.0, w0, h0, t)
            s["x"], s["y"] = round(s["x"] + x1 - x0, 2), round(s["y"] + y1 - y0, 2)
        e.geom.params.update(w=w, h=h)
    _edge_slivers(rec)
    _marker_tracks(rec, w, h)
    ground = int(round(rec.scene["row_y"] + h / 2))
    band = img[ground - 1 : ground + 2, 2:60].reshape(-1, 3)
    band = band[np.abs(band - np.asarray(BACKGROUND)).sum(-1) > 150]
    if len(band):
        rec.entity("ground").color = tuple(int(v) for v in np.median(band, axis=0))
    rec.scene["piece_size_px"] = [w, h]
    return rec
