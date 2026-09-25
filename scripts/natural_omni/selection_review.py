"""Independent, source-grounded specialist review and conservative best-of-five selection.

No network work happens at import or during discovery. The explicit ``worker`` CLI
submits at most one Google review request, so a controller can bound and resume it.
"""

from __future__ import annotations

import argparse
import base64
import copy
import fcntl
import hashlib
import io
import json
import math
import subprocess
from pathlib import Path

import cv2
from PIL import Image, ImageDraw, ImageOps

from . import annotation_geometry, manual_veto
from .benchmark_pipeline import read, sample, snapshot
from .client import generate, media, sha256, write_json
from .smoke import probe

DEFAULT_ROOT = Path("outputs/natural-omni-500x5-v1")
VERSION = "fidelity-specialist-v2"
SAMPLING_FPS = 8.0
MAX_INLINE_BYTES = 19_000_000
DIMENSIONS = (
    "opening",
    "count_identity",
    "geometry",
    "trajectory_timing",
    "interactions",
    "ending",
    "camera",
    "reference_consistency",
    "realism",
)
PHASES = ("opening", "intermediate", "ending")
OUTCOMES = ("pass", "fail", "uncertain")


def object_schema(properties: dict) -> dict:
    return {"type": "object", "properties": properties, "required": list(properties)}


STRING = {"type": "string"}
NUMBER = {"type": "number"}
STRINGS = {"type": "array", "items": STRING}
INVENTORY_OBJECT_SCHEMA = object_schema(
    {
        "id": STRING,
        "kind": STRING,
        "appearance": STRING,
        "marking": STRING,
        "center_x": NUMBER,
        "center_y": NUMBER,
        "uncertain": {"type": "boolean"},
    }
)
INVENTORY_SCHEMA = object_schema(
    {
        "opening_objects": {"type": "array", "items": INVENTORY_OBJECT_SCHEMA},
        "ending_objects": {"type": "array", "items": INVENTORY_OBJECT_SCHEMA},
        "granularity": STRING,
        "complete": {"type": "boolean"},
        "uncertainties": STRINGS,
    }
)
CONSTRAINT_SCHEMA = object_schema(
    {
        "id": STRING,
        "phase": {"type": "string", "enum": list(PHASES)},
        "start_s": NUMBER,
        "end_s": NUMBER,
        "expected": STRING,
        "critical": {"type": "boolean"},
        "confidence": NUMBER,
        "uncertainty": STRING,
    }
)
SOURCE_SCHEMA = object_schema(
    {
        "opening": STRING,
        "objects": STRING,
        "camera": STRING,
        "final_state": STRING,
        "inventory": INVENTORY_SCHEMA,
        "constraints": {"type": "array", "items": CONSTRAINT_SCHEMA},
        "uncertainties": STRINGS,
        "sufficient_evidence": {"type": "boolean"},
    }
)
CHECK_SCHEMA = object_schema(
    {
        "constraint_id": STRING,
        "outcome": {"type": "string", "enum": list(OUTCOMES)},
        "source_start_s": NUMBER,
        "source_end_s": NUMBER,
        "candidate_start_s": NUMBER,
        "candidate_end_s": NUMBER,
        "observation": STRING,
    }
)
ISSUE_SCHEMA = object_schema(
    {
        "severity": {"type": "string", "enum": ["critical", "major", "minor"]},
        "start_s": NUMBER,
        "end_s": NUMBER,
        "observation": STRING,
    }
)
REVIEW_SCHEMA = object_schema(
    {
        "candidate_id": STRING,
        "inventory_comparison": object_schema(
            {
                "outcome": {"type": "string", "enum": list(OUTCOMES)},
                "opening_correspondence": STRING,
                "ending_correspondence": STRING,
            }
        ),
        "checks": {"type": "array", "items": CHECK_SCHEMA},
        "scores": object_schema({name: {"type": "integer"} for name in DIMENSIONS}),
        "issues": {"type": "array", "items": ISSUE_SCHEMA},
        "critical_evidence_uncertain": {"type": "boolean"},
        "uncertainties": STRINGS,
        "summary": STRING,
    }
)
COMPARISON_ENTRY_SCHEMA = object_schema(
    {
        "candidate_id": STRING,
        "issues": {"type": "array", "items": ISSUE_SCHEMA},
        "critical_evidence_uncertain": {"type": "boolean"},
        "reason": STRING,
    }
)
COMPARISON_SCHEMA = object_schema(
    {
        "ranking": STRINGS,
        "candidates": {"type": "array", "items": COMPARISON_ENTRY_SCHEMA},
        "reason": STRING,
        "source_contract_corrections": STRINGS,
    }
)


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def pinned(root: Path, relative: str, expected: str | None = None) -> Path:
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("Evidence path escapes run root")
    if not path.is_file() or (expected and sha256(path) != expected):
        raise ValueError(f"Missing or changed pinned evidence: {path}")
    return path


def completed(parent: Path) -> Path | None:
    for response_path in sorted(parent.glob("attempt-*/response.json"), reverse=True):
        if (response_path.parent / "superseded.json").exists():
            continue
        response = read(response_path)
        if response.get("status") != "completed":
            continue
        raw = response_path.parent / ("raw.mp4" if response.get("kind") == "video" else "raw.txt")
        if not raw.exists() or sha256(raw) != response.get("output_sha256"):
            raise ValueError(f"Changed completed artifact: {raw}")
        return response_path.parent
    return None


def candidate_directory(root: Path, family: str, number: str, seed: int) -> Path | None:
    return completed(root / "videos" / family / number / f"seed-{seed}")


def review_parent(root: Path, family: str, number: str, stage: str, seed=None) -> Path:
    label = {"source-contract": "source", "comparison": "comparison"}.get(stage)
    if stage == "candidate":
        if seed is None:
            raise ValueError("Candidate review requires a seed")
        label = f"seed-{seed}"
    if stage == "inventory":
        if seed is None:
            raise ValueError("Independent inventory requires a seed")
        label = f"inventory-seed-{seed}"
    if label is None:
        raise ValueError(f"Unknown review stage: {stage}")
    return root / "specialist-reviews" / family / number / label


def natural_reference(root: Path, family: str, number: str) -> Path:
    selection = read(root / "selections" / family / f"{number}.json")
    return pinned(
        root, selection["image_attempt"] + "/reference.png", selection["reference_sha256"]
    )


