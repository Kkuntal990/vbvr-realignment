#!/usr/bin/env python3
"""Family recovery plugins for ``extract_state.py`` (interface doc section 2, "Plugins").

The generic recovery splits a clip by colour and connectivity. That fails on a family whose
objects are outlined, overlap each other and change colour while they move: O-24's dominoes are
blue slabs with a 2 px black outline and a white number that turn red and tip over onto their
neighbour, and the generic state of O-24/00001 held 156 tracks -- the outline, fill, number and
H.264 chroma-bleed colours of every domino as separate fragments, bound by colour to the "TOO
FAR" bracket and the caption and rendered as flat red decals and black strokes.

A plugin fits the family's objects with a parametric model, erases their pixels from the frames
the generic recovery then sees (so the annotations around them are recovered as before), and
hands back ready tracks whose masks are the model's visible pixels in paint order.

``plugin_for(family)`` returns the plugin callable or None. A plugin takes the decoded RGB frames
and returns a :class:`PluginResult`.
"""

from __future__ import annotations

import logging
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# ============================================================================ O-24 dominoes
# Measured on the five O-24 bench clips (800 x 400, 99-134 frames): fill (39,127,182) standing,
# (229,74,56) once tipped; outline (31,33,29) 2 px; background (242,244,241). A domino turns red
# on the frame it starts to tip and rotates clockwise about its bottom-LEFT outer corner (the
# bottom-right corner sinks below the ground line: domino 1 of 00001 keeps that corner at
# (72, 320) through frames 15-20 while its minimum-area rectangle turns 0 -> 76 degrees).
DOMINO_BLUE = (39.0, 127.0, 182.0)
DOMINO_RED = (229.0, 74.0, 56.0)
DOMINO_BODY_TOL = 70.0  # RGB distance of a fill pixel to its fill colour
DOMINO_BG_TOL = 45.0  # RGB distance of a ground pixel to the clip background
DOMINO_DARK_LUMA = 70.0  # an outline pixel's Rec.601 luma (outline 13-40; the brown ground 98)
# Annotations the generator draws OVER the dominoes, kept when a domino is erased: the green
# stop ellipse, the orange measure bar and its yellow antialiased edge.
DOMINO_OVERLAYS = (
    (45.0, 201.0, 111.0),
    (250.0, 164.0, 2.0),
    (251.0, 191.0, 5.0),
    (255.0, 235.0, 73.0),
)
DOMINO_OVERLAY_TOL = 50.0
DOMINO_MIN_FILL_PX = 200
DOMINO_MIN_ASPECT = 2.5
DOMINO_MAX_OUTLINE_PX = 4
DOMINO_MAX_STEP_DEG = 40.0  # fastest observed fall: ~16 degrees per frame
DOMINO_MAX_ANGLE_DEG = 100.0
DOMINO_ERASE_GROW_PX = 2  # the outline's antialiased fringe outside the outer rectangle
DOMINO_CHANGE_TOL = 40  # a pixel changed between frames by more than this (max channel)
DOMINO_CHANGE_MAX_PX = 6  # at most this many changed pixels keep the previous pose
ARTEFACT_INSIDE_FRAC = 0.75


@dataclass
class PluginTrack:
    """One object track produced by a plugin (ids are assigned by the caller).

    Attributes:
        rgb: Track colour.
        shape_class: State shape class.
        frames: State frame entries without ``polygon``/``bbox``/``area`` (filled from masks).
        masks: Frame index -> ``(x0, y0, crop)``, the visible mask cropped at ``(x0, y0)``.
        extra: Recorded as the track's ``plugin`` object (``domino``, ``phase``...).
        size_px: The object's own ``[w, h]`` (state ``size_px``): the compiler sizes a tipping
            slab from it, not from its turning axis-aligned box.
    """

    rgb: tuple[int, int, int]
    shape_class: str
    frames: list[dict[str, Any]]
    masks: dict[int, tuple[int, int, np.ndarray]]
    extra: dict[str, Any] = field(default_factory=dict)
    size_px: tuple[float, float] | None = None


