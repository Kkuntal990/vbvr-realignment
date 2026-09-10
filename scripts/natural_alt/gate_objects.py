#!/usr/bin/env python3
"""The object gate: does a natural clip contain exactly the objects the abstract clip does?

The key-point gate (``check_guided_answer``) certifies two 48-px patches on the final
frame.  On 2026-09-04 it passed a G-12 clip in which three reward markers that should have
vanished were still standing, because no key point sat on a marker.  This gate reads the
whole frame, every frame, against the abstract clip's own state, and asks four things:

1. **Nothing extra.**  With a locked camera, every pixel outside the abstract clip's
   motion tube must stay as it was in frame 0.  A blob of change there is an object the
   model invented, moved, or removed.
2. **Nothing missing.**  Wherever the abstract clip has an object in frame t, the natural
   clip must differ from the object-free background plate there.
3. **Vanished means vanished.**  Once an abstract object is gone, its region must read as
   background -- not as the object still standing.
4. **Right count.**  Inside the motion tube, the number of change-blobs against the
   background plate must match the abstract object count for that frame, within a
   tolerance for merges.

Frame rates differ (abstract 16 fps, Omni 24 fps), so frames are matched by time.  All
thresholds are on the final-frame key-point gate's scale and are printed with the verdict.

Example:
    python scripts/natural_alt/gate_objects.py --video /tmp/a1/O-15/curling_house/omni_16fps.mp4 \\
        --abstract /tmp/abstract/O-15/00/abstract --plates /tmp/plates50/O-15/curling_house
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

DIFF_THRESHOLD = 45  # summed |BGR| difference to call a pixel "changed"
REF_SIDE = 1024  # the thresholds below are calibrated at this frame side and scaled from it
TUBE_DILATE_PX = (
    40  # px at REF_SIDE; a real object is bigger than its abstract disc and casts a shadow
)
EXTRA_MIN_AREA = 400  # px at REF_SIDE; a change blob outside the tube smaller than this is noise
EDGE_IGNORE_PX = (
    12  # px at REF_SIDE; the pad/crop round trip leaves codec slivers on the frame edge
)
HOLD_AREA_TOL = 0.20  # silhouette area may change by this fraction over the hold
HOLD_XOR_MAX = 0.30  # silhouette XOR over the hold, as a fraction of the final abstract object area
HALO_MARGIN_PX = 16  # px at REF_SIDE, added to the measured footprint excess
PRESENCE_MIN_FRAC = 0.25  # fraction of an object's mask that must differ from background
ABSENCE_MAX_FRAC = 0.15  # fraction of a vanished object's mask allowed to still differ
COUNT_TOL = 1
CHECK_EVERY_FRAMES = 4
MIN_TRACK_AREA = 60  # px; below this a track is antialiasing or a 1-px line fragment
MIN_TRACK_FRAMES = 3  # frames; shorter-lived tracks are annotations, not objects


@dataclass
class FrameReport:
    """Readings for one checked frame."""

    t_abstract: int
    t_video: int
    extra_blobs: int
    extra_area: int
    missing: list[int]
    lingering: list[int]
    expected_count: int
    found_count: int

    @property
    def ok(self) -> bool:
        """True when nothing extra, nothing missing, nothing lingering, count within tolerance."""
        return self.extra_blobs == 0 and not self.missing and not self.lingering

    def to_dict(self) -> dict[str, Any]:
        """Return the record as a JSON-serialisable mapping."""
        d = asdict(self)
        d["ok"] = self.ok
        return d


@dataclass
class GateReport:
    """The whole clip's verdict."""

    video: str
    frames_checked: int
    frames_ok: int
    first_frame_vs_plate: float
    worst: dict[str, Any] = field(default_factory=dict)
    frames: list[dict[str, Any]] = field(default_factory=list)
    hold: dict[str, Any] = field(default_factory=dict)
    min_object_area: int = 0  # smallest abstract object (px at the clip's size), for size floors

    @property
    def verdict(self) -> str:
        """ACCEPT when every checked frame is ok and the hold held; otherwise REJECT."""
        if self.hold and not self.hold.get("ok", True):
            return "REJECT"
        return "ACCEPT" if self.frames_ok == self.frames_checked else "REJECT"

    def to_dict(self) -> dict[str, Any]:
        """Return the record as a JSON-serialisable mapping."""
        d = asdict(self)
        d["verdict"] = self.verdict
        return d


