"""Natural gate, review half: blind visual-review packets for generated Blender/photoreal videos.

Natural counterpart of ``quality_gate_packets.py``; protocol
``docs/analysis/quality-gate-natural-2026-11-30.md`` (incl. amendment 1). Presentation parity
between model packets and hidden controls (Codex pipeline review, 2026-11-30):

- every packet's INPUT tile is the item's own conditioning image (what the model received),
  cropped to the content box;
- every candidate video arrives in the campaign's delivery format: positive controls are the
  reference through the campaign path (``campaign_format_video``), negative controls are the
  conditioning image held still through the same path (``campaign_still_video``), so size,
  frame rate, frame count, codec and metadata match a generated video;
- controls are drawn only from eligible items: no declared reference-invalid or unsupported
  item, and a negative control only where the reference visibly changes (first vs last
  frame mean absolute difference above ``--min-change``);
- decoded frame counts are checked against the receipts and the manifest.

Packets: ``sheet.jpg`` (INPUT | REFERENCE final | GENERATED final; 8 reference frames; 16
generated frames), ``packet.json``, ``video.mp4``, ``reference.mp4``; frames keep their
aspect ratio. Packet ids are random and unique; ``mapping.json`` (coordinator only) maps
them back. ``batches/<stream>-<k>.txt`` gives each review stream its own shuffle of the main
packets; ``--retest`` model packets get ``--retest-runs`` extra copies with fresh ids, in
their own batches (``R<run>-<k>``), for test-retest reliability. ``hashes.json`` freezes
every reviewer-facing file and batch. The output folder must not exist yet.

Run with VBVR-EvalKit-natural's ``.venv-legacy`` interpreter (cv2, numpy, PIL).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import secrets
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from quality_gate_natural_score import (  # noqa: E402
    campaign_format_video,
    campaign_still_video,
    preflight,
)
from quality_gate_packets import label, pick, read_frames  # noqa: E402
from quality_gate_score import frames_for  # noqa: E402

BIG_W, SMALL_W = 400, 200


def fit(img: np.ndarray, w: int, h: int) -> Image.Image:
    """Letterbox ``img`` into a w x h tile, keeping its aspect ratio."""
    im = Image.fromarray(img).convert("RGB")
    s = min(w / im.width, h / im.height)
    size = (max(1, round(im.width * s)), max(1, round(im.height * s)))
    im = im.resize(size, Image.Resampling.LANCZOS)
    tile = Image.new("RGB", (w, h), (20, 20, 20))
    tile.paste(im, ((w - im.width) // 2, (h - im.height) // 2))
    return tile


def build_sheet(first: np.ndarray, ref: list[np.ndarray], gen: list[np.ndarray]) -> Image.Image:
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 14)
    except OSError:
        font = ImageFont.load_default()
    aspect = gen[0].shape[0] / gen[0].shape[1]  # h / w of the delivered view
    big_h, small_h = round(BIG_W * aspect), round(SMALL_W * aspect)
    width, head = 8 * SMALL_W, 22
    height = head + big_h + head + small_h + head + 2 * (small_h + 4)
    sheet = Image.new("RGB", (width, height), (40, 40, 40))
    draw = ImageDraw.Draw(sheet)
    y = head
    row1 = [
        ("INPUT first frame", first),
        ("REFERENCE final", ref[-1]),
        ("GENERATED final", gen[-1]),
    ]
    for col, (name, img) in enumerate(row1):
        x = col * (BIG_W + 16)
        sheet.paste(fit(img, BIG_W, big_h), (x, y))
        label(draw, (x + 4, y - 18), name, font)
    y += big_h + head
    label(draw, (4, y - 18), f"REFERENCE solution ({len(ref)} frames, 8 shown)", font)
    for k, (i, img) in enumerate(pick(ref, 8)):
        sheet.paste(fit(img, SMALL_W, small_h), (k * SMALL_W, y))
        label(draw, (k * SMALL_W + 2, y + 2), f"r{i}", font)
    y += small_h + head
    label(draw, (4, y - 18), f"GENERATED video ({len(gen)} frames, 16 shown in order)", font)
    for k, (i, img) in enumerate(pick(gen, 16)):
        row, col = divmod(k, 8)
        sheet.paste(fit(img, SMALL_W, small_h), (col * SMALL_W, y + row * (small_h + 4)))
        label(draw, (col * SMALL_W + 2, y + row * (small_h + 4) + 2), f"g{i}", font)
    return sheet


def declared(paths: list[Path]) -> tuple[set, set]:
    """(item-level, family-level) exclusions from the adapter declarations."""
    items, cells = set(), set()
    for path in paths:
        for d in json.loads(path.read_text()):
            if d.get("samples"):
                items |= {(d["domain"], d["family"], s) for s in d["samples"]}
            else:
                cells.add((d["domain"], d["family"]))
    return items, cells


def visible_change(video: Path, size: tuple[int, int]) -> float:
    """Mean absolute difference (0-255) between first and last frame at the view size."""
    frames = read_frames(video)
    a = cv2.resize(frames[0], size, interpolation=cv2.INTER_AREA).astype(np.float32)
    b = cv2.resize(frames[-1], size, interpolation=cv2.INTER_AREA).astype(np.float32)
    return float(np.abs(a - b).mean())


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", type=Path, action="append", required=True)
    p.add_argument("--configuration", required=True)
    p.add_argument("--receipts", type=Path, required=True)
    p.add_argument("--conditioning", type=Path, required=True)
    p.add_argument("--declarations", type=Path, action="append", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--seed", type=int, default=20261130)
    p.add_argument("--controls", default="campaign_format:15,frozen:15", help="per domain")
    p.add_argument("--min-change", type=float, default=6.0)
    p.add_argument("--streams", default="A,B,C,D")
    p.add_argument("--batch-size", type=int, default=25)
    p.add_argument("--retest", type=int, default=50, help="model packets, split over domains")
    p.add_argument("--retest-runs", type=int, default=2)
    args = p.parse_args()
    if args.out.exists() and any(args.out.iterdir()):
        raise SystemExit(f"{args.out} is not empty: build every packet set into a fresh folder")

    rng = random.Random(args.seed)
    bad_items, bad_cells = declared(args.declarations)
    jobs, used = [], set()
    for mpath in args.manifest:
        manifest = json.loads(mpath.read_text())
        domain, root = manifest["domain"], Path(manifest["source"]["root"])
        checked = preflight(
            manifest["records"], args.configuration, args.receipts, args.conditioning
        )
        if not all(c["ok"] for c in checked.values()):
            raise SystemExit(f"{domain}: preflight failed")
        eligible_pos, eligible_neg = [], []
        for r in manifest["records"]:
            rec = checked[r["record_id"]]["receipt"]
            item = {"r": r, "root": root, "rec": rec}
            jobs.append(("model", item, Path(rec["view"]), rec["view_meta"]["frames"]))
            if (domain, r["family"]) in bad_cells or (
                domain,
                r["family"],
                r["sample"],
            ) in bad_items:
                continue
            eligible_pos.append(item)
            w, h = rec["content_box"][2:]
            if visible_change(root / r["video"]["path"], (w, h)) > args.min_change:
                eligible_neg.append(item)
        print(
            json.dumps(
                {
                    "domain": domain,
                    "eligible_pos": len(eligible_pos),
                    "eligible_neg": len(eligible_neg),
                }
            ),
            flush=True,
        )
        for spec in filter(None, args.controls.split(",")):
            name, _, count = spec.partition(":")
            pool = eligible_pos if name == "campaign_format" else eligible_neg
            for item in rng.sample(pool, int(count)):
                r, rec = item["r"], item["rec"]
                duration = float(r["media"]["duration_seconds"])
                cache = args.cache / domain / name
                if name == "campaign_format":
                    video = campaign_format_video(
                        item["root"] / r["video"]["path"], duration, rec["content_box"], cache, ""
                    )
                elif name == "frozen":
                    png = args.conditioning / domain / r["family"] / f"{r['sample']}.png"
                    video = campaign_still_video(png, duration, rec["content_box"], cache)
                else:
                    raise SystemExit(f"unknown control {name}")
                jobs.append((f"control:{name}", item, video, frames_for(duration)))
    rng.shuffle(jobs)

    out_packets = args.out / "packets"
    out_packets.mkdir(parents=True)
    mapping, order = {}, []

    def new_id() -> str:
        while True:
            pid = secrets.token_hex(4)
            if pid not in used:
                used.add(pid)
                return pid

    def write_packet(pid: str, kind: str, item: dict, video: Path, expect: int) -> None:
        r, rec, root = item["r"], item["rec"], item["root"]
        x, y, w, h = rec["content_box"]
        png = args.conditioning / r["domain"] / r["family"] / f"{r['sample']}.png"
        first = np.array(Image.open(png).convert("RGB").crop((x, y, x + w, y + h)))
        ref = read_frames(root / r["video"]["path"])
        gen = read_frames(video)
        if len(gen) != expect:
            raise SystemExit(f"{pid}: decoded {len(gen)} generated frames, expected {expect}")
        if len(ref) != int(r["media"]["frames"]):
            raise SystemExit(
                f"{pid}: decoded {len(ref)} reference frames, expected {r['media']['frames']}"
            )
        folder = out_packets / pid
        folder.mkdir()
        build_sheet(first, ref, gen).save(folder / "sheet.jpg", quality=90)
        shutil.copyfile(video, folder / "video.mp4")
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
        mapping[pid] = {
            "configuration": args.configuration if kind == "model" else kind,
            "record_id": r["record_id"],
            "family": r["family"],
            "sample": r["sample"],
            "domain": r["domain"],
            "paired_item_id": r.get("paired_item_id"),
            "video_sha256": sha256(folder / "video.mp4"),
        }

    for n, (kind, item, video, expect) in enumerate(jobs):
        pid = new_id()
        write_packet(pid, kind, item, video, expect)
        order.append(pid)
        if (n + 1) % 100 == 0:
            print(json.dumps({"packets_built": n + 1}), flush=True)

    # Test-retest copies: the same content under fresh ids, in their own batches.
    model_pids = [pid for pid in order if not mapping[pid]["configuration"].startswith("control:")]
    retest = []
    for domain in sorted({mapping[pid]["domain"] for pid in model_pids}):
        pool = [pid for pid in model_pids if mapping[pid]["domain"] == domain]
        retest += rng.sample(pool, args.retest // 2)
    copies = {}
    for run in range(2, 2 + args.retest_runs):
        copies[run] = []
        for src in retest:
            pid = new_id()
            shutil.copytree(out_packets / src, out_packets / pid)
            meta = json.loads((out_packets / pid / "packet.json").read_text())
            meta.update(packet_id=pid, sheet=str((out_packets / pid / "sheet.jpg").resolve()))
            (out_packets / pid / "packet.json").write_text(json.dumps(meta, indent=1))
            mapping[pid] = {**mapping[src], "retest_of": src, "retest_run": run}
            copies[run].append(pid)

    batches = args.out / "batches"
    batches.mkdir()
    for stream in filter(None, args.streams.split(",")):
        ids = list(order)
        random.Random(f"{args.seed}-{stream}").shuffle(ids)
        for k in range(0, len(ids), args.batch_size):
            (batches / f"{stream}-{k // args.batch_size}.txt").write_text(
                "\n".join(ids[k : k + args.batch_size]) + "\n"
            )
    for run, ids in copies.items():
        ids = list(ids)
        random.Random(f"{args.seed}-R{run}").shuffle(ids)
        for k in range(0, len(ids), args.batch_size):
            (batches / f"R{run}-{k // args.batch_size}.txt").write_text(
                "\n".join(ids[k : k + args.batch_size]) + "\n"
            )

    # Verification and freeze.
    n_model = sum(1 for pid in order if not mapping[pid]["configuration"].startswith("control:"))
    if len(set(mapping)) != len(mapping) or len(order) != len(set(order)):
        raise SystemExit("duplicate packet ids")
    for stream in filter(None, args.streams.split(",")):
        ids = [x for f in sorted(batches.glob(f"{stream}-*.txt")) for x in f.read_text().split()]
        if sorted(ids) != sorted(order):
            raise SystemExit(f"stream {stream} does not cover every main packet exactly once")
    (args.out / "mapping.json").write_text(json.dumps(mapping, indent=1))
    (args.out / "order.json").write_text(json.dumps(order, indent=1))
    hashes = {
        str(f.relative_to(args.out)): sha256(f)
        for f in sorted(list(out_packets.rglob("*")) + list(batches.glob("*.txt")))
        if f.is_file()
    }
    (args.out / "hashes.json").write_text(json.dumps(hashes, indent=0))
    print(
        json.dumps(
            {
                "main_packets": len(order),
                "model": n_model,
                "controls": len(order) - n_model,
                "retest_copies": sum(len(v) for v in copies.values()),
                "files_hashed": len(hashes),
            }
        )
    )


if __name__ == "__main__":
    main()
