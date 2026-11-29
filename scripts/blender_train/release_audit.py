"""Deterministic release audit of the Blender 1M training set, per family (cluster Job).

Usage (inside ``k8s/blender-train/release-audit.yaml``; stdlib + Pillow + ffmpeg/ffprobe)::

    python3 release_audit.py --out /outputs/blender-train-1m/release/r1 \
        --families all|G-13,O-83 [--survey-only] [--workers 4]

Per family:

* **scan** - rows of every run's *done* shards (``runs/<run>/out/<F>/<stem>.jsonl``; a shard
  without its ``done`` marker does not count). The plan's job files
  (``bulk/<plan>/jobs/<stem>.jsonl.gz``) give the planned clips and each clip's VBVR source
  path (``record.video``), which fixes the release path
  ``<generator>/<task>/<sample>/video.mp4``.
* **select** - :func:`release_select.classify`: shipped rows, exclusions by reason, final design.
* **finish** - every planned shard index has a done shard of the final design that is not
  burned (no clip left a manifest), allowing only a documented shortfall.
* **verify** (finished, not held, not ``--survey-only``) - every shipped ``video.mp4`` is read
  from its shard tar: present, non-empty, size equal to the row's ``video_bytes``, sha256
  recorded. ffprobe decodes a random 200 and checks frame count and fps against the row.
  Contact sheets of a random 48: first, middle and last frame decoded from the shipped
  ``video.mp4``, prompt underneath.

Writes ``<out>/audit/<F>/{audit.json, rows.jsonl, excluded.jsonl, sample.json, ffprobe.json,
sheet-<k>.jpg}`` and ``<out>/audit/summary.json``. ``rows.jsonl`` is what the upload Job ships;
an approval names its sha256, so a re-audit voids the approval.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import traceback
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path, PurePosixPath
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import release_select as sel  # noqa: E402

ROOT = Path(os.environ.get("BT_ROOT", "/outputs/blender-train-1m"))
RUNS = ROOT / "runs"
PLANS = ROOT / "bulk"
FONTS = ROOT / "tools/fonts/dejavu"
FFMPEG = os.environ.get("FFMPEG", "/usr/bin/ffmpeg")
FFPROBE = os.environ.get("FFPROBE", "/usr/bin/ffprobe")
IO_THREADS = int(os.environ.get("IO_THREADS", "12"))
N_PROBE = 200
N_SHEET = 48
PER_SHEET = 16
THUMB = 128
SHEET_W = 1600
JOB_RE = re.compile(r'^\{"design":"[^"]*","record":\{"family":"([^"]+)","clip_id":"([^"]+)",'
                    r'"video":"([^"]+)"')  # fmt: skip
#: Fields of a shipped row that go to the Hub (``metadata/<F>.jsonl``).
HUB_FIELDS = (
    "video",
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

_DONE: dict[str, set[str]] = {}
_PLAN_STEMS: dict[str, list[str]] = {}


def log(*a: object) -> None:
    """Print one flushed, timestamped line."""
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def file_sha256(path: Path) -> str:
    """sha256 of a file."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_atomic(path: Path, data: bytes | str) -> None:
    """Write via a temp file and rename (the PVC is shared)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp.{os.getpid()}")
    tmp.write_bytes(data.encode() if isinstance(data, str) else data)
    tmp.replace(path)


def done_stems(run: str) -> set[str]:
    """Stems of the run's done markers (cached per process)."""
    if run not in _DONE:
        d = RUNS / run / "done"
        try:
            names = os.listdir(d)
        except OSError:
            names = []
        _DONE[run] = {n[: -len(".json")] for n in names if n.endswith(".json")}
    return _DONE[run]


def plan_stems(plan: str) -> list[str]:
    """Stems of the plan's job files (cached per process)."""
    if plan not in _PLAN_STEMS:
        names = os.listdir(PLANS / plan / "jobs")
        _PLAN_STEMS[plan] = sorted(n[: -len(".jsonl.gz")] for n in names if n.endswith(".jsonl.gz"))
    return _PLAN_STEMS[plan]


