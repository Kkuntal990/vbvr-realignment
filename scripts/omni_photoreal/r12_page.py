"""Build the picks page for all 500 VBVR bench samples from an ``r12_collect.py`` folder.

Reads ``<dir>/manifest.json`` and writes ``<dir>/vbvr-natural-picks.html``: one card per sample
(the side-by-side clip in ``media/``, its score, source and the reviewer's note), grouped by
family, with filters. The page is published as an artifact with the ``media/`` files beside it.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

PAGE_NAME = "vbvr-natural-picks.html"
KEEP = (
    "key",
    "family",
    "task",
    "status",
    "score",
    "source",
    "attempt",
    "n_candidates",
    "duration_s",
    "steps",
    "summary",
    "media",
    "reference",
)

TEMPLATE = Path(__file__).with_name("r12_page_template.html")

SOURCE_LABELS = {
    "round11": "Round 11, single take",
    "round11-steps": "Round 11, per-step",
    "codex": "Codex run",
    "single-take": "Round 12, single take",
    "per-step": "Round 12, per-step",
    "restaged": "Re-staged or repaired (composite, Omni polish)",
}


def build(folder: Path) -> Path:
    """Write the page for the collected picks in ``folder``.

    Args:
        folder: An ``r12_collect.py`` output folder (``manifest.json`` and ``media/``).

    Returns:
        The path of the page written.
    """
    manifest: dict[str, Any] = json.loads((folder / "manifest.json").read_text())
    for sample in manifest["samples"]:
        if sample["status"] == "unconfirmed":
            sample["summary"] = (
                f"[Gemini scored this {sample['gemini_score']}; a Claude check is pending] "
                + sample["summary"]
            )
            sample["status"] = "best_below_4"
    samples = [{k: s.get(k) for k in KEEP} for s in manifest["samples"]]
    scores = {n: sum(1 for s in samples if s["score"] == n) for n in (5, 4, 3, 2, 1)}
    low = scores[2] + scores[1]
    parts = [
        ("s5", "5", scores[5]),
        ("s4", "4", scores[4]),
        ("s3", "3", scores[3]),
        ("s2", "2", low),
    ]
    bar = "".join(
        f'<span class="{c}" style="width:{100 * n / len(samples):.2f}%"></span>'
        for c, _, n in parts
    )
    legend = "".join(f'<span><i class="{c}"></i>score {label}: {n}</span>' for c, label, n in parts)
    rows, options = [], []
    for source, label in SOURCE_LABELS.items():
        mine = [s for s in samples if s["source"] == source]
        if not mine:
            continue
        ok = sum(1 for s in mine if s["status"] == "accepted")
        rows.append(
            f"<tr><td>{label}</td><td>{ok}</td><td>{len(mine) - ok}</td><td>{len(mine)}</td></tr>"
        )
        options.append(f'<option value="{source}">{label}</option>')
    counts = manifest["counts"]
    page = TEMPLATE.read_text()
    for token, value in {
        "__WHEN__": manifest["generated"][:16].replace("T", " ") + " UTC",
        "__ACCEPTED__": str(counts["accepted"]),
        "__BELOW__": str(counts["total"] - counts["accepted"]),
        "__BAR__": bar,
        "__LEGEND__": legend,
        "__SCORE_ARIA__": ", ".join(f"{n} at {label}" for _, label, n in parts),
        "__ROWS__": "".join(rows),
        "__SOURCE_OPTIONS__": "".join(options),
        "__SOURCE_LABELS__": json.dumps(SOURCE_LABELS),
        "__DATA__": json.dumps(samples, ensure_ascii=False).replace("</", "<\\/"),
    }.items():
        page = page.replace(token, value)
    out = folder / PAGE_NAME
    out.write_text(page)
    logger.info("wrote %s (%d KB, %d samples)", out, len(page) // 1024, len(samples))
    return out


def main() -> None:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, required=True, help="r12_collect.py output folder")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    build(args.dir)


if __name__ == "__main__":
    main()
