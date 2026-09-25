"""Incremental 100-family gallery and complete per-sample provenance table."""

from __future__ import annotations

import argparse
import csv
import html
import json
from collections import Counter
from pathlib import Path

from .benchmark_batch import DEFAULT_ROOT
from .benchmark_pipeline import latest, read
from .client import write_json


def report(root: Path) -> dict:
    manifest = read(root / "manifest.json")
    entries = []
    for item in manifest["samples"]:
        family, number = item["family"], item["sample"]
        entry = {
            "family": family,
            "sample": number,
            "split": item["split"],
            "task": item["task"],
            "source": "source/" + item["source_prefix"] + "/ground_truth.mp4",
            "source_sha256": item["source_sha256"],
            "duration": item["stream"]["duration"],
            "single_edit_eligible": item["video_edit_eligible"],
            "stages": {},
        }
        for stage in ("plans", "images", "image-reviews", "videos", "video-reviews"):
            done = latest(root, stage, family, number)
            attempts = []
            for p in sorted((root / stage / family / number).glob("attempt-*/response.json")):
                response = read(p)
                attempts.append(
                    {
                        "path": str(p.parent.relative_to(root)),
                        "status": response.get("status"),
                        "error": response.get("error"),
                    }
                )
            entry["stages"][stage] = {
                "completed": str(done.relative_to(root)) if done else None,
                "attempts": attempts,
            }
        selection = root / "selections" / family / f"{number}.json"
        if selection.exists():
            entry["selection"] = read(selection)
            entry["reference"] = entry["selection"]["image_attempt"] + "/reference.png"
        elif entry["stages"]["images"]["completed"]:
            entry["reference"] = entry["stages"]["images"]["completed"] + "/reference.png"
        if entry["stages"]["videos"]["completed"]:
            path = entry["stages"]["videos"]["completed"]
            entry["video"] = path + "/raw.mp4"
            verification = root / path / "qa/verification.json"
            if verification.exists():
                entry["verification"] = read(verification)
                entry["duration_error_s"] = round(
                    entry["verification"]["stream"]["duration"] - entry["duration"], 6
                )
        if entry["stages"]["video-reviews"]["completed"]:
            entry["advisory_video_review"] = read(
                root / entry["stages"]["video-reviews"]["completed"] / "raw.txt"
            )
        manual = root / "manual-reviews" / family / f"{number}.json"
        if manual.exists():
            note = read(manual)
            if note.get("reviewed_video_sha256") == entry.get("verification", {}).get("sha256"):
                entry["manual_review"] = note
        entries.append(entry)
    counts = {
        stage: sum(bool(e["stages"][stage]["completed"]) for e in entries)
        for stage in ("plans", "images", "image-reviews", "videos", "video-reviews")
    }
    by_family = Counter(e["family"] for e in entries if e.get("video"))
    counts["families_with_two_videos"] = sum(n == 2 for n in by_family.values())
    counts["advisory_usable_videos"] = sum(
        e.get("advisory_video_review", {}).get("usable", False) for e in entries
    )
    ledger = root / "ledger.json"
    result = {
        "expected_families": 100,
        "expected_videos": 200,
        "counts": counts,
        "quality_certified": False,
        "reservation_usd_not_billing": sum(e["reserved_usd"] for e in read(ledger))
        if ledger.exists()
        else 0,
        "samples": entries,
    }
    write_json(root / "results.json", result)
    with (root / "results.csv").open("w", newline="") as output:
        fields = [
            "family",
            "sample",
            "split",
            "duration",
            "source",
            "reference",
            "video",
            "duration_error_s",
            "advisory_usable",
            "advisory_fidelity",
            "advisory_realism",
        ]
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        for e in entries:
            row = {k: e.get(k, "") for k in fields}
            review = e.get("advisory_video_review", {})
            row.update(
                {"advisory_" + k: review.get(k, "") for k in ("usable", "fidelity", "realism")}
            )
            writer.writerow(row)
    esc = html.escape
    page = [
        "<!doctype html><html lang='en'><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width,initial-scale=1'>",
        "<title>VBVR Natural · 100 families</title><style>",
        "body{background:#f4f2ed;color:#202525;font:16px system-ui;margin:32px auto;"
        "max-width:1450px;padding:0 24px;line-height:1.5}h1{font-size:34px}"
        "details{background:white;padding:18px;margin:14px 0;border:1px solid #ddd;"
        "border-radius:10px}summary{font-weight:650;cursor:pointer}"
        ".grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}"
        "video,img{width:100%;aspect-ratio:16/9;object-fit:contain;background:#111}"
        "a{color:#14647a}pre{white-space:pre-wrap;font-size:13px}input{padding:12px;"
        "width:min(700px,90%);font:inherit}small{color:#5d6768}"
        ".tools{display:flex;gap:10px;flex-wrap:wrap;margin:16px 0}"
        "button{padding:10px 16px;font:inherit;cursor:pointer}"
        "@media(max-width:750px){.grid{grid-template-columns:1fr}}",
        "</style><h1>VBVR Natural · 100 families × 2 examples</h1>",
        f"<p><strong>{counts['videos']} / 200 videos generated</strong> · "
        f"{counts['families_with_two_videos']} / 100 families have both videos · "
        f"{counts['video-reviews']} advisory video reviews.</p>",
        "<p>Two different original abstract examples per family. Google natural-frame editing "
        "followed by full-source Omni video editing. Generated candidates may contain task errors. "
        "Machine review is advisory; completion and realism do not establish correctness.</p>",
        "<p>Five sources exceed the API's 10-second upload limit. Their full videos use "
        "consecutive edits joined together, with the previous segment's final frame as "
        "the next appearance reference. These joins may introduce discontinuities.</p>",
        "<p><a href='results.csv'>CSV</a> · <a href='results.json'>Provenance and status</a> · "
        "<a href='manifest.json'>Pinned inputs</a> · "
        "<a href='run-plan.md'>Run plan</a> · "
        "<a href='family-plan-and-log.md'>Family plans and logs</a></p>",
        "<input id='filter' placeholder='Filter by family, task or split' "
        "aria-label='Filter families'>",
        "<div class='tools'><button id='expand' type='button'>Show all families</button>"
        "<button id='collapse' type='button'>Collapse families</button></div>"
        "<p>Press play on a preview below. Click a family name to reveal its two examples, "
        "or search to open matching families.</p>",
    ]
    if counts["videos"] == 200 and counts["video-reviews"] == 200:
        page.append(
            "<p><a href='delivery/natural-200-samples.zip'>Download all 200 videos and logs</a>"
            " · <a href='delivery/verification.json'>Archive verification</a></p>"
        )
    for index in range(0, len(entries), 2):
        pair = entries[index : index + 2]
        family = pair[0]["family"]
        title = pair[0]["task"].removesuffix("_data-generator").replace("_", " ")
        page.append(
            f"<details class='family' {'open ' if index == 0 else ''}"
            f"id='{esc(family)}' data-search='"
            f"{esc(title + ' ' + pair[0]['split'], quote=True)}'><summary>"
            f"{esc(title)} · {by_family[family]}/2 videos</summary>"
        )
        page.append(
            f"<p><small>{esc(pair[0]['split'])}</small> · "
            f"<a href='family-history/{esc(family)}/README.md'>Family plan and attempts</a> · "
            f"<a href='diagnostics/{esc(family)}-comparison.jpg'>Opening/ending comparison</a></p>"
        )
        for entry in pair:
            page.append(
                f"<h3>Example {entry['sample']} · source {entry['duration']:g}s</h3>"
                "<div class='grid'>"
            )
            for label, key in (
                ("Abstract source", "source"),
                ("Natural reference", "reference"),
                ("Natural video", "video"),
            ):
                page.append(f"<div><p>{label}</p>")
                path = entry.get(key)
                if path and (root / path).exists():
                    url = esc(path, quote=True)
                    if key == "reference":
                        page.append(
                            f"<a href='{url}'><img src='{url}' loading='lazy' "
                            "alt='Natural reference'></a>"
                        )
                    else:
                        poster = (
                            f"inputs/{family}/{entry['sample']}/qa/first.png"
                            if key == "source"
                            else entry["stages"]["videos"]["completed"] + "/qa/first.png"
                        )
                        preview = (
                            f" poster='{esc(poster, quote=True)}'"
                            if (root / poster).exists() else ""
                        )
                        page.append(
                            f"<video controls playsinline preload='none'{preview} src='{url}'"
                            f" aria-label='{label} {family} {entry['sample']}'></video>"
                            f"<a href='{url}'>Open full video</a>"
                        )
                else:
                    reason = "Pending"
                    if key == "video" and not entry["single_edit_eligible"]:
                        reason = "Source exceeds 10s; full-duration segment handling pending."
                    page.append(f"<p>{reason}</p>")
                page.append("</div>")
            page.append("</div>")
            if entry.get("video"):
                base = entry["stages"]["videos"]["completed"]
                page.append(
                    f"<p><a href='{base}/prompt.txt'>Exact video prompt</a> · "
                    f"<a href='{base}/qa/timeline.jpg'>Timeline</a> · "
                    f"<a href='{base}/qa/final.png'>Actual final frame</a></p>"
                )
                if not entry["single_edit_eligible"]:
                    page.append(
                        "<p>Full-length video assembled from consecutive edits. "
                        f"<a href='{base}/assembly.json'>Segment inputs and join record</a></p>"
                    )
            if entry.get("advisory_video_review"):
                review = entry["advisory_video_review"]
                page.append(
                    f"<p><strong>Advisory review:</strong> realism {review['realism']}/5; "
                    f"fidelity {review['fidelity']}/5; usable: {review['usable']}. "
                    f"{esc(review['observations'])}</p>"
                )
            if entry.get("manual_review"):
                page.append(
                    "<p><strong>Codex comparison review:</strong> "
                    + esc(entry["manual_review"]["observation"])
                    + "</p>"
                )
            planned = entry["stages"]["plans"]["completed"]
            if planned:
                plan_file = root / planned / "reviewed-plan.json"
                if not plan_file.exists():
                    plan_file = root / planned / "raw.txt"
                plan = read(plan_file)
                page.append(
                    "<details><summary>Scene, mapping, events and exact planned prompts"
                    "</summary><pre>" + esc(json.dumps(plan, indent=2)) + "</pre></details>"
                )
            failures = [
                a for s in entry["stages"].values() for a in s["attempts"] if a.get("error")
            ]
            if failures:
                page.append(
                    "<details><summary>Recorded attempt errors</summary><pre>"
                    + esc(json.dumps(failures, indent=2))
                    + "</pre></details>"
                )
        page.append("</details>")
    page.append(
        "<script>const families=[...document.querySelectorAll('.family')];"
        "document.querySelector('#filter').addEventListener('input',e=>{"
        "let q=e.target.value.toLowerCase().trim();families.forEach(x=>{"
        "x.hidden=!x.dataset.search.toLowerCase().includes(q);if(q&&!x.hidden)x.open=true;});});"
        "document.querySelector('#expand').addEventListener('click',()=>"
        "families.forEach(x=>{if(!x.hidden)x.open=true;}));"
        "document.querySelector('#collapse').addEventListener('click',()=>"
        "families.forEach(x=>{x.open=false;}));"
        "function revealHash(){const x=document.getElementById(location.hash.slice(1));"
        "if(x&&x.classList.contains('family')){x.hidden=false;x.open=true;x.scrollIntoView();}}"
        "window.addEventListener('hashchange',revealHash);revealHash();"
        "</script></html>"
    )
    target = root / "index.html"
    temp = target.with_suffix(".html.tmp")
    temp.write_text("".join(page))
    temp.replace(target)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    args = parser.parse_args()
    print(json.dumps(report(args.root)["counts"]))


if __name__ == "__main__":
    main()
