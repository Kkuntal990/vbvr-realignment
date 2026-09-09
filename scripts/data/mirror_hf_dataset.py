"""Mirror an HF dataset repo into another account/org, one file at a time.

Built for copying ``Kkuntal990/vbvr-thinkgen`` (100 family tars, ~31 GB) into the
``xvreason`` org from a laptop with less free disk than the dataset. Each file is
downloaded to ``--workdir``, uploaded to the destination, then deleted, so the disk
footprint is one archive (<1 GB). Files already present at the destination with a
matching size + SHA-256 are skipped, so the run is resumable.

Small text files (README, manifests) get the source repo id rewritten to the
destination id so the card and manifests describe the repo they live in. Archives
are copied byte-identical (SHA-256 verified against ``archives_manifest.json``).

    export HF_TOKEN_DST=hf_...            # write token for the destination org
    uv run python scripts/data/mirror_hf_dataset.py \\
        --src Kkuntal990/vbvr-thinkgen --dst xvreason/vbvr-thinkgen \\
        --workdir /tmp/hf-mirror [--private] [--dry-run]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

TEXT_REWRITE = {"README.md", "dataset_manifest.json", "archives_manifest.json"}


@dataclass
class MirrorReport:
    """Outcome of one mirror run."""

    src: str
    dst: str
    copied: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    rewritten: list[str] = field(default_factory=list)
    failed: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict:
        """Serialise for JSON output."""
        return {
            "src": self.src,
            "dst": self.dst,
            "copied": self.copied,
            "skipped": self.skipped,
            "rewritten": self.rewritten,
            "failed": self.failed,
        }


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--src", default="Kkuntal990/vbvr-thinkgen", help="Source dataset id.")
    parser.add_argument("--dst", default="xvreason/vbvr-thinkgen", help="Destination dataset id.")
    parser.add_argument(
        "--workdir", type=Path, default=Path("/tmp/hf-mirror"), help="Scratch dir for one file."
    )
    parser.add_argument(
        "--token-env",
        default="HF_TOKEN_DST",
        help="Env var holding the destination write token (default HF_TOKEN_DST; "
        "falls back to HF_TOKEN / the logged-in token).",
    )
    parser.add_argument(
        "--src-token-env",
        default="HF_TOKEN_SRC",
        help="Env var holding a read token for the source (unused when source is public).",
    )
    parser.add_argument(
        "--token-file",
        type=Path,
        default=None,
        help="File containing the destination write token (chmod 600); overrides --token-env.",
    )
    parser.add_argument("--private", action="store_true", help="Create the destination private.")
    parser.add_argument(
        "--only", default="", help="Comma-separated file paths to mirror (default: all)."
    )
    parser.add_argument("--dry-run", action="store_true", help="Plan only; no repo writes.")
    parser.add_argument(
        "--report", type=Path, default=None, help="Write a JSON report here when done."
    )
    return parser.parse_args()


def sha256_of(path: Path) -> str:
    """SHA-256 of a file, streamed."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def remote_index(api, repo_id: str, token: str | None) -> dict[str, tuple[int | None, str | None]]:
    """Map path -> (size, sha256) for every file in a dataset repo (empty if repo missing)."""
    from huggingface_hub.errors import RepositoryNotFoundError

    try:
        info = api.dataset_info(repo_id, files_metadata=True, token=token)
    except RepositoryNotFoundError:
        return {}
    out: dict[str, tuple[int | None, str | None]] = {}
    for s in info.siblings:
        sha = s.lfs.sha256 if s.lfs is not None else None
        out[s.rfilename] = (s.size, sha)
    return out


def rewrite_text(path: Path, src: str, dst: str) -> bool:
    """Replace the source repo id with the destination id in a small text file."""
    text = path.read_text(encoding="utf-8")
    new = re.sub(re.escape(src), dst, text)
    if new == text:
        return False
    path.write_text(new, encoding="utf-8")
    return True


