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
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src"))

from think_gen.natural_evalkit.dataset import NaturalBench  # noqa: E402
from think_gen.natural_evalkit.runner import evaluate_model, print_summary  # noqa: E402


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--model_path", required=True, help="directory of generated videos")
    ap.add_argument("--gt_base", required=True, help="local snapshot of xvreason/vbvr-natural-2500")
    ap.add_argument("--state_root", default=None)
    ap.add_argument("--abstract_root", default=None)
    ap.add_argument("--output_dir", default=None)
    ap.add_argument("--model_name", default=None)
    args = ap.parse_args()

    name = args.model_name or os.path.basename(args.model_path.rstrip("/"))
    out_dir = args.output_dir or os.path.join("outputs", "natural-eval", "results", name)
    bench = NaturalBench(args.gt_base, state_root=args.state_root, abstract_root=args.abstract_root)
    results = evaluate_model(name, args.model_path, bench, out_dir)
    print(f"\nResults saved to {results['output_file']}")
    print_summary(results)


if __name__ == "__main__":
    main()
