"""Google-only natural-frame + full-video edits for five new families and 25 settings."""

from __future__ import annotations

import argparse
import ast
import json
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from PIL import Image, ImageDraw

from .bounded import run as bounded_run
from .client import VIDEO_MODEL, generate, image_request, media, sha256, write_json
from .smoke import first_frame, fit_box, pad_image, pad_video, probe

REPO = Path(__file__).resolve().parents[2]
DEFAULT_ROOT = REPO / "outputs/natural-omni-new-families-v1"
HISTORICAL = Path("/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/natural-vace-50")
CATALOG = Path(
    "/Users/kuntalkokate/svcl-projects/vbvr-natural-frontier/scripts/themes/prepare_vace_a14b_50.py"
)
FAMILIES = ["G-21", "O-24", "O-45", "O-55", "O-62"]

OPENING = {
    "G-21": "Exactly three objects: yellow round object centered at (0.29,0.50), "
    "mint-green triangular object at (0.50,0.50), yellow square object at "
    "(0.71,0.50). Each silhouette is about0.10 of the source width. "
    "The opaque rectangular screen occupies x=0.10..0.90, y=0.03..0.275. "
    "It starts entirely above the objects. Keep its straight edges and fixed height.",
    "O-24": "Exactly eight upright blue numbered pieces, 1 through8, on the same baseline. "
    "In the original800x400 scene, their horizontal centers are "
    "80,125,225,262,298,343,388,423 pixels; tops at y=250 and bases at y=320. "
    "Each piece is about16 pixels wide and70 pixels tall. The gap between "
    "pieces2 and3 is much larger than between1 and2. Do not distribute the "
    "pieces evenly or center the row differently. Remove floating progress "
    "captions, the yellow question badge and measuring overlays; retain the "
    "small piece numbers. Keep the narrow black top/bottom margins in Image1 black.",
    "O-45": "One horizontal row at y=0.50. Five colored circles centered at "
    "x=0.125,0.275,0.425,0.575,0.725, then a black question mark at x=0.875. "
    "The circle diameter is0.08 of the square width. Order is exactly "
    "green, orange, blue, red, green, question mark. There is no orange "
    "answer circle behind the question mark initially. No extra token.",
    "O-55": "Preserve the exact eight-cube connected sculpture, cube adjacency, "
    "visible edges, silhouette and projected footprint in Image1. Replace "
    "the translucent lavender diagram material with the specified real "
    "material. Keep the initial camera at338degrees azimuth and23degrees "
    "elevation. Do not simplify it into a generic stair or add blocks. "
    "Any supporting table or plinth stays below the existing sculpture footprint.",
    "O-62": "Exactly one red circular test object, center(x=0.50,y=0.5294), "
    "diameter0.08 of the portrait frame width. Keep a physical height scale "
    "on the left with labels5m,10m,15m at the original heights and the blue "
    "down arrow labeled g=8.3 at upper right. Preserve the tall portrait "
    "composition. The lower dark band represents a shadowed continuation "
    "of the vertical test shaft, not a platform that stops or bounces the object.",
}

