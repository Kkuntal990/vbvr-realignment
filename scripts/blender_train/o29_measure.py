"""Check the O-29 ball-grid layout against the staged source first frames.

For every cluster of every staged clip, the balls of the cluster's colour are segmented in
``first_frame.png`` and their centres compared with ``adapters.o29.layout`` (cols =
round(sqrt n), rows = ceil(n / cols), pitch 2.5 r, row-major, centred). A cluster passes
when the counts match and every predicted centre has a detected centre within 3 px.
Clusters whose colour is within 60 RGB of another cluster's (gold / yellow, teal /
turquoise) cannot be segmented apart and are skipped.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o29_measure.py
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import cv2
import numpy as np

from think_gen.blender_train.adapters import o29


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source/O-29"))
    a = ap.parse_args()
    ok = bad = skipped = 0
    for d in sorted(a.source.iterdir()):
        p = json.loads((d / "params.json").read_text())["parameters"]
        img = cv2.cvtColor(cv2.imread(str(d / "first_frame.png")), cv2.COLOR_BGR2RGB)
        cols = [o["color_rgb"] for o in p["objects"]]
        for o in p["objects"]:
            if any(c != o["color_rgb"] and math.dist(c, o["color_rgb"]) < 60 for c in cols):
                skipped += 1
                continue
            m = (
                np.linalg.norm(
                    img.astype(np.float32) - np.asarray(o["color_rgb"], np.float32), axis=-1
                )
                < 60
            )
            n, _, st, cen = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=8)
            found = [cen[i] for i in range(1, n) if st[i, 4] > 200]
            pred = o29.layout(o["initial_size"], o["ball_radius"], *o["initial_center"])
            good = len(found) == len(pred) and all(
                min(math.dist(q, f) for f in found) <= 3 for q in pred
            )
            ok += good
            bad += not good
            if not good:
                print("miss", d.name, o["cluster_id_letter"], o["initial_size"], len(found))
    print(f"layout: {ok} clusters match, {bad} miss, {skipped} skipped (look-alike colours)")


if __name__ == "__main__":
    main()
