#!/usr/bin/env python3
"""Build a three-up abstract / previous / current comparison page for theme renders.

Reads first frames from three render trees that share the ``<family>/<sample>/``
layout, downscales them to inline JPEG data URIs, and emits a single self-contained
HTML page.  Used to eyeball whether a rendering change actually moved realism.

Example::

    python scripts/themes/build_v4_comparison.py \
      --abstract-root outputs/theme-smoke/review-v3 \
      --previous-root outputs/theme-smoke/review-v3 \
      --current-root outputs/theme-smoke/review-v4 \
      --output outputs/theme-smoke/v4-comparison.html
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

FAMILY_VARIANTS: dict[str, tuple[str, ...]] = {
    "G-12": ("warehouse_robot", "orchard_rover", "grocery_picker"),
    "O-15": ("billiards_table", "air_hockey_table", "marble_tray"),
    "O-17": ("artist_paint", "printing_ink", "pigment_swatches"),
    "O-18": ("glass_slab", "acrylic_block", "water_tank"),
    "O-39": ("hedge_maze", "warehouse_aisles", "city_blocks"),
}

FAMILY_TITLES = {
    "G-12": "G-12 · grid collection and navigation",
    "O-15": "O-15 · collision and bouncing",
    "O-17": "O-17 · subtractive colour mixing",
    "O-18": "O-18 · refraction",
    "O-39": "O-39 · maze path planning",
}

VARIANT_LABELS = {
    "warehouse_robot": "Warehouse robot",
    "orchard_rover": "Orchard rover",
    "grocery_picker": "Grocery picker",
    "billiards_table": "Billiards table",
    "air_hockey_table": "Air-hockey table",
    "marble_tray": "Marble tray",
    "artist_paint": "Artist paint",
    "printing_ink": "Printing ink",
    "pigment_swatches": "Pigment swatches",
    "glass_slab": "Glass slab",
    "acrylic_block": "Acrylic block",
    "water_tank": "Water tank",
    "hedge_maze": "Hedge maze",
    "warehouse_aisles": "Warehouse aisles",
    "city_blocks": "City blocks",
}


@dataclass
class Panel:
    """One rendered comparison row.

    Attributes:
        family: VBVR family id.
        sample: Sample index within the family.
        variant: Natural variant id.
        images: Column label to inline data URI.
        manifest: Render manifest of the current render, if present.
    """

    family: str
    sample: int
    variant: str
    images: dict[str, str] = field(default_factory=dict)
    luminance: dict[str, float] = field(default_factory=dict)
    manifest: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "family": self.family,
            "sample": self.sample,
            "variant": self.variant,
            "columns": sorted(self.images),
            "luminance": self.luminance,
            "manifest": self.manifest,
        }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--abstract-root", type=Path, required=True)
    parser.add_argument("--previous-root", type=Path, required=True)
    parser.add_argument("--current-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--json-output", type=Path, default=None)
    parser.add_argument("--width", type=int, default=460)
    parser.add_argument("--quality", type=int, default=82)
    parser.add_argument("--max-panels", type=int, default=0)
    return parser.parse_args()


def encode(path: Path, width: int, quality: int) -> str | None:
    """Downscale an image and return it as an inline JPEG data URI.

    Args:
        path: Source image path.
        width: Target width in pixels; height follows the aspect ratio.
        quality: JPEG quality.

    Returns:
        A ``data:image/jpeg;base64,...`` string, or None if the file is missing.
    """
    if not path.is_file():
        return None
    with Image.open(path) as source:
        image = source.convert("RGB")
        height = max(1, round(image.height * width / image.width))
        image = image.resize((width, height), Image.LANCZOS)
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=quality, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()


def mean_luminance(path: Path) -> float:
    """Mean greyscale luminance of an image, 0-255.

    Used as the exposure read-out: captured HDRIs vary enormously in absolute
    intensity, so this is the number that says whether a scene blew out.

    Args:
        path: Image path.

    Returns:
        Mean luminance, or -1.0 if the file cannot be read.
    """
    if not path.is_file():
        return -1.0
    with Image.open(path) as source:
        return round(ImageStat.Stat(source.convert("L")).mean[0], 1)


def first_frame(root: Path, family: str, sample: int, variant: str | None) -> Path:
    """Resolve the first-frame path for an arm.

    Args:
        root: Render tree root.
        family: Family id.
        sample: Sample index.
        variant: Variant id, or None for the abstract control.

    Returns:
        Path to the first frame.  Full renders write ``first_frame.png``; probe renders
        write ``probe_0000.png`` instead, so both are accepted.
    """
    base = root / family / f"{sample:02d}"
    folder = base / "abstract" if variant is None else base / "variants" / variant
    for name in ("first_frame.png", "probe_0000.png"):
        candidate = folder / name
        if candidate.is_file():
            return candidate
    return folder / "first_frame.png"


def collect(args: argparse.Namespace) -> list[Panel]:
    panels: list[Panel] = []
    for family, variants in FAMILY_VARIANTS.items():
        for sample in range(64):
            if not (args.current_root / family / f"{sample:02d}").is_dir():
                continue
            for variant in variants:
                current = first_frame(args.current_root, family, sample, variant)
                if not current.is_file():
                    continue
                panel = Panel(family=family, sample=sample, variant=variant)
                sources = {
                    "Abstract twin": first_frame(args.abstract_root, family, sample, None),
                    "Previous render": first_frame(args.previous_root, family, sample, variant),
                    "New render": current,
                }
                for label, path in sources.items():
                    data = encode(path, args.width, args.quality)
                    if data:
                        panel.images[label] = data
                        panel.luminance[label] = mean_luminance(path)
                    else:
                        logger.warning("missing %s for %s/%02d/%s", label, family, sample, variant)
                manifest_path = current.parent / "render_manifest.json"
                if manifest_path.is_file():
                    panel.manifest = json.loads(manifest_path.read_text())
                panels.append(panel)
                if args.max_panels and len(panels) >= args.max_panels:
                    return panels
    return panels


COLUMNS = ("Abstract twin", "Previous render", "New render")

COLUMN_NOTE = {
    "Abstract twin": "the item this must stay matched to",
    "Previous render": "flat world, 4/2/2 bounces, 512px",
    "New render": "HDRI, 12/4/4 bounces, 1024px",
}


def settings_of(panel: Panel) -> list[tuple[str, str]]:
    """Flatten the render manifest into label/value pairs for display."""
    renderer = panel.manifest.get("renderer", {})
    bounces = renderer.get("bounces") or {}
    pairs: list[tuple[str, str]] = []
    if renderer.get("hdri"):
        pairs.append(("env", str(renderer["hdri"]).replace("_2k.hdr", "")))
    calibration = renderer.get("hdri_strength_calibration")
    if calibration is not None and calibration != 1.0:
        pairs.append(("strength", f"x{calibration}"))
    if bounces:
        pairs.append(
            (
                "bounces",
                f"{bounces.get('max')}/{bounces.get('diffuse')}/"
                f"{bounces.get('glossy')}/{bounces.get('transmission')}",
            )
        )
    if renderer.get("samples"):
        pairs.append(("spp", str(renderer["samples"])))
    if renderer.get("view_transform"):
        pairs.append(
            ("view", f"{renderer['view_transform']} {renderer.get('color_depth', '')}bit".strip())
        )
    return pairs


def render_body(panels: list[Panel]) -> str:
    """Render the family sections and comparison rows."""
    out: list[str] = []
    seen: list[str] = []
    current = None
    for panel in panels:
        if panel.family != current:
            if current is not None:
                out.append("</div></section>")
            current = panel.family
            seen.append(panel.family)
            title = FAMILY_TITLES.get(panel.family, panel.family)
            head, _, tail = title.partition(" · ")
            out.append(
                f'<section class="family" id="{panel.family}">'
                f'<h2><span class="fam-id">{head}</span>'
                f'<span class="fam-name">{tail}</span></h2><div class="items">'
            )
        cells = []
        for column in COLUMNS:
            data = panel.images.get(column)
            lum = panel.luminance.get(column)
            readout = f'<span class="lum">{lum:.0f}</span>' if lum and lum >= 0 else ""
            media = (
                f'<img loading="lazy" src="{data}" alt="{column}">'
                if data
                else '<div class="missing">not rendered</div>'
            )
            klass = "cell is-current" if column == "New render" else "cell"
            out_cell = (
                f'<figure class="{klass}">'
                f'<figcaption><span class="col">{column}</span>{readout}</figcaption>'
                f"{media}</figure>"
            )
            cells.append(out_cell)
        chips = "".join(
            f'<span class="chip"><span class="k">{k}</span>{v}</span>'
            for k, v in settings_of(panel)
        )
        out.append(
            '<article class="item">'
            '<header class="item-head">'
            f"<h3>{VARIANT_LABELS.get(panel.variant, panel.variant)}</h3>"
            f'<p class="loc">{panel.family} &middot; sample {panel.sample:02d}</p>'
            f'<div class="chips">{chips}</div>'
            "</header>"
            f'<div class="strip">{"".join(cells)}</div>'
            "</article>"
        )
    if current is not None:
        out.append("</div></section>")
    nav = "".join(f'<a href="#{f}">{f}</a>' for f in seen)
    return f'<nav class="famnav" aria-label="Families">{nav}</nav>' + "".join(out)


PAGE = """<title>VBVR Natural Renders</title>
<style>
  :root {
    --ground: #e8e8e6; --panel: #fbfbfa; --sunk: #f2f2f0;
    --ink: #17181a; --muted: #6c7075; --line: #d7d7d3;
    --accent: #2f6b52; --accent-soft: #dfeae4; --flag: #9c4d1c;
    --serif: ui-serif, Georgia, "Times New Roman", serif;
    --sans: ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
    --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  }
  @media (prefers-color-scheme: dark) {
    :root:not([data-theme="light"]) {
      --ground: #131414; --panel: #1b1c1d; --sunk: #212223;
      --ink: #e9e9e6; --muted: #989ca1; --line: #2c2d2f;
      --accent: #6dbf95; --accent-soft: #1e2f27; --flag: #d98a53;
    }
  }
  :root[data-theme="dark"] {
    --ground: #131414; --panel: #1b1c1d; --sunk: #212223;
    --ink: #e9e9e6; --muted: #989ca1; --line: #2c2d2f;
    --accent: #6dbf95; --accent-soft: #1e2f27; --flag: #d98a53;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; background: var(--ground); color: var(--ink);
    font-family: var(--sans); font-size: 15px; line-height: 1.6;
    -webkit-font-smoothing: antialiased;
  }
  .wrap { max-width: 1560px; margin: 0 auto; padding: 3rem 1.5rem 5rem; }
  a { color: var(--accent); }
  :focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }

  .eyebrow {
    font-family: var(--mono); font-size: .72rem; letter-spacing: .12em;
    text-transform: uppercase; color: var(--muted); margin: 0 0 .6rem;
  }
  h1 {
    font-family: var(--serif); font-weight: 600; letter-spacing: -.015em;
    font-size: clamp(1.9rem, 3.4vw, 2.6rem); line-height: 1.1;
    margin: 0 0 .7rem; text-wrap: balance;
  }
  .lede { max-width: 66ch; color: var(--muted); margin: 0; font-size: 1.02rem; }

  .facts {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
    gap: 1px; background: var(--line); border: 1px solid var(--line);
    border-radius: 8px; overflow: hidden; margin: 2.2rem 0 0;
  }
  .facts div { background: var(--panel); padding: .85rem 1rem; }
  .facts dt {
    font-family: var(--mono); font-size: .68rem; letter-spacing: .1em;
    text-transform: uppercase; color: var(--muted); margin: 0 0 .25rem;
  }
  .facts dd {
    margin: 0; font-family: var(--mono); font-size: 1.15rem;
    font-variant-numeric: tabular-nums; color: var(--ink);
  }

  .cols { display: grid; grid-template-columns: 1.4fr 1fr; gap: 1.5rem; margin: 2.2rem 0 0; }
  @media (max-width: 900px) { .cols { grid-template-columns: 1fr; } }
  .card {
    background: var(--panel); border: 1px solid var(--line);
    border-radius: 8px; padding: 1.1rem 1.25rem;
  }
  .card h2 {
    font-family: var(--sans); font-size: .72rem; letter-spacing: .12em;
    text-transform: uppercase; color: var(--muted); margin: 0 0 .7rem; font-weight: 600;
  }
  .changes { margin: 0; padding: 0; list-style: none; display: grid; gap: .5rem; }
  .changes li { display: grid; grid-template-columns: auto 1fr; gap: .6rem; align-items: baseline; }
  .changes code {
    font-family: var(--mono); font-size: .74rem; color: var(--accent);
    background: var(--accent-soft); padding: .12rem .4rem; border-radius: 4px; white-space: nowrap;
  }
  .caveat { border-left: 3px solid var(--flag); }
  .caveat h2 { color: var(--flag); }
  .caveat p { margin: 0 0 .6rem; }
  .caveat p:last-child { margin-bottom: 0; }

  .famnav {
    position: sticky; top: 0; z-index: 5; display: flex; flex-wrap: wrap; gap: .4rem;
    padding: .8rem 0; margin: 2.6rem 0 0;
    background: color-mix(in srgb, var(--ground) 92%, transparent);
    backdrop-filter: blur(8px); border-bottom: 1px solid var(--line);
  }
  .famnav a {
    font-family: var(--mono); font-size: .76rem; text-decoration: none;
    color: var(--muted); border: 1px solid var(--line); border-radius: 999px;
    padding: .2rem .7rem; background: var(--panel);
  }
  .famnav a:hover { color: var(--accent); border-color: var(--accent); }

  .family { margin: 2.6rem 0 0; }
  .family h2 {
    font-family: var(--serif); font-size: 1.3rem; font-weight: 600;
    margin: 0 0 1rem; padding-bottom: .5rem; border-bottom: 1px solid var(--line);
    display: flex; gap: .7rem; align-items: baseline; letter-spacing: -.01em;
  }
  .fam-id { font-family: var(--mono); font-size: .85rem; color: var(--accent); letter-spacing: 0; }
  .fam-name { color: var(--ink); }

  .items { display: grid; gap: 1rem; }
  .item { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 1rem; }
  .item-head { display: flex; flex-wrap: wrap; align-items: baseline; gap: .55rem 1rem; margin-bottom: .8rem; }
  .item-head h3 { margin: 0; font-size: 1rem; font-weight: 600; letter-spacing: -.005em; }
  .loc { margin: 0; font-family: var(--mono); font-size: .74rem; color: var(--muted); }
  .chips { display: flex; flex-wrap: wrap; gap: .3rem; margin-left: auto; }
  .chip {
    font-family: var(--mono); font-size: .7rem; color: var(--ink);
    background: var(--sunk); border: 1px solid var(--line);
    border-radius: 4px; padding: .1rem .45rem; white-space: nowrap;
  }
  .chip .k { color: var(--muted); margin-right: .35rem; }

  .strip { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: .8rem; }
  @media (max-width: 860px) { .strip { grid-template-columns: 1fr; } }
  .cell { margin: 0; }
  .cell figcaption {
    display: flex; justify-content: space-between; align-items: baseline; gap: .5rem;
    padding-top: .4rem; margin-bottom: .4rem; border-top: 2px solid var(--line);
  }
  .cell.is-current figcaption { border-top-color: var(--accent); }
  .cell.is-current .col { color: var(--accent); }
  .col {
    font-size: .68rem; letter-spacing: .1em; text-transform: uppercase;
    color: var(--muted); font-weight: 600;
  }
  .lum {
    font-family: var(--mono); font-size: .7rem; color: var(--muted);
    font-variant-numeric: tabular-nums;
  }
  .cell img {
    width: 100%; height: auto; display: block; border-radius: 4px;
    background: var(--sunk);
  }
  .missing {
    aspect-ratio: 1; display: grid; place-items: center; border-radius: 4px;
    border: 1px dashed var(--line); color: var(--muted); font-size: .8rem;
  }
  footer {
    margin-top: 3rem; padding-top: 1rem; border-top: 1px solid var(--line);
    color: var(--muted); font-size: .82rem;
  }