ACTION = {
    "G-21": "Duration4.0s. Hold the opening through0.5s. Then the single opaque "
    "rectangular screen translates straight downward at the source speed "
    "without tilting, stretching or becoming transparent. It passes in "
    "front of the stationary objects, fully hides them around1.4–1.7s, "
    "and reveals those same objects in their original places as its top "
    "edge passes below them. The screen exits below the frame around3.4s. "
    "End with all three unchanged objects visible and no screen visible. "
    "This is a translating finite panel, including for curtain/shutter "
    "settings: do not roll it up, stop it at the floor or leave it covering the objects.",
    "O-24": "Duration6.6s. All eight pieces initially stand upright. At1.0s "
    "piece1 begins falling right; piece2 follows around1.4s. Match their "
    "source pivots, rotation direction and intermediate angles. Only "
    "these first two pieces fall, coming to rest around2.0s. The large "
    "gap from2 to3 prevents further propagation. Pieces3–8 remain "
    "upright and stationary throughout, including the final4.6s. "
    "The first two reveal red status faces as in the source; the six "
    "standing pieces remain blue. End with exactly two fallen pieces "
    "and six upright pieces in their original places. No hand enters, "
    "no domino jumps, and the chain never crosses the gap.",
    "O-45": "Duration2.5s. The first five tokens never move or change color. "
    "Only the sixth position changes: initially a question mark with "
    "no answer circle, then the same-sized orange answer gradually "
    "appears as the question mark fades, following the source transition "
    "from about0.5s to1.9s. Hold the completed row to the end: "
    "green, orange, blue, red, green, orange, with no question mark. "
    "Render the answer reveal as a controlled color/projection display "
    "at that fixed position. Do not swap or slide the existing tokens, "
    "insert a hand, or give a different answer.",
    "O-55": "Duration3.5s. The eight connected cubes remain perfectly rigid "
    "and stationary relative to their support. Reproduce the source "
    "camera motion: the initial short hold, then the same smooth "
    "horizontal180degree orbit from338degrees azimuth to158degrees, "
    "then the final hold. Elevation remains23degrees. Match the source "
    "viewpoint at every time, including which cubes occlude others. "
    "End at the exact opposite view shown by the last source frame. "
    "Do not rotate individual cubes, change their count or adjacency, "
    "turn the object instead of orbiting the camera, zoom or recenter it.",
    "O-62": "Duration3.0s. Follow the source red center at every frame: start "
    "at12.7m, rise slowly with initial upward velocity4.9m/s, reach "
    "the apex around0.59s, then descend with increasing speed under "
    "the stated effective acceleration8.3m/s². The horizontal center "
    "and diameter stay fixed. In source-image coordinates the center "
    "is approximately(300,423) at0s, (300,392) at0.6s, "
    "(301,746) at2.4s; it becomes partially clipped at the bottom "
    "at2.533s and is entirely outside the image from2.6s through3.0s. "
    "The final picture contains no visible red object. It continues "
    "below the camera window; no bounce, landing, pause, upward return "
    "or object duplication. Preserve the calibrated scale and gravity label.",
}


def load(root: Path):
    return json.loads((root / "manifest.json").read_text())


