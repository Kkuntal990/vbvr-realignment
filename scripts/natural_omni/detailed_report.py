"""Present the two requested videos separately, with their prompts and source evidence."""

from __future__ import annotations

import argparse
import html
import json
import shutil
import subprocess
from pathlib import Path

from .client import sha256, write_json
from .detailed import ARMS
from .report import contact_sheet, frame_at, latest_complete
from .smoke import probe

LABELS = {
    "abstract_reference": "1 · Abstract first frame + abstract video",
    "natural_reference": "2 · Naturalized first frame + abstract video",
}
TITLES = {
    "G-12": "Robot collection",
    "O-15": "Six billiard bounces",
    "O-17": "Overlapping stage lights",
    "O-18": "Glass refraction",
    "O-39": "Corn-maze route",
}


def build(root: Path) -> None:
    """Build a portable page and verify that both arms use the identical source bytes."""
    manifest = json.loads((root / "manifest.json").read_text())
    presentation = manifest.get("presentation", {})
    titles = {**TITLES, **presentation.get("titles", {})}
    eyebrow = html.escape(presentation.get("eyebrow", "Google API · Detailed event prompts"))
    image_models = html.escape(presentation.get("image_models", "Gemini 3 Pro Image"))
    references = json.loads((root / "reference_review.json").read_text())
    reviews = (
        json.loads((root / "video_review.json").read_text())
        if (root / "video_review.json").exists()
        else {}
    )
    cards_by_family, records = [], []
    (root / "delivery").mkdir(exist_ok=True)
    for item in manifest["families"]:
        family = item["family"]
        source = root / "inputs" / family / "source.mp4"
        source_hash = sha256(root / "inputs" / family / "padded.mp4")
        duration = item["source"]["stream"]["duration"]
        source_final = root / "inputs" / family / "final.jpg"
        frame_at(source, duration - 1 / 16).save(source_final, quality=92)
        rows, cards = [("Abstract source", source)], []
        for arm in ARMS:
            directory = latest_complete(root / "videos" / family / arm)
            if directory is None:
                status = "Generation pending."
                attempts = sorted((root / "videos" / family / arm).glob("*/response.json"))
                if attempts:
                    last = json.loads(attempts[-1].read_text())
                    if last.get("error"):
                        status = "Generation failed: " + last["error"]
                cards.append(
                    f"<article><h3>{LABELS[arm]}</h3><p>{html.escape(status)}</p></article>"
                )
                continue
            video = directory / "raw.mp4"
            request = json.loads((directory / "request.json").read_text())
            supplied_video = next(p for p in request["input"] if p["type"] == "video")
            if supplied_video["sha256"] != source_hash:
                raise ValueError(f"The motion source changed for {family}/{arm}")
            if sum(p["type"] == "image" for p in request["input"]) != 1:
                raise ValueError("Expected exactly one reference image")
            expected_reference = (
                root / "inputs" / family / "abstract_reference.png"
                if arm == "abstract_reference"
                else directory / "reference.png"
            )
            supplied_image = next(p for p in request["input"] if p["type"] == "image")
            if supplied_image["sha256"] != sha256(expected_reference):
                raise ValueError(f"Reference mismatch for {family}/{arm}")
            subprocess.run(
                ["ffmpeg", "-v", "error", "-i", str(video), "-f", "null", "-"],
                check=True,
                capture_output=True,
            )
            stream = probe(video)
            target = root / "delivery" / f"{family}-{arm}.mp4"
            shutil.copy2(video, target)
            if sha256(target) != sha256(video):
                raise ValueError("Delivery copy mismatch")
            poster = directory / "poster.jpg"
            frame_at(video, 0).save(poster, quality=90)
            review = reviews.get(family, {}).get(arm, {})
            note = review.get("note", "Not yet reviewed for task fidelity.")
            decision = review.get("decision", "unreviewed")
            record = {
                "family": family,
                "arm": arm,
                "file": str(target.relative_to(root)),
                "output_sha256": sha256(video),
                "source_video_sha256": source_hash,
                "reference_sha256": supplied_image["sha256"],
                "stream": stream,
                "duration_delta_s": stream["duration"] - duration,
                "full_decode": True,
                "decision": decision,
                "note": note,
            }
            records.append(record)
            rows.append(
                ("1 abstract reference" if arm == ARMS[0] else "2 natural reference", video)
            )
            prompt = next(p["text"] for p in request["input"] if p["type"] == "text")
            reference_path = (
                f"inputs/{family}/first.png" if arm == ARMS[0] else references[family]["path"]
            )
            cards.append(f'''<article><h3>{LABELS[arm]}</h3>
<video controls muted playsinline preload="metadata" src="{target.relative_to(root).as_posix()}"
poster="{poster.relative_to(root).as_posix()}"></video>
<p class="meta">{stream["width"]}×{stream["height"]} · {stream["fps"]:g} fps ·
{stream["duration"]:.3f}s ·
<a href="{target.relative_to(root).as_posix()}" download>Download MP4</a></p>
<p class="verdict">{html.escape(decision)}</p><p>{html.escape(note)}</p>
<details><summary>First-frame reference supplied to Google</summary>
<img loading="lazy" src="{html.escape(reference_path)}" alt="{family} {arm} reference"></details>
<details><summary>Exact video prompt</summary>
<pre>{html.escape(prompt)}</pre></details></article>''')
        sheet = root / "review" / f"{family}-both.jpg"
        if not sheet.exists() or sheet.stat().st_mtime < max(p.stat().st_mtime for _, p in rows):
            contact_sheet(rows, duration, sheet)
        cards_by_family.append(f'''<section id="{family}"><p class="eyebrow">{family}</p>
<h2>{html.escape(titles[family])}</h2><div class="pair">{"".join(cards)}</div>
<details><summary>Inspect the abstract source and required final picture</summary>
<div class="pair evidence"><video controls muted playsinline preload="metadata"
src="inputs/{family}/source.mp4"></video><img src="inputs/{family}/final.jpg"
alt="Final abstract task state for {family}"></div>
<p>The final frame was inspected to write the prompt;
it was not supplied as a third model input.</p>
</details><details><summary>Source and outputs at four common timestamps</summary>
<a href="review/{family}-both.jpg"><img loading="lazy" src="review/{family}-both.jpg"
alt="Temporal comparison for {family}"></a></details></section>''')
    write_json(root / "diagnostics.json", records)
    nav = "".join(f'<a href="#{f}">{f}</a>' for f in TITLES)
    document = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>VBVR · Two reference approaches</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#f4f1e9;color:#21332b;
