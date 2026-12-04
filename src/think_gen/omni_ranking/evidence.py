"""Decode evidence and build reference/candidate inspection sheets."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageOps

from think_gen.verification.core import digest, write_json
from think_gen.verification.media import inspect_video


def prepare(video: Path, directory: Path) -> dict:
    """Reuse only evidence whose source bytes still match."""
    sha = digest(video)
    path = directory / "facts.json"
    if path.is_file():
        facts = json.loads(path.read_text())
        if facts.get("sha256") == sha and (directory / "evidence/terminal-2.png").is_file():
            return facts
    facts = inspect_video(video, directory / "evidence")
    facts["sha256"] = sha
    write_json(path, facts)
    return facts


def alignment_sheet(candidate: Path, source: Path, output: Path) -> None:
    """Show twelve normalized-time samples with exact source/candidate frame labels."""
    if output.is_file():
        return
    canvas = Image.new("RGB", (6 * 288, 4 * 192), "#f0f0ed")
    draw = ImageDraw.Draw(canvas)
    for side, video in enumerate([source, candidate]):
        cap = cv2.VideoCapture(str(video))
        count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = cap.get(cv2.CAP_PROP_FPS)
        for k, frame in enumerate(np.rint(np.linspace(0, count - 1, 12)).astype(int)):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(frame))
            ok, bgr = cap.read()
            if not ok:
                cap.release()
                raise ValueError("Cannot extract alignment-sheet frame")
            image = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
            image = ImageOps.contain(image, (288, 166))
            x, y = k % 6 * 288, (k // 6 * 2 + side) * 192
            canvas.paste(image, (x + (288 - image.width) // 2, y + 24))
            draw.text(
                (x + 5, y + 5),
                f"{'REF' if side == 0 else 'CAND'} {frame / fps:.3f}s / {k / 11:.0%}",
                fill="black",
            )
        cap.release()
    canvas.save(output)
