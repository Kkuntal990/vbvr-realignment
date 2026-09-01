#!/usr/bin/env python3
"""Restyle verified Blender renders into photoreal natural ground-truth video.

**This builds the CORRECT video; it does not test a model.**  The motion and the object
identity come from ``natural-v9`` -- Blender 4.3.2 / CYCLES renders whose trajectories are
reconstructed analytically from each item's stored latent state and verified against the
expected answer (50/50 manifests carry ``endpoint_within_tolerance`` and
``num_bounces_exact``).  LTX supplies appearance only.

Why not the i2v route.  A diffusion video model has no persistent object representation, so
across the ltx-v1 runs objects drifted while they moved: dominoes vanished mid-fall, the
G-21 disc fell to 0.11 of its area, the curtain grew to 1.96x.  That is a property of the
generator, not of sampling, and neither more seeds nor a better score touches it.  Pinning
frames from a 3D render removes the freedom that causes it -- real geometry cannot morph, and
its occlusion and perspective are right by construction.

The caption here describes MATERIALS AND LIGHT, never the task: the outcome is already
fixed by the guide, so any task text would be redundant at best and contradictory at worst.

Example:
    python scripts/natural_alt/run_ltx_guided.py \\
        --guide-root /outputs/theme-smoke/natural-v9 \\
        --out /outputs/natural-alt/runs/guided-v1 --variants-per-family 1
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

from backends import resolve_backend  # noqa: E402

logger = logging.getLogger(__name__)

GEN_SIZE = 1024  # the guide's own resolution, and a multiple of 32
DEFAULT_FRAMES = 81  # 8k+1 covering the guide's 80 frames

# Appearance-only captions. They name materials, light and camera -- never the task, never
# the outcome. Anything task-shaped here would fight the guide rather than help it.
APPEARANCE: dict[str, str] = {
    "O-15": (
        "Photorealistic close product shot of a billiard table, brushed slate bed under "
        "taut cloth, polished resin ball with a crisp specular highlight, soft overhead "
        "softbox light, shallow depth of field, locked tripod camera, real materials."
    ),
    "O-17": (
        "Photorealistic studio still life of translucent coloured gel filters on a white "
        "acrylic light table, backlit, soft even illumination, subtle surface grain, "
        "locked tripod camera, real materials."
    ),
    "O-18": (
        "Photorealistic macro shot of a solid glass block on a matte tabletop, caustics and "
        "refraction visible through the glass, soft window light, locked tripod camera, "
        "real materials."
    ),
    "O-39": (
        "Photorealistic overhead shot of a manicured hedge maze in a formal garden, clipped "
        "boxwood walls, fine gravel paths, soft overcast daylight, locked aerial camera, "
        "real materials."
    ),
    "G-12": (
        "Photorealistic overhead shot of small wooden objects on a workshop bench, visible "
        "grain and tool marks, soft diffuse daylight from a side window, locked tripod "
        "camera, real materials."
    ),
}

NEGATIVE = (
    "cartoon, illustration, cgi, plastic look, oversaturated, camera motion, zoom, pan, "
    "text, watermark, extra objects, morphing shapes, flickering"
)


@dataclass
class GuidedClip:
    """One restyled clip and everything needed to interpret it."""

    family: str
    variant: str
    sample: str
    status: str = "generated"
    error: str = ""
    guide: str = ""
    output: str = ""
    caption: str = ""
    elapsed_s: float = 0.0
    provenance: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return the clip record as a JSON-serialisable mapping."""
        return asdict(self)


