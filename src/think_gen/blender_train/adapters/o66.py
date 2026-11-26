"""O-66 animal colour sorting: six coloured animal faces move into the matching bins.

Parameters (all 10,000 clips): ``num_colors`` 3 and ``animals_per_color`` 2 everywhere, so
6 ``animals`` (one each of cat, fox, dog, bear, rabbit, panda per clip; ``color_name`` /
``color_rgb`` from an 18-colour palette, ``size`` 35, ``initial_center`` x 50-974 and y
50-666, ``target_center``) and 3 ``containers`` (``rect`` [151 / 442 / 733, 874, 140, 120]
in every clip, one per colour, ``color_rgb`` equal to its animals'). Each container's two
animals end at ``(x + 35, 914)`` and ``(x + 105, 914)``. One constant v8 prompt.

Facts measured 2026-11-23 on the staged source clips (``outputs/blender-train-1m/source``;
re-checked by gate G1 on 200 clips):

* every clip is 41 frames at 10 fps; background (251, 253, 250);
* a container is a 4 px outline of its colour just inside ``rect`` (stroke from ``x`` to
  ``x + 4`` and ``x + w - 4`` to ``x + w``), a pale tint of its colour inside (within 21 RGB
  of the background) and a 1 px dashed grey divider at ``x + w / 2`` (both left to the
  background / the 3 x 3 opening of G1, not drawn by the record);
* the animal drawings are fixed per type (``animal_size`` is 35 in every clip) and coloured
  from the animal's colour ``c``: calibrated once from source first frames by
  ``scripts/blender_train/o66_calibrate_faces.py`` into ``data/o66_faces.json`` (silhouette
  plus parts: ``light50`` = c + 50 bear muzzle, ``light60`` = c + 60 rabbit inner ears,
  ``dark100`` = c - 100 fox inner ears, ``dark155`` = c - 155 panda ears and eye patches,
  white fox muzzle / panda pupils / rabbit teeth, (40, 40, 40) eyes and noses, pink dog
  tongue and rabbit nose; clipped to 0-255);
* all six animals move at once, each in a straight line from ``initial_center`` to
  ``target_center``, with progress ``ease_in_out_quad((f - 8) / 24)``: still to frame 8,
  half way on frame 20, arrived on frame 32 (tracked medians 0.011 / 0.053 / 0.123 / 0.220
  / 0.345 / 0.498 on frames 10-20 of 12 tracks vs 0.014 / 0.056 / 0.125 / 0.222 / 0.347 /
  0.5 modelled); then still to the last frame. Animals are drawn after the containers, in
  list order.

**Design re-solve (not a source defect): simultaneous straight paths cross.** The six
drawings pass through each other: in 9,781 of 10,000 clips two animals come within
``CLEAR`` = 64 px (two solid toys' footprints) mid-move. Solid objects cannot do that, so
:func:`plan` keeps every straight path, start and destination, the start frame 8 and the
arrival frame 32, and tunes each animal's speed along its path (prioritised velocity tuning:
a dynamic programme over quarter frames and 4 px progress steps, top speed ``VMAX``,
backtracked towards the source's ease-in-out; animal orders tried heuristically, then all
720) so that no two footprints come within ``CLEAR`` at any quarter frame. When the two
animals of one bin would each have to pass over the other's slot after it is occupied (no
timing helps), :func:`build` swaps their slots: same bin, same answer (``slot_options``).
Register over all 10,000 clips (``scripts/blender_train/o66_register.py``, 2026-11-23):
**0 refused**, **1,706 with one or more bins' slots swapped**, least clearance 64.0 px; the
progress share departs from the source's by 0.0105 on average (largest per clip: < 0.1 in
3,053 clips, < 0.2 in 6,935, < 0.5 in 9,858, max 0.8); 3.6 of 6 animals per clip stay within
0.02 of the source profile throughout. (A first planner that only shifted and shortened one
ease window per animal, without slot swaps, refused 2,298 clips.)
:func:`g1_record` is the source-faithful record (G1 tests it against the video); the
shipped record (:func:`build`) adds ``scene["progress"]`` (per animal, its path share at
every quarter frame of 8-32), which only the design reads, and retracks swapped animals to
their new slot on the source timing, so key frames 0, 8, 32 and 40 match the design.

Source-defect register (plan 5.3, D6), all 10,000 clips: the audit found no defect (bins and
colours consistent, every target inside its own bin); the v8 prompt's "scattered at the top
of the canvas" is loose wording (animals reach y 666), kept as v8 has it.
"""

