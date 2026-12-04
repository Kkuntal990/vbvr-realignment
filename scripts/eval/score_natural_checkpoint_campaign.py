"""Verify generation receipts and score only the declared natural campaign scope."""

from __future__ import annotations

import argparse
import csv
import json
import math
import subprocess
from collections import Counter
from pathlib import Path

from natural_checkpoint_campaign import SETTINGS, digest, inspect_video, validate_inputs
from omni_evalkit_wan_smoke import atomic_json, sha256


def prediction(item, config, generation, payload, source_hashes):
    cid = config["configuration_id"]
    row = {
        "record_id": item["record_id"],
        "prompt_sha256": item["prompt_sha256"],
        "first_frame_sha256": item["first_frame"]["sha256"],
        "status": "missing_prediction",
    }
    path = generation / cid / "records" / f"{item['key']}.json"
    if not path.exists():
        return row
    record = json.loads(path.read_text())
    for field in ["record_id", "prompt_sha256", "first_frame_sha256"]:
        if record[field] != row[field]:
            raise ValueError(f"generation input mismatch: {cid}/{item['key']}/{field}")
    if record["configuration"] != cid or record["key"] != item["key"]:
        raise ValueError("generation output identity mismatch")
    if any(record[field] != item[field] for field in ["frames", "content_box"]):
        raise ValueError("generation geometry or duration mismatch")
    worker = json.loads((generation / "workers" / f"{record['job']}.json").read_text())
    expected = digest([payload, worker["model_identity"], source_hashes])
    if worker["source_hashes"] != source_hashes or worker["settings"] != SETTINGS:
        raise ValueError("worker code or settings mismatch")
    if worker["fingerprint"] != expected or record["fingerprint"] != expected:
        raise ValueError("generation fingerprint mismatch")
    if record["seed"] != SETTINGS["seed"]:
        raise ValueError("unexpected generation seed")
    pairs = 400 if cid.startswith("wan-") else 1152
    wanted = {a["lfs"]["sha256"] for a in config["artifacts"]}
    audits = record["adapter_audit"]
    if len(audits) != len(wanted) or {a["sha256"] for a in audits} != wanted:
        raise ValueError("adapter identity mismatch")
    if any(
        a["pairs_attached"] != pairs
        or a["all_tensor_values_verified"] is not True
        or a["merge_strength"] != 1.0
        for a in audits
    ):
        raise ValueError("adapter attachment not verified")
    row.update(status=record["status"], generation_fingerprint=expected, job=record["job"])
    if record["status"] == "generation_failed":
        row["error"] = record["error"]
        return row
    if record["status"] != "ready":
        raise ValueError("unknown generation status")
    if cid.startswith("wan-") and any(
        record["wan_expert_block_calls"].get(k, 0) <= 0 for k in ["high_noise", "low_noise"]
    ):
        raise ValueError("both Wan experts did not execute")
    for folder, field, size in [
        ("raw", "raw", [384, 384]),
        ("views", "view", item["content_box"][2:]),
    ]:
        video = generation / cid / folder / f"{item['key']}.mp4"
        if inspect_video(video, item["frames"], size) != record[field]:
            raise ValueError("generated media differs from complete-decode receipt")
    row.update(video_path=str(video.resolve()), video_sha256=record["view"]["sha256"])
    return row


def summarize(samples):
    """Means exclude null measurements; all requested items remain denominators."""
    values = []
    for sample in samples:
        score = sample.get("score")
        if score is not None:
            if sample["status"] != "scored" or not math.isfinite(score):
                raise ValueError("non-scored or non-finite numeric result")
            values.append(score)
    return {
        "requested": len(samples),
        "numeric": len(values),
        "mean_numeric": sum(values) / len(values) if values else None,
        "statuses": dict(Counter(s["status"] for s in samples)),
    }


