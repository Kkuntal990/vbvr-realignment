"""Minimal Gemini Interactions API client for the Omni photoreal pass.

Request shapes follow the ones that completed in the earlier Codex campaign
(``archive/wt-vbvr-natural-omni-v2v-codex-20260925:scripts/natural_omni/client.py``): inline
base64 media in a ``user_input`` envelope, ``task=edit`` for video, synchronous
(``background=false``, because background GETs have returned a spurious 400 "API key not valid"
since 2026-09-21).

Rules carried over from the failure record:

* The key travels only in the ``x-goog-api-key`` header and is scrubbed from every error message.
* 429 / 5xx / 408 are retried with exponential backoff and jitter, a bounded number of times.
  400 / 402 / 403 / 404 are never retried.
* A POST whose outcome is unknown (connection dropped or timed out after sending) is never
  re-sent automatically, because it may have been accepted.
* Media payloads never reach a log or a saved JSON; :func:`sanitize` swaps them for hashes.
"""

import base64
import hashlib
import json
import logging
import os
import random
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

API = "https://generativelanguage.googleapis.com/v1beta"
VIDEO_MODEL = "gemini-omni-1.1-flash"
IMAGE_MODEL = "gemini-3-pro-image"
TEXT_MODEL = "gemini-3.1-pro-preview"
JSON_IMAGE_PX = 768  # longest side of images sent to the text model
DEFAULT_KEYS_FILE = "~/.config/vbvr/google-keys.json"
RETRYABLE = {408, 429, 500, 502, 503, 504}
# Longest wait between retries of one call. The campaign lowers it: gemini-3-pro-image refused
# about 80% of calls as "high demand" (2026-10-07) whatever our rate, so long waits only idle
# the workers.
MAX_BACKOFF_S = 900.0
# Image and text calls are retried at least this many times (video calls keep their own count):
# with 4 in 5 image calls refused, 3 tries left most samples waiting on one step.
MIN_ATTEMPTS_NON_VIDEO = 0
IMAGE_PRO_ATTEMPTS = 6  # most tries of one Nano Banana Pro call before its caller falls back
MIME = {".mp4": "video/mp4", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}


class GoogleApiError(RuntimeError):
    """An API failure, with the HTTP status and the provider's status string (never the key)."""

    def __init__(self, message: str, status: int | None, provider_status: str | None = None):
        super().__init__(message)
        self.status = status
        self.provider_status = provider_status


class UnknownOutcomeError(RuntimeError):
    """The request may or may not have been accepted; never auto-resend it."""


@dataclass
class Key:
    """One pooled API key. ``secret`` is never printed; ``name`` is the loggable label."""

    name: str
    secret: str

    def __repr__(self) -> str:
        return f"Key({self.name})"


def load_keys(path: str | Path = DEFAULT_KEYS_FILE) -> list[Key]:
    """Read the key pool (``{"keys": [{"name", "api_key", ...}]}``)."""
    data = json.loads(Path(os.path.expanduser(str(path))).read_text())
    return [Key(entry["name"], entry["api_key"]) for entry in data["keys"]]


def media_part(path: Path) -> dict[str, Any]:
    """Inline media part for a local video or image."""
    mime = MIME[path.suffix.lower()]
    kind = "video" if mime.startswith("video/") else "image"
    return {"type": kind, "mime_type": mime, "data": base64.b64encode(path.read_bytes()).decode()}


def small_image_part(path: Path, longest: int = JSON_IMAGE_PX) -> dict[str, Any]:
    """Inline JPEG of an image scaled so its longest side is at most ``longest`` pixels."""
    import cv2  # local: the client is otherwise stdlib-only

    image = cv2.imread(str(path))
    scale = longest / max(image.shape[:2])
    if scale < 1:
        size = (round(image.shape[1] * scale), round(image.shape[0] * scale))
        image = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
    ok, data = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 90])
    if not ok:
        raise ValueError(f"cannot encode {path}")
    return {"type": "image", "mime_type": "image/jpeg", "data": base64.b64encode(data).decode()}


