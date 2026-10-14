"""G-158 ring-lamp videos checked against their composites: which rings are lit, and when.

The staging (``g158_tyres.py``) hangs a tyre or a wheel on a garage wall for every abstract circle,
with a ring lamp round each; the lamps round the bare tyres (the ones you can see the wall through)
come on red one after another, those round the complete wheels never do. A video of ``draws/`` is
kept when

* every ring is lit or dark as the composite has it in every sampled frame, a ring being allowed
  to come on up to 0.25 s early or late (the red in the ring's band is measured against the same
  band in the video's own first frames);
* the rings come on one at a time, in the planned order, and none goes off again;
* no ring round a complete wheel is ever lit, and at the end exactly the bare tyres' rings are lit;
* every tyre and wheel is unchanged apart from the glow: the middle of a bare tyre still shows the
  wall and the middle of a wheel still shows its rim (compared with the composite's own frame).

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g158_check.py check \\
        G-158/00000 draw1 draw1.still
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g158_check.py calibrate \\
        G-158/00000

``calibrate`` runs the check on the composite itself and on a copy of it made to look like a
polished video (it must pass), and on videos made wrong on purpose (each must fail).
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

FPS = restage.FPS
LIT = 0.45  # a ring is lit when its band's red gain is above this share of the composite's
DARK = 0.25  # and dark when it is below this one
KEPT = 0.30  # a lit ring must stay above this share
EARLY_LATE_S = 0.25  # a ring may come on this much earlier or later than the composite's
APART_S = 0.30  # two rings must come on at least this far apart (one at a time)
SAMPLE_EVERY = 2  # frames
SAME_EVERY = 6  # frames between those compared with the composite's own
SAME_BARE = 0.78  # a bare tyre's middle: this share of the hole's radius
SAME_WHEEL = 0.55  # a wheel's middle: this share of its radius
SAME_MAX = 17.0  # gray levels of difference (tone taken out, blurred) a middle may differ by


def disc_index(shape: tuple[int, int], centre: tuple[float, float], radius: float,
               hole: float = 0.0) -> np.ndarray:  # fmt: skip
    """Flat pixel indices of the disc (or ring, with ``hole``) round ``centre``."""
    x0, y0 = max(int(centre[0] - radius) - 2, 0), max(int(centre[1] - radius) - 2, 0)
    x1, y1 = min(int(centre[0] + radius) + 3, shape[1]), min(int(centre[1] + radius) + 3, shape[0])
    yy, xx = np.mgrid[y0:y1, x0:x1]
    d = np.hypot(xx - centre[0], yy - centre[1])
    mask = (d <= radius) & (d >= hole)
    return (yy[mask] * shape[1] + xx[mask]).astype(np.int64)


def band_indices(report: dict[str, Any], shape: tuple[int, int]) -> list[np.ndarray]:
    """Flat pixel indices of every ring's band (its tube and a margin) without its neighbours'."""
    ring, tube = report["ring"]["radius"], report["ring"]["tube_radius"]
    margin = tube + 3.0
    found = []
    for tyre in report["tyres"]:
        cx, cy = tyre["centre"]
        index = disc_index(shape, (cx, cy), ring + margin, ring - margin)
        yy, xx = np.divmod(index, shape[1])
        keep = np.ones(len(index), bool)
        for other in report["tyres"]:
            if other is not tyre:
                ox, oy = other["centre"]
                keep &= np.hypot(xx - ox, yy - oy) > ring + margin + 0.5
        found.append(index[keep])
    return found


def gains(frames: list[np.ndarray], bands: list[np.ndarray]) -> np.ndarray:
    """Red gain of every band in every frame: (rings, frames), the first frames' level taken off.

    Redness is R minus the mean of G and B; each ring's band is read in the video's own first six
    frames and that level is subtracted, so a brick wall or an exposure change is not a lamp.
    """
    series = []
    for frame in frames:
        red = frame[..., 2].astype(np.float32) - 0.5 * (
            frame[..., 1].astype(np.float32) + frame[..., 0].astype(np.float32)
        )
        flat = red.ravel()
        series.append([float(flat[b].mean()) for b in bands])
    levels = np.array(series).T
    return levels - np.median(levels[:, :6], axis=1, keepdims=True)


def smoothed(levels: np.ndarray) -> np.ndarray:
    """Three-frame running median along time (one bad frame is not a switch)."""
    padded = np.pad(levels, ((0, 0), (1, 1)), mode="edge")
    return np.median(np.stack([padded[:, :-2], padded[:, 1:-1], padded[:, 2:]]), axis=0)


def crossing(levels: np.ndarray, level: float) -> int | None:
    """First frame at which a ring's gain is above ``level`` (None: never)."""
    above = np.flatnonzero(levels > level)
    return int(above[0]) if len(above) else None


