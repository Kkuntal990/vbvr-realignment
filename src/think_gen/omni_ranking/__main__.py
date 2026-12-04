"""Rank the frozen Omni archive, with complete per-clip evidence and resumable requests."""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import fcntl
import hashlib
import json
import logging
import shutil
from datetime import datetime, timezone
from pathlib import Path

from think_gen.verification.__main__ import numeric_checks
from think_gen.verification.core import digest, write_json

from . import VERSION
from .cohort import read
from .evidence import alignment_sheet, prepare
from .review import compare, observe
from .scoring import DIMENSIONS, aggregate, matched_comparisons, transfer_index

LOGGER = logging.getLogger(__name__)


def implementation_files() -> list[Path]:
    """Include the reused numeric, media, and request-cache implementation."""
    package = Path(__file__).parent.parent
    return sorted([*Path(__file__).parent.glob("*.py"), *(package / "verification").glob("*.py")])


def evaluate(item: dict, output: Path, references: dict, settings: dict) -> dict:
    """Observe then compare a complete video; do not convert missing evidence to zero."""
    directory = output / "items" / item["id"]
    destination = directory / "result.json"
    previous = read(destination)
    if previous.get("run_hash") == settings["run_hash"] and not previous.get("errors"):
        if previous.get("sha256") == digest(Path(item["video"])):
            LOGGER.info("RESUME %s", item["id"])
            return previous
    result = {
        **item,
        "run_hash": settings["run_hash"],
        "errors": [],
        "scores": {},
        "index": None,
        "measurement_status": "provisional_visual_ranking",
        "release_certified": False,
    }
    facts = None
    observation = {}
    try:
        if digest(Path(item["video"])) != item["sha256"]:
            raise ValueError("Candidate bytes changed after inventory")
        if digest(Path(item["reference"])) != item["reference_sha256"]:
            raise ValueError("Reference bytes changed after inventory")
        facts = prepare(Path(item["video"]), directory)
        result["video_facts"] = facts
        evidence = directory / "evidence"
        alignment_sheet(
            Path(item["video"]), Path(item["reference"]), evidence / "aligned-reference.png"
        )
        ref_dir, ref_facts = references[item["reference_sha256"]]
        observed = observe(item, facts, evidence, settings["model"], settings["api_attempts"])
        observation = observed["result"]
        result["observation"] = observation
        result["observer_provenance"] = {k: v for k, v in observed.items() if k != "result"}
        result["scores"].update({d: observation[d]["score"] for d in ["domain", "coherence"]})
        compared = compare(
            item,
            facts,
            ref_facts,
            evidence,
            ref_dir / "evidence",
            observation,
            settings["model"],
            settings["api_attempts"],
            settings["timing"],
        )
        result["comparison"] = compared["result"]
        result["comparison_provenance"] = {k: v for k, v in compared.items() if k != "result"}
        result["scores"].update(
            {d: compared["result"][d]["score"] for d in ["initial", "final", "trajectory"]}
        )
    except Exception as exc:
        result["errors"].append(str(exc))
        LOGGER.error("%s: %s", item["id"], exc)
    # Applicable numeric instruments run independently of comparison API completion.
    if facts is not None and item["family"] in {"O-15", "O-17", "O-18"}:
        try:
            metadata = read(Path(item["original_reference"]).parent / "metadata.json")
            contract = {"source": {"metadata": metadata}}
            numeric = numeric_checks(item["family"], observation, contract, directory)
            result["numeric_checks"] = numeric
            result["raw_scores"] = dict(result["scores"])
            if any(check["status"] == "FAIL" for check in numeric.values()) and result[
                "scores"
            ].get("final", 0):
                result["scores"]["final"] = min(2, result["scores"]["final"])
                result["numeric_veto"] = (
                    "Observed numeric final-state failure caps final fidelity at 2/5."
                )
        except Exception as exc:
            result["errors"].append("Numeric instrument: " + str(exc))
    result["index"] = transfer_index(result["scores"]) if not result["errors"] else None
    result["all_dimensions_at_least_four"] = result["index"] is not None and all(
        result["scores"][d] >= 4 for d in DIMENSIONS
    )
    write_json(destination, result)
    LOGGER.info(
        "DONE %s %s %s index=%s", item["id"], item["family"], result["scores"], result["index"]
    )
    return result


