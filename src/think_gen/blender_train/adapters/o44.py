"""O-44 pipe rotation puzzle: four square tiles, each with one pipe elbow, turned to a loop.

Parameters (profiled over all 10,000 clips, 2026-11-21): the layout is the fixed 2 x 2 the
eval builder assumes in every clip - ``num_squares`` 4, ``square_size`` 220, tile top-left
corners (277, 277) / (527, 277) / (277, 527) / (527, 527) in index order (TL, TR, BL, BR) -
so nothing about the layout needs generalising. Every tile carries one elbow; the solved
patterns are the same ring in every clip (TL right+bottom, TR bottom+left, BL top+right,
BR top+left), ``target_angle`` is 0 everywhere and ``rotation_angle`` is the shortest signed
turn (|r| <= 180, 40,000/40,000 tiles); 1 or 2 tiles per clip need no turn (14,954 tiles).
The pipe colour takes 20 values; it carries no task information.

Angle convention (measured on clip 00000030): angles are degrees **clockwise on screen**
(image y down): the right leg at angle ``a`` points along ``(cos a, sin a)``. The record's
track ``angle`` is counter-clockwise on screen (:mod:`raster`), so it stores ``-a``.

Drawing constants measured from source pixels (clip 00000030, final frame): background
(245, 249, 251); tiles 220 px, near-white (251, 253, 250) with a 1 px grey edge on the
right and bottom; each leg runs from the tile centre 103 px towards a side midpoint with a
13 px stroke (half width 6.5), the corner square-capped.

Timing (fitted on 5 tiles of 4 clips by per-frame angle search, mean error 0.25 deg; checked
on 200 clips by gate G1): 97 frames at 16 fps in every clip; all tiles turn **at the same
time** with a quadratic ease-in-out from frame 16 to frame 80 and hold before and after.
"""

from __future__ import annotations

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-44"
FRAMES, FPS = 97, 16.0
TURN_START, TURN_END = 16, 80
BACKGROUND = (245, 249, 251)
TILE_RGB = (251, 253, 250)
SQUARE = 220
LEG, HALF_W = 103.0, 6.5
SIDES = ("top", "right", "bottom", "left")
# Clockwise screen angle that turns the base elbow (top + left legs) into each pattern.
PATTERN_OFFSET = {
    ("top", "left"): 0,
    ("top", "right"): 90,
    ("right", "bottom"): 180,
    ("bottom", "left"): 270,
}
SOLVED = [("right", "bottom"), ("bottom", "left"), ("top", "right"), ("top", "left")]


def ease(u: float) -> float:
    """Quadratic ease-in-out on [0, 1]."""
    u = min(max(u, 0.0), 1.0)
    return 2 * u * u if u < 0.5 else 1 - (-2 * u + 2) ** 2 / 2


def progress(f: int) -> float:
    """Share of every tile's turn done at frame ``f``."""
    return ease((f - TURN_START) / (TURN_END - TURN_START))


def base_elbow() -> list[list[float]]:
    """The top + left elbow as one L polygon (local px, y down, centre at the origin)."""
    w, n = HALF_W, LEG
    return [[-w, -n], [w, -n], [w, w], [-n, w], [-n, -w], [-w, -w]]


def elbow(pattern: tuple[str, ...]) -> list[list[float]]:
    """Local L polygon of an elbow with the given legs at angle 0."""
    off = PATTERN_OFFSET[pattern]
    out = []
    for x, y in base_elbow():
        # clockwise on screen by ``off`` (y down): (x, y) -> (x c - y s, x s + y c)
        c, s = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[off]
        out.append([x * c - y * s, x * s + y * c])
    return out


def cw_angle(o: dict, f: int) -> float:
    """Clockwise screen angle of tile ``o`` at frame ``f`` (not wrapped)."""
    return o["initial_angle"] + o["rotation_angle"] * progress(f)


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-44 record."""
    p = clip.parameters
    obs = p["objects"]
    if p["num_squares"] != 4 or len(obs) != 4 or p["square_size"] != SQUARE:
        raise ValueError(f"{clip.clip_id}: not the fixed 2 x 2 layout")
    color = tuple(int(v) for v in p["pipe_color"])
    ents: list[Entity] = []
    pipes: list[Entity] = []
    for k, o in enumerate(obs):
        pattern = tuple(s for s in SIDES if o["pipe_pattern"][s])
        if pattern != SOLVED[k] or o["target_angle"] != 0:
            raise ValueError(f"{clip.clip_id}: tile {k} is not the family's solved ring")
        if (o["initial_angle"] + o["rotation_angle"] - o["target_angle"]) % 360:
            raise ValueError(f"{clip.clip_id}: tile {k} rotation does not reach its target")
        cx, cy = o["center"]
        ents.append(
            Entity(
                f"tile_{k}",
                "puzzle_tile",
                "static",
                Geom("rect", {"w": SQUARE, "h": SQUARE}),
                TILE_RGB,
                constant_track(FRAMES, x=cx, y=cy),
                attrs={"index": k},
            )
        )
        pipes.append(
            Entity(
                f"pipe_{k}",
                "pipe_elbow",
                "task",
                Geom("poly", {"points": elbow(pattern)}),
                color,
                [state(cx, cy, angle=-cw_angle(o, f)) for f in range(FRAMES)],
                answer_dependent=o["rotation_angle"] != 0,
                attrs={
                    "index": k,
                    "pattern": list(pattern),
                    "base_offset_cw": PATTERN_OFFSET[pattern],
                    "initial_cw": o["initial_angle"],
                    "rotation_cw": o["rotation_angle"],
                },
            )
        )
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents + pipes,
        answer={
            "rotation_cw": [o["rotation_angle"] for o in obs],
            "final_cw": [o["target_angle"] for o in obs],
        },
        background=BACKGROUND,
        scene={"layout": "2x2", "square_size": SQUARE},
        events=[
            {"frame": TURN_START, "type": "turn_start"},
            {"frame": (TURN_START + TURN_END) // 2, "type": "turn_mid"},
            {"frame": TURN_END, "type": "turn_end"},
        ],
        flags=[],
    )
