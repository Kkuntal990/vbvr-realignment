"""Family controls for O-31 and O-32 (gate G1 supplement).

The four standard G1 perturbations act on the first task entity only (an O-31 prey, the
O-32 ball) and shift, delay, drop or recolour it. These controls aim at what each family's
answer is, and must all be rejected by G1:

* O-31 ``wrong_order`` - the black ball eats the first two balls of the sequence in swapped
  order (timing unchanged, so only the route differs);
* O-31 ``no_growth`` - the black ball never grows (the growth law is the other half of the
  answer: its final size);
* O-32 ``stops_early`` - the ball comes to rest on the second-to-last platform;
* O-32 ``linear_route`` - the fitted easing is replaced by constant speed over the same
  frames (tests that G1 can tell the fitted route rule from a plausible wrong one).

Measured 2026-11-22 on the first 40 staged clips of each family: 0/40 wrongly passed for
each of the four controls.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o31_answer_control.py \
        --family O-31 --limit 200 [--workers 4]
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from think_gen.blender_train.adapters import o31, o32
from think_gen.blender_train.gate_g1 import check_clip
from think_gen.blender_train.params import SourceClip, iter_family
from think_gen.blender_train.record import TaskRecord, state

logger = logging.getLogger(__name__)


def o31_wrong_order(clip: SourceClip) -> TaskRecord:
    """The record with the first two eats swapped."""
    p = copy.deepcopy(clip.parameters)
    seq = p["eating_sequence"]
    seq[0], seq[1] = seq[1], seq[0]
    prey = {o["id"]: o for o in p["objects"] if o["type"] == "prey"}
    pred = next(o for o in p["objects"] if o["type"] == "predator")
    pred["final_center"] = list(prey[seq[-1]]["center"])
    return o31.g1_record(SourceClip(clip.family, clip.clip_id, clip.video, clip.prompt, p))


def o31_no_growth(clip: SourceClip) -> TaskRecord:
    """The record with a black ball that keeps its first size."""
    r = o31.g1_record(clip)
    for s in r.entity("black_ball").track:
        s["scale"] = 1.0
    return r


def _o32_route(clip: SourceClip, u_of) -> TaskRecord:  # noqa: ANN001 - frame -> index coordinate
    r = o32.build(clip)
    world = [tuple(w) for w in r.scene["platforms_world"]]
    k, ctr = o32.projection([list(w) for w in world])
    ball, hl = r.entity("ball"), r.entity("ball_highlight")
    for f in range(r.frames):
        x, y = o32.to_canvas(*o32.route_point(u_of(f, len(world)), world), k, ctr)
        ball.track[f] = state(x, y)
        hl.track[f] = state(x + o32.HIGHLIGHT_OFF[0], y + o32.HIGHLIGHT_OFF[1])
    return r


def o32_stops_early(clip: SourceClip) -> TaskRecord:
    """The record with the ball resting on the second-to-last platform."""
    return _o32_route(clip, lambda f, n: o32.route_u(f, n) * (n - 2) / (n - 1))


def o32_linear_route(clip: SourceClip) -> TaskRecord:
    """The record with constant-speed travel over the same frames."""

    def u(f: int, n: int) -> float:
        t = min(1.0, max(0.0, (f - o32.HOLD) / o32.EASE_FRAMES))
        return (n - 1) * t

    return _o32_route(clip, u)


CONTROLS = {
    "O-31": {"wrong_order": o31_wrong_order, "no_growth": o31_no_growth},
    "O-32": {"stops_early": o32_stops_early, "linear_route": o32_linear_route},
}


def _one(args: tuple) -> dict:
    family, clip, video = args
    out = {"clip": clip.clip_id}
    for name, fn in CONTROLS[family].items():
        res = check_clip(fn(clip), video)
        out[name] = {"wrongly_passed": res.passed, "reasons": res.reasons[:2]}
    return out


def _one_thread() -> None:
    import cv2

    cv2.setNumThreads(1)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--family", required=True, choices=sorted(CONTROLS))
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = a.source / a.family
    ids = sorted(p.name for p in root.iterdir() if (p / "ground_truth.mp4").exists())[: a.limit]
    clips = {c.clip_id: c for c in iter_family(a.family, ids=set(ids))}
    jobs = [(a.family, clips[i], root / i / "ground_truth.mp4") for i in ids if i in clips]
    with ProcessPoolExecutor(a.workers, initializer=_one_thread) as ex:
        rows = list(ex.map(_one, jobs))
    summary = {}
    for name in CONTROLS[a.family]:
        checked = [r for r in rows if name in r]
        summary[name] = {
            "checked": len(checked),
            "wrongly_passed": [r["clip"] for r in checked if r[name]["wrongly_passed"]],
        }
    logger.info(json.dumps({"family": a.family, **summary}))
    for r in rows:
        for name in CONTROLS[a.family]:
            if name in r and r[name]["wrongly_passed"]:
                logger.info(json.dumps(r))


if __name__ == "__main__":
    main()
