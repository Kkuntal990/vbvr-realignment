"""Simulate the deterministic final plate for G-194 using the abstract frames as the plate.

The natural plate has the same coloured footprint as the abstract first frame (the gate forces
it), so mover_sprite's blob selection is the same question in both.
"""

import sys
from pathlib import Path

sys.path.insert(0, "scripts/natural_alt")
import bench500
import generic_theme as GT
import numpy as np
import cv2

items = {it.sample: it for it in bench500.list_items(bench500.DEFAULT_BENCH) if it.family == "G-194"}
cache = bench500.LOCAL_ROOT / "up"
out = Path(".g194_probe_out")
out.mkdir(parents=True, exist_ok=True)
for s in sorted(items):
    it = items[s]
    ab = GT.upscaled_abstract(it.abstract_dir, cache / "G-194" / s)
    tracks, frames, fps = GT.tracks_for(ab)
    plate = frames[0].copy()
    h, w = plate.shape[:2]
    scale = min(h, w) / 1024
    ground = np.full_like(plate, 250)
    final = ground.astype(np.float32).copy()
    print("=====", s)
    for t in tracks:
        got = GT.mover_sprite(plate, t, scale, ground)
        if got is None:
            print(f"  track {t.track_id}: NO SPRITE -> omitted from the final plate")
            continue
        mask, centre = got
        c0 = np.array(t.centroids[t.first_frame])
        c1 = np.array(t.centroids[t.last_frame])
        dx, dy = (c1 - c0).tolist()
        print(
            f"  track {t.track_id}: sprite area {int(mask.sum())} px "
            f"(own abstract max_area {int(max(t.areas))}), centre {tuple(round(v) for v in centre)}, "
            f"pasted by ({dx:+.0f}, {dy:+.0f})"
        )
        mtx = np.float32([[1, 0, dx], [0, 1, dy]])
        sprite = cv2.warpAffine(plate.astype(np.float32), mtx, (w, h))
        m = cv2.warpAffine(mask.astype(np.float32), mtx, (w, h))
        m = cv2.GaussianBlur(m, (5, 5), 0)[..., None]
        final = final * (1 - m) + sprite * m
    cv2.imwrite(str(out / f"simfinal_{s}.png"), np.clip(final, 0, 255).astype(np.uint8))
