"""Recover O-15's per-clip random draws (the unstored speed among them) by replaying the
generator's random stream.

The O-15 generator (``ball_bounces_given_time``; the source survives in
``vbvr-realignment/outputs/theme-smoke/repos/O-15_ball_bounces_given_time_data-generator``)
draws, per sample and in this order: ``random.choice(palette)``, ``x0``, ``y0``, ``speed``
(uniform 50-150 px/s), ``angle`` and ``num_bounces``. ``speed`` sets the clip's length but
is not stored in the parameters. Each generator run seeds ``random`` once
(``metadata.generation.seed``) and makes 10 samples (``task_id`` 0-9), so replaying the run
reproduces every draw. The replay is accepted only if colour, start, direction and bounce
count equal the stored parameters for every clip.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o15_draws.py

Writes ``src/think_gen/blender_train/adapters/data/o15_draws.json``: ``clip_id -> [x0, y0,
speed, angle]``, the raw draws. The parameters store ``initial_center`` and ``direction``
rounded to 6 decimals; the clip length truncates a float sum, so it needs the raw values.
"""

from __future__ import annotations

import json
import logging
import math
import random
from collections import defaultdict
from pathlib import Path

from think_gen.blender_train.params import DEFAULT_PARQUET, _family_table, clip_id_from_video

logger = logging.getLogger(__name__)
OUT = Path(__file__).resolve().parents[2] / "src/think_gen/blender_train/adapters/data"
# Generator config: ball_color_palette, margin 60 + radius 30, speed and bounce ranges.
PALETTE = [
    (0, 0, 0), (255, 0, 0), (0, 0, 255), (0, 128, 0), (255, 165, 0), (128, 0, 128),
    (255, 192, 203), (165, 42, 42), (0, 128, 128), (128, 128, 0), (220, 20, 60),
    (0, 191, 255), (50, 205, 50), (255, 140, 0), (138, 43, 226), (255, 20, 147),
    (210, 105, 30), (32, 178, 170), (184, 134, 11), (72, 61, 139),
]  # fmt: skip
LOW, HIGH = 90.0, 934.0
SPEED = (50.0, 150.0)
BOUNCES = (2, 6)
SAMPLES_PER_RUN = 10
TOL = 1e-6


def replay(seed: int) -> list[dict]:
    """The 10 samples of one generator run, as drawn."""
    random.seed(seed)
    out = []
    for _ in range(SAMPLES_PER_RUN):
        color = random.choice(PALETTE)
        x0 = random.uniform(LOW, HIGH)
        y0 = random.uniform(LOW, HIGH)
        speed = random.uniform(*SPEED)
        angle = random.uniform(0, 2 * math.pi)
        bounces = random.randint(*BOUNCES)
        vx, vy = speed * math.cos(angle), speed * math.sin(angle)
        out.append(
            {
                "color": list(color),
                "start": [x0, y0],
                "speed": speed,
                "angle": angle,
                "direction": math.atan2(vy, vx),
                "bounces": bounces,
            }
        )
    return out


def main() -> None:
    """CLI entry point."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    t = _family_table(str(DEFAULT_PARQUET), "O-15")
    runs: dict[int, dict[int, tuple[str, dict]]] = defaultdict(dict)
    for video, meta in zip(
        t.column("ground_truth_video_path").to_pylist(), t.column("metadata_json").to_pylist()
    ):
        m = json.loads(meta)
        idx = int(m["task_id"].rsplit("_", 1)[1])
        runs[int(m["generation"]["seed"])][idx] = (clip_id_from_video(video), m["parameters"])
    draws: dict[str, list[float]] = {}
    bad = []
    for seed, clips in runs.items():
        for i, draw in enumerate(replay(seed)):
            if i not in clips:
                continue
            cid, p = clips[i]
            o = p["objects"][0]
            ok = (
                draw["color"] == o["color"]
                and all(abs(a - b) < TOL for a, b in zip(draw["start"], o["initial_center"]))
                and abs(draw["direction"] - o["direction"]) < TOL
                and draw["bounces"] == p["num_bounces"]
            )
            if not ok:
                bad.append(cid)
                continue
            draws[cid] = [*draw["start"], draw["speed"], draw["angle"]]
    logger.info("replayed %d runs: %d clips matched, %d did not", len(runs), len(draws), len(bad))
    if bad:
        raise SystemExit(f"replay mismatch on {len(bad)} clips, e.g. {bad[:5]}")
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "o15_draws.json"
    path.write_text(json.dumps(dict(sorted(draws.items())), separators=(",", ":")) + "\n")
    logger.info("wrote %s", path)


if __name__ == "__main__":
    main()
