#!/usr/bin/env python3
"""Build the 10-family x 5-variant VACE A14B review gallery."""

# HTML and CSS are intentionally kept as readable long literals.
# ruff: noqa: E501

from __future__ import annotations

import html
import json
import subprocess
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "outputs" / "natural-vace-50" / "batch"


def relative(path: Path) -> str:
    """Return a URL path relative to the gallery root."""
    return path.relative_to(OUTPUT).as_posix()


def browser_copy(path: Path) -> Path:
    """Return an H.264 review copy without modifying the provenance-bearing source."""
    output = path.with_name(f"{path.stem}_browser.mp4")
    if not path.is_file():
        return output
    if output.is_file() and output.stat().st_mtime_ns >= path.stat().st_mtime_ns:
        return output
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(path),
            "-map",
            "0:v:0",
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "14",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(output),
        ],
        check=True,
    )
    return output


def video(path: Path, label: str, pending: bool = False) -> str:
    """Render a video panel or an explicit pending state."""
    if path.is_file():
        return (
            f'<div class="media"><span>{html.escape(label)}</span>'
            f'<video controls muted loop playsinline preload="metadata" src="{relative(path)}"></video></div>'
        )
    message = "GPU generation in progress" if pending else "missing"
    return f'<div class="media pending"><span>{html.escape(label)}</span><div>{message}</div></div>'


def image(path: Path, label: str) -> str:
    """Render one natural reference image."""
    return (
        f'<div class="media"><span>{html.escape(label)}</span>'
        f'<img loading="lazy" src="{relative(path)}" alt="{html.escape(label)}"></div>'
    )


