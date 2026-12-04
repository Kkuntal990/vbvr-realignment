#!/usr/bin/env python3
"""Run the unchanged natural scorer on a pinned Omni diagnostic subset.

This measures transfer failures; a legacy battery verdict is not semantic validation.
Each item's output is atomic and resumable only under the same protocol fingerprint.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE / "src"))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from think_gen.natural_evalkit.controls import (  # noqa: E402
    CAMERA_NUISANCES,
    CONTROL_ORDER,
    _shift_plan,
    make_controls,
)
from think_gen.natural_evalkit.dataset import NaturalBench  # noqa: E402
from think_gen.natural_evalkit.evaluators import (  # noqa: E402
    evaluator_kind,
    get_evaluator,
    prime_reference,
)
from think_gen.natural_evalkit.measures import build_reference  # noqa: E402
from think_gen.natural_evalkit.validate import (  # noqa: E402
    DEGENERATE_SIBLING,
    _sibling,
    environment,
    summarise,
)
from think_gen.natural_evalkit.video import (  # noqa: E402
    LAB_BLUR,
    MAX_FRAMES,
    WORK_SIZE,
    read_frames,
)

DATASET_REVISION = "f88e419bd1f763c980519a41c96e182a948c5916"


def sha256(path: Path) -> str:
    """Hash a file without loading the media into memory."""
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def plain(value: Any) -> Any:
    """Produce standards-compliant JSON including diagnostic NaN/array values."""
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    if isinstance(value, np.ndarray):
        return plain(value.tolist())
    if isinstance(value, np.generic):
        return plain(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def write_json(path: Path, value: Any) -> None:
    """Atomically replace a result only after its complete JSON has been written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(plain(value), indent=2, allow_nan=False) + "\n")
    tmp.replace(path)


def protocol_fingerprint(protocol: dict) -> str:
    """Bind cached item results to data, source, controls, and environment."""
    return hashlib.sha256(json.dumps(protocol, sort_keys=True).encode()).hexdigest()


def verify_rows(rows: list[dict], item_id: str, controls: list[str]) -> bool:
    """A cache covers each requested control with a finite score or explicit N/A."""

    def completed(row: dict) -> bool:
        if row.get("item_id") != item_id or row.get("error"):
            return False
        if row.get("status") == "not_applicable":
            return (
                row.get("score") is None
                and isinstance(row.get("reason"), str)
                and bool(row["reason"].strip())
            )
        if row.get("status") not in {None, "scored"}:
            return False
        score = row.get("score")
        return (
            isinstance(score, (int, float, np.number))
            and not isinstance(score, (bool, np.bool_))
            and math.isfinite(float(score))
            and 0.0 <= float(score) <= 1.0
        )

    return (
        bool(controls)
        and len(set(controls)) == len(controls)
        and len(rows) == len(controls)
        and {r.get("control") for r in rows} == set(controls)
        and all(completed(row) for row in rows)
    )


