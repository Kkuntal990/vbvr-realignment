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
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import gate_objects  # noqa: E402
import gate_track  # noqa: E402

logger = logging.getLogger(__name__)


def score(
    video: Path, abstract_dir: Path, plates_dir: Path, hold_frames: int = 16
) -> dict[str, Any]:
    """Run every gate on one clip and write ``<clip>.score.json``.

    Args:
        video: The natural clip.
        abstract_dir: Abstract item dir with ``ground_truth.mp4``.
        plates_dir: Directory holding ``plate_first.png``, ``plate_ground.png`` (or
            ``plate_bg.png``) and, where built, ``plate_final.png``.
        hold_frames: Abstract-fps frames of hold at the guide's end (16 for the Omni recipe,
            0 for a composite).

    Returns:
        The combined report.
    """
    obj = gate_objects.gate(video, abstract_dir, plates_dir, hold_frames=hold_frames)
    trk = gate_track.gate(video, abstract_dir, plates_dir, hold_frames=hold_frames)
    if trk.verdict == "UNMEASURABLE":
        verdict = "UNMEASURABLE"
    elif obj.verdict == "ACCEPT" and trk.verdict == "ACCEPT":
        verdict = "ACCEPT"
    else:
        verdict = "REJECT"
    reasons: list[str] = []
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
    for sk in trk.skipped:
        reasons.append(f"track obj {sk['track_id']} skipped: {sk['why']}")
    report = {
        "video": str(video),
        "verdict": verdict,
        "reasons": reasons,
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
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    rep = score(args.video, args.abstract, args.plates, args.hold_frames)
    print(summary_line(rep))
    return 0 if rep["verdict"] == "ACCEPT" else 1


if __name__ == "__main__":
    raise SystemExit(main())
