"""First-frame natural restyle through the vendors' own APIs, VIPE-style.

One abstract frame in, N candidate photographs out.  Two backends, both direct:

``openai``  -- Images API ``/v1/images/edits`` (gpt-image-2, gpt-image-1.5).  Always sent
              with ``input_fidelity=high``: at default fidelity gpt-image-1.5 measures the
              worst scene preservation of any frontier editor (TECCI IC 9.6%).
``gemini``  -- Generative Language API ``generateContent`` with an image part
              (gemini-3-pro-image = Nano Banana Pro, the editor VIPE used; gemini-3.1-flash-image).

The instruction is VIPE's element-wise substitution with explicit invariants, filled per
family from a fixed lookup.  Nothing here checks geometry -- that is the gate -- this only
produces candidates.

    OPENAI_API_KEY=... python scripts/natural_alt/ff_edit_frontier.py --backend openai \\
        --model gpt-image-2 --frame .../first_frame.png --family O-15 --n 5 --out outputs/ff-bakeoff/O-15
    GEMINI_API_KEY=... python scripts/natural_alt/ff_edit_frontier.py --backend gemini \\
        --model gemini-3-pro-image --frame ... --family O-15 --n 5 --out ...
"""

from __future__ import annotations

import argparse
import base64
import concurrent.futures as cf
import io
import json
import logging
import mimetypes
import os
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

OPENAI_EDITS = "https://api.openai.com/v1/images/edits"
GEMINI_GENERATE = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

# Per-family element map: abstract element -> natural counterpart.  Every entry keeps the
# size / position / count invariants in the template below; only the nouns change.
FAMILY_MAP: dict[str, dict[str, str]] = {
    "O-15": {
        "camera": "from directly overhead",
        "elements": (
            "Replace the grey square border with the wooden cushion rails of a square billiard "
            "table of exactly the same size and placement. Replace the white interior with green "
            "billiard felt. Replace the green circle with a green billiard ball of exactly the "
            "same size at exactly the same position. Replace the orange arrow with a wooden cue "
            "stick pointing in exactly the same direction from the ball."
        ),
    },
    "O-24": {
        "camera": "facing the scene dead-on at table height",
        "elements": (
            "Replace each blue rectangle with a standing wooden domino of exactly the same width, "
            "height and position, in the same order and with the same gaps. Replace the flat "
            "ground line with a walnut table top and the background with a plain light wall."
        ),
    },
    "O-39": {
        "camera": "from directly overhead",
        "elements": (
            "Replace every wall segment with a trimmed hedge of exactly the same length, thickness "
            "and placement, keeping every corridor open exactly where it is. Replace the floor "
            "with gravel. Replace the agent marker with a person standing at exactly the same "
            "cell, and the goal marker with a red flag at exactly the same cell."
        ),
    },
    "O-32": {
        "camera": "side-on",
        "elements": (
            "Replace the curved line with a polished aluminium rail of exactly the same curve, "
            "length and placement. Replace the circle with a glossy red ball of exactly the same "
            "size resting at exactly the same position on the rail. Replace the background with "
            "a plain laboratory wall and the ground with a dark bench."
        ),
    },
}

TEMPLATE = (
    "Transform this into a realistic photograph taken with the camera exactly where it is now "
    "({camera}), same framing, same field of view. {elements} Keep every object count "
    "identical. Do not move, resize, add, remove, merge or rotate anything. Do not add text, "
    "labels, arrows, shadows that hide edges, or any other object."
)


def build_prompt(family: str) -> str:
    """VIPE's VPCT instruction shape, filled from the family's element map."""
    if family not in FAMILY_MAP:
        raise KeyError(f"no element map for family {family}; add one to FAMILY_MAP")
    return TEMPLATE.format(**FAMILY_MAP[family])


def _post(url: str, data: bytes, headers: dict[str, str], timeout: int) -> dict[str, Any]:
    req = urllib.request.Request(url, data=data, headers=headers)
    try:
        return json.load(urllib.request.urlopen(req, timeout=timeout))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"HTTP {exc.code}: {exc.read()[:300]!r}") from exc


def _multipart(fields: dict[str, str], file_field: str, path: Path) -> tuple[bytes, str]:
    """Minimal multipart/form-data encoder (stdlib only)."""
    boundary = uuid.uuid4().hex
    buf = io.BytesIO()
    for name, value in fields.items():
        buf.write(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
        )
    mime = mimetypes.guess_type(str(path))[0] or "image/png"
    buf.write(
        f'--{boundary}\r\nContent-Disposition: form-data; name="{file_field}"; '
        f'filename="{path.name}"\r\nContent-Type: {mime}\r\n\r\n'.encode()
    )
    buf.write(path.read_bytes())
    buf.write(f"\r\n--{boundary}--\r\n".encode())
    return buf.getvalue(), f"multipart/form-data; boundary={boundary}"


