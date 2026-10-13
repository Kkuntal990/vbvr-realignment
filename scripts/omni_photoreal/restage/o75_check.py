"""O-75 vessel videos checked against their composite: each tube's level, and no bubbles."""

from __future__ import annotations

import json
import sys

import cv2
import numpy as np
from scipy.ndimage import median_filter

from think_gen.omni_photoreal import restage

LEVEL_PX = 8.0  # a surface may sit this far from the composite's (95th percentile over frames)
SPECK = 20  # grey levels from the column's vertical median that make a pixel a speck
SPECK_SHARE = 0.003  # share of a tube's liquid that may be specks beyond the composite's own
EVERY = 3


def surface(frame: np.ndarray, tube: dict) -> float | None:
    """Row of the liquid surface in one tube (top of the strongly blue column)."""
    hsv = cv2.cvtColor(frame[:, tube["x0"] + 8 : tube["x1"] - 8], cv2.COLOR_BGR2HSV)
    rows = np.flatnonzero((hsv[..., 1] > 150).mean(axis=1) > 0.5)
    rows = rows[(rows > 200) & (rows < 640)]
    return float(rows.min()) if len(rows) else None


def specks(frame: np.ndarray, tube: dict, top: float) -> float:
    """Share of a tube's liquid, below its surface, that stands out from its column."""
    region = frame[int(top) + 18 : 630, tube["x0"] + 6 : tube["x1"] - 6].astype(np.int16)
    if region.shape[0] < 30:
        return 0.0
    smooth = median_filter(region, size=(21, 1, 1), mode="nearest")
    return float((np.abs(region - smooth).max(axis=2) > SPECK).mean())


def check(item: str, name: str) -> dict:
    """Measure ``draws/<name>.mp4`` against ``design/composite.json``."""
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    frames = restage.read_frames(folder / "draws" / f"{name}.mp4")
    built = restage.read_frames(folder / "design" / "composite.mp4")
    count = min(len(frames), len(report["surfaces"]))
    off, bubbles = [], []
    for k in range(0, count, EVERY):
        for tube, wanted in zip(report["tubes"], report["surfaces"][k]):
            seen = surface(frames[k], tube)
            off.append(99.0 if seen is None else abs(seen - wanted))
            # beyond what the same measure reads on the composite (its own grain and edges)
            bubbles.append(specks(frames[k], tube, wanted) - specks(built[k], tube, wanted))
    result = {
        "item": item,
        "video": name,
        "frames": len(frames),
        "level_off_px_median": round(float(np.median(off)), 1),
        "level_off_px_p95": round(float(np.percentile(off, 95)), 1),
        "speck_share_max": round(max(bubbles), 4),
        "speck_share_p95": round(float(np.percentile(bubbles, 95)), 4),
        "frames_with_specks": int(sum(v > SPECK_SHARE for v in bubbles)),
    }
    result["levels_kept"] = bool(
        result["level_off_px_p95"] <= LEVEL_PX and result["speck_share_max"] <= SPECK_SHARE
        and len(frames) >= len(report["surfaces"]) - 2
    )  # fmt: skip
    (folder / "draws" / f"{name}.check.json").write_text(json.dumps(result, indent=1))
    return result


if __name__ == "__main__":
    for video in sys.argv[2:]:
        print({k: v for k, v in check(sys.argv[1], video).items() if k != "item"})
