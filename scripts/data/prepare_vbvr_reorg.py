"""Build a DiffSynth ``metadata.csv`` for **VBVR-Reorganized** by re-prompting our clips.

``May-apple/VBVR-Reorganized`` is a derivative of VBVR: it partitions every task
into **Pure_Reasoning** (PR) vs **Instruction_Following** (IF) and *rewrites the
PR prompts* to strip reasoning-leak phrases (the "first identify the constant
size step, then ..." choreography that hands the model the solution). The media
are **hardlinks into the original VBVR** — byte-identical clips — so the only
thing that actually changes for training is the prompt text.

That means we do NOT need to download the 370 GB of reorganized parquet: the
repo ships ``csvs/new_prompts_all.csv`` (``video,prompt,frame_rate``, 1M rows,
paths prefixed ``extracted/``) whose paths match our on-PVC VBVR layout exactly
once the prefix is stripped.

This script therefore **joins the new prompts onto an existing clip list** —
by default our balanced, existence- and decodability-verified 100k
``metadata.csv``. The output is a matched training set: same clips, same
per-generator balance, same row count; only the prompts differ. That isolates
the prompt rewrite as the single variable against the VBVR LoRA baseline.

    python scripts/data/prepare_vbvr_reorg.py \\
        --prompts-csv /outputs/vbvr-reorg/csvs/new_prompts_all.csv \\
        --clip-list /outputs/vbvr/Wan2.2-TI2V-5B/metadata.csv \\
        --inventory /outputs/vbvr-reorg/csvs/TASK_INVENTORY.json \\
        --out /outputs/vbvr-reorg/Wan2.2-TI2V-5B
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from think_gen.data import DiffSynthLayout, write_metadata_csv

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

# VBVR-Reorganized CSV paths are rooted at the extractor's output dir.
DEFAULT_STRIP_PREFIX = "extracted/"

# csv default field limit (128 KB) is too small: ~5% of VBVR prompts embed
# newlines and some task prompts are long multi-line blocks.
csv.field_size_limit(10**9)


@dataclass
class RepromptReport:
    """Summary of a re-prompting join, written next to ``metadata.csv``.

    Attributes:
        clips: rows in the input clip list.
        matched: clips that found a prompt in the reorganized CSV.
        unmatched: clips with no reorganized prompt (dropped).
        written: rows written to ``metadata.csv``.
        changed: matched clips whose prompt text differs from the clip list's.
        changed_by_class: changed-count keyed by PR/IF class.
        total_by_class: matched-count keyed by PR/IF class.
        generators: distinct generators in the output.
        generators_changed: generators with at least one changed prompt.
    """

    clips: int = 0
    matched: int = 0
    unmatched: int = 0
    written: int = 0
    changed: int = 0
    changed_by_class: dict[str, int] = field(default_factory=dict)
    total_by_class: dict[str, int] = field(default_factory=dict)
    generators: int = 0
    generators_changed: int = 0

    def to_dict(self) -> dict[str, object]:
        """Serialise the report for JSON output / logging."""
        return {
            "clips": self.clips,
            "matched": self.matched,
            "unmatched": self.unmatched,
            "written": self.written,
            "changed": self.changed,
            "changed_by_class": self.changed_by_class,
            "total_by_class": self.total_by_class,
            "generators": self.generators,
            "generators_changed": self.generators_changed,
        }


def generator_of(video_path: str) -> str:
    """Return the generator directory of a relative VBVR clip path.

    Args:
        video_path: e.g. ``G-13_..._data-generator/<task>_task/<sample>/ground_truth.mp4``.

    Returns:
        The leading generator component of the path.
    """
    return video_path.split("/", 1)[0]


def load_clip_list(path: Path) -> dict[str, str]:
    """Read an existing DiffSynth ``metadata.csv`` as an ordered clip -> prompt map.

    Args:
        path: metadata.csv whose ``video`` column lists the clips to keep.

    Returns:
        Mapping of relative video path to its current (old) prompt, in file order.
    """
    with path.open(newline="") as handle:
        rows = {row["video"]: row["prompt"] for row in csv.DictReader(handle)}
    logger.info("Clip list: %d rows from %s", len(rows), path)
    return rows


def load_new_prompts(path: Path, strip_prefix: str, wanted: set[str]) -> dict[str, str]:
    """Stream the reorganized prompt CSV, keeping only the clips we need.

    Args:
        path: ``new_prompts_*.csv`` with columns ``video,prompt[,frame_rate]``.
        strip_prefix: leading path component to remove from ``video``.
        wanted: relative clip paths to retain (others are discarded while streaming).

    Returns:
        Mapping of relative video path to the reorganized prompt.
    """
    keep: dict[str, str] = {}
    scanned = 0
    with path.open(newline="") as handle:
        for row in csv.DictReader(handle):
            scanned += 1
            video = row["video"]
            if strip_prefix and video.startswith(strip_prefix):
                video = video[len(strip_prefix) :]
            if video in wanted:
                keep[video] = row["prompt"]
    logger.info("Reorganized prompts: scanned %d rows, kept %d from %s", scanned, len(keep), path)
    return keep


def load_class_map(inventory_path: Path | None) -> dict[str, str]:
    """Load the generator -> Pure_Reasoning/Instruction_Following map.

    Args:
        inventory_path: ``TASK_INVENTORY.json`` from the dataset repo, or None.

    Returns:
        Mapping of generator directory name to class name (empty if no inventory).
    """
    if inventory_path is None:
        return {}
    inventory = json.loads(inventory_path.read_text())
    return {
        entry["task"]: class_name for class_name, entries in inventory.items() for entry in entries
    }


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--prompts-csv",
        type=Path,
        required=True,
        help="VBVR-Reorganized csvs/new_prompts_*.csv (video,prompt[,frame_rate]).",
    )
    parser.add_argument(
        "--clip-list",
        type=Path,
        required=True,
        help="Existing DiffSynth metadata.csv whose 'video' column defines the clips to keep "
        "(our balanced, existence+decodability-verified 100k).",
    )
    parser.add_argument("--out", type=Path, required=True, help="Output dir for metadata.csv.")
    parser.add_argument(
        "--inventory",
        type=Path,
        default=None,
        help="TASK_INVENTORY.json, for PR/IF change reporting (optional).",
    )
    parser.add_argument(
        "--strip-prefix",
        type=str,
        default=DEFAULT_STRIP_PREFIX,
        help=f"Leading path component to strip from the CSV's video paths "
        f"(default: {DEFAULT_STRIP_PREFIX!r}).",
    )
    parser.add_argument(
        "--per-generator-limit",
        type=int,
        default=0,
        help="Max rows PER generator (0 = keep the clip list's own balance).",
    )
    parser.add_argument(
        "--allow-missing",
        action="store_true",
        help="Drop clips that have no reorganized prompt instead of failing.",
    )
    parser.add_argument(
        "--name",
        type=str,
        default="metadata.csv",
        help="Output CSV filename (default: metadata.csv).",
    )
    return parser.parse_args()


def main() -> None:
    """Join VBVR-Reorganized prompts onto an existing clip list -> metadata.csv."""
    args = parse_args()
    layout = DiffSynthLayout()
    logger.info("Target layout: %s", layout.to_dict())

    clips = load_clip_list(args.clip_list)
    new_prompts = load_new_prompts(args.prompts_csv, args.strip_prefix, set(clips))
    class_map = load_class_map(args.inventory)

    missing = [video for video in clips if video not in new_prompts]
    if missing:
        logger.warning("%d clips have no reorganized prompt (e.g. %s)", len(missing), missing[:3])
        if not args.allow_missing:
            raise SystemExit(
                f"{len(missing)} clips missing from {args.prompts_csv}; "
                "pass --allow-missing to drop them."
            )

    report = RepromptReport(clips=len(clips), unmatched=len(missing))
    changed_by_class: Counter[str] = Counter()
    total_by_class: Counter[str] = Counter()
    per_generator: Counter[str] = Counter()
    generators_changed: set[str] = set()

    rows: list[dict[str, str]] = []
    for video, old_prompt in clips.items():
        new_prompt = new_prompts.get(video)
        if new_prompt is None:
            continue
        generator = generator_of(video)
        if args.per_generator_limit and per_generator[generator] >= args.per_generator_limit:
            continue
        per_generator[generator] += 1
        report.matched += 1

        class_name = class_map.get(generator, "UNKNOWN")
        total_by_class[class_name] += 1
        if new_prompt.strip() != old_prompt.strip():
            report.changed += 1
            changed_by_class[class_name] += 1
            generators_changed.add(generator)

        rows.append({layout.video_col: video, layout.prompt_col: new_prompt})

    report.changed_by_class = dict(changed_by_class)
    report.total_by_class = dict(total_by_class)
    report.generators = len(per_generator)
    report.generators_changed = len(generators_changed)
    report.written = write_metadata_csv(rows, layout, args.out / args.name)

    report_path = args.out / f"{Path(args.name).stem}.report.json"
    report_path.write_text(json.dumps(report.to_dict(), indent=2, sort_keys=True))

    logger.info("Report: %s", json.dumps(report.to_dict(), sort_keys=True))
    for class_name in sorted(total_by_class):
        total = total_by_class[class_name]
        logger.info(
            "  %-22s prompts changed %6d / %6d (%.1f%%)",
            class_name,
            changed_by_class[class_name],
            total,
            100.0 * changed_by_class[class_name] / total,
        )
    logger.info(
        "Done: %d rows over %d generators -> %s (report: %s). "
        "Train with --dataset_base_path <vbvr root> --dataset_metadata_path %s "
        "--data_file_keys %s --extra_inputs input_image",
        report.written,
        report.generators,
        args.out / args.name,
        report_path,
        args.out / args.name,
        layout.data_file_keys,
    )


if __name__ == "__main__":
    main()