from __future__ import annotations

import itertools
import json
import math
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

if TYPE_CHECKING:  # the design loads this module inside Blender, which has no pyarrow
    from think_gen.blender_train.params import SourceClip

FAMILY = "O-66"
FRAMES, FPS = 41, 10.0
BACKGROUND = (251, 253, 250)
SIZE = 35
MOVE_START, MOVE_FRAMES = 8, 24  # progress (f - 8) / 24, eased in and out
MOVE_END = MOVE_START + MOVE_FRAMES
BIN_STROKE = 4.0
ROBOT_R = 31.0  # footprint radius of a toy (canvas px); the two in one bin are 70 px apart
CLEAR = 64.0  # least centre distance between two footprints at any time
STEP = 0.25  # schedule sampling (frames)
DS = 4.0  # progress quantum of the schedule (canvas px)
VMAX = 100.0  # top speed (canvas px per frame); the source peaks at 2 L / 24 <= 96
MAX_ORDERS = 720
REGISTER = {"paths_cross": 9781, "slots_swapped": 1706, "refused_no_schedule": 0}


class Refused(ValueError):
    """A clip the design cannot stage (raised by :func:`build`)."""


@lru_cache(maxsize=1)
def faces() -> dict:
    """Calibrated drawings (``data/o66_faces.json``)."""
    return json.loads((Path(__file__).parent / "data" / "o66_faces.json").read_text())


def class_color(name: str, c: tuple[int, int, int]) -> tuple[int, int, int]:
    """Colour of drawing class ``name`` for an animal of colour ``c``."""
    kind, v = faces()["classes"][name]
    if kind == "add":
        return tuple(int(min(255, max(0, ch + v))) for ch in c)  # type: ignore[return-value]
    return tuple(int(ch) for ch in v)  # type: ignore[return-value]


def ease(u: float) -> float:
    """Ease-in-out quadratic on [0, 1] (clamped)."""
    u = min(1.0, max(0.0, u))
    return 2 * u * u if u < 0.5 else 1 - 2 * (1 - u) ** 2


def progress(f: float, a: float = MOVE_START, b: float = MOVE_END) -> float:
    """Share of the path covered at frame ``f`` for a move over frames ``a`` to ``b``."""
    return ease((f - a) / (b - a))


# ----------------------------------------------------------------------------- schedule
def _source_track(n_samples: int) -> np.ndarray:
    """Source progress share at every schedule sample (frames 8-32 in ``STEP`` steps)."""
    ts = MOVE_START + STEP * np.arange(n_samples)
    u = np.clip((ts - MOVE_START) / MOVE_FRAMES, 0.0, 1.0)
    return np.where(u < 0.5, 2 * u * u, 1 - 2 * (1 - u) ** 2)


