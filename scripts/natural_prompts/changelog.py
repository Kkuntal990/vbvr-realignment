#!/usr/bin/env python3
"""Track every change to the published videos and prompts of the natural dataset.

The dataset keeps two files at its root:

- ``changes.jsonl``: one JSON object per change (machine-readable, append-only);
- ``CHANGES.md``: the same history rendered for people, newest first.

Each entry names the commit(s) and lists every affected video: ``added`` (with its
SHA-256), ``replaced`` (old -> new SHA-256) and ``removed``, plus the number of prompt
cells that changed and a human ``reason``.

``backfill`` reconstructs the history of the current layout from the Hub's own commit
history, by diffing the per-commit video hashes and the ``metadata.csv`` prompt column.
Later changes are appended by ``publish_video_update.py`` in the same commit as the
videos they describe, so the log cannot fall behind the data.

Dry run by default; ``backfill --apply`` commits both files.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import logging
from pathlib import Path

from huggingface_hub import CommitOperationAdd, HfApi, hf_hub_download

logger = logging.getLogger(__name__)

REPO = "xvreason/vbvr-natural-2500"
# The commit that removed the first 2,500-video campaign; the current layout starts here.
LAYOUT_START = "aa05d86953"
TIME_FMT = "%Y-%m-%d %H:%M UTC"


def video_hashes(api: HfApi, revision: str) -> dict[str, str]:
    """Map every video path at ``revision`` to its LFS SHA-256 (empty if none)."""
    from huggingface_hub.utils import EntryNotFoundError

    try:
        return _video_hashes(api, revision)
    except EntryNotFoundError:  # a commit with no videos/ folder at all
        return {}


def _video_hashes(api: HfApi, revision: str) -> dict[str, str]:
    return {
        f.path: f.lfs.sha256
        for f in api.list_repo_tree(
            REPO, path_in_repo="videos", recursive=True, repo_type="dataset", revision=revision
        )
        if f.path.endswith(".mp4") and getattr(f, "lfs", None)
    }


def prompt_column(api: HfApi, revision: str) -> dict[str, str]:
    """Map every video in ``metadata.csv`` at ``revision`` to its prompt."""
    try:
        path = hf_hub_download(
            REPO, "metadata.csv", repo_type="dataset", revision=revision, token=api.token
        )
    except Exception:  # noqa: BLE001 - a commit may predate metadata.csv
        return {}
    text = Path(path).read_text(encoding="utf-8")
    return {r["video"]: r.get("prompt", "") for r in csv.DictReader(io.StringIO(text))}


def diff(old: dict[str, str], new: dict[str, str]) -> dict[str, list]:
    """Added / replaced / removed videos between two hash maps."""
    return {
        "added": [{"video": v, "sha256": new[v]} for v in sorted(set(new) - set(old))],
        "replaced": [
            {"video": v, "old_sha256": old[v], "new_sha256": new[v]}
            for v in sorted(set(old) & set(new))
            if old[v] != new[v]
        ],
        "removed": [{"video": v, "old_sha256": old[v]} for v in sorted(set(old) - set(new))],
    }


def backfill(api: HfApi) -> list[dict]:
    """Rebuild the change history of the current layout from the Hub's commits."""
    commits = list(reversed(api.list_repo_commits(REPO, repo_type="dataset")))
    start = next(i for i, c in enumerate(commits) if c.commit_id.startswith(LAYOUT_START))
    before = commits[start - 1]
    first = {
        "date": commits[0].created_at.strftime(TIME_FMT),
        "until": before.created_at.strftime(TIME_FMT),
        "commits": [commits[0].commit_id[:10], before.commit_id[:10]],
        "title": "First campaign: 2,500 Blender renders (5 variants per sample)",
        "kind": "history",
        "added": [],
        "replaced": [],
        "removed": [],
        "prompt_cells_changed": 0,
        "reason": "Superseded: every one of these videos was removed at the next entry.",
        "summary_added": len(video_hashes(api, before.commit_id)),
    }
    entries = [first]
    old_v, old_p = video_hashes(api, before.commit_id), prompt_column(api, before.commit_id)
    for c in commits[start:]:
        new_v, new_p = video_hashes(api, c.commit_id), prompt_column(api, c.commit_id)
        change = diff(old_v, new_v)
        prompts = sum(1 for v in set(old_p) & set(new_p) if old_p[v] != new_p[v])
        prompts += sum(1 for v in set(new_p) - set(old_p) if new_p[v])
        if any(change.values()) or prompts:
            entries.append(
                {
                    "date": c.created_at.strftime(TIME_FMT),
                    "commits": [c.commit_id[:10]],
                    "title": c.title,
                    "kind": "videos" if any(change.values()) else "prompts",
                    **change,
                    "prompt_cells_changed": prompts,
                    "reason": "",
                }
            )
        old_v, old_p = new_v, new_p
    return merge_batches(entries)