@dataclass
class PluginResult:
    """What a plugin hands back to ``extract_state.extract``.

    Attributes:
        name: Plugin name (recorded in the state).
        clean_frames: RGB frames with the plugin's objects erased.
        tracks: Object tracks in paint order (painted before every generic track).
        ink: Per frame, the pixels the objects' own ink held in the clip (the round trip labels
            them with the owning track's colour).
        events: ``(frame, kind, [track positions])`` in plugin track positions.
        diagnostics: JSON-ready fit statistics.
    """

    name: str
    clean_frames: list[np.ndarray]
    tracks: list[PluginTrack]
    ink: list[np.ndarray]
    events: list[tuple[int, str, list[int]]]
    diagnostics: dict[str, Any]
    erased: list[np.ndarray] = field(default_factory=list)
    never_free: np.ndarray | None = None

    def static_artefact(self, x0: int, y0: int, sub: np.ndarray) -> bool:
        """A generic static layer lying (>= 75 %) where no frame shows the ground: the plate
        there is a copy of the nearest visible pixel on its row, and the labeller can snap
        such a strip to an unrelated colour (a 24 px red line under O-24/00001's domino 1)."""
        if self.never_free is None or not sub.any():
            return False
        region = self.never_free[y0 : y0 + sub.shape[0], x0 : x0 + sub.shape[1]]
        return float(region[sub].mean()) >= ARTEFACT_INSIDE_FRAC

    def track_artefact(self, comps: dict[int, tuple[int, int, np.ndarray]]) -> bool:
        """A generic track whose every component lies (>= 75 %) inside that frame's erasure."""
        if not self.erased or not comps:
            return False
        for f, (x0, y0, sub) in comps.items():
            if f >= len(self.erased) or not sub.any():
                return False
            region = self.erased[f][y0 : y0 + sub.shape[0], x0 : x0 + sub.shape[1]]
            if float(region[sub].mean()) < ARTEFACT_INSIDE_FRAC:
                return False
        return True


@dataclass
class Domino:
    """A domino's outer rectangle (edge coordinates) at rest and its outline width."""

    x0: float
    y0: float
    x1: float
    y1: float
    outline: int

    @property
    def pivot(self) -> tuple[float, float]:
        """Bottom-left outer corner (edge coordinates)."""
        return self.x0, self.y1

    def corners(self, theta_deg: float, inset: float = 0.0) -> np.ndarray:
        """Outer (or inset) rectangle corners after a clockwise screen rotation, edge coords."""
        w, h = self.x1 - self.x0, self.y1 - self.y0
        rel = np.array(
            [[inset, -inset], [w - inset, -inset], [w - inset, -h + inset], [inset, -h + inset]],
            dtype=np.float64,
        )
        t = math.radians(theta_deg)
        c, s = math.cos(t), math.sin(t)
        x = rel[:, 0] * c - rel[:, 1] * s
        y = rel[:, 0] * s + rel[:, 1] * c
        px, py = self.pivot
        return np.stack([x + px, y + py], axis=1)

    def centre(self, theta_deg: float) -> tuple[float, float]:
        """Centroid of the full rectangle (continuous coordinates)."""
        pts = self.corners(theta_deg)
        return float(pts[:, 0].mean()), float(pts[:, 1].mean())


def fill_quad(shape: tuple[int, int], pts_edge: np.ndarray) -> np.ndarray:
    """Pixels whose centres lie inside a quadrilateral given in edge coordinates."""
    mask = np.zeros(shape, np.uint8)
    pts = np.round((pts_edge - 0.5) * 16.0).astype(np.int32)
    cv2.fillPoly(mask, [pts], 1, lineType=cv2.LINE_8, shift=4)
    return mask.astype(bool)


def _rgb_dist(frame: np.ndarray, rgb: Sequence[float]) -> np.ndarray:
    return np.sqrt(((frame.astype(np.float32) - np.asarray(rgb, np.float32)) ** 2).sum(axis=2))


@dataclass
class _Classes:
    dark: np.ndarray
    body: np.ndarray
    red: np.ndarray
    blue: np.ndarray
    bg: np.ndarray
    overlay: np.ndarray


