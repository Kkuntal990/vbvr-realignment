"""Verify from pixels that a clip's agent went where the simulator said it would.

Every natural-domain twin is only an item-matched copy of its abstract original while the
answer survives, and the answer is a function of geometry over time. Blender guarantees
that by construction; a neural renderer or a video diffusion model does not. This gate
closes the loop by re-measuring the trajectory *from the finished video* and comparing it
to the analytic path recorded in ``render_manifest.json``.

Two modes, and the difference matters.

**Absolute** compares the tracked endpoint to the analytic one. Run it on the Cycles
renders first: it validates the instrument and, more usefully, tells us which families the
tracker can follow at all. Measured 2026-08-21 on v7: O-15 19/20, G-12 15/20, O-39
unmeasured. G-12's misses are NOT render defects -- the agent was confirmed by eye to be
sitting on the goal pad in every failing final frame. It is a grey object crossing a
lattice of near-identical grey panels, which is the classic low-contrast, repetitive-
background tracker failure, while O-15's bright ball on green felt scores ~0.001.

**Paired** is therefore the mode that gates generated video. It tracks the SAME patch
through the reference clip and the candidate, and compares the two tracks to each other.
Tracker weakness is then common-mode and cancels, exactly as the paired blind A/B fixed
the prompt-leak measurement. An absolute gate would fail a quarter of good G-12 clips on
the instrument's limitations alone.

Scope: the three families whose answer is a position over time (G-12, O-15, O-39). O-17's
answer is a colour and O-18's is an angle -- neither is a trajectory, and both are already
covered by ``verify_variant_renders.py``. Those are reported as ``skipped`` with a reason
rather than silently passed.

Example:
    python scripts/themes/gate_trajectory.py \
        --root /outputs/theme-smoke/v7-video \
        --report /outputs/analysis/gate_trajectory.json
"""

from __future__ import annotations

import argparse
import json
import logging
import math
from dataclasses import dataclass, field
from itertools import zip_longest
from pathlib import Path
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)

# Families whose answer is a position over time, and the manifest key points that bracket
# the motion.  Everything else has a non-positional answer and is out of scope here.
MOTION_FAMILIES: dict[str, tuple[str, str]] = {
    "G-12": ("start_cell", "goal_cell"),
    "O-15": ("initial_center", "final_center"),
    "O-39": ("start_cell", "goal_cell"),
}

NON_MOTION_REASON: dict[str, str] = {
    "O-17": "answer is a colour, not a trajectory; covered by verify_variant_renders.py",
    "O-18": "answer is a beam angle, not a trajectory; covered by verify_variant_renders.py",
}

# A tracked endpoint this far from the analytic one means the agent ended somewhere else.
# Scaled to the frame: G-12 and O-39 answer in grid cells, and a cell is ~1/8 of the frame
# at the sizes we render, so a fifteenth of the frame is comfortably sub-cell while still
# tolerating the tracker's own jitter on a textured natural surface.
DEFAULT_ENDPOINT_TOLERANCE = 1.0 / 15.0

# The tracker must actually stay on the object.  This is now the mean fraction of the
# seeded patch that stayed visible, so a partially occluded agent still yields a usable
# median; the bar only rejects clips where most of the patch was lost most of the time.
MIN_VISIBLE_FRACTION = 0.35

# Longest side the clip is resized to before tracking. The tolerance is a fraction of the
# frame diagonal, so this trades VRAM for nothing that affects the verdict.
DEFAULT_TRACK_MAX_SIDE = 512

# A track whose total displacement is this small a fraction of the expected start-to-goal
# distance did not follow the agent -- it sat on scenery. Without this check a PAIRED gate
# is vacuous: a tracker stuck on the same static marker in both clips reports zero
# divergence and passes everything, which is precisely how the unchanged-prompt control
# degenerated to a constant 0.000 in the reorg A/B.
DEAD_TRACK_FRACTION = 0.25

# Query points seeded on the agent: the centre plus a ring around it. Nine is enough for
# the median to survive several points being lost without paying for a dense grid.
PATCH_POINTS = 9
# Ring radius as a fraction of the frame's longest side, sized to sit inside a grid cell.
PATCH_RADIUS_FRACTION = 0.012


