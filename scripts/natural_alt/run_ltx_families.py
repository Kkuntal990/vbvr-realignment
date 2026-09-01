#!/usr/bin/env python3
"""Generate natural-domain clips for several CCNF+ items with the LTX-2.5 backend.

This is deliberately a separate entry point from :mod:`run_ccnf_smoke`, which is wired to
the Goal Force backend and to the force-CSV arms (cause / wrong-cause / no-cause).  Here
there is exactly one arm -- plate + caption, no force signal -- because the whole point of
the strong-model run is that the *model under test* supplies the dynamics.  Keeping it
separate also means a run in flight against ``run_ccnf_smoke`` is untouched by this code.

Every item is generated at **832x480**: that is the size all four plates are already
fitted to (``fit.json``) and the size :mod:`gate_ccnf` normalises to, and both dimensions
are multiples of LTX-2's 32 px latent grid, so nothing is resampled on the way in or out.

Example:
    python scripts/natural_alt/run_ltx_families.py \\
        --families O-24__nb O-15 O-32__physics_ramp G-21__theatre_curtain \\
        --seeds 2 --out /outputs/natural-alt/runs/ltx-v1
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

import ccnf_items  # noqa: E402
from backends import resolve_backend  # noqa: E402

logger = logging.getLogger(__name__)

GEN_HEIGHT = 480
GEN_WIDTH = 832
DEFAULT_FRAMES = 81
DEFAULT_SEED_BASE = 20260901


@dataclass
class ClipResult:
    """One generated clip and everything needed to interpret it."""

    family: str
    seed: int
    status: str = "generated"
    error: str = ""
    output: str = ""
    caption: str = ""
    negative_prompt: str = ""
    num_frames: int = DEFAULT_FRAMES
    height: int = GEN_HEIGHT
    width: int = GEN_WIDTH
    elapsed_s: float = 0.0
    timing: dict[str, Any] = field(default_factory=dict)
    provenance: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return the result as a JSON-serialisable mapping."""
        return asdict(self)


def twin_duration_s(key: str) -> float:
    """Return the depicted duration of an item's abstract twin, in seconds.

    Args:
        key: Registry key.

    Returns:
        ``abstract_frames / abstract_fps``.

    Raises:
        KeyError: If ``key`` is not registered.
    """
    item = ccnf_items.ITEMS[key]
    return float(item.abstract_frames) / float(item.abstract_fps)