def _classify(frame: np.ndarray, background: Sequence[float]) -> _Classes:
    f = frame.astype(np.float32)
    luma = 0.299 * f[..., 0] + 0.587 * f[..., 1] + 0.114 * f[..., 2]
    overlay = np.zeros(frame.shape[:2], bool)
    for rgb in DOMINO_OVERLAYS:
        overlay |= _rgb_dist(frame, rgb) < DOMINO_OVERLAY_TOL
    red = _rgb_dist(frame, DOMINO_RED) < DOMINO_BODY_TOL
    blue = _rgb_dist(frame, DOMINO_BLUE) < DOMINO_BODY_TOL
    return _Classes(
        dark=(luma < DOMINO_DARK_LUMA) & ~blue,
        body=(red | blue) & ~overlay,
        red=red & ~overlay,
        blue=blue & ~overlay,
        bg=_rgb_dist(frame, background) < DOMINO_BG_TOL,
        overlay=overlay,
    )


def _outline_edge(dark: np.ndarray, start: int, step: int, limit: int) -> int | None:
    """Edge coordinate just past the dark run met when walking from ``start`` by ``step``.

    Up to two non-dark pixels (the fill's antialiased edge) may precede the run.
    """
    pos, skipped = start, 0
    while 0 <= pos < limit and not dark[pos] and skipped < 2:
        pos += step
        skipped += 1
    run = 0
    while 0 <= pos < limit and dark[pos] and run < DOMINO_MAX_OUTLINE_PX:
        pos += step
        run += 1
    if run == 0:
        return None
    return pos + 1 if step < 0 else pos


def find_dominoes(frame: np.ndarray, background: Sequence[float]) -> list[Domino]:
    """Standing dominoes of the first frame, left to right.

    A domino is a tall blue fill component; its left, right and top sides are where the dark
    outline run ends when walking out of the fill (median over five rows or columns), so the
    chroma-bled first fill column that the colour test misses does not shift the rectangle; the
    bottom is the fill's bottom plus the top outline's width (never below a shorter dark run).
    """
    cls = _classify(frame, background)
    count, _lab, stats, _cent = cv2.connectedComponentsWithStats(cls.blue.astype(np.uint8), 8)
    out: list[Domino] = []
    h_img, w_img = cls.dark.shape
    for i in range(1, count):
        x, y, w, h, area = (int(v) for v in stats[i])
        if area < DOMINO_MIN_FILL_PX or h < DOMINO_MIN_ASPECT * w:
            continue
        rows = [y + int(round(h * q)) for q in (0.2, 0.35, 0.5, 0.65, 0.8)]
        cols = [x + int(round((w - 1) * q)) for q in (0.2, 0.35, 0.5, 0.65, 0.8)]
        lefts = [_outline_edge(cls.dark[r], x - 1, -1, w_img) for r in rows]
        rights = [_outline_edge(cls.dark[r], x + w, 1, w_img) for r in rows]
        tops = [_outline_edge(cls.dark[:, c], y - 1, -1, h_img) for c in cols]
        bottoms = [_outline_edge(cls.dark[:, c], y + h, 1, h_img) for c in cols]

        def med(values: list[int | None], fallback: float) -> float:
            got = [v for v in values if v is not None]
            return float(np.median(got)) if got else fallback

        x0, x1 = med(lefts, float(x)), med(rights, float(x + w))
        y0 = med(tops, float(y))
        outline = int(round(min(max(y - y0, 1.0), DOMINO_MAX_OUTLINE_PX)))
        # The bottom outline lies on the ground line, whose codec-darkened first row reads as
        # outline: take the bottom from the fill and the top outline's width instead.
        y1 = float(min(y + h + outline, h_img))
        if med(bottoms, y1) < y1:
            y1 = med(bottoms, y1)
        out.append(Domino(x0=x0, y0=y0, x1=x1, y1=y1, outline=outline))
    out.sort(key=lambda d: d.x0)
    return out


