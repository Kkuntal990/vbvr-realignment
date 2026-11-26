"""Build task records for whole families, shard them and stage a bulk run.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/plan_bulk.py --run bulk1 \
        --families O-53,G-15 [--shards 0-1] [--per-shard 100] [--limit N] [--stage]

Shards are named ``<rank>_<family>_<index>`` with ``rank = index * 100 + slot`` (``slot`` =
the family's position in the sorted 100-family list), so lanes, which take shards in name
order, render every family's shard 0 before any family's shard 1: the first two shards of
each family are its 200-clip pilot. ``--shards a-b`` stages only that index range (stage
the pilot first, the rest once the family passes gate G4).

Per family it writes ``outputs/blender-train-1m/bulk/<run>/plan/<family>.json``: clip
counts, adapter refusals (exclusions, with reasons) and flag counts.
"""

from __future__ import annotations

import argparse
import gzip
import io
import json
import logging
import re
import shutil
import subprocess
import tarfile
import time
from collections import Counter
from pathlib import Path

from think_gen.blender_train import adapters, cluster
from think_gen.blender_train.params import iter_family

logger = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[2]
LOCAL = ROOT / "outputs" / "blender-train-1m" / "bulk"


FAMILIES = (
    "G-1",
    "G-11",
    "G-12",
    "G-13",
    "G-131",
    "G-132",
    "G-133",
    "G-134",
    "G-137",
    "G-138",
    "G-14",
    "G-141",
    "G-143",
    "G-146",
    "G-15",
    "G-158",
    "G-16",
    "G-162",
    "G-163",
    "G-165",
    "G-166",
    "G-17",
    "G-18",
    "G-19",
    "G-194",
    "G-195",
    "G-198",
    "G-199",
    "G-2",
    "G-200",
    "G-21",
    "G-22",
    "G-25",
    "G-26",
    "G-27",
    "G-29",
    "G-3",
    "G-30",
    "G-31",
    "G-32",
    "G-33",
    "G-34",
    "G-35",
    "G-36",
    "G-37",
    "G-38",
    "G-39",
    "G-4",
    "G-40",
    "G-41",
    "G-43",
    "G-44",
    "G-45",
    "G-46",
    "G-48",
    "G-49",
    "G-5",
    "G-50",
    "G-51",
    "G-6",
    "G-7",
    "G-8",
    "G-9",
    "O-1",
    "O-10",
    "O-12",
    "O-13",
    "O-14",
    "O-15",
    "O-16",
    "O-17",
    "O-18",
    "O-19",
    "O-21",
    "O-23",
    "O-24",
    "O-25",
    "O-29",
    "O-3",
    "O-30",
    "O-31",
    "O-32",
    "O-33",
    "O-34",
    "O-36",
    "O-37",
    "O-38",
    "O-4",
    "O-44",
    "O-45",
    "O-47",
    "O-52",
    "O-53",
    "O-55",
    "O-66",
    "O-7",
    "O-75",
    "O-8",
    "O-83",
    "O-87",
)


def all_families() -> list[str]:
    """The 100 VBVR training families, sorted (fixes each family's slot)."""
    return list(FAMILIES)


def plan_family(fam: str, run: str, per_shard: int, limit: int | None) -> dict:
    """Build every record of ``fam`` and write its shard files as they fill."""
    t0 = time.time()
    slot = all_families().index(fam)
    out = LOCAL / run / "jobs"
    out.mkdir(parents=True, exist_ok=True)
    refused, flags, stems = {}, Counter(), []
    buf: list[dict] = []
    n = 0

    def flush() -> None:
        i = len(stems)
        stem = f"{i * 100 + slot:05d}_{fam}_{i:03d}"
        body = "".join(json.dumps(j, separators=(",", ":")) + "\n" for j in buf)
        tmp = out / f"{stem}.jsonl.gz.tmp"
        tmp.write_bytes(gzip.compress(body.encode(), mtime=0))
        tmp.replace(out / f"{stem}.jsonl.gz")
        stems.append(stem)
        buf.clear()

    for clip in iter_family(fam):
        if limit is not None and n >= limit:
            break
        try:
            rec = adapters.build(clip)
        except Exception as e:  # noqa: BLE001 - an adapter refusal is an exclusion (D6)
            refused[clip.clip_id] = repr(e)[:300]
            continue
        flags.update(rec.flags)
        seed = int(clip.clip_id) * 7919 + sum(map(ord, fam))
        buf.append({"design": fam, "record": rec.to_dict(), "seed": seed})
        n += 1
        if len(buf) == per_shard:
            flush()
    if buf:
        flush()
    plan = {
        "family": fam,
        "clips": n,
        "refused": len(refused),
        "refused_clips": refused,
        "flags": dict(flags),
        "shards": stems,
        "seconds": round(time.time() - t0, 1),
    }
    pd = LOCAL / run / "plan"
    pd.mkdir(parents=True, exist_ok=True)
    (pd / f"{fam}.json").write_text(json.dumps(plan, indent=1) + "\n")
    logger.info("%s: %d clips, %d refused, %d shards (%.0f s)", fam, n, len(refused),
                len(stems), plan["seconds"])  # fmt: skip
    return plan


