"""O-85 factory videos checked against their composites: each part's angle over time."""

from __future__ import annotations

import json
import sys

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

ANGLE_LIMIT = 12.0  # degrees a part may be off the composite's angle (95th percentile, and end)
SEARCH = np.arange(-40.0, 40.1, 2.0)  # tried offsets from the composite's angle


def patch(frame: np.ndarray, centre: list[float], radius: float) -> np.ndarray:
    """Grey square around a part."""
    x, y, r = int(round(centre[0])), int(round(centre[1])), int(radius)
    return cv2.cvtColor(frame[y - r : y + r, x - r : x + r], cv2.COLOR_BGR2GRAY).astype(np.float32)


def turned_by(first: np.ndarray, now: np.ndarray, expected: float, disc: np.ndarray) -> float:
    """The angle (ccw degrees) that best turns ``first`` into ``now``, near ``expected``."""
    best, best_score = expected, -2.0
    middle = (first.shape[1] / 2, first.shape[0] / 2)
    for offset in SEARCH:
        matrix = cv2.getRotationMatrix2D(middle, expected + offset, 1.0)
        turned = cv2.warpAffine(first, matrix, (first.shape[1], first.shape[0]),
                                borderMode=cv2.BORDER_REPLICATE)  # fmt: skip
        a, b = turned[disc], now[disc]
        score = float(np.corrcoef(a, b)[0, 1])
        if score > best_score:
            best, best_score = expected + offset, score
    return best


def check(item: str, draw: int) -> dict:
    """Measure every part's angle in ``draws/draw<k>.mp4`` against ``design/composite.json``."""
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    capture = cv2.VideoCapture(str(folder / "draws" / f"draw{draw}.mp4"))
    frames = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(
            cv2.resize(frame, restage.SIZE) if frame.shape[1] != restage.SIZE[0] else frame
        )
    source = cv2.VideoCapture(str(folder / "design" / "composite.mp4"))
    _, original = source.read()
    count = min(len(frames), len(report["turned"]))
    parts = []
    for one in report["objects"]:
        radius = one["radius"] * 0.95
        r = int(radius)
        yy, xx = np.mgrid[-r:r, -r:r]
        disc = np.hypot(xx, yy) < radius
        first = patch(frames[0], one["centre"], radius)
        wanted = patch(original, one["centre"], radius)
        start = float(np.corrcoef(first[disc], wanted[disc])[0, 1])
        apart = float(np.abs(first[disc] - wanted[disc]).mean())  # a dark plate has no pattern
        errors = []
        for k in range(0, count, 3):
            now = patch(frames[k], one["centre"], radius)
            errors.append(turned_by(first, now, report["turned"][k], disc) - report["turned"][k])
        last = patch(frames[count - 1], one["centre"], radius)
        end = (
            turned_by(first, last, report["turned"][count - 1], disc) - report["turned"][count - 1]
        )
        parts.append({"sprite": one["sprite"], "start_match": round(start, 3),
                      "start_grey_apart": round(apart, 1),
                      "same_part": bool(start > 0.6 or apart < 12),
                      "angle_error_p95": round(float(np.percentile(np.abs(errors), 95)), 1),
                      "angle_error_end": round(float(end), 1)})  # fmt: skip
    # the card and the rest of the table away from the parts
    still = np.ones(frames[0].shape[:2], bool)
    for one in report["objects"]:
        x, y, r = int(one["centre"][0]), int(one["centre"][1]), int(one["table_radius"] + 30)
        still[max(y - r, 0) : y + r, max(x - r, 0) : x + r] = False
    drift = float(np.abs(frames[count - 1].astype(np.float32) - frames[0].astype(np.float32))
                  .sum(axis=2)[still].mean())  # fmt: skip
    result = {"item": item, "draw": draw, "frames": len(frames), "parts": parts,
              "still_area_change": round(drift, 2)}  # fmt: skip
    result["angles_kept"] = bool(
        all(p["angle_error_p95"] <= ANGLE_LIMIT and abs(p["angle_error_end"]) <= ANGLE_LIMIT
            and p["same_part"] for p in parts)
        and len(frames) >= len(report["turned"]) - 2
    )  # fmt: skip
    (folder / "draws" / f"draw{draw}.check.json").write_text(json.dumps(result, indent=1))
    return result


if __name__ == "__main__":
    for name in sys.argv[2:]:
        r = check(name, int(sys.argv[1]))
        print(
            r["item"],
            "frames",
            r["frames"],
            "still change",
            r["still_area_change"],
            "kept",
            r["angles_kept"],
        )
        for p in r["parts"]:
            print(
                "    part",
                p["sprite"],
                "start match",
                p["start_match"],
                "apart",
                p["start_grey_apart"],
                "same",
                p["same_part"],
                "angle error p95",
                p["angle_error_p95"],
                "end",
                p["angle_error_end"],
            )
