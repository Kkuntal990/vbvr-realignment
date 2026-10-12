"""O-61 apple videos checked against their composites: each apple, the count, the growth order."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

# The task is a count, not a timetable: Omni may grow the new apples in its own order and at its
# own moments as long as they come one at a time, with a still start and a held end, and as long
# as every apple that was on the tree keeps its place and colour. How far each growth is from the
# composite's moment is reported only.
APART_S = 0.25  # two apples must appear at least this far apart
START_S = 0.4  # nothing has half grown before this
HOLD_S = 0.8  # every growth is at least half done this long before the end
NEAR = 32.0  # colour distance (Lab units, lightness at 0.4) that still counts as the same apple
DISC = 0.6  # the apple's centre disc, in radii, whose median colour is read
SHAPE = 0.3  # least correlation of an apple's window with the composite's (a green apple is
# the colour of a sunlit leaf, so its colour alone cannot tell it from the leaf that replaces it)
EXTRA_REDNESS, EXTRA_YELLOW = 70, 90  # how much redder / yellower than the composite is "an apple"
CLASSES = ("red", "green", "yellow")


def lab(bgr: np.ndarray) -> np.ndarray:
    """Lab of one BGR colour, in 8-bit units."""
    pixel = np.uint8([[np.clip(bgr, 0, 255)]])
    return cv2.cvtColor(pixel, cv2.COLOR_BGR2LAB)[0, 0].astype(np.float32)


def far(a: np.ndarray, b: np.ndarray) -> float:
    """Colour distance, lightness counted at 0.4 (a relit apple stays the same apple)."""
    return float(np.linalg.norm((a - b) * np.float32([0.4, 1.0, 1.0])))


def read(path: Path) -> list[np.ndarray]:
    """All frames of a video at the shared size."""
    capture = cv2.VideoCapture(str(path))
    frames = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(
            cv2.resize(frame, restage.SIZE) if frame.shape[1] != restage.SIZE[0] else frame
        )
    capture.release()
    return frames


def discs(apples: list[dict]) -> list[tuple[tuple[slice, slice], np.ndarray]]:
    """Each apple's window and the mask of its centre disc inside it."""
    out = []
    for a in apples:
        r = int(np.ceil(a["radius"] * DISC)) + 1
        x, y = int(round(a["x"])), int(round(a["y"]))
        window = (slice(y - r, y + r + 1), slice(x - r, x + r + 1))
        yy, xx = np.mgrid[-r : r + 1, -r : r + 1]
        out.append((window, np.hypot(xx, yy) <= a["radius"] * DISC))
    return out


def window_of(apple: dict) -> tuple[slice, slice]:
    """The apple and a margin of leaf around it."""
    r = int(np.ceil(apple["radius"] * 1.4))
    x, y = int(round(apple["x"])), int(round(apple["y"]))
    return slice(y - r, y + r + 1), slice(x - r, x + r + 1)


def shape_match(frame: np.ndarray, original: np.ndarray, apple: dict) -> float:
    """Correlation of the apple's window with the composite's, in lightness (relight proof)."""
    window = window_of(apple)
    pair = []
    for image in (frame, original):
        grey = cv2.cvtColor(image[window], cv2.COLOR_BGR2GRAY).astype(np.float32)
        grey = cv2.GaussianBlur(grey, (0, 0), 1.0).ravel()
        pair.append((grey - grey.mean()) / (grey.std() + 1e-3))
    return float((pair[0] * pair[1]).mean())


def colours(frames: list[np.ndarray], regions: list) -> np.ndarray:
    """Median colour of every apple's centre disc in every frame (Lab), frame by apple."""
    out = np.zeros((len(frames), len(regions), 3), np.float32)
    for k, frame in enumerate(frames):
        for j, (window, mask) in enumerate(regions):
            out[k, j] = lab(np.median(frame[window][mask], axis=0))
    return out


