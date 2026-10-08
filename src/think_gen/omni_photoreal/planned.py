"""Round 10 (owner plan, 2026-09-29): VBVR videos made the WorldReasonBench way.

The owner's direction: WorldReasonBench videos made from only a first image and a planned prompt
look far better than our edits, so do the same for VBVR:

1. **First frame.** The Blender first frame is re-staged as a real photograph with real everyday
   objects (toys, Lego bricks, fruit, books, gift boxes; never plain shapes, targets included)
   and a detailed, lived-in background (``design.py``).
2. **Planned prompt.** Gemini 3.1 Pro sees the photograph, the abstract VBVR clip (the answer) and
   the Blender clip (the same framing as the photograph), reads the task, works out exactly what
   happens and directs one continuous shot: timecoded beats, a physical cause for each movement,
   invariants and negatives (WorldReasonBench planner v2, adapted; ``scripts/worldreasonbench``).
3. **Video.** Omni image-to-video from the photograph and the planned prompt only.

The clips are used only by the planner, as the reference for motion and outcome; Omni never sees
them.
"""

import argparse
import hashlib
import json
import logging
import re
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from think_gen.omni_photoreal import client, design, sources
from think_gen.omni_photoreal.detailed import abstract_guide, bench_dir
from think_gen.omni_photoreal.prompt import lint
from think_gen.omni_photoreal.run import (
    OUTPUTS,
    RUN_ROOT,
    contact_sheet,
    first_frame,
    guide_for,
    next_attempt,
    probe,
)

logger = logging.getLogger(__name__)

ARM = "detail:gen-plan"
ARM_LAST = "detail:gen-plan+last"  # + a natural last frame as Omni's <LAST_FRAME>
LAST_PROMPT = (
    "Image1 is a real photograph. Image2 is a computer rendering of the same scene from the same "
    "viewpoint a moment later, after some objects have moved or changed. Make the real photograph "
    "of that later moment: the same photograph as Image1, with the same camera, framing, place, "
    "light, background details and the same real objects looking exactly as they do in Image1 "
    "(same kind, material, colour and size), except that every object that moved now lies where "
    "Image2 shows it, turned as Image2 shows it, and every object that changed (fell over, mixed, "
    "filled, lit up, turned, appeared or disappeared) is now in the state Image2 shows, in "
    "Image1's real look. Objects that did not move or change stay exactly as they are in Image1. "
    "No new objects, no copies, nothing left behind where a moved object used to be."
)
LAST_TAIL = "Use Image1 as the first frame and Image2 as the last frame."
# Round 11 (2026-09-30): editing the natural first frame to MOVE objects failed often (the image
# model returned a copy of the first frame, moved a target too, or copied the rendering's look).
# Restyling the Blender LAST frame with the natural first frame as the look reference puts every
# object exactly where the rendering ends it and kept every background detail on G-8/00001.
RESTYLE_PROMPT = (
    "Image1 is a computer rendering. Image2 is a real photograph of the same scene from the same "
    "camera, taken a moment EARLIER. Make the real photograph of the moment Image1 shows: it must "
    "look exactly like Image2 -- the same place, light, surface, every background detail around "
    "the edges, and the same real objects with exactly the same look, material, colour and size "
    "as in Image2 -- but every object must be exactly where Image1 has it, turned as Image1 has "
    "it and in the state Image1 shows. Where an object stood in Image2 but not in Image1, show the "
    "bare surface. Never copy Image1's look, plain shapes or colours; copy only where things are "
    "and what state they are in. Keep every printed label, number and mark of Image2 exactly as "
    "it is and add no new words."
)
LAST_METHODS = ("restyle", "restyle", "move", "restyle", "move")
# Owner, 2026-09-29: "the last frame is wrong in almost all videos" -- test a detailed end state
# in the prompt (+end), a natural last frame (+last), and both, against the plain plan.
ARM_END = "detail:gen-plan+end"
ARM_BOTH = "detail:gen-plan+end+last"
ARMS = (ARM, ARM_END, ARM_LAST, ARM_BOTH)
# Every natural last frame that failed its check was wrong (a pouch turned into the rendering's
# triangle, crates recoloured or rearranged, mallets added) and every video made from one was
# wrong, 2026-09-30; so a last frame gets five tries and is only ever used once it passes.
LAST_FRAME_TRIES = 5
END_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "moved": {"type": "string"},
        "end_state": {"type": "string"},
    },
    "required": ["moved", "end_state"],
}
END_INSTRUCTION = """\
Image1 is the first frame of a real video: a photograph. Image2 is a computer rendering of the \
LAST frame of the same video, framed exactly like Image1, and Video1 is a flat diagram of the \
whole video (same layout, squeezed into the middle of its frame). How their objects appear in the \
photograph: {mapping}
The task: <<<{task}>>>

Return JSON:
- moved: for each object that moves or changes, where it starts and exactly where it is in the \
last frame (from Image2 and the end of Video1).
- end_state: one paragraph of 50-100 words describing ONLY the final frame of the real video, \
naming every object as it looks in Image1. Start with "At the end, from about {reach} seconds \
until the last frame," then for every object that moved, exactly where it rests, relative to the \
picture and to named objects of Image1 (for example "the bear cookie lies inside the bear outline \
in the top-left corner of the cream mat"), and its orientation when that matters (upright, as at \
the start); then which places are now empty (for example "the black slate is empty"), which \
objects never moved and still lie where they started, and the exact count of each kind of object \
in the frame (each appears exactly once). Words only, no numbers except the seconds; never \
mention diagrams, renderings, shapes, videos or tasks.\
"""
# A composed last frame (``composed.py``) deliberately differs from the rendering's end where the
# rendering is unphysical or the reviewer asked (O-62: the ball rests on the ground instead of
# leaving the frame; O-16: both spotlights stay). The planner and the end-state writer read only
# the rendering, so their prompts contradicted the frame Omni must end on (O-16 attempt 1,
# 2026-10-01: "the spotlights merge into one unit"); they now also see the composed photograph.
PLAN_COMPOSED_NOTE = (
    "\n\nImage2 is the exact LAST frame of the video: the same photograph after the task. The "
    "video must end exactly on Image2. Where Image2 differs from the end of the videos (an object "
    "the rendering lets leave the frame rests on the ground instead, objects the rendering merges "
    "or removes stay as Image2 shows them), Image2 is right: plan the motion that leads to Image2."
)
END_COMPOSED_NOTE = (
    "\n\nImage3 is the exact last frame of the real video, a photograph. Where Image3 differs from "
    "Image2, Image3 is right: describe Image3."
)
DURATION_S = 6


