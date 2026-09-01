#!/usr/bin/env python3
"""Build the synchronized review page for the five-keyframe VACE smoke."""

from __future__ import annotations

import argparse
import html
import json
import os
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    return parser.parse_args()


def relative(path: Path, page: Path) -> str:
    return html.escape(os.path.relpath(path, page.parent))


def video(path: Path, page: Path, title: str) -> str:
    if not path.is_file():
        return f"<figure><figcaption>{html.escape(title)}</figcaption><div class='missing'>pending</div></figure>"
    return (
        f"<figure><figcaption>{html.escape(title)}</figcaption><video controls muted playsinline "
        f"preload='metadata' src='{relative(path, page)}'></video></figure>"
    )


def main() -> None:
    args = parse_args()
    manifest = json.loads((args.root / "input" / "manifest.json").read_text())
    page = args.root / "index.html"
    rows: list[str] = []
    for item in manifest["items"]:
        family = item["family"]
        input_root = args.root / "input" / family
        output_root = args.root / "output" / family
        anchors = "".join(
            f"<img loading='lazy' src='{relative(input_root / 'natural_keyframes' / f'anchor_{i}.png', page)}' alt='Natural anchor {i}'>"
            for i in range(5)
        )
        segments = "".join(
            video(output_root / f"segment_{i}" / "exact_endpoints.mp4", page, f"Interval {i + 1}")
            for i in range(4)
        )
        rows.append(
            f"<section><h2>{html.escape(family)} — {html.escape(item['title'])}</h2>"
            f"<div class='compare'>{video(input_root / 'original_vbvr.mp4', page, 'Original VBVR ground truth')}"
            f"{video(output_root / 'final.mp4', page, 'Five-anchor VACE result')}</div>"
            f"<h3>Hard natural keyframes</h3><div class='anchors'>{anchors}</div>"
            f"<h3>Generated intervals</h3><div class='segments'>{segments}</div></section>"
        )
    page.write_text(
        """<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>
<title>Five-keyframe VACE smoke</title><style>
:root{color-scheme:dark}body{margin:0;background:#0d1117;color:#e6edf3;font:15px system-ui,sans-serif}header,section{padding:24px;max-width:1500px;margin:auto}section{border-top:1px solid #30363d}h1,h2,h3{margin:0 0 14px}.note{max-width:1000px;color:#a9b5c1;line-height:1.55}.compare,.segments{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:14px}.anchors{display:grid;grid-template-columns:repeat(5,minmax(150px,1fr));gap:8px;overflow:auto;margin-bottom:22px}figure{margin:0;background:#161b22;border:1px solid #30363d;border-radius:8px;padding:9px}figcaption{font-weight:650;margin-bottom:8px}video,img{display:block;width:100%;background:#fff;border-radius:4px}.missing{height:220px;display:grid;place-items:center;color:#8b949e}button{border:0;border-radius:7px;padding:9px 13px;background:#238636;color:#fff;font-weight:650;cursor:pointer}
</style></head><body><header><h1>Five-keyframe natural transfer</h1><p class='note'>Each row uses one jointly edited natural contact sheet. Five exact natural frames divide the source trajectory into four VACE interpolation problems. The hard anchors are restored at their original timestamps; no feathered foreground composite is used.</p><button onclick="document.querySelectorAll('video').forEach(v=>{v.currentTime=0;v.play()})">Restart all</button></header>"""
        + "".join(rows)
        + "</body></html>\n"
    )
    print(page)


if __name__ == "__main__":
    main()
