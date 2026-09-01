#!/usr/bin/env python3
"""Build a local comparison gallery for the masked VACE smoke test."""

# Generated HTML and CSS are intentionally kept in one self-contained template.
# ruff: noqa: E501

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("outputs/masked-vace-smoke"))
    return parser.parse_args()


def video_cell(path: str, label: str, muted: bool = True) -> str:
    muted_attr = " muted" if muted else ""
    return (
        "<figure>"
        f"<video controls loop playsinline preload='metadata'{muted_attr} src='{html.escape(path)}'>"
        "</video>"
        f"<figcaption>{html.escape(label)}</figcaption>"
        "</figure>"
    )


def gate_lookup(report: dict[str, Any] | None) -> dict[tuple[str, int], dict[str, Any]]:
    if report is None:
        return {}
    return {(str(item["family"]), int(item["seed"])): item for item in report["items"]}


def build(root: Path) -> str:
    manifest = json.loads((root / "input" / "manifest.json").read_text())
    gate_path = root / "quality_gate.json"
    gate = json.loads(gate_path.read_text()) if gate_path.is_file() else None
    verdicts = gate_lookup(gate)
    sections = []
    for spec in manifest["items"]:
        directory = str(spec["directory"])
        shared = (
            video_cell(f"input/{directory}/original_vbvr.mp4", "Original VBVR ground truth")
            + video_cell(f"input/{directory}/proxy_native.mp4", "Accepted natural proxy")
            + video_cell(f"input/{directory}/mask_padded.mp4", "Editable halo (white)")
            + video_cell(f"input/{directory}/baseline_vace.mp4", "Previous full-frame VACE")
        )
        rows = []
        for seed in manifest["seeds"]:
            result = verdicts.get((str(spec["family"]), int(seed)))
            verdict = str(result["verdict"]) if result else "PENDING"
            detail = ""
            if result:
                semantic = result["gates"].get("semantic_state", {})
                detail = (
                    f"IoU min {semantic.get('mask_iou_min', '—')} · "
                    f"centroid p95 {semantic.get('centroid_error_p95_pixels', '—')} px"
                )
            output = f"output/{directory}/seed_{seed}"
            rows.append(
                "<article class='seed-card'>"
                "<div class='seed-head'>"
                f"<h3>Seed {seed}</h3>"
                f"<span class='pill {verdict.lower()}'>{html.escape(verdict)}</span>"
                f"<span>{html.escape(detail)}</span>"
                "</div>"
                "<div class='pair'>"
                + video_cell(f"{output}/raw.mp4", "Raw masked VACE output")
                + video_cell(f"{output}/final.mp4", "Safety-composited final")
                + "</div></article>"
            )
        sections.append(
            "<section>"
            f"<h2>{html.escape(spec['family'])} · {html.escape(spec['variant'])}</h2>"
            f"<p>{spec['native_frames']} frames at {spec['fps']} fps · "
            f"editable fraction {100 * spec['mask_fraction_min']:.1f}–"
            f"{100 * spec['mask_fraction_max']:.1f}% · task-object core never generated.</p>"
            f"<div class='shared'>{shared}</div>" + "".join(rows) + "</section>"
        )
    summary = (
        f"{gate['summary']['verdicts']['ACCEPT']}/{gate['summary']['items']} accepted"
        if gate
        else "generation pending"
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Masked natural-proxy VACE smoke</title>
<style>
:root{{--bg:#0a0d12;--panel:#111722;--line:#2a3443;--text:#ecf2f8;--muted:#a8b3c2;--accent:#7dd3fc;--good:#86efac;--bad:#fca5a5;--wait:#fde68a}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--text);font:15px/1.45 ui-sans-serif,system-ui,sans-serif}}
header,main{{max-width:1500px;margin:auto;padding:24px}} h1{{margin:0 0 8px;font-size:30px}} h2{{margin:0}} h3{{margin:0;font-size:16px}} p{{color:var(--muted)}}
.toolbar{{position:sticky;top:0;z-index:3;display:flex;gap:10px;align-items:center;padding:12px 24px;background:#0a0d12ee;border-block:1px solid var(--line)}} button{{padding:8px 13px;border:1px solid var(--line);border-radius:8px;background:#192232;color:var(--text);cursor:pointer}}
section,.seed-card{{border:1px solid var(--line);background:var(--panel);border-radius:14px;padding:18px;margin-bottom:22px}}
.shared{{display:grid;grid-template-columns:repeat(4,minmax(220px,1fr));gap:12px;margin:14px 0 22px}} .pair{{display:grid;grid-template-columns:repeat(2,minmax(300px,1fr));gap:12px}}
figure{{margin:0}} video{{display:block;width:100%;aspect-ratio:832/480;background:#000;border-radius:9px}} figcaption{{padding-top:7px;color:var(--muted)}}
.seed-head{{display:flex;gap:12px;align-items:center;margin-bottom:12px;color:var(--muted)}} .pill{{font-size:12px;font-weight:700;padding:3px 8px;border-radius:999px;border:1px solid currentColor}} .accept{{color:var(--good)}} .reject{{color:var(--bad)}} .pending{{color:var(--wait)}}
@media(max-width:950px){{.shared,.pair{{grid-template-columns:1fr 1fr}}}} @media(max-width:620px){{.shared,.pair{{grid-template-columns:1fr}}}}
</style></head><body>
<header><h1>Masked natural-proxy refinement</h1><p>{html.escape(summary)}. The proxy owns motion and object identity; VACE can only refine the white halo. Compare the final column with both the accepted proxy and the previous full-frame VACE result.</p></header>
<div class="toolbar"><button id="play">Play all</button><button id="pause">Pause all</button><button id="zero">Reset all</button><span>Videos are synchronized to elapsed time.</span></div>
<main>{"".join(sections)}</main>
<script>
const videos=[...document.querySelectorAll('video')];
document.getElementById('play').onclick=()=>{{videos.forEach(v=>{{v.currentTime=0;v.play().catch(()=>{{}})}})}};
document.getElementById('pause').onclick=()=>videos.forEach(v=>v.pause());
document.getElementById('zero').onclick=()=>videos.forEach(v=>{{v.pause();v.currentTime=0}});
</script></body></html>"""


def main() -> None:
    args = parse_args()
    destination = args.root / "index.html"
    destination.write_text(build(args.root))
    print(f"wrote {destination}")


if __name__ == "__main__":
    main()
