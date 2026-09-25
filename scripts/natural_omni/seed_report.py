"""Render the robot-home seed comparison from saved requests and raw Google outputs."""

from __future__ import annotations

import argparse
import html
import json
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

from .client import sha256, write_json
from .report import frame_at
from .smoke import probe


def build(root: Path) -> dict:
    sweep = json.loads((root / "seed-sweep.json").read_text())
    baseline = json.loads(
        (root / "videos/G-12/natural_reference/attempt-04/request.json").read_text()
    )
    for path, key in [
        ("delivery/robot-home-first-frame.png", "approved_image_sha256"),
        ("inputs/G-12/source.mp4", "source_video_sha256"),
        ("prompts/G-12/natural_reference.txt", "prompt_sha256"),
    ]:
        if sha256(root / path) != sweep[key]:
            raise ValueError(f"Pinned seed-sweep input changed: {path}")
    review_path = root / "seed-review.json"
    reviews = json.loads(review_path.read_text()) if review_path.exists() else {}
    cards, results = [], []
    for variant in sweep["variants"]:
        seed = variant["seed"]
        selected = None
        records = []
        for attempt in variant["attempts"]:
            directory = root / f"videos/G-12/natural_reference/attempt-{attempt:02d}"
            request_path = directory / "request.json"
            response_path = directory / "response.json"
            if not request_path.exists():
                continue
            request = json.loads(request_path.read_text())
            if request["generation_config"].pop("seed", None) != seed or request != baseline:
                raise ValueError(f"Seed {seed} request differs beyond the seed: {directory}")
            if not response_path.exists():
                continue
            response = json.loads(response_path.read_text())
            records.append({"attempt": attempt, **response})
            if response["status"] == "completed":
                selected = (directory, response)
        result = {"seed": seed, "attempts": records}
        if selected:
            directory, response = selected
            raw = directory / "raw.mp4"
            checksum = sha256(raw)
            if checksum != response["output_sha256"]:
                raise ValueError(f"Raw video changed for seed {seed}")
            target = root / f"delivery/robot-home-seed-{seed}.mp4"
            validation_path = target.with_suffix(".json")
            validation = json.loads(validation_path.read_text()) if validation_path.exists() else {}
            if validation.get("sha256") != checksum:
                subprocess.run(
                    ["ffmpeg", "-v", "error", "-i", str(raw), "-f", "null", "-"],
                    check=True,
                    capture_output=True,
                )
                validation = {"sha256": checksum, "stream": probe(raw), "full_decode": True}
                write_json(validation_path, validation)
            if not target.exists() or sha256(target) != checksum:
                shutil.copy2(raw, target)
            poster = target.with_suffix(".jpg")
            sheet_path = root / f"review/seed-{seed}-timeline.jpg"
            if not poster.exists() or not sheet_path.exists():
                frame_at(raw, 0).save(poster, quality=95)
                times = [0, 0.875, 1.25, 1.5, 2, 2.375, 3, 3.5, 4.0625, 4.5, 5, 5.9375]
                sheet = Image.new("RGB", (1440, 1170), "white")
                draw = ImageDraw.Draw(sheet)
                for index, time in enumerate(times):
                    time = min(time, validation["stream"]["duration"] - 1 / 24)
                    frame = frame_at(raw, time)
                    # Diagnostic crop only: delivered MP4 retains the full Google frame.
                    frame = frame.crop((280, 0, 1000, 720)).resize((360, 360))
                    x, y = index % 4 * 360, index // 4 * 390
                    sheet.paste(frame, (x, y + 30))
                    draw.text((x + 8, y + 8), f"Seed {seed} | {time:g}s", fill="black")
                sheet_path.parent.mkdir(parents=True, exist_ok=True)
                sheet.save(sheet_path, quality=95)
            review = reviews.get(str(seed), {})
            note = review.get("note", "Generated; visual review pending.")
            relative = str(target.relative_to(root))
            content = (
                f'<video controls playsinline preload="metadata" '
                f'poster="{poster.relative_to(root)}" src="{relative}"></video>'
                f'<p><a href="{relative}">Open video</a> · '
                f'<a href="{sheet_path.relative_to(root)}">Timeline</a></p>'
                f"<p>{html.escape(note)}</p>"
            )
            result.update(
                status="completed",
                video=relative,
                selected_attempt=directory.name,
                **validation,
                review=review,
            )
        else:
            last = records[-1] if records else {}
            state = last.get("status", "queued")
            if state == "request_failed_or_unknown":
                message = "Request failed: " + last.get("error", "Provider error")
            elif state == "queued":
                message = "Queued."
            else:
                message = "Generation is processing."
            content = f'<p class="status">{html.escape(message)}</p>'
            result.update(status=state)
        cards.append(f"<article><h2>Requested seed {seed}</h2>{content}</article>")
        results.append(result)
    document = {
        "scope": sweep["scope"],
        "model": sweep["model"],
        "seed_semantics": sweep["seed_semantics"],
        "variants": results,
    }
    write_json(root / "seed-sweep-results.json", document)
    page = (
        """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Robot cleaning — four seed variants</title>
<style>body{max-width:1440px;
margin:30px auto;
padding:0 20px;
background:#f6f3ee;
color:#252720;
font:16px/1.5 system-ui}
h1{font-size:28px}
h2{font-size:20px}
main{display:grid;
grid-template-columns:1fr 1fr;
gap:20px}
article{background:white;
padding:18px;
border-radius:12px}
video{width:100%;
background:#111}
a{color:#315745}
button,select{padding:7px 12px;
font:inherit;
margin-right:8px}
.status{min-height:200px}
details{margin-top:24px}
details img,details video{max-width:720px;
width:100%}
@media(max-width:780px){main{grid-template-columns:1fr}}
</style>
<h1>Robot cleaning: four seed variants</h1>
<p>Same approved home frame, six-second abstract ground truth and instructions.
Only the requested decoding seed changes.</p>
<p>
<button id="play">Play all generated videos</button>
<button id="restart">Restart</button>
<label>Speed <select id="speed">
<option value="1">1×</option>
<option value="0.5">0.5×</option>
<option value="0.25">0.25×</option>
</select>
</label>
</p>
<main>"""
        + "\n".join(cards)
        + """</main>
<p>These are raw Google outputs. Seed values are recorded in the API requests;

same-seed repeatability has not been tested.
Playback controls do not guarantee frame-exact synchronization.</p>
<details>
<summary>Abstract ground truth</summary>
<video controls playsinline preload="metadata"
src="inputs/G-12/padded.mp4">
</video>
</details>
<details>
<summary>Approved natural first frame</summary>
<img
src="delivery/robot-home-first-frame.png"
alt="Approved robot vacuum, three paper balls and sofa on a tiled floor">
</details>
<p>
<a href="prompts/G-12/natural_reference.txt">Shared video instructions</a> ·
<a href="index.html">Earlier unseeded video</a>
</p>
<script>const videos=[...document.querySelectorAll('main video')];
document.getElementById('play').onclick=()=>{const t=Math.min(...videos.map(v=>v.currentTime));
videos.forEach(v=>{v.currentTime=t;
v.play().catch(()=>{});
});
};
document.getElementById('restart').onclick=()=>videos.forEach(v=>{v.pause();
v.currentTime=0;
});
document.getElementById('speed').onchange=e=>videos.forEach(v=>v.playbackRate=Number(e.target.value));
</script>
</html>"""
    )
    (root / "seed-sweep.html").write_text(page)
    return document


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("outputs/natural-omni-robot-home"))
    args = parser.parse_args()
    report = build(args.root)
    print([(v["seed"], v["status"]) for v in report["variants"]])
