"""Upload reviewed families of the Blender 1M release r1 to a HF dataset.

Usage::

    # once, locally (refuses if the repo exists):
    python release_upload.py create --repo xvreason/vbvr-blender-1m
    # in the cluster (k8s/blender-train/release-upload.yaml), after each review round:
    python3 release_upload.py upload --out /outputs/blender-train-1m/release/r1 \
        --repo xvreason/vbvr-blender-1m [--families F,...] [--dry-run]

A family is uploaded only when ``<out>/approvals/<F>.json`` exists with ``verdict == "pass"``,
the family is not held, its audit status is ``audited`` and the approval's ``rows_sha256``
equals the sha256 of ``audit/<F>/rows.jsonl`` (a re-audit voids the approval). Families that
finish rendering later only need an audit, a review and an approval file; the Job processes
every pending approval and exits (it never idles).

Per family, ONE commit with:

* ``videos/<F>/<F>-<nnn>.tar`` - deterministic tars of about 1.5 GB whose members are
  ``<generator>/<task>/<sample>/video.mp4`` (the VBVR layout); every video's sha256 is checked
  against the audit while it is copied out of its shard tar;
* ``metadata/<F>.jsonl`` - one row per shipped clip;
* ``metadata.csv`` - ``video,prompt`` over every uploaded family (a real CSV: prompts are
  quoted), regenerated from the per-family rows;
* ``README.md`` - the dataset card, regenerated.

After the commit every file is verified on the Hub (size, and the LFS sha256 or the git blob
id), the family's tar list must equal the packed set, and the jsonl/csv row counts must equal
the audit's shipped count. ``<out>/state.json`` is keyed by family (rows sha256, tar sha256s,
commit). On a 401/403, or any quota or storage error, the Job writes ``<out>/STOP`` and exits 3
without retrying or working around it; a later run refuses to start while STOP exists.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import sys
import tarfile
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import release_select as sel  # noqa: E402

IO_THREADS = int(os.environ.get("IO_THREADS", "8"))
TARGET_TAR_BYTES = int(os.environ.get("TARGET_TAR_BYTES", str(1_500_000_000)))
HUB_FIELDS = (
    "video",
    "tar",
    "prompt",
    "family",
    "clip_id",
    "design_version",
    "bundle",
    "worker_bundle",
    "run",
    "shard",
    "frames",
    "fps",
    "flags",
    "checks",
    "sha256",
    "bytes",
    "vbvr_video",
)
FATAL_WORDS = ("quota", "storage limit", "storage space", "exceeded", "forbidden", "insufficient")


class Stop(RuntimeError):
    """An authorisation or quota error: stop and report, never work around it."""


def log(*a: object) -> None:
    """Print one flushed, timestamped line."""
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def write_atomic(path: Path, data: bytes | str) -> None:
    """Write via a temp file and rename (the PVC is shared)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp.{os.getpid()}")
    tmp.write_bytes(data.encode() if isinstance(data, str) else data)
    tmp.replace(path)


def sha256_file(path: Path) -> str:
    """sha256 of a file."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_blob_id(data: bytes) -> str:
    """Git object id of a blob (what the Hub reports for a non-LFS file)."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()  # noqa: S324


def is_fatal(exc: BaseException) -> bool:
    """401/403 or a quota/storage message: stop, do not retry."""
    resp = getattr(exc, "response", None)
    code = getattr(resp, "status_code", None)
    text = str(exc).lower()
    return code in (401, 403, 413, 507) or any(w in text for w in FATAL_WORDS)


def hub(what: str, call, attempts: int = 4):  # noqa: ANN001, ANN201
    """Run a Hub call; a fatal error raises :class:`Stop`, a transient one is retried."""
    delay = 20.0
    for attempt in range(1, attempts + 1):
        try:
            return call()
        except Exception as exc:  # noqa: BLE001 - the Hub raises a wide family
            if is_fatal(exc):
                raise Stop(f"{what}: {exc!r}") from exc
            if attempt == attempts:
                raise
            log("RETRY", what, f"{attempt}/{attempts}", repr(exc)[:300])
            time.sleep(delay)
            delay = min(delay * 2, 300.0)
    raise RuntimeError("unreachable")


