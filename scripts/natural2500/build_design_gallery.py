#!/usr/bin/env python3
"""Build an offline review page for the natural-2500 designs.

One section per family: the abstract contact sheet beside the five variant briefs, so the owner can
see what the source task looks like and what each re-staging proposes, before anything renders.
Once renders exist, `--renders <root>` fills each card with its video.

Example:
    python scripts/natural2500/build_design_gallery.py \
        --root outputs/blender-natural-2500-20260917 --out outputs/blender-natural-2500-20260917/review
"""

from __future__ import annotations

import argparse
import html
import json
import logging
import shutil
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

STYLE = """
*{box-sizing:border-box}body{margin:0;background:#0d1519;color:#eff0e8;font:15px/1.55 system-ui,sans-serif}
main{max-width:1500px;margin:auto;padding:40px 30px}
header{padding:14px 0 26px;border-bottom:1px solid #30403f}
.eyebrow{color:#a6c5b8;font-size:12px;letter-spacing:.15em;text-transform:uppercase}
h1{font:500 clamp(34px,4vw,60px)/1.05 Georgia,serif;letter-spacing:-.03em;margin:16px 0}
header p{max-width:900px;color:#b2c1bd;font-size:17px}
nav{display:flex;gap:8px;flex-wrap:wrap;margin-top:22px;max-height:170px;overflow:auto}
a{color:#c1dece;text-decoration:none}a:hover{text-decoration:underline}
nav a{border:1px solid #405951;border-radius:5px;padding:5px 9px;font-size:12px}
section{padding-top:38px;scroll-margin-top:16px;border-top:1px solid #1e2a28;margin-top:30px}
h2{font:500 30px/1.15 Georgia,serif;margin:6px 0}
.fam{display:grid;grid-template-columns:320px minmax(0,1fr);gap:26px;align-items:start}
.fam img{width:100%;border:1px solid #2c3b37;border-radius:7px;display:block}
.task{color:#a6bab2;font-size:14px;margin:10px 0 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(330px,1fr));gap:18px}
article{border:1px solid #2c3b37;background:#16211f;border-radius:9px;padding:17px 18px}
h3{font-size:16px;margin:0 0 4px}h3 span{color:#94baa6;margin-right:9px}
.one{color:#c8d6cf;font-size:13.5px;margin:0 0 10px}
.meta{color:#8fa79d;font-size:12px;margin:0 0 10px}
ul{margin:6px 0 10px;padding-left:18px;color:#acbeb5;font-size:13px}
li{margin:2px 0}
.lbl{color:#7f9a8f;font-size:11px;letter-spacing:.09em;text-transform:uppercase;margin-top:10px}
video{width:100%;border-radius:6px;background:#0a100e;margin-bottom:10px}
footer{margin-top:44px;padding-top:22px;border-top:1px solid #30403f;color:#9eafa7;font-size:13px}
@media(max-width:860px){.fam{grid-template-columns:1fr}main{padding:22px 14px}}
"""


def variant_card(v: dict[str, Any], video: Path | None) -> str:
    """One variant as a review card."""
    world = v.get("world", {})
    hero = next(
        (o for o in v.get("objects", []) if o.get("answer_role") in {"mover", "answer"}),
        None,
    )
    e = html.escape
    parts = ["<article>"]
    if video is not None:
        parts.append(f'<video controls playsinline preload="none" src="{e(str(video))}"></video>')
    parts.append(f"<h3><span>{v['index']}</span>{e(v.get('title', ''))}</h3>")
    parts.append(f"<p class='one'>{e(v.get('one_line', ''))}</p>")
    parts.append(
        f"<p class='meta'>{e(world.get('environment_key', ''))} · {e(world.get('category', ''))}"
        f" · ground {e(str((v.get('ground') or {}).get('lightness_class')))}"
        f" · {e(str((v.get('lighting') or {}).get('key', '')))}</p>"
    )
    if hero:
        parts.append(f"<div class='lbl'>Hero object — {e(hero.get('real_object', ''))}</div><ul>")
        for c in hero.get("construction", [])[:6]:
            parts.append(f"<li>{e(c)}</li>")
        parts.append("</ul>")
    props = v.get("props") or []
    if props:
        parts.append("<div class='lbl'>Props</div><ul>")
        for p in props:
            parts.append(f"<li>{e(p.get('name', ''))} — {e(p.get('where', ''))}</li>")
        parts.append("</ul>")
    refs = v.get("references") or []
    if refs:
        parts.append("<div class='lbl'>References</div><ul>")
        for r in refs:
            parts.append(f"<li><a href='{e(r.get('url', ''))}'>{e(r.get('what', ''))}</a> — {e(r.get('use', ''))}</li>")
        parts.append("</ul>")
    parts.append("</article>")
    return "".join(parts)


def main() -> None:
    """Write the review page."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--packets", type=Path, default=Path("outputs/bench500-blender/packets"))
    ap.add_argument("--renders", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    args.out.mkdir(parents=True, exist_ok=True)
    sheets = args.out / "sheets"
    sheets.mkdir(exist_ok=True)

    designs = sorted((args.root / "designs").glob("*.json"))
    body, nav = [], []
    for path in designs:
        d = json.loads(path.read_text())
        fam = d["family"]
        nav.append(f"<a href='#{html.escape(fam)}'>{html.escape(fam)}</a>")
        sheet = args.packets / fam / "sheet.jpg"
        sheet_rel = ""
        if sheet.exists():
            shutil.copy2(sheet, sheets / f"{fam}.jpg")
            sheet_rel = f"sheets/{fam}.jpg"
        cards = []
        for v in d["variants"]:
            video = None
            if args.renders:
                cand = args.renders / fam / f"{v['index']}.mp4"
                if cand.exists():
                    video = Path("videos") / fam / f"{v['index']}.mp4"
                    (args.out / video).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(cand, args.out / video)
            cards.append(variant_card(v, video))
        body.append(
            f"<section id='{html.escape(fam)}'>"
            f"<div class='eyebrow'>{html.escape(d.get('view', ''))} · {len(d['variants'])} variants</div>"
            f"<h2>{html.escape(fam)} — {html.escape(d.get('family_name', ''))}</h2>"
            f"<div class='fam'><div>"
            + (f"<img src='{sheet_rel}' alt='abstract source frames'>" if sheet_rel else "")
            + f"<p class='task'>{html.escape(d.get('task_invariant', ''))}</p></div>"
            f"<div class='grid'>{''.join(cards)}</div></div></section>"
        )

    page = (
        "<!doctype html><html lang='en'><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>natural-2500 design review</title>"
        f"<style>{STYLE}</style><main><header>"
        f"<div class='eyebrow'>natural-2500 · {len(designs)} families · {len(designs) * 5} variants</div>"
        "<h1>Five natural stagings for every family.</h1>"
        "<p>Each family's abstract source frames sit beside the five proposed re-stagings. Every "
        "variant names a real place, a real object described by its construction, and the props "
        "that put it there. Nothing here is rendered yet unless a clip is shown.</p>"
        f"<nav>{''.join(nav)}</nav></header>"
        + "".join(body)
        + "<footer><p>Designs validate against docs/natural-2500/DESIGN-SPEC.md. Answer "
        "preservation is inherited from each sample's recovered state: positions, sizes, counts and "
        "timings are the source's, only the staging changes.</p></footer></main></html>"
    )
    (args.out / "index.html").write_text(page)
    logger.info("wrote %s (%d families)", args.out / "index.html", len(designs))


if __name__ == "__main__":
    main()
