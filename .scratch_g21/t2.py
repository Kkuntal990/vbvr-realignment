import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, "scripts/natural_alt")
import bench500  # noqa: E402
import generic_theme as GT  # noqa: E402

fam = "G-21"
spec = {
    "key": "probe",
    "family": fam,
    "scene": "x",
    "camera": "c",
    "ground_abstract": "g",
    "ground": "g2",
    "motion": "m",
    "elements": [
        {
            "abstract": "each solid coloured shape in the row, the ones the mask reaches first",
            "real": "a tin",
            "kind": "static",
            "hue": None,
            "match": "moving",
        },
        {
            "abstract": "each solid coloured shape in the row that the mask has not yet reached",
            "real": "a tin",
            "kind": "static",
            "hue": None,
            "match": "still",
        },
        {
            "abstract": "each solid coloured shape as it comes back into view",
            "real": "a tin",
            "kind": "static",
            "hue": None,
            "match": "late",
        },
        {
            "abstract": "the wide light grey rectangle above the row",
            "real": "a shutter",
            "kind": "exiter",
            "hue": None,
            "match": None,
        },
    ],
}

items = [i for i in bench500.list_items(bench500.DEFAULT_BENCH) if i.family == fam]
out = Path(".scratch_g21/probe")
for it in items:
    ab = GT.upscaled_abstract(it.abstract_dir, bench500.LOCAL_ROOT / "up" / fam / it.sample)
    tracks, frames, fps = GT.tracks_for(ab)
    b = bench500.bind(spec, tracks, ab)
    d = out / it.sample
    d.mkdir(parents=True, exist_ok=True)
    for n in ("plate_first.png", "plate_ground.png", "plate_final.png"):
        shutil.copyfile(ab / "first_frame.png", d / n)
    rep = GT.plate_colour_check(d, frames, tracks, set(b.staging.ignore_tracks))
    print(
        it.sample,
        "bound",
        [(e.kind, e.track) for e in b.staging.elements if e.track is not None],
        "ignore",
        sorted(b.staging.ignore_tracks),
        "unbound_moving",
        b.report.get("unbound_moving"),
        "missing",
        b.report.get("missing", []),
    )
    print("   colour ok:", rep["ok"], json.dumps(rep["groups"]))
    for r in rep["reasons"]:
        print("   REASON:", r)