def prepare(root: Path):
    if (root / "manifest.json").exists():
        raise ValueError("Prepared run already exists; do not overwrite it.")
    catalog = next(
        ast.literal_eval(n.value)
        for n in ast.parse(CATALOG.read_text()).body
        if isinstance(n, ast.AnnAssign) and getattr(n.target, "id", None) == "FAMILIES"
    )
    historical = json.loads((REPO / "docs/natural-vace-50-exact-prompts.json").read_text())
    manifest = {
        "scope": "Five new families x five natural settings, Google-only API generation.",
        "excluded_families": ["G-12", "O-15", "O-17", "O-18", "O-39"],
        "variant_interpretation": "Five natural settings per family; identical abstract source.",
        "image_model": "gemini-3-pro-image",
        "video_model": VIDEO_MODEL,
        "seed": 202,
        "reservation_ceiling_usd": 125,
        "reservation_note": "Internal request allowance, not measured provider billing.",
        "steps": [
            "Inspect the complete original abstract source and extract event/endpoint constraints.",
            "Edit its first frame into five natural settings with Google; historical VACE stills "
            "supply material/style context only. Source image controls geometry.",
            "Review each generated opening for object count, centers, sizes and initial state.",
            "Send each reviewed natural IMAGE_REF_0 with the same full abstract VIDEO_0 "
            "to Google Omni edit mode, using explicit action and final-state instructions.",
            "Decode and inspect outputs; archive attempts, exact prompts and review notes.",
        ],
        "families": [],
    }
    for family in FAMILIES:
        folder = root / "inputs" / family
        folder.mkdir(parents=True, exist_ok=True)
        original = HISTORICAL / "source" / family / "ground_truth.mp4"
        source = folder / "source.mp4"
        shutil.copy2(original, source)
        stream = probe(source)
        box = fit_box(stream["width"], stream["height"])
        pad_video(source, folder / "padded.mp4", box)
        padded_stream = probe(folder / "padded.mp4")
        assert stream["frames"] == padded_stream["frames"]
        assert abs(stream["duration"] - padded_stream["duration"]) < 0.001
        first_frame(source, folder / "first.png")
        first_frame(folder / "padded.mp4", folder / "first-padded.png")
        if family == "O-24":
            target = folder / "first-padded.png"
            image_box = fit_box(1280, 720)
            aspect = "16:9"
        else:
            target = folder / "first.png"
            image_box = box
            aspect = "3:4" if family == "O-62" else "1:1"
        item = {
            "family": family,
            "task": catalog[family]["task"],
            "source": {
                "original_path": str(original),
                "sha256": sha256(source),
                "stream": stream,
                "box": box,
            },
            "padded_sha256": sha256(folder / "padded.mp4"),
            "source_trimmed": False,
            "source_retimed": False,
            "image_target": str(target.relative_to(root)),
            "image_target_sha256": sha256(target),
            "image_aspect": aspect,
            "image_box": image_box,
            "opening_constraints": OPENING[family],
            "action_constraints": ACTION[family],
            "variants": [],
        }
        for variant, scene in catalog[family]["variants"].items():
            old = next(
                i for i in historical["items"] if i["family"] == family and i["variant"] == variant
            )
            assert old["abstract_video_sha256"] == sha256(source)
            style = folder / f"{variant}-historical-style.png"
            shutil.copy2(HISTORICAL / "references" / family / f"{variant}.png", style)
            assert sha256(style) == old["reference_sha256"]
            prompts = root / "prompts" / family / variant
            prompts.mkdir(parents=True, exist_ok=True)
            extra = ""
            if family == "O-62":
                extra = (
                    " Use the natural setting as a controlled vertical-motion experiment. "
                    "For balloon/weight variants, maintain the same compact round red "
                    "silhouette and no string, basket or extra moving payload."
                )
            image_prompt = (
                "Use case: photorealistic-natural. Edit Image1 into one coherent photograph of "
                + scene
                + ". Image1 is the abstract opening and controls all geometry and "
                "initial task state. Image2 is a historical natural-style reference only: "
                "use its materials and lighting, never its framing or altered object geometry.\n\n"
                + OPENING[family]
                + extra
                + "\n\n"
                "Keep every task-object center, projected size, count, color identity and "
                "camera framing exactly aligned with Image1. Make materials photographic: "
                "real surface texture, consistent natural lighting, small contact shadows "
                "and a coherent environment. Add environmental detail only outside the "
                "task area. This is the first frame only: do not show any future action "
                "or completed solution. No people, extra task objects, logo or watermark."
            )
            video_prompt = (
                "[# Sources <VIDEO_0>@Video1] [# References <IMAGE_REF_0>@Image1]\n"
                "Edit the full abstract Video1 into the photographed setting in Image1: "
                + scene
                + ". Use Image1 for the complete natural appearance, opening "
                "arrangement and materials. Video1 controls every object center, dimension, "
                "trajectory, event time, occlusion and final state. Replace each abstract "
                "object with its counterpart in Image1; never add a second copy.\n\n"
                + ACTION[family]
                + "\n\n"
                "Keep Image1's natural materials and object design consistent through the "
                "entire clip. Exactly follow intermediate source positions and dimensions, "
                "not only the endpoints. Preserve the complete original duration and "
                "source clock, with no speed change. Keep the input content rectangle "
                "and black margins fixed. One continuous unbroken shot, no scene cuts, "
                "new objects, added narration or music. "
                + (
                    "Only the source-prescribed camera orbit is allowed."
                    if family == "O-55"
                    else "Camera, framing and background remain fixed."
                )
            )
            if family == "O-24":
                video_prompt += (
                    " Omit floating progress captions, question badge and measuring "
                    "overlays; preserve the small numbers on the physical pieces."
                )
            (prompts / "image.txt").write_text(image_prompt)
            (prompts / "video.txt").write_text(video_prompt)
            write_json(prompts / "historical-vace.json", old)
            item["variants"].append(
                {
                    "variant": variant,
                    "scene": scene,
                    "style": str(style.relative_to(root)),
                    "style_sha256": sha256(style),
                }
            )
        manifest["families"].append(item)
    write_json(root / "manifest.json", manifest)
    print("PREPARED", len(FAMILIES), "families,25 variants", flush=True)


