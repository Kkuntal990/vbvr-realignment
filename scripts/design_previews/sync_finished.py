"""Copy only completed cluster clips, preserving accepted local renders."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--remote", default="/outputs/design-previews-20260916")
    parser.add_argument("--pod", default="think-gen-mon")
    args = parser.parse_args()
    kubectl = ["kubectl", "-n", "svcl-self-improve", "exec", args.pod, "--"]
    code = (
        "from pathlib import Path; import json,sys; "
        "print(json.dumps([p.parent.name for p in "
        "(Path(sys.argv[1])/'videos').glob('*/complete.json')]))"
    )
    result = subprocess.run(
        kubectl + ["python", "-c", code, args.remote], check=True, capture_output=True, text=True
    )
    ids = [
        name
        for name in json.loads(result.stdout)
        if re.fullmatch(r"[AB](?:[1-9]|10)", name)
        and not (args.root / "videos" / name / "complete.json").exists()
    ]
    if ids:
        proc = subprocess.Popen(
            kubectl + ["tar", "-C", args.remote, "-cf", "-", *[f"videos/{name}" for name in ids]],
            stdout=subprocess.PIPE,
        )
        try:
            subprocess.run(["tar", "-C", str(args.root), "-xf", "-"], stdin=proc.stdout, check=True)
        finally:
            proc.stdout.close()
        if proc.wait() != 0:
            raise RuntimeError("Remote archive transfer failed")
    print(
        json.dumps(
            {
                "copied": ids,
                "local_complete": sorted(
                    p.parent.name for p in (args.root / "videos").glob("*/complete.json")
                ),
            }
        )
    )


if __name__ == "__main__":
    main()