# ---------------------------------------------------------------- packing


def assign_tars(rows: list[dict[str, Any]], family: str) -> list[list[dict[str, Any]]]:
    """Split rows (sorted by video path) into tars of about ``TARGET_TAR_BYTES``."""
    chunks: list[list[dict[str, Any]]] = [[]]
    size = 0
    for r in sorted(rows, key=lambda x: x["video"]):
        cost = int(r["bytes"]) + 2048  # member header, pax header, padding
        if chunks[-1] and size + cost > TARGET_TAR_BYTES:
            chunks.append([])
            size = 0
        chunks[-1].append(r)
        size += cost
    for k, chunk in enumerate(chunks):
        for r in chunk:
            r["tar"] = f"videos/{family}/{family}-{k:03d}.tar"
    return chunks


def extract_videos(rows: list[dict[str, Any]], work: Path) -> None:
    """Copy every shipped video out of its shard tar, checking sha256 and size."""
    by_tar: dict[str, dict[str, dict]] = {}
    for r in rows:
        by_tar.setdefault(r["src_tar"], {})[r["src_member"]] = r

    def one(tar: str) -> int:
        want, n = by_tar[tar], 0
        with tarfile.open(tar, "r|") as t:  # one sequential pass per shard tar (CephFS)
            for m in t:
                r = want.get(m.name)
                if r is None or not m.isfile():
                    continue
                fh = t.extractfile(m)
                data = fh.read() if fh else b""
                if hashlib.sha256(data).hexdigest() != r["sha256"] or len(data) != r["bytes"]:
                    raise RuntimeError(f"{tar}:{m.name} differs from the audit")
                (work / f"{r['clip_id']}.mp4").write_bytes(data)
                n += 1
        return n

    # CephFS reads are latency-bound: overlap the shard tars.
    with ThreadPoolExecutor(IO_THREADS) as pool:
        seen = sum(pool.map(one, sorted(by_tar)))
    if seen != len(rows):
        raise RuntimeError(f"extracted {seen} of {len(rows)} shipped videos")


def pack(chunks: list[list[dict[str, Any]]], work: Path, dest: Path) -> list[dict[str, Any]]:
    """Write deterministic tars (sorted members, mtime 0, root:root 0644)."""
    out = []
    for chunk in chunks:
        path = dest / Path(chunk[0]["tar"]).name
        with tarfile.open(path, "w", format=tarfile.PAX_FORMAT) as t:
            for r in chunk:
                src = work / f"{r['clip_id']}.mp4"
                ti = tarfile.TarInfo(r["video"])
                ti.size, ti.mtime, ti.mode = src.stat().st_size, 0, 0o644
                ti.uid = ti.gid = 0
                ti.uname = ti.gname = ""
                with src.open("rb") as fh:
                    t.addfile(ti, fh)
        out.append(
            {
                "path": chunk[0]["tar"],
                "local": str(path),
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
                "clips": len(chunk),
            }
        )
    return out


# ---------------------------------------------------------------- index files


def hub_rows(rows: list[dict[str, Any]]) -> bytes:
    """``metadata/<F>.jsonl`` body."""
    return "".join(
        json.dumps({k: r.get(k) for k in HUB_FIELDS}, separators=(",", ":"), ensure_ascii=False)
        + "\n"
        for r in sorted(rows, key=lambda x: x["video"])
    ).encode()


def csv_body(families: list[str], out: Path, dest: Path) -> Counter:
    """Write ``metadata.csv`` (``video,prompt``) over the given families' mirrored jsonl to
    ``dest``, streaming (the full release is ~1M rows; it is never held in memory)."""
    per = Counter()
    with dest.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["video", "prompt"])
        for fam in sorted(families):
            with (out / "hub" / "metadata" / f"{fam}.jsonl").open(encoding="utf-8") as src:
                for line in src:
                    r = json.loads(line)
                    w.writerow([r["video"], r["prompt"]])
                    per[fam] += 1
    return per


