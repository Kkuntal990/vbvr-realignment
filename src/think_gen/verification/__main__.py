"""Run provisional video acceptance with complete provenance and per-gate evidence.

Example:
  python -m think_gen.verification --manifest outputs/omni-week-gallery/manifest.json \
    --output outputs/analysis/video-acceptance-20260909 --judge gemini
"""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import fcntl
import hashlib
import json
import logging
import shutil
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image

from . import VERSION
from . import judge as judge_api
from .contracts import make_contract, resolve_source
from .core import (
    GATES,
    QUALITIES,
    ball_endpoint,
    check,
    color_measurement,
    digest,
    refracted_angle,
    validate_judgment,
    validate_observation,
    verdict,
    write_json,
)
from .judge import compare, observe
from .media import inspect_video
from .states import inventory, inventory_checks, measured_result_region, validate_inventory

logger = logging.getLogger(__name__)


def load_items(manifest_path: Path) -> tuple[dict, list[dict]]:
    """Read a frozen gallery; never infer a family from a display filename."""
    manifest = json.loads(manifest_path.read_text())
    items = []
    seen = set()
    for entry in manifest["items"]:
        item = {
            k: entry.get(k)
            for k in (
                "id",
                "family",
                "title",
                "run",
                "arm",
                "seed",
                "model",
                "prompt",
                "kind",
                "sha256",
                "path",
                "alternatives",
            )
        }
        item["id"] = str(item["id"])
        if item["id"] in seen:
            raise ValueError(f"Duplicate item ID: {item['id']}")
        seen.add(item["id"])
        if any(
            c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_"
            for c in item["id"]
        ):
            raise ValueError("Unsafe item ID")
        local = manifest_path.parent / entry.get("video", "__missing_video__")
        item["video"] = str(local.resolve() if local.is_file() else Path(item["path"]).resolve())
        # Preserve lineage but keep old reviews/selection labels out of all model inputs.
        item["prior_selection_reason"] = entry.get("selection_reason", "")
        items.append(item)
    return manifest, items


def numeric_checks(family: str, observation: dict, contract: dict, directory: Path) -> dict:
    """Apply independently localized continuous-answer tests where supported."""
    frames = [
        np.asarray(Image.open(directory / "evidence" / f"terminal-{i}.png").convert("RGB"))
        for i in range(3)
    ]
    metadata = contract["source"].get("metadata", {}).get("parameters", {})
    if family == "O-15":
        return {"final_position_numeric": ball_endpoint(frames, metadata)}
    if family == "O-17":
        targets = [o["color"] for o in metadata.get("objects", []) if "final_center" in o]
        if len(targets) != 1:
            result = check("REVIEW", "Source lacks a unique verified result color")
        elif not observation.get("unique_final_result"):
            result = check("REVIEW", "Independent observer found no unique final result to measure")
        else:
            result = color_measurement(frames, observation.get("final_result_bbox", []), targets[0])
        return {"final_color_numeric": result}
    if family == "O-18":
        target = metadata.get("theta_refracted_degrees")
        if target is None:
            result = check("REVIEW", "Reference angle unavailable")
        elif not observation.get("isolated_refracted_ray") or not observation.get(
            "horizontal_interface_overhead_view"
        ):
            result = check(
                "REVIEW", "Ray or calibrated overhead/horizontal-interface view unavailable"
            )
        else:
            result = refracted_angle(frames, observation.get("refracted_ray_bbox", []), target)
        return {"final_angle_numeric": result}
    return {}


