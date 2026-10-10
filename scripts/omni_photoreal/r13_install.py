"""Install source-clip edit draws (``detailed.py``, run ``edit-r13``) as campaign attempts.

``detailed.py`` writes each draw to ``<run>/<F>/<S>/attempt-NN/{omni.mp4,result.json}``. The
review loop reads ``<target run>/<F>/<S>/attempts/a<N>.mp4`` and ``a<N>.json``. This copies every
finished draw over as the next attempt (trimmed to the sample's own length: the edit source has
a one-second hold at the end), then reopens the sample for review only: ``reopen.json`` raises the
attempt cap to the attempt count (no further single-take draws) and ``final.json`` is moved aside,
so a campaign controller started on the item requests a review of each new attempt.

Usage::

    python scripts/omni_photoreal/r13_install.py --source edit-r13 --target eval500-r12
"""

from __future__ import annotations

import argparse
import json
import logging
import shutil
import subprocess
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
RUNS = REPO / "outputs" / "omni-photoreal" / "runs"
MAX_ATTEMPTS = 3  # the campaign's default cap; reopen.json adds to it

logger = logging.getLogger(__name__)


def numbers(attempts: Path) -> list[int]:
    """Attempt numbers already in ``attempts/``."""
    return [int(p.stem[1:]) for p in attempts.glob("a*.mp4") if p.stem[1:].isdigit()]


def trim(video: Path, out: Path, seconds: float) -> None:
    """Copy ``video`` to ``out``, cut to ``seconds`` (re-encoded so the cut is frame exact)."""
    command = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-t", f"{seconds:.3f}"]
    command += ["-an", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", str(out)]
    subprocess.run(command, check=True)


def install_item(source: Path, target: Path) -> list[int]:
    """Install every finished, not yet installed draw of one item; returns the attempt numbers."""
    prep = json.loads((target / "prep.json").read_text())
    seconds = float(prep["duration_s"])
    attempts = target / "attempts"
    attempts.mkdir(exist_ok=True)
    installed = []
    for folder in sorted(source.glob("attempt-*")):
        result_file = folder / "result.json"
        video = folder / "omni.mp4"
        if not (result_file.exists() and video.exists()):
            continue
        result: dict[str, Any] = json.loads(result_file.read_text())
        if result.get("status") != "ok" or result.get("installed_as"):
            continue
        number = max(numbers(attempts), default=0) + 1
        trim(video, attempts / f"a{number}.mp4", seconds)
        record = {
            "item": result["item"],
            "attempt": number,
            "kind": result["arm"],
            "text": result["prompt"],
            "started": None,
            "status": "ok",
            "key": result.get("key"),
            "interaction_id": result.get("interaction_id"),
            "elapsed_s": result.get("elapsed_s"),
            "history": [],
            "derived_from": result.get("guide"),
        }
        (attempts / f"a{number}.json").write_text(json.dumps(record, indent=1))
        result["installed_as"] = f"{target.parent.name}/{target.name}/a{number}"
        result_file.write_text(json.dumps(result, indent=1))
        installed.append(number)
    if installed:
        reopen = target / "review" / "reopen.json"
        before = json.loads(reopen.read_text()) if reopen.exists() else {}
        before["extra_attempts"] = max(
            int(before.get("extra_attempts", 0)), max(numbers(attempts)) - MAX_ATTEMPTS
        )
        reopen.parent.mkdir(exist_ok=True)
        reopen.write_text(json.dumps(before, indent=1))
        final = target / "final.json"
        if final.exists():
            tag, k = "final.r13-edit.json", 2
            while (target / tag).exists():
                tag, k = f"final.r13-edit-{k}.json", k + 1
            shutil.move(str(final), str(target / tag))
    return installed


def main() -> None:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", default="edit-r13")
    parser.add_argument("--target", default="eval500-r12")
    parser.add_argument("--items", nargs="*", default=[], help="F/S keys; default: all in source")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    folders = [RUNS / args.source / key for key in args.items] or sorted(
        p.parent for p in (RUNS / args.source).glob("*/*/prep.json")
    )
    for folder in folders:
        key = f"{folder.parent.name}/{folder.name}"
        done = install_item(folder, RUNS / args.target / key)
        if done:
            logger.info("%s: installed as attempts %s", key, done)


if __name__ == "__main__":
    main()
