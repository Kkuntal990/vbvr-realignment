"""Verify a completed 2500-video campaign and atomically export reviewable archives.

No API calls are made. Run after the generation controller has stopped; packaging also
requires the independent publisher to stop so provenance files stay stable.
"""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import subprocess
import threading
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import ExitStack, contextmanager
from pathlib import Path

from PIL import Image

from . import selection_review
from .campaign_report import (
    duplicate_groups,
    file_hash,
    publication_review_identity,
    read,
    reconcile_usage,
    report,
    safe_path,
    write_json,
)
from .campaign_revision import history as revision_history
from .smoke import probe

DEFAULT_ROOT = Path("outputs/natural-omni-500x5-v1")
VERSION = "campaign-delivery-v3"
DECODE_VERSION = "ffmpeg-full-frame-sha256-v1"
EXPECTED_COUNTS = {
    "plans": 500,
    "source_contracts": 500,
    "references": 500,
    "videos": 2500,
    "candidate_inventories": 2500,
    "candidate_reviews": 2500,
    "selections": 500,
}


def fingerprint(path: Path) -> tuple[int, int, int, int]:
    stat = path.stat()
    return stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_ino


class EvidenceCache:
    """Hash once per unchanged file; recursive specialist validation remains source-aware."""

    def __init__(self, root: Path):
        self.root = root.resolve()
        self.hashes = {}
        self.jsons = {}
        self.lock = threading.RLock()

    def path(self, path: Path | str) -> Path:
        target = Path(path).resolve()
        if not target.is_relative_to(self.root) or not target.is_file():
            raise ValueError(f"Missing or out-of-root evidence: {path}")
        return target

    def sha(self, path: Path | str) -> str:
        path = self.path(path)
        before = fingerprint(path)
        with self.lock:
            cached = self.hashes.get(path)
            if cached and cached[0] == before:
                return cached[1]
        value = file_hash(path)
        if fingerprint(path) != before:
            raise ValueError(f"Evidence changed while hashing: {path}")
        with self.lock:
            self.hashes[path] = (before, value)
        return value

    def load(self, path: Path | str):
        path = self.path(path)
        state = fingerprint(path)
        with self.lock:
            cached = self.jsons.get(path)
            if cached and cached[0] == state:
                return cached[1]
        value = json.loads(path.read_text())
        if fingerprint(path) != state:
            raise ValueError(f"Evidence changed while reading JSON: {path}")
        with self.lock:
            self.jsons[path] = (state, value)
        self.sha(path)
        return value

    def pin(self, relative: str, expected: str) -> Path:
        path = safe_path(self.root, relative)
        if not expected or self.sha(path) != expected:
            raise ValueError(f"Pinned artifact checksum mismatch: {relative}")
        return path


@contextmanager
def stopped_writer(root: Path, filename: str):
    with (root / filename).open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError(
                f"Stop and drain the process holding {filename} before delivery"
            ) from exc
        yield


def validate_coverage(manifest: dict, state: dict) -> dict:
    seeds = manifest.get("seeds", [])
    samples = manifest.get("samples", [])
    if len(seeds) != 5 or len(set(seeds)) != 5 or any(type(s) is not int for s in seeds):
        raise ValueError("Delivery requires exactly five distinct integer seeds")
    if len(samples) != 500:
        raise ValueError("Delivery requires all 500 original source IDs")
    families = defaultdict(list)
    for item in samples:
        family, number = item["family"], item["sample"]
        if not re.fullmatch(r"[GO]-\d+", family) or not re.fullmatch(r"\d{5}", number):
            raise ValueError("Unsafe family/sample identifier")
        families[family].append(number)
    if len(families) != 100 or any(
        sorted(ids) != [f"{i:05d}" for i in range(5)] for ids in families.values()
    ):
        raise ValueError("Expected all five original IDs from each of exactly 100 families")
    if state.get("active_jobs", 0):
        raise ValueError("Generation or review jobs are still active")
    if any(state.get("counts", {}).get(k) != v for k, v in EXPECTED_COUNTS.items()):
        raise ValueError("Campaign counts are incomplete; no partial delivery is published")
    entries = state.get("samples", [])
    if len(entries) != 500 or {(e["family"], e["sample"]) for e in entries} != {
        (s["family"], s["sample"]) for s in samples
    }:
        raise ValueError("Campaign state does not contain each original source exactly once")
    for entry in entries:
        candidates = entry.get("candidates", [])
        if len(candidates) != 5 or {c["seed"] for c in candidates} != set(seeds):
            raise ValueError("Missing or duplicated seed candidate")
        if not entry.get("reference") or not entry.get("selection"):
            raise ValueError("Reference or current best-of-five pointer is missing")
        if any(not all(c.get(k) for k in ("video", "inventory", "review")) for c in candidates):
            raise ValueError("Every seed needs video, independent inventory and specialist review")
    return {(e["family"], e["sample"]): e for e in entries}


