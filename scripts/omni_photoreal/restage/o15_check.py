"""O-15 ball videos checked against their composites: the track, one plain ball."""

from __future__ import annotations

import json
import sys

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

LIGHT = 135  # grey level above which a pixel on the ball counts as light
LIGHT_EXTRA = 0.10  # share of the ball that may be light beyond the composite's own highlight


def balls(frame: np.ndarray, cloth: np.ndarray, radius: float) -> list[tuple]:
    """Dark things on the cloth: (area, centre, whether it is round and filled as a ball is).

    A ball resting against a cushion joins the dark gap under the cushion and stops being round,
    so roundness is only asked of a would-be SECOND ball, never of the tracked one.
    """
    dark = ((frame.max(axis=2) < 70) & cloth).astype(np.uint8)
    dark = cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    count, _, stats, centres = cv2.connectedComponentsWithStats(dark, 8)
    least = 0.25 * np.pi * radius * radius
    found = []
    for k in range(1, count):
        w, h, area = (
            stats[k, i] for i in (cv2.CC_STAT_WIDTH, cv2.CC_STAT_HEIGHT, cv2.CC_STAT_AREA)
        )
        if area >= least:
            ball_like = bool(0.6 <= w / h <= 1.7 and area / (w * h) >= 0.55)
            found.append((float(area), centres[k], ball_like))
    return found


def check(item: str, draw: int) -> dict:
    """Track the ball of ``draws/draw<k>.mp4`` and compare with the composite, frame by frame."""
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    wanted, radii = np.array(report["centres"]), np.array(report["radii"])
    cloth = np.zeros((restage.SIZE[1], restage.SIZE[0]), np.uint8)
    cv2.fillConvexPoly(cloth, np.array(report["table_quad"], np.int32), 1)
    cloth = cv2.dilate(cloth, np.ones((9, 9), np.uint8)) > 0
    capture = cv2.VideoCapture(str(folder / "draws" / f"draw{draw}.mp4"))
    source = cv2.VideoCapture(str(folder / "design" / "composite.mp4"))
    yy, xx = np.mgrid[0 : restage.SIZE[1], 0 : restage.SIZE[0]]
    misses, sizes, lights, track = [], [], [], []
    lost = second = index = 0
    while index < len(wanted):
        ok, frame = capture.read()
        ok2, original = source.read()
        if not ok or not ok2:
            break
        if frame.shape[1] != restage.SIZE[0]:
            frame = cv2.resize(frame, restage.SIZE)
        r = radii[index]
        found, reference = balls(frame, cloth, r), balls(original, cloth, r)
        planned = (
            min(reference, key=lambda b: np.linalg.norm(b[1] - wanted[index]))
            if reference
            else (np.pi * r * r, wanted[index], True)
        )
        target = planned[1]
        # dark things the composite has too, away from its ball, are the table's own (a shadow in
        # a corner, a chalk): not a second ball
        scenery = [b[1] for b in reference if np.linalg.norm(b[1] - target) > 2 * r]
        if not found:
            lost += 1
            track.append(None)
        else:
            near = min(found, key=lambda b: np.linalg.norm(b[1] - target))
            misses.append(float(np.linalg.norm(near[1] - target)) / r)
            track.append([round(float(v), 1) for v in near[1]])
            sizes.append(near[0] / planned[0])
            # another round thing, not the tracked ball and not the table's own, of a ball's size
            second += any(
                b is not near
                and b[2]
                and b[0] >= 0.5 * planned[0]
                and all(np.linalg.norm(b[1] - place) > 2 * r for place in scenery)
                for b in found
            )
            disc = np.hypot(xx - near[1][0], yy - near[1][1]) < r * 0.8
            mine = float((frame.max(axis=2)[disc] > LIGHT).mean())
            theirs_disc = np.hypot(xx - target[0], yy - target[1]) < r * 0.8
            theirs = float((original.max(axis=2)[theirs_disc] > LIGHT).mean())
            lights.append(mine - theirs)
        index += 1
    missed = np.array(misses) if misses else np.array([np.inf])
    result = {
        "item": item,
        "draw": draw,
        "frames": index,
        "ball_lost_frames": lost,
        "second_ball_frames": int(second),
        "miss_radii_median": round(float(np.median(missed)), 2),
        "miss_radii_p95": round(float(np.percentile(missed, 95)), 2),
        "end_miss_radii": round(misses[-1], 2) if track and track[-1] else None,
        "ball_area_ratio_median": round(float(np.median(sizes)), 2) if sizes else None,
        "light_patch_frames": int(sum(v > LIGHT_EXTRA for v in lights)),
        "light_extra_max": round(max(lights), 3) if lights else None,
        "track": track,
    }
    size = result["ball_area_ratio_median"] or 0.0
    result["motion_kept"] = bool(
        lost <= 3
        and second <= 2
        and result["miss_radii_p95"] <= 1.5
        and 0.6 <= size <= 1.6
        and index >= len(wanted) - 2
    )
    result["plain_ball"] = bool(result["light_patch_frames"] <= 3)
    result["kept"] = bool(result["motion_kept"] and result["plain_ball"])
    (folder / "draws" / f"draw{draw}.check.json").write_text(json.dumps(result, indent=1))
    return result


if __name__ == "__main__":
    for name in sys.argv[2:]:
        r = check(name, int(sys.argv[1]))
        print(
            r["item"],
            "d",
            r["draw"],
            "lost",
            r["ball_lost_frames"],
            "second",
            r["second_ball_frames"],
            "miss med/p95 (radii)",
            r["miss_radii_median"],
            r["miss_radii_p95"],
            "end",
            r["end_miss_radii"],
            "size",
            r["ball_area_ratio_median"],
            "light frames",
            r["light_patch_frames"],
            "max",
            r["light_extra_max"],
            "| motion",
            r["motion_kept"],
            "plain",
            r["plain_ball"],
        )
