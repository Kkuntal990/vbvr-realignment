"""Offline native-frame evidence for isolated answer overlays on otherwise static sources.

Measurements abstain when the only-change/static-geometry checks are not met. They
do not infer object counts, solve tasks or alter Google responses/generation specs.
"""

from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

import cv2
import numpy as np

from .client import sha256, write_json

VERSION = "native-static-annotation-v3"
PIXEL_DELTA = 30
MAX_STRAY_COMPONENT = 20


def read(path):
    return json.loads(path.read_text())


def frame_iterator(path):
    capture = cv2.VideoCapture(str(path))
    try:
        index = 0
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            yield index, frame
            index += 1
    finally:
        capture.release()


def red_pixels(frame):
    b, g, r = (frame[:, :, i].astype(np.int16) for i in range(3))
    return (r > 130) & (r - g > 25) & (r - b > 25)


def significant_components(mask, minimum=MAX_STRAY_COMPONENT):
    total, _, stats, centers = cv2.connectedComponentsWithStats(mask.astype("uint8"), 8)
    return [
        {"bbox": stats[i, :4].tolist(), "area": int(stats[i, 4]), "center": centers[i].tolist()}
        for i in range(1, total)
        if stats[i, 4] > minimum
    ]


def closed_outline(mask, circular=False):
    """Require one dominant thin closed outline; arbitrary filled/color-changing shapes fail."""
    cleaned = cv2.morphologyEx(mask.astype("uint8"), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    contours, hierarchy = cv2.findContours(cleaned, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is None:
        return None
    choices = []
    for i, contour in enumerate(contours):
        if hierarchy[0][i][3] != -1 or hierarchy[0][i][2] < 0:
            continue
        x, y, w, h = cv2.boundingRect(contour)
        outer = cv2.contourArea(contour)
        child = contours[hierarchy[0][i][2]]
        inner = cv2.contourArea(child)
        if min(w, h) < 16 or outer < 100 or inner / max(outer, 1) < 0.65:
            continue
        perimeter = cv2.arcLength(contour, True)
        if circular and (not 0.94 <= w / h <= 1.06 or 4 * math.pi * outer / perimeter**2 < 0.72):
            continue
        choices.append(
            {
                "bbox": [x, y, w, h],
                "center": [x + (w - 1) / 2, y + (h - 1) / 2],
                "outer_area": outer,
                "inner_area": inner,
            }
        )
    if len(choices) != 1:
        return None
    return choices[0]


def native_endpoints(path):
    first = last = None
    count = 0
    for _, frame in frame_iterator(path):
        if first is None:
            first = frame.copy()
        last = frame
        count += 1
    return first, last, count


def measure(source: Path, item: dict) -> dict:
    source_hash = sha256(source)
    if source_hash != item["source_sha256"]:
        raise ValueError("Source SHA mismatch")
    first, last, count = native_endpoints(source)
    base = {
        "version": VERSION,
        "source_sha256": source_hash,
        "family": item["family"],
        "sample": item["sample"],
        "status": "abstained",
        "object_count_inferred": False,
        "native_stream": item["stream"],
        "frames_decoded": count,
        "tolerances": {
            "significant_pixel_delta": PIXEL_DELTA,
            "maximum_stray_component_area": MAX_STRAY_COMPONENT,
            "red_onset_minimum_changed_pixels": 20,
            "red_maximum_radial_90_percent_width_px": 8,
            "red_growth_step_px": 0.5,
            "red_minimum_total_growth_px": 2,
            "dark_border_onset_mean_channel_delta": 2,
            "dark_border_onset_fraction_of_final_strength": 0.02,
        },
        "scope": (
            "Visible source overlay changes only; static checks are bounded "
            "by explicit pixel tolerances."
        ),
    }
    if first is None or count != item["stream"]["frames"]:
        return base | {"reason": "Missing/incomplete native decode"}
    difference = last.astype(np.int16) - first.astype(np.int16)
    strong = np.max(np.abs(difference), axis=2) > PIXEL_DELTA
    if int(strong.sum()) < 25:
        return base | {"reason": "No isolated visible endpoint annotation"}
    final_red = red_pixels(last)
    red_change = strong & final_red
    outline = closed_outline(red_change, circular=True)
    if outline is not None:
        # The actual final red image must have a hole; growing a filled red object is not a ring.
        x, y, w, h = outline["bbox"]
        local_red = np.zeros_like(final_red)
        local_red[max(0, y - 3) : y + h + 3, max(0, x - 3) : x + w + 3] = final_red[
            max(0, y - 3) : y + h + 3, max(0, x - 3) : x + w + 3
        ]
        if closed_outline(local_red, circular=True) is not None:
            return measure_red(source, item, first, last, outline, base)
    darkening = np.mean(-difference, axis=2)
    support = darkening > 30
    outline = closed_outline(support)
    if outline is not None:
        return measure_darkening(source, item, first, last, support, outline, base)
    return base | {
        "reason": "Endpoint changes are not one isolated thin red circle or darkening border"
    }


def measure_red(source, item, first, last, outline, base):
    first16 = first.astype(np.int16)
    height, width = first.shape[:2]
    ys, xs = np.indices((height, width))
    cx, cy = outline["center"]
    radii = np.hypot(xs - cx, ys - cy)
    final_radius = max(outline["bbox"][2:]) / 2
    region = radii <= final_radius + 5
    rows = []
    previous_radius = None
    initial_radius = None
    first_change = last_growth = None
    fps = item["stream"]["fps"]
    for index, frame in frame_iterator(source):
        changed = np.max(np.abs(frame.astype(np.int16) - first16), axis=2) > PIXEL_DELTA
        red = red_pixels(frame)
        annotation = changed & red & region
        antialias_band = cv2.dilate(annotation.astype("uint8"), np.ones((5, 5), np.uint8)).astype(
            bool
        )
        unsupported = changed & (~region | ~(red | antialias_band))
        if significant_components(unsupported):
            return base | {
                "reason": "Other changing pixels invalidate static-scene/red-only proof",
                "failed_frame": index,
                "unsupported": significant_components(unsupported),
            }
        if int(annotation.sum()) < 20:
            if first_change is not None:
                return base | {
                    "reason": "Previously visible annotation disappears or flickers",
                    "failed_frame": index,
                }
            rows.append({"frame": index, "t": index / fps, "visible_annotation": False})
            continue
        radial = radii[annotation]
        low, high = np.quantile(radial, [0.05, 0.95])
        if high - low > 8:
            return base | {
                "reason": "Changed red area is not a thin concentric ring",
                "failed_frame": index,
            }
        radius = float(np.median(radial))
        if previous_radius is not None and radius < previous_radius - 0.7:
            return base | {
                "reason": "Annotation reverses, moves or flickers",
                "failed_frame": index,
            }
        if first_change is None:
            first_change = index
            initial_radius = radius
        if previous_radius is None or radius > previous_radius + 0.5:
            last_growth = index
        previous_radius = radius
        py, px = np.where(annotation)
        rows.append(
            {
                "frame": index,
                "t": index / fps,
                "visible_annotation": True,
                "radius_px": round(radius, 4),
                "new_red_pixels": int(annotation.sum()),
                "bbox": [
                    int(px.min()),
                    int(py.min()),
                    int(px.max() - px.min() + 1),
                    int(py.max() - py.min() + 1),
                ],
            }
        )
    if first_change is None or last_growth is None:
        return base | {"reason": "No measurable red annotation transition"}
    if previous_radius - initial_radius < 2:
        return base | {
            "reason": (
                "Red ring has no reliably measured radial growth; outside gradual expansion scope"
            )
        }
    return base | {
        "status": "measured",
        "kind": "expanding_red_answer_ring",
        "center_native_px": outline["center"],
        "final_bbox_native_px": outline["bbox"],
        "first_visible_frame": first_change,
        "first_visible_s": first_change / fps,
        "last_growth_frame": last_growth,
        "last_growth_s": last_growth / fps,
        "full_duration_s": item["stream"]["duration"],
        "actual_last_frame": len(rows) - 1,
        "actual_last_timestamp_s": (len(rows) - 1) / fps,
        "static_outside_annotation_at_tolerance": True,
        "frames": rows,
    }


def measure_darkening(source, item, first, last, support, outline, base):
    first16 = first.astype(np.int16)
    # A border must lie near a pre-existing object's boundary, not fill its interior.
    foreground = (np.min(first, axis=2) < 230).astype("uint8")
    boundary = cv2.morphologyEx(foreground, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8))
    distance = cv2.distanceTransform(1 - boundary, cv2.DIST_L2, 3)
    if np.quantile(distance[support], 0.98) > max(5, min(first.shape[:2]) * 0.006):
        return base | {"reason": "Darkening is not confined to an existing shape boundary"}
    allowed = cv2.dilate(support.astype("uint8"), np.ones((5, 5), np.uint8)).astype(bool)
    final_strength = float(np.mean(np.mean(first16 - last.astype(np.int16), axis=2)[support]))
    if final_strength < 40:
        return base | {"reason": "Border contrast is insufficient for reliable timing"}
    rows = []
    first_change = last_growth = None
    previous = 0.0
    fps = item["stream"]["fps"]
    for index, frame in frame_iterator(source):
        difference = first16 - frame.astype(np.int16)
        changed = np.max(np.abs(difference), axis=2) > PIXEL_DELTA
        unsupported = changed & (~allowed | (np.min(difference, axis=2) < -15))
        if significant_components(unsupported):
            return base | {
                "reason": "Other motion/color changes invalidate static-border proof",
                "failed_frame": index,
            }
        raw_strength = float(np.mean(np.mean(difference, axis=2)[support]))
        strength = raw_strength / final_strength
        if strength < previous - 0.02:
            return base | {
                "reason": "Border reverses/flickers instead of monotonically darkening",
                "failed_frame": index,
            }
        if raw_strength > 2 and strength > 0.02 and first_change is None:
            first_change = index
        if raw_strength > 2 and strength > previous + 0.005:
            last_growth = index
        previous = strength
        rows.append(
            {
                "frame": index,
                "t": index / fps,
                "relative_border_darkening": round(strength, 6),
                "mean_channel_darkening": round(raw_strength, 4),
            }
        )
    if first_change is None or last_growth is None:
        return base | {"reason": "No measurable monotonic border transition"}
    return base | {
        "status": "measured",
        "kind": "gradually_darkening_answer_border",
        "final_bbox_native_px": outline["bbox"],
        "first_visible_frame": first_change,
        "first_visible_s": first_change / fps,
        "last_growth_frame": last_growth,
        "last_growth_s": last_growth / fps,
        "full_duration_s": item["stream"]["duration"],
        "actual_last_frame": len(rows) - 1,
        "actual_last_timestamp_s": (len(rows) - 1) / fps,
        "static_outside_annotation_at_tolerance": True,
        "frames": rows,
    }


def run(root: Path, families: list[str] | None, maximum_seconds=900):
    start = time.monotonic()
    samples = read(root / "manifest.json")["samples"]
    samples.sort(
        key=lambda s: (s["family"] not in {"G-131", "G-134", "G-138"}, s["family"], s["sample"])
    )
    rows = []
    for item in samples:
        if families and item["family"] not in families:
            continue
        if time.monotonic() - start > maximum_seconds:
            break
        source = root / "source" / item["source_prefix"] / "ground_truth.mp4"
        path = (
            root
            / "preflight/source-marker-measurements"
            / item["family"]
            / (item["sample"] + ".json")
        )
        if path.exists() and read(path).get("version") == VERSION:
            value = read(path)
            if value["source_sha256"] != sha256(source):
                raise ValueError("Cached measurement source changed")
        else:
            if path.exists():
                old = read(path)
                write_json(
                    root
                    / "preflight/source-marker-measurement-history"
                    / old["version"]
                    / item["family"]
                    / (item["sample"] + ".json"),
                    old,
                )
            value = measure(source, item)
            write_json(path, value)
        if value["status"] == "measured":
            target = root / "inputs" / item["family"] / item["sample"] / "recovered-geometry.json"
            prior = read(target) if target.exists() else {}
            if prior.get("source_sha256", item["source_sha256"]) != item["source_sha256"]:
                raise ValueError("Existing source measurement belongs to another video")
            write_json(
                target,
                {
                    **prior,
                    "source_sha256": item["source_sha256"],
                    "static_annotation_measurement": value,
                    "measurement_artifact": str(path.relative_to(root)),
                    "measurement_sha256": sha256(path),
                },
            )
        else:
            # A stricter rerun must not leave earlier accepted evidence active.
            target = root / "inputs" / item["family"] / item["sample"] / "recovered-geometry.json"
            prior = read(target) if target.exists() else {}
            old_measurement = prior.get("static_annotation_measurement")
            if old_measurement:
                write_json(
                    root
                    / "preflight/source-marker-measurement-history"
                    / old_measurement["version"]
                    / item["family"]
                    / (item["sample"] + "-recovered-geometry.json"),
                    prior,
                )
                for key in (
                    "static_annotation_measurement",
                    "measurement_artifact",
                    "measurement_sha256",
                ):
                    prior.pop(key, None)
                if set(prior) <= {"source_sha256"}:
                    target.unlink()
                else:
                    write_json(target, prior)
        rows.append(
            {
                "family": item["family"],
                "sample": item["sample"],
                "status": value["status"],
                "kind": value.get("kind"),
                "first_visible_s": value.get("first_visible_s"),
                "last_growth_s": value.get("last_growth_s"),
                "reason": value.get("reason"),
            }
        )
        write_json(
            root / "preflight/source-marker-measurement-summary.json",
            {
                "version": VERSION,
                "completed": len(rows),
                "measured": sum(r["status"] == "measured" for r in rows),
                "elapsed_s": time.monotonic() - start,
                "samples": rows,
            },
        )
        print(json.dumps(rows[-1]), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("outputs/natural-omni-500x5-v1"))
    parser.add_argument("--families", nargs="+")
    parser.add_argument("--maximum-seconds", type=int, default=900)
    args = parser.parse_args()
    run(args.root, args.families, args.maximum_seconds)


if __name__ == "__main__":
    main()
