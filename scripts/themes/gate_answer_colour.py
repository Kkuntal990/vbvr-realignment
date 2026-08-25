"""Gate a natural staging on whether the evaluator can still SEE the answer.

Most VBVR evaluators threshold on colour, so a staging is only valid if the
answer-carrying object still presents its metadata hue as one compact, unoccluded blob.
Re-dressing that object in domain-realistic form quietly breaks this: a tote lip built one
box larger than the tote body hid 84% of the answer colour from a nadir camera and looked
completely fine (measured 2026-08-23, `factory_floor` v2).

The abstract render of the SAME item is the reference: there the colour is correct by
construction, so every count is reported as a ratio against it rather than against a
threshold invented here.

Two failure modes are separated, because they need different fixes:

* ``OCCLUDED``   -- the blob shrank. Something is covering the object.
* ``DISTRACTOR`` -- the blob is fine but other scenery now shares the hue, so a
  colour-thresholding evaluator has a second candidate. As damaging as occlusion, and
  invisible if you only count total matching pixels.

Usage::

    python scripts/themes/gate_answer_colour.py \
        --render-root /outputs/theme-smoke/natural-v9 \
        --abstract-root /outputs/theme-real-v3-workspace/outputs/theme-smoke/review-v2 \
        --out outputs/analysis/gate_answer_colour.json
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
from typing import Any, Sequence

import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

# Hue tolerance is wide because non-colour families render through AgX, which shifts hue
# several degrees; the saturation and value floors are what actually reject background.
HUE_TOLERANCE = 0.055
SATURATION_FLOOR = 0.22
VALUE_FLOOR = 0.12
# Below this fraction of the abstract's blob the object is being covered.
OCCLUSION_RATIO = 0.45
# Above this much colour outside the main blob, a same-hue distractor exists.
DISTRACTOR_RATIO = 0.35
# A blob this small is noise, not an object.
MIN_BLOB_PIXELS = 40
# The component labeller is a pure-python flood fill (scipy is absent from the render
# image). It is fast for the tens of thousands of pixels a real object produces, but a
# mask that swallows the frame would hang it, so that case is reported instead of run.
MAX_LABELLED_PIXELS = 250_000


@dataclass
class ColourReading:
    """One (item, frame, object) measurement."""

    family: str
    variant: str
    frame: int
    symbol: str
    colour: tuple[int, int, int]
    total_px: int
    blob_px: int
    blob_centroid: tuple[float, float] | None
    outside_px: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "family": self.family,
            "variant": self.variant,
            "frame": self.frame,
            "symbol": self.symbol,
            "colour": list(self.colour),
            "total_px": self.total_px,
            "blob_px": self.blob_px,
            "blob_centroid": list(self.blob_centroid) if self.blob_centroid else None,
            "outside_px": self.outside_px,
        }


@dataclass
class VariantVerdict:
    """The gate's decision for one staged variant."""

    family: str
    variant: str
    blob_ratio: float
    distractor_ratio: float
    verdict: str
    detail: str
    readings: list[ColourReading] = field(default_factory=list)
    unmeasurable_symbols: list[str] = field(default_factory=list)
    per_symbol_ratio: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "family": self.family,
            "variant": self.variant,
            "blob_ratio": round(self.blob_ratio, 4),
            "distractor_ratio": round(self.distractor_ratio, 4),
            "verdict": self.verdict,
            "detail": self.detail,
            "unmeasurable_symbols": self.unmeasurable_symbols,
            "per_symbol_ratio": {k: round(v, 4) for k, v in self.per_symbol_ratio.items()},
            "readings": [r.to_dict() for r in self.readings],
        }