def count_csv(path: Path) -> Counter:
    """Rows per family in a ``metadata.csv`` file, parsed with a real CSV reader."""
    per = Counter()
    with path.open(newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            per[r["video"].split("/", 1)[0].split("_", 1)[0]] += 1
    return per


def digest(obj: bytes | Path) -> dict[str, Any]:
    """Size, sha256 and git blob id of bytes or a file (streamed)."""
    if isinstance(obj, bytes):
        return {"bytes": len(obj), "sha256": hashlib.sha256(obj).hexdigest(),
                "blob_id": git_blob_id(obj)}  # fmt: skip
    size = obj.stat().st_size
    sha, blob = hashlib.sha256(), hashlib.sha1(b"blob %d\0" % size)  # noqa: S324
    with obj.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            sha.update(chunk)
            blob.update(chunk)
    return {"bytes": size, "sha256": sha.hexdigest(), "blob_id": blob.hexdigest()}


def readme(repo: str, state: dict[str, Any], out: Path) -> bytes:
    """The dataset card."""
    fams = sorted(f for f, s in state["families"].items() if s.get("status") == "uploaded")
    audits = {f: json.loads((out / "audit" / f / "audit.json").read_text()) for f in fams}
    total = sum(a["shipped"] for a in audits.values())
    gb = sum(a.get("video", {}).get("bytes_total", 0) for a in audits.values()) / 1e9
    held = sorted(set(sel.HELD_FAMILIES) | set(state.get("holds", {})))
    stamp = time.strftime("%Y-%m-%d %H:%MZ", time.gmtime())
    L = [
        "---",
        "license: other",
        "pretty_name: VBVR Blender 1M (r1)",
        "task_categories:",
        "  - image-to-video",
        "  - text-to-video",
        "language:",
        "  - en",
        "tags:",
        "  - video-reasoning",
        "  - vbvr",
        "  - blender",
        "  - synthetic",
        "configs:",
        "  - config_name: default",
        "    data_files: metadata.csv",
        "---",
        "",
        "# VBVR Blender 1M - release r1",
        "",
        "Blender (Cycles) re-stagings of the VBVR training set in physical scenes. Each clip",
        "re-stages one VBVR training clip with the same generator parameters and the same",
        "answer: task state is built from the generator parameters, never from source pixels.",
        "Clips are 512x512, 32 samples per pixel, H.264 yuv420p, at the source clip's native",
        "frame count and frame rate. Every clip was verified after render from object masks",
        "(visibility, anchors, identity colours, final state), and each check runs against",
        "negative controls rendered from mutated task records.",
        "",
        f"**Status ({stamp}):** {len(fams)} families uploaded, **{total:,} clips** "
        f"({gb:.1f} GB of video); held: {', '.join(held) or 'none'}. Families are added one",
        "commit at a time, each after a deterministic audit and a visual review.",
        "",
        "## Layout",
        "",
        "```",
        "videos/<F>/<F>-<nnn>.tar   # tars of <generator>/<task>/<sample>/video.mp4 (~1.5 GB)",
        "metadata/<F>.jsonl         # one row per clip (fields below)",
        "metadata.csv               # video,prompt for every clip",
        "```",
        "",
        "Extract every tar into one root directory. The `video` paths in `metadata.csv` and",
        "`metadata/*.jsonl` are relative to that root and mirror the VBVR layout",
        "(`<generator>/<task>/<sample>/`), so a VBVR trainer reads them unchanged. Prompts can",
        "contain commas, quotes and newlines: parse `metadata.csv` with a CSV reader.",
        "",
        "| field | meaning |",
        "|---|---|",
        "| `video` | path of the clip inside the tars (and after extraction) |",
        "| `tar` | the tar that holds it |",
        "| `prompt` | the prompt of the natural scene (what the clip was rendered for) |",
        "| `family`, `clip_id` | VBVR generator family and clip id |",
        "| `vbvr_video` | the paired VBVR source clip |",
        "| `design_version`, `bundle`, `worker_bundle` | scene design and code bundles |",
        "| `run`, `shard` | render run and shard |",
        "| `frames`, `fps` | frame count and rate (ffprobe-checked on a sample) |",
        "| `flags` | source-defect register flags of the VBVR clip (kept, not filtered) |",
        "| `checks` | per-check verifier results (all true for a shipped clip) |",
        "| `sha256`, `bytes` | of `video.mp4` |",
        "",
        "## What ships",
        "",
        "A clip ships only if all of these hold:",
        "",
        "1. the verifier passed it (`status == ok`, `passed`);",
        "2. no negative control was wrongly accepted on it (`controls_wrongly_passed` empty);",
        "3. it comes from its family's final design (the `design_version` rendered by the",
        "   latest run holding the family; older pilots of re-designed families are dropped);",
        "4. it is the only copy of its `(family, clip_id)`: re-rendered clips keep the later run;",
        "5. its family passed a deterministic audit (every shipped video present, sha256",
        "   recorded, 200 random clips decoded by ffprobe with matching frame count and fps)",
        "   and a visual review of 48 random clips (first, middle and last frame against the",
        "   prompt) with zero confirmed answer-invalidating defects.",
        "",
        "## Per-family counts",
        "",
        "`planned` is the family's clips after the task layer's own refusals (a clip whose",
        "parameters cannot be staged faithfully is never rendered); the other columns split",
        "the rendered rows.",
        "",
        "| family | design | planned | shipped | failed | blind | refused | old design "
        "| duplicate | not rendered |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    tot: Counter = Counter()
    for f in fams:
        a, e = audits[f], audits[f]["excluded"]
        row = {"planned": a["plan"]["clips"], "shipped": a["shipped"], **e,
               "not_rendered": a["not_rendered"]}  # fmt: skip
        tot.update(row)
        L.append(
            f"| {f} | {a['final_design']['design_version']} | {row['planned']:,} "
            f"| {a['shipped']:,} | {e['failed']:,} | {e['blind']:,} | {e['refused']:,} "
            f"| {e['superseded_design']:,} | {e['duplicate']:,} | {a['not_rendered']:,} |"
        )
    L.append(
        f"| **total** | | {tot['planned']:,} | **{tot['shipped']:,}** | {tot['failed']:,} "
        f"| {tot['blind']:,} | {tot['refused']:,} | {tot['superseded_design']:,} "
        f"| {tot['duplicate']:,} | {tot['not_rendered']:,} |"
    )
    L += ["", "## Held families", ""]
    for f, why in sorted(sel.HELD_FAMILIES.items()):
        L.append(f"- **{f}**: not uploaded; {why}.")
    for f, s in sorted(state.get("holds", {}).items()):
        L.append(f"- **{f}**: not uploaded; {s}.")
    L += ["", "## Known issues", ""]
    for f, why in sorted(sel.KNOWN_SHORTFALLS.items()):
        L.append(f"- **{f}**: {why}.")
    pending = sorted(set(state.get("planned", [])) - set(fams) - set(held))
    if pending:
        L.append(f"- Not yet uploaded (rendering or review pending): {', '.join(pending)}.")
    L += [
        "",
        "## Source-defect flags",
        "",
        "Per-clip `flags` come from the source-defect register: properties of the VBVR source",
        "clip (ties, ground truth that contradicts the prompt, no visible change, ...). They are",
        "kept as metadata and are not filtered on in r1.",
        "",
        "| family | flag | clips |",
        "|---|---|---:|",
    ]
    for f in fams:
        for flag, n in sorted(audits[f].get("flags", {}).items()):
            L.append(f"| {f} | `{flag}` | {n:,} |")
    L += ["", f"Generated by `scripts/blender_train/release_upload.py` into `{repo}`.", ""]
    return "\n".join(L).encode()


# ---------------------------------------------------------------- verification


def verify_on_hub(api, repo: str, revision: str, files: dict[str, dict[str, Any]], fam: str):  # noqa: ANN001, ANN201
    """Every committed file matches (size + LFS sha256 or git blob id); the family's tar
    list equals the packed set."""
    infos = hub(
        "get_paths_info",
        lambda: api.get_paths_info(
            repo, list(files), expand=False, revision=revision, repo_type="dataset"
        ),
    )
    got = {i.path: i for i in infos}
    bad = []
    for path, want in files.items():
        i = got.get(path)
        if i is None:
            bad.append(f"{path}: missing")
        elif i.size != want["bytes"]:
            bad.append(f"{path}: size {i.size} != {want['bytes']}")
        elif i.lfs is not None and i.lfs.sha256 != want["sha256"]:
            bad.append(f"{path}: lfs sha256 differs")
        elif i.lfs is None and i.blob_id != want.get("blob_id"):
            bad.append(f"{path}: blob id differs")
    listed = list_dir(api, repo, f"videos/{fam}", revision)
    packed = sorted(p for p in files if p.startswith(f"videos/{fam}/"))
    if listed != packed:
        bad.append(f"videos/{fam} lists {listed}, packed {packed}")
    return bad


# ---------------------------------------------------------------- main loop


def load_state(out: Path, repo: str) -> dict[str, Any]:
    """PVC-side state keyed by family."""
    p = out / "state.json"
    st = json.loads(p.read_text()) if p.exists() else {"repo": repo, "families": {}}
    if st.get("repo") != repo:
        raise SystemExit(f"state.json is for {st.get('repo')}, not {repo}")
    return st


def save_state(out: Path, st: dict[str, Any]) -> None:
    """Write state.json atomically."""
    write_atomic(out / "state.json", json.dumps(st, indent=1, sort_keys=True))


def pending_families(out: Path, st: dict[str, Any], only: set[str] | None) -> list[str]:
    """Approved, not held, not yet uploaded."""
    res = []
    for p in sorted((out / "approvals").glob("*.json")):
        ap = json.loads(p.read_text())
        f = ap["family"]
        if only and f not in only:
            continue
        if ap.get("verdict") != "pass" or f in sel.HELD_FAMILIES:
            log("SKIP", f, "verdict", ap.get("verdict"), "held" if f in sel.HELD_FAMILIES else "")
            continue
        done = st["families"].get(f, {})
        if done.get("status") == "uploaded":
            if done.get("rows_sha256") != ap.get("rows_sha256"):
                log("SKIP", f, "already uploaded with other rows; needs a manual decision")
            continue
        res.append(f)
    return res


def upload_family(api, repo: str, fam: str, out: Path, st: dict[str, Any], dry: bool) -> None:  # noqa: ANN001
    """Pack, commit and verify one approved family."""
    t0 = time.time()
    ap = json.loads((out / "approvals" / f"{fam}.json").read_text())
    audit = json.loads((out / "audit" / fam / "audit.json").read_text())
    body = (out / "audit" / fam / "rows.jsonl").read_bytes()
    rows_sha = hashlib.sha256(body).hexdigest()
    if audit.get("status") != "audited":
        raise RuntimeError(f"{fam}: audit status {audit.get('status')}")
    if not (ap["rows_sha256"] == audit["rows_sha256"] == rows_sha):
        raise RuntimeError(f"{fam}: approval does not match the current audit rows")
    rows = [json.loads(x) for x in body.decode().splitlines()]
    if len(rows) != audit["shipped"]:
        raise RuntimeError(f"{fam}: rows {len(rows)} != audit shipped {audit['shipped']}")
    st["families"][fam] = {"status": "packing", "rows_sha256": rows_sha, "rows": len(rows)}
    save_state(out, st)
    chunks = assign_tars(rows, fam)
    work = Path(tempfile.mkdtemp(prefix=f"up-{fam}-", dir=os.environ.get("TMPDIR", "/tmp")))
    try:
        vids, dest = work / "v", work / "t"
        vids.mkdir()
        dest.mkdir()
        extract_videos(rows, vids)
        tars = pack(chunks, vids, dest)
        shutil.rmtree(vids)
        jsonl = hub_rows(rows)
        write_atomic(out / "hub" / "metadata" / f"{fam}.jsonl", jsonl)
        fams = sorted({f for f, s in st["families"].items() if s.get("status") == "uploaded"})
        csv_path = work / "metadata.csv"
        per = csv_body(sorted(set(fams) | {fam}), out, csv_path)
        if per[fam] != len(rows):
            raise RuntimeError(f"{fam}: csv rows {per[fam]} != {len(rows)}")
        st_next = json.loads(json.dumps(st))
        st_next["families"][fam] = {"status": "uploaded"}
        card = readme(repo, st_next, out) if not dry else b""
        if dry:
            log(
                "DRY",
                fam,
                [(t["path"], t["bytes"], t["clips"]) for t in tars],
                csv_path.stat().st_size,
            )
            st["families"].pop(fam)
            save_state(out, st)
            return
        from huggingface_hub import CommitOperationAdd, CommitOperationDelete

        small = {
            f"metadata/{fam}.jsonl": jsonl,
            "metadata.csv": csv_path,
            "README.md": card,
        }
        files = {t["path"]: {"bytes": t["bytes"], "sha256": t["sha256"]} for t in tars}
        for p, data in small.items():
            files[p] = digest(data)
        stale = [p for p in list_dir(api, repo, f"videos/{fam}") if p not in files]
        ops = [CommitOperationAdd(path_in_repo=t["path"], path_or_fileobj=t["local"]) for t in tars]
        ops += [
            CommitOperationAdd(
                path_in_repo=p, path_or_fileobj=d if isinstance(d, bytes) else str(d)
            )
            for p, d in small.items()
        ]
        ops += [CommitOperationDelete(path_in_repo=p) for p in stale]
        st["families"][fam]["status"] = "committing"
        save_state(out, st)
        total = sum(t["bytes"] for t in tars)
        design = audit["final_design"]["design_version"]
        log("COMMIT", fam, f"{len(tars)} tars {total / 1e9:.2f} GB, {len(rows)} clips")
        t1 = time.time()
        info = hub(
            f"commit {fam}",
            lambda: api.create_commit(
                repo,
                ops,
                commit_message=f"{fam}: {len(rows):,} clips ({design})",
                commit_description=(
                    f"rows.jsonl sha256 {rows_sha}; approval {ap.get('time')}; "
                    + ", ".join(f"{t['path']} {t['sha256']}" for t in tars)
                ),
                repo_type="dataset",
                num_threads=4,
            ),
            attempts=3,
        )
        up_s = time.time() - t1
        bad = verify_on_hub(api, repo, info.oid, files, fam)
        if bad:
            st["families"][fam]["status"] = "verify_failed"
            st["families"][fam]["problems"] = bad
            save_state(out, st)
            raise RuntimeError(f"{fam}: Hub verification failed: {bad[:5]}")
        csv_per = count_csv(csv_path)
        st["families"][fam] = {
            "status": "uploaded",
            "rows_sha256": rows_sha,
            "rows": len(rows),
            "csv_rows": per[fam],
            "csv_rows_parsed": csv_per.get(fam, 0),
            "commit": info.oid,
            "commit_url": getattr(info, "commit_url", ""),
            "tars": {t["path"]: {k: t[k] for k in ("sha256", "bytes", "clips")} for t in tars},
            "bytes": total,
            "upload_seconds": round(up_s, 1),
            "seconds": round(time.time() - t0, 1),
            "time": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "verified": True,
        }
        save_state(out, st)
        log("UPLOADED", fam, info.oid, f"{total / 1e6 / max(up_s, 1e-3):.1f} MB/s")
    finally:
        shutil.rmtree(work, ignore_errors=True)


def list_dir(api, repo: str, path: str, revision: str | None = None) -> list[str]:  # noqa: ANN001
    """Sorted file paths under ``path`` on the Hub ([] when the folder does not exist)."""
    from huggingface_hub.errors import EntryNotFoundError

    def call() -> list[str]:
        try:
            tree = api.list_repo_tree(
                repo, path_in_repo=path, revision=revision, repo_type="dataset"
            )
            return sorted(i.path for i in tree)
        except EntryNotFoundError:
            return []

    return hub(f"list {path}", call)


def cmd_create(a: argparse.Namespace) -> None:
    """Create the private dataset repo; refuse if it exists."""
    from huggingface_hub import HfApi

    api = HfApi(token=_token(a))
    if api.repo_exists(a.repo, repo_type="dataset"):
        raise SystemExit(f"{a.repo} already exists; refusing to reuse it")
    url = api.create_repo(a.repo, repo_type="dataset", private=True, exist_ok=False)
    info = api.repo_info(a.repo, repo_type="dataset")
    print(url, "private:", info.private)


def cmd_upload(a: argparse.Namespace) -> None:
    """Upload every pending approved family, then exit."""
    from huggingface_hub import HfApi

    out: Path = a.out
    if (out / "STOP").exists():
        raise SystemExit(f"STOP present: {(out / 'STOP').read_text()[:500]}")
    st = load_state(out, a.repo)
    st["holds"] = {
        p.stem: json.loads(p.read_text()).get("reason", "held at review")
        for p in sorted((out / "holds").glob("*.json"))
    }
    st["planned"] = sorted(
        {sel.shard_family(n[: -len(".jsonl.gz")]) for p in ("bulk1", "bulk3")
         if (Path(a.bt_root) / "bulk" / p / "jobs").is_dir()
         for n in os.listdir(Path(a.bt_root) / "bulk" / p / "jobs") if n.endswith(".jsonl.gz")}
    )  # fmt: skip
    api = HfApi(token=None if a.dry_run else _token(a))
    if not a.dry_run:
        info = hub("repo_info", lambda: api.repo_info(a.repo, repo_type="dataset"))
        if not info.private and not a.allow_public:
            raise SystemExit(f"{a.repo} is public; pass --allow-public to upload to it")
        log("REPO", a.repo, "private" if info.private else "PUBLIC: every commit is visible")
    only = set(a.families.split(",")) if a.families else None
    todo = pending_families(out, st, only)
    log("PENDING", todo)
    for fam in todo:
        try:
            upload_family(api, a.repo, fam, out, st, a.dry_run)
        except Stop as e:
            write_atomic(out / "STOP", f"{time.strftime('%Y-%m-%dT%H:%M:%SZ')} {fam}\n{e}\n")
            st["families"].setdefault(fam, {})["status"] = "stopped"
            save_state(out, st)
            log("STOP", fam, str(e)[:1000])
            sys.exit(3)
    log("DONE", Counter(s.get("status") for s in st["families"].values()))


def _token(a: argparse.Namespace) -> str:
    tok = os.environ.get("HF_TOKEN") or (
        Path(a.token_file).expanduser().read_text().strip() if a.token_file else ""
    )
    if not tok:
        raise SystemExit("no HF token (HF_TOKEN or --token-file)")
    return tok


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create")
    c.add_argument("--repo", required=True)
    c.add_argument("--token-file", default="~/.cache/huggingface/xvreason_token")
    u = sub.add_parser("upload")
    u.add_argument("--repo", required=True)
    u.add_argument("--out", type=Path, required=True)
    u.add_argument("--bt-root", default="/outputs/blender-train-1m")
    u.add_argument("--families", default="")
    u.add_argument("--token-file", default="")
    u.add_argument("--dry-run", action="store_true")
    u.add_argument(
        "--allow-public", action="store_true", help="the owner made the repo public (11-27)"
    )
    a = ap.parse_args()
    cmd_create(a) if a.cmd == "create" else cmd_upload(a)


if __name__ == "__main__":
    main()