def envelope(parts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Wrap parts in the ``user_input`` envelope."""
    return [{"type": "user_input", "content": parts}]


def video_edit_request(
    guide: Path,
    prompt: str,
    reference: Path | list[Path] | None = None,
    task: str | None = "edit",
    frame_roles: bool = False,
    first_frame: Path | None = None,
    thinking: str | None = None,
) -> dict[str, Any]:
    """Omni edit of ``guide``, with optional images.

    Images are appearance references (``<IMAGE_REF_n>@Image{n+1}``, the documented form, with the
    video declared as ``<VIDEO_0>@Video1``) unless ``frame_roles`` is set: then two images are
    declared ``<FIRST_FRAME>@Image1 <LAST_FRAME>@Image2`` and the video is sent undeclared, the
    form the natural-alt-ff line used (it cured O-15's re-staged opening; undocumented together
    with an edit video).

    ``aspect_ratio`` is deliberately absent: with ``task=edit`` it is rejected (HTTP 400).
    ``task=None`` leaves the task to the model (Google: setting it "adds some constraints").
    """
    references = (
        [] if reference is None else [reference] if isinstance(reference, Path) else reference
    )
    if first_frame is not None and references:
        raise ValueError("first_frame is probed alone, without other references")
    if first_frame is not None:
        references = [first_frame]
    parts = [media_part(guide)] + [media_part(path) for path in references]
    if first_frame is not None:
        # Undocumented: an edit source plus a first frame (plan section 11), probed as its own arm.
        roles = "[# Sources <VIDEO_0>@Video1 <FIRST_FRAME>@Image1]"
    elif frame_roles:
        if len(references) != 2:
            raise ValueError("frame roles need exactly a first and a last image")
        roles = "[# Sources <VIDEO_0>@Video1 <FIRST_FRAME>@Image1 <LAST_FRAME>@Image2]"
    else:
        roles = "[# Sources <VIDEO_0>@Video1]"
        if references:
            refs = " ".join(f"<IMAGE_REF_{i}>@Image{i + 1}" for i in range(len(references)))
            roles += f" [# References {refs}]"
    parts.append({"type": "text", "text": f"{roles}\n{prompt}"})
    body: dict[str, Any] = {
        "model": VIDEO_MODEL,
        "input": envelope(parts),
        "response_format": {"type": "video", "resolution": "720p", "delivery": "inline"},
        "store": True,
        "background": False,
    }
    config: dict[str, Any] = {}
    if task is not None:
        config["video_config"] = {"task": task}
    if thinking:
        config["thinking_level"] = thinking
    if config:
        body["generation_config"] = config
    return body


def video_generate_request(
    first: Path,
    prompt: str,
    last: Path | None = None,
    aspect_ratio: str = "16:9",
    duration_s: int | None = None,
    thinking: str | None = "high",
    video_refs: list[Path] | None = None,
) -> dict[str, Any]:
    """Omni generation from a first frame (image-to-video), optionally ending on ``last``.

    No source video: the model makes the motion itself, as WorldReasonBench and VIPE use these
    models (one photograph plus a prompt). Roles are ``<FIRST_FRAME>`` and ``<LAST_FRAME>`` in a
    ``[# Sources ...]`` declaration. From Google's Omni docs (research 2026-09-28): the duration is
    a string of whole seconds ("4s", 3-10; an integer is a 400 "Invalid input at
    'response_format'"); a first + last frame pair is ``task: image_to_video``; and
    ``thinking_level`` ("low"/"high") sets how much the model plans physics and interactions.
    ``video_refs`` are ``<VIDEO_REF_n>`` clips (at most three, three seconds each; Google: they
    "work best with likenesses"), placed after the images as Google's own tool orders parts.
    """
    images = [first] if last is None else [first, last]
    videos = video_refs or []
    roles = "<FIRST_FRAME>@Image1" + ("" if last is None else " <LAST_FRAME>@Image2")
    declaration = f"[# Sources {roles}]"
    if videos:
        refs = " ".join(f"<VIDEO_REF_{i}>@Video{i + 1}" for i in range(len(videos)))
        declaration += f" [# References {refs}]"
    parts = [media_part(path) for path in images + videos]
    parts.append({"type": "text", "text": f"{declaration}\n{prompt}"})
    response_format: dict[str, Any] = {
        "type": "video",
        "resolution": "720p",
        "delivery": "inline",
        "aspect_ratio": aspect_ratio,
    }
    if duration_s is not None:
        response_format["duration"] = f"{int(duration_s)}s"
    body: dict[str, Any] = {
        "model": VIDEO_MODEL,
        "input": envelope(parts),
        "response_format": response_format,
        "store": True,
        "background": False,
    }
    config: dict[str, Any] = {}
    if last is not None:
        config["video_config"] = {"task": "image_to_video"}
    if thinking:
        config["thinking_level"] = thinking
    if config:
        body["generation_config"] = config
    return body


def continue_request(
    previous_id: str, prompt: str, thinking: str | None = "high"
) -> dict[str, Any]:
    """A follow-up turn on a stored Omni interaction (``previous_interaction_id``).

    No ``task``: Google's cookbook says an explicit task "prevents you from chaining edits", and
    its own script drops ``task`` whenever ``previous_interaction_id`` is set. The turn must use
    the key (project) that made the first interaction.
    """
    body: dict[str, Any] = {
        "model": VIDEO_MODEL,
        "input": prompt,
        "previous_interaction_id": previous_id,
        "response_format": {"type": "video", "resolution": "720p", "delivery": "inline"},
        "store": True,
        "background": False,
    }
    if thinking:
        body["generation_config"] = {"thinking_level": thinking}
    return body


FALLBACK_IMAGE_MODEL = "gemini-3.1-flash-image"  # Nano Banana 2; used when Pro hangs


def image_edit_request(
    image: Path | list[Path], prompt: str, aspect_ratio: str = "16:9", model: str = IMAGE_MODEL
) -> dict[str, Any]:
    """Nano Banana edit of one image, optionally with more images (JPEG output only)."""
    images = [image] if isinstance(image, Path) else image
    return {
        "model": model,
        "input": envelope([media_part(p) for p in images] + [{"type": "text", "text": prompt}]),
        "response_format": {
            "type": "image",
            "mime_type": "image/jpeg",
            "image_size": "2K",
            "aspect_ratio": aspect_ratio,
        },
        "store": False,
        "background": False,
    }


def json_request(
    images: list[Path], prompt: str, schema: dict[str, Any], model: str = TEXT_MODEL
) -> dict[str, Any]:
    """Vision-language request answered as JSON under ``schema``.

    Images go as small JPEGs: Gemini 3.1 Pro hung for 10 min on a 1024x1024 PNG on 4 of 5 keys and
    answered the same question in 5 s from a 512-pixel JPEG (2026-09-29; WorldReasonBench saw the
    same on a 1280x720 PNG).
    """
    parts = [
        small_image_part(p) if p.suffix.lower() in (".png", ".jpg", ".jpeg") else media_part(p)
        for p in images
    ] + [{"type": "text", "text": prompt}]
    return {
        "model": model,
        "input": envelope(parts),
        "response_format": {"type": "text", "mime_type": "application/json", "schema": schema},
        "store": False,
        "background": False,
    }


def sanitize(value: Any) -> Any:
    """Copy of a request/response with every inline ``data`` payload replaced by its hash."""
    if isinstance(value, list):
        return [sanitize(item) for item in value]
    if not isinstance(value, dict):
        return value
    clean = {key: sanitize(item) for key, item in value.items() if key != "data"}
    if isinstance(value.get("data"), str):
        raw = base64.b64decode(value["data"])
        clean.update(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
    return clean


def _post_once(body: dict[str, Any], key: Key, timeout: float) -> dict[str, Any]:
    """One POST to ``/interactions``; classify every failure."""
    request = urllib.request.Request(
        f"{API}/interactions",
        data=json.dumps(body).encode(),
        headers={"x-goog-api-key": key.secret, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as exc:
        text = exc.read().decode(errors="replace").replace(key.secret, "[REDACTED]")
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):  # a 401 body is a one-element list (key-05, 2026-10-02)
                parsed = parsed[0] if parsed and isinstance(parsed[0], dict) else {}
            error = parsed.get("error", {}) if isinstance(parsed, dict) else {}
        except ValueError:
            error = {}
        message = str(error.get("message", text))[:500]
        raise GoogleApiError(
            f"HTTP {exc.code} ({key.name}): {message}", exc.code, error.get("status")
        ) from None
    except (TimeoutError, socket.timeout, ConnectionError, urllib.error.URLError) as exc:
        raise UnknownOutcomeError(f"{type(exc).__name__} after sending ({key.name})") from None


def interact(
    body: dict[str, Any],
    key: Key,
    timeout: float = 1200.0,
    attempts: int = 6,
    base_delay: float = 30.0,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """POST an interaction, retrying only responses that are safe to retry.

    Args:
        body: Request body.
        key: Key to use; an interaction stays pinned to it.
        timeout: Socket timeout per attempt (Omni can take many minutes).
        attempts: Maximum POSTs for retryable HTTP statuses.
        base_delay: First backoff in seconds (doubles, capped at 15 min, with jitter).

    Returns:
        (response, log) where log records attempts, statuses and elapsed seconds.
    """
    log: dict[str, Any] = {"key": key.name, "attempts": []}
    if body.get("model") == IMAGE_MODEL:
        # Nano Banana Pro has a fallback (Nano Banana 2), so it gets few tries, not many: 12 tries
        # held every image on the refusing model and 4% of calls got through (2026-10-07)
        attempts = min(attempts, IMAGE_PRO_ATTEMPTS)
    elif body.get("model") != VIDEO_MODEL:
        attempts = max(attempts, MIN_ATTEMPTS_NON_VIDEO)
    for attempt in range(1, attempts + 1):
        started = time.monotonic()
        try:
            response = _post_once(body, key, timeout)
        except GoogleApiError as exc:
            log["attempts"].append(
                {"status": exc.status, "provider_status": exc.provider_status,
                 "elapsed_s": round(time.monotonic() - started, 1), "error": str(exc)[:300]}
            )  # fmt: skip
            if exc.status not in RETRYABLE or attempt == attempts:
                raise
            delay = min(MAX_BACKOFF_S, base_delay * 2 ** (attempt - 1)) * random.uniform(0.8, 1.2)
            logger.warning("%s; retrying in %.0f s", exc, delay)
            time.sleep(delay)
            continue
        log["attempts"].append({"status": 200, "elapsed_s": round(time.monotonic() - started, 1)})
        return response, log
    raise AssertionError("unreachable")


def output_parts(response: dict[str, Any], kind: str) -> list[dict[str, Any]]:
    """Final model-output parts of ``kind`` (never echoed inputs or thought parts)."""
    return [
        part
        for step in response.get("steps", [])
        if step.get("type") == "model_output"
        for part in step.get("content", [])
        if part.get("type") == kind
    ]


def output_bytes(response: dict[str, Any], kind: str, key: Key) -> bytes:
    """Bytes of the last model-output ``kind`` part (inline data or a Files API URI)."""
    parts = [p for p in output_parts(response, kind) if p.get("data") or p.get("uri")]
    if not parts:
        raise RuntimeError(f"interaction returned no {kind} output")
    part = parts[-1]
    if part.get("data"):
        return base64.b64decode(part["data"])
    uri = part["uri"]
    if "generativelanguage.googleapis.com" in uri and "/files/" in uri:
        file_id = uri.split("/files/")[-1].split(":")[0].split("?")[0]
        uri = f"{API}/files/{file_id}:download?alt=media"
    request = urllib.request.Request(uri, headers={"x-goog-api-key": key.secret})
    with urllib.request.urlopen(request, timeout=300) as response:
        return response.read()


def output_text(response: dict[str, Any]) -> str:
    """Concatenated model-output text."""
    return "".join(part.get("text", "") for part in output_parts(response, "text"))
