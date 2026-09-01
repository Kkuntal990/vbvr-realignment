#!/usr/bin/env python3
# ruff: noqa: E501
"""Build the browser review for the corrected V-RGBX experiment ladder."""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def video(path: str, title: str, note: str = "") -> str:
    return (
        "<section><h3>"
        + html.escape(title)
        + "</h3><video controls loop muted playsinline preload='metadata'>"
        + f"<source src='{html.escape(path)}' type='video/mp4'></video>"
        + (f"<p>{html.escape(note)}</p>" if note else "")
        + "</section>"
    )


def gate(root: Path, relative: str) -> tuple[str, str]:
    path = root / relative
    if not path.exists():
        return "PENDING", "No gate report yet."
    report: dict[str, Any] = json.loads(path.read_text())
    checks = "; ".join(
        f"{item['name']}={item['value']}" for item in report.get("checks", []) if not item["pass"]
    )
    return str(report["verdict"]), checks or "All motion checks passed."


def main() -> None:
    args = parse_args()
    direct_verdict, direct_checks = gate(args.root, "direct/gate.json")
    inverse_verdict, inverse_checks = gate(args.root, "inverse-forward/gate.json")
    body = f"""<!doctype html><html lang='en'><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width'><title>Corrected V-RGBX smoke</title><style>
:root {{color-scheme:dark;font-family:Inter,system-ui,sans-serif}} body {{max-width:1500px;margin:auto;padding:28px;background:#0e1116;color:#f3f4f6}}
.grid {{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}} section {{background:#171c24;padding:14px;border-radius:10px}}
video,img {{width:100%;background:#000}} p {{color:#cbd5e1}} code {{color:#bfdbfe}} .badge {{display:inline-block;padding:6px 10px;border-radius:99px;background:#334155;font-weight:700}}
@media(max-width:850px) {{.grid {{grid-template-columns:1fr}}}}
</style></head><body><h1>Corrected V-RGBX experiment ladder</h1>
<p>This page separates an official-input sanity check from two VBVR billiards routes. No run uses <code>--edit_type</code>; the VBVR input is a contiguous 49-frame window at 16 fps.</p>
<h2>1. Official Banquet sanity check</h2><div class='grid'>
{video("official/official-source.mp4", "Official source RGB")}
{video("official/official-reconstruction.mp4", "Official four-modality reconstruction")}
{video("official/official-mixed-conditioning.mp4", "Official mixed intrinsic conditioning")}
<section><h3>Official appearance reference</h3><img src='official/official-reference.png'></section></div>
<h2>2. Our uncompressed billiards control</h2><div class='grid'>
{video("input/target.mp4", "Deterministic natural target", "Exact state timeline; contiguous frames 0–48 of the native 80-frame render.")}
<section><h3>Appearance reference</h3><img src='input/reference.png'></section></div>
<h2>3. Corrected direct albedo + normal route</h2><p class='badge'>{html.escape(direct_verdict)}</p><p>{html.escape(direct_checks)}</p><div class='grid'>
{video("direct/output/mixed-conditioning.mp4", "Actual mixed conditioning", "Random albedo/normal interleave; no edit mode.")}
{video("direct/output/vrgbx-direct.mp4", "Direct V-RGBX result")}</div>
<h2>4. Official RGB→X→RGB route</h2><p class='badge'>{html.escape(inverse_verdict)}</p><p>{html.escape(inverse_checks)}</p><div class='grid'>
{video("inverse/target_video_rgb2x_0_49_albedo.mp4", "Inverse albedo")}
{video("inverse/target_video_rgb2x_0_49_normal.mp4", "Inverse normal")}
{video("inverse/target_video_rgb2x_0_49_material.mp4", "Inverse material")}
{video("inverse/target_video_rgb2x_0_49_irradiance.mp4", "Inverse irradiance")}
{video("inverse-forward/output/mixed-conditioning.mp4", "Four-modality mixed conditioning")}
{video("inverse-forward/output/vrgbx-inverse-forward.mp4", "Final RGB→X→RGB result")}</div>
</body></html>"""
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(body)
    print(args.output)


if __name__ == "__main__":
    main()
