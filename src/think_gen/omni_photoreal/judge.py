"""Gemini reviewer for the Omni runs: answers the same review requests Claude agents answered.

The campaign and per-step controllers write ``review/*.request.json`` and wait for a
``*.verdict.json`` beside it. This module writes those verdicts with one or a few Gemini 3.1 Pro
calls per request, so a review costs no Claude tokens:

* ``video`` (single take): the guide's frames, the two photographs and the video sampled at about
  6 frames a second go in as labelled stills (a video part is sampled by the API at an unknown
  rate, and a one-frame pop-in must be seen). A video is accepted only if every pass scores it 4+.
* ``video`` with ``mode: stepwise``: one call per step clip (start keyframe, end keyframe, the
  clip's frames, its prompt) plus one call on the joined video. A bad step caps the score at 3 and
  is listed in ``bad_steps`` with a revised prompt.
* ``frames`` / ``keyframes``: approved without a call (owner decision 2026-10-07: a wrong frame
  shows in the video verdict, and the separate frame review was 40% of all review cost).

``calibrate`` replays requests that already have a Claude verdict and reports agreement, without
writing anything into the runs.

MEASURED 2026-10-07, 100 single takes (50 Claude-accepted, 50 rejected), Gemini 3.1 Pro: the judge
does NOT reproduce the Claude verdicts and must not accept videos on its own.

    strict wording, one read        accepts  8/50 good,  2/50 bad
    strict wording, two reads agree accepts  3/50 good,  0/50 bad
    lenient wording, one read       accepts 14/50 good,  7/50 bad
    stills + the mp4 itself (n=40)  accepts  4/20 good,  1/20 bad
    second look at each defect (40) accepts 10/20 good,  4/20 bad  (first read: 9/20, 1/20)

It invents defects on good videos ("a second brick", "lands on the wrong tray": both checked by
eye and absent). The per-step check flagged 116 steps Claude had not, over 24 joined videos, and
passed none of the 8 Claude had accepted. ``serve`` is therefore safe only for the frame and
keyframe approvals and for rejecting; a 4+ from it needs a confirming look.
"""

from __future__ import annotations

import argparse
import base64
import itertools
import json
import logging
import random
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from think_gen.omni_photoreal import client

logger = logging.getLogger(__name__)

ROOT = Path("outputs/omni-photoreal/runs")
REVIEWER = f"gemini:{client.TEXT_MODEL}"
SKIP_KEYS = ("key-05",)
FRAME_PX = 768  # longest side of the video stills
GUIDE_PX = 512
VIDEO_FPS = 6.0
MAX_VIDEO_FRAMES = 40
STEP_FRAMES = 14
MAX_WORDS = 230
VERIFY = False  # second look at each defect: measured worse (accepts 3 more bad, 1 more good of 40)
CLOSE_PX = 1024
THINKING = "high"  # "" leaves the model's default
ANCHORS = True  # show an accepted sibling and the sample's rejected attempts first
ANCHOR_FRAMES = 12
WITH_VIDEO = False  # also send the mp4 itself beside the stills

RUBRIC = """\
You review one generated video for a benchmark of visual reasoning tasks. Each task was first an \
abstract animation; a Blender rendering of it (the GUIDE) fixes the answer and the motion; the \
video under review re-stages the same task as real camera footage of real objects. Owner's rule: \
the video must reach the same outcome as the task by similar, physically plausible motion; it need \
not match the guide pixel for pixel, and a physical ending is preferred.

Check, in order:
1. Start and end: the first frame is the first photograph; the last frame shows the same \
arrangement as the last photograph, and that end state is the right answer to the task.
2. One continuous shot from a static camera: no cut, no re-staging, no cross-fade.
3. Process: the task happens in a plausible way, in the order and along the route the guide \
shows. Nothing teleports, jumps to its end place between two frames, fades in or out, slides with \
nothing moving it, passes through a wall or another object, or moves that should stay still. A toy \
with wheels or a motor may drive by itself; a bowl, figurine, book or tile needs a visible cause \
(a hand, tongs, a stick, a slope, a push).
4. Identity and count: every object keeps its kind, colour, size and count in EVERY frame. No \
extra copy appearing or vanishing, no growing or shrinking, no morphing, no new object, text or \
person. A hand and forearm may enter; a head, face, shoulder or body at any frame edge is a defect.
5. Realism: only severe visual defects count.

Score: 5 = right outcome, clean process, no visible defect. 4 = right outcome and process, minor \
cosmetic flaws only. 3 = right ending but one clear defect on the way (an extra copy for a moment, \
an object changes size, a brief morph, a person at the edge, a jump), or a slightly-off ending. \
2 = wrong outcome or broken process (a faked or skipped middle, objects left behind or \
duplicated, a cut). 1 = unusable.

{closing}Cite times from the frame labels."""

