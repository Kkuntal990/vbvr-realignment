#!/usr/bin/env python3
"""The track gate: does each object in a natural clip move the way its abstract object does?

The end-state reading (``o17_themes.end_state``) and the key-point gate certify the final
frame only.  On 2026-09-08 an O-15 Omni clip passed both with a wholly wrong trajectory:
its ball started 452 px from the first plate, changed direction 35 times against the
guide's 4, and merely *ended* 29 px from the target.  This gate reads the whole clip.

Method.  The abstract clip is the source track (``abstract_state.track_objects``).  Each
abstract object is re-found in the natural clip by colour alone -- the median Lab colour the
first plate gave it under its abstract mask (or, for an object born mid-clip such as O-17's
merged disc, the colour the final plate gives it) -- never by the abstract position.  A
per-pixel Lab-distance mask is blobbed per object, and the blob nearest in colour and
continuous with the previous frame is taken.  Colour alone is used, not change against the
ground plate, because a re-staged clip (O-15 on 2026-09-08) differs from the plate
everywhere.  Frames where the abstract object overlaps another are excluded from the
position error (the abstract tracker splits the overlap into its own component, so the
per-object centroid is not comparable there).  Both tracks are put on the abstract clip's
own timeline (the natural clip carries a trailing hold of ``hold_frames`` abstract frames),
and four numbers are reported per object:

* ``mean_px`` / ``max_px`` -- position error over the abstract frames (at 1024 px side);
* ``frame0_px`` -- how far the object is from the plate's position in the clip's frame 0;
* ``end_px`` -- distance from the abstract end position in the clip's last frame;
* ``flips`` -- direction reversals, counted identically on both tracks after resampling.

The bars (``BARS``) were pre-declared in ``docs/omni-error-reduction-plan-2026-09.md`` and
are calibrated so that the three O-17 theme clips pass, the O-15 dek_hockey clip fails,
and the A2 deterministic composites pass.

Example:
    python scripts/natural_alt/gate_track.py --video /tmp/omni_steps/O-15/dek_hockey/omni.mp4 \\
        --abstract /tmp/abstract/O-15/00/abstract --plates /tmp/omni_steps/O-15/dek_hockey
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import abstract_state  # noqa: E402

logger = logging.getLogger(__name__)

REF_SIDE = 1024
DIFF_THRESHOLD = 45  # summed |BGR| difference vs the ground plate, as in gate_objects
COLOUR_TOL_LAB = 32.0  # per-pixel Lab distance to the seed colour that still counts as the object
MIN_BLOB_AREA = 250  # px at REF_SIDE
MIN_TRACK_AREA = 60
MIN_TRACK_FRAMES = 3
FLIP_SPEED_PX = 2.0  # px/abstract-frame; below this a sign change is jitter (legacy)
FLIP_PROMINENCE_PX = 40.0  # px at REF_SIDE an axis must retrace before a turn is a reversal
SPEED_FLOOR_PX = 4.0  # px/frame at REF_SIDE; the abstract peak speed is floored here so a
# static object's sub-pixel jitter cannot make a 2 px wobble read as a 2000x teleport
SETTLE_FRAMES = 6  # the object must be still over this many final frames
MERGE_PX = 12  # px at REF_SIDE; two natural tracks this close are one blob (a merge)
STATIC_PATH_PX = 40.0  # px at REF_SIDE; an abstract path shorter than this is a static object
JUMP_SLOP_PX = 60.0  # px at REF_SIDE a track may always be re-acquired within (the plate
# gate's own start tolerance); a static object hidden by an occluder reappears where it was
JUMP_FACTOR = 4.0  # ... or this x the abstract's peak speed, whichever is larger
STATIC_DRIFT_BAR = 80.0  # px at REF_SIDE an abstract-static object may wander in the clip
FLIP_MIN_GAP = 3  # abstract frames between counted reversals
SMOOTH_WIN = 3
MAX_GROWTH = 6.0  # a blob larger than this x the object's first-found area is not the object
WAYPOINT_R = (
    160.0  # px at 1024 (a sixth of the frame): 'not pixel accurate' -- the path must pass
    # within this of each abstract waypoint, in order.  Calibrated on O-15: the composite-guide
    # clip's worst rebound is 141 px off, the wrong-path clips miss by 240-480 px.
)
CONTINUITY_W = 0.1  # cost per px (at 1024) of distance from the previous position / plate anchor
PROXIMITY_FACTOR = 1.35  # x (r1 + r2); closer abstract objects may be one natural blob
CLOSE_PX = 12  # px at REF_SIDE; bridges grout lines / highlights that split a translucent object
SLIVER_FRAC = 0.5  # frames where the abstract area is below this x the track max are not measured
CORE_FRACTION = 0.25  # a colour cluster covering this much of the mask core is the object itself
FRAGMENT_PX = 40  # a track born within this of a live track is that object's fragment
SAME_COLOUR_LAB = 15.0  # two objects closer than this in Lab cannot be tracked apart by colour
THIN_MIN_SIDE = 14  # px; an abstract object thinner than this (a beam) is not a trackable blob
THIN_FILL = 0.35  # mask area / bbox area below this is a line, not a blob
PLATE_SEARCH_PX = 80  # the plate gate tolerates 60 px; find the plate's object within this
RESEED_LADDER: tuple[float, ...] = (
    60.0,
    90.0,
)  # widening tolerances tried when the plate colour finds nothing

BARS: dict[str, float] = {
    "mean_px": 40.0,
    "max_px": 80.0,
    "frame0_px": 30.0,
    "end_px": 40.0,
    "flip_tol": 1,
    "found_frac": 0.8,
    "colour_shift_lab": 50.0,  # how far the clip's object colour may sit from the plate's
}


@dataclass
class ObjectReport:
    """Track comparison for one abstract object."""

    track_id: int
    seed_bgr: list[float]
    abstract_frames: int
    found_frac: float
    mean_px: float
    max_px: float
    frame0_px: float | None  # None when the object is not alive at frame 0
    end_px: float | None  # None when the object is not alive at the abstract's last frame
    flips_abstract: int
    flips_video: int
    colour_shift_lab: float  # Lab distance between the clip's object colour and the plate's
    ok: bool
    reasons: list[str] = field(default_factory=list)
    hold_drift_px: float | None = None  # movement between the abstract's last frame and the clip's
    waypoints_hit: int = 0  # abstract start / reversals / end visited in order within WAYPOINT_R
    waypoints: int = 0
    waypoint_miss_px: list[float] = field(default_factory=list)  # closest approach per waypoint
    speed_ratio: float = 0.0  # natural peak speed / abstract peak speed (teleports read high)
    settle_px: float | None = None  # bbox diagonal of the clip's last SETTLE_FRAMES positions
    moving: bool = False  # the abstract path is at least STATIC_PATH_PX long
    static_drift_px: float | None = None  # abstract-static objects: max wander from start
    path: list[list[float] | None] = field(
        default_factory=list
    )  # natural, abstract timeline, REF px
    path_abstract: list[list[float] | None] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serialise."""
        return asdict(self)


