#!/usr/bin/env python3
"""Add the reviewed reasoning bundle to the existing frozen Omni HF dataset."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE))
from scripts.omni_reasoning.build import (  # noqa: E402
    INPUT_FIELDS,
    digest,
    read_rows,
    validate_rows,
    write_json,
)

SOURCE = BASE / "outputs/omni-release-20261007/repo"
WORK = BASE / "outputs/omni-reasoning-20261007"
BUNDLE = WORK / "repo"
STAGE = WORK / "upload"


def checksum_entries(path):
    return {
        name: sha for sha, name in (line.split("  ", 1) for line in path.read_text().splitlines())
    }


def prepare():
    rows = read_rows(BUNDLE / "data.jsonl")
    originals = read_rows(SOURCE / "data.jsonl")
    validate_rows(rows, originals)
    for row, original in zip(rows, originals):
        if any(row.get(k) != v for k, v in original.items()):
            raise ValueError(f"Original provenance changed: {original['item_id']}")
    safe = read_rows(BUNDLE / "model_inputs.jsonl")
    assert len(safe) == 409 and all(set(r) == set(INPUT_FIELDS) for r in safe)
    summary = json.loads((BUNDLE / "revision/validation.json").read_text())
    assert summary["media_verified"] == 409 and summary["source_manifest_unchanged"]
    receipts = {r["item_id"]: r for r in read_rows(BUNDLE / "revision/media-verification.jsonl")}
    for row in rows:
        assert digest(BUNDLE / row["first_frame"]) == receipts[row["item_id"]]["first_frame_sha256"]
        assert (BUNDLE / row["prompt_file"]).read_text() == row["prompt"] + "\n"
    for path in BUNDLE.rglob("*"):
        if not path.is_file() or "videos" in path.relative_to(BUNDLE).parts:
            continue
        dest = STAGE / path.relative_to(BUNDLE)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)

    # Retain the original dataset-card front matter and all production documentation.
    readme = (SOURCE / "README.md").read_text()
    readme = readme.replace(
        "This release does not claim to provide a reviewed training-prompt set "
        "for all 409 final videos.",
        "Revised reasoning evaluation prompts are now provided separately, as described below.",
    )
    section = """## Revised reasoning evaluation prompts

Revision **omni-reasoning-r1** supplies a revised reasoning prompt for every one of
the **409 videos across 97 families** (208 In-Domain and 201 Out-of-Domain items).
The prompts adapt the prior Blender reasoning revision to the selected Omni scene
without supplying inferred answers, routes or worked calculations. Task rules,
numeric inputs, required intermediate steps and preservation constraints remain.

- [`model_inputs.jsonl`](model_inputs.jsonl): generation inputs only—item identity,
  split, lossless decoded first-frame path and revised `prompt`.
- [`eval_items.jsonl`](eval_items.jsonl): the same inputs plus ground-truth video
  paths and hashes, for the evaluation runner.
- `prompts/<family>/<sample>.txt`: one revised plain-text prompt per video.
- `first_frames/<family>/<sample>.png`: the decoded first frame of that video.
- `data.jsonl` and `metadata.csv`: revised `prompt`, prompt revision and input paths
  alongside the original production provenance.
- [`revision/prompts.jsonl`](revision/prompts.jsonl): full prompt provenance,
  domain adaptations and per-item flags.
- [`revision/REPORT.md`](revision/REPORT.md): review scope, coverage and conflicts.
- `revision/validation.json` and `revision/media-verification.jsonl`: integrity checks.

Paths are relative to this dataset repository. Use **only `model_inputs.jsonl` and
its referenced first frames** to condition a generation model. Full provenance
records, production requests and reviews contain solution or ground-truth
information and must not enter model conditioning.

This revision received a Codex frame/text review. Independent review, human review
and empirical reasoning probes have not been run. There are **35 reference-process
conflicts and two output conflicts**; all 409 items remain included, and flags do
not automatically waive a scoring requirement. Source-task ambiguity flags remain
source caveats. Original videos and production evidence are unchanged. The VBVR
EvalKit adaptation and model evaluations are separate work and have not been run.

