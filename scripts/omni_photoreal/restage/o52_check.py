"""O-52 traffic videos checked against their composites: the lamps, the swap, every car.

Reads ``draws/draw<k>.mp4`` and ``design/composite.json`` / ``composite.mp4`` and writes
``draws/draw<k>.check.json`` with ``lights_kept``, true only if, at every sampled frame (eight a
second):

* each of the six lamps is lit or dark as in the composite (0.3 s around the swap are allowed),
  the swap happens once, at the composite's moment, and is held to the end;
* every car that can be judged (wide enough, mostly in the frame, not mostly behind a pole) is
  where the composite has it, in nearly every sampled frame: the composite's silhouette of the
  car (what differs from the bare photograph) is searched for in the draw's silhouettes and
  must be found, with enough overlap, within a fraction of the car's width of its place, and
  the car's picture must still correlate with the composite's (a draw that repaints a car
  into another car fails);
* nothing car-sized has appeared on the streets away from the composite's cars;
* no car stands in the junction box while its own light is red (a car of street B that was
  already inside at the swap may clear it).

The display digits are put back from the composite when a draw is installed
(``restage.restored``), so how well they match is reported and never fails a draw.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o52_check.py 1 O-52/00000 ...
"""

from __future__ import annotations

import json
import math
import sys

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

W, H = restage.SIZE
STEP = 3  # frames between sampled frames
SWAP_SLACK_S = 0.3  # lamps may differ from the composite this long around the swap
SWAP_LATE_S = 0.4  # the draw's swap may be this far from the composite's
LIT_FRAC = 0.5  # a lamp is lit when it is this far from its dark level towards its lit level
LAMP_CORE = 0.6  # share of a lens ellipse that is measured
LAMP_MISS_SHARE = 0.03  # share of a lamp's sampled frames that may disagree
MIN_WIDTH_PX = 40  # a car narrower than this is not judged
MAX_HIDDEN = 0.35  # nor one more than a third behind a pole, nor one leaving the frame
SIL_DIFF = 60  # sum of the three channel differences from the bare photograph that marks a car
LOOK_MIN = 0.5  # and the car's picture must correlate this well with the composite's (same car)
OVERLAP_MIN = 0.5  # overlap (intersection over union) of the composite's car with the draw's
MISS_SHARE = 0.25  # the best match may be this far from the composite's place, in car widths
CARS_MISS_SHARE = 0.08  # a car may be missed in this share of the frames it is judged in (min 1)
EXTRA_DIFF = 38.0  # high-pass difference (grey levels) of a new object
EXTRA_AREA = 0.45  # share of a car's area, at that row, that a new thing must reach
EXTRA_FRAMES = 2  # frames a new thing may be seen in


def read_both(item: str, draw: int) -> tuple[list[np.ndarray], list[np.ndarray], dict]:
    """The draw's and the composite's frames (same length, same size) and the report."""
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    frames = restage.read_frames(folder / "draws" / f"draw{draw}.mp4")
    originals = restage.read_frames(folder / "design" / "composite.mp4")
    count = min(len(frames), len(originals))
    return frames[:count], originals[:count], report


def ellipse_pixels(lamp: dict, share: float) -> tuple[np.ndarray, np.ndarray]:
    """Rows and columns of the inner part of a lens ellipse."""
    cx, cy = lamp["centre"]
    rx, ry = lamp["ellipse"]
    yy, xx = np.mgrid[0:H, 0:W]
    inside = ((xx - cx) / (rx * share)) ** 2 + ((yy - cy) / (ry * share)) ** 2 <= 1.0
    return np.nonzero(inside)


def lamp_levels(
    frames: list[np.ndarray], report: dict, indices: list[int]
) -> dict[str, np.ndarray]:
    """Mean brightness (max channel) of each lens, per sampled frame: ``"A_red"`` -> array."""
    out = {}
    for lamp in report["lamps"]:
        rows, cols = ellipse_pixels(lamp, LAMP_CORE)
        out[f"{lamp['head']}_{lamp['colour']}"] = np.array(
            [frames[k][rows, cols].max(axis=1).mean() for k in indices], np.float32
        )
    return out