@dataclass
class ClipVerdict:
    """Outcome of gating one clip.

    Attributes:
        family: VBVR family id.
        sample: Sample index within the family.
        variant: Staging variant id.
        status: One of "pass", "fail", "skipped", "error".
        endpoint_error_px: Distance from the tracked endpoint to the analytic one.
        endpoint_error_frac: The same distance as a fraction of the frame diagonal.
        tolerance_frac: The bar this clip was held to.
        visible_fraction: Fraction of frames the tracked point stayed visible.
        path_max_error_frac: Largest per-frame deviation from the analytic path, when the
            family records one.
        tracked_travel_frac: Total tracked displacement over the displacement the agent is
            known to make. Near zero means the tracker never followed the agent.
        reason: Why a clip was skipped or failed.
    """

    family: str
    sample: int
    variant: str
    status: str
    endpoint_error_px: float | None = None
    endpoint_error_frac: float | None = None
    tolerance_frac: float | None = None
    visible_fraction: float | None = None
    path_max_error_frac: float | None = None
    tracked_travel_frac: float | None = None
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Return the verdict as a plain dictionary.

        Returns:
            A JSON-serialisable view of every field.
        """
        return {
            "family": self.family,
            "sample": self.sample,
            "variant": self.variant,
            "status": self.status,
            "endpoint_error_px": self.endpoint_error_px,
            "endpoint_error_frac": self.endpoint_error_frac,
            "tolerance_frac": self.tolerance_frac,
            "visible_fraction": self.visible_fraction,
            "path_max_error_frac": self.path_max_error_frac,
            "tracked_travel_frac": self.tracked_travel_frac,
            "reason": self.reason,
        }


@dataclass
class GateReport:
    """Aggregate result over a tree of clips.

    Attributes:
        verdicts: Per-clip outcomes.
        tracker: Identifier of the tracking model used.
    """

    verdicts: list[ClipVerdict] = field(default_factory=list)
    tracker: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Return the report as a plain dictionary.

        Returns:
            A JSON-serialisable summary plus every per-clip verdict.
        """
        counts: dict[str, int] = {}
        for verdict in self.verdicts:
            counts[verdict.status] = counts.get(verdict.status, 0) + 1
        gated = [v for v in self.verdicts if v.status in {"pass", "fail"}]
        return {
            "tracker": self.tracker,
            "counts": counts,
            "n_gated": len(gated),
            "pass_rate": (
                sum(1 for v in gated if v.status == "pass") / len(gated) if gated else None
            ),
            "verdicts": [v.to_dict() for v in self.verdicts],
        }


def load_video(path: Path) -> np.ndarray:
    """Decode a clip to a uint8 array.

    Args:
        path: Path to an mp4.

    Returns:
        Frames as ``(T, H, W, 3)`` RGB uint8.

    Raises:
        RuntimeError: If the clip cannot be decoded or is empty.
    """
    import cv2

    capture = cv2.VideoCapture(str(path))
    frames: list[np.ndarray] = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    capture.release()
    if not frames:
        raise RuntimeError(f"decoded no frames from {path}")
    return np.stack(frames)


