#!/usr/bin/env python3
"""Replace or add published videos in the natural dataset, with their prompts and change log.

A video update is described by a spec (JSON)::

    {"title": "G-13: re-render with the whole grid inside the room",
     "reason": "Owner review 2026-09-24: ...",
     "details": ["optional extra bullet", ...],
     "videos": [{"video": "videos/G-13/00000/revised/video.mp4",
                 "file": "/abs/path/to/new/video.mp4",
                 "render_report": "/abs/path/to/render.json"}]}

Commands:

- ``stage --spec S --out DIR``: build a local snapshot (``metadata.csv`` + ``videos/``) in
  which the spec's videos are the new files, so ``build_packets.py`` can packet them and the
  prompt workflows can write prompts from the new frames.
- ``publish --spec S --final F [--apply]``: one commit that uploads the videos, updates their
  ``metadata.csv`` rows (``video_sha256``, ``prompt``, and ``frames``/``fps`` from the render
  report), updates ``meta/<family>.jsonl`` (same fields plus ``render_flags``,
  ``prompt_review``, ``provenance`` and an appended ``revision_history`` item), and appends
  an entry to ``changes.jsonl`` / ``CHANGES.md``. A second small commit then stamps that
  entry with the commit id. The update is refused unless every video's prompt in ``F`` was
  written against the new file's SHA-256, so a re-rendered clip can never ship with its old
  prompt.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import logging
import shutil
from datetime import datetime, timezone
from pathlib import Path

from changelog import REPO, TIME_FMT, load_head_entries, render_markdown, to_jsonl
from huggingface_hub import CommitOperationAdd, HfApi, hf_hub_download

logger = logging.getLogger(__name__)


def sha256(path: Path) -> str:
    """Hex SHA-256 of a file."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(api: HfApi, name: str, revision: str) -> str:
    """Text of one repo file at ``revision``."""
    return Path(
        hf_hub_download(REPO, name, repo_type="dataset", revision=revision, token=api.token)
    ).read_text(encoding="utf-8")


def load_spec(path: Path) -> dict:
    """Read and check a spec; attach each new file's SHA-256."""
    spec = json.loads(path.read_text())
    if not spec.get("reason", "").strip() or not spec.get("title", "").strip():
        raise SystemExit("spec needs a title and a reason: they go into CHANGES.md")
    for v in spec["videos"]:
        v["new_sha256"] = sha256(Path(v["file"]))
    return spec


