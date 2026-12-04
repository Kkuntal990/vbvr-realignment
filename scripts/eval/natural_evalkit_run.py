"""Score generated videos against VBVR-Natural (the natural twin of ``run_evaluation.py``).

Example:
    uv run python scripts/eval/natural_evalkit_run.py \\
        --model_path /outputs/eval/<run> \\
        --gt_base outputs/natural-eval/hf-8fe736e \\
        --state_root outputs/selected-renders-20260921/input \\
        --abstract_root outputs/bench500/vbvr-bench \\
        --output_dir outputs/natural-eval/results

``model_path`` may use the EvalKit layout
(``In-Domain_50/<task>/<idx>.mp4``) or the natural layout
(``<family>/<sample>.mp4`` or ``videos/<family>/<sample>/<variant>/video.mp4``).
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src"))

from think_gen.natural_evalkit.dataset import NaturalBench, read_manifest  # noqa: E402
from think_gen.natural_evalkit.runner import evaluate_model, print_summary  # noqa: E402


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    predictions = ap.add_mutually_exclusive_group(required=True)
    predictions.add_argument("--model_path", help="directory of generated videos")
    predictions.add_argument("--prediction_manifest", help="JSONL item IDs and video_path entries")
    ap.add_argument("--gt_base", required=True, help="local Blender or Omni dataset snapshot")
    ap.add_argument("--manifest", help="dataset JSONL; defaults to eval_items.jsonl when present")
    ap.add_argument("--expected_ids", help="fixed scope: ID text file, JSON list or item JSONL")
    ap.add_argument(
        "--verify_hashes", action="store_true", help="verify all reference video hashes"
    )
    ap.add_argument("--state_root", default=None)
    ap.add_argument("--abstract_root", default=None)
    ap.add_argument("--output_dir", default=None)
    ap.add_argument("--model_name", default=None)
    args = ap.parse_args()

    model_path = args.model_path or os.path.dirname(os.path.abspath(args.prediction_manifest))
    name = args.model_name or os.path.basename(model_path.rstrip("/"))
    out_dir = args.output_dir or os.path.join("outputs", "natural-eval", "results", name)
    expected_ids = None
    if args.expected_ids:
        if args.expected_ids.endswith(".jsonl"):
            expected_ids = list(read_manifest(args.expected_ids))
        else:
            with open(args.expected_ids, encoding="utf-8") as fh:
                text = fh.read()
            expected_ids = json.loads(text) if args.expected_ids.endswith(".json") else text.split()
            if not isinstance(expected_ids, list) or not all(
                isinstance(key, str) for key in expected_ids
            ):
                ap.error("--expected_ids must contain a list of item IDs")
    bench = NaturalBench(
        args.gt_base,
        state_root=args.state_root,
        abstract_root=args.abstract_root,
        manifest=args.manifest,
        verify_hashes=args.verify_hashes,
    )
    results = evaluate_model(
        name,
        model_path,
        bench,
        out_dir,
        expected_ids=expected_ids,
        predictions_path=args.prediction_manifest,
    )
    print(f"\nResults saved to {results['output_file']}")
    print_summary(results)
    if not results["summary"]["overall"]["valid"]:
        sys.exit(2)


if __name__ == "__main__":
    main()
