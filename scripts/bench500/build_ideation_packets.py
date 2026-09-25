#!/usr/bin/env python3
"""Build one ideation packet per VBVR-Bench family for the natural-domain ideation workflow.

Each packet holds a contact sheet (5 samples x 8 evenly spaced frames), the five prompts, the
native clip geometry (width, height, fps, frame count) and the first frame's colour palette, so
an ideation agent can see the task, its motion and its colours without decoding video.

Example:
    python scripts/bench500/build_ideation_packets.py \
        --bench outputs/bench500/vbvr-bench --out outputs/bench500-blender/packets
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import cv2
import numpy as np

logger = logging.getLogger(__name__)

SPLITS = ("In-Domain_50", "Out-of-Domain_50")
CELL = 176
FRAMES = 8


def read_frames(path: Path, n: int) -> tuple[list[np.ndarray], dict[str, float]]:
    """Read n evenly spaced frames and the clip geometry."""
    cap = cv2.VideoCapture(str(path))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = float(cap.get(cv2.CAP_PROP_FPS))
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    frames: list[np.ndarray] = []
    all_frames: list[np.ndarray] = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        all_frames.append(fr)
    cap.release()
    total = len(all_frames)
    idx = [round(i * (total - 1) / (n - 1)) for i in range(n)] if total > 1 else [0] * n
    frames = [all_frames[i] for i in idx]
    return frames, {"width": w, "height": h, "fps": fps, "frames": total}


def fit(img: np.ndarray, side: int) -> np.ndarray:
    """Letterbox an image into a square cell."""
    h, w = img.shape[:2]
    s = side / max(h, w)
    r = cv2.resize(img, (max(1, round(w * s)), max(1, round(h * s))), interpolation=cv2.INTER_AREA)
    cell = np.full((side, side, 3), 40, np.uint8)
    y, x = (side - r.shape[0]) // 2, (side - r.shape[1]) // 2
    cell[y : y + r.shape[0], x : x + r.shape[1]] = r
    return cell


def palette(img: np.ndarray, k: int = 8) -> list[dict[str, object]]:
    """Top colours of a frame after coarse quantisation, with pixel fractions."""
    q = (img // 24) * 24 + 12
    flat = q.reshape(-1, 3)
    cols, counts = np.unique(flat, axis=0, return_counts=True)
    order = np.argsort(-counts)[:k]
    total = flat.shape[0]
    return [
        {
            "rgb": [int(cols[i][2]), int(cols[i][1]), int(cols[i][0])],
            "frac": round(float(counts[i]) / total, 4),
        }
        for i in order
    ]


def main() -> None:
    """Write packets for every family found under the bench root."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    index = []
    for split in SPLITS:
        for famdir in sorted((args.bench / split).iterdir()):
            if not famdir.is_dir():
                continue
            family = famdir.name.split("_")[0]
            out = args.out / family
            out.mkdir(parents=True, exist_ok=True)
            rows, samples = [], []
            for sdir in sorted(p for p in famdir.iterdir() if p.is_dir()):
                gt = sdir / "ground_truth.mp4"
                if not gt.exists():
                    continue
                frames, geo = read_frames(gt, FRAMES)
                rows.append(np.hstack([fit(f, CELL) for f in frames]))
                prompt = (sdir / "prompt.txt").read_text().strip()
                first = cv2.imread(str(sdir / "first_frame.png"))
                samples.append(
                    {
                        "sample": sdir.name,
                        "path": str(sdir),
                        **geo,
                        "prompt": prompt,
                        "palette_first_frame": palette(first) if first is not None else [],
                        "has_metadata": (sdir / "metadata.json").exists(),
                    }
                )
            if not rows:
                continue
            sheet = np.vstack(
                [np.pad(r, ((0, 6), (0, 0), (0, 0)), constant_values=255) for r in rows]
            )
            cv2.imwrite(str(out / "sheet.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 82])
            cv2.imwrite(
                str(out / "first_frame_00.png"),
                cv2.imread(str(Path(samples[0]["path"]) / "first_frame.png")),
            )
            cv2.imwrite(
                str(out / "final_frame_00.png"),
                cv2.imread(str(Path(samples[0]["path"]) / "final_frame.png")),
            )
            info = {"family": family, "split": split, "generator": famdir.name, "samples": samples}
            (out / "packet.json").write_text(json.dumps(info, indent=2))
            index.append(
                {"family": family, "split": split, "generator": famdir.name, "n": len(samples)}
            )
            logger.info("%s %s %d samples", family, split, len(samples))
    (args.out / "index.json").write_text(json.dumps(index, indent=2))
    logger.info("%d families", len(index))


if __name__ == "__main__":
    main()
