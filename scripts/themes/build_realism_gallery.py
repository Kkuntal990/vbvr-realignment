#!/usr/bin/env python3
"""Build a side-by-side review page comparing render-realism arms.

One row per clip, one video per arm, every arm showing the SAME scene at the same camera
and the same frame count -- the arms differ only in the render flags under test, so any
visible difference is the flag. Where a 2AFC report is supplied its numbers are shown
against the arm they judge, because "which looks better" is exactly the question a reader
will otherwise answer by vibes.

Clips are transcoded down before embedding: a data-URI page has a hard 16 MB ceiling and
base64 inflates by a third. The default 960 px at CRF 22 keeps surface texture legible,
which matters because texture is most of what separates these arms.

Example::

    python scripts/themes/build_realism_gallery.py \\
        --arm base=/outputs/theme-smoke/realism-v2/base \\
        --arm wear=/outputs/theme-smoke/realism-v2/wear \\
        --twoafc /outputs/analysis/realism_2afc_base_vs_wear.json \\
        --output realism-gallery.html
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import logging
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

FAMILY_TITLES = {
    "O-15": "Elastic bouncing",
    "O-17": "Subtractive colour mixing",
    "O-24": "Domino chain gap analysis",
    "O-39": "Maze solving",
    "G-168": "Rectangle closest to square",
    "O-18": "Refraction at an angled interface",
}

ARM_BLURB = {
    "base": "Current renderer: sun, camera response, asset tier v2, real geometry.",
    "wear": "The same, plus --wear: curvature-driven edge wear, scratches, "
    "per-instance hue and roughness jitter.",
    "infinigen": "The same as wear, plus Infinigen procedural organics replacing the "
    "primitive stand-ins.",
    "dressing": "Baseline flags plus Infinigen rocks and grass scattered on the empty "
    "ground, never within 0.22 units of any answer-bearing object. No --wear, so the "
    "only difference from baseline is the dressing.",
    "translucent": "Baseline flags plus a Translucent BSDF mixed behind every foliage "
    "material, so leaves are lit through rather than only from the sun side.",
    "motionblur": "Baseline flags plus Cycles motion blur. WITHDRAWN as unsafe: it "
    "re-times the animation and corrupts the FIRST frame, which is the model's input.",
    "render": "Baseline renderer: sun, camera response, asset tier v2, real geometry. "
    "No motion blur, no wear.",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--arm",
        action="append",
        required=True,
        metavar="LABEL=PATH",
        help="render root for one arm; repeat, order is preserved in the page",
    )
    parser.add_argument(
        "--arm-scope",
        action="append",
        default=[],
        metavar="LABEL=FAM,FAM",
        help="Families an arm is DELIBERATELY limited to. Without this, an arm that is "
        "merely still rendering is indistinguishable from one that was scoped out, and "
        "the page would report work-in-progress as a design decision.",
    )
    parser.add_argument(
        "--title",
        type=str,
        default="Render Realism Arms",
        help="Page name. The <title> tag is what names a published artifact -- the tag "
        "always wins over the publish parameter, so a hardcoded one silently mislabels "
        "every page built from this script.",
    )
    parser.add_argument("--subtitle", type=str, default="")
    parser.add_argument("--twoafc", type=Path, default=None)
    parser.add_argument("--output", type=Path, required=True)
    # 960/CRF22 measured at 1.32 MB for ten clips, so three arms sit near 3 MB against a
    # 14 MB budget. The earlier 640/CRF30 default came in at 0.29 MB -- it left most of the
    # budget unspent while blurring away the surface texture this page exists to compare.
    parser.add_argument("--width", type=int, default=960)
    parser.add_argument("--crf", type=int, default=22)
    parser.add_argument("--max-mb", type=float, default=14.0)
    return parser.parse_args()


def shrink(src: Path, dst: Path, width: int, crf: int) -> Path | None:
    """Transcode one clip small enough to embed. Returns None if ffmpeg fails."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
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
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0 or not dst.is_file():
        logger.warning("ffmpeg failed for %s: %s", src, result.stderr.strip()[:200])
        return None
    return dst


