"""Conservative, offline first-frame geometry audit for two flat selector families.

This is a geometry veto, not an image-quality or semantic-fidelity evaluator. It
abstains unless colored components, row topology and correspondence remain stable
under several segmentation thresholds. It never edits or registers either image:
registration would hide the layout changes this audit is intended to detect.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

VERSION = "selector-reference-geometry-v1"
SUPPORTED_FAMILIES = {"G-131", "G-134"}
COLOR_HUES = {"red": 0, "green": 60, "blue": 120}
THRESHOLDS = ((False, 75, 55), (False, 110, 65), (True, 145, 75))
POSITION_TOLERANCE = 0.035
SIZE_TOLERANCE = 0.28
CORRECTION_SCENE = (
    "Use an orthographic overhead view of the task plane. Preserve the full native "
    "object layout inside the authoritative active image, with no perspective "
    "reframing or space reserved by moving or enlarging task objects. Place natural "
    "background details only in unused native image areas. Keep the source colors, "
    "object count and shape identities clearly distinguishable. Keep background "
    "props in neutral cream, gray and brown tones; reserve strongly saturated "
    "source red, green and blue colors for the task shapes. "
)


class Abstain(ValueError):
    """Evidence is insufficient for an automatic geometric decision."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _mask(hsv, color, *, source=False, tight=False, saturation=75, value=55):
    hue = hsv[:, :, 0].astype(np.int16)
    if source:
        delta = np.abs(hue - COLOR_HUES[color])
        hue_ok = np.minimum(delta, 180 - delta) <= 6
    elif color == "blue":
        low, high = (98, 132) if tight else (90, 138)
        hue_ok = (hue >= low) & (hue <= high)
    elif color == "green":
        low, high = (42, 78) if tight else (35, 85)
        hue_ok = (hue >= low) & (hue <= high)
    else:
        width = 12 if tight else 18
        hue_ok = (hue <= width) | (hue >= 180 - width)
    return hue_ok & (hsv[:, :, 1] >= saturation) & (hsv[:, :, 2] >= value)


def _components(hsv, colors, *, source=False, threshold=THRESHOLDS[0]):
    tight, saturation, value = threshold
    height, width = hsv.shape[:2]
    components = []
    for color in colors:
        mask = _mask(
            hsv,
            color,
            source=source,
            tight=tight,
            saturation=saturation,
            value=value,
        )
        total, _, stats, _ = cv2.connectedComponentsWithStats(mask.astype("uint8"), 8)
        # At native 1024 and reference 720 resolution the smallest true object
        # has >100 pixels. Eight pixels ignores isolated compression noise only;
        # even small similarly colored background components force abstention.
        for index in range(1, total):
            x, y, w, h, area = (int(v) for v in stats[index])
            if area <= 8:
                continue
            if min(w, h) < 4 or not 0.30 <= area / (w * h) <= 1:
                raise Abstain("Colored component is fragmented or noncompact")
            if not 0.55 <= w / h <= 1.65 or max(w / width, h / height) > 0.20:
                raise Abstain("Colored background or unsuitable object geometry")
            if x <= 0 or y <= 0 or x + w >= width or y + h >= height:
                raise Abstain("Colored component touches the active-image boundary")
            components.append(
                {
                    "color": color,
                    "bbox_pixels": [x, y, w, h],
                    "bbox": [x / width, y / height, w / width, h / height],
                    "center": [(x + (w - 1) / 2) / width, (y + (h - 1) / 2) / height],
                    "size": [w / width, h / height],
                    "fill_fraction": area / (w * h),
                    "area_pixels": area,
                }
            )
    return components