def reports(output: Path, manifest: dict, settings: dict) -> None:
    """Write provisional results and balanced method tables after each completion."""
    results = []
    for item in manifest["items"]:
        record = read(output / "items" / item["id"] / "result.json")
        if record.get("run_hash") == settings["run_hash"]:
            results.append(record)
    pipelines = aggregate(results, "pipeline")
    recipes = aggregate(results, "recipe")
    summary = {
        "version": VERSION,
        "expected": len(manifest["items"]),
        "processed": len(results),
        "complete": sum(r["index"] is not None for r in results),
        "errors": {r["id"]: r["errors"] for r in results if r["errors"]},
        "missing_ids": [
            i["id"] for i in manifest["items"] if i["id"] not in {r["id"] for r in results}
        ],
        "all_dimensions_at_least_four": sum(r["all_dimensions_at_least_four"] for r in results),
        "frames_decoded": sum(r.get("video_facts", {}).get("frames", 0) for r in results),
        "pipeline_ranking": pipelines,
        "recipe_ranking": recipes,
        "matched_pipeline_comparisons": matched_comparisons(pipelines),
        "matched_recipe_comparisons": matched_comparisons(recipes),
        "release_certified": False,
    }
    write_json(output / "results.json", results)
    write_json(output / "summary.json", summary)
    with (output / "results.csv").open("w", newline="") as handle:
        fields = [
            "id",
            "gallery_id",
            "family",
            "pipeline",
            "recipe",
            "model",
            "scope",
            "kind",
            "seed",
            "attempt",
            *DIMENSIONS,
            "index",
            "all_dimensions_at_least_four",
            "errors",
            "video",
        ]
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for r in results:
            writer.writerow(
                {k: r["scores"].get(k) if k in DIMENSIONS else r.get(k) for k in fields}
            )
    lines = [
        "# Omni archive: trajectory-preserving method comparison",
        "",
        f"Processed {len(results)}/{len(manifest['items'])}; "
        f"complete ratings {summary['complete']}; unresolved errors {len(summary['errors'])}. "
        "Provisional visual judgments, not release certification.",
        "",
        "Index = 100 × (domain−1)/4 × (min(initial, final, trajectory, coherence)−1)/4. "
        "Scores are ordinal 1–5; the index is an operating comparison, "
        "not a calibrated probability.",
        "",
        "Average repeats within exact request configuration, configurations within family, "
        "then families. Full-sequence original outputs only enter rankings; "
        "diagnostics and corrected derivatives remain in per-video results. "
        "Different family coverage and model/prompt versions prevent a causal interpretation.",
        "",
    ]
    for title, rows in [("Pipeline ranking", pipelines), ("Recipe ranking", recipes)]:
        lines += [
            f"## {title}",
            "",
            "| Method | Rated/videos | Families | Index | Domain | Initial | Final | "
            "Trajectory | Coherence | All ≥4 |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for r in rows:
            vals = [f"{r['scores'][d]:.2f}" if d in r["scores"] else "—" for d in DIMENSIONS]
            idx = f"{r['index']:.2f}" if r["index"] is not None else "—"
            lines.append(
                f"| {r['method']} | {r['evaluated']}/{r['videos']} | "
                f"{len(r['families'])} | {idx} | "
                + " | ".join(vals)
                + f" | {r['joint_high_ratings']} |"
            )
        lines += [""]
    lines += [
        "## Per-video evidence",
        "",
        "| ID | Family | Method | D/I/F/T/C | Index | Evidence |",
        "|---|---|---|---|---:|---|",
    ]
    for r in results:
        score = "/".join(str(r["scores"].get(d, "?")) for d in DIMENSIONS)
        index = r["index"] if r["index"] is not None else "unresolved"
        lines.append(
            f"| {r['id']} | {r['family']} | {r['recipe']} | {score} | {index} | "
            f"[Judgment](items/{r['id']}/result.json) · "
            f"[Frames](items/{r['id']}/evidence/aligned-reference.png) |"
        )
    (output / "report.md").write_text("\n".join(lines) + "\n")


def main() -> None:
    """Evaluate a selected pilot or resume the full frozen archive."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--ids", nargs="*")
    parser.add_argument("--model", default="gemini-3.1-pro-preview")
    parser.add_argument("--workers", type=int, default=8, choices=range(1, 9))
    parser.add_argument("--api-attempts", type=int, default=3, choices=range(1, 7))
    parser.add_argument("--timing", choices=["aligned", "original"], default="aligned")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    with (output / "run.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        manifest_path = (args.manifest or output / "manifest.json").resolve()
        manifest = read(manifest_path)
        files = implementation_files()
        hashes = {f"{p.parent.name}/{p.name}": digest(p) for p in files}
        settings = {
            "version": VERSION,
            "manifest_sha256": digest(manifest_path),
            "model": args.model,
            "api_attempts": args.api_attempts,
            "timing": args.timing,
            "code_hashes": hashes,
        }
        settings["run_hash"] = hashlib.sha256(
            json.dumps(settings, sort_keys=True).encode()
        ).hexdigest()
        prior = read(output / "run.json")
        if prior and prior.get("run_hash") != settings["run_hash"]:
            raise ValueError("Frozen settings/code/manifest changed: use a fresh output directory")
        settings["created_at"] = prior.get("created_at", datetime.now(timezone.utc).isoformat())
        write_json(output / "run.json", settings)
        for path in files:
            dest = output / "implementation/think_gen" / path.parent.name / path.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            if path.resolve() != dest.resolve():
                shutil.copyfile(path, dest)
        (output / "implementation/think_gen/__init__.py").touch()
        selected = [
            i
            for i in manifest["items"]
            if not args.ids or i["id"] in args.ids or i.get("gallery_id") in args.ids
        ]
        if not selected:
            raise ValueError("No selected candidates")
        with (output / "invocations.jsonl").open("a") as log:
            log.write(
                json.dumps(
                    {
                        "time": datetime.now(timezone.utc).isoformat(),
                        "workers": args.workers,
                        "selected_ids": [i["id"] for i in selected],
                    }
                )
                + "\n"
            )
        references = {}
        for item in selected:
            sha = item["reference_sha256"]
            if sha not in references:
                folder = output / "references" / sha[:16]
                references[sha] = folder, prepare(Path(item["reference"]), folder)
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = [
                pool.submit(evaluate, item, output, references, settings) for item in selected
            ]
            for future in concurrent.futures.as_completed(futures):
                future.result()
                reports(output, manifest, settings)
        LOGGER.info("COMPLETE %s", output)


if __name__ == "__main__":
    main()
