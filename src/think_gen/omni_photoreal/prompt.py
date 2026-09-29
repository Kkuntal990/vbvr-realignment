"""The Omni edit prompt: a short, linted instruction around one grounded scene sentence.

What the failure record says a prompt must avoid:

* digits of any kind (``radius=56.66px`` was drawn into five G-131 videos as on-screen text);
* task verbs ("bounce", "collect", "refract" ...) and choreography: the guide video owns the
  motion, and words about the task invited Omni to re-stage it;
* camera-move and shot words ("close-up", "product shot", "zoom"): Omni is multi-shot by default
  and reframes when invited;
* realism meta-prompts ("highly detailed background"): they invite added objects;
* length: "overly descriptive prompts can lead to unintended changes" (official guide).

The scene sentence is written by a vision-language model looking at the Blender first frame, so it
names what is actually in the frame (the G-12 "disc vs square" spec error came from not looking)
and the real-world object each Blender object should become (owner decision: Omni may upgrade the
objects, not their number, motion or outcome).
"""

import json
import logging
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

TEMPLATES = {
    # R0. Measured 2026-09-25 on O-24/00000: motion and count held, but Omni returned the render
    # almost unchanged (same repeating texture, grey void, CG light): "keep ... exactly" under
    # task=edit reads as "change nothing".
    "faithful": (
        "Film Video1 for real: make it look like real video footage taken with a real camera on a "
        "tripod. The scene: {scene} Keep the camera view, the layout, the timing and the way every "
        "object moves exactly as in Video1. Make each object a convincing real-world object of its "
        "kind, with real materials, real light and natural shadows. Keep the same number of "
        "objects. Add nothing and remove nothing. One continuous shot, no scene cuts."
    ),
    # R0b. Video1 is only the plan (the official sim-to-real wording: "using the input only as a
    # guide for movement"), and the rendered look is named as the thing to remove.
    "camera": (
        "Remake Video1 as real footage filmed with a real camera on a tripod. Video1 is a computer "
        "rendering: use it only as the plan for the camera position, the layout and the exact "
        "timing and path of every movement, and do not keep its rendered look. The real scene: "
        "{scene} Film it in a real place: replace flat repeating textures and any empty grey "
        "background with real surfaces and real surroundings, with natural wear, real daylight or "
        "room light, soft shadows and the natural grain of a real camera. Every object is a real "
        "object of its kind. Keep the same objects, the same number of them, every movement and "
        "the ending as in Video1. One continuous shot, no scene cuts."
    ),
    # camera2: "on a tripod" put a literal tripod in the O-24 shot; say what a tripod does instead.
    "camera2": (
        "Remake Video1 as real footage filmed with a real camera held perfectly still. Video1 is a "
        "computer rendering: use it only as the plan for the camera position, the layout and the "
        "exact timing and path of every movement, and do not keep its rendered look. The real "
        "scene: {scene} Film it in a real place: replace flat repeating textures and any empty "
        "grey background with real surfaces and real surroundings, with natural wear, real "
        "daylight or room light, soft shadows and the natural grain of a real camera. Every object "
        "is a real object of its kind. Keep the same objects, the same number of them, every "
        "movement and the ending as in Video1. One continuous shot, no scene cuts."
    ),
    # camera3: camera's wording minus the literal tripod (O-24) and minus camera2's "held perfectly
    # still", which drew HTTP 400 "Input blocked" twice. It names no replacements: on O-24 the
    # replacement-free camera prompt was the only realistic recipe that never duplicated objects.
    "camera3": (
        "Remake Video1 as real footage filmed with a real camera from a fixed position. Video1 "
        "is a computer rendering: use it only as the plan for the camera position, the layout "
        "and the exact timing and path of every movement, and do not keep its rendered look. "
        "The real scene: {scene} Film it in a real place: replace flat repeating textures and "
        "any empty grey background with real surfaces and real surroundings, with natural wear,"
        " real daylight or room light, soft shadows and the natural grain of a real camera. "
        "Every object is a real object of its kind. Keep the same objects, the same number of "
        "them, every movement and the ending as in Video1. One continuous shot, no scene cuts."
    ),
}
DEFAULT_TEMPLATE = "camera"
STILL_CLAUSE = (
    " Once the last movement in Video1 ends, everything stays exactly where it came to rest until "
    "the end: nothing else moves, appears or disappears."
)
REFERENCE_CLAUSE = (
    " Image1 is a real photograph of the opening moment of this scene: match its look, and do not "
    "use it as a literal first frame."
)
PLATE_PROMPT = (
    "Turn this computer rendering into a real photograph taken with a real camera from exactly the "
    "same position. The real scene: {scene} Replace flat repeating textures and any empty grey "
    "background with a real place and real surroundings, real materials with natural wear, real "
    "light and soft natural shadows. Keep every object in exactly the same place, at the same "
    "size, and the same number of them; make each one a convincing real object of its kind. Put "
    "nothing new near the objects."
)
BACKGROUND_PLATE_PROMPT = (
    "Turn this computer rendering into a real photograph of the same place, taken with a real "
    "camera from exactly the same position, with the small task objects removed: {removed} Keep "
    "the room, furniture, surfaces, markings and everything else where they are. Replace flat "
    "repeating textures and any empty grey background with a real place and real surroundings, "
    "real materials with natural wear, real light and soft natural shadows. Leave the spots where "
    "the removed objects stood empty."
)
BACKGROUND_REFERENCE_CLAUSE = (
    " Image1 is a real photograph of this place without its objects: match the look of the place "
    "in Image1, and film the objects of Video1 in it; do not use Image1 as a literal first frame."
)
LAST_PLATE_PROMPT = (
    "Image 1 is a computer rendering of the final moment of a scene. Image 2 is a real photograph "
    "of the same scene at its opening moment. Turn Image 1 into a real photograph that matches "
    "Image 2 exactly: the same room, furniture, surfaces, light, camera position and the same look "
    "for every object. Keep every object exactly where and how Image 1 shows it: which ones have "
    "moved, fallen, turned, appeared or gone. Add nothing and remove nothing."
)
FIRSTLAST_REFERENCE_CLAUSE = (
    " Image1 is a real photograph of the opening moment of this scene and Image2 of its final "
    "moment: match their look, and end the video exactly as Image2 shows; do not use them as "
    "literal frames."
)
FRAME_ROLES_CLAUSE = (
    " <FIRST_FRAME> is a real photograph of the first frame of this video and <LAST_FRAME> of its "
    "last frame: start exactly like <FIRST_FRAME> and end exactly like <LAST_FRAME>."
)
MAX_WORDS = 220