CLOSING_STRICT = """\
These videos often reach the right last frame and cheat on the way, so a correct ending \
proves nothing: check the middle. But judge fairly. The stills are samples about a sixth of a \
second apart: an object that is somewhere else in the next still simply moved; a hand that covers \
an object hides it; motion blur, a soft shadow and compression noise are not defects; a hand that \
enters, works and leaves is the expected cause, not an extra object. Count a defect only when a \
still shows it (two of one object in the same still, a head or body at an edge, an object clearly \
larger or another colour than in the photograph, an object inside a wall) or when no ordinary \
motion explains the sequence (an object in its end place with nothing having carried it there). \
When you are unsure whether something is a defect, list it as "minor:" and do not lower the score \
for it. """
CLOSING_LENIENT = """\
About a third of these videos are fully right, and most of the rest have exactly one clear \
defect, so do not go looking for a reason to fail a video. The stills are samples about a sixth \
of a second apart: an object that is somewhere else in the next still simply moved; a hand that \
covers an object hides it; motion blur, soft shadows, small changes of apparent size while an \
object is lifted toward the camera, and compression noise are normal. Report a defect only when \
you can name the still that shows it and say exactly what is in that still (two of one object, a \
head or body at an edge, an object inside a wall, an object left in the wrong place at the end). \
If the ending is right and you cannot name such a still, the score is 4 or 5. """
LENIENT = True  # the judge is a pre-filter: keep good videos, a confirm step follows

ANCHOR_INTRO = """\
Before the video under review, here are reference videos an expert reviewer has already judged. \
Use them to set your bar: the accepted reference shows how clean a video of this kind of scene \
has to be, and how much ordinary imperfection (hands, blur, shadows) the expert let pass. The \
rejected references are earlier attempts at this same sample: the defects named there are the \
ones a new attempt most often repeats, so check the video under review for each of them \
specifically, but do not assume it has them."""

VERDICT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "walkthrough": {"type": "string"},
        "issues": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "type": {"type": "string"},
                    "t": {"type": "string"},
                    "detail": {"type": "string"},
                },
                "required": ["type", "t", "detail"],
            },
        },
        "score": {"type": "integer"},
        "summary": {"type": "string"},
        "revised_prompt": {"type": "string"},
    },
    "required": ["walkthrough", "issues", "score", "summary", "revised_prompt"],
}
VERDICT_ASK = """\
Return JSON:
- walkthrough: what each moving object does from the first frame to the last, by time, and where \
it differs from the guide (under 150 words).
- issues: every defect, each with type (one of start_frame, end_frame, cut, camera, process, \
physics, extra_object, missing_object, size, morph, identity, realism, quality), t (time range) \
and detail. Mark cosmetic ones with "minor:" at the start of detail.
- score: 1 to 5 by the table.
- summary: two or three sentences a person can act on.
- revised_prompt: empty when the score is 4 or 5, or when a fresh draw of the same prompt is the \
best next try. Otherwise a complete replacement for the prompt the video was made from, in the \
same structure (single continuous shot, static camera, timed beats that name every move, the end \
state, what stays unchanged, the negatives), under 220 words, that changes the mechanism or where \
the hand enters and forbids the exact defect seen. Never retell the failed video in it. End it \
with "Use Image1 as the first frame and Image2 as the last frame.\""""

CONFIRM_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "seen": {"type": "string"},
        "present": {"type": "boolean"},
    },
    "required": ["seen", "present"],
}
CONFIRM_ASK = """\
A first reviewer of a generated video claimed one defect. You check only that claim, on frames \
taken close together around the time it names.

{task}

The claim (at {t}): {claim}

Describe in "seen" what the named object actually does frame by frame (under 60 words), then set \
"present". Set it true only if specific frames show the defect itself: for example two of the \
object in one frame, the object clearly bigger or another shape than in the first photograph, the \
object moving while nothing touches it and it is not a toy that drives itself, the object passing \
through something solid, a head or body at a frame edge. Ordinary things are not defects: a hand \
covering an object, motion blur, an object simply being moved by a hand or tool, a soft shadow, a \
thrown or dropped object in flight. If the frames do not show the claim, set it false."""

STEP_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "what_happens": {"type": "string"},
        "ok": {"type": "boolean"},
        "defect": {"type": "string"},
        "revised_prompt": {"type": "string"},
    },
    "required": ["what_happens", "ok", "defect", "revised_prompt"],
}
STEP_ASK = """\
This is ONE step of a longer video: a short clip that must go from the START photograph to the \
END photograph by exactly the one change its prompt describes. After the move everything holds \
still. Only this clip is judged.

The step is ok only if all of these hold: the clip opens on the START photograph (same view, same \
objects, same sizes); the one object moves as the prompt says, along a plausible straight or \
single-corner path, with a visible cause unless it is a toy that drives itself; it comes to rest \
where the END photograph has it BEFORE the clip ends (if it is still short, still moving, or \
somewhere else in the last frame, the joined video will jump: not ok); exactly one of each object \
in every frame; nothing changes size, morphs, fades in or out, or passes through a wall or \
another object; nothing else moves; no head, face, shoulder or body at any frame edge (a hand and \
forearm, tongs or a stick are fine); the camera does not move.

Return JSON:
- what_happens: the clip described by time (under 80 words).
- ok: true or false.
- defect: empty when ok, else the defect with its time.
- revised_prompt: empty when ok, or when a fresh draw of the same prompt is the best next try. \
Otherwise the step's prompt rewritten with the same template and timing, changing where the hand \
touches or which edge it enters by, and forbidding the exact defect. Never retell the \
failed clip."""