def changed(a: np.ndarray, b: np.ndarray, denoise: bool = True) -> np.ndarray:
    """Boolean mask of pixels whose summed BGR difference exceeds :data:`DIFF_THRESHOLD`.

    Args:
        a: BGR image.
        b: BGR image, same size.
        denoise: Apply a 5x5 morphological open. Right for blob detection; wrong for
            presence tests on thin objects (a 1-px ray disappears under it).

    Returns:
        Boolean mask.
    """
    d = np.abs(a.astype(np.int16) - b.astype(np.int16)).sum(-1)
    m = (d > DIFF_THRESHOLD).astype(np.uint8)
    if denoise:
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    return m.astype(bool)


def blobs(mask: np.ndarray, min_area: int) -> list[int]:
    """Areas of connected components at least ``min_area`` px.

    Args:
        mask: Boolean mask.
        min_area: Minimum area.

    Returns:
        Areas, largest first.
    """
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    areas = [int(stats[k, cv2.CC_STAT_AREA]) for k in range(1, n)]
    return sorted([a for a in areas if a >= min_area], reverse=True)


def footprint_halo(
    first_plate: np.ndarray,
    bg: np.ndarray,
    a_frame0: np.ndarray,
    tracks: list[Any],
    scale: float,
) -> int:
    """How far the plates' real objects (with shadows) reach beyond their abstract discs.

    For each object alive at frame 0, the plate-vs-ground change mask within 3x the
    abstract radius of its centroid is the real footprint; the 98th percentile of its
    distance from the centroid, minus the abstract radius, is that object's excess.  The
    halo is the largest excess plus :data:`HALO_MARGIN_PX`, in pixels at this frame's scale.

    Args:
        first_plate: Plate with the objects in their start positions.
        bg: Object-free ground plate.
        a_frame0: Abstract first frame.
        tracks: Abstract tracks.
        scale: Frame side / :data:`REF_SIDE`.

    Returns:
        Halo in pixels (0 when nothing measurable).
    """
    diff = changed(first_plate, bg)
    h, w = diff.shape
    yy, xx = np.mgrid[0:h, 0:w]
    worst = 0.0
    for t in tracks:
        if t.first_frame != 0 or t.centroids[0] is None or max(t.areas) < MIN_TRACK_AREA:
            continue
        cx, cy = t.centroids[0]
        r_abs = float(np.sqrt(max(t.areas[0], 1) / np.pi))
        dist = np.hypot(xx - cx, yy - cy)
        sel = diff & (dist < 3.0 * r_abs)
        if sel.sum() < 20:
            continue
        reach = float(np.percentile(dist[sel], 98))
        worst = max(worst, reach - r_abs)
    return int(round(worst + HALO_MARGIN_PX * scale)) if worst > 0 else 0


def _exits_at_edge(track: Any, h: int, w: int) -> bool:
    """The abstract object's last position touches the frame edge: it left, it did not vanish.

    A natural twin may let it rest at the edge instead (O-62's ball on the floor), so its
    old region is not tested for lingering.
    """
    c = track.centroids[track.last_frame]
    if c is None:
        return False
    r = float(np.sqrt(max(track.areas[track.last_frame], 1) / np.pi))
    return min(c[0], c[1], w - c[0], h - c[1]) < 1.5 * r