def worker(root: Path, stage: str, family: str, variant: str, attempt: int):
    manifest = load(root)
    item = next(i for i in manifest["families"] if i["family"] == family)
    setting = next(v for v in item["variants"] if v["variant"] == variant)
    directory = root / stage / family / variant / f"attempt-{attempt:02d}"
    prompt_dir = root / "prompts" / family / variant
    prompt_kind = "image" if stage == "images" else "video"
    prompt_file = prompt_dir / f"{prompt_kind}-attempt-{attempt:02d}.txt"
    if not prompt_file.exists():
        prompt_file = prompt_dir / f"{prompt_kind}.txt"
    prompt = prompt_file.read_text()
    if stage == "images":
        target = root / item["image_target"]
        style = root / setting["style"]
        assert sha256(target) == item["image_target_sha256"]
        assert sha256(style) == setting["style_sha256"]
        policy_file = prompt_dir / f"image-attempt-{attempt:02d}-inputs.json"
        if policy_file.exists():
            policy = json.loads(policy_file.read_text())
            if policy.get("target_path"):
                target = root / policy["target_path"]
                assert sha256(target) == policy["target_sha256"]
            if policy.get("style") is False:
                style = None
        request = image_request(target, style, prompt)
        if policy_file.exists():
            for additional in policy.get("additional_images", []):
                extra_path = root / additional["path"]
                assert sha256(extra_path) == additional["sha256"]
                request["input"].insert(-1, media(extra_path, "image"))
        request["response_format"]["aspect_ratio"] = item["image_aspect"]
        request["model"] = manifest["image_model"]
        saved = directory / "request.json"
        if saved.exists():
            # Preserve the chosen model when resuming after a batch model revision.
            request["model"] = json.loads(saved.read_text())["model"]
    else:
        selected = json.loads((root / "reference-review" / family / f"{variant}.json").read_text())
        if selected["decision"] != "accepted_for_diagnostic_video":
            raise ValueError("Reference not reviewed for video")
        reference = root / selected["path"]
        source = root / "inputs" / family / "padded.mp4"
        assert sha256(reference) == selected["sha256"] and sha256(source) == item["padded_sha256"]
        # The old pilot helper imposed a local3s floor; current edit docs specify only
        # a10s upload maximum. O-45 uses its original2.5s clip without extension/retiming.
        assert 0 < item["source"]["stream"]["duration"] <= 10
        request = {
            "model": manifest["video_model"],
            "input": [
                media(source, "video"),
                media(reference, "image"),
                {"type": "text", "text": prompt},
            ],
            "response_format": {"type": "video", "resolution": "720p", "delivery": "inline"},
            "generation_config": {"video_config": {"task": "edit"}, "seed": manifest["seed"]},
        }
    request["store"] = False
    request["background"] = False
    request["input"] = [{"type": "user_input", "content": request["input"]}]
    generate(
        request,
        directory,
        "image" if stage == "images" else "video",
        root / "ledger.json",
        manifest["reservation_ceiling_usd"],
    )
    if stage == "images":
        im = Image.open(directory / "raw.jpg").convert("RGB")
        im.save(directory / "image.png")
        if family == "O-24":
            # Google quantizes16:9 output to e.g.2752x1536; normalize that <=1%
            # aspect difference to the declared full1280x720 input canvas.
            aspect_error = abs((im.width / im.height) / (1280 / 720) - 1)
            if aspect_error > 0.01:
                raise ValueError("Image aspect differs beyond model resolution quantization")
            im.resize((1280, 720), Image.Resampling.LANCZOS).save(
                directory / "reference-padded.png"
            )
            write_json(
                directory / "normalization.json",
                {
                    "original_size": list(im.size),
                    "canvas_size": [1280, 720],
                    "relative_aspect_error": aspect_error,
                    "crop": False,
                    "operation": "Normalize model resolution quantization to source canvas",
                },
            )
        else:
            pad_image(
                directory / "image.png", directory / "reference-padded.png", item["image_box"]
            )
    else:
        write_json(directory / "stream.json", probe(directory / "raw.mp4"))
    print("DONE", stage, family, variant, attempt, flush=True)


