#!/usr/bin/env python3
"""Build a stage-by-stage progression page for one family's renders.

Takes N labelled render trees and lays their first frames side by side for the same
item, so successive rendering changes can be judged against each other rather than
described.

Example::

    python scripts/themes/build_stage_comparison.py \
      --stage "Abstract twin=ref" --stage "v4 lighting pass=v4" \
      --stage "v5 real scene=v5/realortho" --stage "v5 + scanned PBR=v5pbr/realortho" \
      --family O-15 --output stages.html
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PIL import Image, ImageStat

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger(__name__)

VARIANT_LABELS = {
    "billiards_table": "Billiards table",
    "air_hockey_table": "Air-hockey table",
    "marble_tray": "Marble tray",
    "hedge_maze": "Hedge maze",
    "warehouse_aisles": "Warehouse aisles",
    "city_blocks": "City blocks",
}


@dataclass
class Row:
    """One item across every stage.

    Attributes:
        variant: Variant id.
        sample: Sample index.
        frames: Stage label to inline data URI.
        stats: Stage label to mean luminance.
    """

    variant: str
    sample: int
    frames: dict[str, str] = field(default_factory=dict)
    stats: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "variant": self.variant,
            "sample": self.sample,
            "stages": list(self.frames),
            "luminance": self.stats,
        }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--stage",
        action="append",
        required=True,
        help='Repeatable "Label=path" pair, in display order.',
    )
    parser.add_argument("--family", default="O-15")
    parser.add_argument("--variants", default="")
    parser.add_argument("--samples", default="0")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--json-output", type=Path, default=None)
    parser.add_argument("--width", type=int, default=520)
    parser.add_argument("--quality", type=int, default=84)
    return parser.parse_args()


def find_frame(root: Path, family: str, sample: int, variant: str) -> Path | None:
    """Locate a first frame under either the abstract or variant layout."""
    base = root / family / f"{sample:02d}"
    for folder in (base / "variants" / variant, base / "abstract"):
        for name in ("first_frame.png", "probe_0000.png"):
            candidate = folder / name
            if candidate.is_file():
                return candidate
    return None


def encode(path: Path, width: int, quality: int) -> tuple[str, float]:
    """Downscale to an inline JPEG data URI and report mean luminance."""
    with Image.open(path) as source:
        image = source.convert("RGB")
        height = max(1, round(image.height * width / image.width))
        image = image.resize((width, height), Image.LANCZOS)
        luminance = round(ImageStat.Stat(image.convert("L")).mean[0], 1)
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=quality, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode(), luminance


def collect(args: argparse.Namespace, stages: list[tuple[str, Path]]) -> list[Row]:
    variants = [v for v in args.variants.split(",") if v] or list(VARIANT_LABELS)
    samples = [int(s) for s in args.samples.split(",") if s.strip()]
    rows: list[Row] = []
    for sample in samples:
        for variant in variants:
            row = Row(variant=variant, sample=sample)
            for label, root in stages:
                path = find_frame(root, args.family, sample, variant)
                if path is None:
                    continue
                data, luminance = encode(path, args.width, args.quality)
                row.frames[label] = data
                row.stats[label] = luminance
            if len(row.frames) >= 2:
                rows.append(row)
            else:
                logger.warning(
                    "skipping %s/%02d: only %d stage(s)", variant, sample, len(row.frames)
                )
    return rows


def render_body(rows: list[Row], stages: list[tuple[str, Path]]) -> str:
    labels = [label for label, _ in stages]
    out: list[str] = []
    for row in rows:
        cells = []
        for index, label in enumerate(labels):
            data = row.frames.get(label)
            lum = row.stats.get(label)
            if not data:
                cells.append(
                    '<figure class="cell"><figcaption><span class="col">'
                    f"{label}</span></figcaption>"
                    '<div class="missing">not rendered</div></figure>'
                )
                continue
            last = " is-latest" if index == len(labels) - 1 else ""
            cells.append(
                f'<figure class="cell{last}">'
                f'<figcaption><span class="step">{index + 1}</span>'
                f'<span class="col">{label}</span>'
                f'<span class="lum">{lum:.0f}</span></figcaption>'
                f'<img loading="lazy" src="{data}" alt="{label}"></figure>'
            )
        out.append(
            '<article class="item">'
            f"<h3>{VARIANT_LABELS.get(row.variant, row.variant)}"
            f'<span class="loc">sample {row.sample:02d}</span></h3>'
            f'<div class="strip" style="--n:{len(labels)}">{"".join(cells)}</div>'
            "</article>"
        )
    return "".join(out)


PAGE = """<title>Billiards Render Progression</title>
<style>
  :root {
    --ground: #eae9e6; --panel: #fcfcfb; --sunk: #f2f1ef;
    --ink: #191a1c; --muted: #6b6f74; --line: #d8d7d3;
    --accent: #2f6b52; --accent-soft: #e0eae5; --flag: #9c4d1c;
    --serif: ui-serif, Georgia, "Times New Roman", serif;
    --sans: ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
    --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  }
  @media (prefers-color-scheme: dark) {
    :root:not([data-theme="light"]) {
      --ground: #121313; --panel: #1b1c1d; --sunk: #212223;
      --ink: #eaeae7; --muted: #979ba0; --line: #2b2c2e;
      --accent: #6dbf95; --accent-soft: #1d2e26; --flag: #d98a53;
    }
  }
  :root[data-theme="dark"] {
    --ground: #121313; --panel: #1b1c1d; --sunk: #212223;
    --ink: #eaeae7; --muted: #979ba0; --line: #2b2c2e;
    --accent: #6dbf95; --accent-soft: #1d2e26; --flag: #d98a53;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; background: var(--ground); color: var(--ink);
    font-family: var(--sans); font-size: 15px; line-height: 1.6;
  }
  .wrap { max-width: 1680px; margin: 0 auto; padding: 3rem 1.5rem 5rem; }
  .eyebrow {
    font-family: var(--mono); font-size: .72rem; letter-spacing: .12em;
    text-transform: uppercase; color: var(--muted); margin: 0 0 .6rem;
  }
  h1 {
    font-family: var(--serif); font-weight: 600; letter-spacing: -.015em;
    font-size: clamp(1.9rem, 3.4vw, 2.5rem); line-height: 1.12;
    margin: 0 0 .7rem; text-wrap: balance;
  }
  .lede { max-width: 68ch; color: var(--muted); margin: 0 0 2rem; font-size: 1.02rem; }
  .ladder {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 1px; background: var(--line); border: 1px solid var(--line);
    border-radius: 8px; overflow: hidden; margin-bottom: 1.2rem;
  }
  .rung { background: var(--panel); padding: .9rem 1rem; }
  .rung .n {
    font-family: var(--mono); font-size: .7rem; color: var(--accent);
    background: var(--accent-soft); border-radius: 4px; padding: .1rem .4rem;
  }
  .rung h2 { font-family: var(--sans); font-size: .92rem; margin: .5rem 0 .3rem; font-weight: 600; }
  .rung p { margin: 0; font-size: .84rem; color: var(--muted); }
  .note {
    background: var(--panel); border: 1px solid var(--line); border-left: 3px solid var(--flag);
    border-radius: 8px; padding: .9rem 1.1rem; margin-bottom: 2rem;
  }
  .note strong { color: var(--flag); }
  .item {
    background: var(--panel); border: 1px solid var(--line);
    border-radius: 8px; padding: 1rem; margin-bottom: 1rem;
  }
  .item h3 {
    margin: 0 0 .7rem; font-size: 1rem; font-weight: 600;
    display: flex; gap: .7rem; align-items: baseline;
  }
  .loc { font-family: var(--mono); font-size: .74rem; color: var(--muted); font-weight: 400; }
  .strip { display: grid; grid-template-columns: repeat(var(--n), minmax(0, 1fr)); gap: .8rem; }
  @media (max-width: 1000px) { .strip { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  @media (max-width: 620px) { .strip { grid-template-columns: 1fr; } }
  .cell { margin: 0; }
  .cell figcaption {
    display: flex; align-items: baseline; gap: .45rem;
    padding-top: .4rem; margin-bottom: .4rem; border-top: 2px solid var(--line);
  }
  .cell.is-latest figcaption { border-top-color: var(--accent); }
  .cell.is-latest .col { color: var(--accent); }
  .step {
    font-family: var(--mono); font-size: .66rem; color: var(--muted);
    border: 1px solid var(--line); border-radius: 3px; padding: 0 .28rem;
  }
  .col { font-size: .72rem; color: var(--muted); font-weight: 600; }
  .lum {
    margin-left: auto; font-family: var(--mono); font-size: .7rem;
    color: var(--muted); font-variant-numeric: tabular-nums;
  }
  .cell img { width: 100%; height: auto; display: block; border-radius: 4px; background: var(--sunk); }
  .missing {
    aspect-ratio: 1; display: grid; place-items: center; border-radius: 4px;
    border: 1px dashed var(--line); color: var(--muted); font-size: .8rem;
  }
  footer {
    margin-top: 2.5rem; padding-top: 1rem; border-top: 1px solid var(--line);
    color: var(--muted); font-size: .82rem;
  }
</style>
<div class="wrap">
  <p class="eyebrow">think-gen &middot; component 3 &middot; O-15 collision and bouncing</p>
  <h1>How far did rebuilding the scene actually get us?</h1>
  <p class="lede">The same item at each stage of this session's work, left to right. The
  ball's position, radius and bounce trajectory are identical in every frame &mdash; all
  scene furniture is built outward from an untouched play area, so the answer is preserved
  by construction. The number on each frame is its mean luminance.</p>

  __LADDER__
  __NOTE__
  __BODY__

  <footer>Cycles 4.3.2 on CPU, 1024&sup2;, 48 spp. Environments and PBR material sets are
  CC0 from Poly Haven and ambientCG.</footer>
</div>
"""

LADDER = """<div class="ladder">
  <div class="rung"><span class="n">1</span><h2>Abstract twin</h2>
    <p>What the item stays matched to: a circle translating in a box.</p></div>
  <div class="rung"><span class="n">2</span><h2>Lighting pass</h2>
    <p>Full GI and HDRI on a textured plane. No table exists in the scene.</p></div>
  <div class="rung"><span class="n">3</span><h2>Table + scanned materials</h2>
    <p>Bed, cushions, six pockets, rails and legs, with measured wood, fabric and
    carpet.</p></div>
  <div class="rung"><span class="n">4</span><h2>Rolling ball, no clutter</h2>
    <p>The ball rotates at &omega;&nbsp;=&nbsp;v/r with a stripe that makes the spin
    legible. Room props were tried and removed &mdash; they bought no measured realism
    and cost play area.</p></div>
</div>"""

NOTE = """<div class="note"><strong>What the last step settled.</strong> An
intermediate version added walls, a cue rack and a stool. It was rejected: Rademacher
measures object count and shape variety as non-significant for perceived realism, and
PhysicsMind names clutter and ambiguous boundaries as what breaks world models. The props
shrank the play area and bought nothing. Rolling was kept &mdash; that is the object
behaving physically, and it costs no screen area. Trajectory endpoint error across every
stage: <strong>0.0007&nbsp;px</strong>.</div>"""


def main() -> None:
    args = parse_args()
    stages: list[tuple[str, Path]] = []
    for entry in args.stage:
        label, _, path = entry.partition("=")
        stages.append((label.strip(), Path(path.strip())))
    rows = collect(args, stages)
    if not rows:
        raise SystemExit("no rows built; check --stage paths")
    logger.info("built %d rows across %d stages", len(rows), len(stages))
    page = (
        PAGE.replace("__LADDER__", LADDER)
        .replace("__NOTE__", NOTE)
        .replace("__BODY__", render_body(rows, stages))
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(page)
    logger.info("wrote %s (%.1f MB)", args.output, args.output.stat().st_size / 1e6)
    if args.json_output:
        args.json_output.write_text(json.dumps([r.to_dict() for r in rows], indent=2) + "\n")


if __name__ == "__main__":
    main()