def _profile(s: np.ndarray, g: np.ndarray, fixed: list[np.ndarray]) -> np.ndarray | None:
    """Progress (px along the path) at every sample, or None: velocity tuning on one path.

    Dynamic programming over (sample, progress step of ``DS`` px): a mover may wait or
    advance up to ``VMAX`` per frame, must keep ``CLEAR`` from every ``fixed`` trajectory
    (T, 2) at every sample and must arrive by the last sample (frame 32). Among the feasible
    profiles the one closest to the source's ease-in-out is kept (backtracking towards it).
    """
    n_t = int(round(MOVE_FRAMES / STEP)) + 1
    length = float(np.linalg.norm(g - s))
    k_end = max(1, int(math.ceil(length / DS)))
    ks = np.arange(k_end + 1)
    share = np.minimum(1.0, ks * DS / length)
    pts = s[None, :] + share[:, None] * (g - s)[None, :]  # K, 2
    free = np.ones((n_t, k_end + 1), bool)
    for f in fixed:
        d = np.linalg.norm(pts[None, :, :] - f[:, None, :], axis=-1)  # T, K
        free &= d >= CLEAR
    jmax = max(1, int(VMAX * STEP // DS))
    reach = np.zeros((n_t, k_end + 1), bool)
    reach[0, 0] = free[0, 0]
    for t in range(1, n_t):
        c = np.concatenate([[0], np.cumsum(reach[t - 1])])
        lo = np.maximum(ks - jmax, 0)
        reach[t] = free[t] & ((c[ks + 1] - c[lo]) > 0)
    if not reach[-1, k_end]:
        return None
    want = _source_track(n_t) * k_end
    k = k_end
    out = [k]
    for t in range(n_t - 1, 0, -1):
        cand = np.flatnonzero(reach[t - 1, max(0, k - jmax) : k + 1]) + max(0, k - jmax)
        k = int(cand[np.argmin(np.abs(cand - want[t - 1]))])
        out.append(k)
    return np.minimum(np.asarray(out[::-1], float) * DS, length)


def _trajectory(s: np.ndarray, g: np.ndarray, prog: np.ndarray) -> np.ndarray:
    length = float(np.linalg.norm(g - s))
    return s[None, :] + (prog / length)[:, None] * (g - s)[None, :]


def plan(starts: list, targets: list) -> dict | None:
    """Collision-free progress profiles for all movers (prioritised velocity tuning).

    Every mover keeps its straight path; it may set off later, pause and arrive earlier than
    the source, but starts no earlier than frame 8 and has arrived by frame 32. Orders are
    tried heuristically first, then exhaustively up to ``MAX_ORDERS``. Returns
    ``{"progress": [[share per sample], ...], "order": [...], "clearance": px}`` or None.
    """
    s = np.asarray(starts, float)
    g = np.asarray(targets, float)
    n = len(s)
    lengths = np.linalg.norm(g - s, axis=1)
    heur = [np.argsort(-lengths), np.argsort(s[:, 1])[::-1], np.argsort(lengths), range(n)]
    orders = [tuple(int(i) for i in o) for o in heur] + list(itertools.permutations(range(n)))
    seen: set = set()
    for order in orders:
        if order in seen:
            continue
        seen.add(order)
        if len(seen) > MAX_ORDERS:
            break
        trajs: dict[int, np.ndarray] = {}
        profs: dict[int, np.ndarray] = {}
        for i in order:
            prog = _profile(s[i], g[i], list(trajs.values()))
            if prog is None:
                break
            profs[i] = prog
            trajs[i] = _trajectory(s[i], g[i], prog)
        if len(trajs) == n:
            P = np.stack([trajs[i] for i in range(n)])
            dd = [np.linalg.norm(P[i] - P[j], axis=-1).min() for i in range(n)
                  for j in range(i + 1, n)]  # fmt: skip
            return {
                "progress": [[round(float(v / lengths[i]), 5) for v in profs[i]] for i in range(n)],
                "order": list(order),
                "clearance": round(float(min(dd)), 2),
            }
    return None


def slot_options(targets: list, bins: list) -> list[list]:
    """The source's slot assignment first, then every swap of a bin's two slots."""
    groups: dict = {}
    for i, b in enumerate(bins):
        groups.setdefault(b, []).append(i)
    pairs = [v for v in groups.values() if len(v) == 2]
    out = []
    for mask in itertools.product((0, 1), repeat=len(pairs)):
        t = [list(v) for v in targets]
        for m, (i, j) in zip(mask, pairs):
            if m:
                t[i], t[j] = t[j], t[i]
        out.append(t)
    return out


def schedule_progress(prog: list[float], f: float) -> float:
    """Progress share at (fractional) frame ``f`` of a ``plan`` profile (linear between
    samples; 0 before frame 8, 1 after frame 32)."""
    q = (f - MOVE_START) / STEP
    if q <= 0:
        return 0.0
    if q >= len(prog) - 1:
        return 1.0
    i = int(math.floor(q))
    return prog[i] + (prog[i + 1] - prog[i]) * (q - i)


# ----------------------------------------------------------------------------- record
def _rect_loop(w: float, h: float) -> list[list[float]]:
    hw, hh = w / 2 - BIN_STROKE / 2, h / 2 - BIN_STROKE / 2
    return [[-hw, -hh], [hw, -hh], [hw, hh], [-hw, hh]]


def g1_record(clip: SourceClip) -> TaskRecord:
    """The record as the source draws it (no schedule, never refused)."""
    p = clip.parameters
    if int(p["animal_size"]) != SIZE or any(int(a["size"]) != SIZE for a in p["animals"]):
        raise ValueError(f"{clip.clip_id}: animal size is not {SIZE}")
    lib = faces()["types"]
    ents: list[Entity] = []
    bins = {}
    for k, c in enumerate(p["containers"]):
        x, y, w, h = c["rect"]
        bins[c["color_name"]] = k
        ents.append(
            Entity(
                f"bin_{k}",
                "bin",
                "marker",
                Geom("outline", {"points": _rect_loop(w, h), "width": BIN_STROKE}),
                tuple(int(v) for v in c["color_rgb"]),
                constant_track(FRAMES, x=x + w / 2, y=y + h / 2),
                attrs={"rect": [x, y, w, h], "color_name": c["color_name"]},
            )
        )
    answer = {}
    for i, a in enumerate(p["animals"]):
        col = tuple(int(v) for v in a["color_rgb"])
        (sx, sy), (gx, gy) = a["initial_center"], a["target_center"]
        track = []
        for f in range(FRAMES):
            t = progress(f)
            track.append(state(sx + (gx - sx) * t, sy + (gy - sy) * t))
        face = lib[a["type"]]
        aid = f"animal_{i}"
        k = bins[a["color_name"]]
        answer[aid] = f"bin_{k}"
        ents.append(
            Entity(
                aid,
                "animal",
                "task",
                Geom("poly", {"points": face["silhouette"]}),
                col,
                track,
                attrs={
                    "type": a["type"],
                    "color_name": a["color_name"],
                    "bin": f"bin_{k}",
                    "start": [sx, sy],
                    "target": [gx, gy],
                },  # fmt: skip
            )
        )
        for j, part in enumerate(face["parts"]):
            ents.append(
                Entity(
                    f"{aid}_p{j}",
                    f"face_{part['class']}",
                    "static",
                    Geom("poly", {"points": part["points"]}),
                    class_color(part["class"], col),
                    [dict(s) for s in track],
                    # A part mostly covered by an animal drawn after it keeps a sliver along
                    # the covering outline, where the source shows that outline (3 of 200
                    # clips failed on such slivers): no agreement score on those frames.
                    attrs={"part_of": aid, "g1_skip_outline_sliver": True},
                )
            )
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"bins": answer},
        background=BACKGROUND,
        scene={},
        events=[
            {"frame": MOVE_START, "type": "move_start"},
            {"frame": MOVE_END, "type": "move_end"},
        ],
        flags=[],
    )