@contextmanager
def cached_specialist(root: Path, manifest: dict, cache: EvidenceCache):
    """Use the unchanged specialist's current-selection logic with cached local I/O only."""
    original = selection_review.sha256, selection_review.read, selection_review.sample
    items = {(s["family"], s["sample"]): s for s in manifest["samples"]}

    def sample(requested_root, family, number):
        if requested_root.resolve() != root.resolve():
            raise ValueError("Specialist verification escaped campaign root")
        return manifest, items[(family, number)]

    implementation = Path(selection_review.__file__).resolve()

    def specialist_sha(path):
        # The derived decision pins its own implementation as well as campaign artifacts.
        # Only this exact trusted module is allowed outside the campaign evidence root.
        return (
            file_hash(implementation) if Path(path).resolve() == implementation else cache.sha(path)
        )

    selection_review.sha256 = specialist_sha
    selection_review.read = cache.load
    selection_review.sample = sample
    try:
        yield
    finally:
        selection_review.sha256, selection_review.read, selection_review.sample = original


def request_fingerprint(request: dict, *, variable_reference=False) -> str:
    """Same seed-sweep request except seed and later-segment appearance-continuation bytes."""
    canonical = copy.deepcopy(request)
    canonical["generation_config"].pop("seed", None)
    if variable_reference:
        for user_input in canonical.get("input", []):
            for part in user_input.get("content", []):
                if part.get("type") == "image":
                    for key in ("sha256", "bytes"):
                        part.pop(key, None)
    return hashlib.sha256(json.dumps(canonical, sort_keys=True).encode()).hexdigest()


def check_effective_review(
    cache: EvidenceCache,
    family: str,
    number: str,
    seed: int,
    review_dir: Path,
    selection: dict,
    ranked: dict,
) -> dict:
    effective = selection_review.effective_candidate_decision(
        cache.root, family, number, seed, review_dir
    )
    if effective is None:
        raise ValueError("Current effective candidate review is missing")
    derived = selection.get("derived_measurements", {})
    if (
        derived.get("policy_sha256")
        != selection_review.annotation_geometry.policy_identity()["policy_sha256"]
    ):
        raise ValueError("Selection uses a stale annotation geometry policy")
    pin = derived.get("candidates", {}).get(str(seed), {})
    path = review_dir / "assessment-with-annotation-geometry.json"
    if pin.get("assessment") != str(path.relative_to(cache.root)):
        raise ValueError("Selection points to a different effective assessment")
    cache.pin(pin["assessment"], pin.get("assessment_sha256"))
    assessment = cache.load(path)
    measurement = cache.pin(assessment["measurement_artifact"], pin.get("measurement_sha256"))
    if (
        measurement != review_dir / "annotation-geometry.json"
        or assessment.get("measurement_sha256") != pin["measurement_sha256"]
        or assessment.get("decision") != effective
        or assessment.get("provider_review_preserved") is not True
    ):
        raise ValueError("Effective assessment and measured annotation evidence disagree")
    if ranked.get("automated_acceptance") and not effective.get("automated_acceptance"):
        raise ValueError("Selection acceptance ignores the effective candidate rejection")
    if ranked.get("technical") != effective.get("technical"):
        raise ValueError("Selection omitted or changed effective measured technical checks")
    manual = effective["technical"].get("manual_veto")
    if not manual or manual.get("status") not in {"absent", "not_applicable", "applied"}:
        raise ValueError("Effective review is missing its explicit manual veto status")
    expected_manual = selection_review.manual_veto.dependency_pins(manual)
    if any(
        assessment.get("inputs", {}).get(key) != value for key, value in expected_manual.items()
    ):
        raise ValueError("Effective review uses stale manual rejection evidence")
    if manual["veto_sha256"] is not None:
        cache.pin(manual["veto_file"], manual["veto_sha256"])
    for proof in manual["evidence"]:
        cache.pin(proof["path"], proof["sha256"])
    if manual["status"] == "applied" and effective.get("automated_acceptance"):
        raise ValueError("A manual rejection cannot positively certify a candidate")
    return {
        **pin,
        "measurement": str(measurement.relative_to(cache.root)),
        "geometry_status": assessment.get("geometry_status"),
        "geometry_veto": assessment.get("geometry_veto"),
        "effective_automated_acceptance": effective["automated_acceptance"],
        "manual_veto": manual,
    }


def check_video_request(
    cache: EvidenceCache, directory: Path, manifest: dict, seed: int, source: str, reference: str
) -> dict:
    request = cache.load(directory / "request.json")
    parts = [p for item in request.get("input", []) for p in item.get("content", [])]
    if [p.get("type") for p in parts] != ["video", "image", "text"]:
        raise ValueError(f"Expected VIDEO_0, IMAGE_REF_0, text roles in {directory}")
    if request.get("model") != manifest["video_model"] or request.get("generation_config") != {
        "video_config": {"task": "edit"},
        "seed": seed,
    }:
        raise ValueError(f"Video model/edit mode/seed changed: {directory}")
    if request.get("response_format", {}).get("type") != "video":
        raise ValueError("Request no longer asks for video output")
    if parts[0].get("sha256") != source or parts[1].get("sha256") != reference:
        raise ValueError(f"Source/reference input hash mismatch in {directory}")
    prompt = directory / "prompt.txt"
    if prompt.read_text() != parts[2].get("text"):
        raise ValueError(f"Saved prompt differs from submitted text: {directory}")
    if "<VIDEO_0>" not in parts[2]["text"] or "<IMAGE_REF_0>" not in parts[2]["text"]:
        raise ValueError("Source/reference role declarations are absent")
    cache.sha(prompt)
    response = cache.load(directory / "response.json")
    if response.get("status") != "completed" or not response.get("request_sha256"):
        raise ValueError("Video request has no completed response and request fingerprint")
    return request


