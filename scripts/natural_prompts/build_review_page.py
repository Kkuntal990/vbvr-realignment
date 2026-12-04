#!/usr/bin/env python3
"""Assemble the single-file owner review page for a compiled natural prompt set.

Inlines ``review_page/page.css`` and ``page{1,2,3}.js`` around a JSON payload built
from ``prompts.jsonl`` (the compiled prompts), each family's latest draft vocabulary,
packet fps/frame counts, and an optional ``videos.json`` mapping ``<family>_<sample>``
to an uploaded asset URL.

The page shows what the dataset publishes at ``--pinned``. A sample whose compiled record was
written for a newer render that is not published yet (its ``video_sha256`` differs from the
Hub's) is shown as published instead: the Hub's prompt, flags and review state, and the
last web clip made for it (kept under ``superseded-*/web/``).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import logging
import re
from pathlib import Path

logger = logging.getLogger(__name__)

HERE = Path(__file__).parent / "review_page"
HUB_REPO = "xvreason/vbvr-natural-2500"
FONTS = (
    "https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600"
    "&family=Public+Sans:wght@400;500;600&family=Source+Serif+4:opsz,wght@8..60,400;8..60,600&display=swap"
)


def first_sentence(text: str, limit: int = 110) -> str:
    """Return a short task gist from a bench prompt."""
    sentence = re.split(r"(?<=[.!?])\s", text.strip(), maxsplit=1)[0]
    return sentence if len(sentence) <= limit else sentence[: limit - 1].rstrip() + "…"


def hub_file(name: str, pinned: str) -> str:
    """Text of one dataset file at the pinned commit."""
    from huggingface_hub import hf_hub_download

    token = Path("~/.cache/huggingface/xvreason_token").expanduser().read_text().strip()
    return Path(
        hf_hub_download(HUB_REPO, name, repo_type="dataset", revision=pinned, token=token)
    ).read_text(encoding="utf-8")


def published_record(r: dict, root: Path, pinned: str, hub: dict[str, dict]) -> dict:
    """The Hub's version of a sample whose new render is still in the prompt pipeline."""
    row = hub[r["video"]]
    meta = next(
        json.loads(line)
        for line in hub_file(f"meta/{r['family']}.jsonl", pinned).splitlines()
        if line.strip() and json.loads(line)["video"] == r["video"]
    )
    review = meta.get("prompt_review", {})
    return {
        **r,
        "video_sha256": row["video_sha256"],
        "prompt": row["prompt"],
        "prompt_words": len(row["prompt"].split()),
        "review_status": review.get("review_status", "passed"),
        "flags": meta.get("render_flags", []),
        "changes": review.get("changes", []),
        "disputed": [],
        "open_issues": [],
        "lint": [],
        "notes": "A re-render of this clip is in the prompt pipeline; this is the published "
        "version.",
        "audit_status": review.get("audit_status") or "not_audited",
        "audit_issues": review.get("audit_issues", []),
        "_fps": float(row["fps"]),
        "_frames": int(row["frames"]),
        "_web": max(
            root.glob(f"superseded-*/web/{r['family']}_{r['sample']}.mp4"),
            key=lambda p: p.stat().st_mtime,
        ),
    }


