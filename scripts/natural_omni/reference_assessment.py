"""Combine retained Google image reviews with an optional measured geometry veto."""

from __future__ import annotations

from pathlib import Path

from .benchmark_pipeline import read, sample
from .client import sha256, write_json


def assessment(root: Path, directory: Path, item: dict | None = None) -> dict:
    raw = directory / "raw.txt"
    response = read(directory / "response.json")
    if response.get("status") != "completed" or sha256(raw) != response["output_sha256"]:
        raise ValueError("Image assessment requires an unchanged completed provider review")
    original = read(raw)
    policy = root / "reference-geometry-policy.json"
    if not policy.exists() or not read(policy).get("enabled"):
        return original
    if item is None:
        _, family, number, _ = directory.relative_to(root).parts
        _, item = sample(root, family, number)
    evidence = read(directory / "evidence.json")
    reference = root / evidence["image_attempt"] / "reference.png"
    if sha256(reference) != evidence["reference_sha256"]:
        raise ValueError("Image review no longer matches the reference")
    dependencies = {
        "raw_review_sha256": sha256(raw),
        "source_sha256": item["source_sha256"],
        "reference_sha256": evidence["reference_sha256"],
        "policy_sha256": sha256(policy),
    }
    dest = directory / "assessment-with-geometry.json"
    audit_path = directory / "reference-geometry.json"
    if dest.exists() and audit_path.exists():
        cached = read(dest)
        if cached["inputs"] == dependencies and cached["geometry_sha256"] == sha256(audit_path):
            return cached["assessment"]
    from .reference_geometry import measure

    native = root / "source" / item["source_prefix"] / "ground_truth.mp4"
    measured = measure(native, reference, item, reference_sha256=evidence["reference_sha256"])
    write_json(audit_path, measured)
    combined = dict(original)
    veto = measured["status"] == "fail" or (
        measured["status"] == "abstain" and measured.get("source_eligible") is True
    )
    if veto:
        combined["usable"] = False
        combined["final_state_matches"] = False
        combined["fidelity"] = min(combined["fidelity"], 1 if measured["status"] == "fail" else 2)
        combined["correction"] = measured.get("correction") or (
            "Match the source's projected object centers, silhouettes and dimensions exactly. "
            "Use an overhead view of the task surface; keep background details in unused "
            "source space without moving or resizing task objects."
        )
        combined["observations"] += (
            " Measured geometry gate: " + str(measured.get("reason", measured["status"]))
        )
    write_json(dest, {
        "inputs": dependencies,
        "geometry_sha256": sha256(audit_path),
        "geometry_status": measured["status"],
        "geometry_veto": veto,
        "provider_review_retained": "raw.txt",
        "assessment": combined,
        "quality_certified": False,
    })
    return combined
