#!/usr/bin/env python3
"""Listwise vision judging, used only where the plan allows a judge.

Two calls, both *listwise* (the judge sees every candidate at once and names one), which
GEditBench v2 and VIPE both find more reliable than pointwise scores:

* :func:`pick_plate` -- VIPE's verbatim filter rubric (arXiv 2607.25537, App. E.1): which
  edited candidate best follows the instruction while preserving the ESSENTIAL STRUCTURE
  (spatial layout, element count, element correspondence) of the original.  Applied only to
  candidates that already passed the deterministic count/position gate.
* :func:`rank_realism` -- which of several video candidates looks most like real footage.
  Applied only to clips that already passed the object and track gates; it orders passers,
  it never promotes a failed clip (VLM judges are near random on physics: GEOPHYS,
  arXiv 2606.20707).

Example:
    python scripts/natural_alt/judge.py --original a.png --candidates c0.png c1.png \\
        --instruction "Replace the green disc with ..."
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import google_client as G  # noqa: E402

logger = logging.getLogger(__name__)

JUDGE_MODELS: tuple[str, ...] = (
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-pro-preview",
)
ORDINALS = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth"]

VIPE_SYSTEM = (
    "I will provide an original abstract image, an edit instruction, and multiple attempts at "
    "editing the image. Please evaluate which attempt best follows the edit instruction while "
    "preserving the ESSENTIAL STRUCTURE of the original image. Essential structure includes: "
    "• Spatial layout: positions and arrangements of elements • Element count: the same "
    "number of distinct elements • Element correspondence: each element in the original maps "
    "to exactly one element in the edit. Edit instruction: {edit_prompt}. After reviewing all "
    "images, explain your reasoning, then answer with exactly this statement: 'For this reason, "
    "the {ordinals} attempt is the most faithful edit.'"
)


def _generate(client: Any, parts: list[Any], json_mode: bool = False) -> str:
    """Call the first judge model that answers."""
    from google.genai import types  # noqa: PLC0415

    last = ""
    for model in JUDGE_MODELS:
        for attempt in range(2):
            try:
                cfg = types.GenerateContentConfig(
                    temperature=0.0,
                    response_mime_type="application/json" if json_mode else None,
                )
                response = client.models.generate_content(model=model, contents=parts, config=cfg)
                return response.text or ""
            except Exception as exc:  # noqa: BLE001
                last = f"{model}: {type(exc).__name__}: {str(exc)[:120]}"
                time.sleep(3 * (attempt + 1))
    raise G.GoogleApiError(f"judge failed: {last}")


def _image_part(path: Path) -> Any:
    from google.genai import types  # noqa: PLC0415

    mime = "image/jpeg" if path.suffix.lower() in (".jpg", ".jpeg") else "image/png"
    return types.Part.from_bytes(data=path.read_bytes(), mime_type=mime)


def pick_plate(
    client: Any, original: Path, candidates: list[Path], edit_prompt: str
) -> dict[str, Any]:
    """VIPE's listwise filter over gated plate candidates.

    Args:
        client: A ``google.genai`` client.
        original: The abstract first frame the candidates were edited from.
        candidates: Candidate plates, all of which passed the deterministic gate.
        edit_prompt: The instruction the editor was given.

    Returns:
        ``{"index": int, "reply": str}``; index -1 when the reply names no attempt.
    """
    if len(candidates) == 1:
        return {"index": 0, "reply": "single candidate"}
    ords = " / ".join(ORDINALS[: len(candidates)])
    parts: list[Any] = [VIPE_SYSTEM.format(edit_prompt=edit_prompt, ordinals=ords)]
    parts += ["Original image:", _image_part(original)]
    for i, c in enumerate(candidates):
        parts += [f"Attempt {i + 1}:", _image_part(c)]
    reply = _generate(client, parts)
    m = re.findall(r"the (\w+) attempt is the most faithful edit", reply)
    idx = -1
    if m:
        word = m[-1].lower()
        if word in ORDINALS:
            idx = ORDINALS.index(word)
    return {"index": idx, "reply": reply}


def contact_sheet(video: Path, dest: Path, n: int = 5, side: int = 320) -> Path:
    """Frames at equal fractions of a clip, side by side, for the realism judge."""
    cap = cv2.VideoCapture(str(video))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    tiles = []
    for i in np.linspace(0, total - 1, n).astype(int):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(i))
        ok, f = cap.read()
        if not ok:
            continue
        tiles.append(cv2.resize(f, (side, side), interpolation=cv2.INTER_AREA))
    cv2.imwrite(str(dest), np.hstack(tiles))
    return dest


def rank_realism(client: Any, videos: list[Path], scene: str, workdir: Path) -> dict[str, Any]:
    """Order gate-passing clips by how much they look like real footage of ``scene``.

    Args:
        client: A ``google.genai`` client.
        videos: Clips that passed every deterministic gate.
        scene: One-line description of the staged scene.
        workdir: Where contact sheets are written.

    Returns:
        ``{"order": [indices best first], "reply": str}``.
    """
    if len(videos) == 1:
        return {"order": [0], "reply": "single candidate"}
    workdir.mkdir(parents=True, exist_ok=True)
    parts: list[Any] = [
        "Each image below is a strip of five frames from one short video, all showing the same "
        f"scene: {scene}. Every video already satisfies the task; judge ONLY how much each looks "
        "like real camera footage of a physical scene -- materials, lighting, shadows, motion "
        "blur, absence of rendering or painting artefacts, absence of flicker between frames. "
        "Do not judge composition or which objects move where. Return ONLY JSON: "
        '{"order": [<candidate numbers, most realistic first>], "why": "<one sentence>"}'
    ]
    for i, v in enumerate(videos):
        sheet = contact_sheet(v, workdir / f"sheet_{i}.jpg")
        parts += [f"Candidate {i + 1}:", _image_part(sheet)]
    reply = _generate(client, parts, json_mode=True)
    try:
        data = json.loads(reply)
        order = [int(k) - 1 for k in data.get("order", [])]
        order = [k for k in order if 0 <= k < len(videos)]
        for k in range(len(videos)):
            if k not in order:
                order.append(k)
    except (json.JSONDecodeError, TypeError, ValueError):
        order = list(range(len(videos)))
    return {"order": order, "reply": reply}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--candidates", type=Path, nargs="+", required=True)
    parser.add_argument("--instruction", required=True)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Entry point: run the plate filter once and print the pick."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args(argv)
    client = G.make_client(timeout_ms=600_000)
    out = pick_plate(client, args.original, args.candidates, args.instruction)
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