def answer_objects(metadata: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the metadata entries that carry an answer colour.

    Args:
        metadata: Parsed abstract ``metadata.json``.

    Returns:
        Object dicts that have a ``color`` field.
    """
    parameters = metadata.get("parameters", metadata)
    candidates: list[dict[str, Any]] = []
    for key in ("objects", "rewards"):
        for entry in parameters.get(key, []) or []:
            if isinstance(entry, dict) and "color" in entry:
                candidates.append(entry)
    return candidates


def colour_mask(image: np.ndarray, colour: Sequence[int]) -> np.ndarray:
    """Mask pixels whose hue matches ``colour``, above saturation and value floors.

    Matching on hue rather than RGB distance is deliberate: the beauty pass goes through a
    view transform that moves value and saturation far more than it moves hue.

    Args:
        image: HxWx3 uint8-valued array.
        colour: Target RGB.

    Returns:
        Boolean HxW mask.
    """
    target_h, target_s, target_v = colorsys.rgb_to_hsv(*(c / 255.0 for c in colour))
    arr = image.astype(np.float32) / 255.0
    maximum = arr.max(axis=2)
    minimum = arr.min(axis=2)
    delta = maximum - minimum
    saturation = np.where(maximum > 0, delta / np.maximum(maximum, 1e-6), 0.0)

    hue = np.zeros_like(maximum)
    safe = delta > 1e-6
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    with np.errstate(invalid="ignore"):
        red_max = safe & (maximum == r)
        green_max = safe & (maximum == g) & ~red_max
        blue_max = safe & ~red_max & ~green_max
        hue[red_max] = ((g - b)[red_max] / delta[red_max]) % 6.0
        hue[green_max] = ((b - r)[green_max] / delta[green_max]) + 2.0
        hue[blue_max] = ((r - g)[blue_max] / delta[blue_max]) + 4.0
    hue = hue / 6.0

    # Hue is circular: 0.99 and 0.01 are neighbours, not opposites.
    distance = np.minimum(np.abs(hue - target_h), 1.0 - np.abs(hue - target_h))
    if target_s < SATURATION_FLOOR:
        # A desaturated target (near-grey or near-white) has no meaningful hue; fall back
        # to value proximity so the gate does not silently match the whole frame.
        return np.abs(maximum - target_v) < 0.12
    return (distance < HUE_TOLERANCE) & (saturation > SATURATION_FLOOR) & (maximum > VALUE_FLOOR)


def largest_blob(mask: np.ndarray) -> tuple[int, tuple[float, float] | None]:
    """Return the pixel count and centroid of the largest 8-connected component.

    Implemented directly rather than via scipy, which is absent from the render image.

    Args:
        mask: Boolean HxW mask.

    Returns:
        (pixel count, centroid as (x, y)) or (0, None) when the mask is empty.
    """
    if not mask.any():
        return 0, None
    if int(mask.sum()) > MAX_LABELLED_PIXELS:
        # Saturated: the colour matched a quarter of the frame. Labelling this would be
        # slow and the answer would be meaningless anyway -- surface it as a failure.
        return -1, None
    labels = np.zeros(mask.shape, dtype=np.int32)
    current = 0
    best_size, best_centroid = 0, None
    coords = np.argwhere(mask)
    height, width = mask.shape
    for start_y, start_x in coords:
        if labels[start_y, start_x]:
            continue
        current += 1
        stack = [(int(start_y), int(start_x))]
        labels[start_y, start_x] = current
        size, sum_x, sum_y = 0, 0.0, 0.0
        while stack:
            y, x = stack.pop()
            size += 1
            sum_x += x
            sum_y += y
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < height and 0 <= nx < width and mask[ny, nx] and not labels[ny, nx]:
                        labels[ny, nx] = current
                        stack.append((ny, nx))
        if size > best_size:
            best_size = size
            best_centroid = (sum_x / size, sum_y / size)
    return best_size, best_centroid


def extract_frames(video: Path, indices: Sequence[int], destination: Path) -> dict[int, Path]:
    """Pull specific frames out of a clip as PNGs.

    Args:
        video: Source clip.
        indices: Frame numbers to extract.
        destination: Directory to write into.

    Returns:
        Mapping of frame index to written path.
    """
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise FileNotFoundError("ffmpeg was not found")
    written: dict[int, Path] = {}
    for index in indices:
        out = destination / f"{video.parent.name}_{index:04d}.png"
        subprocess.run(
            [
                ffmpeg,
                "-v",
                "error",
                "-y",
                "-i",
                str(video),
                "-vf",
                f"select=eq(n\\,{index})",
                "-vsync",
                "0",
                str(out),
            ],
            check=True,
        )
        if out.is_file():
            written[index] = out
    return written


def frame_count(video: Path) -> int:
    """Return the clip's frame count via ffprobe, falling back to a decode count."""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise FileNotFoundError("ffprobe was not found")
    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=nb_frames",
            "-of",
            "csv=p=0",
            str(video),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    text = result.stdout.strip()
    if text.isdigit() and int(text) > 0:
        return int(text)
    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-count_frames",
            "-select_streams",
            "v:0",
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
    return int(result.stdout.strip() or 0)


def measure(
    video: Path, objects: Sequence[dict[str, Any]], family: str, variant: str, scratch: Path
) -> list[ColourReading]:
    """Measure answer-colour presence on the first, middle and final frames.

    Sampling three frames rather than one matters: an object can be unoccluded at its start
    position and covered at its resting position, or vice versa.

    Args:
        video: Clip to measure.
        objects: Metadata objects carrying colours.
        family: Family id.
        variant: Variant id, or "abstract".
        scratch: Directory for extracted frames.

    Returns:
        One reading per (frame, object).
    """
    total = frame_count(video)
    if total <= 0:
        return []
    indices = sorted({0, total // 2, total - 1})
    frames = extract_frames(video, indices, scratch)
    readings: list[ColourReading] = []
    for index, path in frames.items():
        image = np.asarray(Image.open(path).convert("RGB"))
        for entry in objects:
            colour = tuple(int(c) for c in entry["color"][:3])
            mask = colour_mask(image, colour)
            blob_px, centroid = largest_blob(mask)
            readings.append(
                ColourReading(
                    family=family,
                    variant=variant,
                    frame=index,
                    symbol=str(entry.get("symbol", entry.get("id", "object"))),
                    colour=colour,
                    total_px=int(mask.sum()),
                    blob_px=blob_px,
                    blob_centroid=centroid,
                    outside_px=int(mask.sum()) - blob_px,
                )
            )
    return readings


def judge(
    family: str,
    variant: str,
    staged: Sequence[ColourReading],
    reference: Sequence[ColourReading],
) -> VariantVerdict:
    """Compare a staged variant against the abstract reading of the same item.

    **The reference decides what is measurable.** Some metadata entries carry a colour but
    are never drawn -- O-39's ``path`` is the solution polyline, which the renderer
    deliberately does not show -- so matching its hue sweeps up half the frame. Those
    symbols are excluded here rather than scored, because a symbol the reference itself
    cannot resolve produces a ratio that means nothing.

    Args:
        family: Family id.
        variant: Variant id.
        staged: Readings from the natural staging.
        reference: Readings from the abstract render.

    Returns:
        The verdict, carrying the per-symbol ratios so a failure is actionable.
    """

    def best_by_symbol(readings: Sequence[ColourReading]) -> tuple[dict[str, int], set[str]]:
        """Best blob per symbol, plus the symbols that saturated.

        The saturation sentinel is -1 and must be tracked separately: folding it through
        ``max`` turns it into 0, which reads as "occluded" and hides the real cause.
        """
        best: dict[str, int] = {}
        saturated: set[str] = set()
        for r in readings:
            if r.blob_px < 0:
                saturated.add(r.symbol)
                continue
            best[r.symbol] = max(best.get(r.symbol, 0), r.blob_px)
        return best, saturated

    reference_best, reference_saturated = best_by_symbol(reference)
    staged_best, staged_saturated = best_by_symbol(staged)

    measurable = {
        symbol
        for symbol, value in reference_best.items()
        if value >= MIN_BLOB_PIXELS and symbol not in reference_saturated
    }
    unmeasurable = sorted(
        set(reference_best) | reference_saturated | set(staged_best) | staged_saturated
    )
    unmeasurable = [symbol for symbol in unmeasurable if symbol not in measurable]

    if not measurable:
        return VariantVerdict(
            family,
            variant,
            0.0,
            0.0,
            "UNMEASURABLE",
            "the abstract reference resolves no answer colour as a compact blob "
            f"(symbols: {', '.join(unmeasurable) or 'none'}), so no ratio here would mean "
            "anything",
            list(staged),
            unmeasurable,
        )

    per_symbol = {
        symbol: (
            -1.0
            if symbol in staged_saturated
            else staged_best.get(symbol, 0) / reference_best[symbol]
        )
        for symbol in sorted(measurable)
    }

    # A symbol that saturated in the staging but not in the reference is the worst case:
    # the staging painted the scene the answer's colour.
    if any(value < 0 for value in per_symbol.values()):
        swamped = [s for s, v in per_symbol.items() if v < 0]
        return VariantVerdict(
            family,
            variant,
            0.0,
            1.0,
            "SATURATED",
            f"{', '.join(swamped)} matched more than a quarter of the frame in the staging "
            "but not in the abstract -- scenery has been given the answer colour",
            list(staged),
            unmeasurable,
            per_symbol,
        )

    # The weakest measurable symbol governs: if any one marker is unreadable the task is.
    blob_ratio = float(min(per_symbol.values()))

    relevant = [r for r in staged if r.symbol in measurable and r.blob_px >= 0]
    outside = sum(r.outside_px for r in relevant)
    inside = sum(r.blob_px for r in relevant)
    distractor_ratio = float(outside / max(inside + outside, 1))

    weakest = min(per_symbol, key=lambda k: per_symbol[k])
    if blob_ratio < OCCLUSION_RATIO:
        verdict, detail = (
            "OCCLUDED",
            (
                f"'{weakest}' shows {blob_ratio:.0%} of the abstract's blob; something in the "
                "staging is covering it"
            ),
        )
    elif distractor_ratio > DISTRACTOR_RATIO:
        verdict, detail = (
            "DISTRACTOR",
            (
                f"{distractor_ratio:.0%} of answer-colour pixels sit outside the marker blobs; "
                "scenery shares the hue and a colour-thresholding evaluator has a rival target"
            ),
        )
    else:
        verdict, detail = (
            "OK",
            (
                f"weakest symbol '{weakest}' at {blob_ratio:.0%} of abstract, "
                f"{distractor_ratio:.0%} of hue outside the blobs"
            ),
        )
    return VariantVerdict(
        family,
        variant,
        blob_ratio,
        distractor_ratio,
        verdict,
        detail,
        list(staged),
        unmeasurable,
        per_symbol,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render-root", type=Path, required=True)
    parser.add_argument("--abstract-root", type=Path, required=True)
    parser.add_argument("--families", default="")
    parser.add_argument("--variants", default="")
    parser.add_argument("--sample-index", type=int, default=0)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    families = [f.strip() for f in args.families.split(",") if f.strip()]
    wanted = {v.strip() for v in args.variants.split(",") if v.strip()}
    verdicts: list[VariantVerdict] = []

    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        for family_dir in sorted(args.render_root.iterdir()):
            if not family_dir.is_dir():
                continue
            family = family_dir.name
            if families and family not in families:
                continue
            abstract_dir = args.abstract_root / family / f"{args.sample_index:02d}" / "abstract"
            meta_path = abstract_dir / "metadata.json"
            if not meta_path.is_file():
                logger.warning("no abstract metadata for %s, skipping", family)
                continue
            objects = answer_objects(json.loads(meta_path.read_text()))
            if not objects:
                logger.warning("%s carries no colour-bearing objects, skipping", family)
                continue
            reference = measure(
                abstract_dir / "ground_truth.mp4", objects, family, "abstract", scratch
            )
            variants_dir = family_dir / f"{args.sample_index:02d}" / "variants"
            if not variants_dir.is_dir():
                logger.warning("no variants under %s", variants_dir)
                continue
            for variant_dir in sorted(variants_dir.iterdir()):
                if wanted and variant_dir.name not in wanted:
                    continue
                clip = variant_dir / "ground_truth.mp4"
                if not clip.is_file():
                    continue
                staged = measure(clip, objects, family, variant_dir.name, scratch)
                verdict = judge(family, variant_dir.name, staged, reference)
                verdicts.append(verdict)
                logger.info(
                    "%-6s %-22s %-12s blob %.2f  outside %.2f",
                    family,
                    variant_dir.name,
                    verdict.verdict,
                    verdict.blob_ratio,
                    verdict.distractor_ratio,
                )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    summary = {
        "thresholds": {
            "hue_tolerance": HUE_TOLERANCE,
            "occlusion_ratio": OCCLUSION_RATIO,
            "distractor_ratio": DISTRACTOR_RATIO,
        },
        "counts": {
            name: sum(1 for v in verdicts if v.verdict == name)
            for name in ("OK", "OCCLUDED", "DISTRACTOR", "SATURATED", "UNMEASURABLE")
        },
        "variants": [v.to_dict() for v in verdicts],
    }
    args.out.write_text(json.dumps(summary, indent=2) + "\n")
    logger.info("wrote %s -- %s", args.out, summary["counts"])


if __name__ == "__main__":
    main()
