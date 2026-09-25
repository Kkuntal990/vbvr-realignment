import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, "scripts/natural_alt")
import generic_theme as GT  # noqa: E402

root = Path(
    "outputs/bench500/vbvr-bench/Out-of-Domain_50/G-206_identify_pentagons_data-generator"
)
for s in sorted(p.name for p in root.iterdir() if p.is_dir()):
    d = root / s
    first = cv2.imread(str(d / "first_frame.png"))
    final = cv2.imread(str(d / "final_frame.png"))
    tracks, _f, _fps = GT.tracks_for(d)
    ref = GT.mark_mask(first, final, tracks)
    lab = cv2.cvtColor(first, cv2.COLOR_BGR2LAB)
    hsv = cv2.cvtColor(first, cv2.COLOR_BGR2HSV)
    # segment the shapes: anything differing from the corner background
    bg = first[5, 5].astype(int)
    diff = np.abs(first.astype(int) - bg).sum(axis=2)
    m = (diff > 20).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, lbl, stats, cent = cv2.connectedComponentsWithStats(m, 8)
    print("===", s, "mark ref px", int(ref.sum()), "bg BGR", bg.tolist())
    rows = []
    for i in range(1, n):
        a = stats[i, cv2.CC_STAT_AREA]
        if a < 400:
            continue
        mm = lbl == i
        L, A, B = [float(lab[..., k][mm].mean()) for k in range(3)]
        H, S, V = [float(hsv[..., k][mm].mean()) for k in range(3)]
        rows.append((a, cent[i], L * 100 / 255, A - 128, B - 128, H, S, V))
    for a, c, L, A, B, H, S, V in sorted(rows, key=lambda r: -r[0]):
        print(
            "   area=%-6d c=(%4d,%4d) L*=%5.1f a*=%6.1f b*=%6.1f | H=%5.1f S=%5.1f V=%5.1f"
            % (a, c[0], c[1], L, A, B, H, S, V)
        )
