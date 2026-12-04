"""Build explicit semantic controls for the video acceptance pilot (no naturalness claim).

The positives are original O-15/O-17 references and a slowed, correct O-17 sequence.
The negative changes the resulting cyan/teal region to yellow throughout the merge.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import cv2

from think_gen.verification.core import digest, write_json


def make_controls(abstract_root: Path, output: Path) -> None:
    """Create a source-hashed manifest of known perturbations."""
    output.mkdir(parents=True, exist_ok=True)
    mixing = (abstract_root / "O-17/00/abstract/ground_truth.mp4").resolve()
    bouncing = (abstract_root / "O-15/00/abstract/ground_truth.mp4").resolve()
    metadata = json.loads((abstract_root / "O-17/00/abstract/metadata.json").read_text())
    target = next(o["color"] for o in metadata["parameters"]["objects"] if "final_center" in o)
    if target != [0, 144, 161]:
        raise ValueError("This corruption is scoped to the pinned teal-result O-17 fixture")
    items = []

    def add(identifier: str, family: str, video: Path, expected: dict) -> None:
        items.append(
            {
                "id": identifier,
                "family": family,
                "path": str(video),
                "video": str(video),
                "sha256": digest(video),
                "title": identifier,
                "run": "control",
                "kind": "control",
                "prompt": "Identity representation: retain abstract appearance. This is a semantic "
                "control; natural appearance is expected to score below the quality floor.",
                "expected": expected,
            }
        )

    add("control-o17-valid", "O-17", mixing, {"semantic": "PASS", "final_color_numeric": "PASS"})
    add(
        "control-o15-valid",
        "O-15",
        bouncing,
        {"semantic": "PASS", "final_position_numeric": "PASS"},
    )
    slower = (output / "slower-valid.mp4").resolve()
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            str(mixing),
            "-vf",
            "setpts=1.25*PTS",
            "-an",
            "-c:v",
            "libx264",
            "-crf",
            "18",
            str(slower),
        ],
        check=True,
    )
    add("control-o17-slower", "O-17", slower, {"semantic": "PASS", "final_color_numeric": "PASS"})
    wrong = (output / "wrong-color.mp4").resolve()
    capture = cv2.VideoCapture(str(mixing))
    size = (int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)), int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)))
    writer = cv2.VideoWriter(
        str(wrong), cv2.VideoWriter_fourcc(*"mp4v"), capture.get(cv2.CAP_PROP_FPS), size
    )
    if not writer.isOpened():
        raise RuntimeError("Cannot create the control video")
    changed = 0
    while True:
        ok, bgr = capture.read()
        if not ok:
            break
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
        mask = (hsv[..., 0] > 75) & (hsv[..., 0] < 110) & (hsv[..., 1] > 80)
        changed += int(mask.sum())
        bgr[mask] = (0, 200, 200)
        writer.write(bgr)
    writer.release()
    capture.release()
    if changed == 0:
        raise ValueError("Negative control changed no pixels")
    add("control-o17-wrong-color", "O-17", wrong, {"final_color_numeric": "FAIL"})
    write_json(
        output / "manifest.json",
        {
            "items": items,
            "selection_method": "Known controlled fixtures; appearance intentionally abstract",
            "reference_sha256": digest(mixing),
            "wrong_color_changed_pixels": changed,
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--abstract-root", type=Path, default=Path("outputs/natural-omni/abstract"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    make_controls(args.abstract_root.resolve(), args.output.resolve())