def duration_for(item: sources.Item) -> int:
    """Omni clip length for an item: its Blender clip's length plus a second, 5-10 s (round 11).

    A fixed 6 s squeezed the multi-step families (O-31, O-44: 9-10 s) and stretched the 2 s ones.
    """
    return int(min(10, max(5, round(item.duration) + 1)))


PREPARE_TRIES = 4  # Pro returned 503 "high demand" and dropped connections (2026-09-29 21:00)
CALL_TIMEOUT_S = 480.0  # WorldReasonBench: a call still pending after this is a stall

PLAN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "inventory": {"type": "string"},
        "task": {"type": "string"},
        "solution": {"type": "string"},
        "mechanism": {"type": "string"},
        "camera": {"type": "string"},
        "beats": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"t": {"type": "string"}, "event": {"type": "string"}},
                "required": ["t", "event"],
            },
        },
        "final_state": {"type": "string"},
        "invariants": {"type": "array", "items": {"type": "string"}},
        "omni_prompt": {"type": "string"},
    },
    "required": [
        "inventory", "task", "solution", "mechanism", "camera", "beats",
        "final_state", "invariants", "omni_prompt",
    ],
}  # fmt: skip

PLAN_INSTRUCTION = """\
You are the director of one image-to-video generation.

Image1 is the exact first frame of the video: a real photograph. Video1 is a flat diagram of the \
same task and Video2 a computer rendering of it. Video2 is framed exactly like Image1; Video1 \
shows the same layout from the same viewpoint, squeezed into the middle of its frame. Both videos \
show exactly what must happen: which objects move or change, their paths, order and timing, and \
the final arrangement. They are the answer: follow them, not your own guess. How their objects \
appear in the photograph: {mapping}
The task: <<<{task}>>>

A video model will animate Image1 into ONE continuous {dur}-second shot at 720p. It renders well \
but reasons poorly and invents motion, so you must spell out exactly what happens.

Work in this order:
1. inventory: every object in Image1 that matters, as it looks in the photograph (colour, \
material, kind), where it is (for example "upper left", "a third of the way in from the right \
edge", "just below the red plate"), and which object of the videos it is. Count each kind.
2. task: one line stating what happens, in plain words.
3. solution: exactly what happens, taken from the videos. For each object that moves or changes: \
where it starts, the direction and shape of its path, where it ends (relative to the other \
objects in Image1, for example "centred on the red plate"), and in what order. Check the end \
against the last frame of Video1.
4. mechanism: the realistic physical cause of each movement in this real scene (a person's hand \
slides it, it rolls after a light push, ...). Nothing moves by itself unless physics moves it. If \
a person acts, one hand (or a pair of hands) reaches in from the edge of the picture, touches only \
the object it moves, and leaves when done.
5. camera: a static camera at the viewpoint of Image1, unless something that matters would leave \
the frame; then one smooth, continuous move that keeps it in view. Never cut. One sentence.
6. beats: 3 to 5 timed beats that together cover 0-{dur} s, written like "0-2s". The first \
change starts within the first second; real-time speed, never slow motion; the final arrangement \
is reached by about {reach} s and then held still to the end. Each beat is one visible event led \
by a process verb (slides, rolls, lifts, sets down, tips over) and names the objects as they look \
in Image1, with its direction and where it ends relative to Image1's objects (for example "slides \
up and to the left onto the pink spot near the top-left corner"). Positions are always words \
relative to the picture and to other objects, never numbers.
7. final_state: the exact end arrangement, which must be visible in the final frame.
8. invariants: every object keeps its size, shape and colour; each object appears exactly once \
(no copies, nothing new appears); objects that do not move stay exactly where they are; the \
background stays the same.
9. omni_prompt: the final prompt for the video model, 110-190 words, present tense, plain prose, \
no markdown. Structure it exactly as:
   - Start with "In a single continuous shot with no cuts," then the camera in plain words (for \
example "a static camera looking straight down at the table"), then one sentence naming the \
scene and the key objects as they appear in Image1 and where they are.
   - Then the beats, each prefixed with its timecode in square brackets, e.g. "[0-2s] ...".
   - One sentence with the mechanism.
   - One sentence with the invariants, stating the exact number of each moving object and each \
target, and that the final arrangement is clearly visible at the end.
   - End with negatives: no scene cuts, no slow motion, no captions or subtitles, no text or \
numbers drawn on anything, no music, no voice-over, and no new objects or people.
   - Final sentence: "Use this image as the starting frame."
   Never mention diagrams, renderings, shapes, videos, benchmarks, tasks or this planning process \
in omni_prompt.\
"""

