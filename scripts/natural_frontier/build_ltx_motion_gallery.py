#!/usr/bin/env python3
"""Build a review page for LTX photo-anchor + full-video-conditioned candidates."""

# ruff: noqa: E501

from __future__ import annotations

import argparse
import html
import json
import os
from pathlib import Path


def media(root: Path, path: Path, label: str, image: bool = False) -> str:
    """Render one media cell, including an explicit pending state."""
    if not path.is_file() or path.stat().st_size == 0:
        return f'<figure><figcaption>{html.escape(label)}</figcaption><div class="missing">pending</div></figure>'
    src = Path(os.path.relpath(path, root)).as_posix()
    tag = f'<img src="{src}" alt="{html.escape(label)}">' if image else f'<video controls muted loop playsinline preload="metadata" src="{src}"></video>'
    return f'<figure><figcaption>{html.escape(label)}</figcaption>{tag}</figure>'


def build(input_root: Path, output_root: Path) -> str:
    """Return the complete review document."""
    manifest = json.loads((input_root / "smoke_manifest.json").read_text())
    cards: list[str] = []
    ready = 0
    for item in manifest["items"]:
        family, variant = str(item["family"]), str(item["variant_id"])
        source = input_root / family / "00" / "variants" / variant
        target = output_root / family / "00" / "variants" / variant
        candidates = [(0.25, target / "motion_0p25" / "ltx2_5.mp4"), (0.40, target / "motion_0p40" / "ltx2_5.mp4")]
        ready += sum(path.is_file() and path.stat().st_size > 0 for _, path in candidates)
        cards.append(
            f'<article><header><p>{html.escape(family)} · sample 00</p><h2>{html.escape(str(item["task"]).title())}</h2></header><div class="grid">'
            + media(output_root, source / "abstract_ground_truth_browser.mp4", "Original VBVR ground truth")
            + media(output_root, source / "reference.png", "Photographic first-frame anchor", image=True)
            + media(output_root, candidates[0][1], "LTX-2.5 · motion strength 0.25")
            + media(output_root, candidates[1][1], "LTX-2.5 · motion strength 0.40")
            + "</div><details><summary>Prompt</summary><p>"
            + html.escape(str(item["prompt"]))
            + "</p></details></article>"
        )
    return f'''<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>LTX-2.5 VBVR motion transfer</title><style>
:root{{--bg:#090b0a;--panel:#171a18;--line:#343a35;--ink:#f4f1e9;--muted:#aaa9a1;--accent:#c9ff78}}*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 Inter,system-ui}}main{{width:min(1500px,calc(100% - 32px));margin:auto;padding:44px 0 80px}}.hero{{border-bottom:1px solid var(--line);padding-bottom:26px}}h1{{font-size:clamp(38px,6vw,72px);line-height:.98;letter-spacing:-.05em;margin:8px 0 15px}}h2{{margin:2px 0}}p{{color:var(--muted)}}.eyebrow{{color:var(--accent);text-transform:uppercase;letter-spacing:.14em;font-size:11px}}article{{margin-top:30px;border:1px solid var(--line);background:var(--panel);border-radius:14px;overflow:hidden}}header{{padding:15px 17px}}header p{{margin:0;color:var(--accent)}}.grid{{display:grid;grid-template-columns:repeat(4,1fr);border-top:1px solid var(--line)}}figure{{margin:0}}figure+figure{{border-left:1px solid var(--line)}}figcaption{{min-height:46px;padding:10px;font-size:12px}}video,img,.missing{{width:100%;aspect-ratio:1;object-fit:contain;background:#030403;display:block}}.missing{{display:grid;place-items:center;color:#777}}details{{border-top:1px solid var(--line);padding:12px 16px}}details p{{max-width:1050px}}@media(max-width:900px){{.grid{{grid-template-columns:1fr 1fr}}}}@media(max-width:560px){{.grid{{grid-template-columns:1fr}}figure+figure{{border-left:0;border-top:1px solid var(--line)}}}}
</style></head><body><main><section class="hero"><p class="eyebrow">VBVR natural transfer · LTX only</p><h1>One photo anchor.<br>The complete motion timeline.</h1><p>{ready}/4 LTX candidates ready. Both candidates use the full abstract ground-truth sequence; only the motion-conditioning strength changes.</p></section>{''.join(cards)}</main></body></html>'''


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args()
    args.output_root.mkdir(parents=True, exist_ok=True)
    (args.output_root / "index.html").write_text(build(args.input_root, args.output_root))


if __name__ == "__main__":
    main()
