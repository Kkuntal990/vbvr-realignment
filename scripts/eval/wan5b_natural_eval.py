"""Run the base Wan 5B on the two implemented upstream natural task families."""

from __future__ import annotations

import argparse
import fcntl
import json
import shutil
import subprocess
from collections import Counter
from pathlib import Path

import wan_domain_smoke as shared
from omni_evalkit_wan_smoke import atomic_json, atomic_text, safe_image_path, sha256
from PIL import Image

REVISIONS = {"blender": "blender-closure-r2", "photoreal": "prompts-r15"}
SELECTION = tuple(
    (domain, family, f"{sample:05}")
    for family in ("G-131", "O-15")
    for sample in range(5)
    for domain in REVISIONS
)
SETTINGS = {
    **shared.SETTINGS,
    "width": 768,
    "height": 768,
    "offload": False,
    "purpose": "base_5b_two_family_upstream_natural_evaluation",
}


def validate(root: Path) -> dict:
    return shared.validate_inputs(root, selection=SELECTION, revisions=REVISIONS, settings=SETTINGS)


def prepare(manifests: Path, out: Path) -> dict:
    items, sources = [], {}
    for domain, revision in REVISIONS.items():
        manifest_path = (manifests / domain / "bound.json").resolve()
        manifest = json.loads(manifest_path.read_text())
        if manifest["domain"] != domain or manifest["prompt_revision"] != revision:
            raise ValueError("Unexpected release identity")
        records = manifest["records"]
        if len(records) != 500 or len({r["record_id"] for r in records}) != 500:
            raise ValueError("Expected complete unique inventory")
        sources[domain] = {"manifest": str(manifest_path), "manifest_sha256": sha256(manifest_path)}
        for record in records:
            if (domain, record["family"], record["sample"]) not in SELECTION:
                continue
            row = {k: record[k] for k in shared.INPUT_FIELDS}
            if not record.get("natural_perception"):
                raise ValueError("Missing native observation binding")
            image_path = safe_image_path(
                Path(manifest["source"]["root"]), row["first_frame"]["path"]
            )
            if sha256(image_path) != row["first_frame"]["sha256"]:
                raise ValueError("Changed conditioning image")
            key = f"{domain}/{record['family']}/{record['sample']}"
            dest = out / "images" / f"{key}.png"
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(image_path.read_bytes())
            with Image.open(image_path) as image:
                size = image.size
            duration = record["media"]["duration_seconds"]
            items.append(
                {
                    **row,
                    "key": key,
                    "duration_s": duration,
                    "frames": shared.frame_count(duration),
                    "source_size": list(size),
                    "content_box": shared.content_box(size, canvas=SETTINGS["width"]),
                    "first_frame": {"path": str(dest.relative_to(out)), "sha256": sha256(dest)},
                }
            )
    order = {"/".join(key): i for i, key in enumerate(SELECTION)}
    items.sort(key=lambda item: order[item["key"]])
    atomic_json(out / "inputs.json", {"settings": SETTINGS, "items": items, "sources": sources})
    return validate(out)


def numeric_summary(rows: list[dict]) -> dict:
    values = [r["score"] for r in rows if r["status"] == "scored" and r.get("score") is not None]
    return {
        "requested": len(rows),
        "numeric": len(values),
        "mean_numeric": sum(values) / len(values) if values else None,
        "statuses": dict(Counter(r["status"] for r in rows)),
    }


def collect(workers: Path, out: Path) -> None:
    """Join disjoint workers only when their full generation fingerprints agree."""
    plans = sorted(workers.glob("*/generation_plan.json"))
    if not plans or out.exists():
        raise ValueError("Need worker plans and a fresh collection directory")
    first = json.loads(plans[0].read_text())
    assigned = set()
    for path in plans:
        plan = json.loads(path.read_text())
        if any(plan[k] != first[k] for k in first if k != "assigned_keys"):
            raise ValueError("Incompatible worker generation plans")
        keys = set(plan["assigned_keys"])
        if len(keys) != len(plan["assigned_keys"]) or keys & assigned:
            raise ValueError("Overlapping worker assignments")
        assigned |= keys
    allowed = {i["key"] for i in first["items"]}
    if not assigned <= allowed:
        raise ValueError("Unexpected worker item")
    out.mkdir(parents=True)
    for path in plans:
        worker = path.parent
        for receipt in worker.glob("records/*/*/*.json"):
            key = receipt.relative_to(worker / "records").with_suffix("").as_posix()
            plan = json.loads(path.read_text())
            if key not in plan["assigned_keys"]:
                raise ValueError("Receipt outside worker assignment")
            for directory, extension in [
                ("records", ".json"),
                ("raw", ".mp4"),
                ("views", ".mp4"),
                ("conditioning", ".png"),
            ]:
                source = worker / directory / (key + extension)
                if source.exists():
                    dest = out / directory / (key + extension)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, dest)
        shutil.copytree(
            worker,
            out / "worker-evidence" / worker.name,
            ignore=shutil.ignore_patterns("raw", "views", "conditioning"),
        )
    first["assigned_keys"] = sorted(assigned)
    atomic_json(out / "generation_plan.json", first)