LEAKS = ("diagram", "diagrams", "rendering", "render", "video1", "video2", "image1", "shapes")


def prompt_leaks(text: str) -> list[str]:
    """Planning words that must not reach Omni (they would describe the clips, not the scene)."""
    words = set(re.findall(r"[a-z0-9]+", text.lower()))
    return [w for w in LEAKS if w in words]


def mapping_text(plan: dict[str, Any]) -> str:
    """ "the orange triangle -> a mandarin; ..." from the design's movers, changers and markers."""
    # an object that is not in the first frame has the count "zero": written out, the planner
    # and the end-state writer copied it ("the zero rubber O-ring", 15 of 207 plans, 2026-10-07)
    return "; ".join(
        f"the {o['rendered_as']} -> "
        + (
            f"{o['real_object']} (not in the first frame: it is brought in during the video)"
            if design.absent(o)
            else f"{o['count_in_words']} {o['real_object']}"
        )
        for o in plan["objects"]
        if o["role"] in ("moves", "changes", "marker")
    )


def make_first_frame(item: sources.Item, item_dir: Path, keys: list[client.Key]) -> Path:
    """Stage 1: the Blender guide, the real-object design and the natural first frame (cached)."""
    first_frame(item.video, item_dir / "blender_first.png")
    guide_for(item, item_dir, keys, "outpaint", "full")
    plan = design.describe_design(
        item_dir / "guide" / "guide.mp4",
        " ".join(t for t in (item.design_caption, item.prompt) if t),
        item_dir / "design",
        keys,
        defects=[f["detail"] for f in item.render_flags if isinstance(f, dict) and "detail" in f],
    )
    refs = design.make_references(
        item_dir / "guide" / "guide_first.png", plan, item_dir / "design", keys, first_only=True
    )
    return refs["natural_first"]