def read_plan_shard(plan: str, stem: str) -> list[tuple[str, str]]:
    """``[(clip_id, vbvr_video), ...]`` of one planned shard, in job order."""
    out = []
    with gzip.open(PLANS / plan / "jobs" / f"{stem}.jsonl.gz", "rt") as fh:
        for line in fh:
            if not line.strip():
                continue
            m = JOB_RE.match(line)
            if m:
                out.append((m.group(2), m.group(3)))
            else:
                rec = json.loads(line)["record"]
                out.append((rec["clip_id"], rec["video"]))
    return out


def read_rows(run: str, family: str, stem: str) -> list[dict[str, Any]]:
    """Rows of one shard's sidecar, tagged with the run."""
    rows = []
    text = (RUNS / run / "out" / family / f"{stem}.jsonl").read_text()
    for line in text.splitlines():
        if line.strip():
            r = json.loads(line)
            r["run"] = run
            rows.append(r)
    return rows


def release_path(vbvr_video: str | None, family: str, clip_id: str) -> str:
    """``<generator>/<task>/<sample>/video.mp4`` mirroring VBVR, else ``<F>/<clip_id>/...``."""
    if vbvr_video:
        return str(PurePosixPath(vbvr_video).parent / "video.mp4")
    return f"{family}/{clip_id}/video.mp4"


# ---------------------------------------------------------------- scan / select / finish


def scan(family: str, pool: ThreadPoolExecutor) -> dict[str, Any]:
    """Rows of done shards in every run, plus per-shard bookkeeping."""
    jobs, inconsistent, in_progress = [], [], []
    for run in sel.RUN_ORDER:
        d = RUNS / run / "out" / family
        try:
            names = set(os.listdir(d))
        except OSError:
            names = set()
        done = {s for s in done_stems(run) if sel.shard_family(s) == family}
        for stem in sorted(done):
            if f"{stem}.jsonl" in names and f"{stem}.tar" in names:
                jobs.append((run, stem))
            else:
                inconsistent.append(f"{run}/{stem}")
        for n in names:
            if n.endswith(".jsonl") and n[: -len(".jsonl")] not in done:
                in_progress.append(f"{run}/{n[: -len('.jsonl')]}")
    results = list(pool.map(lambda j: read_rows(j[0], family, j[1]), jobs))
    shard_rows = {j: rs for j, rs in zip(jobs, results, strict=True)}
    return {
        "shard_rows": shard_rows,
        "inconsistent": inconsistent,
        "in_progress": sorted(in_progress),
    }


def audit_family(family: str, out: Path, survey_only: bool) -> dict[str, Any]:
    """Audit one family; writes its files under ``out/audit/<F>/`` and returns audit.json."""
    t0 = time.time()
    fam_dir = out / "audit" / family
    fam_dir.mkdir(parents=True, exist_ok=True)
    rep: dict[str, Any] = {"family": family, "time": time.strftime("%Y-%m-%dT%H:%M:%SZ")}
    try:
        with ThreadPoolExecutor(IO_THREADS) as pool:
            _audit(family, fam_dir, survey_only, pool, rep)
    except Exception as e:  # noqa: BLE001 - recorded, the family is then not released
        rep["status"] = "error"
        rep["error"] = f"{e!r}\n{traceback.format_exc()[-3000:]}"
    rep["seconds"] = round(time.time() - t0, 1)
    write_atomic(fam_dir / "audit.json", json.dumps(rep, indent=1, sort_keys=True))
    log("AUDIT", family, rep.get("status"), rep.get("shipped"), f"{rep['seconds']}s")
    return rep


