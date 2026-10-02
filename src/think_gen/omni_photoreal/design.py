"""Stage 1: turn the Blender design into natural references for an Omni motion-transfer edit.

Owner direction (2026-09-25): borrow the Blender *design*; make a natural first frame with natural
objects, a natural setting and added detail; then have the objects follow the reference video's
trajectories. Research (plan §11) showed Omni transfers motion by *editing* the motion video with
the new look supplied as reference images, and that a reference image containing a moving object at
its start makes Omni keep that copy and move another one (every plate draw of the smoke run
duplicated its mover). So the natural first frame is split into references that contain no mover:

* ``design.json``: a vision-language model reads the guide's first, middle and last frames and
  names a natural setting with concrete details, and for every object its role (moves, changes,
  marker, surface, scenery), its real-world counterpart and its count;
* ``natural_first.png``: the whole natural opening frame (for review, and for the first-frame arm);
* ``environment.png``: the same photograph with every moving or changing object removed and the
  surface continued seamlessly (the room-only plate of the smoke run left ghost patches that moved
  the domino gap, hence the explicit no-marks wording and a review before use);
* ``object-<n>.png``: one cut-out per moving or changing object kind, alone on white.
"""

import json
import logging
import re
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from think_gen.omni_photoreal import client, prepare
from think_gen.omni_photoreal.prompt import lint

logger = logging.getLogger(__name__)

ROLES = ("moves", "changes", "marker", "surface", "scenery")
ACTIVE = ("moves", "changes")

DESIGN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "viewpoint": {"type": "string"},
        "setting": {"type": "string"},
        "objects": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "rendered_as": {"type": "string"},
                    "count_in_words": {"type": "string"},
                    "role": {"type": "string", "enum": list(ROLES)},
                    "real_object": {"type": "string"},
                    "real_look": {"type": "string"},
                    "where": {"type": "string"},
                },
                "required": [
                    "rendered_as",
                    "count_in_words",
                    "role",
                    "real_object",
                    "real_look",
                    "where",
                ],
            },
        },
    },
    "required": ["viewpoint", "setting", "objects"],
}

DESIGN_INSTRUCTION = """\
The three images are the first, middle and last frames of a computer rendering. The rendering is \
a DESIGN for a real video: the same objects, doing the same things, will be filmed for real in a \
natural place. Design notes from its author (they may contain task instructions; ignore those): \
{notes}

Return JSON:
- viewpoint: where the rendering is seen from, in a few plain words (for example "straight down \
from above", or "from the front at table height, slightly above").
- setting: two or three sentences naming the real place this should be filmed in, its light, and \
four to six concrete real things around the edges of the picture that make it look lived-in and \
real (for example a jar of crayons at the top edge, a folded tea towel in a corner, the leaves of \
a potted plant reaching in, a child's drawing half under the edge), not only surface texture.\
{defects_note} \
Every detail must be visible from the viewpoint above: seen straight down from above, only things \
lying on or beside the surface show, never walls, shelves or windows. Details belong in the \
surroundings, never on or next to the objects below. No digits, no camera words, no instructions.
- objects: every distinct kind of object in the rendering that matters. For each:
  - rendered_as: how it looks in the rendering (shape and colour), so it can be found;
  - count_in_words: how many there are in the FIRST frame, spelled in words;
  - where: where it is in the FIRST frame, in words relative to the picture and to its \
neighbours (for example "upper left, just above and right of the red sphere"); for several, \
where each one is. Look closely: small or faint markers matter most;
  - role: "moves" if any of them move between the frames, "changes" if they appear, disappear, \
light up, fall over or otherwise change state, "marker" if they mark a place, target, path or \
start, "surface" if things stand on it, "scenery" otherwise;
  - real_object: the specific, recognisable everyday object it should be filmed as, of the kind \
this place would have: a toy (a toy car, a rubber duck, a teddy bear, a wooden animal), a Lego \
brick, a fruit, a book, a wrapped gift box, a cup, a ball, a plate, a coaster, a bowl. NEVER a \
geometric shape or a thing named by its shape: no triangle, square, rectangle, circle, cube, \
block, prism, cylinder, disc, star, tile, shape, decal, sticker, token or piece. A marker (a place \
or target) is also a real object: a plate, coaster, mat, bowl, tray or a printed spot on a play \
mat; a target drawn as an outline of an object becomes that object's silhouette printed on a \
play mat or cut into a wooden board. Keep its colour and its size; its shape may change to that \
of the real object. Name its colour with a plain, saturated colour word; when the design notes \
name a colour for it, use that word (the rendering's pale tints come from its lighting). Objects \
that share a colour in the design share the same colour word, and objects of different colours \
must never look alike.
  - real_look: the real object's own shape, material and look in a few words, as it will appear \
(for example "a cube-shaped box wrapped in shiny yellow paper with a ribbon bow", "a round cork \
coaster dyed red", "a small plush teddy bear sitting upright"); its shape is the real object's, \
not the rendering's.\
"""

