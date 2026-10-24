#!/usr/bin/env python3
"""Smoke an unpacked evaluator with real references and deliberate submission failures.

This creates evaluator fixtures only. It never calls a generation model or edits a release.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from collections import Counter
from pathlib import Path

PILOT_FAMILIES = ("G-131", "O-39", "O-15", "O-58", "O-31")


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--python", type=Path, required=True)
    parser.add_argument("--manifests", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out = args.out.resolve()
    args.out.mkdir(parents=True, exist_ok=False)
    receipts = {}
    for domain, revision in (("blender", "r1"), ("photoreal", "r15")):
        manifest_path = (args.manifests / f"{domain}-{revision}/manifest.json").resolve()
        manifest = read(manifest_path)
        root = Path(manifest["source"]["root"])
        rows = manifest["records"]
        selected = [
            next(r for r in rows if r["family"] == family and r["sample"] == "00000")
            for family in PILOT_FAMILIES
        ]
        corrupt_record, failure_record = [
            next(r for r in rows if r["family"] == "O-31" and r["sample"] == sample)
            for sample in ("00001", "00002")
        ]
        directory = args.out / domain
        directory.mkdir()
        corrupt = directory / "intentionally-corrupt-control.mp4"
        corrupt.write_bytes(b"Intentionally invalid evaluator smoke fixture; not a model output.\n")
        predictions = []
        for record in [*selected, corrupt_record, failure_record]:
            row = {
                "record_id": record["record_id"],
                "prompt_sha256": record["prompt_sha256"],
                "first_frame_sha256": record["first_frame"]["sha256"],
                "status": "ready",
                "control": "packaged_evaluator_smoke_no_model_generation",
            }
            if record is failure_record:
                row.update(
                    status="generation_failed",
                    error="Synthetic status-accounting failure; no generation attempted",
                )
            else:
                path = corrupt if record is corrupt_record else root / record["video"]["path"]
                row.update(video_path=str(path), video_sha256=sha(path))
            predictions.append(row)
        prediction_path = directory / "predictions.jsonl"
        prediction_path.write_text("".join(json.dumps(r) + "\n" for r in predictions))
        command = [
            # Preserve the virtualenv entry point instead of dereferencing its symlink.
            str(args.python.absolute()),
            "run_domain_evaluation.py",
            "--manifest",
            str(manifest_path),
            "--predictions",
            str(prediction_path),
            "--output",
            str(directory / "run"),
            "--backend",
            "natural",
            "--workers",
            "2",
        ]
        with (directory / "command.log").open("w") as log:
            subprocess.run(
                command, cwd=args.checkout, stdout=log, stderr=subprocess.STDOUT, check=True
            )
        result_path = directory / "run/results.json"
        result = read(result_path)
        samples = {r["record_id"]: r for r in result["samples"]}
        baseline_path = args.baseline / f"{domain}-self/results.json"
        baseline = {r["record_id"]: r for r in read(baseline_path)["samples"]}
        assert len(samples) == len(rows) == 500
        statuses = Counter(r["status"] for r in samples.values())
        assert statuses == {
            "scored": 5,
            "invalid_video": 1,
            "generation_failed": 1,
            "missing_prediction": 493,
        }, statuses
        for record in selected:
            key = record["record_id"]
            assert samples[key]["raw_result"] == baseline[key]["raw_result"], key
        assert all(r["score"] == 0 for r in samples.values() if r["status"] != "scored")
        assert result["summary"]["overall"]["mean_score"] is None
        receipts[domain] = {
            "status": "passed",
            "command": command,
            "manifest_sha256": sha(manifest_path),
            "predictions_sha256": sha(prediction_path),
            "result_sha256": sha(result_path),
            "baseline_sha256": sha(baseline_path),
            "inventory": 500,
            "status_counts": dict(statuses),
            "exact_self_matches": 5,
            "families": list(PILOT_FAMILIES),
            "model_generation_attempted": False,
        }
        print(json.dumps({"domain": domain, "status": "passed", "counts": dict(statuses)}))
    (args.out / "summary.json").write_text(json.dumps(receipts, indent=2) + "\n")


if __name__ == "__main__":
    main()