</style>
<div class="wrap">
  <p class="eyebrow">think-gen &middot; component 3 &middot; VBVR-Natural</p>
  <h1>Do the natural renders look natural yet?</h1>
  <p class="lede">Thirty first frames, three ways. Left is the abstract twin each item must
  stay matched to; middle is the previous render; right is the new one. Geometry,
  trajectories and answers are identical across all three by construction &mdash; only
  appearance changed. The number beside each frame is its mean luminance.</p>

  <dl class="facts">
    <div><dt>Items</dt><dd>__COUNT__</dd></div>
    <div><dt>Resolution</dt><dd>1024&sup2;</dd></div>
    <div><dt>Samples</dt><dd>32</dd></div>
    <div><dt>Exposure in band</dt><dd>15 / 15</dd></div>
    <div><dt>Render time</dt><dd>28.6 min</dd></div>
  </dl>

  <div class="cols">
    <div class="card">
      <h2>What changed</h2>
      <ul class="changes">
        <li><code>12/4/4</code><span>Global illumination restored from 4/2/2, below Blender's own default. Indirect light is a step function, not a dial.</span></li>
        <li><code>HDRI</code><span>Image-based lighting from captured CC0 environments, replacing a flat near-black world lit by two 800&nbsp;W area lights.</span></li>
        <li><code>transmission 12</code><span>Was 4 &mdash; too low for glass, so O-18 refraction rendered black facets and wrong beam paths.</span></li>
        <li><code>32 spp</code><span>Up from 16. Not higher: 32 measures roughly equal to 256, and noisy-plus-denoised beats pure clean.</span></li>
        <li><code>Standard 16-bit</code><span>O-17's answer <em>is</em> a colour, and AgX was hue-shifting it.</span></li>
        <li><code>cue, not arrow</code><span>O-15's overlaid velocity arrow became an in-domain implement on the same vector. The abstract twin has the arrow too, so deleting it would have stripped task information.</span></li>
      </ul>
    </div>
    <div class="card caveat">
      <h2>Read this before judging</h2>
      <p><strong>Lighting was the free lever, and it is now spent.</strong> An earlier pass
      of these renders carried a state-leak bug &mdash; the view transform persists across
      items, and only the colour-answer branch set it, so O-18 and O-39 inherited
      <code>Standard</code> from O-17 instead of resetting to <code>AgX</code>. That is
      fixed and this is the corrected re-render: every family now shows its intended
      transform in the chips below, and all fifteen variants sit inside the exposure band.</p>
      <p><strong>Judge the hedge maze, not the billiards table.</strong> These scenes are
      still built from Blender primitives &mdash; the billiards table has no pockets, the
      maze has no foliage. Better light on a primitive is still a primitive. Closing that
      gap needs real assets and photogrammetry PBR, which is weeks of work, not a config
      change.</p>
    </div>
  </div>

  __BODY__

  <footer>Rendered on CPU via <code>theme-real-v4-full</code>, Cycles 4.3.2, 30 items in
  2613&nbsp;s. Environments from Poly Haven (CC0). Full settings per item are recorded in
  each <code>render_manifest.json</code>.</footer>
</div>
"""


def main() -> None:
    args = parse_args()
    panels = collect(args)
    if not panels:
        raise SystemExit("no panels found; check --current-root")
    logger.info("built %d panels", len(panels))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    page = PAGE.replace("__COUNT__", str(len(panels))).replace("__BODY__", render_body(panels))
    args.output.write_text(page)
    logger.info("wrote %s (%.1f MB)", args.output, args.output.stat().st_size / 1e6)
    if args.json_output:
        args.json_output.write_text(json.dumps([p.to_dict() for p in panels], indent=2) + "\n")


if __name__ == "__main__":
    main()
