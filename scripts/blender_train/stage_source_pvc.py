"""Stage 200 source clips per family on the PVC (run inside the cluster via cluster_run.py).

Usage::

    .venv/bin/python scripts/blender_train/stage_source_pvc.py --families G-6,G-26 [--workers 16]

For each family, takes the first 200 sample folders (sorted) of ``/outputs/vbvr/<generator>``
and writes ``outputs/blender-train-1m/source/<F>/<id>/`` with ground_truth.mp4,
first_frame.png, final_frame.png, params.json and prompt.txt. Also warms the per-family
parquet and v8-prompt caches. A family that already has 200 clips is skipped.
"""

from __future__ import annotations

import argparse
import json
import shutil
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2

from think_gen.blender_train.params import clip_id_from_video, iter_family

OUT = Path("outputs/blender-train-1m/source")
VBVR = Path("/outputs/vbvr")
N = 200


def read_frames(path: Path) -> list:
    """All frames of a video; empty if it cannot be read in full."""
    cap = cv2.VideoCapture(str(path))
    want = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    frames = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        frames.append(fr)
    return frames if frames and (want <= 0 or len(frames) == want) else []


def needs_repair(d: Path) -> bool:
    """True if a staged clip folder is incomplete or its frame count is wrong."""
    names = ("ground_truth.mp4", "first_frame.png", "final_frame.png", "params.json", "prompt.txt")
    if not all((d / n).exists() for n in names):
        return True
    frames = json.loads((d / "params.json").read_text())["frames"]
    cap = cv2.VideoCapture(str(d / "ground_truth.mp4"))
    return int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) != frames


def stage(fam: str, repair: bool = False) -> str:
    """Stage one family (or, with ``repair``, re-stage its incomplete clips)."""
    cv2.setNumThreads(1)
    dest = OUT / fam
    have = [p for p in dest.iterdir() if (p / "params.json").exists()] if dest.exists() else []
    clips = {c.video: c for c in iter_family(fam)}  # also warms both caches
    bad: set[str] = set()
    if repair and dest.exists():
        bad = {p.name for p in dest.iterdir() if p.is_dir() and needs_repair(p)}
        if not bad:
            return f"{fam} ok"
    elif len(have) >= N:
        return f"{fam} already {len(have)}"
    gen = next(VBVR.glob(f"{fam}_*"))
    task = sorted(p for p in gen.iterdir() if p.is_dir())[0]
    samples = sorted(p for p in task.iterdir() if (p / "ground_truth.mp4").exists())[:N]
    n = 0
    for s in samples:
        rel = f"{gen.name}/{task.name}/{s.name}/ground_truth.mp4"
        clip = clips.get(rel)
        if clip is None:
            continue
        if repair and clip_id_from_video(rel) not in bad:
            continue
        d = dest / clip_id_from_video(rel)
        frames = []
        for _attempt in range(3):  # CephFS read timeouts truncate a read; retry it
            frames = read_frames(s / "ground_truth.mp4")
            if frames:
                break
        if not frames:
            continue
        d.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(d / "first_frame.png"), frames[0])
        cv2.imwrite(str(d / "final_frame.png"), frames[-1])
        shutil.copy2(s / "ground_truth.mp4", d / "ground_truth.mp4")
        meta = {"video": clip.video, "frames": len(frames), "parameters": clip.parameters}
        (d / "params.json").write_text(json.dumps(meta, indent=1))
        (d / "prompt.txt").write_text(clip.prompt)
        n += 1
    return f"{fam} {'repaired' if repair else 'staged'} {n}" + (f" of {len(bad)}" if repair else "")


def warm_caches(fams: list[str]) -> None:
    """Write every family's parquet slice and v8-prompt slice in one pass each, in the
    exact cache format of :mod:`think_gen.blender_train.params` (so pool workers never
    load the 1M-row files)."""
    import pandas as pd

    from think_gen.blender_train import params

    pq = str(params.DEFAULT_PARQUET)
    for fam in fams:
        params._family_table(pq, fam)
    src = Path(params.DEFAULT_PROMPTS)
    st = src.stat()
    stamp = f"{st.st_size}:{int(st.st_mtime)}"
    cdir = src.parent / f"{src.name}.by-family"
    cdir.mkdir(parents=True, exist_ok=True)
    todo = [
        f
        for f in fams
        if not (cdir / f"{f}.json").exists()
        or json.loads((cdir / f"{f}.json").read_text()).get("stamp") != stamp
    ]
    if not todo:
        return
    out: dict[str, dict] = {f: {} for f in todo}
    for chunk in pd.read_csv(src, chunksize=200_000):
        fam_col = chunk["video"].str.split("_", n=1).str[0]
        for f in todo:
            sub = chunk[fam_col == f]
            out[f].update(zip(sub["video"], sub["prompt"]))
    for f, prompts in out.items():
        tmp = cdir / f"{f}.json.tmp"
        tmp.write_text(json.dumps({"stamp": stamp, "prompts": prompts}))
        tmp.replace(cdir / f"{f}.json")
    print("warmed caches for", len(fams), "families", flush=True)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--families", required=True)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--repair", action="store_true", help="re-stage incomplete clip folders")
    a = ap.parse_args()
    fams = a.families.split(",")
    if not a.repair:
        warm_caches(fams)
    with ProcessPoolExecutor(a.workers) as ex:
        for line in ex.map(stage, fams, [a.repair] * len(fams)):
            print(line, flush=True)


if __name__ == "__main__":
    main()