def middles(frames: list[np.ndarray], report: dict[str, Any], picks: list[int]) -> np.ndarray:
    """Blurred gray level of every tyre's middle at the picked frames: a list of pixel vectors."""
    shape = frames[0].shape[:2]
    indices = []
    for tyre in report["tyres"]:
        if tyre["kind"] == "bare":
            radius = SAME_BARE * tyre["inner_radius"]
        else:
            radius = SAME_WHEEL * tyre["radius"]
        indices.append(disc_index(shape, tuple(tyre["centre"]), radius))
    out = []
    for k in picks:
        gray = cv2.GaussianBlur(frames[k].astype(np.float32) @ np.float32([0.114, 0.587, 0.299]),
                                (0, 0), 2.0)  # fmt: skip
        out.append([gray.ravel()[i] for i in indices])
    return out  # type: ignore[return-value]


def unlike(mine: np.ndarray, theirs: np.ndarray) -> float:
    """Mean absolute gray-level difference of two patches once a gain and an offset are fitted."""
    design = np.stack([theirs, np.ones_like(theirs)], axis=1)
    gain, offset = np.linalg.lstsq(design, mine, rcond=None)[0]
    return float(np.abs(mine - (gain * theirs + offset)).mean())


def check_frames(frames: list[np.ndarray], reference: list[np.ndarray],
                 report: dict[str, Any]) -> dict[str, Any]:  # fmt: skip
    """The check of a list of frames against the composite's frames and report."""
    shape = frames[0].shape[:2]
    bands = band_indices(report, shape)
    tyres = report["tyres"]
    wanted_order = report["order"]
    ref = smoothed(gains(reference, bands))
    final_ref = ref[:, -6:].mean(axis=1)
    scale = float(np.median([final_ref[i] for i in wanted_order]))
    mine = smoothed(gains(frames, bands))
    count = len(frames)
    seconds = count / FPS
    rows, slack = [], int(round(EARLY_LATE_S * FPS))
    for i, tyre in enumerate(tyres):
        planned = crossing(ref[i], LIT * scale) if i in wanted_order else None
        found = crossing(mine[i], LIT * scale)
        row = {"index": i, "kind": tyre["kind"], "planned_frame": planned, "lit_frame": found,
               "max_gain": round(float(mine[i].max()), 1),
               "end_gain": round(float(mine[i][-10:].mean()), 1)}  # fmt: skip
        row["late_s"] = (
            None if found is None or planned is None else round((found - planned) / FPS, 2)
        )
        row["off_again"] = bool(found is not None
                                and (mine[i][found + 6 :] < KEPT * scale).any())  # fmt: skip
        rows.append(row)
    # every ring lit or dark as the composite has it, in every sampled frame
    wrong = []
    for k in range(0, count, SAMPLE_EVERY):
        for i, row in enumerate(rows):
            gain = mine[i][k]
            if row["planned_frame"] is None:  # never lit: dark all along
                bad = gain > DARK * scale
            else:  # dark until it may start, lit once it may have finished
                bad = (k < row["planned_frame"] - slack and gain > DARK * scale) or (
                    k > row["planned_frame"] + slack + 2 and gain < LIT * scale
                )
            if bad:
                wrong.append([k, i])
    times = [rows[i]["lit_frame"] for i in wanted_order]
    came = [t for t in times if t is not None]
    in_order = len(came) == len(times) and all(a < b for a, b in zip(came, came[1:]))
    closest = min((b - a for a, b in zip(sorted(came), sorted(came)[1:])), default=999) / FPS
    wheel_lit = [r["index"] for r in rows if r["kind"] == "wheel" and r["max_gain"] > DARK * scale]
    end_lit = [r["index"] for r in rows if r["end_gain"] > LIT * scale]
    # every tyre and wheel as the composite has it, apart from the glow
    picks = list(range(0, min(count, len(reference)), SAME_EVERY))
    theirs, ours = middles(reference, report, picks), middles(frames, report, picks)
    changed = []
    for i, tyre in enumerate(tyres):
        scores = [unlike(np.asarray(m[i]), np.asarray(t[i])) for m, t in zip(ours, theirs)]
        rows[i]["middle_difference"] = round(float(np.median(scores)), 1)
        if np.median(scores) > SAME_MAX:
            changed.append(i)
    result = {
        "frames": count, "seconds": round(seconds, 2), "tyres": len(tyres),
        "bare": sum(t["kind"] == "bare" for t in tyres), "gain_scale": round(scale, 1),
        "came_on": len(came), "should_come_on": len(wanted_order), "in_planned_order": in_order,
        "closest_two_s": round(closest, 2),
        "worst_late_s": max((abs(r["late_s"]) for r in rows if r["late_s"] is not None),
                            default=None),
        "wrong_samples": wrong[:12], "wrong_sample_count": len(wrong),
        "wheel_rings_lit": wheel_lit, "lit_at_end": end_lit,
        "lit_at_end_wanted": sorted(wanted_order),
        "switched_off_again": [r["index"] for r in rows if r["off_again"]],
        "tyres_changed": changed, "per_tyre": rows,
    }  # fmt: skip
    late = result["worst_late_s"]
    result["rings_kept"] = bool(
        len(came) == len(wanted_order) and in_order and closest >= APART_S
        and late is not None and late <= EARLY_LATE_S + 1e-6
        and not wrong and not wheel_lit and end_lit == sorted(wanted_order)
        and not result["switched_off_again"] and not changed
    )  # fmt: skip
    return result


