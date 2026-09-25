"""Family comparison sheets, per-family logs and a verified 200-video delivery archive."""

from __future__ import annotations

import argparse
import json
import shutil
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from .benchmark_batch import DEFAULT_ROOT
from .benchmark_pipeline import read
from .client import sha256, write_json


def family_sheets(root: Path):
    results = read(root / "results.json")
    families = defaultdict(list)
    for entry in results["samples"]:
        families[entry["family"]].append(entry)
    paths = []
    for family, pair in families.items():
        if not all(e.get("video") and e.get("verification") for e in pair):
            continue
        destination = root / "diagnostics" / f"{family}-comparison.jpg"
        metadata = destination.with_suffix(".json")
        signature = [(e["sample"], e["verification"]["sha256"], e["reference"]) for e in pair]
        if (
            destination.exists()
            and metadata.exists()
            and read(metadata) == json.loads(json.dumps(signature))
        ):
            paths.append(str(destination))
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        canvas = Image.new("RGB", (1280, 432), "#f4f2ed")
        draw = ImageDraw.Draw(canvas)
        for row, entry in enumerate(pair):
            number = entry["sample"]
            base = root / entry["stages"]["videos"]["completed"]
            source = root / "inputs" / family / number
            files = [
                source / "first-padded.png",
                root / entry["reference"],
                base / "qa/first.png",
                source / "qa/final.png",
                base / "qa/final.png",
            ]
            labels = [
                "Abstract opening",
                "Natural reference",
                "Video opening",
                "Abstract ending",
                "Video ending",
            ]
            draw.text((8, row * 216 + 5), f"{family} / {number}", fill="black")
            for col, (path, label) in enumerate(zip(files, labels, strict=True)):
                x, y = col * 256, row * 216
                draw.text((x + 5, y + 26), label, fill="black")
                im = ImageOps.contain(Image.open(path).convert("RGB"), (256, 144))
                canvas.paste(im, (x + (256 - im.width) // 2, y + 50))
        canvas.save(destination, quality=94)
        write_json(metadata, signature)
        paths.append(str(destination))
    return paths


def family_logs(root: Path):
    manifest, results = read(root / "manifest.json"), read(root / "results.json")
    families = defaultdict(list)
    for entry in results["samples"]:
        families[entry["family"]].append(entry)
    index = [
        "# Natural Omni: 100-family plan and run log",
        "",
        "Two distinct source videos per family. All machine judgments are advisory.",
        "",
        "| Family | Split | Sample IDs | Natural settings | Videos |",
        "|---|---|---|---|---|",
    ]
    for family, pair in families.items():
        directory = root / "family-history" / family
        directory.mkdir(parents=True, exist_ok=True)
        scenes = []
        lines = [f"# {pair[0]['task']}", "", manifest["scope"], "", "## Method", ""]
        lines += [f"{n}. {step}" for n, step in enumerate(manifest["steps"], 1)]
        lines += [
            "",
            "The natural image is an appearance reference, not a hard first-frame lock.",
            "Generated videos may contain reasoning or motion errors. See each review.",
            "",
        ]
        for entry in pair:
            number = entry["sample"]
            lines += [
                f"## Source example {number}",
                "",
                f"- Source: `../../{entry['source']}`",
                f"- Source SHA-256: `{entry['source_sha256']}`",
                f"- Source duration: {entry['duration']:g} seconds.",
            ]
            planned = entry["stages"]["plans"]["completed"]
            if planned:
                plan_file = root / planned / "reviewed-plan.json"
                if not plan_file.exists():
                    plan_file = root / planned / "raw.txt"
                plan = read(plan_file)
                scenes.append(plan["scene"])
                lines += [
                    "",
                    "### Planned conversion",
                    "",
                    "```json",
                    json.dumps(plan, indent=2),
                    "```",
                    "",
                ]
            for stage, stage_data in entry["stages"].items():
                lines += [f"### {stage}", ""]
                for attempt in stage_data["attempts"]:
                    path = attempt["path"]
                    lines += [
                        f"- [{path.split('/')[-1]}](../../{path}/response.json): "
                        f"{attempt['status']}"
                    ]
                    prompt = root / path / "prompt.txt"
                    if prompt.exists():
                        lines += [f"  [Exact submitted prompt](../../{path}/prompt.txt)"]
                lines += [""]
            if entry.get("video"):
                lines += [f"[Full natural video](../../{entry['video']})", ""]
                assembly = (root / entry["video"]).with_name("assembly.json")
                if assembly.exists():
                    lines += [
                        "This source exceeds the upload limit and uses consecutive edits.",
                        "[Segment inputs, outputs and join record]"
                        f"(../../{assembly.relative_to(root)})",
                        "",
                    ]
            if entry.get("advisory_video_review"):
                lines += [
                    "### Advisory video review",
                    "",
                    "```json",
                    json.dumps(entry["advisory_video_review"], indent=2),
                    "```",
                    "",
                ]
            if entry.get("manual_review"):
                lines += [
                    "### Codex comparison review",
                    "",
                    entry["manual_review"]["scope"],
                    "",
                    entry["manual_review"]["observation"],
                    "",
                ]
        (directory / "README.md").write_text("\n".join(lines))
        write_json(directory / "history.json", {"steps": manifest["steps"], "samples": pair})
        index.append(
            f"| [{family}](family-history/{family}/README.md) | {pair[0]['split']} | "
            f"{', '.join(e['sample'] for e in pair)} | "
            f"{' / '.join(scenes).replace('|', '/')} | "
            f"{sum(bool(e.get('video')) for e in pair)}/2 |"
        )
    (root / "family-plan-and-log.md").write_text("\n".join(index) + "\n")


def package(root: Path):
    results = read(root / "results.json")
    manifest = read(root / "manifest.json")
    sources = {(s["family"], s["sample"]): s for s in manifest["samples"]}
    entries = results["samples"]
    if len(entries) != 200 or set(Counter(e["family"] for e in entries).values()) != {2}:
        raise ValueError("Expected exactly two samples in each of 100 families")
    if not all(
        e.get("video") and e.get("verification") and e.get("advisory_video_review") for e in entries
    ):
        raise ValueError(
            "All 200 videos require complete decode and advisory review before packaging"
        )
    family_logs(root)
    family_sheets(root)
    (root / "README.md").write_text(
        "# VBVR Natural: 100 families, 200 selected candidates\n\n"
        "Open index.html for source/reference/video comparisons and review findings. "
        "Each family has two distinct source videos; O-52 uses IDs 00000 and 00002 "
        "because its first two benchmark IDs have identical ground truth.\n\n"
        "These are generated candidates, not certified faithful benchmark conversions. "
        "The JSON and CSV separate provider completion, technical decode and advisory "
        "semantic reviews. family-plan-and-log.md indexes exact prompts and attempts.\n\n"
        "Five selected source videos exceed the API's 10-second upload limit; those "
        "use consecutive native-frame edits joined without dropping frames or changing "
        "the returned playback speed. Their assembly records retain individual inputs "
        "and outputs, and joins require continuity review.\n"
    )
    code_root = Path(__file__).resolve().parents[2]
    shutil.copy2(code_root / "docs/natural-omni-100-families-v1-plan.md", root / "run-plan.md")
    files = set()
    for entry in entries:
        source = sources[(entry["family"], entry["sample"])]
        inputs = root / "inputs" / entry["family"] / entry["sample"]
        for name, key in (
            ("padded.mp4", "padded_sha256"),
            ("first-padded.png", "first_sha256"),
            ("first.png", "native_first_sha256"),
        ):
            if sha256(inputs / name) != source[key]:
                raise ValueError("Prepared source input changed")
        video = root / entry["video"]
        if sha256(video) != entry["verification"]["sha256"]:
            raise ValueError("Selected video changed")
        if sha256(root / entry["source"]) != entry["source_sha256"]:
            raise ValueError("Selected source changed")
        if sha256(root / entry["reference"]) != entry["selection"]["reference_sha256"]:
            raise ValueError("Selected reference changed")
        request_file = video.parent / "request.json"
        if request_file.exists():
            request = read(request_file)
            content = request["input"][0]["content"]
            if (
                content[0]["type"] != "video"
                or content[0]["sha256"] != source["padded_sha256"]
                or content[1]["type"] != "image"
                or content[1]["sha256"] != entry["selection"]["reference_sha256"]
            ):
                raise ValueError("Video API inputs do not match this source and selected reference")
            if request["generation_config"] != {
                "video_config": {"task": "edit"},
                "seed": manifest["seed"],
            }:
                raise ValueError("Unexpected video generation settings")
            if request["model"] != manifest["video_model"]:
                raise ValueError("Unexpected video model")
        elif not (video.parent / "assembly.json").exists():
            raise ValueError("Selected video lacks a request or segment assembly record")
        else:
            assembly = read(video.parent / "assembly.json")
            if assembly["full_source_sha256"] != source["padded_sha256"]:
                raise ValueError("Assembly belongs to a different padded source")
            covered = [
                frame for chunk in assembly["chunks"]
                for frame in range(chunk["start_frame"], chunk["end_frame_exclusive"])
            ]
            if covered != list(range(source["stream"]["frames"])):
                raise ValueError("Segment source coverage is incomplete or overlaps")
            if sum(s["stream"]["frames"] for s in assembly["selected_outputs"]) != entry[
                "verification"
            ]["decoded_frames"]:
                raise ValueError("Assembly lost or added returned frames")
            expected_reference = root / entry["reference"]
            for segment in assembly["selected_outputs"]:
                segment_video = root / segment["path"]
                if sha256(segment_video) != segment["sha256"]:
                    raise ValueError("Selected segment output changed")
                request = read(segment_video.with_name("request.json"))
                policy = read(segment_video.with_name("input-policy.json"))
                content = request["input"][0]["content"]
                if (
                    request["model"] != manifest["video_model"]
                    or request["generation_config"] != {
                        "video_config": {"task": "edit"}, "seed": manifest["seed"]
                    }
                    or content[0]["type"] != "video"
                    or content[1]["type"] != "image"
                    or not 0 < segment["source"]["duration"] <= 10
                ):
                    raise ValueError("Unexpected segment request settings")
                if (
                    content[0]["sha256"] != segment["source"]["source_sha256"]
                    or content[1]["sha256"] != policy["reference_sha256"]
                ):
                    raise ValueError("Segment request media do not match the join record")
                if (
                    sha256(root / policy["reference"]) != policy["reference_sha256"]
                    or sha256(root / segment["source"]["source"])
                    != segment["source"]["source_sha256"]
                ):
                    raise ValueError("Segment input artifact changed after generation")
                if policy["reference_sha256"] != sha256(expected_reference):
                    raise ValueError("Segment appearance reference chain is broken")
                expected_reference = segment_video.parent / "qa/final.png"
                files.add(segment_video)
        files.update([video, root / entry["source"], root / entry["reference"]])
        files.update((root / entry["source"]).parent.glob("*"))
        files.update((root / "inputs" / entry["family"] / entry["sample"]).rglob("*"))
        files.update(video.parent.joinpath("qa").glob("*"))
    for stage in ("plans", "images", "image-reviews", "videos", "video-reviews", "segments"):
        for path in (root / stage).rglob("*"):
            if path.suffix in {".json", ".txt"} or (
                stage == "segments" and path.name == "source.mp4"
            ):
                files.add(path)
            if stage == "segments" and path.name == "final.png":
                files.add(path)
    for name in (
        "index.html",
        "results.json",
        "results.csv",
        "manifest.json",
        "catalog.json",
        "selection-adjustments.json",
        "source-checksums.json",
        "family-plan-and-log.md",
        "run-plan.md",
        "results-summary.md",
        "final-audit.json",
        "README.md",
        "prompt-protocol-notes.json",
        "ledger.json",
        "controller-events.jsonl",
    ):
        files.add(root / name)
    files.update((root / "family-history").rglob("*"))
    files.update((root / "selections").rglob("*"))
    files.update((root / "manual-reviews").rglob("*"))
    files.update((root / "diagnostics").glob("*-comparison.jpg"))
    destination = root / "delivery/natural-200-samples.zip"
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(
        destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=4
    ) as bundle:
        for path in sorted(p for p in files if p.is_file()):
            bundle.write(path, path.relative_to(root).as_posix())
        code_files = list((code_root / "scripts/natural_omni").glob("benchmark_*.py"))
        code_files += [
            code_root / "scripts/natural_omni" / name
            for name in ("client.py", "bounded.py", "smoke.py", "serve.py")
        ]
        for path in code_files:
            bundle.write(path, "code/" + path.relative_to(code_root).as_posix())
    with zipfile.ZipFile(destination) as bundle:
        bad = bundle.testzip()
        if bad:
            raise ValueError(f"Archive CRC failed: {bad}")
        names = bundle.namelist()
        if len(names) != len(set(names)):
            raise ValueError("Duplicate archive paths")
    summary = {
        "families": 100,
        "selected_videos": 200,
        "advisory_reviews": 200,
        "quality_certified": False,
        "archive": str(destination.relative_to(root)),
        "archive_bytes": destination.stat().st_size,
        "archive_sha256": sha256(destination),
        "archive_entries": len(names),
        "crc_passed": True,
    }
    write_json(root / "delivery/verification.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["sheets", "logs", "package"])
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    args = parser.parse_args()
    function = {"sheets": family_sheets, "logs": family_logs, "package": package}[args.command]
    result = function(args.root)
    print(json.dumps(result if args.command == "package" else {"written": args.command}))


if __name__ == "__main__":
    main()