def embed(path: Path | None, budget: dict[str, float], absent: str = "not rendered") -> str:
    """Inline a clip as a data URI, or say plainly why it is not there.

    ``absent`` distinguishes "this arm does not cover this family" from "this render
    failed". They look identical on the page otherwise, and reading a deliberate scope
    limit as a failure is exactly the kind of misread a review page should not invite.
    """
    if path is None or not path.is_file():
        return f'<div class="missing">{html.escape(absent)}</div>'
    size_mb = path.stat().st_size / 1e6
    if budget["used"] + size_mb > budget["cap"]:
        return f'<div class="missing">omitted, page budget ({size_mb:.1f} MB)</div>'
    budget["used"] += size_mb
    data = base64.b64encode(path.read_bytes()).decode()
    return (
        f'<video controls muted loop playsinline preload="metadata" '
        f'src="data:video/mp4;base64,{data}"></video>'
    )


def find_clips(root: Path) -> dict[str, Path]:
    """Map ``family/sample/variant`` to its clip under a render root."""
    return {
        f"{c.parts[-5]}/{c.parts[-4]}/{c.parts[-2]}": c
        for c in sorted(root.glob("*/*/variants/*/ground_truth.mp4"))
    }


def load_2afc(path: Path | None) -> dict[str, Any]:
    """Read a 2AFC report into ``{clip_key: metrics}`` plus its overall row."""
    if path is None or not path.is_file():
        return {}
    report = json.loads(path.read_text())
    per_clip = {row["label"]: row for row in report.get("per_clip", [])}
    return {
        "overall": report.get("overall", {}),
        "per_clip": per_clip,
        "notes": report.get("notes", []),
        "mode": report.get("mode", ""),
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()

    arms: list[tuple[str, Path]] = []
    for spec in args.arm:
        label, _, path = spec.partition("=")
        if not path:
            raise SystemExit(f"--arm needs LABEL=PATH, got {spec!r}")
        arms.append((label, Path(path)))

    clips_by_arm = {label: find_clips(root) for label, root in arms}
    every_key = sorted({k for m in clips_by_arm.values() for k in m})
    if not every_key:
        raise SystemExit("no clips found under any arm root")

    # Declared scope only. Inferring it from what an arm happens to contain reads a
    # half-finished render as a deliberate limit.
    scope_by_arm: dict[str, set[str]] = {}
    for spec in args.arm_scope:
        label, _, families = spec.partition("=")
        scope_by_arm[label] = {f.strip() for f in families.split(",") if f.strip()}

    twoafc = load_2afc(args.twoafc)
    budget = {"used": 0.0, "cap": args.max_mb}
    tmp = Path(tempfile.mkdtemp(prefix="realism-gallery-"))
    rows: list[str] = []

    try:
        for key in every_key:
            family = key.split("/")[0]
            title = FAMILY_TITLES.get(family, family)
            variant = key.split("/")[-1]
            cells = []
            for label, _ in arms:
                src = clips_by_arm[label].get(key)
                small = None
                if src is not None:
                    small = shrink(
                        src,
                        tmp / label / f"{key.replace('/', '_')}.mp4",
                        args.width,
                        args.crf,
                    )
                scope = scope_by_arm.get(label)
                absent = (
                    "not in this arm's scope"
                    if scope is not None and family not in scope
                    else "still rendering"
                )
                cells.append(
                    f"<figure><figcaption>{html.escape(label)}</figcaption>"
                    f"{embed(small, budget, absent)}</figure>"
                )
            metric = twoafc.get("per_clip", {}).get(key)
            metric_html = ""
            if metric and metric.get("rate") is not None:
                # A clip whose two presentation orders disagree almost completely carries
                # no content signal: the judge picked a POSITION, and balancing those two
                # numbers lands on 0.500, which reads as "no difference" when it is really
                # "no measurement". Say which one it is.
                bias = metric.get("position_bias")
                dominated = bias is not None and abs(bias) >= 0.5
                warn = (
                    ' <b class="warn">position-dominated &mdash; no content signal</b>'
                    if dominated
                    else ""
                )
                metric_html = (
                    f'<p class="metric">2AFC {metric["rate"]:.3f} '
                    f"(orders {metric['rate_ab']}/{metric['rate_ba']}, "
                    f"coverage {metric['coverage']:.2f}){warn}</p>"
                )
            rows.append(
                f'<section class="clip">'
                f'<div class="head"><h3>{html.escape(title)} '
                f'<span class="variant">{html.escape(variant)}</span></h3></div>'
                f'<div class="grid">{"".join(cells)}</div>'
                f"{metric_html}</section>"
            )
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    legend = "".join(
        f"<li><b>{html.escape(label)}</b> &mdash; "
        f"{html.escape(ARM_BLURB.get(label, 'render arm'))}</li>"
        for label, _ in arms
    )
    default_sub = (
        "Every arm renders the same scene from the same latent state at the same camera. "
        "Only the render flags differ, so anything you can see between two clips is the "
        f"flag. Compressed to {args.width}px / CRF {args.crf} to fit an embedded page."
    )
    subtitle_html = html.escape(args.subtitle or default_sub)
    overall = twoafc.get("overall", {})
    headline = ""
    if overall.get("rate") is not None:
        headline = (
            f'<p class="headline">2AFC overall <b>{overall["rate"]:.3f}</b> '
            f"over {overall['n']} judgements, coverage {overall['coverage']:.2f}, "
            f"position bias {overall.get('position_bias')}. "
            + html.escape(" ".join(twoafc.get("notes", [])))
            + "</p>"
        )

    page = f"""<title>{html.escape(args.title)}</title>
<style>
:root {{ --bg:#f2f4f3; --panel:#fff; --ink:#141a18; --ink2:#5b6663; --rule:#d7dedb;
  --accent:#2f6d52; --accent-bg:rgba(47,109,82,.10); --bad:#8f3428; }}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{
  --bg:#0e1413; --panel:#161d1b; --ink:#e7edea; --ink2:#9daaa6; --rule:#28322f;
  --accent:#79c7a0; --accent-bg:rgba(121,199,160,.14); --bad:#e2897c; }} }}
:root[data-theme="dark"] {{ --bg:#0e1413; --panel:#161d1b; --ink:#e7edea; --ink2:#9daaa6;
  --rule:#28322f; --accent:#79c7a0; --accent-bg:rgba(121,199,160,.14); --bad:#e2897c; }}
* {{ box-sizing:border-box; }}
body {{ background:var(--bg); color:var(--ink); margin:0; padding:2rem 1.25rem 5rem;
  font:16px/1.6 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif; }}
.wrap {{ max-width:78rem; margin:0 auto; }}
h1 {{ font-size:1.9rem; margin:0 0 .3rem; letter-spacing:-.02em; }}
.sub {{ color:var(--ink2); margin:0 0 1.2rem; max-width:62ch; }}
ul.legend {{ color:var(--ink2); font-size:.9rem; margin:0 0 1.4rem; padding-left:1.1rem; }}
ul.legend b {{ color:var(--ink); }}
.headline {{ background:var(--accent-bg); border-left:3px solid var(--accent);
  padding:.7rem .9rem; border-radius:0 5px 5px 0; font-size:.9rem; margin:0 0 1.6rem; }}
.clip {{ background:var(--panel); border:1px solid var(--rule); border-radius:8px;
  padding:1.1rem 1.25rem; margin-bottom:1.1rem; }}
.head {{ display:flex; gap:.6rem; align-items:baseline; justify-content:space-between; }}
h3 {{ margin:0 0 .8rem; font-size:1.05rem; }}
.variant {{ color:var(--ink2); font-weight:400; font-size:.9rem; }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(17rem,1fr)); gap:.8rem; }}
figure {{ margin:0; }}
figcaption {{ font-size:.72rem; letter-spacing:.06em; text-transform:uppercase;
  color:var(--ink2); margin-bottom:.35rem; }}
video {{ width:100%; border-radius:5px; background:#000; display:block; }}
.missing {{ padding:2.4rem .8rem; text-align:center; color:var(--ink2); font-size:.85rem;
  border:1px dashed var(--rule); border-radius:5px; }}
.metric {{ color:var(--ink2); font-size:.78rem; font-family:ui-monospace,monospace;
  margin:.7rem 0 0; }}
.warn {{ color:var(--bad); font-weight:600; }}
</style>
<div class="wrap">
<h1>{html.escape(args.title)}</h1>
<p class="sub">{subtitle_html}</p>
<!--
camera. Only the render flags differ, so anything you can see between two clips is the
flag. Compressed to {args.width}px / CRF {args.crf} to fit an embedded page &mdash; surface
-->
<ul class="legend">{legend}</ul>
{headline}
{"".join(rows)}
</div>
"""
    args.output.write_text(page)
    logger.info(
        "wrote %s: %d clips x %d arms, %.2f MB", args.output, len(rows), len(arms), budget["used"]
    )


if __name__ == "__main__":
    main()