def discover_guides(root: Path, per_family: int) -> list[tuple[str, str, str, Path]]:
    """Find verified Blender renders under ``root``.

    A render is only offered when its manifest's verification block does not say the answer
    failed -- shipping a "ground truth" whose own renderer flagged it would be worse than
    shipping nothing.

    Args:
        root: ``natural-v9`` directory.
        per_family: Keep at most this many variants per family.

    Returns:
        ``(family, sample, variant, guide_path)`` tuples, sorted.
    """
    found: dict[str, list[tuple[str, str, str, Path]]] = {}
    for manifest in sorted(root.glob("*/*/variants/*/render_manifest.json")):
        guide = manifest.parent / "ground_truth.mp4"
        if not guide.is_file():
            continue
        try:
            meta = json.loads(manifest.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        verification = meta.get("verification") or {}
        if verification.get("endpoint_within_tolerance") is False:
            logger.warning("skipping %s: endpoint_within_tolerance is False", manifest.parent)
            continue
        if verification.get("num_bounces_exact") is False:
            logger.warning("skipping %s: num_bounces_exact is False", manifest.parent)
            continue
        family = str(meta.get("family") or manifest.parents[3].name)
        variant = str(meta.get("variant_id") or manifest.parent.name)
        sample = manifest.parents[2].name
        found.setdefault(family, []).append((family, sample, variant, guide))
    out: list[tuple[str, str, str, Path]] = []
    for family in sorted(found):
        out.extend(sorted(found[family])[:per_family])
    return out


def write_video(frames: list[Any], path: Path, fps: int) -> None:
    """Write PIL frames to an H.264 mp4 via ffmpeg's image2pipe.

    Args:
        frames: RGB PIL images.
        path: Destination ``.mp4``.
        fps: Frame rate to stamp -- the rate the motion was generated for.

    Raises:
        RuntimeError: If ffmpeg fails.
    """
    import io  # noqa: PLC0415

    path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-f",
        "image2pipe",
        "-vcodec",
        "png",
        "-r",
        str(fps),
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "17",
        str(path),
    ]
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    assert process.stdin is not None
    for frame in frames:
        buffer = io.BytesIO()
        frame.save(buffer, format="PNG")
        process.stdin.write(buffer.getvalue())
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError(f"ffmpeg failed writing {path}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        The parsed namespace.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--guide-root", default="/outputs/theme-smoke/natural-v9")
    parser.add_argument("--out", required=True)
    parser.add_argument("--families", nargs="*", default=None, help="default: all found")
    parser.add_argument("--variants-per-family", type=int, default=1)
    parser.add_argument("--frames", type=int, default=DEFAULT_FRAMES)
    parser.add_argument("--size", type=int, default=GEN_SIZE)
    parser.add_argument("--frame-rate", type=float, default=16.0, help="the guide's own fps")
    parser.add_argument("--seed", type=int, default=20260902)
    parser.add_argument("--guide-stride", type=int, default=8)
    parser.add_argument("--guide-strength", type=float, default=1.0)
    parser.add_argument("--backend", default="ltx_condition")
    parser.add_argument("--ltx-model-dir", default="/outputs/models/LTX-2.5-Diffusers")
    parser.add_argument("--ltx-steps", type=int, default=30)
    parser.add_argument("--ltx-cfg", type=float, default=3.0)
    parser.add_argument("--ltx-stg", type=float, default=0.0)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Restyle every discovered guide and write a run summary.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        Process exit code; 1 when nothing was generated.
    """
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args(argv)
    out_root = Path(args.out)
    out_root.mkdir(parents=True, exist_ok=True)

    guides = discover_guides(Path(args.guide_root), args.variants_per_family)
    if args.families:
        guides = [g for g in guides if g[0] in set(args.families)]
    logger.info("discovered %d verified guides", len(guides))
    for family, sample, variant, guide in guides:
        logger.info("  %s/%s/%s -> %s", family, sample, variant, guide)
    if args.dry_run:
        return 0
    if not guides:
        logger.error("no guides found under %s", args.guide_root)
        return 1

    backend = resolve_backend(args.backend, args)
    backend.load()

    results: list[GuidedClip] = []
    for family, sample, variant, guide in guides:
        rec = GuidedClip(family=family, variant=variant, sample=sample, guide=str(guide))
        caption = APPEARANCE.get(family, APPEARANCE["G-12"])
        rec.caption = caption
        out_dir = out_root / family / sample / variant
        try:
            started = time.time()
            frames = backend.generate(
                guide,  # protocol's plate slot; the guide's frame 0 IS the plate
                None,
                caption,
                NEGATIVE,
                args.seed,
                args.frames,
                args.size,
                args.size,
                guide=str(guide),
                guide_stride=args.guide_stride,
                guide_strength=args.guide_strength,
                frame_rate=args.frame_rate,
            )
            rec.elapsed_s = round(time.time() - started, 2)
            video = out_dir / f"guided_{int(round(args.frame_rate))}fps.mp4"
            write_video(frames, video, int(round(args.frame_rate)))
            rec.output = str(video)
            rec.provenance = backend.provenance()
            logger.info("%s/%s -> %s (%.0f s)", family, variant, video, rec.elapsed_s)
        except Exception as exc:  # noqa: BLE001 - recorded, then the run continues
            rec.status = "failed"
            rec.error = f"{type(exc).__name__}: {exc}"
            logger.error("%s/%s FAILED: %s", family, variant, rec.error)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "guided_report.json").write_text(json.dumps(rec.to_dict(), indent=1))
        results.append(rec)

    summary = {
        "backend": backend.name,
        "spec": backend.spec.to_dict(),
        "guide_root": args.guide_root,
        "size": args.size,
        "frames": args.frames,
        "frame_rate": args.frame_rate,
        "guide_stride": args.guide_stride,
        "guide_strength": args.guide_strength,
        "clips": [r.to_dict() for r in results],
        "generated": sum(1 for r in results if r.status == "generated"),
        "failed": sum(1 for r in results if r.status == "failed"),
    }
    (out_root / "run_report.json").write_text(json.dumps(summary, indent=1))
    logger.info("%d generated, %d failed", summary["generated"], summary["failed"])
    return 1 if summary["generated"] == 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
