#!/usr/bin/env python3
"""Exit when the natural dataset gets a commit that ``publish_video_update.py`` did not make.

Every video update this pipeline makes is a commit titled ``... (N videos, prompts and change
log)`` followed by ``CHANGES.md: record commit ...``. Anything else means another uploader
touched the dataset, and its re-rendered clips need prompts and a change-log entry. Run it in
the background; it prints the foreign commits and exits so the caller can act on them.
"""

from __future__ import annotations

import argparse
import logging
import re
import sys
import time
from pathlib import Path

from changelog import REPO
from huggingface_hub import HfApi

logger = logging.getLogger(__name__)

OURS = re.compile(r"\(\d+ videos, prompts and change log\)$|^CHANGES\.md: record commit ")


def main() -> None:
    """Poll the dataset's commit list until a foreign commit appears."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interval", type=int, default=180, help="seconds between polls")
    parser.add_argument(
        "--token-file", type=Path, default=Path.home() / ".cache/huggingface/xvreason_token"
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    api = HfApi(token=args.token_file.read_text().strip())
    seen = {c.commit_id for c in api.list_repo_commits(REPO, repo_type="dataset")}
    logger.info("watching %s from %d commits", REPO, len(seen))
    while True:
        time.sleep(args.interval)
        try:
            commits = api.list_repo_commits(REPO, repo_type="dataset")
        except Exception as e:  # noqa: BLE001 - transient network errors; keep polling
            logger.warning("poll failed: %s", e)
            continue
        new = [c for c in commits if c.commit_id not in seen]
        seen |= {c.commit_id for c in new}
        foreign = [c for c in new if not OURS.search(c.title)]
        for c in foreign:
            logger.info("FOREIGN %s %s %s", c.commit_id, c.created_at.isoformat(), c.title)
        if foreign:
            sys.exit(0)


if __name__ == "__main__":
    main()