def run_stage(
    root: Path,
    stage: str,
    families: list[str],
    attempt: int,
    workers: int,
    only_missing: bool = False,
    variants: list[str] | None = None,
):
    manifest = load(root)
    jobs = [
        (i["family"], v["variant"])
        for i in manifest["families"]
        if i["family"] in families
        for v in i["variants"]
        if variants is None or v["variant"] in variants
    ]

    def execute(job):
        family, variant = job
        if only_missing:
            for saved in (root / stage / family / variant).glob("*/response.json"):
                record = json.loads(saved.read_text())
                artifact = saved.with_name(
                    "reference-padded.png" if stage == "images" else "raw.mp4"
                )
                if record.get("status") == "completed" and artifact.exists():
                    return {"family": family, "variant": variant, "status": "already_completed"}
        if (
            stage == "videos"
            and not (root / "reference-review" / family / f"{variant}.json").exists()
        ):
            return {"family": family, "variant": variant, "status": "reference_review_pending"}
        response = root / stage / family / variant / f"attempt-{attempt:02d}" / "response.json"
        command = [
            sys.executable,
            "-m",
            "scripts.natural_omni.new_families",
            "worker",
            "--root",
            str(root),
            "--stage",
            stage,
            "--family",
            family,
            "--variant",
            variant,
            "--attempt",
            str(attempt),
        ]
        code = bounded_run(command, 300 if stage == "images" else 420, response)
        return {
            "family": family,
            "variant": variant,
            "exit_code": code,
            "response": str(response.relative_to(root)),
        }

    results = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(execute, job) for job in jobs]
        for future in as_completed(futures):
            result = future.result()
            results.append(result)
            write_json(root / f"{stage}-attempt-{attempt:02d}-batch.json", results)
            if stage == "videos" and result.get("exit_code") == 0:
                from .new_family_report import inspect, report

                inspect(root, result["family"], result["variant"], attempt)
                report(root)
            print(json.dumps(result), flush=True)


def sheet(root: Path, stage: str, family: str, attempt: int):
    manifest = load(root)
    item = next(i for i in manifest["families"] if i["family"] == family)
    canvas = Image.new("RGB", (5 * 400, 440), "#eeeeea")
    draw = ImageDraw.Draw(canvas)
    for col, setting in enumerate(item["variants"]):
        variant = setting["variant"]
        directory = root / stage / family / variant / f"attempt-{attempt:02d}"
        file = directory / ("image.png" if stage == "images" else "raw.mp4")
        draw.text((col * 400 + 8, 8), variant, fill="black")
        if file.exists() and stage == "images":
            im = Image.open(file).convert("RGB")
            im.thumbnail((400, 400))
            canvas.paste(im, (col * 400 + (400 - im.width) // 2, 40 + (400 - im.height) // 2))
    destination = root / "diagnostics" / f"{stage}-{family}-attempt-{attempt:02d}.jpg"
    destination.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(destination, quality=96)
    print(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "worker", "run", "sheet"])
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--stage", choices=["images", "videos"], default="images")
    parser.add_argument("--family")
    parser.add_argument("--variant")
    parser.add_argument("--families", nargs="+", default=FAMILIES)
    parser.add_argument("--attempt", type=int, default=1)
    parser.add_argument("--workers", type=int, choices=[1, 2], default=2)
    parser.add_argument("--only-missing", action="store_true")
    parser.add_argument("--variants", nargs="+")
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.root)
    elif args.command == "worker":
        worker(args.root, args.stage, args.family, args.variant, args.attempt)
    elif args.command == "sheet":
        sheet(args.root, args.stage, args.family, args.attempt)
    else:
        run_stage(
            args.root,
            args.stage,
            args.families,
            args.attempt,
            args.workers,
            args.only_missing,
            args.variants,
        )


if __name__ == "__main__":
    main()