JOIN_ASK = """\
This video was made in steps and joined; the hand leaving and coming back between steps is fine, \
and so is playing faster than real time. Judge the whole: the route and order against the guide, \
the end state, and above all the joins: a visible jump, flash, restage or change of size at a \
step boundary is a clear defect."""


class Pool:
    """Round-robin over the usable API keys, safe to call from worker threads."""

    def __init__(self) -> None:
        keys = [k for k in client.load_keys() if k.name not in SKIP_KEYS]
        self.keys = keys
        self._cycle = itertools.cycle(range(len(keys)))
        self._lock = threading.Lock()
        self.calls = 0
        self.failures = 0

    def ask(self, parts: list[dict[str, Any]], schema: dict[str, Any]) -> dict[str, Any]:
        """One JSON answer; a failed call moves to the next key (never re-sent on the same one)."""
        body = {
            "model": client.TEXT_MODEL,
            "input": client.envelope(parts),
            "response_format": {"type": "text", "mime_type": "application/json", "schema": schema},
            "store": False,
            "background": False,
        }
        if THINKING:
            body["generation_config"] = {"thinking_level": THINKING}
        with self._lock:
            start = next(self._cycle)
        errors = []
        for offset in range(len(self.keys)):
            key = self.keys[(start + offset) % len(self.keys)]
            try:
                response, _ = client.interact(body, key, timeout=420, attempts=2, base_delay=20)
                answer = json.loads(client.output_text(response))
                with self._lock:
                    self.calls += 1
                return answer
            except (client.GoogleApiError, client.UnknownOutcomeError, ValueError) as exc:
                errors.append(f"{key.name}: {str(exc)[:120]}")
                with self._lock:
                    self.failures += 1
        raise RuntimeError("; ".join(errors))


def text(value: str) -> dict[str, Any]:
    """A text part."""
    return {"type": "text", "text": value}


def still(image: np.ndarray, longest: int) -> dict[str, Any]:
    """An inline JPEG part of ``image`` scaled to at most ``longest`` pixels."""
    scale = longest / max(image.shape[:2])
    if scale < 1:
        size = (round(image.shape[1] * scale), round(image.shape[0] * scale))
        image = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
    ok, data = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 88])
    if not ok:
        raise ValueError("cannot encode a frame")
    return {"type": "image", "mime_type": "image/jpeg", "data": base64.b64encode(data).decode()}


def photo(path: str | Path, longest: int = FRAME_PX) -> dict[str, Any]:
    """An inline JPEG part of an image file."""
    image = cv2.imread(str(path))
    if image is None:
        raise FileNotFoundError(path)
    return still(image, longest)


def sample(video: str | Path, count: int | None = None) -> list[tuple[float, np.ndarray]]:
    """Frames of ``video`` with their times: ``count`` evenly spaced, or about ``VIDEO_FPS``."""
    capture = cv2.VideoCapture(str(video))
    fps = capture.get(cv2.CAP_PROP_FPS) or 24.0
    frames = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    if not frames:
        raise FileNotFoundError(video)
    if count is None:
        count = min(MAX_VIDEO_FRAMES, max(8, round(len(frames) / fps * VIDEO_FPS)))
    picks = sorted({round(i * (len(frames) - 1) / max(1, count - 1)) for i in range(count)})
    return [(i / fps, frames[i]) for i in picks]


def labelled(
    frames: list[tuple[float, np.ndarray]], name: str, longest: int
) -> list[dict[str, Any]]:
    """Each frame preceded by a label with its time."""
    parts: list[dict[str, Any]] = []
    for t, frame in frames:
        parts += [text(f"{name}, t={t:.2f} s:"), still(frame, longest)]
    return parts


def item_dir(request: dict[str, Any]) -> Path:
    """The item folder of a review request."""
    return Path(request["verdict_path"]).parent.parent


def task_of(request: dict[str, Any]) -> str:
    """The task as the planner stated it, with its solution and end state."""
    plan = request.get("plan") or {}
    stored = json.loads((item_dir(request) / "plan" / "plan.json").read_text())
    lines = [f"Task: {stored.get('task', '')}"]
    for name in ("solution", "final_state"):
        value = plan.get(name) or stored.get(name)
        if value:
            lines.append(f"{name.replace('_', ' ').capitalize()}: {value}")
    return "\n".join(lines)