def moments(series: np.ndarray, fps: int) -> dict:
    """When one apple's disc has moved 10 / 50 / 90 % of the way from the bare leaf to its end."""
    start = series[:6].mean(axis=0)
    end = series[-12:].mean(axis=0)
    change = end - start
    gain = float(np.linalg.norm(change))
    level = np.linalg.norm(series - start, axis=1) / (gain + 1e-6)  # how far from the bare leaf
    level = np.convolve(np.pad(level, 2, mode="edge"), np.ones(5) / 5, mode="valid")
    out: dict = {"gain": round(gain, 1)}
    for name, share in (("t10", 0.1), ("t50", 0.5), ("t90", 0.9)):
        above = np.flatnonzero(level > share)
        out[name] = float(above[0] / fps) if len(above) else None
    # grew, then went away again: after half-way, six frames in a row back at the bare leaf's
    # colour (a ripening apple is not monotone in any one colour measure, so this is the test)
    out["back_off"] = False
    if out["t50"] is not None:
        bare = (np.linalg.norm(series - start, axis=1) < min(NEAR, 0.4 * gain)).astype(int)
        out["back_off"] = bool(
            (np.convolve(bare[int(out["t50"] * fps) + 3 :], np.ones(6), "valid") == 6).any()
        )
    return out


