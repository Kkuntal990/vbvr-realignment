"""Detailed-prompt arms (owner plan, 2026-09-28): natural first frame + an exhaustive prompt.

The owner's two options, after first-frame-only generation failed to hold G-5's outcome:

1. Generate from the natural first frame with a detailed prompt written from the abstract VBVR
   clip and the Blender clip ("every detail should be mentioned"), in combinations:
   ``gen`` (first frame + prompt), ``gen+refblender`` / ``gen+refvbvr`` (plus that clip as a
   ``<VIDEO_REF_0>``), each optionally followed by a correction turn (``previous_interaction_id``).
2. Edit a source video with the detailed prompt: ``edit-blender`` (the Blender guide) or
   ``edit-vbvr`` (the abstract clip, framed the same way), also with an optional correction turn.

The detailed description is written once per item by Gemini 3.1 Pro from the natural first frame
(Image1), the abstract clip (Video1) and the Blender clip (Video2), and cached as ``detail.json``.
The correction turn's text is written by the same model from the draw and the Blender clip; the
VLM is known to be unreliable as a judge, so every correction is saved for inspection.
"""

import argparse
import hashlib
import json
import logging
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from think_gen.omni_photoreal import cleanup, client, composite, design, prepare, sources
from think_gen.omni_photoreal.prompt import lint
from think_gen.omni_photoreal.run import (
    OUTPUTS,
    REPO,
    RUN_ROOT,
    contact_sheet,
    next_attempt,
    prepare_item,
    probe,
)

logger = logging.getLogger(__name__)

ARMS = (
    "gen",
    "gen+refblender",
    "gen+refvbvr",
    "edit-blender",
    "edit-vbvr",
    # Round 9 (2026-09-29): Google's edit guidance applied -- short surgical prompts, the natural
    # first frame as an appearance reference (``+img``), plus the per-object cut-outs (``+objs``).
    "edit-blender+short",
    "edit-blender+img",
    "edit-blender+objs",
    "edit-vbvr+img",
    "edit-vbvr+objs",
)
RECIPE = ("edit-blender+img", "edit-vbvr+img")  # round 9's best two; used for the five families
REF_SECONDS = 2.95  # Omni video references: at most three seconds each

DETAIL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "scene": {"type": "string"},
        "objects": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "abstract_as": {"type": "string"},
                    "blender_as": {"type": "string"},
                    "moves": {"type": "boolean"},
                    "start": {"type": "string"},
                    "end": {"type": "string"},
                    "path": {"type": "string"},
                    "timing": {"type": "string"},
                },
                "required": ["name", "abstract_as", "blender_as", "moves", "start", "end"],
            },
        },
        "motion": {"type": "string"},
    },
    "required": ["scene", "objects", "motion"],
}

DETAIL_INSTRUCTION = """\
Image1 is a real photograph: the first frame of a video that is still to be made. Video1 is a \
flat diagram of the same task and Video2 a computer rendering of it. Both videos show the exact \
movements the real video must reproduce, and both are laid out like Image1: the same objects in \
about the same places, seen straight down from above. The task shown: {task}
Design notes: {notes}
How the rendering's objects appear in the photograph: {mapping}
Measured movements (positions as fractions of the picture's width from the left edge and of its \
height from the top, times in seconds from the start): {tracks}

Return JSON:
- scene: a detailed description of Image1 as a real photograph: the surface (material, colour, \
grain, wear), the light, and every object in it with its colour, material, size relative to the \
others, and where it lies in the picture (words such as upper left, centre, a third of the way in \
from the left edge). Mention every object, including small stickers, and nothing that is not there.
- objects: every object that moves, and every marker a moving object ends on. For each: name (as \
it looks in Image1), abstract_as (how it looks in Video1), blender_as (how it looks in Video2), \
moves, start (where it is in the first frame), end (where it is in the last frame, for example \
"centred on the red star sticker"), path (its shape and direction), timing (when it starts and \
stops moving).
- motion: one paragraph that states exactly what happens in the video, using timecodes such as \
[0-3s], and naming each object as it looks in Image1: where each moving object starts, the \
direction and shape of its path, how far and how fast it moves, when it starts and stops and \
exactly where it ends (centred on which marker), what it passes, and that everything else never \
moves. Take positions and times from the measured movements; state positions in words with \
spelled-out fractions (for example "about two fifths of the way in from the left edge, just \
above the middle") and relative to neighbouring objects, never as numbers; use numbers only in \
the timecodes. The video lasts {duration} seconds; after the movements end it stays still to \
the end.
Describe only what the videos show; do not invent objects, sounds, hands or people.\
"""

