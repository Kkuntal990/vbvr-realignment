#!/usr/bin/env python3
"""Check that every clip in an asset-tier v2 batch still presents its own answer.

The batch re-authors the answer-carrying object, so the thing that has to be proven is
that the answer survived the re-authoring -- per clip, against that clip's own metadata,
not against a single spot check.

Each family needs its own instrument, because the answer is a different kind of thing:

* **O-17** -- the answer is the mixed COLOUR. Count pixels matching the metadata's mixture
  hue in the final frame, and report them as a ratio against the same count on the
  abstract source. The evaluator's own occlusion bar is 0.45x.
* **O-18** -- the answer is the refraction ANGLE, and adding a glow makes the beam wider.
  Fit the beam's centreline either side of the interface.

**The reference is the SHIPPED clip, not the metadata.** Asking whether a clip matches its
metadata measures the shipped renderer's own fidelity, which this work did not touch; the
question here is whether re-authoring the object moved the answer, and only a paired
comparison answers that. Measured on pool_surface sample 00: the rebuilt arm sits 0.132
degrees off the metadata, and so does the shipped arm -- the two arms differ by 0.022. Run
against metadata alone, six clips were flagged for a discrepancy that predates the change.
Metadata error is still reported, as a diagnostic of the renderer rather than a verdict.

Both measurements are taken on the clip MINUS its plate. That difference is exactly the
foreground the layer contributed, which removes the scenery a naive threshold would
otherwise latch onto: measured directly on a composited O-18 frame, tank-rim glare pulled
the refracted fit to 20 degrees against a true 3.93.

Usage::

    python scripts/themes/verify_asset_v2_batch.py \\
        --batch-root outputs/armc-v2-batch --abstract-root outputs/theme-smoke/review-v2 \\
        --plate-root outputs/natural-realism-gallery-plates \\
        --out outputs/analysis/asset_v2_batch.json
"""

from __future__ import annotations

import argparse
import colorsys
import json
import logging
import math
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

# Matched to gate_answer_colour, so a number here means the same thing it does there.
HUE_TOLERANCE = 0.055
SATURATION_FLOOR = 0.22
VALUE_FLOOR = 0.12
OCCLUSION_RATIO = 0.45

# A pixel differs from the plate by this much before it counts as foreground.
FOREGROUND_DELTA = 18.0

# A row's brightest foreground pixel must clear this before the row is fitted. The glow
# shells are deliberately faint, and without a floor the fit tracks the halo on rows where
# the beam itself is absent.
CORE_MIN_DELTA = 45.0

# How far the rebuilt arm's beam may sit from the SHIPPED arm's before the clip is flagged.
# The paired measurement reproduces to about 0.02 degrees, so this is loose by an order.
ANGLE_TOLERANCE_DEGREES = 0.25

# Fallback bar when no shipped arm exists for a sample. Looser on purpose: it is absorbing
# the renderer's own offset from its metadata as well as the fit's error, and that offset
# is present in the shipped clips too.
METADATA_TOLERANCE_DEGREES = 2.0


@dataclass
class ClipResult:
    """One clip's verdict.

    Attributes:
        family: VBVR family id.
        variant: Natural variant id.
        sample: Sample index.
        verdict: OK, ANSWER_FAINT, ANGLE_DRIFT or UNMEASURABLE.
        measures: Family-specific numbers behind the verdict.
        notes: Anything that qualifies the reading.
    """

    family: str
    variant: str
    sample: int
    verdict: str
    measures: dict[str, Any] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-ready mapping."""
        return {
            "family": self.family,
            "variant": self.variant,
            "sample": self.sample,
            "verdict": self.verdict,
            "measures": self.measures,
            "notes": self.notes,
        }


def extract_frame(video: Path, index: int, destination: Path) -> np.ndarray:
    """Decode one frame of a clip as an RGB float array.

    Args:
        video: Clip to read.
        index: Zero-based frame number.
        destination: Scratch PNG path.

    Returns:
        (H, W, 3) float array in 0..255.
    """
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-i",
            str(video),
            "-vf",
            f"select=eq(n\\,{index})",
            "-frames:v",
            "1",
            str(destination),
        ],
        check=True,
    )
    return np.array(Image.open(destination).convert("RGB")).astype(float)


def frame_count(video: Path) -> int:
    """Return a clip's frame count."""
    out = subprocess.run(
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
        check=True,
        capture_output=True,
        text=True,
    )
    return int(out.stdout.strip().split(",")[0])


