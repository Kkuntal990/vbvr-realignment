import sys
from pathlib import Path

sys.path.insert(0, "scripts/natural_alt")
import bench500
import generic_theme as GT
import abstract_state
import numpy as np
import cv2

items = {it.sample: it for it in bench500.list_items(bench500.DEFAULT_BENCH) if it.family == "G-194"}
cache = bench500.LOCAL_ROOT / "up"
for s in sorted(items):
    it = items[s]
    ab = GT.upscaled_abstract(it.abstract_dir, cache / "G-194" / s)
    tracks, frames, fps = GT.tracks_for(ab)
    print("=====", s)
    for t in tracks:
        print(
            "  track",
            t.track_id,
            "first",
            t.first_frame,
            "last",
            t.last_frame,
            "area@first",
            int(t.areas[t.first_frame]),
            "max",
            int(max(t.areas)),
            "c@first",
            t.centroids[t.first_frame],
            "c@last",
            t.centroids[t.last_frame],
        )
    # frame-0 hue components
    for lbl, fr in (("frame0", frames[0]), ("frameN", frames[-1])):
        comps = abstract_state.split_components(fr)
        print(f"  {lbl}: {len(comps)} components")
        for comp, piece in comps:
            ys, xs = np.nonzero(piece)
            bw, bh = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
            print(
                "    area",
                int(piece.sum()),
                "bbox",
                bw,
                bh,
                "centroid",
                tuple(round(v, 1) for v in comp.centroid),
                "hue",
                round(comp.hue),
            )
    # beam measure degeneracy on the abstract final frame
    bgr = tracks[0].bgr
    bm_final = GT.beam_measure(frames[-1], bgr)
    bm_final_v = GT.beam_measure(frames[-1], bgr, v_min=220, s_min=0)
    print("  beam_measure(final, default):", bm_final)
    print("  beam_measure(final, v220/s0):", bm_final_v)
