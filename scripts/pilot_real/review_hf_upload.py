"""Publish the checksum-verified revised gallery set to the existing private dataset."""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from huggingface_hub import CommitOperationAdd, CommitOperationDelete, HfApi
from huggingface_hub.utils import disable_progress_bars
from prompt_guard import carry_prompt, head_prompt_index, report_needs_prompt
from review_release import validate

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "outputs/owner-review-20260922"
STATE = RUN / "hf-upload"
REPO = "xvreason/vbvr-natural-2500"
COLUMNS = ["video", "prompt", "source_prompt", "family", "sample", "variant", "domain_key",
           "domain_index", "width", "height", "fps", "frames", "seed", "video_sha256",
           "source_sha256", "review_status", "cohort"]


def prepare():
    gallery = json.loads((ROOT / "apps/family-review/data/revisions.json").read_text())
    release = json.loads((RUN / "release.json").read_text())
    units = []
    for family in gallery["designs"]:
        for sample in family["samples"]:
            if sample["status"] != "rendered":
                continue
            fid, sid = family["family"], sample["id"]
            base = release["overrides"].get(fid + "/" + sid, release["family_roots"][fid])
            folder = ROOT / base / (fid + "-S1") / sid
            checks = validate((fid, sid, folder))
            assert checks["video_sha256"] == sample["videoSha256"], (fid, sid, "stale gallery")
            report = json.loads((folder / "render.json").read_text())
            row = dict(video=f"videos/{fid}/{sid}/revised/video.mp4", prompt=sample["naturalPrompt"],
                       source_prompt=sample["sourcePrompt"], family=fid, sample=sid, variant="revised",
                       domain_key=report.get("environment", ""), domain_index="", width=1024, height=1024,
                       fps=report["fps"], frames=report["frames"], seed=report.get("seed", ""),
                       video_sha256=sample["videoSha256"], source_sha256=report["source_sha256"],
                       review_status="awaiting_owner_review", cohort="feedback_revision")
            provenance = {key: report[key] for key in ("bundle_sha256", "renderer", "engine", "samples",
                          "camera", "frame_cache", "fidelity_note") if key in report}
            units.append(dict(row=row, local_video=str(folder / "video.mp4"),
                              size=(folder / "video.mp4").stat().st_size,
                              checks=checks["checks"], provenance=provenance))
    assert len(units) == gallery["ready"] > 0
    selected = STATE / "selected-other-plan.json"
    if selected.exists():
        revised_families={d['family'] for d in gallery['designs']}
        units.extend(u for u in json.loads(selected.read_text())["units"] if u['row']['family'] not in revised_families)
    assert len({u["row"]["video"] for u in units}) == len(units)
    plan = dict(repo=REPO, expected=500 if selected.exists() else gallery["expected"],
                revision_expected=gallery["expected"], other_expected=500-gallery['expected'] if selected.exists() else 0,
                prepared_at=datetime.now(timezone.utc).isoformat(), units=units)
    STATE.mkdir(exist_ok=True)
    (STATE / "upload-plan.json").write_text(json.dumps(plan, indent=2) + "\n")
    print(f"Prepared {len(units)} verified selected videos ({sum(u['size'] for u in units):,} bytes)", flush=True)


