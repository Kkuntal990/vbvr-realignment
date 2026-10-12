"""G-54 flask videos checked against their composites: colour in the tubes, levels in the vessels.

``flow_kept`` is true only if, in the Omni video,

* along every tube the colour is where the composite has it: at sample points along the tube the
  pair's colour is present once the colour has arrived there, and absent before (frames within
  ``TRANSITION`` of the arrival are not judged: a few frames of timing slack), in
  ``TUBE_SHARE`` of the judged (point, frame) pairs, and every point is coloured at the end;
* nothing else appears: outside the vessels and tubes, no pair colour and no change of more than
  a few hundred pixels against the composite (an added flask, a tube sent another way);
* each vessel's water has its pair's colour and its level (share of the body, measured the same
  way on the composite) is within ``LEVEL_TOL`` at the start and at the end;
* no water of another pair's colour fills any vessel (``FOREIGN_LIMIT`` of its inside).

Colour is judged by CIE Lab distance to the pair's colour as the composite renders it, and a
pixel is the colour of the nearest of the sample's pair colours, so a pale draw still reads as
its own pair and a lavender is not taken for a blue.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

DE_WATER = 24.0  # Lab distance within which a pixel is a pair's water (nearest pair colour)
DE_TUBE = 26.0  # the same for the thin tube, taken as the closest pixel within TUBE_REACH
TUBE_REACH = 4  # px a tube may sit off the composite's line in the Omni video
POINTS = 14  # sample points along each tube
STEP = 2  # every second frame is judged
TRANSITION = 4  # frames around a point's arrival that are not judged
TUBE_SHARE = 0.94  # share of judged (point, frame) pairs that must agree with the composite
END_FRAMES = 6  # the last frames, in which every tube point must be coloured
LEVEL_TOL = 0.16  # level (share of a vessel's body) at the start and at the end
LEVEL_MID_TOL = 0.25  # at the quarter points: reported, and judged at 3 of 4
FOREIGN_LIMIT = 0.04  # share of a vessel's inside that may read as another pair's colour
FOREIGN_MARGIN = 8.0  # how much nearer another pair's colour than its own, to be clearly foreign
STRAY_COLOUR = 120  # px of a pair's colour that may lie outside the vessels and tubes
STRAY_CHANGE = 800  # px outside them that may differ from the composite (blurred, > 25 grey)
WATER_ROW = 0.40  # share of a row's inside that makes it a water row
OWN_RATIO = 0.6  # a vessel's water share at the end, against the composite's


def lab(frame: np.ndarray) -> np.ndarray:
    """A BGR uint8 image as CIE Lab (L 0-100)."""
    return cv2.cvtColor(frame.astype(np.float32) / 255.0, cv2.COLOR_BGR2LAB)


def load(path: Path) -> list[np.ndarray]:
    """Frames of a video at the run's size."""
    return restage.read_frames(path)


