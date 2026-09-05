#!/usr/bin/env python3
"""The Google-only two-stage natural pipeline: Nano Banana Pro plate -> Omni Flash video.

Stage 1 edits the Blender render's FIRST FRAME into a photographic plate with
``gemini-3-pro-image`` (plan C2: the render, not the abstract frame, so reference and edit
target stay pixel-aligned).  N candidates are generated and ranked by how much of the
render's edge structure they keep; the answer-bearing key points are measured on every
candidate so the choice is recorded, not eyeballed.

Stage 2 hands ``gemini-omni-1.1-flash`` three things: the render clip as the edit target
(plan C1), the chosen plate as ``<IMAGE_REF_0>``, and the four-clause prompt from
``edit_prompts`` (plan C3).  Output is requested at 1080p so the square content is not
downsampled to 720^2 on the way through the 16:9 pad.

Everything lands in the layout ``check_guided_answer.py`` already globs, the gate runs at the
end, and a guide-left / result-right comparison is written per family.  The accept count is
the result; the videos are for the owner.

Example:
    GOOGLE_API_KEY=$(cat ~/.config/gemini.key) python scripts/natural_alt/run_google_pipeline.py \\
        --guide-root /tmp/v9 --out /tmp/gpipe-v1 --plate-candidates 2
"""

from __future__ import annotations

import argparse
import json
import logging
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import check_guided_answer as gate  # noqa: E402
import edit_prompts  # noqa: E402
import google_client  # noqa: E402
from run_ltx_guided import discover_guides  # noqa: E402

logger = logging.getLogger(__name__)

PLATE_SIZE = 1024  # the render's own resolution; the plate must match it pixel for pixel
EDGE_SIDE = 512


