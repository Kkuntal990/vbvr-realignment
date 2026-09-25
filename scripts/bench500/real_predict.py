#!/usr/bin/env python3
"""Compile-time predictors for the real-v2 staging layer (SPEC section 4.2, stdlib only).

Every refusal the v2 compiler writes (``blocked_contrast``, ``blocked_dynamics``,
``blocked_scale``, ``blocked_heading``, ``blocked_occlusion``, ``blocked_carrier``,
``blocked_footprint``) is decided by one of the instruments in this module, from the recovered
state, the object descriptor and the environment registry -- no render, no GPU, no taste. Each
instrument returns the numbers it measured so the plan can record them next to the verdict
(SPEC section 5: "the compile report, every refusal with its predicted numbers").

The colour arithmetic is CIE L*a*b* / CIEDE2000 in pure Python because the compiler is a stdlib
CPU stage (interface doc section 4); ``tests/test_real_compile.py`` checks it against the
numpy implementation the gates use (``gate_render.delta_e00``), so the compiler predicts in the
same units the gate measures.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field
from typing import Any

import presentation as pr

# --- contrast (SPEC 4.2 blocked_contrast, 4.3 answer-mark rule) ---------------------------------
# A correct build must land far from the gate's own bars (visibility: dL* 8 / dE00 25 on 50 % of
# cells): the compiler demands 2.5x / 1.6x those bars so shading (+-10 L*) and 4:2:0 chroma cannot
# eat the margin (gate-adaptation section 6, certainty budget).
CONTRAST_MIN_DELTA_L = 20.0
CONTRAST_MIN_DE00 = 40.0
# The engine raises the view exposure by log2(0.30 / mean display luma) when a probe of frame 0
# reads below 0.16, at most 2.5 stops (interface doc section 5, ``realism.auto_exposure``; pilot
# G-45 d1 rendered at 0.023). The predictor applies the same gain before comparing colours, so a
# dark surface is judged as the video will show it, not as its albedo.
EXPOSURE_TRIGGER_LUMA = 0.16
EXPOSURE_TARGET_LUMA = 0.30
EXPOSURE_MAX_STOPS = 2.5

# --- footprint (SPEC 4.2 blocked_footprint) ------------------------------------------------------
FOOTPRINT_MIN_IOU_ANSWER = 0.80
FOOTPRINT_MIN_IOU_OTHER = 0.60
GROUND_MAX_CHROMA_UNDER_HUE_BODY = 10.0
GROUND_MIN_ROUGHNESS_UNDER_HUE_BODY = 0.35

# --- dynamics (SPEC 4.2 blocked_dynamics) --------------------------------------------------------
# "The state shows scale" when the track GROWS (the median area of its last quarter exceeds its
# first quarter's by more than 25 %) or when most of its frames sit outside a +-25 % band around
# the median (a size that keeps changing). A shrink is never read as scale: the abstract shrinks a
# body only by hiding part of it. MEASURED on O-15/00000: the ball track t13 comes to rest
# against the cushion outline half hidden on its last 6 of 18 frames (93 px against 184), one
# rigid ball; G-206/00000's answer ring grows 1048 -> 3785 px, which is scale. A p10/p90 spread
# read the resting ball as 2.0x, a symmetric quarter drift as 0.98, and either would have refused
# a billiard ball for a rolling ball.
SCALE_BAND = 0.25
SCALE_MAX_FRAME_FRACTION = 0.5
SCALE_GROWTH = 0.25
# A track that ends and a track of the same element that starts within RELAY_MAX_GAP frames and
# within reach of the dying track's speed is the tracker re-identifying one object, not a vanish
# and an appear. MEASURED on O-15/00000: t0 (frames 0-30) hands over to t13 (32-49) 20.8 px
# away at ~11 px/frame -- one ball, one rally, one relay.
RELAY_MAX_GAP_FRAMES = 3
RELAY_MIN_REACH_FOOTPRINTS = 2.0
# A birth/death whose box touches the frame border within this margin came in from (left to) the
# edge: a ball rolling in from off-frame, a card slid out of shot.
EDGE_MARGIN_PX = 2.0
EDGE_MARGIN_FOOTPRINTS = 0.5
# Two boxes intersect when their overlap rectangle is deeper than a contact: more than
# max(OVERLAP_MIN_DEPTH_PX, OVERLAP_MIN_DEPTH_FRACTION x the smaller box's short side) on its
# narrow axis. MEASURED on O-22/00000: a block set down on another (t12 on t6, frame 136)
# overlaps it by 2 rasterised rows -- 5.3 % of the smaller box's area, which an area rule at 5 %
# read as an intersection. Discs and rings are annuli: they intersect when their outer circles
# overlap unless one lies wholly inside the other's hole (G-158's hoop around its O-ring).
OVERLAP_MIN_DEPTH_PX = 3.0
OVERLAP_MIN_DEPTH_FRACTION = 0.10
OVERLAP_DISC_TOLERANCE_PX = 1.0
ROUND_SHAPES: frozenset[str] = frozenset({"disc", "dot", "ring"})

# --- heading (SPEC 4.2 blocked_heading) ----------------------------------------------------------
HEADING_SMOOTH_FRAMES = 3
HEADING_MAX_TURN_DEG = 30.0
HEADING_MIN_SPEED_PX = 0.5
OBLIQUE_MAX_HEIGHT_RATIO = 1.2

# --- occlusion (SPEC 4.2 blocked_occlusion) ------------------------------------------------------
OCCLUSION_MIN_VISIBLE = 0.5
OCCLUSION_MAX_HIDDEN_FRAME_FRACTION = 0.02
OCCLUSION_TALL_HEIGHT_FACTOR = 0.5
SENSOR_MM = 36.0


# ============================================================================ colour


def lab(rgb: Any) -> tuple[float, float, float]:
    """CIE L*a*b* (D65) of an sRGB 0-255 colour (``presentation.lab``)."""
    return pr.lab(rgb)


def chroma(lab_value: tuple[float, float, float]) -> float:
    """C*ab of a Lab colour."""
    return math.hypot(lab_value[1], lab_value[2])


def delta_e00(lab1: tuple[float, float, float], lab2: tuple[float, float, float]) -> float:
    """CIEDE2000 colour difference (kL = kC = kH = 1), pure Python.

    The same formula as ``gate_render.delta_e00`` (Sharma, Wu, Dalal 2005), so a predicted
    separation and a measured one are in the same units.

    Args:
        lab1: L*, a*, b*.
        lab2: L*, a*, b*.

    Returns:
        The difference.
    """
    l1, a1, b1 = lab1
    l2, a2, b2 = lab2
    c1, c2 = math.hypot(a1, b1), math.hypot(a2, b2)
    cbar7 = ((c1 + c2) / 2.0) ** 7
    g = 0.5 * (1.0 - math.sqrt(cbar7 / (cbar7 + 25.0**7)))
    a1p, a2p = (1.0 + g) * a1, (1.0 + g) * a2
    c1p, c2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360.0
    h2p = math.degrees(math.atan2(b2, a2p)) % 360.0
    zero = c1p * c2p == 0.0
    dlp = l2 - l1
    dcp = c2p - c1p
    dh = h2p - h1p
    if dh > 180.0:
        dh -= 360.0
    elif dh < -180.0:
        dh += 360.0
    if zero:
        dh = 0.0
    dhp = 2.0 * math.sqrt(c1p * c2p) * math.sin(math.radians(dh / 2.0))
    lbar = (l1 + l2) / 2.0
    cbarp = (c1p + c2p) / 2.0
    hsum = h1p + h2p
    if zero:
        hbar = hsum
    elif abs(h1p - h2p) <= 180.0:
        hbar = hsum / 2.0
    elif hsum < 360.0:
        hbar = (hsum + 360.0) / 2.0
    else:
        hbar = (hsum - 360.0) / 2.0
    t = (
        1.0
        - 0.17 * math.cos(math.radians(hbar - 30.0))
        + 0.24 * math.cos(math.radians(2.0 * hbar))
        + 0.32 * math.cos(math.radians(3.0 * hbar + 6.0))
        - 0.20 * math.cos(math.radians(4.0 * hbar - 63.0))
    )
    dtheta = 30.0 * math.exp(-(((hbar - 275.0) / 25.0) ** 2))
    cbarp7 = cbarp**7
    rc = 2.0 * math.sqrt(cbarp7 / (cbarp7 + 25.0**7))
    sl = 1.0 + 0.015 * (lbar - 50.0) ** 2 / math.sqrt(20.0 + (lbar - 50.0) ** 2)
    sc = 1.0 + 0.045 * cbarp
    sh = 1.0 + 0.015 * cbarp * t
    rt = -math.sin(math.radians(2.0 * dtheta)) * rc
    return math.sqrt(
        (dlp / sl) ** 2 + (dcp / sc) ** 2 + (dhp / sh) ** 2 + rt * (dcp / sc) * (dhp / sh)
    )


def srgb_to_linear(value: float) -> float:
    """Decode one sRGB channel (0-1) to linear."""
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def linear_to_srgb(value: float) -> float:
    """Encode one linear channel (0-1) to sRGB, clipped."""
    value = min(max(value, 0.0), 1.0)
    return value * 12.92 if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055


def display_luma(rgb: Any) -> float:
    """Rec.709 luma of an sRGB colour on the display scale (0-1), as the engine's probe reads it."""
    r, g, b = (max(0.0, min(255.0, float(c))) / 255.0 for c in list(rgb)[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def apply_exposure(rgb: Any, stops: float) -> list[int]:
    """The sRGB colour a surface shows after a scene-linear exposure gain of ``stops``."""
    gain = 2.0**stops
    return [
        int(round(linear_to_srgb(srgb_to_linear(float(c) / 255.0) * gain) * 255.0))
        for c in list(rgb)[:3]
    ]


def exposure_stops(ground_rgb: Any, surround_rgb: Any | None, coverage: float) -> dict[str, Any]:
    """Predict the engine's auto-exposure gain from what fills the frame.

    The frame is the play surface over ``coverage``^2 of its area and the surround (or the same
    ground, on open ground) over the rest; the engine's probe measures the mean display luma of
    frame 0 and raises exposure by log2(0.30 / mean) below 0.16, capped at 2.5 stops.

    Args:
        ground_rgb: Expected colour of the play surface.
        surround_rgb: Expected colour of the surround, or None when the ground continues.
        coverage: Fraction of each frame side the play area spans.

    Returns:
        ``{"estimated_luma", "stops"}``.
    """
    share = min(max(float(coverage), 0.0), 1.0) ** 2
    ground = display_luma(ground_rgb)
    surround = display_luma(surround_rgb) if surround_rgb is not None else ground
    luma = share * ground + (1.0 - share) * surround
    stops = 0.0
    if luma < EXPOSURE_TRIGGER_LUMA:
        stops = min(EXPOSURE_MAX_STOPS, math.log2(EXPOSURE_TARGET_LUMA / max(luma, 1e-4)))
    return {"estimated_luma": round(luma, 4), "stops": round(stops, 3)}


@dataclass
class Separation:
    """Predicted separation of one answer colour from its surface.

    Attributes:
        object_rgb: The colour the object body is built in (before exposure).
        ground_rgb: The surface's expected colour (before exposure).
        stops: Exposure gain applied to both.
        delta_l: |dL*| after exposure.
        de00: dE00 after exposure.
        clears: Whether either bar (dL* >= 20 or dE00 >= 40) is met.
    """

    object_rgb: list[int]
    ground_rgb: list[int]
    stops: float
    delta_l: float
    de00: float
    clears: bool

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-ready dict."""
        return {
            "object_rgb": list(self.object_rgb),
            "ground_rgb": list(self.ground_rgb),
            "exposure_stops": round(self.stops, 3),
            "predicted_delta_l": round(self.delta_l, 2),
            "predicted_de00": round(self.de00, 2),
            "bars": {"delta_l": CONTRAST_MIN_DELTA_L, "de00": CONTRAST_MIN_DE00},
            "clears": self.clears,
        }


def predict_separation(object_rgb: Any, ground_rgb: Any, stops: float) -> Separation:
    """Predicted dL* / dE00 between an object body and its surface under the plan exposure.

    Args:
        object_rgb: The body colour (descriptor albedo tinted to the target, i.e. the target
            itself for a parametric object; a non-tintable model's measured top colour).
        ground_rgb: The surface's expected sRGB colour.
        stops: Exposure gain from ``exposure_stops``.

    Returns:
        The separation with its verdict against the SPEC 4.2 bars.
    """
    shown_object = apply_exposure(object_rgb, stops)
    shown_ground = apply_exposure(ground_rgb, stops)
    lab_object, lab_ground = lab(shown_object), lab(shown_ground)
    delta_l = abs(lab_object[0] - lab_ground[0])
    de00 = delta_e00(lab_object, lab_ground)
    return Separation(
        object_rgb=[int(round(c)) for c in list(object_rgb)[:3]],
        ground_rgb=[int(round(c)) for c in list(ground_rgb)[:3]],
        stops=float(stops),
        delta_l=delta_l,
        de00=de00,
        clears=delta_l >= CONTRAST_MIN_DELTA_L or de00 >= CONTRAST_MIN_DE00,
    )


# ============================================================================ scale


@dataclass
class ScaleAnchor:
    """The domain's metres-per-pixel, fixed by one real object (SPEC D6, section 2.3).

    Attributes:
        element: Anchor element id (None when the environment's nominal scale is used).
        object: Anchor object key.
        size_m: The anchor's nominal size in metres.
        footprint_px: Median short-side footprint of the anchor's layers.
        metres_per_px: ``size_m / footprint_px``.
        frame_m: ``metres_per_px x min(W, H)`` -- the real frame short side.
        source: ``anchor`` or ``environment_nominal``.
    """

    element: str | None
    object: str | None
    size_m: float
    footprint_px: float
    metres_per_px: float
    frame_m: float
    source: str

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-ready dict."""
        return {
            "anchor_element": self.element,
            "anchor_object": self.object,
            "anchor_size_m": round(self.size_m, 5),
            "anchor_footprint_px": round(self.footprint_px, 3),
            "metres_per_px": round(self.metres_per_px, 7),
            "frame_m": round(self.frame_m, 4),
            "source": self.source,
        }


def anchor_scale(
    element: str,
    object_key: str,
    size_m: float,
    footprints_px: list[float],
    width: int,
    height: int,
) -> ScaleAnchor:
    """Scale from an anchor object over its bound layers' footprints."""
    footprint = statistics.median(footprints_px)
    mpp = float(size_m) / max(footprint, 1e-6)
    return ScaleAnchor(
        element, object_key, float(size_m), footprint, mpp, mpp * min(width, height), "anchor"
    )


def nominal_scale(m_per_unit: float, world_side: float, width: int, height: int) -> ScaleAnchor:
    """Scale for a domain of marks only: the environment's nominal metres per world unit."""
    mpp = float(m_per_unit) * world_side / max(width, height)
    return ScaleAnchor(None, None, 0.0, 0.0, mpp, mpp * min(width, height), "environment_nominal")


def range_intersection(a: Any, b: Any) -> tuple[float, float] | None:
    """Intersection of two ``[lo, hi]`` ranges, or None when empty / malformed."""
    try:
        lo = max(float(a[0]), float(b[0]))
        hi = min(float(a[1]), float(b[1]))
    except (TypeError, IndexError, ValueError):
        return None
    return (lo, hi) if lo <= hi else None


# ============================================================================ tracks


@dataclass
class TrackFacts:
    """Per-frame facts of one state track the dynamics and heading checks read.

    Attributes:
        id: Track id.
        rigid: The state's rigid flag.
        birth: First frame present.
        death: Last frame present.
        frames: Frame indices present, in order.
        centres: ``(cx, cy)`` per present frame.
        boxes: ``[x0, y0, x1, y1]`` per present frame.
        areas: Area per present frame.
        rgbs: Distinct colours over the track (recolour events show as more than one).
        recolour_frames: Frames of ``recolour`` events naming this track.
        merge_frames: Frames of ``merge`` events naming this track (its pixels join another
            track: continuity, not a vanish -- O-15/00000's trail arrives as t5 plus the
            one-frame pieces t7/t10/t11 that merge back into it).
        split_frames: Frames of ``split`` events naming this track (born from another track:
            continuity, not an appear).
    """

    id: str
    rigid: bool
    birth: int
    death: int
    frames: list[int]
    centres: list[tuple[float, float]]
    boxes: list[list[float]]
    areas: list[float]
    rgbs: list[list[int]] = field(default_factory=list)
    recolour_frames: list[int] = field(default_factory=list)
    merge_frames: list[int] = field(default_factory=list)
    split_frames: list[int] = field(default_factory=list)

    @property
    def merged_at_death(self) -> bool:
        """True when a merge event names this track at or just after its last frame."""
        return any(self.death <= f <= self.death + 1 for f in self.merge_frames)

    @property
    def split_at_birth(self) -> bool:
        """True when a split event names this track at its first frame."""
        return any(self.birth - 1 <= f <= self.birth for f in self.split_frames)

    @property
    def median_area(self) -> float:
        """Median per-frame area (0 when empty)."""
        return statistics.median(self.areas) if self.areas else 0.0

    @property
    def median_speed_px(self) -> float:
        """Median centroid displacement per frame."""
        steps = [
            math.hypot(x1 - x0, y1 - y0) / max(f1 - f0, 1)
            for (x0, y0), (x1, y1), f0, f1 in zip(
                self.centres, self.centres[1:], self.frames, self.frames[1:]
            )
        ]
        return statistics.median(steps) if steps else 0.0

    def box_at(self, frame: int) -> list[float] | None:
        """The box on ``frame``, or None."""
        try:
            return self.boxes[self.frames.index(frame)]
        except ValueError:
            return None


def track_facts(state: dict[str, Any]) -> dict[str, TrackFacts]:
    """Reduce every state track to its ``TrackFacts``."""
    recolours: dict[str, list[int]] = {}
    merges: dict[str, list[int]] = {}
    splits: dict[str, list[int]] = {}
    for event in state.get("events", []) or []:
        if not isinstance(event, dict):
            continue
        target = {"recolour": recolours, "merge": merges, "split": splits}.get(
            str(event.get("kind"))
        )
        if target is None:
            continue
        for tid in event.get("tracks", []) or []:
            target.setdefault(str(tid), []).append(int(event.get("f", 0)))
    out: dict[str, TrackFacts] = {}
    for track in state.get("tracks", []) or []:
        frames = [f for f in track.get("frames", []) or [] if isinstance(f, dict) and "f" in f]
        frames.sort(key=lambda f: int(f["f"]))
        rgbs: list[list[int]] = []
        base = track.get("rgb")
        if isinstance(base, (list, tuple)) and len(base) >= 3:
            rgbs.append([int(round(c)) for c in base[:3]])
        for f in frames:
            colour = f.get("rgb")
            if isinstance(colour, (list, tuple)) and len(colour) >= 3:
                colour = [int(round(c)) for c in colour[:3]]
                if all(pr.rgb_distance(colour, seen) > 4.0 for seen in rgbs):
                    rgbs.append(colour)
        tid = str(track["id"])
        out[tid] = TrackFacts(
            id=tid,
            rigid=bool(track.get("rigid", False)),
            birth=int(track.get("birth", frames[0]["f"] if frames else 0)),
            death=int(track.get("death", frames[-1]["f"] if frames else 0)),
            frames=[int(f["f"]) for f in frames],
            centres=[(float(f.get("cx", 0.0)), float(f.get("cy", 0.0))) for f in frames],
            boxes=[
                [float(v) for v in f["bbox"]]
                if isinstance(f.get("bbox"), (list, tuple)) and len(f["bbox"]) == 4
                else [0.0, 0.0, 0.0, 0.0]
                for f in frames
            ],
            areas=[float(f.get("area", 0.0)) for f in frames],
            rgbs=rgbs,
            recolour_frames=sorted(recolours.get(tid, [])),
            merge_frames=sorted(merges.get(tid, [])),
            split_frames=sorted(splits.get(tid, [])),
        )
    return out


def touches_edge(box: list[float], width: int, height: int, footprint_px: float) -> bool:
    """True when a box lies within the edge margin of the frame border."""
    margin = max(EDGE_MARGIN_PX, EDGE_MARGIN_FOOTPRINTS * footprint_px)
    return (
        box[0] <= margin
        or box[1] <= margin
        or box[2] >= width - 1 - margin
        or box[3] >= height - 1 - margin
    )


def relayed_by(track: TrackFacts, siblings: list[TrackFacts], footprint_px: float) -> str | None:
    """The sibling track (same element) that continues ``track`` after its death, if any."""
    if not track.centres:
        return None
    x0, y0 = track.centres[-1]
    reach = max(
        RELAY_MIN_REACH_FOOTPRINTS * footprint_px,
        (RELAY_MAX_GAP_FRAMES + 1) * track.median_speed_px,
    )
    for other in siblings:
        if other.id == track.id or not other.centres:
            continue
        gap = other.birth - track.death
        if 0 < gap <= RELAY_MAX_GAP_FRAMES + 1:
            x1, y1 = other.centres[0]
            if math.hypot(x1 - x0, y1 - y0) <= reach:
                return other.id
    return None


def relays(track: TrackFacts, siblings: list[TrackFacts], footprint_px: float) -> str | None:
    """The sibling track this one continues (its birth relays another's death), if any."""
    for other in siblings:
        if other.id != track.id and relayed_by(other, [track], footprint_px) == track.id:
            return other.id
    return None


def shows_scale(track: TrackFacts) -> tuple[bool, dict[str, float]]:
    """Whether a track's area GROWS beyond the rigid-body tolerance (see SCALE_* above)."""
    areas = track.areas
    if len(areas) < 2:
        return False, {"frames": float(len(areas))}
    median = max(statistics.median(areas), 1e-6)
    off = sum(1 for a in areas if abs(a - median) / median > SCALE_BAND)
    quarter = max(1, len(areas) // 4)
    first = statistics.median(areas[:quarter])
    last = statistics.median(areas[-quarter:])
    growth = (last - first) / max(first, 1e-6)
    numbers = {
        "median_area": round(median, 1),
        "off_band_fraction": round(off / len(areas), 3),
        "quarter_growth": round(growth, 3),
    }
    return off / len(areas) > SCALE_MAX_FRAME_FRACTION or growth > SCALE_GROWTH, numbers


def boxes_overlap_depth(a: list[float], b: list[float]) -> float:
    """Narrow-axis depth of two inclusive boxes' overlap rectangle (0 when disjoint)."""
    w = min(a[2], b[2]) - max(a[0], b[0]) + 1.0
    h = min(a[3], b[3]) - max(a[1], b[1]) + 1.0
    return min(w, h) if w > 0.0 and h > 0.0 else 0.0


def boxes_intersect(a: list[float], b: list[float]) -> bool:
    """Two boxes intersect when their overlap is deeper than a rasterised contact."""
    short = min(a[2] - a[0], a[3] - a[1], b[2] - b[0], b[3] - b[1]) + 1.0
    bar = max(OVERLAP_MIN_DEPTH_PX, OVERLAP_MIN_DEPTH_FRACTION * short)
    return boxes_overlap_depth(a, b) > bar


def annulus(box: list[float], area: float | None, shape: str) -> tuple[float, float, float, float]:
    """``(cx, cy, outer radius, inner radius)`` of a disc/dot/ring body from its box and area."""
    outer = max(min(box[2] - box[0], box[3] - box[1]) / 2.0, 0.5)
    inner = 0.0
    if shape == "ring" and area is not None and area > 0.0:
        inner = math.sqrt(max(outer * outer - float(area) / math.pi, 0.0))
    return (box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0, outer, inner


def annuli_intersect(
    a: list[float],
    area_a: float | None,
    shape_a: str,
    b: list[float],
    area_b: float | None,
    shape_b: str,
) -> bool:
    """Two round bodies intersect unless apart or one sits wholly inside the other's hole."""
    xa, ya, outer_a, inner_a = annulus(a, area_a, shape_a)
    xb, yb, outer_b, inner_b = annulus(b, area_b, shape_b)
    d = math.hypot(xa - xb, ya - yb)
    if d >= outer_a + outer_b - OVERLAP_DISC_TOLERANCE_PX:
        return False
    if d + outer_b <= inner_a + OVERLAP_DISC_TOLERANCE_PX:
        return False  # b inside a's hole
    if d + outer_a <= inner_b + OVERLAP_DISC_TOLERANCE_PX:
        return False  # a inside b's hole
    return True


@dataclass
class Body:
    """A body the overlap rule tests: a track, or a static layer's box.

    Attributes:
        id: Layer id.
        shape: State shape class.
        track: Track facts, or None for a static layer.
        box: The static layer's box (None for a track).
        area: The static layer's area.
    """

    id: str
    shape: str
    track: TrackFacts | None = None
    box: list[float] | None = None
    area: float | None = None

    def at(self, frame: int) -> tuple[list[float], float | None] | None:
        """``(box, area)`` on ``frame`` (a static layer on every frame), or None when absent."""
        if self.track is None:
            return (self.box, self.area) if self.box is not None else None
        try:
            position = self.track.frames.index(frame)
        except ValueError:
            return None
        return self.track.boxes[position], self.track.areas[position]

    @property
    def frames(self) -> list[int]:
        """Frames this body exists on (a static layer reports none; callers use the other's)."""
        return list(self.track.frames) if self.track is not None else []


def bodies_intersect(a: Body, b: Body, frames: list[int]) -> int | None:
    """The first frame on which two bodies intersect, or None."""
    round_pair = a.shape in ROUND_SHAPES and b.shape in ROUND_SHAPES
    for frame in frames:
        here, there = a.at(frame), b.at(frame)
        if here is None or there is None:
            continue
        if round_pair:
            hit = annuli_intersect(here[0], here[1], a.shape, there[0], there[1], b.shape)
        else:
            hit = boxes_intersect(here[0], there[0])
        if hit:
            return frame
    return None


def intersecting_frames(body: Body, others: list[Body], frames_total: int) -> list[tuple[int, str]]:
    """``(frame, other id)`` for every other body this one intersects (its first hit each)."""
    frames = body.frames or list(range(frames_total))
    hits: list[tuple[int, str]] = []
    for other in others:
        if other.id == body.id:
            continue
        frame = bodies_intersect(body, other, frames)
        if frame is not None:
            hits.append((frame, other.id))
    return hits


# ============================================================================ heading


def smoothed_headings(track: TrackFacts, smooth: int = HEADING_SMOOTH_FRAMES) -> list[float]:
    """Heading (degrees, image axes) of the velocity smoothed over +-``smooth`` samples."""
    n = len(track.centres)
    if n < 2:
        return []
    headings: list[float] = []
    for i in range(n):
        lo, hi = max(0, i - smooth), min(n - 1, i + smooth)
        if hi == lo:
            continue
        dx = track.centres[hi][0] - track.centres[lo][0]
        dy = track.centres[hi][1] - track.centres[lo][1]
        if math.hypot(dx, dy) / max(track.frames[hi] - track.frames[lo], 1) < HEADING_MIN_SPEED_PX:
            continue
        headings.append(math.degrees(math.atan2(dy, dx)) % 360.0)
    return headings


def max_turn_deg(headings: list[float]) -> float:
    """Largest change of heading between consecutive samples."""
    turns = [pr.hue_distance(a, b) for a, b in zip(headings, headings[1:])]
    return max(turns) if turns else 0.0


# ============================================================================ occlusion


@dataclass
class SolidFootprint:
    """A solid body's per-frame footprint and world height, for the occlusion predictor."""

    layer: str
    height_px: float
    boxes: dict[int, list[float]]
    answer: bool
    tall: bool


def camera_distance_px(width: int, height: int, coverage: float, focal_mm: float) -> float:
    """Camera-to-plane distance in state pixels for the engine's long-lens framing.

    At tilt 0 the plane spans ``coverage`` of each frame side (interface doc section 5:
    ``d = focal_px x k / coverage``), so in plane pixels the distance is
    ``max(W, H) / coverage x focal_mm / sensor_mm``.
    """
    return max(width, height) / max(coverage, 1e-3) * focal_mm / SENSOR_MM


def top_face_offset(
    centre: tuple[float, float],
    height_px: float,
    width: int,
    height: int,
    distance_px: float,
    tilt_deg: float,
    azimuth_deg: float,
    mode: str,
) -> tuple[float, float]:
    """Where a body's top face projects relative to its footprint, in state pixels.

    Two terms: perspective spread away from the frame centre (``r x h / (D - h)``) and, under an
    oblique camera, the tilt shift ``h x tan(tilt)`` toward image-bottom rotated by the azimuth
    (raising the camera for a side view shifts the near face up instead).
    """
    cx, cy = centre
    rx, ry = cx - width / 2.0, cy - height / 2.0
    spread = height_px / max(distance_px - height_px, 1e-6)
    ox, oy = rx * spread, ry * spread
    if tilt_deg > 0.0:
        shift = height_px * math.tan(math.radians(tilt_deg))
        direction = math.radians(azimuth_deg)
        sign = -1.0 if mode == "side" else 1.0
        ox += -shift * math.sin(direction)
        oy += sign * shift * math.cos(direction)
    return ox, oy


def hull_box(box: list[float], offset: tuple[float, float]) -> list[float]:
    """The box grown to cover the body's top face displaced by ``offset``."""
    ox, oy = offset
    return [
        min(box[0], box[0] + ox),
        min(box[1], box[1] + oy),
        max(box[2], box[2] + ox),
        max(box[3], box[3] + oy),
    ]


def box_area(box: list[float]) -> float:
    """Inclusive area of a box."""
    return max(box[2] - box[0] + 1.0, 0.0) * max(box[3] - box[1] + 1.0, 0.0)


def box_intersection_area(a: list[float], b: list[float]) -> float:
    """Inclusive intersection area of two boxes."""
    w = min(a[2], b[2]) - max(a[0], b[0]) + 1.0
    h = min(a[3], b[3]) - max(a[1], b[1]) + 1.0
    return w * h if w > 0.0 and h > 0.0 else 0.0


def predict_visible(
    solids: list[SolidFootprint],
    *,
    width: int,
    height: int,
    coverage: float,
    focal_mm: float,
    tilt_deg: float,
    azimuth_deg: float,
    mode: str,
) -> dict[str, list[list[float]]]:
    """Predicted visible share of every solid's footprint, per frame (SPEC 4.2, gates 3.6).

    A neighbour hides the part of a footprint its projected body hull covers beyond the
    neighbour's own footprint (the two footprints never overlap: solids may not intersect). The
    abstract's own paint-order occlusion is not counted -- the natural twin may hide what the
    abstract hides; it must not hide more.

    Returns:
        Layer id -> ``[[frame, visible], ...]`` over the frames the layer is present.
    """
    distance = camera_distance_px(width, height, coverage, focal_mm)
    out: dict[str, list[list[float]]] = {}
    hulls: dict[str, dict[int, list[float]]] = {}
    for solid in solids:
        hulls[solid.layer] = {}
        for frame, box in solid.boxes.items():
            centre = ((box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0)
            offset = top_face_offset(
                centre, solid.height_px, width, height, distance, tilt_deg, azimuth_deg, mode
            )
            hulls[solid.layer][frame] = hull_box(box, offset)
    for solid in solids:
        rows: list[list[float]] = []
        for frame, box in sorted(solid.boxes.items()):
            area = max(box_area(box), 1.0)
            hidden = 0.0
            for other in solids:
                if other.layer == solid.layer:
                    continue
                other_box = other.boxes.get(frame)
                other_hull = hulls[other.layer].get(frame)
                if other_box is None or other_hull is None:
                    continue
                extra = box_intersection_area(other_hull, box) - box_intersection_area(
                    other_box, box
                )
                hidden += max(extra, 0.0) / area
            rows.append([frame, round(max(0.0, 1.0 - hidden), 3)])
        out[solid.layer] = rows
    return out
