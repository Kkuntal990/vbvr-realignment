"""Resumable, bounded Google Interactions requests with media and provenance."""

from __future__ import annotations

import base64
import fcntl
import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

API = "https://generativelanguage.googleapis.com/v1beta"
IMAGE_MODEL = "gemini-3-pro-image"
VIDEO_MODEL = "gemini-omni-1.1-flash"


class SafeRedirect(HTTPRedirectHandler):
    """Do not forward a Google credential when a media download redirects hosts."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected and urlparse(newurl).hostname != urlparse(req.full_url).hostname:
            redirected.remove_header("X-goog-api-key")
        if urlparse(newurl).scheme != "https":
            raise ValueError("Refusing a non-HTTPS redirect")
        return redirected


def urlopen(request: Request, timeout: int):
    """Open a request with credential-safe redirects."""
    return build_opener(SafeRedirect()).open(request, timeout=timeout)


def write_json(path: Path, value: Any) -> None:
    """Atomically persist a JSON value."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, indent=2) + "\n")
    temp.replace(path)


def sha256(path: Path) -> str:
    """Hash an input or output file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def api_key() -> str:
    """Load the existing credential in memory without passing it on the command line."""
    key = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
    if not key:
        path = Path.home() / ".config/gemini.key"
        key = path.read_text().strip() if path.is_file() else None
    if not key:
        raise RuntimeError("Google key missing from environment and ~/.config/gemini.key")
    return key


def media(path: Path, kind: str) -> dict[str, str]:
    """Encode one local input; preserve the explicit media type."""
    mime = "video/mp4" if kind == "video" else "image/png"
    return {"type": kind, "mime_type": mime, "data": base64.b64encode(path.read_bytes()).decode()}


def video_request(
    source: Path, reference: Path | None, prompt: str, duration: float
) -> dict[str, Any]:
    """Build a single-source edit request, optionally with a separate appearance image."""
    if not 3 <= duration <= 10:
        raise ValueError(f"Source duration {duration:g}s is outside this pilot's 3–10s contract")
    inputs = [media(source, "video")]
    roles = "[# Sources <VIDEO_0>@Video1]"
    if reference is not None:
        inputs.append(media(reference, "image"))
        roles += " [# References <IMAGE_REF_0>@Image1]"
    inputs.append({"type": "text", "text": roles + "\n" + prompt})
    return {
        "model": VIDEO_MODEL,
        "input": inputs,
        "response_format": {
            "type": "video",
            "resolution": "720p",
            "delivery": "inline",
        },
        "generation_config": {"video_config": {"task": "edit"}},
        "store": True,
        "background": False,
    }


def image_request(source: Path, style: Path | None, prompt: str) -> dict[str, Any]:
    """Build a whole-frame image edit with an optional, separately assigned style image."""
    inputs = [media(source, "image")]
    if style is not None:
        inputs.append(media(style, "image"))
    inputs.append({"type": "text", "text": prompt})
    return {
        "model": IMAGE_MODEL,
        "input": inputs,
        "response_format": {
            "type": "image",
            "mime_type": "image/jpeg",
            "image_size": "2K",
            "aspect_ratio": "1:1",
        },
        "store": True,
        "background": False,
    }


def output_media(response: dict[str, Any], kind: str) -> dict[str, Any]:
    """Read final model-output media, never an echoed input or a thought image."""
    candidates = [
        part
        for step in response.get("steps", [])
        if step.get("type") == "model_output"
        for part in step.get("content", [])
        if part.get("type") == kind and (part.get("data") or part.get("uri"))
    ]
    if not candidates:
        raise RuntimeError(f"Interaction returned no final {kind} output")
    return candidates[-1]


def sanitized_request(request: dict[str, Any]) -> dict[str, Any]:
    """Keep request settings and prompts, substituting hashes for large media payloads."""
    result = dict(request)
    result["input"] = []
    for part in request["input"]:
        clean = {k: v for k, v in part.items() if k != "data"}
        if "data" in part:
            raw = base64.b64decode(part["data"])
            clean.update(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
        result["input"].append(clean)
    return result


def request_json(url: str, key: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    """Call the Google API once; never automatically retry a possibly billed POST."""
    if not url.startswith(API + "/"):
        raise ValueError("Authenticated JSON requests must target the Google API")
    payload = json.dumps(body).encode() if body is not None else None
    req = Request(
        url, data=payload, headers={"x-goog-api-key": key, "Content-Type": "application/json"}
    )
    try:
        with urlopen(req, timeout=1200) as response:
            return json.load(response)
    except HTTPError as exc:
        try:
            error = json.loads(exc.read()).get("error", {})
            message = str(error.get("message", "request rejected")).replace(key, "[REDACTED]")
        except (ValueError, AttributeError):
            message = "non-JSON error response"
        raise RuntimeError(f"Google HTTP {exc.code}: {message[:600]}") from None


def save_media(part: dict[str, Any], destination: Path, key: str) -> None:
    """Save inline output or download Google-hosted output without leaking credentials."""
    if part.get("data"):
        raw = base64.b64decode(part["data"], validate=True)
    else:
        uri = part["uri"]
        parsed = urlparse(uri)
        if parsed.scheme != "https":
            raise ValueError("Expected an HTTPS output URI")
        host = parsed.hostname or ""
        if host == "generativelanguage.googleapis.com":
            if "/files/" in parsed.path:
                file_id = parsed.path.split("/files/")[-1].split(":")[0]
                deadline = time.monotonic() + 300
                while True:
                    info = request_json(f"{API}/files/{file_id}", key)
                    state = info.get("state")
                    if state == "ACTIVE":
                        break
                    if state == "FAILED" or time.monotonic() >= deadline:
                        raise RuntimeError(f"Output file processing: {state}")
                    time.sleep(3)
                uri = f"{API}/files/{file_id}:download?alt=media"
            headers = {"x-goog-api-key": key}
        elif host == "storage.googleapis.com" or host.endswith(".googleusercontent.com"):
            headers = {}
        else:
            raise ValueError(f"Unexpected output host: {host}")
        with urlopen(Request(uri, headers=headers), timeout=120) as response:
            raw = response.read()
    if not raw:
        raise RuntimeError("Empty generated media")
    temp = destination.with_suffix(destination.suffix + ".tmp")
    temp.write_bytes(raw)
    temp.replace(destination)


def _generate_unlocked(
    request: dict[str, Any],
    directory: Path,
    kind: str,
    ledger: Path,
    budget: float = 60.0,
) -> dict[str, Any]:
    """Persist request/output state and conservatively bound the smoke's request count.

    Successful identical requests resume from disk. Interrupted requests with an ID
    resume by GET. An interrupted POST without an ID is never blindly repeated.
    Reservations are planning bounds, not a provider-enforced billing limit.
    """
    if kind not in {"image", "video", "text"}:
        raise ValueError(f"Unsupported output kind: {kind}")
    directory.mkdir(parents=True, exist_ok=True)
    metadata = sanitized_request(request)
    fingerprint = hashlib.sha256(json.dumps(metadata, sort_keys=True).encode()).hexdigest()
    report_path = directory / "response.json"
    destination = directory / {"image": "raw.jpg", "video": "raw.mp4", "text": "raw.txt"}[kind]
    prior = json.loads(report_path.read_text()) if report_path.exists() else {}
    if prior and prior["request_sha256"] != fingerprint:
        raise ValueError(f"Request changed; choose a new attempt directory: {directory}")
    if prior.get("status") == "completed" and destination.is_file():
        if sha256(destination) != prior["output_sha256"]:
            raise RuntimeError(f"Output checksum changed: {destination}")
        return prior
    if prior and not prior.get("interaction_id"):
        raise RuntimeError(f"Unresolved prior request; use a new attempt after review: {directory}")
    key = api_key()
    start = time.monotonic()
    if prior:
        response = request_json(f"{API}/interactions/{prior['interaction_id']}", key)
        record = prior
    else:
        reservation = {"image": 0.50, "video": 2.00, "text": 0.25}[kind]
        ledger.parent.mkdir(parents=True, exist_ok=True)
        with ledger.with_suffix(".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            entries = json.loads(ledger.read_text()) if ledger.exists() else []
            if sum(e["reserved_usd"] for e in entries) + reservation > budget:
                raise RuntimeError("Pilot reservation budget reached")
            entries.append(
                {
                    "directory": str(directory),
                    "reserved_usd": reservation,
                    "model": request["model"],
                    "request_sha256": fingerprint,
                }
            )
            write_json(ledger, entries)
        write_json(directory / "request.json", metadata)
        record = {
            "request_sha256": fingerprint,
            "status": "requesting",
            "model": request["model"],
            "kind": kind,
            "started_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        write_json(report_path, record)
        try:
            response = request_json(f"{API}/interactions", key, request)
        except Exception as exc:
            record.update(
                status="request_failed_or_unknown", error=str(exc).replace(key, "[REDACTED]")
            )
            write_json(report_path, record)
            raise
    record.update(
        interaction_id=response.get("id"),
        api_status=response.get("status"),
        model=response.get("model", request["model"]),
        usage=response.get("usage", {}),
        elapsed_s=round(time.monotonic() - start, 2),
        status="received",
    )
    write_json(report_path, record)
    if kind == "text":
        final_text = "\n".join(
            part["text"]
            for step in response.get("steps", [])
            if step.get("type") == "model_output"
            for part in step.get("content", [])
            if part.get("type") == "text" and part.get("text")
        )
        if not final_text:
            raise RuntimeError("Interaction returned no final text output")
        temp = destination.with_suffix(".txt.tmp")
        temp.write_text(final_text)
        temp.replace(destination)
        part = {"mime_type": "text/plain"}
    else:
        part = output_media(response, kind)
        save_media(part, destination, key)
    record.update(
        status="completed",
        output=str(destination),
        output_sha256=sha256(destination),
        output_bytes=destination.stat().st_size,
        output_mime_type=part.get("mime_type"),
    )
    write_json(report_path, record)
    return record


def generate(
    request: dict[str, Any],
    directory: Path,
    kind: str,
    ledger: Path,
    budget: float = 60.0,
) -> dict[str, Any]:
    """Serialize a single attempt so two processes cannot submit it twice."""
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "request.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError(f"Request is already running: {directory}") from None
        return _generate_unlocked(request, directory, kind, ledger, budget)