CONSTRAINTS = (
    "Static locked-off single shot with a fixed frame throughout; one continuous shot with no "
    "scene cuts. Every object keeps its size, shape and colour; nothing appears, disappears, "
    "splits or is duplicated, and no other object is added. After the last movement ends, "
    "everything stays completely still."
)

CORRECTION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "differences": {"type": "array", "items": {"type": "string"}},
        "correction": {"type": "string"},
    },
    "required": ["differences", "correction"],
}

CORRECTION_INSTRUCTION = """\
Video1 is a generated video. Video2 shows the movements it had to reproduce (its look does not \
matter). The required movements: {motion}
Compare them. Ignore differences in look, colour, material and lighting; only the positions, \
paths and timing of the objects, the number and size of objects, the view and the ending matter. \
Return JSON:
- differences: each concrete way the objects, paths, timing, count, sizes, view or ending of \
Video1 differ from what is required (empty if none);
- correction: if there are differences, a short instruction of at most three sentences for a video \
editing model, saying exactly what to change in Video1 so it matches, ending with "Keep everything \
else the same."; otherwise an empty string.\
"""


def bench_dir(item: sources.Item) -> Path:
    """The item's abstract VBVR bench folder (stored relative to the repository)."""
    path = Path(item.abstract_dir)
    return path if path.is_absolute() else REPO / path


def abstract_guide(item: sources.Item, item_dir: Path, band: str = "white") -> Path:
    """The abstract VBVR clip framed like the Blender guide (16:9, 24 fps, 1 s hold), cached.

    ``band="white"`` pads the sides with the clip's own plain white. The mirrored-blur band
    (``"mirror"``) put faint coloured blobs at the sides, and Omni turned them into real objects:
    a second red gift box (G-5/00002) and an extra notebook and star (00004), 2026-09-28.
    """
    folder = item_dir / ("abstract" if band == "mirror" else f"abstract-{band}")
    if not (folder / "guide.mp4").exists():
        video = bench_dir(item) / "ground_truth.mp4"
        image = None
        if band == "white":
            folder.mkdir(parents=True, exist_ok=True)
            image = folder / "band.png"
            first = prepare.read_frames(video)[0]
            background = [int(v) for v in np.median(first.reshape(-1, 3), axis=0)]
            cv2.imwrite(
                str(image), np.full((prepare.OUT_H, prepare.OUT_W, 3), background, np.uint8)
            )
        prepare.build_guide(video, item.fps, folder, band_image=image)
    return folder / "guide.mp4"


def reference_clip(guide: Path, out: Path) -> Path:
    """The first ``REF_SECONDS`` of a guide (Omni caps video references at three seconds)."""
    if not out.exists():
        frames = prepare.read_frames(guide)
        prepare.write_video(frames[: int(REF_SECONDS * prepare.OUT_FPS)], out)
    return out


def measured_tracks(item_dir: Path) -> str:
    """Start, end and moving time of each mover, from the tracked Blender paths (composite.py)."""
    frames = prepare.read_frames(item_dir / "guide" / "guide.mp4")
    natural = cv2.imread(str(item_dir / "design" / "natural_first.png"))
    environment = cleanup.align(cv2.imread(str(item_dir / "design" / "environment.png")), natural)
    try:
        _, sprites = composite.build_sprites(natural, environment, frames)
    except Exception as exc:  # noqa: BLE001 -- the tracker is an aid; the VLM still sees the clips
        logger.warning("%s: tracking failed (%s); no measured tracks", item_dir, exc)
        return "none measured"
    height, width = natural.shape[:2]
    fps = prepare.OUT_FPS
    lines = []
    for sprite in sprites:
        path = sprite.path
        moving = [t for t in range(1, len(path)) if path[t] != path[t - 1]]
        if not moving:
            continue
        (x0, y0), (x1, y1) = path[0], path[-1]
        lines.append(
            f"the mover starting at ({x0 / width:.2f}, {y0 / height:.2f}) ends at "
            f"({x1 / width:.2f}, {y1 / height:.2f}), moving from {(moving[0] - 1) / fps:.1f} s "
            f"to {moving[-1] / fps:.1f} s along a straight line"
        )
    return "; ".join(lines) or "none measured"