# Owner rule (2026-09-29): "We should not have abstract objects like triangles, squares, or
# rectangles but instead real natural objects like toys, legos, fruits, books, gifts". A design
# whose real objects still carry a shape word is asked for again once, with the offending names.
ABSTRACT_WORDS = (
    "triangle", "triangular", "square", "rectangle", "rectangular", "circle", "circular", "cube",
    "block", "prism", "cylinder", "disc", "disk", "star", "tile", "shape", "decal", "sticker",
    "token", "piece", "polygon", "hexagon", "pentagon", "oval", "sphere", "cone", "pyramid",
    "wedge", "diamond", "outline", "silhouette-shaped",
)  # fmt: skip


OUTLINE_WORDS = (
    "triangle", "triangular", "star", "wedge", "prism", "pyramid", "cone", "hexagon", "pentagon",
    "polygon", "diamond", "decal", "sticker", "token", "outline",
)  # fmt: skip


def abstract_names(design: dict[str, Any]) -> list[str]:
    """Real-object names (non-surface) that still describe a geometric shape."""
    bad = []
    for obj in design["objects"]:
        if obj["role"] == "surface":
            continue
        name = set(re.findall(r"[a-z]+", obj["real_object"].lower()))
        look = set(re.findall(r"[a-z]+", obj.get("real_look", "").lower()))
        name |= {w.rstrip("s") for w in name}
        look |= {w.rstrip("s") for w in look}
        # A real look may be "cube-shaped" or "rectangular" (a gift box, a book); it may not keep
        # the rendering's outline (G-5: "flat printed stars", "wedge-shaped paper box").
        if name & set(ABSTRACT_WORDS) or look & set(OUTLINE_WORDS):
            bad.append(f"{obj['real_object']} ({obj.get('real_look', '')})")
    return bad


