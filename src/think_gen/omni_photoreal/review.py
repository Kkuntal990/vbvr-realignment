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


# ---------------------------------------------------------------------------------------------
# v2 (2026-09-25): judge against the owner's rule, not pixels. "We do not need pixel perfection in
# color or even the motion. Only it should be similar to the abstract/blender videos motion and
# physically should make sense." The model sees both whole clips as frame strips.

TASK_COUNTS = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {
            "kind": {"type": "string"},
            "guide_first": {"type": "integer"},
            "draw_first": {"type": "integer"},
            "guide_last": {"type": "integer"},
            "draw_last": {"type": "integer"},
        },
        "required": ["kind", "guide_first", "draw_first", "guide_last", "draw_last"],
    },
}
SCHEMA_V2: dict[str, Any] = {
    "type": "object",
    "properties": {
        "task_counts": TASK_COUNTS,
        "added_or_duplicated": {"type": "array", "items": {"type": "string"}},
        "missing": {"type": "array", "items": {"type": "string"}},
        "motion_similar": {"type": "boolean"},
        "motion_notes": {"type": "string"},
        "physically_plausible": {"type": "boolean"},
        "physics_notes": {"type": "string"},
        "same_outcome": {"type": "boolean"},
        "outcome_notes": {"type": "string"},
        "realism": {"type": "integer"},
        "realism_problems": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "task_counts", "added_or_duplicated", "missing", "motion_similar", "motion_notes",
        "physically_plausible", "physics_notes", "same_outcome", "outcome_notes", "realism",
        "realism_problems",
    ],
}  # fmt: skip

INSTRUCTION_V2 = """\
Image 1 is a strip of six moments (left to right, top row then bottom row) from a GUIDE video, a \
computer rendering of a task. Image 2 is the same six moments from a DRAW: a video meant to show \
the same task filmed for real, in a natural place with real objects. Images 3 to 6 are the first \
and last frames of the guide and the draw, enlarged: 3 guide first, 4 draw first, 5 guide last, 6 \
draw last.

The draw does NOT need to match the guide pixel for pixel. Colours, materials, exact sizes, exact \
positions and exact timing may differ, and objects may look like different real objects. Judge \
only these questions.

Task objects to track: {kinds}

Return JSON:
- task_counts: for each task object kind, how many are visible in the guide's and the draw's first \
and last frames (count one by one on the enlarged images).
- added_or_duplicated: task-like objects in the draw with no counterpart in the guide, including a \
second copy of a moving object (empty if none). Ignore background scenery.
- missing: guide task objects the draw lacks at any point where the guide shows them.
- motion_similar: true if the same things move, in the same order, along a roughly similar path, \
with roughly similar timing. False if something moves that should stay still, a mover takes a \
clearly different route or direction, events happen in a different order, or an event is missing.
- motion_notes: one sentence.
- physically_plausible: false if anything in the draw could not happen in reality: objects \
teleporting, popping into or out of existence without a cause, passing through solid things, \
floating without support, changing shape or size, or moving against gravity.
- physics_notes: one sentence.
- same_outcome: true if the draw ends in the same task outcome as the guide (which objects moved, \
fell, stopped, lit up or changed, and roughly where they end). A physically correct ending counts \
as the same outcome when the guide's own ending is physically impossible (for example a ball that \
falls through the ground in the guide may rest on the ground in the draw).
- outcome_notes: one sentence.
- realism: 1-5, how much the draw looks like footage from a real camera.
- realism_problems: concrete visual reasons it does not look real (empty if none).\
"""


def strip(video: Path, path: Path, count: int = 6) -> Path:
    """Six moments of a video as one 3x2 image (each cell 400x225)."""
    frames = prepare.read_frames(video)
    picks = np.linspace(0, len(frames) - 1, count).round().astype(int)
    cells = [cv2.resize(frames[i], (400, 225), interpolation=cv2.INTER_AREA) for i in picks]
    grid = np.vstack([np.hstack(cells[:3]), np.hstack(cells[3:])])
    cv2.imwrite(str(path), grid)
    return path


def review_v2(
    guide: Path, draw: Path, kinds: list[str], out_dir: Path, key: client.Key
) -> dict[str, Any]:
    """Paired review under the owner's acceptance rule; saves ``review.json`` in ``out_dir``.

    Flags: ``added_object``, ``missing_object``, ``count_mismatch`` (task objects only),
    ``motion_dissimilar``, ``implausible_physics``, ``outcome_differs``; realism below 4 is
    reported as ``not_camera_real`` but is advisory.
    """
    folder = out_dir / "review"
    folder.mkdir(parents=True, exist_ok=True)
    x, y, w, h = prepare.content_box()
    paths = [strip(guide, folder / "1_guide_strip.png"), strip(draw, folder / "2_draw_strip.png")]
    for number, (name, video, index) in enumerate(
        (("guide_first", guide, 0), ("draw_first", draw, 0), ("guide_last", guide, -1),
         ("draw_last", draw, -1)),
        start=3,
    ):  # fmt: skip
        frame = frame_at(video, index)
        crop = cv2.resize(frame[y : y + h, x : x + w], (1024, 1024), interpolation=cv2.INTER_CUBIC)
        path = folder / f"{number}_{name}_zoom.png"
        cv2.imwrite(str(path), crop)
        paths.append(path)
    body = client.json_request(paths, INSTRUCTION_V2.format(kinds="; ".join(kinds)), SCHEMA_V2)
    response, log = client.interact(body, key, timeout=600, attempts=4, base_delay=20)
    result = json.loads(client.output_text(response))
    mismatch = []
    for row in result["task_counts"]:
        for moment in ("first", "last"):
            if row[f"guide_{moment}"] != row[f"draw_{moment}"]:
                mismatch.append(
                    f"{moment}: {row['kind']} {row[f'guide_{moment}']} -> {row[f'draw_{moment}']}"
                )
    flags = []
    if result["added_or_duplicated"]:
        flags.append("added_object")
    if result["missing"]:
        flags.append("missing_object")
    if mismatch:
        flags.append("count_mismatch")
    if not result["motion_similar"]:
        flags.append("motion_dissimilar")
    if not result["physically_plausible"]:
        flags.append("implausible_physics")
    if not result["same_outcome"]:
        flags.append("outcome_differs")
    advisory = ["not_camera_real"] if result["realism"] < 4 else []
    result.update(
        version=2, count_mismatch=mismatch, flags=flags, advisory=advisory,
        model=body["model"], call=log,
    )  # fmt: skip
    if (out_dir / "review.json").exists():
        old = json.loads((out_dir / "review.json").read_text())
        if old.get("version") != 2:
            (out_dir / "review_v1.json").write_text(json.dumps(old, indent=1))
    (out_dir / "review.json").write_text(json.dumps(result, indent=1))
    return result
