#!/usr/bin/env python3
"""Build the side-by-side review page for the natural Arm C RGB smoke."""

# ruff: noqa: E501

from __future__ import annotations

import argparse
import html
import json
import os
from pathlib import Path


def source(root: Path, path: Path) -> str:
    return Path(os.path.relpath(path, root)).as_posix()


def video(root: Path, path: Path, label: str) -> str:
    if not path.is_file() or not path.stat().st_size:
        return f'<figure><figcaption>{html.escape(label)}</figcaption><div class="missing">missing</div></figure>'
    return f'<figure><figcaption>{html.escape(label)}</figcaption><video controls muted loop playsinline preload="metadata" src="{source(root, path)}"></video></figure>'


def image(root: Path, path: Path, label: str) -> str:
    return f'<figure><figcaption>{html.escape(label)}</figcaption><img src="{source(root, path)}" alt="{html.escape(label)}"></figure>'


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    repo = args.repo_root.resolve()
    gallery = repo / "outputs/natural-frontier-armc-rgb"
    item = gallery / "input/O-32/00/variants/tabletop_raceway_photo_v2"
    candidate = (
        gallery / "results/O-32/00/variants/tabletop_raceway_photo_v2/motion_0p90/ltx2_5.mp4"
    )
    old = (
        repo
        / "outputs/natural-frontier-ltx-ic-smoke-fp8/results/O-32/00/variants/tabletop_raceway/control_1p00/ltx2_3_union_canny.mp4"
    )
    abstract = (
        repo
        / "outputs/natural-frontier-vace-smoke/O-32/00/variants/tabletop_raceway/abstract_ground_truth_browser.mp4"
    )
    report = json.loads((candidate.parent / "quality_report.json").read_text())
    m = report["measurements"]
    cards = "".join(
        [
            video(gallery, abstract, "Original abstract VBVR ground truth"),
            image(gallery, item / "reference.png", "High-quality natural first frame"),
            video(gallery, item / "arm_c_rgb.mp4", "Natural Arm C · exact motion + colour control"),
            video(gallery, candidate, "LTX-2.5 · natural RGB control 0.90 (candidate)"),
            video(gallery, old, "Previous LTX Canny/RGBX attempt (failed)"),
        ]
    )
    document = f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Natural Arm C RGB smoke</title><style>
:root{{--bg:#080a09;--panel:#151815;--line:#303730;--ink:#f3f1e9;--muted:#a9ada5;--accent:#baff73;--pass:#72e6a3}}*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 Inter,system-ui}}main{{width:min(1640px,calc(100% - 32px));margin:auto;padding:40px 0 80px}}h1{{font-size:clamp(36px,5vw,68px);line-height:1;letter-spacing:-.05em;margin:8px 0 14px}}p{{color:var(--muted)}}.eyebrow{{color:var(--accent);font-size:11px;letter-spacing:.14em;text-transform:uppercase}}.verdict{{display:inline-block;color:#07140c;background:var(--pass);border-radius:999px;padding:6px 10px;font-weight:700}}.metrics{{display:flex;gap:9px;flex-wrap:wrap;margin:22px 0}}.metric{{border:1px solid var(--line);background:var(--panel);padding:10px 12px;border-radius:9px}}.metric b{{display:block;font-size:18px}}.grid{{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));border:1px solid var(--line);border-radius:14px;overflow:hidden;background:var(--panel)}}figure{{margin:0;min-width:0}}figure+figure{{border-left:1px solid var(--line)}}figcaption{{min-height:58px;padding:11px;font-size:12px}}video,img,.missing{{display:block;width:100%;aspect-ratio:832/480;object-fit:contain;background:#020302}}.missing{{display:grid;place-items:center;color:#777}}.note{{max-width:1050px;margin-top:22px}}@media(max-width:1100px){{.grid{{grid-template-columns:1fr 1fr}}figure+figure{{border-left:0;border-top:1px solid var(--line)}}}}@media(max-width:600px){{.grid{{grid-template-columns:1fr}}}}
</style></head><body><main><p class="eyebrow">VBVR natural-domain transfer · O-32 smoke</p><h1>Natural pixels carry<br>motion and colour.</h1><p><span class="verdict">{html.escape(report["status"])}</span> &nbsp; The abstract video is used only to extract temporal progress; no abstract pixels reach LTX.</p><section class="metrics"><div class="metric"><b>{m["trajectory_median_error_px"]:.2f} px</b>median trajectory error</div><div class="metric"><b>{m["endpoint_error_px"]:.2f} px</b>endpoint error</div><div class="metric"><b>{m["projectile_track_coverage"] * 100:.0f}%</b>ball persistence</div><div class="metric"><b>{m["fixed_guide_iou_to_first_min"]:.3f}</b>minimum fixed-guide IoU</div><div class="metric"><b>{m["ball_colour_median_rgb_error"]:.1f}</b>red RGB error</div><div class="metric"><b>{m["guide_colour_median_rgb_error"]:.1f}</b>blue RGB error</div></section><section class="grid">{cards}</section><p class="note">Candidate: LTX-2.5, strength 0.90, 81 frames at 832×480 and 16 fps. Background variation is diagnostic rather than a rejection rule, so future scenes may contain coherent ambient motion. The earlier Canny/RGBX clip remains shown only as a failure reference.</p></main></body></html>"""
    (gallery / "index.html").write_text(document)


if __name__ == "__main__":
    main()