def stage(api: HfApi, spec: dict, out: Path) -> None:
    """Local snapshot with the new videos in place, for packet building."""
    head = api.dataset_info(REPO).sha
    rows = list(csv.DictReader(io.StringIO(fetch(api, "metadata.csv", head))))
    by_video = {v["video"]: v for v in spec["videos"]}
    for r in rows:
        if r["video"] in by_video:
            r["video_sha256"] = by_video[r["video"]]["new_sha256"]
    for v in spec["videos"]:
        dest = out / v["video"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(v["file"], dest)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(r for r in rows if r["video"] in by_video)
    (out / "metadata.csv").write_text(buf.getvalue())
    logger.info("staged %d videos at %s (HEAD %s)", len(spec["videos"]), out, head[:10])


def publish(api: HfApi, spec: dict, final: Path, apply: bool) -> None:
    """Commit the videos, their rows, prompts and the change-log entry together."""
    info = api.dataset_info(REPO, files_metadata=True)
    head = info.sha
    live = {s.rfilename: (s.lfs.sha256 if s.lfs else None) for s in info.siblings}
    prompts = {r["video"]: r for r in map(json.loads, (final / "prompts.jsonl").open())}
    problems = []
    for v in spec["videos"]:
        rec = prompts.get(v["video"])
        if rec is None or not rec["prompt"].strip():
            problems.append(f"{v['video']}: no prompt in {final}")
        elif rec["video_sha256"] != v["new_sha256"]:
            problems.append(f"{v['video']}: prompt was written for another render")
        if live.get(v["video"]) == v["new_sha256"]:
            problems.append(f"{v['video']}: the Hub already has this exact file")
    if problems:
        raise SystemExit("refusing:\n  " + "\n  ".join(problems))

    now = datetime.now(timezone.utc)
    by_video = {v["video"]: v for v in spec["videos"]}
    rows = list(csv.DictReader(io.StringIO(fetch(api, "metadata.csv", head))))
    cols = list(rows[0])
    for r in rows:
        v = by_video.get(r["video"])
        if v is None:
            continue
        r["video_sha256"] = v["new_sha256"]
        r["prompt"] = prompts[r["video"]]["prompt"]
        report = json.loads(Path(v["render_report"]).read_text()) if v.get("render_report") else {}
        for key in ("frames", "fps"):
            if key in report:
                r[key] = str(report[key])
    missing = set(by_video) - {r["video"] for r in rows}
    if missing:
        raise SystemExit(f"not in metadata.csv (additions need a full row): {sorted(missing)}")
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    payload = {"metadata.csv": buf.getvalue()}

    for family in sorted({v["video"].split("/")[1] for v in spec["videos"]}):
        name = f"meta/{family}.jsonl"
        out = []
        for line in fetch(api, name, head).splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            v = by_video.get(row["video"])
            if v is not None:
                rec = prompts[row["video"]]
                report = (
                    json.loads(Path(v["render_report"]).read_text())
                    if v.get("render_report")
                    else {}
                )
                row.setdefault("revision_history", []).append(
                    {
                        "date": now.strftime(TIME_FMT),
                        "old_sha256": row.get("video_sha256"),
                        "new_sha256": v["new_sha256"],
                        "reason": spec["reason"],
                    }
                )
                row["video_sha256"] = v["new_sha256"]
                row["prompt"] = rec["prompt"]
                row["render_flags"] = rec["flags"]
                row["prompt_review"] = {
                    "review_status": rec["review_status"],
                    "audit_status": rec.get("audit_status"),
                    "audit_issues": rec.get("audit_issues", []),
                    "changes": rec["changes"],
                }
                for key in ("frames", "fps"):
                    if key in report:
                        row[key] = report[key]
                prov = {
                    k: report[k]
                    for k in ("bundle_sha256", "renderer", "engine", "samples", "camera")
                    if k in report
                }
                if prov:
                    row["provenance"] = prov
            out.append(json.dumps(row, ensure_ascii=False))
        payload[name] = "\n".join(out) + "\n"

    entries = load_head_entries(api, head)
    entry = {
        "date": now.strftime(TIME_FMT),
        "commits": ["pending"],
        "title": spec["title"],
        "kind": "videos",
        "added": [],
        "replaced": [
            {"video": v["video"], "old_sha256": live[v["video"]], "new_sha256": v["new_sha256"]}
            for v in spec["videos"]
        ],
        "removed": [],
        "prompt_cells_changed": len(spec["videos"]),
        "reason": spec["reason"],
        "details": spec.get("details", []),
    }
    entries.append(entry)
    payload["changes.jsonl"] = to_jsonl(entries)
    payload["CHANGES.md"] = render_markdown(entries)
    logger.info(
        "HEAD %s | replacing %d videos | files in commit: %d videos + %s",
        head[:10],
        len(spec["videos"]),
        len(spec["videos"]),
        sorted(payload),
    )
    for r in entry["replaced"]:
        logger.info("  %s  %s -> %s", r["video"], r["old_sha256"][:12], r["new_sha256"][:12])
    if not apply:
        logger.info("dry run: nothing committed (pass --apply)")
        return

    ops = [
        CommitOperationAdd(path_in_repo=v["video"], path_or_fileobj=v["file"])
        for v in spec["videos"]
    ]
    ops += [
        CommitOperationAdd(path_in_repo=k, path_or_fileobj=t.encode()) for k, t in payload.items()
    ]
    commit = api.create_commit(
        repo_id=REPO,
        repo_type="dataset",
        parent_commit=head,
        operations=ops,
        commit_message=f"{spec['title']} ({len(spec['videos'])} videos, prompts and change log)",
    )
    entry["commits"] = [commit.oid[:10]]
    stamp = api.create_commit(
        repo_id=REPO,
        repo_type="dataset",
        parent_commit=commit.oid,
        operations=[
            CommitOperationAdd(
                path_in_repo="changes.jsonl", path_or_fileobj=to_jsonl(entries).encode()
            ),
            CommitOperationAdd(
                path_in_repo="CHANGES.md", path_or_fileobj=render_markdown(entries).encode()
            ),
        ],
        commit_message=f"CHANGES.md: record commit {commit.oid[:10]}",
    )
    after = api.dataset_info(REPO, files_metadata=True, revision=stamp.oid)
    got = {s.rfilename: (s.lfs.sha256 if s.lfs else None) for s in after.siblings}
    bad = [v["video"] for v in spec["videos"] if got.get(v["video"]) != v["new_sha256"]]
    back = {
        r["video"]: r for r in csv.DictReader(io.StringIO(fetch(api, "metadata.csv", stamp.oid)))
    }
    bad += [
        v["video"]
        for v in spec["videos"]
        if back[v["video"]]["prompt"] != prompts[v["video"]]["prompt"]
        or back[v["video"]]["video_sha256"] != v["new_sha256"]
    ]
    if bad:
        raise SystemExit(f"read-back mismatch: {bad}")
    logger.info("published at %s (log stamped at %s), read-back verified", commit.oid, stamp.oid)


def main() -> None:
    """Stage or publish a video update."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["stage", "publish"])
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--out", type=Path, help="stage: snapshot directory to create")
    parser.add_argument("--final", type=Path, help="publish: compile_prompts.py output")
    parser.add_argument(
        "--token-file", type=Path, default=Path.home() / ".cache/huggingface/xvreason_token"
    )
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    api = HfApi(token=args.token_file.read_text().strip())
    spec = load_spec(args.spec)
    if args.command == "stage":
        stage(api, spec, args.out)
    else:
        publish(api, spec, args.final, args.apply)


if __name__ == "__main__":
    main()
