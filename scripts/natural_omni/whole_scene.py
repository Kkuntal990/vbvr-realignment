"""VACE-style whole-scene Google edits, with two references and one abstract video."""

from __future__ import annotations

import argparse
import json
import shutil
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from .client import generate, image_request, media, sha256, video_request, write_json
from .detailed import ARMS, FAMILIES
from .report import latest_complete
from .smoke import pad_image, probe

SCENES = {
    "G-12": "a real outdoor robotics test courtyard paved with square limestone tiles, "
    "one small round yellow inspection robot and three colored diamond-shaped components",
    "O-15": "a real pocketless billiards practice table with deep green wool felt, "
    "walnut rails and exactly one polished green billiard ball",
    "O-17": "two real theatrical light pools projected onto a dark matte timber stage "
    "by off-camera programmable projection equipment",
    "O-18": "a real university optics demonstration with a clear crown-glass block "
    "and fine illuminated optical traces against a dark laboratory optical bench",
    "O-39": "a real manicured boxwood hedge maze with pale compacted gravel paths, "
    "photographed vertically from above",
}

MAPPINGS = {
    "G-12": "Replace each white grid square with one pale limestone paving slab, preserving "
    "the exact ten rows and ten columns, with thin flush joints. Replace the small yellow "
    "circle on the green starting tile with exactly one round yellow metal inspection robot "
    "at the same center and diameter; its complete footprint fits inside that circle. "
    "Replace the three diamonds with exactly three small faceted components, orange, purple "
    "and coral-red, at their original locations and sizes. Keep the green start and red "
    "docking tiles as colored stone insets at the exact original cells. All tiles are flat "
    "and traversable. Real brushed metal, fine limestone grain, soft daylight and consistent "
    "small contact shadows. The whole courtyard fills the square, with all ten rows visible.",
    "O-15": "Replace the white playing field with deep green wool felt and the dark square "
    "outline with the inner faces of four walnut-backed cushion rails. Preserve that exact "
    "square playing boundary. Replace the green circle with exactly one polished solid-green "
    "billiard ball at precisely the same center and apparent diameter. The orange direction "
    "arrow is a small projected training indicator: retain its exact position and direction. "
    "Soft overhead sports-hall illumination, realistic felt fibers, a restrained specular "
    "highlight and a physically plausible contact shadow integrate the ball with the table. "
    "The table is otherwise empty, with four uninterrupted pocketless rails.",
    "O-17": "Replace the white background with a real dark charcoal timber stage floor. "
    "Replace the two filled circles with exactly two circular pools of projected stage light: "
    "burnt red in the upper original circle and coral-pink in the lower original circle. "
    "Preserve their exact original centers, equal diameters and colors. The light reveals "
    "fine timber grain within each pool; narrow soft optical edges and gentle light spill "
    "make the scene look photographed. Their main circular footprints remain clearly defined. "
    "Both pools are separate in this first frame. Only the stage and its two light pools "
    "are visible, with no lamps or performers in frame.",
    "O-18": "Convert the horizontal diagram boundary into the polished top interface of a "
    "clear crown-glass block occupying the lower half of the image. Keep this interface "
    "at the exact original height and entry point. The upper half shows air against a dark "
    "optical-bench background. Replace the blue line with a thin blue illuminated measurement "
    "trace running between exactly the original endpoints, nearly vertical and arriving "
    "from slightly upper left. Retain the small 7-degree annotation beside the entry as "
    "a calibrated marking. The lower glass has no transmitted trace yet. The camera faces "
    "the optical plane squarely, with believable glass highlights, fine laboratory materials "
    "and one shared lighting setup. The glass sides and bottom extend outside the frame.",
    "O-39": "Every black wall becomes a dense neatly clipped dark-green boxwood hedge, "
    "and every white corridor becomes pale compacted gravel. Preserve the complete 15-by-15 "
    "maze topology and projected wall footprints: do not add, remove, shift, widen, narrow "
    "or connect any wall or corridor. Keep the green circular start and red goal as small "
    "flush colored ground markers at their exact original positions and sizes. Hedges have "
    "believable height, tightly packed tiny leaves and coherent soft contact shadows on "
    "the gravel. Individual leaves are much smaller than a corridor width. The whole maze "
    "fills the square edge to edge. Every corridor is initially unmarked and empty.",
}