def references(report: dict, frames: list[np.ndarray]) -> np.ndarray:
    """Lab colour of each pair's water as the composite renders it (tube water, mean)."""
    refs = []
    last = lab(frames[-1])
    for tube in report["tubes"]:
        line = np.array(tube["polyline"])
        mid = line[len(line) // 6 : -len(line) // 6]
        refs.append(np.mean([last[int(round(y)), int(round(x))] for x, y in mid], axis=0))
    return np.array(refs)


def vessel_references(report: dict, frames: list[np.ndarray], masks: list) -> np.ndarray:
    """Lab colour of each pair's water inside its vessels, as the composite renders it."""
    refs: dict[int, list[np.ndarray]] = {}
    for v, mask in zip(report["vessels"], masks):
        k = int(np.argmax(v["level"]))
        row = int(v["level_row"][k]) + 4
        wet = cv2.erode(mask, np.ones((5, 5), np.uint8))
        wet[:row] = 0
        values = lab(frames[k])[wet > 0]
        if len(values):
            refs.setdefault(v["pair"], []).append(np.median(values, axis=0))
    # the last row is empty glass: what the inside of a vessel above its water looks like
    clear = []
    for v, mask in zip(report["vessels"], masks):
        k = int(np.argmin(v["level"]))
        row = int(v["level_row"][k]) - 4
        dry = cv2.erode(mask, np.ones((5, 5), np.uint8))
        dry[max(row, 0) :] = 0
        values = lab(frames[k])[dry > 0]
        if len(values):
            clear.append(np.median(values, axis=0))
    return np.array([*(np.mean(refs[p], axis=0) for p in sorted(refs)), np.mean(clear, axis=0)])


def vessel_masks(report: dict) -> list[np.ndarray]:
    """Mask (frame size) of each vessel's inner outline from the cap row down to its floor."""
    masks = []
    for v in report["vessels"]:
        mask = np.zeros((restage.SIZE[1], restage.SIZE[0]), np.uint8)
        cv2.fillPoly(mask, [np.array(v["interior_outline"], np.int32)], 1)
        mask[: int(v["cap_row"])] = 0
        mask[int(v["base_row"]) + 1 :] = 0
        masks.append(mask)
    return masks


def distances(frame_lab: np.ndarray, refs: np.ndarray, box: tuple) -> np.ndarray:
    """Lab distance from every pixel of a box (x0, y0, x1, y1) to each reference colour."""
    x0, y0, x1, y1 = box
    return np.linalg.norm(frame_lab[y0:y1, x0:x1][..., None, :] - refs[None, None], axis=3)


def level_of(share: np.ndarray, rows: np.ndarray, base: int, cap: int) -> float:
    """Level (0-1 of the body) from the share of water in each row of a vessel's inside."""
    water = share >= WATER_ROW
    for k in range(len(water)):
        if water[k] and water[k:].mean() >= 0.75:
            return float(np.clip((base - rows[k]) / max(base - cap, 1), 0, 1))
    return 0.0


def read_vessel(frame_lab: np.ndarray, refs: np.ndarray, report: dict, masks: list) -> list[dict]:
    """Per vessel: water level, its share of the inside, the pair its colour is nearest to.

    A pixel is water when some pair's colour is nearer to it (and within ``DE_WATER``) than the
    colour of empty glass is. The level comes from the rows that are mostly water, the colour
    from the median of the pixels under that level (a pale lavender and a pale blue sit only 10
    apart, so single pixels are not told apart: the median is), and a foreign share is the part
    of the inside that is clearly (``FOREIGN_MARGIN``) nearer another pair's colour than its own.
    """
    out = []
    n = len(refs) - 1
    for v, mask in zip(report["vessels"], masks):
        x0, y0, x1, y1 = v["box"]
        box = (x0 - 2, y0 - 2, x1 + 2, y1 + 2)
        d = distances(frame_lab, refs, box)
        inside = mask[box[1] : box[3], box[0] : box[2]] > 0
        pairs, clear = d[..., :n], d[..., n]
        closest = pairs.min(axis=2)
        water = (closest <= DE_WATER) & (closest < clear) & inside
        other = np.delete(pairs, v["pair"], axis=2).min(axis=2)
        foreign = water & (other + FOREIGN_MARGIN < pairs[..., v["pair"]])
        rows = np.flatnonzero(inside.any(axis=1))
        share = np.array([water[r][inside[r]].mean() for r in rows if inside[r].any()])
        level = level_of(share, rows + box[1], int(v["base_row"]), int(v["cap_row"]))
        under = water.copy()
        under[: int(round(v["base_row"] - level * (v["base_row"] - v["cap_row"]))) - box[1] + 3] = 0
        median = np.median(frame_lab[box[1] : box[3], box[0] : box[2]][under], axis=0)
        out.append({
            "level": level,
            "water_share": float(water.sum() / max(inside.sum(), 1)),
            "foreign_share": float(foreign.sum() / max(inside.sum(), 1)),
            "colour_of": int(np.linalg.norm(refs[:n] - median, axis=1).argmin())
            if under.sum() >= 12 else -1,
        })  # fmt: skip
    return out


def tube_points(report: dict) -> list[np.ndarray]:
    """``POINTS`` evenly spread (x, y) along each tube's polyline (the ends left out)."""
    out = []
    for tube in report["tubes"]:
        line = np.array(tube["polyline"], float)
        d = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
        s = np.linspace(0.06, 0.94, POINTS) * d[-1]
        out.append(np.stack([np.interp(s, d, line[:, 0]), np.interp(s, d, line[:, 1])], 1))
    return out


def near_colour(frame_lab: np.ndarray, point: np.ndarray, ref: np.ndarray) -> float:
    """Smallest Lab distance to ``ref`` among the pixels within ``TUBE_REACH`` of a point."""
    x, y = int(round(point[0])), int(round(point[1]))
    patch = frame_lab[y - TUBE_REACH : y + TUBE_REACH + 1, x - TUBE_REACH : x + TUBE_REACH + 1]
    return float(np.linalg.norm(patch - ref, axis=2).min())


def allowed_zone(report: dict) -> np.ndarray:
    """Where the composite has vessels (a margin around them, the shelf under) and tubes."""
    zone = np.zeros((restage.SIZE[1], restage.SIZE[0]), np.uint8)
    for v in report["vessels"]:
        x0, y0, x1, y1 = v["box"]
        slack = int(0.2 * (x1 - x0)) + 10
        cv2.rectangle(zone, (x0 - slack, y0 - 10), (x1 + slack, y1 + 40), 1, -1)
    for tube in report["tubes"]:
        cv2.polylines(zone, [np.array(tube["polyline"], np.int32)], False, 1, 15)
    return zone > 0


def strays(frame: np.ndarray, plan: np.ndarray, refs: np.ndarray, zone: np.ndarray) -> tuple:
    """Pixels outside ``zone`` that show a pair's colour, and that differ from the composite."""
    frame_lab = lab(frame)
    coloured = np.zeros(zone.shape, bool)
    for ref in refs:
        coloured |= np.linalg.norm(frame_lab - ref, axis=2) < 18
    grey = lambda f: cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32)  # noqa: E731
    change = cv2.GaussianBlur(np.abs(grey(frame) - grey(plan)), (0, 0), 2) > 25
    return int((coloured & ~zone).sum()), int((change & ~zone).sum())


