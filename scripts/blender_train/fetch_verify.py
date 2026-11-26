"""Fetch a render run from the PVC, verify every clip and build a review sheet.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/fetch_verify.py --run o53-probe1

Writes ``outputs/blender-train-1m/runs/<run>/{verify.json,sheet.jpg}``. The sheet puts the
abstract source (first / middle / last frame, when staged locally) above the natural
render's key frames for every clip, so a person can judge look and fidelity side by side.
"""

from __future__ import annotations

import argparse
import io
import json
import logging
import subprocess
import tarfile
from pathlib import Path

import cv2
from PIL import Image, ImageDraw

from think_gen.blender_train.cluster import NS, POD, REMOTE
from think_gen.blender_train.verify import anchor_controls, identity_control, verify_clip

logger = logging.getLogger(__name__)
TILE = 256


def fetch(run: str, dest: Path) -> None:
    """Stream ``runs/<run>`` from the PVC into ``dest`` (overwrites files)."""
    cmd = [
        "kubectl",
        "-n",
        NS,
        "exec",
        POD,
        "--",
        "tar",
        "-C",
        f"{REMOTE}/runs/{run}",
        "-cf",
        "-",
        ".",
    ]
    data = subprocess.run(cmd, capture_output=True, check=True).stdout
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        t.extractall(dest, filter="data")


def source_frames(src: Path, idx: list[int]) -> list[Image.Image]:
    """Frames ``idx`` (0-based) of a source clip; empty when the clip is not staged."""
    cap = cv2.VideoCapture(str(src))
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(f)
    if not frames:
        return []
    return [
        Image.fromarray(cv2.cvtColor(frames[min(i, len(frames) - 1)], cv2.COLOR_BGR2RGB))
        for i in idx
    ]


def sheet(run_dir: Path, results: list[dict], source_root: Path) -> None:
    """Two rows per clip: abstract source over natural render (key frames)."""
    rows = []
    for r in results:
        d = run_dir / "clips" / r["clip"]
        fam, cid = r["clip"].rsplit("_", 1)
        paths = sorted((d / "frames").glob("frame_*.png"))
        if len(paths) > 5:
            paths = [paths[i] for i in (0, len(paths) // 3, 2 * len(paths) // 3, -1)]
        rendered = [Image.open(p) for p in paths]
        # Source frames at the same (0-based) frame numbers as the rendered key frames.
        idx = [int(p.stem.split("_")[1]) - 1 for p in paths]
        src = source_frames(source_root / fam / cid / "ground_truth.mp4", idx)
        label = f"{r['clip']}  {'PASS' if r['passed'] else 'FAIL ' + '; '.join(r['reasons'])[:150]}"
        rows.append((label, src, rendered))
    cols = max((max(len(s), len(x)) for _, s, x in rows), default=1)
    im = Image.new("RGB", (cols * TILE, len(rows) * (2 * TILE + 18)), "white")
    d = ImageDraw.Draw(im)
    for i, (label, src, rendered) in enumerate(rows):
        y = i * (2 * TILE + 18)
        d.text((4, y + 3), label, fill="black")
        for j, f in enumerate(src):
            im.paste(f.convert("RGB").resize((TILE, TILE)), (j * TILE, y + 18))
        for j, f in enumerate(rendered):
            im.paste(f.convert("RGB").resize((TILE, TILE)), (j * TILE, y + 18 + TILE))
    im.save(run_dir / "sheet.jpg", quality=85)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--out", type=Path, default=Path("outputs/blender-train-1m/runs"))
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--no-fetch", action="store_true")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    run_dir = a.out / a.run
    if not a.no_fetch:
        fetch(a.run, run_dir)
    records = {}
    for jf in sorted((run_dir / "jobs").glob("*.jsonl")):
        for line in jf.read_text().splitlines():
            if line.strip():
                rec = json.loads(line)["record"]
                records[f"{rec['family']}_{rec['clip_id']}"] = rec
    results = []
    for name, rec in sorted(records.items()):
        d = run_dir / "clips" / name
        if not d.exists():
            results.append({"clip": name, "passed": False, "reasons": ["not rendered"]})
            continue
        r = verify_clip(d, rec).to_dict()
        if (d / "manifest.json").exists():
            ctl = anchor_controls(d, rec)
            ctl["identity_relabel"] = identity_control(d, rec)
            r["controls_wrongly_passed"] = [k for k, v in ctl.items() if v]
        results.append(r)
    passed = sum(r["passed"] for r in results)
    blind = sum(bool(r.get("controls_wrongly_passed")) for r in results)
    summary = {
        "run": a.run,
        "clips": len(results),
        "passed": passed,
        "clips_with_blind_controls": blind,
        "results": results,
    }
    (run_dir / "verify.json").write_text(json.dumps(summary, indent=1) + "\n")
    sheet(run_dir, [r for r in results if (run_dir / "clips" / r["clip"]).exists()], a.source)
    logger.info(
        "%s: %d/%d passed, %d clips with a blind control; sheet %s",
        a.run, passed, len(results), blind, run_dir / "sheet.jpg",
    )  # fmt: skip
    for r in results:
        if not r["passed"]:
            logger.info("  FAIL %s %s", r["clip"], r["reasons"][:3])


if __name__ == "__main__":
    main()
