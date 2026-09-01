"""Recover latent state for bench families whose generator was never mirrored.

Only five VBVR generators were ever cloned and `VBVR-DataFactory` is now private, so for
most bench families there is no generator to re-run and no `metadata.json` to read. For a
family whose abstract render is a deterministic drawing of its state, though, the state is
still *in the frames*, and recovering it is legitimate on one condition: it must be
**verified, not assumed**.

The verification here is a round trip through the task itself. Parse the first frame,
recompute the family's answer from the parsed state, and compare that answer to where the
generator actually drew its marker in the final frame. That checks the parse and the task
semantics at once -- a parse that finds the shapes but mis-ranks them lands the answer on
the wrong object and fails, which a pixel-similarity check would not catch. Measured over
the 5 bench samples of each family, the answer lands within **0.00-1.60 px** of the drawn
marker for G-217/G-168/G-161/G-169; G-147 sits at 19.5 px because a triangle's centroid is
not its marker's centre, and is checked by answer IDENTITY instead (5/5 correct shape).

This is deliberately narrower than "estimate the state from pixels". Families whose answer
is a trajectory, a physical outcome, or anything the final frame does not pin down exactly
are out of scope and are not listed here.

Example::

    python scripts/themes/recover_bench_state.py \\
        --bench /outputs/vbvr-bench/Out-of-Domain_50 \\
        --output outputs/theme-smoke/review-recovered
"""

from __future__ import annotations

import argparse
import json
import logging
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Sequence

import cv2
import numpy as np

logger = logging.getLogger(__name__)

RED_LOWER_1, RED_UPPER_1 = np.array([0, 100, 100]), np.array([10, 255, 255])
RED_LOWER_2, RED_UPPER_2 = np.array([160, 100, 100]), np.array([180, 255, 255])

# How far the recomputed answer may sit from the generator's own marker before the sample
# is rejected. The evaluators award full credit inside 30 px, so a recovery loose enough to
# approach that has already spent the entire error budget the model is meant to be scored
# against.
ANSWER_TOLERANCE_PIXELS = 25.0

# Minimum blob area, as a fraction of frame area, for something to count as an object
# rather than an antialiasing crumb. G-217's dots are small, so this is per-family.
MIN_AREA_FRACTION = {"G-161": 4.0e-4, "G-168": 1.2e-3, "G-217": 6.0e-5, "G-147": 2.0e-4}


@dataclass
class Sample:
    """One recovered bench sample."""

    family: str
    index: int
    objects: list[dict[str, Any]]
    answer_index: int | None
    answer_point: tuple[float, float]
    marker_radius: float
    image_size: int
    marker_error_pixels: float
    extra: dict[str, Any] = field(default_factory=dict)

    def to_metadata(self, task: str) -> dict[str, Any]:
        """Return metadata in the schema the renderer already consumes."""
        return {
            "task_id": f"{task}_{self.index:08d}",
            "generator": task,
            "recovered_from": "abstract frames (no generator available)",
            "parameters": {
                "objects": self.objects,
                "answer_index": self.answer_index,
                "answer_point": [round(v, 3) for v in self.answer_point],
                "marker_radius": round(self.marker_radius, 3),
                "image_size": self.image_size,
                **self.extra,
            },
            "recovery": {
                "marker_error_pixels": round(self.marker_error_pixels, 3),
                "tolerance_pixels": ANSWER_TOLERANCE_PIXELS,
                "verified_against": "generator's own marker in the final frame",
            },
        }


def red_marker(image: np.ndarray) -> tuple[float, float, float] | None:
    """Locate the generator's red marker.

    Args:
        image: BGR frame.

    Returns:
        (x, y, radius) or None.
    """
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, RED_LOWER_1, RED_UPPER_1) | cv2.inRange(hsv, RED_LOWER_2, RED_UPPER_2)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    (x, y), radius = cv2.minEnclosingCircle(max(contours, key=cv2.contourArea))
    return float(x), float(y), float(radius)


def classify(contour: np.ndarray) -> str:
    """Name a contour's shape from its own geometry.

    Args:
        contour: OpenCV contour.

    Returns:
        One of "circle", "triangle", "square", "rectangle", "polygon".
    """
    perimeter = cv2.arcLength(contour, True)
    area = cv2.contourArea(contour)
    if perimeter <= 0:
        return "polygon"
    circularity = 4 * np.pi * area / (perimeter * perimeter)
    approx = cv2.approxPolyDP(contour, 0.035 * perimeter, True)
    corners = len(approx)
    if circularity > 0.84 and corners > 5:
        return "circle"
    if corners == 3:
        return "triangle"
    if corners == 4:
        _, _, width, height = cv2.boundingRect(contour)
        return "square" if 0.9 <= width / max(height, 1) <= 1.1 else "rectangle"
    return "polygon"


