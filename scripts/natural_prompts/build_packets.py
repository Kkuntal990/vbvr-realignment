#!/usr/bin/env python3
"""Build per-clip review packets for the VBVR-Natural prompt adaptation.

For every clip in a pinned snapshot of the natural dataset this writes one packet
directory holding everything a prompt designer or reviewer needs to look at: the
abstract bench sample's first/final frames and prompt, the natural clip's key
frames, one labelled contact sheet, and a ``packet.json`` with provenance.

Each natural clip is joined to the bench sample with the same family and sample
number. The join is then checked two ways: the bench ``ground_truth.mp4`` must hash
to the snapshot's ``source_sha256``, and the bench ``prompt.txt`` must equal the
snapshot's ``source_prompt``. The hash alone cannot be the join key: O-25, G-45 and
O-52 each ship two bench samples with byte-identical ground-truth videos and
different prompts.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import shutil
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

logger = logging.getLogger(__name__)

FONT_PATH = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
CELL = 480
LABEL_H = 34
MID_FRACTIONS = (0.2, 0.4, 0.6, 0.8)
# Working copies agents read (long side, JPEG quality); the originals are kept as *_full.jpg.
# Small working images keep each agent request small; see BRIEF.md "Inputs".
WORKING_SIZES = {
    "sheet.jpg": (1280, 80),
    "natural_first.jpg": (768, 85),
    "natural_last.jpg": (768, 85),
    **{f"natural_mid{k}.jpg": (640, 82) for k in range(1, 5)},
}


def sha256(path: Path) -> str:
    """Return the hex SHA-256 of a file."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def index_bench(bench_root: Path) -> dict[tuple[str, str], Path]:
    """Map (family, sample) to its bench sample directory."""
    index = {}
    for gt in sorted(bench_root.glob("*/*/*/ground_truth.mp4")):
        family = gt.parent.parent.name.split("_", 1)[0]
        index[(family, gt.parent.name)] = gt.parent
    return index


def read_frames(video: Path, indices: list[int]) -> dict[int, np.ndarray]:
    """Decode the requested frame indices (RGB) from a video."""
    cap = cv2.VideoCapture(str(video))
    wanted = set(indices)
    frames, i = {}, 0
    while wanted:
        ok, frame = cap.read()
        if not ok:
            break
        if i in wanted:
            frames[i] = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            wanted.discard(i)
        i += 1
    cap.release()
    return frames


def frame_count(video: Path) -> int:
    """Count decodable frames (container metadata is not trusted)."""
    cap = cv2.VideoCapture(str(video))
    n = 0
    while cap.grab():
        n += 1
    cap.release()
    return n