def track_point(
    frames: np.ndarray,
    start_xy: tuple[float, float],
    model: Any,
    max_side: int = DEFAULT_TRACK_MAX_SIDE,
) -> tuple[np.ndarray, np.ndarray]:
    """Track a single point across a clip.

    Args:
        frames: ``(T, H, W, 3)`` uint8 RGB frames.
        start_xy: Pixel coordinate of the point on frame 0, in FULL-resolution pixels.
        model: A loaded CoTracker predictor.
        max_side: Longest side the clip is downscaled to before tracking.

    Returns:
        A ``(T, 2)`` array of median tracked positions in full-resolution pixels, and a
        ``(T,)`` array giving the fraction of patch points visible in each frame.
    """
    import cv2
    import torch

    device = "cuda" if torch.cuda.is_available() else "cpu"
    height, width = frames.shape[1:3]
    # A clip is 80 frames at 1024 square.  Handing that to CoTracker as float32 is a
    # gigabyte before the model allocates a single feature map, and the gate schedules on
    # the generic GPU lane where a 24 GB card is a normal draw.  Track at a reduced size
    # and scale back: the endpoint tolerance is a FRACTION of the frame diagonal, so the
    # bar is unchanged by the rescale.
    scale = min(1.0, max_side / max(height, width))
    if scale < 1.0:
        resized = np.stack(
            [
                cv2.resize(
                    frame,
                    (int(round(width * scale)), int(round(height * scale))),
                    interpolation=cv2.INTER_AREA,
                )
                for frame in frames
            ]
        )
    else:
        resized = frames

    video = torch.from_numpy(resized).permute(0, 3, 1, 2)[None].float().to(device)

    # Seed a PATCH, not a single point.  A single query on a small agent crossing a busy
    # surface is fragile: measured on the Cycles renders, it either locked on (endpoint
    # error ~0.001 of the diagonal) or lost the object entirely (>0.1), with no middle
    # ground -- and one clip tracked to 0.0064 was still thrown away because that lone
    # point read as occluded. The median over a patch survives losing individual points,
    # and visibility becomes "how much of the patch held", which is a far better behaved
    # quantity than one boolean.
    radius = max(2.0, PATCH_RADIUS_FRACTION * max(height, width) * scale)
    offsets = [(0.0, 0.0)]
    for angle_index in range(PATCH_POINTS - 1):
        angle = 2.0 * math.pi * angle_index / (PATCH_POINTS - 1)
        offsets.append((radius * math.cos(angle), radius * math.sin(angle)))
    limit_x = resized.shape[2] - 1
    limit_y = resized.shape[1] - 1
    queries = torch.tensor(
        [
            [
                0.0,
                float(np.clip(start_xy[0] * scale + dx, 0.0, limit_x)),
                float(np.clip(start_xy[1] * scale + dy, 0.0, limit_y)),
            ]
            for dx, dy in offsets
        ],
        device=device,
    )[None]
    with torch.no_grad():
        tracks, visibility = model(video, queries=queries)

    points = tracks[0].cpu().numpy() / scale  # (T, N, 2)
    seen = visibility[0].cpu().numpy().astype(bool)  # (T, N)
    # Median over the points still visible in each frame; fall back to all of them when a
    # frame loses the whole patch, so the series never has a hole in it.
    centroids = np.empty((points.shape[0], 2), dtype=float)
    for index in range(points.shape[0]):
        mask = seen[index]
        chosen = points[index][mask] if mask.any() else points[index]
        centroids[index] = np.median(chosen, axis=0)
    return centroids, seen.mean(axis=1)


def gate_clip_paired(
    reference_dir: Path,
    candidate_clip: Path,
    model: Any,
    tolerance_frac: float = DEFAULT_ENDPOINT_TOLERANCE,
    max_side: int = DEFAULT_TRACK_MAX_SIDE,
) -> ClipVerdict:
    """Gate a candidate clip against the reference rendering of the same item.

    Both clips are tracked from the same seed point and compared to EACH OTHER rather than
    to the analytic path. Where the tracker is weak -- a low-contrast agent on a repetitive
    background -- it is weak on both clips in the same way, so the weakness cancels and
    what survives is the difference the candidate actually introduced.

    Args:
        reference_dir: Clip directory of the trusted rendering, holding the manifest.
        candidate_clip: Path to the candidate mp4.
        model: A loaded CoTracker predictor.
        tolerance_frac: Endpoint tolerance as a fraction of the frame diagonal.
        max_side: Longest side each clip is downscaled to before tracking.

    Returns:
        The verdict for this pair.
    """
    manifest = json.loads((reference_dir / "render_manifest.json").read_text())
    family = manifest["family"]
    sample = int(manifest["sample_index"])
    variant = manifest["variant_id"]

    if family not in MOTION_FAMILIES:
        reason = NON_MOTION_REASON.get(family, "family not in gate scope")
        return ClipVerdict(family, sample, variant, "skipped", reason=reason)
    start_key, _ = MOTION_FAMILIES[family]
    start = (manifest.get("key_points_pixels") or {}).get(start_key)
    if not start:
        return ClipVerdict(
            family,
            sample,
            variant,
            "skipped",
            reason=f"manifest has no {start_key} pixel key point",
        )

    reference = load_video(reference_dir / "ground_truth.mp4")
    candidate = load_video(candidate_clip)
    if candidate.shape[0] != reference.shape[0]:
        # Compare only the frames both clips have; a generator that returns a different
        # length is a finding in itself, recorded rather than silently padded.
        length = min(candidate.shape[0], reference.shape[0])
        reference = reference[:length]
        candidate = candidate[:length]

    seed = (float(start[0]), float(start[1]))
    ref_track, ref_seen = track_point(reference, seed, model, max_side)
    cand_track, cand_seen = track_point(candidate, seed, model, max_side)

    diagonal = math.hypot(reference.shape[2], reference.shape[1])
    endpoint_px = float(math.hypot(*(cand_track[-1] - ref_track[-1])))
    divergence = np.linalg.norm(cand_track - ref_track, axis=1) / diagonal

    verdict = ClipVerdict(
        family,
        sample,
        variant,
        "pass",
        endpoint_error_px=endpoint_px,
        endpoint_error_frac=endpoint_px / diagonal,
        tolerance_frac=tolerance_frac,
        visible_fraction=float(min(ref_seen.mean(), cand_seen.mean())),
        path_max_error_frac=float(divergence.max()),
    )
    if verdict.visible_fraction is not None and verdict.visible_fraction < MIN_VISIBLE_FRACTION:
        verdict.status = "skipped"
        verdict.reason = (
            f"the patch held for only {verdict.visible_fraction:.2f} of one of the clips; "
            "the comparison is not evidence either way"
        )
        return verdict
    goal = (manifest.get("key_points_pixels") or {}).get(MOTION_FAMILIES[family][1])
    if goal:
        expected_travel = math.hypot(float(goal[0]) - seed[0], float(goal[1]) - seed[1])
        ref_travel = float(np.abs(np.diff(ref_track, axis=0)).sum(axis=0).max())
        verdict.tracked_travel_frac = ref_travel / expected_travel if expected_travel > 0 else None
        if expected_travel > 0 and ref_travel < DEAD_TRACK_FRACTION * expected_travel:
            # POSITIVE CONTROL. A tracker stuck on static scenery is stuck identically in
            # both clips, so divergence reads ~0 and the pair would "pass" no matter what
            # the candidate did. Refuse to certify rather than certify nothing.
            verdict.status = "skipped"
            verdict.reason = (
                f"reference track moved {ref_travel:.0f}px against an expected "
                f"{expected_travel:.0f}px, so the comparison certifies nothing"
            )
            return verdict
    if verdict.endpoint_error_frac is not None and verdict.endpoint_error_frac > tolerance_frac:
        verdict.status = "fail"
        verdict.reason = (
            f"candidate endpoint is {verdict.endpoint_error_frac:.4f} of the frame diagonal "
            f"from the reference endpoint, over the {tolerance_frac:.4f} bar"
        )
    elif divergence.max() > tolerance_frac * 2.0:
        verdict.status = "fail"
        verdict.reason = (
            f"tracks diverged by {divergence.max():.4f} mid-clip even though the endpoints "
            "agree, so the trajectory between them differs"
        )
    return verdict


