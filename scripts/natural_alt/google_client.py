#!/usr/bin/env python3
"""Google Gemini API client for the natural-domain pipeline: images, video, and a key check.

One API key reaches three things this project wants, and they sit at different stages:

* **Nano Banana Pro** (``gemini-3-pro-image``) -- stage 1, editing the abstract first frame
  into a photographic plate.  This is the unambiguous win and the reason to wire the key up.
* **Gemini Omni Flash** (``gemini-omni-1.1-flash``) -- stage 2 *candidate*.  Its video input
  is documented as "editing and extension", which is the same capability class as Runway
  Aleph's in-context edit: upload a clip, describe the change, get the clip back with its
  motion intact.  It is NOT structure control -- there is no depth/pose conditioning and no
  adherence parameter -- so whether it holds our answer is an empirical question, not a
  documented guarantee.  That is exactly what ``run_api_restyle.py`` measures.
* **Gemini** text/vision -- a judge, for anything a rule-based gate cannot read.

Two limits shape the video path and both are handled here rather than discovered at 3am:

1. **Uploaded input must be <= 10 s.**  Our natural-v9 guides are 80 frames at 16 fps = 5.00 s,
   comfortably inside it -- but the check is enforced, because a longer guide would fail
   server-side after the upload has already been paid for.
2. **Output is 16:9 or 9:16 only; our guides are square (1024x1024).**  A square clip sent to a
   16:9 model comes back cropped or letterboxed, and either one moves every pixel -- which
   silently invalidates ``check_guided_answer.py``, since it reads the answer at the guide's
   own ``key_points_pixels``.  So the pad is done here, deterministically and reversibly:
   :func:`pad_to_aspect` before upload, :func:`crop_to_original` after download.

Editing or extending *uploaded* video is unavailable in the EEA, Switzerland and the UK;
editing model-generated video is available everywhere.  A 403 from that restriction is
reported as itself rather than as a generic failure.

Example:
    export GOOGLE_API_KEY=...
    python scripts/natural_alt/google_client.py --check
"""

from __future__ import annotations

import argparse
import base64
import json
import logging
import os
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

IMAGE_MODEL = "gemini-3-pro-image"  # Nano Banana Pro
VIDEO_MODEL = "gemini-omni-1.1-flash"  # Gemini Omni Flash
TEXT_MODEL = "gemini-3-pro"

MAX_UPLOAD_SECONDS = 10.0
VIDEO_ASPECTS: tuple[str, ...] = ("16:9", "9:16")
VIDEO_RESOLUTIONS: tuple[str, ...] = ("360p", "720p", "1080p", "4k")
IMAGE_SIZES: tuple[str, ...] = ("1K", "2K", "4K")

# Knobs the Interactions API does not accept for video. Naming them lets the caller be
# refused loudly instead of wondering why a seed had no effect -- the same discipline the
# generator seam applies to end_image.
UNSUPPORTED_VIDEO_KNOBS: tuple[str, ...] = (
    "seed",
    "negative_prompt",
    "temperature",
    "top_p",
    "system_instruction",
    "stop_sequences",
)


class GoogleApiError(RuntimeError):
    """Raised when the Google API cannot be reached or refuses a request."""


@dataclass
class PadBox:
    """How a square frame was padded into a wide one, so the pad can be undone exactly.

    Attributes:
        left: Pixels added on the left.
        top: Pixels added on the top.
        width: Width of the original content inside the padded frame.
        height: Height of the original content inside the padded frame.
        padded_width: Full width after padding.
        padded_height: Full height after padding.
    """

    left: int
    top: int
    width: int
    height: int
    padded_width: int
    padded_height: int

    def to_dict(self) -> dict[str, Any]:
        """Return the box as a JSON-serialisable mapping."""
        return asdict(self)