def _ordered(components, *, source=False):
    if len(components) not in (6, 7):
        raise Abstain(f"Expected 6 or 7 isolated objects; observed {len(components)}")
    rows = sorted(components, key=lambda c: c["center"][1])
    top, bottom = rows[:3], rows[3:]
    if min(c["center"][1] for c in bottom) - max(c["center"][1] for c in top) < 0.10:
        raise Abstain("Two distinct selector rows cannot be identified")
    ordered = []
    for row_name, row, expected_y in (("sequence", top, 0.25), ("candidate", bottom, 0.75)):
        row.sort(key=lambda c: c["center"][0])
        if np.ptp([c["center"][1] for c in row]) > 0.055:
            raise Abstain("Objects are not aligned in two unambiguous rows")
        if min(np.diff([c["center"][0] for c in row])) < 0.08:
            raise Abstain("Horizontal object ordering is ambiguous")
        for index, component in enumerate(row):
            if source and (
                abs(component["center"][1] - expected_y) > 0.015
                or abs(component["center"][0] - (index + 1) / (len(row) + 1)) > 0.015
            ):
                raise Abstain("Native first frame does not have the supported selector layout")
            ordered.append({**component, "object_id": f"{row_name}-{index + 1}"})
    return ordered


def _source_components(rgb):
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    plain = (hsv[:, :, 1] < 30) & (hsv[:, :, 2] > 205)
    if float(plain.mean()) < 0.94:
        raise Abstain("Native source does not have a sufficiently plain pale background")
    saturated = (hsv[:, :, 1] >= 120) & (hsv[:, :, 2] >= 70)
    covered = np.zeros(saturated.shape, dtype=bool)
    for color in COLOR_HUES:
        covered |= _mask(hsv, color, source=True, saturation=120, value=70)
    unsupported = saturated & ~covered
    _, _, unsupported_stats, _ = cv2.connectedComponentsWithStats(unsupported.astype("uint8"), 8)
    # Native MPEG edges occasionally contain isolated orange/magenta pixels.
    # Permit at most 16 total and no component larger than the noise floor.
    if int(unsupported.sum()) > 16 or any(s[4] > 8 for s in unsupported_stats[1:]):
        raise Abstain("Native source contains unsupported foreground colors")
    objects = _ordered(
        _components(hsv, COLOR_HUES, source=True, threshold=(True, 120, 70)), source=True
    )
    for obj in objects:
        if abs(obj["size"][0] / obj["size"][1] - 1) > 0.12:
            raise Abstain("Native shapes are not the supported near-square-bounds symbols")
    return objects


def _scene_correction(item):
    details = item.get("natural_domain", {}).get("background_details", [])
    return CORRECTION_SCENE + (
        "Retain these concrete background props in neutral tones and unused native areas: "
        + ", ".join(details)
        + ". "
        if details
        else ""
    )


def _layout_correction(objects, item):
    return _scene_correction(item) + " ".join(
        f"Set {obj['object_id']} ({obj['color']}) bounding-box center to "
        f"({obj['center'][0]:.4f}, {obj['center'][1]:.4f}) and width/height "
        f"to ({obj['size'][0]:.4f}, {obj['size'][1]:.4f}), all normalized "
        "inside the active image."
        for obj in objects
    )


def source_layout(source: Path, item: dict) -> dict:
    """Return pinned native layout instructions before any image generation.

    This is an optional source-only measurement. A false ``source_eligible`` means
    callers should omit these quantitative instructions, not invent coordinates.
    """
    result = {
        "version": VERSION,
        "family": item.get("family"),
        "sample": item.get("sample"),
        "source_sha256": item.get("source_sha256"),
        "source_eligible": False,
        "status": "abstain",
    }
    stage = "family"
    try:
        if item.get("family") not in SUPPORTED_FAMILIES:
            raise Abstain("Family is outside the explicit G-131/G-134 allowlist")
        stage = "source_pinning"
        if not item.get("source_sha256") or _sha256(Path(source)) != item["source_sha256"]:
            raise Abstain("Native video does not match its frozen source SHA-256")
        stage = "native_decode"
        capture = cv2.VideoCapture(str(source))
        try:
            ok, bgr = capture.read()
        finally:
            capture.release()
        if not ok:
            raise Abstain("Cannot decode the native first frame")
        stage = "source_geometry"
        native = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        objects = _source_components(native)
        box = item["box"]
        if native.shape[:2] != (box["source_height"], box["source_width"]):
            raise Abstain("Native dimensions differ from the authoritative active box")
        result.update(
            status="eligible",
            source_eligible=True,
            source_objects=objects,
            active_box=box,
            correction=_layout_correction(objects, item),
        )
    except (Abstain, OSError, KeyError, ValueError, TypeError, cv2.error) as exc:
        result.update(reason=str(exc), abstention_stage=stage)
    return result


