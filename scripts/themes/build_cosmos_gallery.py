#!/usr/bin/env python3
"""Build a three-way review page for the Cosmos-Transfer restyle run.

Each row is one clip shown as **abstract original -> deterministic Blender input ->
Cosmos output**, with the gate's verdict attached. The three-way layout is the point: a
Cosmos clip that looks good means nothing on its own, because the question is whether it
kept the answer the Blender input carries and the abstract original defines.

Verdicts come from ``gate_cosmos_output.py`` and are shown verbatim, rejects included. A
page that displayed only accepted clips would misrepresent the run -- the rejection rate
IS the result for a generative route.

Example::

    python scripts/themes/build_cosmos_gallery.py \\
        --inputs /outputs/cosmos-transfer/inputs-v1 \\
        --generated /outputs/cosmos-transfer/out-v1 \\
        --abstract outputs/theme-smoke/review-v2 \\
        --gate /outputs/analysis/cosmos_gate_v1.json \\
        --output cosmos-gallery.html
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

FAMILY_TITLES = {
    "O-15": "Elastic bouncing",
    "O-17": "Subtractive colour mixing",
    "O-24": "Domino chain gap analysis",
    "O-39": "Maze solving",
    "G-168": "Rectangle closest to square",
}

# What must survive the restyle, per family. Stated so a reader can judge the clip
# against the invariant rather than against how pretty it looks.
FAMILY_INVARIANTS = {
    "O-15": "Same launch, same cushions, same rebound path and final resting place.",
    "O-17": "Same two pigments and the same mixed colour -- which is non-physical, "
    "so a realism prior will erase it unless it is composited back.",
    "O-24": "Same spacing, same break gap, same set of dominoes left standing.",
    "O-39": "Same maze, same start and goal, same solution path.",
    "G-168": "Same rectangles, same aspect ratios, marker on the one nearest 1:1.",
}

# Deliberately NOT "answer moved". The verify metric compares each clip's
# temporal-change footprint, which conflates a displaced answer with the restyle itself
# and with frame-to-frame flicker -- measured on G-168, where the candidate's changing
# region was 47.5% of the frame against the reference's 29.5% while every slab stayed
# exactly put. The label reports what the gate DID; the reader judges the clips.
VERDICT_STYLE = {
    "ACCEPT": ("ok", "Gate: passed"),
    "REJECT": ("bad", "Gate: rejected"),
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--generated", type=Path, required=True)
    parser.add_argument("--abstract", type=Path, default=None)
    parser.add_argument("--gate", type=Path, default=None)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-mb", type=float, default=14.0)
    return parser.parse_args()


def embed(path: Path | None, budget: dict[str, float]) -> str:
    """Inline a clip as a data URI, or explain why it is missing."""
    if path is None or not path.is_file():
        return '<div class="missing">not produced</div>'
    size_mb = path.stat().st_size / 1e6
    if budget["used"] + size_mb > budget["cap"]:
        return f'<div class="missing">omitted, page budget ({size_mb:.1f} MB)</div>'
    budget["used"] += size_mb
    data = base64.b64encode(path.read_bytes()).decode()
    return (
        f'<video controls muted loop playsinline preload="metadata" '
        f'src="data:video/mp4;base64,{data}"></video>'
    )


def find_generated(root: Path, stem: str) -> Path | None:
    """Locate the model's output for one clip, whatever it chose to call it."""
    candidates = sorted(root.glob(f"{stem}/**/*.mp4"))
    return candidates[0] if candidates else None


