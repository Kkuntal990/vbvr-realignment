#!/usr/bin/env python3
# ruff: noqa: E501
"""Build the five-family deterministic-plate smoke review page."""

from __future__ import annotations

import argparse
import html
import json
import os
from pathlib import Path
from typing import Any

ROWS = (
    ("G-12", "allotment_plots", "Collect rewards, then reach the goal"),
    ("O-15", "billiards_table", "Follow the exact bounce timeline"),
    ("O-17", "watercolour_paper", "Preserve the exact subtractive-mixture colour"),
    ("O-18", "aquarium_tank", "Preserve the exact incident and refracted angles"),
    ("O-39", "corn_maze", "Preserve maze topology and the exact solution path"),
)

REVIEW_NOTES = {
    "G-12": "Coherent collection path; grid and vehicle remain visibly renderer-made.",
    "O-15": "Strongest result: stable table, cue and ball with a readable bounce sequence.",
    "O-17": "Correct merge and output colour, but the pigment carriers still look synthetic.",
    "O-18": "Ray motion is preserved, but the interface and apparatus are not yet visually convincing.",
    "O-39": "Topology and route are stable; repeated plant geometry still has a CGI appearance.",
}


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("outputs/deterministic-plate-smoke"))
    parser.add_argument("--output", type=Path, default=None)
    return parser.parse_args()


def relative(path: Path, page: Path) -> str:
    """Return a portable path from the review page to an artifact."""
    return os.path.relpath(path.resolve(), page.parent.resolve()).replace(os.sep, "/")


def media(path: Path, page: Path, label: str, image: bool = False) -> str:
    """Render one image or video card, visibly marking missing artifacts."""
    missing = not path.is_file()
    css = "media missing" if missing else "media"
    source = html.escape(relative(path, page)) if not missing else ""
    element = (
        f'<img src="{source}" alt="{html.escape(label)}">'
        if image
        else f'<video controls muted loop playsinline preload="metadata" src="{source}"></video>'
    )
    return f'<article class="{css}"><h3>{html.escape(label)}</h3>{element}</article>'


def read_json(path: Path) -> dict[str, Any]:
    """Read a JSON artifact when present."""
    return json.loads(path.read_text()) if path.is_file() else {}


def main() -> None:
    """Write the self-contained review index."""
    args = parse_args()
    page = args.output or args.root / "index.html"
    page.parent.mkdir(parents=True, exist_ok=True)
    gate = read_json(args.root / "gate_report.json")
    verdicts = {item["family"]: item for item in gate.get("families", []) if "family" in item}
    sections: list[str] = []
    for family, variant, task in ROWS:
        item = args.root / family / "00" / "variants" / variant
        report = verdicts.get(family, {})
        verdict = str(report.get("verdict", "PENDING"))
        detail = str(report.get("detail", "Automated gate has not run yet."))
        review_note = REVIEW_NOTES.get(family, "Human visual review is still required.")
        sections.append(
            f"""
            <section>
              <header><div><p class="eyebrow">{family} · {variant}</p>
              <h2>{html.escape(task)}</h2></div>
              <span class="badge {html.escape(verdict.lower())}">{html.escape(verdict)}</span></header>
              <p class="detail">{html.escape(detail)} <strong>Smoke review:</strong> {html.escape(review_note)}</p>
              <div class="grid">
                {media(item / "original_vbvr.mp4", page, "Original abstract VBVR")}
                {media(item / "layer" / "clean_plate.png", page, "Renderer-safe empty plate", True)}
                {media(item / "natural_plate.png", page, "Edited appearance-only plate", True)}
                {media(item / "final.mp4", page, "Deterministic natural result")}
              </div>
            </section>
            """
        )

    page.write_text(
        f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>VBVR deterministic natural-scene smoke</title>
<style>
:root{{--ink:#171b19;--muted:#66706b;--paper:#eeeae1;--card:#fff;--line:#d8d0c1;--accent:#0c7257;--bad:#a33c32}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--paper);color:var(--ink);font:15px/1.45 system-ui,-apple-system,sans-serif}}
main{{max-width:1540px;margin:auto;padding:36px 28px 70px}}h1{{font:700 clamp(32px,4vw,56px)/1.04 Georgia,serif;margin:5px 0 12px}}
.intro{{max-width:1000px;color:var(--muted);font-size:17px;margin:0 0 30px}}section{{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:20px;margin:22px 0;box-shadow:0 8px 28px #30251610}}
header{{display:flex;align-items:end;justify-content:space-between;gap:20px}}h2{{font:700 25px/1.15 Georgia,serif;margin:0}}.eyebrow{{color:var(--accent);font-weight:800;font-size:12px;letter-spacing:.13em;text-transform:uppercase;margin:0 0 5px}}
.detail{{color:var(--muted);margin:9px 0 16px}}.badge{{border-radius:999px;padding:7px 11px;background:#726d64;color:#fff;font-size:11px;font-weight:800}}.badge.pass{{background:var(--accent)}}.badge.reject,.badge.fail{{background:var(--bad)}}
.grid{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}}.media{{background:#141614;border-radius:12px;overflow:hidden;border:1px solid #242724}}.media h3{{min-height:45px;margin:0;padding:10px 12px;color:#f5f5f0;font-size:13px}}video,img{{display:block;width:100%;height:270px;object-fit:contain;background:#080908}}.missing{{opacity:.35}}
.method{{display:flex;flex-wrap:wrap;gap:9px;margin:18px 0 0;padding:0;list-style:none}}.method li{{background:#e2dbcd;padding:7px 11px;border-radius:999px;font-size:13px}}
@media(max-width:1100px){{.grid{{grid-template-columns:repeat(2,1fr)}}}}@media(max-width:650px){{.grid{{grid-template-columns:1fr}}video,img{{height:auto}}}}
</style></head><body><main>
<p class="eyebrow">VBVR-Natural · five-family construction smoke</p>
<h1>The state renderer owns the answer</h1>
<p class="intro">The image editor sees only an empty, non-task plate. Every rail, grid, colour carrier, optical interface, maze wall, identity and temporal state is rendered analytically from the matched VBVR item. There is no RGBX, VACE, or video diffusion stage.</p>
<ul class="method"><li>Natural imagery: scenery only</li><li>Task geometry: deterministic</li><li>Motion: exact source timeline</li><li>Human review remains mandatory</li></ul>
{"".join(sections)}
</main></body></html>"""
    )
    print(page)


if __name__ == "__main__":
    main()