def _audit(
    family: str, fam_dir: Path, survey_only: bool, pool: ThreadPoolExecutor, rep: dict
) -> None:
    sc = scan(family, pool)
    shard_rows: dict[tuple[str, str], list[dict]] = sc["shard_rows"]
    rows = [r for rs in shard_rows.values() for r in rs]
    rep["rows_seen"] = len(rows)
    rep["inconsistent_shards"] = sc["inconsistent"]
    rep["in_progress_shards"] = len(sc["in_progress"])
    if not rows:
        rep["status"] = "not_started"
        return
    shipped, excluded, fd = sel.classify(family, rows)
    rep["final_design"] = fd.to_dict()
    rep["held"] = sel.HELD_FAMILIES.get(family)
    rep["known_shortfall"] = sel.KNOWN_SHORTFALLS.get(family)

    # Plan: planned shards and clips, VBVR paths.
    plan = sel.PLAN_OF_RUN[fd.run]
    stems = [s for s in plan_stems(plan) if sel.shard_family(s) == family]
    planned = dict(zip(stems, pool.map(lambda s: read_plan_shard(plan, s), stems), strict=True))
    video_of: dict[str, str] = {}
    dup_plan = 0
    for jobs in planned.values():
        for cid, v in jobs:
            dup_plan += cid in video_of
            video_of[cid] = v
    rep["plan"] = {
        "plan": plan,
        "shards": len(planned),
        "clips": sum(len(j) for j in planned.values()),
        "duplicate_clip_ids": dup_plan,
    }

    # Finish: each planned index needs a done, non-burned shard of the final design.
    by_run: dict[str, dict[str, int]] = defaultdict(lambda: {"shards": 0, "rows": 0})
    burned, count_mismatch = [], []
    plan_count = {sel.shard_index(s): len(j) for s, j in planned.items()}
    done_final: set[int] = set()
    for (run, stem), rs in shard_rows.items():
        by_run[run]["shards"] += 1
        by_run[run]["rows"] += len(rs)
        if run not in fd.runs:
            continue
        if not rs or all(r.get("status") == "refused" for r in rs):
            burned.append(f"{run}/{stem}")
            continue
        if {r.get("design_version") for r in rs} - {None} != {fd.design_version}:
            continue
        idx = sel.shard_index(stem)
        if plan_count.get(idx) != len(rs):
            count_mismatch.append(f"{run}/{stem}: {len(rs)} rows, plan {plan_count.get(idx)}")
        done_final.add(idx)
    missing, allowed = sel.missing_shards(set(plan_count), done_final, family)
    rep["by_run"] = dict(by_run)
    rep["burned_shards"] = burned
    rep["row_count_mismatch"] = count_mismatch
    rep["missing_shards"] = missing
    finished = allowed and not count_mismatch

    # Completeness of the final-design clip set against the plan.
    reasons = Counter(reason for _, reason in excluded)
    final_ids = {r["clip_id"] for r in shipped} | {
        r["clip_id"] for r, why in excluded if why in ("refused", "failed", "blind")
    }
    rep["shipped"] = len(shipped)
    rep["excluded"] = {k: reasons.get(k, 0) for k in sel.REASONS}
    rep["not_rendered"] = len(set(video_of) - final_ids)
    rep["unplanned_rows"] = len(final_ids - set(video_of))
    rep["shipped_by_run"] = dict(Counter(r["run"] for r in shipped))
    rep["bundle_of_run"] = {r["run"]: r["bundle"] for r in shipped}
    if rep["held"]:
        would, _, _ = sel.classify(family, rows, held=False)
        rep["would_ship_if_released"] = len(would)
    rep["flags"] = dict(Counter(f for r in shipped for f in r.get("flags") or []))
    rep["failure_reasons"] = dict(
        Counter(
            x.split(":", 1)[0]
            for r, why in excluded
            if why == "failed"
            for x in r.get("reasons") or []
        ).most_common(12)
    )
    rep["rules_ok"] = all(sel.ships(r, fd) for r in shipped)
    rep["empty_prompts"] = sum(not (r.get("natural_prompt") or "").strip() for r in shipped)

    # Rows for the Hub, with release paths.
    out_rows = []
    fallback = 0
    for r in shipped:
        v = video_of.get(r["clip_id"])
        fallback += v is None
        out_rows.append(
            {
                "video": release_path(v, family, r["clip_id"]),
                "prompt": r.get("natural_prompt") or "",
                "family": family,
                "clip_id": r["clip_id"],
                "design_version": r["design_version"],
                "bundle": r["bundle"],
                "worker_bundle": r.get("worker_bundle"),
                "run": r["run"],
                "shard": r["shard"],
                "frames": r["frames"],
                "fps": r["fps"],
                "flags": r.get("flags") or [],
                "checks": r.get("checks") or {},
                "sha256": None,
                "bytes": r.get("video_bytes"),
                "vbvr_video": v,
                "src_tar": str(RUNS / r["run"] / "out" / family / f"{r['shard']}.tar"),
                "src_member": f"{family}_{r['clip_id']}/video.mp4",
            }
        )
    rep["mapping"] = "vbvr" if not fallback else f"fallback for {fallback} clips"
    rep["unique_paths"] = len({r["video"] for r in out_rows}) == len(out_rows)
    excl_lines = "".join(
        json.dumps(
            {
                "clip_id": r["clip_id"],
                "run": r["run"],
                "shard": r["shard"],
                "reason": why,
                "status": r.get("status"),
                "design_version": r.get("design_version"),
                "verifier": [x[:160] for x in (r.get("reasons") or [])][:4],
                "controls_wrongly_passed": r.get("controls_wrongly_passed") or [],
            },
            separators=(",", ":"),
        )
        + "\n"
        for r, why in sorted(excluded, key=lambda x: (x[1], x[0]["clip_id"], x[0]["run"]))
    )
    write_atomic(fam_dir / "excluded.jsonl", excl_lines)

    if rep["held"]:
        rep["status"] = "held"
        return
    if not finished:
        rep["status"] = "unfinished"
        return
    if survey_only:
        rep["status"] = "finished_unverified"
        return
    verify(family, fd, out_rows, fam_dir, pool, rep)
    problems = verify_problems(rep)
    rep["problems"] = problems
    rep["status"] = "audited" if not problems else "audit_failed"
    body = "".join(json.dumps(r, separators=(",", ":"), sort_keys=True) + "\n" for r in out_rows)
    write_atomic(fam_dir / "rows.jsonl", body)
    rep["rows_sha256"] = hashlib.sha256(body.encode()).hexdigest()
    rep["rows_bytes"] = len(body.encode())