def diagnose_item(bench_root: str, key: str, controls: list[str], seed: int, out: str) -> dict:
    """Reuse the existing control/scoring implementation and retain its evidence."""
    cv2.setNumThreads(1)
    started = time.monotonic()
    bench = NaturalBench(bench_root)
    family, sample = key.split("/")
    item = bench.get(family, sample)
    if sha256(Path(item.video_path)) != item.video_sha256:
        raise ValueError(f"Reference video hash differs: {key}")
    gt = read_frames(item.video_path)
    if not gt:
        raise ValueError(f"Unreadable reference: {key}")
    ref = build_reference(gt, dynamic=item.is_dynamic())
    needs_sibling = any(c.startswith("wrong_") for c in controls)
    sibling, arrival = _sibling(bench, item, ref) if needs_sibling else (None, 2.0)
    if sibling and sha256(Path(sibling.video_path)) != sibling.video_sha256:
        raise ValueError(f"Sibling video hash differs: {sibling.key}")
    other = read_frames(sibling.video_path) if sibling else None
    generated_controls = make_controls(gt, ref, other, seed=seed, extra=("camera",), only=controls)
    evaluator = get_evaluator(family)
    info = item.eval_info()
    dynamic = info.get("dynamic")
    prime_reference(str(info["gt_video_path"]), None if dynamic is None else bool(dynamic), ref)
    dest = Path(out) / "evidence" / key
    dest.mkdir(parents=True, exist_ok=True)
    for name, value in {
        "first_native": gt[0],
        "last_native": gt[-1],
        "first_work": ref.first_bgr,
        "last_work": ref.last_bgr,
        "change_mask": ref.field.mask.astype(np.uint8) * 255,
        "answer_zone": ref.zone.astype(np.uint8) * 255,
        "arrival_zone": ref.arrival_zone.astype(np.uint8) * 255,
        "start_zone": ref.start_zone.astype(np.uint8) * 255,
        "static_mask": ref.static_mask.astype(np.uint8) * 255,
    }.items():
        if not cv2.imwrite(str(dest / f"{name}.png"), value):
            raise ValueError(f"Could not save diagnostic image: {key}/{name}")
    write_json(
        dest / "reference.json",
        {
            "item_id": key,
            "video_sha256": item.video_sha256,
            "native_shape": list(gt[0].shape),
            "sampled_frames": len(gt),
            "source_fps": item.fps,
            "source_frames": item.frames,
            "source_duration_s": item.frames / item.fps if item.fps else None,
            "dynamic": ref.dynamic,
            "measurable": ref.measurable,
            "track": ref.track,
            "displaced_track": ref.displaced,
            "progress_curve": ref.progress_curve,
            "templates": [t.to_dict() for t in ref.templates],
            "flags": item.flags,
        },
    )
    rows = []
    for control in generated_controls:
        if control.name.startswith("wrong_"):
            control.params.update(
                sibling_arrival=float(arrival), valid=arrival < DEGENERATE_SIBLING
            )
        result = evaluator.score_frames(control.frames, gt, info)
        details = result.get("details", {}).get("task_specific_details", {})
        components = details.get("components") or details.get("criteria") or {}
        meas = details.get("measurements", {})
        row = {
            "item_id": key,
            "family": family,
            "sample": sample,
            "split": item.split,
            "evaluator": evaluator_kind(family),
            "control": control.name,
            "kind": control.kind,
            "expected": control.expected,
            "params": control.params,
            "score": float(result.get("score", 0.0)),
            "error": result.get("error"),
            "components": components,
            "measurements": meas,
            "scorer_details": details,
            "final_state": float(meas.get("final_state", -1)),
            "process": float(meas.get("process", -1)),
            "preservation": float(meas.get("preservation", -1)),
            "unexpected": float(meas.get("unexpected", -1)),
            "sibling": sibling.sample if sibling else None,
            "gt_change_area": int(ref.field.area),
            "n_templates": len(ref.templates),
            "dynamic": bool(ref.dynamic),
            "measurable": bool(ref.measurable),
            "zone_frac": float(ref.zone.mean()),
            "reference_flags": item.flags,
            "semantic_control_status": "unadjudicated",
        }
        rows.append(row)
    emitted = {row["control"] for row in rows}
    for name in controls:
        if name not in emitted:
            if name in {"wrong_splice", "wrong_instance"} and sibling is None:
                reason = "no_same_family_sibling"
            elif (
                name in {"shifted_half", "shifted_two"}
                and _shift_plan(gt[0].shape, len(gt), ref, 0.5 if name == "shifted_half" else 2.0)
                is None
            ):
                reason = "no_valid_displacement_plan"
            else:
                raise ValueError(f"Requested control was not generated: {key}/{name}")
            rows.append(
                {
                    "item_id": key,
                    "family": family,
                    "sample": sample,
                    "split": item.split,
                    "control": name,
                    "status": "not_applicable",
                    "reason": reason,
                    "score": None,
                    "error": None,
                    "reference_flags": item.flags,
                }
            )
    return {"item_id": key, "rows": rows, "elapsed_s": time.monotonic() - started}


