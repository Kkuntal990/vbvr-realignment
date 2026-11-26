"""Stage the source bundle and submit (or resize) a bulk render Job.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/bulk_submit.py --run bulk1 \
        --pods 8 [--lanes 5] [--max-lanes 8] [--cpu 8] [--memory 12Gi] [--bundle <sha>] [--dry]

Shards must already be staged (``plan_bulk.py --stage``). A run keeps one bundle: pass
``--bundle`` to resubmit with the run's recorded bundle; without it the current tree is
bundled and recorded in ``runs/<run>/bundle.txt`` on first submit. A worker patch of the
run's bundle (``patch_bundle.py``) is also accepted: it changes scheduling, never designs.

Utilisation (Nautilus: GPU > 40 %, CPU/memory > 20 % of requests): start small, read
``runs/<run>/podstats/*.json`` (``bulk_podstats.py``) for an hour, then scale ``--pods``.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

from think_gen.blender_train import cluster

logger = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[2]
WORKER = "src/think_gen/blender_train/bulk_worker.py"


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--pods", type=int, required=True)
    ap.add_argument("--lanes", type=int, default=5)
    ap.add_argument("--max-lanes", type=int, default=8)
    ap.add_argument("--bundle", default="")
    ap.add_argument("--cpu", default="8")
    ap.add_argument("--memory", default="12Gi")
    ap.add_argument(
        "--name", default="", help="Job name (default bt-<run>); one run can have several Jobs"
    )
    ap.add_argument(
        "--fill-run", default="", help="run whose shards --fill-lanes extra lanes take first"
    )
    ap.add_argument("--fill-lanes", type=int, default=1)
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    rec = f"{cluster.REMOTE}/runs/{a.run}/bundle.txt"
    have = cluster.kubectl("exec", cluster.POD, "--", "sh", "-c", f"cat {rec} 2>/dev/null || true")
    sha = a.bundle or have.strip() or cluster.source_bundle(ROOT)[1]
    # A worker patch (patch_bundle.py) renders with its base's designs: record the base.
    lin = cluster.kubectl(
        "exec", cluster.POD, "--", "sh", "-c",
        f"cat {cluster.REMOTE}/bundle/{sha}/lineage.json 2>/dev/null || true",
    )  # fmt: skip
    design = json.loads(lin)["base"] if lin.strip() else sha
    if have.strip() and have.strip() not in (sha, design):
        raise SystemExit(f"run {a.run} uses bundle {have.strip()}, not {sha} (designs {design})")
    if design != sha:
        logger.info("worker patch %s of design bundle %s", sha, design)
    # Never launch a worker without the utilisation governor (Nautilus warnings, 2026-11-24).
    gov = cluster.kubectl(
        "exec", cluster.POD, "--", "sh", "-c",
        f"tar -xzOf {cluster.REMOTE}/bundle/{sha}/src.tar.gz {WORKER} 2>/dev/null"
        " | grep -c governor_decision || true",
    )  # fmt: skip
    staged_already = bool(a.bundle or have.strip())  # a fresh tree bundle has the governor
    if not a.dry and staged_already and gov.strip() in ("", "0"):
        raise SystemExit(f"bundle {sha} has no utilisation governor; patch it (patch_bundle.py)")
    if a.fill_run:  # fill lanes render the other run's shards with THIS pod's designs
        frec = cluster.kubectl(
            "exec", cluster.POD, "--", "sh", "-c",
            f"cat {cluster.REMOTE}/runs/{a.fill_run}/bundle.txt 2>/dev/null || true",
        ).strip()  # fmt: skip
        if frec != design:
            raise SystemExit(f"fill run {a.fill_run} uses designs {frec or '?'}, not {design}")
    m = cluster.bulk_manifest(
        a.run, sha, a.pods, a.lanes, cpu=a.cpu, memory=a.memory, max_lanes=a.max_lanes,
        design_bundle=design, fill_run=a.fill_run, fill_lanes=a.fill_lanes,
    )  # fmt: skip
    if a.name:
        m["metadata"]["name"] = a.name
    out = ROOT / "k8s" / "blender-train" / f"{m['metadata']['name']}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(m, indent=1) + "\n")
    if a.dry:
        logger.info("dry run: wrote %s (bundle %s)", out, sha)
        return
    if not have.strip():
        on_pvc = cluster.kubectl(
            "exec",
            cluster.POD,
            "--",
            "sh",
            "-c",
            f"test -f {cluster.REMOTE}/bundle/{sha}/src.tar.gz && echo yes || true",
        )
        if a.bundle and on_pvc.strip() != "yes":
            raise SystemExit(f"bundle {sha} is not on the PVC")
        if not a.bundle:
            staged = cluster.stage_bundle(ROOT)
            if staged != sha:
                raise SystemExit("the tree changed while bundling (another agent edited it); retry")
        cluster.pvc_write(rec, (design + "\n").encode())  # the run's designs
    cluster.kubectl("apply", "-f", str(out))
    logger.info("submitted %s: %d pods x %d lanes, bundle %s", m["metadata"]["name"], a.pods,
                a.lanes, sha)  # fmt: skip


if __name__ == "__main__":
    main()
