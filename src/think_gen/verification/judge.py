"""Two-stage Gemini video review, with hashed evidence and bounded, resumable calls."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import socket
from pathlib import Path
from time import sleep
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .core import GATES, QUALITIES, write_json

API = "https://generativelanguage.googleapis.com/v1beta/interactions"
MAX_ATTEMPTS = 3


class NoRedirect(HTTPRedirectHandler):
    """An authenticated model call must never redirect to another host."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def media(path: Path, kind: str, fps: float | None = None) -> dict:
    """Create explicit media input, including video sampling rate."""
    part = {
        "type": kind,
        "mime_type": "video/mp4" if kind == "video" else "image/png",
        "data": base64.b64encode(path.read_bytes()).decode(),
    }
    if fps is not None:
        part["processing"] = {"type": "static", "fps": fps}
    return part


def text_part(value: str) -> dict:
    """Create one text input."""
    return {"type": "text", "text": value}


def sanitize(value: Any) -> Any:
    """Replace media payloads with hashes; never persist credentials."""
    if isinstance(value, list):
        return [sanitize(v) for v in value]
    if not isinstance(value, dict):
        return value
    clean = {k: sanitize(v) for k, v in value.items() if k != "data"}
    if "data" in value:
        raw = base64.b64decode(value["data"])
        clean.update(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
    return clean


def call(
    request: dict, directory: Path, timeout: int = 240, max_attempts: int | None = None
) -> dict:
    """Cache successful calls and bound recovery from transient provider/network failures.

    Attempt records survive resumes. A timeout may have reached the provider; it is
    recorded as uncertain and consumes an attempt. There are no unbounded retries.
    """
    max_attempts = MAX_ATTEMPTS if max_attempts is None else max_attempts
    clean = sanitize(request)
    fingerprint = hashlib.sha256(json.dumps(clean, sort_keys=True).encode()).hexdigest()
    # Content-addressed cache prevents stale observations after a prompt/media/model change.
    directory = directory / fingerprint
    response_path = directory / "response.json"
    attempted = 0
    if response_path.exists():
        prior = json.loads(response_path.read_text())
        if prior.get("status") == "completed":
            return prior
        attempted = prior.get("attempt", 1)
        if prior.get("status") == "requesting":
            raise RuntimeError(f"Prior API call still unresolved; inspect {response_path}")
        if not prior.get("retryable", False) or attempted >= max_attempts:
            raise RuntimeError(
                f"Prior API attempts exhausted/nonretryable; inspect {response_path}"
            )
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    key_path = Path.home() / ".config/gemini.key"
    if not key and key_path.exists():
        key = key_path.read_text().strip()
    if not key:
        raise RuntimeError("No existing Gemini credential available")
    write_json(directory / "request.json", clean)
    attempt = attempted + 1
    write_json(
        response_path,
        {"status": "requesting", "request_sha256": fingerprint, "attempt": attempt},
    )
    req = Request(
        API,
        data=json.dumps(request).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
    )
    try:
        with build_opener(NoRedirect()).open(req, timeout=timeout) as response:
            raw = json.load(response)
        parts = [
            p
            for s in raw.get("steps", [])
            if s.get("type") == "model_output"
            for p in s.get("content", [])
            if p.get("type") == "text"
        ]
        # Some endpoint versions expose the same final parts directly as outputs.
        if not parts:
            parts = [p for p in raw.get("outputs", []) if p.get("type") == "text"]
        final = "\n".join(p["text"] for p in parts if p.get("text"))
        if final.startswith("```"):
            final = final.split("\n", 1)[1].rsplit("```", 1)[0]
        result = json.loads(final)
        record = {
            "status": "completed",
            "request_sha256": fingerprint,
            "model": raw.get("model", request["model"]),
            "interaction_id": raw.get("id"),
            "usage": raw.get("usage", {}),
            "result": result,
            "attempt": attempt,
        }
        write_json(directory / "provider-response.json", raw)
        write_json(response_path, record)
        write_json(directory / f"attempt-{attempt}.json", record)
        return record
    except Exception as exc:
        if isinstance(exc, HTTPError):
            message = f"HTTP {exc.code}: {exc.read().decode(errors='replace')[:700]}"
        else:
            message = str(exc)
        message = message.replace(key, "[REDACTED]")
        retryable = (isinstance(exc, HTTPError) and exc.code in {429, 500, 502, 503, 504}) or (
            not isinstance(exc, HTTPError)
            and isinstance(exc, (URLError, TimeoutError, socket.timeout))
        )
        failure = {
            "status": "failed_or_unknown",
            "error": message,
            "request_sha256": fingerprint,
            "attempt": attempt,
            "retryable": retryable,
            "provider_completion_unknown": not isinstance(exc, HTTPError),
        }
        write_json(
            response_path,
            failure,
        )
        write_json(directory / f"attempt-{attempt}.json", failure)
        if retryable and attempt < max_attempts:
            sleep(5 * attempt)
            # Pass the original cache parent: the request hash is appended inside call().
            return call(request, directory.parent, timeout, max_attempts)
        raise RuntimeError(message) from None


def obj(properties: dict) -> dict:
    """A closed-shape JSON object schema."""
    return {"type": "object", "properties": properties, "required": list(properties)}


STRING = {"type": "string"}
BOX = {"type": "array", "items": {"type": "number"}}
QUALITY_SCHEMA = obj({k: obj({"score": {"type": "integer"}, "reason": STRING}) for k in QUALITIES})
OBSERVATION_SCHEMA = obj(
    {
        "initial_description": STRING,
        "final_description": STRING,
        "events": {"type": "array", "items": obj({"time": {"type": "number"}, "event": STRING})},
        "quality": QUALITY_SCHEMA,
        "unique_final_result": {"type": "boolean"},
        "final_result_bbox": BOX,
        "final_result_description": STRING,
        "isolated_refracted_ray": {"type": "boolean"},
        "refracted_ray_bbox": BOX,
        "horizontal_interface_overhead_view": {"type": "boolean"},
        "uncertainties": {"type": "array", "items": STRING},
    }
)
COMPARE_SCHEMA = obj(
    {
        "checks": obj(
            {
                k: obj(
                    {
                        "status": {"type": "string", "enum": ["PASS", "FAIL", "REVIEW"]},
                        "reason": STRING,
                        "times": {"type": "array", "items": {"type": "number"}},
                    }
                )
                for k in GATES
            }
        ),
        "summary": STRING,
    }
)


def payload(model: str, inputs: list, schema: dict) -> dict:
    """Use the existing project's Google Interactions text/JSON protocol."""
    return {
        "model": model,
        "input": inputs,
        "response_format": {"type": "text", "mime_type": "application/json", "schema": schema},
        "generation_config": {"temperature": 0},
        "store": False,
        "background": False,
    }


def observe(video: Path, evidence: Path, facts: dict, model: str, fps: float, cache: Path) -> dict:
    """Describe the candidate without reference answers or previous verdicts."""
    prompt = (
        "Observe this generated video independently. No desired outcome is supplied. Describe "
        "what is actually visible, initially, through key events and at the ACTUAL last frame. "
        "Do not infer an object's presence from what would make sense. Record event times in "
        "seconds. Assess four quality dimensions from 1 (broken), 2 (major defect), 3 (noticeable "
        "defect/ambiguous), 4 (minor defects but clear/convincing), 5 (clean/convincing). Use 0 "
        "if unavailable. Clarity = readable task objects; appearance = convincing photographic "
        "natural setting/materials; temporal = flicker/scene/identity consistency; motion = "
        "coherent observable motion, allowing small imperfections and true abrupt contacts. "
        "Quality does not mean task success. Do not reward a frozen clip for motion. Black side "
        "bars aside, explicitly inspect duplication, unexplained object size changes, papers "
        "or other objects vanishing away from contact, and agents stopping beside a target. "
        "A large unexplained change in object size in a fixed overhead view is a major "
        "temporal defect (score 2), even if its animation is smooth. Do not summarize an "
        "intended story as though it occurred. Check the supplied stills carefully. Black side "
        "bars and a fixed overhead view are allowed. A real tabletop puzzle can be photographic. "
        "State uncertainties instead of inventing fine measurements. If the video ends in one "
        "unambiguous merged/resulting colored object or spot, provide its bounding box in full "
        "image coordinates [left,top,right,bottom], normalized 0..1 INCLUDING side bars; otherwise "
        "unique_final_result=false and []. For optics only, box the straight refracted segment "
        "BELOW the interface, excluding the incident ray, and indicate whether the interface is "
        "horizontal under an overhead view. Keep boxes tight but include the full object/segment. "
        "A moving unrelated object is not a merged result. Boxes derive only from observed pixels. "
        f"Duration {facts['duration']:.4f}s; actual last frame {facts['last_frame_time']:.4f}s. "
        "The following images show the opening and three late frames, ending with the actual "
        "last decoded frame. Video sampling is explicitly requested at the recorded FPS."
    )
    inputs = [text_part(prompt), media(video, "video", min(fps, facts["fps"]))]
    inputs += [text_part("Opening"), media(evidence / "first.png", "image")]
    for i, time in enumerate(facts["terminal_times"]):
        inputs += [
            text_part(f"Candidate terminal evidence t={time:.4f}s"),
            media(evidence / f"terminal-{i}.png", "image"),
        ]
    return call(payload(model, inputs, OBSERVATION_SCHEMA), cache / "observe")


def compare(
    video: Path,
    source: Path,
    evidence: Path,
    reference: Path,
    facts: dict,
    reference_facts: dict,
    contract: dict,
    observation: dict,
    model: str,
    fps: float,
    cache: Path,
) -> dict:
    """Compare observed states with a frozen task contract in a separate call."""
    # Source path is provenance, not a semantic signal needed by the model.
    clean_contract = {k: v for k, v in contract.items() if k != "source"}
    clean_contract["reference_metadata"] = contract["source"].get("metadata", {})
    clean_contract["original_task_prompt"] = contract["source"].get("prompt", "")
    parameters = contract["source"].get("metadata", {}).get("parameters", {})
    if contract["family"] in {"O-15", "O-17"}:
        clean_contract["coordinate_convention"] = (
            "initial_center/final_center are [x,y] in a 1024-square scene, x increasing RIGHT "
            "and y increasing DOWN. They are not row/column indices. x<512 is the LEFT half. "
            "Remove only known side bars before coordinate comparison."
        )
        clean_contract["final_centers_scene_normalized"] = [
            [x / 1024 for x in o["final_center"]]
            for o in parameters.get("objects", [])
            if "final_center" in o
        ]
    prompt = (
        "Compare REFERENCE abstract task video and CANDIDATE natural video using the frozen "
        "contract. These are separate videos; do not describe reference events as candidate "
        "observations. Never use previous reviews (none are supplied). Candidate observation "
        "was obtained independently and may itself contain errors: verify it against pixels. "
        "Return six gates: initial (same initial problem), identity (permanence/count), "
        "attributes (required object-attribute binding), final (all final predicates), "
        "transition (essential events/path legality), ending (observable consistent endpoint). "
        "Every PASS or FAIL needs candidate timestamps and concrete evidence. REVIEW any "
        "unobservable or uncertain requirement, especially small geometry or uncountable events. "
        "Do not infer confidence from a plausible story. The source is authoritative about "
        "task logic, but strict rendered trajectory/timing equality is explicitly relaxed. "
        "No candidate generation prompt is supplied, because intended outcomes are not evidence. "
        "An agent may be a robot/vehicle, a reward a colored paper/object, and abstract dots "
        "may become natural objects or lights. These mappings do not authorize extra objects. "
        "A permitted changed object class or cosmetic color is not itself a failure. "
        "Do not require a moving agent when the source represents a path by cumulative dots; "
        "a moving natural agent may show the same legal route. Small border/texture differences "
        "are allowed, but changed maze connectivity or initial grid cells are not. "
        "For color/angle continuous accuracy, report clear contradictions, but leave uncertain "
        "precision to numeric tests: do not claim a measured delta-E or angle. For O-17 the "
        "color numeric gate runs separately; semantic final can pass only when ONE merged "
        "result at the right position is visible. For O-18 final direction precision is "
        "separately checked when extractable; state if coarse structure/completion is correct. "
        "The actual last candidate image is supplied: do not substitute a best intermediate "
        "frame. Endpoint stability means no contradictory later state; it does not mean all "
        "families need equal duration. A jump-cut to the right result is not task completion.\n"
        + "CONTRACT:\n"
        + json.dumps(clean_contract)
        + "\nINDEPENDENT CANDIDATE OBSERVATIONS:\n"
        + json.dumps(observation)
        + f"\nCandidate last frame: {facts['last_frame_time']:.4f}s."
    )
    inputs = [
        text_part(prompt),
        text_part("REFERENCE abstract video"),
        media(source, "video", min(fps, reference_facts["fps"])),
        text_part("REFERENCE actual final frame"),
        media(reference / "terminal-2.png", "image"),
        text_part("CANDIDATE natural video"),
        media(video, "video", min(fps, facts["fps"])),
        text_part("CANDIDATE actual opening frame: count ALL task objects here"),
        media(evidence / "first.png", "image"),
    ]
    for i, time in enumerate(facts["terminal_times"]):
        inputs += [
            text_part(f"CANDIDATE terminal frame {time:.4f}s"),
            media(evidence / f"terminal-{i}.png", "image"),
        ]
    return call(payload(model, inputs, COMPARE_SCHEMA), cache / "compare")
