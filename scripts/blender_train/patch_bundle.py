"""Make a worker-patched copy of a staged source bundle (designs byte-identical by construction).

A bulk run is tied to one bundle so every clip of a family comes from the same design code.
When only the pod-side worker changes (``bulk_worker.py``: scheduling, timeouts, utilisation
governor), the run can keep its designs: this fetches the run's bundle from the PVC, replaces
only the named members with the local files, and stages the result with a ``lineage.json``
naming its base. ``bulk_submit.py --bundle <patched>`` accepts it for a run whose recorded
bundle is that base; rows record the base as ``bundle`` and the patch as ``worker_bundle``.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/patch_bundle.py --base <sha> \
        [--member src/think_gen/blender_train/bulk_worker.py ...]
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import logging
import subprocess
import tarfile
from pathlib import Path

from think_gen.blender_train import cluster

logger = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[2]
# Members a worker patch may replace: pod-side orchestration only, never designs or checks.
PATCHABLE = {"src/think_gen/blender_train/bulk_worker.py"}


def fetch(path: str) -> bytes:
    """Read a PVC file through the monitor pod (binary-safe)."""
    r = subprocess.run(
        ["kubectl", "-n", cluster.NS, "exec", cluster.POD, "--", "cat", path],
        capture_output=True,
        check=True,
    )
    return r.stdout


def patch(base: bytes, members: dict[str, bytes]) -> bytes:
    """Rewrite ``base`` (a :func:`cluster.source_bundle` tar.gz) with ``members`` replaced."""
    src = tarfile.open(fileobj=io.BytesIO(base), mode="r:gz")
    names = set(src.getnames())
    missing = set(members) - names
    if missing:
        raise SystemExit(f"not in the base bundle (a patch never adds files): {sorted(missing)}")
    buf = io.BytesIO()
    with (
        gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz,
        tarfile.open(fileobj=gz, mode="w") as t,
    ):
        for info in src.getmembers():
            data = members.get(info.name)
            if data is None:
                t.addfile(info, src.extractfile(info) if info.isfile() else None)
                continue
            info.size = len(data)
            t.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--member", action="append", default=[])
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    members = a.member or sorted(PATCHABLE)
    bad = set(members) - PATCHABLE
    if bad:
        raise SystemExit(f"only pod-side worker files may be patched, not {sorted(bad)}")
    base = fetch(f"{cluster.REMOTE}/bundle/{a.base}/src.tar.gz")
    if hashlib.sha256(base).hexdigest() != a.base:
        raise SystemExit(f"bundle {a.base} on the PVC does not match its sha")
    new = patch(base, {m: (ROOT / m).read_bytes() for m in members})
    sha = hashlib.sha256(new).hexdigest()
    cluster.pvc_write(f"{cluster.REMOTE}/bundle/{sha}/src.tar.gz", new)
    lineage = {
        "base": a.base,
        "replaced": {m: hashlib.sha256((ROOT / m).read_bytes()).hexdigest() for m in members},
    }
    cluster.pvc_write(
        f"{cluster.REMOTE}/bundle/{sha}/lineage.json", (json.dumps(lineage) + "\n").encode()
    )
    logger.info("patched bundle %s (base %s, %s)", sha, a.base, ", ".join(members))
    print(sha)


if __name__ == "__main__":
    main()