def check_frozen_inputs(cache: EvidenceCache, manifest: dict, item: dict, entry: dict) -> dict:
    root = cache.root
    family, number = item["family"], item["sample"]
    source_prefix = "source/" + item["source_prefix"]
    cache.pin(source_prefix + "/ground_truth.mp4", item["source_sha256"])
    cache.pin(f"inputs/{family}/{number}/padded.mp4", item["padded_sha256"])
    cache.pin(f"inputs/{family}/{number}/first.png", item["native_first_sha256"])
    cache.pin(f"inputs/{family}/{number}/first-padded.png", item["first_sha256"])
    native_prompt = safe_path(root, source_prefix + "/prompt.txt")
    if native_prompt.read_text() != item["source_prompt"]:
        raise ValueError("Native task prompt no longer matches the manifest")
    cache.sha(native_prompt)
    spec_path = root / "generation-specs" / family / (number + ".json")
    spec = cache.load(spec_path)
    expected = {
        "family": family,
        "sample": number,
        "seeds": manifest["seeds"],
        "domain_id": item["natural_domain"]["domain_id"],
        "domain_catalog_sha256": manifest["domain_catalog_sha256"],
        "source_sha256": item["source_sha256"],
        "padded_sha256": item["padded_sha256"],
        "same_reference_and_prompt_across_seeds": True,
    }
    if (
        any(spec.get(k) != v for k, v in expected.items())
        or spec.get("reference") != entry["reference"]
    ):
        raise ValueError(f"Frozen generation specification changed: {family}/{number}")
    cache.pin(spec["plan"], spec["plan_sha256"])
    reference = cache.pin(spec["reference"], spec["reference_sha256"])
    with Image.open(reference) as natural_image:
        natural_image.load()
        if natural_image.size != (item["box"]["canvas_width"], item["box"]["canvas_height"]):
            raise ValueError("Natural reference canvas differs from the preserved source canvas")
    selection = cache.load(root / "selections" / family / (number + ".json"))
    if selection["reference_sha256"] != spec["reference_sha256"] or (
        selection["image_attempt"] + "/reference.png" != spec["reference"]
    ):
        raise ValueError("Frozen natural reference differs from the selected image")
    image = safe_path(root, selection["image_attempt"])
    response = cache.load(image / "response.json")
    if response.get("status") != "completed":
        raise ValueError("Natural reference did not come from a completed image request")
    cache.pin(str((image / "raw.jpg").relative_to(root)), response["output_sha256"])
    image_request = cache.load(image / "request.json")
    if image_request.get("model") != manifest["image_model"]:
        raise ValueError("Natural reference used a different image model")
    image_policy = cache.load(image / "input-policy.json")
    cache.pin(image_policy["target"], image_policy["sha256"])
    if image_policy["sha256"] not in {item["native_first_sha256"], item["first_sha256"]}:
        raise ValueError("Natural image was edited from a different source opening")
    image_parts = [p for user in image_request.get("input", []) for p in user.get("content", [])]
    if (
        [p.get("type") for p in image_parts] != ["image", "text"]
        or image_parts[0].get("sha256") != image_policy["sha256"]
        or image_parts[1].get("text") != (image / "prompt.txt").read_text()
    ):
        raise ValueError("Natural-image prompt/input evidence changed")
    cache.sha(image / "prompt.txt")
    image_plan = cache.load(image / "plan-used.json")
    if image_plan["image_instruction"] not in image_parts[1]["text"]:
        raise ValueError("Image request omitted its recorded source-specific image instruction")
    return spec