def hue_mask(image: np.ndarray, colour: Sequence[float]) -> np.ndarray:
    """Mask pixels whose hue matches ``colour`` above the saturation and value floors.

    Args:
        image: RGB array in 0..255.
        colour: Target 0-255 RGB.

    Returns:
        Boolean mask.
    """
    c = image / 255.0
    mx, mn = c.max(2), c.min(2)
    delta = mx - mn
    saturation = np.where(mx > 0, delta / np.maximum(mx, 1e-6), 0.0)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    hue = np.zeros(c.shape[:2])
    red, green, blue = mx == r, (mx == g) & (mx != r), (mx == b) & (mx != r) & (mx != g)
    safe = np.where(delta == 0, 1.0, delta)
    with np.errstate(invalid="ignore", divide="ignore"):
        hue[red] = (((g - b)[red] / safe[red]) % 6) / 6
        hue[green] = (((b - r)[green] / safe[green]) + 2) / 6
        hue[blue] = (((r - g)[blue] / safe[blue]) + 4) / 6
    target = colorsys.rgb_to_hsv(*[v / 255 for v in colour])[0]
    distance = np.minimum(np.abs(hue - target), 1.0 - np.abs(hue - target))
    return (distance < HUE_TOLERANCE) & (saturation > SATURATION_FLOOR) & (mx > VALUE_FLOOR)


def centreline_angle(
    mask: np.ndarray, weight: np.ndarray, lo: int, hi: int
) -> tuple[float | None, int]:
    """Fit the angle of a narrow bright streak between two rows.

    Uses the brightest core of each row rather than its centre of mass: a glow is wide and
    a centre of mass drifts with it, while the core sits on the beam itself.

    Args:
        mask: Foreground mask.
        weight: Brightness of the foreground, same shape.
        lo: First row to fit.
        hi: Last row, exclusive.

    Returns:
        (degrees from vertical, rows used) or (None, rows) if too few rows.
    """
    points = []
    for y in range(lo, hi):
        row = np.where(mask[y], weight[y], 0.0)
        peak = row.max()
        if peak <= 0:
            continue
        if peak < CORE_MIN_DELTA:
            continue
        index = np.nonzero(row >= peak * 0.98)[0]
        if len(index) == 0 or len(index) > 40:
            continue
        points.append((y, float(index.mean())))
    if len(points) < 40:
        return None, len(points)
    array = np.array(points)
    slope = np.polyfit(array[:, 0], array[:, 1], 1)[0]
    return math.degrees(math.atan(slope)), len(points)


def verify_o17(
    clip: Path, plate: np.ndarray, abstract: Path, metadata: dict[str, Any], scratch: Path
) -> ClipResult:
    """Check that O-17's mixed colour is still readable in the final frame."""
    mixture = metadata["parameters"]["objects"][-1]["color"]
    last = frame_count(clip) - 1
    final = extract_frame(clip, last, scratch / "clip.png")
    reference = extract_frame(abstract, frame_count(abstract) - 1, scratch / "abs.png")
    foreground = np.abs(final - plate).max(2) > FOREGROUND_DELTA
    clip_px = int((hue_mask(final, mixture) & foreground).sum())
    abstract_px = int(hue_mask(reference, mixture).sum())
    ratio = clip_px / abstract_px if abstract_px else float("nan")
    verdict = "OK" if abstract_px and ratio >= OCCLUSION_RATIO else "ANSWER_FAINT"
    if not abstract_px:
        verdict = "UNMEASURABLE"
    return ClipResult(
        family="O-17",
        variant=clip.parent.parent.name,
        sample=int(clip.parent.name),
        verdict=verdict,
        measures={
            "mixture_rgb": list(mixture),
            "clip_pixels": clip_px,
            "abstract_pixels": abstract_px,
            "ratio": round(ratio, 4) if abstract_px else None,
            "bar": OCCLUSION_RATIO,
        },
    )


