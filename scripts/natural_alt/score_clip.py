#!/usr/bin/env python3
"""Score one natural clip with every gate, in the order the plan fixes.

Order of judgement (``docs/omni-error-reduction-plan-2026-09.md``, Stage 2):

1. **object gate** (``gate_objects``) -- nothing extra, nothing missing, nothing lingering,
   every checked frame;
2. **track gate** (``gate_track``) -- each object moves as its abstract object does;
3. **end state** -- coloured blobs in the last frame, kept for continuity with the theme
   runners' earlier readings (it decides nothing on its own).

A clip is ``ACCEPT`` only when gates 1 and 2 both accept.  ``UNMEASURABLE`` (a family whose
objects the track gate cannot follow) is never a pass.  The report is written next to the
clip as ``<clip>.score.json`` and returned.

Example:
    python scripts/natural_alt/score_clip.py --video /tmp/omni_steps/O-15/dek_hockey/omni.mp4 \\
        --abstract /tmp/abstract/O-15/00/abstract --plates /tmp/omni_steps/O-15/dek_hockey \\
        --hold-frames 16
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import gate_objects  # noqa: E402
import gate_track  # noqa: E402

logger = logging.getLogger(__name__)


TRAJECTORY: dict[str, float] = {
    "waypoint_miss_frac": 0.0,  # every waypoint (start, reversals, end) visited, in order
    "speed_ratio": 4.0,  # peak speed at most this x the abstract's: an eased move over the
    # abstract's constant-speed path peaks near 2x, timing slop doubles it; a teleport is 10x+
    "extra_reversals": 2,  # at most this many reversals beyond the abstract's: no jitter
    "found_frac": 0.3,  # presence only: an object hidden longer than the abstract hides it
    # (G-21's slower tray) loses presence, and the waypoints and end carry the trajectory
}


LENIENT: dict[str, float] = {
    "frame0_px": 60.0,  # the clip must start where the plate starts
    "end_px": 60.0,  # and end where the abstract ends
    "found_frac": 0.5,  # an object absent for half the clip vanished
    "colour_shift_lab": 50.0,  # an object far from its plate colour is a different object
    "hold_drift_px": 25.0,  # the object must be at rest over the clip's last frames
}


def score(
    video: Path,
    abstract_dir: Path,
    plates_dir: Path,
    hold_frames: int = 16,
    mode: str = "trajectory",
    ignore_tracks: set[int] | None = None,
) -> dict[str, Any]:
    """Run every gate on one clip and write ``<clip>.score.json``.

    Three modes.  ``trajectory`` (owner rule 2026-09-09, the default): everything lenient
    requires, plus the natural path must REPLICATE the abstract trajectory in shape and order
    without pixel accuracy -- visit the abstract path's start, every reversal point and end
    in order within ``WAYPOINT_R`` (160 px at 1024), with no teleport (peak speed <= 4x the
    abstract's) and no jitter (at most 2 reversals beyond the abstract's).
    ``strict`` (the plan's original bars): the gates' own verdicts, every frame
    of the path within 40/80 px, reversal count matched, hold silhouette unchanged.
    ``lenient`` (owner rule 2026-09-09: "the only constraint is that the video shows the
    final state properly from the initial state, in a naturally possible way, without
    irregularities"): the clip must start on the plate, end on the abstract end, keep every
    object present, hold its final state, add nothing, and keep each object's colour; path
    error and reversal counts are reported as notes, never as rejections.

    Args:
        video: The natural clip.
        abstract_dir: Abstract item dir with ``ground_truth.mp4``.
        plates_dir: Directory holding ``plate_first.png``, ``plate_ground.png`` (or
            ``plate_bg.png``) and, where built, ``plate_final.png``.
        hold_frames: Abstract-fps frames of hold at the guide's end (16 for the Omni recipe,
            0 for a composite).
        mode: ``"lenient"`` or ``"strict"``.
        ignore_tracks: Abstract track ids the staging maps to nothing (annotations).

    Returns:
        The combined report.
    """
    obj = gate_objects.gate(
        video, abstract_dir, plates_dir, hold_frames=hold_frames, ignore_tracks=ignore_tracks
    )
    trk = gate_track.gate(
        video, abstract_dir, plates_dir, hold_frames=hold_frames, ignore_tracks=ignore_tracks
    )
    reasons: list[str] = []
    notes: list[str] = []
    if trk.verdict == "UNMEASURABLE":
        verdict = "UNMEASURABLE"
    elif mode == "strict":
        verdict = "ACCEPT" if obj.verdict == "ACCEPT" and trk.verdict == "ACCEPT" else "REJECT"
        if obj.verdict != "ACCEPT":
            w = obj.worst
            if obj.frames_ok != obj.frames_checked:
                reasons.append(
                    f"objects: {obj.frames_ok}/{obj.frames_checked} frames ok; "
                    f"worst t={w['t_abstract']} extra={w['extra_blobs']} "
                    f"missing={w['missing']} lingering={w['lingering']}"
                )
            if obj.hold and not obj.hold.get("ok", True):
                reasons.append(
                    f"hold not held: silhouette xor {obj.hold['xor_frac']:.2f}, "
                    f"area x{obj.hold['area_ratio']:.2f}"
                )
        for o in trk.objects:
            if not o["ok"]:
                reasons.append(f"track obj {o['track_id']}: " + "; ".join(o["reasons"]))
    else:
        L = LENIENT
        frames = obj.frames
        # added / duplicated objects, judged in the clip alone by colour and size at the end
        for ec in trk.end_counts:
            if ec["found"] > ec["allowed"]:
                reasons.append(
                    f"{ec['found']} objects of the colour of {ec['track_ids']} at the end, "
                    f"abstract has {ec['expected']}"
                )
        # a vanished object still standing where it was (position-based, per abstract truth)
        tail = [f for f in frames if f["t_abstract"] == frames[-1]["t_abstract"]] if frames else []
        for f in tail:
            if f["lingering"]:
                reasons.append(f"vanished object still present at the end: {f['lingering']}")
                break
        for o in trk.objects:
            oid = o["track_id"]
            found_bar = TRAJECTORY["found_frac"] if mode == "trajectory" else L["found_frac"]
            if o["found_frac"] < found_bar:
                reasons.append(f"obj {oid} found in only {o['found_frac']:.0%} of frames")
            if o["frame0_px"] is not None and o["frame0_px"] > L["frame0_px"]:
                if math.isinf(o["frame0_px"]):
                    reasons.append(f"obj {oid} is not where the plate put it at the start")
                else:
                    reasons.append(f"obj {oid} starts {o['frame0_px']:.0f} px from the plate")
            if o["end_px"] is not None and o["end_px"] > L["end_px"]:
                reasons.append(f"obj {oid} ends {o['end_px']:.0f} px from target")
            if o["colour_shift_lab"] > L["colour_shift_lab"]:
                reasons.append(f"obj {oid} colour {o['colour_shift_lab']:.0f} Lab from the plate")
            sp = o.get("settle_px")
            if sp is not None and sp > L["hold_drift_px"]:
                reasons.append(
                    f"obj {oid} is still moving at the end ({sp:.0f} px over the last "
                    f"{gate_track.SETTLE_FRAMES} frames)"
                )
            hd = o.get("hold_drift_px")
            if (
                hd is not None
                and hd > L["hold_drift_px"]
                and not (sp is not None and sp > L["hold_drift_px"])
            ):
                notes.append(
                    f"obj {oid} arrives late: {hd:.0f} px after the abstract end, then settles"
                )
            notes.append(
                f"obj {oid}: path mean {o['mean_px']:.0f} / max {o['max_px']:.0f} px, "
                f"reversals {o['flips_video']} vs {o['flips_abstract']}"
            )
        if obj.hold:
            notes.append(
                f"hold silhouette xor {obj.hold['xor_frac']:.2f}, "
                f"area x{obj.hold['area_ratio']:.2f}"
            )
        if mode == "trajectory":
            T = TRAJECTORY
            for o in trk.objects:
                oid = o["track_id"]
                if o["waypoints"] and o["waypoints_hit"] < o["waypoints"]:
                    misses = [
                        f"{m:.0f}" for m in o["waypoint_miss_px"] if m > gate_track.WAYPOINT_R
                    ]
                    reasons.append(
                        f"obj {oid} follows {o['waypoints_hit']}/{o['waypoints']} of the abstract "
                        f"path's waypoints (misses by {', '.join(misses)} px)"
                    )
                # movers only: a still object that tips over as it sinks (O-43's disc) moves
                # its centroid 55 px in a frame; its wander is bounded below instead
                if o.get("moving", True) and o["speed_ratio"] > T["speed_ratio"]:
                    reasons.append(
                        f"obj {oid} moves {o['speed_ratio']:.1f}x the abstract's peak speed"
                    )
                sd = o.get("static_drift_px")
                if sd is not None and sd > gate_track.STATIC_DRIFT_BAR:
                    reasons.append(f"obj {oid} is still in the abstract but wanders {sd:.0f} px")
                if o["flips_video"] > o["flips_abstract"] + T["extra_reversals"]:
                    reasons.append(
                        f"obj {oid} reverses {o['flips_video']} times vs {o['flips_abstract']}"
                    )
        verdict = "REJECT" if reasons else "ACCEPT"
    for sk in trk.skipped:
        notes.append(f"track obj {sk['track_id']} skipped: {sk['why']}")
    report = {
        "video": str(video),
        "mode": mode,
        "verdict": verdict,
        "reasons": reasons,
        "notes": notes,
        "objects": obj.to_dict(),
        "track": trk.to_dict(),
    }
    out = video.with_suffix(".score.json")
    out.write_text(json.dumps(report, indent=1))
    return report


def summary_line(report: dict[str, Any]) -> str:
    """One line for logs: verdict plus the reasons."""
    r = report["reasons"]
    return f"{report['verdict']} {Path(report['video']).name}" + (
        f" -- {' | '.join(r)}" if r else ""
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", required=True, type=Path)
    parser.add_argument("--abstract", required=True, type=Path)
    parser.add_argument("--plates", required=True, type=Path)
    parser.add_argument("--hold-frames", type=int, default=16)
    parser.add_argument("--mode", default="trajectory", choices=["trajectory", "lenient", "strict"])
    parser.add_argument("--ignore-tracks", type=int, nargs="*", default=None)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    rep = score(
        args.video,
        args.abstract,
        args.plates,
        args.hold_frames,
        mode=args.mode,
        ignore_tracks=set(args.ignore_tracks) if args.ignore_tracks else None,
    )
    print(summary_line(rep))
    return 0 if rep["verdict"] == "ACCEPT" else 1


if __name__ == "__main__":
    raise SystemExit(main())
