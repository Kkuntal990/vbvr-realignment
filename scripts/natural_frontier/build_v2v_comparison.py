#!/usr/bin/env python3
"""Build a review page that clearly separates inputs, historical clips and new outputs."""

from __future__ import annotations

import argparse
import html
import json
import shutil
import subprocess
from pathlib import Path

PROVIDERS = {
    "cosmos3": ("Cosmos 3 Nano — full-video transfer", "vision.mp4"),
    "aleph2": ("Aleph 2.0 — full-video edit", "output.mp4"),
    "kling3_omni": ("Kling 3.0 Omni — full-video edit", "output.mp4"),
}


def video(path: Path, root: Path, label: str) -> str:
    """Only create a player when the file is real and decodable."""
    if not path.is_file():
        return f"<figure><figcaption>{html.escape(label)}</figcaption><p>Not generated</p></figure>"
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_name,pix_fmt,width,height,nb_frames",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    streams = json.loads(result.stdout)["streams"]
    if not streams:
        raise ValueError(f"No video stream in {path}")
    if streams[0]["codec_name"] != "h264" or streams[0]["pix_fmt"] != "yuv420p":
        raise ValueError(f"Make a browser H.264/yuv420p copy first: {path}")
    relative = html.escape(path.relative_to(root).as_posix(), quote=True)
    return (
        f"<figure><figcaption>{html.escape(label)}</figcaption>"
        f'<video controls muted loop playsinline preload="metadata" src="{relative}"></video>'
        "</figure>"
    )


def build(root: Path, vace_root: Path | None = None) -> Path:
    """Render all five families with explicit pending and unreviewed statuses."""
    manifest = json.loads((root / "comparison_manifest.json").read_text())
    sections = []
    completed = 0
    for item in manifest["items"]:
        family = item["family"]
        inputs = root / "input" / family
        reference = f"input/{family}/reference.png"
        original = item.get("original_vbvr")
        baseline = inputs / (original["file"] if original else "abstract.mp4")
        baseline_label = (
            original.get("label", "Original VBVR generator clip — parameter-matched browser copy")
            if original
            else item.get(
                "baseline_label", "Supplied baseline — original VBVR provenance unverified"
            )
        )
        cards = [
            video(baseline, root, baseline_label),
            video(inputs / "source.mp4", root, "Arm C — aligned full input"),
            f"<figure><figcaption>Photographic anchor — input, not output</figcaption>"
            f'<img src="{reference}" alt="{family} photographic first frame"></figure>',
        ]
        new_cards = []
        for provider, (label, filename) in PROVIDERS.items():
            output = root / "results" / provider / family / filename
            if output.is_file():
                completed += 1
                review = item.get("reviews", {}).get(provider, {})
                status = review.get("status", "UNREVIEWED").replace("_", " ")
                card = video(output, root, label + " — " + status)
                if review.get("notes"):
                    card = card.replace(
                        "</figure>",
                        f"<p>{html.escape(review['notes'])}</p></figure>",
                    )
                new_cards.append(card)
            else:
                state = manifest["providers"][provider].replace("_", " ").lower()
                new_cards.append(
                    f'<figure class="pending"><figcaption>{label}</figcaption>'
                    f"<p>No generated video yet — {html.escape(state)}.</p></figure>"
                )
        old = video(inputs / "historical_ltx.mp4", root, "Earlier LTX sparse-track result")
        if original:
            old += video(
                inputs / "abstract.mp4",
                root,
                "Supplied legacy baseline — not the original VBVR clip",
            )
        if vace_root is not None:
            vace = vace_root / family / "00" / "variants" / item["variant"] / "vace_a14b.mp4"
            if vace.is_file():
                shutil.copy2(vace, inputs / "historical_vace.mp4")
        if (inputs / "historical_vace.mp4").is_file():
            old += video(inputs / "historical_vace.mp4", root, "Earlier Wan2.2 VACE result")
        sections.append(
            f"<section><h2>{family}: {html.escape(item['task'])}</h2>"
            f"<p>{item['source_frames']} source frames at {item['source_fps']:g} fps; "
            f"{item['source_duration']:.3f} seconds. All source frames retained. "
            f"Shared tail padding: {item['tail_padding_frames']} frames at 24 fps.</p>"
            f'<div class="grid">{"".join(cards)}</div><h3>New model outputs</h3>'
            f'<div class="grid">{"".join(new_cards)}</div>'
            f"<details><summary>Historical context — different settings/timebase</summary>"
            f'<div class="grid">{old}</div></details></section>'
        )
    page = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Natural-domain full-video comparison</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#10141b;color:#e8edf5;
font:16px/1.5 system-ui,sans-serif}main{max-width:1600px;margin:auto;padding:28px}
h1{margin-bottom:8px}h2{font-size:23px}h3{font-size:18px}p{color:#bdc7d7}
section{margin:32px 0;padding:22px;background:#19202b;border-radius:12px}
.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}
figure{margin:0;background:#0d1117;padding:12px;border-radius:8px}
figcaption{font-weight:600;margin-bottom:10px;font-size:14px}
video,img{display:block;width:100%;height:330px;object-fit:contain;background:#07090d}
.pending{min-height:170px;border:1px dashed #596477}details{margin-top:20px}
summary{cursor:pointer}.notice{padding:16px;background:#253044;border-radius:8px}
@media(max-width:850px){.grid{grid-template-columns:1fr}video,img{height:auto}}
</style><main><h1>Natural-domain full-video comparison</h1>
"""
    provider_counts = {
        provider: sum(
            (root / "results" / provider / item["family"] / filename).is_file()
            for item in manifest["items"]
        )
        for provider, (_, filename) in PROVIDERS.items()
    }
    provider_summary = " ".join(
        f"{html.escape(label)}: "
        f"{provider_counts[provider]}"
        f"/{len(manifest['items'])} generated "
        f"({html.escape(manifest['providers'][provider].replace('_', ' ').lower())})."
        for provider, (label, filename) in PROVIDERS.items()
    )
    page += (
        f'<p class="notice">{completed} / {len(manifest["items"]) * len(PROVIDERS)} new videos '
        "available. Inputs below are not new model results. Generated clips are candidates, "
        "not validated natural ground truth. No model training is performed.</p>"
        f"<p>{provider_summary}</p>"
        "<p>Cosmos conditioning: one photographic anchor plus full-length sharp-edge "
        "and low-frequency colour controls derived from Arm C (weights 0.8 and 0.2). "
        "Raw abstract RGB is not the model's control input. Historical LTX/VACE "
        "clips use different settings and are not a matched model-only ablation.</p>"
        "<p>Compare realism separately from counts, colours, trajectories, event timing, and "
        "final state. Coherent background motion is allowed; invented task objects are not.</p>"
        + "".join(sections)
        + "</main></html>"
    )
    output = root / "index.html"
    output.write_text(page)
    print(f"{output}: {completed} new model videos")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--vace-root", type=Path)
    args = parser.parse_args()
    build(args.root, args.vace_root)
