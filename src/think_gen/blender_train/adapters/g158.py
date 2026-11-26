"""G-158 identify all hollow points: circle every hollow (outlined) point with a red ring.

Facts measured 2026-11-21 on the 200 staged clips (``scripts/blender_train/g158_*``):

* every clip is 80 frames at 16 fps (200/200); the scene is static except for the rings;
* background (251, 253, 250); solid points are filled black discs, hollow points a black
  outline ~2 px wide at the same outer radius; all points of a clip share one radius;
* the radius is **not in the parameters**: random per clip, 51-68 px (200 clips). The
  record carries a nominal radius; :func:`calibrate` reads the clip's radius from the
  source first frame for gate G1 only (position-independent: median equivalent radius of
  the dark connected components);
* one red ring (249, 0, 3) per hollow point, ~3 px wide, covering radius r+3 .. r+5;
  all rings fade in together. Ring opacity per frame is the same in every clip (max
  deviation 0.007 over 199 clips; kept as the measured table :data:`RING_ALPHA`, an eased
  ramp from frame 12 to 72); it first reaches 0.1 on frame 22, the record's reveal frame
  (before it the faint ring is within the colour tolerance of the background);
* the parameters list solids first, then hollows (10,000/10,000); ``hollow_indices``
  always equals the indices of ``type == "hollow"``.

Register: 74 of 10,000 clips have no hollow point, so nothing is ever circled (``no_hollow``
flag, "no visible change" row of the plan's register). Policy: follow the clip.
"""

from __future__ import annotations

import math

import cv2
import numpy as np

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-158"
FRAMES, FPS = 80, 16.0
BACKGROUND = (251, 253, 250)
INK = (0, 0, 0)
RED = (249, 0, 3)
NOMINAL_R = 59.0
# The source outline is ~2 px; the record strokes it 3 px wide (inward from the outer
# radius) so that G1's 3 x 3 erosion of large masks leaves the middle row on the drawn
# outline instead of erasing a 2 px ring entirely ("never visible").
HOLLOW_W = 3.0
RING_GAP, RING_W = 5.5, 3.0  # ring outer radius = r + RING_GAP, stroke inward RING_W
REVEAL = 22
# Ring opacity per frame: median over 199 staged clips (max deviation 0.007 per frame).
RING_ALPHA = (
    0.0,
    0.0,
    0.0,
    0.0,
    0.0,
    0.0,
    0.0,
    0.0,
    0.0,
    0.0,
    0.0,
    0.0,
    0.004,
    0.004,
    0.008,
    0.016,
    0.022,
    0.036,
    0.05,
    0.056,
    0.074,
    0.084,
    0.104,
    0.114,
    0.156,
    0.16,
    0.178,
    0.194,
    0.214,
    0.234,
    0.26,
    0.278,
    0.298,
    0.326,
    0.344,
    0.37,
    0.416,
    0.428,
    0.444,
    0.466,
    0.488,
    0.508,
    0.533,
    0.554,
    0.58,
    0.6,
    0.626,
    0.646,
    0.696,
    0.707,
    0.722,
    0.738,
    0.754,
    0.774,
    0.793,
    0.81,
    0.824,
    0.844,
    0.856,
    0.876,
    0.916,
    0.92,
    0.928,
    0.934,
    0.944,
    0.95,
    0.956,
    0.962,
    0.968,
    0.968,
    0.968,
    0.972,
    1.0,
    1.0,
    1.0,
    1.0,
    1.0,
    1.0,
    1.0,
    1.0,
)


def ring_alpha(f: int) -> float:
    """Measured opacity of the red rings on frame ``f``."""
    return RING_ALPHA[min(max(f, 0), len(RING_ALPHA) - 1)]


def _lerp(a: tuple, b: tuple, u: float) -> list[int]:
    return [int(round(x + (y - x) * u)) for x, y in zip(a, b)]


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-158 record."""
    p = clip.parameters
    pts = p["points"]
    hollow = sorted(int(i) for i in p["hollow_indices"])
    r = NOMINAL_R
    ents = []
    for i, q in enumerate(pts):
        x, y = q["position"]
        is_hollow = q["type"] == "hollow"
        geom = Geom("ring", {"r": r, "width": HOLLOW_W}) if is_hollow else Geom("circle", {"r": r})
        ents.append(
            Entity(
                f"point_{i}",
                "hollow_point" if is_hollow else "solid_point",
                "task",
                geom,
                INK,
                constant_track(FRAMES, x=x, y=y),
                attrs={"hollow": is_hollow, "index": i},
            )
        )
    for i in hollow:
        x, y = pts[i]["position"]
        track = [
            state(x, y, visible=f >= REVEAL, color=_lerp(BACKGROUND, RED, ring_alpha(f)))
            for f in range(FRAMES)
        ]
        ents.append(
            Entity(
                f"ring_{i}",
                "marker_ring",
                "task",
                Geom("ring", {"r": r + RING_GAP, "width": RING_W}),
                RED,
                track,
                answer_dependent=True,
                attrs={"target": f"point_{i}"},
            )
        )
    flags = [] if hollow else ["no_hollow"]
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"hollow_indices": hollow},
        background=BACKGROUND,
        scene={"point_radius": r, "radius_source": "nominal"},
        events=[
            {"frame": REVEAL - 1, "type": "before_reveal"},
            {"frame": REVEAL, "type": "reveal"},
            {"frame": REVEAL + 3, "type": "rings_drawn"},
        ],
        flags=flags,
    )


def measure_radius(first_frame: np.ndarray) -> float | None:
    """The clip's point radius from the source first frame (median over points).

    Uses dark connected components only, never the record's positions, so a perturbed
    record cannot steer the measurement: a filled disc gives ``sqrt(area / pi)``, a hollow
    outline half its bounding-box width.
    """
    dark = (first_frame.astype(np.int32).sum(-1) < 380).astype(np.uint8)
    n, _, stats, _ = cv2.connectedComponentsWithStats(dark, connectivity=8)
    radii = []
    for k in range(1, n):
        x, y, w, h, area = stats[k]
        if max(w, h) < 60:
            continue
        rb = (w + h) / 4
        filled = area / (math.pi * rb * rb) > 0.6
        radii.append(math.sqrt(area / math.pi) if filled else rb)
    return float(np.median(radii)) if radii else None


def calibrate(rec: TaskRecord, first_frame: np.ndarray) -> TaskRecord:
    """G1 only: replace the nominal point radius with the clip's measured radius."""
    r = measure_radius(first_frame)
    if r is None:
        return rec
    for e in rec.entities:
        if e.kind in ("solid_point", "hollow_point"):
            e.geom.params["r"] = r + 0.5
        elif e.kind == "marker_ring":
            e.geom.params["r"] = r + RING_GAP
    rec.scene["point_radius"] = round(r, 2)
    rec.scene["radius_source"] = "calibrated"
    return rec