def evaluate(
    item: dict,
    contract: dict,
    reference_facts: dict,
    output: Path,
    model: str,
    fps: float,
    judge_enabled: bool,
    run_hash: str,
) -> dict:
    """Evaluate one independent candidate; keep API/measurement failures visible."""
    directory = output / "items" / item["id"]
    directory.mkdir(parents=True, exist_ok=True)
    report_path = directory / "result.json"
    video = Path(item["video"])
    result = {
        "id": item["id"],
        "family": item["family"],
        "video": str(video),
        "title": item["title"],
        "run": item["run"],
        "seed": item["seed"],
        "kind": item["kind"],
        "contract_version": VERSION,
        "run_hash": run_hash,
        "source_sha256": contract.get("source", {}).get("sha256"),
        "checks": {k: check("REVIEW", "Not yet evaluated") for k in GATES},
        "quality": {},
        "measurement_status": "provisional",
        "errors": [],
        "release_certified": False,
    }
    if report_path.exists():
        previous = json.loads(report_path.read_text())
        if (
            previous.get("run_hash") == run_hash
            and video.is_file()
            and previous.get("candidate_sha256") == digest(video)
        ):
            if not previous.get("errors") and previous.get("judge_enabled") == judge_enabled:
                logger.info("RESUME %s %s", item["id"], previous["verdict"])
                return previous
    result["judge_enabled"] = judge_enabled
    try:
        actual_hash = digest(video)
        result["candidate_sha256"] = actual_hash
        if item.get("sha256") and actual_hash != item["sha256"]:
            result["checks"]["provenance"] = check(
                "FAIL", "Candidate bytes differ from manifest hash"
            )
            raise ValueError("Candidate checksum mismatch")
        if not contract["source"] or not contract["supported"]:
            result["checks"]["provenance"] = check(
                "REVIEW", "No supported, resolved source contract"
            )
        else:
            result["checks"]["provenance"] = check(
                "PASS",
                "Candidate checksum and pinned source recorded; semantic match checked separately",
            )
        facts_path = directory / "facts.json"
        if facts_path.exists() and json.loads(facts_path.read_text()).get("sha256") == actual_hash:
            facts = json.loads(facts_path.read_text())
        else:
            facts = inspect_video(video, directory / "evidence")
            facts["sha256"] = actual_hash
            write_json(facts_path, facts)
        result["video_facts"] = facts
        result["checks"]["file"] = check("PASS", facts["decode"], frames=facts["frames"])
        if judge_enabled:
            inventoried = inventory(
                directory / "evidence", item["family"], model, directory / "api"
            )
            states = validate_inventory(inventoried["result"])
            result["state_inventory"] = states
            result["inventory_observer"] = {k: v for k, v in inventoried.items() if k != "result"}
            result["checks"].update(
                inventory_checks(states, item["family"], facts["last_frame_time"])
            )
            observed = observe(video, directory / "evidence", facts, model, fps, directory / "api")
            observation = validate_observation(observed["result"])
            result["observation"] = observation
            result["quality"] = observation["quality"]
            result["observer"] = {k: v for k, v in observed.items() if k != "result"}
            if contract["source"] and contract["supported"]:
                reference = output / "references" / item["family"]
                compared = compare(
                    video,
                    Path(contract["source"]["video"]),
                    directory / "evidence",
                    reference / "evidence",
                    facts,
                    reference_facts,
                    contract,
                    {"image_inventory": states},
                    model,
                    fps,
                    directory / "api",
                )
                result["checks"].update(validate_judgment(compared["result"], facts["duration"]))
                result["comparison"] = {k: v for k, v in compared.items() if k != "result"}
                result["summary"] = compared["result"]["summary"]
                if item["family"] in {"G-12", "O-39"}:
                    identical = actual_hash == contract["source"]["sha256"]
                    result["checks"]["path_certificate"] = check(
                        "PASS" if identical else "REVIEW",
                        "Candidate is byte-identical to pinned source"
                        if identical
                        else "No calibrated cell tracker/logical path certificate is available; "
                        "a VLM assertion alone cannot certify shortest path or maze legality",
                    )
        else:
            result["errors"].append(
                "Semantic/quality judge disabled; this is technical inspection only"
            )
    except Exception as exc:
        result["errors"].append(str(exc))
        if "file" not in result["checks"]:
            result["checks"]["file"] = check("FAIL", str(exc))
        logger.error("%s: %s", item["id"], exc)
    # Local measurements use whichever independent localization is available. A failed
    # comparison request must not suppress a color, angle, or ball-position measurement.
    if "video_facts" in result:
        try:
            localized = result.get("observation", {})
            if "state_inventory" in result:
                localized = measured_result_region(
                    result["state_inventory"], item["family"], localized
                )
            result["checks"].update(numeric_checks(item["family"], localized, contract, directory))
        except Exception as exc:
            result["errors"].append(f"Local numeric measurement: {exc}")
            result["checks"]["numeric_measurement"] = check("REVIEW", str(exc))
    result["verdict"] = verdict(result["checks"], result["quality"])
    if result["errors"] and result["verdict"] == "PASS":
        result["verdict"] = "REVIEW"
    write_json(report_path, result)
    logger.info("DONE %s %s %s", item["id"], item["family"], result["verdict"])
    return result


