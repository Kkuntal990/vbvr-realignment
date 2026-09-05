"""Bounded O-17 experiment: appearance reference versus an explicit first-frame role.

The combined VIDEO_0/FIRST_FRAME declaration is an undocumented combination.
This probe measures its behavior; it does not claim a supported trajectory lock.
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from .client import generate, sanitized_request, sha256, video_request, write_json

ROLES = ("reference", "first_frame")
PROMPT = """Use the photographic stage appearance in Image1 to restyle Video1.
The two source circles become circular pools of projected light on the same matte
charcoal stage. Preserve their exact outlines, positions, sizes and movement
throughout Video1. Keep the camera, stage and side bars stationary in one continuous shot.
The overlapping lens is teal from its first appearance; uncovered regions retain
their source red and coral colors. Programmable stage projection mapping produces
this color rule. As the circles move together, the teal intersection grows while
the uncovered crescents shrink. Finish with one stationary teal circle at the
source midpoint, the same diameter as either initial circle, for the source's
final hold. Preserve all other source timing and geometry. Show only the floor and
light footprints, with no text or additional objects. Silent scene."""


def request_for(root: Path, role: str) -> dict:
    """Change only the media declaration, retaining identical media and body text."""
    if role not in ROLES:
        raise ValueError(f"Unknown image role: {role}")
    request = video_request(root / "source.mp4", root / "reference.png", PROMPT, 5)
    if role == "first_frame":
        request["input"][-1]["text"] = (
            "[# Sources <VIDEO_0>@Video1 <FIRST_FRAME>@Image1]\n" + PROMPT
        )
    return request


def prepare(root: Path, previous: Path) -> None:
    """Reuse the exact source and reviewed natural anchor from the previous pair."""
    root.mkdir(parents=True, exist_ok=True)
    inputs = {
        "source.mp4": previous / "inputs/O-17/padded.mp4",
        "reference.png": previous / "videos/O-17/natural_reference/attempt-02/reference.png",
    }
    for name, source in inputs.items():
        destination = root / name
        if destination.exists() and sha256(destination) != sha256(source):
            raise ValueError(f"Existing probe input changed: {destination}")
        shutil.copy2(source, destination)
    old_request = json.loads(
        (previous / "videos/O-17/natural_reference/attempt-02/request.json").read_text()
    )
    for part, name in zip(old_request["input"][:2], inputs, strict=True):
        if part["sha256"] != sha256(root / name):
            raise ValueError("Probe no longer matches the archived source/reference")
    write_json(
        root / "manifest.json",
        {
            "family": "O-17",
            "source_sha256": sha256(root / "source.mp4"),
            "reference_sha256": sha256(root / "reference.png"),
            "changed_variable": "Only the media-role declaration; all body text is identical",
            "combined_role_status": "Undocumented combination; requires behavioral evaluation",
            "reservation_ceiling_usd": 4,
            "reference_limitation": "Previously inspected natural anchor; narrow edge glow remains",
        },
    )
    for role in ROLES:
        write_json(root / f"{role}-prepared.json", sanitized_request(request_for(root, role)))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("prepare", "generate"))
    parser.add_argument("--role", choices=ROLES, default="reference")
    parser.add_argument("--root", type=Path, default=Path("outputs/natural-omni-role-probe"))
    parser.add_argument("--previous", type=Path, default=Path("outputs/natural-omni-detailed"))
    args = parser.parse_args()
    root = args.root.resolve()
    if args.stage == "prepare":
        prepare(root, args.previous.resolve())
        return
    manifest = json.loads((root / "manifest.json").read_text())
    for name, field in (("source.mp4", "source_sha256"), ("reference.png", "reference_sha256")):
        if sha256(root / name) != manifest[field]:
            raise ValueError(f"Changed probe input: {name}")
    generate(
        request_for(root, args.role), root / args.role, "video", root / "ledger.json", budget=4
    )
    print(f"Completed {args.role}", flush=True)


if __name__ == "__main__":
    main()
