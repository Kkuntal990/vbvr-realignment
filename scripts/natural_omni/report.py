"""Build a portable local video gallery and native-timing diagnostic contact sheets."""

from __future__ import annotations

import argparse
import html
import io
import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .client import sha256, write_json
from .smoke import probe

ARM_NAMES = {
    "A": "Abstract video + edited first frame",
    "C": "Arm C video + edited first frame",
    "C0": "Arm C video only",
}


def latest_complete(directory: Path) -> Path | None:
    """Choose the latest successful attempt and verify the saved result's checksum."""
    for path in sorted(directory.glob("attempt-*/response.json"), reverse=True):
        record = json.loads(path.read_text())
        output = path.parent / ("raw.mp4" if record["kind"] == "video" else "raw.jpg")
        if record["status"] == "completed" and output.is_file():
            if sha256(output) != record["output_sha256"]:
                raise ValueError(f"Output changed after generation: {output}")
            return path.parent
    return None


def frame_at(video: Path, timestamp: float) -> Image.Image:
    """Decode the frame at an absolute source-clock time, without retiming."""
    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-ss",
            f"{timestamp:.6f}",
            "-i",
            str(video),
            "-frames:v",
            "1",
            "-f",
            "image2pipe",
            "-vcodec",
            "png",
            "-threads",
            "1",
            "-",
        ]
    )
    return Image.open(io.BytesIO(raw)).convert("RGB")


