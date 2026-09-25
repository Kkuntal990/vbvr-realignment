#!/usr/bin/env python3
"""Drive a re-rendered family through the prompt pipeline and into a published update.

Steps, per family (run from the repository root):

1. ``prepare F``: read the family's entry in the revision queue, find the new renders in its
   ``render_out/<F>/<SAMPLE>/``, write ``spec-<F>.json``, stage a snapshot with the new
   videos, move the superseded samples' packets, web clips and per-sample work entries aside
   (``superseded-<HEAD>/``), and build packets for the new renders. Work files keep the
   samples that did not change, so the prompt workflows redo only the new ones.
2. Run the design/review workflow (``workflows/design_review_lanes.js``) for ``F``.
3. ``audit-input F``: compile, then write ``work/<F>/audit_input.json``.
4. Run the accuracy-audit workflow (``workflows/accuracy_audit.js``) for ``F``.
5. ``finish F [--apply]``: compile, dry-run (or ``--apply``) ``publish_video_update.py``,
   and transcode the new web clips, refusing any byte size that is already in use, so the
   review page's size matching stays unambiguous. Prints the clips to upload to the page.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[2]
ROOT = REPO_ROOT / "outputs/natural-prompts-20260923"
PY = str(REPO_ROOT / ".venv/bin/python")
HERE = Path(__file__).parent
WORK_FILES = (
    "draft1.json",
    "review1.json",
    "draft2.json",
    "review2.json",
    "audit.json",
    "audit_check.json",
)


def run(*cmd: str) -> str:
    """Run a command, fail loudly, return stdout."""
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        sys.stderr.write(res.stdout + res.stderr)
        raise SystemExit(f"failed: {' '.join(cmd)}")
    return res.stdout + res.stderr


def queue_entry(family: str) -> dict:
    """The family's entry in the revision queue."""
    queue = json.loads((ROOT / "revision-queue-20260924.json").read_text())
    entries = [q for q in queue if q["family"] == family]
    # A family can be revised more than once; act on its latest unpublished request.
    pending = [q for q in entries if q["status"] != "published"]
    return (pending or entries)[-1]


def new_samples(entry: dict, family: str) -> list[str]:
    """Samples that have a finished new render."""
    base = REPO_ROOT / entry["render_out"] / family
    return sorted(p.parent.name for p in base.glob("*/video.mp4"))


def hub_head() -> str:
    """Current commit of the dataset on the Hub."""
    from huggingface_hub import HfApi

    token = Path("~/.cache/huggingface/xvreason_token").expanduser().read_text().strip()
    return HfApi(token=token).dataset_info("xvreason/vbvr-natural-2500").sha


def prepare(family: str) -> None:
    """Spec, stage, set superseded material aside, build packets."""
    entry = queue_entry(family)
    samples = new_samples(entry, family)
    if not samples:
        raise SystemExit(f"no renders under {entry['render_out']}/{family}")
    index = {
        (p["family"], p["sample"]): p for p in json.loads((ROOT / "packets/index.json").read_text())
    }
    base = REPO_ROOT / entry["render_out"] / family
    spec = {
        "title": f"{family}: {entry['change'].split(';')[0].split('.')[0]}",
        "reason": f"Owner review {entry['requested']}: {entry['owner_request']}",
        "details": [entry["change"], f"Render report: {entry['render_out']}/report.md"],
        "videos": [
            {
                "video": index[(family, s)]["video"],
                "file": str(base / s / "video.mp4"),
                "render_report": str(base / s / "render.json"),
            }
            for s in samples
        ],
    }
    spec_path = ROOT / f"spec-{family}.json"
    spec_path.write_text(json.dumps(spec, indent=1))
    stage = ROOT / f"stage-{family}"
    shutil.rmtree(stage, ignore_errors=True)
    run(
        PY,
        str(HERE / "publish_video_update.py"),
        "stage",
        "--spec",
        str(spec_path),
        "--out",
        str(stage),
    )
    aside = ROOT / f"superseded-{hub_head()[:7]}"
    for s in samples:
        for src, dst in (
            (ROOT / "packets" / family / s, aside / "packets" / family / s),
            (ROOT / "web" / f"{family}_{s}.mp4", aside / "web" / f"{family}_{s}.mp4"),
        ):
            if src.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(dst))
    work = ROOT / "work" / family
    for name in WORK_FILES:
        path = work / name
        if not path.exists():
            continue
        (aside / "work" / family).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, aside / "work" / family / name)
        doc = json.loads(path.read_text())
        doc["samples"] = [x for x in doc.get("samples", []) if x.get("sample") not in samples]
        path.write_text(json.dumps(doc, indent=1, ensure_ascii=False))
    out = run(
        PY,
        str(HERE / "build_packets.py"),
        "--snapshot",
        str(stage),
        "--bench-root",
        str(REPO_ROOT / "outputs/bench500/vbvr-bench"),
        "--out",
        str(ROOT / "packets"),
        "--families",
        family,
    )
    logger.info(
        "%s: %d new samples %s; packets rebuilt (%s); old material in %s",
        family,
        len(samples),
        samples,
        out.strip().splitlines()[-1],
        aside.name,
    )


