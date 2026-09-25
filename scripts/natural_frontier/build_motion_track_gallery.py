#!/usr/bin/env python3
"""Build the five-family sparse-motion natural-transfer review gallery."""

# ruff: noqa: E501

from __future__ import annotations

import argparse
import html
import json
import os
from pathlib import Path

REVIEWS = {
    "G-12": "Realism pass; task fidelity fail — one rover moves cleanly, but produce markers drift.",
    "O-15": "Realism pass; task fidelity fail — one ball persists, but the cue sweeps and six bounces are not preserved.",
    "O-17": "Realism pass; task fidelity fail — pigments approach and recolor but do not become one clean pool.",
    "O-18": "Realism pass; task fidelity fail — the emitter shifts and the refracted segment inside the tank is missing.",
    "O-32": "Realism partial; scene consistency fail — the ball follows the route, but green objects appear at the lower edge.",
}


def relative_url(page_root: Path, media_path: Path) -> str:
    """Return an HTML-safe relative URL."""
    return html.escape(os.path.relpath(media_path, page_root), quote=True)


def media(page_root: Path, path: Path, label: str, kind: str = "video") -> str:
    """Render one review tile or an explicit pending placeholder."""
    title = html.escape(label)
    if not path.is_file() or not path.stat().st_size:
        return (
            f'<figure class="pending"><figcaption>{title}</figcaption><div>pending</div></figure>'
        )
    url = relative_url(page_root, path)
    element = (
        f'<img src="{url}" alt="{title}">'
        if kind == "image"
        else f'<video controls muted loop playsinline preload="metadata" src="{url}"></video>'
    )
    return f"<figure><figcaption>{title}</figcaption>{element}</figure>"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--result-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    manifest = json.loads((args.input_root / "smoke_manifest.json").read_text())
    page_root = args.output.parent
    cases: list[str] = []
    completed = 0
    for item in manifest["items"]:
        family = str(item["family"])
        variant = str(item["variant_id"])
        source = args.input_root / family / "00" / "variants" / variant
        result_dir = args.result_root / family / "00" / "variants" / variant / "control_1p00"
        result = result_dir / "ltx2_3_motion_track.mp4"
        report_path = result_dir / "motion_track_report.json"
        report = json.loads(report_path.read_text()) if report_path.is_file() else {}
        status = str(report.get("status", "pending"))
        completed += int(result.is_file() and result.stat().st_size > 0)
        registration = item.get("registration", {})
        alignment = (
            f"{registration.get('ransac_inliers', 'identity')} registration inliers"
            if registration.get("method") != "identity"
            else "identity registration"
        )
        tiles = "".join(
            [
                media(
                    page_root, source / "abstract_ground_truth.mp4", "Original VBVR ground truth"
                ),
                media(
                    page_root, source / "reference.png", "Photographic appearance anchor", "image"
                ),
                media(page_root, source / "arm_c.mp4", "Arm C reference (not sent as RGB)"),
                media(
                    page_root,
                    source / "motion_track_control.mp4",
                    "Sparse motion guide sent to LTX",
                ),
                media(page_root, result, "LTX-2.3 motion-track result"),
            ]
        )
        cases.append(
            '<section class="case"><header><div><span class="family">'
            + html.escape(family)
            + "</span><h2>"
            + html.escape(str(item["task"]))
            + '</h2></div><div class="facts"><span>'
            + html.escape(status)
            + "</span><span>"
            + html.escape(f"{item['track_count']} track(s)")
            + "</span><span>"
            + html.escape(alignment)
            + '</span></div></header><p class="review">'
            + html.escape(REVIEWS.get(family, "Not yet reviewed."))
            + '</p><div class="grid">'
            + tiles
            + "</div></section>"
        )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>VBVR sparse-motion natural transfer</title><style>
:root{{--bg:#090b0d;--panel:#14181c;--line:#2a3137;--ink:#f4f2ea;--muted:#aab0b3;--accent:#b8f36b}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 Inter,system-ui,sans-serif}}
main{{width:min(1740px,calc(100% - 32px));margin:auto;padding:44px 0 80px}}.hero{{max-width:1050px;margin-bottom:36px}}
.eyebrow,.family{{color:var(--accent);font-size:11px;font-weight:800;letter-spacing:.13em;text-transform:uppercase}}
h1{{font-size:clamp(38px,6vw,76px);line-height:.98;letter-spacing:-.05em;margin:10px 0 18px}}p{{color:var(--muted)}}
.contract{{border-left:3px solid var(--accent);padding-left:14px}}.case{{background:var(--panel);border:1px solid var(--line);border-radius:16px;margin:22px 0;overflow:hidden}}
header{{display:flex;justify-content:space-between;gap:28px;align-items:end;padding:18px}}h2{{font-size:22px;margin:4px 0 0}}.facts{{display:flex;gap:7px;flex-wrap:wrap;justify-content:flex-end}}
.facts span{{border:1px solid var(--line);border-radius:999px;padding:5px 9px;color:var(--muted);font-size:11px}}
.review{{margin:0;padding:0 18px 18px;color:#e3c77a}}.grid{{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));border-top:1px solid var(--line)}}figure{{margin:0;min-width:0}}figure+figure{{border-left:1px solid var(--line)}}
figcaption{{height:53px;padding:10px 12px;font-size:12px;color:#d9dde0}}video,img,.pending div{{display:block;width:100%;aspect-ratio:1;object-fit:contain;background:#020304}}
.pending div{{display:grid;place-items:center;color:#697078}}@media(max-width:1150px){{.grid{{grid-template-columns:1fr 1fr}}figure+figure{{border-left:0;border-top:1px solid var(--line)}}}}
@media(max-width:650px){{main{{width:min(100% - 20px,1740px);padding-top:24px}}header{{display:block}}.facts{{justify-content:flex-start;margin-top:12px}}.grid{{grid-template-columns:1fr}}}}
</style></head><body><main><section class="hero"><div class="eyebrow">VBVR natural-domain transfer · motion-track smoke</div>
<h1>Arm C supplies motion,<br>not the rendered world.</h1>
<p class="contract"><b>{completed}/{len(manifest["items"])} outputs ready.</b> A high-quality natural first frame supplies appearance. Arm C is used only to derive sparse point trajectories; neither Arm C RGB nor abstract RGB enters the video model.</p>
</section>{"".join(cases)}</main></body></html>"""
    )
    print(f"wrote {args.output}; {completed}/{len(manifest['items'])} outputs ready")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
