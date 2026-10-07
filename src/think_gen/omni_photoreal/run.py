"""Run the Omni photoreal pass on a list of items: scene -> side bands -> guide -> Omni draws.

Every stage is cached per item, so a rerun only spends on what is missing. Every Omni draw gets its
own ``attempt-NN`` folder with the sanitized request, response metadata, video, contact sheet
and result record; a draw is never overwritten.

Usage:
    python -m think_gen.omni_photoreal.run --run smoke-20260925 --items O-24/00000 --draws 1
"""

import argparse
import hashlib
import json
import logging
import shutil
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from think_gen.omni_photoreal import (
    cleanup,
    client,
    composite,
    design,
    gates,
    prepare,
    prompt,
    review,
    sources,
)

logger = logging.getLogger(__name__)

REPO = Path(__file__).resolve().parents[3]
OUTPUTS = REPO / "outputs"
RUN_ROOT = OUTPUTS / "omni-photoreal" / "runs"
TRANSFER_MODES = (
    "composite", "transfer", "text", "firstframe", "objects", "transferset", "i2v", "i2vend",
)  # fmt: skip
GENERATE_MODES = ("i2v", "i2vend")  # no source video: Omni makes the motion from a first frame

OUTPAINT_PROMPT = (
    "This picture has two flat grey bands, one on the left and one on the right. Fill both bands "
    "so the whole picture becomes one continuous wide photograph of the same place seen from the "
    "same camera position: continue the floor, surfaces, walls, surroundings and lighting outward "
    "naturally, seen from exactly the same viewpoint. When the picture looks straight down on a "
    "surface, the bands show more of that surface, or what lies beyond its edges, also from "
    "straight above, never walls or a curved backdrop. Leave the centre square exactly as it is. "
    "Keep the bands to background and surroundings only: do not put in any object that looks like "
    "the objects in the centre."
)


