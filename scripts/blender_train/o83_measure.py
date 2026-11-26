"""O-83 source measurements: corner timing, drawn grid divisions, target overlay alpha.

Usage: PYTHONPATH=src .venv/bin/python scripts/blender_train/o83_measure.py [N]
(run on the cluster through cluster_run.py for more than a few clips).

* corner timing: the grid's outer corners per frame (extreme blue pixels along the corner
  directions), expressed as the share s of the way from the source square to each target
  corner; all four corners share s = (f - 4) / 18, clamped to [0, 1];
* drawn divisions: :func:`think_gen.blender_train.adapters.o83.drawn_divisions` on frame 0;
* target overlay alpha: median colour of the 7 x 7 window at each corner disc per frame.
"""

import json
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, "src")
from think_gen.blender_train.adapters import o83  # noqa: E402

SRC = "outputs/blender-train-1m/source/O-83/"


def frames(path: str) -> list[np.ndarray]:
    cap, out = cv2.VideoCapture(path), []
    while True:
        ok, f = cap.read()
        if not ok:
            return out
        out.append(cv2.cvtColor(f, cv2.COLOR_BGR2RGB))


def corners(img: np.ndarray, prev: np.ndarray) -> np.ndarray:
    blue = (np.linalg.norm(img.astype(float) - o83.BLUE, axis=-1) < 70).astype(np.uint8)
    ys, xs = np.nonzero(blue)
    hull = cv2.convexHull(np.stack([xs, ys], 1).astype(np.float32))[:, 0, :]
    c = prev.mean(0)
    out = []
    for k in range(4):
        d = (prev[k] - c) / np.linalg.norm(prev[k] - c)
        out.append(hull[np.argmax((hull - c) @ d)])
    return np.array(out, float)


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    sq = np.array(o83.SQUARE)
    for cid in sorted(os.listdir(SRC))[:n]:
        p = json.load(open(SRC + cid + "/params.json"))["parameters"]
        t = np.array(o83.target_corners(p))
        fr = frames(SRC + cid + "/ground_truth.mp4")
        prev, ss = sq.copy(), []
        for f in fr[:20]:  # before the grid meets the red outline
            c = corners(f, prev)
            ss.append(round(float(np.mean([(c[k] - sq[k]) @ (t[k] - sq[k]) /
                                           max((t[k] - sq[k]) @ (t[k] - sq[k]), 1e-9)
                                           for k in range(4)])), 3))  # fmt: skip
            prev = c
        alpha = []
        for f in fr:
            x, y = (int(v) for v in t[0])
            alpha.append(
                np.median(f[y - 3 : y + 4, x - 3 : x + 4].reshape(-1, 3), 0).astype(int).tolist()
            )
        div = (o83.drawn_divisions(fr[0], 1), o83.drawn_divisions(fr[0], 0))
        print(cid, len(fr), "divisions", div, "s", ss, "corner0 colour f0/f10/f27", alpha[0],
              alpha[10], alpha[-1], flush=True)  # fmt: skip


if __name__ == "__main__":
    main()
