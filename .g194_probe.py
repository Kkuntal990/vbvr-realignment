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
for s in ["00000", "00003"]:
    it = items[s]
    ab = GT.upscaled_abstract(it.abstract_dir, cache / "G-194" / s)
    tracks, frames, fps = GT.tracks_for(ab)
    mm = GT.mark_mask(frames[0], frames[-1], tracks)
    print(s, "mark px", int(mm.sum()), "of", mm.size)
    img = np.zeros(mm.shape + (3,), np.uint8)
    img[mm] = (255, 255, 255)
    cv2.imwrite(str(out / f"mark_{s}.png"), img)
    cv2.imwrite(str(out / f"final_{s}.png"), frames[-1])
    cv2.imwrite(str(out / f"first_{s}.png"), frames[0])