def verify_problems(rep: dict[str, Any]) -> list[str]:
    """Reasons the deterministic audit fails (empty = pass)."""
    p = []
    v, fp = rep.get("video", {}), rep.get("ffprobe", {})
    if not rep.get("rules_ok"):
        p.append("a shipped row violates the selection rule")
    if not rep.get("unique_paths"):
        p.append("release paths are not unique")
    if rep.get("unplanned_rows"):
        p.append(f"{rep['unplanned_rows']} rows not in the plan")
    if rep.get("plan", {}).get("duplicate_clip_ids"):
        p.append("plan has duplicate clip ids")
    if rep.get("empty_prompts"):
        p.append(f"{rep['empty_prompts']} shipped clips with an empty prompt")
    for k in ("missing", "empty", "size_mismatch"):
        if v.get(k):
            p.append(f"video {k}: {v[k]}")
    if v.get("checked") != rep.get("shipped"):
        p.append(f"videos checked {v.get('checked')} != shipped {rep.get('shipped')}")
    for k in ("decode_errors", "frame_mismatch", "fps_mismatch"):
        if fp.get(k):
            p.append(f"ffprobe {k}: {fp[k]}")
    if fp.get("n", 0) < min(N_PROBE, rep.get("shipped", 0)):
        p.append("ffprobe sample short")
    if rep.get("sheet_errors"):
        p.append(f"frame extraction failed for {len(rep['sheet_errors'])} sheet clips")
    return p


# ---------------------------------------------------------------- verify


