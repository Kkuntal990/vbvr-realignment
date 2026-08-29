"""First-frame natural restyle through OpenRouter, VIPE-style.

One abstract frame in, N candidate photographs out, from any image-output model OpenRouter
exposes (Nano Banana Pro ``google/gemini-3-pro-image``, Nano Banana 2
``google/gemini-3.1-flash-image``, ``openai/gpt-5.4-image-2``).  The instruction is VIPE's
element-wise substitution with explicit invariants, filled per family from a fixed lookup;
nothing here checks geometry -- that is ``gate_first_frame`` -- this only produces candidates.

    OPENROUTER_API_KEY=... python scripts/natural_alt/ff_edit_openrouter.py \\
        --frame outputs/natural-alt/input/O-15/abstract/first_frame.png --family O-15 \\
        --model google/gemini-3-pro-image --n 5 --out outputs/ff-bakeoff/O-15
"""

from __future__ import annotations

import argparse
import base64
import concurrent.futures as cf
import json
import logging
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"
MODELS = {
    "nb-pro": "google/gemini-3-pro-image",
    "nb-2": "google/gemini-3.1-flash-image",
    "gpt-image-2": "openai/gpt-5.4-image-2",
}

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


def edit_once(
    key: str, model: str, frame_b64: str, prompt: str, timeout: int = 300
) -> tuple[bytes | None, dict[str, Any]]:
    """One edit call; returns (png bytes or None, provenance)."""
    body = {
        "model": model,
        "modalities": ["image", "text"],
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{frame_b64}"},
                    },
                ],
            }
        ],
    }
    req = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    t0 = time.time()
    try:
        reply = json.load(urllib.request.urlopen(req, timeout=timeout))
    except urllib.error.HTTPError as exc:
        return None, {"model": model, "error": f"HTTP {exc.code}: {exc.read()[:200]!r}"}
    msg = reply["choices"][0]["message"]
    images = msg.get("images") or []
    prov = {
        "model": model,
        "seconds": round(time.time() - t0, 1),
        "usage": reply.get("usage"),
        "text": (msg.get("content") or "")[:200],
        "n_images": len(images),
    }
    if not images:
        return None, prov
    url = images[0]["image_url"]["url"]
    return base64.b64decode(url.split(",", 1)[1]), prov


def run(frame: Path, family: str, model: str, n: int, out: Path, key: str) -> list[Path]:
    """Produce ``n`` candidates for one frame and write them with provenance."""
    out.mkdir(parents=True, exist_ok=True)
    frame_b64 = base64.b64encode(frame.read_bytes()).decode()
    prompt = build_prompt(family)
    (out / "prompt.txt").write_text(prompt)
    written: list[Path] = []
    tag = model.split("/")[-1]
    with cf.ThreadPoolExecutor(min(n, 4)) as pool:
        futures = [pool.submit(edit_once, key, model, frame_b64, prompt) for _ in range(n)]
        for i, fut in enumerate(futures):
            png, prov = fut.result()
            prov.update(
                {"family": family, "source_frame": str(frame), "prompt": prompt, "index": i}
            )
            (out / f"{tag}_{i:02d}.json").write_text(json.dumps(prov, indent=2))
            if png is None:
                logger.warning("%s candidate %d: no image (%s)", model, i, prov.get("error", ""))
                continue
            path = out / f"{tag}_{i:02d}.png"
            path.write_bytes(png)
            written.append(path)
            logger.info("%s candidate %d -> %s (%ss)", model, i, path, prov["seconds"])
    return written


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--frame", type=Path, required=True)
    parser.add_argument("--family", required=True)
    parser.add_argument("--model", default="nb-pro", help="alias in MODELS or a full OpenRouter id")
    parser.add_argument("--n", type=int, default=5)
    parser.add_argument("--out", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args()
    key = os.environ.get("OPENROUTER_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not key:
        raise SystemExit(
            "set OPENROUTER_API_KEY (the in-namespace 'openai-api-key' secret is an OpenRouter key)"
        )
    model = MODELS.get(args.model, args.model)
    written = run(args.frame, args.family, model, args.n, args.out, key)
    logger.info("%d/%d candidates written to %s", len(written), args.n, args.out)
    return 0 if written else 1


if __name__ == "__main__":
    raise SystemExit(main())