@dataclass
class VideoResult:
    """One Omni video-edit result and everything needed to interpret it.

    Attributes:
        path: Where the mp4 was written.
        model: Model id that produced it.
        interaction_id: Server-side id, for multi-turn follow-ups.
        resolution: Requested output resolution.
        aspect_ratio: Requested output aspect ratio.
        pad: The pad applied to the input, or None when the input was already wide.
        elapsed_s: Wall-clock seconds for upload plus generation.
        extra: Provenance that does not deserve its own field.
    """

    path: str
    model: str
    interaction_id: str = ""
    resolution: str = "720p"
    aspect_ratio: str = "16:9"
    pad: dict[str, Any] | None = None
    elapsed_s: float = 0.0
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return the result as a JSON-serialisable mapping."""
        return asdict(self)


def pool_keys(path: str | Path) -> list[tuple[str, str]]:
    """Read a ``google-keys.json`` credential pool as ``[(name, key), ...]``.

    The file is the one ``natural_omni/credentials.py`` writes:
    ``{"version": 1, "keys": [{"name": ..., "project": ..., "api_key": ...}]}``.
    Order is by name, so a given shard index always picks the same key across restarts --
    which matters because Google's Interactions API pins a saved interaction to the key that
    created it, and a resumed shard must poll with that key.

    Args:
        path: Path to the pool file.

    Returns:
        Name/key pairs, sorted by name.

    Raises:
        GoogleApiError: When the file is unreadable or has no usable keys.
    """
    p = Path(path)
    try:
        doc = json.loads(p.read_text())
        rows = doc["keys"] if isinstance(doc, dict) else doc
        pairs = sorted(
            (str(r["name"]), str(r["api_key"])) for r in rows if str(r.get("api_key", "")).strip()
        )
    except (OSError, ValueError, KeyError, TypeError) as exc:
        # never echo the file's contents: it is credential-bearing
        raise GoogleApiError(f"unusable Google key pool at {p}: {type(exc).__name__}") from None
    if not pairs:
        raise GoogleApiError(f"Google key pool at {p} has no keys")
    return pairs


def api_key(explicit: str | None = None) -> str:
    """Return the Google API key, preferring an explicit value, then a pool, then the env.

    With ``GOOGLE_API_KEYS_FILE`` set, the key is chosen from that pool by
    ``GOOGLE_KEY_INDEX`` (or ``JOB_COMPLETION_INDEX``, so a Kubernetes Indexed Job spreads its
    shards over the pool without extra wiring) modulo the pool size.  The choice is by INDEX,
    not round-robin per request: one process holds one key for its whole life, so every
    poll and media download of an interaction uses the key that created it.

    Args:
        explicit: A key passed on the command line, or None.

    Returns:
        The key.

    Raises:
        GoogleApiError: When no key is available.
    """
    if explicit:
        return explicit
    pool_file = os.environ.get("GOOGLE_API_KEYS_FILE")
    if pool_file:
        pairs = pool_keys(pool_file)
        raw = os.environ.get("GOOGLE_KEY_INDEX") or os.environ.get("JOB_COMPLETION_INDEX") or "0"
        try:
            idx = int(raw)
        except ValueError:
            idx = 0
        name, key = pairs[idx % len(pairs)]
        logger.info("Google key pool: %d keys, index %d -> %s", len(pairs), idx, name)
        return key
    key = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
    if not key:
        raise GoogleApiError(
            "no Google API key: set GOOGLE_API_KEY (or GEMINI_API_KEY), point "
            "GOOGLE_API_KEYS_FILE at a key pool, or pass --api-key. "
            "In-cluster, create the secret first: kubectl create secret generic "
            "google-api-key -n svcl-self-improve --from-literal=key=<KEY>"
        )
    return key


def make_client(explicit_key: str | None = None, timeout_ms: int | None = None) -> Any:
    """Construct a ``google.genai`` client.

    Args:
        explicit_key: A key passed on the command line, or None to read the environment.
        timeout_ms: Per-request HTTP timeout, or None for the SDK default. Under load the
            Pro models can hang for many minutes before answering 503; a bound turns that
            into a fast, retryable failure.

    Returns:
        The client.

    Raises:
        GoogleApiError: When the SDK is missing or too old for the Interactions API.
    """
    try:
        from google import genai  # noqa: PLC0415
    except ImportError as exc:  # pragma: no cover - environment-dependent
        raise GoogleApiError("google-genai is not installed: pip install google-genai") from exc
    if timeout_ms is not None:
        from google.genai import types  # noqa: PLC0415

        client = genai.Client(
            api_key=api_key(explicit_key), http_options=types.HttpOptions(timeout=timeout_ms)
        )
    else:
        client = genai.Client(api_key=api_key(explicit_key))
    if not hasattr(client, "interactions"):
        raise GoogleApiError(
            "this google-genai build has no `interactions` API, which is what Omni Flash and "
            "Nano Banana Pro use. Upgrade: pip install -U google-genai"
        )
    return client


def video_duration_seconds(path: Path) -> float:
    """Return a video's duration in seconds, via cv2 rather than a subprocess.

    Args:
        path: Video file.

    Returns:
        Duration in seconds; 0.0 when it cannot be determined.
    """
    import cv2  # noqa: PLC0415

    capture = cv2.VideoCapture(str(path))
    fps = capture.get(cv2.CAP_PROP_FPS) or 0.0
    count = capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0
    capture.release()
    return float(count / fps) if fps > 0 else 0.0


def video_size(path: Path) -> tuple[int, int]:
    """Return a video's ``(width, height)`` in pixels.

    Args:
        path: Video file.

    Returns:
        Width and height.
    """
    import cv2  # noqa: PLC0415

    capture = cv2.VideoCapture(str(path))
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    capture.release()
    return width, height


def aspect_pad_box(width: int, height: int, aspect: str) -> PadBox | None:
    """Return the letterbox needed to fit ``width x height`` into ``aspect``, or None.

    The pad is centred and rounded so both padded dimensions stay even, which every H.264
    encoder requires and which ``yuv420p`` would otherwise silently fix by resampling.

    Args:
        width: Source width.
        height: Source height.
        aspect: Target aspect as ``"W:H"``.

    Returns:
        A :class:`PadBox`, or None when the source already has that aspect.

    Raises:
        ValueError: If ``aspect`` is not ``"W:H"`` with positive integers.
    """
    try:
        aw_s, ah_s = aspect.split(":")
        aw, ah = int(aw_s), int(ah_s)
    except (AttributeError, ValueError) as exc:
        raise ValueError(f"aspect must look like '16:9'; got {aspect!r}") from exc
    if aw <= 0 or ah <= 0:
        raise ValueError(f"aspect components must be positive; got {aspect!r}")

    target = aw / ah
    source = width / height
    if abs(target - source) < 1e-6:
        return None
    if source < target:
        padded_h = height
        padded_w = int(round(height * target))
    else:
        padded_w = width
        padded_h = int(round(width / target))
    padded_w += padded_w % 2
    padded_h += padded_h % 2
    return PadBox(
        left=(padded_w - width) // 2,
        top=(padded_h - height) // 2,
        width=width,
        height=height,
        padded_width=padded_w,
        padded_height=padded_h,
    )


def pad_to_aspect(source: Path, dest: Path, box: PadBox) -> Path:
    """Letterbox a video into ``box`` with black bars, preserving frame rate and duration.

    Args:
        source: Input video.
        dest: Output video.
        box: The pad to apply.

    Returns:
        ``dest``.

    Raises:
        GoogleApiError: If ffmpeg fails.
    """
    import subprocess  # noqa: PLC0415

    dest.parent.mkdir(parents=True, exist_ok=True)
    pad = f"pad={box.padded_width}:{box.padded_height}:{box.left}:{box.top}:black"
    command = [
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(source),
        "-vf", pad, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", str(dest),
    ]  # fmt: skip
    if subprocess.run(command, check=False).returncode != 0:
        raise GoogleApiError(f"ffmpeg failed padding {source} -> {dest}")
    return dest


def pad_image_to_box(source: Path, dest: Path, box: PadBox) -> Path:
    """Letterbox a still image exactly as :func:`pad_to_aspect` letterboxes the video.

    The reference plate must sit at the same pixels as frame 0 of the padded clip, or the
    model is shown a "first frame" that does not line up with the first frame.

    Args:
        source: Input image.
        dest: Output image (PNG).
        box: The pad applied to the video.

    Returns:
        ``dest``.

    Raises:
        GoogleApiError: If the image cannot be read or its size does not match the box.
    """
    import cv2  # noqa: PLC0415
    import numpy as np  # noqa: PLC0415

    image = cv2.imread(str(source), cv2.IMREAD_COLOR)
    if image is None:
        raise GoogleApiError(f"cannot read reference image {source}")
    h, w = image.shape[:2]
    if (w, h) != (box.width, box.height):
        image = cv2.resize(image, (box.width, box.height), interpolation=cv2.INTER_AREA)
    canvas = np.zeros((box.padded_height, box.padded_width, 3), dtype=np.uint8)
    canvas[box.top : box.top + box.height, box.left : box.left + box.width] = image
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(dest), canvas):
        raise GoogleApiError(f"cannot write padded reference {dest}")
    return dest


def crop_to_original(source: Path, dest: Path, box: PadBox) -> Path:
    """Undo :func:`pad_to_aspect`, rescaling first when the model changed the resolution.

    The model returns 720p/1080p, not the padded resolution it was given, so the crop is
    expressed against the padded geometry and applied after a scale back to the padded size.
    Cropping absolute pixels off a resized frame is how key points end up 100 px out.

    Args:
        source: The model's output video.
        dest: Output video.
        box: The pad that was applied on the way in.

    Returns:
        ``dest``.

    Raises:
        GoogleApiError: If ffmpeg fails.
    """
    import subprocess  # noqa: PLC0415

    dest.parent.mkdir(parents=True, exist_ok=True)
    chain = (
        f"scale={box.padded_width}:{box.padded_height},"
        f"crop={box.width}:{box.height}:{box.left}:{box.top}"
    )
    command = [
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(source),
        "-vf", chain, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", str(dest),
    ]  # fmt: skip
    if subprocess.run(command, check=False).returncode != 0:
        raise GoogleApiError(f"ffmpeg failed cropping {source} -> {dest}")
    return dest


def upload_and_wait(client: Any, path: Path, timeout_s: float = 300.0) -> Any:
    """Upload a file and block until the server finishes processing it.

    Args:
        client: A ``google.genai`` client.
        path: File to upload.
        timeout_s: Give up after this many seconds.

    Returns:
        The processed file handle.

    Raises:
        GoogleApiError: On processing failure or timeout.
    """
    handle = client.files.upload(file=str(path))
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        state = str(getattr(getattr(handle, "state", None), "name", "") or "")
        if state in {"ACTIVE", "READY", ""}:
            return handle
        if state == "FAILED":
            raise GoogleApiError(f"upload processing FAILED for {path}: {handle}")
        time.sleep(3.0)
        handle = client.files.get(name=handle.name)
    raise GoogleApiError(f"upload of {path} did not become ACTIVE within {timeout_s:.0f}s")


def edit_image(
    client: Any,
    image: Path,
    instruction: str,
    dest: Path,
    image_size: str = "2K",
    aspect_ratio: str | None = None,
    extra_images: list[Path] | None = None,
) -> Path:
    """Edit one image with Nano Banana Pro and write the result.

    Args:
        client: A ``google.genai`` client.
        image: Source image (the first image the instruction refers to).
        instruction: What to change. Describe only the change, not what to keep.
        dest: Where to write the edited image.
        image_size: One of ``1K``/``2K``/``4K``.
        aspect_ratio: Output aspect, or None to let the model follow the input.
        extra_images: Further images, in order, for instructions that reference several
            (e.g. "image 1 is the finished look; image 2 is the same scene later").

    Returns:
        ``dest``.

    Raises:
        GoogleApiError: If the request fails or returns no image.
        ValueError: If ``image_size`` is not a supported value.
    """
    if image_size not in IMAGE_SIZES:
        raise ValueError(f"image_size must be one of {IMAGE_SIZES}; got {image_size!r}")
    mime = "image/png" if image.suffix.lower() == ".png" else "image/jpeg"
    payload = base64.b64encode(image.read_bytes()).decode("ascii")
    # The image model returns JPEG only ("Supported values: 'image/jpeg'", measured
    # 2026-09-04); the bytes are decoded and re-encoded to whatever ``dest`` asks for.
    response_format: dict[str, Any] = {
        "type": "image",
        "mime_type": "image/jpeg",
        "image_size": image_size,
    }
    if aspect_ratio:
        response_format["aspect_ratio"] = aspect_ratio
    inputs: list[dict[str, Any]] = [
        {"type": "text", "text": instruction},
        {"type": "image", "data": payload, "mime_type": mime},
    ]
    for extra in extra_images or []:
        extra_mime = "image/png" if extra.suffix.lower() == ".png" else "image/jpeg"
        inputs.append(
            {
                "type": "image",
                "data": base64.b64encode(extra.read_bytes()).decode("ascii"),
                "mime_type": extra_mime,
            }
        )
    try:
        interaction = client.interactions.create(
            model=IMAGE_MODEL, input=inputs, response_format=response_format
        )
    except Exception as exc:  # noqa: BLE001 - the SDK raises many concrete types
        raise GoogleApiError(f"{IMAGE_MODEL} edit failed: {type(exc).__name__}: {exc}") from exc

    data = getattr(getattr(interaction, "output_image", None), "data", None)
    if not data:
        raise GoogleApiError(f"{IMAGE_MODEL} returned no image for {image}")
    import cv2  # noqa: PLC0415
    import numpy as np  # noqa: PLC0415

    decoded = cv2.imdecode(np.frombuffer(base64.b64decode(data), np.uint8), cv2.IMREAD_COLOR)
    if decoded is None:
        raise GoogleApiError(f"{IMAGE_MODEL} returned undecodable image bytes for {image}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(dest), decoded):
        raise GoogleApiError(f"cannot write {dest}")
    return dest


def restyle_video(
    client: Any,
    guide: Path,
    instruction: str,
    dest: Path,
    resolution: str = "720p",
    aspect_ratio: str = "16:9",
    workdir: Path | None = None,
    reference: Path | list[Path] | tuple[Path, ...] | None = None,
    roles: list[str | None] | None = None,
    task: str | None = None,
    typed_inputs: bool = False,
    previous_interaction_id: str | None = None,
    **unsupported: Any,
) -> VideoResult:
    """Restyle an existing clip with Omni Flash, keeping its geometry recoverable.

    Frame roles (2026-09-08).  Omni's own vocabulary has ``<FIRST_FRAME>`` / ``<LAST_FRAME>``
    source roles declared as ``[# Sources <FIRST_FRAME>@Image1 <LAST_FRAME>@Image2]``, distinct
    from ``<IMAGE_REF_n>`` appearance references.  Pass ``roles`` -- one entry per reference,
    ``"FIRST_FRAME"``, ``"LAST_FRAME"`` or None (= a plain ``<IMAGE_REF_n>``) -- and the
    declaration is built and prepended; the instruction must then mention each role tag.
    ``task="edit"`` sets ``generation_config.video_config.task``.  ``typed_inputs`` sends the
    guide as ``{"type": "video"}`` and plates as ``{"type": "image"}`` (the documented
    shapes) instead of generic ``document`` parts.  ``previous_interaction_id`` continues a
    stored interaction (one correction turn; the plan forbids chains).

    The guide is padded to the model's aspect on the way in and cropped back on the way out,
    so the returned clip is pixel-comparable to the guide and ``check_guided_answer.py`` can
    read the answer at the guide's own ``key_points_pixels``.

    With ``reference`` set, the stage-1 plate is padded identically, uploaded, and placed in
    the input as an image document -- addressable from the instruction as ``<IMAGE_REF_0>``.
    This is the owner's recipe (edited first frame + source clip + instruction) expressed on
    the Interactions API; without it the model has only words to anchor appearance to, and
    on 2026-09-04 it invented the appearance and re-synthesised the scene.

    Args:
        client: A ``google.genai`` client.
        guide: The verified Blender render to restyle.
        instruction: Four-clause edit prompt from ``edit_prompts.video_prompt``.
        dest: Where to write the restyled mp4.
        resolution: One of ``360p``/``720p``/``1080p``/``4k``.
        aspect_ratio: ``16:9`` or ``9:16``.
        workdir: Scratch directory for the padded upload and the raw download.
        reference: The accepted stage-1 plate, a list of plates (addressed as
            ``<IMAGE_REF_0>``, ``<IMAGE_REF_1>``, ... in input order), or None for a
            text-only edit.
        **unsupported: Rejected explicitly; see :data:`UNSUPPORTED_VIDEO_KNOBS`.

    Returns:
        A :class:`VideoResult`.

    Raises:
        GoogleApiError: On any API failure, or when the guide is too long to upload.
        ValueError: On an unsupported resolution, aspect, or knob.
    """
    for knob in unsupported:
        if knob in UNSUPPORTED_VIDEO_KNOBS:
            raise ValueError(
                f"{VIDEO_MODEL} does not accept {knob!r} -- the Interactions API supports no "
                "seed, negative prompt, temperature, top_p or system instruction for video. "
                "Passing it would change nothing while looking like a controlled variable."
            )
        raise ValueError(f"unknown option {knob!r}")
    if resolution not in VIDEO_RESOLUTIONS:
        raise ValueError(f"resolution must be one of {VIDEO_RESOLUTIONS}; got {resolution!r}")
    if aspect_ratio not in VIDEO_ASPECTS:
        raise ValueError(f"aspect_ratio must be one of {VIDEO_ASPECTS}; got {aspect_ratio!r}")

    duration = video_duration_seconds(guide)
    if duration > MAX_UPLOAD_SECONDS:
        raise GoogleApiError(
            f"{guide} is {duration:.2f}s; uploaded video for editing must be "
            f"<= {MAX_UPLOAD_SECONDS:.0f}s. Trim it or use multi-turn extension."
        )

    work = workdir or dest.parent / "_work"
    work.mkdir(parents=True, exist_ok=True)
    started = time.time()

    width, height = video_size(guide)
    box = aspect_pad_box(width, height, aspect_ratio)
    upload_src = guide if box is None else pad_to_aspect(guide, work / f"{guide.stem}_pad.mp4", box)

    handle = upload_and_wait(client, upload_src)
    video_part: dict[str, Any] = {
        "type": "video" if typed_inputs else "document",
        "uri": handle.uri,
    }
    if typed_inputs:
        video_part["mime_type"] = "video/mp4"
    inputs: list[dict[str, Any]] = [video_part]
    reference_used = ""
    references: list[Path] = (
        []
        if reference is None
        else list(reference)
        if isinstance(reference, (list, tuple))
        else [reference]
    )
    if roles is not None and len(roles) != len(references):
        raise ValueError(f"{len(roles)} roles for {len(references)} references")
    sources: list[str] = []
    refs_decl: list[str] = []
    ref_index = 0
    for index, ref in enumerate(references):
        if box is None:
            ref_src = ref
        else:
            ref_src = pad_image_to_box(ref, work / f"{ref.stem}_pad.png", box)
        ref_handle = upload_and_wait(client, ref_src)
        part: dict[str, Any] = {
            "type": "image" if typed_inputs else "document",
            "uri": ref_handle.uri,
        }
        if typed_inputs:
            part["mime_type"] = "image/png"
        inputs.append(part)
        role = roles[index] if roles is not None else None
        if role in ("FIRST_FRAME", "LAST_FRAME"):
            tag = f"<{role}>"
            sources.append(f"{tag}@Image{index + 1}")
        elif role is None:
            tag = f"<IMAGE_REF_{ref_index}>"
            refs_decl.append(f"{tag}@Image{index + 1}")
            ref_index += 1
        else:
            raise ValueError(f"unknown reference role {role!r}")
        if tag not in instruction:
            raise ValueError(
                f"reference plate {index} was supplied as {tag} but the instruction never "
                f"mentions it; the model would have no idea what the image is for"
            )
    if references:
        reference_used = ", ".join(str(r) for r in references)
    if roles is not None:
        decl = ""
        if sources:
            decl += "[# Sources " + " ".join(sources) + "] "
        if refs_decl:
            decl += "[# References " + " ".join(refs_decl) + "] "
        instruction = decl + instruction
    inputs.append({"type": "text", "text": instruction})
    create_kwargs: dict[str, Any] = {}
    if task is not None:
        create_kwargs["generation_config"] = {"video_config": {"task": task}}
    if previous_interaction_id:
        create_kwargs["previous_interaction_id"] = previous_interaction_id
    interaction = None
    message = ""
    response_format: dict[str, Any] = {"type": "video", "resolution": resolution}
    if task != "edit":
        # measured 2026-09-08: "Aspect ratio cannot be set in response format for edit
        # task" (400) -- an edit follows its source, which is already padded to the aspect
        response_format["aspect_ratio"] = aspect_ratio
    for attempt in range(2):
        try:
            interaction = client.interactions.create(
                model=VIDEO_MODEL,
                input=inputs,
                response_format=response_format,
                **create_kwargs,
            )
            break
        except Exception as exc:  # noqa: BLE001 - the SDK raises many concrete types
            message = f"{type(exc).__name__}: {exc}"
            # one retry on a server-side failure; anything else is ours and fails fast
            transient = any(
                k in message for k in ("InternalServerError", "503", "502", "504", "401")
            )
            if attempt == 0 and transient:
                logger.warning("Omni server error, retrying once: %s", message[:120])
                time.sleep(20)
                continue
            break
    if interaction is None:
        if "403" in message or "location" in message.lower():
            message += (
                " -- note: editing UPLOADED video is unavailable in the EEA, Switzerland "
                "and the UK. Editing model-generated video is available everywhere."
            )
        raise GoogleApiError(f"{VIDEO_MODEL} restyle failed: {message}")

    data = getattr(getattr(interaction, "output_video", None), "data", None)
    if not data:
        raise GoogleApiError(f"{VIDEO_MODEL} returned no video for {guide}")
    raw = work / f"{guide.stem}_raw.mp4"
    raw.write_bytes(base64.b64decode(data))
    dest.parent.mkdir(parents=True, exist_ok=True)
    if box is None:
        dest.write_bytes(raw.read_bytes())
    else:
        crop_to_original(raw, dest, box)

    return VideoResult(
        path=str(dest),
        model=VIDEO_MODEL,
        interaction_id=str(getattr(interaction, "id", "") or ""),
        resolution=resolution,
        aspect_ratio=aspect_ratio,
        pad=box.to_dict() if box else None,
        elapsed_s=round(time.time() - started, 2),
        extra={
            "guide_duration_s": round(duration, 3),
            "guide_size": [width, height],
            "reference": reference_used,
            "instruction": instruction,
            "roles": roles,
            "task": task,
            "typed_inputs": typed_inputs,
            "previous_interaction_id": previous_interaction_id,
        },
    )


def continue_video(
    client: Any,
    previous_interaction_id: str,
    instruction: str,
    dest: Path,
    pad: dict[str, Any] | None,
    resolution: str = "720p",
    aspect_ratio: str = "16:9",
    workdir: Path | None = None,
) -> VideoResult:
    """One stateful correction turn on a stored Omni interaction (text only).

    The plan allows exactly one such turn, for one named, measured defect; editors lose
    20-30 points by turn three (EdiVal-Agent, arXiv 2509.13399), so this never chains.

    Args:
        client: A ``google.genai`` client.
        previous_interaction_id: The id returned with the draw being corrected.
        instruction: One sentence naming the defect, plus "Keep everything else the same."
        dest: Where to write the corrected mp4 (cropped back like the original).
        pad: The ``pad`` dict from the original :class:`VideoResult`, or None.
        resolution: Output resolution.
        aspect_ratio: Output aspect.
        workdir: Scratch directory.

    Returns:
        A :class:`VideoResult`.
    """
    work = workdir or dest.parent / "_work"
    work.mkdir(parents=True, exist_ok=True)
    started = time.time()
    try:
        # a continuation is an edit of the stored video: no aspect ratio (400 otherwise)
        interaction = client.interactions.create(
            model=VIDEO_MODEL,
            previous_interaction_id=previous_interaction_id,
            input=instruction,
            response_format={"type": "video", "resolution": resolution},
        )
    except Exception as exc:  # noqa: BLE001
        raise GoogleApiError(f"{VIDEO_MODEL} correction turn failed: {type(exc).__name__}: {exc}")
    data = getattr(getattr(interaction, "output_video", None), "data", None)
    if not data:
        raise GoogleApiError(f"{VIDEO_MODEL} returned no video on the correction turn")
    raw = work / f"{dest.stem}_raw.mp4"
    raw.write_bytes(base64.b64decode(data))
    dest.parent.mkdir(parents=True, exist_ok=True)
    if pad is None:
        dest.write_bytes(raw.read_bytes())
    else:
        crop_to_original(raw, dest, PadBox(**pad))
    return VideoResult(
        path=str(dest),
        model=VIDEO_MODEL,
        interaction_id=str(getattr(interaction, "id", "") or ""),
        resolution=resolution,
        aspect_ratio=aspect_ratio,
        pad=pad,
        elapsed_s=round(time.time() - started, 2),
        extra={"instruction": instruction, "previous_interaction_id": previous_interaction_id},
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
    """Verify the API key and report which of the three model surfaces it reaches.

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
        client = make_client(args.api_key)
    except GoogleApiError as exc:
        logger.error("%s", exc)
        return 1

    reachable = 0
    try:
        names = [m.name for m in client.models.list()]
        logger.info("key OK -- %d models visible", len(names))
        for wanted in (IMAGE_MODEL, VIDEO_MODEL, TEXT_MODEL):
            hit = any(wanted in n for n in names)
            logger.info("  %-26s %s", wanted, "available" if hit else "NOT LISTED")
            reachable += int(hit)
    except Exception as exc:  # noqa: BLE001 - any SDK/transport error is a failed check
        logger.error("key rejected or unreachable: %s: %s", type(exc).__name__, exc)
        return 1
    if reachable == 0:
        logger.warning(
            "the key authenticates but lists none of the wanted models -- it may be a "
            "Vertex AI key rather than a Gemini API key, or the project lacks access"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