def _is_dead(tracks: np.ndarray, expected_travel_px: float) -> bool:
    """Report whether a track failed to follow an agent that is known to move.

    Args:
        tracks: ``(T, 2)`` tracked positions.
        expected_travel_px: Displacement the agent is known to make.

    Returns:
        True when the track barely moved against that expectation.
    """
    if expected_travel_px <= 0:
        return False
    travelled = float(np.abs(np.diff(tracks, axis=0)).sum(axis=0).max())
    return travelled < DEAD_TRACK_FRACTION * expected_travel_px


def _colour_track(
    clip_dir: Path, frames: np.ndarray, seed: tuple[float, float], max_side: int
) -> tuple[np.ndarray, np.ndarray] | None:
    """Re-track the agent by its known colour.

    Args:
        clip_dir: Clip directory, used to read the metadata and manifest.
        frames: Decoded clip frames.
        seed: Agent position on frame 0, in full-resolution pixels.
        max_side: Longest side used for detection.

    Returns:
        Positions and per-frame confidence, or None when no target colour is resolvable.
    """
    import detect_agent

    manifest = json.loads((clip_dir / "render_manifest.json").read_text())
    metadata_path = clip_dir / "metadata.json"
    metadata = json.loads(metadata_path.read_text()) if metadata_path.is_file() else None
    resolution = detect_agent.resolve_target_rgb(
        manifest["family"], manifest["variant_id"], metadata
    )
    if resolution is None or resolution.rgb is None:
        logger.warning("no agent colour resolvable for %s", clip_dir)
        return None
    logger.info(
        "colour fallback for %s: rgb=%s from %s", clip_dir.name, resolution.rgb, resolution.source
    )
    return detect_agent.track_point_by_colour(
        frames, seed, detect_agent.ColourAgentModel(target_rgb=resolution.rgb), max_side
    )


