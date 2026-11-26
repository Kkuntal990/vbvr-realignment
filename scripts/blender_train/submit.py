"""Build task records, stage them with the source bundle, and submit a render Job.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/submit.py --run o53-probe1 \
        --family O-53 --ids 00000097,00000125 --per-shard 4 --parallel 2 [--probe] [--dry]

``--ids`` defaults to the first ``--n`` locally staged source clips of the family, so
probe renders can be compared with their abstract sources.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

from think_gen.blender_train import adapters, cluster
from think_gen.blender_train.params import iter_family

logger = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--family", action="append", required=True)
    ap.add_argument("--ids", default="")
    ap.add_argument("--n", type=int, default=8)
    ap.add_argument("--source", type=Path, default=Path("outputs/omni-train/train-r1/source"))
    ap.add_argument("--per-shard", type=int, default=8)
    ap.add_argument("--parallel", type=int, default=1)
    ap.add_argument("--size", type=int, default=512)
    ap.add_argument("--spp", type=int, default=32)
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--cpu", default="2")
    ap.add_argument(
        "--memory", default="4Gi"
    )  # probes use 1.5-3 GiB; Nautilus throttles idle requests
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    jobs = []
    for fam in a.family:
        if a.ids:
            ids = set(a.ids.split(","))
        else:
            ids = set(sorted(p.name for p in (a.source / fam).iterdir())[: a.n])
        for clip in iter_family(fam, ids=ids):
            rec = adapters.build(clip)
            seed = int(clip.clip_id) * 7919 + sum(map(ord, fam))
            jobs.append({"design": fam, "record": rec.to_dict(), "seed": seed})
    shards = [jobs[i : i + a.per_shard] for i in range(0, len(jobs), a.per_shard)]
    logger.info("%d clips in %d shards", len(jobs), len(shards))
    sha = cluster.source_bundle(ROOT)[1]
    manifest = cluster.job_manifest(
        a.run, sha, a.parallel, len(shards), a.size, a.spp, a.probe, a.cpu, a.memory
    )
    out = ROOT / "k8s" / "blender-train" / f"{a.run}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, indent=1) + "\n")
    if a.dry:
        logger.info("dry run: wrote %s, nothing staged", out)
        return
    staged = cluster.stage_bundle(ROOT)
    assert staged == sha
    cluster.stage_jobs(a.run, shards)
    cluster.kubectl("apply", "-f", str(out))
    logger.info("submitted %s (bundle %s)", manifest["metadata"]["name"], sha)


if __name__ == "__main__":
    main()