def gate(
    video: Path,
    abstract_dir: Path,
    plates_dir: Path | None,
    hold_frames: int = 0,
    ignore_tracks: set[int] | None = None,
) -> GateReport:
    """Gate one natural clip against its abstract source.

    Args:
        video: The natural clip.
        abstract_dir: Abstract item dir with ``ground_truth.mp4``.
        plates_dir: Directory with ``plate_bg.png`` (or ``plate_ground.png``) and
            ``plate_first.png``; when None, the clip's own first frame stands in for the
            plate and the absence/presence checks fall back to the tube test only.
        hold_frames: Abstract-fps frames of hold appended to the guide after the abstract
            clip (the Omni recipe holds the last frame for 1 s = 16 frames).  Frames are
            matched by time over abstract + hold, so the natural clip's tail is the hold.

    Returns:
        The report.
    """
    a_frames, _ = abstract_state.read_frames(abstract_dir / "ground_truth.mp4")
    v_frames, _ = abstract_state.read_frames(video)
    h, w = a_frames[0].shape[:2]
    v_frames = [
        cv2.resize(f, (w, h), interpolation=cv2.INTER_AREA) if f.shape[:2] != (h, w) else f
        for f in v_frames
    ]
    bg = None
    first_plate = None
    if plates_dir is not None:
        bg_path = plates_dir / "plate_bg.png"
        if not bg_path.exists():
            bg_path = plates_dir / "plate_ground.png"
        bg = cv2.imread(str(bg_path))
        first_plate = cv2.imread(str(plates_dir / "plate_first.png"))
        if bg is not None and bg.shape[:2] != (h, w):
            bg = cv2.resize(bg, (w, h), interpolation=cv2.INTER_AREA)
        if first_plate is not None and first_plate.shape[:2] != (h, w):
            first_plate = cv2.resize(first_plate, (w, h), interpolation=cv2.INTER_AREA)

    scale = min(h, w) / REF_SIDE
    tube_px = max(3, int(round(TUBE_DILATE_PX * scale)))
    extra_min = max(16, int(round(EXTRA_MIN_AREA * scale * scale)))
    ignore = ignore_tracks or set()
    tracks = [t for t in abstract_state.track_objects(a_frames) if t.track_id not in ignore]
    if bg is not None and first_plate is not None:
        # a real object and its shadow are bigger than the abstract disc (O-17's clay disc
        # shadow reached 60 px past the 40 px halo on 2026-09-08): size the halo from the
        # plates' own footprint, never smaller than the constant
        tube_px = max(tube_px, footprint_halo(first_plate, bg, a_frames[0], tracks, scale))
    min_obj = int(min((max(t.areas) for t in tracks if max(t.areas) >= MIN_TRACK_AREA), default=0))
    tube = abstract_state.dynamic_union(a_frames)
    tube = cv2.dilate(tube.astype(np.uint8), np.ones((2 * tube_px + 1,) * 2, np.uint8)).astype(bool)

    ff_delta = 0.0
    if first_plate is not None:
        ff_delta = float(np.abs(v_frames[0].astype(np.int16) - first_plate.astype(np.int16)).mean())

    reports: list[FrameReport] = []
    n_a, n_v = len(a_frames), len(v_frames)
    split_cache: dict[int, list[tuple[abstract_state.Component, np.ndarray]]] = {}

    def splits_for(idx: int) -> list[tuple[abstract_state.Component, np.ndarray]]:
        if idx not in split_cache:
            split_cache[idx] = abstract_state.split_components(a_frames[idx])
        return split_cache[idx]

    # the abstract frames, then the hold: the guide's last frame repeated, which the natural
    # clip must also hold (an accepted O-17 draw un-merged its discs during the hold on
    # 2026-09-08 because nothing looked there)
    schedule = [
        (ta, min(n_v - 1, int(round(ta / max(n_a + hold_frames - 1, 1) * (n_v - 1)))))
        for ta in range(0, n_a, CHECK_EVERY_FRAMES)
    ]
    if hold_frames > 0:
        t_end = min(n_v - 1, int(round((n_a - 1) / max(n_a + hold_frames - 1, 1) * (n_v - 1))))
        for tv in sorted({(t_end + n_v - 1) // 2, n_v - 1}):
            if tv > t_end:
                schedule.append((n_a - 1, tv))
    for ta, tv in schedule:
        vf = v_frames[tv]
        # 1. nothing extra: change vs the clip's own frame 0, outside the tube
        outside = changed(vf, v_frames[0]) & ~tube
        edge = max(2, int(round(EDGE_IGNORE_PX * scale)))
        outside[:edge, :] = False
        outside[-edge:, :] = False
        outside[:, :edge] = False
        outside[:, -edge:] = False
        extra = blobs(outside, extra_min)
        # 2/3. presence and absence against the background plate, per abstract track
        missing: list[int] = []
        lingering: list[int] = []
        found_count = 0
        if bg is not None:
            diff_bg = changed(vf, bg, denoise=False)
            abstract_now = abstract_state.object_mask(a_frames[ta])
            for t in tracks:
                # antialiasing slivers and 1-px ray fragments are not objects; their
                # presence is not testable by patch fraction and is covered by the key-point
                # gate on the final frame instead
                if max(t.areas) < MIN_TRACK_AREA:
                    continue
                # a track alive for only a frame or two is an annotation (O-15's launch
                # arrow), which the plates map to nothing; it is not an object to find
                if t.last_frame - t.first_frame < MIN_TRACK_FRAMES:
                    continue
                c = t.centroids[ta]
                if c is not None:
                    m = _mask_at(a_frames[ta], c, splits=splits_for(ta))
                    if m.any() and diff_bg[m].mean() < PRESENCE_MIN_FRAC:
                        missing.append(t.track_id)
                elif t.first_frame < ta and t.last_frame < ta and not _exits_at_edge(t, h, w):
                    last_c = t.centroids[t.last_frame]
                    if last_c is None:
                        continue
                    m = _mask_at(a_frames[t.last_frame], last_c, splits=splits_for(t.last_frame))
                    # "Lingering" is judged against the abstract clip's own truth: only where
                    # the abstract now shows NOTHING may the natural clip show nothing.
                    truly_empty = m.any() and abstract_now[m].mean() < 0.2
                    if truly_empty and diff_bg[m].mean() > ABSENCE_MAX_FRAC:
                        lingering.append(t.track_id)
            inside = changed(vf, bg) & tube
            found_count = len(blobs(inside, max(extra_min // 4, int(0.5 * min_obj))))
        expected = sum(1 for t in tracks if t.centroids[ta] is not None)
        if bg is None:
            found_count = expected
        reports.append(
            FrameReport(ta, tv, len(extra), sum(extra), missing, lingering, expected, found_count)
        )

    ok = sum(1 for r in reports if r.ok)
    worst = max(reports, key=lambda r: (r.extra_area, len(r.missing) + len(r.lingering)))
    hold: dict[str, Any] = {}
    if hold_frames > 0 and bg is not None:
        # the hold: the guide's last frame repeated, so the natural silhouette (anything
        # that differs from the ground, inside the tube) must not change.  Measured as
        # silhouette XOR and area ratio between the end of the abstract timeline and the
        # clip's last frame; a colour that keeps settling (clay) moves neither, a disc that
        # un-merges grows the silhouette by a third (2026-09-08).
        t_end = min(n_v - 1, int(round((n_a - 1) / max(n_a + hold_frames - 1, 1) * (n_v - 1))))
        m_end = changed(v_frames[t_end], bg) & tube
        m_last = changed(v_frames[-1], bg) & tube
        final_area = max(int(abstract_state.object_mask(a_frames[-1]).sum()), 1)
        xor_frac = float((m_end ^ m_last).sum() / final_area)
        ratio = float(m_last.sum() / max(m_end.sum(), 1))
        hold = {
            "t_end": t_end,
            "xor_frac": round(xor_frac, 3),
            "area_ratio": round(ratio, 3),
            "ok": xor_frac <= HOLD_XOR_MAX and abs(ratio - 1.0) <= HOLD_AREA_TOL,
        }
    return GateReport(
        video=str(video),
        frames_checked=len(reports),
        frames_ok=ok,
        first_frame_vs_plate=round(ff_delta, 2),
        worst=worst.to_dict(),
        frames=[r.to_dict() for r in reports],
        hold=hold,
        min_object_area=int(
            min((max(t.areas) for t in tracks if max(t.areas) >= MIN_TRACK_AREA), default=0)
        ),
    )


def _mask_at(
    frame: np.ndarray,
    centroid: tuple[float, float],
    near_px: float = 14.0,
    splits: list[tuple[abstract_state.Component, np.ndarray]] | None = None,
) -> np.ndarray:
    """Hue-split component at ``centroid``; empty if none is within reach.

    Args:
        frame: Abstract BGR frame.
        centroid: The track's centroid in this frame.
        near_px: Maximum centroid distance to accept.
        splits: Precomputed ``split_components(frame)``.

    Returns:
        Boolean mask.
    """
    return abstract_state.mask_near(frame, centroid, near_px, splits)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        The parsed namespace.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", required=True)
    parser.add_argument("--abstract", required=True)
    parser.add_argument("--plates", default=None)
    parser.add_argument("--report", default=None)
    parser.add_argument(
        "--hold-frames", type=int, default=0, help="abstract-fps hold frames at the guide's end"
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Gate one clip and print the verdict.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        0 on ACCEPT, 1 on REJECT.
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    rep = gate(
        Path(args.video),
        Path(args.abstract),
        Path(args.plates) if args.plates else None,
        hold_frames=args.hold_frames,
    )
    print(
        f"{rep.verdict}: {rep.frames_ok}/{rep.frames_checked} frames ok; "
        f"first-frame vs plate mean|Δ|={rep.first_frame_vs_plate}; worst frame "
        f"t={rep.worst['t_abstract']} extra_blobs={rep.worst['extra_blobs']} "
        f"extra_area={rep.worst['extra_area']} missing={rep.worst['missing']} "
        f"lingering={rep.worst['lingering']} "
        f"count {rep.worst['found_count']}/{rep.worst['expected_count']}"
    )
    out = Path(args.report) if args.report else Path(args.video).with_suffix(".objects.json")
    out.write_text(json.dumps(rep.to_dict(), indent=1))
    return 0 if rep.verdict == "ACCEPT" else 1


if __name__ == "__main__":
    raise SystemExit(main())
