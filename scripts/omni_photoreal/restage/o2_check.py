"""O-2 spotlight videos checked against their composites: pool colours, one merged pool."""

from __future__ import annotations

import json
import sys

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

DE_LIMIT = 12.0  # CIE76 distance a pool's colour may sit from the composite's
# Share of the backdrop outside the pool that may be much brighter than planned at the end. A
# stage lit up reads 0.14 to 0.39 and a clean draw 0.00; 0.03 is spill on the top of the backdrop
# with the pools' colours kept (looked at: O-2/00003 draw 2).
STRAY_LIMIT = 0.05


def lab(bgr: np.ndarray) -> np.ndarray:
    """Mean colour of BGR pixels as CIE Lab."""
    pixel = np.uint8([[bgr.mean(axis=0)]])
    out = cv2.cvtColor(pixel, cv2.COLOR_BGR2LAB)[0, 0].astype(float)
    return np.array([out[0] * 100 / 255, out[1] - 128, out[2] - 128])


def check(item: str, draw: int) -> dict:
    """Compare pool colours of ``draws/draw<k>.mp4`` with the composite, frame by frame."""
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    radius = report["radius"]
    capture = cv2.VideoCapture(str(folder / "draws" / f"draw{draw}.mp4"))
    source = cv2.VideoCapture(str(folder / "design" / "composite.mp4"))
    yy, xx = np.mgrid[0 : restage.SIZE[1], 0 : restage.SIZE[0]]
    worst, overlap, index = [], [], 0
    first = last = None
    while True:
        ok, frame = capture.read()
        ok2, original = source.read()
        if not ok or not ok2 or index >= len(report["centres"]):
            break
        if frame.shape != original.shape:
            frame = cv2.resize(frame, (original.shape[1], original.shape[0]))
        (ax, ay), (bx, by) = report["centres"][index]
        in_a = np.hypot(xx - ax, yy - ay) < radius * 0.8
        in_b = np.hypot(xx - bx, yy - by) < radius * 0.8
        zones = {"left": in_a & ~in_b, "right": in_b & ~in_a, "both": in_a & in_b}
        distances = {}
        for name, zone in zones.items():
            if zone.sum() < 400:
                continue
            distances[name] = float(np.linalg.norm(lab(frame[zone]) - lab(original[zone])))
        worst.append(max(distances.values()))
        if "both" in distances:
            overlap.append(distances["both"])
        if first is None:
            first = {n: frame[z][:, ::-1].mean(axis=0).round().astype(int).tolist()
                     for n, z in zones.items() if z.sum() >= 400}  # fmt: skip
        last = {n: frame[z][:, ::-1].mean(axis=0).round().astype(int).tolist()
                for n, z in zones.items() if z.sum() >= 400}  # fmt: skip
        last_frame = frame
        index += 1
    # light on the backdrop outside the composite's pool at the end: a second pool left behind,
    # or the stage lit up. Below the pool is the floor, where a reflection of the pool is real.
    (mx, my) = report["middle"]
    outside = (np.hypot(xx - mx, yy - my) > radius * 1.25) & (yy < my + radius * 1.3)
    stray = cv2.cvtColor(last_frame, cv2.COLOR_BGR2GRAY)
    ok2 = source.set(cv2.CAP_PROP_POS_FRAMES, index - 1)
    _, final = source.read()
    stray_share = float(
        ((stray.astype(int) - cv2.cvtColor(final, cv2.COLOR_BGR2GRAY)) > 60)[outside].mean()
    )
    result = {
        "item": item,
        "draw": draw,
        "frames": index,
        "pool_de_median": round(float(np.median(worst)), 1),
        "pool_de_p95": round(float(np.percentile(worst, 95)), 1),
        "overlap_de_median": round(float(np.median(overlap)), 1) if overlap else None,
        "first_rgb": first,
        "merged_rgb": last,
        "wanted_merged_rgb": report["shown_merged_rgb"],
        "stray_light_share_end": round(stray_share, 4),
    }
    result["colours_kept"] = bool(result["pool_de_p95"] <= DE_LIMIT and stray_share < STRAY_LIMIT
                                  and index >= len(report["centres"]) - 2)  # fmt: skip
    (folder / "draws" / f"draw{draw}.check.json").write_text(json.dumps(result, indent=1))
    return result


if __name__ == "__main__":
    for name in sys.argv[2:]:
        r = check(name, int(sys.argv[1]))
        print(
            r["item"],
            "de med/p95",
            r["pool_de_median"],
            r["pool_de_p95"],
            "overlap",
            r["overlap_de_median"],
            "merged",
            r["merged_rgb"],
            "wanted",
            r["wanted_merged_rgb"],
            "stray",
            r["stray_light_share_end"],
            "kept",
            r["colours_kept"],
        )