def make_end_state(
    item: sources.Item, item_dir: Path, keys: list[client.Key], dur: int = DURATION_S
) -> dict[str, Any]:
    """The detailed end-state paragraph (``plan/end_state.json``, cached; a text call, so it is
    resent on the next key when it fails)."""
    cache = item_dir / "plan" / "end_state.json"
    if cache.exists():
        return json.loads(cache.read_text())
    plan = json.loads((item_dir / "design" / "design.json").read_text())
    text = END_INSTRUCTION.format(
        mapping=mapping_text(plan),
        task=(bench_dir(item) / "prompt.txt").read_text().strip(),
        reach=dur - 1,
    )
    media = [
        item_dir / "design" / "natural_first.png",
        item_dir / "design" / "guide_last.png",
        abstract_guide(item, item_dir),
    ]
    if composed_last(item_dir):
        media.append(item_dir / "design" / "natural_last.png")
        text += END_COMPOSED_NOTE
    body = client.json_request(media, text, END_SCHEMA)
    errors: list[str] = []
    for key in keys:
        try:
            response, log = client.interact(body, key, timeout=600, attempts=2, base_delay=20)
            result = json.loads(client.output_text(response))
        except (client.GoogleApiError, client.UnknownOutcomeError, ValueError) as exc:
            errors.append(str(exc)[:200])
            continue
        result["end_state"] = " ".join(result["end_state"].split())
        result.update(
            leaks=prompt_leaks(result["end_state"]),
            model=body["model"],
            call={**log, "earlier_errors": errors},
        )
        cache.write_text(json.dumps(result, indent=1, ensure_ascii=False))
        return result
    raise RuntimeError(f"{item.key}: end-state writer failed on every key: {errors}")


def with_end_state(prompt: str, end_state: str) -> str:
    """The planned prompt with the end-state paragraph inserted before its negatives.

    Inserted at a sentence boundary: the marker can sit inside a sentence ("There are exactly ...,
    and no scene cuts"), and splitting there produced "There are At the end ..." (O-32, 10-01).
    """
    for marker in ("No scene cuts", "no scene cuts", "Use this image as the starting frame."):
        at = prompt.find(marker)
        if at > 0:
            cut = max(prompt.rfind(". ", 0, at), prompt.rfind("] ", 0, at))
            cut = cut + 2 if cut >= 0 else at
            return f"{prompt[:cut].rstrip()} {end_state} {prompt[cut:].lstrip()}"
    return f"{prompt.rstrip()} {end_state}"


LAST_CHECK = """\
Image1 is the first frame of a real video (a photograph). Image2 is a computer rendering of the \
video's LAST frame, framed like Image1 (it shows where things end, not how they look). Image3 is \
a photograph made as that last frame. The objects to check (as rendered -> as real): \
{mapping}. IGNORE these targets completely, whether visible or not (they are often covered by \
the object resting on them): {markers}.
Return JSON:
- problems: every way Image3 is wrong as the real last frame: an object that moved is not where \
Image2 has it (off by more than about its own width) or not turned as Image2 has it; an object \
that changed state (fell, mixed, filled, lit up, turned) is not in the state Image2 shows; an \
object that should not move or change has; an object looks different from how it looks in Image1 \
apart from the change Image2 shows (for example it turned into a plain triangle or block, or \
changed kind or colour); an object from Image1 is missing or appears twice; \
or the camera, framing, place or background details differ from Image1. Targets or markers that \
are covered are expected. Rendering-only things in Image2 that Image1 does not have are not \
expected in Image3.
- same_layout: true only if problems is empty.\
"""