def edit_openai(
    key: str, model: str, frame: Path, prompt: str, size: str, timeout: int
) -> tuple[bytes | None, dict[str, Any]]:
    """One edit through the OpenAI Images API, high input fidelity, one image back."""
    body, ctype = _multipart(
        {
            "model": model,
            "prompt": prompt,
            "n": "1",
            "size": size,
            "input_fidelity": "high",
            "quality": "high",
        },
        "image",
        frame,
    )
    t0 = time.time()
    try:
        reply = _post(
            OPENAI_EDITS, body, {"Authorization": f"Bearer {key}", "Content-Type": ctype}, timeout
        )
    except RuntimeError as exc:
        return None, {"backend": "openai", "model": model, "error": str(exc)}
    prov = {
        "backend": "openai",
        "model": model,
        "seconds": round(time.time() - t0, 1),
        "usage": reply.get("usage"),
        "size": size,
    }
    data = reply.get("data") or []
    if not data or "b64_json" not in data[0]:
        return None, prov
    return base64.b64decode(data[0]["b64_json"]), prov


def edit_gemini(
    key: str, model: str, frame: Path, prompt: str, timeout: int
) -> tuple[bytes | None, dict[str, Any]]:
    """One edit through the Gemini API; returns the first inline image part."""
    mime = mimetypes.guess_type(str(frame))[0] or "image/png"
    body = {
        "contents": [
            {
                "parts": [
                    {"text": prompt},
                    {
                        "inline_data": {
                            "mime_type": mime,
                            "data": base64.b64encode(frame.read_bytes()).decode(),
                        }
                    },
                ]
            }
        ],
        "generationConfig": {"responseModalities": ["IMAGE", "TEXT"]},
    }
    t0 = time.time()
    try:
        reply = _post(
            GEMINI_GENERATE.format(model=model),
            json.dumps(body).encode(),
            {"x-goog-api-key": key, "Content-Type": "application/json"},
            timeout,
        )
    except RuntimeError as exc:
        return None, {"backend": "gemini", "model": model, "error": str(exc)}
    prov = {
        "backend": "gemini",
        "model": model,
        "seconds": round(time.time() - t0, 1),
        "usage": reply.get("usageMetadata"),
    }
    for cand in reply.get("candidates") or []:
        for part in cand.get("content", {}).get("parts", []):
            if "inlineData" in part:
                return base64.b64decode(part["inlineData"]["data"]), prov
            if "text" in part:
                prov["text"] = part["text"][:200]
    return None, prov


def run(
    backend: str,
    model: str,
    frame: Path,
    family: str,
    n: int,
    out: Path,
    key: str,
    size: str,
    timeout: int,
) -> list[Path]:
    """Produce ``n`` candidates for one frame and write them with provenance."""
    out.mkdir(parents=True, exist_ok=True)
    prompt = build_prompt(family)
    (out / "prompt.txt").write_text(prompt)

    def one() -> tuple[bytes | None, dict[str, Any]]:
        if backend == "openai":
            return edit_openai(key, model, frame, prompt, size, timeout)
        return edit_gemini(key, model, frame, prompt, timeout)

    written: list[Path] = []
    with cf.ThreadPoolExecutor(min(n, 4)) as pool:
        futures = [pool.submit(one) for _ in range(n)]
        for i, fut in enumerate(futures):
            png, prov = fut.result()
            prov.update(
                {"family": family, "source_frame": str(frame), "prompt": prompt, "index": i}
            )
            (out / f"{model}_{i:02d}.json").write_text(json.dumps(prov, indent=2))
            if png is None:
                logger.warning(
                    "%s candidate %d: no image (%s)",
                    model,
                    i,
                    prov.get("error") or prov.get("text", ""),
                )
                continue
            path = out / f"{model}_{i:02d}.png"
            path.write_bytes(png)
            written.append(path)
            logger.info("%s candidate %d -> %s (%ss)", model, i, path, prov["seconds"])
    return written


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--backend", choices=["openai", "gemini"], required=True)
    parser.add_argument(
        "--model", required=True, help="e.g. gpt-image-2, gpt-image-1.5, gemini-3-pro-image"
    )
    parser.add_argument("--frame", type=Path, required=True)
    parser.add_argument("--family", required=True)
    parser.add_argument("--n", type=int, default=5)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--size",
        default="1024x1024",
        help="OpenAI output size; the gate divides out the global resample",
    )
    parser.add_argument("--timeout", type=int, default=300)
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args()
    env = "OPENAI_API_KEY" if args.backend == "openai" else "GEMINI_API_KEY"
    key = os.environ.get(env)
    if not key:
        raise SystemExit(f"set {env} (a direct vendor key; no proxy)")
    written = run(
        args.backend,
        args.model,
        args.frame,
        args.family,
        args.n,
        args.out,
        key,
        args.size,
        args.timeout,
    )
    logger.info("%d/%d candidates written to %s", len(written), args.n, args.out)
    return 0 if written else 1


if __name__ == "__main__":
    raise SystemExit(main())
