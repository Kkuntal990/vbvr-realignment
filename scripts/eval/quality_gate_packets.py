"""Quality gate, review half: build blind visual-review packets for generated abstract videos.

One packet per (configuration, item). The packet shows what a careful human judge needs and
nothing that reveals the automatic score or which model made the video:

- ``sheet.jpg``  three rows:
    1. INPUT first frame | REFERENCE final frame | GENERATED final frame (each 320 px),
    2. REFERENCE solution: 8 frames evenly spaced over the reference video,
    3-4. GENERATED video: 16 frames evenly spaced (first and last included),
- ``packet.json`` packet id, task prompt and frame counts,
- ``video.mp4`` / ``reference.mp4`` the generated and reference videos, for extra frames.

Hidden attention checks (``--controls``) are mixed in as ordinary packets.

The mapping from packet id to configuration/record is written to ``<out>/mapping.json``,
which reviewers never read. Packet ids are random and the packet order is shuffled, so
neither the id nor the position reveals the configuration.

Run with VBVR-EvalKit-natural's ``.venv-legacy`` interpreter (cv2, numpy, PIL).
"""

from __future__ import annotations

import argparse
import json
import random
import secrets
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

BIG, SMALL = 320, 160


def read_frames(path: Path) -> list[np.ndarray]:
    cap = cv2.VideoCapture(str(path))
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    cap.release()
    if not frames:
        raise ValueError(f"no frames decoded from {path}")
    return frames


def pick(frames: list[np.ndarray], n: int) -> list[tuple[int, np.ndarray]]:
    idx = sorted({round(i * (len(frames) - 1) / (n - 1)) for i in range(n)})
    return [(i, frames[i]) for i in idx]


def tile(img: np.ndarray, size: int) -> Image.Image:
    return Image.fromarray(img).convert("RGB").resize((size, size), Image.Resampling.LANCZOS)


def label(draw: ImageDraw.ImageDraw, xy: tuple[int, int], text: str, font) -> None:
    x, y = xy
    box = draw.textbbox((x, y), text, font=font)
    draw.rectangle((box[0] - 2, box[1] - 1, box[2] + 2, box[3] + 1), fill=(0, 0, 0))
    draw.text((x, y), text, fill=(255, 255, 0), font=font)


def build_sheet(first: np.ndarray, ref: list[np.ndarray], gen: list[np.ndarray]) -> Image.Image:
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 14)
    except OSError:
        font = ImageFont.load_default()
    width = 8 * SMALL
    head = 22
    height = head + BIG + head + SMALL + head + 2 * (SMALL + 4)
    sheet = Image.new("RGB", (width, height), (40, 40, 40))
    draw = ImageDraw.Draw(sheet)
    y = head
    for col, (name, img) in enumerate(
        [("INPUT first frame", first), ("REFERENCE final", ref[-1]), ("GENERATED final", gen[-1])]
    ):
        x = col * (BIG + 16)
        sheet.paste(tile(img, BIG), (x, y))
        label(draw, (x + 4, y - 18), name, font)
    y += BIG + head
    label(draw, (4, y - 18), f"REFERENCE solution ({len(ref)} frames, 8 shown)", font)
    for k, (i, img) in enumerate(pick(ref, 8)):
        sheet.paste(tile(img, SMALL), (k * SMALL, y))
        label(draw, (k * SMALL + 2, y + 2), f"r{i}", font)
    y += SMALL + head
    label(draw, (4, y - 18), f"GENERATED video ({len(gen)} frames, 16 shown in order)", font)
    for k, (i, img) in enumerate(pick(gen, 16)):
        row, col = divmod(k, 8)
        sheet.paste(tile(img, SMALL), (col * SMALL, y + row * (SMALL + 4)))
        label(draw, (col * SMALL + 2, y + row * (SMALL + 4) + 2), f"g{i}", font)
    return sheet


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", type=Path, required=True, help="abstract manifest.json")
    p.add_argument("--receipts", action="append", required=True, metavar="CID=DIR")
    p.add_argument("--conditioning", action="append", required=True, metavar="CID=DIR")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--seed", type=int, default=20261127)
    p.add_argument(
        "--controls",
        default="campaign_format:8,frozen:4",
        help="hidden attention-check packets, NAME:COUNT (campaign_format = reference in the "
        "generated format, expected correct; frozen = first frame held, expected incorrect)",
    )
    p.add_argument("--cache", type=Path, help="control video cache (shared with scoring)")
    args = p.parse_args()

    manifest = json.loads(args.manifest.read_text())
    root = Path(manifest["source"]["root"])
    by_id = {r["record_id"]: r for r in manifest["records"]}
    cond = dict(spec.split("=", 1) for spec in args.conditioning)
    jobs = []
    for spec in args.receipts:
        cid, _, folder = spec.partition("=")
        for receipt in sorted(Path(folder, "receipts", "abstract").rglob("*.json")):
            rec = json.loads(receipt.read_text())
            if rec.get("status") == "ready" and rec["record_id"] in by_id:
                jobs.append((cid, rec))
    rng = random.Random(args.seed)
    # Hidden attention checks, built from the same items through the scorer's own control code.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from quality_gate_score import campaign_format_predictions, frozen_predictions

    cache = args.cache or args.out / "cache"
    items = sorted({rec["record_id"] for _, rec in jobs})
    for spec in filter(None, args.controls.split(",")):
        name, _, count = spec.partition(":")
        chosen = [by_id[i] for i in rng.sample(items, int(count))]
        if name == "campaign_format":
            rows = campaign_format_predictions(chosen, root, cache / "campaign_format")
        elif name == "frozen":
            rows = frozen_predictions({**manifest, "records": chosen}, root, cache / "frozen")
        else:
            raise SystemExit(f"unknown control {name}")
        for row in rows:
            jobs.append(
                (f"control:{name}", {"record_id": row["record_id"], "view": row["video_path"]})
            )
    rng.shuffle(jobs)
    args.out.mkdir(parents=True, exist_ok=True)
    mapping, order = {}, []
    for cid, rec in jobs:
        r = by_id[rec["record_id"]]
        pid = secrets.token_hex(4)
        key = f"{r['family']}/{r['sample']}"
        if cid.startswith("control:"):
            first = np.array(Image.open(root / r["first_frame"]["path"]).convert("RGB"))
        else:
            first = np.array(Image.open(Path(cond[cid]) / "abstract" / f"{key}.png").convert("RGB"))
        ref = read_frames(root / r["video"]["path"])
        gen = read_frames(Path(rec["view"]))
        folder = args.out / "packets" / pid
        folder.mkdir(parents=True, exist_ok=True)
        build_sheet(first, ref, gen).save(folder / "sheet.jpg", quality=90)
        shutil.copyfile(rec["view"], folder / "video.mp4")
        shutil.copyfile(root / r["video"]["path"], folder / "reference.mp4")
        (folder / "packet.json").write_text(
            json.dumps(
                {
                    "packet_id": pid,
                    "prompt": r["prompt_text"],
                    "reference_frames": len(ref),
                    "generated_frames": len(gen),
                    "sheet": str((folder / "sheet.jpg").resolve()),
                },
                indent=1,
            )
        )
        mapping[pid] = {"configuration": cid, "record_id": r["record_id"], "family": r["family"]}
        order.append(pid)
    (args.out / "mapping.json").write_text(json.dumps(mapping, indent=1))
    (args.out / "order.json").write_text(json.dumps(order, indent=1))
    print(json.dumps({"packets": len(order)}))


if __name__ == "__main__":
    main()
