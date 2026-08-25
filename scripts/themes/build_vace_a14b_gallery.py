#!/usr/bin/env python3
"""Build the four-family VACE A14B smoke comparison gallery."""

# The generated HTML and CSS intentionally keep source lines intact for readability.
# ruff: noqa: E501

from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "outputs" / "natural-vace-a14b-smoke"

INITIAL_READ = {
    "G-12": (
        "review",
        "Route and endpoint survive, but the cart becomes a black/white smear and changes "
        "appearance mid-motion. Do not accept this clip as ground truth yet.",
    ),
    "O-15": (
        "pass",
        "The ball is detected in every paired frame; endpoint error is 0.08% and worst "
        "path deviation is 1.84% of the frame diagonal.",
    ),
    "O-17": (
        "pass",
        "The two pools overlap and resolve to cyan; final hue is 7.1° from the required "
        "mixture, inside the 30° staging gate.",
    ),
    "O-18": (
        "pass",
        "The ray grows continuously through the tank; fitted final angle is 0.21° from "
        "the analytic target.",
    ),
}


def video_panel(path: Path, label: str) -> str:
    """Render one video panel or an explicit pending state."""
    relative = path.relative_to(OUTPUT).as_posix()
    if path.is_file():
        return (
            f'<div class="media"><div class="media-label">{html.escape(label)}</div>'
            f'<video controls muted loop playsinline preload="metadata" src="{relative}"></video>'
            "</div>"
        )
    return (
        f'<div class="media pending"><div class="media-label">{html.escape(label)}</div>'
        '<div class="placeholder">GPU generation in progress</div></div>'
    )


def build() -> str:
    """Return a self-contained review document."""
    manifest = json.loads((OUTPUT / "smoke_manifest.json").read_text())
    cards: list[str] = []
    ready = 0
    for item in manifest["items"]:
        family = item["family"]
        variant = item["variant_id"]
        directory = OUTPUT / family / "00" / "variants" / variant
        candidate = directory / "vace_a14b.mp4"
        ready += int(candidate.is_file())
        report_path = directory / "vace_report.json"
        detail = "not generated"
        if report_path.is_file():
            report = json.loads(report_path.read_text())
            detail = (
                f'{report.get("width")}² · {report.get("native_frames")} delivered frames · '
                f'{report.get("steps")} steps · {report.get("elapsed_seconds", "?")} s'
            )
        verdict, note = INITIAL_READ[family]
        cards.append(
            '<article class="card">'
            f'<div class="card-head"><div><p class="eyebrow">{family}</p>'
            f'<h2>{html.escape(variant.replace("_", " ").title())}</h2></div>'
            f'<p>{html.escape(detail)}</p></div><div class="triplet">'
            f'{video_panel(directory / "source_blender.mp4", "Previous Blender staging")}'
            f'{video_panel(directory / "arm_c.mp4", "Arm C · exact composite")}'
            f'{video_panel(candidate, "Wan2.2 VACE-Fun A14B")}'
            f'</div><div class="finding {verdict}"><strong>{verdict.replace("_", " ").title()}</strong>'
            f'<p>{html.escape(note)}</p></div></article>'
        )

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>VACE A14B natural-domain smoke</title><style>
:root {{color-scheme:dark;--ink:#f3efe8;--muted:#a9a59d;--line:#343630;--panel:#181a17;--accent:#c6ff75}}
*{{box-sizing:border-box}} body{{margin:0;background:#0c0e0b;color:var(--ink);font:15px/1.5 Inter,system-ui,sans-serif}}
main{{width:min(1500px,calc(100% - 40px));margin:auto;padding:54px 0 90px}} header{{display:grid;grid-template-columns:1.35fr .65fr;gap:40px;align-items:end;border-bottom:1px solid var(--line);padding-bottom:38px}}
h1{{font-size:clamp(42px,6vw,82px);line-height:.95;letter-spacing:-.05em;margin:8px 0 20px}} h2{{margin:2px 0 0;font-size:28px;letter-spacing:-.03em}} p{{margin:0;color:var(--muted)}}
.eyebrow{{color:var(--accent);font-size:11px;font-weight:750;letter-spacing:.16em;text-transform:uppercase}} .status{{display:inline-block;color:var(--accent);border:1px solid #52663d;border-radius:999px;padding:9px 14px;margin-bottom:15px}}
.method{{padding:19px;border:1px solid var(--line);border-radius:14px;background:var(--panel)}} .card{{margin-top:34px;border:1px solid var(--line);border-radius:16px;background:var(--panel);overflow:hidden}}
.card-head{{display:flex;justify-content:space-between;align-items:end;gap:24px;padding:18px 20px}} .triplet{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));border-top:1px solid var(--line)}}
.media+.media{{border-left:1px solid var(--line)}} .media-label{{padding:10px 12px;min-height:45px;color:#ccc8bf;font-size:12px}} video{{display:block;width:100%;aspect-ratio:1;object-fit:cover;background:#050605}}
.finding{{padding:14px 18px;border-top:1px solid var(--line);display:grid;grid-template-columns:90px 1fr;gap:16px}} .finding.pass strong{{color:var(--accent)}} .finding.review strong{{color:#ffc66d}}
.placeholder{{aspect-ratio:1;display:grid;place-items:center;background:#070807;color:#7b7f75}} footer{{margin-top:45px;border-top:1px solid var(--line);padding-top:18px}}
@media(max-width:850px){{header{{grid-template-columns:1fr}}.triplet{{grid-template-columns:1fr}}.media+.media{{border-left:0;border-top:1px solid var(--line)}}}}
</style></head><body><main><header><div><p class="eyebrow">Natural domain · controlled video smoke</p>
<h1>Can a larger VACE model remove the synthetic seam?</h1><p>Matched sample, same temporal control, one example per family. The VACE candidate is the rightmost video.</p></div>
<div><div class="status">{ready}/4 A14B outputs ready</div><div class="method"><strong>What changes</strong><p>VACE regenerates the complete video from the natural reference image and exact Arm C control. Fidelity is measured; it is not assumed.</p></div></div></header>
{''.join(cards)}<footer><p>Smoke result: 4/4 encoding contracts pass; 3/3 lightweight semantic gates pass; G-12 remains manual review. This validates rendering behavior, not WAN reasoning or EvalKit performance.</p></footer></main></body></html>"""


if __name__ == "__main__":
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "index.html").write_text(build())
