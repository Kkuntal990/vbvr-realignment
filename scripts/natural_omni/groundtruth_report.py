"""Publish two separate local players per family with provenance and audit results."""

from __future__ import annotations

import argparse
import html
import json
import shutil
import subprocess
from pathlib import Path

from .client import sha256, write_json
from .detailed import FAMILIES
from .report import contact_sheet, latest_complete

NAMES = {
    "G-12": "Collect tokens · tiled courtyard",
    "O-15": "Bouncing ball · billiards table",
    "O-17": "Color mixing · programmed stage lights",
    "O-18": "Refraction · optical teaching plate",
    "O-39": "Maze solution · illuminated garden route",
}


def build(root: Path):
    sections, records = [], []
    delivery = root / "videos"
    delivery.mkdir(exist_ok=True)
    for family in FAMILIES:
        draft = root / "drafts" / family
        if not (draft / "manifest.json").exists():
            continue
        manifest = json.loads((draft / "manifest.json").read_text())
        rows = [
            ("Abstract source", root / "controls" / family / "source.mp4"),
            ("Controlled draft", draft / "draft.mp4"),
        ]
        cards = []
        polished = latest_complete(root / "polished" / family)
        polished = polished or root / "polished" / family / "attempt-01"
        for kind, title, video, directory in [
            ("draft", "1 · Source-controlled natural draft", draft / "draft.mp4", draft),
            (
                "polished",
                "2 · Google Omni polishing result",
                polished / "raw.mp4",
                polished,
            ),
        ]:
            if not video.exists():
                cards.append(f"<article><h3>{title}</h3><p>Generation pending.</p></article>")
                continue
            digest = sha256(video)
            if kind == "polished":
                response = json.loads((directory / "response.json").read_text())
                if response["status"] != "completed" or digest != response["output_sha256"]:
                    raise ValueError("Unverified generated output")
                rows.append(("Raw Google polish", video))
            elif digest != manifest["video_sha256"]:
                raise ValueError("Changed draft")
            filename = f"{family}-{kind}.mp4"
            target = delivery / filename
            if not target.exists() or sha256(target) != digest:
                shutil.copy2(video, target)
                subprocess.run(
                    ["ffmpeg", "-v", "error", "-i", str(target), "-f", "null", "-"],
                    check=True,
                    capture_output=True,
                )
            validation = directory / "validation.json"
            audit = json.loads(validation.read_text()) if validation.exists() else {}
            if audit:
                passed = audit["decoded_frames"] - audit["failed_frame_count"]
                ending = "passes" if audit["last_frame_passed"] else "fails or is unmeasurable"
                check = (
                    f"{passed}/{audit['decoded_frames']} "
                    f"frames pass the narrow geometry checks; "
                    f"ending {ending}."
                )
            else:
                check = "Frame diagnostics pending."
            note = (
                "Google image assets assembled with abstract masks and timing. "
                "A 2D photographic composite with approximate shading."
                if kind == "draft"
                else "Unmodified Google video output from the natural draft + its opening frame. "
                "Review intermediate states as well as the ending."
            )
            manual_path = root / "video_review.json"
            if manual_path.exists():
                note += " " + json.loads(manual_path.read_text()).get(family, {}).get(kind, "")
            cards.append(
                f'<article><h3>{title}</h3><video controls playsinline preload="metadata" '
                f'src="videos/{filename}"></video><p>{html.escape(note)}</p>'
                f'<p class="check">{html.escape(check)}</p>'
                f'<a href="videos/{filename}" download>Download MP4</a> · '
                f'<a href="{directory.relative_to(root)}/validation.json">Frame diagnostics</a>'
                "</article>"
            )
            records.append(
                {
                    "family": family,
                    "kind": kind,
                    "video": "videos/" + filename,
                    "sha256": digest,
                    "full_decode": True,
                    "audit": {
                        k: v for k, v in audit.items() if k not in ["frames", "failed_frames"]
                    },
                }
            )
        sheet = root / "contact-sheets" / f"{family}.jpg"
        if not sheet.exists() or sheet.stat().st_mtime < max(p.stat().st_mtime for _, p in rows):
            contact_sheet(rows, manifest["stream"]["duration"], sheet)
        sections.append(
            f'<section id="{family}"><h2>{family} · {NAMES[family]}</h2>'
            '<div class="pair">' + "".join(cards) + "</div>"
            "<details><summary>Source, shared-time frames and exact request</summary>"
            f'<p><a href="controls/{family}/source.mp4">Abstract source video</a> · '
            f'<a href="drafts/{family}/reference.png">Composed opening frame</a> · '
            f'<a href="drafts/{family}/manifest.json">Asset/control provenance</a> · '
            f'<a href="{polished.relative_to(root)}/request.json">Google edit request</a></p>'
            f'<img loading="lazy" src="contact-sheets/{family}.jpg" '
            'alt="Shared-time source and output frames">'
            "</details></section>"
        )
    ledger = json.loads((root / "ledger.json").read_text())
    reservation = sum(item["reserved_usd"] for item in ledger)
    write_json(
        root / "results.json",
        {
            "outputs": records,
            "request_count": len(ledger),
            "reserved_usd": reservation,
            "billing_note": "Planning reservations including failures; not an invoice",
        },
    )
    page = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>VBVR · Ground-truth-driven natural video smoke</title>
<style>body{font:16px/1.5 system-ui,sans-serif;background:#f3f2ee;color:#172622;
max-width:1500px;margin:auto;padding:28px}
h1{font-size:30px}h2{font-size:23px}h3{font-size:18px;margin-top:0}
a{color:#126355}nav{display:flex;gap:18px;flex-wrap:wrap}
section{margin:36px 0}.pair{display:grid;grid-template-columns:1fr 1fr;gap:20px}
article,details{padding:20px;background:white;border:1px solid #d7dfd8;border-radius:12px}
video,img{width:100%;background:#000;border-radius:6px}video{aspect-ratio:16/9}
p{max-width:1100px}.check{font-weight:600;color:#664c21}
details{margin-top:14px}summary{cursor:pointer}
@media(max-width:800px){.pair{grid-template-columns:1fr}body{padding:14px}}</style>
<h1>VBVR → natural video: controlled draft and Google polish</h1>
<p>Five smoke examples. Google supplies the photographic materials; the abstract video's masks
and clock dictate the draft's task states. Google Omni receives that complete draft plus its
composed opening frame, with a limited material-polishing instruction.</p>
<p>The first video in each pair is a local photographic composite. The second is the raw Google
edit. Frame checks cover selected colors and geometry in the native draft and raw Google output;
they do not certify realism or benchmark equivalence. Output comparisons use the original clock
without alignment or retiming.</p>
"""
    page += "<nav>" + "".join(f'<a href="#{f}">{f}</a>' for f in FAMILIES) + "</nav>"
    page += "".join(sections)
    page += (
        f"<footer><p>{len(records)} videos available · ${reservation:.2f} request reservations "
        "(including failures; not actual billed cost). "
        '<a href="asset_review.json">Google material selection</a> · '
        '<a href="results.json">Results</a></p></footer></html>'
    )
    (root / "index.html").write_text(page)
    print(f"Gallery: {len(records)} videos; reserved ${reservation:.2f}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("outputs/natural-omni-groundtruth"))
    build(parser.parse_args().root.resolve())