def measure_beam(
    clip: Path, plate: np.ndarray, scratch: Path, tag: str
) -> tuple[dict[str, Any], list[str]]:
    """Fit the incident and refracted angles of one clip's beam.

    Args:
        clip: Clip to measure.
        plate: The clip's plate, subtracted to isolate the foreground.
        scratch: Scratch directory.
        tag: Scratch filename prefix, so two arms can be measured side by side.

    Returns:
        (measures, notes). ``measures`` has ``incident``/``refracted`` angles in degrees,
        or None where the fit had too few rows.
    """
    last = frame_count(clip) - 1
    final = extract_frame(clip, last, scratch / f"{tag}.png")
    difference = np.abs(final - plate)
    foreground = difference.max(2) > FOREGROUND_DELTA
    weight = difference.mean(2)
    rows = np.nonzero(foreground.any(axis=1))[0]
    if len(rows) < 120:
        return {}, ["beam not separable from the plate"]
    # Locate the interface from the PLATE, not from the beam. Finding it as the kink in
    # the beam was tried and fails: the bend is only about three degrees, so one straight
    # line fits almost as well as two and the residual minimum is flat -- on sample 00 it
    # put the interface at row 850 against a true 530, and the "incident" fit then spanned
    # both segments and read 5.60 against a metadata 6.876. The medium's surface is a
    # strong horizontal edge in the plate and does not move with the beam.
    top, bottom = int(rows.min()), int(rows.max())
    profile = plate.mean(axis=(1, 2))
    gradient = np.abs(np.diff(profile))
    lo_search, hi_search = plate.shape[0] // 4, 3 * plate.shape[0] // 4
    split = int(np.argmax(gradient[lo_search:hi_search])) + lo_search
    if not (top + 60 < split < bottom - 60):
        return (
            {"interface_row": split, "beam_rows": [top, bottom]},
            ["interface edge falls outside the beam's run"],
        )

    measures: dict[str, Any] = {"interface_row": int(split), "beam_rows": [top, bottom]}
    notes: list[str] = []
    # The refracted fit starts well below the interface rather than just under it. The
    # interface edge in the plate is a few rows off the beam's actual kink, and including
    # those rows mixes the steeper incident segment into the refracted fit -- which biases
    # it upward by an amount that grows with the gap between the two angles.
    windows = {
        "incident": (top + 12, split - 12),
        "refracted": (max(split + 12, int(top + 0.45 * (bottom - top))), bottom - 12),
    }
    for label, (lo, hi) in windows.items():
        angle, used = centreline_angle(foreground, weight, lo, hi)
        if angle is None:
            measures[label] = None
            notes.append(f"{label}: only {used} usable rows")
            continue
        measures[label] = {"fitted": round(abs(angle), 4), "rows": used}
    return measures, notes