def run(args):
    payload = validate_inputs(args.inputs)
    source_hashes = {
        name: sha256(args.source / name)
        for name in [
            "natural_checkpoint_campaign.py",
            "wan_domain_smoke.py",
            "omni_evalkit_wan_smoke.py",
            "run_vbvr_bench.py",
        ]
    }
    manifests = {}
    for source in payload["sources"]:
        path = Path(source["manifest"])
        if sha256(path) != source["sha256"]:
            raise ValueError("source manifest changed after generation inputs were frozen")
        manifest = json.loads(path.read_text())
        manifests[manifest["domain"]] = path
    report = {
        "purpose": "two-family diagnostic checkpoint evaluation",
        "settings": SETTINGS,
        "pending_configurations": payload["pending_configurations"],
        "configurations": [],
        "limitations": [
            "Training base/alpha/recipe not supplied; this is a pinned compatibility profile.",
            "Native adapters are development-scoped, not broad semantic validation.",
            "Bounce has known tracking/counting errors and unverified photoreal plane geometry.",
            "Numeric means exclude failures/nulls; coverage must be read beside every mean.",
        ],
    }
    flat = []
    for config in payload["configurations"]:
        cid = config["configuration_id"]
        entry = {"configuration": cid, "domains": {}}
        for domain, manifest in manifests.items():
            selected = [item for item in payload["items"] if item["domain"] == domain]
            rows = [
                prediction(i, config, args.generation, payload, source_hashes) for i in selected
            ]
            destination = args.out / cid / domain
            destination.mkdir(parents=True, exist_ok=True)
            predictions = destination / "predictions.jsonl"
            serialized = "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows)
            if predictions.exists() and predictions.read_text() != serialized:
                raise ValueError("use a new output directory for a changed collection snapshot")
            predictions.write_text(serialized)
            samples = [{**r, "score": None} for r in rows]
            if args.score and any(r["status"] == "ready" for r in rows):
                command = [
                    str(args.python),
                    str(args.evalkit / "run_domain_evaluation.py"),
                    "--manifest",
                    str(manifest),
                    "--predictions",
                    str(predictions.resolve()),
                    "--output",
                    str((destination / "run").resolve()),
                    "--backend",
                    "hybrid-natural",
                    "--backend-python",
                    str(args.python),
                    "--workers",
                    "2",
                    "--timeout",
                    "300",
                    "--resume",
                ]
                with (destination / "scoring.log").open("w") as log:
                    subprocess.run(
                        command,
                        cwd=args.evalkit,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                        check=True,
                        timeout=3600,
                    )
                result = json.loads((destination / "run/results.json").read_text())
                wanted = {i["record_id"] for i in selected}
                samples = [s for s in result["samples"] if s["record_id"] in wanted]
                if {s["record_id"] for s in samples} != wanted or len(samples) != len(wanted):
                    raise ValueError("scorer lost or duplicated selected inventory")
                entry.setdefault("scoring_fingerprints", {})[domain] = result["run_fingerprint"]
            for sample in samples:
                item = next(i for i in selected if i["record_id"] == sample["record_id"])
                sample["family"] = item["key"].split("/")[1]
                flat.append(
                    {
                        "configuration": cid,
                        "domain": domain,
                        "family": sample["family"],
                        "key": item["key"],
                        "status": sample["status"],
                        "score": sample.get("score"),
                    }
                )
            entry["domains"][domain] = {
                "all_selected": summarize(samples),
                "families": {
                    f: summarize([s for s in samples if s["family"] == f])
                    for f in sorted({s["family"] for s in samples})
                },
                "generation": dict(Counter(r["status"] for r in rows)),
            }
        report["configurations"].append(entry)
    atomic_json(args.out / "summary.json", report)
    lines = [
        "# Natural-domain checkpoint results",
        "",
        "Development-scoped upstream measurements. Read numeric coverage beside each mean.",
        "Missing/failed/unmeasurable items are not converted to numeric scores.",
        "",
        "| Configuration | Blender G-131 | Blender O-15 | Photoreal G-131 | Photoreal O-15 |",
        "|---|---:|---:|---:|---:|",
    ]
    for config in report["configurations"]:
        cells = []
        for domain in ["blender", "photoreal"]:
            for family in ["G-131", "O-15"]:
                stats = config["domains"][domain]["families"][family]
                value = stats["mean_numeric"]
                cells.append(
                    (f"{value:.4f}" if value is not None else "—")
                    + f" ({stats['numeric']}/{stats['requested']})"
                )
        lines.append("| " + " | ".join([config["configuration"], *cells]) + " |")
    lines += [
        "",
        *["- " + limitation for limitation in report["limitations"]],
        "",
        "Detailed attempts and statuses: [items.csv](items.csv). "
        "Full provenance: [summary.json](summary.json).",
        "",
    ]
    (args.out / "report.md").write_text("\n".join(lines))
    with (args.out / "items.csv").open("w") as f:
        writer = csv.DictWriter(f, fieldnames=list(flat[0]))
        writer.writeheader()
        writer.writerows(flat)
    print(
        json.dumps({"requested": len(flat), "statuses": dict(Counter(s["status"] for s in flat))})
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ["inputs", "source", "generation", "out", "evalkit", "python"]:
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--score", action="store_true")
    run(p.parse_args())


if __name__ == "__main__":
    main()