def align_band(band: np.ndarray, canvas: np.ndarray) -> tuple[np.ndarray, float]:
    """Register the outpainted image to the canvas on the centre square (ECC, affine).

    The image model may shift or rescale the whole picture slightly; the bands are only usable if
    their inner edges meet the untouched centre.

    Returns:
        (aligned band image, ECC correlation of the centre after alignment).
    """
    x, y, w, h = prepare.content_box()
    band = cv2.resize(band, (prepare.OUT_W, prepare.OUT_H), interpolation=cv2.INTER_AREA)
    reference = cv2.cvtColor(canvas, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
    moving = cv2.cvtColor(band, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
    mask = np.zeros(reference.shape, np.uint8)
    mask[y : y + h, x + 8 : x + w - 8] = 255
    warp = np.eye(2, 3, dtype=np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 200, 1e-6)
    try:
        score, warp = cv2.findTransformECC(
            reference, moving, warp, cv2.MOTION_AFFINE, criteria, mask, 5
        )
    except cv2.error:
        return band, 0.0
    aligned = cv2.warpAffine(
        band,
        warp,
        (prepare.OUT_W, prepare.OUT_H),
        flags=cv2.INTER_LINEAR + cv2.WARP_INVERSE_MAP,
        borderMode=cv2.BORDER_REFLECT,
    )
    return aligned, float(score)


def outpaint_band(item: sources.Item, item_dir: Path, keys: list[client.Key]) -> Path:
    """Outpaint frame 0 to 16:9 with Nano Banana Pro; cached as ``band/band.png``."""
    folder = item_dir / "band"
    band_path = folder / "band.png"
    if band_path.exists():
        return band_path
    canvas_path = prepare.outpaint_canvas(item.video, folder / "canvas.png")
    body = client.image_edit_request(canvas_path, OUTPAINT_PROMPT, aspect_ratio="16:9")
    key = keys[int(hashlib.sha256(item.key.encode()).hexdigest(), 16) % len(keys)]
    try:
        response, log = client.interact(body, key, timeout=600, attempts=4, base_delay=20)
    except (client.UnknownOutcomeError, client.GoogleApiError) as exc:
        # Nano Banana Pro refused about 80% of calls as "high demand" (2026-10-07): fall back to
        # Nano Banana 2 once, as the first and last frames do (an image edit is safe to resend)
        overloaded = isinstance(exc, client.UnknownOutcomeError) or exc.status in client.RETRYABLE
        if not overloaded:
            raise
        logger.warning("%s: outpaint failed (%s); retrying with Nano Banana 2", item.key, exc)
        body = dict(body, model=client.FALLBACK_IMAGE_MODEL)
        response, log = client.interact(body, key, timeout=600, attempts=4, base_delay=20)
    raw = np.frombuffer(client.output_bytes(response, "image", key), np.uint8)
    image = cv2.imdecode(raw, cv2.IMREAD_COLOR)
    aligned, score = align_band(image, cv2.imread(str(canvas_path)))
    cv2.imwrite(str(folder / "raw.jpg"), image)
    cv2.imwrite(str(band_path), aligned)
    meta = {"request": client.sanitize(body), "call": log, "ecc_centre": round(score, 4)}
    (folder / "meta.json").write_text(json.dumps(meta, indent=1))
    logger.info("%s: side bands outpainted (centre ECC %.3f)", item.key, score)
    return band_path


def first_frame(video: Path, path: Path) -> Path:
    """Save frame 0 of a video as PNG (cached)."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(path), prepare.read_frames(video)[0])
    return path


def probe(video: Path) -> dict[str, Any]:
    """Width, height, fps, frame count and duration of a video via ffprobe (OpenCV where
    ffprobe is not installed)."""
    if shutil.which("ffprobe") is None:
        cap = cv2.VideoCapture(str(video))
        fps = cap.get(cv2.CAP_PROP_FPS)
        frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        size = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        cap.release()
        return {"width": size[0], "height": size[1], "fps": round(fps, 3), "frames": frames,
                "duration_s": round(frames / fps, 3) if fps else 0.0}  # fmt: skip
    output = subprocess.run(
        ["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
         "stream=width,height,r_frame_rate,nb_read_frames:format=duration", "-of", "json",
         str(video)],
        capture_output=True, text=True, check=True,
    ).stdout  # fmt: skip
    data = json.loads(output)
    stream = data["streams"][0]
    num, den = (int(v) for v in stream["r_frame_rate"].split("/"))
    return {
        "width": stream["width"],
        "height": stream["height"],
        "fps": round(num / den, 3),
        "frames": int(stream["nb_read_frames"]),
        "duration_s": round(float(data["format"]["duration"]), 3),
    }


def contact_sheet(guide: Path, omni: Path, path: Path, columns: int = 6) -> None:
    """Two rows (guide above, Omni below) at the same relative times."""
    rows = []
    for video in (guide, omni):
        frames = prepare.read_frames(video)
        picks = np.linspace(0, len(frames) - 1, columns).round().astype(int)
        cells = [cv2.resize(frames[i], (320, 180), interpolation=cv2.INTER_AREA) for i in picks]
        rows.append(np.hstack(cells))
    cv2.imwrite(str(path), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 88])


def next_attempt(item_dir: Path) -> Path:
    """First unused ``attempt-NN`` folder."""
    number = 1
    while (item_dir / f"attempt-{number:02d}").exists():
        number += 1
    return item_dir / f"attempt-{number:02d}"


@dataclass
class Arm:
    """One recipe variant; every attempt records the arm it ran.

    Attributes:
        template: Key of :data:`prompt.TEMPLATES`.
        plate: Send a plate as ``<IMAGE_REF_0>``: ``""`` none, ``"first"`` a photographic first
            frame, ``"background"`` the place with its task objects removed (a first-frame plate
            pulled a fallen domino back up in two of two O-24 draws).
        task: Omni ``video_config.task`` (``None`` lets the model choose).
        guide: ``"full"`` native clip, or ``"trim"`` to its motion window.
        still: Add the clause forbidding events after the last movement.
    """

    template: str = prompt.DEFAULT_TEMPLATE
    plate: str = ""
    task: str | None = "edit"
    guide: str = "full"
    still: bool = False
    persist: bool = False
    agent: str = ""

    @property
    def name(self) -> str:
        """Short label, e.g. ``camera+plate+trim+still``."""
        if self.plate in TRANSFER_MODES:  # the transfer prompts ignore the template
            return (
                f"transfer:{self.plate}"
                + ("+persist" if self.persist else "")
                + ("+clean" if self.guide == "clean" else "")
                + (f"+{self.agent}" if self.agent else "")
            )
        else:
            label = self.template + {
                "": "",
                "first": "+plate",
                "background": "+bgplate",
                "firstlast": "+plates2",
                "frames": "+frames",
            }.get(self.plate, f"+{self.plate}")
        label += "+trim" if self.guide == "trim" else ""
        label += "+clean" if self.guide == "clean" else ""
        label += "+still" if self.still else ""
        return label + ("" if self.task == "edit" else f"/{self.task or 'notask'}")


def make_plate(
    item: sources.Item, item_dir: Path, scene: dict[str, Any], keys: list[client.Key], kind: str
) -> Path:
    """Photographic plate of the guide's first frame (Nano Banana Pro); cached per kind."""
    folder = item_dir / ("plate" if kind == "first" else f"plate-{kind}")
    plate_path = folder / "plate.png"
    if plate_path.exists():
        return plate_path
    folder.mkdir(parents=True, exist_ok=True)
    instruction = (
        prompt.plate_prompt(scene["scene"])
        if kind == "first"
        else prompt.background_plate_prompt(scene["objects"])
    )
    body = client.image_edit_request(
        item_dir / "guide" / "guide_first.png", instruction, aspect_ratio="16:9"
    )
    key = keys[int(hashlib.sha256(f"plate|{item.key}".encode()).hexdigest(), 16) % len(keys)]
    response, log = client.interact(body, key, timeout=600, attempts=4, base_delay=20)
    raw = np.frombuffer(client.output_bytes(response, "image", key), np.uint8)
    image = cv2.imdecode(raw, cv2.IMREAD_COLOR)
    image = cv2.resize(image, (prepare.OUT_W, prepare.OUT_H), interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(plate_path), image)
    meta = {"request": client.sanitize(body), "call": log}
    (folder / "meta.json").write_text(json.dumps(meta, indent=1))
    logger.info("%s: plate made", item.key)
    return plate_path


def make_last_plate(
    item: sources.Item, item_dir: Path, scene: dict[str, Any], keys: list[client.Key]
) -> Path:
    """Photograph of the guide's LAST frame that matches the first plate (cached)."""
    folder = item_dir / "plate-last"
    plate_path = folder / "plate.png"
    if plate_path.exists():
        return plate_path
    folder.mkdir(parents=True, exist_ok=True)
    first_plate = make_plate(item, item_dir, scene, keys, "first")
    guide_dir = item_dir / "guide"
    last = prepare.read_frames(guide_dir / "guide.mp4")[-1]
    cv2.imwrite(str(guide_dir / "guide_last.png"), last)
    body = client.image_edit_request(
        [guide_dir / "guide_last.png", first_plate], prompt.LAST_PLATE_PROMPT, aspect_ratio="16:9"
    )
    key = keys[int(hashlib.sha256(f"last|{item.key}".encode()).hexdigest(), 16) % len(keys)]
    response, log = client.interact(body, key, timeout=600, attempts=4, base_delay=20)
    raw = np.frombuffer(client.output_bytes(response, "image", key), np.uint8)
    image = cv2.imdecode(raw, cv2.IMREAD_COLOR)
    image = cv2.resize(image, (prepare.OUT_W, prepare.OUT_H), interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(plate_path), image)
    (folder / "meta.json").write_text(json.dumps({"request": client.sanitize(body), "call": log}))
    logger.info("%s: last plate made", item.key)
    return plate_path


def prepare_item(
    item: sources.Item, run_dir: Path, keys: list[client.Key], band: str
) -> tuple[Path, dict[str, Any]]:
    """Scene sentence, side bands and guide for one item (all cached)."""
    item_dir = run_dir / item.family / item.sample
    frame0 = first_frame(item.video, item_dir / "blender_first.png")
    scene = prompt.describe_scene(
        frame0, item.design_caption, item.prompt, item_dir / "scene.json", keys
    )
    guide_for(item, item_dir, keys, band, "full")
    return item_dir, scene


def guide_for(
    item: sources.Item, item_dir: Path, keys: list[client.Key], band: str, kind: str
) -> Path:
    """Path of the item's ``kind`` guide video, building it on first use.

    ``kind``: ``"full"``; ``"trim"`` (cut to the motion window); ``"clean"`` (the full guide with
    the item's known render flaws removed, see :mod:`cleanup`; the full guide when it has none).
    """
    if kind == "clean":
        full = guide_for(item, item_dir, keys, band, "full")
        flaws = [f["detail"] for f in item.render_flags if isinstance(f, dict) and "detail" in f]
        if not flaws:
            return full
        clean_dir = item_dir / "guide-clean"
        if not (clean_dir / "guide.mp4").exists():
            cleanup.clean_guide(full, flaws, clean_dir, keys)
        return clean_dir / "guide.mp4"
    guide_dir = item_dir / ("guide" if kind == "full" else f"guide-{kind}")
    if not (guide_dir / "guide.mp4").exists():
        band_image = outpaint_band(item, item_dir, keys) if band == "outpaint" else None
        prepare.build_guide(
            item.video, item.fps, guide_dir, band_image=band_image, trim=kind == "trim"
        )
    return guide_dir / "guide.mp4"


def draw(
    item: sources.Item,
    item_dir: Path,
    scene: dict[str, Any],
    arm: Arm,
    keys: list[client.Key],
    band: str = "outpaint",
) -> dict[str, Any]:
    """One Omni draw in a fresh ``attempt-NN`` folder; returns its result record."""
    guide = guide_for(item, item_dir, keys, band, arm.guide)
    blender_guide = guide
    first_frame: Path | None = None
    reference: Path | list[Path] | None = None
    last_frame: Path | None = None
    if arm.plate in TRANSFER_MODES:
        plan = design.describe_design(
            item_dir / "guide" / "guide.mp4",
            " ".join(t for t in (item.design_caption, item.prompt) if t),
            item_dir / "design",
            keys,
            defects=[
                f["detail"] for f in item.render_flags if isinstance(f, dict) and "detail" in f
            ],
        )
        if arm.plate != "text":
            refs = design.make_references(
                item_dir / "guide" / "guide_first.png", plan, item_dir / "design", keys
            )
            if arm.plate == "composite":
                # The natural first frame's own objects moved along the guide's paths; Omni
                # only polishes it (see composite.py). The Blender guide is kept for review.
                blender_guide = guide
                folder = item_dir / (
                    "composite" if arm.guide == "full" else f"composite-{arm.guide}"
                )
                if not (folder / "guide.mp4").exists():
                    composite.build_composite(guide, item_dir / "design", folder)
                guide = folder / "guide.mp4"
            elif arm.plate in GENERATE_MODES:
                first_frame = refs["natural_first"]
                if arm.plate == "i2vend":
                    # The photographic end state: the composite's last frame (every natural
                    # sprite at its Blender end position).
                    folder = item_dir / "composite"
                    if not (folder / "guide.mp4").exists():
                        composite.build_composite(guide, item_dir / "design", folder)
                    last_frame = folder / "last.png"
                    if not last_frame.exists():
                        cv2.imwrite(str(last_frame), prepare.read_frames(folder / "guide.mp4")[-1])
            elif arm.plate == "transfer":
                reference = [refs["environment"]] + [path for _, path in refs["objects"]]
            elif arm.plate == "objects":
                reference = [path for _, path in refs["objects"]]
            elif arm.plate == "transferset":
                sets = design.make_set_cutouts(
                    refs["natural_first"], plan, item_dir / "design", keys
                )
                reference = [refs["environment"]] + [path for _, path in sets]
            else:
                first_frame = refs["natural_first"]
        staged = design.with_agent(plan, arm.agent)
        if arm.guide == "clean":  # flaws are already out of the guide; naming them can prime Omni
            staged = dict(staged, defects=[])
        text = prompt.transfer_prompt(staged, arm.plate, persist=arm.persist)
    else:
        if arm.plate in ("firstlast", "frames"):
            reference = [
                make_plate(item, item_dir, scene, keys, "first"),
                make_last_plate(item, item_dir, scene, keys),
            ]
        elif arm.plate:
            reference = make_plate(item, item_dir, scene, keys, arm.plate)
        text = prompt.build_prompt(
            scene["scene"], arm.template, reference=arm.plate or False, still=arm.still
        )
    problems = prompt.lint(text)
    if problems:
        logger.warning("%s: prompt lint %s", item.key, problems)
    attempt = next_attempt(item_dir)
    attempt.mkdir(parents=True)
    (attempt / "prompt.txt").write_text(text + "\n")
    if arm.plate in GENERATE_MODES:
        assert first_frame is not None
        spec = json.loads((guide.parent / "guide.json").read_text())
        duration = max(3, round(len(spec["timemap"]) / spec["fps"]))  # Omni makes 3-10 s
        body = client.video_generate_request(
            first_frame, text, last=last_frame, duration_s=duration
        )
    else:
        body = client.video_edit_request(
            guide,
            text,
            reference=reference,
            task=arm.task,
            frame_roles=arm.plate == "frames",
            first_frame=first_frame,
        )
    key = keys[
        int(hashlib.sha256(f"{item.key}|{attempt.name}".encode()).hexdigest(), 16) % len(keys)
    ]
    (attempt / "request.json").write_text(json.dumps(client.sanitize(body), indent=1))
    record: dict[str, Any] = {
        "item": item.key,
        "attempt": attempt.name,
        "arm": arm.name,
        "arm_config": asdict(arm),
        "key": key.name,
        "guide": str(guide.relative_to(item_dir)),
        "blender_guide": str(blender_guide.relative_to(item_dir)),
        "prompt": text,
        "prompt_lint": problems,
    }
    started = time.time()
    try:
        response, log = client.interact(body, key)
    except (client.GoogleApiError, client.UnknownOutcomeError) as exc:
        record.update(status="error", error=str(exc), elapsed_s=round(time.time() - started))
        (attempt / "result.json").write_text(json.dumps(record, indent=1))
        logger.error("%s %s: %s", item.key, attempt.name, exc)
        return record
    (attempt / "response.json").write_text(json.dumps(client.sanitize(response), indent=1))
    video = attempt / "omni.mp4"
    video.write_bytes(client.output_bytes(response, "video", key))
    contact_sheet(guide, video, attempt / "sheet.jpg")
    record.update(
        status="ok",
        elapsed_s=round(time.time() - started),
        call=log,
        interaction_id=response.get("id"),
        usage=response.get("usage"),
        output=probe(video),
        guide_probe=probe(guide),
    )
    (attempt / "result.json").write_text(json.dumps(record, indent=1))
    logger.info("%s %s [%s]: ok in %d s", item.key, attempt.name, arm.name, record["elapsed_s"])
    return record


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--run", required=True, help="run name (folder under outputs/omni-photoreal/runs)"
    )
    parser.add_argument("--items", nargs="+", required=True, help="FAMILY/SAMPLE keys")
    parser.add_argument("--draws", type=int, default=1, help="draws per item per arm")
    parser.add_argument("--band", choices=("outpaint", "mirror"), default="outpaint")
    parser.add_argument(
        "--template", nargs="+", default=[prompt.DEFAULT_TEMPLATE], choices=sorted(prompt.TEMPLATES)
    )
    parser.add_argument(
        "--plate",
        nargs="+",
        choices=("none", "first", "background", "firstlast", "frames") + TRANSFER_MODES,
        default=["none"],
    )
    parser.add_argument("--task", choices=("edit", "none"), default="edit")
    parser.add_argument("--guide", nargs="+", choices=("full", "trim", "clean"), default=["full"])
    parser.add_argument("--still", choices=("no", "yes", "both"), default="no")
    parser.add_argument("--persist", choices=("no", "yes", "both"), default="no")
    parser.add_argument("--agent", choices=("",) + tuple(design.AGENTS), default="")
    parser.add_argument("--no-omni", action="store_true", help="prepare only; no video spend")
    parser.add_argument("--keys-file", default=client.DEFAULT_KEYS_FILE)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    index = sources.build_render_index(
        OUTPUTS,
        OUTPUTS / sources.DEFAULT_SNAPSHOT,
        cache=OUTPUTS / "omni-photoreal" / "render-index.json",
    )
    items = sources.load_items(OUTPUTS, render_index=index)
    keys = client.load_keys(args.keys_file)
    run_dir = RUN_ROOT / args.run
    plates = ["" if p == "none" else p for p in args.plate]
    stills = {"no": [False], "yes": [True], "both": [False, True]}[args.still]
    persists = {"no": [False], "yes": [True], "both": [False, True]}[args.persist]
    arms = [
        Arm(
            template=t,
            plate=p,
            task=None if args.task == "none" else "edit",
            guide=g,
            still=v,
            persist=k,
            agent=args.agent,
        )
        for t in args.template
        for p in plates
        for g in args.guide
        for v in stills
        for k in persists
    ]
    for key in args.items:
        item = items[key]
        item_dir, scene = prepare_item(item, run_dir, keys, args.band)
        if args.no_omni:
            continue
        for arm in arms:
            for _ in range(args.draws):
                record = draw(item, item_dir, scene, arm, keys, args.band)
                if record.get("status") == "ok":
                    attempt = item_dir / record["attempt"]
                    measured = gates.measure_attempt(attempt)
                    try:
                        design_file = item_dir / "design" / "design.json"
                        kinds = (
                            [
                                f"{o['real_object']} (in the guide: {o['rendered_as']})"
                                for o in json.loads(design_file.read_text())["objects"]
                                if o["role"] in ("moves", "changes", "marker")
                            ]
                            if arm.plate in TRANSFER_MODES and design_file.exists()
                            else review.kinds_from_scene(scene)
                        )
                        reviewed = review.review_v2(
                            item_dir / record["guide"],
                            attempt / "omni.mp4",
                            kinds,
                            attempt,
                            keys[int(record["attempt"][-2:]) % len(keys)],
                        )
                        review_flags = reviewed["flags"]
                    except (client.GoogleApiError, client.UnknownOutcomeError) as exc:
                        logger.error("%s review failed: %s", item.key, exc)
                        review_flags = ["review_failed"]
                    flags = {"gates": measured["flags"], "review": review_flags}
                    print(json.dumps(flags), flush=True)
                keep = ("item", "attempt", "arm", "status", "elapsed_s")
                print(json.dumps({k: record.get(k) for k in keep}), flush=True)


if __name__ == "__main__":
    main()