ACTIONS = {
    "G-12": "The single robot follows every adjacent-cell move in the control video. "
    "It starts on the green tile, moves right and down to collect orange, continues down "
    "to collect purple, moves right then down to collect coral-red, then travels left "
    "and up to the red docking tile. Each component disappears only when collected and "
    "stays absent. Match the source's initial pause, all turns, and collection times "
    "near 1.25, 2.375 and 3.5 seconds. At 5 seconds it is parked on the red tile, "
    "column 3 row 4 counting from zero, with all three components collected. Hold that "
    "completed state through the last second. Keep exactly one robot at the source size.",
    "O-15": "The single green ball follows every segment, collision and stopping point "
    "in the control video. Preserve all SIX rail contacts in this order: top, left, bottom, "
    "top, bottom, top. The first top and left contacts happen close together near the "
    "upper-left corner; keep both. The remaining motion zigzags between bottom and top "
    "while progressing slowly right. Match source speed and timing, with realistic rolling "
    "and consistent contact shadows. The initial projected arrow disappears when it does "
    "in the source. End with the one green ball stopped against the top cushion, slightly "
    "left of center, at the source's exact final position. Hold through the final half-second.",
    "O-17": "The two light pools initially hold still for half a second, then translate "
    "toward their shared midpoint at equal speeds along the exact source paths. Their "
    "diameters remain constant. When their footprints first overlap, around 2.81 seconds, "
    "the intersection is immediately the source's final teal-blue color. Upper-only "
    "areas stay burnt red and lower-only areas stay coral-pink. The teal intersection "
    "grows continuously while the warm outer crescents shrink. This specific effect is "
    "programmed projection mapping: reproduce the source's colors instead of substituting "
    "an additive light-mixing result. At about 4.44 seconds the footprints coincide "
    "completely and stop as ONE teal pool of the SAME diameter as either initial circle. "
    "Hold it through the final half-second. The floor texture stays visible through the light.",
    "O-18": "Keep the blue incident trace and horizontal interface fixed. After the initial "
    "pause, the red transmitted trace grows gradually from that exact entry point, downward "
    "and very slightly right along the source's fixed line. It bends toward the normal: "
    "the incident angle is about 7 degrees and the transmitted angle about 4 degrees, "
    "both measured from downward vertical. Match every intermediate extent and the source "
    "growth timing. Blue and red distinguish the two paths in this calibrated illuminated "
    "teaching display. End with the complete blue upper segment and red lower segment "
    "visible together, the latter ending near the lower center at the source endpoint. "
    "Hold both still for the final second. Preserve the 7-degree marking and exactly two "
    "connected segments; the beam direction never rotates during growth.",
    "O-39": "Reproduce the control video's cumulative route reveal with small amber "
    "ground-marker lights embedded in the gravel. Each yellow source dot becomes one "
    "amber marker in exactly the same corridor cell. Lights switch on in the identical "
    "order and at the identical times, and previously illuminated markers remain lit. "
    "They describe one advancing route from the green start to the red goal; they are "
    "not separate moving agents. Keep every hedge wall and every corridor fixed. The "
    "route follows all the source's turns and never crosses a wall. At the end the "
    "entire source solution remains illuminated from green start to red goal, including "
    "every previously visited cell. Unvisited corridors remain unlit and empty.",
}


def still_prompt(family: str) -> str:
    """Describe a complete photographed opening with VACE's element correspondence."""
    return (
        "Use case: photorealistic-natural\nAsset type: complete first frame for a "
        "controlled natural video\nPrimary request: Transform this abstract input into "
        f"a photorealistic documentary photograph of {SCENES[family]}. {MAPPINGS[family]}\n"
        "Composition: square, fixed camera facing the source plane squarely, unchanged "
        "framing and projected coordinates.\nLighting: coherent realistic materials, "
        "natural texture, physically plausible shadows and one consistent scene scale.\n"
        "Constraints: keep exactly the initial arrangement shown in the input, with "
        "one-to-one correspondence of all task elements. Render the entire scene together.\n"
        "Avoid: illustration, CGI appearance, video-game graphics, toy diorama, flat texture "
        "collage, extra objects, changed geometry, added labels, watermark or blur."
    )


def edit_prompt(family: str, arm: str) -> str:
    """Separate source motion and reference appearance without a material-only restriction."""
    reference = (
        "Image1 shows the photographed opening scene. Carry its exact scene design, "
        "materials, lighting and object identity through the entire video."
        if arm == "natural_reference"
        else "Image1 is the original abstract opening. Transform its complete scene into "
        "the photographic setting described here, preserving its task arrangement."
    )
    return (
        f"Photorealistic documentary video of {SCENES[family]}. {reference}\n\n"
        f"SCENE CORRESPONDENCE\n{MAPPINGS[family]}\n\n"
        f"CONTROLLED ACTION AND ENDING\n{ACTIONS[family]}\n\n"
        "Video1 is the complete abstract control video and the authority for object "
        "positions, counts, event order, timing and the final arrangement. Re-stage the "
        "whole video in the photographic scene. Real materials, physically plausible "
        "contact shadows, natural texture and coherent object identity. The camera and "
        "environment remain stable except for the controlled action. Keep the source's "
        "central square and black side bars fixed. One continuous static shot, with no "
        "zoom, pan, cuts or extra actions. All written directions are off-screen. Silent scene."
    )


