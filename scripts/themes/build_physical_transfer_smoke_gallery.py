#!/usr/bin/env python3
"""Build the side-by-side review page for the no-halo physical smoke test."""

from __future__ import annotations

import argparse
import html
import json
import os
from pathlib import Path

ROWS = (
    (
        "O-15",
        "Billiards — exact six-bounce trajectory",
        "natural-vace-50/batch/O-15/00/variants/billiards_table/vace_a14b.mp4",
        "masked-vace-smoke/output/O-15_billiards_table/seed_20260827/final.mp4",
    ),
    (
        "O-24",
        "Domino chain — stop after domino 2",
        "natural-vace-50/batch/O-24/00/variants/wood_dominoes/vace_a14b.mp4",
        "masked-vace-smoke/output/O-24_wood_dominoes/seed_20260827/final.mp4",
    ),
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outputs-root", type=Path, default=Path("outputs"))
    parser.add_argument(
        "--output", type=Path, default=Path("outputs/physical-transfer-smoke/index.html")
    )
    return parser.parse_args()


def rel(path: Path, page: Path) -> str:
    return os.path.relpath(path.resolve(), page.parent.resolve()).replace(os.sep, "/")


def video(path: Path, page: Path, label: str, badge: str = "") -> str:
    missing = "" if path.is_file() else " missing"
    badge_html = f'<b class="badge">{html.escape(badge)}</b>' if badge else ""
    return (
        f'<div class="media{missing}"><div class="label"><span>{html.escape(label)}</span>{badge_html}</div>'
        f'<video controls muted loop playsinline preload="metadata" src="{html.escape(rel(path, page))}"></video></div>'
    )


def main() -> None:
    args = parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    sections = []
    for family, title, vace, masked in ROWS:
        manifest_path = (
            args.outputs_root
            / "physical-transfer-smoke"
            / "output"
            / family
            / "render_manifest.json"
        )
        manifest = json.loads(manifest_path.read_text()) if manifest_path.is_file() else {}
        answer = manifest.get("answer", "render pending")
        new = args.outputs_root / "physical-transfer-smoke" / "output" / family / "final.mp4"
        original = (
            args.outputs_root / "natural-alt" / "input" / family / "abstract" / "ground_truth.mp4"
        )
        sections.append(
            f"""
            <section>
              <header><div><p class="eyebrow">{family}</p><h2>{html.escape(title)}</h2></div><p>{html.escape(answer)}</p></header>
              <div class="grid">
                {video(original, args.output, "Original VBVR ground truth")}
                {video(args.outputs_root / vace, args.output, "Earlier full-frame VACE")}
                {video(args.outputs_root / masked, args.output, "Masked-VACE safety composite", "HUMAN REJECT")}
                {video(new, args.output, "No-halo deterministic physical final", "REVIEW THIS")}
              </div>
            </section>
            """
        )
    document = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Natural transfer — physical motion smoke</title>
<style>
:root{{--ink:#17211d;--muted:#68736d;--paper:#f3f0e8;--card:#fff;--line:#d7d0c1;--accent:#176b50;--bad:#a33a31}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--paper);color:var(--ink);font:15px/1.45 system-ui,-apple-system,sans-serif}}
main{{max-width:1520px;margin:auto;padding:36px 28px 70px}} h1{{font:700 clamp(30px,4vw,54px)/1.05 Georgia,serif;margin:5px 0 12px}}
.intro{{max-width:900px;color:var(--muted);font-size:17px;margin-bottom:30px}} section{{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:20px;margin:22px 0;box-shadow:0 8px 28px #382d1d12}}
section header{{display:flex;justify-content:space-between;gap:24px;align-items:end;margin-bottom:16px}} section header p{{color:var(--muted);margin:0}}
h2{{margin:0;font:700 25px/1.15 Georgia,serif}} .eyebrow{{color:var(--accent)!important;font-size:12px;font-weight:800;letter-spacing:.14em;text-transform:uppercase}}
.grid{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}} .media{{background:#111;border-radius:12px;overflow:hidden;border:1px solid #222}}
.media.missing{{opacity:.45}} .label{{min-height:48px;background:#262c29;color:#f8f8f4;padding:9px 11px;display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:13px;font-weight:650}}
.badge{{font-size:10px;white-space:nowrap;color:#fff;background:var(--accent);padding:4px 7px;border-radius:999px}} .media:nth-child(3) .badge{{background:var(--bad)}}
video{{display:block;width:100%;height:280px;object-fit:contain;background:#090909}} .method{{display:flex;gap:12px;flex-wrap:wrap;margin:18px 0 0;padding:0;list-style:none}}
.method li{{background:#e9e3d7;border-radius:999px;padding:7px 11px;font-size:13px}} button{{border:0;border-radius:9px;background:var(--accent);color:white;font-weight:700;padding:9px 13px;cursor:pointer}}
@media(max-width:1100px){{.grid{{grid-template-columns:repeat(2,1fr)}}}} @media(max-width:650px){{.grid{{grid-template-columns:1fr}} section header{{display:block}} video{{height:auto}}}}
</style></head><body><main>
<p class="eyebrow">Natural-domain transfer · corrective smoke</p><h1>No generated pixels around task objects</h1>
<p class="intro">The previous masked-VACE arm is retained only as a rejected reference. The new arm uses the photographic scene as a static plate, deterministic 3D objects, exact stored task state, and physical contact shadows. Use the button to start all four clips in a family together.</p>
<ul class="method"><li>O-15: exact polyline + rolling without slipping</li><li>O-24: bottom-edge hinges + gravity-shaped contact motion</li><li>Static scene and dominoes 3–8 remain photographic</li><li>No VACE halo or feather mask</li></ul>
{"".join(sections)}
</main><script>
for(const section of document.querySelectorAll('section')){{const b=document.createElement('button');b.textContent='Play all four';section.querySelector('header').appendChild(b);b.onclick=()=>{{for(const v of section.querySelectorAll('video')){{v.currentTime=0;v.play()}}}}}}
</script></body></html>"""
    args.output.write_text(document)
    print(args.output)


if __name__ == "__main__":
    main()