def check_segments(
    cache: EvidenceCache, item: dict, spec: dict, directory: Path, manifest: dict, seed: int
) -> tuple[list[dict], list[str]]:
    root = cache.root
    assembly = cache.load(directory / "assembly.json")
    response = cache.load(directory / "response.json")
    if (
        response.get("provider_request") is not False
        or response.get("assembly") != "consecutive_segments"
    ):
        raise ValueError("Long-source output is not a declared local segment assembly")
    if (
        assembly.get("full_source_sha256") != item["padded_sha256"]
        or assembly.get("source_frames_dropped") != 0
        or assembly.get("speed_changed") is not False
        or assembly.get("output_frames_dropped") != 0
        or assembly.get("output_retimed") is not False
        or assembly.get("seed") != seed
    ):
        raise ValueError("Segment assembly changed source coverage or clock")
    chunks, outputs = assembly["chunks"], assembly["selected_outputs"]
    if not chunks or len(chunks) != len(outputs):
        raise ValueError("Incomplete segment assembly")
    endpoint, records, requests, prompts = 0, [], [], []
    prior_output = None
    for index, (chunk, selected) in enumerate(zip(chunks, outputs, strict=True), 1):
        if (
            chunk["index"] != index
            or chunk["start_frame"] != endpoint
            or chunk["end_frame_exclusive"] <= endpoint
            or chunk["duration"] > 10 + 1e-6
            or abs(chunk["offset_s"] - endpoint / item["stream"]["fps"]) > 1e-6
        ):
            raise ValueError("Segment source frames overlap, omit coverage or exceed edit limits")
        endpoint = chunk["end_frame_exclusive"]
        if (
            abs(chunk["duration"] - (endpoint - chunk["start_frame"]) / item["stream"]["fps"])
            > 1e-6
        ):
            raise ValueError("Segment source was retimed")
        if selected["source"] != chunk:
            raise ValueError("Selected segment belongs to a different source interval")
        control = cache.pin(chunk["source"], chunk["source_sha256"])
        control_stream = probe(control)
        if (
            control_stream["frames"] != endpoint - chunk["start_frame"]
            or abs(control_stream["fps"] - item["stream"]["fps"]) > 0.0001
        ):
            raise ValueError("Actual source segment frames or FPS changed")
        output = cache.pin(selected["path"], selected["sha256"])
        segment_dir = output.parent
        policy = cache.load(segment_dir / "input-policy.json")
        expected_reference = (
            spec["reference"]
            if prior_output is None
            else str((prior_output.parent / "qa/final.png").relative_to(root))
        )
        if (
            policy.get("source") != chunk
            or policy.get("reference") != expected_reference
            or policy.get("plan_sha256") != spec["plan_sha256"]
        ):
            raise ValueError("Segment source, plan or appearance-continuation reference changed")
        cache.pin(expected_reference, policy["reference_sha256"])
        request = check_video_request(
            cache, segment_dir, manifest, seed, chunk["source_sha256"], policy["reference_sha256"]
        )
        plan = cache.load(root / spec["plan"])
        text = request["input"][0]["content"][-1]["text"]
        required = [plan[field] for field in ("scene", "object_mapping", "events", "camera")]
        if index == len(chunks):
            required.append(plan["final_state"])
        if any(value not in text for value in required):
            raise ValueError("Segment request omitted frozen source plan details")
        requests.append(request_fingerprint(request, variable_reference=index > 1))
        prompts.append((segment_dir / "prompt.txt").read_text())
        records.append(
            {
                "path": selected["path"],
                "sha256": selected["sha256"],
                "source": chunk,
                "reference": expected_reference,
                "reference_sha256": policy["reference_sha256"],
            }
        )
        prior_output = output
    if endpoint != item["stream"]["frames"] or assembly["source_frames"] != endpoint:
        raise ValueError("Assembly does not span the entire native source video")
    if (directory / "prompt.txt").read_text() != "\n\n".join(prompts):
        raise ValueError("Aggregate prompt log differs from actual segment prompts")
    cache.sha(directory / "prompt.txt")
    return records, requests


def full_decode(path: Path, expected_sha: str, *, timeout: float = 180) -> dict:
    before = fingerprint(path)
    if file_hash(path) != expected_sha:
        raise ValueError(f"Video changed before full decode: {path}")
    process = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-err_detect",
            "explode",
            "-threads",
            "1",
            "-i",
            str(path),
            "-map",
            "0:v:0",
            "-an",
            "-fps_mode",
            "passthrough",
            "-f",
            "framehash",
            "-hash",
            "sha256",
            "-",
        ],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if process.returncode or process.stderr.strip():
        raise ValueError(f"Full decode failed: {path}: {process.stderr[-1000:]}")
    hashes = [
        line.rsplit(",", 1)[-1].strip()
        for line in process.stdout.splitlines()
        if line.strip() and not line.startswith("#")
    ]
    if not hashes or any(not re.fullmatch(r"[a-f0-9]{64}", value) for value in hashes):
        raise ValueError(f"No complete decoded video frames: {path}")
    stream = probe(path)
    if stream["frames"] is not None and stream["frames"] != len(hashes):
        raise ValueError(f"Decoded frame count mismatch: {path}")
    if fingerprint(path) != before:
        raise ValueError("Video changed during decoding")
    return {
        "version": DECODE_VERSION,
        "sha256": expected_sha,
        "decode_passed": True,
        "decoded_frames": len(hashes),
        "stream": stream,
        "frame_hashes": hashes,
        "frame_sequence_sha256": hashlib.sha256("\n".join(hashes).encode()).hexdigest(),
    }


def check_assembly_frames(candidate: dict, decoded: dict) -> None:
    if not candidate.get("segments"):
        return
    combined = decoded[candidate["video"]]
    pieces = [decoded[s["path"]] for s in candidate["segments"]]
    if combined["frame_hashes"] != [h for piece in pieces for h in piece["frame_hashes"]]:
        raise ValueError("Assembled video does not contain exactly the generated segment frames")
    layouts = {
        tuple(piece["stream"][k] for k in ("width", "height", "fps", "codec")) for piece in pieces
    }
    if (
        len(layouts) != 1
        or tuple(combined["stream"][k] for k in ("width", "height", "fps", "codec")) not in layouts
    ):
        raise ValueError("Segment assembly changed output layout or playback rate")


