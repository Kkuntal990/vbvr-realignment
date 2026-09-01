#!/usr/bin/env python3
"""Does the guide's ANSWER survive the restyle?

A guided clip is only ground truth if the answer you can read off it is still the answer
the Blender render was verified to depict.  Pinning frames fixes *motion*; it does not fix
*appearance*, and appearance is the answer for any family scored on colour -- O-17's mixed
patch went from near-neutral (219, 220, 218) in its guide to saturated yellow (203, 189, 0)
after restyling, which disqualifies that clip no matter how good it looks.

Each ``render_manifest.json`` declares its own answer-bearing locations in
``key_points_pixels``, so the check reads those points rather than assuming a common
detector.  Two quantities per point, on the FINAL frame (where the answer lives):

* ``structure`` -- grayscale SSIM of the patch: has the thing at this location kept its
  shape?
* ``colour`` -- Euclidean RGB distance of the patch mean: has it kept its colour?

A point passes when structure >= 0.50 and colour distance <= 40.  Those bars are
deliberately loose: a photoreal restyle is *supposed* to change texture and lighting.  They
are set to catch a changed ANSWER, not a changed look, and O-17 clears both by a wide
margin in the wrong direction.

Example:
    python scripts/natural_alt/check_guided_answer.py \\
        --run /outputs/natural-alt/runs/guided-v1 \\
        --guide-root /outputs/theme-smoke/natural-v9
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

import cv2
import numpy as np

logger = logging.getLogger(__name__)

PATCH = 48
STRUCTURE_MIN = 0.50
COLOUR_MAX = 40.0


def final_frame(path: Path) -> np.ndarray:
    """Return the last frame of a video as BGR.

    Args:
        path: Video file.

    Returns:
        The final frame.

    Raises:
        ValueError: If no frames could be read.
    """
    capture = cv2.VideoCapture(str(path))
    last = None
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        last = frame
    capture.release()
    if last is None:
        raise ValueError(f"no frames in {path}")
    return last


def patch_at(frame: np.ndarray, x: float, y: float, size: int = PATCH) -> np.ndarray:
    """Return a square patch centred on ``(x, y)``, clipped to the frame.

    Args:
        frame: Source image.
        x: Centre x in pixels.
        y: Centre y in pixels.
        size: Patch side length.

    Returns:
        The patch.
    """
    h, w = frame.shape[:2]
    half = size // 2
    cx = int(round(min(max(x, half), w - half - 1)))
    cy = int(round(min(max(y, half), h - half - 1)))
    return frame[cy - half : cy + half, cx - half : cx + half]


def ssim(a: np.ndarray, b: np.ndarray) -> float:
    """Grayscale SSIM between two equally sized patches.

    Args:
        a: First patch (BGR).
        b: Second patch (BGR).

    Returns:
        SSIM in [-1, 1].
    """
    ga = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY).astype(np.float64)
    gb = cv2.cvtColor(b, cv2.COLOR_BGR2GRAY).astype(np.float64)
    mu_a, mu_b = ga.mean(), gb.mean()
    va, vb = ga.var(), gb.var()
    cov = ((ga - mu_a) * (gb - mu_b)).mean()
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    return float(
        ((2 * mu_a * mu_b + c1) * (2 * cov + c2)) / ((mu_a**2 + mu_b**2 + c1) * (va + vb + c2))
    )


def check_clip(guide: Path, restyled: Path, key_points: dict[str, Any]) -> dict[str, Any]:
    """Compare answer-bearing points between a guide and its restyle.

    Args:
        guide: The Blender render.
        restyled: The LTX output.
        key_points: ``key_points_pixels`` from the render manifest.

    Returns:
        A per-point report plus an overall verdict.
    """
    g = final_frame(guide)
    r = final_frame(restyled)
    if r.shape[:2] != g.shape[:2]:
        r = cv2.resize(r, (g.shape[1], g.shape[0]), interpolation=cv2.INTER_AREA)

    points: list[dict[str, Any]] = []
    for name, xy in sorted(key_points.items()):
        gx, gy = float(xy[0]), float(xy[1])
        pg, pr = patch_at(g, gx, gy), patch_at(r, gx, gy)
        structure = ssim(pg, pr)
        mg = pg.reshape(-1, 3).mean(axis=0)[::-1]
        mr = pr.reshape(-1, 3).mean(axis=0)[::-1]
        colour = float(np.linalg.norm(mg - mr))
        points.append(
            {
                "point": name,
                "xy": [round(gx, 1), round(gy, 1)],
                "structure": round(structure, 4),
                "colour_distance": round(colour, 1),
                "guide_rgb": [round(float(v), 1) for v in mg],
                "restyled_rgb": [round(float(v), 1) for v in mr],
                "ok": bool(structure >= STRUCTURE_MIN and colour <= COLOUR_MAX),
            }
        )
    return {
        "guide": str(guide),
        "restyled": str(restyled),
        "points": points,
        "answer_survived": all(p["ok"] for p in points) if points else False,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        The parsed namespace.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True)
    parser.add_argument("--guide-root", default="/outputs/theme-smoke/natural-v9")
    parser.add_argument("--report", default=None)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Check every clip of a guided run and print a per-family verdict.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        Process exit code; 1 when any clip lost its answer.
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    run, guide_root = Path(args.run), Path(args.guide_root)

    results: dict[str, Any] = {}
    for clip in sorted(run.glob("*/*/*/guided_*fps.mp4")):
        variant = clip.parent.name
        sample = clip.parents[1].name
        family = clip.parents[2].name
        manifest = guide_root / family / sample / "variants" / variant / "render_manifest.json"
        guide = manifest.parent / "ground_truth.mp4"
        if not manifest.is_file() or not guide.is_file():
            logger.warning("%s/%s: no guide or manifest", family, variant)
            continue
        key_points = json.loads(manifest.read_text()).get("key_points_pixels") or {}
        report = check_clip(guide, clip, key_points)
        results[f"{family}/{variant}"] = report
        flag = "SURVIVED" if report["answer_survived"] else "LOST"
        print(f"\n{family}/{variant}: {flag}")
        for p in report["points"]:
            mark = "ok " if p["ok"] else "FAIL"
            print(
                f"  {mark} {p['point']:16s} structure={p['structure']:.3f} "
                f"colour_d={p['colour_distance']:6.1f}  "
                f"guide{p['guide_rgb']} -> restyled{p['restyled_rgb']}"
            )

    survived = sum(1 for r in results.values() if r["answer_survived"])
    print(f"\n{survived}/{len(results)} clips kept their answer")
    out = Path(args.report) if args.report else run / "answer_check.json"
    out.write_text(json.dumps({"results": results, "survived": survived}, indent=1))
    return 0 if survived == len(results) and results else 1


if __name__ == "__main__":
    raise SystemExit(main())