def prepare(root: Path, previous: Path) -> None:
    """Pin source bytes and immutable prompts without overwriting earlier experiments."""
    if (root / "manifest.json").exists():
        raise ValueError("Already prepared; use another root for changed prompts")
    manifest = json.loads((previous / "manifest.json").read_text())
    manifest.update(scope="Whole-scene Google edits; two references, identical abstract video")
    manifest["presentation"] = {
        "eyebrow": "Google API · Complete-scene edits with VACE-style prompts",
        "image_models": "Google Pro / Flash image candidates, reviewed as complete scenes",
        "titles": {"O-39": "Hedge-maze route"},
    }
    for item in manifest["families"]:
        family = item["family"]
        dest = root / "inputs" / family
        dest.mkdir(parents=True, exist_ok=True)
        for name in [
            "source.mp4",
            "padded.mp4",
            "first.png",
            "abstract_reference.png",
            "metadata.json",
            "original_prompt.txt",
        ]:
            shutil.copy2(previous / "inputs" / family / name, dest / name)
        if sha256(dest / "source.mp4") != item["source"]["sha256"]:
            raise ValueError(f"Source changed: {family}")
        item.update(scene=SCENES[family], padded_sha256=sha256(dest / "padded.mp4"))
        prompts = root / "prompts" / family
        prompts.mkdir(parents=True)
        (prompts / "image.txt").write_text(still_prompt(family) + "\n")
        for arm in ARMS:
            (prompts / f"{arm}.txt").write_text(edit_prompt(family, arm) + "\n")
    write_json(root / "manifest.json", manifest)