class DominoFitter:
    """Per-frame clockwise tip angle of every domino, fitted in reverse paint order."""

    def __init__(self, dominoes: list[Domino], shape: tuple[int, int]) -> None:
        self.dominoes = dominoes
        self.shape = shape
        reach = [math.hypot(d.x1 - d.x0, d.y1 - d.y0) + DOMINO_ERASE_GROW_PX + 2 for d in dominoes]
        h, w = shape
        self.windows = [
            (
                max(int(d.x0 - r), 0),
                max(int(d.y0 - 2), 0),
                min(int(d.x0 + r) + 1, w),
                min(int(d.y1 + r) + 1, h),
            )
            for d, r in zip(dominoes, reach)
        ]

    def masks(self, j: int, theta: float) -> tuple[np.ndarray, np.ndarray]:
        """Outer and fill masks of domino ``j`` at ``theta``, cropped to its window."""
        d = self.dominoes[j]
        x0, y0, x1, y1 = self.windows[j]
        shift = np.array([x0, y0], np.float64)
        outer = fill_quad((y1 - y0, x1 - x0), d.corners(theta) - shift)
        inner = fill_quad((y1 - y0, x1 - x0), d.corners(theta, d.outline) - shift)
        return outer, inner

    def score(self, j: int, theta: float, cls: _Classes, cover: np.ndarray) -> float:
        """Agreement of the model with the clip on the pixels no later domino covers."""
        x0, y0, x1, y1 = self.windows[j]
        outer, inner = self.masks(j, theta)
        free = ~cover[y0:y1, x0:x1]
        band = outer & ~inner & free
        fill = inner & free
        ov = cls.overlay[y0:y1, x0:x1]
        dark = cls.dark[y0:y1, x0:x1]
        body = cls.body[y0:y1, x0:x1]
        bg = cls.bg[y0:y1, x0:x1]
        band_good = int((band & dark).sum())
        band_bad = int((band & ~dark & ~ov).sum())
        fill_good = int((fill & body).sum())
        fill_bad = int((fill & (bg | dark)).sum())
        return float(band_good - band_bad + fill_good - fill_bad)

    def fit_frame(
        self, frame: np.ndarray, cls: _Classes, prev: list[float] | None, changed: np.ndarray | None
    ) -> tuple[list[float], list[float]]:
        """Angles for one frame (and each domino's normalised score)."""
        n = len(self.dominoes)
        angles = [0.0] * n
        quality = [0.0] * n
        cover = np.zeros(self.shape, bool)
        for j in range(n - 1, -1, -1):
            x0, y0, x1, y1 = self.windows[j]
            start = 0.0 if prev is None else prev[j]
            keep = (
                prev is not None
                and changed is not None
                and int(changed[y0:y1, x0:x1].sum()) <= DOMINO_CHANGE_MAX_PX
            )
            if keep:
                best = start
            else:
                lo = max(0.0, start - 1.0)
                hi = min(DOMINO_MAX_ANGLE_DEG, start + DOMINO_MAX_STEP_DEG)
                coarse = np.arange(lo, hi + 1e-6, 1.0)
                scores = [self.score(j, float(t), cls, cover) for t in coarse]
                best = float(coarse[int(np.argmax(scores))])
                fine = np.arange(max(lo, best - 1.0), min(hi, best + 1.0) + 1e-6, 0.25)
                fscores = [self.score(j, float(t), cls, cover) for t in fine]
                best = float(fine[int(np.argmax(fscores))])
            angles[j] = best
            outer, inner = self.masks(j, best)
            free = ~cover[y0:y1, x0:x1]
            denom = max(int((outer & free).sum()), 1)
            quality[j] = self.score(j, best, cls, cover) / denom
            cover[y0:y1, x0:x1] |= outer
        return angles, quality