def check_last(
    first: Path, guide_last: Path, candidate: Path, plan: dict[str, Any], key: client.Key
) -> dict[str, Any]:
    """Is the natural last frame right: movers where the rendering ends them, looks as in the
    natural first frame? (The first-frame check misfired here: it called targets covered by the
    objects resting on them "missing" and picked a frame whose gift box had turned back into the
    rendering's triangle, G-5/00000, 2026-09-29.)"""
    body = client.json_request(
        [first, guide_last, candidate],
        LAST_CHECK.format(
            mapping="; ".join(
                f"the {o['rendered_as']} -> {o['real_object']}"
                for o in plan["objects"]
                if o["role"] in ("moves", "changes")
            ),
            markers="; ".join(o["real_object"] for o in plan["objects"] if o["role"] == "marker")
            or "none",
        ),
        design.LAYOUT_SCHEMA,
    )
    response, _ = client.interact(body, key, timeout=600, attempts=3, base_delay=20)
    return json.loads(client.output_text(response))


def looks_text(plan: dict[str, Any], item_dir: Path) -> str:
    """Each task object's real look and the written end state, for the last-frame edit.

    Round 11 (2026-09-30): with only "Image2 shows where things end" the image model copied the
    rendering's look into the last frame (a red yarn ball became a smooth sphere 5 times out of 5,
    a gift box a plain block) and dropped background items.
    """
    looks = "; ".join(
        f"the {o['real_object']} stays {o['real_look']}"
        for o in plan["objects"]
        if o["role"] in ("moves", "changes", "marker") and o.get("real_look")
    )
    text = (
        " Use Image2 only as a map of where things end and what state they end in; never copy "
        "its look, its plain shapes or its colours. Every background detail of Image1 (every item "
        "around the edges, every mark on the surface) stays exactly as it is."
    )
    if looks:
        text += f" The objects keep their real look from Image1: {looks}."
    end = read_json_file(item_dir / "plan" / "end_state.json")
    if end and end.get("end_state"):
        text += " " + end["end_state"].replace("At the end, from about", "In this later moment,", 1)
    return text


def read_json_file(path: Path) -> Any:
    """JSON at ``path`` or None."""
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, ValueError):
        return None


def make_last_frame(item_dir: Path, keys: list[client.Key]) -> Path:
    """The natural last frame (``design/natural_last.png``, cached): the natural first frame with
    every mover moved to where the Blender last frame has it, layout-checked like the first."""
    out_dir = item_dir / "design"
    last = out_dir / "natural_last.png"
    if last.exists():
        return last
    plan = json.loads((out_dir / "design.json").read_text())
    guide_last = out_dir / "guide_last.png"
    checks = []
    extra = looks_text(plan, item_dir)
    looks = "; ".join(
        f"the {o['real_object']} stays {o['real_look']}"
        for o in plan["objects"]
        if o["role"] in ("moves", "changes", "marker") and o.get("real_look")
    )
    notes = out_dir / "reviewer_last.txt"  # a frame reviewer's request (round 11)
    note = (
        " Also: " + notes.read_text().strip()
        if notes.exists() and notes.read_text().strip()
        else ""
    )
    for number in range(LAST_FRAME_TRIES):
        candidate = out_dir / f"natural_last_try{number}.png"
        method = LAST_METHODS[number % len(LAST_METHODS)]
        if not candidate.exists():
            if method == "restyle":
                seam_notes = " ".join(
                    (out_dir / n).read_text()
                    for n in ("reviewer_first.txt", "reviewer_last.txt")
                    if (out_dir / n).exists()
                )
                images = [
                    design.square_source(guide_last, out_dir, seam_notes),
                    out_dir / "natural_first.png",
                ]
                prompt = RESTYLE_PROMPT + (
                    f" The objects keep their real look from Image2: {looks}." if looks else ""
                )
            else:
                images = [out_dir / "natural_first.png", guide_last]
                prompt = LAST_PROMPT + extra
            design._image(
                client.image_edit_request(images, prompt + note, "16:9"),
                keys[(2 + number) % len(keys)],
                candidate,
                (1280, 720),
            )
        check = check_last(out_dir / "natural_first.png", guide_last, candidate, plan, keys[0])
        checks.append({"file": candidate.name, "method": method, **check})
        logger.info("last frame try %d: %s %s", number, check["same_layout"], check["problems"])
        if check["same_layout"]:
            break
    best = min(checks, key=lambda c: (not c["same_layout"], len(c["problems"])))
    last.write_bytes((out_dir / best["file"]).read_bytes())
    (out_dir / "natural_last_checks.json").write_text(json.dumps(checks, indent=1))
    logger.info("natural last frame made: %s (%s)", last, best["file"])
    return last