def candidate_sheet(root: Path, family: str) -> list[Path]:
    """Make a labeled contact sheet, retaining original generated images separately."""
    paths = sorted((root / "images" / family).glob("*/image.png"))
    tiles = [("abstract", root / "inputs" / family / "first.png")]
    tiles += [(p.parent.name, p) for p in paths]
    sheet = Image.new("RGB", (480 * 3, 510 * ((len(tiles) + 2) // 3)), "#eeeeee")
    for i, (name, path) in enumerate(tiles):
        x, y = (i % 3) * 480, (i // 3) * 510
        sheet.paste(Image.open(path).convert("RGB").resize((480, 480)), (x, y + 30))
        ImageDraw.Draw(sheet).text((x + 8, y + 8), family + " " + name, fill="black")
    sheet.save(root / f"{family}-candidates.jpg", quality=94)
    return paths


def review_candidates(root: Path, family: str, attempt: int, budget: float) -> None:
    """Ask Google to assess whole-frame realism and structure, allowing rejection of all."""
    paths = candidate_sheet(root, family)
    if not paths:
        raise ValueError(f"No candidates: {family}")
    inputs = [
        {"type": "text", "text": "Original abstract first frame:"},
        media(root / "inputs" / family / "first.png", "image"),
    ]
    candidates = {}
    for path in paths:
        preview = path.parent / "review.png"
        Image.open(path).convert("RGB").resize((1024, 1024)).save(preview)
        name = path.parent.name
        candidates[name] = {"path": str(path.relative_to(root)), "sha256": sha256(path)}
        inputs += [{"type": "text", "text": name}, media(preview, "image")]
    inputs.append(
        {
            "type": "text",
            "text": (
                "Select a complete photographed first frame for natural video transfer. "
                "Compare each "
                "candidate with the original abstract image, not only with the other candidates. "
                "Independently assess (1) photographic realism: coherent material scale, depth, "
                "lighting, shadows and integrated objects; (2) structural fidelity: exact task "
                "object count, arrangement, sizes, colors, boundary geometry and initial state. "
                "Reject flat texture collages, game boards disguised with textures, "
                "large misplaced objects, changed maze topology, premature solution marks "
                "and wrong optical angles. "
                "A candidate must satisfy both criteria to be selected. Select none if all fail. "
                "Do not excuse a structural change because the image is attractive. Give a short "
                "specific observation for each candidate, realism score 1-5, structure score 1-5, "
                "and usable boolean. Scores are subjective review judgments, "
                "not measured accuracy. "
                "Return candidate IDs exactly as labeled. Intended edit:\n" + still_prompt(family)
            ),
        }
    )
    schema = {
        "type": "object",
        "properties": {
            "selected": {"type": "string"},
            "candidates": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "candidate": {"type": "string"},
                        "realism": {"type": "integer"},
                        "structure": {"type": "integer"},
                        "usable": {"type": "boolean"},
                        "observation": {"type": "string"},
                    },
                    "required": ["candidate", "realism", "structure", "usable", "observation"],
                },
            },
        },
        "required": ["selected", "candidates"],
    }
    request = {
        "model": "gemini-3.1-pro-preview",
        "input": inputs,
        "response_format": {"type": "text", "mime_type": "application/json", "schema": schema},
        "store": True,
        "background": False,
    }
    directory = root / "reviews" / family / f"attempt-{attempt:02d}"
    generate(request, directory, "text", root / "ledger.json", budget=budget)
    result = json.loads((directory / "raw.txt").read_text())
    ids = [c["candidate"] for c in result["candidates"]]
    if len(ids) != len(set(ids)) or set(ids) != set(candidates):
        raise ValueError("Reviewer omitted or invented a candidate")
    if result["selected"] != "none" and result["selected"] not in candidates:
        raise ValueError("Reviewer selected unknown candidate")
    write_json(directory / "candidates.json", candidates)
    print(f"REVIEW {family}: {result['selected']}", flush=True)


def make_video_request(
    root: Path,
    item: dict[str, Any],
    arm: str,
    directory: Path,
    seed: int | None = None,
    background: bool = False,
) -> dict[str, Any]:
    """Require a reviewed natural frame and unchanged source before a billed video call."""
    family = item["family"]
    reference = root / "inputs" / family / "abstract_reference.png"
    if arm == "natural_reference":
        entry = json.loads((root / "reference_review.json").read_text())[family]
        if entry["decision"] != "accepted_for_smoke":
            raise ValueError(f"Whole-scene reference not accepted: {family}")
        image = root / entry["path"]
        if sha256(image) != entry["sha256"]:
            raise ValueError(f"Reviewed reference changed: {family}")
        reference = directory / "reference.png"
        directory.mkdir(parents=True, exist_ok=True)
        pad_image(image, reference, item["source"]["box"])
    source = root / "inputs" / family / "padded.mp4"
    if sha256(source) != item["padded_sha256"]:
        raise ValueError(f"Abstract video changed: {family}")
    prompt = (root / "prompts" / family / f"{arm}.txt").read_text().strip()
    request = video_request(source, reference, prompt, item["source"]["stream"]["duration"])
    if seed is not None:
        request["generation_config"]["seed"] = seed
    request["background"] = background
    return request


def audit_videos(root: Path, family: str, attempt: int, budget: float) -> None:
    """Record a source-grounded Google video review separately from manual acceptance."""
    inputs = [
        {"type": "text", "text": "Video1: original abstract ground truth"},
        media(root / "inputs" / family / "source.mp4", "video"),
    ]
    provenance = {}
    for i, arm in enumerate(ARMS, 2):
        directory = latest_complete(root / "videos" / family / arm)
        if directory is None:
            raise ValueError(f"Missing video: {family}/{arm}")
        path = directory / "raw.mp4"
        provenance[arm] = {"path": str(path.relative_to(root)), "sha256": sha256(path)}
        inputs += [{"type": "text", "text": f"Video{i}: {arm}"}, media(path, "video")]
    inputs.append(
        {
            "type": "text",
            "text": (
                "Critically review both generated videos against Video1, the "
                "abstract ground truth. "
                "Report photographic realism separately from task fidelity. A "
                "natural-looking scene "
                "can be wrong. Check opening object counts/positions, camera "
                "stability, intermediate "
                "motion/events, identities, preserved geometry, progressive "
                "changes and final state. "
                "Identify specific visible errors and approximate timestamps, "
                "including duplication, "
                "premature completion, changed paths, delayed overlap color, "
                "missing collected items "
                "or route markers and altered walls. Do not infer correctness from the last frame. "
                "Give each arm realism 1-5, fidelity 1-5, final_state_matches boolean, a list of "
                "observed violations and a concise summary. Explicitly state "
                "uncertainty when temporal "
                "sampling prevents verification. Do not claim pixel-exact "
                "timing from visual review. "
                "The requested photographic mapping and action are:\n"
                + MAPPINGS[family]
                + "\n"
                + ACTIONS[family]
            ),
        }
    )
    schema = {
        "type": "object",
        "properties": {
            "reviews": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "arm": {"type": "string"},
                        "realism": {"type": "integer"},
                        "fidelity": {"type": "integer"},
                        "final_state_matches": {"type": "boolean"},
                        "violations": {"type": "array", "items": {"type": "string"}},
                        "summary": {"type": "string"},
                    },
                    "required": [
                        "arm",
                        "realism",
                        "fidelity",
                        "final_state_matches",
                        "violations",
                        "summary",
                    ],
                },
            }
        },
        "required": ["reviews"],
    }
    request = {
        "model": "gemini-3.1-pro-preview",
        "input": inputs,
        "response_format": {"type": "text", "mime_type": "application/json", "schema": schema},
        "store": True,
        "background": False,
    }
    directory = root / "video-audit" / family / f"attempt-{attempt:02d}"
    generate(request, directory, "text", root / "ledger.json", budget=budget)
    result = json.loads((directory / "raw.txt").read_text())
    if sorted(r["arm"] for r in result["reviews"]) != sorted(ARMS):
        raise ValueError("Video reviewer omitted or invented an arm")
    write_json(directory / "provenance.json", provenance)