def prepare_design(item: sources.Item, item_dir: Path, keys: list[client.Key]) -> dict[str, Any]:
    """Guide, natural design and natural first frame for an item (all cached).

    The stages ``run.py`` runs before a transfer draw: the Blender guide with its outpainted side
    band, ``design.json`` (real everyday objects only, see :func:`design.abstract_names`), then the
    natural first frame, the environment plate (for the measured tracks) and the cut-outs.
    """
    prepare_item(item, item_dir.parent.parent, keys, "outpaint")
    plan = design.describe_design(
        item_dir / "guide" / "guide.mp4",
        " ".join(t for t in (item.design_caption, item.prompt) if t),
        item_dir / "design",
        keys,
        defects=[f["detail"] for f in item.render_flags if isinstance(f, dict) and "detail" in f],
    )
    design.make_references(item_dir / "guide" / "guide_first.png", plan, item_dir / "design", keys)
    return plan


def describe_detail(
    item: sources.Item, item_dir: Path, abstract: Path, keys: list[client.Key]
) -> dict[str, Any]:
    """The detailed description (``detail.json``, cached)."""
    cache = item_dir / "detail" / "detail.json"
    if cache.exists():
        return json.loads(cache.read_text())
    cache.parent.mkdir(parents=True, exist_ok=True)
    design = json.loads((item_dir / "design" / "design.json").read_text())
    mapping = "; ".join(
        f"{o['rendered_as']} -> {o['real_object']}"
        for o in design["objects"]
        if o["role"] in ("moves", "marker", "changes")
    )
    task = (bench_dir(item) / "prompt.txt").read_text().strip()
    spec = json.loads((item_dir / "guide" / "guide.json").read_text())
    duration = round(len(spec["timemap"]) / spec["fps"])
    tracks = measured_tracks(item_dir)
    text = DETAIL_INSTRUCTION.format(
        task=task,
        notes=item.design_caption or item.prompt,
        mapping=mapping,
        tracks=tracks,
        duration=duration,
    )
    media = [item_dir / "design" / "natural_first.png", abstract, item_dir / "guide" / "guide.mp4"]
    body = client.json_request(media, text, DETAIL_SCHEMA)
    response, log = client.interact(body, keys[0], timeout=600, attempts=4, base_delay=20)
    detail = json.loads(client.output_text(response))
    detail.update(duration_s=duration, tracks=tracks, model=body["model"], call=log)
    cache.write_text(json.dumps(detail, indent=1))
    return detail


def article(noun: str) -> str:
    """ "a" or "an" for a noun phrase."""
    return "an" if noun[:1].lower() in "aeiou" else "a"


