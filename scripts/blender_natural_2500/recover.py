#!/usr/bin/env python3
"""Repair campaign source recovery without changing prior states or acceptance thresholds.

Run on a CPU namespace pod, with the original bench500 extractor available. The repair
retains unsimplified integer-pixel contours (poly_eps=0) and correctly rasterizes nested
foreground islands using the contours' even/odd topology. The original rasterizer fills
all outer contours, then erases every hole, unintentionally erasing a second ring inside
the first ring's hole. Neither change edits source motion or the .93 mean/.85 minimum bar.

Strict round-trip fidelity is reported separately from actor semantics. A colour-component
track is not necessarily one physical object, particularly for O-23 and G-194.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import dataclasses
import hashlib
import importlib
import json
import shutil
import sys
import tempfile
import time
import traceback
import uuid
from pathlib import Path
from typing import Any

VERSION = "lossless-contours-nested-islands-v1"
HISTORICAL_FAILURES = [
    "O-37/00000",
    "O-13/00002",
    "O-23/00003",
    "O-23/00004",
    "O-25/00001",
    "G-194/00001",
    "G-194/00002",
    "O-14/00003",
    "O-32/00004",
    "O-2/00000",
    "O-23/00001",
    "O-23/00000",
    "O-25/00004",
    "O-23/00002",
    "O-33/00003",
    "O-37/00003",
    "O-19/00002",
    "O-32/00002",
    "O-19/00000",
    "O-32/00000",
]
MIN_IOU = 0.85
MEAN_IOU = 0.93


def strict_pass(state: dict[str, Any]) -> bool:
    """Require a measured original-threshold pass, never a substituted verdict."""
    rt = state.get("roundtrip", {})
    return (
        rt.get("pass") is True
        and float(rt.get("min_iou", 0)) >= MIN_IOU
        and float(rt.get("mean_iou", 0)) >= MEAN_IOU
    )


def rasterize_nested(
    shape: tuple[int, int],
    outers: Any,
    holes: Any,
    offset: tuple[int, int] = (0, 0),
) -> Any:
    """Preserve nested foreground islands with one even/odd contour fill operation."""
    import cv2
    import numpy as np

    mask = np.zeros(shape, np.uint8)
    shift = np.asarray(offset)
    polygons = [
        (np.asarray(p) - shift).astype(np.int32).reshape(-1, 1, 2)
        for p in [*outers, *holes]
        if len(p)
    ]
    if polygons:
        cv2.fillPoly(mask, polygons, 1)
        cv2.polylines(mask, polygons, True, 1)
    return mask.astype(bool)


def identity_report(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """Measure numerical track preservation, separate from physical object identity."""
    import numpy as np

    old = {t["id"]: t for t in before["tracks"]}
    new = {t["id"]: t for t in after["tracks"]}
    changed = []
    maximum = 0.0
    compared = 0
    for key in sorted(old.keys() & new.keys()):
        a = {f["f"]: f for f in old[key]["frames"]}
        b = {f["f"]: f for f in new[key]["frames"]}
        reasons = []
        if a.keys() != b.keys():
            reasons.append("visible frame indices changed")
        for f in a.keys() & b.keys():
            delta = float(np.hypot(a[f]["cx"] - b[f]["cx"], a[f]["cy"] - b[f]["cy"]))
            maximum = max(maximum, delta)
            compared += 1
            if delta > 1.0 and "centroid differs by over 1px" not in reasons:
                reasons.append("centroid differs by over 1px")
        if reasons:
            changed.append({"track": key, "reasons": reasons})
    return {
        "old_tracks": len(old),
        "new_tracks": len(new),
        "compared_frame_centres": compared,
        "max_centroid_difference_px": round(maximum, 5),
        "changed_tracks": changed,
        "removed_track_ids": sorted(old.keys() - new.keys()),
        "added_track_ids": sorted(new.keys() - old.keys()),
        "unchanged_track_motion": old.keys() == new.keys() and not changed,
        "semantic_actor_identity": "not certified by colour-component tracks",
    }


def find_clip(state: dict[str, Any], bench: Path) -> Path:
    """Resolve the original benchmark clip without trusting old local-path provenance."""
    original = Path(state["source"])
    if original.is_file() and bench in original.parents:
        return original
    paths = list(bench.glob(f"*/{state['family']}_*/{state['sample']}/ground_truth.mp4"))
    if len(paths) != 1:
        raise RuntimeError(
            f"Expected one benchmark clip, got {len(paths)}: {state['family']}/{state['sample']}"
        )
    return paths[0]


def write_json(path: Path, data: Any) -> None:
    """Publish a complete JSON file atomically."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp-" + uuid.uuid4().hex)
    temporary.write_text(json.dumps(data, indent=2) + "\n")
    temporary.replace(path)