def verify(
    family: str,
    fd: sel.FinalDesign,
    out_rows: list[dict[str, Any]],
    fam_dir: Path,
    pool: ThreadPoolExecutor,
    rep: dict[str, Any],
) -> None:
    """Hash every shipped video from its tar; ffprobe 200; contact sheets of 48."""
    ids = [r["clip_id"] for r in out_rows]
    probe_ids = set(random.Random(f"ffprobe:{family}").sample(ids, min(N_PROBE, len(ids))))
    sheet_ids = random.Random(f"sheet:{family}").sample(ids, min(N_SHEET, len(ids)))
    keep = probe_ids | set(sheet_ids)
    tmp = Path(tempfile.mkdtemp(prefix=f"audit-{family}-", dir=os.environ.get("TMPDIR", "/tmp")))
    by_tar: dict[str, list[dict]] = defaultdict(list)
    for r in out_rows:
        by_tar[r["src_tar"]].append(r)

    def read_tar(tar: str) -> dict[tuple[str, str], tuple[str, int]]:
        want = {r["src_member"]: r for r in by_tar[tar]}
        got: dict[tuple[str, str], tuple[str, int]] = {}
        with tarfile.open(tar, "r|") as t:  # one sequential pass (CephFS)
            for m in t:
                r = want.get(m.name)
                if r is None or not m.isfile():
                    continue
                fh = t.extractfile(m)
                data = fh.read() if fh else b""
                got[(tar, m.name)] = (hashlib.sha256(data).hexdigest(), len(data))
                if r["clip_id"] in keep and data:
                    (tmp / f"{r['clip_id']}.mp4").write_bytes(data)
        return got

    found: dict[tuple[str, str], tuple[str, int]] = {}
    for got in pool.map(read_tar, sorted(by_tar)):
        found.update(got)
    stats = Counter()
    for r in out_rows:
        h = found.get((r["src_tar"], r["src_member"]))
        stats["checked"] += 1
        if h is None:
            stats["missing"] += 1
            continue
        sha, n = h
        if n == 0:
            stats["empty"] += 1
        if r["bytes"] is not None and n != r["bytes"]:
            stats["size_mismatch"] += 1
        r["sha256"], r["bytes"] = sha, n
        stats["bytes_total"] += n
    stats["unique_sha256"] = len({r["sha256"] for r in out_rows if r["sha256"]})
    rep["video"] = dict(stats)

    rows_by_id = {r["clip_id"]: r for r in out_rows}
    probes = list(pool.map(lambda c: ffprobe(tmp / f"{c}.mp4", rows_by_id[c]), sorted(probe_ids)))
    fp = Counter()
    for p in probes:
        fp["n"] += 1
        fp["decode_errors"] += bool(p["errors"])
        fp["frame_mismatch"] += p["frames"] != p["want_frames"]
        fp["fps_mismatch"] += p["fps"] is None or abs(p["fps"] - p["want_fps"]) > 1e-3
    rep["ffprobe"] = dict(fp)
    rep["ffprobe"]["codecs"] = dict(Counter(f"{p['codec']} {p['size']}" for p in probes))
    write_atomic(fam_dir / "ffprobe.json", json.dumps(probes, indent=0))

    items = list(pool.map(lambda c: sheet_item(tmp, rows_by_id[c]), sheet_ids))
    rep["sheet_errors"] = [i["clip_id"] for i in items if i["error"]]
    sheets = make_sheets(family, fd, items, fam_dir)
    rep["sheets"] = sheets
    sample = [
        {k: i[k] for k in ("k", "sheet", "clip_id", "run", "shard", "frames", "fps", "error")}
        | {"prompt": rows_by_id[i["clip_id"]]["prompt"], "flags": rows_by_id[i["clip_id"]]["flags"]}
        for i in items
    ]
    write_atomic(fam_dir / "sample.json", json.dumps(sample, indent=1))
    shutil.rmtree(tmp, ignore_errors=True)


def ffprobe(path: Path, row: dict[str, Any]) -> dict[str, Any]:
    """Decode one video fully with ffprobe; frame count, fps, codec, stderr."""
    res: dict[str, Any] = {
        "clip_id": row["clip_id"],
        "want_frames": row["frames"],
        "want_fps": float(row["fps"]),
        "frames": None,
        "fps": None,
        "codec": None,
        "size": None,
        "errors": "",
    }
    if not path.exists():
        res["errors"] = "video not extracted"
        return res
    p = subprocess.run(
        [FFPROBE, "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
         "stream=codec_name,width,height,pix_fmt,r_frame_rate,nb_read_frames", "-of", "json",
         str(path)],
        capture_output=True, text=True, timeout=300, check=False,
    )  # fmt: skip
    res["errors"] = (p.stderr.strip() or ("" if p.returncode == 0 else f"rc {p.returncode}"))[:400]
    try:
        st = json.loads(p.stdout)["streams"][0]
        num, den = (int(x) for x in st["r_frame_rate"].split("/"))
        res["frames"] = int(st["nb_read_frames"])
        res["fps"] = num / den if den else None
        res["codec"] = f"{st.get('codec_name')}/{st.get('pix_fmt')}"
        res["size"] = f"{st.get('width')}x{st.get('height')}"
    except (KeyError, IndexError, ValueError, TypeError) as e:
        res["errors"] = (res["errors"] + f" parse {e!r}")[:400]
    return res


