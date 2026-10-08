"""Reopen finished samples of a campaign run for round two (only the ones that failed round one).

Three ways, by why the sample failed:

* ``draws``: out of attempts with good frames. Gives it extra single-take draws
  (``review/reopen.json``) and moves ``final.json`` aside; the controller continues from the last
  verdict's ``revised_prompt``, else ``review/reopen-prompt.txt``.
* ``composed``: frames rejected, now composed. Runs the composer's ``install`` (the composed
  frames become the natural frames and one more frame review is queued).
* ``long``: never prepared because its clip is over 10 s. Clears the failure so the controller,
  run with ``--max-guide-speed``, prepares it.

The controller picks reopened samples up on its next cycle; no restart is needed.

Usage::

    python scripts/omni_photoreal/r12_reopen.py --run eval500-r12 draws G-21/00002 G-31/00002
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RUNS = REPO / "outputs" / "omni-photoreal" / "runs"


def aside(path: Path, tag: str) -> None:
    """Rename ``path`` to ``<stem>.<tag><suffix>`` (numbered if that exists)."""
    if not path.exists():
        return
    target = path.with_name(f"{path.stem}.{tag}{path.suffix}")
    k = 2
    while target.exists():
        target = path.with_name(f"{path.stem}.{tag}-{k}{path.suffix}")
        k += 1
    path.rename(target)


def reopen_draws(d: Path, extra: int) -> str:
    """Extra single-take draws for a sample that used all its attempts."""
    final = json.loads((d / "final.json").read_text()) if (d / "final.json").exists() else {}
    if final.get("reason") != "max_attempts":
        return f"skipped ({final.get('reason') or 'not final'})"
    verdicts = sorted((d / "review").glob("a*.verdict.json"))
    last = json.loads(verdicts[-1].read_text()) if verdicts else {}
    source = "revised_prompt" if last.get("revised_prompt") else "reopen-prompt.txt"
    if source == "reopen-prompt.txt" and not (d / "review" / source).exists():
        return "skipped (no prompt for the next draw)"
    record = d / "review" / "reopen.json"
    before = json.loads(record.read_text()) if record.exists() else {}
    total = int(before.get("extra_attempts", 0)) + extra  # a second reopening adds to the first
    record.write_text(
        json.dumps(
            {
                "extra_attempts": total,
                "round_one": before.get("round_one", final),
                "prompt": source,
            },
            indent=1,
        )
    )
    aside(d / "final.json", "r1")
    return f"reopened, +{extra} draws ({total} extra in all) from {source}"


def reopen_composed(run: str, key: str, d: Path) -> str:
    """Install a composer's frames and queue their frame review."""
    if not (d / "design" / "composed_last.png").exists():
        return "skipped (no composed_last.png)"
    if (d / "design" / "composite.json").exists():
        return "skipped (already installed)"
    env = dict(os.environ, PYTHONPATH=str(REPO / "src"))
    python = str(REPO / ".venv" / "bin" / "python")
    command = [python, "-m", "think_gen.omni_photoreal.composed", "install"]
    done = subprocess.run(
        [*command, "--run", run, "--item", key], cwd=REPO, env=env, capture_output=True, text=True
    )
    if done.returncode:
        return f"install failed: {done.stderr.strip()[-300:]}"
    return "installed, frame review queued"


def reopen_long(d: Path) -> str:
    """Clear a clip-too-long preparation failure."""
    final = json.loads((d / "final.json").read_text()) if (d / "final.json").exists() else {}
    if final.get("reason") != "prep_failed":
        return f"skipped ({final.get('reason') or 'not final'})"
    aside(d / "state.json", "prep_failed")
    aside(d / "final.json", "prep_failed")
    return "reopened for preparation"


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", default="eval500-r12")
    parser.add_argument("how", choices=["draws", "composed", "long"])
    parser.add_argument("items", nargs="+", help="F/S keys")
    parser.add_argument("--extra", type=int, default=2, help="draws: extra attempts")
    args = parser.parse_args()
    for key in args.items:
        d = RUNS / args.run / key
        if args.how == "draws":
            result = reopen_draws(d, args.extra)
        elif args.how == "composed":
            result = reopen_composed(args.run, key, d)
        else:
            result = reopen_long(d)
        print(f"{key}: {result}")


if __name__ == "__main__":
    main()