def domino_chain(frames: Sequence[np.ndarray]) -> PluginResult:
    """O-24: fit every domino, erase them, and return one track per domino colour phase.

    Each domino becomes a stationary blue track until the frame it turns red and a rigid red
    track from then on (the engine has no per-frame colour; the two phases are never present
    together and a ``recolour`` event links them). Masks are the model's visible pixels: the
    outer rectangle (outline and number included) minus every later domino's rectangle, so
    masks of different dominoes never overlap -- the generic state's convention.
    """
    if not frames:
        raise ValueError("no frames")
    first = frames[0]
    h, w = first.shape[:2]
    border = np.concatenate(
        [first[:2].reshape(-1, 3), first[-2:].reshape(-1, 3), first[:, :2].reshape(-1, 3)]
    )
    background = tuple(float(v) for v in np.median(border, axis=0))
    dominoes = find_dominoes(first, background)
    if not dominoes:
        raise RuntimeError("domino_chain: no standing domino in the first frame")
    fitter = DominoFitter(dominoes, (h, w))
    n = len(frames)
    angles: list[list[float]] = []
    quality: list[list[float]] = []
    classes: list[_Classes] = []
    prev: list[float] | None = None
    prev_frame: np.ndarray | None = None
    for frame in frames:
        cls = _classify(frame, background)
        changed = None
        if prev_frame is not None:
            diff = np.abs(frame.astype(np.int16) - prev_frame.astype(np.int16)).max(axis=2)
            changed = diff > DOMINO_CHANGE_TOL
        a, q = fitter.fit_frame(frame, cls, prev, changed)
        angles.append(a)
        quality.append(q)
        classes.append(cls)
        prev, prev_frame = a, frame

    # Visible model masks in reverse paint order (window crops), and the colour phase: the
    # first frame the visible fill is mostly red (or the domino has started to tip), monotone.
    nd = len(dominoes)
    red_from: list[int | None] = [None] * nd
    visible: list[list[np.ndarray]] = []
    for f in range(n):
        cover = np.zeros((h, w), bool)
        row: list[np.ndarray] = [np.zeros((0, 0), bool)] * nd
        for j in range(nd - 1, -1, -1):
            x0, y0, x1, y1 = fitter.windows[j]
            outer, inner = fitter.masks(j, angles[f][j])
            vis = outer & ~cover[y0:y1, x0:x1]
            row[j] = vis
            cover[y0:y1, x0:x1] |= outer
            if red_from[j] is None:
                fill = inner & vis
                reds = int((fill & classes[f].red[y0:y1, x0:x1]).sum())
                blues = int((fill & classes[f].blue[y0:y1, x0:x1]).sum())
                if reds > blues or angles[f][j] > 1.0:
                    red_from[j] = f
        visible.append(row)

    tracks: list[PluginTrack] = []
    events: list[tuple[int, str, list[int]]] = []
    for j, d in enumerate(dominoes):
        start = red_from[j]
        x0, y0, _x1, _y1 = fitter.windows[j]
        phases = [("blue", DOMINO_BLUE, 0, n if start is None else start)]
        if start is not None:
            phases.append(("red", DOMINO_RED, start, n))
        positions = []
        for phase, rgb, a, b in phases:
            if b <= a:
                continue
            entries = []
            masks: dict[int, tuple[int, int, np.ndarray]] = {}
            for f in range(a, b):
                if not visible[f][j].any():
                    continue
                cx, cy = d.centre(angles[f][j])
                angle = round(-angles[f][j], 2)  # state angles are counter-clockwise
                entries.append({"f": f, "cx": round(cx, 2), "cy": round(cy, 2), "angle": angle})
                masks[f] = (x0, y0, visible[f][j])
            if not entries:
                continue
            positions.append(len(tracks))
            tracks.append(
                PluginTrack(
                    rgb=(int(rgb[0]), int(rgb[1]), int(rgb[2])),
                    shape_class="rect",
                    frames=entries,
                    masks=masks,
                    size_px=(d.x1 - d.x0, d.y1 - d.y0),
                    extra={
                        "plugin": "domino_chain",
                        "domino": j + 1,
                        "phase": phase,
                        "rect_edge": [d.x0, d.y0, d.x1, d.y1],
                        "pivot_edge": list(d.pivot),
                        "outline_px": d.outline,
                    },
                )
            )
        if len(positions) == 2 and start is not None:
            events.append((int(start), "recolour", positions))

    kernel = np.ones((2 * DOMINO_ERASE_GROW_PX + 1, 2 * DOMINO_ERASE_GROW_PX + 1), np.uint8)
    owned_all: list[np.ndarray] = []
    for f in range(n):
        owned = np.zeros((h, w), bool)
        for j in range(nd):
            x0, y0, x1, y1 = fitter.windows[j]
            owned[y0:y1, x0:x1] |= visible[f][j]
        owned_all.append(owned)
    grown_all = [cv2.dilate(o.astype(np.uint8), kernel).astype(bool) for o in owned_all]
    plate = _plate(frames, grown_all, background)
    clean: list[np.ndarray] = []
    ink: list[np.ndarray] = []
    never_free = np.ones((h, w), bool)
    for f, frame in enumerate(frames):
        cls = classes[f]
        inkish = ~cls.overlay & ~cls.bg
        erase = grown_all[f] & ~cls.overlay & (owned_all[f] | inkish)
        out = frame.copy()
        out[erase] = plate[erase]
        clean.append(out)
        ink.append(owned_all[f] & inkish)
        never_free &= grown_all[f]
    q = np.array(quality, np.float64)
    diagnostics = {
        "dominoes": nd,
        "outer_rects_edge": [[d.x0, d.y0, d.x1, d.y1] for d in dominoes],
        "red_from": red_from,
        "final_angles_deg": [round(v, 2) for v in angles[-1]],
        "fit_quality_mean": round(float(q.mean()), 4),
        "fit_quality_min": round(float(q.min()), 4),
        "background": [round(v, 1) for v in background],
    }
    return PluginResult(
        name="domino_chain",
        clean_frames=clean,
        tracks=tracks,
        ink=ink,
        events=events,
        diagnostics=diagnostics,
        erased=grown_all,
        never_free=never_free,
    )


