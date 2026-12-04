#!/usr/bin/env python3
"""Make the audited natural prompts the single prompt set of the natural dataset.

Rewrites, in one commit on ``main``:

- the root ``metadata.csv``: its ``prompt`` column becomes our prompt for every clip, and
  every other column is left as the video uploader wrote it;
- each ``meta/<family>.jsonl``: its ``prompt`` field becomes the same prompt, and two
  fields are added, ``render_flags`` and ``prompt_review``;
- ``README.md``: a ``## Prompts`` section is added or replaced;

and deletes the superseded ``prompts/`` folder. Older prompt sets stay reachable through
their tags (``natural-prompts-v1``). The commit is tagged ``natural-prompts-<version>``.

Every prompt must belong to a video that is on ``main`` with the recorded SHA-256, and
every row of the root ``metadata.csv`` must receive a prompt. Otherwise nothing is
committed. Dry run by default; ``--apply`` commits, tags and reads back.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import logging
import re
from pathlib import Path

from huggingface_hub import CommitOperationAdd, CommitOperationDelete, HfApi, hf_hub_download

logger = logging.getLogger(__name__)

REPO = "xvreason/vbvr-natural-2500"
SECTION = re.compile(r"\n## Prompts\n.*?(?=\n## |\Z)", re.S)


def prompts_section(records: list[dict], summary: dict, tag: str) -> str:
    """Render the README section describing the prompt column."""
    audit = summary.get("audit_status", {})
    corrected = audit.get("corrected_verified", 0) + audit.get("corrected_unverified", 0)
    return f"""
## Prompts

`metadata.csv` has one prompt per clip, in the `prompt` column ({len(records)} clips). The
same text is in the `prompt` field of `meta/<family>.jsonl`. Each prompt is the clip's
abstract VBVR-Bench prompt (`source_prompt`), adapted to the natural video. It keeps the
bench prompt's task, rules, numbers, ordinals and process clauses, names the real objects
and setting the video shows in place of the abstract shapes, and reveals no more of the
answer than the bench prompt does.

How they were made: one agent per family wrote the prompts from the video frames under a
written brief. An independent reviewer checked each prompt against the bench prompt and
the frames, and prompts it flagged were revised and re-checked. Then a claim-by-claim
accuracy audit tested every object, colour, count, label, position and state a prompt
mentions against the video. {corrected} prompts were corrected, and each correction was
verified by a separate agent.

`meta/<family>.jsonl` also carries `render_flags`, problems found in the video rather than
the prompt, and `prompt_review`, the review and audit trail. **Status: awaiting owner
review.** This prompt set is tagged `{tag}`. Earlier sets remain at their own tags.
"""


def main() -> None:
    """Validate, then (with --apply) publish the prompt column."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--final", type=Path, required=True, help="compile_prompts.py output")
    parser.add_argument("--version", default="v2")
    parser.add_argument(
        "--token-file", type=Path, default=Path.home() / ".cache/huggingface/xvreason_token"
    )
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    records = [json.loads(line) for line in (args.final / "prompts.jsonl").open(encoding="utf-8")]
    summary = json.loads((args.final / "lint.json").read_text(encoding="utf-8"))
    ours = {r["video"]: r for r in records}
    if any(not r["prompt"].strip() for r in records):
        raise SystemExit("empty prompt in the compiled set")

    api = HfApi(token=args.token_file.read_text().strip())
    info = api.dataset_info(REPO, files_metadata=True)
    head = info.sha
    live = {s.rfilename: (s.lfs.sha256 if s.lfs else None) for s in info.siblings}
    stale = [v for v, r in ours.items() if live.get(v) != r["video_sha256"]]
    fetch = lambda name: Path(  # noqa: E731
        hf_hub_download(REPO, name, repo_type="dataset", revision=head, token=api.token)
    ).read_text(encoding="utf-8")

    root_text = fetch("metadata.csv")
    reader = csv.DictReader(io.StringIO(root_text))
    columns, rows = reader.fieldnames, list(reader)
    unprompted = [r["video"] for r in rows if r["video"] not in ours]
    changed = sum(
        1 for r in rows if r["video"] in ours and r["prompt"] != ours[r["video"]]["prompt"]
    )
    logger.info(
        "main %s | root rows %d | our prompts %d | stale %d | rows without our prompt %d | "
        "prompt cells changing %d",
        head[:10],
        len(rows),
        len(ours),
        len(stale),
        len(unprompted),
        changed,
    )
    for v in stale + unprompted:
        logger.info("  blocked: %s", v)
    if stale or unprompted:
        raise SystemExit("refusing: prompts and videos on main are out of step")

    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    for r in rows:
        writer.writerow({**r, "prompt": ours[r["video"]]["prompt"]})
    payload = {"metadata.csv": buf.getvalue()}

    for name in sorted(n for n in live if n.startswith("meta/") and n.endswith(".jsonl")):
        out = []
        for line in fetch(name).splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            r = ours[row["video"]]
            row["prompt"] = r["prompt"]
            row["render_flags"] = r["flags"]
            row["prompt_review"] = {
                "review_status": r["review_status"],
                "audit_status": r.get("audit_status"),
                "audit_issues": r.get("audit_issues", []),
                "changes": r["changes"],
                "prompt_words": r["prompt_words"],
                "source_words": r["source_words"],
            }
            out.append(json.dumps(row, ensure_ascii=False))
        payload[name] = "\n".join(out) + "\n"

    tag = f"natural-prompts-{args.version}"
    readme = fetch("README.md")
    section = prompts_section(records, summary, tag)
    readme = (
        SECTION.sub(section.rstrip("\n"), readme)
        if SECTION.search(readme)
        else readme.rstrip("\n") + "\n" + section
    )
    payload["README.md"] = readme
    deletes = sorted(n for n in live if n.startswith("prompts/"))
    logger.info("files rewritten %d | deleted %d: %s", len(payload), len(deletes), deletes)
    if not args.apply:
        logger.info("dry run: nothing committed (pass --apply)")
        return

    ops = [
        CommitOperationAdd(path_in_repo=k, path_or_fileobj=v.encode("utf-8"))
        for k, v in payload.items()
    ]
    ops += [CommitOperationDelete(path_in_repo=n) for n in deletes]
    commit = api.create_commit(
        repo_id=REPO,
        repo_type="dataset",
        operations=ops,
        parent_commit=head,
        commit_message=(
            f"Prompts {args.version}: one audited VBVR-style prompt per clip in metadata.csv and "
            f"meta/*.jsonl ({len(records)} clips); remove superseded prompt sets"
        ),
    )
    api.create_tag(REPO, repo_type="dataset", tag=tag, revision=commit.oid, exist_ok=False)
    back = Path(
        hf_hub_download(
            REPO, "metadata.csv", repo_type="dataset", revision=commit.oid, token=api.token
        )
    ).read_text(encoding="utf-8")
    got = {r["video"]: r["prompt"] for r in csv.DictReader(io.StringIO(back))}
    bad = [v for v, r in ours.items() if got.get(v) != r["prompt"]]
    if bad:
        raise SystemExit(f"read-back mismatch on {len(bad)} rows")
    logger.info(
        "published %s at %s, tagged %s, %d prompts read back", tag, commit.oid, tag, len(got)
    )


if __name__ == "__main__":
    main()