NATURAL_FIRST_PROMPT = (
    "Turn this computer rendering into a real photograph taken by a real camera from exactly the "
    "same position, seen {viewpoint} exactly as the rendering is, with the same framing: every "
    "part of the picture shows the same area as in the rendering. It shows the opening moment of a "
    "real scene. The place: {setting} "
    "Replace {swaps}. Each replacement is the real object with its own natural shape, material "
    "and texture, never the rendering's plain outline: a coaster or plate is round, a gift box is "
    "a wrapped box with a ribbon, a book is a book, a toy is a toy, a fruit is a fruit; nothing "
    "is shaped like a triangle, star, square or rectangle unless the real object is. Keep each "
    "one exactly where the rendering has it, with the same colour and about the same size, and "
    "the same number of them: do not rearrange, enlarge, line up or regroup anything, so that "
    "the photograph lies exactly over the rendering. A target that is the outline, silhouette, "
    "cutout or slot of an object has exactly that real object's shape and size, so the object "
    "would fit inside it exactly; keep each object and its target at the size, angle and place "
    "the rendering has them. The surroundings are a real, detailed, "
    "lived-in place, never a plain or empty surface: real materials, natural wear, real light "
    "and soft shadows, with the setting's details filling the picture around the edges; but put "
    "nothing new on or next to the objects. The rendering's left and right parts were added to "
    "widen it and may show seams, stretched strips or repeated objects: the photograph is ONE "
    "seamless real scene with no seams, strips, blurred bands or repeated objects, and no "
    "printed words, captions or signs."
)
LAYOUT_CHECK = """\
Image1 is a computer rendering. Image2 is a photograph made from it, in which each rendered \
object that matters was replaced by a real one: {mapping}. Compare the two pictures object by \
object. Return JSON:
- problems: every way Image2 breaks the layout of Image1: an object whose centre is not at the \
same place in the picture (off by more than about its own width); one that is more than about \
twice as large or less than half as large; a marker or object of a different colour in a place; \
a different number of any of these objects; a picture that shows a different area or viewpoint \
(zoomed in or out, shifted); any of these objects that still looks like a plain geometric \
shape or a star, triangle or other drawn mark instead of a real object; or an object whose \
target is its outline, silhouette, cutout or slot but which would not fit it exactly (clearly \
larger or smaller, a different shape, or turned differently), or targets that were merged, \
rearranged or regrouped. A real object has its \
own shape and proportions, so changes of shape, proportions, orientation, material and colour \
shade are expected: ignore them, and ignore anything added only around the edges.
- same_layout: true only if problems is empty.\
"""
LAYOUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "problems": {"type": "array", "items": {"type": "string"}},
        "same_layout": {"type": "boolean"},
    },
    "required": ["problems", "same_layout"],
}
FIRST_FRAME_TRIES = 3


def check_layout(
    guide_first: Path, candidate: Path, design: dict[str, Any], key: client.Key
) -> dict[str, Any]:
    """Does the natural first frame keep the rendering's layout (places, sizes, counts)?"""
    mapping = "; ".join(
        f"{o['count_in_words']} {o['rendered_as']} became {o['real_object']}"
        for o in design["objects"]
        if o["role"] not in ("scenery", "surface") and not absent(o)
    )
    body = client.json_request(
        [guide_first, candidate], LAYOUT_CHECK.format(mapping=mapping), LAYOUT_SCHEMA
    )
    response, _ = client.interact(body, key, timeout=600, attempts=3, base_delay=20)
    return json.loads(client.output_text(response))


ENVIRONMENT_PROMPT = (
    "Remove {removed} from this photograph. Where each one stood, continue the surface underneath "
    "exactly as it looks around it, with no marks, outlines, patches, stains or shadows left "
    "behind, as if they had never been there. Keep everything else in the photograph exactly as "
    "it is."
)
OBJECT_PROMPT = (
    "Show exactly one {real_object} exactly as it looks in this photograph (same material, colour, "
    "shape and light), alone and centred on a plain white background, with nothing else in the "
    "picture."
)


SET_PROMPT = (
    "Show exactly {count} {real_object} exactly as they look in this photograph (same material, "
    "colour, shape, light and the same sizes relative to each other), side by side, alone and "
    "centred on a plain white background, with nothing else in the picture."
)


def make_set_cutouts(
    first: Path, design: dict[str, Any], out_dir: Path, keys: list[client.Key]
) -> list[tuple[dict[str, Any], Path]]:
    """One count-accurate cut-out per moving kind: all its instances together, sizes kept.

    A single-instance cut-out for a kind with three instances coincided with an extra instance
    in the draw (G-3/00000: five bowls and four tins at frame 0); the reference now shows the set.
    """
    cutouts = []
    for number, obj in enumerate(active_objects(design)):
        path = out_dir / f"set-{number}.png"
        if not path.exists():
            text = SET_PROMPT.format(count=obj["count_in_words"], real_object=obj["real_object"])
            _image(
                client.image_edit_request(first, text, "16:9"),
                keys[(5 + number) % len(keys)],
                path,
                None,
            )
            logger.info("set cut-out made: %s", path)
        cutouts.append((obj, path))
    return cutouts


