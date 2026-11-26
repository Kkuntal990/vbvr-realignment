"""O-23 domino chain with two branches: predict which pieces fall.

Timing (measured 2026-11-16 per frame on staged clips): piece ``k`` of a chain (START =
0, trunk, then its branch) rotates about its own centre (centroid fixed within 1 px) by
-20 deg per frame from frame ``10 + 4k``, reaching its resting angle of -80 deg on frame
``10 + 4k + 3``; the two branches fall in parallel. The clip lasts ``30 + 4L`` frames,
L = trunk length + the longest run of pieces that fall in one branch (200/200 clips). A
falling piece darkens to half its colour while it tips. A blocked branch (``blocked_branch``,
``block_after_index``) is drawn by the source as a red X between two pieces at the *normal*
spacing: the gap is a mark, not a distance, so a physical staging must create a real gap.

Not in the parameters: piece width and height (random per clip, 42-66 x 87-130 px). The
record carries a nominal size; :func:`calibrate` reads the true size from the source's first
frame for gate G1 only. The natural design re-stages the layout physically and never uses
the source size.
"""

from __future__ import annotations

import numpy as np

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, rgb, state

FAMILY = "O-23"
FPS = 16.0
FIRST_FALL, STEP, FALL_FRAMES = 10, 4, 4
REST_ANGLE = -80.0
NOMINAL_W, NOMINAL_H = 54.0, 110.0
BACKGROUND = (244, 245, 242)


def chains(objs: list[dict]) -> dict[str, list[dict]]:
    """Pieces per branch in chain order (trunk includes START)."""
    out: dict[str, list[dict]] = {"trunk": [], "A": [], "B": []}
    for o in objs:
        out[o["branch"]].append(o)
    for k in out:
        out[k].sort(key=lambda o: o["center"][0])
    return out


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-23 record."""
    p = clip.parameters
    ch = chains(p["objects"])
    trunk = len(ch["trunk"])
    fallen = [sum(bool(o.get("will_fall")) for o in ch[b]) for b in ("A", "B")]
    length = trunk + max(fallen)
    frames = 30 + 4 * length
    order: dict[str, int] = {}
    for i, o in enumerate(ch["trunk"]):
        order[o["id"]] = i
    for b in ("A", "B"):
        for i, o in enumerate(ch[b]):
            order[o["id"]] = trunk + i
    ents = []
    fall_frames = {}
    for o in p["objects"]:
        cx, cy = o["center"]
        col = rgb(o["color"])
        k = order[o["id"]]
        start = FIRST_FALL + STEP * k
        track = []
        for f in range(frames):
            u = min(max((f - start + 1) / FALL_FRAMES, 0.0), 1.0) if o.get("will_fall") else 0.0
            dark = tuple(int(round(c * (0.5 if u > 0 else 1.0))) for c in col)
            track.append(state(cx, cy, angle=REST_ANGLE * u, color=list(dark)))
        if o.get("will_fall"):
            fall_frames[o["id"]] = start
        ents.append(
            Entity(
                o["id"],
                "domino",
                "task",
                Geom("rect", {"w": NOMINAL_W, "h": NOMINAL_H}),
                col,
                track,
                answer_dependent=True,
                attrs={"branch": o["branch"], "chain_index": k, "will_fall": o.get("will_fall")},
            )
        )
    events = [{"frame": FIRST_FALL, "type": "push_start"}]
    if fall_frames:
        events.append({"frame": max(fall_frames.values()) + FALL_FRAMES, "type": "last_fall"})
    blocked = p.get("blocked_branch")
    if blocked:
        i = int(p["block_after_index"])
        a, b = ch[blocked][i], ch[blocked][i + 1]
        mx = (a["center"][0] + b["center"][0]) / 2
        my = (a["center"][1] + b["center"][1]) / 2
        ents.insert(  # drawn under the pieces: a falling piece covers the mark in the source
            0,
            Entity(
                "gap_mark",
                "gap_mark",
                "marker",
                Geom("cross", {"size": 31, "width": 3}),
                (188, 54, 62),
                constant_track(frames, x=mx, y=my),
                attrs={"between": [a["id"], b["id"]]},
            ),
        )
    flags = ["piece_size_not_in_parameters", "diagram_legend_not_staged"]
    if blocked:
        flags.append("gap_is_a_mark_not_a_distance")
    if any(
        not 0 <= o["center"][0] <= 1024 or not 0 <= o["center"][1] <= 1024 for o in p["objects"]
    ):
        flags.append("pieces_outside_source_canvas")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "fallen": sorted(o["id"] for o in p["objects"] if o.get("will_fall")),
            "standing": sorted(o["id"] for o in p["objects"] if not o.get("will_fall")),
        },
        background=BACKGROUND,
        scene={
            # The source's diagram legend (bottom-left) is not task content; G1 ignores it.
            "g1_ignore": [[0, 930, 230, 1024]],
            "chains": {k: [o["id"] for o in v] for k, v in ch.items()},
            "blocked_branch": blocked,
            "block_after_index": p.get("block_after_index"),
            "fall_start": fall_frames,
        },
        events=events,
        flags=flags,
    )


def calibrate(rec: TaskRecord, first_frame: np.ndarray) -> TaskRecord:
    """Read the clip's piece size from the source first frame (gate G1 only)."""
    ref = next(e for e in rec.entities if e.kind == "domino" and e.attrs["branch"] == "trunk")
    s = ref.state(0)
    x, y = int(s["x"]), int(s["y"])
    win = first_frame[max(0, y - 130) : y + 130, max(0, x - 70) : x + 70].astype(int)
    m = np.abs(win - np.asarray(ref.color)).sum(-1) < 40
    ys, xs = np.nonzero(m)
    if len(xs) < 50:
        return rec
    w, h = float(xs.max() - xs.min() + 1), float(ys.max() - ys.min() + 1)
    for e in rec.entities:
        if e.kind == "domino":
            e.geom.params.update(w=w, h=h)
    rec.scene["piece_size_px"] = [w, h]
    return rec
