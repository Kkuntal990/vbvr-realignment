#!/usr/bin/env python3
# ruff: noqa: E501
"""Build the four-family Arm C natural-realism review page."""

from __future__ import annotations

import html
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "outputs" / "natural-realism-gallery"

FAMILIES = {
    "G-12": {
        "title": "G-12 · ordered collection",
        "contract": "The 10×10 grid, start/goal pads, agent route, and reward disappearances stay analytic.",
        "variants": (
            ("allotment_plots", "Community allotment"),
            ("market_stalls", "Outdoor market pitches"),
            ("solar_farm", "Solar-array maintenance grid"),
        ),
    },
    "O-15": {
        "title": "O-15 · reflected motion",
        "contract": "The moving object and every reflection segment come from the original trajectory function.",
        "variants": (
            ("billiards_table", "Billiards table"),
            ("air_hockey_table", "Commercial air-hockey table"),
            ("robot_vacuum", "Robot vacuum on a rug"),
        ),
    },
    "O-17": {
        "title": "O-17 · colour mixing",
        "contract": "Only a neutral photographed surface is edited; both source colours and their mixed answer remain analytic.",
        "variants": (
            ("watercolour_paper", "Watercolour paper"),
            ("stained_glass", "Stained-glass light table"),
            ("petri_dish", "Laboratory Petri dish"),
        ),
    },
    "O-18": {
        "title": "O-18 · refraction",
        "contract": "The incident ray, normal markers, entry point, and growing refracted ray are one exact optical overlay.",
        "variants": (
            ("aquarium_tank", "Aquarium optics bench"),
            ("car_windscreen", "Windscreen test bench"),
            ("pool_surface", "Tiled pool at night"),
        ),
    },
}


def media(path: Path, label: str, *, video: bool) -> str:
    """Return one review media panel, with a plate fallback for queued composites."""
    relative = path.relative_to(OUTPUT).as_posix()
    if video and path.is_file():
        return (
            f'<div class="media"><div class="media-label">{html.escape(label)}</div>'
            f'<video controls muted loop playsinline preload="metadata" src="{relative}"></video></div>'
        )
    if video:
        plate = path.with_name("edited_plate.png")
        plate_relative = plate.relative_to(OUTPUT).as_posix()
        return (
            f'<div class="media queued"><div class="media-label">{html.escape(label)}</div>'
            f'<img src="{plate_relative}" alt="Photographic static plate">'
            '<span>Exact-motion render queued on the available GPU pool</span></div>'
        )
    return (
        f'<div class="media"><div class="media-label">{html.escape(label)}</div>'
        f'<video controls muted loop playsinline preload="metadata" src="{relative}"></video></div>'
    )