def context(request: dict[str, Any], lenient: bool | None = None) -> list[dict[str, Any]]:
    """The parts every video review starts with: rubric, task, guide and the two photographs."""
    closing = CLOSING_LENIENT if (LENIENT if lenient is None else lenient) else CLOSING_STRICT
    parts = [text(RUBRIC.replace("{closing}", closing)), text(task_of(request))]
    guide = item_dir(request) / "guide" / "guide.mp4"
    if guide.exists():
        parts.append(
            text("The GUIDE (Blender rendering of the task; the authority on the answer):")
        )
        parts += labelled(sample(guide, 8), "Guide frame", GUIDE_PX)
    parts += [
        text("The first photograph (the video's first frame):"),
        photo(request["natural_first"]),
        text("The last photograph (what the video's last frame must show):"),
        photo(request["natural_last"]),
    ]
    return parts


def words(value: str) -> int:
    """Word count."""
    return len(value.split())


def reviewed(folder: Path) -> list[tuple[dict[str, Any], Path]]:
    """Expert (non-Gemini) video verdicts of an item folder with their videos, by attempt."""
    found = []
    for path in sorted(folder.glob("review/a*.verdict.json")):
        verdict = json.loads(path.read_text())
        video = folder / "attempts" / f"a{verdict.get('attempt')}.mp4"
        if verdict.get("score") and video.exists() and "gemini" not in str(verdict.get("reviewer")):
            found.append((verdict, video))
    return found


def anchors(request: dict[str, Any]) -> list[dict[str, Any]]:
    """Reference videos with an expert's verdict: an accepted sibling, this sample's rejects.

    The judge scored cold could not find the bar (8/50 good videos accepted). References from the
    same family show it what an accepted video of this scene looks like, and the earlier attempts
    of the same sample name the defects that tend to recur in a redraw.
    """
    folder = item_dir(request)
    own = [(v, f) for v, f in reviewed(folder) if v["attempt"] != request["attempt"]]
    rejected = [(v, f) for v, f in own if v["score"] <= 3][-2:]
    accepted = []
    for sibling in sorted(folder.parent.iterdir()):
        if sibling != folder and sibling.is_dir():
            accepted += [(v, f) for v, f in reviewed(sibling) if v["score"] >= 4]
    accepted = sorted(accepted, key=lambda pair: -pair[0]["score"])[:1]
    if not accepted and not rejected:
        return []
    parts = [text(ANCHOR_INTRO)]
    for verdict, video in accepted:
        parts.append(
            text(
                f"REFERENCE, ACCEPTED (score {verdict['score']}), another sample of this family. "
                f"The expert's note: {verdict.get('summary', '')[:700]}"
            )
        )
        parts += labelled(sample(video, ANCHOR_FRAMES), "Accepted reference frame", GUIDE_PX)
    for verdict, video in rejected:
        defects = "; ".join(
            f"{i.get('t', '')}: {i.get('detail', '')}"
            for i in verdict.get("issues", [])
            if not str(i.get("detail", "")).lower().startswith("minor")
        )
        parts.append(
            text(
                f"REFERENCE, REJECTED (score {verdict['score']}), an earlier attempt of THIS "
                f"sample. The defects the expert found: {defects[:900]}"
            )
        )
        parts += labelled(sample(video, ANCHOR_FRAMES), "Rejected reference frame", GUIDE_PX)
    parts.append(text("End of the references. Everything below is the video under review."))
    return parts


def judge_single(
    request: dict[str, Any], pool: Pool, passes: int = 2, lenient: bool | None = None
) -> dict[str, Any]:
    """Verdict fields for a single-take video (the strictest of ``passes`` independent reads)."""
    parts = context(request, lenient)
    if ANCHORS:
        parts += anchors(request)
    parts.append(text(f"The prompt the video was made from:\n{request.get('prompt_used', '')}"))
    if WITH_VIDEO:
        parts += [
            text("The VIDEO under review, playing:"),
            client.media_part(Path(request["video"])),
        ]
    parts.append(text("The VIDEO under review, as stills in order:"))
    parts += labelled(sample(request["video"]), "Video frame", FRAME_PX)
    metrics = request.get("metrics") or {}
    parts.append(
        text(
            f"Measured: first frame matches the first photograph {metrics.get('start_similarity')}"
            f", last frame matches the last photograph {metrics.get('end_similarity')} (1.0 = "
            f"identical), possible cuts at {metrics.get('possible_cuts')}.\n\n{VERDICT_ASK}"
        )
    )
    answers = [pool.ask(parts, VERDICT_SCHEMA)]
    while len(answers) < passes and answers[-1]["score"] >= 4:
        answers.append(pool.ask(parts, VERDICT_SCHEMA))
    worst = dict(min(answers, key=lambda a: a["score"]))
    first_score = worst["score"]
    if VERIFY and first_score < 4:
        worst = confirm(request, worst, pool)
    return {**worst, "first_score": first_score, "pass_scores": [a["score"] for a in answers]}


def judge_either(request: dict[str, Any], pool: Pool) -> dict[str, Any]:
    """The better of a lenient and a strict anchored read (calibration 2026-10-07).

    On 100 Claude-labelled single takes an accept from either wording passed 26/50 of the videos
    Claude accepted and 6/50 of those it rejected (one wording alone: 19/50 and 6/50). The result
    is a candidate, not a confirmed accept: it still gets a short look from a Claude reviewer.
    """
    first = judge_single(request, pool, 1, lenient=True)
    reads = [first]
    if first["score"] < 4:
        reads.append(judge_single(request, pool, 1, lenient=False))
    best = max(reads, key=lambda r: r["score"])
    return {**best, "pass_scores": [r["score"] for r in reads]}


