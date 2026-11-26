"""G-138 spot the unique colour: outline the one shape whose colour appears only once.

Facts measured 2026-11-21 on the 200 staged clips:

* every clip is 20 frames at 16 fps (200/200); shapes never move;
* background (251, 253, 250). Four shape types, axis-aligned, bounding box centred on
  ``center`` (within 1.6 px): ``rectangle`` (w, h independent, 104-206 px), ``triangle``
  (equilateral, apex up, side 90-161 px), ``polygon`` (regular hexagon, vertex up,
  flat-to-flat width 90-161 px) and ``circle`` (diameter 126-246 px);
* shapes are drawn translucent over the background: displayed colour =
  ``bg + alpha * (colour - bg)`` with one alpha per colour per clip, 0.55-0.87
  (residual <= 4.3 RGB). All parameter colours are saturation/value 0.9 hues; distinct
  colours in a clip are at least 45 deg of hue apart (10,000 clips);
* the answer contour is black, ~4 px wide, centred ~1.5 px inside the shape edge, the
  whole outline at once, fading in linearly: opacity ``(f - 8) / 12`` (median over 200
  clips, max deviation 0.03). Opacity first exceeds 0.1 on frame 10, the record's reveal.

Not in the parameters: each shape's size and its display alpha (random per clip). The
record carries a size drawn deterministically from the measured range of its type (seeded by
clip id and index; capped so neighbours never touch) and a nominal alpha of 0.7; these feed
the natural design, where size is nuisance variation. :func:`calibrate` reads the true size
and alpha from the source first frame for gate G1 only.
"""

from __future__ import annotations

import math
import random

import cv2
import numpy as np

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-138"
FRAMES, FPS = 20, 16.0
BACKGROUND = (251, 253, 250)
INK = (0, 0, 0)
NOMINAL_ALPHA = 0.7
ALPHA_RANGE = (0.5, 0.9)
RAMP_START, RAMP_FRAMES = 8, 12
REVEAL = 10
CONTOUR_W, CONTOUR_INSET = 4.0, 1.5
# Measured size ranges in canvas px: rectangle w and h, triangle side, hexagon
# flat-to-flat width, circle diameter.
SIZE_RANGE = {
    "rectangle": (104.0, 206.0),
    "triangle": (90.0, 161.0),
    "polygon": (90.0, 161.0),
    "circle": (126.0, 246.0),
}
GAP_PX = 8.0


def contour_alpha(f: int) -> float:
    """Measured opacity of the black contour on frame ``f``."""
    return min(max((f - RAMP_START) / RAMP_FRAMES, 0.0), 1.0)


def displayed(color: tuple, alpha: float) -> tuple[int, int, int]:
    """Source display colour of a shape drawn at ``alpha`` over the background."""
    return tuple(int(round(b + alpha * (c - b))) for b, c in zip(BACKGROUND, color))  # type: ignore[return-value]


def outline(kind: str, size: tuple[float, float]) -> list[list[float]]:
    """Local outline (canvas px, y down, bbox centred) of a shape of ``size`` = (w, h)."""
    w, h = size
    if kind == "rectangle":
        return [[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]]
    if kind == "triangle":
        return [[0.0, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]]
    if kind == "polygon":
        r = h / 2
        return [
            [round(r * math.cos(math.radians(a)), 3), round(-r * math.sin(math.radians(a)), 3)]
            for a in range(90, 450, 60)
        ]
    n = 48
    return [
        [round(w / 2 * math.cos(math.tau * j / n), 3), round(h / 2 * math.sin(math.tau * j / n), 3)]
        for j in range(n)
    ]


def size_of(kind: str, s: float, s2: float = 0.0) -> tuple[float, float]:
    """(w, h) from the type's measured size parameter(s)."""
    if kind == "rectangle":
        return s, s2
    if kind == "triangle":
        return s, s * math.sqrt(3) / 2
    if kind == "polygon":
        return s, s * 2 / math.sqrt(3)
    return s, s


def bounding_radius(kind: str, size: tuple[float, float]) -> float:
    """Largest distance from the bbox centre to the outline."""
    return max(math.hypot(x, y) for x, y in outline(kind, size))


def shape_geom(kind: str, size: tuple[float, float]) -> Geom:
    """Filled geometry of one shape."""
    if kind == "circle":
        return Geom("circle", {"r": size[0] / 2})
    return Geom("poly", {"points": outline(kind, size)})


def contour_geom(kind: str, size: tuple[float, float]) -> Geom:
    """The answer contour: a ``CONTOUR_W`` stroke centred ``CONTOUR_INSET`` inside the edge."""
    if kind == "circle":
        # PIL strokes a ring inward from its radius.
        return Geom("ring", {"r": size[0] / 2 + 0.5, "width": CONTOUR_W})
    pts = outline(kind, size)
    inr = min(size) / 2 if kind != "triangle" else size[1] / 3
    k = max(0.0, 1 - CONTOUR_INSET / max(inr, 1.0))
    # Inset about the incentre (the centroid for these regular shapes).
    cy = size[1] / 6 if kind == "triangle" else 0.0
    return Geom(
        "outline",
        {"points": [[x * k, cy + (y - cy) * k] for x, y in pts], "width": CONTOUR_W},
    )


