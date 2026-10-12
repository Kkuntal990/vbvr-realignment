"""O-30 bookshelf videos (Omni's motion between two built frames): start, end, cuts, the row.

The hand and the carried book are Omni's, so there is no composite to compare frame by frame.
What can be measured: the first and last frames against the built ones, that no frame jumps
(a cut), and that every book of the standing row is still in its place at the end and is never
missing for long (a hand passing in front hides it briefly). The rest is for the reviewer.
"""

from __future__ import annotations

import json
import sys

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

END_LIMIT = 9.0  # mean absolute difference (grey levels) to the built first / last frame
HIDDEN_SHARE = 0.4  # share of frames a standing book may differ from itself (hand in front)


def check(item: str, draw: int) -> dict:
    """Measure ``draws/gen<k>.mp4`` against ``design/first.png`` and ``design/last.png``."""
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    first = cv2.imread(str(folder / "design" / "first.png")).astype(np.float32)
    last = cv2.imread(str(folder / "design" / "last.png")).astype(np.float32)
    frames = [
        f.astype(np.float32) for f in restage.read_frames(folder / "draws" / f"gen{draw}.mp4")
    ]
    scale, left, base = report["scale"], report["left"], report["base"]
    steps = [float(np.abs(b - a).mean()) for a, b in zip(frames, frames[1:])]
    hidden, gone_at_end = [], 0
    for book in report["row"]:
        x0, x1 = int(left + book["x"] * scale + 6), int(left + (book["x"] + book["w"]) * scale - 8)
        y0, y1 = int(base - book["h"] * scale * 0.8), int(base - book["h"] * scale * 0.2)
        own = first[y0:y1, x0:x1].mean(axis=(0, 1))
        off = [float(np.linalg.norm(f[y0:y1, x0:x1].mean(axis=(0, 1)) - own)) > 45 for f in frames]
        hidden.append(float(np.mean(off)))
        gone_at_end += bool(off[-1])
    result = {
        "item": item,
        "draw": draw,
        "frames": len(frames),
        "start_diff": round(float(np.abs(frames[0] - first).mean()), 1),
        "end_diff": round(float(np.abs(frames[-1] - last).mean()), 1),
        "largest_step": round(max(steps), 1),
        "row_books_gone_at_end": gone_at_end,
        "row_book_most_hidden_share": round(max(hidden), 2),
    }
    result["frames_kept"] = bool(
        result["start_diff"] <= END_LIMIT and result["end_diff"] <= END_LIMIT
        and result["largest_step"] <= 12 and gone_at_end == 0 and max(hidden) <= HIDDEN_SHARE
    )  # fmt: skip
    (folder / "draws" / f"gen{draw}.check.json").write_text(json.dumps(result, indent=1))
    return result


if __name__ == "__main__":
    for name in sys.argv[2:]:
        r = check(name, int(sys.argv[1]))
        print({k: v for k, v in r.items()})