def sheet_item(tmp: Path, row: dict[str, Any]) -> dict[str, Any]:
    """First, middle and last frame of the shipped video, decoded with ffmpeg."""
    from PIL import Image

    n = int(row["frames"])
    want = [0, (n - 1) // 2, n - 1]
    uniq = sorted(set(want))
    item: dict[str, Any] = {
        "clip_id": row["clip_id"],
        "run": row["run"],
        "shard": row["shard"],
        "frames": n,
        "fps": row["fps"],
        "prompt": row["prompt"],
        "frame_idx": want,
        "images": [],
        "error": "",
    }
    src = tmp / f"{row['clip_id']}.mp4"
    pat = tmp / f"{row['clip_id']}_f%d.png"
    expr = "+".join(f"eq(n\\,{i})" for i in uniq)
    p = subprocess.run(
        [FFMPEG, "-v", "error", "-i", str(src), "-vf", f"select={expr}", "-vsync", "0",
         str(pat)],
        capture_output=True, text=True, timeout=300, check=False,
    )  # fmt: skip
    files = [tmp / f"{row['clip_id']}_f{k + 1}.png" for k in range(len(uniq))]
    if p.returncode != 0 or not all(f.exists() for f in files):
        item["error"] = (p.stderr.strip() or f"rc {p.returncode}")[:300] or "frames missing"
        return item
    imgs = {i: Image.open(f).convert("RGB") for i, f in zip(uniq, files, strict=True)}
    item["images"] = [imgs[i] for i in want]
    return item


def _font(bold: bool, size: int) -> Any:
    from PIL import ImageFont

    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(str(FONTS / name), size, layout_engine=ImageFont.Layout.BASIC)
    except OSError:
        return ImageFont.load_default()


def _wrap(text: str, font: Any, width: int, max_lines: int) -> list[str]:
    """Greedy word wrap to ``width`` px; a cut-off text ends in ``...``."""
    lines, cur = [], ""
    for w in text.split():
        nxt = f"{cur} {w}".strip()
        if font.getlength(nxt) <= width or not cur:
            cur = nxt
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1][:-4].rstrip() + " ..."
    return lines