def build(clip: SourceClip) -> TaskRecord:
    """The shipped record: :func:`g1_record` plus the collision-free schedule (or refusal).

    When no schedule exists for the source's slots, the two slots of a bin may be swapped
    (the bin, i.e. the answer, is unchanged); the swapped animals' tracks then end in their
    new slot on the source's timing, so record and design agree on every key frame.
    """
    rec = g1_record(clip)
    animals = [e for e in rec.entities if e.kind == "animal"]
    starts = [e.attrs["start"] for e in animals]
    targets = [e.attrs["target"] for e in animals]
    for k, option in enumerate(slot_options(targets, [e.attrs["bin"] for e in animals])):
        sched = plan(starts, option)
        if sched is not None:
            break
    else:
        raise Refused(f"{clip.clip_id}: no collision-free schedule for the six toys")
    for e, tgt in zip(animals, option):
        if list(tgt) == list(e.attrs["target"]):
            continue
        (sx, sy), (gx, gy) = e.attrs["start"], tgt
        track = [state(sx + (gx - sx) * progress(f), sy + (gy - sy) * progress(f))
                 for f in range(FRAMES)]  # fmt: skip
        for part in rec.entities:
            if part.id == e.id or part.attrs.get("part_of") == e.id:
                part.track = [dict(st) for st in track]
        e.attrs["source_target"] = e.attrs["target"]
        e.attrs["target"] = [gx, gy]
    if k:
        rec.flags.append("slots_swapped")
    rec.scene["progress"] = {e.id: pr for e, pr in zip(animals, sched["progress"])}
    rec.scene["schedule_order"] = [animals[i].id for i in sched["order"]]
    rec.scene["clearance_px"] = sched["clearance"]
    rec.flags.append("rescheduled")
    return rec