def check(item: str, name: str) -> dict[str, Any]:
    """Check ``draws/<name>.mp4`` and write ``draws/<name>.check.json``."""
    folder = restage.item_dir(item)
    name = name.removesuffix(".mp4")
    report = json.loads((folder / "design" / "composite.json").read_text())
    frames = restage.read_frames(folder / "draws" / f"{name}.mp4")
    reference = restage.read_frames(folder / "design" / "composite.mp4")
    result = {"item": item, "video": f"{name}.mp4", **check_frames(frames, reference, report)}
    (folder / "draws" / f"{name}.check.json").write_text(json.dumps(result, indent=1))
    return result


def line(r: dict[str, Any]) -> str:
    """One line of numbers for the terminal."""
    return (f"{r.get('item', '')} {r.get('video', '')} frames {r['frames']} "
            f"came on {r['came_on']}/{r['should_come_on']} order {r['in_planned_order']} "
            f"worst late {r['worst_late_s']} closest {r['closest_two_s']} "
            f"wrong samples {r['wrong_sample_count']} wheel rings lit {r['wheel_rings_lit']} "
            f"end lit {r['lit_at_end']} off again {r['switched_off_again']} "
            f"changed {r['tyres_changed']} "
            f"max middle diff {max(t['middle_difference'] for t in r['per_tyre'])} "
            f"KEPT {r['rings_kept']}")  # fmt: skip


# ---- calibration
def polished_like(frames: list[np.ndarray], shift: int = 0) -> list[np.ndarray]:
    """A composite made to look like a polished video: softer, a little darker, noisy, shifted."""
    rng = np.random.default_rng(7)
    out = []
    for frame in frames:
        soft = cv2.GaussianBlur(frame, (0, 0), 1.1).astype(np.float32)
        tone = 255.0 * (soft / 255.0) ** 1.08 * 0.94 + rng.normal(0, 2.5, soft.shape)
        matrix = np.float32([[1, 0, 1.5], [0, 1, -1.0]])
        out.append(np.clip(cv2.warpAffine(tone, matrix, (soft.shape[1], soft.shape[0])), 0, 255)
                   .astype(np.uint8))  # fmt: skip
    return out[shift:] + out[-1:] * shift if shift else out


