#!/usr/bin/env python3
"""Package a frozen Omni collector selection and publish it to a new HF dataset.

The selection is frozen separately with the existing r12_collect candidate policy.
No generation or campaign state is changed. Packaging and uploading are separate.
"""

from __future__ import annotations

import argparse
import base64
import concurrent.futures
import csv
import hashlib
import json
import shutil
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
WORKTREE = BASE.parent / "vbvr-natural-omni-photoreal"


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clean(value):
    """Remove credentials, inline media and machine-specific root prefixes."""
    if isinstance(value, dict):
        result = {}
        for k, v in value.items():
            if k.lower() in {"api_key", "token", "authorization", "x-goog-api-key", "secret"}:
                continue
            if k == "data" and isinstance(v, str) and len(v) > 256:
                try:
                    raw = base64.b64decode(v, validate=True)
                    result.update(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
                    continue
                except ValueError:
                    pass
            result[k] = clean(v)
        return result
    if isinstance(value, list):
        return [clean(v) for v in value]
    if isinstance(value, str):
        for root in [
            str(BASE),
            str(WORKTREE),
            "/Users/kuntalkokate/svcl-projects/vbvr-realignment",
            "/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-photoreal",
        ]:
            value = value.replace(root + "/", "workspace/")
        return value
    return value


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def probe(path):
    import cv2

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError(f"Cannot open {path}")
    result = dict(
        width=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
        height=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        fps=cap.get(cv2.CAP_PROP_FPS),
        frames=int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
    )
    cap.release()
    if result["fps"] <= 0 or result["frames"] <= 0:
        raise ValueError(f"Empty video: {path}")
    result["duration_s"] = round(result["frames"] / result["fps"], 6)
    subprocess.run(
        ["ffmpeg", "-v", "error", "-xerror", "-i", str(path), "-map", "0:v:0", "-f", "null", "-"],
        check=True,
        capture_output=True,
    )
    return result


def package(snapshot, out):
    frozen = json.loads(snapshot.read_text())
    selected = frozen["accepted"]
    assert len({r["key"] for r in selected}) == len(selected)
    assert all(r["score"] in (4, 5) for r in selected)
    sys.path.insert(0, str(WORKTREE / "src"))
    from think_gen.omni_photoreal import sources

    items = sources.load_items(BASE / "outputs")
    provenance = []
    records = []
    for i, pick in enumerate(selected, 1):
        family, sample = pick["key"].split("/")
        src = Path(pick["video"])
        item = src
        while item.name != sample:
            item = item.parent
        video = f"videos/{family}/{sample}.mp4"
        dst = out / video
        dst.parent.mkdir(parents=True, exist_ok=True)
        before = digest(src)
        shutil.copyfile(src, dst)
        if digest(dst) != before or digest(src) != before:
            raise ValueError(f"Source changed during snapshot: {src}")
        evidence = f"production/{family}/{sample}"
        copied = []
        for folder in ["plan", "design", "review", "attempts", "segments", "calls"]:
            for p in sorted((item / folder).rglob("*.json")):
                # Provider response files are unnecessary; use saved sanitized requests/receipts.
                if p.name.startswith(("response", "failure")):
                    continue
                rel = p.relative_to(item)
                try:
                    data = json.loads(p.read_text())
                except (ValueError, OSError):
                    continue
                dest = out / evidence / rel
                write_json(dest, clean(data))
                provenance.append(
                    {
                        "path": str(dest.relative_to(out)),
                        "original_sha256": digest(p),
                        "transformation": "sanitize",
                    }
                )
                copied.append(str(dest.relative_to(out)))
        for name in ["final.json", "state.json", "prep.json", "input.json", "round11.json"]:
            p = item / name
            if p.exists():
                write_json(out / evidence / name, clean(json.loads(p.read_text())))
        # Keep each exact image referenced by a saved request, plus current keyframes.
        wanted = set()

        def hashes(v):
            if isinstance(v, dict):
                if v.get("type") == "image" and v.get("sha256"):
                    wanted.add(v["sha256"])
                for child in v.values():
                    hashes(child)
            elif isinstance(v, list):
                for child in v:
                    hashes(child)

        for rel in copied:
            if rel.endswith("request.json"):
                hashes(json.loads((out / rel).read_text()))
        anchors = set()
        for p in sorted(item.rglob("*")):
            if p.suffix.lower() not in {".png", ".jpg", ".jpeg"} or not p.is_file():
                continue
            # Provider input images live in design/, calls/, or frames/.
            if p.relative_to(item).parts[0] in {"review", "attempts", "guide"}:
                continue
            h = digest(p)
            if h in wanted or (
                p.parent.name == "design"
                and (
                    p.name in {"natural_first.png", "natural_last.png", "composed_last.png"}
                    or p.name.startswith(("composed_k", "k0"))
                )
            ):
                dest = out / evidence / p.relative_to(item)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, dest)
                anchors.add(h)
        rec = dict(
            item_id=pick["key"],
            family=family,
            sample_id=sample,
            video=video,
            video_sha256=before,
            video_bytes=dst.stat().st_size,
            score=pick["score"],
            source=pick["source"],
            run=pick["run"],
            attempt=pick["attempt"],
            steps=pick["steps"],
            source_task=items[pick["key"]].source_prompt,
            inherited_blender_prompt=items[pick["key"]].prompt,
            review_summary=pick["summary"],
            production=evidence,
            n_reviewed_candidates=pick["n_candidates"],
            original_video=str(src.relative_to(WORKTREE / "outputs")),
            request_image_hashes=len(wanted),
            missing_historical_image_hashes=sorted(wanted - anchors),
        )
        write_json(
            out / evidence / "selection.json",
            {
                **rec,
                "selection_rank": {
                    "better_than_round11": pick["better"],
                    "final_preference": pick["final"],
                },
            },
        )
        records.append(rec)
        if i % 50 == 0:
            print(f"Packaged {i}/{len(selected)}", flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        checks = list(pool.map(probe, [out / r["video"] for r in records]))
    for rec, checked in zip(records, checks):
        rec.update(checked)
    with (out / "data.jsonl").open("w") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    columns = [
        "video",
        "item_id",
        "family",
        "sample_id",
        "source_task",
        "score",
        "source",
        "run",
        "attempt",
        "steps",
        "duration_s",
        "fps",
        "frames",
        "width",
        "height",
        "video_sha256",
        "production",
    ]
    with (out / "metadata.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        w.writerows(records)
    coverage = []
    picked = {r["key"]: r for r in frozen["all_reviewed"]}
    for key in frozen["canonical_items"]:
        r = picked.get(key)
        coverage.append(
            dict(
                item_id=key,
                released=bool(r and r["score"] >= 4),
                best_score=r["score"] if r else None,
                status="accepted"
                if r and r["score"] >= 4
                else "below_acceptance"
                if r
                else "no_reviewed_video",
            )
        )
    write_json(out / "coverage.json", coverage)
    stats = dict(
        accepted_videos=len(records),
        canonical_items=len(coverage),
        excluded_items=len(coverage) - len(records),
        families=len({r["family"] for r in records}),
        by_score=dict(Counter(str(r["score"]) for r in records)),
        by_source=dict(Counter(r["source"] for r in records)),
        by_run=dict(Counter(r["run"] for r in records)),
        video_bytes=sum(r["video_bytes"] for r in records),
        snapshot_sha256=digest(snapshot),
        snapshot_at=datetime.fromtimestamp(snapshot.stat().st_mtime, timezone.utc).isoformat(),
        packaged_at=datetime.now(timezone.utc).isoformat(),
        decode_verified_videos=len(checks),
        historical_request_images_missing=sum(
            len(r["missing_historical_image_hashes"]) for r in records
        ),
    )
    write_json(out / "release.json", stats)
    write_json(out / "provenance" / "sanitized-artifacts.json", provenance)
    source_dest = out / "code" / "src" / "think_gen" / "omni_photoreal"
    source_dest.mkdir(parents=True, exist_ok=True)
    (source_dest.parent / "__init__.py").write_text("")
    for p in (WORKTREE / "src/think_gen/omni_photoreal").glob("*.py"):
        shutil.copyfile(p, source_dest / p.name)
    for root, files in [
        (
            WORKTREE,
            [
                "scripts/omni_photoreal/r12_collect.py",
                "scripts/omni_photoreal/r11_page.py",
                "docs/omni-r11-review-rubric.md",
                "docs/omni-composed-frames.md",
                "docs/omni-step-keyframes.md",
            ],
        ),
        (
            BASE,
            [
                "scripts/natural_prompts/run_omni_round10_codex.py",
                "scripts/natural_prompts/run_stepwise_repairs.py",
                "scripts/natural_prompts/round11_google_transport.py",
                "scripts/natural_prompts/eval500_protocol.py",
                "scripts/natural_prompts/run_eval500.py",
                "scripts/natural_prompts/eval500_dedupe.py",
                "scripts/natural_prompts/eval500_prompts.py",
                "scripts/natural_prompts/eval500_stages.py",
                "configs/omni-eval500-method-v1.json",
                "docs/omni-natural-evaluation-method.md",
            ],
        ),
    ]:
        for rel in files:
            dest = out / "code" / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / rel, dest)
    shutil.copyfile(Path(__file__), out / "code" / "publish_accepted_omni.py")
    print(json.dumps(stats, indent=2), flush=True)


def checksums(out):
    entries = {
        str(p.relative_to(out)): digest(p)
        for p in sorted(out.rglob("*"))
        if p.is_file() and p.name != "SHA256SUMS"
    }
    (out / "SHA256SUMS").write_text("".join(f"{h}  {name}\n" for name, h in entries.items()))
    return entries


def publish(out, repo, resume=False):
    from huggingface_hub import CommitOperationAdd, HfApi

    api = HfApi(token=(Path.home() / ".cache/huggingface/xvreason_token").read_text().strip())
    try:
        existing = api.dataset_info(repo)
    except Exception as error:
        from huggingface_hub.errors import RepositoryNotFoundError

        if not isinstance(error, RepositoryNotFoundError):
            raise
        existing = None
    else:
        if (
            not resume
            or not existing.private
            or any(p.rfilename != ".gitattributes" for p in existing.siblings)
        ):
            raise ValueError(f"Refusing to replace an existing repository: {repo}")
    expected = checksums(out)
    if existing is None:
        api.create_repo(repo, repo_type="dataset", private=True, exist_ok=False)
    count = json.loads((out / "release.json").read_text())["accepted_videos"]
    print(f"Uploading {count} videos and {len(expected)} release files to {repo}", flush=True)
    result = api.create_commit(
        repo_id=repo,
        repo_type="dataset",
        operations=[
            CommitOperationAdd(path_in_repo=str(p.relative_to(out)), path_or_fileobj=str(p))
            for p in sorted(out.rglob("*"))
            if p.is_file()
        ],
        commit_message=f"Release {count} accepted Omni videos with production evidence",
    )
    print(f"Committed {result.oid}; verifying every remote file", flush=True)
    info = api.dataset_info(repo, revision=result.oid, files_metadata=True)
    actual = {p.rfilename: p for p in info.siblings}
    failures = []
    for name, sha in expected.items():
        p = actual.get(name)
        if p is None:
            failures.append(name)
            continue
        if p.lfs:
            good = p.lfs.sha256 == sha
        else:
            git_sha = hashlib.sha1(
                b"blob "
                + str((out / name).stat().st_size).encode()
                + b"\0"
                + (out / name).read_bytes()
            ).hexdigest()
            good = p.blob_id == git_sha
        if not good:
            failures.append(name)
    if failures:
        raise ValueError(f"Remote verification failed: {failures}")
    for name in [
        "README.md",
        "METHOD.md",
        "metadata.csv",
        "data.jsonl",
        "release.json",
        "SHA256SUMS",
    ]:
        downloaded = api.hf_hub_download(repo, name, repo_type="dataset", revision=result.oid)
        if digest(downloaded) != digest(out / name):
            raise ValueError(f"Read-back mismatch: {name}")
    receipt = dict(
        repo=repo,
        commit=result.oid,
        private=info.private,
        verified_files=len(expected),
        url=f"https://huggingface.co/datasets/{repo}",
        completed_at=datetime.now(timezone.utc).isoformat(),
    )
    write_json(out.parent / "upload-receipt.json", receipt)
    print(json.dumps(receipt, indent=2))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=["package", "checksums", "publish"])
    p.add_argument("--snapshot", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--repo", default="xvreason/vbvr-natural-omni")
    p.add_argument("--resume", action="store_true", help="Resume an empty private repository")
    a = p.parse_args()
    if a.command == "package":
        package(a.snapshot, a.out)
    elif a.command == "checksums":
        print(len(checksums(a.out)))
    else:
        publish(a.out, a.repo, a.resume)


if __name__ == "__main__":
    main()