def lit_states(measured: dict[str, np.ndarray], reference: dict[str, np.ndarray],
               report: dict, indices: list[int]) -> dict[str, np.ndarray]:  # fmt: skip
    """Which lamps are lit in the draw: brighter than halfway from dark to lit.

    The composite's own readings give each lamp's dark and lit level (the lit level of the amber
    lamps, never lit, is the mean gain of the others).
    """
    gains, dark = {}, {}
    for key, values in reference.items():
        level = np.array([report["lit"][key][k] if key in report["lit"] else 0.0 for k in indices])
        if key in report["lit"]:
            lit_mean = values[level > 0.98].mean() if (level > 0.98).any() else values.max()
            dark_mean = values[level < 0.02].mean() if (level < 0.02).any() else values.min()
            gains[key], dark[key] = lit_mean - dark_mean, dark_mean
        else:
            dark[key] = float(values.mean())
    mean_gain = float(np.mean(list(gains.values()))) if gains else 100.0
    return {
        key: values > dark[key] + LIT_FRAC * gains.get(key, mean_gain)
        for key, values in measured.items()
    }


def expected_lit(report: dict, indices: list[int]) -> dict[str, np.ndarray]:
    """The composite's lamps, lit (level over a half) per sampled frame; amber is never lit."""
    out = {}
    for lamp in report["lamps"]:
        key = f"{lamp['head']}_{lamp['colour']}"
        out[key] = (
            np.array([report["lit"][key][k] > 0.5 for k in indices])
            if key in report["lit"]
            else np.zeros(len(indices), bool)
        )
    return out


def head_state(lit: dict[str, np.ndarray], head: str) -> np.ndarray:
    """Per sampled frame: ``R`` (red lit, green dark), ``G``, or ``?`` (both or neither)."""
    red, green = lit[f"{head}_red"], lit[f"{head}_green"]
    return np.where(red & ~green, "R", np.where(green & ~red, "G", "?"))


def led(frame: np.ndarray) -> np.ndarray:
    """Lit red LED pixels."""
    b, g, r = (frame[..., k].astype(int) for k in range(3))
    return (r > 140) & (r - b > 70) & (r - g > 50)


def display_agreement(frames: list[np.ndarray], originals: list[np.ndarray], report: dict,
                      indices: list[int]) -> list[float]:  # fmt: skip
    """Overlap of the lit digit pixels, draw against composite, wherever a number is shown."""
    agree = []
    for head in ("A", "B"):
        corners = report["display"][head]
        xs, ys = [p[0] for p in corners], [p[1] for p in corners]
        box = (slice(min(ys), max(ys)), slice(min(xs), max(xs)))
        for k in indices:
            if report["count_shown"][head][k] is None:
                continue
            mine, theirs = led(frames[k])[box], led(originals[k])[box]
            union = (mine | theirs).sum()
            agree.append(1.0 if union == 0 else float((mine & theirs).sum() / union))
    return agree


def grey(frame: np.ndarray) -> np.ndarray:
    """A slightly blurred grey frame (float), the picture a car is matched in."""
    return cv2.GaussianBlur(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 1.0)


def silhouettes(frame: np.ndarray, plate: np.ndarray, skip: np.ndarray) -> np.ndarray:
    """Pixels that differ from the bare photograph (cars; lamp and display areas are skipped)."""
    difference = np.abs(frame.astype(np.int16) - plate.astype(np.int16)).sum(axis=2)
    mask = (difference > SIL_DIFF).astype(np.uint8)
    mask[skip > 0] = 0
    return cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))


def skip_mask(report: dict) -> np.ndarray:
    """Lamp and display areas, where a draw differs from the bare photograph on purpose."""
    skip = np.zeros((H, W), np.uint8)
    for lamp in report["lamps"]:
        cx, cy = lamp["centre"]
        reach = int(lamp["radius"] * 3.2)
        skip[
            max(int(cy) - reach, 0) : int(cy) + reach, max(int(cx) - reach, 0) : int(cx) + reach
        ] = 1
    for corners in report["display"].values():
        xs, ys = [p[0] for p in corners], [p[1] for p in corners]
        skip[max(min(ys) - 10, 0) : max(ys) + 10, max(min(xs) - 10, 0) : max(xs) + 10] = 1
    return skip