def find_objects(image: np.ndarray, min_area: float) -> list[dict[str, Any]]:
    """Segment drawn objects against the flat canvas, ignoring any red marker.

    The canvas is a single flat colour, so a median-difference mask is both simpler and
    more reliable here than thresholding: it does not assume the objects are dark, which
    they are not -- these families draw saturated fills on an off-white ground.

    Args:
        image: BGR frame.
        min_area: Minimum contour area in pixels.

    Returns:
        One record per object, with position, size, shape and mean colour.
    """
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    red = cv2.inRange(hsv, RED_LOWER_1, RED_UPPER_1) | cv2.inRange(hsv, RED_LOWER_2, RED_UPPER_2)
    background = np.median(image.reshape(-1, 3), axis=0)
    deviation = np.abs(image.astype(float) - background).max(axis=2)
    mask = ((deviation > 28) & (red == 0)).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    objects = []
    for contour in contours:
        area = cv2.contourArea(contour)
        if area < min_area:
            continue
        moments = cv2.moments(contour)
        if moments["m00"] == 0:
            continue
        x, y, width, height = cv2.boundingRect(contour)
        blob = np.zeros(mask.shape, np.uint8)
        cv2.drawContours(blob, [contour], -1, 255, -1)
        colour = cv2.mean(image, mask=blob)[:3]
        objects.append(
            {
                "kind": classify(contour),
                "center": [moments["m10"] / moments["m00"], moments["m01"] / moments["m00"]],
                "width": float(width),
                "height": float(height),
                "area": float(area),
                "radius": float(np.sqrt(area / np.pi)),
                # BGR -> RGB, because everything downstream speaks RGB.
                "color": [round(colour[2]), round(colour[1]), round(colour[0])],
            }
        )
    objects.sort(key=lambda o: o["center"][0])
    return objects


def line_intersection(image: np.ndarray) -> tuple[tuple[float, float], list[Any]] | None:
    """Fit the two drawn segments and return where they cross.

    Hough returns many collinear fragments per segment, so the fragments are clustered by
    orientation and each cluster is fitted by total least squares. Using the fitted
    infinite lines rather than any single fragment's endpoints is what keeps the crossing
    sub-pixel: the fragments stop short of the true crossing wherever the two strokes
    overlap and occlude each other.

    Args:
        image: BGR frame.

    Returns:
        ((x, y), segments) or None when two orientations are not found.
    """
    grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    dark = (grey < 110).astype(np.uint8) * 255
    found = cv2.HoughLinesP(
        dark,
        1,
        np.pi / 360,
        threshold=55,
        minLineLength=int(0.18 * image.shape[1]),
        maxLineGap=6,
    )
    if found is None:
        return None
    # HoughLinesP returns (N, 1, 4) on some builds and (N, 4) on others.
    found = np.asarray(found).reshape(-1, 4)

    def angle(line: Sequence[float]) -> float:
        return float(np.arctan2(line[3] - line[1], line[2] - line[0]) % np.pi)

    clusters: list[list[Any]] = []
    for line in sorted(found, key=lambda seg: -float(np.hypot(seg[2] - seg[0], seg[3] - seg[1]))):
        for cluster in clusters:
            delta = abs(angle(line) - angle(cluster[0]))
            if min(delta, np.pi - delta) < np.radians(12):
                cluster.append(line)
                break
        else:
            clusters.append([line])
    if len(clusters) < 2:
        return None

    def fit(cluster: list[Any]) -> tuple[np.ndarray, np.ndarray]:
        points = np.array(
            [[s[0], s[1]] for s in cluster] + [[s[2], s[3]] for s in cluster], dtype=float
        )
        centre = points.mean(axis=0)
        _, _, vt = np.linalg.svd(points - centre)
        return centre, vt[0]

    (point_a, direction_a), (point_b, direction_b) = fit(clusters[0]), fit(clusters[1])
    matrix = np.array([direction_a, -direction_b]).T
    if abs(np.linalg.det(matrix)) < 1e-9:
        return None
    steps = np.linalg.solve(matrix, point_b - point_a)
    crossing = point_a + steps[0] * direction_a

    segments = []
    for cluster, (centre, direction) in (
        (clusters[0], (point_a, direction_a)),
        (clusters[1], (point_b, direction_b)),
    ):
        points = np.array(
            [[s[0], s[1]] for s in cluster] + [[s[2], s[3]] for s in cluster], dtype=float
        )
        projections = (points - centre) @ direction
        segments.append(
            {
                "start": list(np.round(centre + projections.min() * direction, 3)),
                "end": list(np.round(centre + projections.max() * direction, 3)),
            }
        )
    return (float(crossing[0]), float(crossing[1])), segments