def diagnostic_summary(rows: list[dict], expected_ids: list[str], controls: list[str]) -> dict:
    """Report failures and missing coverage without granting semantic validity."""
    by_id = {key: [r for r in rows if r["item_id"] == key] for key in expected_ids}
    complete = [key for key, rr in by_id.items() if verify_rows(rr, key, controls)]
    unexpected = [
        r for r in rows if r["item_id"] not in expected_ids or r["control"] not in controls
    ]
    valid = [
        r
        for r in rows
        if r["item_id"] in expected_ids
        and r["control"] in controls
        and verify_rows([r], r["item_id"], [r["control"]])
    ]
    not_applicable = [r for r in valid if r.get("status") == "not_applicable"]
    applicable = [r for r in valid if r.get("status") != "not_applicable"]
    accepted_objects = {id(r) for r in valid + unexpected}
    invalid = [r for r in rows if id(r) not in accepted_objects]
    legacy = summarise(applicable)
    identity = [r for r in applicable if r["control"] == "identity"]
    flagged = [
        r
        for r in identity
        if any(
            f["type"] in {"gt_process_conflict", "gt_output_conflict"}
            for f in r.get("reference_flags", [])
        )
    ]
    return plain(
        {
            "status": (
                "diagnostic_complete"
                if len(complete) == len(expected_ids) and not unexpected
                else "incomplete"
            ),
            "semantic_validation": "not_established",
            "official_mean_score": None,
            "expected_items": len(expected_ids),
            "complete_items": len(complete),
            "expected_control_rows": len(expected_ids) * len(controls),
            "actual_control_rows": len(rows),
            "incomplete_items": sorted(set(expected_ids) - set(complete)),
            "runtime_errors": [r for r in rows if r.get("error")],
            "invalid_control_rows": invalid,
            "unexpected_control_rows": unexpected,
            "not_applicable_controls": [
                {"item_id": r["item_id"], "control": r["control"], "reason": r["reason"]}
                for r in not_applicable
            ],
            "identity_item_mean": float(np.mean([r["score"] for r in identity]))
            if identity
            else None,
            "known_conflict_identity": [
                {"item_id": r["item_id"], "score": r["score"], "flags": r["reference_flags"]}
                for r in flagged
            ],
            "legacy_battery": legacy,
            "limitations": [
                "Control labels and legacy verdicts have not been independently "
                "adjudicated for Omni.",
                "Reference self-agreement does not establish task correctness, "
                "including known conflicts.",
                "Legacy measurements distort 16:9 frames to 512 square "
                "and sample at most 100 frames.",
                "Retiming is not automatically a valid nuisance "
                "when the task prescribes physical time.",
                "The selected diagnostic subset does not estimate "
                "whole-benchmark model performance.",
            ],
        }
    )


