"""O-29 ball-cluster absorption: red cluster A absorbs the other clusters, smallest first.

Parameters (all 10,000 clips, profiled 2026-11-22): 2..4 ``objects`` (clusters; A is always
index 0 and red (255, 50, 50); the others take one of 22 named colours), each with
``initial_size`` (2..17 balls), ``initial_center`` (x, y in 120..904) and one
``ball_radius`` per clip (18..28); ``merge_sequence`` (1..3 steps, A absorbs ``to``);
``total_count`` 5..44. One v8 prompt template (cluster-count slot only).

Drawing, measured 2026-11-22 on the 200 staged clips (1024^2, 16 fps; ``scripts/
blender_train/o29_measure.py``):

* background (237, 239, 236); balls are filled discs of ``ball_radius`` with a thin dark
  rim, laid out on a grid around the cluster centre: ``cols = round(sqrt(n))``,
  ``rows = ceil(n / cols)``, pitch ``2.5 r``, filled row-major and centred on the full grid
  (a short last row is left-aligned) - every ball within 3 px on 578 of 588 segmentable
  clusters, the other 10 having balls partly covered by a label or another cluster;
* each live cluster has a label "X: n" (bold black text on a white box, 43 px tall, about
  113 px wide for one digit and 150 for two) whose box starts ``2`` px outside the cluster's
  bounding radius ``R = hypot((cols-1)/2, (rows-1)/2) 2.5 r + r`` on the right, or on the
  left when it would start right of x = 904.2 (one digit) or 870.5 (two digits), top
  4.5 px above the centre. Labels are diagram furniture: G1 entities ``g1_explain_only``
  (black pixels inside the box are explained, nothing is scored). "TOTAL = n" at the top
  left is ``g1_ignore``, and its white box, drawn last, hides balls under it (entity
  ``total_label``, an explain-only occluder; clip 00003468);
* draw order is per cluster in index order (balls, then label), so A passes under the
  clusters it is not absorbing.

Motion: A holds on frames 0..4; leg ``k`` starts moving on ``first_k`` (5, then the previous
merge + 6), A's centre moves in a straight line toward the target's centre at constant
speed and reaches first contact of the two bounding circles (centre distance
``R_A + R_B + CONTACT_GAP``) on frame ``m_k - 1``; on the merge frame ``m_k`` the target and
its label vanish and A is re-laid out as one grid of the combined count at the target's
centre (absorbed balls turn red); the clip ends 5 frames after the last merge.

**The merge frames are not in the parameters.** ``n_k = m_k - first_k`` follows
``floor(d_k / 18.75) - 1`` (``d_k`` = centre distance; 300 px/s at 16 fps) on every
one-merge clip (63/63) and most two-merge clips (67/70), but on 46 of 66 three-merge clips
the generator sped some or all legs up by a per-clip factor and often squeezed the last leg
(down to 0 frames), which no parameter predicts. The merge frames are therefore read from
the source video (red-pixel centroid jumps, ``scripts/blender_train/o29_track.py``) into
``data/o29_merges.json``; clips without an entry fall back to the rule and are flagged
``merge_frames_from_rule`` (``leg_timing_off_rule`` marks tracked clips the rule misses).
The table holds the 200 staged clips (200/200 tracked; 144 equal the rule). **Before a run
beyond them, the other 9,800 source videos must be tracked the same way** (about 0.5 s per
clip); with the rule alone about 28 % of clips would get the wrong frame count.

Source defect: in about 0.9 % of clips (17 of 2,000 sampled) two clusters' balls already
overlap on frame 0 (``groups_overlap_frame0``); the natural staging refuses them.
"""

from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

if TYPE_CHECKING:  # Blender's Python has no pyarrow (params); designs load this by path.
    from think_gen.blender_train.params import SourceClip