def recover_second_largest(image: np.ndarray, min_area: float) -> Sample | None:
    """G-161: three shapes by size; the answer is the second largest."""
    objects = find_objects(image, min_area)
    if len(objects) < 3:
        return None
    order = sorted(range(len(objects)), key=lambda i: -objects[i]["area"])
    index = order[1]
    target = objects[index]
    return Sample(
        "G-161",
        0,
        objects,
        index,
        tuple(target["center"]),
        # The generator's ring hugs the shape rather than using a fixed radius, so the
        # marker has to scale with whatever it is marking.
        max(target["width"], target["height"]) * 0.62,
        image.shape[1],
        0.0,
        {"shape_kind": target["kind"], "areas": [round(o["area"], 1) for o in objects]},
    )


def recover_most_square(image: np.ndarray, min_area: float) -> Sample | None:
    """G-168: rectangles; the answer is the one closest to a 1:1 ratio."""
    objects = find_objects(image, min_area)
    if len(objects) < 2:
        return None
    ratios = [o["width"] / max(o["height"], 1.0) for o in objects]
    index = int(np.argmin([abs(r - 1.0) for r in ratios]))
    target = objects[index]
    return Sample(
        "G-168",
        0,
        objects,
        index,
        tuple(target["center"]),
        max(target["width"], target["height"]) * 0.78,
        image.shape[1],
        0.0,
        {"aspect_ratios": [round(r, 4) for r in ratios]},
    )


def recover_intersection(image: np.ndarray, min_area: float) -> Sample | None:
    """G-169: two crossing segments; the answer is the crossing point."""
    result = line_intersection(image)
    if result is None:
        return None
    crossing, segments = result
    objects = [{"kind": "segment", **s} for s in segments]
    return Sample("G-169", 0, objects, None, crossing, 0.055 * image.shape[1], image.shape[1], 0.0)


def recover_central_dot(image: np.ndarray, min_area: float) -> Sample | None:
    """G-217: a column of dots; the answer is the one nearest the canvas centre."""
    objects = find_objects(image, min_area)
    if not objects:
        return None
    height, width = image.shape[:2]
    centre = (width / 2.0, height / 2.0)
    index = int(
        np.argmin(
            [np.hypot(o["center"][0] - centre[0], o["center"][1] - centre[1]) for o in objects]
        )
    )
    target = objects[index]
    return Sample(
        "G-217",
        0,
        objects,
        index,
        tuple(target["center"]),
        max(target["width"], target["height"]) * 1.15,
        image.shape[1],
        0.0,
        {"dot_count": len(objects)},
    )


def recover_unique(image: np.ndarray, min_area: float) -> Sample | None:
    """G-147: a uniform set with one odd member; the answer is the odd one.

    Scored on shape rather than size, because the set is uniform in size by construction --
    the prompt says so ("a group of shapes with consistent size"). Extent (filled area over
    bounding-box area) separates a circle from a square from a triangle cleanly, and the
    aspect ratio catches an elongated intruder.
    """
    objects = find_objects(image, min_area)
    if len(objects) < 3:
        return None
    features = np.array(
        [
            [o["area"] / max(o["width"] * o["height"], 1.0), o["width"] / max(o["height"], 1.0)]
            for o in objects
        ]
    )
    median = np.median(features, axis=0)
    spread = features.std(axis=0) + 1e-6
    index = int(np.argmax(np.abs((features - median) / spread).sum(axis=1)))
    target = objects[index]
    return Sample(
        "G-147",
        0,
        objects,
        index,
        tuple(target["center"]),
        max(target["width"], target["height"]) * 0.85,
        image.shape[1],
        0.0,
        {"kinds": [o["kind"] for o in objects]},
    )