def _compare(native, reference_rgb, box, scene_correction=CORRECTION_SCENE):
    colors = sorted({c["color"] for c in native})
    x, y, width, height = (int(box[k]) for k in ("x", "y", "width", "height"))
    cropped = reference_rgb[y : y + height, x : x + width]
    hsv = cv2.cvtColor(cropped, cv2.COLOR_RGB2HSV)
    trials = []
    for threshold in THRESHOLDS:
        objects = _ordered(_components(hsv, colors, threshold=threshold))
        if len(objects) != len(native):
            raise Abstain("Reference object count differs across source or thresholds")
        for expected, observed in zip(native, objects, strict=True):
            if expected["color"] != observed["color"]:
                raise Abstain("Row ordering does not establish color-preserving correspondence")
            if abs(expected["fill_fraction"] - observed["fill_fraction"]) > 0.22:
                raise Abstain("Color component shape differs too much to identify confidently")
        trials.append(objects)

    matches = []
    failures = []
    corrections = []
    for index, expected in enumerate(native):
        observations = [trial[index] for trial in trials]
        centers = np.array([o["center"] for o in observations])
        sizes = np.array([o["size"] for o in observations])
        center, size = np.median(centers, axis=0), np.median(sizes, axis=0)
        if np.max(np.ptp(centers, axis=0)) > 0.006:
            raise Abstain("Component center is unstable across segmentation thresholds")
        if np.max(np.ptp(sizes, axis=0) / size) > 0.18:
            raise Abstain("Component boundary is unstable across segmentation thresholds")
        delta = center - np.array(expected["center"])
        ratios = size / np.array(expected["size"])
        position_error = bool(np.max(np.abs(delta)) > POSITION_TOLERANCE)
        pixel_size_error = np.abs(size - np.array(expected["size"])) * [width, height]
        size_error = bool(np.any((np.abs(ratios - 1) > SIZE_TOLERANCE) & (pixel_size_error > 4)))
        row = {
            "object_id": expected["object_id"],
            "color": expected["color"],
            "source": expected,
            "reference": {
                "center": center.tolist(),
                "size": size.tolist(),
                "bbox": np.median([o["bbox"] for o in observations], axis=0).tolist(),
                "threshold_observations": observations,
            },
            "center_delta": delta.tolist(),
            "size_ratio": ratios.tolist(),
            "position_outside_tolerance": position_error,
            "size_outside_tolerance": size_error,
        }
        matches.append(row)
        if position_error or size_error:
            failures.append(expected["object_id"])
            corrections.append(
                f"Restore {expected['object_id']} ({expected['color']}) to native "
                f"normalized bounding-box center ({expected['center'][0]:.4f}, "
                f"{expected['center'][1]:.4f}) and width/height "
                f"({expected['size'][0]:.4f}, {expected['size'][1]:.4f}) inside the "
                f"active image. Current center is ({center[0]:.4f}, {center[1]:.4f}), "
                f"width/height ({size[0]:.4f}, {size[1]:.4f})."
            )
    return {
        "status": "fail" if failures else "within_tolerance",
        "confident": True,
        "applicable": True,
        "coordinate_system": "normalized native/active-image axes; x right, y down; bbox centers",
        "correspondence": (
            "two isolated rows; left-to-right order, color, compactness; stable across 3 masks"
        ),
        "matches": matches,
        "failed_object_ids": failures,
        "correction": scene_correction + " ".join(corrections) if corrections else "",
        "thresholds": [
            {"tight_hue": tight, "minimum_saturation": sat, "minimum_value": val}
            for tight, sat, val in THRESHOLDS
        ],
        "tolerances": {
            "normalized_center_axis_error": POSITION_TOLERANCE,
            "relative_extent_error": SIZE_TOLERANCE,
            "minimum_extent_error_pixels": 4,
        },
    }