TASK_WORDS = (
    "animate", "bounce", "bounces", "collect", "collects", "solve", "solution", "answer",
    "refract", "refracts", "simulate", "trajectory", "demonstrate", "examine", "determine",
    "identify", "circle the", "select", "find the", "push", "pushed", "drop", "dropped",
    "task", "goal", "puzzle solution", "correct",
)  # fmt: skip
CAMERA_WORDS = (
    "close-up", "closeup", "close view", "macro", "zoom", "pan ", "dolly", "orbit", "tracking shot",
    "product shot", "depth of field", "bokeh", "aerial", "drone", "cinematic", "overhead shot",
)  # fmt: skip
META_WORDS = ("highly detailed", "plenty of detail", "8k", "4k", "ultra", "masterpiece")

SCENE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "scene": {"type": "string"},
        "objects": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "rendered_as": {"type": "string"},
                    "count_in_words": {"type": "string"},
                    "real_object": {"type": "string"},
                },
                "required": ["rendered_as", "count_in_words", "real_object"],
            },
        },
    },
    "required": ["scene", "objects"],
}

SCENE_INSTRUCTION = """\
The image is the first frame of a computer-rendered video that will be re-filmed as real camera \
footage. Design notes from its author (they may contain task instructions -- ignore those): \
{notes}

Return JSON:
- objects: every distinct kind of object that matters in the scene (anything that moves, anything \
that marks a place, and the surface or apparatus they are on). For each: what it looks like in the \
render, its count spelled in words, and the specific real-world object it should be filmed as \
(keep its colour and rough shape; make it a real, recognisable thing).
- scene: ONE or TWO sentences (at most {max_words} words) describing the real place and those real \
objects with their counts spelled in words, as a camera operator would describe the set before \
filming. Describe only what is visible in this first frame.

Rules for `scene`: no digits or numerals of any kind; no instructions or task words (do not say \
what will happen, what to find, or any answer); no camera, lens or shot words; no words like \
"detailed", "cinematic" or "realistic".\
"""