def build() -> str:
    """Return the complete gallery document."""
    manifest = json.loads((OUTPUT / "smoke_manifest.json").read_text())
    grouped: dict[str, list[dict[str, object]]] = {}
    for item in manifest["items"]:
        grouped.setdefault(str(item["family"]), []).append(item)

    ready = 0
    cards: list[str] = []
    durations: Counter[str] = Counter()
    for family, items in grouped.items():
        task = str(items[0]["task"])
        family_cards: list[str] = []
        for item in items:
            variant = str(item["variant_id"])
            directory = OUTPUT / family / "00" / "variants" / variant
            candidate = directory / "vace_a14b.mp4"
            ready += int(candidate.is_file())
            detail = f"{item['native_frames']} frames · 16 fps · 512²"
            report_path = directory / "vace_report.json"
            if report_path.is_file():
                report = json.loads(report_path.read_text())
                elapsed = float(report.get("elapsed_seconds", 0.0))
                detail += f" · {elapsed / 60:.1f} min"
                durations[family] += round(elapsed)
            family_cards.append(
                f'<article class="card" data-family="{html.escape(family)}">'
                f'<header><div><p class="eyebrow">{html.escape(family)} · variant</p>'
                f"<h3>{html.escape(variant.replace('_', ' ').title())}</h3></div>"
                f'<div class="card-actions"><p>{html.escape(detail)}</p>'
                '<button class="sync-play" type="button">Play original + candidate</button></div></header>'
                '<div class="triplet">'
                f"{image(directory / 'reference.png', 'Edited natural first frame')}"
                f"{video(browser_copy(directory / 'abstract_ground_truth.mp4'), 'Original VBVR clip · ground truth')}"
                f"{video(candidate, 'Wan2.2 VACE-Fun A14B', pending=True)}"
                "</div></article>"
            )
        cards.append(
            f'<section class="family" data-family="{html.escape(family)}"><div class="family-head">'
            f'<div><p class="eyebrow">{html.escape(family)}</p><h2>{html.escape(task.title())}</h2></div>'
            f"<p>one benchmark item · five appearance variants · byte-identical control</p></div>"
            f"{''.join(family_cards)}</section>"
        )

    family_options = "".join(
        f'<option value="{html.escape(family)}">{html.escape(family)} · {html.escape(str(items[0]["task"]))}</option>'
        for family, items in grouped.items()
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>VACE A14B · 50 natural variants</title><style>
:root{{--bg:#0b0d0b;--panel:#171a16;--line:#353a31;--ink:#f3efe7;--muted:#aaa99f;--accent:#c8ff78;--warn:#ffc66d}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 Inter,system-ui,sans-serif}}
main{{width:min(1540px,calc(100% - 36px));margin:auto;padding:50px 0 90px}}.hero{{display:grid;grid-template-columns:1.4fr .6fr;gap:36px;align-items:end;border-bottom:1px solid var(--line);padding-bottom:34px}}
h1{{font-size:clamp(42px,6vw,80px);line-height:.95;letter-spacing:-.055em;margin:8px 0 18px}}h2{{font-size:30px;letter-spacing:-.035em;margin:2px 0}}h3{{font-size:22px;letter-spacing:-.025em;margin:2px 0}}p{{margin:0;color:var(--muted)}}
.eyebrow{{color:var(--accent);font-size:11px;font-weight:750;letter-spacing:.15em;text-transform:uppercase}}.status{{display:inline-block;border:1px solid #536940;color:var(--accent);padding:9px 14px;border-radius:999px;margin-bottom:14px}}
.warning{{border:1px solid #5b4a2c;background:#211c13;padding:16px;border-radius:12px;color:#dbc9a5}}.toolbar{{position:sticky;top:0;z-index:5;background:rgba(11,13,11,.92);backdrop-filter:blur(10px);padding:14px 0;border-bottom:1px solid var(--line)}}
select{{background:#171a16;color:var(--ink);border:1px solid var(--line);padding:9px 12px;border-radius:9px}}.family{{margin-top:52px}}.family-head{{display:flex;justify-content:space-between;gap:22px;align-items:end;margin-bottom:16px}}
.card{{border:1px solid var(--line);border-radius:15px;background:var(--panel);overflow:hidden;margin-top:16px}}.card header{{display:flex;justify-content:space-between;gap:20px;align-items:end;padding:15px 18px}}
.card-actions{{display:flex;align-items:center;gap:12px}}button{{border:1px solid #536940;border-radius:999px;background:#20271b;color:var(--accent);padding:8px 12px;font:inherit;font-size:12px;cursor:pointer}}button:hover{{background:#2a3423}}button:focus-visible{{outline:2px solid var(--accent);outline-offset:2px}}
.triplet{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));border-top:1px solid var(--line)}}.media+.media{{border-left:1px solid var(--line)}}.media span{{display:block;padding:9px 11px;color:#cecac1;font-size:12px}}
.media img,.media video{{display:block;width:100%;aspect-ratio:1;object-fit:contain;background:#050605}}.pending>div{{aspect-ratio:1;display:grid;place-items:center;background:#070907;color:#767a71}}footer{{margin-top:48px;padding-top:18px;border-top:1px solid var(--line)}}
@media(max-width:850px){{.hero{{grid-template-columns:1fr}}.triplet{{grid-template-columns:1fr}}.media+.media{{border-left:0;border-top:1px solid var(--line)}}.family-head,.card header,.card-actions{{align-items:start;flex-direction:column}}}}
</style></head><body><main><div class="hero"><div><p class="eyebrow">VBVR-Natural · expanded A14B smoke</p><h1>10 families.<br>50 controlled variants.</h1><p>One matched benchmark example per family; five edited natural first frames; identical temporal control within each family.</p></div><div><div class="status">{ready}/50 generated</div><div class="warning"><strong>Collection and interaction are hard gates.</strong><br>The solar-farm clip looked realistic but failed to collect its items. These clips are candidates until the answer-bearing action is verified.</div></div></div>
<div class="toolbar"><label for="family">Show family&nbsp; </label><select id="family"><option value="all">All ten families</option>{family_options}</select></div>
{"".join(cards)}<footer><p>Reference appearance was produced with structure-preserving image edits. Motion comes from the original VBVR ground-truth control. VACE output is a neural re-render and is never assumed correct merely because it looks realistic.</p></footer></main>
<script>
const select=document.querySelector('#family');
select.addEventListener('change',()=>{{document.querySelectorAll('.family').forEach(s=>s.hidden=select.value!=='all'&&s.dataset.family!==select.value)}});
document.querySelectorAll('.sync-play').forEach(button=>button.addEventListener('click',async()=>{{
  const videos=[...button.closest('.card').querySelectorAll('video')];
  videos.forEach(video=>{{video.pause();video.currentTime=0;}});
  await Promise.allSettled(videos.map(video=>video.play()));
}}));
</script></body></html>"""


if __name__ == "__main__":
    (OUTPUT / "index.html").write_text(build())
