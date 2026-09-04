#!/usr/bin/env python3
"""Arm L / Arm O: restyle verified Blender guides through a hosted video API, then gate.

Same job as ``run_ltx_guided.py`` -- build the CORRECT natural clip, do not test a model --
but through an API instead of a local checkpoint, and with the one control LTX could not
offer: an explicit dial on how far the restyle may travel from the source.

Two providers behind one runner:

* ``luma`` -- Modify Video, nine modes from ``adhere_1`` to ``reimagine_3``.  Sweeping the
  modes IS the experiment: walk from least to most transformation and find where the answer
  check stops passing.  That boundary is the number this arm exists to produce.
* ``omni`` -- Gemini Omni Flash editing an uploaded clip.  One setting, no dial (the
  Interactions API exposes no seed, negative prompt or adherence knob for video), so it
  yields a single point rather than a curve -- but it needs only the Google key we already
  have, so it is the cheapest way to find out whether a frontier editor holds the answer.

Each mode writes its own run root, so ``check_guided_answer.py`` runs unchanged against each
one and the modes stay comparable::

    <out>/<mode>/<family>/<sample>/<variant>/guided_16fps.mp4

The captions come from ``run_ltx_guided.APPEARANCE`` on purpose: same words, so a difference
between arms is the model and not the prompt.  They name materials and light, never the task
-- the guide already fixes the outcome, and task text would fight it.

Example:
    export LUMA_API_KEY=...
    python scripts/natural_alt/run_api_restyle.py --provider luma \\
        --guide-root /outputs/theme-smoke/natural-v9 \\
        --out /outputs/natural-alt/runs/armL-v1 --modes adhere_1 adhere_3 flex_2
    python scripts/natural_alt/check_guided_answer.py \\
        --run /outputs/natural-alt/runs/armL-v1/adhere_1 \\
        --guide-root /outputs/theme-smoke/natural-v9
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from run_ltx_guided import APPEARANCE, discover_guides  # noqa: E402

logger = logging.getLogger(__name__)

# Rough published rates, for the pre-flight estimate only. Never used for billing, only to
# stop a 500-item sweep being launched by accident on a $1.75-per-clip endpoint.
COST_PER_CLIP_USD: dict[str, float] = {"luma": 1.75, "omni": 0.55}

OMNI_MODE = "omni"


@dataclass
class RestyleClip:
    """One restyled clip and everything needed to interpret it."""

    family: str
    sample: str
    variant: str
    mode: str
    status: str = "generated"
    error: str = ""
    guide: str = ""
    first_frame: str = ""
    output: str = ""
    caption: str = ""
    elapsed_s: float = 0.0
    provenance: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return the clip record as a JSON-serialisable mapping."""
        return asdict(self)


def plate_for(guide: Path, explicit_root: Path | None, family: str, variant: str) -> Path | None:
    """Find the stage-1 photographic first frame for a guide, if one exists.

    Args:
        guide: The Blender render.
        explicit_root: A directory of edited plates laid out as ``<family>/<variant>.png``.
        family: Family id.
        variant: Variant id.

    Returns:
        The plate path, or None when no edited plate is available.
    """
    if explicit_root is not None:
        for suffix in (".png", ".jpg", ".jpeg"):
            candidate = explicit_root / family / f"{variant}{suffix}"
            if candidate.is_file():
                return candidate
    sibling = guide.parent / "first_frame_natural.png"
    return sibling if sibling.is_file() else None


