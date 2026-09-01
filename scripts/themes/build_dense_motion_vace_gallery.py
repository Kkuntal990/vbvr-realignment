#!/usr/bin/env python3
"""Build a browser review comparing the rejected and dense-control VACE arms."""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT / "outputs/dense-motion-vace-smoke")
    return parser.parse_args()


def video(path: Path, root: Path, label: str) -> str:
    if not path.is_file():
        return f'<div class="missing">{html.escape(label)}: pending</div>'
    relative = path.relative_to(root)
    return (
        f'<video controls muted loop playsinline preload="metadata" src="{relative.as_posix()}"></video>'
        f'<div class="caption">{html.escape(label)}</div>'
    )


def main() -> None:
    args = parse_args()
    manifest = json.loads((args.root / "input" / "manifest.json").read_text())
    cards = []
    for item in manifest["items"]:
        family = item["family"]
        input_root = args.root / "input" / family
        output_root = args.root / "output" / family
        # The rejected comparison may live outside this gallery root. Copying is
        # deliberately left to the sync step, which places it under comparison/.
        rejected_local = args.root / "comparison" / family / "endpoint_stitched.mp4"
        cells = [
            video(input_root / "original_vbvr.mp4", args.root, "Original VBVR ground truth"),
            video(
                input_root / "layout_control_81.mp4", args.root, "Dense per-frame layout control"
            ),
            video(rejected_local, args.root, "Rejected: endpoint-only stitched VACE"),
            video(output_root / "final.mp4", args.root, "New: one-pass dense-control VACE"),
        ]
        cards.append(
            f"<section><h2>{html.escape(family)} · {html.escape(item['title'])}</h2>"
            f'<div class="grid">{"".join(f"<div>{cell}</div>" for cell in cells)}</div>'
            f"<p>Control carries {item['object_count_per_frame']} task object(s) per frame; "
            "source background, text, arrows, and answer annotations are excluded.</p></section>"
        )

    document = f"""<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Dense motion-control VACE smoke</title>
<style>
body{{font:15px system-ui;background:#0d1117;color:#e6edf3;margin:0;padding:28px}}
h1{{margin:0 0 8px}} .lead{{max-width:1000px;color:#aab6c4;line-height:1.5}}
section{{margin:26px 0;padding:20px;background:#161b22;border:1px solid #30363d;border-radius:12px}}
.grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}}
video{{width:100%;background:#000;border-radius:8px}} .caption{{margin-top:7px;font-weight:650}}
.missing{{aspect-ratio:1;background:#222b35;display:grid;place-items:center;border-radius:8px;color:#8b949e}}
p{{color:#aab6c4}} @media(max-width:800px){{.grid{{grid-template-columns:1fr}}}}
</style></head><body>
<h1>Dense motion-control smoke</h1>
<p class="lead">The prior arm supplied only five endpoints and let VACE invent the intervals. This arm supplies the matched VBVR object layout at every timestep and runs one continuous 81-frame generation from a verified natural first frame.</p>
{"".join(cards)}
</body></html>"""
    (args.root / "index.html").write_text(document)
    print(args.root / "index.html")


if __name__ == "__main__":
    main()