def window(video: str | Path, span: str, count: int = 10) -> list[tuple[float, np.ndarray]]:
    """Up to ``count`` consecutive-as-possible frames around the times named in ``span``."""
    capture = cv2.VideoCapture(str(video))
    fps = capture.get(cv2.CAP_PROP_FPS) or 24.0
    frames = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    times = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", span)]
    end = (len(frames) - 1) / fps
    lo = max(0.0, min(times, default=0.0) - 0.25)
    hi = min(end, max(times, default=end) + 0.25)
    if hi <= lo:
        lo, hi = 0.0, end
    first, last = round(lo * fps), round(hi * fps)
    picks = sorted({round(first + i * (last - first) / max(1, count - 1)) for i in range(count)})
    return [(i / fps, frames[min(i, len(frames) - 1)]) for i in picks]


def confirm(request: dict[str, Any], read: dict[str, Any], pool: Pool) -> dict[str, Any]:
    """Re-check each claimed defect on close frames; a video whose defects all fail is a 4.

    A first read invents defects (a "second brick", "lands on the wrong tray") on about two of
    three good videos (calibration 2026-10-07), so a defect counts only if a second, narrow look at
    the frames around its time finds it again.
    """
    claims = [i for i in read["issues"] if not i["detail"].lower().startswith("minor")][:5]
    if not claims:
        return read

    def check(issue: dict[str, Any]) -> dict[str, Any]:
        parts = [
            text(CONFIRM_ASK.format(task=task_of(request), claim=issue["detail"], t=issue["t"])),
            text("The first photograph (how every object really looks, and its real size):"),
            photo(request["natural_first"], CLOSE_PX),
            text("The last photograph (the intended end):"),
            photo(request["natural_last"], CLOSE_PX),
            text("Frames of the video around the claimed time, in order:"),
            *labelled(window(request["video"], issue["t"]), "Video frame", CLOSE_PX),
        ]
        return {**issue, **pool.ask(parts, CONFIRM_SCHEMA)}

    with ThreadPoolExecutor(max_workers=len(claims)) as executor:
        checked = list(executor.map(check, claims))
    kept = [c for c in checked if c["present"]]
    dropped = [c for c in checked if not c["present"]]
    out = dict(read)
    out["issues"] = kept + [
        {**c, "detail": "minor: not confirmed on a second look: " + c["detail"]} for c in dropped
    ]
    if not kept:
        out["score"] = 4
        out["summary"] = "No claimed defect was confirmed on a second look. " + read["summary"]
    return out


def judge_step(
    step: dict[str, Any], first: str, last: str, index: int, pool: Pool
) -> dict[str, Any]:
    """One step clip against its two keyframes."""
    parts = [
        text(STEP_ASK.split("\n\nReturn JSON")[0]),
        text(f"The step's prompt:\n{step['prompt']}"),
        text("START photograph:"),
        photo(first),
        text("END photograph:"),
        photo(last),
        text("The CLIP, as stills in order:"),
        *labelled(sample(step["segment"], STEP_FRAMES), "Clip frame", FRAME_PX),
        text("Return JSON" + STEP_ASK.split("\n\nReturn JSON")[1]),
    ]
    return {"step": index, **pool.ask(parts, STEP_SCHEMA)}


def step_windows(request: dict[str, Any]) -> list[tuple[float, float]]:
    """Where each step's clip sits in the joined video, from the attempt record's fit plan."""
    record = json.loads(Path(request["video"]).with_suffix(".json").read_text())
    windows, t = [], 0.0
    for part in record["fit_plan"]:
        windows.append((t, t + part["out_s"]))
        t += part["out_s"]
    return windows


def issue_ranges(issues: list[dict[str, Any]]) -> list[tuple[float, float]]:
    """Time ranges (seconds) of the issues that are not marked minor."""
    found = []
    for issue in issues:
        if str(issue.get("detail", "")).lower().startswith("minor"):
            continue
        numbers = [
            float(x) for x in re.findall(r"\d+(?:\.\d+)?", str(issue.get("t", "")).split("(")[0])
        ]
        if numbers:
            found.append((min(numbers[:2]), max(numbers[:2])))
    return found


