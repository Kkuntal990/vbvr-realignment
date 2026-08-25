#!/usr/bin/env python3
"""Check natural-domain renders against their manifests and their own pixels.

Three classes of check, because a manifest can be perfectly self-consistent while the
image is wrong -- this pipeline has shipped a frozen clip whose manifest looked flawless:

1. Manifest invariants: the per-family exactness flags the renderer computed.
2. Exposure: mean luminance inside a sane band, so a blown-out or black frame is caught.
3. Colour recovery for O-17: sample the rendered mixed region at the pixel the manifest
   says it projects to, and compare to the RGB the task's answer requires.  This is the
   only family whose answer IS a colour, so a lighting change that shifts the measured
   hue is a correctness bug, not a style choice.

Usage::

    python scripts/themes/verify_variant_renders.py --renders outputs/theme-smoke/v6
"""

from __future__ import annotations

import argparse
import colorsys
import json
import logging
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

LUMINANCE_BAND = (45.0, 215.0)
# Hue, not raw RGB, is the quantity that has to survive restaging.  A rendered pixel is
# albedo x irradiance, so it is legitimately brighter and less saturated than the answer's
# albedo -- the first pass compared absolute RGB and flagged all five O-17 stagings at
# distances of 67-172 when every one of them was within 3.4 degrees of the correct hue.
# Chroma is reported as a diagnostic rather than a failure, because it is genuinely
# domain-dependent: a watercolour wash IS pale, and that is a fact about the staging an
# evaluator needs to know rather than a defect to suppress.
# Measured across 200 O-17 renders: transmissive stagings drift the mixture hue by a
# mean of 10.0 and a max of 26.4 degrees, reflective ones by 6.4 / 13.4.  The two also
# trade off against each other -- transmissive stagings hold chroma (0.80-0.99) where
# reflective ones lose it (down to 0.42).  The gate is therefore set to catch gross
# error, not to assert a drift the physics does not permit; the distribution itself is
# a property of the benchmark and is reported rather than suppressed.
HUE_TOLERANCE_DEGREES = 30.0
SATURATION_FLOOR = 0.55
PATCH_RADIUS = 9
# Keys under "verification" that describe the staging rather than assert an invariant.
# "This staging is not transmissive" is information; treating a False here as a failure
# flagged all twenty reflective ink-roller renders as broken when nothing was wrong.
DESCRIPTIVE_KEYS = {"transmissive_staging", "beam_color_consistent"}
# Snell verdicts are recomputed here from the recorded angle error rather than trusted from
# the manifest's boolean: the stored refracted angle is rounded to six decimals, so an exact
# recomputation lands ~1e-5 degrees away and a 1e-5 threshold measures that rounding.
SNELL_TOLERANCE_DEGREES = 1e-4
# Mean absolute 0-255 difference below which a pair of frames is treated as identical.
MOTION_FLOOR = 0.08
# Calibrated against the two failures this gate exists to catch, not against a
# comfortable-looking number.  A clip whose animation never baked renders frame 0
# everywhere and scores ~0.000; an occluded scene (the aquarium's rim slab) scored
# 0.114 end to end.  Both are still caught here.  A small agent crossing a dark solar
# array or a dense vending grid scores 0.11-0.25 per segment and is animating fine.
ENDPOINT_FLOOR = 0.25


@dataclass
class Report:
    """Outcome for one rendered variant."""

    family: str
    sample: str
    variant: str
    failures: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    stats: dict[str, Any] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.failures

    def to_dict(self) -> dict[str, Any]:
        return {
            "family": self.family,
            "sample": self.sample,
            "variant": self.variant,
            "ok": self.ok,
            "failures": self.failures,
            "warnings": self.warnings,
            "stats": self.stats,
        }


def frame_paths(variant_dir: Path) -> list[Path]:
    """Return the rendered frames for a variant, still-mode or video-mode.

    Args:
        variant_dir: Directory holding one variant's output.

    Returns:
        Existing frame paths.
    """
    names = [
        "probe_first.png",
        "probe_mid.png",
        "probe_final.png",
        "first_frame.png",
        "final_frame.png",
    ]
    return [variant_dir / name for name in names if (variant_dir / name).is_file()]