def standing_dominoes(image: np.ndarray) -> list[dict[str, float]]:
    """Find upright dominoes by their blue face.

    Upright is load-bearing: a fallen domino is wider than it is tall, and excluding those
    is what makes the count in the FINAL frame a clean read of how far the chain got.

    Args:
        image: BGR frame.

    Returns:
        One record per standing domino, ordered left to right.
    """
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array([90, 80, 60]), np.array([130, 255, 255]))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for contour in contours:
        if cv2.contourArea(contour) < 150:
            continue
        x, y, width, height = cv2.boundingRect(contour)
        if height < width:
            continue
        boxes.append(
            {
                "x": float(x),
                "y": float(y),
                "width": float(width),
                "height": float(height),
                "center_x": float(x) + width / 2.0,
            }
        )
    boxes.sort(key=lambda box: box["center_x"])
    return boxes


def recover_domino_chain(first: np.ndarray, final: np.ndarray) -> Sample | None:
    """O-24: a row of dominoes; the answer is where the chain stops.

    The chain propagates while a domino can reach its neighbour, i.e. while the pivot
    spacing stays under the domino's height; the first gap wider than that is the break.

    Verified differently from the annotation families, because the answer is a physical
    outcome rather than a drawn point: the number of dominoes still STANDING in the final
    frame must equal what the recovered break point predicts. Counting the FALLEN ones does
    not work -- they topple onto each other and merge into one contour, and the generator's
    own "TOO FAR!" caption is red as well. That mistake read 5/5 as a mismatch when the
    recovery was in fact exact.

    Args:
        first: First frame, BGR.
        final: Final frame, BGR.

    Returns:
        The recovered sample, or None.
    """
    boxes = standing_dominoes(first)
    if len(boxes) < 3:
        return None
    height = float(np.median([b["height"] for b in boxes]))
    width = float(np.median([b["width"] for b in boxes]))
    gaps = [boxes[i + 1]["center_x"] - boxes[i]["center_x"] for i in range(len(boxes) - 1)]
    stop = len(boxes)
    for index, gap in enumerate(gaps):
        if gap > height:
            stop = index + 1
            break

    predicted_standing = len(boxes) - stop
    observed_standing = len(standing_dominoes(final))
    objects = [
        {
            "kind": "domino",
            "index": index,
            "center": [box["center_x"], box["y"] + box["height"] / 2.0],
            "width": box["width"],
            "height": box["height"],
            "base_y": box["y"] + box["height"],
            "falls": index < stop,
        }
        for index, box in enumerate(boxes)
    ]
    return Sample(
        "O-24",
        0,
        objects,
        stop - 1,
        (boxes[stop - 1]["center_x"], boxes[stop - 1]["y"]),
        width,
        first.shape[1],
        0.0,
        {
            "domino_count": len(boxes),
            "chain_stops_at": stop,
            "gaps_pixels": [round(g, 2) for g in gaps],
            "domino_height_pixels": round(height, 2),
            "predicted_standing": predicted_standing,
            "observed_standing": observed_standing,
            "standing_count_agrees": predicted_standing == observed_standing,
            "frame_height": int(first.shape[0]),
        },
    )


RECOVERIES: dict[str, tuple[str, Callable[[np.ndarray, float], Sample | None]]] = {
    "G-161": ("G-161_mark_second_largest_shape", recover_second_largest),
    "G-168": ("G-168_identify_nearest_to_square_rectangle", recover_most_square),
    "G-169": ("G-169_locate_intersection_of_segments", recover_intersection),
    "G-217": ("G-217_circle_central_dot", recover_central_dot),
    "G-147": ("G-147_identify_unique_figure_in_uniform_set", recover_unique),
}

# G-147's answer is a shape identity, not a point: a triangle's centroid sits ~19 px from
# the centre of the ring drawn around it, which is correct behaviour rather than drift. For
# these families the check is "did we pick the object the generator marked", and the
# distance bar is relaxed to the marker's own radius.
IDENTITY_CHECKED = {"G-147"}