def valid_decode_cache(value: dict, sha: str) -> bool:
    hashes = value.get("frame_hashes", [])
    return bool(
        value.get("version") == DECODE_VERSION
        and value.get("sha256") == sha
        and value.get("decode_passed") is True
        and hashes
        and value.get("decoded_frames") == len(hashes)
        and all(re.fullmatch(r"[a-f0-9]{64}", h) for h in hashes)
        and hashlib.sha256("\n".join(hashes).encode()).hexdigest()
        == value.get("frame_sequence_sha256")
    )


def provider_usage_audit(root: Path, cache: EvidenceCache) -> dict:
    groups = {}
    failures, total = [], 0
    for path in sorted(root.rglob("request.json")):
        request = cache.load(path)
        if not request.get("model") or "input" not in request:
            continue
        response_path = path.with_name("response.json")
        response = cache.load(response_path) if response_path.exists() else {}
        if response.get("provider_request") is False:
            continue
        kind = response.get("kind", request.get("response_format", {}).get("type", "unknown"))
        model = response.get("model", request["model"])
        group = groups.setdefault(
            (model, kind),
            {
                "model": model,
                "kind": kind,
                "recorded_request_attempts": 0,
                "completed_requests": 0,
                "failed_or_unknown_requests": 0,
                "requests_with_provider_usage": 0,
                "provider_usage_scalar_totals": {},
                "provider_usage_modality_totals": {},
            },
        )
        group["recorded_request_attempts"] += 1
        total += 1
        if response.get("status") == "completed":
            group["completed_requests"] += 1
        else:
            group["failed_or_unknown_requests"] += 1
            failures.append(
                {
                    "request": str(path.relative_to(root)),
                    "status": response.get("status", "missing_response"),
                    "error": response.get("error"),
                    "request_sha256": response.get("request_sha256"),
                }
            )
        usage = response.get("usage") or {}
        if usage:
            group["requests_with_provider_usage"] += 1
        for key, value in usage.items():
            if type(value) in {int, float}:
                totals = group["provider_usage_scalar_totals"]
                totals[key] = totals.get(key, 0) + value
            elif key in {"input_tokens_by_modality", "output_tokens_by_modality"}:
                by_field = group["provider_usage_modality_totals"].setdefault(key, {})
                for modality in value:
                    label = modality.get("modality", "unknown")
                    amount = modality.get("tokens", modality.get("token_count"))
                    if type(amount) in {int, float}:
                        by_field[label] = by_field.get(label, 0) + amount
    ledger_path = root / "ledger.json"
    ledger = cache.load(ledger_path) if ledger_path.exists() else []
    return {
        "recorded_request_attempts": total,
        "retained_failed_or_unknown_requests": len(failures),
        "by_model_and_kind": list(groups.values()),
        "failures": failures,
        "internal_reserved_usd": sum(r.get("reserved_usd", 0) for r in ledger),
        "actual_invoice_usd": None,
        "billing_note": (
            "Ledger reservations are internal allowances, not actual spending or an invoice. "
            "Provider token fields are independent; do not add total and breakdown fields together."
        ),
        "usage_limitations": "Failed requests may have unreported usage. "
        "Nested model-invocation records remain in original response files "
        "and are not mixed with top-level token totals.",
    }


