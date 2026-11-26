"""Flat 2-D rasteriser for task records.

Draws a record in the abstract source's frame (1024 x 1024 canvas). It exists to check the
record against the source video (gate G1) and to give the verifier per-entity reference
masks; it is not meant to look like the source, only to put the same shapes in the same
places.
"""

from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from think_gen.blender_train.record import CANVAS, Entity, TaskRecord


def _rot(points: list[tuple[float, float]], angle_deg: float) -> list[tuple[float, float]]:
    """Rotate local points (y down) by ``angle_deg`` counter-clockwise as seen on screen."""
    a = math.radians(angle_deg)
    c, s = math.cos(a), math.sin(a)
    return [(x * c + y * s, -x * s + y * c) for x, y in points]


def entity_polygons(e: Entity, s: dict[str, Any]) -> list[tuple[str, Any]]:
    """Return drawing primitives for one entity state.

    Each primitive is ``("poly", [(x, y), ...])``, ``("ellipse", (x0, y0, x1, y1))``,
    ``("ring", (cx, cy, r, width))``, ``("line", ((x0, y0), (x1, y1), width))`` or (opt-in,
    G-166) ``("ellipse_ring", (cx, cy, rx, ry, width))``.
    """
    g, p = e.geom.type, e.geom.params
    cx, cy = s["x"], s["y"]
    ang = s.get("angle", 0.0)
    k = s.get("scale", 1.0)
    out: list[tuple[str, Any]] = []
    if g == "circle":
        r = p["r"] * k
        out.append(("ellipse", (cx - r, cy - r, cx + r, cy + r)))
    elif g == "ring":
        out.append(("ring", (cx, cy, p["r"] * k, p["width"])))
    elif g in ("rect", "poly"):
        if g == "rect":
            w, h = p["w"] * k / 2, p["h"] * k / 2
            local = [(-w, -h), (w, -h), (w, h), (-w, h)]
        else:
            # A state may carry its own local outline (``points``, relative to x/y), for
            # shapes whose outline changes per frame (O-55: projected blocks of an orbit).
            local = [(x * k, y * k) for x, y in s.get("points", p["points"])]
        pts = [(cx + x, cy + y) for x, y in _rot(local, ang)]
        out.append(("poly", pts))
    elif g == "outline":
        # A closed contour of ``points`` (local, like ``poly``) stroked ``width`` px wide
        # (G-138: the black contour traced around the answer shape).
        # Opt-in ``loops`` (O-10): several closed contours with one stroke width (compound
        # symbols outline each overlapping primitive). Default: the single ``points`` loop.
        # Opt-in per-state ``loops`` (O-14): a shape that resizes while its stroke keeps a
        # fixed pixel width needs its inset contours per frame (scaling them would scale the
        # inset too). Default: the geometry's loops.
        for loop in s.get("loops") or p.get("loops") or [p["points"]]:
            local = [(x * k, y * k) for x, y in loop]
            pts = [(cx + x, cy + y) for x, y in _rot(local, ang)]
            for i, a0 in enumerate(pts):
                out.append(("line", (a0, pts[(i + 1) % len(pts)], p["width"])))
    elif g == "segment":
        a = math.radians(ang)
        x1 = cx + p["length"] * k * math.cos(a)
        y1 = cy - p["length"] * k * math.sin(a)
        out.append(("line", ((cx, cy), (x1, y1), p["width"])))
    elif g == "ellipse":
        # Opt-in (G-166): an axis-aligned ellipse outline drawn exactly like PIL's
        # ``ellipse(bbox, outline, width)``: outer semi-axes ``rx``/``ry`` (a state may carry
        # its own, for an ellipse that grows), stroke ``width`` drawn inward, so an ellipse
        # flatter than its stroke reads filled. A stroked polygon loop (``outline``) cannot
        # reproduce the source's flat early ellipses or the inward band of elongated ones.
        rx, ry = s.get("rx", p["rx"]) * k, s.get("ry", p["ry"]) * k
        out.append(("ellipse_ring", (cx, cy, rx, ry, p["width"])))
    elif g == "cross":
        h = p["size"] / 2
        out.append(("line", ((cx - h, cy - h), (cx + h, cy + h), p["width"])))
        out.append(("line", ((cx - h, cy + h), (cx + h, cy - h), p["width"])))
    elif g == "ticks":
        for i in range(p["count"]):
            a = math.radians(90 - i * 360 / p["count"])
            r0, r1 = p["r_inner"], p["r_outer"]
            out.append(
                (
                    "line",
                    (
                        (cx + r0 * math.cos(a), cy - r0 * math.sin(a)),
                        (cx + r1 * math.cos(a), cy - r1 * math.sin(a)),
                        p["width"],
                    ),
                )
            )
    elif g == "text":
        # Printed text (G-29 chart labels): ``text``, ``size`` (DejaVu Sans px) and a PIL
        # ``anchor`` (default "la") at the state's x/y.
        # Opt-in ``font`` (O-33, O-34): a DejaVu file name such as "DejaVuSans-Bold.ttf" for
        # generators that print in another face. Default: DejaVu Sans.
        out.append(
            (
                "text",
                (cx, cy, str(p["text"]), float(p["size"]), p.get("anchor", "la"), p.get("font")),
            )
        )
    elif g == "grid":
        cell, (ox, oy) = p["cell"], p["origin"]
        for r in range(p["rows"] + 1):
            out.append(("line", ((ox, oy + r * cell), (ox + p["cols"] * cell, oy + r * cell), 2)))
        for c in range(p["cols"] + 1):
            out.append(("line", ((ox + c * cell, oy), (ox + c * cell, oy + p["rows"] * cell), 2)))
    else:
        raise ValueError(f"unknown geom {g}")
    return out