def sizes(clip: SourceClip) -> tuple[list[tuple[float, float]], int]:
    """Deterministic per-shape sizes in the measured ranges, capped so neighbours never touch.

    Returns the sizes and how many were shrunk by the cap.
    """
    shapes = clip.parameters["shapes"]
    centres = np.array([s["center"] for s in shapes], float)
    out, capped = [], 0
    for i, s in enumerate(shapes):
        rng = random.Random(f"{FAMILY}:{clip.clip_id}:{i}")
        lo, hi = SIZE_RANGE[s["type"]]
        size = size_of(s["type"], rng.uniform(lo, hi), rng.uniform(lo, hi))
        d = np.linalg.norm(centres - centres[i], axis=1)
        d[i] = np.inf
        cap = (float(d.min()) / 2 - GAP_PX) if len(shapes) > 1 else np.inf
        k = min(1.0, cap / bounding_radius(s["type"], size))
        capped += k < 1.0
        out.append((round(size[0] * k, 2), round(size[1] * k, 2)))
    return out, capped


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-138 record."""
    p = clip.parameters
    shapes = p["shapes"]
    ans = int(p["unique_shape_index"])
    sz, capped = sizes(clip)
    ents = []
    for i, s in enumerate(shapes):
        x, y = s["center"]
        col = tuple(int(v) for v in s["color"])
        ents.append(
            Entity(
                f"shape_{i}",
                s["type"],
                "task",
                shape_geom(s["type"], sz[i]),
                col,
                constant_track(FRAMES, x=x, y=y, color=list(displayed(col, NOMINAL_ALPHA))),
                attrs={"shape": s["type"], "size": list(sz[i]), "alpha": NOMINAL_ALPHA},
            )
        )
    target = ents[ans]
    x, y = shapes[ans]["center"]
    base = tuple(target.track[0]["color"])
    ents.append(
        Entity(
            "contour",
            "answer_contour",
            "task",
            contour_geom(shapes[ans]["type"], sz[ans]),
            INK,
            [
                state(
                    x,
                    y,
                    visible=f >= REVEAL,
                    ink=contour_alpha(f),
                    color=_lerp(base, INK, contour_alpha(f)),
                )
                for f in range(FRAMES)
            ],
            answer_dependent=True,
            attrs={"target": target.id},
        )
    )
    flags = []
    unique = [c for c in {tuple(s["color"]) for s in shapes}
              if sum(tuple(t["color"]) == c for t in shapes) == 1]  # fmt: skip
    if unique != [tuple(shapes[ans]["color"])]:
        flags.append("unique_colour_mismatch")
    if capped:
        flags.append("size_capped_by_neighbour")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"unique_shape_index": ans, "unique_color": list(shapes[ans]["color"])},
        background=BACKGROUND,
        scene={"size_source": "seeded", "alpha_source": "nominal"},
        events=[
            {"frame": REVEAL - 1, "type": "before_reveal"},
            {"frame": REVEAL, "type": "reveal"},
        ],
        flags=flags,
    )


def _lerp(a: tuple, b: tuple, u: float) -> list[int]:
    return [int(round(x + (y - x) * u)) for x, y in zip(a, b)]


def calibrate(rec: TaskRecord, first_frame: np.ndarray) -> TaskRecord:
    """G1 only: each shape's true size and display alpha from the source first frame.

    The size is the bounding box of the source component under the shape's record centre;
    the alpha is fitted against the record colour and clamped to the measured range, so a
    record with a wrong colour still renders wrong. Positions are never touched.
    """
    im = first_frame.astype(np.float32)
    bg = np.asarray(BACKGROUND, np.float32)
    fg = (np.abs(im - bg).sum(-1) > 40).astype(np.uint8)
    _, lab, stats, _ = cv2.connectedComponentsWithStats(fg, connectivity=8)
    contour = next((e for e in rec.entities if e.kind == "answer_contour"), None)
    for e in rec.entities:
        if e.role != "task" or e.kind == "answer_contour":
            continue
        s0 = e.track[0]
        xi, yi = int(round(s0["x"])), int(round(s0["y"]))
        if not (0 <= xi < im.shape[1] and 0 <= yi < im.shape[0]) or lab[yi, xi] == 0:
            continue
        k = lab[yi, xi]
        _, _, w, h, _ = stats[k]
        size = (float(w), float(h))
        e.geom = shape_geom(e.kind, size)
        pc = np.asarray(e.color, np.float32)
        px = np.median(im[lab == k], axis=0)
        den = float(((pc - bg) ** 2).sum()) or 1.0
        a = float(((px - bg) * (pc - bg)).sum()) / den
        a = min(max(a, ALPHA_RANGE[0]), ALPHA_RANGE[1])
        col = list(displayed(tuple(int(v) for v in pc), a))
        for st in e.track:
            st["color"] = col
        if contour is not None and contour.attrs.get("target") == e.id:
            contour.geom = contour_geom(e.kind, size)
            # Re-tint with each state's own opacity (``ink``), never recomputed from the
            # frame number, so a mistimed record stays mistimed.
            for st in contour.track:
                st["color"] = _lerp(tuple(col), INK, st["ink"])
    rec.scene["size_source"] = rec.scene["alpha_source"] = "calibrated"
    return rec