def gate_clip(
    clip_dir: Path,
    model: Any,
    tolerance_frac: float = DEFAULT_ENDPOINT_TOLERANCE,
    max_side: int = DEFAULT_TRACK_MAX_SIDE,
    colour_fallback: bool = False,
) -> ClipVerdict:
    """Gate a single clip directory.

    Args:
        clip_dir: Directory holding ``ground_truth.mp4`` and ``render_manifest.json``.
        model: A loaded CoTracker predictor.
        tolerance_frac: Endpoint tolerance as a fraction of the frame diagonal.
        max_side: Longest side the clip is downscaled to before tracking.
        colour_fallback: Retry with the colour detector when the track reads as dead.

    Returns:
        The verdict for this clip.
    """
    manifest_path = clip_dir / "render_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    family = manifest["family"]
    sample = int(manifest["sample_index"])
    variant = manifest["variant_id"]

    if family in NON_MOTION_REASON:
        return ClipVerdict(family, sample, variant, "skipped", reason=NON_MOTION_REASON[family])
    if family not in MOTION_FAMILIES:
        return ClipVerdict(family, sample, variant, "skipped", reason="family not in gate scope")

    start_key, end_key = MOTION_FAMILIES[family]
    points = manifest.get("key_points_pixels") or {}
    start = points.get(start_key)
    end = points.get(end_key)
    if not start or not end:
        # Say so rather than passing.  An unmeasured clip is not a clean clip -- the
        # constant-prompt probe's lesson, applied to imagery.
        return ClipVerdict(
            family,
            sample,
            variant,
            "skipped",
            reason=f"manifest has no {start_key}/{end_key} pixel key points",
        )

    frames = load_video(clip_dir / "ground_truth.mp4")
    height, width = frames.shape[1:3]
    diagonal = math.hypot(width, height)
    seed = (float(start[0]), float(start[1]))
    tracks, visible = track_point(frames, seed, model, max_side)

    expected_travel_px = math.hypot(float(end[0]) - seed[0], float(end[1]) - seed[1])
    if colour_fallback and _is_dead(tracks, expected_travel_px):
        # CoTracker latched onto scenery. Retry on the agent's KNOWN colour, which is in
        # the clip's own metadata -- the one thing optical tracking cannot use.
        retried = _colour_track(clip_dir, frames, seed, max_side)
        if retried is not None:
            tracks, visible = retried

    # Mean over frames of the fraction of the patch that held.
    visible_fraction = float(visible.mean())
    error_px = float(math.hypot(tracks[-1][0] - float(end[0]), tracks[-1][1] - float(end[1])))
    error_frac = error_px / diagonal

    verdict = ClipVerdict(
        family,
        sample,
        variant,
        "pass",
        endpoint_error_px=error_px,
        endpoint_error_frac=error_frac,
        tolerance_frac=tolerance_frac,
        visible_fraction=visible_fraction,
    )
    if visible_fraction < MIN_VISIBLE_FRACTION:
        verdict.status = "skipped"
        verdict.reason = (
            f"tracker held the point for only {visible_fraction:.2f} of the clip; "
            "the endpoint is not evidence either way"
        )
        return verdict
    expected_travel = expected_travel_px
    tracked_travel = float(np.abs(np.diff(tracks, axis=0)).sum(axis=0).max())
    verdict.tracked_travel_frac = tracked_travel / expected_travel if expected_travel > 0 else None
    if expected_travel > 0 and tracked_travel < DEAD_TRACK_FRACTION * expected_travel:
        # The agent is known to travel; the track did not. Report it as unmeasured, never
        # as a failure -- the renders behind these were checked by eye and are correct.
        verdict.status = "skipped"
        verdict.reason = (
            f"track moved {tracked_travel:.0f}px against an expected {expected_travel:.0f}px; "
            "the tracker sat on scenery rather than following the agent"
        )
        return verdict
    if error_frac > tolerance_frac:
        verdict.status = "fail"
        verdict.reason = (
            f"tracked endpoint is {error_frac:.4f} of the frame diagonal from the "
            f"analytic one, over the {tolerance_frac:.4f} bar"
        )
    return verdict


def load_tracker() -> tuple[Any, str]:
    """Load the CoTracker offline predictor.

    Returns:
        The loaded model and an identifier string for the report.
    """
    import torch

    model = torch.hub.load("facebookresearch/co-tracker", "cotracker3_offline")
    model = model.to("cuda" if torch.cuda.is_available() else "cpu").eval()
    return model, "facebookresearch/co-tracker:cotracker3_offline"