def implicated(
    flagged: list[int], windows: list[tuple[float, float]], ranges: list[tuple[float, float]]
) -> list[int]:
    """The steps to remake: those the whole-video read points at, backed by the step reads.

    The step reads flag most steps (27% of what they flag is real), so they only count where the
    whole-video read puts a defect in that step's time window; failing that, the first few flagged.
    """
    near = [
        i
        for i, (lo, hi) in enumerate(windows)
        if any(a <= hi + 0.3 and b >= lo - 0.3 for a, b in ranges)
    ]
    both = [i for i in near if i in flagged]
    chosen = both or near or flagged[:3]
    return chosen[: max(3, len(windows) // 3)]


def judge_stepwise(request: dict[str, Any], pool: Pool, workers: int = 6) -> dict[str, Any]:
    """Verdict fields for a joined per-step video.

    The score comes from the joined video alone (``judge_either``). The per-step reads flagged
    every step Claude flagged but also 116 it did not (24 videos, 2026-10-07), so they are not
    allowed to reject a video; they only name the steps to remake when the video is below 4.
    """
    whole = judge_either(request, pool)
    if whole["score"] >= 4:
        return {**whole, "bad_steps": [], "step_prompts": {}, "step_reads": []}
    steps, frames = request["steps"], request["keyframes"]
    cache_path = item_dir(request) / "review" / "judge_steps.json"
    cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}

    def one(index: int) -> dict[str, Any]:
        segment = Path(steps[index]["segment"])
        key = f"{segment.name}:{segment.stat().st_mtime_ns}"
        if key not in cache:
            cache[key] = judge_step(steps[index], frames[index], frames[index + 1], index, pool)
        return {**cache[key], "step": index}

    with ThreadPoolExecutor(max_workers=workers) as executor:
        results = list(executor.map(one, range(len(steps))))
    cache_path.write_text(json.dumps(cache, indent=1, ensure_ascii=False))
    flagged = [r["step"] for r in results if not r["ok"]]
    try:
        chosen = implicated(flagged, step_windows(request), issue_ranges(whole["issues"]))
    except (OSError, KeyError, ValueError):
        chosen = flagged[:3]
    bad = [r for r in results if r["step"] in chosen]
    issues = whole["issues"] + [
        {"type": "process", "t": f"step {r['step']}", "detail": r["defect"]} for r in bad
    ]
    return {
        **whole,
        "issues": issues,
        "bad_steps": chosen,
        "step_prompts": {
            str(r["step"]): r["revised_prompt"] for r in bad if r["revised_prompt"].strip()
        },
        "step_reads": results,
    }


def verdict_for(request: dict[str, Any], pool: Pool) -> dict[str, Any]:
    """The complete verdict JSON for a review request."""
    kind = request["kind"]
    if kind in ("frames", "keyframes"):
        return {
            "item": request["item"],
            "round": request.get("round"),
            "approve": True,
            "problems": [],
            "fix": "",
            "summary": "Approved without review: frame faults are caught at video review "
            "(policy 2026-10-07).",
            "reviewer": "auto",
        }
    stepwise = request.get("mode") == "stepwise"
    read = judge_stepwise(request, pool) if stepwise else judge_either(request, pool)
    score = max(1, min(5, int(read["score"])))
    revised = read.get("revised_prompt", "").strip()
    if score >= 4 or words(revised) > MAX_WORDS:
        revised = ""
    previous = [p for p in (request.get("previous_verdicts") or []) if p]
    best = max(
        [(score, request["attempt"])] + [(p.get("score") or 0, p["attempt"]) for p in previous]
    )
    verdict = {
        "item": request["item"],
        "attempt": request["attempt"],
        "score": score,
        "action": "accept" if score >= 4 else "regenerate",
        "best_attempt": best[1],
        "issues": read["issues"],
        "correction": "",
        "revised_prompt": revised,
        "summary": read["summary"],
        "walkthrough": read["walkthrough"],
        "reviewer": REVIEWER,
        "confirmed": False,
    }
    if stepwise:
        verdict.update(
            bad_steps=read["bad_steps"] if score < 4 else [],
            step_prompts=read["step_prompts"] if score < 4 else {},
            step_reads=read["step_reads"],
        )
    else:
        verdict["pass_scores"] = read["pass_scores"]
    return verdict


def attempt_number(req: Path) -> int | None:
    """The attempt number of an ``a<N>.request.json``, or None for a frame or keyframe review."""
    name = req.name.split(".")[0]
    return int(name[1:]) if name[:1] == "a" and name[1:].isdigit() else None


def pending(runs: list[str]) -> list[Path]:
    """Unclaimed review requests without a verdict, oldest first.

    A video request is skipped when a later attempt of the same sample already has a request:
    the controller has moved on, and a verdict on the old attempt would only be noise.
    """
    found = []
    for run in runs:
        for req in (ROOT / run).glob("*/*/review/*.request.json"):
            done = req.with_name(req.name.replace("request", "verdict"))
            claim = req.with_name(req.name.replace("request.json", "claim"))
            if done.exists() or claim.exists():
                continue
            number = attempt_number(req)
            if number is not None and any(
                (attempt_number(other) or 0) > number
                for other in req.parent.glob("a*.request.json")
            ):
                continue
            found.append(req)
    return sorted(found, key=lambda r: r.stat().st_mtime)


TRIAGE_KEEP = 3.0  # mean of the strict and lenient anchored reads; calibration 2026-10-07:
# keeps 42/50 of the videos Claude accepted and drops 30/50 of the ones it rejected


def triage(runs: list[str], workers: int, out: Path) -> None:
    """Rank the pending video reviews by two Gemini reads and approve the frame reviews.

    Frame and keyframe requests get the auto-approval (policy 2026-10-07). Each video request is
    read twice with the references (strict and lenient wording) and ranked by the mean; nothing
    is written into the runs for videos, so a controller keeps waiting on them until a reviewer
    gives a real verdict. The ranking is written to ``out`` for the reviewer to work from.
    """
    pool = Pool()
    requests = []
    for req in pending(runs):
        request = json.loads(req.read_text())
        if request["kind"] in ("frames", "keyframes"):
            claim = req.with_name(req.name.replace("request.json", "claim"))
            if claim.exists():
                continue
            Path(request["verdict_path"]).write_text(
                json.dumps(verdict_for(request, pool), indent=1, ensure_ascii=False)
            )
            logger.info("auto-approved %s %s", request["item"], req.name)
        else:
            requests.append((req, request))

    def read(pair: tuple[Path, dict[str, Any]]) -> dict[str, Any]:
        req, request = pair
        try:
            strict = judge_single(request, pool, 1, lenient=False)
            lenient = judge_single(request, pool, 1, lenient=True)
        except Exception as exc:  # noqa: BLE001
            return {"item": request["item"], "request": str(req), "error": str(exc)[:200]}
        return {
            "item": request["item"],
            "attempt": request["attempt"],
            "request": str(req),
            "grid": request.get("grid"),
            "verdict_path": request["verdict_path"],
            "strict": strict["score"],
            "lenient": lenient["score"],
            "mean": (strict["score"] + lenient["score"]) / 2,
            "strict_summary": strict["summary"],
            "lenient_summary": lenient["summary"],
            "issues": strict["issues"],
        }

    with ThreadPoolExecutor(max_workers=workers) as executor:
        rows = list(executor.map(read, requests))
    rows.sort(key=lambda r: -r.get("mean", -1))
    out.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    keep = [r for r in rows if r.get("mean", 0) >= TRIAGE_KEEP]
    logger.info(
        "videos=%d kept=%d dropped=%d errors=%d calls=%d -> %s",
        len(rows),
        len(keep),
        len([r for r in rows if "mean" in r]) - len(keep),
        len([r for r in rows if "error" in r]),
        pool.calls,
        out,
    )


def serve(runs: list[str], workers: int, loop: bool, poll_s: float) -> None:
    """Answer pending requests; with ``loop`` keep polling until interrupted."""
    pool = Pool()

    def handle(req: Path) -> str:
        claim = req.with_name(req.name.replace("request.json", "claim"))
        try:
            claim.touch(exist_ok=False)
        except FileExistsError:
            return f"{req}: taken"
        request = json.loads(req.read_text())
        try:
            verdict = verdict_for(request, pool)
        except Exception as exc:  # noqa: BLE001 - one bad request must not stop the loop
            claim.unlink(missing_ok=True)
            return f"FAILED {request['item']} {req.name}: {str(exc)[:200]}"
        path = Path(request["verdict_path"])
        if not path.parent.exists() or not req.exists():
            return f"WITHDRAWN {request['item']} {req.name}"
        path.write_text(json.dumps(verdict, indent=1, ensure_ascii=False))
        outcome = verdict.get("score", "approve")
        return f"{request['item']} {req.name}: {outcome} {verdict.get('bad_steps', '')}"

    while True:
        requests = pending(runs)
        if requests:
            with ThreadPoolExecutor(max_workers=workers) as executor:
                for line in executor.map(handle, requests):
                    logger.info("%s", line)
            logger.info("calls=%d failures=%d", pool.calls, pool.failures)
        if not loop:
            return
        time.sleep(poll_s)


def calibrate(run: str, count: int, workers: int, out: Path, seed: int, passes: int) -> None:
    """Replay requests that have a Claude verdict and report agreement (writes only ``out``)."""
    pool = Pool()
    pairs = []
    for verdict_path in (ROOT / run).glob("*/*/review/a*.verdict.json"):
        req = verdict_path.with_name(verdict_path.name.replace("verdict", "request"))
        verdict = json.loads(verdict_path.read_text())
        if not req.exists() or str(verdict.get("reviewer", "")).startswith("gemini"):
            continue
        request = json.loads(req.read_text())
        if Path(request["video"]).exists() and verdict.get("score"):
            pairs.append((request, verdict))
    rng = random.Random(seed)
    rng.shuffle(pairs)
    by_score: dict[int, list] = {}
    for pair in pairs:
        by_score.setdefault(pair[1]["score"], []).append(pair)
    chosen = []
    while len(chosen) < count and any(by_score.values()):
        for score in sorted(by_score):
            if by_score[score] and len(chosen) < count:
                chosen.append(by_score[score].pop())

    def one(pair: tuple[dict, dict]) -> dict[str, Any]:
        request, verdict = pair
        try:
            if request.get("mode") == "stepwise":
                read = judge_stepwise_dry(request, pool)
            else:
                read = judge_single(request, pool, passes)
        except Exception as exc:  # noqa: BLE001
            return {"item": request["item"], "error": str(exc)[:200]}
        return {
            "item": request["item"],
            "attempt": request["attempt"],
            "claude": verdict["score"],
            "claude_bad_steps": verdict.get("bad_steps"),
            "gemini": read["score"],
            "first_score": read.get("first_score"),
            "pass_scores": read.get("pass_scores"),
            "bad_steps": read.get("bad_steps"),
            "summary": read["summary"],
            "claude_summary": verdict.get("summary", "")[:400],
        }

    with ThreadPoolExecutor(max_workers=workers) as executor:
        rows = list(executor.map(one, chosen))
    out.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    report(rows)
    logger.info("calls=%d failures=%d -> %s", pool.calls, pool.failures, out)


def judge_stepwise_dry(request: dict[str, Any], pool: Pool) -> dict[str, Any]:
    """``judge_stepwise`` without its on-disk step cache (for calibration)."""
    steps, frames = request["steps"], request["keyframes"]
    with ThreadPoolExecutor(max_workers=6) as executor:
        results = list(
            executor.map(
                lambda i: judge_step(steps[i], frames[i], frames[i + 1], i, pool),
                range(len(steps)),
            )
        )
    bad = [r["step"] for r in results if not r["ok"]]
    return {
        "score": 4 if not bad else (3 if len(bad) <= 2 else 2),
        "bad_steps": bad,
        "summary": "; ".join(f"step {r['step']}: {r['defect']}" for r in results if not r["ok"]),
    }


def report(rows: list[dict[str, Any]]) -> None:
    """Print the accept confusion table and the score table of a calibration."""
    rows = [r for r in rows if "error" not in r]
    table = {(c, g): 0 for c in (True, False) for g in (True, False)}
    for row in rows:
        table[(row["claude"] >= 4, row["gemini"] >= 4)] += 1
    both, miss, false_accept, reject = (
        table[(True, True)],
        table[(True, False)],
        table[(False, True)],
        table[(False, False)],
    )
    logger.info("n=%d  both accept=%d  both reject=%d", len(rows), both, reject)
    logger.info("gemini accepts, claude rejected (false accept)=%d", false_accept)
    logger.info("gemini rejects, claude accepted (missed accept)=%d", miss)
    if both + false_accept:
        logger.info("precision of a gemini accept: %.2f", both / (both + false_accept))
    if both + miss:
        logger.info("recall of claude accepts: %.2f", both / (both + miss))
    for claude in sorted({r["claude"] for r in rows}):
        got = [r["gemini"] for r in rows if r["claude"] == claude]
        logger.info("claude %d -> gemini %s", claude, {g: got.count(g) for g in sorted(set(got))})


def main() -> None:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve", help="answer pending review requests")
    s.add_argument("--runs", nargs="+", required=True)
    s.add_argument("--workers", type=int, default=4)
    s.add_argument("--loop", action="store_true")
    s.add_argument("--poll-s", type=float, default=60.0)
    c = sub.add_parser("calibrate", help="replay requests that have a Claude verdict")
    c.add_argument("--run", required=True)
    c.add_argument("--n", type=int, default=80)
    c.add_argument("--workers", type=int, default=6)
    c.add_argument("--passes", type=int, default=2)
    c.add_argument("--seed", type=int, default=20261007)
    c.add_argument("--out", type=Path, required=True)
    c.add_argument("--with-video", action="store_true")
    c.add_argument("--no-verify", action="store_true")
    c.add_argument("--strict", action="store_true")
    c.add_argument("--no-anchors", action="store_true")
    c.add_argument("--frame-px", type=int, default=0)
    c.add_argument("--max-frames", type=int, default=0)
    t = sub.add_parser("triage", help="rank pending video reviews, approve frame reviews")
    t.add_argument("--runs", nargs="+", required=True)
    t.add_argument("--workers", type=int, default=6)
    t.add_argument("--out", type=Path, required=True)
    r = sub.add_parser("report", help="print the tables of a saved calibration")
    r.add_argument("--file", type=Path, required=True)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    if getattr(args, "frame_px", 0):
        globals()["FRAME_PX"] = args.frame_px
    if getattr(args, "max_frames", 0):
        globals()["MAX_VIDEO_FRAMES"] = args.max_frames
    if getattr(args, "no_anchors", False):
        globals()["ANCHORS"] = False
    if getattr(args, "strict", False):
        globals()["LENIENT"] = False
    if getattr(args, "no_verify", False):
        globals()["VERIFY"] = False
    if getattr(args, "with_video", False):
        globals()["WITH_VIDEO"] = True
    if args.cmd == "serve":
        serve(args.runs, args.workers, args.loop, args.poll_s)
    elif args.cmd == "triage":
        triage(args.runs, args.workers, args.out)
    elif args.cmd == "calibrate":
        calibrate(args.run, args.n, args.workers, args.out, args.seed, args.passes)
    else:
        report(json.loads(args.file.read_text()))


if __name__ == "__main__":
    main()