def blind_mapping(root: Path, family: str, number: str, manifest: dict, item: dict) -> dict:
    """Persist an order independent of manifest seed order and generation completion order."""
    seeds = manifest["seeds"]
    if len(seeds) != 5 or len(set(seeds)) != 5:
        raise ValueError("Best-of-five review requires exactly five distinct manifest seeds")
    ordered = sorted(seeds, key=lambda seed: digest([VERSION, item["padded_sha256"], seed]))
    mapping = {f"C{i + 1}": seed for i, seed in enumerate(ordered)}
    path = root / "specialist-reviews" / family / number / "blind-mapping.json"
    value = {"version": VERSION, "source_sha256": item["padded_sha256"], "candidates": mapping}
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if path.exists() and read(path) != value:
            raise ValueError("Blind mapping changed; use a new reviewer protocol/output root")
        if not path.exists():
            write_json(path, value)
    return mapping


def dense_evidence(video: Path, dest: Path, fps: float = SAMPLING_FPS) -> dict:
    """Full decode plus 8 FPS time-labelled sheets, without retiming any source media."""
    dest.mkdir(parents=True, exist_ok=True)
    with (dest / "dense.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return _dense_evidence_locked(video, dest, fps)


def _dense_evidence_locked(video: Path, dest: Path, fps: float) -> dict:
    qa = snapshot(video, dest / "qa")
    output = dest / "dense.json"
    if output.exists():
        cached = read(output)
        if cached["video_sha256"] != qa["sha256"] or cached["requested_fps"] != fps:
            raise ValueError("Dense review evidence changed")
        for artifact in cached["sheets"]:
            if sha256(dest / artifact["path"]) != artifact["sha256"]:
                raise ValueError("Dense evidence sheet changed")
        return cached
    native_fps = qa["stream"]["fps"]
    total = qa["decoded_frames"]
    rate = min(float(fps), native_fps)
    indices = sorted(
        {0, total - 1}
        | {
            min(total - 1, round(t * native_fps / rate))
            for t in range(math.ceil((total - 1) / native_fps * rate) + 1)
        }
    )
    selected = set(indices)
    cap = cv2.VideoCapture(str(video))
    frames = []
    for index in range(total):
        ok, frame = cap.read()
        if not ok:
            cap.release()
            raise ValueError("Dense review extraction could not decode every frame")
        if index in selected:
            image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            frames.append((index, ImageOps.contain(image, (320, 180))))
    cap.release()
    sheets = []
    for batch in range(0, len(frames), 24):
        rows = math.ceil(len(frames[batch : batch + 24]) / 4)
        canvas = Image.new("RGB", (1280, rows * 204), "#eeeae0")
        draw = ImageDraw.Draw(canvas)
        for i, (index, frame) in enumerate(frames[batch : batch + 24]):
            x, y = (i % 4) * 320, (i // 4) * 204
            draw.text((x + 3, y + 3), f"{index / native_fps:.3f}s frame {index}", fill="black")
            canvas.paste(ImageOps.contain(frame, (320, 180)), (x, y + 24))
        path = dest / f"dense-{batch // 24 + 1:02d}.jpg"
        canvas.save(path, quality=88)
        sheets.append({"path": path.name, "sha256": sha256(path)})
    result = {
        "video_sha256": qa["sha256"],
        "requested_fps": fps,
        "sampled_fps": rate,
        "native_fps": native_fps,
        "sampled_indices": indices,
        "sheets": sheets,
        "semantic_full_frame_verification": False,
    }
    write_json(output, result)
    return result


def video_parts(video: Path, dest: Path, label: str, include_sheets=True) -> tuple[list, dict]:
    dense = dense_evidence(video, dest)
    content = [
        {"type": "text", "text": label + ": full video followed by actual first/last frames."},
        media(video, "video") | {"processing": {"type": "static", "fps": dense["sampled_fps"]}},
        media(dest / "qa/first.png", "image"),
        media(dest / "qa/final.png", "image"),
    ]
    if include_sheets:
        content.append(
            {
                "type": "text",
                "text": label + ": dense time-labelled inspection sheets, chronological order.",
            }
        )
        content += [
            media(dest / entry["path"], "image") | {"mime_type": "image/jpeg"}
            for entry in dense["sheets"]
        ]
    return content, dense


def measurements(root: Path, family: str, number: str, item: dict) -> list[dict]:
    evidence = []
    for name in ("recovered-geometry.json", "measured-agent-track.json"):
        path = root / "inputs" / family / number / name
        if not path.exists():
            continue
        value = read(path)
        declared_source = value.get("source_sha256")
        if declared_source and declared_source not in {
            item.get("source_sha256"),
            item["padded_sha256"],
        }:
            raise ValueError("Source measurements belong to a different source")
        evidence.append(
            {
                "path": str(path.relative_to(root)),
                "sha256": sha256(path),
                "pinned_by_measurement": bool(declared_source),
                "data": value,
            }
        )
    return evidence


def source_prompt(item: dict, measured: list[dict]) -> str:
    return f"""You are an independent VBVR source-evidence specialist. Inspect the FULL abstract
ground-truth video, native-clock dense sheets and separately supplied ACTUAL first and last frames.
This is a measurement/observation task. No generated planning instructions or natural candidate
are supplied. Never infer what 'ought' to occur from the task name if it differs from visible video.
Original task text (context only): {item["source_prompt"]}
Duration: {item["stream"]["duration"]} seconds. All timestamps are decimal seconds on this clock.
Return the JSON. First enumerate inventory.opening_objects and ending_objects independently
from their respective ACTUAL frames: one item per visible task-bearing object, with stable IDs,
kind, appearance, marking and normalized full-frame center_x/y. Marks attached to an object are
properties, not extra objects. State the counting granularity. Do not guess occluded counts;
set complete=false or per-object uncertain=true when needed. Count ending objects independently.
Write 5-20 independently checkable constraints with unique IDs and
source intervals. Include opening, intermediate and ending phases even for a static selection task:
the initial unmarked state, selection/reveal timing and final selected target each matter.
Record exact visible count, object identities, initial position/size, trajectory waypoints/contact,
changes/occlusions, labels/answer identity, camera motion and final state. Mark task-defining ones
critical. Do not invent exact coordinates, hidden geometry or timing. Use confidence 0-1, state
uncertainty explicitly (empty string when resolved), and sufficient_evidence=false when core
behavior cannot be established. Include a critical constraint in each of the three phases.
Known failure traps: correct final position can hide wrong starting point or route; realistic
objects can enlarge from tiny opening disks; paper cannot disappear before footprint contact; count
must remain constant; curtain cloth is one sheet only if the source shows one; camera orbit is not
object deformation; target marks must select the actual source target. Preserve all native duration.
Supplemental measured source evidence (verify correspondence; do not treat unlabeled estimates as
ground truth): {json.dumps(measured)}
Dense sheets and requested sampling aid inspection, without proving every frame is understood.
"""


def validate_contract(contract: dict, duration: float) -> None:
    validate_inventory(contract["inventory"])
    constraints = contract["constraints"]
    if not 3 <= len(constraints) <= 30 or len({c["id"] for c in constraints}) != len(constraints):
        raise ValueError("Source contract needs 3-30 unique constraints")
    if set(PHASES) - {c["phase"] for c in constraints}:
        raise ValueError("Source contract must cover opening, intermediate and ending")
    if set(PHASES) - {c["phase"] for c in constraints if c["critical"]}:
        raise ValueError("Source contract requires critical constraints in every phase")
    for c in constraints:
        if not c["id"] or not c["expected"].strip() or c["phase"] not in PHASES:
            raise ValueError("Invalid source constraint")
        if not 0 <= c["start_s"] <= c["end_s"] <= duration + 0.05:
            raise ValueError("Source constraint timestamp outside full source clock")
        if not 0 <= c["confidence"] <= 1 or not isinstance(c["critical"], bool):
            raise ValueError("Invalid source constraint confidence/criticality")


def validate_candidate(
    review: dict, contract: dict, identifier: str, source_duration: float, candidate_duration: float
) -> None:
    if review["candidate_id"] != identifier:
        raise ValueError("Reviewer changed blind candidate ID")
    if review["inventory_comparison"]["outcome"] not in OUTCOMES:
        raise ValueError("Invalid independent inventory comparison")
    expected = {c["id"] for c in contract["constraints"]}
    observed = [c["constraint_id"] for c in review["checks"]]
    if set(observed) != expected or len(observed) != len(expected):
        raise ValueError("Reviewer must check every source constraint exactly once")
    if set(review["scores"]) != set(DIMENSIONS):
        raise ValueError("Reviewer omitted fidelity dimensions")
    if any(type(v) is not int or not 0 <= v <= 4 for v in review["scores"].values()):
        raise ValueError("Review scores must be integers from 0 through 4")
    for check in review["checks"]:
        if check["outcome"] not in OUTCOMES or not check["observation"].strip():
            raise ValueError("Invalid check outcome or missing observed evidence")
        for prefix, duration in (("source", source_duration), ("candidate", candidate_duration)):
            if not 0 <= check[prefix + "_start_s"] <= check[prefix + "_end_s"] <= duration + 0.1:
                raise ValueError("Review timestamp outside supplied clip")
    validate_issues(review["issues"], candidate_duration)


def validate_inventory(inventory: dict) -> None:
    if type(inventory["complete"]) is not bool or not inventory["granularity"].strip():
        raise ValueError("Inventory must report completeness and counting granularity")
    for phase in ("opening_objects", "ending_objects"):
        objects = inventory[phase]
        if len({obj["id"] for obj in objects}) != len(objects):
            raise ValueError("Inventory object IDs must be unique within each endpoint")
        for obj in objects:
            if not obj["id"] or not obj["kind"] or type(obj["uncertain"]) is not bool:
                raise ValueError("Inventory object requires identity, kind and uncertainty")
            if not (0 <= obj["center_x"] <= 1 and 0 <= obj["center_y"] <= 1):
                raise ValueError("Inventory normalized center outside full frame")


def red_annuli(path: Path) -> list[dict] | None:
    """Narrow observable marker detector, stable across three saturation thresholds."""
    frame = cv2.imread(str(path))
    if frame is None:
        raise ValueError("Unreadable marker-measurement image")
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    trials = []
    for saturation in (80, 100, 120):
        mask = cv2.inRange(hsv, (0, saturation, 70), (10, 255, 255))
        mask |= cv2.inRange(hsv, (170, saturation, 70), (180, 255, 255))
        contours, hierarchy = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        rings = []
        for i, contour in enumerate(contours):
            if hierarchy[0][i][3] != -1 or hierarchy[0][i][2] < 0:
                continue
            x, y, width, height = cv2.boundingRect(contour)
            area, perimeter = cv2.contourArea(contour), cv2.arcLength(contour, True)
            circularity = 4 * math.pi * area / perimeter**2 if perimeter else 0
            if min(width, height) >= 24 and 0.7 < width / height < 1.3 and circularity > 0.65:
                rings.append(
                    {"center": [x + width / 2, y + height / 2], "diameter": (width + height) / 2}
                )
        trials.append(sorted(rings, key=lambda r: tuple(r["center"])))
    if len({len(t) for t in trials}) != 1:
        return None
    if any(
        math.dist(a["center"], b["center"]) > 3 for a, b in zip(trials[0], trials[2], strict=True)
    ):
        return None
    return trials[1]


def marker_measurement(family: str, source_dir: Path, candidate_dir: Path) -> dict:
    """Veto only source-aligned extra red annuli; never assume all domains keep marker color."""
    result = {
        "method": "G-158 source-aligned red-annulus counter v1",
        "status": "abstained",
        "scope": "Full-resolution first/last red annuli only; not all object/motion accuracy",
        "issues": [],
    }
    if family != "G-158":
        return result | {"reason": "Family outside validated detector scope"}
    files = {
        "source_first": source_dir / "first.png",
        "source_final": source_dir / "final.png",
        "candidate_first": candidate_dir / "first.png",
        "candidate_final": candidate_dir / "final.png",
    }
    detections = {name: red_annuli(path) for name, path in files.items()}
    result.update(images={k: sha256(p) for k, p in files.items()}, detections=detections)
    if any(value is None for value in detections.values()):
        return result | {"reason": "Threshold-sensitive detections"}
    if detections["source_first"] or detections["candidate_first"]:
        return result | {"reason": "Initial red annuli make task/background attribution ambiguous"}
    source, candidate = detections["source_final"], detections["candidate_final"]
    if not source or len(candidate) < len(source):
        return result | {
            "reason": "Source or candidate marker correspondence unavailable; color may differ"
        }
    used = set()
    for expected in source:
        matches = [
            i
            for i, obj in enumerate(candidate)
            if i not in used
            and math.dist(expected["center"], obj["center"]) <= expected["diameter"] * 0.35
            and 0.7 <= obj["diameter"] / expected["diameter"] <= 1.3
        ]
        if len(matches) != 1:
            return result | {"reason": "Source markers lack unique geometric correspondence"}
        used.add(matches[0])
    typical = sorted(obj["diameter"] for obj in source)[len(source) // 2]
    xs, ys = zip(*(obj["center"] for obj in source), strict=True)
    for i, obj in enumerate(candidate):
        if i in used:
            continue
        x, y = obj["center"]
        if not (
            0.7 <= obj["diameter"] / typical <= 1.3
            and min(xs) - typical <= x <= max(xs) + typical
            and min(ys) - typical <= y <= max(ys) + typical
        ):
            return result | {"reason": "Extra annulus could be unrelated background or scale"}
    result.update(status="measured", source_count=len(source), candidate_count=len(candidate))
    if len(candidate) > len(source):
        result["issues"] = [
            {
                "severity": "critical",
                "observation": (
                    f"Source-aligned final red-annulus count is {len(candidate)} "
                    f"versus source {len(source)}; "
                    "additional task-sized markers appeared after the unmarked opening."
                ),
            }
        ]
    return result


def validate_issues(issues: list[dict], duration: float) -> None:
    for issue in issues:
        if (
            issue["severity"] not in ("critical", "major", "minor")
            or not issue["observation"].strip()
        ):
            raise ValueError("Invalid reviewer issue")
        if not 0 <= issue["start_s"] <= issue["end_s"] <= duration + 0.1:
            raise ValueError("Issue timestamp outside candidate clip")


def technical_verdict(source: dict, candidate: dict) -> dict:
    delta = candidate["stream"]["duration"] - source["stream"]["duration"]
    tolerance = max(0.1, 2 / candidate["stream"]["fps"])
    issues = []
    if not candidate.get("decode_passed"):
        issues.append({"severity": "critical", "observation": "Candidate failed full decode"})
    if delta < -tolerance:
        issues.append(
            {"severity": "critical", "observation": "Candidate omits source clock coverage"}
        )
    elif delta > tolerance:
        issues.append({"severity": "major", "observation": "Candidate extends the source clock"})
    return {
        "duration_error_s": delta,
        "duration_tolerance_s": tolerance,
        "decode_passed": candidate.get("decode_passed", False),
        "issues": issues,
        "semantic_accuracy_measured": False,
    }


def decision(review: dict, contract: dict, technical: dict, comparison: dict | None = None) -> dict:
    """Acceptance is code-enforced; a reviewer cannot override a known or unknown critical fact."""
    by_id = {c["id"]: c for c in contract["constraints"]}
    critical_failures, critical_unknowns, other_failures = [], [], []
    for check in review["checks"]:
        c = by_id[check["constraint_id"]]
        if c["critical"] and check["outcome"] == "fail":
            critical_failures.append(c["id"])
        elif c["critical"] and (
            check["outcome"] != "pass" or c["confidence"] < 0.8 or c["uncertainty"].strip()
        ):
            critical_unknowns.append(c["id"])
        elif check["outcome"] == "fail":
            other_failures.append(c["id"])
    issues = review["issues"] + technical["issues"] + (comparison or {}).get("issues", [])
    critical_failures += [i["observation"] for i in issues if i["severity"] == "critical"]
    major = [i["observation"] for i in issues if i["severity"] == "major"]
    if not contract["sufficient_evidence"]:
        critical_unknowns.append("Independent source contract is incomplete")
    if review["inventory_comparison"]["outcome"] == "fail":
        critical_failures.append("Independent opening/ending inventories do not correspond")
    elif review["inventory_comparison"]["outcome"] == "uncertain":
        critical_unknowns.append("Independent inventory correspondence is uncertain")
    for label, inventory in (
        ("source", contract["inventory"]),
        ("candidate", technical.get("independent_inventory")),
    ):
        if inventory is not None and (
            not inventory["complete"]
            or any(
                obj["uncertain"]
                for phase in ("opening_objects", "ending_objects")
                for obj in inventory[phase]
            )
        ):
            critical_unknowns.append(f"Independent {label} inventory is incomplete or uncertain")
    if review["critical_evidence_uncertain"]:
        critical_unknowns.append("Candidate specialist could not verify critical evidence")
    if (comparison or {}).get("critical_evidence_uncertain"):
        critical_unknowns.append("Comparison specialist could not verify critical evidence")
    scores = review["scores"]
    accepted = not (critical_failures or critical_unknowns or other_failures or major)
    accepted = accepted and all(v >= 3 for v in scores.values())
    return {
        "automated_acceptance": bool(accepted),
        "quality_certified": False,
        "critical_failures": critical_failures,
        "critical_uncertainties": critical_unknowns,
        "other_constraint_failures": other_failures,
        "major_failures": major,
        "fidelity_score": sum(scores[k] for k in DIMENSIONS if k != "realism") / 8,
        "realism_score": scores["realism"],
        "technical": technical,
    }


def _annotation_assessment(
    root: Path, item: dict, dest: Path, result: dict, contract: dict
) -> dict:
    """Derive a local veto without modifying any provider response or review evidence."""
    candidates = result["evidence"]["candidates"]
    if len(candidates) != 1:
        raise ValueError("A candidate geometry assessment requires exactly one candidate")
    candidate = next(iter(candidates.values()))
    identity = candidate["identity"]
    video = pinned(root, identity["video"], identity["video_sha256"])
    inputs = annotation_geometry.dependencies(root, item, video, dest / "review.json")
    manual = manual_veto.evaluate(root, item, identity, result["evidence"]["reference_sha256"])
    inputs.update(manual_veto.dependency_pins(manual))
    inputs["decision_implementation_sha256"] = sha256(Path(__file__))
    inputs["source_contract_assessment_sha256"] = digest(contract)
    measured_path = dest / "annotation-geometry.json"
    assessed_path = dest / "assessment-with-annotation-geometry.json"

    def technical_with_measurement(measured):
        technical = copy.deepcopy(candidate["technical"])
        technical["annotation_geometry"] = {
            "status": measured["status"],
            "confident": measured["confident"],
            "issues": measured["issues"],
            "measurement_artifact": str(measured_path.relative_to(root)),
            "measurement_sha256": sha256(measured_path),
            "policy_sha256": inputs["policy_sha256"],
            "scope": measured["scope"],
        }
        technical["issues"] += measured["issues"]
        technical["manual_veto"] = manual
        technical["issues"] += manual["issues"]
        return technical

    # Discovery, gallery reads and publication may overlap across processes.
    with (dest / ".annotation-geometry.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if assessed_path.exists() and measured_path.exists():
            cached = read(assessed_path)
            if cached.get("inputs") == inputs and cached.get("measurement_sha256") == sha256(
                measured_path
            ):
                measured = read(measured_path)
                expected = decision(
                    result["assessment"], contract, technical_with_measurement(measured)
                )
                if measured.get("inputs") == inputs and cached.get("decision") == expected:
                    return cached
        measured = annotation_geometry.measure(root, item, video)
        measured["inputs"] = inputs
        write_json(measured_path, measured)
        technical = technical_with_measurement(measured)
        value = {
            "version": annotation_geometry.VERSION,
            "inputs": inputs,
            "measurement_artifact": str(measured_path.relative_to(root)),
            "measurement_sha256": sha256(measured_path),
            "geometry_status": measured["status"],
            "geometry_veto": measured["status"] == "fail",
            "manual_veto_status": manual["status"],
            "provider_review_preserved": True,
            "decision": decision(result["assessment"], contract, technical),
        }
        write_json(assessed_path, value)
        return value


def effective_candidate_decision(
    root: Path, family: str, number: str, seed: int, review_dir: Path | None = None
) -> dict | None:
    """Current provider judgment plus pinned local vetoes; None when no current review."""
    current = latest_review(root, family, number, "candidate", seed)
    if current is None:
        return None
    if review_dir is not None and current.resolve() != review_dir.resolve():
        raise ValueError("Requested effective decision belongs to a stale candidate review")
    return read(current / "assessment-with-annotation-geometry.json")["decision"]


def _derived_selection_pins(root: Path, family: str, number: str, candidates: dict) -> dict:
    pins = {}
    for candidate in candidates.values():
        seed = candidate["identity"]["seed"]
        current = latest_review(root, family, number, "candidate", seed)
        if current is None:
            raise ValueError("Derived selection requires every current candidate review")
        path = current / "assessment-with-annotation-geometry.json"
        value = read(path)
        pins[str(seed)] = {
            "assessment": str(path.relative_to(root)),
            "assessment_sha256": sha256(path),
            "measurement_sha256": value["measurement_sha256"],
        }
    return {
        "policy_sha256": annotation_geometry.policy_identity()["policy_sha256"],
        "candidates": pins,
    }


def latest_review(root: Path, family: str, number: str, stage: str, seed=None) -> Path | None:
    """Only reusable evidence from the exact current source, reference and candidate versions."""
    _, item = sample(root, family, number)
    pinned(root, f"inputs/{family}/{number}/padded.mp4", item["padded_sha256"])
    parent = review_parent(root, family, number, stage, seed)
    for path in sorted(parent.glob("attempt-*/review.json"), reverse=True):
        response = path.parent / "response.json"
        if not response.exists() or read(response).get("status") != "completed":
            continue
        raw = path.parent / "raw.txt"
        if sha256(raw) != read(response).get("output_sha256"):
            raise ValueError("Completed review response changed")
        value = read(path)
        evidence = value["evidence"]
        if evidence["version"] != VERSION or evidence["source_sha256"] != item["padded_sha256"]:
            continue
        if evidence.get("source_prompt_sha256") != digest(item["source_prompt"]):
            continue
        if value["assessment"] != read(raw) or evidence != read(path.parent / "evidence.json"):
            raise ValueError("Normalized review no longer matches original response/evidence")
        if stage == "source-contract":
            current_measurements = measurements(root, family, number, item)
            if evidence.get("measurements") != current_measurements:
                continue
        if stage == "inventory":
            directory = candidate_directory(root, family, number, seed)
            if not directory or evidence["candidate_sha256"] != {
                str(seed): sha256(directory / "raw.mp4")
            }:
                continue
        elif stage != "source-contract":
            reference = natural_reference(root, family, number)
            contract = latest_review(root, family, number, "source-contract")
            if not contract or evidence["reference_sha256"] != sha256(reference):
                continue
            if evidence["source_contract_sha256"] != sha256(contract / "review.json"):
                continue
            if stage == "candidate":
                inventory = latest_review(root, family, number, "inventory", seed)
                if not inventory or evidence.get("inventory_sha256") != sha256(
                    inventory / "review.json"
                ):
                    continue
            current = {}
            for candidate_seed in evidence["candidate_sha256"]:
                directory = candidate_directory(root, family, number, int(candidate_seed))
                if not directory:
                    break
                current[candidate_seed] = sha256(directory / "raw.mp4")
            if current != evidence["candidate_sha256"]:
                continue
            if stage == "candidate":
                _annotation_assessment(
                    root, item, path.parent, value, read(contract / "review.json")["assessment"]
                )
            if stage == "comparison":
                stale = False
                for candidate in evidence["candidates"].values():
                    current_review = latest_review(
                        root, family, number, "candidate", candidate["identity"]["seed"]
                    )
                    if not current_review or (
                        sha256(current_review / "review.json") != candidate["review_sha256"]
                    ):
                        stale = True
                        break
                if stale:
                    continue
        return path.parent
    return None


def current_selection(root: Path, family: str, number: str) -> dict | None:
    """Do not expose a stale best-of-five pointer after replacing any reviewed evidence."""
    path = root / "best-of-five" / family / f"{number}.json"
    if not path.exists():
        return None
    selection = read(path)
    comparison = latest_review(root, family, number, "comparison")
    if not comparison or selection["comparison_sha256"] != sha256(comparison / "review.json"):
        return None
    if not (comparison / "selection.json").exists():
        return None
    if selection != read(comparison / "selection.json"):
        raise ValueError("Published selection changed from its comparison result")
    candidates = read(comparison / "review.json")["evidence"]["candidates"]
    if selection.get("derived_measurements") != _derived_selection_pins(
        root, family, number, candidates
    ):
        return None
    return selection


def publish_selection(root: Path, family: str, number: str, dest: Path) -> dict:
    """Pure local repair/publication from a completed, current comparison's pinned evidence."""
    if latest_review(root, family, number, "comparison") != dest:
        raise ValueError("Cannot publish a stale comparison")
    source_review = latest_review(root, family, number, "source-contract")
    contract = read(source_review / "review.json")["assessment"]
    result = read(dest / "review.json")
    evidence = result["evidence"]
    candidates = copy.deepcopy(evidence["candidates"])
    for candidate in candidates.values():
        effective = effective_candidate_decision(
            root, family, number, candidate["identity"]["seed"]
        )
        if effective is None:
            raise ValueError("Current candidate decision missing during publication")
        candidate["technical"] = effective["technical"]
    ranked = rank_candidates(candidates, result["assessment"], contract)
    best = ranked[0]
    selection = {
        "version": VERSION,
        "family": family,
        "sample": number,
        "source_sha256": evidence["source_sha256"],
        "reference_sha256": evidence["reference_sha256"],
        "comparison": str((dest / "review.json").relative_to(root)),
        "comparison_sha256": sha256(dest / "review.json"),
        "derived_measurements": _derived_selection_pins(root, family, number, candidates),
        "ranking": ranked,
        "best_available": best,
        "accepted_best": best if best["automated_acceptance"] else None,
        "all_failed_acceptance": not any(c["automated_acceptance"] for c in ranked),
        "quality_certified": False,
        "acceptance_scope": (
            "Two Google visual review passes plus decoding/time checks and applicable "
            "measured final-annotation geometry or exact-media manual vetoes; "
            "not benchmark certification."
        ),
    }
    write_json(dest / "selection.json", selection)
    write_json(root / "best-of-five" / family / f"{number}.json", selection)
    return selection


def candidate_prompt(identifier: str, contract: dict, technical: dict) -> str:
    return f"""You are the dedicated fidelity specialist for candidate {identifier}. Judge the
complete natural video against the complete abstract source, not against what a generation prompt
might have intended. The natural image is only an appearance reference: it cannot excuse a wrong
opening position, object count/size or early answer. Seed, generation model and prior ratings are
deliberately hidden. Inspect intermediate changes as closely as the final solution.
Independent source contract: {json.dumps(contract)}
Measured non-semantic checks: {json.dumps(technical)}
The independent_inventory above was obtained from candidate-only media in a separate context with
no source, reference or expected counts. Compare its enumerated objects one-to-one with the source
inventory, separately for opening and ending. State inventory_comparison outcome and actual
correspondence; inspect every listed center. An extra object is a critical error even if a model
narrative says the count is correct. Never silently replace independent observations with expected
counts. If an inventory looks incorrect, explain the visual evidence and mark uncertain.
Return every contract check exactly once. For each report pass/fail/uncertain, actual decimal-second
source and candidate evidence intervals and a concrete visible observation. Confidence is not a
substitute for evidence. A hidden contact or unclear subsecond path is uncertain, not pass. If the
source contract appears wrong, describe the discrepancy and mark the affected check uncertain.
List additional issues: critical=wrong source answer, route/contact, count/identity, starting state,
missing action, inserted task object, or severe geometry error; major=substantial timing/size,
camera, realism or natural-reference mismatch; minor=cosmetic defect without task impact.
Set critical_evidence_uncertain=true whenever an important fact cannot be verified, including a
suspected incorrect source contract. Score all dimensions 0-4: 0 incompatible, 1 severe errors,
2 material errors/uncertainty, 3 no material
error visible but minor differences, 4 strongly supported match. Realism is separate and never
compensates for wrong behavior. Give precise uncertainties, not blanket boilerplate.
Known false positives: a robot ending correctly after starting on the wrong tile; a selected target
correct at the end while task objects grew or multiplied; extra dominoes after falling; cloth
splitting or passing through furniture; color overlap wrong during transition. Do not accept these.
Requested 8 FPS and dense sheets improve temporal evidence but cannot establish pixel-exact or
every-frame correctness. Return candidate_id={identifier}, checks, scores, issues,
critical_evidence_uncertain, uncertainties, summary.
"""


def validate_comparison(result: dict, identifiers: set[str], durations: dict[str, float]) -> None:
    if set(result["ranking"]) != identifiers or len(result["ranking"]) != 5:
        raise ValueError("Comparison must rank all five anonymous candidates exactly once")
    entries = result["candidates"]
    if {e["candidate_id"] for e in entries} != identifiers or len(entries) != 5:
        raise ValueError("Comparison omitted/duplicated candidate findings")
    for entry in entries:
        validate_issues(entry["issues"], durations[entry["candidate_id"]])


def rank_candidates(candidates: dict, comparison: dict, contract: dict) -> list[dict]:
    """Known failures and acceptance gates precede comparative preference and visual appeal."""
    findings = {c["candidate_id"]: c for c in comparison["candidates"]}
    preference = {identifier: i for i, identifier in enumerate(comparison["ranking"])}
    ranked = []
    for identifier, candidate in candidates.items():
        verdict = decision(
            candidate["review"], contract, candidate["technical"], findings[identifier]
        )
        if comparison["source_contract_corrections"]:
            verdict["automated_acceptance"] = False
            verdict["critical_uncertainties"].append("Comparison disputes the source contract")
        ranked.append(
            {
                **candidate["identity"],
                "candidate_id": identifier,
                **verdict,
                "specialist_comparison": findings[identifier],
            }
        )
    ranked.sort(
        key=lambda c: (
            not c["automated_acceptance"],
            bool(c["critical_failures"]),
            len(c["critical_failures"]),
            len(c["critical_uncertainties"]),
            len(c["major_failures"]) + len(c["other_constraint_failures"]),
            preference[c["candidate_id"]],
            -c["fidelity_score"],
            -c["realism_score"],
            c["video_sha256"],
            c["seed"],
        )
    )
    return [{"rank": i + 1, **entry} for i, entry in enumerate(ranked)]


def _request(
    model: str, content: list, prompt: str, schema: dict, fallback_dir: Path | None = None
) -> dict:
    request = {
        "model": model,
        "input": [{"type": "user_input", "content": content + [{"type": "text", "text": prompt}]}],
        "store": False,
        "background": False,
        "response_format": {"type": "text", "mime_type": "application/json", "schema": schema},
    }
    if sum(part.get("type") == "video" for part in content) > 10:
        raise ValueError("Review exceeds the documented ten-video request limit")
    if len(json.dumps(request).encode()) > MAX_INLINE_BYTES and fallback_dir is not None:
        adapt_request_media(request, fallback_dir)
    if len(json.dumps(request).encode()) > MAX_INLINE_BYTES:
        raise ValueError(
            "Review exceeds conservative inline request size; "
            "use logged file upload, not video trimming"
        )
    return request


def adapt_request_media(request: dict, directory: Path) -> None:
    """Retain complete clocks/frames; first compress images, then spatially resize video."""
    directory.mkdir(parents=True, exist_ok=True)
    parts = request["input"][0]["content"]
    report = {
        "original_request_bytes": len(json.dumps(request).encode()),
        "artifacts": [],
        "source_frames_dropped": 0,
        "video_retimed": False,
    }
    for part in parts:
        if part.get("type") != "image" or part.get("mime_type") == "image/jpeg":
            continue
        raw = base64.b64decode(part["data"])
        image = Image.open(io.BytesIO(raw)).convert("RGB")
        path = directory / (hashlib.sha256(raw).hexdigest() + ".jpg")
        image.save(path, quality=90)
        report["artifacts"].append(
            {
                "type": "image",
                "original_sha256": hashlib.sha256(raw).hexdigest(),
                "sent_sha256": sha256(path),
                "sent_file": path.name,
                "dimensions": list(image.size),
                "spatial_resize": False,
            }
        )
        part.update(data=base64.b64encode(path.read_bytes()).decode(), mime_type="image/jpeg")
    if len(json.dumps(request).encode()) > MAX_INLINE_BYTES:
        for part in parts:
            if part.get("type") != "video":
                continue
            raw = base64.b64decode(part["data"])
            original_hash = hashlib.sha256(raw).hexdigest()
            original = directory / (original_hash + ".original.mp4")
            original.write_bytes(raw)
            target = directory / (original_hash + ".640w.mp4")
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-v",
                    "error",
                    "-i",
                    str(original),
                    "-an",
                    "-vf",
                    "scale=w='min(640,iw)':h=-2",
                    "-fps_mode",
                    "passthrough",
                    "-c:v",
                    "libx264",
                    "-crf",
                    "22",
                    "-pix_fmt",
                    "yuv420p",
                    "-movflags",
                    "+faststart",
                    str(target),
                ],
                check=True,
                capture_output=True,
            )
            before, after = probe(original), probe(target)
            if (
                before["frames"] != after["frames"]
                or abs(before["fps"] - after["fps"]) > 0.001
                or abs(before["duration"] - after["duration"]) > 1 / before["fps"] + 0.001
            ):
                raise ValueError("Review proxy changed the full video frame count or clock")
            snapshot(target, directory / (original_hash + ".proxy-qa"))
            report["artifacts"].append(
                {
                    "type": "video",
                    "original_sha256": original_hash,
                    "sent_sha256": sha256(target),
                    "sent_file": target.name,
                    "original_stream": before,
                    "sent_stream": after,
                    "full_duration": True,
                    "frame_count_preserved": True,
                }
            )
            part.update(data=base64.b64encode(target.read_bytes()).decode())
    parts.append(
        {
            "type": "text",
            "text": (
                "Payload adaptation: endpoint images retain full dimensions with JPEG compression; "
                "video proxies retain every frame and the full original clock with "
                "reduced spatial resolution. Use full-resolution endpoints for object counts. "
                "Report uncertainty when small details cannot be resolved."
            ),
        }
    )
    report["sent_request_bytes"] = len(json.dumps(request).encode())
    write_json(directory / "adaptation.json", report)


def inventory_worker(root: Path, family: str, number: str, seed: int, attempt: int) -> Path:
    manifest, item = sample(root, family, number)
    if seed not in manifest["seeds"]:
        raise ValueError("Inventory seed is not in manifest")
    dest = review_parent(root, family, number, "inventory", seed) / f"attempt-{attempt:02d}"
    dest.mkdir(parents=True, exist_ok=True)
    cached = latest_review(root, family, number, "inventory", seed)
    if cached and int(cached.name.split("-")[-1]) >= attempt:
        return cached
    directory = candidate_directory(root, family, number, seed)
    if not directory:
        raise ValueError("Complete candidate required for independent inventory")
    video = directory / "raw.mp4"
    content, dense = video_parts(video, directory / "specialist-evidence", "CANDIDATE ONLY")
    prompt = """Independently enumerate visible task-bearing objects in the actual FIRST and LAST
frames of this video. You have no abstract source, reference image or expected count. Inspect the
first and last images separately and list every visible individual object, including repeated
tokens, caps, disks, blocks or pieces; never infer that ending count equals opening count.
Scan left-to-right/top-to-bottom and use normalized FULL-FRAME center_x/y to distinguish neighbors.
One item per task-bearing object or standalone task shape; record an attached selection outline/dot
as its marking, not another object. Exclude obvious background furniture and unrelated stationary
tools. Explain counting granularity. Retain identity IDs where clear. For occluded, touching,
ambiguous or uncountable objects, set uncertain=true and complete=false as appropriate. Do not
invent hidden objects or confidently guess counts. Full video and dense sheets clarify identity,
but endpoints must be enumerated independently. Return opening_objects, ending_objects, granularity,
complete and uncertainties. This is an observation task, not a score.
"""
    evidence = {
        "version": VERSION,
        "source_sha256": item["padded_sha256"],
        "source_prompt_sha256": digest(item["source_prompt"]),
        "candidate_sha256": {str(seed): sha256(video)},
        "candidate_dense": dense,
        "generation_plan_used": False,
        "source_media_provided": False,
        "reference_provided": False,
        "expected_counts_provided": False,
    }
    request = _request(
        manifest.get("review_model", manifest["analysis_model"]),
        content,
        prompt,
        INVENTORY_SCHEMA,
        dest / "request-media",
    )
    if (dest / "request-media/adaptation.json").exists():
        evidence["request_media_adaptation"] = {
            "path": str((dest / "request-media/adaptation.json").relative_to(root)),
            "sha256": sha256(dest / "request-media/adaptation.json"),
        }
    (dest / "prompt.txt").write_text(prompt)
    write_json(dest / "evidence.json", evidence)
    generate(request, dest, "text", root / "ledger.json", manifest["reservation_ceiling_usd"])
    try:
        assessment = read(dest / "raw.txt")
        validate_inventory(assessment)
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        write_json(
            dest / "validation-error.json",
            {
                "phase": "structured_review_validation",
                "stage": "inventory",
                "version": VERSION,
                "raw_sha256": sha256(dest / "raw.txt"),
                "error": str(exc),
                "exception": type(exc).__name__,
                "provider_request_completed": True,
                "automatic_retry": False,
                "recovery": "Explicit new inventory attempt; do not invent objects",
            },
        )
        raise
    write_json(
        dest / "review.json",
        {
            "reviewer": "Google independent candidate inventory",
            "version": VERSION,
            "evidence": evidence,
            "assessment": assessment,
            "quality_certified": False,
        },
    )
    print(
        json.dumps(
            {
                "family": family,
                "sample": number,
                "stage": "inventory",
                "seed": seed,
                "attempt": attempt,
                "status": "completed",
            }
        ),
        flush=True,
    )
    return dest


def worker(root: Path, family: str, number: str, stage: str, seed=None, attempt: int = 1) -> Path:
    if stage == "inventory":
        return inventory_worker(root, family, number, seed, attempt)
    manifest, item = sample(root, family, number)
    source = pinned(root, f"inputs/{family}/{number}/padded.mp4", item["padded_sha256"])
    dest = review_parent(root, family, number, stage, seed) / f"attempt-{attempt:02d}"
    dest.mkdir(parents=True, exist_ok=True)
    cached = latest_review(root, family, number, stage, seed)
    if cached and int(cached.name.split("-")[-1]) >= attempt:
        if stage == "comparison":
            publish_selection(root, family, number, cached)
        return cached
    source_parts, source_dense = video_parts(
        source, root / "inputs" / family / number / "specialist-evidence", "ABSTRACT SOURCE"
    )
    source_qa = read(root / "inputs" / family / number / "specialist-evidence/qa/verification.json")
    evidence = {
        "version": VERSION,
        "source_sha256": sha256(source),
        "source_prompt_sha256": digest(item["source_prompt"]),
        "source_dense": source_dense,
        "source_native_sha256": item.get("source_sha256"),
        "generation_plan_used": False,
    }
    content = source_parts
    contract = None
    candidates = {}
    if stage == "source-contract":
        measured = measurements(root, family, number, item)
        evidence["measurements"] = measured
        prompt, schema = source_prompt(item, measured), SOURCE_SCHEMA
    else:
        source_review = latest_review(root, family, number, "source-contract")
        if not source_review:
            raise ValueError("Independent source review pending")
        contract = read(source_review / "review.json")["assessment"]
        reference = natural_reference(root, family, number)
        evidence.update(
            reference_sha256=sha256(reference),
            candidate_sha256={},
            source_contract_sha256=sha256(source_review / "review.json"),
        )
        content += [
            {
                "type": "text",
                "text": "Shared natural appearance reference (not source ground truth):",
            },
            media(reference, "image"),
        ]
        mapping = blind_mapping(root, family, number, manifest, item)
        chosen = {
            identifier: value
            for identifier, value in mapping.items()
            if stage == "comparison" or value == seed
        }
        if stage == "candidate" and len(chosen) != 1:
            raise ValueError("Candidate seed is not in manifest")
        for identifier, candidate_seed in chosen.items():
            directory = candidate_directory(root, family, number, candidate_seed)
            if not directory:
                raise ValueError("All requested complete candidates are required before review")
            video = directory / "raw.mp4"
            evidence["candidate_sha256"][str(candidate_seed)] = sha256(video)
            parts, dense = video_parts(video, directory / "specialist-evidence", identifier)
            content += parts
            qa = read(directory / "specialist-evidence/qa/verification.json")
            technical = technical_verdict(source_qa, qa)
            inventory = latest_review(root, family, number, "inventory", candidate_seed)
            if not inventory:
                raise ValueError("Independent candidate-only inventory pending")
            technical["independent_inventory"] = read(inventory / "review.json")["assessment"]
            if stage == "comparison":
                content.append(
                    {
                        "type": "text",
                        "text": (
                            identifier
                            + " independent candidate-only endpoint inventory: "
                            + json.dumps(technical["independent_inventory"])
                        ),
                    }
                )
            marker = marker_measurement(
                family,
                root / "inputs" / family / number / "specialist-evidence/qa",
                directory / "specialist-evidence/qa",
            )
            write_json(directory / "specialist-evidence/marker-measurement.json", marker)
            technical["marker_measurement"] = marker
            technical["issues"] += marker["issues"]
            if stage == "candidate":
                evidence["inventory_sha256"] = sha256(inventory / "review.json")
            identity = {
                "seed": candidate_seed,
                "video": str(video.relative_to(root)),
                "video_sha256": sha256(video),
            }
            candidates[identifier] = {
                "identity": identity,
                "technical": technical,
                "dense": dense,
                "duration": qa["stream"]["duration"],
            }
            if stage == "comparison":
                candidate_review = latest_review(root, family, number, "candidate", candidate_seed)
                if not candidate_review:
                    raise ValueError(
                        "All five current per-candidate specialist reviews are required"
                    )
                candidates[identifier]["review"] = read(candidate_review / "review.json")[
                    "assessment"
                ]
                candidates[identifier]["review_sha256"] = sha256(candidate_review / "review.json")
        evidence["candidates"] = candidates
        if stage == "candidate":
            identifier = next(iter(chosen))
            prompt, schema = (
                candidate_prompt(identifier, contract, candidates[identifier]["technical"]),
                REVIEW_SCHEMA,
            )
        else:
            prompt = f"""You are an independent comparative fidelity specialist. Rank ALL FIVE
anonymous candidates, best first, against the full ABSTRACT SOURCE and shared natural reference.
The seed and first-pass ratings are hidden. First identify exact source opening, intermediate
events and actual final state. Independent source observations: {json.dumps(contract)}
Then compare all candidates using their full videos, 8 FPS dense time-labelled sheets and actual
first/last frames. Fidelity has priority over realism. A beautiful wrong answer or wrong route
loses to a faithful natural conversion. Check counts, geometry/size, start, route/contact/occlusion,
event clock, target/ending, camera and reference appearance. Explicitly seek contradictions to the
source contract rather than accepting it blindly. A correct final frame is insufficient.
Return ranking of all five IDs once, one findings entry per ID with timed critical/major/minor
issues, critical_evidence_uncertain (true if important evidence is unresolved), reason,
overall reason,
and source_contract_corrections (empty unless actual source evidence contradicts the contract).
Critical means wrong task behavior/answer, count/identity, route/contact, starting state or major
geometry corruption. Do not waive critical errors because every candidate has them. You must still
rank all five if all are bad. Choosing best available is separate from accepting a valid sample.
"""
            schema = COMPARISON_SCHEMA
    request = _request(
        manifest.get("review_model", manifest["analysis_model"]),
        content,
        prompt,
        schema,
        dest / "request-media",
    )
    if (dest / "request-media/adaptation.json").exists():
        evidence["request_media_adaptation"] = {
            "path": str((dest / "request-media/adaptation.json").relative_to(root)),
            "sha256": sha256(dest / "request-media/adaptation.json"),
        }
    (dest / "prompt.txt").write_text(prompt)
    write_json(dest / "evidence.json", evidence)
    generate(request, dest, "text", root / "ledger.json", manifest["reservation_ceiling_usd"])
    try:
        assessment = read(dest / "raw.txt")
        if stage == "source-contract":
            validate_contract(assessment, source_qa["stream"]["duration"])
        elif stage == "candidate":
            identifier = next(iter(candidates))
            candidate = candidates[identifier]
            validate_candidate(
                assessment,
                contract,
                identifier,
                source_qa["stream"]["duration"],
                candidate["duration"],
            )
        else:
            validate_comparison(
                assessment, set(candidates), {k: v["duration"] for k, v in candidates.items()}
            )
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        write_json(
            dest / "validation-error.json",
            {
                "phase": "structured_review_validation",
                "stage": stage,
                "version": VERSION,
                "raw_sha256": sha256(dest / "raw.txt"),
                "error": str(exc),
                "exception": type(exc).__name__,
                "provider_request_completed": True,
                "automatic_retry": False,
                "recovery": (
                    "Inspect original provider output; an incomplete/invalid assessment needs "
                    "an explicit new review attempt. Do not fabricate missing checks."
                ),
            },
        )
        raise
    result = {
        "reviewer": "Google independent fidelity specialist",
        "version": VERSION,
        "evidence": evidence,
        "assessment": assessment,
        "quality_certified": False,
    }
    if stage == "candidate":
        result["decision"] = decision(assessment, contract, candidate["technical"])
    write_json(dest / "review.json", result)
    if stage == "candidate":
        _annotation_assessment(root, item, dest, result, contract)
    if stage == "comparison":
        publish_selection(root, family, number, dest)
    print(
        json.dumps(
            {
                "family": family,
                "sample": number,
                "stage": stage,
                "seed": seed,
                "attempt": attempt,
                "status": "completed",
            }
        ),
        flush=True,
    )
    return dest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["worker"])
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--family", required=True)
    parser.add_argument("--sample", required=True)
    parser.add_argument(
        "--stage",
        choices=["source-contract", "inventory", "candidate", "comparison"],
        required=True,
    )
    parser.add_argument("--seed", type=int)
    parser.add_argument("--attempt", type=int, default=1)
    args = parser.parse_args()
    worker(args.root, args.family, args.sample, args.stage, args.seed, args.attempt)


if __name__ == "__main__":
    main()
