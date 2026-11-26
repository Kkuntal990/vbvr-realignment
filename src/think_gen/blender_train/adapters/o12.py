"""O-12 shape analogy, colour then scale: A -> B -> C :: D -> ? -> ?.

Layout is fixed (cells at x 180 / 518 / 856, rows y 341 / 682). Timing measured 2026-11-16
on staged clips (60 frames, 16 fps): the bottom-middle shape appears on frame 10 as a copy
of D and its colour moves linearly to the target colour by frame 30; the bottom-right shape
appears on frame 30 at the old scale and its size moves linearly to the target scale by
frame 50; both then hold.

Not in the parameters: the outline of each symbol. ``data/o12_shapes.json`` holds a
scale-1 polygon per symbol, calibrated from source first frames by
``scripts/blender_train/calibrate_o12_shapes.py`` (20 symbols, min IoU 0.92 across clips).
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-12"
FRAMES, FPS = 60, 16.0
APPEAR_B, COLOR_END = 10, 30
APPEAR_C, SCALE_END = 30, 50
BACKGROUND = (248, 250, 248)
ARROW = (0, 0, 0)
ARROW_POLY = [[-20, -1.5], [12, -1.5], [12, -6], [20, 0], [12, 6], [12, 1.5], [-20, 1.5]]


@lru_cache(maxsize=1)
def shapes() -> dict[str, list[list[float]]]:
    """Scale-1 outline per symbol (canvas px, centred)."""
    path = Path(__file__).parent / "data" / "o12_shapes.json"
    return json.loads(path.read_text())["scale_1_polygons_px"]


def _lerp(a: list[int], b: list[int], u: float) -> list[int]:
    return [int(round(x + (y - x) * u)) for x, y in zip(a, b)]


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-12 record."""
    p = clip.parameters
    obs = p["objects"]
    lib = shapes()
    ents = []
    for k, o in enumerate(obs):
        cx, cy = o["center"]
        track = []
        for f in range(FRAMES):
            if k < 4:
                track.append(state(cx, cy, scale=o["scale"], color=list(o["color"])))
            elif k == 4:
                u = min(max((f - APPEAR_B) / (COLOR_END - APPEAR_B), 0.0), 1.0)
                track.append(
                    state(cx, cy, scale=o["scale"], visible=f >= APPEAR_B,
                          color=_lerp(obs[3]["color"], o["color"], u))
                )  # fmt: skip
            else:
                u = min(max((f - APPEAR_C) / (SCALE_END - APPEAR_C), 0.0), 1.0)
                sc = obs[4]["scale"] + (o["scale"] - obs[4]["scale"]) * u
                track.append(
                    state(cx, cy, scale=round(sc, 4), visible=f >= APPEAR_C,
                          color=list(o["color"]))
                )  # fmt: skip
        row, col = divmod(k, 3)
        ents.append(
            Entity(
                f"cell_{'ABCDEF'[k]}",
                "analogy_shape",
                "task",
                Geom("poly", {"points": lib[o["symbol"]]}),
                tuple(o["color"]),
                track,
                answer_dependent=k >= 4,
                attrs={"symbol": o["symbol"], "row": row, "col": col, "outlined": True},
            )
        )
    for row, y in enumerate((341, 682)):
        for x in (349, 687):  # measured: 40 px arrows with 12 px heads between the cells
            ents.append(
                Entity(
                    f"arrow_{row}_{x}",
                    "analogy_arrow",
                    "static",
                    Geom("poly", {"points": ARROW_POLY}),
                    ARROW,
                    constant_track(FRAMES, x=x, y=y),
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
        answer={
            "symbol": obs[3]["symbol"],
            "color_to": list(obs[4]["color"]),
            "scale_to": obs[5]["scale"],
        },
        background=BACKGROUND,
        scene={"transformation": p["transformation_type"]},
        events=[
            {"frame": APPEAR_B, "type": "reveal_b"},
            {"frame": COLOR_END, "type": "color_done"},
            {"frame": APPEAR_C, "type": "reveal_c"},
            {"frame": SCALE_END, "type": "scale_done"},
        ],
        flags=["shape_outline_from_calibrated_library"],
    )