def _verify_locked(root: Path, workers: int) -> dict:
    review_identity = publication_review_identity(root)
    if not 1 <= workers <= 16:
        raise ValueError("Delivery verification needs between one and 16 CPU workers")
    cache = EvidenceCache(root)
    manifest, state = cache.load(root / "manifest.json"), cache.load(root / "campaign-state.json")
    entries = validate_coverage(manifest, state)
    retained_history = revision_history(root, verify=True)
    superseded_directories = {a["directory"] for a in retained_history["superseded_attempts"]}
    for entry in entries.values():
        for candidate in entry["candidates"]:
            directory = str(Path(candidate["video"]).parent)
            if (
                directory in superseded_directories
                or (root / directory / "superseded.json").exists()
            ):
                raise ValueError("Superseded output cannot be one of the 2500 current candidates")
    if retained_history["revisions"]:
        cache.sha(root / "revisions/index.json")
    for record in retained_history["revisions"]:
        cache.sha(root / record["record_path"])
        cache.sha(root / record["state_path"])
        for relative, info in record["snapshots"].items():
            cache.pin(record["archive"] + "/snapshots/" + relative, info["sha256"])
        cache.pin(
            record["archive"] + "/evidence/" + record["evidence_name"], record["evidence_sha256"]
        )
        for relative, sha in record.get("replacements", {}).items():
            cache.pin(record["archive"] + "/replacements/" + relative, sha)
    for attempt in retained_history["superseded_attempts"]:
        for relative, info in attempt["files"].items():
            cache.pin(relative, info["sha256"])
        cache.sha(root / attempt["directory"] / "superseded.json")
    cache.pin("domain-catalog.json", manifest["domain_catalog_sha256"])
    source_checksums = cache.load(root / "source-checksums.json")
    for source in source_checksums:
        cache.pin("source/" + source["path"], source["sha256"])
    approval = cache.load(root / "preflight/domain-approval.json")
    if (
        approval.get("approved") is not True
        or approval.get("domain_catalog_sha256") != manifest["domain_catalog_sha256"]
    ):
        raise ValueError("Natural domain catalog was not approved with the current frozen hash")
    rows, videos = [], {}
    with cached_specialist(root, manifest, cache):
        for index, item in enumerate(manifest["samples"], 1):
            family, number = item["family"], item["sample"]
            entry = entries[(family, number)]
            spec = check_frozen_inputs(cache, manifest, item, entry)
            selection = selection_review.current_selection(root, family, number)
            if selection is None:
                raise ValueError(f"Missing or stale specialist selection: {family}/{number}")
            if (
                selection["source_sha256"] != item["padded_sha256"]
                or selection["reference_sha256"] != spec["reference_sha256"]
            ):
                raise ValueError("Selection points to different source/reference evidence")
            ranking = {c["seed"]: c for c in selection["ranking"]}
            if len(selection["ranking"]) != 5 or set(ranking) != set(manifest["seeds"]):
                raise ValueError("Selection does not rank each seed exactly once")
            candidates, controls = [], []
            for candidate in entry["candidates"]:
                seed = candidate["seed"]
                ranked = ranking[seed]
                if candidate["video"] != ranked["video"]:
                    raise ValueError("Gallery state and current specialist video disagree")
                video = cache.pin(ranked["video"], ranked["video_sha256"])
                videos[ranked["video"]] = ranked["video_sha256"]
                for stage, field in (("inventory", "inventory"), ("candidate", "review")):
                    review_dir = selection_review.latest_review(root, family, number, stage, seed)
                    if (
                        not review_dir
                        or str((review_dir / "review.json").relative_to(root)) != candidate[field]
                    ):
                        raise ValueError(
                            "Inventory/review is missing, stale or differs from current state"
                        )
                effective_review = check_effective_review(
                    cache, family, number, seed, review_dir, selection, ranked
                )
                response = cache.load(video.parent / "response.json")
                if (
                    response.get("status") != "completed"
                    or response.get("output_sha256") != ranked["video_sha256"]
                ):
                    raise ValueError("Candidate does not match its completed response")
                qa = cache.load(video.parent / "qa/verification.json")
                if (
                    qa.get("sha256") != ranked["video_sha256"]
                    or qa.get("decode_passed") is not True
                ):
                    raise ValueError("Candidate lacks matching prior full-decode evidence")
                segments = []
                if item["video_edit_eligible"]:
                    request = check_video_request(
                        cache,
                        video.parent,
                        manifest,
                        seed,
                        item["padded_sha256"],
                        spec["reference_sha256"],
                    )
                    frozen_plan = cache.load(root / spec["plan"])
                    submitted_text = request["input"][0]["content"][-1]["text"]
                    if any(
                        frozen_plan[field] not in submitted_text
                        for field in ("video_instruction", "final_state")
                    ):
                        raise ValueError(
                            "Video request omitted the frozen motion instruction or ending"
                        )
                    provenance = cache.load(video.parent / "plan-provenance.json")
                    if provenance != {"path": spec["plan"], "sha256": spec["plan_sha256"]}:
                        raise ValueError("Video used a plan other than the frozen source plan")
                    if cache.load(video.parent / "plan-used.json") != cache.load(
                        root / spec["plan"]
                    ):
                        raise ValueError("Submitted plan content differs from the frozen plan")
                    controls.append([request_fingerprint(request)])
                else:
                    segments, signatures = check_segments(
                        cache, item, spec, video.parent, manifest, seed
                    )
                    controls.append(signatures)
                    for segment in segments:
                        videos[segment["path"]] = segment["sha256"]
                candidates.append(
                    {
                        **ranked,
                        "inventory": candidate["inventory"],
                        "review": candidate["review"],
                        "effective_review": effective_review,
                        "segments": segments,
                        "request_control_fingerprints": controls[-1],
                    }
                )
            if any(control != controls[0] for control in controls[1:]):
                raise ValueError(
                    f"The five seeds used different prompts or source controls: {family}/{number}"
                )
            best = selection["best_available"]
            accepted = selection.get("accepted_best")
            if (
                best != selection["ranking"][0]
                or best not in selection["ranking"]
                or (
                    accepted is not None
                    and (accepted != best or not accepted["automated_acceptance"])
                )
                or selection["all_failed_acceptance"]
                != (not any(c["automated_acceptance"] for c in candidates))
            ):
                raise ValueError(
                    "Best available and automated acceptance publication are inconsistent"
                )
            rows.append(
                {
                    "family": family,
                    "sample": number,
                    "task": item["task"],
                    "domain_id": item["natural_domain"]["domain_id"],
                    "source_sha256": item["source_sha256"],
                    "padded_sha256": item["padded_sha256"],
                    "source_duration_s": item["stream"]["duration"],
                    "reference": spec["reference"],
                    "reference_sha256": spec["reference_sha256"],
                    "selection": entry["selection"],
                    "selection_sha256": cache.sha(root / entry["selection"]),
                    "comparison": selection["comparison"],
                    "comparison_sha256": selection["comparison_sha256"],
                    "derived_measurements": selection["derived_measurements"],
                    "best_available": best,
                    "accepted_best": accepted,
                    "all_failed_acceptance": selection["all_failed_acceptance"],
                    "candidates": candidates,
                }
            )
            if index % 25 == 0:
                print(
                    json.dumps({"verification": "evidence", "sources": index, "total": 500}),
                    flush=True,
                )
    decode_cache_path = root / "delivery/decode-cache.json"
    stored = read(decode_cache_path)
    decoded = {}
    pending = {}
    for relative, sha in videos.items():
        cached = stored.get(relative)
        if cached and valid_decode_cache(cached, sha):
            decoded[relative] = cached
        else:
            pending[relative] = sha
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(full_decode, root / path, sha): path for path, sha in pending.items()
        }
        for index, future in enumerate(as_completed(futures), 1):
            decoded[futures[future]] = future.result()
            if index % 100 == 0:
                write_json(decode_cache_path, decoded)
                print(
                    json.dumps(
                        {"verification": "full_decode", "videos": index, "total": len(pending)}
                    ),
                    flush=True,
                )
    write_json(decode_cache_path, decoded)
    for row in rows:
        for candidate in row["candidates"]:
            check_assembly_frames(candidate, decoded)
            result = decoded[candidate["video"]]
            candidate["full_decode"] = {k: v for k, v in result.items() if k != "frame_hashes"}
            candidate["duration_error_s"] = result["stream"]["duration"] - row["source_duration_s"]
            # A faithful final-delivery process retains rejected outputs rather than hiding them.
            candidate["semantic_accuracy_verified"] = False
    usage = provider_usage_audit(root, cache)
    usage["domain_registry_reconciliation"] = reconcile_usage(
        root, root / "domain-usage-registry.json"
    )
    duplicates = duplicate_groups(
        manifest["samples"],
        [
            {
                "family": row["family"],
                "sample": row["sample"],
                "seed": candidate["seed"],
                "video": candidate["video"],
                "sha256": candidate["video_sha256"],
            }
            for row in rows
            for candidate in row["candidates"]
        ],
    )
    if publication_review_identity(root) != review_identity:
        raise ValueError("Review policy or manual rejection evidence changed during verification")
    result = {
        "version": VERSION,
        "status": "verified",
        "verified_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "manifest_sha256": cache.sha(root / "manifest.json"),
        "state_sha256": cache.sha(root / "campaign-state.json"),
        "domain_catalog_sha256": manifest["domain_catalog_sha256"],
        "counts": EXPECTED_COUNTS,
        "accepted_best_count": sum(row["accepted_best"] is not None for row in rows),
        "all_five_failed_count": sum(row["all_failed_acceptance"] for row in rows),
        "quality_certified": False,
        "full_decode_candidates": 2500,
        "decoded_segments": len(videos) - 2500,
        "source_id_duplicates_preserved": True,
        "duplicates": duplicates,
        "retained_revision_history": retained_history,
        "provider_usage": usage,
        "review_publication_identity": review_identity,
        "derived_review_policy": {
            **selection_review.annotation_geometry.policy_identity(),
            "decision_implementation_sha256": file_hash(Path(selection_review.__file__)),
        },
        "samples": rows,
        "verified_artifacts": {
            str(path.relative_to(root)): {"sha256": sha, "fingerprint": list(state)}
            for path, (state, sha) in cache.hashes.items()
        },
    }
    write_json(root / "delivery/verification.json", result)
    return result