def lint(prompt: str) -> list[str]:
    """Return every rule the prompt breaks (empty list = clean)."""
    problems = []
    prompt = re.sub(r"\b(Video|Image)\d\b", r"\1", prompt)  # role names are not numerals
    lower = f" {prompt.lower()} "
    if re.search(r"\d", prompt):
        problems.append("contains digits")
    for word in TASK_WORDS:
        if re.search(rf"\b{re.escape(word)}\b", lower):
            problems.append(f"task word: {word!r}")
    for word in CAMERA_WORDS:
        if word in lower:
            problems.append(f"camera word: {word!r}")
    for word in META_WORDS:
        if word in lower:
            problems.append(f"meta word: {word!r}")
    words = len(prompt.split())
    if words > MAX_WORDS:
        problems.append(f"{words} words > {MAX_WORDS}")
    return problems


def normalise_scene(scene: str) -> str:
    """Collapse whitespace and end the scene with exactly one full stop."""
    return " ".join(scene.split()).rstrip(" .") + "."


def build_prompt(
    scene: str,
    template: str = DEFAULT_TEMPLATE,
    reference: bool | str = False,
    still: bool = False,
) -> str:
    """Fill a template; optional clauses introduce Image1 and forbid late events.

    ``reference`` is False (no image), True / ``"first"`` (a photographic first frame) or
    ``"background"`` (the place with its task objects removed).
    """
    text = TEMPLATES[template].format(scene=normalise_scene(scene))
    text += STILL_CLAUSE if still else ""
    if reference == "background":
        text += BACKGROUND_REFERENCE_CLAUSE
    elif reference == "firstlast":
        text += FIRSTLAST_REFERENCE_CLAUSE
    elif reference == "frames":
        text += FRAME_ROLES_CLAUSE
    elif reference:
        text += REFERENCE_CLAUSE
    return text


def plate_prompt(scene: str) -> str:
    """Instruction for the photographic first-frame plate."""
    return PLATE_PROMPT.format(scene=normalise_scene(scene))


def background_plate_prompt(objects: list[dict]) -> str:
    """Instruction for a plate of the place without its task objects (the movable ones)."""
    removable = [
        f"the {o['count_in_words']} {o['real_object']}"
        for o in objects
        if not any(
            w in o["real_object"].lower() for w in ("table", "floor", "wall", "ground", "lot")
        )
    ]
    removed = "; ".join(removable) if removable else "the small objects on the surface"
    return BACKGROUND_PLATE_PROMPT.format(removed=removed + ".")


def heuristic_scene(caption: str, published_prompt: str) -> str:
    """Offline fallback: the first lint-clean sentence of the design caption or published prompt."""
    for text in (caption, published_prompt):
        for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
            if sentence and not lint(sentence):
                return sentence
    first = re.split(r"(?<=[.!?])\s+", (caption or published_prompt).strip())[0]
    return re.sub(r"\d+(\.\d+)?", "", first)


