"""Export a reviewable before/after sample for every family the rewrite touched.

Diffs the shipped v2 metadata against its reorg base, so the export shows exactly what was
written rather than what the edit table intended. For each changed family it samples N clips,
decodes the FIRST FRAME - the only frame the model sees at inference, and the one that has to
carry any value the prompt no longer states - and writes a manifest pairing the image with
both prompts.

    python export_edit_examples.py --n 5 --out-dir /outputs/analysis/edit_examples
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import random
from collections import defaultdict
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

csv.field_size_limit(10**9)


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--base", type=Path, default=Path("/outputs/vbvr-reorg/Wan2.2-TI2V-5B/metadata.csv")
    )
    p.add_argument("--v2", type=Path, default=Path("/outputs/vbvr-v2/Wan2.2-TI2V-5B/metadata.csv"))
    p.add_argument("--vbvr-base", type=Path, default=Path("/outputs/vbvr"))
    p.add_argument("--out-dir", type=Path, default=Path("/outputs/analysis/edit_examples"))
    p.add_argument("--n", type=int, default=5, help="examples per family")
    p.add_argument("--image-px", type=int, default=512)
    p.add_argument("--seed", type=int, default=20260820)
    return p.parse_args()


def first_frame(video: Path, px: int):
    """Return the first frame of a clip as a PIL image, or None."""
    import cv2
    from PIL import Image

    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        return None
    ok, frame = cap.read()
    cap.release()
    if not ok:
        return None
    img = Image.fromarray(frame[:, :, ::-1])
    img.thumbnail((px, px))
    return img


def main() -> None:
    """Sample changed clips per family and write frames plus a manifest."""
    args = parse_args()
    rng = random.Random(args.seed)

    with args.base.open(newline="", encoding="utf-8") as fh:
        base = {r["video"]: r["prompt"] for r in csv.DictReader(fh)}
    with args.v2.open(newline="", encoding="utf-8") as fh:
        v2 = {r["video"]: r["prompt"] for r in csv.DictReader(fh)}

    changed: dict[str, list[str]] = defaultdict(list)
    for vid, prompt in v2.items():
        if vid in base and base[vid] != prompt:
            changed[vid.split("/")[0]].append(vid)
    logger.info(
        "changed families: %d, changed rows: %d",
        len(changed),
        sum(len(v) for v in changed.values()),
    )

    args.out_dir.mkdir(parents=True, exist_ok=True)
    manifest = []
    for fam in sorted(changed):
        vids = sorted(changed[fam])
        rng.shuffle(vids)
        # Prefer distinct BEFORE prompts: five clips that all shipped the same original text
        # show the edit once, not five times.
        seen: set[str] = set()
        picked: list[str] = []
        for vid in vids:
            if base[vid] not in seen:
                seen.add(base[vid])
                picked.append(vid)
            if len(picked) >= args.n:
                break
        for vid in vids:
            if len(picked) >= args.n:
                break
            if vid not in picked:
                picked.append(vid)

        kept = 0
        for vid in picked:
            img = first_frame(args.vbvr_base / vid, args.image_px)
            if img is None:
                logger.warning("undecodable: %s", vid)
                continue
            name = f"{fam.split('_data-gen')[0]}__{Path(vid).parent.name}.png"
            img.save(args.out_dir / name)
            manifest.append(
                {
                    "family": fam,
                    "family_code": fam.split("_")[0],
                    "video": vid,
                    "image": name,
                    "before": base[vid],
                    "after": v2[vid],
                    "chars_before": len(base[vid]),
                    "chars_after": len(v2[vid]),
                }
            )
            kept += 1
        logger.info(
            "%-46s %d rows changed, %d examples exported",
            fam.split("_data-gen")[0][:46],
            len(changed[fam]),
            kept,
        )

    (args.out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1))
    counts = {f.split("_")[0]: len(v) for f, v in sorted(changed.items())}
    (args.out_dir / "changed_counts.json").write_text(json.dumps(counts, indent=1))
    print(f"\nwrote {len(manifest)} examples over {len(changed)} families to {args.out_dir}")
    print(json.dumps(counts, indent=1))


if __name__ == "__main__":
    main()
