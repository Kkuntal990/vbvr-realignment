"""Sync readable render source and the exact bundles used by uploaded review clips."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import tarfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from huggingface_hub import CommitOperationAdd, HfApi
from huggingface_hub.utils import disable_progress_bars

from review_hf_upload import REPO, ROOT, RUN, STATE, indexes
from cluster import ASSET_SHA


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inspect_text(name, data):
    assert not re.search(rb"hf_[A-Za-z0-9]{30,}|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----", data), name
    assert not any(p in {".env", ".git", ".ssh", "credentials", "token"} for p in PurePosixPath(name).parts), name


def prepare(plan):
    payloads = {}
    current = {}
    paths = [*sorted((ROOT / "scripts/pilot_real").glob("*.py")),
             ROOT / "scripts/design_previews/render_designs.py",
             ROOT / "scripts/design_previews/v2_assets.py",
             ROOT / "scripts/selected_renders/harness_tracks_a.py",
             ROOT / "configs/pilot_real/cards.json",
             ROOT / "configs/pilot_real/review_queue.md",
             ROOT / "k8s/selected-renders/selected-correction-r1.json",
             ROOT / "docs/owner-review-acceptance.md"]
    for path in paths:
        data = path.read_bytes()
        relative = path.relative_to(ROOT).as_posix()
        inspect_text(relative, data)
        target = "rendering/current/" + relative
        payloads[target] = data
        current[target] = dict(sha256=sha(data), bytes=len(data))
    required = {u["provenance"]["bundle_sha256"] for u in plan["units"]}
    available = {}
    for folder in [ROOT / "outputs/review-closeups-20260922", *RUN.iterdir(),
                   *(RUN / "imported-bundles").glob("*")]:
        info = folder / "bundle.json"
        if info.exists():
            bundle = json.loads(info.read_text())
            if bundle["sha256"] in required:
                available[bundle["sha256"]] = folder / "source.tar.gz"
    assert required <= available.keys(), required - available.keys()
    bundles, clips = {}, []
    for digest in sorted(required):
        archive = available[digest]
        data = archive.read_bytes()
        assert sha(data) == digest, archive
        archive_target = f"rendering/bundles/{digest}.tar.gz"
        payloads[archive_target] = data
        with tarfile.open(archive) as bundle:
            members = {}
            for member in bundle.getmembers():
                name = PurePosixPath(member.name)
                assert not name.is_absolute() and ".." not in name.parts, member.name
                assert member.isfile() or member.isdir(), member.name
                if member.isfile():
                    content = bundle.extractfile(member).read()
                    inspect_text(member.name, content)
                    members[member.name] = content
            cards = json.loads(members["cards.json"])["cards"]
            for unit in plan["units"]:
                if unit["provenance"]["bundle_sha256"] != digest:
                    continue
                row, provenance = unit["row"], unit["provenance"]
                family, sample = row["family"], row["sample"]
                input_name = f"input/{family}/{sample}/input.json"
                entrypoint = "render_pilot.py" if cards[family + "-S1"].get("scene") else "render_any.py"
                assert entrypoint in members
                clips.append(dict(video=row["video"], video_sha256=row["video_sha256"],
                    source_clip_sha256=row["source_sha256"], family=family, sample=sample,
                    design=family + "-S1", bundle_sha256=digest, archive=archive_target,
                    input=input_name, input_sha256=sha(members[input_name]), entrypoint=entrypoint,
                    settings=dict(width=row["width"], height=row["height"], frames=row["frames"], fps=row["fps"],
                        blender_version=provenance.get("renderer"), engine=provenance.get("engine"),
                        samples=provenance.get("samples"), frame_cache=provenance.get("frame_cache"))))
        bundles[digest] = dict(archive=archive_target, bytes=len(data), files=len(members))
    assert len(clips) == len(plan["units"])
    manifest = dict(schema_version=1, created_at=datetime.now(timezone.utc).isoformat(),
        uploaded_videos=len(clips), current_source_status="work_in_progress",
        current_source_digest=sha(json.dumps(current, sort_keys=True).encode()), current_files=current,
        dependencies=dict(blender="4.3.2", ffmpeg=True,
            shared_assets=dict(sha256=ASSET_SHA, included=False,
                cluster_path="/outputs/design-previews-v2-20260917/source/design-assets.tar.gz")),
        bundles=bundles, clips=sorted(clips, key=lambda c: c["video"]))
    payloads["rendering/manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    readme = f"""# Revised-video rendering source

The exact frozen source for all **{len(clips)} uploaded clips** is preserved in
**{len(bundles)} SHA-256-addressed bundles**. `manifest.json` maps each video to its
bundle, recovered input, entry point, renderer version and render settings.
Every bundle contains the scene code, cards and recovered per-sample inputs used
for that render. Bundle hashes are also recorded in `../meta/<family>.jsonl`.