def payload(root: Path, final: Path, videos: dict[str, str], version: str, pinned: str) -> dict:
    """Build the page's data object."""
    records = [json.loads(line) for line in (final / "prompts.jsonl").open(encoding="utf-8")]
    hub = {r["video"]: r for r in csv.DictReader(io.StringIO(hub_file("metadata.csv", pinned)))}
    stale = [r for r in records if r["video_sha256"] != hub[r["video"]]["video_sha256"]]
    stale_keys = {r["video"] for r in stale}
    records = [
        published_record(r, root, pinned, hub) if r["video"] in stale_keys else r for r in records
    ]
    if stale:
        logger.info(
            "%d samples have an unpublished re-render; showing the published version: %s",
            len(stale),
            ", ".join(f"{r['family']}/{r['sample']}" for r in stale),
        )
    families: dict[str, dict] = {}
    for r in records:
        fam = r["family"]
        if fam not in families:
            work = root / "work" / fam
            draft = next(
                (
                    json.loads(p.read_text())
                    for p in (work / "draft2.json", work / "draft1.json")
                    if p.exists()
                ),
                {},
            )
            families[fam] = {
                "family": fam,
                "task": first_sentence(r["source_prompt"]),
                "vocabulary": [
                    v for v in draft.get("vocabulary", []) if v.get("abstract") and v.get("natural")
                ],
                "clips": [],
            }
        packet = json.loads((root / "packets" / fam / r["sample"] / "packet.json").read_text())
        web = r.get("_web") or root / "web" / f"{fam}_{r['sample']}.mp4"
        if not web.exists():
            # Prepared for a re-render but not yet recompiled: the published clip's web copy
            # has already been moved aside.
            older = list(root.glob(f"superseded-*/web/{fam}_{r['sample']}.mp4"))
            if older:
                web = max(older, key=lambda p: p.stat().st_mtime)
                logger.warning(
                    "%s/%s: web clip taken from %s", fam, r["sample"], web.parent.parent.name
                )
        families[fam]["clips"].append(
            {
                "sample": r["sample"],
                "prompt": r["prompt"],
                "prompt_id": hashlib.sha256(r["prompt"].encode()).hexdigest()[:12],
                "source_prompt": r["source_prompt"],
                "prompt_words": r["prompt_words"],
                "source_words": r["source_words"],
                "review_status": r["review_status"],
                "flags": r["flags"],
                "changes": r["changes"],
                "disputed": r["disputed"],
                "open_issues": r["open_issues"],
                "lint": r["lint"],
                "notes": r["notes"],
                "audit_status": r.get("audit_status", "not_audited"),
                "audit_issues": r.get("audit_issues", []),
                "bytes": web.stat().st_size if web.exists() else 0,
                "fps": r.get("_fps", packet["fps"]),
                "frames": r.get("_frames", packet["frames"]),
            }
        )
    order = sorted(families, key=lambda f: (f[0], int(f.split("-")[1])))
    return {
        "version": version,
        "pinned": pinned,
        "families": [families[f] for f in order],
        "videos": videos,
    }


def render(data: dict) -> str:
    """Return the complete page HTML."""
    css = (HERE / "page.css").read_text()
    js = "\n".join((HERE / f"page{i}.js").read_text() for i in (1, 2, 3))
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    clips = sum(len(f["clips"]) for f in data["families"])
    chips = [
        ("all", "All"),
        ("todo", "Not reviewed"),
        ("flagged", "Render flags"),
        ("open", "Open review issues"),
        ("edit", "Needs edit"),
        ("video", "Video problem"),
    ]
    chip_html = "".join(
        f'<button class="chip" data-f="{k}" aria-pressed="false">{t}</button>' for k, t in chips
    )
    return f"""<title>Natural Prompt Review</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<style>{css}</style>
<header class="top">
  <div><h1>VBVR-Natural prompts {data["version"]}</h1>
  <div class="sub">{len(data["families"])} families · {clips} clips ·
  videos from xvreason/vbvr-natural-2500 @ {data["pinned"][:10]}</div></div>
  <div class="stats" id="stats"></div>
  <div class="filters" role="group" aria-label="Filter families">{chip_html}</div>
</header>
<div class="layout">
  <nav class="rail" id="rail" aria-label="Families"></nav>
  <main>
    <select class="rail-select" id="railSelect" aria-label="Family"></select>
    <div id="main"></div>
  </main>
</div>
<script>window.__DATA__ = {blob};</script>
<script>{js}</script>
"""


def main() -> None:
    """Write the review page."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--final", type=Path, required=True)
    parser.add_argument("--videos", type=Path, help="JSON map <family>_<sample> -> asset URL")
    parser.add_argument("--version", default="v2")
    parser.add_argument("--pinned", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    videos = json.loads(args.videos.read_text()) if args.videos and args.videos.exists() else {}
    data = payload(args.root, args.final, videos, args.version, args.pinned)
    args.out.write_text(render(data), encoding="utf-8")
    logger.info(
        "wrote %s (%d KB, %d videos mapped)", args.out, args.out.stat().st_size // 1024, len(videos)
    )


if __name__ == "__main__":
    main()