def arm_prompt(detail: dict[str, Any], arm: str) -> str:
    """The Omni prompt of an arm, composed from the detailed description."""
    scene = " ".join(detail["scene"].split())
    motion = " ".join(detail["motion"].split())
    if arm.startswith("gen"):
        text = f"Real footage. {scene} {motion} {CONSTRAINTS} Use Image1 as the starting frame."
        if "+ref" in arm:
            text += (
                " Video1 shows the same movements in a simpler picture: follow its paths and "
                "timing exactly, but not its look. Do not use Video1 as a source for editing."
            )
        return text
    # Omni's input filter blocked the edit whenever "Video1 is a computer rendering ... turn it
    # into real footage of this real scene" came with the long scene description (bisected on
    # G-5/00004, 2026-09-28: either part alone passed). So the edit states the scene directly.
    text = f"Real footage. {scene} {motion} {CONSTRAINTS} Keep everything else the same."
    if arm == "edit-blender":
        # Without an explicit restyle request Omni often returned the render nearly unchanged
        # (5 of 7 draws, 2026-09-28); this opening is not the phrase that trips the filter.
        text = (
            "Make Video1 look like real camera footage, not a rendering: real materials, real "
            f"light and natural shadows. {scene} {motion} {CONSTRAINTS} Keep the layout and the "
            "movements the same."
        )
    if arm == "edit-vbvr":  # flat shapes: say which real object each one is
        shapes = "; ".join(
            f"the {o['abstract_as']} is {article(o['name'])} {o['name']}"
            for o in detail["objects"]
            if o.get("abstract_as") and o["name"]
        )
        text = f"Real footage. {scene} The shapes in Video1 are real objects: {shapes}. " + (
            f"{motion} {CONSTRAINTS} Keep everything else the same."
        )
    return text


SHORT_TAIL = (
    "Static locked-off camera, one continuous shot, no scene cuts. Do not add, remove, enlarge or "
    "duplicate any object. No dialogue. No music. Keep everything else the same."
)
# Community pattern (Higgsfield's "SOURCE LOCK", the only one shown on real plates, 2026-09):
# a short description plus a lock block that names what may not change.
SOURCE_LOCK = (
    "This is a re-texture of the existing shot, not a new generation: keep the camera, framing, "
    "timing and every object's path and size the same as in Video1."
)


def short_motion(detail: dict[str, Any]) -> str:
    """One sentence per moving object: where it starts, its path, where it stops, when."""
    lines = []
    for o in detail["objects"]:
        if not o.get("moves"):
            continue
        when = f" from {o['timing']}" if o.get("timing") else ""
        path = f" {o['path']}" if o.get("path") else ""
        lines.append(
            f"the {o['name']} slides{path} from the {o['start']} and stops {o['end']}{when}"
        )
    text = "; ".join(lines)
    return (text[:1].upper() + text[1:] + ". Then everything stays still.") if text else ""


def exact_counts(detail: dict[str, Any]) -> str:
    """ "Exactly one pink sketchbook, one orange block, ...": every listed object appears once."""
    names = [o["name"] for o in detail["objects"] if o.get("name")]
    if not names:
        return ""
    listed = names[0] if len(names) == 1 else ", one ".join(names[:-1]) + f" and one {names[-1]}"
    return f"Exactly one {listed}; none of them appears twice in any frame."


def shape_mapping(detail: dict[str, Any]) -> str:
    """ "the pink rectangle is a pink sketchbook; ..." for the abstract clip's shapes."""
    return "; ".join(
        f"the {o['abstract_as']} is {article(o['name'])} {o['name']}"
        for o in detail["objects"]
        if o.get("abstract_as") and o["name"]
    )


def blender_mapping(detail: dict[str, Any]) -> str:
    """ "the orange cone is a mandarin; ...": rendered objects that differ from the real ones."""
    return "; ".join(
        f"the {o['blender_as']} is {article(o['name'])} {o['name']}"
        for o in detail["objects"]
        if o.get("blender_as") and o["name"] and o["blender_as"].lower() != o["name"].lower()
    )


