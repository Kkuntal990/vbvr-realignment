"""O-33 light videos checked against their composites: each bulb, the count, the display."""

from __future__ import annotations

import json
import sys

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

# The task is a count, not a timetable: Omni may light the bulbs in its own order and at its own
# moments (one living room did, in every draw) as long as they come on one at a time, with a
# still start and a held end. How far each is from the composite's moment is reported only.
APART_S = 0.25  # two bulbs must light at least this far apart
START_S = 0.25  # nothing lit before this
HOLD_S = 0.8  # everything lit at least this long before the end
LIT_BY = 30.0  # colour distance (BGR levels) a bulb must move between the first and last frame


def led(frame: np.ndarray) -> np.ndarray:
    """Lit red LED pixels."""
    b, r = frame[..., 0].astype(int), frame[..., 2].astype(int)
    return (r > 140) & (r - b > 70)


def check(item: str, draw: int) -> dict:
    """Read every bulb's brightness over ``draws/draw<k>.mp4`` and compare with the composite."""
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    capture = cv2.VideoCapture(str(folder / "draws" / f"draw{draw}.mp4"))
    source = cv2.VideoCapture(str(folder / "design" / "composite.mp4"))
    frames, originals = [], []
    while True:
        ok, frame = capture.read()
        ok2, original = source.read()
        if not ok or not ok2:
            break
        frames.append(
            cv2.resize(frame, restage.SIZE) if frame.shape[1] != restage.SIZE[0] else frame
        )
        originals.append(original)
    r = report["radius"]
    yy, xx = np.mgrid[0 : restage.SIZE[1], 0 : restage.SIZE[0]]
    stack = np.stack(frames).astype(np.float32)
    bulbs = []
    for (cx, cy), wanted in zip(report["bulbs"], report["on_at_s"]):
        disc = np.hypot(xx - cx, yy - cy) < r * 0.8
        colour = stack[:, disc].mean(axis=1)  # the bulb's mean colour in every frame
        change = colour[-1] - colour[0]  # a bulb before a lit door changes colour, not brightness
        gain = float(np.linalg.norm(change))
        level = (colour - colour[0]) @ (change / (gain + 1e-6))
        above = np.flatnonzero(level > 0.5 * gain)
        lit_at = float(above[0] / restage.FPS) if gain > LIT_BY and len(above) else None
        off_again = bool(lit_at is not None and (level[above[0] + 4 :] < 0.3 * gain).any())
        bulbs.append({"lit_at_s": lit_at, "wanted_s": wanted, "gain": round(gain, 1),
                      "late_s": None if lit_at is None else round(lit_at - wanted, 2),
                      "off_again": off_again})  # fmt: skip
    # light that the composite does not have at the end, away from the bulbs: an added bulb
    extra = (frames[-1].max(axis=2).astype(int) - originals[-1].max(axis=2).astype(int)) > 90
    for cx, cy in report["bulbs"]:
        extra[np.hypot(xx - cx, yy - cy) < r * 3.5] = False
    extra = cv2.morphologyEx(extra.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    count, _, stats, _ = cv2.connectedComponentsWithStats(extra, 8)
    added = int(sum(1 for k in range(1, count) if stats[k, cv2.CC_STAT_AREA] > 0.5 * np.pi * r * r))
    xs = [p[0] for p in report["screen"]]
    ys = [p[1] for p in report["screen"]]
    box = (slice(min(ys), max(ys)), slice(min(xs), max(xs)))
    agree = []
    for k in range(0, len(frames), 6):
        mine, theirs = led(frames[k])[box], led(originals[k])[box]
        union = (mine | theirs).sum()
        agree.append(1.0 if union == 0 else float((mine & theirs).sum() / union))
    lit = [b for b in bulbs if b["lit_at_s"] is not None]
    result = {
        "item": item,
        "draw": draw,
        "frames": len(frames),
        "bulbs": len(bulbs),
        "lit_at_end": len(lit),
        "worst_late_s": max((abs(b["late_s"]) for b in lit), default=None),
        "switched_off_again": int(sum(b["off_again"] for b in bulbs)),
        "added_lights": added,
        "display_agreement_min": round(min(agree), 2),
        "display_agreement_median": round(float(np.median(agree)), 2),
        "per_bulb": bulbs,
    }
    times = sorted(b["lit_at_s"] for b in lit)
    result["closest_two_s"] = round(min((b - a for a, b in zip(times, times[1:])), default=9.0), 2)
    result["first_lit_s"] = round(times[0], 2) if times else None
    result["hold_s"] = round(len(frames) / restage.FPS - times[-1], 2) if times else None
    result["count_kept"] = bool(
        len(lit) == len(bulbs) and result["closest_two_s"] >= APART_S
        and result["first_lit_s"] >= START_S and result["hold_s"] >= HOLD_S
        and result["switched_off_again"] == 0 and added == 0
    )  # fmt: skip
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
            "lit",
            r["lit_at_end"],
            "of",
            r["bulbs"],
            "worst late",
            r["worst_late_s"],
            "closest two",
            r["closest_two_s"],
            "hold",
            r["hold_s"],
            "off again",
            r["switched_off_again"],
            "added",
            r["added_lights"],
            "display min/med",
            r["display_agreement_min"],
            r["display_agreement_median"],
            "kept",
            r["count_kept"],
        )
