"""Read-only request reporting and byte-preserving video delivery for the25-variant run."""

from __future__ import annotations

import argparse
import html
import json
import math
import shutil
import subprocess
from pathlib import Path

import cv2
from PIL import Image, ImageDraw, ImageFont

from .client import sha256, write_json
from .new_families import DEFAULT_ROOT, load
from .smoke import probe

TIMES = {
    "G-21": [0, 0.5, 1.1, 1.4, 1.6, 1.8, 2.1, 3.4, 3.9],
    "O-24": [0, 0.8, 1, 1.2, 1.4, 1.8, 2, 3.5, 6.53],
    "O-45": [0, 0.4, 0.6, 1, 1.4, 1.8, 2, 2.2, 2.4],
    "O-55": [0, 0.4, 0.6, 1, 1.5, 2, 2.5, 3, 3.4],
    "O-62": [0, 0.3, 0.6, 1, 1.6, 2.33, 2.4, 2.533, 2.93],
}


def read(path: Path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def inspect(root: Path, family: str, variant: str, attempt: int):
    directory = root / "videos" / family / variant / f"attempt-{attempt:02d}"
    response = read(directory / "response.json", {})
    if response.get("status") != "completed":
        return None
    video = directory / "raw.mp4"
    assert sha256(video) == response["output_sha256"]
    qa = directory / "qa"
    qa.mkdir(exist_ok=True)
    prior = read(qa / "verification.json")
    if prior and prior["sha256"] == sha256(video):
        return prior
    subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(video), "-f", "null", "-"],
        capture_output=True,
        check=True,
    )
    stream = probe(video)
    cap = cv2.VideoCapture(str(video))
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)))
    cap.release()
    assert len(frames) == stream["frames"]
    manifest = load(root)
    item = next(i for i in manifest["families"] if i["family"] == family)
    box = item["source"]["box"]
    crop = (box["x"], box["y"], box["x"] + box["width"], box["y"] + box["height"])
    times = [t for t in TIMES[family] if t < stream["duration"]]
    final_time = (len(frames) - 1) / stream["fps"]
    if not any(round(t * stream["fps"]) == len(frames) - 1 for t in times):
        times.append(final_time)
    frames[-1].save(qa / "final-frame.png")
    write_json(
        qa / "final-frame-verification.json",
        {
            "frame_index": len(frames) - 1,
            "time_seconds": final_time,
            "video_sha256": sha256(video),
            "image_sha256": sha256(qa / "final-frame.png"),
            "manual_review": "pending",
        },
    )
    canvas = Image.new("RGB", (3 * 360, math.ceil(len(times) / 3) * 390), "#eee")
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 18)
    for i, t in enumerate(times):
        idx = min(round(t * stream["fps"]), len(frames) - 1)
        im = frames[idx]
        im.save(qa / f"frame-{t:06.3f}.png")
        im = im.crop(crop)
        im.thumbnail((360, 360))
        x = i % 3 * 360
        y = i // 3 * 390
        canvas.paste(im, (x + (360 - im.width) // 2, y + 30 + (360 - im.height) // 2))
        draw.text((x + 8, y + 5), f"{idx / stream['fps']:.3f}s", font=font, fill="black")
    canvas.save(qa / "timeline.jpg", quality=96)
    delivery = root / "delivery" / family / f"{variant}-attempt-{attempt:02d}.mp4"
    delivery.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(video, delivery)
    assert sha256(delivery) == sha256(video)
    record = {
        "family": family,
        "variant": variant,
        "attempt": attempt,
        "stream": stream,
        "source_duration": item["source"]["stream"]["duration"],
        "duration_delta": stream["duration"] - item["source"]["stream"]["duration"],
        "full_ffmpeg_decode": "passed",
        "all_frames_decoded": len(frames),
        "raw_delivery_byte_identical": True,
        "sha256": sha256(video),
        "delivery": str(delivery.relative_to(root)),
        "sample_times_seconds": times,
        "manual_review": "pending",
    }
    write_json(qa / "verification.json", record)
    return record


def report(root: Path):
    manifest = load(root)
    records = []
    sections = []
    for item in manifest["families"]:
        family = item["family"]
        section = [
            f'<h2 id="{family}">{family} · {html.escape(item["task"])}</h2>',
            '<div class="source"><h3>Complete abstract source</h3>',
            f'<video controls muted playsinline preload="metadata" '
            f'src="inputs/{family}/padded.mp4"></video>',
            "<p>" + html.escape(item["action_constraints"]) + '</p></div><div class="grid">',
        ]
        if manifest.get("previous_run"):
            previous = html.escape(Path(manifest["previous_run"]).name, quote=True)
            section.insert(
                1,
                f'<p><a href="../{previous}/#{family}">Compare previous family variants</a></p>',
            )
        for setting in item["variants"]:
            variant = setting["variant"]
            row = {"family": family, "variant": variant, "images": [], "videos": []}
            name = setting.get("display_name", variant.replace("_", " "))
            section.append("<article><h3>" + html.escape(name) + "</h3>")
            for stage in ["images", "videos"]:
                for p in sorted((root / stage / family / variant).glob("*/response.json")):
                    response = read(p, {})
                    row[stage].append({"attempt": p.parent.name, **response})
            selected = read(root / "reference-review" / family / f"{variant}.json")
            row["reference_review"] = selected
            image_path = root / selected["path"] if selected else None
            if not image_path:
                candidates = sorted((root / "images" / family / variant).glob("*/image.png"))
                image_path = candidates[-1] if candidates else None
            if image_path:
                path = html.escape(str(image_path.relative_to(root)), quote=True)
                section.append(
                    f'<details><summary>Natural opening</summary><img src="{path}" '
                    f'alt="{family} {variant} natural opening"></details>'
                )
            completed = []
            for video in row["videos"]:
                if video.get("status") == "completed":
                    qa = root / "videos" / family / variant / video["attempt"] / "qa"
                    check = read(qa / "verification.json")
                    if check:
                        row["verification"] = check
                        row["review"] = read(qa / "review.json", {"decision": "pending"})
                        completed.append(check)
            if completed:
                check = completed[-1]
                path = html.escape(check["delivery"], quote=True)
                section.append(
                    f'<video controls muted playsinline preload="metadata" '
                    f'src="{path}"></video><p><a href="{path}">Download MP4</a></p>'
                )
                qa_path = f"videos/{family}/{variant}/attempt-{check['attempt']:02d}/qa"
                section.append(
                    f'<p><a href="{qa_path}/timeline.jpg">Event frames and ending</a></p>'
                )
                if len(completed) > 1:
                    section.append("<details><summary>Earlier completed attempts</summary>")
                    for prior in completed[:-1]:
                        path = html.escape(prior["delivery"], quote=True)
                        section.append(f'<p><a href="{path}">Attempt {prior["attempt"]}</a></p>')
                    section.append("</details>")
                review = row["review"]
                section.append(
                    '<p class="note">Review: ' + html.escape(review["decision"]) + "</p>"
                )
                if review.get("observations"):
                    section.append("<details><summary>Observed behavior</summary><ul>")
                    section.extend(
                        "<li>" + html.escape(o) + "</li>" for o in review["observations"]
                    )
                    section.append("</ul></details>")
            else:
                latest = (
                    row["videos"][-1]
                    if row["videos"]
                    else row["images"][-1]
                    if row["images"]
                    else {}
                )
                section.append(
                    '<p class="note">' + html.escape(latest.get("status", "not submitted")) + "</p>"
                )
                if latest.get("error"):
                    section.append("<p>" + html.escape(latest["error"]) + "</p>")
            section.append(
                f"<details><summary>Exact prompts and attempts</summary><p>"
                f'<a href="prompts/{family}/{variant}/image.txt">Image prompt</a> · '
                f'<a href="prompts/{family}/{variant}/video.txt">Video prompt</a></p>'
            )
            for stage in ["images", "videos"]:
                for attempt in row[stage]:
                    label = f"{stage}/{attempt['attempt']}: {attempt['status']}"
                    path = f"{stage}/{family}/{variant}/{attempt['attempt']}/request.json"
                    section.append(f'<p><a href="{path}">' + html.escape(label) + "</a></p>")
            section.append("</details></article>")
            records.append(row)
        section.append("</div>")
        sections.extend(section)
    image_count = sum(any(a.get("status") == "completed" for a in r["images"]) for r in records)
    video_count = sum("verification" in r for r in records)
    reference_count = sum(bool(r["reference_review"]) for r in records)
    title = html.escape(manifest.get("run_title", "Five new families · 25 natural settings"))
    heading = (
        f"<h1>{title}</h1><p>{image_count}/25 image requests "
        f"completed; {reference_count}/25 references reviewed for diagnostic video; "
        f"{video_count}/25 videos delivered after decoding. Refresh for updates.</p>"
    )
    if (root / "delivery/natural-25-variants.zip").exists():
        document = html.escape(
            manifest.get("results_document", "natural-omni-new-families-v1-results.md"),
            quote=True,
        )
        summary = html.escape(manifest.get("review_summary", "Read the per-video observations."))
        heading += (
            '<p><a href="delivery/natural-25-variants.zip">Download 25 natural videos, '
            "source clips, references and prompts (ZIP)</a> · "
            f'<a href="../../docs/{document}">Results report</a></p><p>{summary}</p>'
        )
    page = (
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" '
        'content="width=device-width, initial-scale=1"><title>25 natural variants</title><style>'
        "body{font:16px system-ui;max-width:1500px;margin:35px auto;padding:0 24px;"
        "background:#f5f4ef;color:#222;line-height:1.55}a{color:#15586f}h1{font-size:30px}"
        ".grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px}"
        "article{background:#fff;padding:18px;border:1px solid #ddd;border-radius:10px}"
        "video,img{width:100%;background:#111}.source{max-width:750px;margin:25px 0}"
        "summary{cursor:pointer;font-weight:600}details{margin:14px 0}.note{font-size:14px}"
        "nav{padding:15px 0;position:sticky;top:0;background:#f5f4ef}"
        "@media(max-width:850px){.grid{grid-template-columns:1fr}}"
        "</style>" + heading + "<p>Every video uses its fresh Google natural image with the "
        "complete abstract video as the primary edit source. Model completion does not "
        "certify task correctness; review notes retain errors. Each setting shows its latest "
        "decoded completion; earlier attempts remain linked.</p><nav>"
        + " · ".join(f'<a href="#{i["family"]}">{i["family"]}</a>' for i in manifest["families"])
        + ' · <a href="../../docs/natural-omni-history/index.html">Family histories</a></nav>'
        + "".join(sections)
        + "</html>"
    )
    (root / "index.html").write_text(page)
    result = {
        "scope": "25 natural variants in five new families",
        "image_count": image_count,
        "reference_count": reference_count,
        "video_count": video_count,
        "items": records,
    }
    write_json(root / "results.json", result)
    print(
        json.dumps(
            {"images": image_count, "videos": video_count, "gallery": str(root / "index.html")}
        )
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["report", "inspect"])
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--family")
    parser.add_argument("--variant")
    parser.add_argument("--attempt", type=int, default=1)
    args = parser.parse_args()
    if args.command == "report":
        report(args.root)
    else:
        print(json.dumps(inspect(args.root, args.family, args.variant, args.attempt)))


if __name__ == "__main__":
    main()