"""
    assert readme.count("## Download and inspect") == 1
    (STAGE / "README.md").write_text(
        readme.replace("## Download and inspect", section + "## Download and inspect")
    )

    # Preserve every existing CSV column rather than replacing the production index.
    with (SOURCE / "metadata.csv").open(newline="") as f:
        reader = csv.DictReader(f)
        columns = list(reader.fieldnames)
        old_csv = list(reader)
    with (BUNDLE / "metadata.csv").open(newline="") as f:
        added_columns = list(csv.DictReader(f).fieldnames)
    columns.extend(k for k in added_columns if k not in columns)
    by_id = {r["item_id"]: r for r in rows}
    with (STAGE / "metadata.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows({**by_id[r["item_id"]], **r} for r in old_csv)

    entries = checksum_entries(SOURCE / "SHA256SUMS")
    entries.update(
        {
            str(p.relative_to(STAGE)): digest(p)
            for p in STAGE.rglob("*")
            if p.is_file() and p.name != "SHA256SUMS"
        }
    )
    (STAGE / "SHA256SUMS").write_text(
        "".join(f"{sha}  {name}\n" for name, sha in sorted(entries.items()))
    )
    return entries


def matches_remote(remote, local, sha):
    if remote.lfs:
        return remote.lfs.sha256 == sha
    content = local.read_bytes()
    git_sha = hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()
    return remote.blob_id == git_sha


def publish():
    from huggingface_hub import CommitOperationAdd, HfApi

    entries = prepare()
    original_receipt = json.loads((SOURCE.parent / "upload-receipt.json").read_text())
    repo = original_receipt["repo"]
    parent = original_receipt["commit"]
    api = HfApi(token=(Path.home() / ".cache/huggingface/xvreason_token").read_text().strip())
    info = api.dataset_info(repo, files_metadata=True)
    if info.sha != parent or not info.private:
        raise ValueError("Remote baseline changed; reconcile the new HEAD before publishing")
    before = {p.rfilename: p for p in info.siblings}
    original_entries = checksum_entries(SOURCE / "SHA256SUMS")
    for name, sha in original_entries.items():
        if name not in before or not matches_remote(before[name], SOURCE / name, sha):
            raise ValueError(f"Remote source snapshot differs: {name}")
    for name in ["data.jsonl", "metadata.csv", "README.md", "release.json", "SHA256SUMS"]:
        path = Path(api.hf_hub_download(repo, name, repo_type="dataset", revision=parent))
        if digest(path) != digest(SOURCE / name):
            raise ValueError(f"Remote baseline read-back differs: {name}")
    files = sorted(p for p in STAGE.rglob("*") if p.is_file())
    operations = [
        CommitOperationAdd(path_in_repo=str(p.relative_to(STAGE)), path_or_fileobj=str(p))
        for p in files
    ]
    print(f"Uploading {len(files)} prompt, first-frame and manifest files to {repo}", flush=True)
    api.preupload_lfs_files(repo, operations, repo_type="dataset", num_threads=6)
    result = api.create_commit(
        repo_id=repo,
        repo_type="dataset",
        parent_commit=parent,
        operations=operations,
        commit_message="Add revised reasoning prompts and evaluation inputs for 409 Omni videos",
        commit_description=(
            "Preserve all selected videos and production evidence. Add Omni reasoning r1 prompts, "
            "lossless conditioning first frames, safe generation/evaluation manifests, "
            "provenance, and recorded reference conflicts."
        ),
    )
    print(f"Committed {result.oid}; verifying uploaded and unchanged files", flush=True)
    after_info = api.dataset_info(repo, revision=result.oid, files_metadata=True)
    after = {p.rfilename: p for p in after_info.siblings}
    uploads = {str(p.relative_to(STAGE)): p for p in files}
    for name, sha in entries.items():
        local = uploads.get(name, SOURCE / name)
        if name not in after or not matches_remote(after[name], local, sha):
            raise ValueError(f"Remote verification failed: {name}")
    protected = set(before) - set(uploads)
    for name in protected:
        if (
            name not in after
            or after[name].blob_id != before[name].blob_id
            or after[name].lfs != before[name].lfs
        ):
            raise ValueError(f"Unmodified source file changed: {name}")
    read_back = [
        "README.md",
        "data.jsonl",
        "metadata.csv",
        "model_inputs.jsonl",
        "eval_items.jsonl",
        "revision/prompts.jsonl",
        "revision/validation.json",
        "revision/REPORT.md",
        "SHA256SUMS",
        "prompts/G-3/00000.txt",
        "first_frames/G-3/00000.png",
    ]
    for name in read_back:
        path = Path(api.hf_hub_download(repo, name, repo_type="dataset", revision=result.oid))
        if digest(path) != digest(STAGE / name):
            raise ValueError(f"Uploaded read-back differs: {name}")
    receipt = {
        "repo": repo,
        "commit": result.oid,
        "parent_commit": parent,
        "private": after_info.private,
        "prompt_revision": "omni-reasoning-r1",
        "prompts": 409,
        "uploaded_files": len(files),
        "verified_checksum_entries": len(entries),
        "unchanged_existing_files": len(protected),
        "unchanged_videos": 409,
        "read_back_verified": read_back,
        "url": f"https://huggingface.co/datasets/{repo}",
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
    write_json(WORK / "upload-receipt.json", receipt)
    print(json.dumps(receipt, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "publish"])
    args = parser.parse_args()
    if args.command == "publish":
        publish()
    else:
        print(f"Prepared {len(prepare())} checksum entries in {STAGE}")


if __name__ == "__main__":
    main()