font:16px/1.5 system-ui,sans-serif}}main{{max-width:1440px;margin:auto;padding:36px 24px}}
header{{max-width:1000px;margin-bottom:40px}}h1{{font-size:clamp(32px,4vw,54px);
letter-spacing:-.035em;line-height:1.1}}h2{{font-size:30px;margin:5px 0 20px}}
h3{{font-size:17px;margin:0 0 12px}}a{{color:#1e654d}}p{{margin:10px 0}}
.eyebrow{{font-size:12px;text-transform:uppercase;letter-spacing:.12em;color:#617065}}
nav{{display:flex;gap:16px;flex-wrap:wrap;margin-top:24px}}nav a{{padding:7px 18px;
border:1px solid #bccbbf;border-radius:25px;background:white;text-decoration:none}}
section{{border-top:1px solid #c9d0c6;padding:28px 0 36px}}.pair{{display:grid;
grid-template-columns:repeat(2,minmax(0,1fr));gap:20px}}article{{background:white;
border:1px solid #d6ddd3;border-radius:12px;padding:18px;min-width:0}}
video{{display:block;width:100%;aspect-ratio:16/9;background:black;border-radius:6px}}
img{{max-width:100%;height:auto;border-radius:6px}}.meta{{font-size:13px;color:#5f6a60}}
.verdict{{font-size:12px;color:#885730;text-transform:uppercase;font-weight:700}}
details{{margin-top:16px}}summary{{cursor:pointer;color:#295f48}}
details img{{margin-top:12px;max-height:700px}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;
font:13px/1.55 ui-monospace,monospace;background:#f6f7f3;padding:14px;border-radius:6px}}
.evidence{{max-width:900px;margin-top:18px;align-items:start}}.evidence video{{aspect-ratio:1}}
.notice{{background:#e8dfca;border-left:3px solid #947348;padding:12px 16px}}
footer{{font-size:13px;color:#59675d}}@media(max-width:850px){{.pair{{grid-template-columns:1fr}}
main{{padding:24px 14px}}h3{{font-size:15px}}}}
</style></head><body><main><header><p class="eyebrow">{eyebrow}</p>
<h1>Two references.<br>One abstract motion source.</h1>
<p>{len(records)} separate videos across five examples. Both versions receive the identical
abstract video and one first-frame image. Version 1 uses the original abstract frame;
version 2 uses its naturalized image edit. Each prompt defines the initial arrangement,
intermediate events and required final picture.</p>
<p class="notice">These are diagnostic outputs. Review notes describe observed errors;
clear-looking or realistic video is not evidence of task correctness.</p>
<p>Spotlight example: original red/coral → teal colors are preserved using a programmed
stage-projection effect. This is not ordinary additive mixing of red spotlights.</p>
<nav>{nav}</nav></header>{"".join(cards_by_family)}<footer>
<p>{image_models} → Gemini Omni 1.1 Flash. Full abstract clips retain their original
timing before upload. Generated clips are shown at the API's native timing;
no video was retimed to repair an incorrect action.</p>
<p><a href="manifest.json">Source provenance</a> ·
<a href="diagnostics.json">Input checks, decode results and reviews</a> ·
<a href="reference_review.json">Image reviews</a></p>
<p>Prompting references:
<a href="https://ai.google.dev/gemini-api/docs/omni">Google Omni guide</a> ·
<a href="https://cloud.google.com/blog/products/ai-machine-learning/ultimate-prompting-guide-for-veo-3-1">
Google video-prompt examples</a> ·
<a href="https://arxiv.org/abs/2608.05049">OmniEdit-Bench</a>.</p>
</footer></main></body></html>"""
    (root / "index.html").write_text(document)
    print(f"Gallery: {root / 'index.html'} ({len(records)}/10 videos)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("outputs/natural-omni-detailed"))
    build(parser.parse_args().root.resolve())