def frames_for(key: str, frame_rate: float) -> tuple[int, dict[str, Any]]:
    """Frames needed to depict a whole item event at ``frame_rate``, on LTX's 8k+1 grid.

    **This is the fix for the ltx-v1 timing defect.**  That run asked for a fixed 81 frames
    at frame_rate 24 -- 3.38 s of depicted time -- against twin events of 4.0 to 6.6 s.  The
    O-32 ball covered 91% of its analytic path and was scored "still moving at the end"
    because the clip stopped two thirds of the way through the event, and the last stretch
    of that path is exactly the deceleration to rest being scored.  Deriving the count from
    the registry means it cannot drift out of step with the twin again.

    Args:
        key: Registry key.
        frame_rate: Generation frame rate.

    Returns:
        ``(num_frames, note)``.
    """
    duration = twin_duration_s(key)
    needed = duration * float(frame_rate)
    steps = -(-(max(1, int(round(needed))) - 1) // 8)
    frames = steps * 8 + 1
    return frames, {
        "twin_duration_s": round(duration, 3),
        "frame_rate": frame_rate,
        "frames_needed": round(needed, 1),
        "frames": frames,
        "depicted_s": round(frames / float(frame_rate), 3),
    }


def read_text(path: Path, fallback: str = "") -> str:
    """Return the stripped contents of ``path``, or ``fallback`` when absent.

    Args:
        path: File to read.
        fallback: Value to return when the file does not exist.

    Returns:
        The file's text, stripped.
    """
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return fallback


def item_inputs(key: str, input_root: Path) -> tuple[Path, str, str]:
    """Resolve the plate, caption and negative prompt for one registered item.

    The caption is read from ``caption.txt`` when present so a hand-revised caption can be
    swapped in without editing the registry, and falls back to the registry otherwise.

    Args:
        key: Registry key, e.g. ``O-24__nb``.
        input_root: Directory holding one subdirectory per item.

    Returns:
        ``(plate_path, caption, negative_prompt)``.

    Raises:
        KeyError: If ``key`` is not registered.
        FileNotFoundError: If the plate is missing.
    """
    if key not in ccnf_items.ITEMS:
        raise KeyError(f"{key} is not a registered CCNF item; known: {sorted(ccnf_items.ITEMS)}")
    item = ccnf_items.ITEMS[key]
    item_dir = input_root / key
    plate = item_dir / "images" / "plate.png"
    if not plate.is_file():
        raise FileNotFoundError(f"{key}: no plate at {plate}")
    caption = read_text(item_dir / "caption.txt", item.caption) or item.caption
    negative = read_text(item_dir / "negative_prompt.txt")
    return plate, caption, negative


def write_video(frames: list[Any], path: Path, fps: int) -> None:
    """Write PIL frames to an H.264 mp4 via ffmpeg's image2pipe.

    The clips are gated through the codec on purpose -- a marker that survives uncompressed
    stills can be severed by h264, which this project has already measured once.

    Args:
        frames: RGB PIL images.
        path: Destination ``.mp4``.
        fps: Frame rate to stamp.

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


def run_one(backend: Any, key: str, seed: int, args: argparse.Namespace) -> ClipResult:
    """Generate one clip for one item and one seed.

    Args:
        backend: The constructed generator backend.
        key: Registry key of the item.
        seed: Sampling seed.
        args: Parsed CLI namespace.

    Returns:
        The clip result; a failure is captured rather than raised so one bad item does not
        abandon the rest of the run.
    """
    out_dir = Path(args.out) / key / f"seed_{seed}"
    if args.frames > 0:
        num_frames, timing = args.frames, {"source": "--frames override"}
    else:
        num_frames, timing = frames_for(key, args.frame_rate)
    result = ClipResult(family=key, seed=seed, num_frames=num_frames)
    result.timing = timing
    try:
        plate, caption, negative = item_inputs(key, Path(args.input_root))
        result.caption = caption
        result.negative_prompt = negative
        started = time.time()
        options: dict[str, Any] = {"frame_rate": args.frame_rate}
        if args.ltx_stg:
            options["stg_scale"] = args.ltx_stg
        if args.ltx_no_distilled_sigmas:
            options["num_inference_steps"] = args.ltx_steps
            options["guidance_scale"] = args.ltx_cfg
        frames = backend.generate(
            plate, None, caption, negative, seed, num_frames, GEN_HEIGHT, GEN_WIDTH, **options
        )
        result.elapsed_s = round(time.time() - started, 2)
        # Stamp at the rate the motion was GENERATED for. ltx-v1 generated at 24 and
        # stamped 15, so every clip played 1.6x slow -- invisible to the gate, which reads
        # frames, but it makes a human read the motion as wrong.
        stamp_fps = int(round(args.frame_rate))
        video = out_dir / f"candidate_{stamp_fps}fps.mp4"
        write_video(frames, video, stamp_fps)
        result.output = str(video)
        result.provenance = backend.provenance()
        logger.info("%s seed=%d -> %s (%.0f s)", key, seed, video, result.elapsed_s)
    except Exception as exc:  # noqa: BLE001 - recorded, then the run continues
        result.status = "failed"
        result.error = f"{type(exc).__name__}: {exc}"
        logger.error("%s seed=%d FAILED: %s", key, seed, result.error)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "gen_report.json").write_text(json.dumps(result.to_dict(), indent=1))
    return result


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        The parsed namespace.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--families", nargs="+", required=True, help="registry keys")
    parser.add_argument("--seeds", type=int, default=2, help="seeds per family")
    parser.add_argument("--seed-base", type=int, default=DEFAULT_SEED_BASE)
    parser.add_argument(
        "--frames",
        type=int,
        default=0,
        help="fixed frame count; 0 (default) derives it per family from the twin duration",
    )
    parser.add_argument(
        "--frame-rate",
        type=float,
        default=24.0,
        help="generation frame rate; LTX is native 24 and the mp4 is stamped to match",
    )
    parser.add_argument("--out", required=True, help="run directory")
    parser.add_argument("--input-root", default="/outputs/natural-alt/input")
    parser.add_argument("--backend", default="ltx", help="generator backend key")
    parser.add_argument("--ltx-model-dir", default="/outputs/models/LTX-2.5-Diffusers")
    parser.add_argument("--ltx-steps", type=int, default=30)
    parser.add_argument("--ltx-cfg", type=float, default=1.0)
    parser.add_argument("--ltx-stg", type=float, default=0.0, help="spatio-temporal guidance")
    parser.add_argument(
        "--ltx-no-distilled-sigmas",
        action="store_true",
        help="denoise with --ltx-steps instead of the distilled schedule (Arm B)",
    )
    parser.add_argument("--ltx-offload", action="store_true", default=True)
    parser.add_argument(
        "--ltx-sequential-offload",
        action="store_true",
        help="submodule-level offload: fits a 48GB card, far slower (see backends/ltx.py)",
    )
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--dry-run", action="store_true", help="resolve inputs, generate nothing")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run the requested families and write a run-level summary.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        Process exit code; 1 when every clip failed.
    """
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args(argv)
    out_root = Path(args.out)
    out_root.mkdir(parents=True, exist_ok=True)

    if args.dry_run:
        for key in args.families:
            plate, caption, negative = item_inputs(key, Path(args.input_root))
            print(f"{key}: plate={plate} caption={caption[:70]!r} neg={len(negative)} chars")
        return 0

    backend = resolve_backend(args.backend, args)
    logger.info("backend %s (family %s)", backend.name, backend.family)
    backend.load()

    results: list[ClipResult] = []
    for key in args.families:
        for index in range(args.seeds):
            results.append(run_one(backend, key, args.seed_base + index, args))

    summary = {
        "backend": backend.name,
        "backend_family": backend.family,
        "spec": backend.spec.to_dict(),
        "height": GEN_HEIGHT,
        "width": GEN_WIDTH,
        "frames": args.frames,
        "clips": [r.to_dict() for r in results],
        "generated": sum(1 for r in results if r.status == "generated"),
        "failed": sum(1 for r in results if r.status == "failed"),
    }
    (out_root / "run_report.json").write_text(json.dumps(summary, indent=1))
    logger.info("%d generated, %d failed", summary["generated"], summary["failed"])
    return 1 if summary["generated"] == 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