def check(item: str, draw: int | str, video: Path | None = None) -> dict:
    """Compare ``draws/draw<k>.mp4`` (or the composite, for ``draw="composite"``) with the plan.

    ``video`` names another file to judge instead (the result is then not written to disk).
    """
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    composite = load(folder / "design" / "composite.mp4")
    if video is None:
        video = folder / "design" / "composite.mp4"
        if draw != "composite":
            video = folder / "draws" / f"draw{draw}.mp4"
    frames = load(video)
    count = min(len(frames), len(composite), report["frames"])
    refs = references(report, composite)
    masks = vessel_masks(report)
    wet_refs = vessel_references(report, composite, masks)
    points = tube_points(report)
    judged = agree = 0
    wrong = []
    for t, tube in enumerate(report["tubes"]):
        reached = np.array(tube["reached"])
        # frame at which the colour arrives at each sample point (the fraction along the tube)
        along = np.linspace(0.06, 0.94, POINTS)
        arrive = [int(np.argmax(reached >= a)) if reached.max() >= a else 10**6 for a in along]
        for k in range(0, count, STEP):
            frame_lab = lab(frames[k])
            for j in range(POINTS):
                if abs(k - arrive[j]) <= TRANSITION:
                    continue
                near = near_colour(frame_lab, points[t][j], refs[t])
                coloured = near <= DE_TUBE
                judged += 1
                if coloured == (k > arrive[j]):
                    agree += 1
                else:
                    wrong.append((t, j, k))
    end_lab = [lab(frames[k]) for k in range(count - END_FRAMES, count)]
    end_hit = [
        float(np.mean([min(near_colour(f, p, refs[t]) for f in end_lab) <= DE_TUBE for p in pts]))
        for t, pts in enumerate(points)
    ]
    sampled = [0, count // 4, count // 2, 3 * count // 4, count - 1]
    vessels = []
    for k in sampled:
        mine = read_vessel(lab(frames[k]), wet_refs, report, masks)
        plan = read_vessel(lab(composite[k]), wet_refs, report, masks)
        vessels.append({"frame": k, "video": mine, "composite": plan})
    zone = allowed_zone(report)
    found = [strays(frames[k], composite[k], refs, zone) for k in sampled]
    stray_colour, stray_change = max(f[0] for f in found), max(f[1] for f in found)
    first, last = vessels[0], vessels[-1]
    errors_start = [
        abs(a["level"] - b["level"]) for a, b in zip(first["video"], first["composite"])
    ]
    errors_end = [abs(a["level"] - b["level"]) for a, b in zip(last["video"], last["composite"])]
    mid_ok = [
        np.mean([abs(a["level"] - b["level"]) <= LEVEL_MID_TOL
                 for a, b in zip(s["video"], s["composite"])])
        for s in vessels[1:4]
    ]  # fmt: skip
    foreign = max(a["foreign_share"] for s in vessels for a in s["video"])
    own_end = [
        a["water_share"] / max(b["water_share"], 1e-3)
        for a, b in zip(last["video"], last["composite"])
    ]  # share of the inside that is water, against the composite's
    wrong_colour = [
        (v["id"], s["frame"], a["colour_of"])
        for s in (first, last)
        for v, a in zip(report["vessels"], s["video"])
        if a["colour_of"] != v["pair"]
    ]  # vessels whose water is nearest to another pair's colour (or is absent)
    result = {
        "item": item,
        "draw": draw,
        "frames": count,
        "tube_agree": round(agree / max(judged, 1), 4),
        "tube_judged": judged,
        "tube_end_coloured": [round(x, 3) for x in end_hit],
        "level_err_start": [round(e, 3) for e in errors_start],
        "level_err_end": [round(e, 3) for e in errors_end],
        "level_mid_share_ok": [round(x, 2) for x in mid_ok],
        "foreign_share_max": round(foreign, 4),
        "water_share_end_vs_composite": [round(x, 3) for x in own_end],
        "vessels_with_wrong_colour": wrong_colour,
        "stray_colour_px_max": stray_colour,
        "stray_change_px_max": stray_change,
        "worst_tube_misses": [list(w) for w in wrong[:6]],
    }
    result["flow_kept"] = bool(
        result["tube_agree"] >= TUBE_SHARE
        and min(end_hit) >= 0.93
        and max(errors_start) <= LEVEL_TOL
        and max(errors_end) <= LEVEL_TOL
        and np.mean(mid_ok) >= 0.75
        and foreign <= FOREIGN_LIMIT
        and min(own_end) >= OWN_RATIO
        and not wrong_colour
        and stray_colour <= STRAY_COLOUR
        and stray_change <= STRAY_CHANGE
    )
    if draw != "composite" and video.parent.name == "draws":
        (folder / "draws" / f"draw{draw}.check.json").write_text(json.dumps(result, indent=1))
    return result


if __name__ == "__main__":
    for name in sys.argv[2:]:
        r = check(name, sys.argv[1] if sys.argv[1] == "composite" else int(sys.argv[1]))
        print(
            r["item"],
            "draw",
            r["draw"],
            "tube",
            r["tube_agree"],
            "end",
            r["tube_end_coloured"],
            "level err start/end",
            r["level_err_start"],
            r["level_err_end"],
            "foreign",
            r["foreign_share_max"],
            "water vs comp",
            r["water_share_end_vs_composite"],
            "wrong colour",
            r["vessels_with_wrong_colour"],
            "stray colour/change px",
            r["stray_colour_px_max"],
            r["stray_change_px_max"],
            "KEPT" if r["flow_kept"] else "no",
        )