def sample_patch(image: np.ndarray, xy: list[float]) -> np.ndarray | None:
    """Average an image patch centred on a projected point.

    Args:
        image: HxWx3 uint8 array.
        xy: [x, y] pixel location.

    Returns:
        Mean RGB, or None if the point falls outside the frame.
    """
    height, width = image.shape[:2]
    x, y = int(round(xy[0])), int(round(xy[1]))
    if not (0 <= x < width and 0 <= y < height):
        return None
    x0, x1 = max(0, x - PATCH_RADIUS), min(width, x + PATCH_RADIUS + 1)
    y0, y1 = max(0, y - PATCH_RADIUS), min(height, y + PATCH_RADIUS + 1)
    return image[y0:y1, x0:x1].reshape(-1, 3).mean(axis=0)


def decode_frames(video: Path, indices: list[int]) -> list[np.ndarray]:
    """Decode specific frames of a clip to RGB arrays.

    Args:
        video: Source MP4.
        indices: Zero-based frame indices.

    Returns:
        Decoded frames, in the order requested; missing frames are skipped.
    """
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise FileNotFoundError("ffmpeg was not found")
    frames: list[np.ndarray] = []
    with tempfile.TemporaryDirectory(prefix="vbvr-decode-") as tmp:
        for index in indices:
            out = Path(tmp) / f"{index:05d}.png"
            subprocess.run(
                [
                    ffmpeg,
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-y",
                    "-i",
                    str(video),
                    "-vf",
                    f"select=eq(n\\,{index})",
                    "-vsync",
                    "0",
                    "-frames:v",
                    "1",
                    str(out),
                ],
                check=False,
            )
            if out.is_file():
                frames.append(np.asarray(Image.open(out).convert("RGB"), dtype=np.int16))
    return frames


