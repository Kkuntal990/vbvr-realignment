"""Logged per-example planning, Google image/video generation and advisory review."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import cv2
from PIL import Image, ImageDraw, ImageOps

from .benchmark_batch import DEFAULT_ROOT
from .bounded import run as bounded_run
from .client import api_key, generate, media, sha256, write_json
from .smoke import pad_image, probe

STAGES = ("plans", "images", "image-reviews", "videos", "video-reviews")
PLAN_FIELDS = (
    "scene",
    "object_mapping",
    "opening",
    "events",
    "final_state",
    "camera",
    "uncertainties",
    "image_instruction",
    "video_instruction",
)
PLAN_SCHEMA = {
    "type": "object",
    "properties": {field: {"type": "string"} for field in PLAN_FIELDS},
    "required": list(PLAN_FIELDS),
}
REVIEW_SCHEMA = {
    "type": "object",
    "properties": {
        "realism": {"type": "integer"},
        "fidelity": {"type": "integer"},
        "usable": {"type": "boolean"},
        "final_state_matches": {"type": "boolean"},
        "observations": {"type": "string"},
        "uncertainties": {"type": "string"},
        "correction": {"type": "string"},
    },
    "required": [
        "realism",
        "fidelity",
        "usable",
        "final_state_matches",
        "observations",
        "uncertainties",
        "correction",
    ],
}


def read(path: Path):
    return json.loads(path.read_text())


def sample(root: Path, family: str, number: str):
    manifest = read(root / "manifest.json")
    item = next(s for s in manifest["samples"] if (s["family"], s["sample"]) == (family, number))
    return manifest, item


def image_layout(item: dict) -> tuple[str, bool]:
    """Match supported native aspect ratios; otherwise retain the whole padded source."""
    ratio = item["stream"]["width"] / item["stream"]["height"]
    for aspect in ("1:1", "3:2", "4:3", "3:4", "2:3", "16:9", "9:16"):
        width, height = map(int, aspect.split(":"))
        if abs(ratio / (width / height) - 1) < 0.001:
            return aspect, True
    return "16:9", False


def latest(root: Path, stage: str, family: str, number: str) -> Path | None:
    """Only return a completed attempt with its verified original artifact."""
    for path in sorted(
        (root / stage / family / number).glob("attempt-*/response.json"), reverse=True
    ):
        response = read(path)
        kind = response.get("kind")
        output = path.parent / {"image": "raw.jpg", "video": "raw.mp4", "text": "raw.txt"}.get(
            kind, "missing"
        )
        if response.get("status") == "completed" and output.exists():
            if sha256(output) != response["output_sha256"]:
                raise ValueError(f"Changed completed artifact: {output}")
            if stage == "images" and not (path.parent / "reference.png").exists():
                continue
            if stage == "video-reviews":
                current = latest(root, "videos", family, number)
                evidence = path.parent / "evidence.json"
                if (
                    not current
                    or not evidence.exists()
                    or read(evidence).get("video_sha256") != sha256(current / "raw.mp4")
                ):
                    continue
            return path.parent
    return None


def snapshot(video: Path, dest: Path) -> dict:
    """Decode every frame, make a time-labelled inspection sheet including the real last frame."""
    dest.mkdir(parents=True, exist_ok=True)
    cached = dest / "verification.json"
    if cached.exists():
        info = read(cached)
        if info["sha256"] != sha256(video):
            raise ValueError("QA source changed")
        return info
    subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(video), "-f", "null", "-"],
        check=True,
        capture_output=True,
    )
    stream = probe(video)
    cap = cv2.VideoCapture(str(video))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    indices = sorted({round(i * (total - 1) / 11) for i in range(12)})
    frames, count = {}, 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if count in indices:
            frames[count] = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        last = frame
        count += 1
    cap.release()
    if not count or (stream["frames"] is not None and count != stream["frames"]):
        raise ValueError(f"Incomplete decode: {video}")
    Image.fromarray(cv2.cvtColor(last, cv2.COLOR_BGR2RGB)).save(dest / "final.png")
    frames[0].save(dest / "first.png")
    canvas = Image.new("RGB", (1280, 3 * 208), "#f2f0e9")
    draw = ImageDraw.Draw(canvas)
    for i, (index, im) in enumerate(frames.items()):
        x, y = (i % 4) * 320, (i // 4) * 208
        draw.text((x + 5, y + 5), f"{index / stream['fps']:.3f}s / frame {index}", fill="black")
        canvas.paste(ImageOps.contain(im, (320, 180)), (x, y + 25))
    canvas.save(dest / "timeline.jpg", quality=92)
    info = {
        "sha256": sha256(video),
        "stream": stream,
        "decoded_frames": count,
        "sampled_frames": indices,
        "actual_final_frame": count - 1,
        "semantic_status": "unreviewed",
        "decode_passed": True,
    }
    write_json(cached, info)
    return info


def planning_prompt(item: dict) -> str:
    prompt = f"""Inspect the COMPLETE supplied abstract VBVR video and the separately supplied
