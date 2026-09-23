"""Append this session's revised videos to the existing private xvreason dataset.

    uv run python scripts/pilot_real/upload_revised.py --plan
    uv run python scripts/pilot_real/upload_revised.py --upload

The dataset already holds the other review track's 255 revised clips, keyed
`videos/<family>/<sample>/revised/video.mp4` with one metadata.csv row each. This adds
only the families revised in this session, appends their rows rather than rewriting the
file, and refuses to touch a family that is already present — an overwrite there would
silently replace the other track's work.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path

from huggingface_hub import CommitOperationAdd, HfApi, hf_hub_download

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "outputs/pilot-real-20260921/videos"
REPO = "xvreason/vbvr-natural-2500"
TOKEN = (Path.home() / ".cache/huggingface/xvreason_token").read_text().strip()
# design -> the family key the dataset uses. One design per family: the path carries no
# room for a second staging of the same family.
DESIGNS = {
    "G-13-S1": "G-13", "G-15-S1": "G-15", "G-16-S1": "G-16", "G-136-S1": "G-136",
    "G-140-S1": "G-140", "G-147-S1": "G-147", "G-160-S1": "G-160", "G-167-S1": "G-167",
    "G-169-S1": "G-169", "G-174-S1": "G-174",
}
COLUMNS = ["video", "prompt", "source_prompt", "family", "sample", "variant", "domain_key",
           "domain_index", "width", "height", "fps", "frames", "seed", "video_sha256",
           "source_sha256", "review_status"]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build() -> tuple[list, list]:
    inputs = ROOT / "outputs/selected-renders-20260921/input"
    rows, ops = [], []
    for design, family in sorted(DESIGNS.items()):
        for s in range(5):
            sid = f"{s:05d}"
            folder = RUN / design / sid
            video = folder / "video.mp4"
            report = json.loads((folder / "render.json").read_text())
            state = json.loads((inputs / family / sid / "input.json").read_text())
            dest = f"videos/{family}/{sid}/revised/video.mp4"
            rows.append(dict(
                video=dest,
                prompt=state.get("natural_prompt", ""),
                source_prompt=state.get("source_prompt", ""),
                family=family, sample=sid, variant="revised",
                domain_key=report.get("environment", ""), domain_index="",
                width=1024, height=1024, fps=report["fps"], frames=report["frames"],
                seed=report.get("seed", ""),
                video_sha256=sha256(video),
                source_sha256=report.get("source_sha256", state.get("source_sha256", "")),
                review_status="awaiting_owner_review",
            ))
            ops.append(CommitOperationAdd(path_in_repo=dest, path_or_fileobj=str(video)))
    return rows, ops


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--upload", action="store_true")
    args = ap.parse_args()
    api = HfApi(token=TOKEN)
    info = api.dataset_info(REPO, files_metadata=False)
    present = {f.rfilename.split("/")[1] for f in info.siblings
               if f.rfilename.startswith("videos/")}
    clash = sorted(set(DESIGNS.values()) & present)
    assert not clash, f"already in the dataset, refusing to overwrite: {clash}"

    rows, ops = build()
    local = hf_hub_download(REPO, "metadata.csv", repo_type="dataset", token=TOKEN)
    existing = list(csv.DictReader(open(local)))
    merged = existing + rows
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    w.writeheader()
    w.writerows(merged)
    print(f"{len(rows)} new rows for {len(DESIGNS)} families; "
          f"metadata.csv {len(existing)} -> {len(merged)} rows")
    if not args.upload:
        print("dry run — pass --upload to commit")
        return
    ops.append(CommitOperationAdd(path_in_repo="metadata.csv",
                                  path_or_fileobj=buf.getvalue().encode()))
    commit = api.create_commit(
        REPO, repo_type="dataset", operations=ops, parent_commit=info.sha,
        commit_message=f"Add {len(rows)} revised clips from the owner review "
                       f"({', '.join(sorted(DESIGNS.values()))})",
    )
    print("committed", commit.oid[:12])


if __name__ == "__main__":
    main()