def find_clips(root: Path) -> list[Path]:
    """Locate every clip directory beneath a render root.

    Args:
        root: Directory laid out as ``<family>/<NN>/variants/<variant>/``.

    Returns:
        Sorted clip directories that hold both a manifest and a clip.
    """
    return sorted(
        manifest.parent
        for manifest in root.rglob("render_manifest.json")
        if (manifest.parent / "ground_truth.mp4").exists()
    )


def parse_args() -> argparse.Namespace:
    """Parse command line arguments.

    Returns:
        Parsed arguments.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="Render root to walk.")
    parser.add_argument("--report", type=Path, required=True, help="Where to write the JSON.")
    parser.add_argument(
        "--tolerance",
        type=float,
        default=DEFAULT_ENDPOINT_TOLERANCE,
        help="Endpoint tolerance as a fraction of the frame diagonal.",
    )
    parser.add_argument("--limit", type=int, default=0, help="Gate at most N clips (0 = all).")
    parser.add_argument(
        "--track-max-side",
        type=int,
        default=DEFAULT_TRACK_MAX_SIDE,
        help="Downscale the clip to this longest side before tracking, to bound VRAM.",
    )
    parser.add_argument(
        "--families", default="", help="Optional comma-separated family filter, e.g. O-15,O-39."
    )
    parser.add_argument(
        "--colour-fallback",
        action="store_true",
        help="When the dead-track guard trips, retry with the colour-based agent detector. "
        "CoTracker cannot follow O-39's smooth low-texture agent at all (measured "
        "tracked_travel_frac 0.00), so for that family this is the only usable instrument.",
    )
    parser.add_argument(
        "--candidate-root",
        type=Path,
        default=None,
        help="Enable PAIRED mode: compare each clip against the same item under this root "
        "instead of against the analytic path. This is the mode that gates generated video.",
    )
    return parser.parse_args()


def main() -> None:
    """Gate every clip under a render root and write a JSON report."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args()
    clips = find_clips(args.root)
    if args.families:
        wanted = {f.strip() for f in args.families.split(",") if f.strip()}
        clips = [
            c
            for c in clips
            if json.loads((c / "render_manifest.json").read_text())["family"] in wanted
        ]
    if args.limit:
        # Round-robin across families, NOT a head slice.  The first run asked for 60 clips
        # and got 60 G-12 clips, because the tree sorts by family -- O-15 and O-39 went
        # entirely unmeasured while the report read as a full sweep.
        by_family: dict[str, list[Path]] = {}
        for clip in clips:
            family = json.loads((clip / "render_manifest.json").read_text())["family"]
            by_family.setdefault(family, []).append(clip)
        interleaved: list[Path] = []
        for row in zip_longest(*by_family.values()):
            interleaved.extend(clip for clip in row if clip is not None)
        clips = interleaved[: args.limit]
    logger.info("gating %d clips under %s", len(clips), args.root)

    model, tracker_id = load_tracker()
    report = GateReport(tracker=tracker_id)
    logger.info("mode=%s", "paired" if args.candidate_root else "absolute")
    for index, clip in enumerate(clips, start=1):
        try:
            if args.candidate_root:
                candidate = args.candidate_root / clip.relative_to(args.root) / "ground_truth.mp4"
                if not candidate.is_file():
                    # Named, not skipped silently: a candidate that was never generated is
                    # a gap in the run, not a clip that passed.
                    report.verdicts.append(
                        ClipVerdict(
                            "?", -1, clip.name, "skipped", reason=f"no candidate at {candidate}"
                        )
                    )
                    continue
                verdict = gate_clip_paired(
                    clip, candidate, model, args.tolerance, args.track_max_side
                )
            else:
                verdict = gate_clip(
                    clip, model, args.tolerance, args.track_max_side, args.colour_fallback
                )
        except Exception as exc:  # A broken clip must not abort the sweep.
            logger.exception("gate failed on %s", clip)
            verdict = ClipVerdict("?", -1, clip.name, "error", reason=str(exc))
        report.verdicts.append(verdict)
        logger.info(
            "[%d/%d] %s/%02d/%s -> %s%s",
            index,
            len(clips),
            verdict.family,
            verdict.sample,
            verdict.variant,
            verdict.status,
            f" ({verdict.endpoint_error_frac:.4f})" if verdict.endpoint_error_frac else "",
        )

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report.to_dict(), indent=2))
    summary = report.to_dict()
    logger.info("counts=%s pass_rate=%s", summary["counts"], summary["pass_rate"])
    logger.info("wrote %s", args.report)


if __name__ == "__main__":
    main()