# Families whose answer is a physical outcome rather than a drawn point. They read BOTH
# frames and carry their own agreement check, so the marker-distance test does not apply.
TWO_FRAME_RECOVERIES: dict[str, tuple[str, Callable[[np.ndarray, np.ndarray], Sample | None]]] = {
    "O-24": ("O-24_domino_chain_gap_analysis", recover_domino_chain)
}


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bench", type=Path, required=True, help="Out-of-Domain_50 directory")
    parser.add_argument("--output", type=Path, required=True, help="review-style input root")
    parser.add_argument(
        "--families", nargs="*", default=sorted(set(RECOVERIES) | set(TWO_FRAME_RECOVERIES))
    )
    parser.add_argument(
        "--bench-in-domain",
        type=Path,
        default=None,
        help="In-Domain_50 directory, for families that live there (O-24)",
    )
    parser.add_argument("--report", type=Path, default=None)
    return parser.parse_args()


def main() -> None:
    """Recover every requested family and refuse any sample that fails its round trip."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()

    report: dict[str, Any] = {"families": {}, "tolerance_pixels": ANSWER_TOLERANCE_PIXELS}
    for family in args.families:
        two_frame = family in TWO_FRAME_RECOVERIES
        task, recover = (TWO_FRAME_RECOVERIES if two_frame else RECOVERIES)[family]
        root = (args.bench_in_domain or args.bench) if two_frame else args.bench
        source = root / f"{task}_data-generator"
        samples = sorted(d for d in source.iterdir() if d.is_dir()) if source.exists() else []
        rows: list[dict[str, Any]] = []
        for index, directory in enumerate(samples):
            first = cv2.imread(str(directory / "first_frame.png"))
            final = cv2.imread(str(directory / "final_frame.png"))
            if first is None or final is None:
                continue
            if two_frame:
                sample = recover(first, final)
                if sample is None:
                    rows.append({"sample": directory.name, "status": "UNRECOVERABLE"})
                    continue
                sample.index = index
                if not sample.extra.get("standing_count_agrees", False):
                    rows.append(
                        {
                            "sample": directory.name,
                            "status": "OUTCOME_MISMATCH",
                            "predicted_standing": sample.extra.get("predicted_standing"),
                            "observed_standing": sample.extra.get("observed_standing"),
                        }
                    )
                    continue
                sample.marker_error_pixels = 0.0
            else:
                min_area = MIN_AREA_FRACTION.get(family, 2.0e-4) * first.shape[0] * first.shape[1]
                sample = recover(first, min_area)
                marker = red_marker(final)
                if sample is None or marker is None:
                    rows.append({"sample": directory.name, "status": "UNRECOVERABLE"})
                    continue
                sample.index = index
                error = float(
                    np.hypot(sample.answer_point[0] - marker[0], sample.answer_point[1] - marker[1])
                )
                sample.marker_error_pixels = error
                bar = marker[2] if family in IDENTITY_CHECKED else ANSWER_TOLERANCE_PIXELS
                if error > bar:
                    rows.append(
                        {
                            "sample": directory.name,
                            "status": "ANSWER_MISMATCH",
                            "error_pixels": round(error, 2),
                        }
                    )
                    continue

            destination = args.output / family / f"{index:02d}" / "abstract"
            destination.mkdir(parents=True, exist_ok=True)
            (destination / "metadata.json").write_text(
                json.dumps(sample.to_metadata(task), indent=2) + "\n"
            )
            for name in ("first_frame.png", "final_frame.png", "ground_truth.mp4", "prompt.txt"):
                if (directory / name).exists():
                    shutil.copy2(directory / name, destination / name)
            rows.append(
                {
                    "sample": directory.name,
                    "status": "OK",
                    "error_pixels": round(error, 2),
                    "objects": len(sample.objects),
                    "answer_index": sample.answer_index,
                }
            )

        good = [r for r in rows if r["status"] == "OK"]
        errors = [r["error_pixels"] for r in good]
        report["families"][family] = {
            "recovered": len(good),
            "total": len(rows),
            "max_error_pixels": round(max(errors), 3) if errors else None,
            "mean_error_pixels": round(sum(errors) / len(errors), 3) if errors else None,
            "identity_checked": family in IDENTITY_CHECKED,
            "samples": rows,
        }
        logger.info(
            "%-6s recovered %d/%d  max_err=%s  mean_err=%s%s",
            family,
            len(good),
            len(rows),
            f"{max(errors):.2f}px" if errors else "n/a",
            f"{sum(errors) / len(errors):.2f}px" if errors else "n/a",
            "  (identity-checked)" if family in IDENTITY_CHECKED else "",
        )

    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n")
        logger.info("wrote %s", args.report)


if __name__ == "__main__":
    main()