opening, ACTUAL LAST frame, and a time-labelled contact sheet. Plan one faithful conversion
to a photographed natural setting. The contact sheet labels are SECONDS and frame indices;
use them to distinguish initial holds, active motion and final holds. State times as decimal
seconds, never ambiguous mm:ss notation. The full video is the primary event evidence.
Family: {item["task"]}; example {item["sample"]}; native duration {item["stream"]["duration"]}s;
original task prompt: {item["source_prompt"]}
The video is ground truth, including its intermediate events and solution. Do not solve a
different instance or infer timing solely from the prompt. Describe what is actually visible and
state uncertainty rather than inventing exact coordinates or hidden geometry.
Return JSON with these string fields: scene (a concrete realistic setting), object_mapping (every
task object and relevant text mapped one-to-one to a real counterpart), opening (count, colors,
normalized centers and dimensions where clearly measurable), events (source times and intermediate
states), final_state (actual ending), camera (fixed or exact source movement), uncertainties,
image_instruction, video_instruction.
The natural scene needs real materials, plausible depth and lighting, plus recognizable
environment details: furniture, shelves, tools, walls or architecture appropriate to the task and
view. Name at least three recognizable background details in BOTH the scene and image instruction.
A bare white tabletop is insufficient. Put background details in available background space
without moving, shrinking, obscuring or
adding task objects. Preserve task-relevant colors, labels, lines, number and layout. For
symbolic/geometry problems, a photographed marked board, drafting demonstration, physical display
or tokens in a real room is appropriate; do not substitute an unrelated real-world activity.
SPECIAL RULES where applicable: A robot's starting center, diameter and straight adjacent-tile
moves match the source; collection only when its footprint crosses the item. A screen is ONE
continuous finite opaque sheet with physical clearance in front of the table; all its edges
translate together, never split, roll or pass through furniture. Domino identities and count are
constant throughout, with only source-indicated pieces falling; never add fallen dominoes at the
end. A sculpture can be colorful LEGO but preserves connected geometry and hidden modules;
distinguish camera orbit from object rotation. Color mixing follows the source law: use programmed
stage projection for arbitrary/additive color effects and real pigment pools for subtractive
mixing; an overlap region immediately has the correct mixed color while growing. No arbitrary
plus-sign fixtures on lights. Retain labels needed to solve the task as real markings or an
instrument display.
Write image_instruction as a direct edit of the OPENING only, about 150-230 words. Preserve
projected object silhouettes and proportions, all initial positions, scene bounds and task
information. Prefer exact alignment to the supplied image over invented coordinates: do not put
estimated coordinates or unseen block adjacency into either generated instruction. Do not reveal
future answers or markings. The image input is a padded 1280x720
canvas; leave any black margins black and fixed. No montage, extra camera view or captions.
Write video_instruction as a concise direct natural conversion, about 150-260 words, specifying
object mappings, the main source-timed events and actual final state. The abstract VIDEO_0
dictates motion; IMAGE_REF_0 supplies natural appearance. Exactly preserve source projected
dimensions, centers, trajectories, contacts, object identities, occlusions, total duration and
clock. One continuous shot with no invented actions. State the camera requirement explicitly. Do
not repeat long generic prohibitions. Avoid invented measurements. This is an appearance-reference
editing API, not a guarantee of a literal first-frame or pixel-exact motion constraint."""
    if item.get("natural_domain"):
        prompt += (
            "\n\nFROZEN FAMILY DOMAIN: This setting was selected before generation and "
            "must be used for this example. Adapt its physical counterparts to the actual "
            "source objects, never invent a different setting or change task semantics. "
            "Keep all source geometry and reasoning information even when the reference "
            "domain describes only generic object roles. Incorporate its image and video "
            "directives into your instructions. Do not shrink the task to make room for "
            "background props. The source video, not this generic family description, "
            "determines object count, colors, dimensions, events and ending.\n"
            + json.dumps(item["natural_domain"], ensure_ascii=False)
        )
    return prompt


def source_measurements(root: Path, item: dict) -> list[dict]:
    """Bind optional native-frame observations to the same pinned source as the plan."""
    directory = root / "inputs" / item["family"] / item["sample"]
    evidence = []
    for name in ("recovered-geometry.json", "measured-agent-track.json"):
        path = directory / name
        if not path.exists():
            continue
        value = read(path)
        if value.get("source_sha256") not in {
            item.get("source_sha256"), item["padded_sha256"]
        } or not value.get("source_sha256"):
            raise ValueError("Planning measurements must identify the pinned source")
        evidence.append({
            "path": str(path.relative_to(root)),
            "sha256": sha256(path),
            "data": value,
        })
    return evidence


def worker(
    root: Path, stage: str, family: str, number: str, attempt: int, seed: int | None = None
) -> None:
    manifest, item = sample(root, family, number)
    inputs_dir = root / "inputs" / family / number
    video = inputs_dir / "padded.mp4"
    first = inputs_dir / "first-padded.png"
    if sha256(video) != item["padded_sha256"] or sha256(first) != item["first_sha256"]:
        raise ValueError("Pinned input checksum mismatch")
    base = root / stage / family / number
    if seed is not None:
        if stage != "videos" or seed not in manifest.get("seeds", []):
            raise ValueError("Seed must belong to the video's pinned campaign seeds")
        base = base / f"seed-{seed}"
    dest = base / f"attempt-{attempt:02d}"
    dest.mkdir(parents=True, exist_ok=True)
    request = {"store": False, "background": False}
    if stage == "plans":
        snapshot(video, inputs_dir / "qa")
        prompt = planning_prompt(item)
        measured = source_measurements(root, item)
        if measured:
            prompt += (
                "\n\nSOURCE-NATIVE MEASUREMENTS: The following records are bound to this "
                "source's checksum. Use applicable measured frame indices and their FPS-derived "
                "times in the event description and video instruction, including transition "
                "onset and gradual progression. Do not replace an observed gradual change "
                "with an abrupt appearance at a later sampled frame. Honor each measurement's "
                "applicability, abstentions and uncertainty; never infer an unmeasured event.\n"
                + json.dumps(measured, ensure_ascii=False)
            )
            write_json(dest / "source-measurements-used.json", measured)
        analysis_video = media(video, "video")
        if manifest.get("analysis_fps"):
            analysis_video["processing"] = {
                "type": "static", "fps": min(item["stream"]["fps"], manifest["analysis_fps"])
            }
        content = [
            analysis_video,
            media(first, "image"),
            media(inputs_dir / "qa/final.png", "image"),
            media(inputs_dir / "qa/timeline.jpg", "image") | {"mime_type": "image/jpeg"},
            {"type": "text", "text": prompt},
        ]
        request.update(
            model=manifest["analysis_model"],
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": PLAN_SCHEMA,
            },
        )
        kind = "text"
    else:
        planned = latest(root, "plans", family, number)
        if not planned:
            raise ValueError("No completed sample-specific source analysis")
        reviewed_plan = planned / "reviewed-plan.json"
        plan_file = reviewed_plan if reviewed_plan.exists() else planned / "raw.txt"
        plan = read(plan_file)
        write_json(dest / "plan-used.json", plan)
        write_json(
            dest / "plan-provenance.json",
            {
                "path": str(plan_file.relative_to(root)),
                "sha256": sha256(plan_file),
            },
        )
        if stage == "images":
            prompt = plan["image_instruction"]
            geometry_policy = root / "reference-geometry-policy.json"
            if geometry_policy.exists() and read(geometry_policy).get("enabled"):
                from .reference_geometry import source_layout

                layout = source_layout(
                    root / "source" / item["source_prefix"] / "ground_truth.mp4", item
                )
                write_json(dest / "source-layout-used.json", layout)
                if layout.get("source_eligible"):
                    prompt += "\nMeasured native first-frame layout:\n" + layout["correction"]
            aspect, native_layout = image_layout(item)
            target = inputs_dir / "first.png" if native_layout else first
            if native_layout and sha256(target) != item["native_first_sha256"]:
                raise ValueError("Pinned native opening checksum mismatch")
            prompt += (
                "\nFraming requirement: the supplied opening image is the exact edit target. "
                "Preserve every task object's projected center, silhouette, size and initial "
                "visibility. Keep the original composition rather than reframing the subject. "
                "Render instructional overlays as projected marks, preserving only their "
                "source-visible initial state. A tiny selection dot remains a projected dot. "
            )
            if native_layout:
                prompt += (
                    "This input is the original unpadded frame: its entire area is active scene. "
                    "Generate the same aspect ratio without added black bars. Any earlier "
                    "mention of black margins refers to later video padding, not this image."
                )
            correction = dest / "correction.txt"
            if correction.exists():
                prompt += "\nCorrection from reviewed previous attempt: " + correction.read_text()
            content = [media(target, "image"), {"type": "text", "text": prompt}]
            write_json(
                dest / "input-policy.json",
                {
                    "target": str(target.relative_to(root)),
                    "sha256": sha256(target),
                    "aspect_ratio": aspect,
                    "native_layout": native_layout,
                },
            )
            request.update(
                model=manifest["image_model"],
                response_format={
                    "type": "image",
                    "mime_type": "image/jpeg",
                    "image_size": "2K",
                    "aspect_ratio": aspect,
                },
            )
            kind = "image"
        else:
            chosen_file = root / "selections" / family / f"{number}.json"
            chosen = read(chosen_file) if chosen_file.exists() else None
            image_dir = (
                root / chosen["image_attempt"]
                if chosen and stage != "image-reviews"
                else latest(root, "images", family, number)
            )
            if not image_dir:
                raise ValueError("Natural reference pending")
            reference = image_dir / "reference.png"
            if (
                chosen
                and stage != "image-reviews"
                and sha256(reference) != chosen["reference_sha256"]
            ):
                raise ValueError("Selected natural reference changed")
            if stage == "videos":
                if not chosen:
                    raise ValueError("Image review/selection required before video")
                if not item["video_edit_eligible"]:
                    raise ValueError("Source exceeds documented edit duration; no trimming")
                prompt = (
                    "[# Sources <VIDEO_0>@Video1] [# References <IMAGE_REF_0>@Image1]\n"
                    + plan["video_instruction"]
                    + "\nRequired final state, reached on the source clock: "
                    + plan["final_state"]
                    + "\nUse the natural appearance in Image1. "
                    "Keep the full Video1 clock and fixed content rectangle, including "
                    "black margins. One continuous shot; preserve source camera motion "
                    "only. Instructional annotations change at the source times as projected "
                    "marks, without a new hand or fixture entering. No music or narration."
                )
                content = [
                    media(video, "video"),
                    media(reference, "image"),
                    {"type": "text", "text": prompt},
                ]
                request.update(
                    model=manifest["video_model"],
                    response_format={"type": "video", "resolution": "720p", "delivery": "inline"},
                    generation_config={
                        "video_config": {"task": "edit"},
                        "seed": seed if seed is not None else manifest["seed"],
                    },
                )
                kind = "video"
            else:
                content = [
                    {"type": "text", "text": "Source abstract video and opening:"},
                    media(video, "video"),
                    media(first, "image"),
                ]
                if manifest.get("analysis_fps"):
                    content[1]["processing"] = {
                        "type": "static",
                        "fps": min(item["stream"]["fps"], manifest["analysis_fps"]),
                    }
                if stage == "image-reviews":
                    content += [
                        {"type": "text", "text": "Candidate natural OPENING frame:"},
                        media(reference, "image"),
                    ]
                    subject = (
                        "natural opening image; do not penalize it for lacking the later answer"
                    )
                    evidence = {
                        "image_attempt": str(image_dir.relative_to(root)),
                        "reference_sha256": sha256(reference),
                    }
                else:
                    result_dir = latest(root, "videos", family, number)
                    if not result_dir:
                        raise ValueError("No completed video")
                    snapshot(result_dir / "raw.mp4", result_dir / "qa")
                    content += [
                        {
                            "type": "text",
                            "text": "Candidate natural video and its ACTUAL LAST FRAME:",
                        },
                        media(result_dir / "raw.mp4", "video"),
                        media(result_dir / "qa/final.png", "image"),
                    ]
                    subject = (
                        "complete natural video, including intermediate events and actual "
                        "last frame"
                    )
                    evidence = {
                        "video_attempt": str(result_dir.relative_to(root)),
                        "video_sha256": sha256(result_dir / "raw.mp4"),
                    }
                prompt = (
                    f"Critically compare this {subject} to the source. "
                    f"Original task: {item['source_prompt']}\n"
                    f"Intended mapping: {plan['object_mapping']}\nOpening: {plan['opening']}\n"
                    f"Events: {plan['events']}\nEnd: {plan['final_state']}\n"
                    f"Camera: {plan['camera']}\n"
                    "Check actual visible count, geometry, identity, dimensions, "
                    "source-timed motion, contact before collection, source solution, "
                    "textual task information, background details and realism separately. "
                    "Do not accept wrong task behavior because it looks real. Provide "
                    "integer realism/fidelity scores 1-5, usable boolean, "
                    "final_state_matches (for an opening image this means matching the "
                    "source opening), concrete observations and approximate timestamps, "
                    "uncertainties, and a concise targeted correction. These are advisory "
                    "visual judgments, not measured pixel-accuracy; say when something "
                    "cannot be determined."
                )
                content.append({"type": "text", "text": prompt})
                request.update(
                    model=manifest["analysis_model"],
                    response_format={
                        "type": "text",
                        "mime_type": "application/json",
                        "schema": REVIEW_SCHEMA,
                    },
                )
                write_json(dest / "evidence.json", evidence)
                kind = "text"
    (dest / "prompt.txt").write_text(prompt)
    request["input"] = [{"type": "user_input", "content": content}]
    try:
        generate(request, dest, kind, root / "ledger.json", manifest["reservation_ceiling_usd"])
    except Exception as exc:
        message = str(exc)
        try:
            message = message.replace(api_key(), "[REDACTED]")
        except (OSError, RuntimeError):
            pass
        write_json(
            dest / "worker-error.json",
            {
                "phase": "provider request or artifact retrieval",
                "error": message,
                "exception": type(exc).__name__,
                "automatic_retry": False,
            },
        )
        response_path = dest / "response.json"
        if response_path.exists():
            response = read(response_path)
            if response.get("status") == "received":
                response["status"] = "provider_response_without_usable_artifact"
                response["error"] = message
                write_json(response_path, response)
        raise
    if stage == "images":
        im = Image.open(dest / "raw.jpg").convert("RGB")
        policy = read(dest / "input-policy.json")
        ratio_w, ratio_h = map(int, policy["aspect_ratio"].split(":"))
        if abs((im.width / im.height) / (ratio_w / ratio_h) - 1) > 0.01:
            raise ValueError("Unexpected reference aspect ratio")
        if policy["native_layout"]:
            pad_image(dest / "raw.jpg", dest / "reference.png", item["box"])
        else:
            im.resize((1280, 720), Image.Resampling.LANCZOS).save(dest / "reference.png")
        write_json(
            dest / "normalization.json",
            {
                "original_size": list(im.size),
                "canvas_size": [1280, 720],
                "crop": False,
                "reference_sha256": sha256(dest / "reference.png"),
            },
        )
    elif stage == "plans":
        try:
            plan = read(dest / "raw.txt")
            if any(not isinstance(plan.get(k), str) or not plan[k].strip() for k in PLAN_FIELDS):
                raise ValueError("Incomplete plan")
        except (ValueError, KeyError, TypeError) as exc:
            write_json(dest / "validation-error.json", {"error": str(exc), "stage": stage})
            raise
    elif stage == "videos":
        snapshot(dest / "raw.mp4", dest / "qa")
    else:
        try:
            review = read(dest / "raw.txt")
            if not (1 <= review["realism"] <= 5 and 1 <= review["fidelity"] <= 5):
                raise ValueError("Review score outside 1-5")
            if not isinstance(review["usable"], bool):
                raise ValueError("Review usability must be boolean")
        except (ValueError, KeyError, TypeError) as exc:
            write_json(dest / "validation-error.json", {"error": str(exc), "stage": stage})
            raise
    print(
        json.dumps(
            {
                "stage": stage,
                "family": family,
                "sample": number,
                "attempt": attempt,
                "status": "completed",
            }
        ),
        flush=True,
    )


def run_stage(
    root: Path,
    stage: str,
    families: list[str] | None,
    numbers: list[str] | None,
    attempt: int,
    workers: int,
):
    manifest = read(root / "manifest.json")
    jobs = [
        s
        for s in manifest["samples"]
        if (not families or s["family"] in families) and (not numbers or s["sample"] in numbers)
    ]

    def execute(item):
        family, number = item["family"], item["sample"]
        done = latest(root, stage, family, number)
        if done and int(done.name.split("-")[-1]) >= attempt:
            return {"family": family, "sample": number, "status": "already_completed"}
        response = root / stage / family / number / f"attempt-{attempt:02d}" / "response.json"
        if response.exists():
            return {"family": family, "sample": number, "status": "prior_attempt_needs_review"}
        command = [
            sys.executable,
            "-m",
            "scripts.natural_omni.benchmark_pipeline",
            "worker",
            "--root",
            str(root),
            "--stage",
            stage,
            "--family",
            family,
            "--sample",
            number,
            "--attempt",
            str(attempt),
        ]
        code = bounded_run(command, 420 if stage == "videos" else 300, response)
        return {
            "family": family,
            "sample": number,
            "exit_code": code,
            "response": str(response.relative_to(root)),
        }

    results = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for future in as_completed([pool.submit(execute, item) for item in jobs]):
            results.append(future.result())
            write_json(root / f"{stage}-attempt-{attempt:02d}-batch.json", results)
            print(json.dumps(results[-1]), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["worker", "run"])
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--stage", choices=STAGES, required=True)
    parser.add_argument("--family")
    parser.add_argument("--sample")
    parser.add_argument("--families", nargs="+")
    parser.add_argument("--samples", nargs="+")
    parser.add_argument("--attempt", type=int, default=1)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--workers", type=int, choices=[1, 2, 3, 4], default=2)
    args = parser.parse_args()
    if args.command == "worker":
        worker(args.root, args.stage, args.family, args.sample, args.attempt, args.seed)
    else:
        if args.seed is not None:
            parser.error("Use campaign run or worker for seeded videos")
        run_stage(args.root, args.stage, args.families, args.samples, args.attempt, args.workers)


if __name__ == "__main__":
    main()
