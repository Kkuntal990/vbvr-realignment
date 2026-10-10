"""Gemini verdicts for installed attempts the campaign controller never asked a review for.

The controller reviews only the latest attempt of a reopened sample. Attempts installed from the
source-clip edit draws (``r13_install.py``) come in pairs, so the first of each pair has no request.
This builds the request the judge needs from the item's files and writes ``a<N>.verdict.json``.

Usage::

    python scripts/omni_photoreal/r13_judge_missing.py --run eval500-r12 G-24/00003 G-13/00000
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from think_gen.omni_photoreal import judge  # noqa: E402

RUNS = REPO / "outputs" / "omni-photoreal" / "runs"
logger = logging.getLogger(__name__)


def request_for(folder: Path, number: int) -> dict:
    """A review request for attempt ``number`` built from the item's own files."""
    design = folder / "design"
    record = json.loads((folder / "attempts" / f"a{number}.json").read_text())
    last = design / "natural_last.png"
    return {
        "kind": "video",
        "item": f"{folder.parent.name}/{folder.name}",
        "attempt": number,
        "video": str(folder / "attempts" / f"a{number}.mp4"),
        "natural_first": str(design / "natural_first.png"),
        "natural_last": str(last if last.exists() else design / "natural_first.png"),
        "plan": {},
        "prompt_used": record.get("text", ""),
        "metrics": {},
        "previous_verdicts": [],
        "verdict_path": str(folder / "review" / f"a{number}.verdict.json"),
    }


def main() -> None:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", required=True)
    parser.add_argument("items", nargs="+")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    pool = judge.Pool()
    for key in args.items:
        folder = RUNS / args.run / key
        (folder / "review").mkdir(exist_ok=True)
        for video in sorted((folder / "attempts").glob("a*.mp4")):
            number = int(video.stem[1:])
            target = folder / "review" / f"a{number}.verdict.json"
            if target.exists() or (folder / "review" / f"a{number}.request.json").exists():
                continue
            verdict = judge.verdict_for(request_for(folder, number), pool)
            target.write_text(json.dumps(verdict, indent=1, ensure_ascii=False))
            logger.info("%s a%d: %s", key, number, verdict["score"])


if __name__ == "__main__":
    main()
