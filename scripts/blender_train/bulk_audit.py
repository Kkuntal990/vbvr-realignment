"""Review sheet of a bulk run's audit clips for one family (gate G4 by-eye check).

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/bulk_audit.py --run bulk1 \
        --family G-15 [--shards 0-1]

Pulls the audit clips (key frames + manifest) of the chosen shards from the shard tars,
plus each clip's abstract source video from ``/outputs/vbvr``, and writes
``outputs/blender-train-1m/bulk/<run>/audit/<family>/sheet.jpg`` (source above render).
"""

from __future__ import annotations

import argparse
import io
import json
import subprocess
import tarfile
from pathlib import Path

from think_gen.blender_train import cluster

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    """CLI entry point."""
    import sys

    sys.path.insert(0, str(ROOT / "scripts" / "blender_train"))
    from fetch_verify import sheet  # noqa: PLC0415

    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--family", required=True)
    ap.add_argument("--shards", default="0-1")
    a = ap.parse_args()
    lo, hi = (int(x) for x in a.shards.split("-"))
    rd = f"{cluster.REMOTE}/runs/{a.run}/out/{a.family}"
    # In the pod: for each chosen shard tar, extract audit clips (those with frames/) and
    # the sidecar; add the matching source videos; stream everything back as one tar.
    sh = f"""T=$(mktemp -d); cd {rd}
for t in *.tar; do i=${{t%.tar}}; i=${{i##*_}}; i=$(echo $i | sed 's/^0*//'); i=${{i:-0}}
  [ $i -ge {lo} ] && [ $i -le {hi} ] || continue
  tar -tf $t | grep '/frames/' | cut -d/ -f1 | sort -u > $T/.cliplist
  [ -s $T/.cliplist ] && tar -xf $t -C $T $(sed 's|$|/frames|' $T/.cliplist) $(sed 's|$|/manifest.json|' $T/.cliplist)
  cp ${{t%.tar}}.jsonl $T/
done
g=$(ls -d /outputs/vbvr/{a.family}_* | head -1); k=$(ls $g | head -1)
for c in $(ls $T | grep '^{a.family}_'); do id=${{c##*_}}
  s=$(ls -d $g/$k/*_$id 2>/dev/null | head -1)
  [ -n "$s" ] && mkdir -p $T/src/{a.family}/$id && cp $s/ground_truth.mp4 $T/src/{a.family}/$id/
done
tar -C $T -cf - .; rm -rf $T"""
    data = subprocess.run(
        ["kubectl", "-n", cluster.NS, "exec", cluster.POD, "--", "sh", "-c", sh],
        capture_output=True, check=True,
    ).stdout  # fmt: skip
    out = ROOT / "outputs/blender-train-1m/bulk" / a.run / "audit" / a.family
    (out / "clips").mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        for m in t.getmembers():
            name = m.name.lstrip("./")
            if not name or name == ".cliplist":
                continue
            if name.startswith(f"{a.family}_"):
                m.name = f"clips/{name}"
            t.extract(m, out, filter="data")
    rows = {}
    for side in out.glob("*.jsonl"):
        for line in side.read_text().splitlines():
            r = json.loads(line)
            rows[r["clip"]] = r
    results = [
        {"clip": c.name, "passed": rows.get(c.name, {}).get("passed", False),
         "reasons": rows.get(c.name, {}).get("reasons", [])}
        for c in sorted((out / "clips").iterdir())
    ]  # fmt: skip
    sheet(out, results, out / "src")
    print(out / "sheet.jpg", len(results), "audit clips")


if __name__ == "__main__":
    main()
