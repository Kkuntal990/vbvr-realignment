"""Publish a new prompt snapshot (metadata.csv + card + manifests) to HF dataset repos.

Revertible by construction: before anything is written the current ``main`` is tagged
with ``--prev-tag`` (e.g. ``v5``), the new files land in ONE commit, and that commit is
tagged ``--new-tag`` (e.g. ``v6``). Rolling back is then::

    hf download <repo> metadata.csv --repo-type dataset --revision v5

or re-uploading the ``v5`` revision's files onto ``main``. The archives are never touched.

    uv run python scripts/data/publish_hf_snapshot.py \\
        --files-dir outputs/v6/hf --prev-tag v5 --new-tag v6 \\
        --repo Kkuntal990/vbvr-thinkgen \\
        --repo xvreason/vbvr-thinkgen:~/.cache/huggingface/xvreason_token
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

FILES = ("metadata.csv", "README.md", "dataset_manifest.json", "archives_manifest.json")


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--files-dir", type=Path, required=True, help="dir holding the 4 files")
    p.add_argument(
        "--repo",
        action="append",
        required=True,
        help="dataset id, optionally ':<token-file>' for a repo needing its own token",
    )
    p.add_argument("--prev-tag", default="v5")
    p.add_argument("--new-tag", default="v6")
    p.add_argument(
        "--expect-prev-sha",
        default="",
        help="refuse unless the repo's current metadata.csv has this sha256 (safety check)",
    )
    p.add_argument(
        "--message",
        default="",
        help="commit message (default: a generic 'Prompt snapshot <new-tag>' line)",
    )
    p.add_argument("--dry-run", action="store_true")
    return p.parse_args()


def sha256_of(path: Path) -> str:
    """SHA-256 of a file, streamed."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    """Tag, upload, tag — per repo."""
    from huggingface_hub import CommitOperationAdd, HfApi

    args = parse_args()
    api = HfApi()
    for name in FILES:
        if not (args.files_dir / name).exists():
            raise SystemExit(f"missing {args.files_dir / name}")
    new_sha = sha256_of(args.files_dir / "metadata.csv")
    manifest = json.loads((args.files_dir / "dataset_manifest.json").read_text())
    if manifest.get("metadata_sha256") != new_sha:
        raise SystemExit("dataset_manifest.json metadata_sha256 does not match metadata.csv")

    for spec in args.repo:
        repo, _, tok_file = spec.partition(":")
        token = Path(os.path.expanduser(tok_file)).read_text().strip() if tok_file else None
        who = api.whoami(token=token)["name"]
        info = api.dataset_info(repo, files_metadata=True, token=token)
        cur = {s.rfilename: s for s in info.siblings}
        cur_sha = cur["metadata.csv"].lfs.sha256 if cur["metadata.csv"].lfs else None
        logger.info("%s as %s: main=%s metadata sha=%s", repo, who, info.sha[:8], cur_sha)
        if args.expect_prev_sha and cur_sha != args.expect_prev_sha:
            raise SystemExit(f"{repo}: current metadata sha {cur_sha} != expected; refusing")
        if args.dry_run:
            continue
        api.create_tag(
            repo,
            tag=args.prev_tag,
            revision="main",
            repo_type="dataset",
            token=token,
            tag_message=f"snapshot before {args.new_tag}",
            exist_ok=True,
        )
        logger.info("%s: tagged %s at %s", repo, args.prev_tag, info.sha[:8])
        ops = [
            CommitOperationAdd(path_in_repo=n, path_or_fileobj=str(args.files_dir / n))
            for n in FILES
        ]
        # the card/manifest must name the repo they live in
        readme = (args.files_dir / "README.md").read_text(encoding="utf-8")
        dm = json.loads((args.files_dir / "dataset_manifest.json").read_text())
        am = json.loads((args.files_dir / "archives_manifest.json").read_text())
        dm["dataset"] = repo
        am["dataset"] = repo
        ops[1] = CommitOperationAdd(
            path_in_repo="README.md",
            path_or_fileobj=readme.replace("{REPO_ID}", repo).encode("utf-8"),
        )
        ops[2] = CommitOperationAdd(
            path_in_repo="dataset_manifest.json",
            path_or_fileobj=json.dumps(dm, indent=2).encode("utf-8"),
        )
        ops[3] = CommitOperationAdd(
            path_in_repo="archives_manifest.json",
            path_or_fileobj=json.dumps(am, indent=2).encode("utf-8"),
        )
        commit = api.create_commit(
            repo_id=repo,
            repo_type="dataset",
            operations=ops,
            commit_message=args.message
            or f"Prompt snapshot {args.new_tag}; previous prompts kept under tag {args.prev_tag}",
            token=token,
        )
        logger.info("%s: committed %s", repo, commit.oid[:8])
        api.create_tag(
            repo,
            tag=args.new_tag,
            revision="main",
            repo_type="dataset",
            token=token,
            tag_message=f"prompt snapshot {args.new_tag}",
            exist_ok=True,
        )
        logger.info("%s: tagged %s", repo, args.new_tag)


if __name__ == "__main__":
    main()
