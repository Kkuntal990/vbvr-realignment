#!/usr/bin/env python3
"""The "enforce" half of approach A3: generative pixels outside, deterministic pixels inside.

Measured 2026-09-06 on G-12 warehouse_agv_floor: asked only to add shadows and motion blur
to the deterministic composite, Omni Flash also put a parcel back that had been collected
thirty frames earlier -- it was told to match the first frame's look, and the first frame
has the parcel.  A generative pass, however small, may re-introduce objects.  So the
generative output is used only where the abstract clip has NEVER had an object: everywhere
an object ever was, is, or will be, the deterministic composite's pixels are pasted back.

That keeps what a generative pass is good for -- background continuity, lighting, and the
soft shadow halo just outside an object -- and removes what it is bad for.

Frame rates differ (composite 16 fps, Omni 24 fps); frames are matched by time and the
output is written at the composite's rate and length so the gate sees the same timeline.

Example:
    python scripts/natural_alt/enforce_objects.py --composite a2_composite.mp4 \\
        --generated a3_omni_polish.mp4 --abstract /tmp/abstract/G-12/00/abstract \\
        --out a3_enforced.mp4
"""

from __future__ import annotations

import argparse
import logging
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import abstract_state  # noqa: E402

logger = logging.getLogger(__name__)

CORE_GROW_PX = 10  # how far beyond the abstract object footprint the deterministic layer wins
FEATHER_PX = 6


def enforce(composite: Path, generated: Path, abstract_dir: Path, out: Path) -> Path:
    """Paste the composite back over the generated clip wherever an object ever existed.

    Args:
        composite: The deterministic composite (A2).
        generated: The generative polish of it (A3 raw).
        abstract_dir: Abstract item dir with ``ground_truth.mp4``.
        out: Output mp4.

    Returns:
        ``out``.

    Raises:
        RuntimeError: If ffmpeg fails.
    """
    a_frames, fps = abstract_state.read_frames(abstract_dir / "ground_truth.mp4")
    c_frames, c_fps = abstract_state.read_frames(composite)
    g_frames, _ = abstract_state.read_frames(generated)
    h, w = c_frames[0].shape[:2]
    g_frames = [
        cv2.resize(f, (w, h), interpolation=cv2.INTER_AREA) if f.shape[:2] != (h, w) else f
        for f in g_frames
    ]
    ever = abstract_state.dynamic_union(a_frames)
    k = np.ones((2 * CORE_GROW_PX + 1, 2 * CORE_GROW_PX + 1), np.uint8)
    core = cv2.dilate(ever.astype(np.uint8), k).astype(np.float32)
    core = cv2.GaussianBlur(core, (2 * FEATHER_PX + 1, 2 * FEATHER_PX + 1), 0)[..., None]

    n_c, n_g = len(c_frames), len(g_frames)
    out_frames = []
    for i, cf in enumerate(c_frames):
        gi = min(n_g - 1, int(round(i / max(n_c - 1, 1) * (n_g - 1))))
        gf = g_frames[gi].astype(np.float32)
        merged = cf.astype(np.float32) * core + gf * (1 - core)
        out_frames.append(merged.clip(0, 255).astype(np.uint8))

    out.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{w}x{h}", "-r", f"{c_fps}", "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", str(out),
    ]  # fmt: skip
    proc = subprocess.Popen(command, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for f in out_frames:
        proc.stdin.write(f.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed writing {out}")
    logger.info(
        "enforced -> %s (%d frames; %.1f%% of pixels deterministic)",
        out,
        len(out_frames),
        100 * float(ever.mean()),
    )
    return out


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        The parsed namespace.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--composite", required=True)
    parser.add_argument("--generated", required=True)
    parser.add_argument("--abstract", required=True)
    parser.add_argument("--out", required=True)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Enforce one clip.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        Process exit code.
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    enforce(Path(args.composite), Path(args.generated), Path(args.abstract), Path(args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