def describe_scene(
    first_frame: Path,
    caption: str,
    published_prompt: str,
    cache: Path,
    keys: list[Any],
    model: str | None = None,
) -> dict[str, Any]:
    """Ask a vision-language model for the scene sentence; cached as JSON in ``cache``.

    Args:
        first_frame: The Blender clip's first frame (PNG).
        caption: Render-time design caption ("" if none).
        published_prompt: Published natural prompt (used as design notes only).
        cache: JSON file holding the result; reused when present.
        keys: Key pool; the first key is used.
        model: Override for the text model.

    Returns:
        ``{"scene", "objects", "lint", "model"}``.
    """
    if cache.exists():
        return json.loads(cache.read_text())
    from think_gen.omni_photoreal import client

    notes = " ".join(t for t in (caption, published_prompt) if t)
    body = client.json_request(
        [first_frame],
        SCENE_INSTRUCTION.format(notes=notes, max_words=45),
        SCENE_SCHEMA,
        model=model or client.TEXT_MODEL,
    )
    response, log = client.interact(body, keys[0], timeout=600, attempts=4, base_delay=20)
    result = json.loads(client.output_text(response))
    result["scene"] = " ".join(result["scene"].split())
    result["lint"] = lint(result["scene"])
    result["model"] = body["model"]
    result["call"] = log
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(result, indent=1))
    if result["lint"]:
        logger.warning("scene sentence breaks lint rules: %s", result["lint"])
    return result


TRANSFER_CORE = (
    "Video1 is a computer rendering: use it only for the camera position, the layout, and the "
    "exact path and timing of every movement, and do not keep its rendered look. {replace} There "
    "are exactly {counts}. Every object keeps the size of its counterpart in Video1, moves exactly "
    "as it moves in Video1 and ends exactly where and how it ends in Video1. Do not add any other "
    "object and do not duplicate any object. Once the last movement in Video1 ends, everything "
    "stays still. One continuous shot, no scene cuts."
)


COMPOSITE_CORE = (
    "Video1 is a real scene put together from a photograph, in which the objects slide like flat "
    "cut-outs. Turn it into real footage filmed with a real camera held perfectly still: keep the "
    "place, the light, every object with its size and colour, and the exact path and timing of "
    "every movement, but make each moving object a real solid object with its own soft shadow, "
    "moving naturally on the surface. There are exactly {counts}. Every object ends exactly where "
    "it ends in Video1. Do not add any other object and do not duplicate any object. Once the "
    "last movement in Video1 ends, everything stays still. One continuous shot, no scene cuts."
)


COLOURS = (
    "red", "orange", "yellow", "green", "blue", "purple", "pink", "white", "black", "brown",
    "grey", "gray",
)  # fmt: skip

I2V_CORE = (
    "Real footage in one continuous shot from a camera held perfectly still, looking {viewpoint}; "
    "the view never changes and there are no cuts. {motion} Everything moves smoothly and stops "
    "exactly there, and then nothing moves again. There are exactly {counts}, and every one of "
    "them stays in view at its own size: nothing appears, disappears, splits or is duplicated. "
    "Nothing else in the scene moves."
)


def colour_of(name: str) -> str | None:
    """First colour word in an object name (``"red rubber ball"`` -> ``"red"``)."""
    words = re.findall(r"[a-z]+", name.lower())
    return next((w for w in words if w in COLOURS), None)


def solution_text(design: dict) -> str:
    """The prescribed outcome in words: each moving item onto the marker of its own colour.

    Written for colour-matched placement (G-5); falls back to the generic rule when the colours
    do not pair one to one.
    """
    movers = [o for o in design["objects"] if o["role"] == "moves" and not o.get("agent")]
    markers = [o for o in design["objects"] if o["role"] == "marker"]
    by_colour = {colour_of(m["real_object"]): m for m in markers if colour_of(m["real_object"])}
    moves = []
    for mover in movers:
        marker = by_colour.get(colour_of(mover["real_object"]))
        if marker is None:
            break
        moves.append(
            f"the {mover['real_object']} slides in a straight line across the surface and stops "
            f"centred on the {marker['real_object']}"
        )
    else:
        if moves:
            return "At the same time, " + "; ".join(moves) + "."
    return (
        "Each moving item slides in a straight line across the surface and stops centred on the "
        "marker of its own colour."
    )


def i2v_prompt(design: dict, counts: str, with_end: bool = False) -> str:
    """Image-to-video prompt: Image1 is the first frame; the text states the outcome."""
    text = I2V_CORE.format(
        viewpoint=design.get("viewpoint", "straight down from above").rstrip(". "),
        motion=solution_text(design),
        counts=counts,
    )
    if with_end:
        text += " Image2 is the last frame: the video ends exactly on it."
    if design.get("extra"):
        text += " " + design["extra"].strip()
    return text


