"""Reject-only, exact-media manual evidence; never a substitute for provider history."""

from __future__ import annotations

import json
import re
from pathlib import Path

from .client import sha256

VERSION = "manual-candidate-veto-v1"


class ManualVetoError(ValueError):
    """Local manual evidence needs repair; a provider re-review cannot repair it."""


def path_for(root: Path, item: dict, identity: dict) -> Path:
    video_hash = identity["video_sha256"]
    if not re.fullmatch(r"[a-f0-9]{64}", video_hash):
        raise ValueError("Manual veto requires a valid exact candidate SHA")
    return (
        root
        / "manual-review-vetoes"
        / item["family"]
        / item["sample"]
        / f"seed-{identity['seed']}"
        / f"{video_hash}.json"
    )


def evidence_path(root: Path, relative: str) -> Path:
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("Manual veto evidence escapes the campaign root")
    return path


def evaluate(root: Path, item: dict, identity: dict, reference_sha256: str) -> dict:
    """Validate every applicable proof pin before allowing a veto into derived decisions."""
    try:
        return _evaluate(root, item, identity, reference_sha256)
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        raise ManualVetoError(str(exc)) from exc


def _evaluate(root: Path, item: dict, identity: dict, reference_sha256: str) -> dict:
    path = path_for(root, item, identity)
    result = {
        "version": VERSION,
        "status": "absent",
        "veto_file": str(path.relative_to(root)),
        "veto_sha256": None,
        "evidence": [],
        "issues": [],
        "quality_certified": False,
        "scope": "An exact-media manual rejection only; no positive acceptance authority",
    }
    if not path.exists():
        return result
    value = json.loads(path.read_text())
    if value.get("version") != VERSION or value.get("disposition") != "reject":
        raise ValueError("Manual evidence supports only the versioned reject disposition")
    if any(
        value.get(key) != expected
        for key, expected in (
            ("family", item["family"]),
            ("sample", item["sample"]),
            ("seed", identity["seed"]),
            ("video_sha256", identity["video_sha256"]),
        )
    ):
        raise ValueError("Manual veto identity does not match its exact candidate path")
    for key in ("source_native_sha256", "reference_sha256", "video_sha256"):
        if not isinstance(value.get(key), str) or not re.fullmatch(r"[a-f0-9]{64}", value[key]):
            raise ValueError("Manual veto must pin exact source, reference and video hashes")
    if not value.get("reviewer") or not value.get("observed_at_utc"):
        raise ValueError("Manual veto requires explicit reviewer and observation provenance")
    result["veto_sha256"] = sha256(path)
    if value["source_native_sha256"] != item.get("source_sha256") or (
        value["reference_sha256"] != reference_sha256
    ):
        result.update(status="not_applicable", reason="Source or natural reference changed")
        return result
    source = root / "source" / item["source_prefix"] / "ground_truth.mp4"
    if sha256(source) != value["source_native_sha256"]:
        raise ValueError("Manual veto native source pin changed")
    issues = value.get("issues")
    if not isinstance(issues, list) or not issues:
        raise ValueError("A manual veto needs at least one concrete major or critical defect")
    for issue in issues:
        if issue.get("severity") not in {"major", "critical"} or not issue.get("observation"):
            raise ValueError("Manual veto issues must describe major or critical defects")
        if not (0 <= issue["start_s"] <= issue["end_s"]):
            raise ValueError("Manual veto evidence interval is invalid")
    evidence = value.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        raise ValueError("Manual veto requires immutable supporting evidence")
    for proof in evidence:
        actual = evidence_path(root, proof["path"])
        if not actual.is_file() or sha256(actual) != proof["sha256"]:
            raise ValueError("Manual veto supporting evidence changed or is missing")
    result.update(
        status="applied",
        evidence=evidence,
        issues=issues,
        reviewer=value["reviewer"],
        observed_at_utc=value["observed_at_utc"],
        source_native_sha256=value["source_native_sha256"],
        reference_sha256=value["reference_sha256"],
        video_sha256=value["video_sha256"],
    )
    return result


def dependency_pins(evaluation: dict) -> dict:
    return {
        "manual_veto_sha256": evaluation["veto_sha256"],
        "manual_veto_status": evaluation["status"],
        "manual_veto_evidence_sha256": {
            proof["path"]: proof["sha256"] for proof in evaluation["evidence"]
        },
        "manual_veto_implementation_sha256": sha256(Path(__file__)),
    }