`current/` is a readable snapshot of the current rendering, job submission,
validation and upload scripts. It includes designs still under revision; use the
per-video frozen bundle when reproducing an uploaded clip. The current snapshot
is not a claim that the remaining designs have passed visual review.

## Reproduce a clip

Use Python 3.12+, Blender 4.3.2 with Cycles, and FFmpeg. The manifest records the
sample-specific frame rate, frame count and Cycles sample count. GPU rendering
requires a compatible CUDA/OptiX device; `--device cpu` is also supported.
The source does not include Blender or the shared HDRI/PBR asset archive.
That archive has SHA-256 `{ASSET_SHA}` and is available on the project PVC at
`/outputs/design-previews-v2-20260917/source/design-assets.tar.gz`.
Reproduction needs that matching archive; code alone does not reproduce its
textures and lighting. No credentials are included.

1. Download the archive named by the clip in `manifest.json` and verify its
   SHA-256 against `bundle_sha256`. Extract it into a new local working folder.
2. Verify the shared asset archive's hash, then extract it into `assets/` inside
   that folder. Some family bundles carry additional assets; keep those too.
3. From the extracted folder, run the recorded entry point. For example:

```sh
blender -b -t 1 --python-exit-code 1 --python render_any.py -- \\
  --design G-189-S1 --family G-189 --sample 00002 \\
  --cards cards.json --inputs input --assets assets --out rendered \\
  --size 1024 --samples 96 --device gpu
```

For entries using `render_pilot.py`, omit `--design` and `--cards`. Add `--probe`
for a three-frame diagnostic preview. For a full clip, encode the numbered
`rendered/frames/frame_%04d.png` files at the manifest's native `fps`, using
H.264, `yuv420p` and `+faststart`. Do not impose a common frame rate on all clips.
GPU, driver and encoder differences can change the output bytes; the hashes in
the manifest identify the actual uploaded videos rather than promise bitwise
reproduction across machines.

## Cluster operation

`current/scripts/pilot_real/review_batch.py` freezes selected families and submits
finite Indexed Jobs. The deployment is configured for Nautilus namespace
`svcl-self-improve` and the project PVC. `review_maintenance.py` archives terminal
jobs and fetches outputs. `review_release.py` performs sample checks, while
`review_hf_upload.py` and `review_hf_code.py` publish videos and their source.
These orchestration tools expect the project's local output tree and configured
cluster access; they are not a turnkey standalone cluster deployment.

New uploads run the source sync after video verification. Completed rendering is
not visual acceptance: all uploaded clips remain awaiting owner review.
"""
    payloads["rendering/README.md"] = readme.encode()
    payloads["README.md"] = indexes(plan, plan["units"])[1].path_or_fileobj
    return payloads, manifest


def matches(remote, content):
    if remote is None or remote.size != len(content):
        return False
    if remote.lfs:
        return remote.lfs.sha256 == sha(content)
    blob = b"blob " + str(len(content)).encode() + b"\0" + content
    return remote.blob_id == hashlib.sha1(blob).hexdigest()


def sync(api, plan, dry_run=False):
    payloads, manifest = prepare(plan)
    if dry_run:
        print(f"Prepared {len(payloads)} files, {len(manifest['bundles'])} exact bundles, {len(manifest['clips'])} clip mappings")
        return
    info = api.dataset_info(REPO, files_metadata=True)
    assert info.private
    remote = {f.rfilename: f for f in info.siblings}
    for unit in plan["units"]:
        item = remote[unit["row"]["video"]]
        assert item.lfs.sha256 == unit["row"]["video_sha256"]
    operations = [CommitOperationAdd(path_in_repo=p, path_or_fileobj=data)
                  for p, data in payloads.items() if not matches(remote.get(p), data)]
    commit = api.create_commit(REPO, repo_type="dataset", parent_commit=info.sha,
        operations=operations, num_threads=5,
        commit_message=f"Sync rendering source and exact provenance for {len(manifest['clips'])} revised clips")
    after = api.dataset_info(REPO, files_metadata=True, revision=commit.oid)
    remote = {f.rfilename: f for f in after.siblings}
    assert after.private
    for path, data in payloads.items():
        assert matches(remote.get(path), data), path
    receipt = dict(repo=REPO, revision=commit.oid, files_verified=len(payloads),
        frozen_bundles=len(manifest["bundles"]), linked_videos=len(manifest["clips"]),
        current_source_digest=manifest["current_source_digest"], private=after.private,
        all_remote_content_hashes_match=True)
    (STATE / "code-sync.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2), flush=True)


if __name__ == "__main__":
    disable_progress_bars()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    plan = json.loads((STATE / "upload-plan.json").read_text())
    api = None if args.dry_run else HfApi(token=Path("~/.cache/huggingface/xvreason_token").expanduser().read_text().strip())
    sync(api, plan, dry_run=args.dry_run)
