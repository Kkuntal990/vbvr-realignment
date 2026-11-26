"""Fetch completed v2 previews or clips from the isolated namespace run."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("--probes", action="store_true")
    ap.add_argument("--pod", default="design-v2-stage-20260917")
    args = ap.parse_args()
    remote = "/outputs/design-previews-v2-20260917"
    sub = "probes-cluster" if args.probes else "videos"
    cmd = ["kubectl", "-n", "svcl-self-improve", "exec", args.pod, "--"]
    query = (
        "from pathlib import Path; import json,sys; "
        "print(json.dumps([p.parent.name for p in Path(sys.argv[1]).glob('*/complete.json')]))"
    )
    result = subprocess.run(
        cmd + ["python", "-c", query, f"{remote}/{sub}"], check=True, capture_output=True, text=True
    )
    ids = [
        name
        for name in json.loads(result.stdout)
        if re.fullmatch(r"[DCPR][1-4]", name)
        and not (args.root / sub / name / "complete.json").exists()
    ]
    # Small per-clip transfers are less vulnerable to cluster API stream timeouts.
    for design in ids:
        dest = args.root / sub / design
        dest.parent.mkdir(parents=True, exist_ok=True)
        # A failed stream must not leave a completion marker in the final folder.
        with tempfile.TemporaryDirectory(prefix="v2-transfer-", dir=args.root) as tmp:
            staging = Path(tmp) / design
            staging.mkdir()
            proc = subprocess.Popen(
                cmd + ["tar", "-C", f"{remote}/{sub}/{design}", "-cf", "-", "."],
                stdout=subprocess.PIPE,
            )
            try:
                subprocess.run(
                    ["tar", "-C", str(staging), "-xf", "-"], stdin=proc.stdout, check=True
                )
            finally:
                proc.stdout.close()
            if proc.wait() != 0:
                raise RuntimeError(f"Transfer failed: {design}")
            if dest.exists():
                shutil.rmtree(dest)  # Only an incomplete prior transfer can reach here.
            staging.rename(dest)
        print(f"COPIED {design}", flush=True)
    print(
        json.dumps(
            {
                "copied": ids,
                "complete": sorted(
                    p.parent.name for p in (args.root / sub).glob("*/complete.json")
                ),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