def make_sheets(
    family: str, fd: sel.FinalDesign, items: list[dict[str, Any]], fam_dir: Path
) -> list[str]:
    """3 JPEG sheets of 16 clips: 4 x 4 cells, each first | middle | last + prompt."""
    from PIL import Image, ImageDraw

    cols, gap, pad = 4, 3, 5
    cell_w = SHEET_W // cols
    head_f, text_f, title_f = _font(True, 11), _font(False, 10), _font(True, 15)
    lines_max, line_h = 6, 12
    cell_h = 14 + THUMB + 4 + lines_max * line_h + 8
    names = []
    n_sheets = (len(items) + PER_SHEET - 1) // PER_SHEET
    for s in range(n_sheets):
        chunk = items[s * PER_SHEET : (s + 1) * PER_SHEET]
        rows_n = (len(chunk) + cols - 1) // cols
        img = Image.new("RGB", (SHEET_W, 26 + rows_n * cell_h), (250, 250, 248))
        d = ImageDraw.Draw(img)
        d.text(
            (pad, 5),
            f"{family}  {fd.design_version}  sheet {s + 1}/{n_sheets}   "
            "each clip: first | middle | last frame of the shipped video.mp4",
            fill=(20, 20, 20),
            font=title_f,
        )
        for j, it in enumerate(chunk):
            k = s * PER_SHEET + j + 1
            it["k"], it["sheet"] = k, s + 1
            x0 = (j % cols) * cell_w + pad
            y0 = 26 + (j // cols) * cell_h
            d.text(
                (x0, y0),
                f"#{k} {it['clip_id']}  {it['run']}  n={it['frames']}",
                fill=(150, 20, 20) if it["error"] else (30, 30, 90),
                font=head_f,
            )
            for f in range(3):
                xx = x0 + f * (THUMB + gap)
                if it["images"]:
                    img.paste(it["images"][f].resize((THUMB, THUMB), Image.LANCZOS), (xx, y0 + 14))
                else:
                    d.rectangle([xx, y0 + 14, xx + THUMB, y0 + 14 + THUMB], outline=(200, 0, 0))
                    d.text((xx + 4, y0 + 60), "DECODE FAIL", fill=(200, 0, 0), font=head_f)
            ty = y0 + 14 + THUMB + 4
            for ln in _wrap(it["prompt"], text_f, cell_w - 2 * pad, lines_max):
                d.text((x0, ty), ln, fill=(40, 40, 40), font=text_f)
                ty += line_h
        name = f"sheet-{s + 1}.jpg"
        img.save(fam_dir / name, quality=88)
        names.append(name)
    for it in items:
        it.pop("images", None)
    return names


# ---------------------------------------------------------------- bundles, main


def bundle_files(sha: str) -> dict[str, str]:
    """``path -> sha256`` of a design bundle's source tree."""
    out = {}
    with tarfile.open(ROOT / "bundle" / sha / "src.tar.gz", "r:gz") as t:
        for m in t:
            if m.isfile():
                fh = t.extractfile(m)
                out[m.name] = hashlib.sha256(fh.read() if fh else b"").hexdigest()
    return out


def bundle_diff(reports: list[dict[str, Any]], out: Path) -> list[dict[str, Any]]:
    """For a family shipping clips of one design version from two design bundles, list the
    source files that differ between them (evidence the design did not change)."""
    pairs: dict[tuple[str, str], list[str]] = defaultdict(list)
    for rep in reports:
        fd = rep.get("final_design")
        if not fd or not rep.get("shipped_by_run"):
            continue
        bundles = {rep.get("bundle_of_run", {}).get(r) for r in rep["shipped_by_run"]} - {None}
        for b in bundles - {fd["bundle"]}:
            pairs[(b, fd["bundle"])].append(rep["family"])
    res = []
    for (a, b), fams in sorted(pairs.items()):
        fa, fb = bundle_files(a), bundle_files(b)
        changed = sorted(p for p in set(fa) | set(fb) if fa.get(p) != fb.get(p))
        # A design edited without a VERSION bump would make the older bundle's clips a
        # different design under the same design_version: name such families explicitly.
        own = {f: [p for p in changed if Path(p).stem == f.lower().replace("-", "")] for f in fams}
        res.append(
            {
                "from": a,
                "to": b,
                "families": sorted(fams),
                "changed_files": changed,
                "families_with_changed_own_files": {f: v for f, v in own.items() if v},
            }
        )
    write_atomic(out / "audit" / "bundle-diff.json", json.dumps(res, indent=1))
    return res


def zoom(spec: str, out: Path, n_frames: int = 8, size: int = 320) -> None:
    """Closer look at suspect shipped clips (``F:clip_id,F:clip_id``): writes
    ``zoom/<F>_<id>.jpg`` (``n_frames`` evenly spaced frames of the shipped video) and
    ``zoom/<F>_<id>.manifest.json`` (the render manifest from the same shard tar)."""
    from PIL import Image, ImageDraw

    zdir = out / "zoom"
    zdir.mkdir(parents=True, exist_ok=True)
    for item in filter(None, spec.split(",")):
        family, cid = item.split(":")
        row = next(
            r
            for r in map(json.loads, (out / "audit" / family / "rows.jsonl").open())
            if r["clip_id"] == cid
        )
        tmp = Path(tempfile.mkdtemp(prefix="zoom-"))
        man = f"{family}_{cid}/manifest.json"
        with tarfile.open(row["src_tar"], "r|") as t:
            for m in t:
                if m.name in (row["src_member"], man):
                    fh = t.extractfile(m)
                    dest = tmp / ("v.mp4" if m.name == row["src_member"] else "manifest.json")
                    dest.write_bytes(fh.read() if fh else b"")
        n = int(row["frames"])
        idx = sorted({round(i * (n - 1) / (n_frames - 1)) for i in range(n_frames)})
        expr = "+".join(f"eq(n\\,{i})" for i in idx)
        subprocess.run(
            [FFMPEG, "-v", "error", "-i", str(tmp / "v.mp4"), "-vf", f"select={expr}",
             "-vsync", "0", str(tmp / "f%03d.png")],
            check=True, timeout=300,
        )  # fmt: skip
        cols = 4
        rows_n = (len(idx) + cols - 1) // cols
        img = Image.new("RGB", (cols * size, 40 + rows_n * (size + 16)), (250, 250, 248))
        d = ImageDraw.Draw(img)
        d.text((4, 2), f"{family} {cid} {row['run']} {row['shard']} n={n}", fill=(0, 0, 0),
               font=_font(True, 13))  # fmt: skip
        d.text((4, 20), row["prompt"][:230], fill=(40, 40, 40), font=_font(False, 10))
        for j, fi in enumerate(idx):
            f = Image.open(tmp / f"f{j + 1:03d}.png").convert("RGB").resize((size, size))
            x, y = (j % cols) * size, 40 + (j // cols) * (size + 16)
            img.paste(f, (x, y + 14))
            d.text((x + 4, y), f"frame {fi}", fill=(30, 30, 90), font=_font(True, 11))
        img.save(zdir / f"{family}_{cid}.jpg", quality=90)
        if (tmp / "manifest.json").exists():
            shutil.copy(tmp / "manifest.json", zdir / f"{family}_{cid}.manifest.json")
        shutil.rmtree(tmp, ignore_errors=True)
        log("ZOOM", family, cid)


def all_families() -> list[str]:
    """Every family planned in either plan."""
    fams = set()
    for plan in sorted(set(sel.PLAN_OF_RUN.values())):
        fams |= {sel.shard_family(s) for s in plan_stems(plan)}
    return sorted(fams)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--families", default="all")
    ap.add_argument("--survey-only", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--zoom", default="", help="F:clip_id,... closer look at shipped clips")
    ap.add_argument("--zoom-frames", type=int, default=8)
    ap.add_argument("--zoom-size", type=int, default=320)
    a = ap.parse_args()
    if a.zoom:
        zoom(a.zoom, a.out, a.zoom_frames, a.zoom_size)
        return
    fams = all_families() if a.families == "all" else a.families.split(",")
    here = Path(__file__).resolve().parent
    code = {n: file_sha256(here / n) for n in ("release_audit.py", "release_select.py")}
    log("families", len(fams), "workers", a.workers, "code", code)
    with ProcessPoolExecutor(a.workers) as ex:
        reports = list(ex.map(audit_family, fams, [a.out] * len(fams), [a.survey_only] * len(fams)))
    try:
        diff = bundle_diff(reports, a.out)
    except Exception as e:  # noqa: BLE001 - evidence only, never blocks the audit
        diff = [{"error": repr(e)}]
    summary = {
        "time": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "code": code,
        "survey_only": a.survey_only,
        "families": {r["family"]: _brief(r) for r in reports},
        "bundle_diff": diff,
    }
    name = "summary-survey.json" if a.survey_only else "summary.json"
    write_atomic(a.out / "audit" / name, json.dumps(summary, indent=1, sort_keys=True))
    log("DONE", Counter(r.get("status") for r in reports))


def _brief(r: dict[str, Any]) -> dict[str, Any]:
    keys = (
        "status", "shipped", "excluded", "not_rendered", "missing_shards", "burned_shards",
        "final_design", "shipped_by_run", "by_run", "problems", "rows_sha256", "held",
        "known_shortfall", "in_progress_shards", "inconsistent_shards", "row_count_mismatch",
        "error", "video", "ffprobe", "flags", "plan", "mapping", "bundle_of_run",
        "would_ship_if_released", "not_rendered", "failure_reasons",
    )  # fmt: skip
    return {k: r.get(k) for k in keys if k in r}


if __name__ == "__main__":
    main()