def main() -> None:
    """Mirror every file from --src into --dst, streaming one at a time."""
    from huggingface_hub import HfApi, hf_hub_download

    args = parse_args()
    dst_token = os.environ.get(args.token_env) or os.environ.get("HF_TOKEN") or None
    if args.token_file is not None:
        dst_token = args.token_file.read_text().strip()
    src_token = os.environ.get(args.src_token_env) or None
    api = HfApi()

    who = api.whoami(token=dst_token)
    orgs = [o["name"] for o in who.get("orgs", [])]
    dst_owner = args.dst.split("/")[0]
    logger.info("destination token: user=%s orgs=%s", who.get("name"), orgs)
    if dst_owner != who.get("name") and dst_owner not in orgs:
        raise SystemExit(
            f"token for {who.get('name')} has no membership in '{dst_owner}'; "
            f"set ${args.token_env} to a write token for that org"
        )

    src_files = api.list_repo_files(args.src, repo_type="dataset", token=src_token)
    if args.only:
        wanted = {p.strip() for p in args.only.split(",") if p.strip()}
        src_files = [f for f in src_files if f in wanted]
    # small text files first so the card renders while archives stream in
    src_files.sort(key=lambda f: (f.startswith("archives/"), f))
    src_idx = remote_index(api, args.src, src_token)
    logger.info(
        "source %s: %d files, %.2f GB",
        args.src,
        len(src_files),
        sum((src_idx.get(f, (0, None))[0] or 0) for f in src_files) / 1e9,
    )

    if not args.dry_run:
        api.create_repo(
            args.dst, repo_type="dataset", private=args.private, exist_ok=True, token=dst_token
        )
    dst_idx = remote_index(api, args.dst, dst_token)
    logger.info("destination %s: %d files already present", args.dst, len(dst_idx))

    args.workdir.mkdir(parents=True, exist_ok=True)
    report = MirrorReport(src=args.src, dst=args.dst)

    for i, rel in enumerate(src_files, 1):
        src_size, src_sha = src_idx.get(rel, (None, None))
        dst_size, dst_sha = dst_idx.get(rel, (None, None))
        rewrite = rel in TEXT_REWRITE
        if (
            not rewrite
            and rel in dst_idx
            and dst_size == src_size
            and (src_sha is None or dst_sha == src_sha)
        ):
            logger.info("[%3d/%d] skip (present, same size/sha) %s", i, len(src_files), rel)
            report.skipped.append(rel)
            continue
        if args.dry_run:
            logger.info("[%3d/%d] would copy %s (%s bytes)", i, len(src_files), rel, src_size)
            report.copied.append(rel)
            continue

        local_dir = args.workdir / "dl"
        shutil.rmtree(local_dir, ignore_errors=True)
        try:
            local = Path(
                hf_hub_download(
                    args.src,
                    rel,
                    repo_type="dataset",
                    token=src_token,
                    local_dir=str(local_dir),
                )
            )
            if src_sha is not None:
                got = sha256_of(local)
                if got != src_sha:
                    raise RuntimeError(f"sha mismatch after download: {got} != {src_sha}")
            if rewrite and rewrite_text(local, args.src, args.dst):
                report.rewritten.append(rel)
            logger.info(
                "[%3d/%d] upload %s (%.1f MB)", i, len(src_files), rel, local.stat().st_size / 1e6
            )
            api.upload_file(
                path_or_fileobj=str(local),
                path_in_repo=rel,
                repo_id=args.dst,
                repo_type="dataset",
                token=dst_token,
                commit_message=f"mirror {rel} from {args.src}",
            )
            report.copied.append(rel)
        except Exception as exc:  # keep going; the run is resumable
            logger.error("[%3d/%d] FAILED %s: %s", i, len(src_files), rel, exc)
            report.failed[rel] = str(exc)
        finally:
            shutil.rmtree(local_dir, ignore_errors=True)

    logger.info(
        "done: copied=%d skipped=%d rewritten=%d failed=%d",
        len(report.copied),
        len(report.skipped),
        len(report.rewritten),
        len(report.failed),
    )
    if args.report:
        args.report.write_text(json.dumps(report.to_dict(), indent=2))
    if report.failed:
        raise SystemExit(f"{len(report.failed)} file(s) failed; re-run to resume")


if __name__ == "__main__":
    main()
