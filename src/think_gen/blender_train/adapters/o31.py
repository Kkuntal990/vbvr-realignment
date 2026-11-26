"""O-31 ball eating: a black ball eats every coloured ball, one at a time, growing after each.

Parameters (all 10,000 clips): ``growth_factor`` 1.5 everywhere; ``eating_sequence`` (prey ids
in eating order); ``objects`` = one predator (``initial_center``, ``initial_size`` 40-88 px,
``final_center``, ``final_size``) and 2-6 prey (``center``, ``size`` 40-198 px, one of seven
named colours, ``eaten_order``). Sizes are diameters in canvas px. One constant v8 prompt.

Drawing, measured 2026-11-22 on the staged clips (1024^2, 16 fps): background (251, 253, 250);
every ball is a flat disc without outline, diameter = ``size``; the predator is pure black and
drawn over every prey.

Timing (frames 0-based), fitted on 30 clips; gate G1 199/200 staged clips, 0/80 controls
wrongly passed (the one failure, 00005622, is a 22 px edge sliver of a 40 px ball one frame
before the black ball covers it):
the predator holds until frame 4; eat ``j`` starts at ``S_j`` (``S_0 = 4``), moves linearly
(constant speed, straight line) from its position to the prey's centre over ``M`` frames,
holds one frame, grows its diameter linearly from ``d_j`` to ``1.5 d_j`` over ``G`` frames,
holds one frame; ``S_{j+1} = S_j + M + G + 2``. The prey is covered from the arrival frame on
and is not drawn after it. ``M`` and ``G`` depend only on the prey count ``n``:

    n        2   3   4   5   6
    M       25  16  12   9   7
    G       11  11  11   9   7
    frames  84  95 108 108 104      (frames = n (M + G + 2) + 8)

(consistent with ``M = int(50 / n)``, ``G = 11`` capped so the clip stays within 108 frames,
then ``M = G = (int(100 / n) - 2) / 2``; the table is what the adapter uses).

Source-defect register (plan section 5.3, D6), measured over all 10,000 clips by
``scripts/blender_train/o31_register.py`` (``adapters/data/o31_register.json``):

* ``eats_not_smaller`` - 42 clips (all with predator ``initial_size`` 88.0, the generator's
  maximum) eat a ball at least as large as the black ball, which contradicts "can eat balls
  that are smaller than itself". Re-solving under the stated rule is impossible: no eating
  order of those clips' balls satisfies it. Neither the clip nor a re-solve is well posed, so
  :func:`build` refuses them (D6 exclude); :func:`g1_record` keeps the source record so G1
  still tests the drawing and timing on staged clip 00002382.
* Not defects, followed as the clip does (counts in the register): several eating orders
  satisfy the rule in about 39 % of clips (the source always eats smallest-first, which the
  v8 prompt deliberately does not state); prey of equal size (mostly the 198 px cap) in
  about 29 %.
"""

from __future__ import annotations

import math

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, state

FAMILY = "O-31"
FPS = 16.0
BACKGROUND = (251, 253, 250)
BLACK = (0, 0, 0)
GROWTH = 1.5
START = 4
TIMING = {2: (25, 11), 3: (16, 11), 4: (12, 11), 5: (9, 9), 6: (7, 7)}  # n -> (M, G)
TAIL = 8


def frame_count(n: int) -> int:
    """Source frame count for ``n`` prey."""
    m, g = TIMING[n]
    return n * (m + g + 2) + TAIL


def schedule(n: int) -> list[dict[str, int]]:
    """Per eat: move start, arrival, growth start and growth end frames."""
    m, g = TIMING[n]
    out, s = [], START
    for _ in range(n):
        out.append({"start": s, "arrive": s + m, "grow": s + m + 1, "grown": s + m + 1 + g})
        s += m + g + 2
    return out


def feasible(start: float, sizes: list[float], order: list[int]) -> bool:
    """Whether eating ``order`` obeys "eat only balls strictly smaller than yourself"."""
    cur = start
    for i in order:
        if not sizes[i] < cur:
            return False
        cur *= GROWTH
    return True


def any_feasible(start: float, sizes: list[float]) -> bool:
    """Whether some order eats every ball under the rule (greedy smallest-first decides it)."""
    return feasible(start, sizes, sorted(range(len(sizes)), key=lambda i: sizes[i]))