def short_prompt(detail: dict[str, Any], arm: str, n_objects: int = 0) -> str:
    """The round-9 edit prompts: short; Image1 is the natural first frame for ``+img``/``+objs``.

    Google's edit guidance: "Simple prompts work best for video editing. Overly descriptive
    prompts can lead to unintended changes" and "Keep everything else the same". The long scene
    paragraph of the earlier arms is replaced by the photograph itself.
    """
    motion = short_motion(detail)
    with_image = "+img" in arm or "+objs" in arm
    if arm.startswith("edit-blender"):
        if with_image:
            head = (
                "Make Video1 look like real camera footage of the scene in Image1: the same "
                "objects, materials, light and layout as Image1, not a rendering."
            )
            renamed = blender_mapping(detail)
            if renamed:  # round 10: rendered shapes become different real objects
                head += f" The objects in Video1 are the real objects of Image1: {renamed}."
        else:
            head = (
                "Make Video1 look like real camera footage, not a rendering: real materials, "
                "real light and natural shadows."
            )
        body = f"Keep every movement of Video1 exactly the same: {motion}"
    else:  # edit-vbvr: flat shapes
        head = (
            "Video1 is a flat diagram of the movements. Make it real camera footage of the scene "
            f"in Image1, in which the shapes are the real objects of Image1: "
            f"{shape_mapping(detail)}."
        )
        body = f"Keep the paths and timing of Video1 exactly the same: {motion}"
    parts = [head, body, SOURCE_LOCK, exact_counts(detail)]
    if n_objects:
        names = [o["name"] for o in detail["objects"] if o.get("moves")][:n_objects]
        binds = "; ".join(f"Image{i + 2} is the {name}" for i, name in enumerate(names))
        parts.append(
            f"{binds}: show each exactly as pictured, once. These images should not be used as "
            "literal initial frames."
        )
    parts.append(SHORT_TAIL)
    return " ".join(part for part in parts if part)


def write_correction(
    draw: Path, reference: Path, detail: dict[str, Any], key: client.Key
) -> dict[str, Any]:
    """The VLM's differences and correction text for a draw (see the module docstring)."""
    text = CORRECTION_INSTRUCTION.format(motion=" ".join(detail["motion"].split()))
    body = client.json_request([draw, reference], text, CORRECTION_SCHEMA)
    response, log = client.interact(body, key, timeout=600, attempts=4, base_delay=20)
    out = json.loads(client.output_text(response))
    out["call"] = log
    return out


def send(
    body: dict[str, Any],
    attempt: Path,
    record: dict[str, Any],
    key: client.Key,
    top: Path,
) -> dict[str, Any]:
    """POST one Omni request, save the video and the record (never re-sent on a timeout)."""
    attempt.mkdir(parents=True)
    (attempt / "prompt.txt").write_text(record["prompt"] + "\n")
    (attempt / "request.json").write_text(json.dumps(client.sanitize(body), indent=1))
    started = time.time()
    try:
        response, log = client.interact(body, key)
    except (client.GoogleApiError, client.UnknownOutcomeError) as exc:
        record.update(status="error", error=str(exc), elapsed_s=round(time.time() - started))
        (attempt / "result.json").write_text(json.dumps(record, indent=1))
        logger.error("%s %s: %s", record["item"], attempt.name, exc)
        return record
    (attempt / "response.json").write_text(json.dumps(client.sanitize(response), indent=1))
    video = attempt / "omni.mp4"
    video.write_bytes(client.output_bytes(response, "video", key))
    contact_sheet(top, video, attempt / "sheet.jpg")
    record.update(
        status="ok",
        elapsed_s=round(time.time() - started),
        call=log,
        interaction_id=response.get("id"),
        output=probe(video),
    )
    (attempt / "result.json").write_text(json.dumps(record, indent=1))
    logger.info(
        "%s %s [%s]: ok in %d s", record["item"], attempt.name, record["arm"], record["elapsed_s"]
    )
    return record


