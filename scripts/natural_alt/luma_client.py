#!/usr/bin/env python3
"""Luma client for Arm L: Modify Video with an explicit structure-adherence dial.

Why Luma is the arm worth running against LTX.  Our measured stage-2 failure is
*over-transformation*: the guided LTX pass kept the answer in 1 of 5 clips, because pinning
frames constrains motion but nothing constrains appearance, and appearance IS the answer for
every family EvalKit scores on colour.  Modify Video is the only candidate with a dial
pointed at that failure -- nine modes from ``adhere_1`` (subtle retexture, output tracks the
source closely) through ``flex_*`` to ``reimagine_3`` (prompt drives the output).  That turns
"realism versus answer" from a hope into a curve we can sweep and measure.

It also takes ``first_frame``, so the stage-1 photographic plate goes in as the appearance
anchor while the Blender render supplies the motion -- which is the pipeline the owner
described, expressed in one API call.

**Two platform facts this module has to straddle.**  Modify Video lives on the Dream Machine
v1 API and wants ``media.url`` -- a *public* URL, with no upload endpoint of its own.  The
newer Agents API does have uploads (``POST /v1/files``, presigned).  Whether a file staged on
Agents is addressable from a Dream Machine generation is not documented either way, so
:func:`resolve_media_url` tries the upload and falls back to an explicit ``--public-base``,
and reports which route it took rather than guessing silently.

stdlib only, on purpose: this runs from a laptop or a 2-CPU monitor pod, and the presigned
flow is plain JSON plus one PUT.

Example:
    export LUMA_API_KEY=luma-...
    python scripts/natural_alt/luma_client.py --check
"""

from __future__ import annotations

import argparse
import json
import logging
import mimetypes
import os
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

DREAM_BASE = "https://api.lumalabs.ai/dream-machine/v1"
AGENTS_BASE = "https://agents.lumalabs.ai/v1"

MODELS: tuple[str, ...] = ("ray-2", "ray-flash-2")
MAX_SECONDS: dict[str, float] = {"ray-2": 10.0, "ray-flash-2": 15.0}
MAX_BYTES = 100 * 1024 * 1024

# Ordered weakest-transformation-first, which is also strongest-answer-preservation-first.
# A sweep should walk this list forwards and stop at the first mode whose answer check fails.
MODES: tuple[str, ...] = (
    "adhere_1",
    "adhere_2",
    "adhere_3",
    "flex_1",
    "flex_2",
    "flex_3",
    "reimagine_1",
    "reimagine_2",
    "reimagine_3",
)

TERMINAL_STATES: frozenset[str] = frozenset({"completed", "failed"})


class LumaApiError(RuntimeError):
    """Raised when the Luma API cannot be reached or refuses a request."""