def compile_all() -> None:
    """Recompile the prompt set."""
    # --allow-missing: other families may be mid-workflow; publish only checks the spec's clips.
    run(
        PY,
        str(HERE / "compile_prompts.py"),
        "--root",
        str(ROOT),
        "--out",
        str(ROOT / "final"),
        "--allow-missing",
    )


def audit_input(family: str) -> None:
    """Compile, then write the family's audit input."""
    compile_all()
    recs = [
        r for r in map(json.loads, (ROOT / "final/prompts.jsonl").open()) if r["family"] == family
    ]
    doc = {
        "family": family,
        "samples": [
            {
                "sample": r["sample"],
                "current_prompt": r["prompt"],
                "source_prompt": r["source_prompt"],
                "other_author_description": "",
                "flags_so_far": r["flags"],
            }
            for r in recs
        ],
    }
    (ROOT / "work" / family / "audit_input.json").write_text(
        json.dumps(doc, indent=1, ensure_ascii=False)
    )
    logger.info("%s: audit input written (%d samples)", family, len(recs))


def used_sizes() -> set[int]:
    """Byte sizes of every web clip ever uploaded to the review page."""
    sizes = set()
    for d in [ROOT / "web", *ROOT.glob("superseded-*/web")]:
        sizes |= {p.stat().st_size for p in d.glob("*.mp4")}
    return sizes


def finish(family: str, apply: bool) -> None:
    """Compile, publish (dry-run unless --apply), transcode unique-size web clips."""
    compile_all()
    spec = ROOT / f"spec-{family}.json"
    args = [
        PY,
        str(HERE / "publish_video_update.py"),
        "publish",
        "--spec",
        str(spec),
        "--final",
        str(ROOT / "final"),
    ]
    out = run(*args, *(["--apply"] if apply else []))
    logger.info(
        "\n".join(
            line for line in out.splitlines() if "HTTP Request" not in line and "%|" not in line
        )
    )
    if not apply:
        return
    videos = json.loads(spec.read_text())["videos"]
    taken = used_sizes()
    paths = []
    for v in videos:
        sample = v["video"].split("/")[2]
        dest = ROOT / "web" / f"{family}_{sample}.mp4"
        for crf in (26, 27, 25, 28, 24):
            run(
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-i",
                v["file"],
                "-vf",
                "scale=512:512",
                "-c:v",
                "libx264",
                "-crf",
                str(crf),
                "-preset",
                "slow",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                "-an",
                str(dest),
            )
            if dest.stat().st_size not in taken:
                break
        else:
            raise SystemExit(f"could not get a unique byte size for {dest}")
        taken.add(dest.stat().st_size)
        paths.append(str(dest))
    print(json.dumps(paths))


def main() -> None:
    """Dispatch."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "audit-input", "finish"])
    parser.add_argument("family")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    os.chdir(REPO_ROOT)
    {
        "prepare": lambda: prepare(args.family),
        "audit-input": lambda: audit_input(args.family),
        "finish": lambda: finish(args.family, args.apply),
    }[args.command]()


if __name__ == "__main__":
    main()
