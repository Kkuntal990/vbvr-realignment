#!/usr/bin/env python3
"""Build a compact local review page for the single-clip V-RGBX gate."""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def video(path: str) -> str:
    return (
        '<video controls loop muted playsinline preload="metadata">'
        f'<source src="{html.escape(path)}" type="video/mp4">'
        "</video>"
    )


def main() -> None:
    args = parse_args()
    gate = json.loads((args.root / "gate.json").read_text())
    verdict = html.escape(gate["verdict"])
    checks = "".join(
        f"<li class={'pass' if item['pass'] else 'fail'}>{html.escape(item['name'])}: "
        f"{html.escape(str(item['value']))} (required {html.escape(item['threshold'])})</li>"
        for item in gate["checks"]
    )
    document = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width"><title>V-RGBX motion smoke</title><style>
:root {{ color-scheme: dark; font-family: Inter, system-ui, sans-serif; }}
body {{ max-width: 1500px; margin: 0 auto; padding: 28px; background:#101216; color:#f3f4f6; }}
.grid {{ display:grid; grid-template-columns:1fr 1fr; gap:18px; }}
video {{ width:100%; background:#000; }}
.badge {{ display:inline-block; padding:7px 11px; border-radius:99px; font-weight:700;
 background:{"#165c37" if gate["passed"] else "#7f1d1d"}; }}
li {{ margin:7px 0; }} .pass {{ color:#86efac; }} .fail {{ color:#fca5a5; }}
@media(max-width:850px) {{ .grid {{ grid-template-columns:1fr; }} }}
</style></head><body><h1>V-RGBX exact-motion smoke</h1><p class="badge">{verdict}</p>
<p>O-15 billiards · official released forward-renderer checkpoint · no DAR fine-tuning.</p>
<div class="grid"><section><h2>Deterministic target</h2>{video("input/target.mp4")}</section>
<section><h2>V-RGBX candidate</h2>{video("output/vrgbx.mp4")}</section></div>
<h2>First-frame appearance anchor</h2>
<img src="input/reference.png" style="max-width:832px;width:100%">
<h2>Motion gate</h2><ul>{checks}</ul></body></html>"""
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(document)
    print(args.output)


if __name__ == "__main__":
    main()
