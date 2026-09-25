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


class GoogleAPIError(RuntimeError):
    """Retain nonsecret HTTP diagnostics without changing the retry decision."""

    def __init__(self, message: str, evidence: dict):
        super().__init__(message)
        self.evidence = evidence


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


def request_allowance(ledger: Path, default: float) -> tuple[float, dict]:
    """Read an optional run-local request allowance, independently of provider billing."""
    path = ledger.parent / "request-allowance.json"
    if not path.exists():
        return default, {}
    raw = path.read_bytes()
    policy = json.loads(raw)
    maximum = policy.get("max_internal_reservation")
    if (
        policy.get("version") != "campaign-request-allowance-v1"
        or policy.get("financial_spend_cap") is not False
        or type(maximum) not in {int, float}
        or not 0 < maximum <= 100000
        or not str(policy.get("reason", "")).strip()
    ):
        raise ValueError("Invalid explicit campaign request allowance")
    return maximum, {
        "allowance_policy_sha256": hashlib.sha256(raw).hexdigest(),
        "internal_reservation_ceiling": maximum,
        "financial_spend_cap": False,
    }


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
    def sanitize(value: Any) -> Any:
        if isinstance(value, list):
            return [sanitize(item) for item in value]
        if not isinstance(value, dict):
            return value
        clean = {key: sanitize(item) for key, item in value.items() if key != "data"}
        if "data" in value:
            raw = base64.b64decode(value["data"])
            clean.update(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
        return clean

    return {**request, "input": sanitize(request["input"])}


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
        error = {}
        try:
            error = json.loads(exc.read()).get("error", {})
            message = str(error.get("message", "request rejected")).replace(key, "[REDACTED]")
        except (ValueError, AttributeError):
            message = "non-JSON error response"
        if not isinstance(error, dict):
            error = {}
        def clean(value):
            return str(value).replace(key, "[REDACTED]")[:160] if value is not None else None

        details = error.get("details", [])
        if not isinstance(details, list):
            details = []
        evidence = {
            "http_status": exc.code,
            "final_host": clean(urlparse(exc.url).hostname),
            "provider_code": clean(error.get("code")),
            "provider_status": clean(error.get("status")),
            "provider_reasons": [clean(detail["reason"]) for detail in details
                                 if isinstance(detail, dict) and "reason" in detail],
        }
        raise GoogleAPIError(f"Google HTTP {exc.code}: {message[:600]}", evidence) from None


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
    explicit_parent = directory / "explicit-retry-parent.json"
    if explicit_parent.exists():
        grant = json.loads(explicit_parent.read_text())
        if grant.get("request_sha256") != fingerprint:
            raise ValueError("Explicit retry request changed; inspect the reviewed grant")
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
    credential_pin = {}
    pool_file = os.environ.get("GOOGLE_API_KEYS_FILE")
    if prior.get("credential_id") and not pool_file:
        raise RuntimeError("Resuming this interaction requires its Google key file")
    if pool_file and (not prior or prior.get("credential_id")):
        from .credentials import select_credential

        avoid_identifier = None
        if explicit_parent.exists() and not prior:
            parent_number = grant.get("parent_attempt")
            if isinstance(parent_number, int):
                parent_path = directory.parent / f"attempt-{parent_number:02d}" / "response.json"
                parent = json.loads(parent_path.read_text()) if parent_path.exists() else {}
                if parent.get("http_error", {}).get("http_status") == 401:
                    avoid_identifier = parent.get("credential_id")
        credential = select_credential(
            Path(pool_file), f"{request['model']}|{fingerprint}|{directory.resolve()}",
            prior=prior if prior else None, avoid_identifier=avoid_identifier,
        )
        key, credential_pin = credential.api_key, credential.provenance()
    else:
        # Legacy in-flight interactions retain their original single credential.
        key = api_key()
    start = time.monotonic()
    if prior:
        response = request_json(f"{API}/interactions/{prior['interaction_id']}", key)
        record = prior
    else:
        reservation = {"image": 0.50, "video": 2.00, "text": 0.25}[kind]
        ceiling, allowance_provenance = request_allowance(ledger, budget)
        ledger.parent.mkdir(parents=True, exist_ok=True)
        with ledger.with_suffix(".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            entries = json.loads(ledger.read_text()) if ledger.exists() else []
            if sum(e["reserved_usd"] for e in entries) + reservation > ceiling:
                raise RuntimeError("Pilot reservation budget reached")
            entries.append(
                {
                    "directory": str(directory),
                    "reserved_usd": reservation,
                    "model": request["model"],
                    "request_sha256": fingerprint,
                    **credential_pin,
                    **allowance_provenance,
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
            **credential_pin,
        }
        write_json(report_path, record)
        try:
            response = request_json(f"{API}/interactions", key, request)
        except Exception as exc:
            record.update(
                status="request_failed_or_unknown", error=str(exc).replace(key, "[REDACTED]"),
                elapsed_s=round(time.monotonic() - start, 2),
                finished_at_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            )
            if isinstance(exc, GoogleAPIError):
                record["http_error"] = exc.evidence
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
    # Background creation returns an ID before media is ready. Persist that ID
    # before polling so an interrupted worker can resume without another POST.
    poll_deadline = time.monotonic() + 900
    while response.get("status") in {"in_progress", "queued"}:
        if not record.get("interaction_id"):
            raise RuntimeError("Pending interaction returned no ID; outcome unknown")
        if time.monotonic() >= poll_deadline:
            raise TimeoutError("Interaction still pending; resume by its saved ID")
        time.sleep(10)
        response = request_json(f"{API}/interactions/{record['interaction_id']}", key)
        record.update(
            api_status=response.get("status"),
            usage=response.get("usage", {}),
            elapsed_s=round(time.monotonic() - start, 2),
        )
        write_json(report_path, record)
    if response.get("status") in {"failed", "cancelled", "requires_action"}:
        raise RuntimeError(f"Interaction ended with status {response['status']}; see saved ID")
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
        finished_at_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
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
