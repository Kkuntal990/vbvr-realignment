#!/usr/bin/env python3
"""Read the abstract VBVR clip as *state*: per-frame object masks, tracks, and the static plate.

Every VBVR abstract clip is flat saturated shapes on a white or grey field with grey or
black static structure (grid lines, maze walls, an interface line).  That makes the clip
itself a clean, free source of exactly the things a controlled natural video needs and a
generative editor cannot be trusted to keep:

* **which pixels are objects** -- saturation above a floor, value above a floor;
* **how many objects there are in every frame** -- connected components of that mask;
* **where each one is and how it moves** -- centroid tracks matched frame to frame by hue
  and proximity;
* **which objects appear or vanish, and when** -- components with no match at frame 0 or
  no match at frame t;
* **what never moves** -- everything else.

Measured on the five smoke families (2026-09-05): the saturation mask finds 6/1/2/3/6
components at frame 0 for G-12/O-15/O-17/O-18/O-39 -- every object, no grid line, no maze
wall, no interface line.

Downstream, this state does three jobs: it drives the deterministic compositor (objects
are moved as sprites along these tracks); it is the *expected layout* the object gate
checks every generated frame against; and it hands the plate editor an exact list of the
elements to substitute, VIPE-style, one by one.
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

logger = logging.getLogger(__name__)

SAT_MIN = 60
VAL_MIN = 60
MIN_AREA = 12  # px; anything smaller is antialiasing debris
MATCH_MAX_DIST = 220.0  # px; a moving object never jumps further than this in one frame set
HUE_TOL = 18  # degrees on OpenCV's 0-180 scale
HUE_BIN_DEG = 15  # hue histogram bin width for splitting multi-colour components
SPLIT_MIN_AREA = 60  # px; a hue mode smaller than this is antialiasing, not an object
PEAK_MIN_SEP = 8.0  # degrees (0-180 scale); hue peaks closer than this are one colour
STATIC_TOL = 10.0  # px; a static object's centroid jitter across frames
STATIC_MIN_FRAMES = 4  # frames a track must sit still before it is treated as static


@dataclass
class Component:
    """One connected blob of object pixels in one frame."""

    label: int
    area: int
    centroid: tuple[float, float]
    bbox: tuple[int, int, int, int]  # x, y, w, h
    hue: float
    bgr: tuple[float, float, float]

    def to_dict(self) -> dict[str, Any]:
        """Return the component as a JSON-serialisable mapping."""
        return asdict(self)


@dataclass
class Track:
    """One object followed through the clip, or None where it is absent."""

    track_id: int
    hue: float
    bgr: tuple[float, float, float]
    first_frame: int
    last_frame: int
    centroids: list[tuple[float, float] | None] = field(default_factory=list)
    areas: list[int] = field(default_factory=list)

    @property
    def present_at_start(self) -> bool:
        """True when the object exists in frame 0."""
        return self.first_frame == 0

    def to_dict(self) -> dict[str, Any]:
        """Return the track as a JSON-serialisable mapping."""
        return asdict(self)


@dataclass
class AbstractState:
    """Everything recovered from one abstract clip."""

    path: str
    width: int
    height: int
    fps: float
    n_frames: int
    tracks: list[Track]
    static_fraction: float

    def to_dict(self) -> dict[str, Any]:
        """Return the state as a JSON-serialisable mapping (tracks included)."""
        d = asdict(self)
        return d

    def counts_per_frame(self) -> list[int]:
        """Return how many objects are present in each frame."""
        return [
            sum(1 for t in self.tracks if t.centroids[i] is not None) for i in range(self.n_frames)
        ]


def read_frames(path: Path) -> tuple[list[np.ndarray], float]:
    """Decode a clip to BGR frames.

    Args:
        path: Video file.

    Returns:
        Frames and the frame rate.

    Raises:
        ValueError: If nothing could be decoded.
    """
    capture = cv2.VideoCapture(str(path))
    fps = capture.get(cv2.CAP_PROP_FPS) or 16.0
    frames: list[np.ndarray] = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    if not frames:
        raise ValueError(f"no frames in {path}")
    return frames, float(fps)


def object_mask(frame: np.ndarray) -> np.ndarray:
    """Return the boolean mask of saturated (object) pixels.

    Args:
        frame: BGR frame.

    Returns:
        Boolean mask, True on objects.
    """
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    # No morphological open here: a 3x3 open erases 1-2 px lines, and O-18's refracted ray
    # IS a 1-2 px line. Specks are dropped downstream by MIN_AREA on components instead.
    return (hsv[..., 1] > SAT_MIN) & (hsv[..., 2] > VAL_MIN)


def split_components(
    frame: np.ndarray, mask: np.ndarray | None = None
) -> list[tuple[Component, np.ndarray]]:
    """Split the object mask into connected components, splitting multi-colour ones by hue.

    Two touching objects of different colours -- an agent standing on its start pad, an
    arrow drawn against a ball -- must be two components, or one inherits the other's sprite
    and track.  Connectivity is found on the whole mask first; a component is then split
    only when it contains two or more *substantial* hue modes (each at least
    :data:`SPLIT_MIN_AREA` px), and every pixel goes to its nearest mode -- so antialiased
    edge pixels never become slivers of their own.

    Args:
        frame: BGR frame.
        mask: Precomputed object mask, or None to compute it.

    Returns:
        ``(component, mask)`` pairs for components larger than :data:`MIN_AREA`, largest first.
    """
    m = object_mask(frame) if mask is None else mask
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    hue = hsv[..., 0].astype(int)
    n, labels = cv2.connectedComponents(m.astype(np.uint8), connectivity=8)
    out: list[tuple[Component, np.ndarray]] = []
    next_label = 1
    for k in range(1, n):
        region = labels == k
        if int(region.sum()) < MIN_AREA:
            continue
        # Hue peaks: 3-degree bins, a peak is a local maximum with at least SPLIT_MIN_AREA
        # pixels, and peaks closer than PEAK_MIN_SEP degrees are one colour (antialiasing
        # spreads a flat colour by a few degrees; red at 0 and orange at 19 stay distinct).
        fine = np.bincount((hue[region] // 3) % 60, minlength=60).astype(float)
        smooth = fine + np.roll(fine, 1) + np.roll(fine, -1)
        peaks = [
            i
            for i in range(60)
            if smooth[i] >= SPLIT_MIN_AREA
            and smooth[i] >= smooth[(i - 1) % 60]
            and smooth[i] >= smooth[(i + 1) % 60]
            and smooth[i] > smooth[(i - 2) % 60]
            and smooth[i] > smooth[(i + 2) % 60]
        ]
        peaks.sort(key=lambda i: -smooth[i])
        merged: list[list[float]] = []
        for i in peaks:
            deg = i * 3 + 1.5
            if not any(
                min(abs(deg - grp[0]), 180 - abs(deg - grp[0])) < PEAK_MIN_SEP for grp in merged
            ):
                merged.append([deg])
        if len(merged) <= 1:
            parts = [region]
        else:
            centres = [grp[0] for grp in merged]
            ys, xs = np.nonzero(region)
            px_hue = hue[ys, xs]
            dists = np.stack(
                [np.minimum(np.abs(px_hue - c), 180 - np.abs(px_hue - c)) for c in centres]
            )
            owner = np.argmin(dists, axis=0)
            parts = []
            for j in range(len(centres)):
                sub = np.zeros_like(region)
                sub[ys[owner == j], xs[owner == j]] = True
                # a split part may itself be disconnected (agent + same-hue diamond); keep
                # each connected piece separately
                nn, sub_labels = cv2.connectedComponents(sub.astype(np.uint8), connectivity=8)
                for q in range(1, nn):
                    piece = sub_labels == q
                    if int(piece.sum()) >= MIN_AREA:
                        parts.append(piece)
        for piece in parts:
            ys, xs = np.nonzero(piece)
            area = int(len(xs))
            med_hue = float(np.median(hue[piece]))
            bgr = tuple(float(v) for v in frame[piece].reshape(-1, 3).mean(0))
            x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())
            out.append(
                (
                    Component(
                        next_label,
                        area,
                        (float(xs.mean()), float(ys.mean())),
                        (x0, y0, x1 - x0 + 1, y1 - y0 + 1),
                        med_hue,
                        bgr,  # type: ignore[arg-type]
                    ),
                    piece,
                )
            )
            next_label += 1
    out.sort(key=lambda c: -c[0].area)
    return out


def components(frame: np.ndarray, mask: np.ndarray | None = None) -> list[Component]:
    """Split the object mask into components (see :func:`split_components`), without masks.

    Args:
        frame: BGR frame.
        mask: Precomputed object mask, or None to compute it.

    Returns:
        Components larger than :data:`MIN_AREA`, largest first.
    """
    return [c for c, _ in split_components(frame, mask)]


def mask_near(
    frame: np.ndarray,
    centroid: tuple[float, float],
    near_px: float = 14.0,
    splits: list[tuple[Component, np.ndarray]] | None = None,
) -> np.ndarray:
    """Mask of the hue-split component whose centroid is nearest ``centroid``, else empty.

    The abstract clip's tracks are built from these very components, so a track's centroid
    lands on its own component's centroid to sub-pixel accuracy; ``near_px`` only absorbs
    codec jitter. Two touching objects of different colours are different components here,
    which is the whole reason this exists.

    Args:
        frame: Abstract BGR frame.
        centroid: The track's centroid in this frame.
        near_px: Maximum centroid distance to accept.
        splits: Precomputed ``split_components(frame)``; computing it per call is what makes
            a 90-track maze take minutes, so callers loop over frames once and pass it.

    Returns:
        Boolean mask (all-False when nothing is within reach).
    """
    best, best_d = None, float("inf")
    for comp, piece in splits if splits is not None else split_components(frame):
        d = float(np.hypot(comp.centroid[0] - centroid[0], comp.centroid[1] - centroid[1]))
        if d < best_d:
            best, best_d = piece, d
    if best is None or best_d > near_px:
        return np.zeros(frame.shape[:2], bool)
    return best


def hue_distance(a: float, b: float) -> float:
    """Circular hue distance on OpenCV's 0-180 scale.

    Args:
        a: First hue.
        b: Second hue.

    Returns:
        Distance in [0, 90].
    """
    d = abs(a - b) % 180.0
    return min(d, 180.0 - d)


def track_objects(frames: list[np.ndarray]) -> list[Track]:
    """Follow every object through the clip by hue and proximity.

    Greedy per-frame assignment: each live track claims the nearest same-hue component
    within :data:`MATCH_MAX_DIST`; unclaimed components start new tracks (an object
    appearing); tracks with no claim are absent that frame (an object vanishing, or two
    objects merging into one component).

    Args:
        frames: BGR frames.

    Returns:
        All tracks, in order of first appearance.
    """
    tracks: list[Track] = []
    n = len(frames)
    for i, frame in enumerate(frames):
        comps = components(frame)
        claimed: set[int] = set()
        live = [t for t in tracks if t.centroids and t.centroids[-1] is not None]

        def _has_moved(track: Track) -> bool:
            pts = [c for c in track.centroids if c is not None]
            return bool(pts) and any(
                np.hypot(c[0] - pts[0][0], c[1] - pts[0][1]) > STATIC_TOL for c in pts
            )

        # Movers claim first: when a static object vanishes under a same-hue mover, the
        # mover must keep its identity and the static track must end, not the reverse.
        live.sort(key=lambda track: (not _has_moved(track), track.track_id))
        for t in live:
            best, best_d = None, float("inf")
            prev = t.centroids[-1]
            assert prev is not None
            for j, c in enumerate(comps):
                if j in claimed or hue_distance(c.hue, t.hue) > HUE_TOL:
                    continue
                d = float(np.hypot(c.centroid[0] - prev[0], c.centroid[1] - prev[1]))
                if d < best_d:
                    best, best_d = j, d
            # A track that has not moved so far is a static object; it may only continue at
            # (almost) the same spot, so a same-hue mover passing by cannot steal its identity.
            origin = next((c for c in t.centroids if c is not None), prev)
            seen = [c for c in t.centroids if c is not None]
            moved_so_far = any(
                np.hypot(c[0] - origin[0], c[1] - origin[1]) > STATIC_TOL for c in seen
            )
            # Only a track observed for several frames without moving is "static"; at its
            # first frames every object is still un-moved, and a mover must be free to move.
            is_static = len(seen) >= STATIC_MIN_FRAMES and not moved_so_far
            # A static object keeps its spot if anything of its hue is still there; only if
            # its spot is now EMPTY may it be the thing that just started moving.
            if is_static and best is not None and best_d > STATIC_TOL:
                still_there = any(
                    j not in claimed
                    and hue_distance(c.hue, t.hue) <= HUE_TOL
                    and np.hypot(c.centroid[0] - prev[0], c.centroid[1] - prev[1]) <= STATIC_TOL
                    for j, c in enumerate(comps)
                )
                if still_there:
                    best = None
            if best is not None and best_d <= MATCH_MAX_DIST:
                claimed.add(best)
                t.centroids.append(comps[best].centroid)
                t.areas.append(comps[best].area)
                t.last_frame = i
            else:
                t.centroids.append(None)
                t.areas.append(0)
        for t in tracks:
            if t not in live:
                t.centroids.append(None)
                t.areas.append(0)
        for j, c in enumerate(comps):
            if j in claimed:
                continue
            t = Track(len(tracks), c.hue, c.bgr, i, i)
            t.centroids = [None] * i + [c.centroid]
            t.areas = [0] * i + [c.area]
            tracks.append(t)
    for t in tracks:
        while len(t.centroids) < n:
            t.centroids.append(None)
            t.areas.append(0)
    return tracks


def analyse(path: Path) -> AbstractState:
    """Recover the full state of an abstract clip.

    Args:
        path: The abstract ``ground_truth.mp4``.

    Returns:
        The state.
    """
    frames, fps = read_frames(path)
    tracks = track_objects(frames)
    dyn = np.zeros(frames[0].shape[:2], bool)
    for f in frames[1:]:
        dyn |= np.abs(f.astype(int) - frames[0].astype(int)).sum(-1) > 60
    return AbstractState(
        path=str(path),
        width=frames[0].shape[1],
        height=frames[0].shape[0],
        fps=fps,
        n_frames=len(frames),
        tracks=tracks,
        static_fraction=float(1.0 - dyn.mean()),
    )


def background_source(frame0: np.ndarray, dilate_px: int = 6) -> np.ndarray:
    """Return frame 0 with every object painted over by its surroundings.

    The plate editor is handed this so the *background* plate has no objects in it at all,
    which is what lets objects be composited on top later without ghosts.

    Args:
        frame0: BGR first frame.
        dilate_px: How far to grow the object mask before inpainting.

    Returns:
        BGR image with objects removed.
    """
    mask = object_mask(frame0).astype(np.uint8)
    if dilate_px:
        mask = cv2.dilate(mask, np.ones((2 * dilate_px + 1, 2 * dilate_px + 1), np.uint8))
    return cv2.inpaint(frame0, mask, 5, cv2.INPAINT_TELEA)


def dynamic_union(frames: list[np.ndarray], threshold: int = 60) -> np.ndarray:
    """Return the union of every pixel that ever differs from frame 0 or is an object in it.

    Args:
        frames: BGR frames.
        threshold: Per-pixel absolute BGR sum difference to count as changed.

    Returns:
        Boolean mask of the whole "motion tube" plus initial object footprints.
    """
    union = object_mask(frames[0]).copy()
    for f in frames[1:]:
        union |= np.abs(f.astype(int) - frames[0].astype(int)).sum(-1) > threshold
    return union


def main(argv: list[str] | None = None) -> int:
    """Print a per-clip summary for the given abstract clips.

    Args:
        argv: Paths to abstract clips, or None to read ``sys.argv``.

    Returns:
        Process exit code.
    """
    import sys  # noqa: PLC0415

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    paths = [Path(p) for p in (argv if argv is not None else sys.argv[1:])]
    for p in paths:
        state = analyse(p)
        counts = state.counts_per_frame()
        starters = sum(1 for t in state.tracks if t.present_at_start)
        appear = [t for t in state.tracks if not t.present_at_start]
        vanish = [t for t in state.tracks if t.last_frame < state.n_frames - 1]
        print(
            f"{p.parents[2].name}: {state.n_frames}f @ {state.fps:.0f}fps  "
            f"tracks={len(state.tracks)} at_start={starters} appear={len(appear)} "
            f"vanish={len(vanish)}  "
            f"counts first/last={counts[0]}/{counts[-1]}  static={state.static_fraction:.3f}"
        )
        out = p.parent / "abstract_state.json"
        out.write_text(json.dumps(state.to_dict(), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