def find_abstract(root: Path | None, family: str, sample: str) -> Path | None:
    """Locate the abstract original this clip is a twin of."""
    if root is None:
        return None
    for candidate in (
        root / family / sample / "abstract" / "ground_truth.mp4",
        root / family / sample / "ground_truth.mp4",
    ):
        if candidate.is_file():
            return candidate
    return None


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()

    verdicts: dict[tuple[str, str, str], dict[str, Any]] = {}
    summary = {}
    if args.gate and args.gate.is_file():
        report = json.loads(args.gate.read_text())
        summary = {"accepted": report.get("accepted"), "total": report.get("total")}
        for entry in report.get("verdicts", []):
            verdicts[(entry["family"], entry["sample"], entry["variant"])] = entry

    budget = {"used": 0.0, "cap": args.max_mb}
    rows: list[str] = []
    for family_dir in sorted(p for p in args.inputs.iterdir() if p.is_dir()):
        family = family_dir.name
        if family == "specs":
            continue
        for sample_dir in sorted(p for p in family_dir.iterdir() if p.is_dir()):
            for variant_dir in sorted(p for p in sample_dir.iterdir() if p.is_dir()):
                stem = f"{family}.{sample_dir.name}.{variant_dir.name}"
                entry = verdicts.get((family, sample_dir.name, variant_dir.name))
                verdict = entry["verdict"] if entry else "PENDING"
                css, label = VERDICT_STYLE.get(verdict, ("pending", "Not yet gated"))
                reasons = "; ".join(entry.get("reasons", [])) if entry else ""
                metrics = entry.get("metrics", {}) if entry else {}
                metric_text = "  ".join(f"{k} {v}" for k, v in metrics.items())
                rows.append(
                    f'<section class="clip">'
                    f'<div class="head"><h3>{html.escape(FAMILY_TITLES.get(family, family))}'
                    f' <span class="variant">{html.escape(variant_dir.name)}</span></h3>'
                    f'<span class="verdict {css}">{html.escape(label)}</span></div>'
                    f'<p class="invariant">{html.escape(FAMILY_INVARIANTS.get(family, ""))}</p>'
                    f'<div class="grid">'
                    f"<figure><figcaption>Abstract original</figcaption>"
                    f"{embed(find_abstract(args.abstract, family, sample_dir.name), budget)}"
                    f"</figure>"
                    f"<figure><figcaption>Blender input (exact)</figcaption>"
                    f"{embed(variant_dir / 'input.mp4', budget)}</figure>"
                    f"<figure><figcaption>Cosmos-Transfer output</figcaption>"
                    f"{embed(find_generated(args.generated, stem), budget)}</figure>"
                    f"</div>"
                    + (f'<p class="reasons">{html.escape(reasons)}</p>' if reasons else "")
                    + (f'<p class="metrics">{html.escape(metric_text)}</p>' if metric_text else "")
                    + "</section>"
                )

    headline = (
        f"{summary['accepted']} of {summary['total']} clips kept their answer"
        if summary
        else "Gate has not run yet"
    )
    page = f"""<title>Cosmos Restyle Review</title>
<style>
:root {{ --bg:#f4f5f4; --panel:#fff; --ink:#14181a; --ink2:#586065; --rule:#d9dedd;
  --ok:#1f6b4a; --ok-bg:rgba(31,107,74,.12); --bad:#8f3428; --bad-bg:rgba(143,52,40,.12);
  --pend:#7a6a20; --pend-bg:rgba(122,106,32,.12); }}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{
  --bg:#101514; --panel:#171d1c; --ink:#e6ecea; --ink2:#a2adab; --rule:#2a3433;
  --ok:#6ec49a; --ok-bg:rgba(110,196,154,.15); --bad:#e2897c; --bad-bg:rgba(226,137,124,.15);
  --pend:#d8bd68; --pend-bg:rgba(216,189,104,.15); }} }}
* {{ box-sizing:border-box; }}
body {{ background:var(--bg); color:var(--ink); margin:0; padding:2rem 1.25rem 5rem;
  font:16px/1.6 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif; }}
.wrap {{ max-width:74rem; margin:0 auto; }}
h1 {{ font-size:1.9rem; margin:0 0 .3rem; letter-spacing:-.02em; }}
.sub {{ color:var(--ink2); margin:0 0 2rem; }}
.clip {{ background:var(--panel); border:1px solid var(--rule); border-radius:8px;
  padding:1.1rem 1.25rem; margin-bottom:1.1rem; }}
.head {{ display:flex; flex-wrap:wrap; gap:.6rem; align-items:center;
  justify-content:space-between; }}
h3 {{ margin:0; font-size:1.05rem; }}
.variant {{ color:var(--ink2); font-weight:400; font-size:.9rem; }}
.verdict {{ font-size:.72rem; font-weight:600; letter-spacing:.08em; text-transform:uppercase;
  padding:.25rem .55rem; border-radius:4px; }}
.verdict.ok {{ color:var(--ok); background:var(--ok-bg); }}
.verdict.bad {{ color:var(--bad); background:var(--bad-bg); }}
.verdict.pending {{ color:var(--pend); background:var(--pend-bg); }}
.invariant {{ color:var(--ink2); font-size:.9rem; margin:.45rem 0 .9rem; }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(15rem,1fr)); gap:.8rem; }}
figure {{ margin:0; }}
figcaption {{ font-size:.72rem; letter-spacing:.06em; text-transform:uppercase;
  color:var(--ink2); margin-bottom:.35rem; }}
video {{ width:100%; border-radius:5px; background:#000; display:block; }}
.missing {{ padding:2.2rem .8rem; text-align:center; color:var(--ink2); font-size:.85rem;
  border:1px dashed var(--rule); border-radius:5px; }}
.reasons {{ color:var(--bad); font-size:.85rem; margin:.8rem 0 0; }}
.metrics {{ color:var(--ink2); font-size:.78rem; font-family:ui-monospace,monospace;
  margin:.3rem 0 0; }}
</style>
<div class="wrap">
<h1>Cosmos Restyle Review</h1>
<p class="sub">{html.escape(headline)}. Each row: the abstract bench original, the
deterministic Blender clip fed to Cosmos, and what Cosmos returned. Rejected clips are
shown &mdash; the rejection rate is the result, not something to hide.</p>
{"".join(rows)}
</div>
"""
    args.output.write_text(page)
    logger.info("wrote %s: %d clips, %.2f MB", args.output, len(rows), budget["used"])


if __name__ == "__main__":
    main()
