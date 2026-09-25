import sys
from pathlib import Path

sys.path.insert(0, "scripts/natural_alt")
import bench500  # noqa: E402
import generic_theme as GT  # noqa: E402

fam = "G-21"
items = [i for i in bench500.list_items(bench500.DEFAULT_BENCH) if i.family == fam]
print([i.sample for i in items])
for it in items:
    ab = GT.upscaled_abstract(it.abstract_dir, bench500.LOCAL_ROOT / "up" / fam / it.sample)
    tracks, frames, fps = GT.tracks_for(ab)
    print("=== sample", it.sample, "n_frames", len(frames), frames[0].shape)
    for t in tracks:
        print(
            "  id",
            t.track_id,
            "hue",
            int(round(t.hue)),
            "area",
            int(max(t.areas)),
            "f",
            t.first_frame,
            t.last_frame,
            "c0",
            t.centroids[t.first_frame],
            "cl",
            t.centroids[t.last_frame],
        )
