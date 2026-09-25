#!/usr/bin/env python3
"""Copy settled review material from the PVC to the local output root for selection.

A sample is **settled** when all five ``gates/<F>/<S>/<d>.json`` exist and
``review/<F>/<S>/candidates.json`` — which ``make_sheets.py`` writes last, after the sheets —
is older than ``--settle-seconds``. Copying anything earlier races the render pod that is still
writing it (the first reviewer test read a half-written ``endpoints.jpg`` and no
``candidates.json``). Samples already synced with an unchanged ``candidates.json`` are skipped.

What is copied per sample: ``review/<F>/<S>/{candidates.json,compact.jpg,sheet.jpg,endpoints.jpg}``
and ``gates/<F>/<S>/*.json`` — never videos.

Example:
    python scripts/bench500/sync_review.py --local outputs/bench500-blender
"""

from __future__ import annotations

import argparse
import json
import logging
import subprocess
import tarfile
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)

NAMESPACE = "svcl-self-improve"
POD = "think-gen-mon"
PVC_ROOT = "/outputs/bench500-blender"

LISTER = r"""
import glob, json, os, sys, time
root, settle = sys.argv[1], float(sys.argv[2])
now = time.time(); out = []
for c in glob.glob(root + "/review/*/*/candidates.json"):
    d = os.path.dirname(c); F, S = d.split("/")[-2], d.split("/")[-1]
    if now - os.path.getmtime(c) < settle:
        continue
    if len(glob.glob(root + "/gates/%s/%s/[0-4].json" % (F, S))) < 5:
        continue
    out.append([F, S, os.path.getmtime(c)])
print(json.dumps(out))
"""


def kubectl(args: list[str], stdin: bytes | None = None, timeout: int = 600) -> bytes:
    """Run kubectl in the helper pod's namespace and return stdout."""
    cmd = ["kubectl", "-n", NAMESPACE, "--request-timeout=0", *args]
    return subprocess.run(cmd, input=stdin, capture_output=True, check=True, timeout=timeout).stdout


def main() -> None:
    """List settled samples, copy the new ones, and write a sync ledger."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", type=Path, required=True, help="local output root")
    ap.add_argument("--settle-seconds", type=float, default=120.0)
    ap.add_argument("--batch", type=int, default=40, help="samples per tar transfer")
    ap.add_argument(
        "--files",
        default="candidates.json,compact.jpg,sheet.jpg,endpoints.jpg",
        help="review files to copy; the reviewer needs only candidates.json,compact.jpg",
    )
    ap.add_argument("--only", type=Path, help="file of <family>/<sample> ids to sync")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    ledger_path = args.local / "review" / "sync_ledger.json"
    ledger = json.loads(ledger_path.read_text()) if ledger_path.exists() else {}
    listed = json.loads(
        kubectl(
            ["exec", "-i", POD, "--", "python3", "-", PVC_ROOT, str(args.settle_seconds)],
            LISTER.encode(),
        )
    )
    todo = [(f, s, m) for f, s, m in listed if ledger.get(f"{f}/{s}") != m]
    if args.only and args.only.exists():
        want = {ln.strip() for ln in args.only.read_text().splitlines() if ln.strip()}
        todo = [(f, s, m) for f, s, m in todo if f"{f}/{s}" in want]
    logger.info("settled %d, new or changed %d", len(listed), len(todo))
    for start in range(0, len(todo), args.batch):
        chunk = todo[start : start + args.batch]
        paths = []
        for f, s, _ in chunk:
            paths += [f"review/{f}/{s}/{n}" for n in args.files.split(",")]
            paths += [f"gates/{f}/{s}"]
        script = "cd %s && tar cf - --ignore-failed-read %s 2>/dev/null" % (
            PVC_ROOT,
            " ".join(paths),
        )
        data = kubectl(["exec", POD, "--", "sh", "-c", script], timeout=1800)
        with tempfile.NamedTemporaryFile(suffix=".tar") as tmp:
            tmp.write(data)
            tmp.flush()
            with tarfile.open(tmp.name) as tar:
                tar.extractall(args.local, filter="data")
        for f, s, m in chunk:
            ledger[f"{f}/{s}"] = m
        ledger_path.parent.mkdir(parents=True, exist_ok=True)
        ledger_path.write_text(json.dumps(ledger, indent=0))
        logger.info("synced %d/%d", min(start + args.batch, len(todo)), len(todo))


if __name__ == "__main__":
    main()