def find_car(
    draw_sil: np.ndarray, comp_sil: np.ndarray, box: list[int]
) -> tuple[float, float, float]:
    """Best overlap (intersection over union) of the composite's car with the draw's silhouettes.

    The composite's car is its silhouette inside ``box``; it is slid over the draw's silhouettes
    in a window around it. Colours do not count (a draw may repaint a car), place and size do.
    Returns the best overlap and the shift (dx, dy) at which it is found.
    """
    x0, y0, x1, y1 = box
    tx0, ty0, tx1, ty1 = max(x0, 0), max(y0, 0), min(x1, W - 1), min(y1, H - 1)
    template = comp_sil[ty0 : ty1 + 1, tx0 : tx1 + 1].astype(np.float32)
    count = float(template.sum())
    if count < 60:
        return -1.0, 0.0, 0.0
    width, height = tx1 - tx0 + 1, ty1 - ty0 + 1
    mx, my = int(0.4 * width), int(0.4 * height)
    sx0, sy0, sx1, sy1 = (
        max(tx0 - mx, 0),
        max(ty0 - my, 0),
        min(tx1 + mx, W - 1),
        min(ty1 + my, H - 1),
    )
    window = draw_sil[sy0 : sy1 + 1, sx0 : sx1 + 1].astype(np.float32)
    if window.shape[0] < template.shape[0] or window.shape[1] < template.shape[1]:
        return -1.0, 0.0, 0.0
    both = cv2.matchTemplate(window, template, cv2.TM_CCORR)
    here = cv2.matchTemplate(window, np.ones_like(template), cv2.TM_CCORR)
    overlap = both / np.maximum(count + here - both, 1.0)
    _, best, _, where = cv2.minMaxLoc(overlap)
    return float(best), float(sx0 + where[0] - tx0), float(sy0 + where[1] - ty0)


def appearance(draw: np.ndarray, original: np.ndarray, comp_sil: np.ndarray, box: list[int],
               shift: tuple[float, float]) -> float:  # fmt: skip
    """Correlation of the car's grey picture (draw against composite) over its silhouette."""
    x0, y0, x1, y1 = box
    dx, dy = int(round(shift[0])), int(round(shift[1]))
    ys, xs = np.nonzero(comp_sil[max(y0, 0) : min(y1 + 1, H), max(x0, 0) : min(x1 + 1, W)])
    ys, xs = ys + max(y0, 0), xs + max(x0, 0)
    keep = (ys + dy >= 0) & (ys + dy < H) & (xs + dx >= 0) & (xs + dx < W)
    if keep.sum() < 60:
        return -1.0
    mine, theirs = draw[ys[keep] + dy, xs[keep] + dx], original[ys[keep], xs[keep]]
    if mine.std() < 1e-3 or theirs.std() < 1e-3:
        return -1.0
    return float(np.corrcoef(mine, theirs)[0, 1])


def road_mask(report: dict) -> np.ndarray:
    """Pixels on the two streets (ground within the road's half width of either axis)."""
    cam = report["camera"]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    below = yy > report["horizon"] + 8
    x = (xx - W / 2) / cam["f"]
    up = -(yy - H / 2) / cam["f"]
    drop = math.sin(cam["pitch"]) - up * math.cos(cam["pitch"])
    t = cam["height"] / np.where(drop > 1e-3, drop, 1e-3)
    ground = np.stack([t * x, t * (up * math.sin(cam["pitch"]) + math.cos(cam["pitch"]))], axis=-1)
    rel = ground - np.array(cam["origin"], np.float32)
    a = rel @ np.array(cam["axis"]["A"], np.float32)
    b = rel @ np.array(cam["axis"]["B"], np.float32)
    half = report["road_half_m"]
    road = ((np.abs(b) <= half) & (np.abs(a) <= 70)) | ((np.abs(a) <= half) & (np.abs(b) <= 70))
    return (road & below & (drop > 1e-3)).astype(np.uint8)


def high_pass(frame: np.ndarray) -> np.ndarray:
    """Grey frame minus its own wide blur: structure without the exposure."""
    g = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32)
    return g - cv2.GaussianBlur(g, (0, 0), 12)