def _block(fam: str, run: str, i: int, per_shard: int) -> tuple[str, dict, dict]:
    """Shard ``i`` of ``fam`` built from input clips ``[i * per_shard, (i + 1) * per_shard)``."""
    slot = all_families().index(fam)
    clips = list(iter_family(fam))[i * per_shard : (i + 1) * per_shard]
    jobs, refused, flags = [], {}, Counter()
    for clip in clips:
        try:
            rec = adapters.build(clip)
        except Exception as e:  # noqa: BLE001
            refused[clip.clip_id] = repr(e)[:300]
            continue
        flags.update(rec.flags)
        seed = int(clip.clip_id) * 7919 + sum(map(ord, fam))
        jobs.append({"design": fam, "record": rec.to_dict(), "seed": seed})
    stem = f"{i * 100 + slot:05d}_{fam}_{i:03d}"
    out = LOCAL / run / "jobs"
    out.mkdir(parents=True, exist_ok=True)
    body = "".join(json.dumps(j, separators=(",", ":")) + "\n" for j in jobs)
    tmp = out / f"{stem}.jsonl.gz.tmp"
    tmp.write_bytes(gzip.compress(body.encode(), mtime=0))
    tmp.replace(out / f"{stem}.jsonl.gz")
    return stem, refused, dict(flags)


def plan_family_blocks(fam: str, run: str, per_shard: int, workers: int) -> dict:
    """Plan a slow family shard-parallel: shard i holds the family's input clips
    ``[i * per_shard, (i + 1) * per_shard)`` minus refusals (so a shard may hold fewer than
    ``per_shard`` clips), which makes every shard independent of the others."""
    from concurrent.futures import ProcessPoolExecutor

    t0 = time.time()
    n_in = sum(1 for _ in iter_family(fam))
    idx = list(range((n_in + per_shard - 1) // per_shard))
    refused: dict = {}
    flags: Counter = Counter()
    stems = []
    with ProcessPoolExecutor(workers) as ex:
        for stem, r, f in ex.map(_block, [fam] * len(idx), [run] * len(idx), idx,
                                 [per_shard] * len(idx)):  # fmt: skip
            stems.append(stem)
            refused.update(r)
            flags.update(f)
    plan = {
        "family": fam,
        "clips": n_in - len(refused),
        "refused": len(refused),
        "refused_clips": refused,
        "flags": dict(flags),
        "shards": stems,
        "blocks": True,
        "seconds": round(time.time() - t0, 1),
    }
    pd = LOCAL / run / "plan"
    pd.mkdir(parents=True, exist_ok=True)
    (pd / f"{fam}.json").write_text(json.dumps(plan, indent=1) + "\n")
    logger.info("%s: %d clips, %d refused, %d shards (%.0f s, shard-parallel)", fam,
                plan["clips"], len(refused), len(stems), plan["seconds"])  # fmt: skip
    return plan


def stage(run: str, stems: list[str]) -> None:
    """Upload shard files to ``runs/<run>/jobs/`` (a plain copy when run in the cluster,
    where the PVC is mounted; otherwise one tar stream per 200 shards)."""
    src = LOCAL / run / "jobs"
    if Path(cluster.REMOTE).is_dir():
        dest = Path(cluster.REMOTE) / "runs" / run / "jobs"
        dest.mkdir(parents=True, exist_ok=True)
        for s in stems:
            shutil.copy2(src / f"{s}.jsonl.gz", dest / f"{s}.jsonl.gz.tmp")
            (dest / f"{s}.jsonl.gz.tmp").replace(dest / f"{s}.jsonl.gz")
        logger.info("staged %d shards to %s", len(stems), dest)
        return
    for i in range(0, len(stems), 200):
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w") as t:
            for s in stems[i : i + 200]:
                t.add(src / f"{s}.jsonl.gz", arcname=f"{s}.jsonl.gz")
        dest = f"{cluster.REMOTE}/runs/{run}/jobs"
        cmd = ["kubectl", "-n", cluster.NS, "exec", "-i", cluster.POD, "--", "sh", "-c",
               f"mkdir -p {dest} && tar -xf - -C {dest}"]  # fmt: skip
        subprocess.run(cmd, input=buf.getvalue(), check=True)
    logger.info("staged %d shards to runs/%s/jobs", len(stems), run)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--families", required=True)
    ap.add_argument("--per-shard", type=int, default=100)
    ap.add_argument("--limit", type=int, default=None, help="clips per family (smoke tests)")
    ap.add_argument("--shards", default="", help="index range to stage, e.g. 0-1")
    ap.add_argument("--stage", action="store_true")
    ap.add_argument("--reuse", action="store_true", help="reuse an existing local plan")
    ap.add_argument("--workers", type=int, default=1, help="families planned in parallel")
    ap.add_argument("--blocks", default="", help="families to plan shard-parallel (slow adapters)")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    fams = a.families.split(",")
    plans: dict[str, dict] = {}
    todo = []
    for fam in fams:
        pf = LOCAL / a.run / "plan" / f"{fam}.json"
        if a.reuse and pf.exists():
            plans[fam] = json.loads(pf.read_text())
        else:
            todo.append(fam)
    for fam in [f for f in a.blocks.split(",") if f and f in todo]:
        todo.remove(fam)
        plans[fam] = plan_family_blocks(fam, a.run, a.per_shard, max(a.workers, 2))
    if a.workers > 1 and len(todo) > 1:
        from concurrent.futures import ProcessPoolExecutor

        with ProcessPoolExecutor(a.workers) as ex:
            futs = {f: ex.submit(plan_family, f, a.run, a.per_shard, a.limit) for f in todo}
            plans.update({f: fu.result() for f, fu in futs.items()})
    else:
        plans.update({f: plan_family(f, a.run, a.per_shard, a.limit) for f in todo})
    stems = []
    for fam in fams:
        plan = plans[fam]
        sel = plan["shards"]
        if a.shards:
            lo, hi = (int(x) for x in a.shards.split("-"))
            sel = [s for s in sel if lo <= int(s.rsplit("_", 1)[1]) <= hi]
        stems += sel
    if a.stage:
        stage(a.run, stems)


if __name__ == "__main__":
    main()
