"""O-55 camera orbit: a camera turns 180 degrees round a block sculpture at fixed elevation.

Parameters (profiled over all 10,000 clips, 2026-11-21): 6 or 7 face-connected unit blocks
(``objects[i].position_3d`` = cell ``[x, y, z]``, z up, min cell 0 on every axis, largest
extent 2-5 blocks); ``rotation_angle`` 180, ``final_view.azimuth = initial + 180 (mod 360)``
and constant elevation (20-40 deg) in 10,000/10,000; one block colour per clip (20 values,
not task information); the v8 prompt is one template (``A N-block sculpture ... N-degree``).

The generator's picture (ported from ``vbvr-omni-train`` ``adapters/o55_task.py``, where it
fitted 20 clips with silhouette IoU 0.97-0.99; re-checked here on 200 clips by gate G1): a
matplotlib 3-D axes, camera looking at the centroid of the block centres from azimuth ``a``
(from +x towards +y) and elevation ``e``, perspective distance 35.64, default 4:4:3 box over
cubic limits ``[0, max extent]`` - the picture is squashed along z by 0.75 and scaled by
``4 / extent``. Constants ``MODEL`` are px on a 128 grid (x8 for the 1024 canvas), refit at
1024 px here (see ``MODEL``).

Timing: 21 frames at 16 fps in every clip; the azimuth is still on frames 0-3, runs linearly
from ``initial`` to ``final`` over frames 3-17 and is still on 17-20. The generator
interpolates the raw azimuth numbers, so the turn is +180 when the initial azimuth is below
180 and -180 otherwise: the direction is in the parameters (both end on the same view).

Natural staging (the design): true cubes seen at the true elevation ``atan(tan e / 0.75)``,
which shows the generator's views up to a vertical scale. Blocks are opaque wood there,
while the generator draws translucent faces, so a block can be hidden from the start or end
view in the natural render although the abstract clip shows it through the others. The
adapter ray-casts the natural (orthographic, true-elevation) view at the design's pixel
scale and flags such clips (``block_hidden_at_start`` / ``block_hidden_at_end``: a block
shows fewer than ``HIDDEN_PX`` px at 512^2). Policy (D6): the clip is followed as it is (the
sculpture, its count and its views are exact); the flag only records that the first frame
does not show every block, so the count in the prompt is the only cue for it.
"""

from __future__ import annotations

import math

import cv2
import numpy as np

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, state

FAMILY = "O-55"
FRAMES, FPS = 21, 16.0
TURN_START, TURN_END = 3, 17
Z_SQUASH = 0.75
# Refit 2026-11-21 at 1024 px on 20 clips x 5 frames (silhouette IoU 0.959 -> 0.990): the
# omni-train constants (fitted at 128 px: dist 35.64, scale 16.677, cx 65.193, cy 61.823)
# left the outline 3-5 px off at full resolution, which G1 reads as unexplained edge blobs.
MODEL = {"dist": 34.682, "scale": 16.7125, "cx": 65.6082, "cy": 62.2605, "ext0": 4.0, "grid": 128}
BACKGROUND = (251, 253, 250)
# Natural render scale used for the hidden-block flag: block edge 1.05 world units, ortho
# scale 9.5 over 512 px (the eval camera of ``wooden_orbit_sculpture``).
BLOCK_PX = 1.05 * 512 / 9.5
HIDDEN_PX = 40  # the verifier's legibility floor (``verify.MIN_PX``)
CUBE = np.array(
    [[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]],
    float,
)
FACES = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def progress(f: float) -> float:
    """Share of the turn done at frame ``f`` (still, linear, still)."""
    return min(max((f - TURN_START) / (TURN_END - TURN_START), 0.0), 1.0)


def azimuths(a0: float, delta: float) -> list[float]:
    """Camera azimuth (degrees, not wrapped) on every frame."""
    return [a0 + delta * progress(f) for f in range(FRAMES)]


def true_elevation(e: float) -> float:
    """Elevation of true cubes whose view matches the generator's squashed axes at ``e``."""
    return math.degrees(math.atan(math.tan(math.radians(e)) / Z_SQUASH))


