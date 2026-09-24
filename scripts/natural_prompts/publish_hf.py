#!/usr/bin/env python3
"""Publish a compiled VBVR-Natural prompt set to the natural dataset on the Hub.

The prompt set lands under ``prompts/<version>/`` in one commit, followed by a tag.
It does not touch the root ``metadata.csv``, ``README.md`` or ``meta/``, which the
video uploader regenerates on every commit and would overwrite. Before committing,
every prompt's ``video_sha256`` is checked against the video currently on the Hub, so a
prompt written for a clip that has since been re-rendered is reported as stale rather
than published against the new bytes.

Dry run by default; pass ``--apply`` to commit and tag.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import logging
from pathlib import Path

from huggingface_hub import CommitOperationAdd, HfApi

logger = logging.getLogger(__name__)

REPO = "xvreason/vbvr-natural-2500"


def readme(version: str, records: list[dict], pinned: str, lint: dict, excluded: list[str]) -> str:
    """Render the prompt-set README."""
    families = sorted({r["family"] for r in records})
    status = {}
    flags = {}
    for r in records:
        status[r["review_status"]] = status.get(r["review_status"], 0) + 1
        for t in {f["type"] for f in r["flags"]}:
            flags[t] = flags.get(t, 0) + 1
    excluded_note = (
        f"\n**Not covered yet:** {len(excluded)} clips whose video on `main` differs "
        "from the one the "
        f"prompt was written for, or that were added after it: "
        + ", ".join(sorted({p.split("/")[1] for p in excluded}))
        + ". They follow in the next update.\n"
        if excluded
        else ""
    )
    flag_rows = "\n".join(
        f"| `{k}` | {v} |" for k, v in sorted(flags.items(), key=lambda kv: -kv[1])
    )
    status_rows = "\n".join(f"| {k} | {v} |" for k, v in sorted(status.items()))
    return f"""# VBVR-Natural prompts {version}

VBVR-style prompts for the natural clips in this repository: {len(records)} clips across
{len(families)} families. Each prompt is the clip's abstract VBVR-Bench prompt, rewritten for the
natural scene. It keeps the task, rules, numbers, counts, ordinals and process clauses, and
names the real objects and setting the video shows in place of the abstract shapes. Nothing
that reveals more of the answer than the bench prompt is added.

**Status: first iteration. The owner has not reviewed it yet.** Expect edits.
{excluded_note}
## Files

- `metadata.csv`: `video,prompt`, the same two-column layout as the VBVR training data.
  `video` paths are relative to the repository root.
- `prompts.jsonl`: one record per clip. It holds `prompt`, the abstract `source_prompt`,
  `video_sha256` (the exact clip bytes the prompt was written against), render `flags`,
  the review trail (`review_status`, `changes`, `disputed`, `open_issues`) and `lint`.

The prompts were written against dataset revision `{pinned}`. A record whose `video_sha256`
no longer matches the file on `main` refers to a clip that has since been replaced.

## How they were made

Each clip was packeted with its abstract first and final frames, its natural frames (first,
20/40/60/80 %, last) and its bench prompt. A designer agent wrote each family's prompts from
the frames under a written brief. An independent reviewer checked every prompt against the
bench prompt (fidelity, no added answer information) and against the natural frames
(every named object, colour, count and label must be visible). A revision round then
addressed each concrete defect, and a fresh reviewer re-checked every revised prompt.

| review status | clips |
|---|---|
{status_rows}

`pass`: passed the first review unchanged. `fixed`: revised and passed the re-check.
`open`: a defect is still outstanding.

## Render flags

Flags describe problems in the **videos**, not in the prompts, found while writing and
reviewing. They are the owner's review queue.

| flag | clips |
|---|---|
{flag_rows}
"""


def main() -> None:
    """Validate the prompt set against the Hub and optionally publish it."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--final", type=Path, required=True, help="compile_prompts.py output dir")
    parser.add_argument("--version", default="v1")
    parser.add_argument("--pinned-revision", required=True)
    parser.add_argument(
        "--token-file", type=Path, default=Path.home() / ".cache/huggingface/xvreason_token"
    )
    parser.add_argument("--apply", action="store_true")
    parser.add_argument(
        "--skip-stale", action="store_true", help="publish only clips whose video is current"
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    records = [json.loads(line) for line in (args.final / "prompts.jsonl").open(encoding="utf-8")]
    lint = json.loads((args.final / "lint.json").read_text(encoding="utf-8"))
    api = HfApi(token=args.token_file.read_text().strip())

    live = {}
    paths = [r["video"] for r in records]
    for i in range(0, len(paths), 100):
        for item in api.get_paths_info(REPO, paths[i : i + 100], repo_type="dataset"):
            live[item.path] = item.lfs.sha256 if item.lfs else None
    missing = [r["video"] for r in records if r["video"] not in live]
    stale = [
        r["video"] for r in records if r["video"] in live and live[r["video"]] != r["video_sha256"]
    ]
    logger.info(
        "clips %d | on hub %d | missing %d | stale %d",
        len(records),
        len(live),
        len(missing),
        len(stale),
    )
    for path in missing + stale:
        logger.info("  not current: %s", path)

    excluded = missing + stale
    if args.skip_stale and excluded:
        records = [r for r in records if r["video"] not in set(excluded)]
        logger.info("publishing %d current clips; %d excluded", len(records), len(excluded))
        missing, stale = [], []
    csv_buf = io.StringIO()
    writer = csv.writer(csv_buf, lineterminator="\n")
    writer.writerow(["video", "prompt"])
    for r in records:
        writer.writerow([r["video"], r["prompt"]])
    jsonl = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
    card = readme(args.version, records, args.pinned_revision, lint, excluded)
    base = f"prompts/{args.version}"
    payload = {
        f"{base}/metadata.csv": csv_buf.getvalue().encode("utf-8"),
        f"{base}/prompts.jsonl": jsonl.encode("utf-8"),
        f"{base}/README.md": card.encode("utf-8"),
    }
    for name, data in payload.items():
        logger.info(
            "%s  %d bytes  sha256 %s", name, len(data), hashlib.sha256(data).hexdigest()[:16]
        )
    if not args.apply:
        logger.info("dry run: nothing committed (pass --apply)")
        return
    if missing or stale:
        raise SystemExit("refusing to publish prompts for clips that are not current on the Hub")
    commit = api.create_commit(
        repo_id=REPO,
        repo_type="dataset",
        operations=[
            CommitOperationAdd(path_in_repo=k, path_or_fileobj=v) for k, v in payload.items()
        ],
        commit_message=(
            f"Add VBVR-style natural prompts {args.version} "
            f"({len(records)} clips, awaiting owner review)"
        ),
    )
    tag = f"natural-prompts-{args.version}"
    api.create_tag(REPO, repo_type="dataset", tag=tag, revision=commit.oid, exist_ok=False)
    for name, data in payload.items():
        back = api.hf_hub_download(REPO, name, repo_type="dataset", revision=commit.oid)
        if Path(back).read_bytes() != data:
            raise SystemExit(f"read-back mismatch: {name}")
    logger.info("published %s at %s, tagged %s, read-back verified", base, commit.oid, tag)


if __name__ == "__main__":
    main()