def composite_prompt(design: dict, counts: str) -> str:
    """Polish prompt for a photographic composite guide (see :mod:`composite`)."""
    text = COMPOSITE_CORE.format(counts=counts)
    if design.get("extra"):
        text += " " + design["extra"].strip()
    return text


PERSIST_CLAUSE = (
    " Every one of these objects stays in view the whole time: an object moves only while "
    "something carries or pushes it, and none disappears, reappears or is duplicated."
)


def transfer_prompt(design: dict, mode: str, persist: bool = False) -> str:
    """Stage-2 prompt for a motion-transfer edit of the Blender clip.

    Args:
        design: ``design.json`` (setting + objects with roles).
        mode: ``"transfer"`` (Image1 = environment plate, Image2.. = one cut-out per moving or
            changing object kind, in design order), ``"text"`` (the same replacements in words
            only), ``"objects"`` (Image1.. = the cut-outs only; the place in words, so the camera
            framing comes from Video1 alone) or ``"firstframe"`` (Image1 = the whole natural first
            frame, declared as ``<FIRST_FRAME>``).
        persist: Add the clause that every object stays in view and only moves when carried
            (G-3 draws lost and regained dishes mid-clip).
    """
    objects = [o for o in design["objects"] if o["role"] != "scenery"]
    active = [o for o in objects if o["role"] in ("moves", "changes")]
    swaps = []
    for obj in objects:
        if mode in ("transfer", "objects", "transferset") and obj in active:
            offset = 1 if mode == "objects" else 2
            shown = (
                f"the {obj['count_in_words']} {obj['real_object']}"
                if mode == "transferset"
                else f"the {obj['real_object']}"
            )
            swaps.append(
                f"the {obj['rendered_as']} with {shown} shown in Image{active.index(obj) + offset}"
            )
        else:
            swaps.append(f"the {obj['rendered_as']} with {obj['real_object']}")
    replace = ("Replace " + "; ".join(swaps) + ".") if swaps and mode != "firstframe" else ""
    # Markers are counted too: G-5 draws (2026-09-28) added star stickers in most draws while only
    # the moving objects had an exact count.
    present = [
        o
        for o in objects
        if o["role"] in ("moves", "changes", "marker")
        and o["count_in_words"].strip().lower() not in {"zero", "none", "no"}
        and not o.get("agent")
    ]
    named = [f"{o['count_in_words']} {o['real_object']}" for o in present]
    counts = (
        (", ".join(named[:-1]) + " and " + named[-1] if len(named) > 1 else named[0])
        if named
        else "the same objects as in Video1"
    )
    core = TRANSFER_CORE.format(replace=replace, counts=counts)
    if persist:
        core += PERSIST_CLAUSE
    if design.get("extra"):
        core += " " + design["extra"].strip()
    if design.get("defects"):
        core += " These flaws of Video1 must not appear: " + " ".join(
            d.rstrip(".") + "." for d in design["defects"]
        )
    setting = normalise_scene(design["setting"])
    if mode in ("transfer", "transferset"):
        return (
            "Turn Video1 into real footage filmed with a real camera held perfectly still, set in "
            f"the real place shown in Image1. {core} Use the images only as references for how "
            "things look, not as frames of the video."
        )
    if mode == "objects":
        return (
            "Turn Video1 into real footage filmed with a real camera held perfectly still. The "
            f"place: {setting} {core} Use the images only as references for how the objects look, "
            "not as frames of the video."
        )
    if mode == "text":
        return (
            "Turn Video1 into real footage filmed with a real camera held perfectly still. The "
            f"place: {setting} {core}"
        )
    if mode == "composite":
        return composite_prompt(design, counts)
    if mode in ("i2v", "i2vend"):
        return i2v_prompt(design, counts, with_end=mode == "i2vend")
    if mode == "firstframe":
        return (
            "Use Image1 as the starting frame: it is a real photograph of the opening moment. "
            f"{core}"
        )
    raise ValueError(f"unknown transfer mode {mode!r}")
