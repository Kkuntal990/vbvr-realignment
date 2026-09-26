"""Dense guide-vs-draw strips for judging a draw by eye (the owner's rule is judged by eye).

A draw's last frame can be right while dishes vanish and reappear in between (G-3/00000 draw 3):
only a dense look at the whole clip catches that. Writes ``dense.jpg`` in each attempt folder:
guide and draw rows interleaved, twelve moments, content region only.

Usage:
    python -m think_gen.omni_photoreal.inspect_draw ATTEMPT_DIR [ATTEMPT_DIR ...]
"""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal.prepare import read_frames

CELL = (360, 240)


def cells(video: Path, count: int, label: str) -> list[np.ndarray]:
    """``count`` evenly spaced frames, cropped to the task area, timestamped."""
    frames = read_frames(video)
    out = []
    for index in np.linspace(0, len(frames) - 1, count).round().astype(int):
        cell = cv2.resize(frames[index][60:600, 240:1040], CELL, interpolation=cv2.INTER_AREA)
        text = f"{label} {index / 24:.1f}s"
        cv2.putText(cell, text, (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 3)
        cv2.putText(cell, text, (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
        out.append(cell)
    return out


def dense(attempt: Path, count: int = 12, per_row: int = 6) -> Path:
    """Write and return ``attempt/dense.jpg``."""
    record = json.loads((attempt / "result.json").read_text())
    guide = attempt.parent / (
        record["guide"] if isinstance(record.get("guide"), str) else "guide/guide.mp4"
    )
    g, d = cells(guide, count, "guide"), cells(attempt / "omni.mp4", count, "draw")
    rows = []
    for start in range(0, count, per_row):
        rows += [np.hstack(g[start : start + per_row]), np.hstack(d[start : start + per_row])]
    path = attempt / "dense.jpg"
    cv2.imwrite(str(path), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
    return path


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("attempts", nargs="+", type=Path)
    for attempt in parser.parse_args().attempts:
        print(dense(attempt))


if __name__ == "__main__":
    main()
