"""Score downloaded 5B smoke artifacts with the existing isolated domain workers."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from omni_evalkit_wan_smoke import atomic_json, atomic_text, sha256
from wan_domain_smoke import PROFILES, prediction


def score(generation: Path, manifests: Path, evaluator: Path, out: Path) -> None:
    """Verify receipts, relocate submitted videos and retain full domain inventories."""
    plan = json.loads((generation / "generation_plan.json").read_text())
    report = [
        "# Wan2.2 TI2V 5B three domain smoke",
        "",
        "Base-model engineering test at 384×384, 24 FPS, seed 1 and 50 diffusion steps. "
        "Photoreal views remove only the recorded padding. Scores are diagnostic; "
        "five selected items do not establish benchmark performance.",
        "",
        "| Item | Generation | Evaluation | Diagnostic score | Seconds | Peak GPU GiB |",
        "|---|---|---|---|---:|---:|",
    ]
    summaries = {}
    for domain, revision in PROFILES.items():
        rows, receipts = [], {}
        selected = [item for item in plan["items"] if item["domain"] == domain]
        for item in selected:
            receipt = json.loads((generation / "records" / f"{item['key']}.json").read_text())
            if receipt["fingerprint"] != plan["fingerprint"]:
                raise ValueError("Receipt belongs to another generation plan")
            if receipt["status"] == "ready":
                for directory, field in (("raw", "raw"), ("views", "view")):
                    video = generation / directory / f"{item['key']}.mp4"
                    if sha256(video) != receipt[field]["video_sha256"]:
                        raise ValueError(f"Downloaded video hash mismatch: {video}")
            rows.append(prediction(item, receipt, generation))
            receipts[item["record_id"]] = receipt
        directory = out / domain
        predictions = directory / "predictions.jsonl"
        atomic_text(predictions, "".join(json.dumps(row) + "\n" for row in rows))
        manifest = (manifests / f"{domain}-{revision}" / "manifest.json").resolve()
        if sha256(manifest) != plan["sources"][domain]["manifest_sha256"]:
            raise ValueError("Scoring manifest differs from generation source")
        python = evaluator / (".venv-legacy" if domain == "abstract" else ".venv-natural")
        command = [
            str(python / "bin/python"),
            str(evaluator / "run_domain_evaluation.py"),
            "--manifest",
            str(manifest),
            "--predictions",
            str(predictions.resolve()),
            "--output",
            str((directory / "results").resolve()),
            "--backend",
            "v1" if domain == "abstract" else "natural",
            "--workers",
            "1",
            "--timeout",
            "300",
        ]
        atomic_json(directory / "command.json", command)
        with (directory / "run.log").open("w") as log:
            subprocess.run(command, cwd=evaluator, stdout=log, stderr=subprocess.STDOUT, check=True)
        result = json.loads((directory / "results/results.json").read_text())
        if len(result["samples"]) != 500:
            raise ValueError("Scorer lost expected domain inventory")
        by_id = {sample["record_id"]: sample for sample in result["samples"]}
        for item in selected:
            sample = by_id[item["record_id"]]
            receipt = receipts[item["record_id"]]
            report.append(
                f"| {item['key']} | {receipt['status']} | {sample['status']} | "
                f"{sample.get('score')} | {receipt.get('seconds', 0):.1f} | "
                f"{receipt.get('peak_allocated_bytes', 0) / 2**30:.2f} |"
            )
        summaries[domain] = result["summary"]
        print(
            json.dumps(
                {
                    "domain": domain,
                    "inventory": len(by_id),
                    "selected_statuses": [by_id[i["record_id"]]["status"] for i in selected],
                }
            ),
            flush=True,
        )
    atomic_json(out / "summary.json", summaries)
    atomic_text(out / "report.md", "\n".join(report) + "\n")


def main() -> None:
    """Run CPU scoring against the installed sibling evaluator environments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generation", type=Path, required=True)
    parser.add_argument("--manifests", type=Path, required=True)
    parser.add_argument("--evaluator", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    score(
        args.generation.resolve(),
        args.manifests.resolve(),
        args.evaluator.resolve(),
        args.out.resolve(),
    )


if __name__ == "__main__":
    main()