def merge_batches(entries: list[dict]) -> list[dict]:
    """Fold consecutive commits of one upload batch (same title before '(') into one entry."""
    out: list[dict] = []
    for e in entries:
        stem = e["title"].split("(")[0].strip()
        prev = out[-1] if out else None
        if (
            prev is not None
            and prev["kind"] == e["kind"] == "videos"
            and prev["title"].split("(")[0].strip() == stem
            and not prev["replaced"]
            and not e["replaced"]
        ):
            prev["commits"] += e["commits"]
            prev["until"] = e["date"]
            prev["added"] += e["added"]
            prev["removed"] += e["removed"]
            prev["prompt_cells_changed"] += e["prompt_cells_changed"]
            prev["title"] = stem
            continue
        out.append(e)
    return out


def _families(items: list[dict]) -> str:
    """Summarise affected videos as 'G-15 00000-00004, O-13 00001'."""
    by: dict[str, list[str]] = {}
    for it in items:
        _, family, sample, *_ = it["video"].split("/")
        by.setdefault(family, []).append(sample)
    parts = []
    for family in sorted(by, key=lambda f: (f[0], int(f.split("-")[1]))):
        s = sorted(by[family])
        parts.append(f"{family} ({len(s)})" if len(s) > 2 else f"{family} {', '.join(s)}")
    return "; ".join(parts)


def render_markdown(entries: list[dict]) -> str:
    """Render the change history for people, newest first."""
    lines = [
        "# Changes to this dataset",
        "",
        "Every change to a published video or to the prompt column is recorded here, newest "
        "first. `changes.jsonl` holds the same history in machine-readable form. Each entry "
        "names its commit(s): open one on the Hub to see the exact files. A replaced video "
        "lists its old and new SHA-256, so a copy downloaded earlier can be matched to the "
        "entry that superseded it.",
        "",
    ]
    for e in reversed(entries):
        when = e["date"] + (f" – {e['until']}" if e.get("until") else "")
        commits = ", ".join(f"`{c}`" for c in e["commits"])
        lines += [f"## {when}: {e['title']}", "", f"Commits: {commits}", ""]
        if e.get("reason"):
            lines += [f"**Why:** {e['reason']}", ""]
        if e.get("summary_added"):
            lines += [f"- {e['summary_added']} videos published (later removed).", ""]
        if e["added"]:
            lines += [f"- **Added {len(e['added'])} videos:** {_families(e['added'])}.", ""]
        if e["removed"]:
            lines += [f"- **Removed {len(e['removed'])} videos:** {_families(e['removed'])}.", ""]
        if e["replaced"]:
            lines += [
                f"- **Replaced {len(e['replaced'])} videos** (re-rendered):",
                "",
                "| Video | Old SHA-256 | New SHA-256 |",
                "|---|---|---|",
            ]
            lines += [
                f"| `{r['video']}` | `{r['old_sha256'][:12]}` | `{r['new_sha256'][:12]}` |"
                for r in e["replaced"]
            ]
            lines.append("")
        if e["prompt_cells_changed"]:
            lines += [
                f"- **Prompts changed:** {e['prompt_cells_changed']} rows of `metadata.csv`.",
                "",
            ]
        if e.get("details"):
            lines += [f"- {d}" for d in e["details"]] + [""]
    return "\n".join(lines).rstrip() + "\n"