def basis(azimuth: float, elevation: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(view, right, up) unit vectors of a camera at ``azimuth`` / ``elevation`` degrees."""
    e, a = math.radians(elevation), math.radians(azimuth)
    view = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
    right = np.array([-math.sin(a), math.cos(a), 0.0])
    up = np.array([-math.sin(e) * math.cos(a), -math.sin(e) * math.sin(a), math.cos(e)])
    return view, right, up


def project_source(cells: np.ndarray, azimuth: float, elevation: float) -> list[np.ndarray]:
    """Canvas px (1024) of the 8 corners of every block in the generator's picture."""
    m = MODEL
    k = 1024 / m["grid"]
    view, right, up = basis(azimuth, elevation)
    extent = int((cells.max(axis=0) + 1).max())
    scale = m["scale"] * m["ext0"] / extent * k
    centre = cells.astype(float).mean(axis=0) + 0.5
    out = []
    for cell in cells:
        pts = (CUBE + cell - centre) * np.array([1.0, 1.0, Z_SQUASH])
        u, w, d = pts @ right, pts @ up, pts @ view
        persp = m["dist"] / (m["dist"] - d)
        out.append(
            np.stack([m["cx"] * k + scale * u * persp, m["cy"] * k - scale * w * persp], axis=1)
        )
    return out


def visible_px(cells: np.ndarray, azimuth: float, elevation: float) -> list[int]:
    """Pixels of every opaque block in an orthographic view at ``BLOCK_PX`` px per block.

    Blocks are painted far to near (lattice cells under a parallel projection), each with its
    own id; the count per id is what the camera sees of that block.
    """
    view, right, up = basis(azimuth, elevation)
    centre = cells.astype(float).mean(axis=0) + 0.5
    size = int(BLOCK_PX * 12)
    img = np.zeros((size, size), np.int32)
    order = sorted(range(len(cells)), key=lambda i: float((cells[i] + 0.5 - centre) @ view))
    for i in order:
        pts = CUBE + cells[i] - centre
        xy = np.stack([size / 2 + BLOCK_PX * (pts @ right), size / 2 - BLOCK_PX * (pts @ up)], 1)
        for face in FACES:
            cv2.fillConvexPoly(img, np.round(xy[list(face)]).astype(np.int32), i + 1)
    return [int((img == i + 1).sum()) for i in range(len(cells))]


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-55 record."""
    p = clip.parameters
    cells = np.array([o["position_3d"] for o in p["objects"]], int)
    if len(cells) != p["num_voxels"] or len({tuple(c) for c in cells}) != len(cells):
        raise ValueError(f"{clip.clip_id}: blocks are not num_voxels distinct cells")
    if cells.min() < 0:
        raise ValueError(f"{clip.clip_id}: negative cell index")
    a0 = float(p["initial_view"]["azimuth"])
    a1 = float(p["final_view"]["azimuth"])
    e = float(p["initial_view"]["elevation"])
    if p["final_view"]["elevation"] != e:
        raise ValueError(f"{clip.clip_id}: elevation changes over the clip")
    delta = a1 - a0
    if abs(delta) != 180.0 or float(p["rotation_angle"]) != 180.0:
        raise ValueError(f"{clip.clip_id}: turn {delta} is not 180 degrees")
    az = azimuths(a0, delta)
    color = tuple(int(round(255 * v)) for v in p["voxel_color"])
    per_frame = [project_source(cells, a, e) for a in az]
    ents = []
    for i, cell in enumerate(cells):
        track = []
        for f in range(FRAMES):
            corners = per_frame[f][i]
            cx, cy = corners.mean(axis=0)
            hull = cv2.convexHull(corners.astype(np.float32)).reshape(-1, 2)
            track.append(
                state(cx, cy, points=[[round(float(x - cx), 2), round(float(y - cy), 2)]
                                      for x, y in hull])
            )  # fmt: skip
        ents.append(
            Entity(
                f"block_{i}",
                "sculpture_block",
                "task",
                Geom("poly", {"points": track[0]["points"]}),
                color,
                track,
                # The generator strokes every cube edge dark (3 px at 1024), including the
                # front edge inside a block's own outline; G1 explains dark pixels inside an
                # ``outlined`` entity's footprint (the O-12 seam rule).
                # ``translucent``: the generator's faces are alpha-blended, so every block
                # is seen through the others; G1 measures its whole outline.
                attrs={"cell": [int(v) for v in cell], "outlined": True, "translucent": True},
            )
        )
    te = true_elevation(e)
    flags = []
    hidden = {}
    for name, a in (("start", a0), ("end", a1)):
        px = visible_px(cells, a, te)
        hidden[name] = [i for i, n in enumerate(px) if n < HIDDEN_PX]
        if hidden[name]:
            flags.append(f"block_hidden_at_{name}")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"final_azimuth": a1, "turn": delta, "block_count": len(cells)},
        background=BACKGROUND,
        scene={
            "cells": cells.tolist(),
            "elevation": e,
            "true_elevation": round(te, 4),
            "azimuth": [round(a, 4) for a in az],
            "hidden_blocks": hidden,
        },
        events=[
            {"frame": TURN_START, "type": "turn_start"},
            {"frame": (TURN_START + TURN_END) // 2, "type": "turn_mid"},
            {"frame": TURN_END, "type": "turn_end"},
        ],
        flags=flags,
    )