def g1_record(clip: SourceClip) -> TaskRecord:
    """The record exactly as the source draws it (no exclusion)."""
    p = clip.parameters
    if p["growth_factor"] != GROWTH:
        raise ValueError(f"{clip.clip_id}: growth_factor {p['growth_factor']}")
    pred = next(o for o in p["objects"] if o["type"] == "predator")
    prey = {o["id"]: o for o in p["objects"] if o["type"] == "prey"}
    seq = list(p["eating_sequence"])
    n = len(seq)
    if sorted(seq) != sorted(prey) or n not in TIMING:
        raise ValueError(f"{clip.clip_id}: eating sequence {seq} vs prey {sorted(prey)}")
    frames = frame_count(n)
    sched = schedule(n)
    # Predator: waypoint positions and diameters per frame.
    pts = [tuple(pred["initial_center"])] + [tuple(prey[i]["center"]) for i in seq]
    d0 = float(pred["initial_size"])
    diam = [d0 * GROWTH**j for j in range(n + 1)]
    track = []
    for f in range(frames):
        pos, d = pts[0], diam[0]
        for j, ev in enumerate(sched):
            if f < ev["start"]:
                break
            a, b = pts[j], pts[j + 1]
            u = min(1.0, (f - ev["start"]) / (ev["arrive"] - ev["start"]))
            pos = (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)
            g = min(1.0, max(0.0, (f - ev["grow"]) / (ev["grown"] - ev["grow"])))
            d = diam[j] + (diam[j + 1] - diam[j]) * g
        track.append(state(pos[0], pos[1], scale=round(d / d0, 6)))
    end = track[-1]
    if math.dist((end["x"], end["y"]), pred["final_center"]) > 0.05:
        raise ValueError(f"{clip.clip_id}: predator does not end at final_center")
    if abs(diam[n] - pred["final_size"]) > 0.1:  # sizes are stored rounded to 0.01
        raise ValueError(f"{clip.clip_id}: final size {diam[n]} != {pred['final_size']}")
    ents = []
    for j, i in enumerate(seq):
        o = prey[i]
        cx, cy = o["center"]
        arrive = sched[j]["arrive"]
        ents.append(
            Entity(
                f"prey_{i}",
                "prey_ball",
                "task",
                Geom("circle", {"r": o["size"] / 2}),
                tuple(o["color"]),
                [state(cx, cy, visible=f < arrive) for f in range(frames)],
                answer_dependent=True,
                attrs={"color_name": o["color_name"], "eaten_order": j, "size": o["size"]},
            )
        )
    ents.append(
        Entity(
            "black_ball",
            "predator_ball",
            "task",
            Geom("circle", {"r": d0 / 2}),
            BLACK,
            track,
            answer_dependent=True,
            attrs={"initial_size": d0},
        )
    )
    events = []
    for j, ev in enumerate(sched):
        events.append({"frame": ev["arrive"], "type": "eat", "prey": f"prey_{seq[j]}"})
        events.append({"frame": ev["grown"], "type": "grown", "step": j})
    sizes = [prey[i]["size"] for i in seq]
    flags = []
    if not feasible(d0, sizes, list(range(n))):
        flags.append("eats_not_smaller")
    if len(set(sizes)) < len(sizes):
        flags.append("equal_prey_sizes")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "eating_sequence": seq,
            "final_center": list(pred["final_center"]),
            "final_size": pred["final_size"],
        },
        background=BACKGROUND,
        scene={"growth_factor": GROWTH, "timing": list(TIMING[n]), "schedule": sched},
        events=events,
        flags=flags,
    )


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-31 record; refuses the register's ``eats_not_smaller`` clips (D6)."""
    rec = g1_record(clip)
    if "eats_not_smaller" in rec.flags:
        pred = rec.entity("black_ball")
        sizes = [e.attrs["size"] for e in rec.entities if e.kind == "prey_ball"]
        if any_feasible(pred.attrs["initial_size"], sizes):
            raise ValueError(f"{clip.clip_id}: register expects no feasible order")
        raise ValueError(f"{clip.clip_id}: excluded (D6): eats a ball not smaller than itself")
    return rec
