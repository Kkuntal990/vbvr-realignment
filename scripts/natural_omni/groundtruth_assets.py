"""Generate Google appearance assets; task geometry is owned by the local compositor."""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from PIL import Image

from .client import generate, image_request, sha256, write_json

ASSETS = {
    "courtyard": (
        "G-12",
        5,
        "A straight-down photograph of an empty pale warm-gray concrete "
        "maintenance courtyard floor. Fine natural mineral grain, subtle weathering and soft "
        "daylight. The continuous flat floor fills the entire square. Remove all grid lines, "
        "tiles, colored markers, tokens, robots and shadows of removed objects. No cracks "
        "that resemble boundaries. This is an empty material plate; geometric paving joints "
        "and task objects will be placed separately.",
    ),
    "table": (
        "O-15",
        5,
        "A straight-down photograph of an empty square pocketless billiards "
        "practice table. Continuous dark emerald wool felt inside four straight brown wooden "
        "rails with dark green cushions. Symmetric square framing, inner rectangle aligned "
        "with the source rectangle. Remove the ball, arrow and every marking. No pockets, "
        "balls, cue, lettering, numbers or added accessories. Soft upper-left studio illumination.",
    ),
    "stage": (
        "O-17",
        5,
        "An empty theatrical stage floor photographed directly from above. "
        "Matte charcoal-painted timber, fine subtle floor texture, neutral dim diffuse lighting. "
        "Remove both colored light pools and all their spill completely. No colored light, "
        "spotlight, disk, performers, lamps, labels or rings. Keep the whole square floor "
        "evenly visible, without a vignette or new scene elements.",
    ),
    "glass": (
        "O-18",
        5,
        "A straight-on macro photograph of an optical teaching apparatus. "
        "Clear air against a softly textured dark laboratory background occupies the upper "
        "half. A clear colorless optical glass block occupies the full lower half, with "
        "one straight horizontal top edge precisely across the middle. Its side edges lie "
        "outside the image. Subtle refraction and realistic glass texture. Remove every "
        "beam, ray, arrow, angle annotation and letter. This is an empty photographic plate "
        "for projected optical traces. No second interface, aquarium, base ledge "
        "or perspective tilt.",
    ),
    "soil": (
        "O-39",
        5,
        "A vertical overhead photograph of an empty garden path surface: "
        "fine compacted sandy brown earth, tiny grains and subtle natural variation, softly "
        "lit from upper left. Remove the maze, all plants, all shadows cast by plants, all "
        "colored markers and vehicles. Soil fills the entire square evenly. No grooves, "
        "footprints, paths, large stones or objects. This is a soil material plate.",
    ),
    "foliage": (
        "O-39",
        2,
        "A vertical close overhead photograph of the continuous top "
        "surface of a dense, neatly clipped boxwood hedge. Tiny photorealistic deep green "
        "leaves with varied orientation and natural self-shadowing, soft upper-left daylight. "
        "Foliage fills the square edge to edge. No gaps, dirt, colored markers, lamps, "
        "vehicles, maze outlines or text. A seamless-looking material study, not a diagram.",
    ),
    "puck": (
        "G-12",
        2,
        "A single small circular yellow inspection robot, viewed exactly "
        "from above, isolated on a pure white seamless background. Round yellow anodized "
        "metal housing, subtle beveled edge, tiny dark inset sensor and two discreet screws. "
        "Its outer silhouette is an exact circle; all parts fit inside that circle. Center "
        "the robot and make its diameter about half the image width. Photographic product "
        "lighting from upper left. No wheels protruding, labels, colored floor, other objects "
        "or large cast shadow. This is one reusable object appearance asset.",
    ),
    "ball": (
        "O-15",
        2,
        "A single solid green polished billiard ball isolated on a pure "
        "white seamless background, viewed from directly above. The ball is round, unnumbered "
        "and unstriped, with realistic curved shading and a small softbox reflection in its "
        "upper-left quadrant. Center it and make its diameter about half the image width. "
        "No table, arrow, other ball, markings or large cast shadow. This is one reusable "
        "photographic object appearance asset.",
    ),
}


def prepare(root: Path, previous: Path, first_attempt: int, model: str) -> None:
    references = json.loads((previous / "reference_review.json").read_text())
    jobs = []
    for sample in range(5):
        attempt = first_attempt + sample
        for name, (family, candidates, description) in ASSETS.items():
            if sample >= candidates:
                continue
            prompt = (
                "Image1 is the original abstract task. Image2 shows the chosen natural "
                "material direction. Create the following APPEARANCE ASSET for a controlled "
                "compositor; it is not a finished task frame. "
                + description
                + " All instructions are off-screen. Produce one coherent square photograph."
            )
            jobs.append(
                {
                    "asset": name,
                    "family": family,
                    "attempt": attempt,
                    "model": model,
                    "source": str((previous / "inputs" / family / "first.png").resolve()),
                    "style": str((previous / references[family]["path"]).resolve()),
                    "prompt": prompt,
                }
            )
    write_json(root / "asset_jobs.json", jobs)


def run_job(root: Path, job: dict) -> dict:
    directory = root / "assets" / job["asset"] / f"attempt-{job['attempt']:02d}"
    request = image_request(Path(job["source"]), Path(job["style"]), job["prompt"])
    request["model"] = job["model"]
    generate(request, directory, "image", root / "ledger.json", budget=35)
    image = Image.open(directory / "raw.jpg").convert("RGB")
    image.save(directory / "image.png")
    return {
        "asset": job["asset"],
        "attempt": job["attempt"],
        "sha256": sha256(directory / "image.png"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("prepare", "generate"))
    parser.add_argument("--root", type=Path, default=Path("outputs/natural-omni-groundtruth"))
    parser.add_argument("--previous", type=Path, default=Path("outputs/natural-omni-detailed"))
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--first-attempt", type=int, default=1)
    parser.add_argument("--model", default="gemini-3.1-flash-image")
    args = parser.parse_args()
    root = args.root.resolve()
    if args.stage == "prepare":
        prepare(root, args.previous.resolve(), args.first_attempt, args.model)
        return
    jobs = json.loads((root / "asset_jobs.json").read_text())
    failures = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(run_job, root, job): job for job in jobs}
        for future in as_completed(futures):
            job = futures[future]
            try:
                print("ASSET DONE", future.result(), flush=True)
            except Exception as exc:
                failures.append(
                    {"asset": job["asset"], "attempt": job["attempt"], "error": str(exc)}
                )
                print("ASSET FAILED", failures[-1], flush=True)
    write_json(root / "asset_failures.json", failures)
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
