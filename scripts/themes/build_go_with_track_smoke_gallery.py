#!/usr/bin/env python3
"""Build a synchronized original/reference/track/candidate smoke-test gallery."""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from typing import Any


def _gate_rows(item: dict[str, Any] | None) -> str:
    if item is None:
        return "<p class='pending'>Quality report pending.</p>"
    rows = []
    for name, gate in item["gates"].items():
        metrics = {
            key: value
            for key, value in gate.items()
            if key not in {"status", "reason", "stream", "mismatches"}
        }
        rows.append(
            "<tr>"
            f"<th>{html.escape(name)}</th>"
            f"<td><span class='pill {gate['status'].lower()}'>{gate['status']}</span></td>"
            f"<td>{html.escape(str(gate.get('reason', '')))}</td>"
            f"<td><code>{html.escape(json.dumps(metrics, sort_keys=True))}</code></td>"
            "</tr>"
        )
    return (
        "<table><thead><tr><th>Gate</th><th>Status</th><th>Reason</th><th>Metrics</th>"
        f"</tr></thead><tbody>{''.join(rows)}</tbody></table>"
    )


def build(root: Path) -> None:
    manifest = json.loads((root / "input" / "smoke_manifest.json").read_text())
    report_path = root / "quality_gate.json"
    report = json.loads(report_path.read_text()) if report_path.exists() else None
    reports = {item["directory"]: item for item in report["items"]} if report else {}
    cards = []
    for spec in manifest["items"]:
        directory = html.escape(spec["directory"])
        family = html.escape(spec["family"])
        variant = html.escape(spec["variant"].replace("_", " "))
        gate = reports.get(spec["directory"])
        verdict = gate["verdict"] if gate else "PENDING"
        candidate = root / "output" / f"{spec['directory']}.mp4"
        candidate_media = (
            f"<video controls muted loop playsinline preload='metadata' "
            f"src='output/{directory}.mp4'></video>"
            if candidate.exists()
            else "<div class='missing'>Generation pending</div>"
        )
        cards.append(
            f"""
            <article class="card {verdict.lower()}" data-sync-card>
              <header><div><h2>{family} · {variant}</h2>
                <p>{html.escape(spec["prompt"])}</p></div>
                <span class="verdict">{verdict}</span></header>
              <div class="toolbar"><button type="button" data-play>Play synchronized</button>
                <button type="button" data-reset>Reset</button></div>
              <div class="media four">
                <figure><figcaption>Original VBVR ground truth</figcaption>
                  <video controls muted loop playsinline preload="metadata"
                    src="input/{directory}/original_vbvr.mp4"></video></figure>
                <figure><figcaption>Natural appearance reference</figcaption>
                  <img loading="lazy" src="input/{directory}/reference_source.png"></figure>
                <figure><figcaption>Exact VBVR-derived point tracks</figcaption>
                  <video controls muted loop playsinline preload="metadata"
                    src="input/{directory}/track_overlay.mp4"></video></figure>
                <figure><figcaption>Go-with-the-Track candidate</figcaption>{candidate_media}</figure>
              </div>
              {_gate_rows(gate)}
            </article>
            """
        )

    summary = report["summary"]["verdicts"] if report else {}
    summary_text = (
        f"{summary.get('ACCEPT', 0)} accept · {summary.get('REVIEW', 0)} review · "
        f"{summary.get('REJECT', 0)} reject"
        if report
        else "generation or gating pending"
    )
    document = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Go-with-the-Track natural-domain smoke</title><style>
    :root {{ color-scheme: dark; font: 15px/1.45 Inter,system-ui,sans-serif; }}
    body {{ margin:0 auto; max-width:1700px; padding:28px; background:#0c0f14; color:#edf1f7; }}
    h1,h2,p {{ margin:0; }} .lede {{ color:#adb8c8; margin:8px 0 6px; max-width:1000px; }}
    .summary {{ color:#8fd9b5; margin:0 0 28px; }}
    .card {{ border:2px solid #313945; background:#141922; border-radius:14px; padding:17px; margin:0 0 26px; }}
    .card.accept {{ border-color:#268a5c; }} .card.review {{ border-color:#c68d2b; }}
    .card.reject {{ border-color:#b6424c; }} header {{ display:flex; justify-content:space-between; gap:18px; }}
    header p {{ color:#acb5c4; max-width:1050px; margin-top:5px; }}
    .verdict,.pill {{ border-radius:999px; background:#29313d; padding:5px 11px; white-space:nowrap; }}
    .toolbar {{ display:flex; gap:8px; margin:14px 0 10px; }}
    button {{ color:#eef2f7; background:#263447; border:1px solid #48617f; border-radius:7px; padding:7px 11px; cursor:pointer; }}
    .media {{ display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:11px; }}
    figure {{ margin:0; }} figcaption {{ color:#c6ceda; margin:0 0 5px; }}
    video,img,.missing {{ width:100%; aspect-ratio:832/480; object-fit:contain; background:#06080b; border-radius:7px; }}
    .missing {{ display:grid; place-items:center; color:#8390a3; }}
    table {{ border-collapse:collapse; width:100%; margin-top:14px; }}
    th,td {{ border-top:1px solid #303845; padding:7px; text-align:left; vertical-align:top; }}
    td code {{ font-size:12px; overflow-wrap:anywhere; }} .pass {{ background:#185b3d; }}
    .fail {{ background:#722d35; }} .unmeasurable {{ background:#715018; }} .pending {{ color:#d2a249; margin-top:12px; }}
    @media(max-width:1100px) {{ .media {{ grid-template-columns:repeat(2,minmax(0,1fr)); }} }}
    @media(max-width:650px) {{ .media {{ grid-template-columns:1fr; }} header {{ flex-direction:column; }} }}
    </style></head><body><h1>Natural-domain motion-transfer smoke</h1>
    <p class="lede">Four structurally different VBVR families. The original clip defines motion;
    the natural image defines appearance; Go-with-the-Track receives dense reference-anchored point tracks.</p>
    <p class="summary">{summary_text}</p>{"".join(cards)}<script>
    document.querySelectorAll('[data-sync-card]').forEach(card => {{
      const videos=[...card.querySelectorAll('video')];
      card.querySelector('[data-play]').onclick=()=>{{ videos.forEach(v=>{{v.currentTime=0;}}); Promise.all(videos.map(v=>v.play().catch(()=>null))); }};
      card.querySelector('[data-reset]').onclick=()=>videos.forEach(v=>{{v.pause();v.currentTime=0;}});
    }});
    </script></body></html>"""
    (root / "index.html").write_text(document)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("outputs/go-with-track-smoke"))
    args = parser.parse_args()
    build(args.root)
    print(f"wrote {args.root / 'index.html'}")


if __name__ == "__main__":
    main()
