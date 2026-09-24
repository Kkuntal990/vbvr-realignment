"""Keep the dataset's prompt column intact when this track uploads or re-indexes videos.

Since tag ``natural-prompts-v2`` the ``prompt`` column of ``xvreason/vbvr-natural-2500``
(root ``metadata.csv`` and ``meta/<family>.jsonl``) is written only by
``scripts/natural_prompts`` (audited, one prompt per clip). Upload scripts here must not
write their own prompts. For every row they write:

- the video is unchanged (same path, same SHA-256 as ``HEAD``): keep ``HEAD``'s prompt
  and its ``render_flags`` / ``prompt_review``;
- the video is new or re-rendered: leave the prompt empty and report the clip, so a new
  prompt is written from the new frames (``scripts/natural_prompts``).
"""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

from huggingface_hub import HfApi, hf_hub_download, snapshot_download

PROMPT_EXTRAS = ("render_flags", "prompt_review")


def head_prompt_index(api: HfApi, repo: str, revision: str) -> dict[str, dict]:
    """Map each video path on ``revision`` to its SHA-256, prompt and prompt metadata."""
    text = Path(
        hf_hub_download(
            repo, "metadata.csv", repo_type="dataset", revision=revision, token=api.token
        )
    ).read_text(encoding="utf-8")
    index = {
        r["video"]: {"video_sha256": r.get("video_sha256", ""), "prompt": r.get("prompt", "")}
        for r in csv.DictReader(io.StringIO(text))
    }
    root = Path(
        snapshot_download(
            repo, repo_type="dataset", revision=revision, token=api.token, allow_patterns=["meta/*"]
        )
    )
    for path in sorted((root / "meta").glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                entry = index.get(row.get("video"))
                if entry is not None:
                    entry.update({k: row[k] for k in PROMPT_EXTRAS if k in row})
    return index


def carry_prompt(index: dict[str, dict], row: dict, needs_prompt: list[str]) -> dict:
    """Set ``row['prompt']`` (and extras) from ``HEAD`` if its video is unchanged, else blank it."""
    head = index.get(row["video"])
    if head is not None and head["video_sha256"] == row.get("video_sha256"):
        row["prompt"] = head["prompt"]
        row.update({k: head[k] for k in PROMPT_EXTRAS if k in head})
    else:
        row["prompt"] = ""
        for k in PROMPT_EXTRAS:
            row.pop(k, None)
        needs_prompt.append(row["video"])
    return row


def report_needs_prompt(needs_prompt: list[str]) -> None:
    """Print the clips that went up without a prompt."""
    if needs_prompt:
        print(
            f"{len(needs_prompt)} clip(s) have an empty prompt and need one written from the new "
            "frames (scripts/natural_prompts):"
        )
        for video in needs_prompt:
            print("  ", video)
