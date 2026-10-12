"""O-22 crane videos checked against their composites: every container's place, colour, count.

Four things are measured on frames two apart. *Count*: for each container colour, the number
of container-sized boxes of that paint under the crane against the composite's (a difference
is a container that appeared, stayed behind or vanished). *At rest*: a container the
composite has standing still must match the composite inside its own rectangle. *In the air*:
the carried container's paint should be centred near where the composite carries it; Omni runs
a few frames early or late there (looked at: the moves are the planned ones), so this is
reported and only a large share fails. *Between moves*: at every still moment between two moves
and at the end, every container must stand where the plan has it, which fixes the order of the
moves.
"""

from __future__ import annotations

import json
import sys

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

DE_LIMIT = 24.0  # CIE76 distance between the two videos inside a resting container
CARRY_OFF = 0.7  # container widths the carried container's paint may be from its planned place
EVERY = 2
HUES = {"R": (173, 7), "O": (8, 18), "Y": (19, 34), "G": (50, 90), "B": (96, 122)}  # OpenCV hue


def lab(pixels: np.ndarray) -> np.ndarray:
    """Mean colour of BGR pixels as CIE Lab."""
    pixel = np.uint8([[pixels.reshape(-1, 3).mean(axis=0)]])
    out = cv2.cvtColor(pixel, cv2.COLOR_BGR2LAB)[0, 0].astype(float)
    return np.array([out[0] * 100 / 255, out[1] - 128, out[2] - 128])