def contact_sheet(rows: list[tuple[str, Path]], duration: float, destination: Path) -> None:
    """Show both sources and outputs at four shared timestamps, including the endpoint."""
    times = [0, duration / 3, 2 * duration / 3, max(0, duration - 1 / 16)]
    cell_w, cell_h = 400, 270
    sheet = Image.new("RGB", (cell_w * 4, cell_h * len(rows)), "#f6f3ed")
    draw = ImageDraw.Draw(sheet)
    for y, (label, path) in enumerate(rows):
        facts = probe(path)
        for x, timestamp in enumerate(times):
            t = min(timestamp, facts["duration"] - 1 / facts["fps"])
            frame = frame_at(path, t)
            frame.thumbnail((cell_w - 8, cell_h - 34))
            sheet.paste(frame, (x * cell_w + (cell_w - frame.width) // 2, y * cell_h + 30))
            draw.text((x * cell_w + 10, y * cell_h + 9), f"{label} | {t:.3f}s", fill="#202020")
    destination.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(destination, quality=92)


def comparison_video(root: Path, family: str, videos: list[Path]) -> Path:
    """Create a labeled three-column viewing copy without cropping or retiming outputs."""
    destination = root / "comparisons" / f"{family}.mp4"
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and destination.stat().st_mtime > max(
        p.stat().st_mtime for p in videos
    ):
        return destination
    header = Image.new("RGB", (1920, 64), "#202e2a")
    draw = ImageDraw.Draw(header)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 22)
    except OSError:
        font = ImageFont.load_default(size=22)
    for index, arm in enumerate(ARM_NAMES):
        draw.text(
            (index * 640 + 16, 9), f"{family} · {arm} · {ARM_NAMES[arm]}", fill="white", font=font
        )
    draw.text(
        (16, 38),
        "DIAGNOSTIC CANDIDATES — task fidelity is not certified",
        fill="#d9c49c",
        font=font,
    )
    header_path = destination.with_suffix(".png")
    header.save(header_path)
    command = ["ffmpeg", "-y", "-v", "error"]
    for video in videos:
        command += ["-i", str(video)]
    command += ["-loop", "1", "-framerate", "24", "-i", str(header_path)]
    filters = ";".join(f"[{i}:v]scale=640:360,setsar=1[v{i}]" for i in range(3))
    filters += ";[v0][v1][v2]hstack=inputs=3:shortest=1[row];"
    filters += "[3:v][row]vstack=inputs=2:shortest=1[out]"
    command += [
        "-filter_complex",
        filters,
        "-map",
        "[out]",
        "-an",
        "-c:v",
        "libx264",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(destination),
    ]
    subprocess.run(command, check=True, capture_output=True)
    return destination


def build(root: Path) -> None:
    """Render all available successful outputs, keeping missing arms and review gaps visible."""
    manifest = json.loads((root / "manifest.json").read_text())
    review_path = root / "video_review.json"
    reviews = json.loads(review_path.read_text()) if review_path.exists() else {}
    reference_reviews = json.loads((root / "reference_review.json").read_text())
    sections, diagnostics = [], []
    completed = 0
    for item in manifest["families"]:
        family = item["family"]
        duration = item["sources"]["A"]["stream"]["duration"]
        rows = [
            ("Abstract source", root / "inputs" / family / "A/source.mp4"),
            ("Arm C source", root / "inputs" / family / "C/source.mp4"),
        ]
        cards = []
        for arm, name in ARM_NAMES.items():
            directory = latest_complete(root / "videos" / family / arm)
            if directory is None:
                cards.append(
                    f"<article><h3>{arm} · {name}</h3><p>No completed output.</p></article>"
                )
                continue
            completed += 1
            source_arm = "A" if arm == "A" else "C"
            source_facts = item["sources"][source_arm]["stream"]
            video = directory / "raw.mp4"
            facts = probe(video)
            # Decode the entire stream; ffprobe metadata alone does not establish playability.
            subprocess.run(
                ["ffmpeg", "-v", "error", "-i", str(video), "-f", "null", "-"],
                check=True,
                capture_output=True,
            )
            difference = facts["duration"] - source_facts["duration"]
            timing = abs(difference) <= max(1 / source_facts["fps"], 1 / facts["fps"])
            entry = {
                "family": family,
                "arm": arm,
                "output": str(video.relative_to(root)),
                "output_sha256": sha256(video),
                "stream": facts,
                "full_decode": True,
                "source_duration": source_facts["duration"],
                "duration_delta_s": difference,
                "duration_within_one_frame": timing,
                "semantic_decision": "unreviewed",
                **reviews.get(family, {}).get(arm, {}),
            }
            diagnostics.append(entry)
            rows.append((arm, video))
            poster = directory / "poster.jpg"
            frame_at(video, 0).save(poster, quality=88)
            rel = video.relative_to(root).as_posix()
            poster_rel = poster.relative_to(root).as_posix()
            note = html.escape(entry.get("note", "Awaiting semantic review."))
            status = html.escape(entry["semantic_decision"])
            request = json.loads((directory / "request.json").read_text())
            prompt = html.escape(next(p["text"] for p in request["input"] if p["type"] == "text"))
            ref = ""
            if arm != "C0":
                ref_review = reference_reviews[family][source_arm]
                ref = (
                    f"<details><summary>Edited first frame · {ref_review['decision']}</summary>"
                    f'<img loading="lazy" src="{html.escape(ref_review["path"])}" '
                    f'alt="{family} {arm} edited first frame">'
                    f"<p>{html.escape(ref_review['note'])}</p></details>"
                )
            cards.append(f'''<article><h3>{arm} · {name}</h3>
<video controls muted playsinline preload="metadata" poster="{poster_rel}" src="{rel}"></video>
<div class="meta">{facts["width"]}×{facts["height"]} · {facts["fps"]:g} fps ·
{facts["duration"]:.3f}s · Δ duration {difference:+.3f}s</div>
<p class="verdict">{status}</p><p>{note}</p>
<a href="{rel}" download>Download MP4</a>{ref}
<details><summary>Video edit prompt</summary><p class="prompt">{prompt}</p></details></article>''')
        sheet = root / "contact-sheets" / f"{family}.jpg"
        if not sheet.exists() or sheet.stat().st_mtime < max(p.stat().st_mtime for _, p in rows):
            contact_sheet(rows, duration, sheet)
        comparison = ""
        if len(rows) == 5:
            comparison_path = comparison_video(root, family, [p for _, p in rows[2:]])
            rel_comparison = comparison_path.relative_to(root).as_posix()
            comparison = (
                f'<p><a href="{rel_comparison}">Open three-way comparison MP4</a>'
                f' · <a href="{rel_comparison}" download>Download comparison</a></p>'
            )
        source_cards = "".join(
            f'<article><h3>{label}</h3><video controls muted playsinline preload="metadata" '
            f'src="inputs/{family}/{arm}/source.mp4"></video></article>'
            for arm, label in [("A", "Abstract source"), ("C", "Existing Arm C source")]
        )
        sections.append(f'''<section id="{family}" data-duration="{duration}">
<div class="section-head"><div class="eyebrow">{family} / {item["variant"]}</div>
<h2>{item["label"]}</h2><p>Matched task parameters · source {duration:g}s at 16 fps.</p></div>
<div class="transport"><button data-action="play">Play all from start</button>
<button data-action="pause">Pause all</button><label>Time
<input aria-label="{family} shared timeline" type="range" min="0" max="{duration}"
step="0.041667" value="0"></label><output>0.00s</output></div>
<div class="grid">{"".join(cards)}</div>{comparison}
<details><summary>Compare with the two source videos</summary>
<div class="sources">{source_cards}</div>
<p>A and C have different framing; each receives its own aligned image edit.
C versus C0 isolates the addition of C's reference image.</p></details>
<details><summary>Four-timestamp contact sheet</summary>
<a href="contact-sheets/{family}.jpg"><img loading="lazy" src="contact-sheets/{family}.jpg"
alt="Sources and outputs at four timestamps for {family}"></a></details></section>''')
    write_json(root / "diagnostics.json", diagnostics)
    nav = "".join(f'<a href="#{i["family"]}">{i["family"]}</a>' for i in manifest["families"])
    document = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>VBVR → Natural · Google Omni smoke</title><style>
:root{{color-scheme:light;--ink:#202e2a;--muted:#5c6963;--paper:#f3f0e9;--line:#d7ded5}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--paper);color:var(--ink);
font:16px/1.5 system-ui,-apple-system,sans-serif}}
main{{max-width:1600px;margin:auto;padding:40px 28px}}
header{{max-width:1000px;margin:16px 0 36px}}h1{{font-size:clamp(32px,4vw,56px);line-height:1.12;
letter-spacing:-.04em;margin:16px 0}}h2{{font-size:30px;margin:4px 0}}
h3{{font-size:16px;margin:0 0 12px}}
p{{margin:10px 0}}a{{color:#176252}}nav{{display:flex;gap:10px;flex-wrap:wrap;margin:24px 0}}
nav a{{background:#fff;border:1px solid var(--line);border-radius:30px;
padding:8px 18px;text-decoration:none}}
.eyebrow{{font-size:12px;letter-spacing:.12em;text-transform:uppercase;font-weight:700;color:var(--muted)}}
.notice{{background:#e7dfcd;border-left:3px solid #9f7840;padding:14px 18px}}
section{{scroll-margin-top:18px;border-top:1px solid var(--line);padding:32px 0 40px}}
.grid{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}}
article{{background:#fff;border:1px solid var(--line);border-radius:12px;padding:16px;min-width:0}}
video{{display:block;width:100%;aspect-ratio:16/9;background:#101512;border-radius:6px}}
.sources video{{aspect-ratio:1}}
.sources{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));
gap:16px;max-width:850px;margin:16px 0}}.meta{{font-size:12px;color:var(--muted);margin-top:9px}}
.verdict{{font-size:12px;font-weight:700;text-transform:uppercase;color:#87552c}}
details{{margin-top:16px}}summary{{cursor:pointer;color:#315a4a}}img{{max-width:100%;height:auto;
margin-top:12px;border-radius:6px}}.prompt{{font-size:13px;white-space:pre-wrap}}
.transport{{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:20px 0}}
button{{border:1px solid #597664;background:#fff;padding:9px 15px;border-radius:7px;cursor:pointer;
font:inherit;color:var(--ink)}}button:first-child{{background:#245843;color:#fff}}
label{{display:flex;gap:10px;align-items:center}}input{{width:200px;accent-color:#245843}}
output{{font-variant-numeric:tabular-nums;font-size:13px}}footer{{color:var(--muted);font-size:13px}}
@media(max-width:950px){{.grid{{grid-template-columns:1fr}}main{{padding:24px 16px}}
.sources{{grid-template-columns:1fr}}video{{max-height:70vh}}}}
</style></head><body><main><header>
<div class="eyebrow">VBVR / Google API experiment / 4 Sep 2026</div>
<h1>Abstract reasoning,<br>natural scenes.</h1>
<p>{completed} generated videos across five smoke families. Compare the abstract-first workflow,
the Arm C-first workflow, and Arm C without a reference.</p>
<p class="notice">Diagnostic outputs. Photographic appearance does not establish task fidelity.
Read the per-video observations before treating any clip as a valid test item.</p>
<p>First-frame edits: <strong>Gemini 3 Pro Image</strong> · Video edits:
<strong>Gemini Omni 1.1 Flash</strong>. All generations used the configured Google API.</p>
<nav>{nav}</nav></header>{"".join(sections)}<footer>
<p>Full generated MP4s are shown, including their black side bars.
Inputs were padded without cropping or retiming. Shared playback uses absolute seconds
and is a viewing aid, not frame-exact evaluation.</p>
<p><a href="manifest.json">Input provenance</a> ·
<a href="diagnostics.json">Decode and timing checks</a>
· <a href="reference_review.json">First-frame reviews</a> ·
<a href="ledger.json">Request reservations (not billed cost)</a></p></footer></main>
<script>
document.querySelectorAll('section').forEach(section=>{{
  const videos=[...section.querySelectorAll('video')], slider=section.querySelector('input'),
        output=section.querySelector('output');
  section.querySelector('[data-action="play"]').onclick=async()=>{{
    videos.forEach(v=>{{v.pause();v.currentTime=0;}});slider.value=0;
    const results=await Promise.allSettled(videos.map(v=>v.play()));
    if(results.some(r=>r.status==='rejected')) output.textContent='Use video controls to play';
  }};
  section.querySelector('[data-action="pause"]').onclick=()=>videos.forEach(v=>v.pause());
  slider.oninput=()=>{{const t=Number(slider.value);videos.forEach(v=>{{v.pause();
    v.currentTime=Math.min(t,Number.isFinite(v.duration)?v.duration:t);}});output.textContent=t.toFixed(2)+'s';}};
  videos[0]?.addEventListener('timeupdate',()=>{{if(!videos[0].paused){{
    slider.value=videos[0].currentTime;output.textContent=videos[0].currentTime.toFixed(2)+'s';}}}});
}});
</script></body></html>"""
    (root / "index.html").write_text(document)
    print(f"Gallery: {root / 'index.html'} ({completed}/15 videos)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("outputs/natural-omni-smoke"))
    build(parser.parse_args().root.resolve())