@dataclass
class TrackReport:
    """Whole-clip verdict."""

    video: str
    abstract: str
    hold_frames: int
    ok: bool
    objects: list[dict[str, Any]]
    skipped: list[dict[str, Any]]
    bars: dict[str, float]
    end_counts: list[dict[str, Any]] = field(default_factory=list)  # per colour group, last frame

    @property
    def verdict(self) -> str:
        """ACCEPT / REJECT, or UNMEASURABLE when no object could be tracked (a beam-only
        family such as O-18): unmeasurable is never a pass."""
        if not self.objects:
            return "UNMEASURABLE"
        return "ACCEPT" if self.ok else "REJECT"

    def to_dict(self) -> dict[str, Any]:
        """Serialise."""
        d = asdict(self)
        d["verdict"] = self.verdict
        return d


def _lab(bgr: np.ndarray) -> np.ndarray:
    return (
        cv2.cvtColor(bgr.astype(np.uint8).reshape(-1, 1, 3), cv2.COLOR_BGR2LAB)
        .reshape(-1, 3)
        .astype(np.float32)
    )


def seed_colour(
    plate: np.ndarray, mask: np.ndarray, ground: np.ndarray | None = None
) -> tuple[np.ndarray, bool]:
    """The plate object's Lab colour under an abstract object's mask, and whether it is trackable.

    Without a ground plate: the median under the eroded mask.  With one, the plate's colours
    around the object (mask dilated 8 px) are clustered (k = 3) and the seed is the cluster
    farthest from the ground's colour in the same region, provided it covers at least
    :data:`CORE_FRACTION` of the mask core; otherwise -- a real object much smaller than its
    abstract disc, O-39's flag -- the farthest cluster with at least 20 px anywhere in the
    region.  Clustering rather than a change mask keeps a global plate-vs-ground difference
    (a re-lit ground plate) from contaminating the sample.  The second value is False when
    no cluster is at least :data:`SAME_COLOUR_LAB` from the ground: not trackable by colour.
    """
    core = cv2.erode(mask.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    if core.sum() < 20:
        core = mask
    if ground is None:
        return np.median(_lab(plate[core]), axis=0), True
    grown = cv2.dilate(mask.astype(np.uint8), np.ones((17, 17), np.uint8)).astype(bool)
    core_med = np.median(_lab(plate[core]), axis=0)
    ground_core = np.median(_lab(ground[core]), axis=0)
    if float(np.linalg.norm(core_med - ground_core)) < SAME_COLOUR_LAB:
        # under the core the plate looks like the ground: either the object is static and
        # the ground plate keeps it (a charging pad), or the real object is much smaller
        # than its abstract disc (O-39's flag) -- the change mask tells the two apart
        diff = changed(plate, ground) & grown
        if 20 <= diff.sum() <= 0.6 * grown.sum():
            seed = np.median(_lab(plate[diff]), axis=0)
            bg = np.median(_lab(ground[diff]), axis=0)
            return seed, bool(np.linalg.norm(seed - bg) >= SAME_COLOUR_LAB)
        return core_med, True
    # the object is absent from the ground: cluster the plate colours around it and take
    # the cluster farthest from the ground that still covers the mask core
    px = _lab(plate[grown])
    if len(px) < 30:
        return core_med, True
    bg = np.median(_lab(ground[grown]), axis=0)
    k = min(3, len(px) // 10)
    _, labels, centres = cv2.kmeans(
        px.astype(np.float32),
        k,
        None,
        (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0),
        3,
        cv2.KMEANS_PP_CENTERS,
    )
    labels = labels.ravel()
    core_in_grown = core[grown]
    best_core = None
    best_any = None
    for i in range(k):
        sel = labels == i
        d = float(np.linalg.norm(centres[i] - bg))
        if d < SAME_COLOUR_LAB:
            continue
        core_frac = float((sel & core_in_grown).sum() / max(core_in_grown.sum(), 1))
        # the median of the cluster's CORE pixels: the object's own colour, not its rim
        in_core = sel & core_in_grown
        med = np.median(px[in_core] if in_core.sum() >= 20 else px[sel], axis=0)
        if core_frac >= CORE_FRACTION and (best_core is None or d > best_core[0]):
            best_core = (d, med)
        if sel.sum() >= 20 and (best_any is None or d > best_any[0]):
            best_any = (d, med)
    if best_core is not None:
        return best_core[1], True
    if best_any is not None:
        return best_any[1], True
    return core_med, False


def changed(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Pixels whose summed |BGR| difference exceeds the threshold, lightly denoised."""
    d = np.abs(a.astype(np.int16) - b.astype(np.int16)).sum(axis=2)
    m = (d > DIFF_THRESHOLD).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    return m.astype(bool)


def blobs(mask: np.ndarray, frame: np.ndarray, min_area: int) -> list[dict[str, Any]]:
    """Connected components of ``mask`` with centroid, area and mean Lab colour."""
    n, labels, stats, cents = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    out = []
    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB).astype(np.float32)
    for i in range(1, n):
        area = int(stats[i, cv2.CC_STAT_AREA])
        if area < min_area:
            continue
        sel = labels == i
        out.append(
            {
                "centre": (float(cents[i][0]), float(cents[i][1])),
                "area": area,
                "lab": lab[sel].mean(axis=0),
            }
        )
    return out


def resample(track: np.ndarray, n: int) -> np.ndarray:
    """Linearly resample an (m, 2) track (NaN where missing) to n points."""
    m = len(track)
    src = np.linspace(0, 1, m)
    dst = np.linspace(0, 1, n)
    out = np.full((n, 2), np.nan, dtype=np.float32)
    for k in range(2):
        valid = ~np.isnan(track[:, k])
        if valid.sum() >= 2:
            out[:, k] = np.interp(dst, src[valid], track[valid, k])
    return out


def smooth(track: np.ndarray, win: int = SMOOTH_WIN) -> np.ndarray:
    """Moving-average smoothing that tolerates NaNs."""
    out = track.copy()
    for k in range(2):
        v = track[:, k]
        ok = ~np.isnan(v)
        if ok.sum() < win:
            continue
        filled = np.interp(np.arange(len(v)), np.flatnonzero(ok), v[ok])
        # edge-padded so the ends are not averaged with zeros (a zero pad turns a
        # straight track into a phantom reversal at its last sample)
        pad = win // 2
        padded = np.pad(filled, (pad, win - 1 - pad), mode="edge")
        out[:, k] = np.convolve(padded, np.ones(win) / win, mode="valid")
    return out


def _zigzag(sig: np.ndarray, prominence: float) -> list[int]:
    """Indices of the turning points of a 1-D signal whose excursions exceed ``prominence``.

    A turn only counts once the signal has retraced at least ``prominence`` from the extremum,
    so centroid jitter on a rolling marble's highlight (a few px back and forth) is not a
    reversal, while a rebound off a wall (hundreds of px) always is.
    """
    out: list[int] = []
    direction = 0
    ext_val = float(sig[0])
    ext_idx = 0
    for i in range(1, len(sig)):
        v = float(sig[i])
        if direction == 0:
            if v - ext_val >= prominence:
                direction, ext_val, ext_idx = 1, v, i
            elif ext_val - v >= prominence:
                direction, ext_val, ext_idx = -1, v, i
        elif direction == 1:
            if v >= ext_val:
                ext_val, ext_idx = v, i
            elif ext_val - v >= prominence:
                out.append(ext_idx)
                direction, ext_val, ext_idx = -1, v, i
        else:
            if v <= ext_val:
                ext_val, ext_idx = v, i
            elif v - ext_val >= prominence:
                out.append(ext_idx)
                direction, ext_val, ext_idx = 1, v, i
    return out


def flip_indices(track: np.ndarray, prominence: float = FLIP_PROMINENCE_PX) -> list[int]:
    """Frames where the path turns back on either axis by at least ``prominence`` px.

    Both axes are scanned with :func:`_zigzag`; turns closer than :data:`FLIP_MIN_GAP` frames
    (a corner rebound turning x and y within a frame of each other) are one reversal.
    """
    # unsmoothed: the prominence is the jitter guard, and a 3-frame mean would erase a
    # frame-to-frame vibration that the eye sees
    sm = track
    ok = ~np.isnan(sm[:, 0]) & ~np.isnan(sm[:, 1])
    idx = np.flatnonzero(ok)
    if len(idx) < 3:
        return []
    cand = sorted({int(idx[j]) for k in range(2) for j in _zigzag(sm[idx, k], prominence)})
    out: list[int] = []
    last = -FLIP_MIN_GAP
    for i in cand:
        if i - last >= FLIP_MIN_GAP:
            out.append(i)
            last = i
    return out


def count_flips(track: np.ndarray) -> int:
    """Direction reversals on either axis that retrace at least FLIP_PROMINENCE_PX."""
    return len(flip_indices(track))


def waypoint_hits(
    a_rel: np.ndarray, v_rel: np.ndarray, radius: float
) -> tuple[int, int, list[float]]:
    """Does the natural path visit the abstract path's waypoints, in order?

    Waypoints are the abstract path's start, each reversal point and its end (both paths
    relative to their own starts, so a plate offset does not count).  The natural track must
    come within ``radius`` of each waypoint after having reached the previous one -- six
    rebounds must be six rebounds, in order, without demanding pixel alignment.  Returns
    (hits, total, closest approach per waypoint).
    """
    ok = ~np.isnan(a_rel[:, 0])
    idx = np.flatnonzero(ok)
    if len(idx) < 2:
        return 0, 0, []
    a_seg = a_rel[idx]
    flips = flip_indices(a_seg)
    wp = [a_seg[0]] + [a_seg[i] for i in flips] + [a_seg[-1]]
    v_ok = ~np.isnan(v_rel[:, 0])
    vpts = v_rel[v_ok]
    hits = 0
    closest: list[float] = []
    start = 0
    for w in wp:
        if start >= len(vpts):
            closest.append(float("inf"))
            continue
        d = np.hypot(vpts[start:, 0] - w[0], vpts[start:, 1] - w[1])
        within = np.flatnonzero(d <= radius)
        if len(within):
            # the FIRST approach within the radius, not the closest: taking the closest
            # let a later near-pass claim an early rebound and every waypoint between
            # them then read as missed (O-15, 2026-09-09)
            hits += 1
            closest.append(float(d[within[0]]))
            start = start + int(within[0])
        else:
            closest.append(float(d.min()))
    return hits, len(wp), closest


def max_speed(track: np.ndarray) -> float:
    """Largest per-frame speed of a track: displacement between consecutive measured
    frames divided by the frames between them, so a gap (an occlusion) is not a jump."""
    ok = ~np.isnan(track[:, 0])
    idx = np.flatnonzero(ok)
    if len(idx) < 2:
        return 0.0
    pts = smooth(track[idx])
    d = np.hypot(*np.diff(pts, axis=0).T)
    return float((d / np.diff(idx)).max())


def colour_mask(
    lab: np.ndarray, seed: np.ndarray, tol: float = COLOUR_TOL_LAB, close_px: int = CLOSE_PX
) -> np.ndarray:
    """Pixels within ``tol`` of ``seed`` in Lab, opened, then closed.

    The close bridges thin structure that shows through a translucent object (tile grout
    under a sunglass lens split its mask into three blobs on 2026-09-08) and specular
    highlights, so one object yields one blob.
    """
    d = np.linalg.norm(lab - seed[None, None, :], axis=2)
    m = (d < tol).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    if close_px > 0:
        k = np.ones((2 * close_px + 1, 2 * close_px + 1), np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, k)
    return m.astype(bool)


def video_tracks(
    v_frames: list[np.ndarray],
    seeds: list[np.ndarray],
    anchors: list[tuple[float, float] | None] | None = None,
    max_jump: list[tuple[float, float]] | None = None,
    start_frame: list[int] | None = None,
) -> np.ndarray:
    """Track each seed colour through the natural clip.

    Returns an array of shape (n_frames, n_objects, 2) with NaN where an object was not
    found.  Per object and frame, the blobs of its colour mask are ranked by
    ``colour distance + 0.02 * distance-to-previous-position``; the abstract position is
    never used, so the measurement cannot be biased toward passing.  ``max_jump`` (per
    object: a constant slop plus an allowance per natural frame since the object was last
    found, both in natural px) caps how far a track may move: a blob beyond it is not the
    object, and the frame is a gap.  Without the cap an occluded object's tracker latched
    onto whatever else carried its colour (G-21's tray, 2026-09-09) and read as a 450 px
    teleport of a static object.  ``start_frame`` (per object) is the first natural frame
    an object is looked for: a merge product seeded from the final plate is the colour of
    one of its parents, and looked for from frame 0 it locked onto that parent (O-17).
    """
    n_obj = len(seeds)
    h, w = v_frames[0].shape[:2]
    scale = min(h, w) / REF_SIDE
    min_area = max(16, int(round(MIN_BLOB_AREA * scale * scale)))
    out = np.full((len(v_frames), n_obj, 2), np.nan, dtype=np.float32)
    # frame 0 is anchored to where the plate put the object: a glass marble is a dark body
    # plus a highlight fragment, and the fragment 46 px away was taken over the body 10 px
    # away on 2026-09-09; an object that truly starts elsewhere still has no blob near
    prev: list[tuple[float, float] | None] = list(anchors) if anchors else [None] * n_obj
    ref_area: list[int] = [0] * n_obj  # the object's blob at its first found frame
    last_fi: list[int] = [0] * n_obj  # frame the object was last found (0 = the anchor)
    close_px = max(2, int(round(CLOSE_PX * scale)))
    for fi, f in enumerate(v_frames):
        lab = cv2.cvtColor(f, cv2.COLOR_BGR2LAB).astype(np.float32)
        for oi, seed in enumerate(seeds):
            if start_frame is not None and fi < start_frame[oi]:
                continue
            bl = blobs(colour_mask(lab, seed, close_px=close_px), f, min_area)
            best = None
            for bi, b in enumerate(bl):
                # an object does not grow many times over: a large muted region (G-21's grey
                # tray against teal felt) is not the object however close its colour reads
                if ref_area[oi] and b["area"] > MAX_GROWTH * ref_area[oi]:
                    continue
                dc = float(np.linalg.norm(b["lab"] - seed))
                dp = 0.0
                if prev[oi] is not None:
                    dp = float(np.hypot(b["centre"][0] - prev[oi][0], b["centre"][1] - prev[oi][1]))
                    if max_jump is not None:
                        slop, per_frame = max_jump[oi]
                        if dp > slop + per_frame * max(1, fi - last_fi[oi]):
                            continue
                cost = dc + CONTINUITY_W * dp / scale - 0.0005 * b["area"]
                if best is None or cost < best[0]:
                    best = (cost, bi)
            if best is not None:
                out[fi, oi] = bl[best[1]]["centre"]
                prev[oi] = bl[best[1]]["centre"]
                last_fi[oi] = fi
                if not ref_area[oi]:
                    ref_area[oi] = int(bl[best[1]]["area"])
    return out


def is_thin(a_frames: list[np.ndarray], track: Any) -> bool:
    """True when the abstract object is a line (a beam, a ray), not a blob."""
    ta = int(np.argmax(track.areas))
    m = abstract_state.mask_near(a_frames[ta], track.centroids[ta])
    if not m.any():
        return True
    ys, xs = np.nonzero(m)
    bw, bh = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
    return min(bw, bh) < THIN_MIN_SIDE or m.sum() / float(bw * bh) < THIN_FILL


def reseed_from_video(
    frame: np.ndarray, seed: np.ndarray, near: tuple[float, float], scale: float
) -> np.ndarray:
    """Re-read the object's colour from the clip's own first frame, if it is where the plate put it.

    A generative pass shifts an object's colour a little (Omni's polish moved O-15's ball
    43 Lab units from the plate's green on 2026-09-08, past the tracking tolerance).  When a
    blob of roughly the seed colour (within :data:`RESEED_TOL_LAB`) sits within
    :data:`PLATE_SEARCH_PX` of the plate position in frame 0, its median colour becomes the
    seed.  The position itself is not taken from this search -- ``frame0_px`` is still
    measured -- so the reseed cannot make a wrong start read as right.
    """
    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB).astype(np.float32)
    close_px = max(2, int(round(CLOSE_PX * scale)))
    min_area = max(16, int(round(MIN_BLOB_AREA * scale * scale)))

    def nearest(tol: float) -> tuple[float, np.ndarray, np.ndarray] | None:
        m = colour_mask(lab, seed, tol=tol, close_px=close_px)
        n, labels, stats, cents = cv2.connectedComponentsWithStats(m.astype(np.uint8), 8)
        best = None
        for i in range(1, n):
            if stats[i, cv2.CC_STAT_AREA] < min_area:
                continue
            d = float(np.hypot(cents[i][0] - near[0], cents[i][1] - near[1])) / scale
            if d <= PLATE_SEARCH_PX and (best is None or d < best[0]):
                best = (d, i)
        return None if best is None else (best[0], labels, np.asarray(best[1]))

    # the plate's own colour finds the object: keep it (a wider tolerance would let two
    # near-identical objects, O-17's clay discs, share one mask)
    if nearest(COLOUR_TOL_LAB) is not None:
        return seed
    for tol in RESEED_LADDER:
        hit = nearest(tol)
        if hit is not None:
            _, labels, idx = hit
            return np.median(lab[labels == int(idx)], axis=0)
    return seed


def plate_position(
    plate: np.ndarray, seed: np.ndarray, near: tuple[float, float], scale: float
) -> tuple[float, float]:
    """Where the plate actually put the object: its colour blob nearest the abstract start.

    The plate gate accepts an object up to 60 px from the abstract centroid, and that offset
    is a plate property, not motion error.  Falls back to ``near`` when no blob is found.
    """
    lab = cv2.cvtColor(plate, cv2.COLOR_BGR2LAB).astype(np.float32)
    bl = blobs(colour_mask(lab, seed, close_px=max(2, int(round(CLOSE_PX * scale)))), plate, 16)
    best = None
    for b in bl:
        d = float(np.hypot(b["centre"][0] - near[0], b["centre"][1] - near[1])) / scale
        if d <= PLATE_SEARCH_PX and (best is None or d < best[0]):
            best = (d, b["centre"])
    return best[1] if best else near


def fragment_of(track: Any, tracks: list[Any], scale: float) -> int | None:
    """The id of a live track this one was split off from, or None.

    The abstract tracker can split one object into two components (O-39's flag: a second
    red component born at frame 12, 10 px from the first).  A track born after frame 0
    within :data:`FRAGMENT_PX` of a track that is already alive is that object's fragment,
    not a new object.
    """
    if track.first_frame == 0:
        return None
    c = track.centroids[track.first_frame]
    for u in tracks:
        if u.track_id == track.track_id or u.first_frame >= track.first_frame:
            continue
        uc = u.centroids[track.first_frame]
        if uc is None:
            continue
        if float(np.hypot(c[0] - uc[0], c[1] - uc[1])) / scale < FRAGMENT_PX:
            return int(u.track_id)
    return None


def overlap_frames(a_frames: list[np.ndarray], tracks: list[Any]) -> dict[int, set[int]]:
    """Abstract frames in which each track is close enough to another to be one natural blob.

    Real objects are larger than their abstract discs (a plate gate tolerance of 60 px, a
    shadow, a rim), so two abstract objects whose centroids are within
    ``PROXIMITY_FACTOR`` x the sum of their equivalent radii are treated as touching.
    """
    out: dict[int, set[int]] = {t.track_id: set() for t in tracks}
    for ta in range(len(a_frames)):
        live = [t for t in tracks if t.centroids[ta] is not None]
        for i, t in enumerate(live):
            ri = float(np.sqrt(max(t.areas[ta], 1) / np.pi))
            for u in live[i + 1 :]:
                ru = float(np.sqrt(max(u.areas[ta], 1) / np.pi))
                d = float(np.hypot(*(np.subtract(t.centroids[ta], u.centroids[ta]))))
                if d < PROXIMITY_FACTOR * (ri + ru):
                    out[t.track_id].add(ta)
                    out[u.track_id].add(ta)
    return out


def exits_at_edge(track: Any, h: int, w: int) -> bool:
    """True when the abstract object's last position touches the frame edge (it left the frame)."""
    c = track.centroids[track.last_frame]
    r = float(np.sqrt(max(track.areas[track.last_frame], 1) / np.pi))
    return min(c[0], c[1], w - c[0], h - c[1]) < 1.5 * r


def end_colour_counts(
    v_frames: list[np.ndarray],
    vt: np.ndarray,
    tracks: list[Any],
    seeds: list[np.ndarray],
    n_a: int,
    scale: float,
) -> list[dict[str, Any]]:
    """How many object-sized blobs of each object colour the clip's last frame holds.

    The irregularity this catches is an ADDED or DUPLICATED object -- a third sunglass lens,
    a second pink marble, a disc that un-merged -- measured in the clip alone: blobs of the
    object's own colour, at least half the size the object had at its first found frame.
    Expected = abstract objects of that colour alive at the end; one that left through the
    frame edge may rest at the edge instead, so it is allowed, not required.
    """
    h, w = v_frames[0].shape[:2]
    last = v_frames[-1]
    lab = cv2.cvtColor(last, cv2.COLOR_BGR2LAB).astype(np.float32)
    close_px = max(2, int(round(CLOSE_PX * scale)))
    groups: list[list[int]] = []
    for i in range(len(tracks)):
        for g in groups:
            if float(np.linalg.norm(seeds[i] - seeds[g[0]])) < SAME_COLOUR_LAB:
                g.append(i)
                break
        else:
            groups.append([i])
    out = []
    for g in groups:
        seed = np.mean([seeds[i] for i in g], axis=0)
        # reference size: the object's blob at its first found frame
        ref = 0
        for i in g:
            for fi in range(len(v_frames)):
                if not np.isnan(vt[fi, i, 0]):
                    f_lab = cv2.cvtColor(v_frames[fi], cv2.COLOR_BGR2LAB).astype(np.float32)
                    bl = blobs(colour_mask(f_lab, seeds[i], close_px=close_px), v_frames[fi], 16)
                    near = [
                        b
                        for b in bl
                        if np.hypot(b["centre"][0] - vt[fi, i, 0], b["centre"][1] - vt[fi, i, 1])
                        < 5
                    ]
                    if near:
                        ref = max(ref, near[0]["area"])
                    break
        floor = max(int(0.5 * ref), 30)
        ceiling = int(MAX_GROWTH * ref) if ref else None
        bl = blobs(colour_mask(lab, seed, close_px=close_px), last, floor)
        if ceiling:
            bl = [b for b in bl if b["area"] <= ceiling]
        alive = [i for i in g if tracks[i].last_frame == n_a - 1]
        # a blob sitting where an object alive at the end was tracked is that object, even
        # when its settled colour drifted into this group (the merged clay disc read as a
        # leftover red disc on 2026-09-09)
        occupied = [vt[-1, i] for i in range(len(tracks)) if tracks[i].last_frame == n_a - 1]
        reach = PLATE_SEARCH_PX * scale
        bl = [
            b
            for b in bl
            if not any(
                not np.isnan(o[0])
                and np.hypot(b["centre"][0] - o[0], b["centre"][1] - o[1]) < reach
                for o in occupied
            )
            or any(
                not np.isnan(vt[-1, i, 0])
                and np.hypot(b["centre"][0] - vt[-1, i, 0], b["centre"][1] - vt[-1, i, 1]) < reach
                for i in alive
            )
        ]
        exiters = [
            i for i in g if tracks[i].last_frame < n_a - 1 and exits_at_edge(tracks[i], h, w)
        ]
        out.append(
            {
                "track_ids": [int(tracks[i].track_id) for i in g],
                "expected": len(alive),
                "allowed": len(alive) + len(exiters),
                "found": len(bl),
                "ref_area": int(ref),
            }
        )
    return out


def gate(
    video: Path,
    abstract_dir: Path,
    plates_dir: Path,
    hold_frames: int = 16,
    ignore_tracks: set[int] | None = None,
) -> TrackReport:
    """Gate one natural clip's motion against its abstract source.

    Args:
        video: The natural clip (any fps / size; resized to the abstract's).
        abstract_dir: Abstract item dir with ``ground_truth.mp4``.
        plates_dir: Directory with ``plate_first.png`` (and ``plate_final.png`` when an
            object is born mid-clip, e.g. a merge product).
        hold_frames: Abstract-fps frames of hold appended to the guide after the abstract
            clip; the natural clip is assumed to span abstract + hold.

    Returns:
        The report.
    """
    a_frames, _ = abstract_state.read_frames(abstract_dir / "ground_truth.mp4")
    v_frames, _ = abstract_state.read_frames(video)
    h, w = a_frames[0].shape[:2]
    scale = min(h, w) / REF_SIDE
    v_frames = [
        cv2.resize(f, (w, h), interpolation=cv2.INTER_AREA) if f.shape[:2] != (h, w) else f
        for f in v_frames
    ]
    ground_path = plates_dir / "plate_ground.png"
    if not ground_path.exists():
        ground_path = plates_dir / "plate_bg.png"
    ground = cv2.imread(str(ground_path))
    first_plate = cv2.imread(str(plates_dir / "plate_first.png"))
    if first_plate is None:
        raise FileNotFoundError(f"need plate_first.png in {plates_dir}")
    del ground_path
    if ground is not None and ground.shape[:2] != (h, w):
        ground = cv2.resize(ground, (w, h), interpolation=cv2.INTER_AREA)
    if first_plate.shape[:2] != (h, w):
        first_plate = cv2.resize(first_plate, (w, h), interpolation=cv2.INTER_AREA)

    ignore = ignore_tracks or set()
    tracks = [
        t
        for t in abstract_state.track_objects(a_frames)
        if max(t.areas) >= MIN_TRACK_AREA
        and t.last_frame - t.first_frame >= MIN_TRACK_FRAMES
        and t.track_id not in ignore  # annotations the staging removes on purpose
    ]
    n_a = len(a_frames)
    guide_len = n_a + hold_frames
    # natural-clip index for each abstract frame (and for the end of the hold)
    n_v = len(v_frames)
    v_index = [
        min(n_v - 1, int(round(ta / max(guide_len - 1, 1) * (n_v - 1)))) for ta in range(n_a)
    ]

    final_plate = cv2.imread(str(plates_dir / "plate_final.png"))
    if final_plate is not None and final_plate.shape[:2] != (h, w):
        final_plate = cv2.resize(final_plate, (w, h), interpolation=cv2.INTER_AREA)
    # seeds: an object alive at frame 0 takes its colour from the first plate; one born later
    # and alive at the end (a merge product) from the final plate; anything else is transient
    measurable = []
    seeds = []
    plate_pos: list[tuple[float, float] | None] = []
    skipped: list[dict[str, Any]] = []
    colour_shift: dict[int, float] = {}
    for t in tracks:
        if is_thin(a_frames, t):
            skipped.append({"track_id": t.track_id, "why": "thin (line-like) object"})
            continue
        parent = fragment_of(t, tracks, scale)
        if parent is not None:
            skipped.append({"track_id": t.track_id, "why": f"fragment of object {parent}"})
            continue
        if t.first_frame == 0:
            m = abstract_state.mask_near(a_frames[0], t.centroids[0])
            seed, separable = seed_colour(first_plate, m, ground)
            if not separable:
                skipped.append(
                    {"track_id": t.track_id, "why": "not separable from its ground by colour"}
                )
                continue
            p0 = plate_position(first_plate, seed, t.centroids[0], scale)
            reseeded = reseed_from_video(v_frames[0], seed, p0, scale)
            colour_shift[t.track_id] = float(np.linalg.norm(reseeded - seed))
            seeds.append(reseeded)
            plate_pos.append(p0)
            measurable.append(t)
        elif t.last_frame == n_a - 1 and final_plate is not None:
            m = abstract_state.mask_near(a_frames[n_a - 1], t.centroids[n_a - 1])
            seed, separable = seed_colour(final_plate, m, ground)
            if not separable:
                skipped.append(
                    {"track_id": t.track_id, "why": "not separable from its ground by colour"}
                )
                continue
            seeds.append(seed)
            plate_pos.append(None)
            measurable.append(t)
        else:
            skipped.append({"track_id": t.track_id, "why": "transient (not alive at either end)"})

    # objects that share a colour cannot be told apart by colour (O-39's 88 identical
    # markers): they are the object gate's business, not this one's
    def solid(t: Any) -> np.ndarray:
        amax = max(t.areas)
        return np.array(
            [c is not None and a >= SLIVER_FRAC * amax for c, a in zip(t.centroids, t.areas)]
        )

    keep = []
    for i, t in enumerate(measurable):
        # two objects compete only while both are solidly present: a disc and the merged
        # disc it becomes share a colour but never a frame that is measured
        twins = [
            u.track_id
            for j, u in enumerate(measurable)
            if j != i
            and float(np.linalg.norm(seeds[i] - seeds[j])) < SAME_COLOUR_LAB
            and bool((solid(t) & solid(u)).any())
        ]
        if twins:
            skipped.append(
                {
                    "track_id": t.track_id,
                    "why": f"shares its colour with {len(twins)} other object(s); not separable",
                }
            )
        else:
            keep.append(i)
    tracks = [measurable[i] for i in keep]
    seeds = [seeds[i] for i in keep]
    plate_pos = [plate_pos[i] for i in keep]
    # only an object alive at frame 0 has a plate anchor: a merge product (O-17) or an
    # object re-emerging from under an occluder (G-21) is born later, wherever it is
    plate_pos = [p if t.first_frame == 0 else None for p, t in zip(plate_pos, tracks)]
    overlaps = overlap_frames(a_frames, tracks)

    # jump cap per object: a constant re-acquisition slop plus 4x the abstract's peak speed
    # per natural frame since the object was last found (converted over the non-hold part
    # of the clip).  The allowance of a STATIC object therefore never grows with the gap --
    # a per-frame floor let G-21's occluded object be 'found' 360 px away after a 6-frame
    # gap -- while a mover occluded for a while is re-acquired wherever its speed allows.
    # Frame 0 is measured from the plate anchor with the same slop.
    n_main = max(2, n_v - hold_frames)
    rate = (n_a - 1) / (n_main - 1)
    max_jump = []
    for t in tracks:
        # peak over the object's clean frames: an object emerging from under an occluder
        # has a visible-centroid 'motion' in the abstract that is not motion (G-21)
        amax = max(t.areas)
        a_pts = np.array(
            [
                c
                if c is not None
                and t.areas[ta] >= SLIVER_FRAC * amax
                and ta not in overlaps[t.track_id]
                else (np.nan, np.nan)
                for ta, c in enumerate(t.centroids)
            ],
            dtype=np.float32,
        )
        peak = max_speed(a_pts / scale)  # REF px per abstract frame
        max_jump.append((JUMP_SLOP_PX * scale, JUMP_FACTOR * peak * rate * scale))
    # a late-born object is looked for from a little before its abstract birth (a fifth of
    # the clip of timing slack), never from frame 0
    slack = int(0.2 * n_main)
    starts = [0 if t.first_frame == 0 else max(0, v_index[t.first_frame] - slack) for t in tracks]
    vt = video_tracks(v_frames, seeds, plate_pos, max_jump, starts)
    end_counts = end_colour_counts(v_frames, vt, tracks, seeds, n_a, scale)
    reports = []
    all_ok = True
    for oi, t in enumerate(tracks):
        a_xy = np.array(
            [c if c is not None else (np.nan, np.nan) for c in t.centroids], dtype=np.float32
        )
        v_on_a = np.array([vt[v_index[ta], oi] for ta in range(n_a)], dtype=np.float32)
        live = ~np.isnan(a_xy[:, 0])
        clean = live.copy()
        for ta in overlaps[t.track_id]:
            clean[ta] = False
        amax = max(t.areas)
        for ta in range(n_a):
            if live[ta] and t.areas[ta] < SLIVER_FRAC * amax:
                clean[ta] = False
        found = ~np.isnan(v_on_a[:, 0]) & clean
        if clean.any():
            found_frac = float(found.sum() / clean.sum())
        else:
            # every live frame overlaps another object (a star sticker on its mat, G-8):
            # position error is unmeasurable, presence is judged over the live frames
            found_frac = float((~np.isnan(v_on_a[:, 0]) & live).sum() / max(live.sum(), 1))
        # position error is RELATIVE to where the plate put the object: the plate gate
        # tolerates a 60 px offset and that offset must not read as motion error
        p0 = plate_pos[oi]
        if p0 is not None:
            a_rel = a_xy - a_xy[0]
            v_rel = v_on_a - np.array(p0, dtype=np.float32)
        else:
            a_rel, v_rel = a_xy, v_on_a
        err = np.hypot(*(a_rel[found] - v_rel[found]).T) / scale if found.any() else np.array([])
        mean_px = float(err.mean()) if err.size else float("inf")
        max_px = float(err.max()) if err.size else float("inf")
        # frame 0: where the clip's own first frame puts the object vs the plate/abstract start
        # frame 0 (objects alive at the start only): the first of the clip's first three
        # frames in which the object is found, vs the abstract start
        frame0_px = float("nan")
        if t.first_frame == 0 and p0 is not None:
            frame0_px = float("inf")
            for fi in range(min(3, n_v)):
                if not np.isnan(vt[fi, oi, 0]):
                    frame0_px = float(np.hypot(*(vt[fi, oi] - np.array(p0))) / scale)
                    break
        # end (objects alive at the abstract's last frame only): the clip's last frame vs
        # the abstract end; an object absorbed by a merge is judged through the merge product
        # end: absolute vs the abstract end (the final plate is built there), or relative to
        # the plate start for a composite that carries its plate offset -- the smaller
        end_px = float("nan")
        hold_drift_px = float("nan")
        settle_px = float("nan")
        if t.last_frame == n_a - 1:
            v_end = vt[-1, oi]
            v_te = vt[v_index[n_a - 1], oi]
            if not np.isnan(v_end[0]) and not np.isnan(v_te[0]):
                hold_drift_px = float(np.hypot(*(v_end - v_te)) / scale)
            # settled: still over the clip's last SETTLE_FRAMES (a late arrival that comes to
            # rest is a timing deviation, an object still sliding at the last frame is not a
            # final state)
            tail = vt[max(0, n_v - SETTLE_FRAMES) :, oi]
            tail_ok = ~np.isnan(tail[:, 0])
            if tail_ok.sum() >= 2:
                pts = tail[tail_ok]
                settle_px = float(np.hypot(*(pts.max(axis=0) - pts.min(axis=0))) / scale)
            if np.isnan(v_end[0]):
                end_px = float("inf")
            else:
                end_px = float(np.hypot(*(v_end - a_xy[n_a - 1])) / scale)
                if p0 is not None:
                    rel = float(
                        np.hypot(*((v_end - np.array(p0)) - (a_xy[n_a - 1] - a_xy[0]))) / scale
                    )
                    end_px = min(end_px, rel)
        # flips: identical logic on both tracks, abstract timeline, in REF_SIDE px
        # trajectory measurements use only the frames where the abstract object is cleanly
        # visible (alive, not a sliver, not overlapping another object) AND the natural
        # track is not sitting on another object's track: an occluded object's tracker
        # wanders to other blobs (G-21's tray), and two touching same-hue discs become one
        # blob whose centroid is neither disc (O-17).  Frames outside that set are masked
        # to NaN so gaps stay gaps.
        merged = np.zeros(n_a, dtype=bool)
        for oj in range(len(tracks)):
            if oj == oi:
                continue
            dd = np.hypot(*(v_on_a - vt[[v_index[ta] for ta in range(n_a)], oj]).T) / scale
            # only while the other object is alive in the abstract: an object that goes
            # under an occluder and comes out again is two abstract tracks of one natural
            # object, and their natural tracks coincide by construction (G-21)
            alive_j = np.array([c is not None for c in tracks[oj].centroids], dtype=bool)
            merged |= ~np.isnan(dd) & (dd < MERGE_PX) & alive_j
        meas = clean & ~merged
        a_m = np.where(meas[:, None], a_xy, np.nan)
        v_m = np.where(meas[:, None], v_on_a, np.nan)
        ar_m = np.where(meas[:, None], a_rel, np.nan)
        vr_m = np.where(meas[:, None], v_rel, np.nan)
        seg = slice(t.first_frame, t.last_frame + 1)
        fa = count_flips(a_m[seg] / scale)
        fv = count_flips(v_m[seg] / scale)
        # the natural path continues through the hold: a late arrival reaches the abstract
        # end waypoint after the abstract timeline ends (G-24, 2026-09-09)
        hold_v = vt[v_index[n_a - 1] + 1 :, oi]
        hold_rel = hold_v - (np.array(p0, dtype=np.float32) if p0 is not None else 0.0)
        v_for_wp = np.vstack([vr_m[seg], hold_rel]) if t.last_frame == n_a - 1 else vr_m[seg]
        w_hit, w_tot, w_miss = waypoint_hits(ar_m[seg] / scale, v_for_wp / scale, WAYPOINT_R)
        a_speed = max_speed(a_m[seg] / scale)
        speed_ratio = max_speed(v_m[seg] / scale) / max(a_speed, SPEED_FLOOR_PX)
        # moving = the abstract path is longer than STATIC_PATH_PX; a slow slide (G-8's
        # parcel, ~1 px/frame over 170 frames) is a mover, a drawn-still object is not
        am_ok = ~np.isnan(a_m[seg][:, 0])
        a_path = (
            float(np.hypot(*np.diff(a_m[seg][am_ok], axis=0).T).sum() / scale)
            if am_ok.sum() >= 2
            else 0.0
        )
        a_moving = a_path >= STATIC_PATH_PX
        # an object the abstract keeps still may wander a little in the clip, never far:
        # its largest position error over the measured frames
        static_drift_px = float("nan")
        both = ~np.isnan(vr_m[:, 0]) & ~np.isnan(ar_m[:, 0])
        if not a_moving and both.any():
            static_drift_px = float(np.hypot(*(vr_m[both] - ar_m[both]).T).max() / scale)
        reasons = []
        if found_frac < BARS["found_frac"]:
            reasons.append(f"found in {found_frac:.0%} of abstract frames")
        if mean_px > BARS["mean_px"]:
            reasons.append(f"mean error {mean_px:.0f} px")
        if max_px > BARS["max_px"]:
            reasons.append(f"max error {max_px:.0f} px")
        if not np.isnan(frame0_px) and frame0_px > BARS["frame0_px"]:
            reasons.append(f"frame 0 is {frame0_px:.0f} px from the plate")
        if not np.isnan(end_px) and end_px > BARS["end_px"]:
            reasons.append(f"end is {end_px:.0f} px from target")
        if abs(fa - fv) > BARS["flip_tol"]:
            reasons.append(f"{fv} reversals vs {fa} in the abstract")
        shift = colour_shift.get(t.track_id, 0.0)
        if shift > BARS["colour_shift_lab"]:
            reasons.append(f"colour {shift:.0f} Lab from the plate")
        ok = not reasons
        all_ok &= ok
        reports.append(
            ObjectReport(
                track_id=t.track_id,
                seed_bgr=[round(float(x), 1) for x in t.bgr],
                abstract_frames=int(live.sum()),
                found_frac=round(found_frac, 3),
                mean_px=round(mean_px, 1),
                max_px=round(max_px, 1),
                frame0_px=None if np.isnan(frame0_px) else round(frame0_px, 1),
                end_px=None if np.isnan(end_px) else round(end_px, 1),
                flips_abstract=fa,
                flips_video=fv,
                colour_shift_lab=round(shift, 1),
                hold_drift_px=None if np.isnan(hold_drift_px) else round(hold_drift_px, 1),
                waypoints_hit=w_hit,
                waypoints=w_tot,
                waypoint_miss_px=[round(x, 1) if np.isfinite(x) else -1.0 for x in w_miss],
                speed_ratio=round(speed_ratio, 2),
                moving=bool(a_moving),
                static_drift_px=None if np.isnan(static_drift_px) else round(static_drift_px, 1),
                settle_px=None if np.isnan(settle_px) else round(settle_px, 1),
                path=[
                    None
                    if np.isnan(v_on_a[ta, 0])
                    else [
                        round(float(v_on_a[ta, 0]) / scale, 1),
                        round(float(v_on_a[ta, 1]) / scale, 1),
                    ]
                    for ta in range(n_a)
                ],
                path_abstract=[
                    None
                    if np.isnan(a_xy[ta, 0])
                    else [
                        round(float(a_xy[ta, 0]) / scale, 1),
                        round(float(a_xy[ta, 1]) / scale, 1),
                    ]
                    for ta in range(n_a)
                ],
                ok=ok,
                reasons=reasons,
            )
        )
    return TrackReport(
        video=str(video),
        abstract=str(abstract_dir),
        hold_frames=hold_frames,
        ok=all_ok and bool(reports),
        objects=[r.to_dict() for r in reports],
        skipped=skipped,
        bars=dict(BARS),
        end_counts=end_counts,
    )


def _fmt(v: float | None) -> str:
    return "   n/a" if v is None else f"{v:6.1f}"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", required=True, type=Path)
    parser.add_argument("--abstract", required=True, type=Path)
    parser.add_argument("--plates", required=True, type=Path)
    parser.add_argument("--hold-frames", type=int, default=16)
    parser.add_argument("--out", type=Path, default=None, help="write the report JSON here")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args(argv)
    rep = gate(args.video, args.abstract, args.plates, args.hold_frames)
    if args.out:
        args.out.write_text(json.dumps(rep.to_dict(), indent=1))
    print(f"{rep.verdict}  {args.video}")
    for o in rep.objects:
        why = "ok" if o["ok"] else "; ".join(o["reasons"])
        print(
            f"  obj {o['track_id']}: found {o['found_frac']:.0%}  mean {o['mean_px']:6.1f}  "
            f"max {o['max_px']:6.1f}  f0 {_fmt(o['frame0_px'])}  end {_fmt(o['end_px'])}  "
            f"flips {o['flips_video']}/{o['flips_abstract']}  {why}"
        )
    for sk in rep.skipped:
        print(f"  obj {sk['track_id']}: skipped -- {sk['why']}")
    return 0 if rep.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