def draw(
    item: sources.Item, item_dir: Path, arm: str, keys: list[client.Key], turn: bool
) -> list[dict[str, Any]]:
    """One draw of ``arm`` (plus its correction turn when ``turn``); returns the records."""
    blender = item_dir / "guide" / "guide.mp4"
    abstract = abstract_guide(item, item_dir)
    detail = describe_detail(item, item_dir, abstract, keys)
    first = item_dir / "design" / "natural_first.png"
    objects = sorted(item_dir.glob("design/object-*.png"))
    text = (
        short_prompt(detail, arm, len(objects) if "+objs" in arm else 0)
        if "+" in arm and arm.startswith("edit")
        else arm_prompt(detail, arm)
    )
    refs: list[Path] = []
    if arm == "gen":
        body = client.video_generate_request(first, text, duration_s=detail["duration_s"])
        source, top = None, blender
    elif arm in ("gen+refblender", "gen+refvbvr"):
        guide = blender if arm == "gen+refblender" else abstract
        ref = reference_clip(guide, guide.parent / "reference.mp4")
        body = client.video_generate_request(
            first, text, duration_s=detail["duration_s"], video_refs=[ref]
        )
        source, top = ref, guide
    else:
        source = blender if arm.startswith("edit-blender") else abstract
        if "+img" in arm:
            refs = [first]
        elif "+objs" in arm:
            refs = [first, *objects]
        body = client.video_edit_request(
            source, text, reference=refs or None, task=None, thinking="high"
        )
        top = source
    attempt = next_attempt(item_dir)
    key = keys[
        int(hashlib.sha256(f"{item.key}|{attempt.name}".encode()).hexdigest(), 16) % len(keys)
    ]
    record: dict[str, Any] = {
        "item": item.key,
        "attempt": attempt.name,
        "arm": f"detail:{arm}",
        "key": key.name,
        "guide": str((source or blender).relative_to(item_dir)),
        "blender_guide": str(top.relative_to(item_dir)),
        "prompt": text,
        "prompt_lint": lint(text),
        "references": [str(r.relative_to(item_dir)) for r in refs],
    }
    first_record = send(body, attempt, record, key, top)
    records = [first_record]
    if not turn or first_record["status"] != "ok" or not first_record.get("interaction_id"):
        return records
    try:
        fix = write_correction(attempt / "omni.mp4", blender, detail, keys[0])
    except (client.GoogleApiError, client.UnknownOutcomeError) as exc:
        logger.error("%s correction failed: %s", item.key, exc)
        return records
    (attempt / "correction.json").write_text(json.dumps(fix, indent=1))
    if not fix["correction"].strip():
        logger.info("%s %s: no correction needed per the VLM", item.key, attempt.name)
        return records
    follow = next_attempt(item_dir)
    turn_record: dict[str, Any] = {
        "item": item.key,
        "attempt": follow.name,
        "arm": f"detail:{arm}+turn",
        "key": key.name,
        "parent": attempt.name,
        "guide": record["guide"],
        "blender_guide": record["blender_guide"],
        "prompt": fix["correction"],
        "differences": fix["differences"],
        "prompt_lint": lint(fix["correction"]),
    }
    body = client.continue_request(first_record["interaction_id"], fix["correction"])
    records.append(send(body, follow, turn_record, key, top))  # same key: the turn is stored there
    return records


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", required=True, help="run folder under outputs/omni-photoreal/runs")
    parser.add_argument("--items", nargs="+", required=True, help="FAMILY/SAMPLE keys")
    parser.add_argument("--arms", nargs="+", choices=ARMS, default=list(ARMS))
    parser.add_argument("--draws", type=int, default=1)
    parser.add_argument("--turn", action="store_true", help="add a correction turn per ok draw")
    parser.add_argument("--describe-only", action="store_true")
    parser.add_argument("--prepare-only", action="store_true", help="design + first frame only")
    parser.add_argument("--keys-file", default=client.DEFAULT_KEYS_FILE)
    parser.add_argument("--key-offset", type=int, default=0, help="rotate the key pool (lanes)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    items = sources.load_items(OUTPUTS)
    keys = [k for k in client.load_keys(args.keys_file) if k.name != "key-05"]  # 401 since 10-05
    keys = keys[args.key_offset % len(keys) :] + keys[: args.key_offset % len(keys)]
    for key_name in args.items:
        item = items[key_name]
        item_dir = RUN_ROOT / args.run / item.family / item.sample
        prepare_design(item, item_dir, keys)
        if args.prepare_only:
            continue
        if args.describe_only:
            describe_detail(item, item_dir, abstract_guide(item, item_dir), keys)
            continue
        for arm in args.arms:
            for _ in range(args.draws):
                for record in draw(item, item_dir, arm, keys, args.turn):
                    keep = ("item", "attempt", "arm", "status", "elapsed_s")
                    print(json.dumps({k: record.get(k) for k in keep}), flush=True)


if __name__ == "__main__":
    main()