def verify(root: Path, workers: int = 4) -> dict:
    root = root.resolve()
    with stopped_writer(root, "controller.lock"):
        return _verify_locked(root, workers)


def archive_files(root: Path) -> list[Path]:
    allowed = {
        ".json",
        ".jsonl",
        ".md",
        ".txt",
        ".csv",
        ".html",
        ".css",
        ".js",
        ".py",
        ".yaml",
        ".yml",
        ".mp4",
        ".png",
        ".jpg",
        ".jpeg",
        ".webp",
        ".svg",
        ".log",
        ".sha256",
    }
    result = []
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if not path.is_file() or any(part.startswith(".") for part in relative.parts):
            continue
        if relative.parts[0] == "delivery" and path.name not in {
            "verification.json",
            "acceptance-manifest.json",
        }:
            continue
        if path.suffix.lower() not in allowed or path.name in {
            "publisher-status.json",
            "domain-usage-sync.json",
        }:
            continue
        safe_path(root, str(relative))
        result.append(path)
    return result


def atomic_archive(
    destination: Path, files: list[tuple[Path, str, str]], extras: dict[str, bytes]
) -> dict:
    """Stream/hash every entry and CRC-check the temporary ZIP before replacing a prior archive."""
    names = [name for _, name, _ in files] + list(extras)
    if len(names) != len(set(names)) or any(
        Path(name).is_absolute() or ".." in Path(name).parts for name in names
    ):
        raise ValueError("Duplicate or unsafe archive member paths")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name("." + destination.name + f".{os.getpid()}.tmp")
    try:
        with zipfile.ZipFile(temporary, "w", allowZip64=True) as archive:
            for source, name, expected_sha in files:
                info = zipfile.ZipInfo(name)
                info.compress_type = (
                    zipfile.ZIP_STORED
                    if source.suffix.lower() in {".mp4", ".png", ".jpg", ".jpeg", ".webp"}
                    else zipfile.ZIP_DEFLATED
                )
                info.external_attr = 0o644 << 16
                hashed = hashlib.sha256()
                before = fingerprint(source)
                with source.open("rb") as src, archive.open(info, "w", force_zip64=True) as dest:
                    for chunk in iter(lambda: src.read(1024 * 1024), b""):
                        hashed.update(chunk)
                        dest.write(chunk)
                if hashed.hexdigest() != expected_sha or fingerprint(source) != before:
                    raise ValueError(f"Artifact changed during archive creation: {source}")
            for name, value in extras.items():
                archive.writestr(name, value, compress_type=zipfile.ZIP_DEFLATED)
        with zipfile.ZipFile(temporary) as archive:
            bad = archive.testzip()
            if bad or len(archive.namelist()) != len(names):
                raise ValueError(f"Archive integrity check failed: {bad}")
        result = {
            "path": destination.name,
            "sha256": file_hash(temporary),
            "bytes": temporary.stat().st_size,
            "entries": len(names),
            "zip_crc_passed": True,
        }
        temporary.replace(destination)
        return result
    finally:
        temporary.unlink(missing_ok=True)