def extras(frame: np.ndarray, original: np.ndarray, apples: list[dict]) -> dict:
    """Apple-sized red or yellow blobs the composite does not have, away from its apples."""
    radius = float(np.mean([a["radius"] for a in apples]))
    yy, xx = np.mgrid[0 : frame.shape[0], 0 : frame.shape[1]]
    near = np.zeros(frame.shape[:2], bool)
    for a in apples:
        near |= np.hypot(xx - a["x"], yy - a["y"]) < 2.4 * a["radius"]
    found = {}
    for name, level in (("red", EXTRA_REDNESS), ("yellow", EXTRA_YELLOW)):
        maps = []
        for image in (frame, original):
            b, g, r = (cv2.GaussianBlur(image, (0, 0), 2)[..., k].astype(int) for k in range(3))
            maps.append(r - np.maximum(g, b) if name == "red" else np.minimum(r, g) - b)
        mask = ((maps[0] - maps[1] > level) & ~near).astype(np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        count, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
        found[name] = int(
            sum(1 for k in range(1, count) if stats[k, cv2.CC_STAT_AREA] > 0.5 * np.pi * radius**2)
        )
    return found


def check(item: str, draw: int, video: Path | None = None, write: bool = True) -> dict:
    """Read every apple's colour over ``draws/draw<k>.mp4`` and compare with the composite."""
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    fps = report["fps"]
    frames = read(video or folder / "draws" / f"draw{draw}.mp4")
    originals = read(folder / "design" / "composite.mp4")
    length = min(len(frames), len(originals))
    frames, originals = frames[:length], originals[:length]
    apples = report["apples"]
    regions = discs(apples)
    seen, wanted = colours(frames, regions), colours(originals, regions)
    protos = {}
    for name in CLASSES:
        members = [j for j, a in enumerate(apples) if a["colour"] == name and not a["grown"]]
        members += [j for j, a in enumerate(apples) if a["colour"] == name and a["grown"]]
        if members:
            protos[name] = wanted[-12:, members].mean(axis=(0, 1))
    result_apples = []
    steady_ok = True
    for j, a in enumerate(apples):
        row: dict = {"x": a["x"], "y": a["y"], "colour": a["colour"], "grown": a["grown"]}
        if not a["grown"]:
            own = protos[a["colour"]]
            classes = [min(protos, key=lambda c: far(s, protos[c])) for s in seen[:, j]]
            worst = max(far(s, own) for s in seen[::3, j])
            shape = min(shape_match(frames[k], originals[k], a) for k in range(0, length, 3))
            row.update(
                kept=bool(
                    all(c == a["colour"] for c in classes[::3]) and worst < NEAR and shape >= SHAPE
                ),
                worst_dist=round(worst, 1), shape_min=round(shape, 2),
            )  # fmt: skip
            steady_ok &= row["kept"]
        else:
            m = moments(seen[:, j], fps)
            was = moments(wanted[:, j], fps)
            red = protos["red"]
            at_start = far(seen[:6, j].mean(axis=0), wanted[:6, j].mean(axis=0))
            at_end = far(seen[-12:, j].mean(axis=0), red)
            row.update(
                on_at_s=m["t50"], wanted_s=was["t50"], t10_s=m["t10"], t90_s=m["t90"],
                late_s=None if m["t50"] is None or was["t50"] is None
                else round(m["t50"] - was["t50"], 2),
                absent_at_start=bool(at_start < NEAR), red_at_end=bool(at_end < NEAR),
                dist_start=round(at_start, 1), dist_end=round(at_end, 1),
                back_off=m["back_off"], gain=m["gain"],
            )  # fmt: skip
        result_apples.append(row)
    grown = [r for r in result_apples if r["grown"]]
    on = sorted(r["on_at_s"] for r in grown if r["on_at_s"] is not None)
    seconds = length / fps
    first_extra = extras(frames[0], originals[0], apples)
    last_extra = extras(frames[-1], originals[-1], apples)
    overlap = int(sum(
        1 for a, b in zip(sorted(grown, key=lambda r: r["on_at_s"] or 0),
                          sorted(grown, key=lambda r: r["on_at_s"] or 0)[1:])
        if a["t90_s"] is not None and b["t10_s"] is not None and b["t10_s"] < a["t90_s"]
    ))  # fmt: skip
    result = {
        "item": item,
        "draw": draw,
        "frames": length,
        "count": report["count"],
        "reds_at_end": int(
            sum(
                1
                for r in result_apples
                if (r["colour"] == "red" and not r["grown"] and r["kept"])
                or (r["grown"] and r["red_at_end"])
            )
        ),  # fmt: skip
        "steady_apples_kept": bool(steady_ok),
        "grown_present_at_end": int(sum(r["red_at_end"] for r in grown)),
        "grown_absent_at_start": int(sum(r["absent_at_start"] for r in grown)),
        "grown_back_off": int(sum(r["back_off"] for r in grown)),
        "growths_overlapping": overlap,
        "added_first_frame": first_extra,
        "added_last_frame": last_extra,
        "closest_two_s": round(min((b - a for a, b in zip(on, on[1:])), default=9.0), 2),
        "first_on_s": round(on[0], 2) if on else None,
        "hold_s": round(seconds - on[-1], 2) if on else None,
        "per_apple": result_apples,
    }
    result["count_kept"] = bool(
        result["steady_apples_kept"] and len(on) == len(grown)
        and result["grown_present_at_end"] == len(grown)
        and result["grown_absent_at_start"] == len(grown) and result["grown_back_off"] == 0
        and result["reds_at_end"] == report["count"] and result["closest_two_s"] >= APART_S
        and result["first_on_s"] >= START_S and result["hold_s"] >= HOLD_S
        and not any(first_extra.values()) and not any(last_extra.values())
    )  # fmt: skip
    if write:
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
            "reds at end",
            r["reds_at_end"],
            "of",
            r["count"],
            "steady kept",
            r["steady_apples_kept"],
            "grown present",
            r["grown_present_at_end"],
            "absent at start",
            r["grown_absent_at_start"],
            "appear at",
            [(g["on_at_s"], g["wanted_s"]) for g in r["per_apple"] if g["grown"]],
            "closest two",
            r["closest_two_s"],
            "hold",
            r["hold_s"],
            "overlap",
            r["growths_overlapping"],
            "added",
            r["added_first_frame"],
            r["added_last_frame"],
            "kept",
            r["count_kept"],
        )