def calibrate(item: str) -> dict[str, Any]:
    """The check on the composite, a polished-looking copy and videos made wrong on purpose."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import g158_tyres as build  # noqa: PLC0415 (the builder renders the wrong videos)

    sample = item.split("/")[1]
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    reference = restage.read_frames(folder / "design" / "composite.mp4")
    plan = build.plan_sample(sample)
    on = build.on_frames(plan)
    order = plan["order"]
    wheels = [i for i, t in enumerate(plan["tyres"]) if t["kind"] == "wheel"]
    total = plan["frames"]
    cases: dict[str, tuple[bool, list[np.ndarray]]] = {
        "composite": (True, reference),
        "polished_like": (True, polished_like(reference)),
        "polished_like_early_4f": (True, polished_like(reference[4:] + reference[-1:] * 4)),
        "polished_like_late_4f": (True, polished_like(reference[:1] * 4 + reference[:-4])),
    }

    def wrong(label: str, frames: list[np.ndarray]) -> None:
        cases[label] = (False, polished_like(frames))

    # a wheel's ring lit (at the moment of the third lamp, or the middle of the clip)
    lit = list(on)
    lit[wheels[0]] = on[order[min(1, len(order) - 1)]] + 8
    wrong("wheel_ring_lit", build.clip(sample, plan, on=lit)[0])
    # a bare tyre's ring never lit
    dark = list(on)
    dark[order[-1]] = None
    wrong("bare_ring_never_lit", build.clip(sample, plan, on=dark)[0])
    # two rings swapped in order
    swapped = list(on)
    swapped[order[0]], swapped[order[1]] = on[order[1]], on[order[0]]
    wrong("two_rings_swapped", build.clip(sample, plan, on=swapped)[0])
    # all rings on at once
    once = [on[order[0]] if i in order else None for i in range(len(on))]
    wrong("all_rings_at_once", build.clip(sample, plan, on=once)[0])
    # a bare tyre turned into a wheel (its ring still lit as planned)
    turned = copy.deepcopy(plan)
    turned["tyres"][order[0]]["kind"], turned["tyres"][order[0]]["letter"] = "wheel", "a"
    wrong("bare_turned_into_wheel", build.clip(sample, turned, on=on)[0])
    # a wheel turned into a bare tyre (its ring dark, as planned)
    bared = copy.deepcopy(plan)
    bared["tyres"][wheels[0]]["kind"], bared["tyres"][wheels[0]]["letter"] = "bare", "a"
    wrong("wheel_turned_into_bare", build.clip(sample, bared, on=on)[0])
    results = {}
    for label, (should_pass, frames) in cases.items():
        frames = frames[:total] + frames[-1:] * max(0, total - len(frames))
        r = check_frames(frames, reference, report)
        r["expected_kept"] = should_pass
        r["as_expected"] = r["rings_kept"] == should_pass
        results[label] = r
        print(f"{label:26s} kept {r['rings_kept']!s:5s} expected {should_pass!s:5s} "
              f"order {r['in_planned_order']} came {r['came_on']}/{r['should_come_on']} "
              f"wrong {r['wrong_sample_count']} wheels lit {r['wheel_rings_lit']} "
              f"end {r['lit_at_end']} changed {r['tyres_changed']} "
              f"late {r['worst_late_s']} diff "
              f"{max(t['middle_difference'] for t in r['per_tyre'])}")  # fmt: skip
    summary = {k: {"rings_kept": v["rings_kept"], "expected_kept": v["expected_kept"],
                   "as_expected": v["as_expected"],
                   "max_middle_difference": max(t["middle_difference"] for t in v["per_tyre"]),
                   "tyres_changed": v["tyres_changed"],
                   "wrong_sample_count": v["wrong_sample_count"]}
               for k, v in results.items()}  # fmt: skip
    (folder / "design" / "calibration.json").write_text(json.dumps(summary, indent=1))
    return summary


if __name__ == "__main__":
    command = sys.argv[1]
    if command == "calibrate":
        for target in sys.argv[2:]:
            print(target)
            calibrate(target)
    else:
        for video in sys.argv[3:]:
            print(line(check(sys.argv[2], video)))