def _plate(
    frames: Sequence[np.ndarray], owned: Sequence[np.ndarray], background: Sequence[float]
) -> np.ndarray:
    """What lies under the objects: each pixel's medoid over the (sampled) frames no object
    covers it -- so an annotation shown for a minority of frames (the stop ellipse over a
    fallen domino's old place) leaves no ghost --, else the nearest such pixel on its row (the
    ground line behind a domino that never falls), else the background."""
    h, w = frames[0].shape[:2]
    step = max(1, len(frames) // 24)
    picked = list(zip(frames, owned))[::step]
    stack = np.empty((len(picked), h, w, 3), np.float32)
    for i, (frame, own) in enumerate(picked):
        stack[i] = frame
        stack[i][own] = np.nan
    seen = ~np.all(np.isnan(stack[..., 0]), axis=0)
    plate = np.empty((h, w, 3), np.uint8)
    plate[:] = np.round(np.asarray(background)).astype(np.uint8)
    if seen.any():
        ys, xs = np.nonzero(seen)
        samples = stack[:, ys, xs, :]
        med = np.nanmedian(samples, axis=0)
        # The medoid (the free sample nearest the median), not the median itself: a per-channel
        # median invents colours the clip never showed, and the labeller snapped a median
        # ground-line strip under a fallen domino to the red of the "TOO FAR" bracket.
        dist = np.abs(samples - med[None]).sum(axis=2)
        dist[np.isnan(dist)] = np.inf
        pick = dist.argmin(axis=0)
        plate[ys, xs] = samples[pick, np.arange(len(ys))].astype(np.uint8)
    for y in np.nonzero((~seen).any(axis=1))[0]:
        row_seen = np.nonzero(seen[y])[0]
        if len(row_seen) == 0:
            continue
        missing = np.nonzero(~seen[y])[0]
        idx = np.searchsorted(row_seen, missing)
        left = row_seen[np.clip(idx - 1, 0, len(row_seen) - 1)]
        right = row_seen[np.clip(idx, 0, len(row_seen) - 1)]
        near = np.where(np.abs(missing - left) <= np.abs(right - missing), left, right)
        plate[y, missing] = plate[y, near]
    return plate


PALETTE_REUSE_RGB = 12.0  # a plugin colour this close to a palette colour reuses its id


@dataclass
class MergedPlugin:
    """A plugin result turned into state pieces (see :func:`merge_into_state`)."""

    palette: np.ndarray
    tracks: list[dict[str, Any]]
    masks: list[tuple[str, np.ndarray]]
    events: list[dict[str, Any]]
    record: dict[str, Any]


def merge_into_state(
    result: PluginResult,
    palette: np.ndarray,
    labels: np.ndarray,
    n_frames: int,
    poly_eps: float,
    max_palette: int,
) -> MergedPlugin:
    """State track dicts, packed masks and events for a plugin's tracks (ids ``t0``...).

    The plugin colours join the palette (reusing a colour within ``PALETTE_REUSE_RGB``), and
    ``labels`` -- the labelling of the cleaned frames -- take the owning track's colour on the
    pixels the object's ink held in the clip, so the round trip compares the fitted objects
    with the clip rather than with the erased frames. ``labels`` is modified in place.
    """
    import extract_state as es  # lazy: extract_state imports this module lazily too

    h, w = labels.shape[1:]
    pal = np.asarray(palette, np.float64)
    tracks: list[dict[str, Any]] = []
    masks: list[tuple[str, np.ndarray]] = []
    for pos, tr in enumerate(result.tracks):
        colour = np.asarray(tr.rgb, np.float64)
        dist = np.sqrt(((pal - colour) ** 2).sum(axis=1))
        if dist.min() <= PALETTE_REUSE_RGB or len(pal) >= max_palette:
            pid = int(dist.argmin())
        else:
            pal = np.vstack([pal, colour[None]])
            pid = len(pal) - 1
        tid = f"t{pos}"
        arr = np.zeros((n_frames, h, (w + 7) // 8), np.uint8)
        frames_out = []
        biggest: np.ndarray | None = None
        for entry in tr.frames:
            f = int(entry["f"])
            if f >= n_frames:
                continue
            x0, y0, sub = tr.masks[f]
            ys, xs = np.nonzero(sub)
            if len(xs) == 0:
                continue
            outers, holes = es.contours_of(sub, poly_eps)
            shift = np.array([x0, y0])
            outers = [o + shift for o in outers]
            holes = [o + shift for o in holes]
            item = dict(entry)
            item.update(
                {
                    "area": int(len(xs)),
                    "bbox": [
                        int(xs.min()) + x0, int(ys.min()) + y0,
                        int(xs.max()) + x0, int(ys.max()) + y0,
                    ],
                    "rgb": [int(v) for v in tr.rgb],
                    "polygon": es._round_poly(max(outers, key=len)) if outers else [],
                }
            )  # fmt: skip
            if len(outers) > 1 or holes:
                item["polygons"] = [es._round_poly(o) for o in outers]
                item["holes"] = [es._round_poly(o) for o in holes]
            frames_out.append(item)
            block = np.zeros((sub.shape[0], w), bool)
            block[:, x0 : x0 + sub.shape[1]] = sub[:, : w - x0]
            arr[f, y0 : y0 + sub.shape[0]] = np.packbits(block, axis=-1)
            own_ink = result.ink[f][y0 : y0 + sub.shape[0], x0 : x0 + sub.shape[1]] & sub
            labels[f, y0 : y0 + sub.shape[0], x0 : x0 + sub.shape[1]][own_ink] = pid
            if biggest is None or len(xs) > int(biggest.sum()):
                biggest = sub
        if not frames_out:
            continue
        thickness = es.mask_thickness(biggest) if biggest is not None else None
        track = {
            "id": tid,
            "rgb": [int(v) for v in tr.rgb],
            "palette_id": pid,
            "shape_class": tr.shape_class,
            "rigid": True,
            "size_px": list(tr.size_px) if tr.size_px else None,
            "birth": int(frames_out[0]["f"]),
            "death": int(frames_out[-1]["f"]),
            "thickness_px": None if thickness is None else round(float(thickness), 2),
            "frames": frames_out,
            "mask_key": tid,
            "plugin": dict(tr.extra),
        }
        tracks.append(track)
        masks.append((tid, arr))
    events = [
        {"f": int(f), "kind": kind, "tracks": [f"t{p}" for p in positions]}
        for f, kind, positions in result.events
    ]
    record = {"name": result.name, "tracks": len(tracks), **result.diagnostics}
    return MergedPlugin(palette=pal, tracks=tracks, masks=masks, events=events, record=record)


PLUGINS: dict[str, Callable[[Sequence[np.ndarray]], PluginResult]] = {"O-24": domino_chain}


def plugin_for(family: str) -> Callable[[Sequence[np.ndarray]], PluginResult] | None:
    """The recovery plugin registered for a family, or None."""
    return PLUGINS.get(str(family))