def summarize(output: Path, items: list[dict], results: list[dict], run: dict) -> None:
    """Write machine-readable results and a linked, per-clip Markdown review report."""
    totals = Counter(r["verdict"] for r in results)
    families = defaultdict(Counter)
    failures, reviews = Counter(), Counter()
    quality_failures, quality_reviews = Counter(), Counter()
    for result in results:
        families[result["family"]][result["verdict"]] += 1
        for name, gate in result["checks"].items():
            if gate["status"] == "FAIL":
                failures[name] += 1
            elif gate["status"] == "REVIEW":
                reviews[name] += 1
        for name, rating in result["quality"].items():
            score = rating.get("score")
            if type(score) is int and 1 <= score <= 2:
                quality_failures[name] += 1
            elif score == 3 or score is None:
                quality_reviews[name] += 1
    summary = {
        "run": run,
        "total": len(results),
        "counts": dict(totals),
        "by_family": {k: dict(v) for k, v in sorted(families.items())},
        "failure_counts": dict(failures),
        "review_counts": dict(reviews),
        "quality_failure_counts": dict(quality_failures),
        "quality_review_counts": dict(quality_reviews),
        "api_or_measurement_errors": sum(bool(r["errors"]) for r in results),
        "release_certified": False,
        "interpretation": "Provisional judgments; human precision/recall calibration pending. "
        "The input gallery is a selected cohort, not all generation attempts.",
    }
    write_json(output / "summary.json", summary)
    write_json(output / "results.json", results)
    with (output / "results.csv").open("w", newline="") as handle:
        all_checks = list(GATES) + sorted({k for r in results for k in r["checks"]} - set(GATES))
        writer = csv.DictWriter(
            handle,
            fieldnames=["id", "family", "verdict", "video", *all_checks, *QUALITIES, "errors"],
        )
        writer.writeheader()
        for result in results:
            writer.writerow(
                {
                    **{k: result[k] for k in ["id", "family", "verdict", "video"]},
                    **{k: result["checks"].get(k, {}).get("status", "") for k in all_checks},
                    **{k: result["quality"].get(k, {}).get("score") for k in QUALITIES},
                    "errors": "; ".join(result["errors"]),
                }
            )
    lines = [
        "# Generated-video acceptance results",
        "",
        "**Provisional automated run; not release certification.**",
        "",
        f"Evaluated {len(results)}/{len(items)} requested videos: "
        + ", ".join(f"{totals[s]} {s}" for s in ("PASS", "FAIL", "REVIEW"))
        + ".",
        "",
        "Decisions use a new frozen task contract, complete local decoding, independent "
        "candidate-only image inventories and quality observations, reference comparison and "
        "applicable numeric answer tests. Previous gallery labels were not supplied to the judges. "
        "All evidence is retained. Human acceptance precision and recall have not yet "
        "been measured.",
        "",
        "| Family | PASS | FAIL | REVIEW |",
        "|---|---:|---:|---:|",
    ]
    lines += [
        f"| {f} | {c['PASS']} | {c['FAIL']} | {c['REVIEW']} |" for f, c in sorted(families.items())
    ]
    lines += [
        "",
        "The cohort was already selected by the gallery; these counts are not raw "
        "generation success rates. Numeric color/angle tests have abstention bands. "
        "Cell/position and event judgments from the VLM are qualitative, not calibrated "
        "0.2-cell geometric measurements. API failure never implies semantic failure.",
        "",
        "| ID | Family | Verdict | Main findings | Evidence |",
        "|---|---|---|---|---|",
    ]
    for result in sorted(results, key=lambda r: r["id"]):
        reasons = [
            f"{name}: {gate['reason']}"
            for name, gate in result["checks"].items()
            if gate["status"] == "FAIL"
        ]
        reasons += [
            f"quality/{name}={rating['score']}: {rating['reason']}"
            for name, rating in result["quality"].items()
            if type(rating.get("score")) is int and rating["score"] <= 2
        ]
        if not reasons:
            reasons = [
                f"{name}: {gate['reason']}"
                for name, gate in result["checks"].items()
                if gate["status"] == "REVIEW"
            ]
            reasons += [
                f"quality/{name}={rating.get('score')}: {rating['reason']}"
                for name, rating in result["quality"].items()
                if rating.get("score") in {3, None}
            ]
        if not reasons:
            reasons = [result.get("summary", "All provisional checks passed")]
        detail = "; ".join(reasons[:3]).replace("|", "\\|").replace("\n", " ")
        rid = result["id"]
        lines.append(
            f"| {rid} | {result['family']} | **{result['verdict']}** | {detail} | "
            f"[JSON](items/{rid}/result.json) · [frames](items/{rid}/evidence/contact-sheet.jpg) |"
        )
    lines += [
        "",
        "Reproduction settings and input hashes: [run.json](run.json). "
        "Per-family rules: [contracts.json](contracts.json). "
        "Structured results: [results.json](results.json), [results.csv](results.csv).",
        "",
    ]
    (output / "report.md").write_text("\n".join(lines))