def last_frame_passed(item_dir: Path) -> bool | None:
    """Did the chosen natural last frame pass its check (None when unknown)? A composed last
    frame (``composed.py``: the first photograph's own objects moved) is final by construction;
    the frame reviewer judges it."""
    if (item_dir / "design" / "composite.json").exists():
        return True
    checks_file = item_dir / "design" / "natural_last_checks.json"
    if not checks_file.exists():
        return None
    return any(c["same_layout"] for c in json.loads(checks_file.read_text()))


def composed_last(item_dir: Path) -> bool:
    """Is the natural last frame a composed one (``composed.py``)?"""
    return (item_dir / "design" / "composite.json").exists()


def align_last(item_dir: Path) -> dict[str, Any] | None:
    """Undo the image model's stretch of the natural last frame (idempotent).

    Measured on 27 pairs (2026-10-07): every last frame made by the image model is the first
    photograph stretched 0.9% vertically about the centre (the model's 16:9 is 1.79:1 and its
    output is resized to 1280x720), so each video hopped about 3 px when it snapped to the last
    frame. The last frame is registered onto the first with one affine map (scale and shift only)
    and the rows this uncovers at the border are taken from the first photograph. Skipped for a
    composed last frame, for a map that is not a small stretch, and when already done.
    """
    des = item_dir / "design"
    first_png, last_png = des / "natural_first.png", des / "natural_last.png"
    mark = des / "natural_last.aligned.json"
    if composed_last(item_dir) or mark.exists() or not (first_png.exists() and last_png.exists()):
        return None
    first, last = cv2.imread(str(first_png)), cv2.imread(str(last_png))
    if first is None or last is None or first.shape != last.shape:
        return None
    h, w = first.shape[:2]
    small = (w // 2, h // 2)
    a = cv2.cvtColor(cv2.resize(first, small), cv2.COLOR_BGR2GRAY).astype(np.float32)
    b = cv2.cvtColor(cv2.resize(last, small), cv2.COLOR_BGR2GRAY).astype(np.float32)
    warp = np.eye(2, 3, dtype=np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 200, 1e-6)
    try:
        score, warp = cv2.findTransformECC(a, b, warp, cv2.MOTION_AFFINE, criteria, None, 5)
    except cv2.error:
        return None
    sx, sy = float(warp[0, 0]), float(warp[1, 1])
    shear = float(abs(warp[0, 1]) + abs(warp[1, 0]))
    tx, ty = float(warp[0, 2]) * 2, float(warp[1, 2]) * 2
    report: dict[str, Any] = {"score": round(float(score), 4), "sx": round(sx, 5)}
    report.update(sy=round(sy, 5), tx=round(tx, 2), ty=round(ty, 2))
    # a pair in which much of the picture moves registers with a lower score; its map is still
    # trusted when it is the image model's own stretch (1.0092 in height, none in width)
    typical = score > 0.6 and abs(sy - 1.0092) < 0.0015 and abs(sx - 1) < 0.001
    stretched = 0.004 < sy - 1 < 0.016 and abs(sx - 1) < 0.003 and shear < 0.003
    stretched = stretched and (score > 0.9 or typical)
    report["applied"] = stretched
    if stretched:
        full = warp.copy()
        full[:, 2] *= 2
        flags = cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP
        fixed = cv2.warpAffine(last, full, (w, h), flags=flags, borderMode=cv2.BORDER_CONSTANT)
        inside = cv2.warpAffine(np.full((h, w), 255, np.uint8), full, (w, h), flags=flags)
        fixed[inside < 250] = first[inside < 250]
        (des / "natural_last.stretched.png").write_bytes(last_png.read_bytes())
        cv2.imwrite(str(last_png), fixed)
    mark.write_text(json.dumps(report, indent=1))
    return report


def make_plan(
    item: sources.Item, item_dir: Path, keys: list[client.Key], dur: int = DURATION_S
) -> dict[str, Any]:
    """Stage 2: the planned prompt (``plan/plan.json``, cached). A text call is safe to resend,
    so a stall or failure moves on to the next key."""
    cache = item_dir / "plan" / "plan.json"
    if cache.exists():
        return json.loads(cache.read_text())
    cache.parent.mkdir(parents=True, exist_ok=True)
    plan = json.loads((item_dir / "design" / "design.json").read_text())
    text = PLAN_INSTRUCTION.format(
        mapping=mapping_text(plan),
        task=(bench_dir(item) / "prompt.txt").read_text().strip(),
        dur=dur,
        reach=dur - 1,
    )
    media = [
        item_dir / "design" / "natural_first.png",
        abstract_guide(item, item_dir),
        item_dir / "guide" / "guide.mp4",
    ]
    if composed_last(item_dir):
        media.append(item_dir / "design" / "natural_last.png")
        text += PLAN_COMPOSED_NOTE
    body = client.json_request(media, text, PLAN_SCHEMA)
    errors: list[str] = []
    for key in keys:
        try:
            response, log = client.interact(body, key, timeout=600, attempts=2, base_delay=20)
            result = json.loads(client.output_text(response))
        except (client.GoogleApiError, client.UnknownOutcomeError, ValueError) as exc:
            errors.append(str(exc)[:200])
            logger.warning("%s: planner failed on %s: %s", item.key, key.name, str(exc)[:160])
            continue
        result["omni_prompt"] = " ".join(result["omni_prompt"].split())
        result.update(
            leaks=prompt_leaks(result["omni_prompt"]),
            words=len(result["omni_prompt"].split()),
            model=body["model"],
            call={**log, "earlier_errors": errors},
        )
        if result["leaks"]:
            logger.warning("%s: planned prompt mentions %s", item.key, result["leaks"])
        cache.write_text(json.dumps(result, indent=1, ensure_ascii=False))
        return result
    raise RuntimeError(f"{item.key}: planner failed on every key: {errors}")


def generate(
    item: sources.Item,
    item_dir: Path,
    plan: dict[str, Any],
    keys: list[client.Key],
    arm: str = ARM,
    dur: int = DURATION_S,
) -> dict[str, Any]:
    """Stage 3: one Omni image-to-video draw in a fresh ``attempt-NN`` folder.

    A stalled call (no answer in ``CALL_TIMEOUT_S``) or a retryable error is resubmitted on the
    next key, at most three keys; each failed try is kept in the record.
    """
    first = item_dir / "design" / "natural_first.png"
    text = plan["omni_prompt"]
    if arm in (ARM_END, ARM_BOTH):
        text = with_end_state(text, make_end_state(item, item_dir, keys)["end_state"])
    last = None
    if arm in (ARM_LAST, ARM_BOTH):
        last = item_dir / "design" / "natural_last.png"
        text = text.replace("Use this image as the starting frame.", "").rstrip() + " " + LAST_TAIL
    body = client.video_generate_request(first, text, last=last, duration_s=dur, thinking="high")
    attempt = next_attempt(item_dir)
    attempt.mkdir(parents=True)
    (attempt / "prompt.txt").write_text(text + "\n")
    (attempt / "request.json").write_text(json.dumps(client.sanitize(body), indent=1))
    start = int(hashlib.sha256(f"{item.key}|{attempt.name}".encode()).hexdigest(), 16)
    order = [keys[(start + i) % len(keys)] for i in range(len(keys))]
    record: dict[str, Any] = {
        "item": item.key,
        "attempt": attempt.name,
        "arm": arm,
        "guide": "guide/guide.mp4",
        "blender_guide": "guide/guide.mp4",
        "references": ["design/natural_first.png"] + (["design/natural_last.png"] if last else []),
        "last_frame_passed": last_frame_passed(item_dir) if last else None,
        "plan": "plan/plan.json",
        "prompt": text,
        "prompt_lint": lint(text),
        "tries": [],
    }
    started = time.time()
    for key in order[:3]:
        t0 = time.time()
        try:
            response, log = client.interact(body, key, timeout=CALL_TIMEOUT_S, attempts=2)
        except (client.GoogleApiError, client.UnknownOutcomeError) as exc:
            record["tries"].append(
                {"key": key.name, "error": str(exc)[:300], "elapsed_s": round(time.time() - t0)}
            )
            logger.warning("%s %s: %s", item.key, attempt.name, str(exc)[:160])
            if isinstance(exc, client.GoogleApiError) and exc.status not in client.RETRYABLE:
                break
            continue
        (attempt / "response.json").write_text(json.dumps(client.sanitize(response), indent=1))
        video = attempt / "omni.mp4"
        video.write_bytes(client.output_bytes(response, "video", key))
        contact_sheet(item_dir / "guide" / "guide.mp4", video, attempt / "sheet.jpg")
        record.update(
            status="ok",
            key=key.name,
            elapsed_s=round(time.time() - started),
            call=log,
            interaction_id=response.get("id"),
            output=probe(video),
        )
        break
    else:
        record.update(status="error", elapsed_s=round(time.time() - started))
    if "status" not in record:  # a non-retryable error broke the loop
        record.update(status="error", elapsed_s=round(time.time() - started))
    if record["status"] == "error":
        record["error"] = record["tries"][-1]["error"] if record["tries"] else "no key tried"
    (attempt / "result.json").write_text(json.dumps(record, indent=1))
    logger.info(
        "%s %s [%s]: %s in %d s",
        item.key,
        attempt.name,
        arm,
        record["status"],
        record["elapsed_s"],
    )
    return record


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", required=True, help="run folder under outputs/omni-photoreal/runs")
    parser.add_argument("--items", nargs="+", required=True, help="FAMILY/SAMPLE keys")
    parser.add_argument("--draws", type=int, default=2)
    parser.add_argument("--arm", choices=ARMS, default=ARM)
    parser.add_argument("--plan-only", action="store_true", help="first frame + plan, no video")
    parser.add_argument("--key-offset", type=int, default=0, help="rotate the key pool (lanes)")
    parser.add_argument("--keys-file", default=client.DEFAULT_KEYS_FILE)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    items = sources.load_items(OUTPUTS)
    keys = client.load_keys(args.keys_file)
    keys = keys[args.key_offset % len(keys) :] + keys[: args.key_offset % len(keys)]
    for key_name in args.items:
        item = items[key_name]
        item_dir = RUN_ROOT / args.run / item.family / item.sample
        plan = None
        for tries in range(PREPARE_TRIES):  # image and text calls are safe to resend
            rotated = keys[tries:] + keys[:tries]
            try:
                make_first_frame(item, item_dir, rotated)
                plan = make_plan(item, item_dir, rotated)
                if args.arm in (ARM_LAST, ARM_BOTH):
                    checks = item_dir / "design" / "natural_last_checks.json"
                    if checks.exists() and not last_frame_passed(item_dir):
                        # an earlier failed pick: try again (cached tries are re-checked)
                        (item_dir / "design" / "natural_last.png").unlink(missing_ok=True)
                        checks.unlink()
                    make_last_frame(item_dir, rotated)
                if args.arm in (ARM_END, ARM_BOTH):
                    make_end_state(item, item_dir, rotated)
                break
            except (client.GoogleApiError, client.UnknownOutcomeError, RuntimeError) as exc:
                logger.error("%s: preparation try %d failed: %s", item.key, tries, str(exc)[:300])
                time.sleep(60 * (tries + 1))
        if plan is None:
            logger.error("%s: preparation failed", item.key)
            continue
        print(json.dumps({"item": item.key, "plan_words": plan["words"]}), flush=True)
        if args.plan_only:
            continue
        if args.arm in (ARM_LAST, ARM_BOTH) and not last_frame_passed(item_dir):
            logger.error(
                "%s: no natural last frame passed its check; %s skipped", item.key, args.arm
            )
            continue
        existing = sum(
            r.get("status") == "ok" and r.get("arm") == args.arm
            for r in (json.loads(p.read_text()) for p in item_dir.glob("attempt-*/result.json"))
        )
        for _ in range(max(0, args.draws - existing)):
            record = generate(item, item_dir, plan, keys, args.arm)
            keep = ("item", "attempt", "arm", "status", "elapsed_s")
            print(json.dumps({k: record.get(k) for k in keep}), flush=True)


if __name__ == "__main__":
    main()
