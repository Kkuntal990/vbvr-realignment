#!/usr/bin/env python3
"""Build a side-by-side gallery for the corrected LTX IC-LoRA smoke."""

from __future__ import annotations

import argparse
import html
import json
import os
from pathlib import Path


def relative_url(page_root: Path, media_path: Path) -> str:
    """Return an HTML-safe relative media URL."""
    return html.escape(os.path.relpath(media_path, page_root), quote=True)


def video(
    page_root: Path,
    path: Path,
    label: str,
    verdict: str | None = None,
    reason: str | None = None,
) -> str:
    """Render a video tile or an explicit missing placeholder."""
    if not path.is_file():
        return (
            f'<div class="tile missing"><strong>{html.escape(label)}</strong>'
            "<span>pending</span></div>"
        )
    verdict_html = ""
    if verdict:
        verdict_class = "fail" if verdict.upper() == "FAIL" else "pass"
        verdict_html = (
            f'<span class="verdict {verdict_class}">{html.escape(verdict.upper())}</span>'
        )
    reason_html = f'<p class="reason">{html.escape(reason)}</p>' if reason else ""
    return (
        '<div class="tile"><strong>'
        + html.escape(label)
        + "</strong>"
        + verdict_html
        + '<video controls loop muted playsinline preload="metadata" src="'
        + relative_url(page_root, path)
        + '"></video>'
        + reason_html
        + "</div>"
    )


def image(page_root: Path, path: Path, label: str) -> str:
    """Render an image tile."""
    return (
        '<div class="tile"><strong>'
        + html.escape(label)
        + '</strong><img src="'
        + relative_url(page_root, path)
        + '" alt="'
        + html.escape(label, quote=True)
        + '"></div>'
    )


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--result-root", type=Path, required=True)
    parser.add_argument("--failed-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    """Write the corrected-experiment review page."""
    args = parse_args()
    manifest = json.loads((args.input_root / "smoke_manifest.json").read_text())
    page_root = args.output.parent
    cards: list[str] = []
    completed = 0
    for item in manifest["items"]:
        family = str(item["family"])
        variant = str(item["variant_id"])
        input_dir = args.input_root / family / "00" / "variants" / variant
        result_dir = args.result_root / family / "00" / "variants" / variant / "control_1p00"
        failed_dir = args.failed_root / family / "00" / "variants" / variant / "motion_0p40"
        result = result_dir / "ltx2_3_union_canny.mp4"
        report_path = result_dir / "ltx_ic_report.json"
        report = json.loads(report_path.read_text()) if report_path.is_file() else {}
        evaluation = report.get("evaluation", {})
        verdict = str(evaluation.get("verdict", "")) or None
        reason = str(evaluation.get("reason", "")) or None
        completed += int(result.is_file())
        cards.append(
            '<section class="case"><div class="case-title"><div><span>'
            + html.escape(family)
            + "</span><h2>"
            + html.escape(str(item.get("task", variant)))
            + "</h2></div><p>Natural appearance is supplied only by the still image. "
            'The full timeline reaches LTX only as Canny geometry.</p></div><div class="grid">'
            + image(page_root, input_dir / "reference.png", "Natural appearance anchor")
            + video(
                page_root, input_dir / "abstract_ground_truth.mp4", "Abstract VBVR ground truth"
            )
            + video(page_root, input_dir / "canny_control.mp4", "Appearance-free timeline control")
            + video(page_root, failed_dir / "ltx2_5.mp4", "Failed raw-RGB LTX-2.5")
            + video(
                page_root,
                result,
                "LTX-2.3 Union Control candidate",
                verdict=verdict,
                reason=reason,
            )
            + "</div></section>"
        )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>LTX IC-LoRA natural transfer</title><style>
:root{{--bg:#0b0e14;--panel:#151a23;--ink:#f4f6fb;--muted:#aab3c5;--accent:#64d5b5}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 Inter,system-ui,sans-serif}}
main{{max-width:1540px;margin:auto;padding:48px 28px 80px}}
.hero{{margin-bottom:42px}}
.eyebrow,.case-title span{{color:var(--accent);font-weight:700;text-transform:uppercase}}
.eyebrow,.case-title span{{letter-spacing:.12em;font-size:12px}}
h1{{font-size:clamp(36px,6vw,72px);line-height:1;margin:10px 0 16px;max-width:980px}}
.hero p,.case-title p{{color:var(--muted);max-width:760px}}
.case{{background:var(--panel);border:1px solid #252d3b;border-radius:18px;padding:22px}}
.case{{margin:24px 0}}
.case-title{{display:flex;justify-content:space-between;gap:30px;align-items:end}}
h2{{margin:4px 0 12px;font-size:24px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:14px}}
.tile{{background:#0c1017;border-radius:12px;padding:10px;min-height:240px}}
.tile{{display:flex;flex-direction:column;gap:9px}}
.tile strong{{font-size:13px;color:#d7deeb}}
.verdict{{align-self:flex-start;border-radius:999px;padding:4px 9px;font-size:11px;font-weight:800}}
.verdict.fail{{background:#4a1820;color:#ffabb8;border:1px solid #8d3040}}
.verdict.pass{{background:#123d32;color:#96efd5;border:1px solid #28725e}}
.reason{{margin:0;color:var(--muted);font-size:12px}}
video,img{{display:block;width:100%;aspect-ratio:1;object-fit:contain;background:#05070a}}
video,img{{border-radius:8px}}
.missing{{align-items:center;justify-content:center;color:var(--muted)}}
@media(max-width:700px){{.case-title{{display:block}}main{{padding:28px 14px}}}}
</style></head><body><main><section class="hero">
<div class="eyebrow">VBVR natural transfer · corrected LTX control</div>
<h1>Appearance and motion are separate again.</h1>
<p>{completed}/{len(manifest["items"])} corrected outputs ready. The failed arm is retained
as a negative control: it injected abstract RGB into every timestep. The corrected arm
follows the VACE design semantically—natural image for appearance, control-only video for
the timeline.</p></section>{"".join(cards)}</main></body></html>"""
    )
    print(f"wrote {args.output}; {completed}/{len(manifest['items'])} results ready")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