@dataclass
class ModifyResult:
    """One Modify Video generation and everything needed to interpret it.

    Attributes:
        path: Where the mp4 was written.
        generation_id: Luma's id for the generation.
        model: ``ray-2`` or ``ray-flash-2``.
        mode: The adherence mode used.
        prompt: The appearance prompt sent.
        media_route: How the source clip was made reachable.
        video_url: The asset URL the result was downloaded from.
        elapsed_s: Wall-clock seconds from submit to download.
    """

    path: str
    generation_id: str
    model: str
    mode: str
    prompt: str = ""
    media_route: str = ""
    video_url: str = ""
    elapsed_s: float = 0.0
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return the result as a JSON-serialisable mapping."""
        return asdict(self)


def api_key(explicit: str | None = None) -> str:
    """Return the Luma API key, preferring an explicit value.

    Args:
        explicit: A key passed on the command line, or None.

    Returns:
        The key.

    Raises:
        LumaApiError: When no key is available.
    """
    key = explicit or os.environ.get("LUMA_API_KEY") or os.environ.get("LUMA_AGENTS_API_KEY")
    if not key:
        raise LumaApiError(
            "no Luma API key: set LUMA_API_KEY, or pass --api-key. Keys are issued at "
            "https://lumalabs.ai/api (Dream Machine) -- Modify Video is a paid endpoint, "
            "about $1.75 for a 5 s 720p clip."
        )
    return key


def request_json(
    url: str,
    key: str,
    method: str = "GET",
    body: dict[str, Any] | None = None,
    timeout: float = 60.0,
) -> dict[str, Any]:
    """Perform an authenticated JSON request and return the decoded response.

    Args:
        url: Absolute URL.
        key: Bearer token.
        method: HTTP method.
        body: JSON body, or None.
        timeout: Socket timeout in seconds.

    Returns:
        The decoded JSON object, or ``{}`` for an empty body.

    Raises:
        LumaApiError: On any transport or HTTP error, with the server's own message kept.
    """
    payload = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=payload, method=method)
    request.add_header("Authorization", f"Bearer {key}")
    request.add_header("Accept", "application/json")
    if payload is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode() or "{}"
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")[:600]
        raise LumaApiError(f"{method} {url} -> HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise LumaApiError(f"{method} {url} unreachable: {exc.reason}") from exc
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise LumaApiError(f"{method} {url} returned non-JSON: {raw[:200]!r}") from exc


def upload_file(path: Path, key: str, purpose: str = "input") -> dict[str, Any]:
    """Upload a local file through the Agents presigned flow.

    Three steps, all stdlib: ask for a presigned slot, PUT the bytes straight to storage
    (which does not touch the API rate limit), then finalise.

    Args:
        path: File to upload.
        key: Bearer token.
        purpose: Luma's file purpose; ``input`` for source media, ``reference`` for stills.

    Returns:
        The finalised file object.

    Raises:
        LumaApiError: On any step failing, or when the file exceeds the 100 MB cap.
    """
    size = path.stat().st_size
    if size > MAX_BYTES:
        raise LumaApiError(f"{path} is {size / 1e6:.1f} MB; Luma's cap is 100 MB")
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"

    created = request_json(
        f"{AGENTS_BASE}/files",
        key,
        method="POST",
        body={
            "filename": path.name,
            "mime_type": mime,
            "size_bytes": size,
            "purpose": purpose,
        },
    )
    file_id = str(created.get("id") or "")
    if not file_id:
        raise LumaApiError(f"upload of {path} returned no file id: {created}")

    upload = created.get("upload") or {}
    if upload.get("url"):
        put = urllib.request.Request(
            upload["url"],
            data=path.read_bytes(),
            method=str(upload.get("method") or "PUT").upper(),
        )
        for header, value in (upload.get("headers") or {}).items():
            put.add_header(header, str(value))
        put.add_header("Content-Type", mime)
        try:
            with urllib.request.urlopen(put, timeout=600.0) as response:
                if response.status not in (200, 201, 204):
                    raise LumaApiError(f"presigned PUT for {path} returned {response.status}")
        except urllib.error.HTTPError as exc:
            raise LumaApiError(f"presigned PUT for {path} -> HTTP {exc.code}") from exc
        except urllib.error.URLError as exc:
            raise LumaApiError(f"presigned PUT for {path} unreachable: {exc.reason}") from exc
        request_json(f"{AGENTS_BASE}/files/{file_id}/complete", key, method="POST")

    deadline = time.time() + 300.0
    while time.time() < deadline:
        current = request_json(f"{AGENTS_BASE}/files/{file_id}", key)
        state = str(current.get("state") or "")
        if state == "ready":
            return current
        if state == "failed":
            raise LumaApiError(f"upload of {path} failed server-side: {current}")
        time.sleep(2.0)
    raise LumaApiError(f"upload of {path} never became ready")


def resolve_media_url(path: Path, key: str, public_base: str | None = None) -> tuple[str, str]:
    """Make a local file reachable by the Modify Video endpoint.

    Args:
        path: Local file.
        key: Bearer token.
        public_base: A public URL prefix the file is already served from, or None to upload.

    Returns:
        ``(url, route)`` where ``route`` records how the URL was obtained, for provenance.

    Raises:
        LumaApiError: When neither route yields a usable URL.
    """
    if public_base:
        return f"{public_base.rstrip('/')}/{path.name}", "public_base"
    record = upload_file(path, key)
    for field_name in ("url", "download_url", "public_url", "uri"):
        value = record.get(field_name)
        if isinstance(value, str) and value.startswith("http"):
            return value, f"agents_files:{field_name}"
    raise LumaApiError(
        f"uploaded {path.name} as file {record.get('id')} but the Files API returned no "
        "HTTP URL, and Modify Video needs `media.url`. Serve the clips from a public "
        "location and pass --public-base, or use the Agents generations endpoint instead. "
        f"file record keys: {sorted(record)}"
    )


def modify_video(
    guide: Path,
    dest: Path,
    prompt: str,
    key: str,
    mode: str = "adhere_1",
    model: str = "ray-2",
    first_frame: Path | None = None,
    public_base: str | None = None,
    poll_seconds: float = 10.0,
    timeout_s: float = 1800.0,
) -> ModifyResult:
    """Restyle a clip through Modify Video and download the result.

    Args:
        guide: The verified Blender render supplying the motion.
        dest: Where to write the restyled mp4.
        prompt: Appearance-only prompt. Never state the task or the outcome.
        key: Bearer token.
        mode: One of :data:`MODES`.
        model: ``ray-2`` or ``ray-flash-2``.
        first_frame: Optional stage-1 photographic plate, as the appearance anchor.
        public_base: A public URL prefix, or None to upload through the Files API.
        poll_seconds: Seconds between state polls.
        timeout_s: Give up after this long.

    Returns:
        A :class:`ModifyResult`.

    Raises:
        LumaApiError: On API failure, generation failure, or timeout.
        ValueError: On an unsupported mode or model.
    """
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}; got {mode!r}")
    if model not in MODELS:
        raise ValueError(f"model must be one of {MODELS}; got {model!r}")

    from google_client import video_duration_seconds  # noqa: PLC0415 - local, cv2-only helper

    duration = video_duration_seconds(guide)
    if duration > MAX_SECONDS[model]:
        raise LumaApiError(
            f"{guide} is {duration:.2f}s; {model} accepts up to {MAX_SECONDS[model]:.0f}s"
        )

    started = time.time()
    media_url, route = resolve_media_url(guide, key, public_base)
    body: dict[str, Any] = {
        "generation_type": "modify_video",
        "media": {"url": media_url},
        "model": model,
        "mode": mode,
        "prompt": prompt,
    }
    if first_frame is not None:
        frame_url, _ = resolve_media_url(first_frame, key, public_base)
        body["first_frame"] = {"url": frame_url}

    created = request_json(f"{DREAM_BASE}/generations/video/modify", key, method="POST", body=body)
    generation_id = str(created.get("id") or "")
    if not generation_id:
        raise LumaApiError(f"modify returned no generation id: {created}")
    logger.info("submitted %s mode=%s -> %s", guide.name, mode, generation_id)

    deadline = time.time() + timeout_s
    state = str(created.get("state") or "queued")
    record: dict[str, Any] = created
    while state not in TERMINAL_STATES and time.time() < deadline:
        time.sleep(poll_seconds)
        record = request_json(f"{DREAM_BASE}/generations/{generation_id}", key)
        new_state = str(record.get("state") or "")
        if new_state != state:
            logger.info("  %s: %s", generation_id, new_state)
        state = new_state
    if state != "completed":
        reason = record.get("failure_reason") or f"still {state!r} after {timeout_s:.0f}s"
        raise LumaApiError(f"generation {generation_id} did not complete: {reason}")

    video_url = str((record.get("assets") or {}).get("video") or "")
    if not video_url:
        raise LumaApiError(f"generation {generation_id} completed with no video asset")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(video_url, timeout=600.0) as response:
        dest.write_bytes(response.read())

    return ModifyResult(
        path=str(dest),
        generation_id=generation_id,
        model=model,
        mode=mode,
        prompt=prompt,
        media_route=route,
        video_url=video_url,
        elapsed_s=round(time.time() - started, 2),
        extra={"guide_duration_s": round(duration, 3), "first_frame": str(first_frame or "")},
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        The parsed namespace.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify the key and exit")
    parser.add_argument("--api-key", default=None)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Verify the Luma key against both platforms and report which surfaces answer.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        Process exit code; 1 when the key cannot be used at all.
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    if not args.check:
        logger.info("nothing to do; pass --check to verify the key")
        return 0
    try:
        key = api_key(args.api_key)
    except LumaApiError as exc:
        logger.error("%s", exc)
        return 1

    ok = 0
    for label, url in (
        ("dream-machine", f"{DREAM_BASE}/credits"),
        ("agents-files", f"{AGENTS_BASE}/files"),
    ):
        try:
            request_json(url, key)
            logger.info("  %-14s reachable", label)
            ok += 1
        except LumaApiError as exc:
            logger.warning("  %-14s %s", label, str(exc)[:200])
    if ok == 0:
        logger.error("the key reached neither platform -- check it is a Luma API key")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
