#!/usr/bin/env python3
"""Build the review page for the rendering-route round: new domains plus a measured A/B.

Deliberately not another N-arm grid. ``build_realism_gallery.py`` compares arms of the same
scene; this page has two different jobs -- show six new domains, and report whether two new
rendering passes did anything -- and a grid would flatten the second into the first.

Clips are inlined as data URIs because an artifact is served under a CSP that blocks every
external host, and they are transcoded down first because the page has a 16 MB ceiling.

Usage::

    build_rendering_route_page.py --new DIR --ab-upgraded DIR --ab-baseline DIR \\
        --measurements JSON --out PAGE.html
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import logging
import subprocess
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)

# Total inlined video budget. The artifact ceiling is 16 MB including markup and base64's
# 33% expansion, so the raw budget has to sit well under it.
PAGE_BUDGET_MB = 10.5

# What each new domain is and why it is here. Kept beside the page rather than derived from
# VARIANT_LABELS: the label answers "what is this", and a review page has to answer "why".
DOMAINS: tuple[tuple[str, str, str, str, str], ...] = (
    (
        "O-24",
        "lego_bricks",
        "LEGO",
        "LEGO brick run",
        "Moulded ABS on a studded baseplate. Studs go on the top face, not the side: "
        "O-24's camera looks along the row's narrow faces, so side studs would be invisible "
        "at frame 0 &mdash; and frame 0 is what the model is given.",
    ),
    (
        "O-24",
        "circuit_cards",
        "factory",
        "Circuit boards in a rack",
        "Solder-mask green with gold edge fingers, at a sixth the thickness of a domino. "
        "It topples like a card rather than a block &mdash; a visibly different dynamic "
        "from the same solved rest angles.",
    ),
    (
        "O-39",
        "lego_maze",
        "LEGO",
        "LEGO baseplate maze",
        "Walls laid in running bond, each course offset half a brick. Aligned joints read "
        "as a repeated texture rather than as assembled parts; the offset is the whole "
        "difference.",
    ),
    (
        "O-39",
        "aquarium_maze",
        "aquarium",
        "Planted aquascape maze",
        "Wet stone at a roughness no dry rock in the library has, stem plants scattered "
        "strictly inside the wall footprint, under a thin water surface whose thickness was "
        "computed against the answer tolerance, not chosen for looks.",
    ),
    (
        "O-17",
        "lego_plates",
        "LEGO",
        "Translucent LEGO plates",
        "LEGO's transparent parts are the same ABS with a transmission weight, so "
        "overlapping two of them <em>is</em> subtractive mixing in the domain's own idiom. "
        "The one new domain that also exercises the light table.",
    ),
    (
        "O-15",
        "lego_arena",
        "LEGO",
        "LEGO brick arena",
        "The brick walls <em>are</em> the reflecting boundary, built exactly on it: their "
        "inner face is the surface the trajectory was solved against.",
    ),
)


def shrink(src: Path, dst: Path, width: int, crf: int) -> Path | None:
    """Transcode one clip small enough to inline.

    Args:
        src: Source mp4.
        dst: Destination mp4.
        width: Target width in pixels; height follows the aspect ratio.
        crf: x264 quality, lower is better.

    Returns:
        The destination path, or None if ffmpeg failed.
    """
    dst.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(src),
            "-vf",
            f"scale={width}:-2",
            "-c:v",
            "libx264",
            "-crf",
            str(crf),
            "-preset",
            "veryfast",
            "-an",
            str(dst),
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0 or not dst.is_file():
        logger.warning("ffmpeg failed for %s: %s", src, result.stderr.strip()[:200])
        return None
    return dst


def embed(path: Path | None, budget: dict[str, float], absent: str = "not rendered") -> str:
    """Inline a clip as a data URI, or say plainly why it is not there.

    Args:
        path: Clip to inline, or None.
        budget: Mutable {"used", "cap"} in MB.
        absent: What to show instead, worded so a deliberate scope limit is not misread
            as a failed render.

    Returns:
        HTML for a video element or a placeholder.
    """
    if path is None or not path.is_file():
        return f'<div class="missing">{html.escape(absent)}</div>'
    size_mb = path.stat().st_size / 1e6
    if budget["used"] + size_mb > budget["cap"]:
        return f'<div class="missing">omitted, page budget ({size_mb:.1f}&nbsp;MB)</div>'
    budget["used"] += size_mb
    data = base64.b64encode(path.read_bytes()).decode()
    return (
        '<video controls muted loop playsinline preload="metadata" '
        f'src="data:video/mp4;base64,{data}"></video>'
    )


def find_clip(root: Path, family: str, variant: str) -> Path | None:
    """Return the first ground_truth.mp4 for one family/variant under a render root.

    Args:
        root: Render output root.
        family: VBVR family id.
        variant: Variant id.

    Returns:
        The clip path, or None when the render is absent.
    """
    # VERIFIED against a real render root: <root>/<family>/<sample>/variants/<variant>/.
    matches = sorted((root / family).glob(f"*/variants/{variant}/ground_truth.mp4"))
    return matches[0] if matches else None


def measurement_rows(measurements: list[dict]) -> str:
    """Render the A/B table, letting the numbers say what happened.

    Args:
        measurements: Output of measure_render_upgrades.py.

    Returns:
        HTML table rows.
    """
    rows = []
    for item in measurements:
        delta = float(item["saturation_delta"])
        value = float(item["value_delta"])
        ratio = float(item["edge_contrast_ratio"])
        masked = float(item.get("masked_fraction", 0.0))
        # A row whose mask has stopped isolating the coloured elements is measuring the
        # ground, and it says so rather than printing numbers. Showing an uninterpretable
        # measurement as though it were a null is the specific mistake this page is about.
        if masked > 0.10:
            cells = (
                f'<td class="warn" colspan="4">mask claims {masked * 100:.0f}% of the '
                "frame &mdash; measuring the ground, not the elements. Not interpretable."
                "</td>"
            )
        else:
            sat_class = "up" if delta >= 5 else "flat" if delta > -5 else "down"
            val_class = "up" if value >= 5 else "flat" if value > -5 else "down"
            edge_class = "up" if ratio >= 1.03 else "flat" if ratio > 0.97 else "down"
            cells = (
                f'<td class="num {sat_class}">{delta:+.0f}</td>'
                f'<td class="num {val_class}">{value:+.0f}</td>'
                f'<td class="num">{item["hue_shift"]:.2f}</td>'
                f'<td class="num {edge_class}">&times;{ratio:.3f}</td>'
            )
        rows.append(
            f'<tr><th scope="row">{html.escape(item["family"])}'
            f"<span>{html.escape(item['variant'])}</span></th>{cells}</tr>"
        )
    return "\n".join(rows)


def build(args: argparse.Namespace) -> str:
    """Assemble the page.

    Args:
        args: Parsed CLI arguments.

    Returns:
        The complete HTML document body.
    """
    budget = {"used": 0.0, "cap": PAGE_BUDGET_MB}
    measurements = json.loads(args.measurements.read_text()) if args.measurements else []

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)

        cards = []
        for family, variant, world, title, blurb in DOMAINS:
            clip = find_clip(args.new, family, variant)
            small = shrink(clip, work / f"{variant}.mp4", args.width, args.crf) if clip else None
            cards.append(
                f'<figure class="domain">{embed(small, budget)}'
                f'<figcaption><p class="eyebrow">{html.escape(world)} &middot; '
                f"{html.escape(family)}</p>"
                f"<h3>{html.escape(title)}</h3><p>{blurb}</p></figcaption></figure>"
            )

        pairs = []
        for item in measurements:
            family, variant = item["family"], item["variant"]
            base = find_clip(args.ab_baseline, family, variant)
            up = find_clip(args.ab_upgraded, family, variant)
            base_small = (
                shrink(base, work / f"{variant}_base.mp4", args.width, args.crf) if base else None
            )
            up_small = shrink(up, work / f"{variant}_up.mp4", args.width, args.crf) if up else None
            pairs.append(
                f'<div class="pair"><h3>{html.escape(family)} &middot; '
                f"{html.escape(variant)}</h3>"
                f'<div class="pair-grid">'
                f"<figure>{embed(base_small, budget)}"
                f"<figcaption>baseline &mdash; front light only</figcaption></figure>"
                f"<figure>{embed(up_small, budget)}"
                f"<figcaption>+ back light, + micro-bevel</figcaption></figure>"
                f"</div></div>"
            )

        page = TEMPLATE.format(
            domains="\n".join(cards),
            pairs="\n".join(pairs),
            rows=measurement_rows(measurements),
            width=args.width,
            crf=args.crf,
            used=budget["used"],
        )
    return page


TEMPLATE = """<title>Back Light and Brick Studs</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?\
family=Instrument+Serif:ital@0;1&family=IBM+Plex+Sans:wght@400;500;600&\
family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>
  :root {{
    --ground: #f4f6f8;
    --card: #ffffff;
    --ink: #16202b;
    --muted: #5b6b7c;
    --line: #d5dde5;
    --accent: #0d7d84;
    --accent-soft: #e2f1f1;
    --warm: #b4632a;
    --down: #a53f3f;
    --shadow: 0 1px 2px #16202b0d, 0 10px 30px #16202b0a;
  }}
  :root:not([data-theme="light"]) {{
    color-scheme: light dark;
  }}
  @media (prefers-color-scheme: dark) {{
    :root:not([data-theme="light"]) {{
      --ground: #10161d;
      --card: #18212b;
      --ink: #e7edf3;
      --muted: #94a5b6;
      --line: #2b3743;
      --accent: #4fc9cf;
      --accent-soft: #16323a;
      --warm: #dd9a5e;
      --down: #e07a7a;
      --shadow: 0 1px 2px #0006, 0 12px 34px #0004;
    }}
  }}
  :root[data-theme="dark"] {{
    --ground: #10161d;
    --card: #18212b;
    --ink: #e7edf3;
    --muted: #94a5b6;
    --line: #2b3743;
    --accent: #4fc9cf;
    --accent-soft: #16323a;
    --warm: #dd9a5e;
    --down: #e07a7a;
    --shadow: 0 1px 2px #0006, 0 12px 34px #0004;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: var(--ground);
    color: var(--ink);
    font: 400 16px/1.6 "IBM Plex Sans", system-ui, -apple-system, sans-serif;
    -webkit-font-smoothing: antialiased;
  }}
  .wrap {{ max-width: 1120px; margin: 0 auto; padding: 64px 24px 96px; }}
  header.top {{ border-bottom: 2px solid var(--ink); padding-bottom: 26px; margin-bottom: 44px; }}
  .kicker {{
    font: 500 12px/1 "IBM Plex Mono", monospace;
    letter-spacing: .16em; text-transform: uppercase; color: var(--accent); margin: 0 0 18px;
  }}
  h1 {{
    font: 400 clamp(38px, 6vw, 68px)/1.02 "Instrument Serif", Georgia, serif;
    margin: 0 0 16px; text-wrap: balance; letter-spacing: -.01em;
  }}
  .lede {{ font-size: 19px; color: var(--muted); max-width: 62ch; margin: 0; }}
  h2 {{
    font: 400 clamp(26px, 3.4vw, 36px)/1.1 "Instrument Serif", Georgia, serif;
    margin: 0 0 8px; text-wrap: balance;
  }}
  h3 {{ font: 600 17px/1.3 "IBM Plex Sans", sans-serif; margin: 0 0 6px; }}
  section {{ margin: 0 0 62px; }}
  section > p {{ color: var(--muted); max-width: 68ch; }}
  .section-head {{ margin-bottom: 26px; }}
  .section-head p {{ color: var(--muted); max-width: 68ch; margin: 6px 0 0; }}
  .finding {{
    background: var(--accent-soft); border-left: 3px solid var(--accent);
    border-radius: 0 10px 10px 0; padding: 22px 26px; margin: 26px 0;
  }}
  .finding p {{ margin: 0; max-width: 66ch; }}
  .finding p + p {{ margin-top: 12px; }}
  .tablewrap {{ overflow-x: auto; margin: 22px 0 0; }}
  table {{ border-collapse: collapse; width: 100%; min-width: 520px; font-size: 15px; }}
  caption {{
    text-align: left; color: var(--muted); font-size: 14px; padding-bottom: 10px;
  }}
  th, td {{ text-align: left; padding: 11px 14px; border-bottom: 1px solid var(--line); }}
  thead th {{
    font: 500 11px/1.3 "IBM Plex Mono", monospace; letter-spacing: .1em;
    text-transform: uppercase; color: var(--muted); border-bottom: 1px solid var(--ink);
  }}
  tbody th {{ font-weight: 600; }}
  tbody th span {{
    display: block; font: 400 13px "IBM Plex Mono", monospace; color: var(--muted);
  }}
  .num {{
    font: 500 15px "IBM Plex Mono", monospace; font-variant-numeric: tabular-nums;
    text-align: right;
  }}
  .up {{ color: var(--accent); }}
  .down {{ color: var(--down); }}
  .flat {{ color: var(--muted); }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(330px, 1fr)); gap: 24px; }}
  figure {{ margin: 0; }}
  .domain {{
    background: var(--card); border: 1px solid var(--line); border-radius: 14px;
    overflow: hidden; box-shadow: var(--shadow); display: flex; flex-direction: column;
  }}
  .domain video {{ width: 100%; display: block; background: #0b0f14; }}
  .domain figcaption {{ padding: 18px 20px 22px; }}
  .domain figcaption p:last-child {{ margin: 0; color: var(--muted); font-size: 15px; }}
  .eyebrow {{
    font: 500 11px/1 "IBM Plex Mono", monospace; letter-spacing: .12em;
    text-transform: uppercase; color: var(--accent); margin: 0 0 8px;
  }}
  .pair {{ margin: 0 0 32px; }}
  .pair-grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 16px;
  }}
  .pair-grid video {{ width: 100%; display: block; border-radius: 10px; background: #0b0f14; }}
  .pair-grid figcaption {{
    font: 500 12px/1.4 "IBM Plex Mono", monospace; color: var(--muted); padding-top: 8px;
  }}
  .verdicts {{ display: grid; gap: 16px; margin-top: 28px; }}
  .verdict-card {{
    background: var(--card); border: 1px solid var(--line); border-left-width: 3px;
    border-radius: 0 12px 12px 0; padding: 18px 22px;
  }}
  .verdict-card.ok {{ border-left-color: var(--accent); }}
  .verdict-card.warn-card {{ border-left-color: var(--warm); }}
  .verdict-card.null-card {{ border-left-color: var(--muted); }}
  .verdict-card p {{ color: var(--muted); max-width: 70ch; margin: 8px 0 0; }}
  td.warn {{ color: var(--warm); font-size: 14px; }}
  .missing {{
    display: grid; place-items: center; min-height: 160px; color: var(--muted);
    background: var(--accent-soft); border-radius: 10px; font-size: 14px;
  }}
  ul.notes {{ padding-left: 20px; color: var(--muted); max-width: 68ch; }}
  ul.notes li {{ margin-bottom: 10px; }}
  ul.notes strong {{ color: var(--ink); }}
  footer {{
    border-top: 1px solid var(--line); margin-top: 60px; padding-top: 22px;
    color: var(--muted); font-size: 14px;
  }}
  code {{ font: 400 .92em "IBM Plex Mono", monospace; }}
</style>

<div class="wrap">
  <header class="top">
    <p class="kicker">VBVR-Natural &middot; rendering-route</p>
    <h1>Back light and brick studs</h1>
    <p class="lede">Three rendering passes and six new domains. The passes come from one
    diagnosis: every light in this renderer was a front light. The domains come from the
    other direction &mdash; a deliberate break from eight consecutive families staged as
    static scenes with a drawn answer.</p>
  </header>

  <section>
    <div class="section-head">
      <h2>The diagnosis</h2>
    </div>
    <div class="finding">
      <p><code>add_sun</code> sits at 54&deg; elevation on the camera's side. The key and
      fill area lights are at <code>(-4.5, -3.0, 9.0)</code> and <code>(4.5, 2.5, 7.0)</code>
      &mdash; both above, both in front. There was no light anywhere behind the subject, so
      the standard three-point rig has been missing its third light the whole time.</p>
      <p>That single absence explains three separate disappointments: transmissive carriers
      rendering at under half the saturation of their reflective siblings, foliage
      translucency measuring null, and stained glass reading muddy brown. Correct physics
      with nothing on the far side has nothing to transmit.</p>
    </div>
    <div class="tablewrap">
      <table>
        <caption>90th-percentile HSV saturation, five-family renders, 2026-08-31.</caption>
        <thead><tr><th>carrier</th><th>kind</th><th class="num">sat p90</th></tr></thead>
        <tbody>
          <tr><th scope="row">watercolour paper</th><td>reflective</td>
              <td class="num">121</td></tr>
          <tr><th scope="row">tie-dye fabric</th><td>reflective</td>
              <td class="num">140</td></tr>
          <tr><th scope="row">stained glass</th><td>transmissive</td>
              <td class="num down">52</td></tr>
          <tr><th scope="row">lighting gels</th><td>transmissive</td>
              <td class="num down">63</td></tr>
        </tbody>
      </table>
    </div>
  </section>

  <section>
    <div class="section-head">
      <h2>Did it work? Partly, and not the way I claimed</h2>
      <p>Two paired renders, identical in every respect except the two new flags. This is
      the step <code>--wear</code> and <code>--translucent-foliage</code> both skipped, and
      both turned out to be null.</p>
    </div>
    <div class="finding">
      <p><strong>The A/B caught two faults in the instrument before it measured anything
      about the renderer</strong>, which is the case for building it at all.</p>
      <p><strong>The colour mask was measuring the ground.</strong> At a saturation floor of
      40 it claimed 28.8% of the frame &mdash; the &ldquo;desaturated&rdquo; tile ground sits
      at 48&ndash;56, so background outnumbered the coloured disc about twelve to one and the
      90th percentile never reached the element. Both arms read the ground's saturation while
      the disc had visibly gone from muted teal to glowing cyan. The floor is now 80, chosen
      from a plateau: masked fraction is 2.3% at 80, 2.3% at 120, 2.2% at 160 &mdash; a gap
      with nothing in it.</p>
      <p><strong>The bevel radius was sub-pixel.</strong> 0.006 world units is 0.69&nbsp;px at
      this framing, and the code called it &ldquo;about half a pixel &mdash; a highlight&rdquo;.
      Half a pixel is not a highlight. It is now specified in <em>rendered pixels</em> and
      converted against the camera actually in the scene, measured by projecting two points
      through it rather than derived from focal length and sensor fit.</p>
    </div>
    <div class="tablewrap">
      <table>
        <caption>Saturation over coloured pixels, and local contrast in a narrow band
        around detected edges. Measured on <code>final_frame.png</code>, through the codec,
        never on a probe render.</caption>
        <thead><tr><th>clip</th><th class="num">&Delta; saturation</th>
          <th class="num">&Delta; brightness</th><th class="num">hue shift</th>
          <th class="num">edge contrast</th></tr></thead>
        <tbody>
{rows}
        </tbody>
      </table>
    </div>
{pairs}
    <div class="verdicts">
      <div class="verdict-card ok">
        <h3>Light table &mdash; works, by brightening</h3>
        <p>On <code>stained_glass</code> at the original setting: <strong>+69
        brightness</strong> against <strong>+6 saturation</strong>. The disc reads vivid
        because it is brighter, which is a different claim from the one the feature was
        built on. Hue moved 1.75 of 180, so it is not corrupting the label &mdash; the risk
        worth checking on a colour-answer family.</p>
        <p>That setting also clipped the surround to white, so it was dimmed to 0.9 and
        shrunk to 0.75&times; half-width, which cut the effect to +8 brightness. <strong>The
        useful setting is between the two and has not been swept.</strong></p>
      </div>
      <div class="verdict-card warn-card">
        <h3>Light table &mdash; and it almost never places</h3>
        <p>Across the eight clips rendered with <code>--back-light</code>, the table placed
        on <strong>exactly one</strong>. <code>gemstone_table</code> and
        <code>lego_plates</code> both <em>refused</em>: their transmissive geometry has no
        clearance beneath it, and the pass declines rather than moving an answer-bearing
        element to fit a light.</p>
        <p>That refusal is the design working. It also means the
        <code>gemstone_table</code> arm was <strong>never testing the light table at
        all</strong> &mdash; its only changes were the kicker and the bevel, so its flat
        reading is expected, not evidence.</p>
      </div>
      <div class="verdict-card null-card">
        <h3>Micro-bevel &mdash; no effect this metric can see</h3>
        <p>&times;1.054 on one clip, &times;0.941 on the other. Net null at 2.5&nbsp;px,
        as it was at 0.69&nbsp;px.</p>
        <p>But the metric may have the wrong sign expectation: a bevel both <em>adds</em> a
        specular highlight along an edge and <em>softens</em> the normal discontinuity, and
        those push edge-band contrast in opposite directions. <strong>Recorded as
        inconclusive, not as a null</strong> &mdash; a better test needs a highlight-specific
        measure, not a contrast one.</p>
      </div>
    </div>
  </section>

  <section>
    <div class="section-head">
      <h2>Six new domains</h2>
      <p>LEGO earns its place beyond having been asked for. It is saturated, hard-edged and
      geometric &mdash; the register the <em>abstract</em> frames already sit in &mdash;
      while being an unambiguously real, mass-produced, heavily photographed object. Every
      other natural staging moves away from the abstract look to buy realism; this one keeps
      the look and buys realism anyway, which makes it a control against the hypothesis that
      gains come from looking more like a photograph in general.</p>
    </div>
    <div class="grid">
{domains}
    </div>
  </section>

  <section>
    <div class="section-head">
      <h2>Two things worth keeping</h2>
    </div>
    <ul class="notes">
      <li><strong>The light table refuses rather than fits.</strong> It is placed from the
      measured underside of the transmissive geometry &mdash; found by Transmission Weight,
      not by object name &mdash; and declines to place itself when the clearance is not
      there. Moving an answer-bearing element to make room for a light would be exactly the
      corruption this pipeline exists to avoid.</li>
      <li><strong>Water thickness is an answer parameter, not a look parameter.</strong>
      Refraction through a flat slab displaces everything seen through it. Computed at this
      framing for the worst incidence the frame corner reaches: 0.12 &rarr; 1.35&nbsp;px,
      0.90 &rarr; 10.13&nbsp;px, 1.50 &rarr; 16.89&nbsp;px, against EvalKit's 30&nbsp;px
      bar. A full-depth column would not fail outright &mdash; it would spend a third of the
      tolerance on a decoration.</li>
      <li><strong>The bevel is a shader node, not a modifier.</strong> It perturbs the
      shading normal only, so it cannot move a silhouette and answer geometry keeps its
      exact pixel footprint. Costs roughly 20% render time.</li>
    </ul>
  </section>

  <footer>
    Clips compressed to {width}px / CRF {crf} to fit an embedded page
    ({used:.1f}&nbsp;MB inlined) &mdash; surface detail is softer here than in the source
    renders on the PVC.
  </footer>
</div>
"""


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--new", type=Path, required=True)
    parser.add_argument("--ab-upgraded", type=Path, required=True)
    parser.add_argument("--ab-baseline", type=Path, required=True)
    parser.add_argument("--measurements", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--width", type=int, default=1000)
    parser.add_argument("--crf", type=int, default=23)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(build(args))
    print(f"wrote {args.out} ({args.out.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