def to_jsonl(entries: list[dict]) -> str:
    """Serialise entries, oldest first, one per line."""
    return "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries)


def load_head_entries(api: HfApi, revision: str) -> list[dict]:
    """Read ``changes.jsonl`` at ``revision`` (empty if the log does not exist yet)."""
    try:
        path = hf_hub_download(
            REPO, "changes.jsonl", repo_type="dataset", revision=revision, token=api.token
        )
    except Exception:  # noqa: BLE001 - before the first backfill
        return []
    return [json.loads(x) for x in Path(path).read_text().splitlines() if x.strip()]


README_SECTION = """
## Changes

Every change to a published video or to the prompt column is logged in
[`CHANGES.md`](CHANGES.md), with a machine-readable copy in `changes.jsonl`. Each entry
lists the affected videos with their old and new SHA-256, the prompts changed, the
commit(s) and the reason. Video updates are committed together with their changelog
entry.
"""

REASONS = {
    # Known reasons for the back-filled entries, keyed by the first commit id.
    "aa05d86953": "Owner review 2026-09-22: the 2,500-video campaign was replaced by a "
    "selected/revised set (one clip per sample).",
    "8fe736e42d": "Owner decision 2026-09-24: keep the audited VBVR-style prompts as the single "
    "prompt set (tag natural-prompts-v2); other prompt sets removed.",
    "1f1edbe937": "First VBVR-style prompt set published under prompts/v1/ "
    "(tag natural-prompts-v1); root prompt column unchanged.",
}


def main() -> None:
    """Back-fill the change log from the Hub history."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["backfill"])
    parser.add_argument(
        "--token-file", type=Path, default=Path.home() / ".cache/huggingface/xvreason_token"
    )
    parser.add_argument("--out", type=Path, help="also write both files here for inspection")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    api = HfApi(token=args.token_file.read_text().strip())
    head = api.dataset_info(REPO).sha
    entries = backfill(api)
    for e in entries:
        e["reason"] = e["reason"] or REASONS.get(e["commits"][0], "")
    md, jl = render_markdown(entries), to_jsonl(entries)
    logger.info(
        "head %s | %d entries | %d replaced videos | %d added | %d removed",
        head[:10],
        len(entries),
        sum(len(e["replaced"]) for e in entries),
        sum(len(e["added"]) for e in entries),
        sum(len(e["removed"]) for e in entries),
    )
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "CHANGES.md").write_text(md)
        (args.out / "changes.jsonl").write_text(jl)
    if not args.apply:
        logger.info("dry run: nothing committed (pass --apply)")
        return
    readme = Path(
        hf_hub_download(REPO, "README.md", repo_type="dataset", revision=head, token=api.token)
    ).read_text(encoding="utf-8")
    if "## Changes" not in readme:
        readme = readme.rstrip("\n") + "\n" + README_SECTION
    commit = api.create_commit(
        repo_id=REPO,
        repo_type="dataset",
        parent_commit=head,
        operations=[
            CommitOperationAdd(path_in_repo="CHANGES.md", path_or_fileobj=md.encode()),
            CommitOperationAdd(path_in_repo="changes.jsonl", path_or_fileobj=jl.encode()),
            CommitOperationAdd(path_in_repo="README.md", path_or_fileobj=readme.encode()),
        ],
        commit_message="Add CHANGES.md and changes.jsonl: tracked video and prompt history",
    )
    logger.info("committed %s at %s", "change log", commit.oid)


if __name__ == "__main__":
    main()