def write_report(summary: dict, out: Path) -> None:
    """Write an explicit diagnostic interpretation alongside machine-readable scores."""
    legacy = summary["legacy_battery"]
    lines = [
        "# Omni EvalKit phase 1–3 diagnostic",
        "",
        f"Completed {summary['complete_items']}/{summary['expected_items']} items and "
        f"{summary['actual_control_rows']}/{summary['expected_control_rows']} control rows.",
        "",
        "These are baseline transfer diagnostics, not validated reasoning accuracy. "
        "Scoring formulas and legacy thresholds were not tuned on these results.",
        "",
        "## Mean score by control",
        "",
        "| Control | Family mean |",
        "|---|---:|",
    ]
    lines += [f"| {k} | {v:.4f} |" for k, v in legacy["control_means_over_families"].items()]
    lines += [
        "",
        "## Family diagnostics",
        "",
        "A legacy VALIDATED label means only that the old control checks passed. "
        "It does not validate the revised prompt's semantic criteria.",
        "",
        "| Family | Items | Identity | Legacy verdict | Failed checks |",
        "|---|---:|---:|---|---|",
    ]
    for family, result in legacy["families"].items():
        lines.append(
            f"| {family} | {result['n_items']} | {result['ceiling']:.4f} | "
            f"{result['verdict']} | {', '.join(result['failed_checks']) or '—'} |"
        )
    lines += [
        "",
        "## Known conflicting references scored against themselves",
        "",
        "| Item | Identity score |",
        "|---|---:|",
    ]
    lines += [f"| {r['item_id']} | {r['score']:.4f} |" for r in summary["known_conflict_identity"]]
    lines += ["", "## Limitations", ""] + [f"- {s}" for s in summary["limitations"]]
    lines += [
        "",
        "## Coverage and failures",
        "",
        f"Incomplete items: {summary['incomplete_items']}",
        f"Runtime errors: {len(summary['runtime_errors'])}",
        f"Unmeasurable: {legacy['unmeasurable_items']}",
        "",
        "Per-item evidence includes native first/last frames, working-resolution masks, "
        "reference tracks, and each control's score components, "
        "tracks and registration diagnostics.",
        "",
    ]
    (out / "REPORT.md").write_text("\n".join(lines))


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bench", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--subset", type=Path, default=BASE / "configs/omni_evalkit/subset-r1.json")
    parser.add_argument(
        "--contract", type=Path, default=BASE / "configs/omni_evalkit/contract-r1.json"
    )
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--seed", type=int, default=20261008)
    parser.add_argument("--only", nargs="+", choices=[*CONTROL_ORDER, *CAMERA_NUISANCES])
    args = parser.parse_args()
    subset = json.loads(args.subset.read_text())
    if subset["dataset_revision"] != DATASET_REVISION:
        raise ValueError("Subset uses a different dataset revision")
    ids = subset["item_ids"]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("Subset IDs are empty or duplicated")
    controls = args.only or [*CONTROL_ORDER, *CAMERA_NUISANCES]
    if len(controls) != len(set(controls)):
        raise ValueError("Duplicate requested controls")
    bench = NaturalBench(str(args.bench))
    contract = json.loads(args.contract.read_text())
    pins = contract["pins"]
    if pins["dataset_revision"] != DATASET_REVISION:
        raise ValueError("Contract uses a different dataset revision")
    if sha256(BASE / "uv.lock") != pins["dependency_lock_sha256"]:
        raise ValueError("Repository lockfile differs from the frozen contract")
    if sha256(args.bench / "data.jsonl") != pins["prompt_manifest_sha256"]:
        raise ValueError("Dataset prompt/metadata bytes differ from the frozen contract")
    if set(item.key for item in bench.items()) != set(contract["scope"]["item_ids"]):
        raise ValueError("Dataset membership differs from the frozen contract")
    for name, expected_hash in pins["scorer_file_sha256"].items():
        if sha256(BASE / name) != expected_hash:
            raise ValueError(f"Baseline scorer changed since contract freeze: {name}")
    for key in ids:
        bench.get(*key.split("/"))
    args.out.mkdir(parents=True, exist_ok=True)
    source_files = sorted((BASE / "src/think_gen/natural_evalkit").glob("*.py")) + [Path(__file__)]
    ffmpeg = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True, check=True)
    protocol = {
        "dataset_revision": DATASET_REVISION,
        "subset_sha256": sha256(args.subset),
        "contract_sha256": sha256(args.contract),
        "manifest_sha256": sha256(args.bench / "eval_items.jsonl"),
        "data_sha256": sha256(args.bench / "data.jsonl"),
        "dependency_lock_sha256": sha256(BASE / "uv.lock"),
        "source_hashes": {str(p.relative_to(BASE)): sha256(p) for p in source_files},
        "environment": environment(),
        "ffmpeg": ffmpeg.stdout.splitlines()[0],
        "controls": controls,
        "seed": args.seed,
        "item_ids": ids,
        "working_size": WORK_SIZE,
        "max_frames": MAX_FRAMES,
        "lab_blur": LAB_BLUR,
    }
    fingerprint = protocol_fingerprint(protocol)
    run_path = args.out / "run.json"
    if run_path.exists() and json.loads(run_path.read_text())["fingerprint"] != fingerprint:
        raise ValueError("Output directory belongs to another protocol; use a new --out")
    write_json(
        run_path,
        {
            "fingerprint": fingerprint,
            "protocol": protocol,
            "execution": {
                "workers": args.workers,
                "host": platform.node(),
                "kubernetes_node": os.environ.get("NODE_NAME"),
            },
        },
    )
    all_rows, todo = [], []
    for key in ids:
        result_path = args.out / "items" / f"{key}.json"
        cached = json.loads(result_path.read_text()) if result_path.exists() else None
        if (
            cached
            and cached.get("fingerprint") == fingerprint
            and verify_rows(cached["rows"], key, controls)
        ):
            all_rows.extend(cached["rows"])
        else:
            todo.append(key)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(
                diagnose_item, str(args.bench), key, controls, args.seed, str(args.out)
            ): key
            for key in todo
        }
        for index, future in enumerate(as_completed(futures), 1):
            key = futures[future]
            try:
                result = future.result()
            except Exception as exc:
                family, sample = key.split("/")
                result = {
                    "item_id": key,
                    "rows": [
                        {
                            "item_id": key,
                            "family": family,
                            "sample": sample,
                            "control": controls[0],
                            "score": 0.0,
                            "error": f"{type(exc).__name__}: {exc}",
                        }
                    ],
                }
            result["fingerprint"] = fingerprint
            write_json(args.out / "items" / f"{key}.json", result)
            all_rows.extend(result["rows"])
            print(f"[diagnostic] {index}/{len(todo)} {key}: {len(result['rows'])} rows", flush=True)
    all_rows.sort(key=lambda r: (ids.index(r["item_id"]), controls.index(r["control"])))
    (args.out / "battery_rows.jsonl").write_text(
        "".join(json.dumps(plain(r), allow_nan=False) + "\n" for r in all_rows)
    )
    summary = diagnostic_summary(all_rows, ids, controls)
    write_json(args.out / "summary.json", summary)
    write_report(summary, args.out)
    print(
        json.dumps(
            {
                k: summary[k]
                for k in ("status", "complete_items", "actual_control_rows", "identity_item_mean")
            }
        ),
        flush=True,
    )
    if summary["status"] != "diagnostic_complete":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