def verify_o18(
    clip: Path,
    plate: np.ndarray,
    metadata: dict[str, Any],
    scratch: Path,
    reference: Path | None = None,
) -> ClipResult:
    """Check that re-authoring the beam did not move the answer."""
    parameters = metadata["parameters"]
    expected = {
        "incident": float(parameters["theta_incident_degrees"]),
        "refracted": float(parameters["theta_refracted_degrees"]),
    }
    measures, notes = measure_beam(clip, plate, scratch, "clip")
    variant, sample = clip.parent.parent.name, int(clip.parent.name)
    if not measures.get("refracted"):
        return ClipResult("O-18", variant, sample, "UNMEASURABLE", measures, notes)

    measures["expected"] = expected
    # Diagnostic only: how far the SHIPPED renderer draws from its own metadata.
    measures["metadata_error_degrees"] = {
        k: round(abs(measures[k]["fitted"] - expected[k]), 4)
        for k in ("incident", "refracted")
        if measures.get(k)
    }

    if reference is None or not reference.is_file():
        notes.append("no shipped arm for this sample; verdict is on metadata alone")
        worst = max(measures["metadata_error_degrees"].values())
        verdict = "OK" if worst <= METADATA_TOLERANCE_DEGREES else "ANGLE_DRIFT"
        measures["verdict_basis"] = "metadata"
        return ClipResult("O-18", variant, sample, verdict, measures, notes)

    ref_measures, ref_notes = measure_beam(reference, plate, scratch, "ref")
    notes.extend(f"reference: {n}" for n in ref_notes)
    if not ref_measures.get("refracted"):
        measures["verdict_basis"] = "metadata"
        worst = max(measures["metadata_error_degrees"].values())
        return ClipResult(
            "O-18",
            variant,
            sample,
            "OK" if worst <= METADATA_TOLERANCE_DEGREES else "ANGLE_DRIFT",
            measures,
            notes,
        )

    measures["reference"] = {
        k: ref_measures[k]["fitted"] for k in ("incident", "refracted") if ref_measures.get(k)
    }
    measures["reference_delta_degrees"] = {
        k: round(abs(measures[k]["fitted"] - ref_measures[k]["fitted"]), 4)
        for k in ("incident", "refracted")
        if measures.get(k) and ref_measures.get(k)
    }
    measures["verdict_basis"] = "shipped arm"
    worst = max(measures["reference_delta_degrees"].values())
    verdict = "OK" if worst <= ANGLE_TOLERANCE_DEGREES else "ANGLE_DRIFT"
    return ClipResult("O-18", variant, sample, verdict, measures, notes)


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch-root", type=Path, required=True)
    parser.add_argument("--abstract-root", type=Path, required=True)
    parser.add_argument("--plate-root", type=Path, required=True)
    parser.add_argument(
        "--reference-root",
        type=Path,
        default=None,
        help=(
            "Root of the shipped (v1) arm, laid out like --batch-root. Where a matching "
            "clip exists the verdict is the PAIRED delta against it; otherwise the clip "
            "falls back to the looser metadata bar and says so."
        ),
    )
    parser.add_argument("--out", type=Path, required=True)
    return parser.parse_args()


def main() -> None:
    """Verify every clip found under the batch root."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    results: list[ClipResult] = []
    plates: dict[tuple[str, str], np.ndarray] = {}

    with tempfile.TemporaryDirectory(prefix="verify-v2-") as directory:
        scratch = Path(directory)
        for clip in sorted(args.batch_root.glob("*/*/*/arm_c.mp4")):
            sample_dir = clip.parent
            variant = sample_dir.parent.name
            family = sample_dir.parent.parent.name
            sample = int(sample_dir.name)
            key = (family, variant)
            if key not in plates:
                path = args.plate_root / family / "00" / "variants" / variant / "edited_plate.png"
                plates[key] = np.array(Image.open(path).convert("RGB")).astype(float)
            abstract_dir = args.abstract_root / family / f"{sample:02d}" / "abstract"
            metadata_path = abstract_dir / "metadata.json"
            metadata = json.loads(metadata_path.read_text())
            if family == "O-17":
                abstract = abstract_dir / "ground_truth.mp4"
                result = verify_o17(clip, plates[key], abstract, metadata, scratch)
            elif family == "O-18":
                reference = None
                if args.reference_root is not None:
                    candidate = (
                        args.reference_root / family / variant / f"{sample:02d}" / "arm_c.mp4"
                    )
                    reference = candidate if candidate.is_file() else None
                result = verify_o18(clip, plates[key], metadata, scratch, reference)
            else:
                result = ClipResult(
                    family,
                    variant,
                    sample,
                    "UNMEASURABLE",
                    {},
                    ["no instrument for this family"],
                )
            results.append(result)
            logger.info("%s/%s/%02d -> %s", family, variant, sample, result.verdict)

    tally: dict[str, int] = {}
    for result in results:
        tally[result.verdict] = tally.get(result.verdict, 0) + 1
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(
            {
                "clips": len(results),
                "tally": tally,
                "thresholds": {
                    "hue_tolerance": HUE_TOLERANCE,
                    "saturation_floor": SATURATION_FLOOR,
                    "value_floor": VALUE_FLOOR,
                    "occlusion_ratio": OCCLUSION_RATIO,
                    "angle_tolerance_degrees": ANGLE_TOLERANCE_DEGREES,
                    "metadata_tolerance_degrees": METADATA_TOLERANCE_DEGREES,
                    "foreground_delta": FOREGROUND_DELTA,
                },
                "results": [r.to_dict() for r in results],
            },
            indent=2,
        )
        + "\n"
    )
    logger.info("wrote %s: %d clips, %s", args.out, len(results), tally)


if __name__ == "__main__":
    main()
