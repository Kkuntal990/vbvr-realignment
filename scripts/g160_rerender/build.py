# ruff: noqa: E501 - NEW_STROKE is render_any.py source spliced verbatim; rewrapping changes it.
"""Build the G-160 re-render bundle: the frozen round-4 bundle 87f65964 plus the ring fix.

1. Verify the frozen bundle (the exact code + cards + inputs that rendered the published
   G-160 clips; every published render.json carries bundle_sha256 87f65964...).
2. Measure the published ring against every neighbouring scale (geometry.py) and pick the
   samples whose ring touches or overlaps another scale.
3. For those samples only, design the answer-footprint ring and write it into the
   G-160-S1 card as `answer_rings[<sample>]` (source-canvas pixels + tube height).
4. Patch the frozen render_any.py so `bind_annotation` draws `answer_rings[sample]` when
   the card carries one (every other card/sample renders byte-for-byte as before).
5. Tar the patched tree into a new bundle and record its sha256.

    .venv/bin/python scripts/g160_rerender/build.py
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tarfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import geometry as G  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "outputs/g160-rerender-20260925"
FROZEN_TAR = OUT / "cluster/frozen/bundle.tar.gz"
FROZEN_SHA = "87f65964a204523345375a41756c2ad591aa7bb53aafd1b7805d170a1a3ea3ce"
PATCHED = OUT / "cluster/patched"
SAMPLES = ["00000", "00001", "00002", "00003", "00004"]
TOUCH_PX = 2.0  # image clearance at or below this counts as touching
# Ring design: tube inner edge 0.10 d off the answer base; at least 0.08 world units off any
# other base on the floor and 16 px off any other silhouette in the image. (0.025 / 8 px,
# the first probe, cleared every rim but left a pink bounce tint on the 13 scale's face.)
DESIGN = {"margin_frac": 0.10, "clear_floor": 0.08, "clear_img": 16.0}

OLD_STROKE = """            pts = [px(p) for p in pl]
            if len(pts) < 2:
                continue
            tube = b.tube(
                f"Marker stroke {j}",
"""
NEW_STROKE = """            # G-160 (card key `answer_rings`): the traced circle grown about its vertex
            # centroid ran over neighbouring scales. A sample listed there gets a ring sized
            # from the answer scale's own footprint plus a small margin, kept off every other
            # scale (designed by scripts/g160_rerender/geometry.py); timing is unchanged.
            fit = (card.get("answer_rings") or {}).get(str(P.get("sample")))
            if fit and j == 0:
                ring = [px(p) for p in fit["pts_src"]]
                tube = b.tube(
                    f"Marker stroke {j}",
                    [(x, y, float(fit["z"])) for x, y in ring],
                    float(fit.get("tube_r", 0.055)),
                    red,
                )
                tube.data.splines[0].use_cyclic_u = True
                ANSWER_RING.update(sample=str(P.get("sample")), z=float(fit["z"]),
                                   points=len(ring), onset_frame_index=f0,
                                   spec_sha256=fit.get("spec_sha256"))
                for f in range(frames):
                    set_visible(tube, f >= f0, f + 1)
                continue
            pts = [px(p) for p in pl]
            if len(pts) < 2:
                continue
            tube = b.tube(
                f"Marker stroke {j}",
"""
OLD_GLOBALS = "BUILT_W: list[float] = []\n"
NEW_GLOBALS = "BUILT_W: list[float] = []\nANSWER_RING: dict = {}  # G-160 answer_rings provenance\n"
OLD_REPORT = '        "extra_parts": len(extras),\n'
NEW_REPORT = (
    '        "extra_parts": len(extras),\n        "answer_ring": dict(ANSWER_RING) or None,\n'
)


def sha(p: Path) -> str:
    """sha256 of a file."""
    return hashlib.sha256(p.read_bytes()).hexdigest()


def patch_once(text: str, old: str, new: str) -> str:
    """Replace exactly one occurrence or fail."""
    assert text.count(old) == 1, (old[:60], text.count(old))
    return text.replace(old, new)


def main() -> None:
    assert sha(FROZEN_TAR) == FROZEN_SHA, "frozen bundle changed"
    shutil.rmtree(PATCHED, ignore_errors=True)
    src = PATCHED / "src"
    src.mkdir(parents=True)
    with tarfile.open(FROZEN_TAR) as t:
        t.extractall(src, filter="data")
    before = {}
    for s in SAMPLES:
        L = G.load(s, src)
        before[s] = G.measure(L, L.ring_pts)
    targets = [
        s
        for s in SAMPLES
        if before[s]["min_image_clear_px"] <= TOUCH_PX or before[s]["min_floor_clear_world"] <= 0
    ]
    cards = json.loads((src / "cards.json").read_text())
    card = cards["cards"]["G-160-S1"]
    assert "answer_rings" not in card
    rings, after = {}, {}
    for s in targets:
        L = G.load(s, src)
        R = G.design_ring(L, **DESIGN)
        after[s] = G.measure(L, R["centreline"], z=R["z"])
        after[s].update(z=R["z"], tucked=R["tucked"], margin_world=R["margin"])
        cl = R["centreline"][::2]  # 360 points
        pts_src = [
            [round(x / L.S + L.centre[0], 3), round(-y / L.S + L.centre[1], 3)] for x, y in cl
        ]
        spec = {
            "pts_src": pts_src,
            "z": round(R["z"], 5),
            "tube_r": G.TUBE_R,
            "answer": L.scales[L.answer]["text"],
            **DESIGN,
        }
        spec["spec_sha256"] = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
        rings[s] = spec
    card["answer_rings"] = rings
    (src / "cards.json").write_text(json.dumps(cards, indent=1))
    ra = src / "render_any.py"
    text = ra.read_text()
    text = patch_once(text, OLD_GLOBALS, NEW_GLOBALS)
    text = patch_once(text, OLD_STROKE, NEW_STROKE)
    text = patch_once(text, OLD_REPORT, NEW_REPORT)
    ra.write_text(text)
    tar = PATCHED / "bundle.tar.gz"
    with tarfile.open(tar, "w:gz") as t:
        for p in sorted(src.rglob("*")):
            if p.is_file():
                t.add(p, arcname=str(p.relative_to(src)), recursive=False)
    digest = sha(tar)
    info = {
        "sha256": digest,
        "path": f"/outputs/g160-rerender-20260925/source/{digest}/bundle.tar.gz",
        "bytes": tar.stat().st_size,
        "frozen_from": FROZEN_SHA,
        "targets": targets,
    }
    (PATCHED / "bundle.json").write_text(json.dumps(info, indent=2))
    (OUT / "cluster/measure.json").write_text(
        json.dumps({"before": before, "after_design": after}, indent=1)
    )
    for s in SAMPLES:
        b = before[s]
        line = (
            f"{s} ans={b['answer']} before: floor {b['min_floor_clear_world']:+.4f} w, "
            f"img {b['min_image_clear_px']:+.1f} px"
        )
        if s in after:
            a = after[s]
            line += (
                f" | after: floor {a['min_floor_clear_world']:+.4f} w, img "
                f"{a['min_image_clear_px']:+.1f} px, z {a['z']:.4f}, tucked {a['tucked']}"
            )
        print(line)
    print(digest)


if __name__ == "__main__":
    main()