def restyle_one(
    provider: str,
    guide: Path,
    dest: Path,
    caption: str,
    mode: str,
    args: argparse.Namespace,
    plate: Path | None,
) -> dict[str, Any]:
    """Dispatch one clip to the chosen provider and return its provenance.

    Args:
        provider: ``luma`` or ``omni``.
        guide: The verified Blender render.
        dest: Where to write the restyled mp4.
        caption: Appearance-only prompt.
        mode: Adherence mode (Luma) or :data:`OMNI_MODE`.
        args: Parsed command line, for provider-specific settings.
        plate: The stage-1 photographic first frame, or None.

    Returns:
        A provenance mapping for the run report.

    Raises:
        ValueError: On an unknown provider.
    """
    if provider == "luma":
        import luma_client  # noqa: PLC0415

        result = luma_client.modify_video(
            guide=guide,
            dest=dest,
            prompt=caption,
            key=luma_client.api_key(args.api_key),
            mode=mode,
            model=args.luma_model,
            first_frame=plate,
            public_base=args.public_base,
        )
        return result.to_dict()
    if provider == "omni":
        import google_client  # noqa: PLC0415

        client = google_client.make_client(args.api_key)
        result = google_client.restyle_video(
            client=client,
            guide=guide,
            instruction=caption,
            dest=dest,
            resolution=args.omni_resolution,
            aspect_ratio=args.omni_aspect,
        )
        return result.to_dict()
    raise ValueError(f"unknown provider {provider!r}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        The parsed namespace.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=("luma", "omni"), required=True)
    parser.add_argument("--guide-root", default="/outputs/theme-smoke/natural-v9")
    parser.add_argument("--out", required=True)
    parser.add_argument("--families", nargs="*", default=None, help="default: all found")
    parser.add_argument("--variants-per-family", type=int, default=1)
    parser.add_argument(
        "--modes",
        nargs="*",
        default=["adhere_1"],
        help="Luma adherence modes to sweep, weakest transformation first",
    )
    parser.add_argument("--plate-root", default=None, help="stage-1 plates, <family>/<variant>.png")
    parser.add_argument("--frame-rate", type=float, default=16.0, help="the guide's own fps")
    parser.add_argument("--api-key", default=None)
    parser.add_argument("--public-base", default=None, help="public URL prefix for the guides")
    parser.add_argument("--luma-model", default="ray-2", choices=("ray-2", "ray-flash-2"))
    parser.add_argument("--omni-resolution", default="720p")
    parser.add_argument("--omni-aspect", default="16:9")
    parser.add_argument("--dry-run", action="store_true", help="plan and cost only")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Restyle every discovered guide under every requested mode and write run summaries.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        Process exit code; 1 when nothing was generated.
    """
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args(argv)
    out_root = Path(args.out)
    plate_root = Path(args.plate_root) if args.plate_root else None

    guides = discover_guides(Path(args.guide_root), args.variants_per_family)
    if args.families:
        guides = [g for g in guides if g[0] in set(args.families)]
    modes = [OMNI_MODE] if args.provider == "omni" else list(args.modes)

    total = len(guides) * len(modes)
    estimate = total * COST_PER_CLIP_USD.get(args.provider, 0.0)
    logger.info(
        "%d guides x %d mode(s) = %d clips on %s, about $%.2f",
        len(guides),
        len(modes),
        total,
        args.provider,
        estimate,
    )
    for family, sample, variant, guide in guides:
        plate = plate_for(guide, plate_root, family, variant)
        logger.info("  %s/%s/%s plate=%s", family, sample, variant, plate.name if plate else "none")
    if args.dry_run:
        return 0
    if not guides:
        logger.error("no verified guides found under %s", args.guide_root)
        return 1

    generated = 0
    for mode in modes:
        mode_root = out_root / mode
        results: list[RestyleClip] = []
        for family, sample, variant, guide in guides:
            caption = APPEARANCE.get(family, APPEARANCE["G-12"])
            plate = plate_for(guide, plate_root, family, variant)
            record = RestyleClip(
                family=family,
                sample=sample,
                variant=variant,
                mode=mode,
                guide=str(guide),
                first_frame=str(plate or ""),
                caption=caption,
            )
            out_dir = mode_root / family / sample / variant
            dest = out_dir / f"guided_{int(round(args.frame_rate))}fps.mp4"
            started = time.time()
            try:
                record.provenance = restyle_one(
                    args.provider, guide, dest, caption, mode, args, plate
                )
                record.output = str(dest)
                generated += 1
                logger.info("%s %s/%s -> %s", mode, family, variant, dest)
            except Exception as exc:  # noqa: BLE001 - recorded, then the run continues
                record.status = "failed"
                record.error = f"{type(exc).__name__}: {exc}"
                logger.error("%s %s/%s FAILED: %s", mode, family, variant, record.error)
            record.elapsed_s = round(time.time() - started, 2)
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / "restyle_report.json").write_text(json.dumps(record.to_dict(), indent=1))
            results.append(record)

        summary = {
            "provider": args.provider,
            "mode": mode,
            "guide_root": args.guide_root,
            "frame_rate": args.frame_rate,
            "clips": [r.to_dict() for r in results],
            "generated": sum(1 for r in results if r.status == "generated"),
            "failed": sum(1 for r in results if r.status == "failed"),
        }
        mode_root.mkdir(parents=True, exist_ok=True)
        (mode_root / "run_report.json").write_text(json.dumps(summary, indent=1))
        logger.info(
            "mode %s: %d generated, %d failed", mode, summary["generated"], summary["failed"]
        )

    logger.info("total %d/%d clips generated", generated, total)
    return 1 if generated == 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