def indexes(plan, units):
    text = io.StringIO()
    # Rows may carry meta-only prompt fields (render_flags, prompt_review); the CSV keeps COLUMNS.
    writer = csv.DictWriter(text, fieldnames=COLUMNS, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(u["row"] for u in units)
    families = sorted({u["row"]["family"] for u in units})
    revised = sum(u["row"].get("cohort", "feedback_revision") == "feedback_revision" for u in units)
    other = len(units) - revised
    manifest = dict(campaign="owner-review-20260922", expected_videos=plan["expected"],
                    uploaded_videos=len(units), uploaded_families=len(families), families=families,
                    feedback_revision_expected=plan.get("revision_expected", 380),
                    feedback_revision_uploaded=revised, other_selected_expected=plan.get("other_expected", 0),
                    other_selected_uploaded=other,
                    review_status="awaiting_owner_review", updated_at=datetime.now(timezone.utc).isoformat())
    readme = f"""---
license: other
task_categories:
  - image-to-video
  - text-to-video
language:
  - en
tags:
  - video-reasoning
  - vbvr
  - blender
  - synthetic
pretty_name: VBVR Natural — Owner-feedback revisions
configs:
  - config_name: default
    data_files: metadata.csv
---

# VBVR Natural — Current selected videos

This repository contains the current selected versions and owner-feedback revisions replacing the earlier
2,500-video campaign. The old campaign videos and their metadata have been removed
from the current dataset. The repository remains private.

**Available: {len(units)} / {plan['expected']} selected videos across {len(families)} families.**
The feedback revision scope is {plan.get('revision_expected',380)//5} families with five samples each:
**{revised} / {plan.get('revision_expected', 380)} revised clips** are available.
An additional **{other} / {plan.get('other_expected', 0)} clips** cover the {plan.get('other_expected',0)//5} families
outside that feedback list, using one selected version and five samples per family.
The other-session selections are preserved except G-174, whose five clips were explicitly
replaced by the newly requested kitchen revision. New completed revisions will be
added incrementally; this is not the former five-variants-per-sample set.

These are the natural videos currently made available for owner review. They have
passed source-reference, frame count/rate, resolution and checksum checks, plus
the family-specific checks listed in the metadata. They are **awaiting owner visual
review**, not claimed to be finally accepted. Known held or incomplete revisions
are excluded. Frame rates and durations follow each original abstract sample.

## Layout

- `videos/<family>/<sample>/<variant>/video.mp4`: selected natural clip, H.264, 1024 × 1024.
  Variants are `revised` or `selected`; `cohort` identifies membership in the feedback list.
- `metadata.csv`: one row per uploaded clip, including both prompts and SHA-256 hashes.
- `meta/<family>.jsonl`: per-sample provenance and the checks performed.
- `revision_manifest.json`: current progress and review status.
- [`rendering/`](rendering/README.md): rendering scripts, exact frozen source bundles,
  reproduction notes and a per-video source manifest.

The repository name is retained so existing users can find the replacement set.
"""
    return [CommitOperationAdd(path_in_repo="metadata.csv", path_or_fileobj=text.getvalue().encode()),
            CommitOperationAdd(path_in_repo="README.md", path_or_fileobj=readme.encode()),
            CommitOperationAdd(path_in_repo="revision_manifest.json",
                               path_or_fileobj=(json.dumps(manifest, indent=2) + "\n").encode())]


def replace_legacy(api, plan):
    inventory = json.loads((STATE / "before-inventory.json").read_text())
    info = api.dataset_info(REPO, files_metadata=True)
    assert info.private and info.sha == inventory["revision"], "Repository changed since inventory"
    old = [x for x in inventory["files"] if x["path"].endswith(".mp4")]
    assert len(old) == 2491
    assert all(re.fullmatch(r"videos/[GO]-\d+/\d{5}/[0-4]/video\.mp4", x["path"]) for x in old)
    assert not (STATE / "legacy-removal.json").exists(), "Legacy removal already recorded; use upload"
    commit = api.create_commit(REPO, repo_type="dataset", parent_commit=info.sha,
        operations=[CommitOperationDelete("videos/", is_folder=True),
                    CommitOperationDelete("meta/", is_folder=True), *indexes(plan, [])],
        commit_message="Remove previous 2,491 campaign videos before uploading owner-feedback revisions")
    after = api.dataset_info(REPO, files_metadata=True, revision=commit.oid)
    assert not any(s.rfilename.endswith(".mp4") for s in after.siblings)
    (STATE / "legacy-removal.json").write_text(json.dumps(dict(repo=REPO, previous_revision=info.sha,
        cleanup_revision=commit.oid, removed_videos=len(old), private=after.private), indent=2) + "\n")
    print(f"Removed {len(old)} legacy videos; cleanup commit {commit.oid}", flush=True)


def upload(api, plan):
    assert (STATE / "legacy-removal.json").exists(), "Run the authorized legacy removal first"
    info = api.dataset_info(REPO, files_metadata=True)
    assert info.private
    remote = {s.rfilename: s for s in info.siblings}
    expected = {u["row"]["video"] for u in plan["units"]}
    assert not {p for p in remote if p.endswith(".mp4")} - expected, "New external uploads found: refresh the combined plan before publishing indexes"
    for unit in plan["units"]:
        if unit.get("preserve_existing"):
            original = remote[unit["row"]["video"]]
            assert original.lfs and original.lfs.sha256 == unit["row"]["video_sha256"], "Preserved video changed; refresh the combined plan"
    assert not any(re.fullmatch(r"videos/[GO]-\d+/\d{5}/[0-4]/video\.mp4", p) for p in remote)
    published = {u["row"]["video"]: u for u in plan["units"] if u["row"]["video"] in remote
                 and remote[u["row"]["video"]].lfs
                 and remote[u["row"]["video"]].lfs.sha256 == u["row"]["video_sha256"]}
    remaining = [u for u in plan["units"] if u["row"]["video"] not in published]
    # The prompt column is owned by scripts/natural_prompts (tag natural-prompts-v2): keep
    # HEAD's prompt for every unchanged clip and leave new or re-rendered clips blank.
    prompt_index = head_prompt_index(api, REPO, info.sha)
    needs_prompt: list[str] = []
    for unit in plan["units"]:
        carry_prompt(prompt_index, unit["row"], needs_prompt)
    parent = info.sha
    for start in range(0, len(remaining), 50):
        batch = remaining[start:start + 50]
        operations = [CommitOperationAdd(path_in_repo=u["row"]["video"], path_or_fileobj=u["local_video"]) for u in batch]
        current = dict(published)
        current.update({u["row"]["video"]: u for u in batch})
        # Keep a complete provenance index, including clips preserved from the
        # other session (which may have supplied CSV rows without family JSONL).
        for family in {u["row"]["family"] for u in current.values()}:
            rows = [dict(**u["row"], checks=u["checks"], provenance=u["provenance"])
                    for u in current.values() if u["row"]["family"] == family]
            payload = "".join(json.dumps(row) + "\n" for row in rows)
            operations.append(CommitOperationAdd(path_in_repo=f"meta/{family}.jsonl", path_or_fileobj=payload.encode()))
        operations.extend(indexes(plan, list(current.values())))
        commit = api.create_commit(REPO, repo_type="dataset", parent_commit=parent, operations=operations,
            commit_message=f"Upload current selected natural videos ({len(current)}/{plan['expected']} available)", num_threads=5)
        parent = commit.oid
        published = current
        (STATE / "upload-progress.json").write_text(json.dumps(dict(revision=parent, uploaded=len(published),
            target=len(plan["units"])), indent=2) + "\n")
        print(f"Uploaded {len(published)}/{len(plan['units'])}; commit {parent}", flush=True)
    report_needs_prompt(needs_prompt)
    verify(api, plan)
    from review_hf_code import sync
    sync(api, plan)


def verify(api, plan):
    info = api.dataset_info(REPO, files_metadata=True)
    remote = {s.rfilename: s for s in info.siblings if s.rfilename.endswith(".mp4")}
    expected = {u["row"]["video"] for u in plan["units"]}
    assert info.private and set(remote) == expected
    for u in plan["units"]:
        f = remote[u["row"]["video"]]
        assert f.size == u["size"] and f.lfs.sha256 == u["row"]["video_sha256"], f.rfilename
    (STATE / "verification.json").write_text(json.dumps(dict(repo=REPO, revision=info.sha,
        videos=len(remote), private=info.private, all_sha256_match=True, legacy_videos_remaining=0), indent=2) + "\n")
    print(f"Verified {len(remote)} revised video hashes; zero legacy videos remain", flush=True)


def main():
    disable_progress_bars()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "replace-legacy", "upload", "verify"])
    args = parser.parse_args()
    if args.action == "prepare":
        prepare()
        return
    token = Path("~/.cache/huggingface/xvreason_token").expanduser().read_text().strip()
    api = HfApi(token=token)
    plan = json.loads((STATE / "upload-plan.json").read_text())
    assert plan["repo"] == REPO
    {"replace-legacy": replace_legacy, "upload": upload, "verify": verify}[args.action](api, plan)


if __name__ == "__main__":
    main()
