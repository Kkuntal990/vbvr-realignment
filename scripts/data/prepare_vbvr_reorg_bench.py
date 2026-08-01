"""Build a prompt-override CSV for VBVR-Bench from VBVR-Reorganized's test splits.

The reorganized dataset ships rewritten prompts for the bench samples in
``parquet/test_{in_domain,out_of_domain}.parquet``. Scoring is unaffected by this
(VBVR-EvalKit is rule-based against the ground-truth clips, which are hardlinks
into the original VBVR) — only *generation* changes, so all we need is a
sample -> prompt map.

We deliberately emit an override CSV rather than rewriting ``prompt.txt`` inside
``/outputs/vbvr-bench``: that tree is shared by every eval in this repo, and
mutating it would silently change the meaning of past and future runs (including
re-runs of the 0.5704 baseline).

Two structural notes, both verified on the real data:

* ``sample_id`` is ``<class>/<task>/<sample>`` — the leading Pure_Reasoning /
  Instruction_Following component has NO counterpart in our bench layout
  (``<split>/<task>/<sample>``) and must be stripped.
* The reorganized test set is a SUPERSET: 540 rows (265 ID + 275 OOD) vs our 500,
  because it adds the paired-variant and extremum-flip generators (G-21B, O-18B,
  G-160B, ...). Rows with no counterpart in our bench are dropped so the resulting
  eval is comparable sample-for-sample with the stock-prompt runs.

CAVEAT worth carrying into any interpretation: these prompts are the *training
generator* template (rewritten), not leak-stripped versions of the bench's own
prompts. VBVR-Bench uses a much terser style, so an eval with this override differs
from the stock eval in BOTH leak content and prompt style.

    python scripts/data/prepare_vbvr_reorg_bench.py \\
        --parquet-dir /outputs/vbvr-reorg/parquet \\
        --gt-base /outputs/vbvr-bench \\
        --out /outputs/vbvr-reorg/bench_prompts.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

csv.field_size_limit(10**9)

# Reorganized split name -> our on-disk VBVR-Bench folder.
SPLIT_TO_BENCH = {
    "test_in_domain": "In-Domain_50",
    "test_out_of_domain": "Out-of-Domain_50",
}


@dataclass
class OverrideReport:
    """Summary of the prompt-override build.

    Attributes:
        rows_in_parquet: total rows across the reorganized test splits.
        mapped: rows whose sample exists in our bench.
        unmapped: rows with no bench counterpart (the extra variant generators).
        bench_samples: sample dirs in our bench carrying a prompt.txt.
        uncovered: bench samples that got no reorganized prompt.
        identical: mapped prompts byte-identical to the bench prompt.
        differing: mapped prompts that differ from the bench prompt.
        rewritten_vs_original: rows where prompt != prompt_original (rule fired).
        unmapped_generators: distinct generators that were dropped.
    """

    rows_in_parquet: int = 0
    mapped: int = 0
    unmapped: int = 0
    bench_samples: int = 0
    uncovered: int = 0
    identical: int = 0
    differing: int = 0
    rewritten_vs_original: int = 0
    unmapped_generators: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        """Serialise the report for JSON output / logging."""
        return {
            "rows_in_parquet": self.rows_in_parquet,
            "mapped": self.mapped,
            "unmapped": self.unmapped,
            "bench_samples": self.bench_samples,
            "uncovered": self.uncovered,
            "identical": self.identical,
            "differing": self.differing,
            "rewritten_vs_original": self.rewritten_vs_original,
            "unmapped_generators": self.unmapped_generators,
        }


def bench_key(split: str, sample_id: str) -> str | None:
    """Map a reorganized ``sample_id`` to our bench-relative sample dir.

    Args:
        split: the reorganized split name (e.g. ``test_in_domain``).
        sample_id: ``<class>/<task>/<sample>`` as stored in the parquet.

    Returns:
        ``<bench folder>/<task>/<sample>``, or None if the split is unknown or the
        id is malformed.
    """
    folder = SPLIT_TO_BENCH.get(split)
    if folder is None:
        return None
    parts = sample_id.split("/")
    if len(parts) < 3:
        return None
    return f"{folder}/{'/'.join(parts[1:])}"


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--parquet-dir",
        type=Path,
        required=True,
        help="Dir holding test_in_domain.parquet / test_out_of_domain.parquet.",
    )
    parser.add_argument(
        "--gt-base", type=Path, required=True, help="VBVR-Bench root (read-only here)."
    )
    parser.add_argument("--out", type=Path, required=True, help="Output override CSV path.")
    parser.add_argument(
        "--use-original",
        action="store_true",
        help="Emit prompt_original (pre-rewrite, same template) instead of the rewritten "
        "prompt. Gives a STYLE-CONTROLLED companion eval that isolates the leak-strip.",
    )
    return parser.parse_args()


def main() -> None:
    """Emit a sample_dir,prompt override CSV for the reorganized bench prompts."""
    import pyarrow.parquet as pq  # lazy: keep the module import-light

    args = parse_args()

    bench_samples = {
        f"{folder}/{task.name}/{sample.name}"
        for folder in SPLIT_TO_BENCH.values()
        if (args.gt_base / folder).is_dir()
        for task in sorted((args.gt_base / folder).iterdir())
        if task.is_dir()
        for sample in sorted(task.iterdir())
        if sample.is_dir() and (sample / "prompt.txt").is_file()
    }
    report = OverrideReport(bench_samples=len(bench_samples))
    logger.info("Bench samples with prompt.txt: %d", len(bench_samples))

    rows: list[dict[str, str]] = []
    covered: set[str] = set()
    unmapped_gens: set[str] = set()
    for split in SPLIT_TO_BENCH:
        path = args.parquet_dir / f"{split}.parquet"
        table = pq.read_table(path, columns=["sample_id", "prompt", "prompt_original"]).to_pydict()
        for sample_id, prompt, original in zip(
            table["sample_id"], table["prompt"], table["prompt_original"]
        ):
            report.rows_in_parquet += 1
            if original is not None and original.strip() != prompt.strip():
                report.rewritten_vs_original += 1
            key = bench_key(split, sample_id)
            if key is None or key not in bench_samples:
                report.unmapped += 1
                if key:
                    unmapped_gens.add(key.split("/")[1])
                continue
            report.mapped += 1
            covered.add(key)
            text = prompt
            if args.use_original and original is not None:
                text = original
            bench_prompt = (args.gt_base / key / "prompt.txt").read_text()
            if re.sub(r"\s+", " ", bench_prompt).strip() == re.sub(r"\s+", " ", text).strip():
                report.identical += 1
            else:
                report.differing += 1
            rows.append({"sample_dir": key, "prompt": text})

    report.uncovered = len(bench_samples - covered)
    report.unmapped_generators = sorted(unmapped_gens)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["sample_dir", "prompt"])
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda r: r["sample_dir"]))

    report_path = args.out.with_suffix(".report.json")
    report_path.write_text(json.dumps(report.to_dict(), indent=2, sort_keys=True))
    logger.info("Report: %s", json.dumps(report.to_dict(), sort_keys=True))
    if report.uncovered:
        logger.warning(
            "%d bench samples have NO reorganized prompt — generation would fall back to "
            "their stock prompt.txt, mixing two prompt sources in one eval.",
            report.uncovered,
        )
    logger.info("Wrote %d overrides -> %s", len(rows), args.out)


if __name__ == "__main__":
    main()