def score(inputs: Path, generation: Path, evaluator: Path, python: Path, out: Path) -> dict:
    payload = validate(inputs)
    plan = json.loads((generation / "generation_plan.json").read_text())
    if any(plan[k] != payload[k] for k in payload):
        raise ValueError("Generation plan and inputs disagree")
    expected = shared.text_hash(
        json.dumps([payload, plan["model_identity"], plan["source_hashes"]], sort_keys=True)
    )
    if plan["fingerprint"] != expected:
        raise ValueError("Generation fingerprint mismatch")
    report = {
        "model": shared.MODEL,
        "settings": SETTINGS,
        "domains": {},
        "full_benchmark_score": None,
        "unsupported_families": 98,
        "scope": "Two-family development evaluation; not a 100-family benchmark score.",
        "limitations": [
            "Native observation adapters have known bounce tracking/counting errors.",
            "Photoreal bounce uses an unverified square-table plane assumption.",
            "Numeric means exclude null measurements; read coverage alongside scores.",
        ],
    }
    for domain in REVISIONS:
        source = payload["sources"][domain]
        manifest = Path(source["manifest"])
        if sha256(manifest) != source["manifest_sha256"]:
            raise ValueError("Scoring manifest changed")
        selected = [i for i in payload["items"] if i["domain"] == domain]
        predictions = []
        for item in selected:
            receipt_path = generation / "records" / f"{item['key']}.json"
            if not receipt_path.exists():
                predictions.append(
                    {
                        "record_id": item["record_id"],
                        "status": "missing_prediction",
                        "prompt_sha256": item["prompt_sha256"],
                        "first_frame_sha256": item["first_frame"]["sha256"],
                    }
                )
                continue
            receipt = json.loads(receipt_path.read_text())
            if receipt["fingerprint"] != expected or receipt["record_id"] != item["record_id"]:
                raise ValueError("Mismatched receipt")
            if (
                receipt["prompt_sha256"] != item["prompt_sha256"]
                or receipt["first_frame_sha256"] != item["first_frame"]["sha256"]
            ):
                raise ValueError("Mismatched conditioning identity")
            if receipt["status"] == "ready":
                shared.verify_resume(
                    receipt,
                    expected,
                    generation / "raw" / f"{item['key']}.mp4",
                    generation / "views" / f"{item['key']}.mp4",
                    item,
                    canvas_size=(SETTINGS["width"], SETTINGS["height"]),
                )
            predictions.append(shared.prediction(item, receipt, generation))
        dest = out / domain
        dest.mkdir(parents=True, exist_ok=True)
        prediction_path = dest / "predictions.jsonl"
        atomic_text(prediction_path, "".join(json.dumps(r) + "\n" for r in predictions))
        command = [
            str(python),
            str(evaluator / "run_domain_evaluation.py"),
            "--manifest",
            str(manifest),
            "--predictions",
            str(prediction_path.resolve()),
            "--output",
            str((dest / "run").resolve()),
            "--backend",
            "hybrid-natural",
            "--backend-python",
            str(python),
            "--workers",
            "2",
            "--timeout",
            "300",
        ]
        atomic_json(dest / "command.json", command)
        with (dest / "run.log").open("w") as log:
            subprocess.run(command, cwd=evaluator, stdout=log, stderr=subprocess.STDOUT, check=True)
        result = json.loads((dest / "run/results.json").read_text())
        if len(result["samples"]) != 500:
            raise ValueError("Lost benchmark inventory")
        by_id = {r["record_id"]: r for r in result["samples"]}
        rows = [{**by_id[i["record_id"]], "family": i["key"].split("/")[1]} for i in selected]
        report["domains"][domain] = {
            "selected": numeric_summary(rows),
            "families": {
                f: numeric_summary([r for r in rows if r["family"] == f]) for f in ("G-131", "O-15")
            },
            "generation": dict(Counter(p["status"] for p in predictions)),
            "scorer_fingerprint": result["run_fingerprint"],
            "samples": rows,
        }
    atomic_json(out / "summary.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--offload", action="store_true", help="Store model weights on CPU for smaller GPUs."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare")
    prep.add_argument("--manifests", type=Path, required=True)
    prep.add_argument("--out", type=Path, required=True)
    gen = sub.add_parser("generate")
    for name in ("inputs", "out", "model-dir", "model-identity"):
        gen.add_argument(f"--{name}", type=Path, required=True)
    gen.add_argument("--keys", nargs="+")
    merge = sub.add_parser("collect")
    merge.add_argument("--workers", type=Path, required=True)
    merge.add_argument("--out", type=Path, required=True)
    scoring = sub.add_parser("score")
    for name in ("inputs", "generation", "evaluator", "python", "out"):
        scoring.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    SETTINGS["offload"] = args.offload
    if args.command == "prepare":
        print(json.dumps({"items": len(prepare(args.manifests, args.out)["items"])}))
    elif args.command == "generate":
        args.out.mkdir(parents=True, exist_ok=True)
        with (args.out / ".generation.lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            from natural_checkpoint_campaign import prefetch_verified_file

            validate(args.inputs)
            identity = json.loads(args.model_identity.read_text())
            prefetch = []
            for record in identity["files"]:
                measured = prefetch_verified_file(args.model_dir / record["path"], record["sha256"])
                prefetch.append(measured)
                atomic_json(args.out / "model-prefetch.json", prefetch)
                print(json.dumps({"event": "verified_model_prefetch", **measured}), flush=True)
            shared.generate(
                args.inputs,
                args.out,
                args.model_dir,
                args.model_identity,
                selection=SELECTION,
                revisions=REVISIONS,
                settings=SETTINGS,
                extra_sources=(Path(__file__).name, "natural_checkpoint_campaign.py"),
                stop_on_failure=True,
                selected_keys=args.keys,
            )
    elif args.command == "collect":
        collect(args.workers, args.out)
    else:
        score(args.inputs, args.generation, args.evaluator, args.python, args.out)


if __name__ == "__main__":
    main()