def main() -> None:
    """Run a frozen manifest, optionally selecting a bounded pilot by item IDs."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--abstract-root", type=Path, default=Path("outputs/natural-omni/abstract"))
    parser.add_argument(
        "--omni-root", type=Path, default=Path("../vbvr-natural-omni-v2v-codex/outputs")
    )
    parser.add_argument("--judge", choices=("gemini", "none"), default="none")
    parser.add_argument("--model", default="gemini-3.1-pro-preview")
    parser.add_argument("--fps", type=float, default=30.0)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument(
        "--api-attempts",
        type=int,
        default=3,
        help="Lifetime attempts per exact request, including its copied cache (1..6). "
        "Use 6 for an explicit recovery after a recorded outage; prior attempts are retained.",
    )
    parser.add_argument("--ids", nargs="+")
    args = parser.parse_args()
    if not 0 < args.fps <= 30 or not 1 <= args.workers <= 8:
        parser.error("FPS must be in (0,30] and workers in [1,8]")
    if not 1 <= args.api_attempts <= 6:
        parser.error("API attempts must be in [1,6]")
    judge_api.MAX_ATTEMPTS = args.api_attempts
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    lock = (output / "run.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    manifest, items = load_items(args.manifest.resolve())
    if args.ids:
        missing = set(args.ids) - {i["id"] for i in items}
        if missing:
            parser.error(f"Unknown IDs: {sorted(missing)}")
        items = [i for i in items if i["id"] in args.ids]
    contracts = {
        family: make_contract(family, resolve_source(family, args.abstract_root, args.omni_root))
        for family in sorted({i["family"] for i in items})
    }
    implementation = hashlib.sha256(
        "".join(digest(p) for p in sorted(Path(__file__).parent.glob("*.py"))).encode()
    ).hexdigest()
    settings = {
        "version": VERSION,
        "implementation_sha256": implementation,
        "manifest_sha256": digest(args.manifest),
        "item_ids": [i["id"] for i in items],
        "model": args.model,
        "requested_video_sampling_fps": args.fps,
        "judge": args.judge,
        "api_attempts": args.api_attempts,
        "contract_sha256": hashlib.sha256(
            json.dumps(contracts, sort_keys=True).encode()
        ).hexdigest(),
    }
    run_hash = hashlib.sha256(json.dumps(settings, sort_keys=True).encode()).hexdigest()
    run = {
        **settings,
        "run_hash": run_hash,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "manifest": str(args.manifest.resolve()),
        "item_ids": [i["id"] for i in items],
        "upstream_selection_method": manifest.get("selection_method"),
        "calibration_status": "provisional",
        "max_unique_judge_requests": len(items) * 3,
        "max_attempts_per_request_including_resumes": args.api_attempts,
        "max_api_attempts_including_resumes": len(items) * 3 * args.api_attempts,
    }
    if (output / "run.json").exists():
        prior = json.loads((output / "run.json").read_text())
        if prior["run_hash"] != run_hash:
            raise ValueError("Run configuration/code changed; use a fresh output directory")
        run["created_at"] = prior["created_at"]
        run["resumed_at"] = datetime.now(timezone.utc).isoformat()
    write_json(output / "run.json", run)
    snapshot = output / "implementation/think_gen/verification"
    snapshot.mkdir(parents=True, exist_ok=True)
    (snapshot.parent / "__init__.py").write_text("")
    for module in Path(__file__).parent.glob("*.py"):
        if module.resolve() != (snapshot / module.name).resolve():
            shutil.copy2(module, snapshot / module.name)
    write_json(output / "input-manifest.json", {"items": items})
    write_json(output / "contracts.json", contracts)
    reference_facts = {}
    for family, contract in contracts.items():
        if contract["source"]:
            directory = output / "references" / family
            reference_facts[family] = inspect_video(
                Path(contract["source"]["video"]), directory / "evidence"
            )
            write_json(directory / "facts.json", reference_facts[family])
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [
            pool.submit(
                evaluate,
                i,
                contracts[i["family"]],
                reference_facts.get(i["family"], {}),
                output,
                args.model,
                args.fps,
                args.judge == "gemini",
                run_hash,
            )
            for i in items
        ]
        for future in concurrent.futures.as_completed(futures):
            results.append(future.result())
            summarize(output, items, results, run)
    summarize(output, items, results, run)
    print(
        json.dumps({"output": str(output), "counts": dict(Counter(r["verdict"] for r in results))})
    )


if __name__ == "__main__":
    main()