def repair_unit(task: tuple[str, dict[str, Any]]) -> dict[str, Any]:
    """Re-extract one clip on local scratch and publish only a strict-pass candidate."""
    unit, settings = task
    start = time.monotonic()
    record: dict[str, Any] = {"unit": unit, "repair_version": VERSION, "status": "error"}
    try:
        import cv2

        cv2.setNumThreads(1)
        sys.path.insert(0, settings["extractor_root"])
        extractor = importlib.import_module("extract_state")
        extractor.rasterise = rasterize_nested
        original = Path(settings["state_root"]) / unit / "state.json"
        raw = original.read_bytes()
        old = json.loads(raw)
        output = Path(settings["campaign_root"]) / "state" / unit
        original_sha = hashlib.sha256(raw).hexdigest()
        record.update(
            {
                "source_state": str(original),
                "source_state_sha256": original_sha,
                "before": old["roundtrip"],
                "output": str(output),
                "thresholds": {"mean_iou": MEAN_IOU, "min_iou": MIN_IOU},
            }
        )
        if settings["phase"] == "inspect":
            record.update(
                status="inspected",
                strict_pass=strict_pass(old),
                static_layers=len(old["static_layers"]),
                tracks=len(old["tracks"]),
            )
            return record
        if (output / "repair.json").is_file() and (output / "state.json").is_file():
            prior = json.loads((output / "repair.json").read_text())
            candidate = json.loads((output / "state.json").read_text())
            if (
                prior.get("repair_version") == VERSION
                and prior.get("source_state_sha256") == original_sha
                and strict_pass(candidate)
                and (output / "masks.npz").is_file()
            ):
                prior["status"] = "reused"
                return prior
            raise RuntimeError(f"An incompatible campaign state already exists: {output}")
        clip = find_clip(old, Path(settings["bench_root"]))
        with tempfile.TemporaryDirectory(prefix="recovery-", dir=settings["scratch"]) as tmp:
            work = Path(tmp)
            local_clip = work / "ground_truth.mp4"
            shutil.copyfile(clip, local_clip)
            source_sha = extractor.sha256_file(local_clip)
            if old.get("source_sha256") and old["source_sha256"] != source_sha:
                raise RuntimeError(
                    "Benchmark clip hash differs from original recovered state's source"
                )
            meta = {
                "family": old["family"],
                "sample": old["sample"],
                "split": old["split"],
                "source": str(clip),
                "source_sha256": source_sha,
            }
            profiles = [
                ("lossless_contours", {"poly_eps": 0.0}),
                ("retain_thin_features", {"poly_eps": 0.0, "flicker_max_px": 0}),
            ]
            record["attempts"] = []
            for profile, overrides in profiles:
                config = extractor.ExtractConfig(**overrides)
                candidate_dir = work / profile
                state = extractor.extract(
                    lambda: extractor.iter_video_frames(local_clip),
                    candidate_dir,
                    meta,
                    config,
                    fps=extractor.video_fps(local_clip),
                )
                record["attempts"].append({"profile": profile, "roundtrip": state["roundtrip"]})
                if strict_pass(state):
                    break
            identity = identity_report(old, state)
            record.update(
                after=state["roundtrip"],
                strict_pass=strict_pass(state),
                identity=identity,
                extractor_sha256=hashlib.sha256(Path(extractor.__file__).read_bytes()).hexdigest(),
                config=dataclasses.asdict(config),
                source_video_sha256=source_sha,
            )
            state["campaign_recovery"] = {
                "version": VERSION,
                "source_state_sha256": original_sha,
                "changes": [
                    "integer pixel contours retained without simplification",
                    "even/odd contour fill preserves nested foreground islands",
                ],
                "thresholds_changed": False,
                "track_identity": identity,
                "semantic_verification": "pending family-specific scene validation",
            }
            (candidate_dir / "state.json").write_text(json.dumps(state, separators=(",", ":")))
            record["seconds"] = round(time.monotonic() - start, 3)
            if strict_pass(state):
                record["status"] = "repaired"
                output.parent.mkdir(parents=True, exist_ok=True)
                temporary = output.with_name("." + output.name + ".repair-" + uuid.uuid4().hex)
                shutil.copytree(candidate_dir, temporary)
                (temporary / "repair.json").write_text(json.dumps(record, indent=2) + "\n")
                if output.exists():
                    raise RuntimeError(f"Refusing to replace existing campaign state: {output}")
                temporary.rename(output)
            else:
                record["status"] = "unresolved"
                diagnostic = Path(settings["campaign_root"]) / "recovery-diagnostics" / unit
                diagnostic.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(candidate_dir / "roundtrip.png", diagnostic / "roundtrip.png")
                (diagnostic / "state.json").write_text(json.dumps(state, separators=(",", ":")))
                shutil.copyfile(candidate_dir / "masks.npz", diagnostic / "masks.npz")
    except Exception as exc:
        record.update(
            status="error",
            error=f"{type(exc).__name__}: {exc}",
            traceback=traceback.format_exc(limit=4),
        )
    record["seconds"] = round(time.monotonic() - start, 3)
    return record