def paint(frame: np.ndarray, letter: str, area: np.ndarray) -> np.ndarray:
    """Pixels painted in a container colour inside the working area, as a mask."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    low, high = HUES[letter]
    hue = hsv[..., 0]
    in_hue = (hue >= low) | (hue <= high) if low > high else (hue >= low) & (hue <= high)
    return in_hue & (hsv[..., 1] > 120) & (hsv[..., 2] > 80) & area


def boxes(mask: np.ndarray, cw: int, ch: int) -> int:
    """Container-sized, box-shaped patches of one paint colour (a sunset sky is neither)."""
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    found = 0
    for k in range(1, count):
        w, h, area = (
            stats[k, i] for i in (cv2.CC_STAT_WIDTH, cv2.CC_STAT_HEIGHT, cv2.CC_STAT_AREA)
        )
        found += bool(
            0.45 <= area / (cw * ch) <= 1.7
            and area / (w * h) > 0.6
            and 0.6 <= w / cw <= 1.5
            and 0.6 <= h / ch <= 1.6
        )
    return found


def check(item: str, draw: int) -> dict:
    """Compare ``draws/draw<k>.mp4`` with the composite; see the module docstring."""
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    cw, ch = report["container"]
    sx0, sy0, sx1, sy1 = report["sign_box"]
    places = report["places"]
    area = np.zeros((restage.SIZE[1], restage.SIZE[0]), bool)
    top = min(p[1] for frame in places for p in frame.values())
    area[int(top) - 8 : report["ground"] + 6, int(report["bay_x"][0] - cw) : sx0 - 12] = True
    capture = cv2.VideoCapture(str(folder / "draws" / f"draw{draw}.mp4"))
    source = cv2.VideoCapture(str(folder / "design" / "composite.mp4"))
    yy, xx = np.mgrid[0 : restage.SIZE[1], 0 : restage.SIZE[0]]
    rest_right = rest_total = carry_off = carry_total = count_wrong = index = 0
    seen: dict[str, int] = {}  # frames in which the composite shows exactly one box of a colour
    differs: dict[str, int] = {}  # frames in which the video does not
    sampled = 0
    backdrop = []  # how far the scene away from the work differs from the composite, per frame
    away = ~area
    away[sy0 - 8 : sy1 + 8, sx0 - 8 : sx1 + 8] = False
    end_wrong = []
    stops = {min(cut, len(places) - 1): True for cut in [*report["cuts"], len(places) - 1]}
    while index < len(places):
        ok, frame = capture.read()
        ok2, original = source.read()
        if not ok or not ok2:
            break
        if frame.shape[1] != restage.SIZE[0]:
            frame = cv2.resize(frame, restage.SIZE)
        last = index == len(places) - 1
        if index % EVERY == 0 or last or index in stops:
            earlier = places[max(index - EVERY, 0)]
            for letter, (left, y) in places[index].items():
                mine, theirs = paint(frame, letter, area), paint(original, letter, area)
                seen[letter] = seen.get(letter, 0) + (boxes(theirs, cw, ch) == 1)
                differs[letter] = differs.get(letter, 0) + (boxes(mine, cw, ch) != 1)
                moving = earlier.get(letter) != [left, y]
                if moving and not last:
                    carry_total += 1
                    if mine.sum() < 0.3 * cw * ch:
                        carry_off += 1
                        continue
                    near = mine & (np.abs(xx - (left + cw / 2)) < cw * 1.6)
                    centre = np.array([xx[near].mean(), yy[near].mean()]) if near.any() else None
                    resting = [p for k, p in places[index].items() if HUES[k] == HUES[letter]]
                    planned = np.array(
                        [
                            np.mean([p[0] for p in resting]) + cw / 2,
                            np.mean([p[1] for p in resting]) + ch / 2,
                        ]
                    )
                    carry_off += centre is None or np.linalg.norm(centre - planned) > CARRY_OFF * cw
                    continue
                x0, y0 = int(left + cw * 0.2), int(y + ch * 0.2)
                x1, y1 = int(left + cw * 0.8), int(y + ch * 0.8)
                distance = float(
                    np.linalg.norm(lab(frame[y0:y1, x0:x1]) - lab(original[y0:y1, x0:x1]))
                )
                rest_total += 1
                rest_right += distance <= DE_LIMIT
                if index in stops and distance > DE_LIMIT:
                    stops[index] = False
                if last and distance > DE_LIMIT:
                    end_wrong.append(letter)
            sampled += 1
            small = cv2.resize(frame, (320, 180)).astype(np.float32)
            there = cv2.resize(original, (320, 180)).astype(np.float32)
            keep = cv2.resize(away.astype(np.uint8), (320, 180)) > 0
            backdrop.append(float(np.abs(small - there).mean(axis=2)[keep].mean()))
        index += 1
    # a colour the composite itself cannot be counted in (an orange container before an orange
    # sunset sky) is not counted in the video either
    countable = [c for c, n in seen.items() if n >= 0.9 * sampled]
    count_wrong = max((differs[c] for c in countable), default=0)
    result = {
        "item": item,
        "draw": draw,
        "frames": index,
        "colours_counted": countable,
        "frames_right_share": round(rest_right / max(rest_total, 1), 3),
        "carried_off_share": round(carry_off / max(carry_total, 1), 3),
        "count_wrong_frames": int(count_wrong),
        "states_right_between_moves": [bool(v) for _, v in sorted(stops.items())],
        # a part whose sky or crane was redrawn differently shows as a jump of this number
        "backdrop_change_max": round(max(backdrop), 1),
        "backdrop_change_median": round(float(np.median(backdrop)), 1),
        "wrong_at_end": end_wrong,
    }
    result["stacks_kept"] = bool(
        all(stops.values())
        and result["frames_right_share"] >= 0.93
        and count_wrong <= 4
        and result["carried_off_share"] <= 0.45
        and not end_wrong
        and index >= len(places) - 2
        and result["backdrop_change_max"] <= max(14.0, 2.2 * result["backdrop_change_median"])
    )
    (folder / "draws" / f"draw{draw}.check.json").write_text(json.dumps(result, indent=1))
    return result


if __name__ == "__main__":
    for name in sys.argv[2:]:
        r = check(name, int(sys.argv[1]))
        print(
            r["item"],
            "d",
            r["draw"],
            "frames",
            r["frames"],
            "at rest right",
            r["frames_right_share"],
            "carried off",
            r["carried_off_share"],
            "count wrong frames",
            r["count_wrong_frames"],
            "states",
            "".join("Y" if v else "n" for v in r["states_right_between_moves"]),
            "backdrop med/max",
            r["backdrop_change_median"],
            r["backdrop_change_max"],
            "kept",
            r["stacks_kept"],
        )