def stray_things(draw: np.ndarray, original: np.ndarray, report: dict, road: np.ndarray,
                 index: int) -> int:  # fmt: skip
    """Car-sized new things on the streets, away from the composite's own cars."""
    difference = cv2.GaussianBlur(np.abs(high_pass(draw) - high_pass(original)), (0, 0), 2.0)
    mask = ((difference > EXTRA_DIFF) & (road > 0)).astype(np.uint8)
    for car in report["cars"]:
        box = car["box"][index]
        if box is None:
            continue
        x0, y0, x1, y1 = box
        padx, pady = int(0.35 * (x1 - x0)) + 6, int(0.35 * (y1 - y0)) + 6
        mask[max(y0 - pady, 0) : y1 + pady, max(x0 - padx, 0) : x1 + padx] = 0
    for lamp in report["lamps"]:
        cx, cy = lamp["centre"]
        mask[max(int(cy - 60), 0) : int(cy + 60), max(int(cx - 60), 0) : int(cx + 60)] = 0
    for corners in report["display"].values():
        xs, ys = [p[0] for p in corners], [p[1] for p in corners]
        mask[max(min(ys) - 20, 0) : max(ys) + 20, max(min(xs) - 20, 0) : max(xs) + 20] = 0
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    count, _, stats, centres = cv2.connectedComponentsWithStats(mask, 8)
    found = 0
    scale = report["horizon"]
    for k in range(1, count):
        row = centres[k][1]
        metre = max(row - scale, 1.0) / report["camera"]["height"]
        expected = 0.5 * (4.4 * metre) * (1.7 * metre)
        if (
            stats[k, cv2.CC_STAT_AREA] >= EXTRA_AREA * expected
            and stats[k, cv2.CC_STAT_WIDTH] >= 0.4 * 4.4 * metre
        ):
            found += 1
    return found


