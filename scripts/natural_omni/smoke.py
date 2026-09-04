"""Prepare and execute the five-family, Google-only natural-transfer smoke.

Run from the repo root with ``python -m scripts.natural_omni.smoke --help``.
All generations are diagnostic candidates until reviewed; no benchmark is mutated.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path
from typing import Any

from PIL import Image

from .client import generate, image_request, sha256, video_request, write_json

SELECTIONS = {
    "G-12": (
        "solar_farm",
        "Solar-farm collection",
        "a real outdoor solar-panel array with service lanes, one small maintenance robot, "
        "three colored inspection markers, and its docking pad",
    ),
    "O-15": (
        "billiards_table",
        "Billiard-ball bounces",
        "a real pocketless billiards table with green wool felt, wooden rails and one green ball",
    ),
    "O-17": (
        "watercolour_paper",
        "Watercolour mixing",
        "two circular wet watercolor pigment pools on textured watercolor paper on a wood desk",
    ),
    "O-18": (
        "aquarium_tank",
        "Optical refraction",
        "a real transparent aquarium optics experiment on a wooden laboratory bench, "
        "with a thin visible laser ray and one horizontal optical interface",
    ),
    "O-39": (
        "corn_maze",
        "Corn-maze navigation",
        "an overhead photograph of a real corn maze with compacted dirt corridors, "
        "a small quad bike at the start, and a goal marker",
    ),
}

PROTECTION = {
    "G-12": "Preserve the 10-by-10 cell layout, start and docking cells, all three marker "
    "positions and colors, the robot route, and the individual collection/disappearance times.",
    "O-15": "Keep one green ball with the source's projected center and radius. Preserve every "
    "bounce, rail contact, speed change and stopping location. Keep the initial direction "
    "cue meaningful; introduce no extra balls or pockets.",
    "O-17": "Keep both original pigment colors and circular footprints, their translation and "
    "merging schedule, and the exact resulting color and position shown in the video. "
    "This is a calibrated color demonstration; do not substitute a different mixing law.",
    "O-18": "Preserve the thin incident ray, its entry point, the horizontal interface and "
    "the refracted ray's angle, extent and growth timing. Keep the small angle annotation "
    "readable and unchanged. Do not erase the ray or invent extra optical paths.",
    "O-39": "Preserve every wall and corridor in the 15-by-15 maze, the start and goal cells, "
    "the entire agent route and visited-route trace. No crossing walls or changing topology.",
}

INITIAL = {
    "G-12": "Keep the exact 10-by-10 layout and all initial occupied cells: the robot on the "
    "green start, the red destination and three individually colored inspection markers.",
    "O-15": "Preserve the exact initial ball center, projected radius, green color, enclosing "
    "play boundary and direction cue. A small direction arrow is an intentional measurement "
    "overlay; keep its orientation. Do not insert a cue stick that changes that direction.",
    "O-17": "Keep exactly two pigment circles at the identical centers and diameters, matching "
    "their original colors. Do not add a mixed pool or indicate the later result.",
    "O-18": "Keep the incident ray's endpoints, angle and interface position unchanged, including "
    "its visible measurement annotation. Do not draw the future refracted ray.",
    "O-39": "Map black wall cells to corn rows and open cells to dirt corridors, preserving "
    "every boundary of the exact 15-by-15 maze. Preserve start/goal locations and their "
    "green/red distinction. Place one small quad bike at the start; show no solved route.",
}


def run(command: list[str]) -> None:
    """Run a media command without shell interpolation."""
    subprocess.run(command, check=True)


def probe(path: Path) -> dict[str, Any]:
    """Read native stream geometry, timing, codec and frame count."""
    raw = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_streams",
                "-show_format",
                "-of",
                "json",
                str(path),
            ],
            text=True,
        )
    )
    stream = raw["streams"][0]
    return {
        "width": int(stream["width"]),
        "height": int(stream["height"]),
        "fps": float(Fraction(stream["avg_frame_rate"])),
        "duration": float(stream.get("duration", raw["format"]["duration"])),
        "frames": int(stream["nb_frames"]) if stream.get("nb_frames", "").isdigit() else None,
        "codec": stream["codec_name"],
        "pixel_format": stream.get("pix_fmt"),
    }


def first_frame(video: Path, destination: Path) -> None:
    """Decode frame zero, keeping the video as the source of truth."""
    run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-frames:v", "1", str(destination)])


def fit_box(width: int, height: int) -> dict[str, int]:
    """Fit inside a 1280x720 canvas without cropping, with H.264-compatible dimensions."""
    factor = min(1280 / width, 720 / height)
    w, h = int(width * factor) // 2 * 2, int(height * factor) // 2 * 2
    if min(w, h) < 2:
        raise ValueError("Invalid input dimensions")
    return {
        "x": (1280 - w) // 2,
        "y": (720 - h) // 2,
        "width": w,
        "height": h,
        "canvas_width": 1280,
        "canvas_height": 720,
        "source_width": width,
        "source_height": height,
    }


def pad_video(source: Path, destination: Path, box: dict[str, int]) -> None:
    """Apply only the spatial transform; leave the source presentation clock unchanged."""
    vf = (
        f"scale={box['width']}:{box['height']}:flags=lanczos,"
        f"pad=1280:720:{box['x']}:{box['y']}:black"
    )
    run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(source),
            "-an",
            "-vf",
            vf,
            "-fps_mode",
            "passthrough",
            "-c:v",
            "libx264",
            "-crf",
            "17",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(destination),
        ]
    )


def pad_image(source: Path, destination: Path, box: dict[str, int]) -> None:
    """Use the same content rectangle for the edited image and its source video."""
    im = Image.open(source).convert("RGB")
    expected = box["source_width"] / box["source_height"]
    if abs(im.width / im.height - expected) > 0.01:
        raise ValueError("Edited image changed the source aspect ratio")
    canvas = Image.new("RGB", (1280, 720))
    canvas.paste(
        im.resize((box["width"], box["height"]), Image.Resampling.LANCZOS), (box["x"], box["y"])
    )
    canvas.save(destination)


def prepare(root: Path, assets: Path) -> dict[str, Any]:
    """Pin identical latent-state items and prepare both source domains."""
    manifest = {
        "families": [],
        "scope": "Five established diagnostic smoke families, not bench yield",
        "reference_design": "Separate source-aligned image edits for A and C; C0 omits C's image",
        "image_model": "gemini-3-pro-image",
        "video_model": "gemini-omni-1.1-flash",
    }
    for family, (variant, label, scene) in SELECTIONS.items():
        abstract = assets / "theme-smoke/probe-v2" / family / "00/abstract"
        natural = assets / "natural-realism-gallery" / family / "00/variants" / variant
        natural_video = natural / "arm_c.mp4"
        natural_kind = "Arm C composite"
        if family == "O-39":
            natural = root / "cache/o39-armc"
            natural_video = natural / "ground_truth.mp4"
            natural_kind = "Arm C historical paired reference, retrieved from cluster"
        ameta = json.loads((abstract / "metadata.json").read_text())
        cmeta = json.loads((natural / "metadata.json").read_text())
        if not ameta.get("param_hash") or ameta["param_hash"] != cmeta.get("param_hash"):
            raise ValueError(f"Latent-state hash mismatch for {family}")
        if ameta["parameters"] != cmeta["parameters"]:
            raise ValueError(f"Parameter mismatch for {family}")
        dest = root / "inputs" / family
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(abstract / "metadata.json", dest / "metadata.json")
        shutil.copy2(natural / "render_manifest.json", dest / "render_manifest.json")
        shutil.copy2(abstract / "prompt.txt", dest / "original_prompt.txt")
        info = {
            "family": family,
            "variant": variant,
            "label": label,
            "scene": scene,
            "parameter_hash": ameta["param_hash"],
            "natural_source_kind": natural_kind,
            "sources": {},
        }
        for arm, source in [("A", abstract / "ground_truth.mp4"), ("C", natural_video)]:
            directory = dest / arm
            directory.mkdir(exist_ok=True)
            copy = directory / "source.mp4"
            shutil.copy2(source, copy)
            facts = probe(copy)
            if not 3 <= facts["duration"] <= 10:
                raise ValueError(f"{family}/{arm}: unsupported full duration {facts['duration']}")
            box = fit_box(facts["width"], facts["height"])
            first_frame(copy, directory / "first.png")
            pad_video(copy, directory / "padded.mp4", box)
            info["sources"][arm] = {
                "original_path": str(source),
                "sha256": sha256(source),
                "stream": facts,
                "box": box,
            }
        manifest["families"].append(info)
    write_json(root / "manifest.json", manifest)
    return manifest


def image_prompt(item: dict[str, Any], arm: str) -> str:
    """Describe a coherent initial scene with source-specific spatial authority."""
    text = (
        f"Edit Image1 into a coherent photorealistic natural scene: {item['scene']}. "
        "Image1 is the sole authority for geometry, camera view and initial object positions. "
        "Keep the same framing, proportions and projected object footprints. "
        f"{INITIAL[item['family']]} "
        "Use consistent natural materials, illumination and contact shadows across the whole "
        "scene. Keep task marks that communicate initial conditions. Add no people, "
        "occluders, objects or future-action clues. Output only the edited image."
    )
    if arm == "A":
        text += (
            " Image2 shows an existing natural variant of the same item. Use it for material "
            "and scene coherence only; do not copy its different framing or object positions."
        )
    else:
        text += (
            " Improve the source's photographic realism and unify its composited objects "
            "with the environment; preserve its initial arrangement exactly."
        )
    return text


def video_prompt(item: dict[str, Any], duration: float, reference: bool) -> str:
    """Ask for an appearance edit while preserving the entire source sequence."""
    ref = (
        "Use Image1 as the appearance reference and desired opening composition. "
        "It depicts this source's initial state; propagate those appearances through the clip. "
        if reference
        else ""
    )
    return (
        f"Edit Video1 into photorealistic footage of {item['scene']}. {ref}"
        "Video1 is the authoritative source for all motion, object counts, spatial layout, "
        "camera behavior and timing. Improve materials and lighting without reimagining events. "
        f"{PROTECTION[item['family']]} "
        f"Keep the complete {duration:.6g}-second sequence, every intermediate event and the "
        "same final state. One continuous fixed-camera shot. No zoom, pan, cuts, extra action "
        "or extra objects. Keep the central content rectangle and its black side bars fixed. "
        "Do not extend the clip. No music or dialogue."
    )


def make_images(
    root: Path, families: list[str], arms: list[str], attempt: int, correction: str = ""
) -> None:
    """Generate requested still candidates; acceptance is explicitly recorded after review."""
    manifest = json.loads((root / "manifest.json").read_text())
    for item in manifest["families"]:
        f = item["family"]
        if f not in families:
            continue
        for arm in arms:
            source = root / "inputs" / f / arm / "first.png"
            style = root / "inputs" / f / "C/first.png" if arm == "A" else None
            prompt = image_prompt(item, arm)
            if correction:
                prompt += " Correction constraints: " + correction
            request = image_request(source, style, prompt)
            dest = root / "images" / f / arm / f"attempt-{attempt:02d}"
            print(f"IMAGE {f}/{arm} attempt {attempt}", flush=True)
            record = generate(request, dest, "image", root / "ledger.json")
            Image.open(dest / "raw.jpg").convert("RGB").save(dest / "image.png")
            print(f"IMAGE DONE {f}/{arm}: {record['elapsed_s']}s", flush=True)


def make_videos(root: Path, families: list[str], arms: list[str], attempt: int) -> None:
    """Generate candidates only from references that have a recorded review decision."""
    manifest = json.loads((root / "manifest.json").read_text())
    approved = json.loads((root / "reference_review.json").read_text())
    for item in manifest["families"]:
        f = item["family"]
        if f not in families:
            continue
        for arm in arms:
            source_arm = "A" if arm == "A" else "C"
            info = item["sources"][source_arm]
            ref = None
            dest = root / "videos" / f / arm / f"attempt-{attempt:02d}"
            dest.mkdir(parents=True, exist_ok=True)
            if arm != "C0":
                review = approved[f][source_arm]
                if review["decision"] not in {"accepted_for_smoke", "diagnostic_only"}:
                    raise ValueError(f"Reference not reviewed for {f}/{arm}")
                original = root / review["path"]
                if sha256(original) != review["sha256"]:
                    raise ValueError(f"Reviewed reference changed for {f}/{arm}")
                ref = dest / "reference_padded.png"
                pad_image(original, ref, info["box"])
                write_json(dest / "reference_review.json", review)
            duration = info["stream"]["duration"]
            request = video_request(
                root / "inputs" / f / source_arm / "padded.mp4",
                ref,
                video_prompt(item, duration, arm != "C0"),
                duration,
            )
            print(f"VIDEO {f}/{arm} attempt {attempt}", flush=True)
            record = generate(request, dest, "video", root / "ledger.json")
            write_json(dest / "stream.json", probe(dest / "raw.mp4"))
            print(f"VIDEO DONE {f}/{arm}: {record['elapsed_s']}s", flush=True)


def main() -> None:
    """CLI for separately resumable preparation and billed generation stages."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["prepare", "images", "videos"])
    parser.add_argument("--root", type=Path, default=Path("outputs/natural-omni-smoke"))
    parser.add_argument("--assets", type=Path, default=Path("../vbvr-realignment/outputs"))
    parser.add_argument("--families", nargs="+", choices=list(SELECTIONS), default=list(SELECTIONS))
    parser.add_argument("--arms", nargs="+", choices=["A", "C", "C0"], default=None)
    parser.add_argument("--attempt", type=int, default=1)
    parser.add_argument("--correction", default="", help="Additional constraints for a still retry")
    args = parser.parse_args()
    root = args.root.resolve()
    if args.stage == "prepare":
        manifest = prepare(root, args.assets.resolve())
        print(
            json.dumps(
                {
                    i["family"]: {a: s["stream"] for a, s in i["sources"].items()}
                    for i in manifest["families"]
                },
                indent=2,
            )
        )
    elif args.stage == "images":
        arms = args.arms or ["A", "C"]
        if "C0" in arms:
            parser.error("C0 has no image reference")
        make_images(root, args.families, arms, args.attempt, args.correction)
    else:
        make_videos(root, args.families, args.arms or ["A", "C", "C0"], args.attempt)


if __name__ == "__main__":
    main()
