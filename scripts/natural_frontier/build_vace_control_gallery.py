#!/usr/bin/env python3
"""Build a matched review page for the photographic full-control VACE smoke."""

# The HTML and CSS are intentionally kept as readable long literals.
# ruff: noqa: E501

from __future__ import annotations

import argparse
import html
import json
import shutil
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    """Parse gallery paths."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--baseline-root", type=Path, required=True)
    return parser.parse_args()


def media_video(root: Path, path: Path, label: str) -> str:
    """Return a playable video cell or an explicit missing state."""
    if not path.is_file() or path.stat().st_size == 0:
        return (
            '<figure class="media missing"><figcaption>'
            f"{html.escape(label)}</figcaption><div>not available</div></figure>"
        )
    source = path.relative_to(root).as_posix()
    return (
        '<figure class="media"><figcaption>'
        f'{html.escape(label)}</figcaption><video controls muted loop playsinline '
        f'preload="metadata" src="{source}"></video></figure>'
    )


def media_image(root: Path, path: Path, label: str) -> str:
    """Return an image cell."""
    source = path.relative_to(root).as_posix()
    return (
        '<figure class="media"><figcaption>'
        f'{html.escape(label)}</figcaption><img src="{source}" alt="{html.escape(label)}"></figure>'
    )


def copy_prior(baseline_root: Path, directory: Path, family: str, variant: str) -> Path:
    """Place the preferred prior result beside the new candidate for portable review."""
    source = baseline_root / family / "00" / "variants" / variant / "vace_a14b.mp4"
    target = directory / "prior_vace_a14b.mp4"
    if source.is_file() and (
        not target.is_file()
        or target.stat().st_size != source.stat().st_size
        or target.stat().st_mtime_ns < source.stat().st_mtime_ns
    ):
        shutil.copy2(source, target)
    return target


def report_detail(path: Path) -> str:
    """Summarize the reproducibility facts emitted by the renderer."""
    if not path.is_file():
        return "generation pending"
    report: dict[str, Any] = json.loads(path.read_text())
    return (
        f"{report.get('native_frames', '?')} frames · {report.get('width', '?')}×"
        f"{report.get('height', '?')} · {report.get('steps', '?')} steps · "
        f"CFG {report.get('cfg_scale', '?')} · control {report.get('vace_scale', '?')} · "
        f"{float(report.get('elapsed_seconds', 0.0)) / 60:.1f} min"
    )


def build(root: Path, baseline_root: Path) -> str:
    """Return the complete matched gallery document."""
    manifest = json.loads((root / "smoke_manifest.json").read_text())
    cards: list[str] = []
    ready = 0
    for item in manifest["items"]:
        family = str(item["family"])
        variant = str(item["variant_id"])
        directory = root / family / "00" / "variants" / variant
        prior = copy_prior(baseline_root, directory, family, variant)
        candidate = directory / "vace_a14b.mp4"
        ready += int(candidate.is_file() and candidate.stat().st_size > 0)
        cards.append(
            '<article class="card">'
            '<header><div>'
            f'<p class="eyebrow">{html.escape(family)} · matched sample 00</p>'
            f'<h2>{html.escape(str(item["task"]).title())}</h2>'
            f'<p>{html.escape(variant.replace("_", " ").title())}</p></div>'
            f'<div class="detail">{html.escape(report_detail(directory / "vace_report.json"))}'
            '<button class="sync" type="button">Restart videos</button></div></header>'
            '<div class="grid">'
            f'{media_video(root, directory / "abstract_ground_truth_browser.mp4", "Original VBVR ground truth")}'
            f'{media_image(root, directory / "reference.png", "New photographic first-frame anchor")}'
            f'{media_video(root, prior, "Prior preferred Wan2.2 VACE result")}'
            f'{media_video(root, candidate, "New full-control Wan2.2 VACE result")}'
            '</div><details><summary>Conditioning prompt</summary>'
            f'<p>{html.escape(str(item["prompt"]))}</p></details></article>'
        )

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Photographic first frame + full VBVR control</title><style>
:root{{--bg:#0b0d0c;--panel:#171a18;--line:#343a35;--ink:#f4f1e9;--muted:#aaa9a1;--accent:#c9ff78}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 Inter,system-ui,sans-serif}}main{{width:min(1580px,calc(100% - 36px));margin:auto;padding:48px 0 86px}}
.hero{{display:grid;grid-template-columns:1.25fr .75fr;gap:36px;align-items:end;border-bottom:1px solid var(--line);padding-bottom:34px}}h1{{font-size:clamp(40px,6vw,78px);line-height:.96;letter-spacing:-.052em;margin:8px 0 18px}}h2{{margin:3px 0;font-size:27px;letter-spacing:-.03em}}p{{margin:0;color:var(--muted)}}.eyebrow{{color:var(--accent);font-size:11px;font-weight:750;letter-spacing:.15em;text-transform:uppercase}}.status{{display:inline-block;border:1px solid #52683d;border-radius:999px;padding:9px 14px;color:var(--accent);margin-bottom:14px}}.contract{{border:1px solid var(--line);background:var(--panel);border-radius:13px;padding:16px}}
.card{{margin-top:34px;border:1px solid var(--line);border-radius:15px;overflow:hidden;background:var(--panel)}}.card>header{{padding:16px 18px;display:flex;justify-content:space-between;gap:20px;align-items:end}}.detail{{color:var(--muted);text-align:right}}button{{display:block;margin:9px 0 0 auto;border:1px solid #52683d;border-radius:999px;background:#22291d;color:var(--accent);padding:7px 12px;cursor:pointer}}.grid{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border-top:1px solid var(--line)}}figure{{margin:0}}.media+.media{{border-left:1px solid var(--line)}}figcaption{{min-height:46px;padding:10px 11px;color:#d0ccc2;font-size:12px}}video,img{{display:block;width:100%;aspect-ratio:1;object-fit:contain;background:#050605}}.missing>div{{aspect-ratio:1;display:grid;place-items:center;background:#080908;color:#747971}}details{{border-top:1px solid var(--line);padding:12px 16px}}summary{{cursor:pointer;color:#d4d0c7}}details p{{padding:10px 0 3px;max-width:1100px}}
@media(max-width:950px){{.hero{{grid-template-columns:1fr}}.grid{{grid-template-columns:1fr 1fr}}.media:nth-child(3){{border-left:0;border-top:1px solid var(--line)}}.media:nth-child(4){{border-top:1px solid var(--line)}}}}@media(max-width:620px){{.grid{{grid-template-columns:1fr}}.media+.media{{border-left:0;border-top:1px solid var(--line)}}.card>header{{align-items:start;flex-direction:column}}.detail{{text-align:left}}button{{margin-left:0}}}}
</style></head><body><main><section class="hero"><div><p class="eyebrow">VBVR-Natural · controlled rerender</p><h1>Photographic anchor.<br>Complete VBVR motion.</h1><p>The new candidate uses the natural first frame for appearance and the full abstract ground-truth video for VACE motion control.</p></div><div><div class="status">{ready}/2 new videos ready</div><div class="contract"><strong>Fixed contract</strong><p>Wan2.2‑VACE‑Fun‑A14B · 512² · 16 steps · CFG 5 · VACE 1 · seed 20260920. Outputs remain candidates until fidelity review.</p></div></div></section>{''.join(cards)}</main>
<script>document.querySelectorAll('.sync').forEach(b=>b.addEventListener('click',async()=>{{const v=[...b.closest('.card').querySelectorAll('video')];v.forEach(x=>{{x.pause();x.currentTime=0}});await Promise.allSettled(v.map(x=>x.play()))}}));</script></body></html>"""


def main() -> None:
    """Build the review artifact."""
    args = parse_args()
    args.root.mkdir(parents=True, exist_ok=True)
    (args.root / "index.html").write_text(build(args.root, args.baseline_root))


if __name__ == "__main__":
    main()
