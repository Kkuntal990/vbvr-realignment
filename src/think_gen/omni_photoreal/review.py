"""Paired vision-language review of one Omni draw against its Blender guide.

Motion gates cannot see an object that is *added* where the guide also moves (O-24 attempt-03's
ninth domino was caught only because it appeared in the still tail). A vision-language model
counts each object kind of the scene list in the guide and in the draw, at the first and the last
frame, and lists additions and removals. Counting is compared *pairwise* (same model, same
question, guide vs draw) because absolute VLM counts are unreliable while their bias is shared.

The same call rates how much the draw looks like real camera footage (owner target, 2026-09-25:
"it should look like we are taking a video from a camera"). All outputs are advisory until
calibrated against owner verdicts.
"""

import json
import logging
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from think_gen.omni_photoreal import client, prepare

logger = logging.getLogger(__name__)

COUNTS = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {
            "kind": {"type": "string"},
            "state": {"type": "string"},
            "count": {"type": "integer"},
        },
        "required": ["kind", "state", "count"],
    },
}
SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "guide_first": COUNTS,
        "draw_first": COUNTS,
        "guide_last": COUNTS,
        "draw_last": COUNTS,
        "added_in_draw": {"type": "array", "items": {"type": "string"}},
        "missing_in_draw": {"type": "array", "items": {"type": "string"}},
        "same_ending": {"type": "boolean"},
        "ending_difference": {"type": "string"},
        "realism": {"type": "integer"},
        "realism_problems": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "guide_first", "draw_first", "guide_last", "draw_last", "added_in_draw",
        "missing_in_draw", "same_ending", "ending_difference", "realism", "realism_problems",
    ],
}  # fmt: skip

INSTRUCTION = """\
Images 1 and 2 are the FIRST frame, images 3 and 4 the LAST frame, of two videos of the same \
scene. Images 1 and 3 come from a computer rendering (the GUIDE). Images 2 and 4 come from a \
re-filmed version (the DRAW) that is meant to look like real camera footage: its objects may look \
different (more realistic), but it must contain the same objects, in the same number, in the same \
places and states. Images 5 to 8 are the same four frames, cropped and enlarged to the area where \
the task happens: use them for counting.

Object kinds to count: {kinds}

Return JSON:
- guide_first, draw_first, guide_last, draw_last: for EVERY kind above, one row per visible state \
(for example "standing" / "lying flat", "lit" / "unlit", "open" / "closed", or "present" when the \
kind has only one state) with the number of objects of that kind in that state. Count carefully, \
one by one, using the enlarged images.
- added_in_draw: objects in the draw (either frame) with no counterpart in the guide, e.g. "a \
ninth domino at the left end" (empty if none). Ignore background scenery that is not on or near \
the objects of the task.
- missing_in_draw: guide objects absent from the draw.
- same_ending: true only if the draw's last frame shows the same objects in the same places and \
states as the guide's last frame (which fell, which stand, where each moving thing ended).
- ending_difference: one sentence on the difference, or "" if the same.
- realism: 1-5, how much the DRAW looks like footage from a real camera (5 = indistinguishable \
from real video; 1 = obviously computer graphics).
- realism_problems: concrete visual reasons it does not look real (empty if none).\
"""


def frame_at(video: Path, index: int) -> np.ndarray:
    """Frame ``index`` of a video (negative counts from the end)."""
    frames = prepare.read_frames(video)
    return frames[index]


def review(
    guide: Path, draw: Path, kinds: list[str], out_dir: Path, key: client.Key
) -> dict[str, Any]:
    """Run the paired review; saves the four frames and ``review.json`` in ``out_dir``.

    Args:
        guide: Guide video.
        draw: Omni output.
        kinds: Object kinds to count (from ``scene.json``).
        out_dir: The attempt folder.
        key: API key to use.

    Returns:
        The model's JSON plus derived ``count_mismatch`` lists and ``flags``.
    """
    folder = out_dir / "review"
    folder.mkdir(parents=True, exist_ok=True)
    x, y, w, h = prepare.content_box()
    frames = {
        "1_guide_first": frame_at(guide, 0),
        "2_draw_first": frame_at(draw, 0),
        "3_guide_last": frame_at(guide, -1),
        "4_draw_last": frame_at(draw, -1),
    }
    paths = []
    for name, frame in frames.items():
        path = folder / f"{name}.png"
        cv2.imwrite(str(path), frame)
        paths.append(path)
    for number, (name, frame) in enumerate(frames.items(), start=5):
        crop = cv2.resize(frame[y : y + h, x : x + w], (1024, 1024), interpolation=cv2.INTER_CUBIC)
        path = folder / f"{number}_{name[2:]}_zoom.png"
        cv2.imwrite(str(path), crop)
        paths.append(path)
    body = client.json_request(paths, INSTRUCTION.format(kinds="; ".join(kinds)), SCHEMA)
    response, log = client.interact(body, key, timeout=600, attempts=4, base_delay=20)
    result = json.loads(client.output_text(response))

    def as_map(rows: list[dict[str, Any]]) -> dict[str, int]:
        out: dict[str, int] = {}
        for row in rows:
            name = f"{row['kind']} ({row['state']})".lower()
            out[name] = out.get(name, 0) + int(row["count"])
        return out

    mismatch = []
    for moment in ("first", "last"):
        g, d = as_map(result[f"guide_{moment}"]), as_map(result[f"draw_{moment}"])
        for kind in sorted(set(g) | set(d)):
            if g.get(kind) != d.get(kind):
                mismatch.append(f"{moment}: {kind} {g.get(kind)} -> {d.get(kind)}")
    flags = []
    if mismatch:
        flags.append("count_mismatch")
    if result["added_in_draw"]:
        flags.append("added_object")
    if result["missing_in_draw"]:
        flags.append("missing_object")
    if not result["same_ending"]:
        flags.append("ending_differs")
    if result["realism"] < 4:
        flags.append("not_camera_real")
    result.update(count_mismatch=mismatch, flags=flags, model=body["model"], call=log)
    (out_dir / "review.json").write_text(json.dumps(result, indent=1))
    return result


def kinds_from_scene(scene: dict[str, Any]) -> list[str]:
    """Object kinds to count: the real-object names the scene description chose."""
    return [obj["real_object"] for obj in scene.get("objects", [])]
