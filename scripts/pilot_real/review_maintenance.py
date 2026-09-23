"""Archive and remove completed review jobs; fetch finished review output trees."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
K = ["kubectl", "--context", "nautilus", "-n", "svcl-self-improve"]
RUN = ROOT / "outputs/owner-review-20260922"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", nargs="*", default=[], help="batch/mode pairs to fetch")
    parser.add_argument(
        "--include-failed",
        action="store_true",
        help="Archive terminal failed pilot-render jobs too",
    )
    args = parser.parse_args()
    logs = RUN / "job-logs"
    logs.mkdir(parents=True, exist_ok=True)
    jobs = json.loads(
        subprocess.check_output(K + ["get", "jobs", "-l", "app=pilot-real", "-o", "json"])
    )
    for job in jobs["items"]:
        name = job["metadata"]["name"]
        if not name.startswith("review-") and not (
            args.include_failed and name.startswith("pilot-real-")
        ):
            continue
        if not any(
            c["type"] in (("Complete", "Failed") if args.include_failed else ("Complete",))
            and c["status"] == "True"
            for c in job.get("status", {}).get("conditions", [])
        ):
            continue
        (logs / (name + ".json")).write_text(json.dumps(job, indent=2))
        pods = json.loads(
            subprocess.check_output(K + ["get", "pods", "-l", "job-name=" + name, "-o", "json"])
        )
        for pod in pods["items"]:
            n = pod["metadata"]["name"]
            result = subprocess.run(K + ["logs", n], text=True, capture_output=True, check=False)
            (logs / (n + ".log")).write_text(result.stdout + result.stderr)
        subprocess.run(K + ["delete", "job", name], check=True)
    for pair in args.fetch:
        batch, mode = pair.split("/")
        assert mode in ("probe", "videos") and batch.replace("-", "").isalnum()
        local = RUN / batch / mode
        local.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            K + ["cp", f"pilot-real-stage:/outputs/owner-review-20260922/{pair}", str(local)],
            check=True,
        )
        print("Fetched", pair, flush=True)


if __name__ == "__main__":
    main()
