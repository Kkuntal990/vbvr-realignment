"""O-36 grid shift: every block on an n x n grid moves ``steps`` cells in one direction.

Parameters give the whole task: ``grid_size`` (4-12), ``direction``, ``steps`` (1-3), the
block ``color`` and ``initial_positions`` / ``final_positions`` as **[row, col]** (row 0 at the
top). Checked offline on all 10,000 clips: final = initial + steps x direction for every block,
every position in range, no duplicates. The convention is asserted by gate G1 (a transposed
record fails it; ``tests/blender_train/test_o36.py``).

Drawing, measured 2026-11-22 on staged first frames (1024^2, 35 frames, 16 fps):

* the grid fills the canvas: cell = 1024 / n, 1 px dark lines (about RGB 47,52,46 after the
  codec) at ``floor(k * cell)``; background about RGB 248,252,247;
* each block is a square of side 0.85 x cell centred in its cell (n=4: 216 px of 256,
  n=7: 124 of 146.3, n=12: 72-73 of 85.3), filled with ``color`` and edged by a 2 px black
  border; its centre sits 0.5 px up-left of the cell centre.

Timing (all 200 staged clips): every block holds frames 0-5, moves at constant speed from
frame 5 to frame 29 (24 frames, e.g. 18.29 px/frame for 3 steps of 146.3 px) and holds to the
end. All blocks move together.

Source defect (not rendered, flagged): ``color_name`` "purple" is RGB 108,117,125 (slate grey)
in 496 of 10,000 clips; the v8 prompt names no colour, so nothing shows it.
"""

from __future__ import annotations

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import CANVAS, Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-36"
FRAMES, FPS = 35, 16.0
MOVE_START, MOVE_END = 5, 29
BLOCK_FRAC = 0.85
GRID_RGB = (45, 50, 45)
BACKGROUND = (248, 252, 247)
DIRS = {"right": (0, 1), "left": (0, -1), "up": (-1, 0), "down": (1, 0)}


def cell_centre(rc: list[int], cell: float) -> tuple[float, float]:
    """Canvas centre (x, y) of the block drawn in cell ``[row, col]``."""
    r, c = rc
    return (c + 0.5) * cell - 0.5, (r + 0.5) * cell - 0.5


def progress(f: int) -> float:
    """Share of the move done at frame ``f`` (linear between MOVE_START and MOVE_END)."""
    return min(max((f - MOVE_START) / (MOVE_END - MOVE_START), 0.0), 1.0)


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-36 record."""
    p = clip.parameters
    n = int(p["grid_size"])
    cell = CANVAS / n
    dr, dc = DIRS[p["direction"]]
    k = int(p["steps"])
    color = tuple(int(v) for v in p["color"])
    side = BLOCK_FRAC * cell
    ents = [
        Entity(
            "grid",
            "grid",
            "static",
            Geom("grid", {"rows": n, "cols": n, "cell": cell, "origin": [0, 0], "width": 2}),
            GRID_RGB,
            constant_track(FRAMES, x=0, y=0),
        )
    ]
    for i, (rc, fin) in enumerate(zip(p["initial_positions"], p["final_positions"])):
        if [rc[0] + dr * k, rc[1] + dc * k] != list(fin):
            raise ValueError(
                f"{clip.clip_id}: block {i} final {fin} != {rc} + {k} {p['direction']}"
            )
        x0, y0 = cell_centre(rc, cell)
        x1, y1 = cell_centre(fin, cell)
        track = [
            state(x0 + (x1 - x0) * progress(f), y0 + (y1 - y0) * progress(f)) for f in range(FRAMES)
        ]
        ents.append(
            Entity(
                f"block_{i}",
                "block",
                "task",
                Geom("rect", {"w": side, "h": side}),
                color,
                track,
                answer_dependent=True,
                attrs={"row": rc[0], "col": rc[1], "final": list(fin)},
            )
        )
    flags = []
    if p.get("color_name") == "purple" and list(color) == [108, 117, 125]:
        flags.append("color_name_purple_is_grey")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "direction": p["direction"],
            "steps": k,
            "final_positions": [list(v) for v in p["final_positions"]],
        },
        background=BACKGROUND,
        scene={
            "grid_n": n,
            "cell_px": cell,
            "direction": p["direction"],
            "steps": k,
            # Grey task colours (128,128,128; 108,117,125) make the default RGB-inverse
            # recolour control vacuous; use the farthest cube corner instead.
            "g1_recolor_corner": True,
        },
        events=[
            {"frame": MOVE_START, "type": "move_start"},
            {"frame": MOVE_END, "type": "move_end"},
        ],
        flags=flags,
    )