def report(rows: list[dict[str, Any]], expected: int, phase: str) -> dict[str, Any]:
    """Summarize measured fidelity without claiming physical actor correctness."""
    from collections import Counter

    return {
        "schema": "blender-natural-2500-recovery/v1",
        "repair_version": VERSION,
        "phase": phase,
        "expected": expected,
        "reported": len(rows),
        "status_counts": dict(Counter(row["status"] for row in rows)),
        "strict_passes": sum(row.get("strict_pass", False) for row in rows),
        "semantic_actor_certification": False,
        "note": (
            "Round-trip fidelity and recovered component motion are measured; physical actor "
            "grouping requires family-specific validation."
        ),
        "samples": sorted(rows, key=lambda row: row["unit"]),
    }


def main() -> int:
    """CPU repair CLI; any unresolved candidate exits nonzero with evidence retained."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=["inspect", "repair"], default="repair")
    parser.add_argument(
        "--campaign-root", type=Path, default=Path("/outputs/blender-natural-2500-20260917")
    )
    parser.add_argument("--state-root", type=Path, default=Path("/outputs/bench500-blender/state"))
    parser.add_argument("--bench-root", type=Path, default=Path("/outputs/vbvr-bench"))
    parser.add_argument("--extractor-root", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, default=Path("/tmp/bn2500-recovery-work"))
    parser.add_argument("--units", help="Comma-separated FAMILY/SAMPLE identifiers")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if not str(args.campaign_root).startswith("/outputs/blender-natural-2500-"):
        raise ValueError("Repaired states must use an isolated campaign root")
    if args.campaign_root.resolve() in [args.state_root.resolve(), args.bench_root.resolve()]:
        raise ValueError("Campaign output overlaps original input")
    if not 1 <= args.workers <= 4:
        raise ValueError("Use 1-4 CPU recovery workers")
    units = sorted(set(args.units.split(",") if args.units else HISTORICAL_FAILURES))
    import re

    if any(not re.fullmatch(r"[GO]-\d+/\d{5}", unit) for unit in units):
        raise ValueError("Invalid sample identifier")
    args.scratch.mkdir(parents=True, exist_ok=True)
    settings = {k: str(v) if isinstance(v, Path) else v for k, v in vars(args).items()}
    out = args.report or args.campaign_root / "planning/recovery-report.json"
    rows = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=args.workers) as pool:
        pending = [pool.submit(repair_unit, (unit, settings)) for unit in units]
        for future in concurrent.futures.as_completed(pending):
            row = future.result()
            rows.append(row)
            write_json(out, report(rows, len(units), args.phase))
            print(
                json.dumps(
                    {
                        k: row.get(k)
                        for k in ["unit", "status", "before", "after", "seconds", "error"]
                    }
                ),
                flush=True,
            )
    return int(any(row["status"] in {"unresolved", "error"} for row in rows))


if __name__ == "__main__":
    sys.exit(main())