def acceptance_manifest(verified: dict) -> dict:
    rows = []
    for item in verified["samples"]:
        best = item["best_available"]
        rows.append(
            {
                "family": item["family"],
                "sample": item["sample"],
                "archive_path": f"{item['family']}/{item['sample']}.mp4",
                "selected_seed": best["seed"],
                "selected_video": best["video"],
                "selected_video_sha256": best["video_sha256"],
                "passes_automated_acceptance": item["accepted_best"] is not None,
                "all_five_failed_acceptance": item["all_failed_acceptance"],
                "critical_failures": best.get("critical_failures", []),
                "critical_uncertainties": best.get("critical_uncertainties", []),
                "source_sha256": item["source_sha256"],
                "domain_id": item["domain_id"],
                "reference_sha256": item["reference_sha256"],
                "selection": item["selection"],
                "selection_sha256": item["selection_sha256"],
                "manual_veto": best.get("technical", {}).get("manual_veto"),
            }
        )
    return {
        "version": VERSION,
        "quality_certified": False,
        "selection_policy": "Retain best available for every source, including rejected sets.",
        "source_count": len(rows),
        "accepted_best_count": sum(r["passes_automated_acceptance"] for r in rows),
        "review_publication_identity": verified["review_publication_identity"],
        "samples": rows,
    }


def package(root: Path, workers: int = 4) -> dict:
    root = root.resolve()
    with ExitStack() as stack:
        stack.enter_context(stopped_writer(root, "controller.lock"))
        stack.enter_context(stopped_writer(root, "publisher.lock"))
        verified = _verify_locked(root, workers)
        report(root)
        stack.enter_context(stopped_writer(root, "gallery.lock"))
        manifest = acceptance_manifest(verified)
        write_json(root / "delivery/acceptance-manifest.json", manifest)
        selected_files = [
            (root / row["selected_video"], row["archive_path"], row["selected_video_sha256"])
            for row in manifest["samples"]
        ]
        note = (
            "500 best-available natural video candidates\n\n"
            "Each family/sample.mp4 is the current best available of five seeds "
            "for that original source ID.\n"
            "Some or all candidates may fail fidelity checks. "
            "Read acceptance-manifest.json before use.\n"
            "Passing automated review is not benchmark certification. "
            "Rejected best-available files are retained.\n"
            "The all-2500.zip archive contains original sources, "
            "other seeds, prompts, reviews and the gallery.\n"
        )
        selected = atomic_archive(
            root / "delivery/selected-500.zip",
            selected_files,
            {
                "acceptance-manifest.json": json.dumps(manifest, indent=2).encode(),
                "README.txt": note.encode(),
            },
        )
        cached = EvidenceCache(root)
        all_files = []
        for path in archive_files(root):
            relative = str(path.relative_to(root))
            actual = cached.sha(path)
            verified_artifact = verified["verified_artifacts"].get(relative)
            if verified_artifact and verified_artifact["sha256"] != actual:
                raise ValueError(f"Verified artifact changed before packaging: {relative}")
            all_files.append((path, relative, actual))
        complete = atomic_archive(root / "delivery/all-2500.zip", all_files, {})
        if publication_review_identity(root) != verified["review_publication_identity"]:
            raise ValueError("Review policy or manual rejection evidence changed during packaging")
        result = {
            "version": VERSION,
            "quality_certified": False,
            "manifest_sha256": verified["manifest_sha256"],
            "state_sha256": verified["state_sha256"],
            "review_publication_identity": verified["review_publication_identity"],
            "selected": selected,
            "all_candidates": complete,
            "selected_sources": 500,
            "current_seed_videos": 2500,
            "accepted_best_count": manifest["accepted_best_count"],
            "note": "Full archive also retains earlier attempts and segment media as provenance.",
        }
        write_json(root / "delivery/archives.json", result)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["verify", "package"])
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    result = (
        verify(args.root, args.workers)
        if args.command == "verify"
        else package(args.root, args.workers)
    )
    if args.command == "verify":
        result = {k: v for k, v in result.items() if k not in {"samples", "verified_artifacts"}}
    print(json.dumps(result))


if __name__ == "__main__":
    main()