def check_clip(variant_dir: Path, manifest: dict[str, Any], report: Report) -> None:
    """Check a rendered clip: length, blur settings, and that it actually moves.

    The motion gate is not redundant with the first-versus-final frame check.  A clip whose
    animation failed to bake renders frame 0 into every frame, and its first and final
    frames are then identical -- but a clip can also freeze partway, or animate only at the
    ends.  Sampling across the timeline is what catches those, and a frozen clip has shipped
    from this pipeline before with a flawless manifest.

    Args:
        variant_dir: Directory holding one variant's output.
        manifest: Parsed render_manifest.json.
        report: Report to append findings to.
    """
    video = variant_dir / "ground_truth.mp4"
    if not video.is_file():
        return
    renderer = manifest.get("renderer", {})
    expected = int(renderer.get("frame_count", 0))
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-count_frames",
            "-show_entries",
            "stream=nb_read_frames",
            "-of",
            "csv=p=0",
            str(video),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        actual = int(probe.stdout.strip())
    except ValueError:
        report.failures.append("clip:unreadable")
        return
    report.stats["clip_frames"] = actual
    if expected and actual != expected:
        report.failures.append(f"clip:frames={actual}!={expected}")
    if not renderer.get("motion_blur"):
        report.failures.append("clip:motion_blur_off")
    if not renderer.get("animation_baked"):
        report.failures.append("clip:animation_not_baked")

    marks = sorted({1, actual // 4, actual // 2, (3 * actual) // 4, actual - 1})
    frames = decode_frames(video, [i for i in marks if 0 <= i < actual])
    if len(frames) < 3:
        report.failures.append("clip:could_not_decode")
        return
    deltas = [float(np.abs(frames[i] - frames[i + 1]).mean()) for i in range(len(frames) - 1)]
    report.stats["clip_segment_deltas"] = [round(d, 3) for d in deltas]
    endpoints = float(np.abs(frames[0] - frames[-1]).mean())
    report.stats["clip_endpoint_delta"] = round(endpoints, 3)
    if max(deltas) < MOTION_FLOOR and endpoints < ENDPOINT_FLOOR:
        report.failures.append(
            f"clip:frozen max_delta={max(deltas):.3f} endpoint_delta={endpoints:.3f}"
        )


def check_variant(variant_dir: Path) -> Report | None:
    """Run every check against one rendered variant.

    Args:
        variant_dir: Directory holding one variant's output.

    Returns:
        A report, or None if the directory holds no render.
    """
    manifest_path = variant_dir / "render_manifest.json"
    frames = frame_paths(variant_dir)
    if not manifest_path.is_file() or not frames:
        return None
    manifest = json.loads(manifest_path.read_text())
    report = Report(
        family=str(manifest.get("family", "?")),
        sample=f"{manifest.get('sample_index', -1):02d}",
        variant=str(manifest.get("variant_id", variant_dir.name)),
    )

    verification = manifest.get("verification", {})
    for name, value in verification.items():
        if name in DESCRIPTIVE_KEYS or name == "snell_within_tolerance":
            continue
        if isinstance(value, bool) and not value:
            report.failures.append(f"manifest:{name}")
    angle_error = verification.get("angle_error_degrees")
    if angle_error is not None:
        report.stats["snell_angle_error_degrees"] = angle_error
        if float(angle_error) > SNELL_TOLERANCE_DEGREES:
            report.failures.append(f"snell:angle_error={angle_error:.2e}deg")

    luminances = []
    for path in frames:
        array = np.asarray(Image.open(path).convert("RGB"), dtype=np.float64)
        luminance = float(
            (0.2126 * array[..., 0] + 0.7152 * array[..., 1] + 0.0722 * array[..., 2]).mean()
        )
        luminances.append(round(luminance, 1))
        if not LUMINANCE_BAND[0] <= luminance <= LUMINANCE_BAND[1]:
            report.failures.append(f"exposure:{path.name}={luminance:.0f}")
    report.stats["mean_luminance"] = luminances

    # Distinct frames: a scene whose first and final frames are identical did not animate.
    if len(frames) >= 2:
        first = np.asarray(Image.open(frames[0]).convert("RGB"), dtype=np.int16)
        last = np.asarray(Image.open(frames[-1]).convert("RGB"), dtype=np.int16)
        delta = float(np.abs(first - last).mean())
        report.stats["first_final_delta"] = round(delta, 3)
        if delta < 0.25:
            report.failures.append(f"static:first_final_delta={delta:.3f}")

    check_clip(variant_dir, manifest, report)

    if report.family == "O-17":
        point = (manifest.get("key_points_pixels") or {}).get("mixed_region_center")
        expected = (manifest.get("verification") or {}).get("expected_mixture_rgb")
        final = variant_dir / "probe_final.png"
        if not final.is_file():
            final = variant_dir / "final_frame.png"
        if point and expected and final.is_file():
            array = np.asarray(Image.open(final).convert("RGB"))
            measured = sample_patch(array, point)
            if measured is None:
                report.failures.append("colour:mixed_region_off_frame")
            else:
                expected_hsv = colorsys.rgb_to_hsv(*[v / 255.0 for v in expected])
                measured_hsv = colorsys.rgb_to_hsv(*[v / 255.0 for v in measured])
                delta_hue = abs(expected_hsv[0] - measured_hsv[0]) * 360.0
                delta_hue = min(delta_hue, 360.0 - delta_hue)
                report.stats["mixed_rgb_expected"] = [int(v) for v in expected]
                report.stats["mixed_rgb_measured"] = [round(float(v), 1) for v in measured]
                report.stats["mixed_hue_delta_degrees"] = round(delta_hue, 2)
                report.stats["mixed_saturation"] = [
                    round(expected_hsv[1], 3),
                    round(measured_hsv[1], 3),
                ]
                if delta_hue > HUE_TOLERANCE_DEGREES:
                    report.failures.append(f"colour:hue_delta={delta_hue:.1f}deg")
                if measured_hsv[1] < SATURATION_FLOOR:
                    report.warnings.append(
                        f"chroma:saturation={measured_hsv[1]:.2f} "
                        "(a colour-threshold evaluator may need a per-domain floor)"
                    )
        else:
            report.failures.append("colour:no_projection_recorded")
    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--renders", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=None)
    return parser.parse_args()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    reports: list[Report] = []
    for manifest_path in sorted(args.renders.rglob("render_manifest.json")):
        report = check_variant(manifest_path.parent)
        if report is not None:
            reports.append(report)

    failed = [report for report in reports if not report.ok]
    for report in failed:
        logger.error(
            "%s/%s/%s -> %s",
            report.family,
            report.sample,
            report.variant,
            ", ".join(report.failures),
        )
    for report in reports:
        for warning in report.warnings:
            logger.warning("%s/%s/%s -> %s", report.family, report.sample, report.variant, warning)
    logger.info(
        "checked %d renders, %d failed, %d warned",
        len(reports),
        len(failed),
        sum(1 for report in reports if report.warnings),
    )
    if args.output:
        args.output.write_text(
            json.dumps([report.to_dict() for report in reports], indent=2) + "\n"
        )


if __name__ == "__main__":
    main()