def build() -> str:
    """Build the complete self-contained gallery HTML."""
    sections: list[str] = []
    ready = 0
    for family, spec in FAMILIES.items():
        cards: list[str] = []
        for variant, label in spec["variants"]:
            directory = OUTPUT / family / "00" / "variants" / variant
            result = directory / "arm_c.mp4"
            ready += int(result.is_file())
            cards.append(
                '<article class="card">'
                f'<div class="card-head"><h3>{html.escape(label)}</h3><code>{variant}</code></div>'
                '<div class="pair">'
                f'{media(directory / "ground_truth.mp4", "Current Blender staging", video=False)}'
                f'{media(result, "Arm C · photographic plate + exact foreground", video=True)}'
                '</div></article>'
            )
        sections.append(
            '<section>'
            f'<div class="section-head"><div><p class="eyebrow">{family}</p>'
            f'<h2>{html.escape(str(spec["title"]))}</h2></div>'
            f'<p>{html.escape(str(spec["contract"]))}</p></div>'
            f'<div class="cards">{"".join(cards)}</div></section>'
        )

    status = f"{ready}/12 exact-motion composites ready"
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Natural realism · Arm C gallery</title>
  <style>
    :root {{ color-scheme: dark; --ink:#f4f0e8; --muted:#a9a59d; --line:#34342f; --panel:#181916; --accent:#b7f36b; }}
    * {{ box-sizing:border-box }}
    body {{ margin:0; background:#0d0e0c; color:var(--ink); font:15px/1.5 Inter,ui-sans-serif,system-ui,sans-serif; }}
    main {{ width:min(1500px,calc(100% - 40px)); margin:auto; padding:56px 0 100px; }}
    header {{ display:grid; grid-template-columns:minmax(0,1.5fr) minmax(280px,.7fr); gap:40px; align-items:end; padding-bottom:42px; border-bottom:1px solid var(--line); }}
    h1 {{ font-size:clamp(42px,7vw,94px); line-height:.92; letter-spacing:-.055em; margin:8px 0 24px; max-width:1100px; }}
    h2 {{ font-size:clamp(28px,4vw,48px); letter-spacing:-.035em; margin:0; }}
    h3 {{ font-size:21px; margin:0; letter-spacing:-.015em; }}
    p {{ color:var(--muted); margin:0; }}
    .eyebrow {{ color:var(--accent); text-transform:uppercase; letter-spacing:.16em; font-size:12px; font-weight:700; }}
    .status {{ border:1px solid #445235; border-radius:999px; padding:10px 14px; color:var(--accent); display:inline-block; margin-bottom:18px; }}
    .method {{ padding:22px; background:var(--panel); border:1px solid var(--line); border-radius:14px; }}
    .method strong {{ color:var(--ink); display:block; margin-bottom:7px; }}
    section {{ padding-top:58px; }}
    .section-head {{ display:grid; grid-template-columns:1fr minmax(280px,520px); gap:40px; align-items:end; margin-bottom:24px; }}
    .cards {{ display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:18px; }}
    .card {{ background:var(--panel); border:1px solid var(--line); border-radius:16px; overflow:hidden; }}
    .card-head {{ display:flex; justify-content:space-between; align-items:center; gap:12px; padding:16px 18px; }}
    code {{ color:#858b7c; font-size:12px; }}
    .pair {{ display:grid; grid-template-columns:1fr 1fr; border-top:1px solid var(--line); }}
    .media {{ position:relative; background:#050605; min-width:0; }}
    .media + .media {{ border-left:1px solid var(--line); }}
    .media-label {{ padding:9px 11px; color:#cac7bf; font-size:11px; min-height:50px; display:flex; align-items:center; }}
    video,img {{ width:100%; display:block; aspect-ratio:1; object-fit:cover; background:#050605; }}
    .queued span {{ position:absolute; left:10px; right:10px; bottom:10px; padding:8px 10px; border-radius:8px; background:rgba(8,9,7,.82); color:var(--accent); font-size:11px; text-align:center; }}
    footer {{ margin-top:70px; padding-top:22px; border-top:1px solid var(--line); display:flex; justify-content:space-between; gap:20px; }}
    @media(max-width:1050px) {{ .cards {{grid-template-columns:1fr}} .pair {{grid-template-columns:1fr 1fr}} }}
    @media(max-width:700px) {{ main {{width:min(100% - 24px,1500px);padding-top:30px}} header,.section-head {{grid-template-columns:1fr}} .pair {{grid-template-columns:1fr}} .media + .media {{border-left:0;border-top:1px solid var(--line)}} }}
  </style>
</head>
<body><main>
  <header>
    <div><p class="eyebrow">Domain transfer · review 01</p><h1>More natural, without inventing the answer.</h1>
      <p>Four additional families, three real-world stagings each. Each pair uses the same sample and temporal ground truth.</p></div>
    <div><div class="status">{status}</div><div class="method"><strong>Arm C construction</strong>
      <p>An image editor changes only a motion-free static plate. Blender then supplies every task-bearing object as an identity-checked RGBA sequence. No neural video model touches the trajectory.</p></div></div>
  </header>
  {''.join(sections)}
  <footer><p>Review target: realism, semantic fit, and task legibility.</p><p>Not benchmark-admitted until family gates pass.</p></footer>
</main></body></html>"""


if __name__ == "__main__":
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "index.html").write_text(build())
