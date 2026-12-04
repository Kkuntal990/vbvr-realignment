"""Inventory completed generations without selecting a best seed or prompt."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from think_gen.verification.core import digest, write_json

FAMILIES = {
    "G-12": "Robot collection",
    "G-21": "Occlusion",
    "G-22": "Left/right selection",
    "O-15": "Bouncing ball",
    "O-17": "Color mixing",
    "O-18": "Refraction",
    "O-24": "Domino-chain interruption",
    "O-32": "Rolling ball",
    "O-39": "Maze navigation",
    "O-45": "Sequence completion",
    "O-55": "Camera orbit",
    "O-62": "Vertical motion",
}


def read(path: Path) -> dict:
    """Read an optional JSON sidecar."""
    return json.loads(path.read_text()) if path.is_file() else {}


def flatten(parts: list[dict]) -> list[dict]:
    """Normalize SDK envelopes without changing media roles."""
    result = []
    for part in parts:
        if part.get("type") == "user_input":
            result.extend(flatten(part["content"]))
        else:
            result.append(part)
    return result


def fingerprint(value: object) -> str:
    """Hash structured provenance."""
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def source_for(base: Path, family: str) -> Path:
    """Use original abstract references, including for second-pass video edits."""
    omni = base.parent / "vbvr-natural-omni-v2v-codex/outputs"
    candidates = [base / f"outputs/natural-omni/abstract/{family}/00/abstract/ground_truth.mp4"]
    for run in [
        "natural-omni-new-families-v1",
        "natural-omni-five-families-two-seeds",
        "natural-omni-detailed",
    ]:
        candidates.append(omni / run / "inputs" / family / "source.mp4")
    return next(p.resolve() for p in candidates if p.is_file())


def classify(run: str, arm: str, parts: list[dict]) -> tuple[str, str]:
    """Assign input pipeline and recipe from saved experimental interventions."""
    short = run.removeprefix("natural-omni-")
    if "natural-selector" in short:
        return "second_pass_natural_subject", "Second pass: natural selector replacement"
    if "creative-variants" in short:
        return "natural_frame_abstract_video", "Creative full-scene reference + abstract video"
    if short == "new-families-v2":
        return (
            "natural_frame_abstract_video",
            "Context-rich natural reference + abstract video (v2)",
        )
    if short == "new-families-v1":
        return (
            "natural_frame_abstract_video",
            "Natural reference + abstract video (new families v1)",
        )
    if short == "five-families-two-seeds":
        text = "\n".join(p.get("text", "") for p in parts)
        if "ABSTRACT GEOMETRY REFERENCE" in text:
            return "abstract_frame_abstract_video", "Direct naturalization: abstract frame + video"
        return (
            "natural_frame_abstract_video",
            "Reused natural reference + abstract video (two seeds)",
        )
    if short == "groundtruth":
        return "composited_video_polish", "Composited natural draft + Omni polish"
    if short == "smoke":
        return {
            "A": ("natural_frame_abstract_video", "Edited reference + abstract video (smoke A)"),
            "C": ("natural_frame_rendered_video", "Edited reference + rendered video (smoke C)"),
            "C0": ("rendered_video_only", "Rendered video only (smoke C0)"),
        }[arm]
    if short == "role-probe":
        return "natural_frame_abstract_video", f"Natural first-frame role probe: {arm}"
    if "robot-home" in short:
        pipeline = {
            "first_last": "natural_endpoints_only",
            "first_frame_only": "natural_first_frame_only",
            "first_frame_motion_reference": "natural_frame_motion_reference",
            "video_only": "abstract_video_only",
            "abstract_reference": "abstract_frame_abstract_video",
            "natural_reference": "natural_frame_abstract_video",
        }.get(arm, "natural_endpoints_only" if short == "robot-home-v8" else "unclassified")
        return pipeline, f"{short.replace('-', ' ').title()} / {arm.replace('_', ' ')}"
    if short in {"detailed", "whole-scene"}:
        pipeline = (
            "abstract_frame_abstract_video"
            if arm == "abstract_reference"
            else "natural_frame_abstract_video"
        )
        return pipeline, f"{short.replace('-', ' ').title()} / {arm.replace('_', ' ')}"
    raise ValueError(f"Unclassified generation recipe: {run}/{arm}")


def inventory(base: Path, output: Path) -> dict:
    """Freeze all saved Omni outputs and their source/conditioning provenance."""
    base = base.resolve()
    omni = base.parent / "vbvr-natural-omni-v2v-codex/outputs"
    legacy = base / "outputs/natural-omni/omni_steps"
    gallery = read(base / "outputs/omni-week-gallery/manifest.json")
    gallery_by_sha = {i["sha256"]: i for i in gallery.get("items", [])}
    media_index: dict[str, list[str]] = {}
    # Index inputs, copies, and original outputs by bytes; copied files are not new attempts.
    indexed_paths = set()
    for root in [omni, base / "outputs/natural-omni"]:
        for path in root.rglob("*"):
            if path.suffix.lower() not in {".mp4", ".png", ".jpg"} or not path.is_file():
                continue
            resolved = str(path.resolve())
            if resolved in indexed_paths:
                continue
            indexed_paths.add(resolved)
            media_index.setdefault(digest(path), []).append(resolved)

    items = []
    missing = []
    seen_raw = set()
    for request_path in sorted(omni.rglob("request.json")):
        request = read(request_path)
        if "omni" not in request.get("model", "").lower():
            continue
        video = request_path.parent / "raw.mp4"
        response = read(request_path.parent / "response.json")
        if not video.is_file():
            missing.append(
                {
                    "request": str(request_path.resolve()),
                    "model": request["model"],
                    "status": response.get("status", "No completed video file"),
                }
            )
            continue
        seen_raw.add(str(video.resolve()))
        relative = request_path.relative_to(omni)
        run = omni / relative.parts[0]
        run_manifest = read(run / "manifest.json")
        family = next((p for p in relative.parts if p in FAMILIES), None)
        if family is None:
            family = "G-12" if "robot-home" in run.name else "O-17"
        parts = flatten(request["input"])
        middle = list(relative.parts[1:-1])
        if middle[-1].startswith("attempt-"):
            attempt = int(middle.pop().split("-")[-1])
        else:
            attempt = 1
        if middle and middle[0] in {"videos", "polished"}:
            middle.pop(0)
        if middle and middle[0] == family:
            middle.pop(0)
        if middle and middle[-1].isdigit():
            middle.pop()
        arm = "/".join(middle) or "polished"
        pipeline, recipe = classify(run.name, arm, parts)
        original_source = source_for(base, family)
        reference = original_source
        scope = "full_sequence"
        if run.name == "natural-omni-robot-home-v8":
            reference = run / run_manifest["diagnostic_reference"]["path"]
            scope = "first_leg_diagnostic"
        elif run.name == "natural-omni-robot-home-v7":
            reference = run / "inputs/G-12/motion-0-to-3s.mp4"
            scope = "three_second_motion_diagnostic"
        config = json.loads(json.dumps(request.get("generation_config", {})))
        seed = config.pop("seed", None)
        normalized = {
            "model": request["model"],
            "input": parts,
            "config": config,
            "response_format": request.get("response_format"),
        }
        sha = digest(video)
        conditioning = [
            {
                **{k: v for k, v in p.items() if k != "data"},
                "local_paths": media_index.get(p.get("sha256", ""), []),
            }
            for p in parts
            if p.get("type") in {"video", "image"}
        ]
        items.append(
            {
                "id": "omni-" + fingerprint(str(request_path.resolve()))[:12],
                "family": family,
                "video": str(video.resolve()),
                "sha256": sha,
                "run": run.name,
                "arm": arm,
                "attempt": attempt,
                "seed": seed,
                "model": request["model"],
                "pipeline": pipeline,
                "recipe": recipe,
                "request": str(request_path.resolve()),
                "request_sha256": digest(request_path),
                "configuration_group": fingerprint(normalized),
                "generation_config": config,
                "conditioning": conditioning,
                "scope": scope,
                "image_backend": run_manifest.get(
                    "image_model", run_manifest.get("image_method", "Not recorded in manifest")
                ),
                "reference": str(reference.resolve()),
                "reference_sha256": digest(reference),
                "original_reference": str(original_source),
                "original_reference_sha256": digest(original_source),
                "kind": "original_generation",
                "gallery_id": gallery_by_sha.get(sha, {}).get("id"),
                "timestamp": response.get("started_at_utc"),
            }
        )
    orphans = [
        str(p.resolve())
        for p in omni.rglob("raw.mp4")
        if "natural-veo" not in str(p) and str(p.resolve()) not in seen_raw
    ]
    if orphans:
        raise ValueError(f"Unclassified raw outputs require inspection: {orphans}")

    for video in sorted(legacy.rglob("*.mp4")):
        if "_work" in str(video) or not (
            video.name.startswith("omni") or re.match(r"V[1-4]_", video.name)
        ):
            continue
        family = next(p for p in video.parts if p in FAMILIES)
        sha = digest(video)
        historical = gallery_by_sha.get(sha, {})
        name = video.stem
        if "enforced" in name:
            pipeline, recipe = "local_correction", "Omni output + local compositing correction"
        elif "polish" in name:
            pipeline, recipe = (
                "composited_video_polish",
                "Legacy composited natural guide + Omni polish",
            )
        elif "keyframes" in name:
            pipeline, recipe = (
                "multiple_keyframes",
                "Six natural reference keyframes + abstract guide",
            )
        elif name == "V1_from_additive_guide":
            pipeline, recipe = "altered_guide", "Additive-color guide + natural first frame"
        elif name == "V2_from_abstract_clip":
            pipeline, recipe = (
                "natural_frame_abstract_video",
                "Legacy abstract guide + natural first frame",
            )
        elif name == "V4_one_plate_hold":
            pipeline, recipe = (
                "natural_frame_abstract_video",
                "Legacy abstract guide + first frame + ending hold",
            )
        else:
            pipeline, recipe = (
                "video_with_endpoints",
                "Abstract guide + two natural endpoint references",
            )
        reference = source_for(base, family)
        items.append(
            {
                "id": "legacy-" + fingerprint(str(video.resolve()))[:12],
                "family": family,
                "video": str(video.resolve()),
                "sha256": sha,
                "run": "legacy-omni-steps",
                "arm": video.parent.name,
                "attempt": 1,
                "seed": None,
                "model": historical.get("model", "Omni; exact legacy model unknown"),
                "pipeline": pipeline,
                "recipe": recipe,
                "request": None,
                "configuration_group": fingerprint(str(video.resolve())),
                "conditioning": [],
                "scope": "full_sequence",
                "reference": str(reference),
                "reference_sha256": digest(reference),
                "original_reference": str(reference),
                "original_reference_sha256": digest(reference),
                "kind": "local_derivative" if "enforced" in name else "original_generation",
                "gallery_id": historical.get("id"),
                "timestamp": None,
                "provenance_note": (
                    "Legacy sidecars and method filename; full API request unavailable"
                ),
            }
        )
    items.sort(key=lambda i: (i["family"], i["recipe"], i["run"], i["id"]))
    assert len({i["id"] for i in items}) == len(items)
    archive_hashes = {i["sha256"] for i in items}
    uncovered_gallery = [
        i["id"] for i in gallery.get("items", []) if i["sha256"] not in archive_hashes
    ]
    if uncovered_gallery:
        raise ValueError(f"Gallery outputs absent from archive: {uncovered_gallery}")
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "scope": (
            "All completed saved Omni generations in the dedicated checkout and legacy steps; "
            "no date window, best-seed selection, or prompt filtering."
        ),
        "roots": [str(omni.resolve()), str(legacy.resolve())],
        "items": items,
        "requests_without_video": missing,
        "counts": {
            "total_outputs": len(items),
            "unique_video_bytes": len(archive_hashes),
            "by_family": dict(Counter(i["family"] for i in items)),
            "by_pipeline": dict(Counter(i["pipeline"] for i in items)),
            "by_scope": dict(Counter(i["scope"] for i in items)),
            "by_kind": dict(Counter(i["kind"] for i in items)),
        },
        "exclusions": (
            "Veo outputs, source/guide videos, image generations, delivery/gallery duplicates, "
            "and requests with no completed video are not generated Omni video samples. "
            "Failed requests are retained separately."
        ),
    }
    write_json(output / "manifest.json", manifest)
    write_json(output / "media-index.json", media_index)
    return manifest