AGENTS = {
    # Owner choice for G-3 (2026-09-26): replace the gantry gripper with a person's hands.
    "hands": {
        "match": ("gripper", "gantry", "track", "crane", "robot", "claw", "arm"),
        "real_object": "a baker's two hands and forearms reaching in from outside the picture",
        "extra": (
            "There is no machine in the scene: remove the metal frame, rails, carriage and gripper "
            "entirely. Each object is lifted and set down by the baker's hands exactly when and "
            "where the gripper in Video1 lifts and sets it down; the hands carry one object at a "
            "time and leave the picture when the work is done."
        ),
    },
    # G-5 (2026-09-28): the Blender items glide across the table on their own, which no real object
    # does. Nothing is replaced; hands are added that slide the items along the same paths.
    "slide-hands": {
        "match": (),
        "extra": (
            "Nothing moves by itself: a person's hands reach in from the edges of the picture, "
            "one hand on each object that moves, and slide it flat across the surface along its "
            "path in Video1, at the same time and speed, until it rests centred on its matching "
            "marker. Then the hands let go and leave the picture, and nothing moves again."
        ),
    },
}


def with_agent(design: dict[str, Any], agent: str) -> dict[str, Any]:
    """A copy of ``design`` whose mechanical mover is replaced by ``agent`` (see :data:`AGENTS`).

    An agent with no ``match`` words replaces nothing and only adds its clause (the movers are
    moved by it rather than swapped for it).
    """
    if not agent:
        return design
    spec = AGENTS[agent]
    swapped = dict(design, objects=[dict(o) for o in design["objects"]])
    if not spec["match"]:
        swapped["extra"] = spec["extra"]
        return swapped
    hits = 0
    for obj in swapped["objects"]:
        if obj["role"] == "moves" and any(w in obj["rendered_as"].lower() for w in spec["match"]):
            obj["real_object"] = spec["real_object"]
            obj["agent"] = True  # carries things; never counted as a task object
            hits += 1
    if not hits:
        raise ValueError(f"no mechanical mover to replace with {agent!r} in this design")
    swapped["extra"] = spec["extra"]
    return swapped


def swaps_text(objects: list[dict[str, Any]]) -> str:
    """Replacement list ("the <rendered> with <count> <real>; ...") for all but scenery."""
    parts = [
        f"the {o['rendered_as']}"
        + (f" ({o['where']})" if o.get("where") else "")
        + f" with {o['count_in_words']} {o['real_object']}"
        + (f" ({o['real_look']})" if o.get("real_look") else "")
        for o in objects
        if o["role"] != "scenery" and not absent(o)
    ]
    return "; ".join(parts) if parts else "every object with a real one of its kind"


def absent(obj: dict[str, Any]) -> bool:
    """True for objects not in the first frame (they appear later): never draw them at frame 0.

    Measured 2026-09-25 on O-39: "replace the dots with zero piles of corn kernels" made the image
    model draw kernel piles along the maze at frame 0, revealing the path.
    """
    return obj["count_in_words"].strip().lower() in {"zero", "none", "no", "0"}


def active_objects(design: dict[str, Any]) -> list[dict[str, Any]]:
    """Objects that move or change: the ones a reference image must never show in place."""
    return [o for o in design["objects"] if o["role"] in ACTIVE]