def measure(source: Path, reference: Path, item: dict, *, reference_sha256: str) -> dict:
    """Audit a pinned native video's first frame and a pinned prepared reference.

    ``item`` is the campaign manifest sample. Its ``box`` supplies the authoritative
    crop and canvas dimensions; the crop is never inferred from natural content.
    Invalid pins, unsupported scenes, distractors and unstable masks all abstain.
    """
    result = {
        "schema_version": 1,
        "version": VERSION,
        "family": item.get("family"),
        "sample": item.get("sample"),
        "source": str(source),
        "reference": str(reference),
        "source_sha256": item.get("source_sha256"),
        "reference_sha256": reference_sha256,
        "active_box": item.get("box"),
        "status": "abstain",
        "applicable": False,
        "source_eligible": False,
        "confident": False,
        "scope": (
            "first-frame colored-object bounds only; "
            "no realism, identity, motion or task-solution pass"
        ),
    }
    stage = "family"
    native_objects = []
    try:
        if item.get("family") not in SUPPORTED_FAMILIES:
            raise Abstain("Family is outside the explicit G-131/G-134 allowlist")
        source, reference = Path(source), Path(reference)
        stage = "source_pinning"
        if not item.get("source_sha256") or _sha256(source) != item["source_sha256"]:
            raise Abstain("Native video does not match its frozen source SHA-256")
        stage = "reference_pinning"
        if not reference_sha256 or _sha256(reference) != reference_sha256:
            raise Abstain("Natural reference does not match its selected SHA-256")
        stage = "native_decode"
        capture = cv2.VideoCapture(str(source))
        try:
            ok, bgr = capture.read()
        finally:
            capture.release()
        if not ok:
            raise Abstain("Cannot decode the native first frame")
        native = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        stage = "source_geometry"
        native_objects = _source_components(native)
        result["source_eligible"] = True
        result["source_objects"] = native_objects
        stage = "reference_geometry"
        with Image.open(reference) as image:
            natural = np.asarray(image.convert("RGB"))
        stage = "active_box"
        box = item["box"]
        x, y, width, height = (int(box[k]) for k in ("x", "y", "width", "height"))
        if natural.shape[:2] != (box["canvas_height"], box["canvas_width"]):
            raise Abstain("Reference canvas differs from the authoritative active box")
        if native.shape[:2] != (box["source_height"], box["source_width"]):
            raise Abstain("Native dimensions differ from the authoritative active box")
        if (
            min(x, y) < 0
            or min(width, height) <= 0
            or x + width > natural.shape[1]
            or y + height > natural.shape[0]
        ):
            raise Abstain("Invalid active-image bounds")
        if abs(width / height - native.shape[1] / native.shape[0]) > 0.01:
            raise Abstain("Active box distorts the native aspect ratio")
        stage = "reference_geometry"
        result.update(_compare(native_objects, natural, box, _scene_correction(item)))
    except (Abstain, OSError, KeyError, ValueError, TypeError, cv2.error) as exc:
        result["reason"] = str(exc)
        result["abstention_stage"] = stage
        if result["source_eligible"]:
            result["correction"] = _layout_correction(native_objects, item)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--family", required=True)
    parser.add_argument("--sample", required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--reference-sha256", required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    manifest = json.loads((args.root / "manifest.json").read_text())
    item = next(
        s for s in manifest["samples"] if s["family"] == args.family and s["sample"] == args.sample
    )
    result = measure(
        args.root / "source" / item["source_prefix"] / "ground_truth.mp4",
        args.reference,
        item,
        reference_sha256=args.reference_sha256,
    )
    text = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text)
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