FAMILY = "O-29"
FPS = 16.0
BACKGROUND = (237, 239, 236)
RED = (255, 50, 50)
PITCH = 2.5  # ball pitch in radii
HOLD_START = 5  # first frame of visible motion
MERGE_GAP = 6  # next leg starts this many frames after a merge
HOLD_END = 5  # frames after the last merge
PX_PER_FRAME = 18.75  # nominal leg speed: 300 px/s at 16 fps
CONTACT_GAP = 2.0  # px: A stops this far short of bounding-circle contact (measured)
LABEL_GAP = 2.0
LABEL_TOP, LABEL_H = -4.5, 43.0
LABEL_W = {1: 113.0, 2: 150.0}
LABEL_PAD = 3.0
# A label whose box would start right of this x goes on the left, by digit count. Fitted on
# the 200 staged clips: right-placed starts reach 903.8 (one digit) / 870.0 (two), left-placed
# ones begin at 904.6 / 871.0 (the 33.6 px step is one digit's width: the generator tests
# the text's right edge against a fixed limit).
LABEL_X0_MAX = {1: 904.2, 2: 870.5}
TOTAL_BOX = [0, 8, 335, 66]
TOTAL_PANEL = (0.0, 12.0, 330.0, 63.0)  # white box behind "TOTAL = n", drawn over the balls
DATA = Path(__file__).parent / "data" / "o29_merges.json"