@dataclass
class PlateCandidate:
    """One stage-1 candidate and how it compares to the render's first frame."""

    path: str
    edge_iou: float = 0.0
    key_points: list[dict[str, Any]] = field(default_factory=list)
    key_points_ok: int = 0
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Return the record as a JSON-serialisable mapping."""
        return asdict(self)


@dataclass
class FamilyRun:
    """Everything produced for one family, both stages."""

    family: str
    sample: str
    variant: str
    guide: str
    render_first_frame: str
    plate_prompt: str = ""
    video_prompt: str = ""
    candidates: list[dict[str, Any]] = field(default_factory=list)
    chosen_plate: str = ""
    video: str = ""
    video_provenance: dict[str, Any] = field(default_factory=dict)
    status: str = "ok"
    error: str = ""
    elapsed_s: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        """Return the record as a JSON-serialisable mapping."""
        return asdict(self)


def select_spec_variants(
    guides: list[tuple[str, str, str, Path]],
) -> list[tuple[str, str, str, Path]]:
    """Keep, per family, only the variant its ``EditSpec`` describes.

    A spec that says "an ice rink with boards" handed an air-hockey render would be an
    inaccurate scene description, and an inaccurate description is exactly what made G-12's
    green square come back as a disc.

    Args:
        guides: ``(family, sample, variant, guide)`` tuples from ``discover_guides``.

    Returns:
        One tuple per family whose spec variant was found, sorted by family.
    """
    wanted = {f: s.variant for f, s in edit_prompts.EDIT_SPECS.items()}
    chosen: dict[str, tuple[str, str, str, Path]] = {}
    for family, sample, variant, guide in guides:
        if wanted.get(family) == variant and family not in chosen:
            chosen[family] = (family, sample, variant, guide)
    for family, variant in wanted.items():
        if family not in chosen:
            logger.warning("%s: spec variant %r not found among verified guides", family, variant)
    return [chosen[f] for f in sorted(chosen)]


def edge_map(path: Path) -> Any:
    """Return a Canny edge map of an image at :data:`EDGE_SIDE`.

    Args:
        path: Image file.

    Returns:
        A binary edge image.
    """
    import cv2  # noqa: PLC0415

    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    image = cv2.resize(image, (EDGE_SIDE, EDGE_SIDE), interpolation=cv2.INTER_AREA)
    image = cv2.GaussianBlur(image, (3, 3), 0)
    return cv2.Canny(image, 60, 160) > 0


def edge_iou(a: Path, b: Path) -> float:
    """Intersection-over-union of two images' edge maps, with a 1-px dilation tolerance.

    A photoreal retexture adds fine edges everywhere, so raw IoU punishes realism.  Dilating
    both maps by one pixel makes the measure about *where the structure is*, not about
    texture density.

    Args:
        a: First image.
        b: Second image.

    Returns:
        IoU in [0, 1].
    """
    import cv2  # noqa: PLC0415
    import numpy as np  # noqa: PLC0415

    kernel = np.ones((3, 3), np.uint8)
    ea = cv2.dilate(edge_map(a).astype(np.uint8), kernel) > 0
    eb = cv2.dilate(edge_map(b).astype(np.uint8), kernel) > 0
    union = np.logical_or(ea, eb).sum()
    return float(np.logical_and(ea, eb).sum() / union) if union else 0.0


def key_point_report(
    reference: Path, candidate: Path, key_points: dict[str, Any]
) -> list[dict[str, Any]]:
    """Measure the answer-bearing patches of a still against the render's first frame.

    Reuses the video gate's patch, SSIM and colour arithmetic so plate and clip are judged
    by the same numbers.

    Args:
        reference: The render's first frame.
        candidate: A stage-1 plate.
        key_points: ``key_points_pixels`` from the render manifest.

    Returns:
        One record per point, with ``ok`` under the gate's own bars.
    """
    import cv2  # noqa: PLC0415
    import numpy as np  # noqa: PLC0415

    ref = cv2.imread(str(reference), cv2.IMREAD_COLOR)
    cand = cv2.imread(str(candidate), cv2.IMREAD_COLOR)
    if cand.shape[:2] != ref.shape[:2]:
        cand = cv2.resize(cand, (ref.shape[1], ref.shape[0]), interpolation=cv2.INTER_AREA)
    out: list[dict[str, Any]] = []
    for name, xy in sorted(key_points.items()):
        pr, pc = (
            gate.patch_at(ref, float(xy[0]), float(xy[1])),
            gate.patch_at(cand, float(xy[0]), float(xy[1])),
        )
        structure = gate.ssim(pr, pc)
        colour = float(np.linalg.norm(pr.reshape(-1, 3).mean(0) - pc.reshape(-1, 3).mean(0)))
        out.append(
            {
                "point": name,
                "structure": round(structure, 4),
                "colour_distance": round(colour, 1),
                "ok": bool(structure >= gate.STRUCTURE_MIN and colour <= gate.COLOUR_MAX),
            }
        )
    return out


def resize_to_plate(path: Path) -> Path:
    """Force a plate to :data:`PLATE_SIZE` square, in place.

    Nano Banana Pro returns 2K for a 2K request; the pad/crop geometry and the key-point
    coordinates are all in the render's 1024^2 space, so the plate is brought back to it.

    Args:
        path: Plate image, overwritten.

    Returns:
        ``path``.
    """
    import cv2  # noqa: PLC0415

    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image.shape[:2] != (PLATE_SIZE, PLATE_SIZE):
        image = cv2.resize(image, (PLATE_SIZE, PLATE_SIZE), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(path), image)
    return path


def stage1_plates(
    client: Any, family: str, first_frame: Path, key_points: dict[str, Any], out_dir: Path, n: int
) -> list[PlateCandidate]:
    """Generate and score ``n`` plate candidates for one family.

    Args:
        client: A ``google.genai`` client.
        family: VBVR family id.
        first_frame: The render's first frame.
        key_points: ``key_points_pixels`` from the manifest.
        out_dir: Where candidates are written.
        n: Number of candidates.

    Returns:
        Candidates sorted best-first by edge IoU.
    """
    prompt = edit_prompts.plate_prompt(family)
    out: list[PlateCandidate] = []
    for i in range(n):
        dest = out_dir / f"cand_{i}.png"
        cand = PlateCandidate(path=str(dest))
        try:
            google_client.edit_image(
                client, first_frame, prompt, dest, image_size="2K", aspect_ratio="1:1"
            )
            resize_to_plate(dest)
            cand.edge_iou = round(edge_iou(first_frame, dest), 4)
            cand.key_points = key_point_report(first_frame, dest, key_points)
            cand.key_points_ok = sum(1 for p in cand.key_points if p["ok"])
            logger.info(
                "  %s cand_%d edge_iou=%.3f key_points_ok=%d/%d",
                family,
                i,
                cand.edge_iou,
                cand.key_points_ok,
                len(cand.key_points),
            )
        except Exception as exc:  # noqa: BLE001 - recorded, the other candidates continue
            cand.error = f"{type(exc).__name__}: {exc}"
            logger.error("  %s cand_%d FAILED: %s", family, i, cand.error)
        out.append(cand)
    ranked = sorted(out, key=lambda c: (c.error == "", c.key_points_ok, c.edge_iou), reverse=True)
    return ranked


def write_plate_gallery(first_frame: Path, candidates: list[PlateCandidate], dest: Path) -> None:
    """Write render-first-frame | candidates side by side, best candidate first.

    Args:
        first_frame: The render's first frame.
        candidates: Ranked candidates.
        dest: Output PNG.
    """
    import cv2  # noqa: PLC0415
    import numpy as np  # noqa: PLC0415

    tiles = [cv2.resize(cv2.imread(str(first_frame)), (512, 512))]
    for c in candidates:
        if c.error:
            continue
        tiles.append(cv2.resize(cv2.imread(c.path), (512, 512)))
    gutter = np.full((512, 8, 3), 255, np.uint8)
    row = tiles[0]
    for t in tiles[1:]:
        row = np.hstack([row, gutter, t])
    dest.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(dest), row)


def side_by_side(guide: Path, result: Path, dest: Path) -> None:
    """Write guide-left / result-right at 16 fps with a white gutter.

    Args:
        guide: The render clip.
        result: The restyled clip.
        dest: Output mp4.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    fc = (
        "[0:v]scale=512:512,fps=16,pad=520:512:0:0:white[a];"
        "[1:v]scale=512:512,fps=16[b];[a][b]hstack=inputs=2"
    )
    command = [
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(guide), "-i", str(result),
        "-filter_complex", fc, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", str(dest),
    ]  # fmt: skip
    if subprocess.run(command, check=False).returncode != 0:
        logger.error("side-by-side failed for %s", dest)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        The parsed namespace.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--guide-root", default="/tmp/v9")
    parser.add_argument("--out", required=True)
    parser.add_argument("--families", nargs="*", default=None)
    parser.add_argument("--plate-candidates", type=int, default=2)
    parser.add_argument("--resolution", default="1080p")
    parser.add_argument("--frame-rate", type=float, default=16.0)
    parser.add_argument("--api-key", default=None)
    parser.add_argument("--skip-video", action="store_true", help="stage 1 only")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run both stages for every discovered guide, gate, and write comparisons.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        Process exit code; 1 when no video was produced.
    """
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    args = parse_args(argv)
    out_root = Path(args.out)

    # Every verified variant is discovered, then exactly the variant each EditSpec describes
    # is kept: the prompt names what is in the frame, so it must be handed that frame.
    guides = select_spec_variants(discover_guides(Path(args.guide_root), per_family=100))
    if args.families:
        guides = [g for g in guides if g[0] in set(args.families)]
    n_img = len(guides) * args.plate_candidates
    logger.info(
        "%d families: %d plate edits (~$%.2f) + %d videos (~$%.2f)",
        len(guides),
        n_img,
        n_img * 0.134,
        0 if args.skip_video else len(guides),
        0 if args.skip_video else len(guides) * 0.6,
    )
    for family, sample, variant, guide in guides:
        logger.info("  %s/%s/%s", family, sample, variant)
    if args.dry_run:
        return 0

    client = google_client.make_client(args.api_key)
    runs: list[FamilyRun] = []
    for family, sample, variant, guide in guides:
        started = time.time()
        first_frame = guide.parent / "first_frame.png"
        manifest = json.loads((guide.parent / "render_manifest.json").read_text())
        key_points = manifest.get("key_points_pixels") or {}
        run = FamilyRun(
            family=family, sample=sample, variant=variant,
            guide=str(guide), render_first_frame=str(first_frame),
            plate_prompt=edit_prompts.plate_prompt(family),
            video_prompt=edit_prompts.video_prompt(family),
        )  # fmt: skip
        logger.info(
            "=== %s/%s stage 1: %d plate candidates", family, variant, args.plate_candidates
        )
        plate_dir = out_root / "plates" / family
        plate_dir.mkdir(parents=True, exist_ok=True)
        candidates = stage1_plates(
            client, family, first_frame, key_points, plate_dir, args.plate_candidates
        )
        run.candidates = [c.to_dict() for c in candidates]
        good = [c for c in candidates if not c.error]
        write_plate_gallery(first_frame, candidates, out_root / "plates" / f"{family}_gallery.png")
        if not good:
            run.status = "no_plate"
            run.error = "every plate candidate failed"
            runs.append(run)
            continue
        run.chosen_plate = good[0].path
        logger.info("  chosen %s (edge_iou %.3f)", Path(good[0].path).name, good[0].edge_iou)

        if not args.skip_video:
            logger.info("=== %s/%s stage 2: Omni with <IMAGE_REF_0>", family, variant)
            out_dir = out_root / "omni" / family / sample / variant
            dest = out_dir / f"guided_{int(round(args.frame_rate))}fps.mp4"
            try:
                result = google_client.restyle_video(
                    client=client, guide=guide, instruction=run.video_prompt, dest=dest,
                    resolution=args.resolution, reference=Path(run.chosen_plate),
                    workdir=out_dir / "_work",
                )  # fmt: skip
                run.video = str(dest)
                run.video_provenance = result.to_dict()
                side_by_side(guide, dest, out_root / "sbs" / f"{family}_{variant}_sbs.mp4")
            except Exception as exc:  # noqa: BLE001 - recorded, the run continues
                run.status = "video_failed"
                run.error = f"{type(exc).__name__}: {exc}"
                logger.error("  %s video FAILED: %s", family, run.error)
        run.elapsed_s = round(time.time() - started, 1)
        runs.append(run)
        (out_root / "reports").mkdir(parents=True, exist_ok=True)
        (out_root / "reports" / f"{family}.json").write_text(json.dumps(run.to_dict(), indent=1))

    made = sum(1 for r in runs if r.video)
    summary = {"runs": [r.to_dict() for r in runs], "videos": made, "families": len(runs)}
    (out_root / "run_report.json").write_text(json.dumps(summary, indent=1))

    if made and not args.skip_video:
        logger.info("=== gate")
        gate.main(["--run", str(out_root / "omni"), "--guide-root", args.guide_root])
    logger.info("%d/%d videos produced; comparisons under %s", made, len(runs), out_root / "sbs")
    return 0 if (made or args.skip_video) else 1


if __name__ == "__main__":
    raise SystemExit(main())