def main() -> None:
    """Run bounded stages; every request has an immutable attempt and shared ledger."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["prepare", "images", "review", "videos", "audit"])
    parser.add_argument("--root", type=Path, default=Path("outputs/natural-omni-whole-scene"))
    parser.add_argument("--previous", type=Path, default=Path("outputs/natural-omni-detailed"))
    parser.add_argument("--families", nargs="+", choices=FAMILIES, default=FAMILIES)
    parser.add_argument("--arms", nargs="+", choices=ARMS, default=ARMS)
    parser.add_argument("--attempt", type=int, default=1)
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--image-model", default="gemini-3-pro-image")
    parser.add_argument("--seed", type=int, help="Requested video decoding seed")
    parser.add_argument("--background", action="store_true", help="Poll a stored Omni video job")
    parser.add_argument("--correction", type=Path, help="Additional image-edit directions")
    parser.add_argument("--budget", type=float, default=50)
    args = parser.parse_args()
    if args.seed is not None and args.stage != "videos":
        parser.error("--seed applies only to the videos stage")
    if args.background and args.stage != "videos":
        parser.error("--background applies only to the videos stage")
    root = args.root.resolve()
    if args.stage == "prepare":
        prepare(root, args.previous.resolve())
        return
    manifest = json.loads((root / "manifest.json").read_text())
    jobs = []
    for item in manifest["families"]:
        family = item["family"]
        if family not in args.families:
            continue
        if args.stage == "images":
            for attempt in range(args.attempt, args.attempt + args.count):
                directory = root / "images" / family / f"attempt-{attempt:02d}"
                prompt = (root / "prompts" / family / "image.txt").read_text().strip()
                if args.correction is not None:
                    prompt += "\n\n" + args.correction.read_text().strip()
                request = image_request(root / "inputs" / family / "first.png", None, prompt)
                request["model"] = args.image_model
                jobs.append((family, directory, request, "image"))
        elif args.stage == "videos":
            for arm in args.arms:
                directory = root / "videos" / family / arm / f"attempt-{args.attempt:02d}"
                request = make_video_request(
                    root, item, arm, directory, seed=args.seed, background=args.background
                )
                jobs.append((family + "/" + arm, directory, request, "video"))
        else:
            jobs.append((family, None, None, args.stage))

    def execute(job: tuple) -> None:
        family, directory, request, kind = job
        print(f"START {kind} {family} {directory.name if directory else ''}", flush=True)
        if kind == "review":
            review_candidates(root, family, args.attempt, args.budget)
        elif kind == "audit":
            audit_videos(root, family, args.attempt, args.budget)
        else:
            generate(request, directory, kind, root / "ledger.json", budget=args.budget)
            if kind == "image":
                Image.open(directory / "raw.jpg").convert("RGB").save(directory / "image.png")
            else:
                write_json(directory / "stream.json", probe(directory / "raw.mp4"))
        print(f"DONE {kind} {family} {directory.name if directory else ''}", flush=True)

    failures = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(execute, job): job for job in jobs}
        for future in as_completed(futures):
            job = futures[future]
            try:
                future.result()
            except Exception as exc:
                failures.append({"family": job[0], "directory": str(job[1]), "error": str(exc)})
                print(f"FAILED {job[0]}: {exc}", flush=True)
    write_json(root / f"{args.stage}-failures-{args.attempt:02d}.json", failures)
    if args.stage == "images":
        for family in args.families:
            candidate_sheet(root, family)
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