def layout(n: int, r: float, cx: float, cy: float) -> list[tuple[float, float]]:
    """Ball centres of an ``n``-ball cluster centred on ``(cx, cy)``."""
    cols = round(math.sqrt(n))
    rows = -(-n // cols)
    sp = PITCH * r
    return [
        (cx + (i % cols - (cols - 1) / 2) * sp, cy + (i // cols - (rows - 1) / 2) * sp)
        for i in range(n)
    ]


def bound_radius(n: int, r: float) -> float:
    """Distance from the cluster centre to the far edge of its corner ball."""
    cols = round(math.sqrt(n))
    rows = -(-n // cols)
    return math.hypot((cols - 1) / 2, (rows - 1) / 2) * PITCH * r + r


def label_box(n: int, r: float, cx: float, cy: float) -> tuple[float, float, float, float]:
    """(x0, y0, x1, y1) of the "X: n" label box."""
    w = LABEL_W[min(len(str(n)), 2)]
    x0 = cx + bound_radius(n, r) + LABEL_GAP
    if x0 > LABEL_X0_MAX[min(len(str(n)), 2)]:
        x0 = cx - bound_radius(n, r) - LABEL_GAP - w
    return x0, cy + LABEL_TOP, x0 + w, cy + LABEL_TOP + LABEL_H


def rule_legs(p: dict) -> list[int]:
    """Frames of travel per leg by the nominal-speed rule."""
    objs = p["objects"]
    pos = objs[0]["initial_center"]
    out = []
    for s in p["merge_sequence"]:
        t = objs[s["to"]]["initial_center"]
        out.append(max(0, math.floor(math.dist(pos, t) / PX_PER_FRAME) - 1))
        pos = t
    return out


def merges_from_legs(legs: list[int]) -> list[int]:
    """Merge frames from frames of travel per leg."""
    out, first = [], HOLD_START
    for n in legs:
        out.append(first + n)
        first = out[-1] + MERGE_GAP
    return out


@lru_cache(maxsize=1)
def tracked() -> dict[str, list[int]]:
    """Merge frames read from the source videos (clip id -> list)."""
    if not DATA.exists():
        return {}
    return json.loads(DATA.read_text())["merges"]


def merge_frames(clip_id: str, p: dict) -> tuple[list[int], bool]:
    """(merge frames, tracked?) for one clip."""
    m = tracked().get(clip_id)
    if m is not None and len(m) == len(p["merge_sequence"]):
        return list(m), True
    return merges_from_legs(rule_legs(p)), False


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-29 record."""
    p = clip.parameters
    objs = p["objects"]
    if objs[0].get("cluster_id_letter", "A") != "A" or p.get("red_cluster_idx", 0) != 0:
        raise ValueError(f"{clip.clip_id}: cluster A is not object 0")
    r = float(objs[0]["ball_radius"])
    merges, from_video = merge_frames(clip.clip_id, p)
    frames = merges[-1] + HOLD_END
    letters = [o["cluster_id_letter"] for o in objs]
    colors = [RED if i == 0 else tuple(int(v) for v in o["color_rgb"]) for i, o in enumerate(objs)]
    # Cluster state per frame: A's centre and member list; the others alive until absorbed.
    members = {i: [(i, j) for j in range(o["initial_size"])] for i, o in enumerate(objs)}
    centre = {i: tuple(map(float, o["initial_center"])) for i, o in enumerate(objs)}
    alive_until = {i: frames for i in range(len(objs))}
    a_track: list[tuple[float, float, list]] = []  # per frame: centre, members
    seq = p["merge_sequence"]
    first = HOLD_START
    pos = centre[0]
    cur = list(members[0])
    events: list[dict] = []
    f = 0
    for k, s in enumerate(seq):
        t = s["to"]
        tc = centre[t]
        m = merges[k]
        d = math.dist(pos, tc)
        travel = d - bound_radius(len(cur), r) - bound_radius(len(members[t]), r) - CONTACT_GAP
        travel = max(travel, 0.0)
        u = ((tc[0] - pos[0]) / d, (tc[1] - pos[1]) / d) if d > 0 else (0.0, 0.0)
        n = max(m - first, 0)
        while f < m:
            prog = 1.0 if n == 0 else min(max((f - first + 1) / n, 0.0), 1.0)
            if f < first - 1:
                prog = 0.0
            a_track.append((pos[0] + u[0] * travel * prog, pos[1] + u[1] * travel * prog, cur))
            f += 1
        cur = cur + members[t]
        pos = tc
        alive_until[t] = m
        events.append({"frame": max(first, 0), "type": "move_start", "leg": k})
        events.append({"frame": m, "type": "absorb", "target": letters[t], "leg": k})
        first = m + MERGE_GAP
    while f < frames:
        a_track.append((pos[0], pos[1], cur))
        f += 1
    absorbed_at = {t: alive_until[t] for t in range(1, len(objs))}

    def label_state(n: int, cx: float, cy: float, visible: bool = True) -> dict:
        x0, y0, x1, y1 = label_box(n, r, cx, cy)
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        hw, hh = (x1 - x0) / 2 + LABEL_PAD, (y1 - y0) / 2 + LABEL_PAD
        pts = [[-hw, -hh], [hw, -hh], [hw, hh], [-hw, hh]]
        return state(mx, my, n=n, points=pts, visible=visible)

    ents: list[Entity] = []
    for i, o in enumerate(objs):
        n0 = o["initial_size"]
        balls: dict[tuple[int, int], list] = {b: [] for b in members[i]}
        label = []
        for fr in range(frames):
            cx, cy, mem = a_track[fr]
            if i == 0 or fr >= absorbed_at[i]:
                pts = layout(len(mem), r, cx, cy)
                for slot, b in enumerate(mem):
                    if b[0] == i:
                        balls[b].append(state(*pts[slot], color=list(RED)))
                label.append(label_state(len(mem), cx, cy, visible=i == 0))
            else:
                pts = layout(n0, r, *centre[i])
                for j in range(n0):
                    balls[(i, j)].append(state(*pts[j], color=list(colors[i])))
                label.append(label_state(n0, *centre[i]))
        for j in range(n0):
            ents.append(
                Entity(
                    f"{letters[i]}{j}",
                    "billiard_ball",
                    "task",
                    Geom("circle", {"r": r}),
                    colors[i],
                    balls[(i, j)],
                    answer_dependent=True,
                    attrs={"cluster": letters[i], "index": j},
                )
            )
        ents.append(
            Entity(
                f"label_{letters[i]}",
                "cluster_label",
                "static",
                Geom("poly", {"points": label[0]["points"]}),
                (0, 0, 0),
                label,
                attrs={"cluster": letters[i], "g1_explain_only": True},
            )
        )
    # The TOTAL box is drawn last and hides balls of a cluster near the top-left corner.
    x0, y0, x1, y1 = TOTAL_PANEL
    hw, hh = (x1 - x0) / 2, (y1 - y0) / 2
    ents.append(
        Entity(
            "total_label",
            "total_label",
            "static",
            Geom("poly", {"points": [[-hw, -hh], [hw, -hh], [hw, hh], [-hw, hh]]}),
            (252, 254, 251),
            constant_track(frames, x=x0 + hw, y=y0 + hh),
            attrs={"g1_explain_only": True},
        )
    )
    flags = [] if from_video else ["merge_frames_from_rule"]
    if merges != merges_from_legs(rule_legs(p)):
        flags.append("leg_timing_off_rule")
    start = [(i, q) for i, o in enumerate(objs) for q in layout(o["initial_size"], r, *centre[i])]
    if any(
        a[0] != b[0] and math.dist(a[1], b[1]) < 2 * r
        for k, a in enumerate(start)
        for b in start[k + 1 :]
    ):
        flags.append("groups_overlap_frame0")  # source defect: the natural scene refuses these
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "order": [letters[s["to"]] for s in seq],
            "final_count": len(cur),
            "merge_frames": merges,
        },
        background=BACKGROUND,
        scene={
            "ball_radius": r,
            "g1_ignore": [TOTAL_BOX],
            "total": p["total_count"],
            "letters": letters,
            "sizes": [o["initial_size"] for o in objs],
            "centres": [list(map(float, o["initial_center"])) for o in objs],
            "merge_frames": merges,
            "merge_frames_tracked": from_video,
        },
        events=events,
        flags=flags,
    )


# --- Natural staging (eval ``review_billiards_motion.plan``, generalised) -----------------
# The eval design keeps every ball: group A rolls as one rigid group straight toward the
# target group's centroid and stops at first ball-to-ball contact (gap ``CONTACT_EPS``) on
# the merge frame, where the target's balls turn red and join A; the next leg starts from
# there. Pure Python so tests and the offline 10,000-clip check can run it.

WORLD_PER_PX = 12 / 1024  # eval ``S``
CONTACT_EPS = 0.004  # world units between touching balls at a merge (eval)


def world_xy(q: tuple[float, float] | list[float]) -> list[float]:
    """Canvas px -> table metres (eval ``xy``: x right, y up)."""
    return [(q[0] - 512) * WORLD_PER_PX, (512 - q[1]) * WORLD_PER_PX]


def first_contact(moving: list, fixed: list, u: list[float], diameter: float) -> float:
    """Translation along unit ``u`` to the first contact of two sets of equal spheres."""
    best = None
    for a in moving:
        for b in fixed:
            q = (a[0] - b[0], a[1] - b[1])
            dot = q[0] * u[0] + q[1] * u[1]
            disc = dot * dot - (q[0] ** 2 + q[1] ** 2) + diameter**2
            if disc >= -1e-10:
                t = -dot - math.sqrt(max(0.0, disc))
                if t >= -1e-8:
                    best = max(0.0, t) if best is None else min(best, max(0.0, t))
    if best is None:
        raise ValueError("approach has no contact")
    return best


def min_clearance(paths: list[list[list[float]]], radius: float) -> float:
    """Smallest surface gap between any two balls over every linear frame step (eval)."""
    clear = float("inf")
    for i, left in enumerate(paths):
        for right in paths[i + 1 :]:
            for a, b, c, d in zip(left, left[1:], right, right[1:]):
                q = (a[0] - c[0], a[1] - c[1])
                v = ((b[0] - a[0]) - (d[0] - c[0]), (b[1] - a[1]) - (d[1] - c[1]))
                vv = v[0] ** 2 + v[1] ** 2
                t = max(0.0, min(1.0, -(q[0] * v[0] + q[1] * v[1]) / vv)) if vv else 0.0
                clear = min(clear, math.hypot(q[0] + t * v[0], q[1] + t * v[1]) - 2 * radius)
    return clear


def sweep_clear(moving: list, fixed: list, v: tuple[float, float], diameter: float) -> float:
    """Smallest centre distance minus ``diameter`` while ``moving`` translates by ``v``."""
    vv = v[0] ** 2 + v[1] ** 2
    best = float("inf")
    for a in moving:
        for b in fixed:
            q = (a[0] - b[0], a[1] - b[1])
            t = max(0.0, min(1.0, -(q[0] * v[0] + q[1] * v[1]) / vv)) if vv else 0.0
            best = min(best, math.hypot(q[0] + t * v[0], q[1] + t * v[1]) - diameter)
    return best


def _approach(cur: list, active: list[int], target: list[int], others: list[int], r: float):
    """Polyline (list of translations) taking the active group to contact with the target.

    Straight toward the target's centroid when that sweep touches nothing else (the eval
    staging); otherwise the shortest one-waypoint detour found on a ring of candidates
    around the target (the group slides past the obstacle, then straight in). ``None`` if
    no candidate is clear.
    """
    diam = 2 * r + CONTACT_EPS
    mov = [cur[i] for i in active]
    tgt = [cur[i] for i in target]
    obs = [cur[i] for i in others]
    ca = [sum(p[k] for p in mov) / len(mov) for k in (0, 1)]
    ct = [sum(p[k] for p in tgt) / len(tgt) for k in (0, 1)]

    def leg_in(offset: list[float]) -> list[float] | None:
        """Translation from ``offset`` (already applied) straight to contact, if clear."""
        start = [[p[0] + offset[0], p[1] + offset[1]] for p in mov]
        c0 = [ca[0] + offset[0], ca[1] + offset[1]]
        d = math.dist(c0, ct)
        if d < 1e-9:
            return None
        u = [(ct[0] - c0[0]) / d, (ct[1] - c0[1]) / d]
        if sweep_clear(start, tgt, (0.0, 0.0), diam) < -1e-9:
            return None
        t = first_contact(start, tgt, u, diam)
        v = (u[0] * t, u[1] * t)
        if obs and sweep_clear(start, obs, v, 2 * r + 2 * CONTACT_EPS) < 0:
            return None
        return [v[0], v[1]]

    direct = leg_in([0.0, 0.0])
    if direct is not None:
        return [direct], False
    best = None
    d0 = math.dist(ca, ct)
    for dist_mul in (1.0, 1.5, 2.0, 3.0):
        for deg in range(-170, 180, 10):
            a = math.radians(deg)
            back = [(ca[0] - ct[0]) / d0, (ca[1] - ct[1]) / d0]
            w = [math.cos(a) * back[0] - math.sin(a) * back[1],
                 math.sin(a) * back[0] + math.cos(a) * back[1]]  # fmt: skip
            reach = dist_mul * (6 * r + max(math.dist(p, ca) for p in mov))
            way = [ct[0] + w[0] * reach - ca[0], ct[1] + w[1] * reach - ca[1]]
            out_v = (way[0], way[1])
            if sweep_clear(mov, tgt + obs, out_v, 2 * r + 2 * CONTACT_EPS) < 0:
                continue
            last = leg_in(way)
            if last is None:
                continue
            length = math.hypot(*way) + math.hypot(*last)
            if best is None or length < best[0]:
                best = (length, [way, last])
    if best is None:
        return None, True
    return best[1], True


def staging_plan(rec: TaskRecord) -> dict:
    """Per-ball table paths, per-frame A count and merge events for the natural scene.

    A leg whose straight approach would push A through a group it is not absorbing takes a
    one-waypoint detour (``detours``); a clip with no clear approach, or whose groups
    already overlap on frame 0, raises ``ValueError`` (refused, as the eval did).
    """
    sc = rec.scene
    r = sc["ball_radius"] * WORLD_PER_PX
    letters, sizes, centres = sc["letters"], sc["sizes"], sc["centres"]
    order = [letters.index(x) for x in rec.answer["order"]]
    groups: list[list[int]] = []
    balls: list[dict] = []
    for g in [0, *order]:
        ids = []
        for j, (x, y) in enumerate(layout(sizes[g], sc["ball_radius"], *centres[g])):
            ids.append(len(balls))
            balls.append({"id": f"{letters[g]}{j}", "group": g, "initial": world_xy((x, y))})
        groups.append(ids)
    n = rec.frames
    cur = [b["initial"][:] for b in balls]
    if min_clearance([[c, c] for c in cur], r) < -1e-7:
        raise ValueError("groups overlap on frame 0")
    paths = [[c[:] for _ in range(n)] for c in cur]
    active = groups[0][:]
    counts = [len(active)] * n
    events, detours = [], []
    first = HOLD_START
    for k, g in enumerate(groups[1:]):
        m = sc["merge_frames"][k]
        others = [i for h in groups[k + 2 :] for i in h]
        legs, detoured = _approach(cur, active, g, others, r)
        if legs is None:
            raise ValueError(f"leg {k}: no clear approach to group {letters[order[k]]}")
        if detoured:
            detours.append(k)
        lengths = [math.hypot(*v) for v in legs]
        total = sum(lengths) or 1.0
        start = first - 1
        for f in range(start, m + 1):
            w = 1.0 if m <= start else min(1.0, max(0.0, (f - start) / (m - start)))
            s, off = w * total, [0.0, 0.0]
            for v, ln in zip(legs, lengths):
                step = min(s, ln)
                if ln > 0:
                    off = [off[0] + v[0] * step / ln, off[1] + v[1] * step / ln]
                s -= step
            for i in active:
                paths[i][f] = [cur[i][0] + off[0], cur[i][1] + off[1]]
        for i in active:
            cur[i] = paths[i][m][:]
            for f in range(m, n):
                paths[i][f] = cur[i][:]
        events.append({"frame": m, "incoming_ids": list(g), "start_frame": start,
                       "legs": legs, "detour": detoured})  # fmt: skip
        active += g
        for f in range(m, n):
            counts[f] = len(active)
        first = m + MERGE_GAP
    clearance = min_clearance(paths, r)
    if clearance < -1e-7:
        raise ValueError(f"interpenetrating billiard balls (clearance {clearance:.4f} m)")
    return {"balls": balls, "paths": paths, "radius": r, "events": events, "counts": counts,
            "total": len(balls), "minimum_clearance": clearance, "detours": detours}  # fmt: skip
