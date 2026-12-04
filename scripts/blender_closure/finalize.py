"""Assemble a separately versioned release only from hash-bound accepted repairs."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
from pathlib import Path

import cv2
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "outputs/blender-closure-20261026"
REVISION = "blender-closure-r2"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked_edits(source: Path, document: dict) -> dict:
    edits = {}
    for entry in document["edits"]:
        key = entry["family"], entry["sample"]
        if entry["domain"] != "blender" or key in edits:
            raise ValueError(f"Invalid or duplicate edit: {key}")
        files = list(source.glob(f"blender/*/{key[0]}_*/{key[1]}/prompt.txt"))
        if len(files) != 1 or files[0].read_text().strip() != entry["before"]:
            raise ValueError(f"Prompt precondition failed: {key}")
        if not entry["prompt"].strip() or entry["before"] == entry["prompt"]:
            raise ValueError(f"Empty or ineffective edit: {key}")
        edits[key] = entry
    return edits


def verify_video(video: Path, meta: dict, receipt: dict) -> Image.Image:
    if receipt.get("verdict") != "accepted" or receipt.get("video_sha256") != sha(video):
        raise ValueError(f"Missing acceptance or changed video: {video}")
    cap = cv2.VideoCapture(str(video))
    if abs(cap.get(cv2.CAP_PROP_FPS) - float(meta["fps"])) > 1e-6:
        raise ValueError(f"Frame rate mismatch: {video}")
    count = 0
    first = None
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if frame.shape[:2] != (int(meta["height"]), int(meta["width"])):
            raise ValueError(f"Resolution mismatch: {video}")
        if frame.max() < 8:
            raise ValueError(f"Black frame {count}: {video}")
        if first is None:
            first = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        count += 1
    cap.release()
    if count != int(meta["frames"]) or first is None:
        raise ValueError(f"Frame count mismatch: {count}, {video}")
    return first


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=ROOT / "outputs/vbvr-domain-transfer")
    parser.add_argument(
        "--destination", type=Path, default=ROOT / "outputs/vbvr-domain-transfer-blender-r2"
    )
    parser.add_argument("--acceptance", type=Path, default=RUN / "acceptance.json")
    args = parser.parse_args()
    if args.destination.exists():
        raise FileExistsError(args.destination)
    edit_document = json.loads((RUN / "prompt-edits.json").read_text())
    edits = checked_edits(args.source, edit_document)
    ledger = json.loads((RUN / "ledger.json").read_text())
    closed = {
        "accepted_reference_repair",
        "accepted_no_action_control",
        "accepted_prompt_edit",
        "accepted_prompt_clarification",
    }
    if len(ledger["items"]) != 36 or any(item["status"] not in closed for item in ledger["items"]):
        raise ValueError("The 36-case closure ledger still has unresolved decisions")
    accepted = json.loads(args.acceptance.read_text())["items"]
    expected = {(u[1], u[2]) for u in json.loads((RUN / "units.json").read_text())}
    repairs = {(a["family"], a["sample"]): a for a in accepted}
    expected_bundle = json.loads((RUN / "bundle.json").read_text())["sha256"]
    if set(repairs) != expected or len(repairs) != len(accepted):
        raise ValueError("Repair coverage mismatch or duplicate acceptance")
    # Validate every media asset before creating the candidate release.
    media = {}
    for key, receipt in repairs.items():
        original = next(args.source.glob(f"blender/*/{key[0]}_*/{key[1]}/meta.json"))
        meta = json.loads(original.read_text())
        folder = ROOT / receipt["render_directory"]
        report = json.loads((folder / "render.json").read_text())
        if (
            report["bundle_sha256"] != receipt["bundle_sha256"]
            or receipt["bundle_sha256"] != expected_bundle
        ):
            raise ValueError(f"Bundle mismatch: {key}")
        if report["source_sha256"] != meta["source_sha256"]:
            raise ValueError(f"Source mismatch: {key}")
        first = verify_video(folder / "video.mp4", meta, receipt)
        media[key] = (folder, report, first)
    staging = args.destination.with_name(args.destination.name + ".assembling")
    if staging.exists():
        raise FileExistsError(f"Inspect previous incomplete staging before retrying: {staging}")
    shutil.copytree(args.source, staging)
    rows = list(csv.DictReader((staging / "index.csv").open()))
    if len(rows) != 500 or len({(r["family"], r["sample"]) for r in rows}) != 500:
        raise ValueError("Expected 500 unique release rows")
    for row in rows:
        key = row["family"], row["sample"]
        item = (staging / row["blender_video"]).parent
        meta = json.loads((item / "meta.json").read_text())
        if key in edits:
            edit = edits[key]
            row["blender_prompt"] = edit["prompt"]
            (item / "prompt.txt").write_text(edit["prompt"] + "\n")
            meta["closure_prompt_revision"] = dict(
                revision=REVISION, before=edit["before"], reason=edit["reason"]
            )
        if key in media:
            folder, report, first = media[key]
            shutil.copy2(folder / "video.mp4", item / "video.mp4")
            first.save(item / "first_frame.png")
            row["blender_video_sha256"] = sha(item / "video.mp4")
            meta["closure_previous_video_sha256"] = meta["video_sha256"]
            meta["video_sha256"] = row["blender_video_sha256"]
            meta["provenance"] = report
            meta["closure_acceptance"] = repairs[key]
            bundle = RUN / "source/input" / key[0] / key[1] / "input.json"
            # Keep task input and media provenance synchronized.
            shutil.copy2(bundle, item / "input.json")
        if key in edits or key in media:
            (item / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    with (staging / "index.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    prompt_rows = [
        json.loads(line) for line in (staging / "prompts/blender.jsonl").read_text().splitlines()
    ]
    for row in prompt_rows:
        key = row["family"], row["sample"]
        if key in edits:
            row["prompt_before_blender_r2"] = row["prompt"]
            row["prompt"] = edits[key]["prompt"]
        row["prompt_revision"] = REVISION
    (staging / "prompts/blender.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in prompt_rows)
    )
    release = json.loads((staging / "release.json").read_text())
    release["blender_revision"] = dict(
        id=REVISION,
        reference_videos_repaired=len(media),
        prompts_changed=len(edits),
        source=str(args.source),
        source_manifest_sha256=sha(args.source / "SHA256SUMS"),
    )
    (staging / "release.json").write_text(json.dumps(release, indent=2) + "\n")
    readme = (staging / "README.md").read_text()
    readme = readme.replace(
        "`prompts-r1` natural; earlier VisualShift prompt kept",
        "`blender-closure-r2` (13 prompt edits); earlier prompts retained",
    )
    readme = readme.replace(
        "Within an item, all three clips are twins: same task, same latent state, "
        "same answer, but a\ndifferent look.",
        "Items are paired by their abstract source. Consult the domain review records for scene\n"
        "adaptations and remaining fidelity limitations.",
    )
    note = (
        "\nBlender revision `blender-closure-r2` (2026-10-26) replaces 33 reference videos and\n"
        "revises 13 prompts, resolving the 36 outstanding Blender cases from the October 23\n"
        "review. The other 464 Blender items retain that review’s decisions. Abstract and\n"
        "photoreal files remain byte-identical. Evidence and prior prompts are under\n"
        "`prompts/blender-closure-r2/`; this artifact revision does not qualify an evaluator.\n"
    )
    readme = readme.replace("## Layout", note + "\n## Layout", 1)
    (staging / "README.md").write_text(readme)
    evidence = staging / "prompts" / REVISION
    evidence.mkdir()
    for name in ["prompt-edits.json", "ledger.json", "acceptance.json", "source-provenance.json"]:
        shutil.copy2(RUN / name, evidence / name)
    applied_edits = json.loads((evidence / "prompt-edits.json").read_text())
    applied_edits["status"] = "applied"
    applied_edits["applied_revision"] = REVISION
    (evidence / "prompt-edits.json").write_text(json.dumps(applied_edits, indent=2) + "\n")
    if sha(RUN / "bundle.tar.gz") != expected_bundle:
        raise ValueError("The local source archive changed after rendering")
    for name in [
        "media-audit.json",
        "source-integrity.json",
        "source-patches.diff",
        "bundle.tar.gz",
        "blender-closure-videos-r5.json",
        "o61-slot-audit.jpg",
    ]:
        shutil.copy2(RUN / name, evidence / name)
    shutil.copytree(RUN / "full-review", evidence / "full-review")
    lookup = {(r["family"], r["sample"]): r for r in prompt_rows}
    for row in rows:
        key = row["family"], row["sample"]
        item = (staging / row["blender_video"]).parent
        if (
            row["blender_prompt"] != (item / "prompt.txt").read_text().strip()
            or row["blender_prompt"] != lookup[key]["prompt"]
        ):
            raise ValueError(f"Prompt representation mismatch: {key}")
    original_rows = {
        (r["family"], r["sample"]): r for r in csv.DictReader((args.source / "index.csv").open())
    }
    allowed = {"README.md", "index.csv", "release.json", "prompts/blender.jsonl"}
    for row in rows:
        key = row["family"], row["sample"]
        for name, value in row.items():
            if (
                name not in ("blender_prompt", "blender_video_sha256")
                and value != original_rows[key][name]
            ):
                raise ValueError(f"Out-of-scope index mutation: {key}, {name}")
        folder = Path(row["blender_video"]).parent
        if key in media:
            allowed.update(
                str(folder / name)
                for name in ("video.mp4", "first_frame.png", "input.json", "meta.json")
            )
        if key in edits:
            allowed.update(str(folder / name) for name in ("prompt.txt", "meta.json"))
    originals = {
        name: digest
        for digest, name in (
            line.split("  ", 1) for line in (args.source / "SHA256SUMS").read_text().splitlines()
        )
    }
    changed = []
    untouched = 0
    manifest = []
    unchanged = 0
    for p in sorted(staging.rglob("*")):
        if not p.is_file() or p.name == "SHA256SUMS":
            continue
        rel = p.relative_to(staging)
        digest = sha(p)
        # Entire other domains and their prompt manifests must remain byte-identical.
        if rel.parts[0] in ("abstract", "photoreal") or str(rel) in (
            "prompts/abstract.jsonl",
            "prompts/photoreal.jsonl",
        ):
            if digest != sha(args.source / rel):
                raise ValueError(f"Out-of-scope mutation: {rel}")
            unchanged += 1
        if rel.as_posix() in originals:
            if digest != originals[rel.as_posix()]:
                if rel.as_posix() not in allowed:
                    raise ValueError(f"Unexpected file change: {rel}")
                changed.append(rel.as_posix())
            else:
                untouched += 1
        elif not rel.is_relative_to(Path("prompts") / REVISION):
            raise ValueError(f"Unexpected added file: {rel}")
        manifest.append(f"{digest}  {rel.as_posix()}\n")
    summary = dict(
        revision=REVISION,
        base_manifest_sha256=sha(args.source / "SHA256SUMS"),
        source_files_checked=len(originals),
        unchanged_source_files=untouched,
        changed_source_files=changed,
        unchanged_other_domain_files=unchanged,
        repaired_videos=len(media),
        edited_prompts=len(edits),
        all_500_prompt_representations_consistent=True,
    )
    summary_file = evidence / "finalization.json"
    summary_file.write_text(json.dumps(summary, indent=2) + "\n")
    manifest.append(f"{sha(summary_file)}  {summary_file.relative_to(staging).as_posix()}\n")
    (staging / "SHA256SUMS").write_text("".join(manifest))
    staging.rename(args.destination)
    print(
        json.dumps(
            dict(
                destination=str(args.destination),
                repaired_videos=len(media),
                edited_prompts=len(edits),
                unchanged_other_domain_files=unchanged,
            )
        )
    )


if __name__ == "__main__":
    main()