def check(item: str, draw: int) -> dict:
    """Compare ``draws/draw<k>.mp4`` with the composite and write ``draw<k>.check.json``."""
    frames, originals, report = read_both(item, draw)
    count = len(frames)
    indices = list(range(0, count, STEP))
    fps, swap = report["fps"], report["swap_frame"]
    result: dict = {"item": item, "draw": draw, "frames": count,
                    "frames_wanted": report["frames"], "sampled": len(indices)}  # fmt: skip

    # ---- lamps and the swap
    measured = lamp_levels(frames, report, indices)
    reference = lamp_levels(originals, report, indices)
    lit = lit_states(measured, reference, report, indices)
    wanted = expected_lit(report, indices)
    times = np.array(indices) / fps
    away = np.abs(times - swap / fps) > SWAP_SLACK_S
    wrong = {key: int(((lit[key] != wanted[key]) & away).sum()) for key in lit}
    result["lamp_wrong_frames"] = wrong
    result["lamp_levels"] = {
        key: [round(float(v.min()), 1), round(float(v.max()), 1)] for key, v in measured.items()
    }
    states = {head: head_state(lit, head) for head in ("A", "B")}
    swaps = {}
    for head, first, last in (("A", "R", "G"), ("B", "G", "R")):
        seq = [s for s in states[head] if s != "?"]
        flips = sum(1 for a, b in zip(seq, seq[1:]) if a != b)
        moment = next((times[i] for i, s in enumerate(states[head]) if s == last), None)
        held = moment is not None and all(
            s == last for t, s in zip(times, states[head]) if t > moment + SWAP_SLACK_S
        )
        at_s = None if moment is None else round(float(moment), 2)
        swaps[head] = {"flips": flips, "at_s": at_s, "held": held,
                       "starts_right": bool(seq and seq[0] == first)}  # fmt: skip
    result["swap"] = swaps
    wanted_s = swap / fps
    swap_ok = all(
        v["flips"] == 1 and v["held"] and v["starts_right"] and v["at_s"] is not None
        and abs(v["at_s"] - wanted_s) <= SWAP_LATE_S
        for v in swaps.values()
    )  # fmt: skip
    lamps_ok = all(n <= max(1, int(LAMP_MISS_SHARE * away.sum())) for n in wrong.values())
    result["lamps_ok"], result["swap_ok"] = bool(lamps_ok), bool(swap_ok)

    # ---- digits (reported only)
    agree = display_agreement(frames, originals, report, indices)
    result["display_agreement_min"] = round(min(agree), 2) if agree else None
    result["display_agreement_median"] = round(float(np.median(agree)), 2) if agree else None

    # ---- cars
    plate = cv2.imread(str(restage.item_dir(item) / "design" / "plate.png"))
    plate = cv2.resize(plate, (W, H)) if plate.shape[1] != W else plate
    skip = skip_mask(report)
    draw_sil = {k: silhouettes(frames[k], plate, skip) for k in indices}
    comp_sil = {k: silhouettes(originals[k], plate, skip) for k in indices}
    draw_grey = {k: grey(frames[k]) for k in indices}
    comp_grey = {k: grey(originals[k]) for k in indices}
    cars, misplaced_total = [], 0
    for car in report["cars"]:
        scores, misses, looks, absent, judged, kept = [], [], [], 0, 0, 0
        flags = {}
        for k in indices:
            box = car["box"][k]
            if box is None:
                continue
            x0, y0, x1, y1 = box
            width = x1 - x0 + 1
            leaving = (
                x0 <= 1 or y0 <= 1 or x1 >= W - 2 or y1 >= H - 2
            )  # the box is cut by the frame
            if width < MIN_WIDTH_PX or car["hidden"][k] > MAX_HIDDEN or leaving:
                continue
            judged += 1
            score, dx, dy = find_car(draw_sil[k], comp_sil[k], box)
            if score < 0:  # too little of the car stands out from the road to be judged
                judged -= 1
                continue
            miss = math.hypot(dx, dy)
            look = appearance(draw_grey[k], comp_grey[k], comp_sil[k], box, (dx, dy))
            ok = (
                score >= OVERLAP_MIN
                and miss <= MISS_SHARE * width
                and (look < 0 or look >= LOOK_MIN)
            )
            kept += int(ok)
            absent += int(score < OVERLAP_MIN)
            scores.append(score)
            misses.append(miss)
            looks.append(look)
            flags[k] = ok
        share = kept / judged if judged else 1.0
        allowed = max(1, round(CARS_MISS_SHARE * judged))
        cars.append({
            "name": car["name"], "judged": judged, "kept": kept, "absent": absent,
            "kept_share": round(share, 3), "missed": judged - kept, "allowed": allowed,
            "score_median": round(float(np.median(scores)), 2) if scores else None,
            "score_min": round(float(np.min(scores)), 2) if scores else None,
            "look_median": round(float(np.median(looks)), 2) if looks else None,
            "miss_px_median": round(float(np.median(misses)), 1) if misses else None,
            "miss_px_p95": round(float(np.percentile(misses, 95)), 1) if misses else None,
            "flags": {str(k): v for k, v in flags.items() if not v},
        })  # fmt: skip
        misplaced_total += judged - kept
    result["cars"] = cars
    cars_ok = all(c["missed"] <= c["allowed"] for c in cars)
    result["cars_ok"] = bool(cars_ok)

    # ---- things that should not be there
    road = road_mask(report)
    stray = [k for k in indices if stray_things(frames[k], originals[k], report, road, k)]
    result["stray_frames"] = len(stray)
    result["stray_at"] = stray[:12]
    result["stray_ok"] = bool(len(stray) <= EXTRA_FRAMES)

    # ---- no car in the junction box while its own light is red
    violations = []
    for car in report["cars"]:
        inside = car["inside_box"]
        found = {c["name"]: c for c in cars}[car["name"]]
        for k in indices:
            if not inside[k] or str(k) in found["flags"]:
                continue
            state = states[car["light"]][indices.index(k)]
            red_now = state == "R"
            clearing = car["light"] == "B" and inside[swap]
            if red_now and not clearing and abs(k / fps - swap / fps) > SWAP_SLACK_S:
                violations.append([car["name"], k])
    result["red_inside"] = violations[:12]
    result["red_inside_ok"] = not violations

    result["lights_kept"] = bool(
        lamps_ok and swap_ok and cars_ok and result["stray_ok"] and not violations
    )
    (restage.item_dir(item) / "draws" / f"draw{draw}.check.json").write_text(
        json.dumps(result, indent=1)
    )
    return result


if __name__ == "__main__":
    for name in sys.argv[2:]:
        r = check(name, int(sys.argv[1]))
        print({k: v for k, v in r.items() if k not in ("cars",)})
        for car in r["cars"]:
            print("   ", {k: v for k, v in car.items() if k != "flags"})