def fit(img: Image.Image, size: int) -> Image.Image:
    """Letterbox an image into a square cell."""
    img = img.copy()
    img.thumbnail((size, size), Image.LANCZOS)
    cell = Image.new("RGB", (size, size), (40, 40, 40))
    cell.paste(img, ((size - img.width) // 2, (size - img.height) // 2))
    return cell


def labelled(img: Image.Image, text: str, font: ImageFont.FreeTypeFont) -> Image.Image:
    """Stack a label bar above a cell."""
    out = Image.new("RGB", (img.width, img.height + LABEL_H), (18, 18, 18))
    out.paste(img, (0, LABEL_H))
    ImageDraw.Draw(out).text((10, 5), text, fill=(255, 230, 120), font=font)
    return out


def contact_sheet(cells: list[tuple[Image.Image, str]], cols: int) -> Image.Image:
    """Arrange labelled cells in a grid."""
    font = ImageFont.truetype(FONT_PATH, 22)
    tiles = [labelled(fit(img, CELL), text, font) for img, text in cells]
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * CELL, rows * (CELL + LABEL_H)), (0, 0, 0))
    for k, tile in enumerate(tiles):
        sheet.paste(tile, ((k % cols) * CELL, (k // cols) * (CELL + LABEL_H)))
    return sheet


def build_packet(row: dict, snapshot: Path, bench_dir: Path, out: Path) -> dict:
    """Write one packet directory and return its packet record."""
    video = snapshot / row["video"]
    if sha256(video) != row["video_sha256"]:
        raise ValueError(f"video hash mismatch: {row['video']}")
    if sha256(bench_dir / "ground_truth.mp4") != row["source_sha256"]:
        raise ValueError(f"bench ground truth hash mismatch: {row['video']}")
    bench_prompt = (bench_dir / "prompt.txt").read_text(encoding="utf-8")
    if bench_prompt.strip() != row["source_prompt"].strip():
        raise ValueError(f"source prompt differs from bench prompt.txt: {row['video']}")
    out.mkdir(parents=True, exist_ok=True)
    n = frame_count(video)
    mids = [round(f * (n - 1)) for f in MID_FRACTIONS]
    frames = read_frames(video, [0, n - 1, *mids])
    nat_first = Image.fromarray(frames[0])
    nat_last = Image.fromarray(frames[n - 1])
    nat_first.save(out / "natural_first.jpg", quality=92)
    nat_last.save(out / "natural_last.jpg", quality=92)
    for k, idx in enumerate(mids):
        Image.fromarray(frames[idx]).save(out / f"natural_mid{k + 1}.jpg", quality=88)
    abs_first = Image.open(bench_dir / "first_frame.png").convert("RGB")
    abs_final = Image.open(bench_dir / "final_frame.png").convert("RGB")
    shutil.copyfile(bench_dir / "first_frame.png", out / "abstract_first.png")
    shutil.copyfile(bench_dir / "final_frame.png", out / "abstract_final.png")
    cells = [
        (abs_first, "ABSTRACT first frame"),
        (abs_final, "ABSTRACT final frame (GT)"),
        (nat_first, "NATURAL first frame"),
        (nat_last, f"NATURAL last frame ({n - 1})"),
    ] + [
        (Image.fromarray(frames[idx]), f"NATURAL frame {idx} ({int(f * 100)}%)")
        for idx, f in zip(mids, MID_FRACTIONS)
    ]
    contact_sheet(cells, cols=4).save(out / "sheet.jpg", quality=88)
    for name, (size, quality) in WORKING_SIZES.items():
        full = out / name.replace(".jpg", "_full.jpg")
        (out / name).replace(full)
        img = Image.open(full)
        img.thumbnail((size, size), Image.LANCZOS)
        img.save(out / name, quality=quality)
    packet = {
        "family": row["family"],
        "sample": row["sample"],
        "variant": row["variant"],
        "video": row["video"],
        "video_sha256": row["video_sha256"],
        "bench_sample_dir": str(bench_dir),
        "bench_gt_sha256": row["source_sha256"],
        "source_prompt": row["source_prompt"],
        "current_natural_description": row["prompt"],
        "domain_key": row["domain_key"],
        "fps": float(row["fps"]),
        "frames": n,
        "abstract_size": list(abs_first.size),
        "natural_size": list(nat_first.size),
        "mid_frame_indices": mids,
        "files": sorted(p.name for p in out.iterdir()),
    }
    (out / "packet.json").write_text(json.dumps(packet, indent=2, ensure_ascii=False) + "\n")
    return packet


def main() -> None:
    """Build packets for every row of the snapshot's metadata.csv."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--bench-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--families", help="comma-separated subset; merged into an existing index")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    rows = list(csv.DictReader((args.snapshot / "metadata.csv").open(encoding="utf-8")))
    subset = set(args.families.split(",")) if args.families else None
    if subset:
        rows = [r for r in rows if r["family"] in subset]
    bench = index_bench(args.bench_root)
    logger.info("bench samples indexed: %d; clips: %d", len(bench), len(rows))
    index = []
    for row in rows:
        bench_dir = bench.get((row["family"], row["sample"]))
        if bench_dir is None:
            raise ValueError(f"no bench sample for {row['video']}")
        out = args.out / row["family"] / row["sample"]
        index.append(build_packet(row, args.snapshot, bench_dir, out))
        logger.info("%s/%s ok", row["family"], row["sample"])
    index_path = args.out / "index.json"
    if subset and index_path.exists():
        rebuilt = {(p["family"], p["sample"]) for p in index}
        kept = [
            p
            for p in json.loads(index_path.read_text())
            if (p["family"], p["sample"]) not in rebuilt
        ]
        index = kept + index
    index_path.write_text(json.dumps(index, indent=1, ensure_ascii=False) + "\n")
    logger.info("wrote %d packets", len(index))


if __name__ == "__main__":
    main()