TEXT_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


@lru_cache(maxsize=32)
def text_font(size: float, font: str | None = None) -> ImageFont.FreeTypeFont:
    """DejaVu Sans at ``size`` px: the font the VBVR chart generators print with (G-29).

    ``font`` (opt-in) names another file in the DejaVu directory (O-33/O-34 print bold).
    """
    path = TEXT_FONT if font is None else str(Path(TEXT_FONT).parent / font)
    return ImageFont.truetype(path, size)


def _draw(draw: ImageDraw.ImageDraw, prims: list[tuple[str, Any]], fill: Any) -> None:
    for kind, a in prims:
        if kind == "poly":
            draw.polygon(a, fill=fill)
        elif kind == "ellipse":
            draw.ellipse(a, fill=fill)
        elif kind == "ring":
            cx, cy, r, w = a
            draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=fill, width=max(1, round(w)))
        elif kind == "line":
            (x0, y0), (x1, y1), w = a
            draw.line((x0, y0, x1, y1), fill=fill, width=max(1, round(w)))
        elif kind == "ellipse_ring":
            cx, cy, rx, ry, w = a
            draw.ellipse(
                (cx - rx, cy - ry, cx + rx, cy + ry), outline=fill, width=max(1, round(w))
            )
        elif kind == "text":
            x, y, body, size, anchor, font = a
            # Label and mask images must not get anti-aliased (blended) ids.
            draw.fontmode = "L" if draw.mode == "RGB" else "1"
            draw.text((x, y), body, fill=fill, font=text_font(size, font), anchor=anchor)


def visible(e: Entity, frame: int) -> bool:
    """Whether an entity is drawn on ``frame``."""
    return bool(e.state(frame).get("visible", True))


def _crossfade(rec: TaskRecord, frame: int, layered: list[Entity]) -> Image.Image:
    """Opt-in (O-45): the source cross-dissolves two whole pictures.

    Entities with ``attrs["xfade"] = "before"`` belong only to the first picture, ``"after"``
    only to the second; all others to both. Each picture is drawn opaque in draw order and
    the two are blended with the weight ``xfade_t`` that the layered entities' states carry
    (0 = before, 1 = after). Over-compositing per entity cannot express a dissolve where the
    pictures overlap (a "?" glyph over the answer circle).
    """
    t = float(layered[0].state(frame).get("xfade_t", 0.0))
    pics = []
    for skip in ("after", "before"):
        im = Image.new("RGB", (CANVAS, CANVAS), rec.background)
        d = ImageDraw.Draw(im)
        for e in rec.entities:
            if e.attrs.get("xfade") == skip or not visible(e, frame):
                continue
            s = e.state(frame)
            _draw(d, entity_polygons(e, s), tuple(s.get("color", e.color or (0, 0, 0))))
        pics.append(im)
    return Image.blend(pics[0], pics[1], max(0.0, min(1.0, t)))


def render(rec: TaskRecord, frame: int, size: int = CANVAS) -> Image.Image:
    """Draw the record at ``frame`` in entity colours, later entities on top."""
    layered = [e for e in rec.entities if e.attrs.get("xfade")]
    if layered:
        im = _crossfade(rec, frame, layered)
        return im if size == CANVAS else im.resize((size, size), Image.BILINEAR)
    im = Image.new("RGB", (CANVAS, CANVAS), rec.background)
    d = ImageDraw.Draw(im)
    for e in rec.entities:
        if not visible(e, frame):
            continue
        s = e.state(frame)
        color = tuple(s.get("color", e.color or (0, 0, 0)))
        alpha = s.get("alpha")
        if alpha is None or alpha >= 1.0:
            _draw(d, entity_polygons(e, s), color)
            continue
        # Opt-in (G-43): a state with ``alpha`` < 1 is composited over what is already drawn,
        # as the source fades a mark in over walls and floors of different colours.
        cover = Image.new("L", (CANVAS, CANVAS), 0)
        _draw(ImageDraw.Draw(cover), entity_polygons(e, s), 255)
        a = max(0.0, float(alpha))
        im.paste(color, (0, 0, CANVAS, CANVAS), cover.point(lambda v: round(v * a)))
        d = ImageDraw.Draw(im)
    return im if size == CANVAS else im.resize((size, size), Image.BILINEAR)


def entity_mask(rec: TaskRecord, entity: Entity, frame: int) -> np.ndarray:
    """Boolean mask of one entity at ``frame`` (ignores occlusion by other entities)."""
    im = Image.new("L", (CANVAS, CANVAS), 0)
    if visible(entity, frame):
        _draw(ImageDraw.Draw(im), entity_polygons(entity, entity.state(frame)), 255)
    return np.asarray(im) > 0


def visible_masks(rec: TaskRecord, frame: int) -> dict[str, np.ndarray]:
    """Per-entity masks after occlusion: later entities hide earlier ones."""
    label = Image.new("I", (CANVAS, CANVAS), 0)
    d = ImageDraw.Draw(label)
    for i, e in enumerate(rec.entities, 1):
        if visible(e, frame):
            _draw(d, entity_polygons(e, e.state(frame)), i)
    lab = np.asarray(label)
    return {e.id: lab == i for i, e in enumerate(rec.entities, 1)}