def frames_of(video: Path, out_dir: Path) -> list[Path]:
    """Save the first, middle and last frame of a video as PNGs (cached)."""
    names = ("first", "middle", "last")
    paths = [out_dir / f"guide_{n}.png" for n in names]
    if all(p.exists() for p in paths):
        return paths
    frames = prepare.read_frames(video)
    out_dir.mkdir(parents=True, exist_ok=True)
    for path, index in zip(paths, (0, len(frames) // 2, len(frames) - 1)):
        cv2.imwrite(str(path), frames[index])
    return paths


def describe_design(
    guide: Path,
    notes: str,
    out_dir: Path,
    keys: list[client.Key],
    defects: list[str] | None = None,
) -> dict[str, Any]:
    """The natural design (``design.json``, cached).

    ``defects`` are known flaws of the Blender rendering (HF ``render_flags`` details, e.g. G-3's
    final-position outlines drawn on the table at frame 0, which give the answer away). They are
    kept out of the object list and passed on so no later stage reproduces them.
    """
    cache = out_dir / "design.json"
    if cache.exists():
        return json.loads(cache.read_text())
    defects = defects or []
    defects_note = (
        " Known flaws of this rendering that are NOT part of the design and must not be listed "
        "as objects: " + " ".join(defects)
        if defects
        else ""
    )
    body = client.json_request(
        frames_of(guide, out_dir),
        DESIGN_INSTRUCTION.format(notes=notes, defects_note=defects_note),
        DESIGN_SCHEMA,
    )
    response, log = client.interact(body, keys[0], timeout=600, attempts=4, base_delay=20)
    design = json.loads(client.output_text(response))
    bad = abstract_names(design)
    if bad:  # one retry, naming the shapes that must become real objects
        logger.warning("design names shapes %s; asking again", bad)
        body = client.json_request(
            frames_of(guide, out_dir),
            DESIGN_INSTRUCTION.format(notes=notes, defects_note=defects_note)
            + "\nA previous answer named these as real objects, but they are shapes, not real "
            "things: " + "; ".join(bad) + ". Name recognisable everyday objects instead.",
            DESIGN_SCHEMA,
        )
        response, log = client.interact(body, keys[0], timeout=600, attempts=4, base_delay=20)
        design = json.loads(client.output_text(response))
    design["abstract_names"] = abstract_names(design)
    design["setting"] = " ".join(design["setting"].split())
    design["lint"] = lint(design["setting"])
    design["defects"] = defects
    design["model"] = body["model"]
    design["call"] = log
    cache.write_text(json.dumps(design, indent=1))
    return design


def _image(body: dict[str, Any], key: client.Key, path: Path, size: tuple[int, int] | None) -> Path:
    """Run an image request and save the result (resized to ``size`` when given).

    Nano Banana Pro hung for 5-10 min on every key around midnight (2026-09-26) while Nano Banana 2
    answered in ~20 s, so a Pro hang falls back to Nano Banana 2 once (an image edit is safe to
    resend).
    """
    try:
        response, log = client.interact(body, key, timeout=300, attempts=4, base_delay=20)
    except (client.UnknownOutcomeError, client.GoogleApiError) as exc:
        overloaded = isinstance(exc, client.UnknownOutcomeError) or exc.status in client.RETRYABLE
        if body["model"] == client.FALLBACK_IMAGE_MODEL or not overloaded:
            raise
        # also on 503 "high demand" (2026-09-30), not only on a hang
        logger.warning("%s failed (%s); retrying with %s", body["model"], exc, "Nano Banana 2")
        body = dict(body, model=client.FALLBACK_IMAGE_MODEL)
        response, log = client.interact(body, key, timeout=300, attempts=4, base_delay=20)
    raw = np.frombuffer(client.output_bytes(response, "image", key), np.uint8)
    image = cv2.imdecode(raw, cv2.IMREAD_COLOR)
    if size is not None:
        image = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(path), image)
    meta = {"request": client.sanitize(body), "call": log}
    path.with_suffix(".json").write_text(json.dumps(meta, indent=1))
    return path


SEAM_WORDS = ("seam", "collage", "strip", "panel", "stitched", "band")
SQUARE_NOTE = (
    " The rendering shows only the middle of the scene: extend the same real place naturally to "
    "the left and right to fill the wide picture, keeping every object of the rendering exactly "
    "where it is in the middle."
)


def square_source(guide_frame: Path, out_dir: Path, notes: str) -> Path:
    """The unpadded square middle of a guide frame when a reviewer flagged seams (round 11).

    The guide pads the square Blender frame to 16:9 with generated side strips; the image model
    copied them as seams and repeated objects (O-24, O-32, two review rounds in a row). From the
    square alone it extends the real scene itself.
    """
    # whole words only: "stripe" matched "strip" and silently cropped O-32's photo (10-01)
    words = set(re.findall(r"[a-z]+", notes.lower()))
    if not any(w in words or w + "s" in words for w in SEAM_WORDS):
        return guide_frame
    spec = json.loads((guide_frame.parent.parent / "guide" / "guide.json").read_text())
    x, y, w, h = spec["content_box"]
    image = cv2.imread(str(guide_frame))
    out = out_dir / f"{guide_frame.stem}_square.png"
    cv2.imwrite(str(out), image[y : y + h, x : x + w])
    return out


def make_references(
    guide_first: Path,
    design: dict[str, Any],
    out_dir: Path,
    keys: list[client.Key],
    first_only: bool = False,
) -> dict[str, Any]:
    """Natural first frame, environment plate and object cut-outs (each cached).

    Returns:
        ``{"natural_first": Path, "environment": Path, "objects": [(object, Path), ...]}``.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    size = (prepare.OUT_W, prepare.OUT_H)
    first = out_dir / "natural_first.png"
    if not first.exists():
        text = NATURAL_FIRST_PROMPT.format(
            viewpoint=design.get("viewpoint", "from the same position").rstrip(". "),
            setting=design["setting"].rstrip(".") + ".",
            swaps=swaps_text(design["objects"]),
        )
        if design.get("defects"):
            text += " Do not reproduce these flaws of the rendering: " + " ".join(design["defects"])
        notes = out_dir / "reviewer_first.txt"  # a frame reviewer's request (round 11)
        note_text = notes.read_text().strip() if notes.exists() else ""
        if note_text:
            text += " Also: " + note_text
        source = square_source(guide_first, out_dir, note_text)
        if source != guide_first:
            text += SQUARE_NOTE
        # The image model sometimes re-stages the scene (G-5/00000, 2026-09-29: objects enlarged
        # into a row, targets moved), which changes the answer; a layout check keeps the photo
        # on the rendering's places, sizes and counts.
        checks = []
        for number in range(FIRST_FRAME_TRIES):
            candidate = out_dir / f"natural_first_try{number}.png"
            if not candidate.exists():
                _image(
                    client.image_edit_request(source, text, "16:9"),
                    keys[(1 + number) % len(keys)],
                    candidate,
                    size,
                )
            check = check_layout(guide_first, candidate, design, keys[0])
            checks.append({"file": candidate.name, **check})
            logger.info(
                "first frame try %d: %s %s", number, check["same_layout"], check["problems"]
            )
            if check["same_layout"]:
                break
        best = min(checks, key=lambda c: (not c["same_layout"], len(c["problems"])))
        first.write_bytes((out_dir / best["file"]).read_bytes())
        (out_dir / "natural_first_checks.json").write_text(json.dumps(checks, indent=1))
        logger.info("natural first frame made: %s (%s)", first, best["file"])
    if first_only:  # image-to-video needs only the opening photograph
        return {"natural_first": first, "environment": None, "objects": []}
    active = active_objects(design)
    environment = out_dir / "environment.png"
    if not environment.exists():
        removed = "; ".join(f"the {o['count_in_words']} {o['real_object']}" for o in active)
        text = ENVIRONMENT_PROMPT.format(removed=removed or "the small objects on the surface")
        _image(
            client.image_edit_request(first, text, "16:9"), keys[2 % len(keys)], environment, size
        )
        logger.info("environment plate made: %s", environment)
    cutouts = []
    for number, obj in enumerate(active):
        path = out_dir / f"object-{number}.png"
        if not path.exists():
            text = OBJECT_PROMPT.format(real_object=obj["real_object"])
            _image(
                client.image_edit_request(first, text, "1:1"),
                keys[(3 + number) % len(keys)],
                path,
                None,
            )
            logger.info("object cut-out made: %s", path)
        cutouts.append((obj, path))
    return {"natural_first": first, "environment": environment, "objects": cutouts}
