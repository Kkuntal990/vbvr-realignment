"""Measure whether a pilot-real render can be mapped back to task coordinates.

The natural-domain evaluator plan rests on one claim: because the camera is authored,
image pixels invert exactly onto the abstract task plane, so the stock evaluators can be
run on a rectified frame. That claim is testable without any evaluator work — project
each element's known world position through the recorded camera and see where it lands
against the pixels the renderer actually produced.

    uv run python scripts/eval/measure_projection.py [--root outputs/pilot-real-20260921/probe]

Reports, per design: the reprojection of every element, the nearest same-colour blob
found in the rendered first frame, and the error between them in pixels and in canvas
units. A few pixels means rectification is sound; tens of pixels means the recorded
transform is incomplete.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
INPUTS = ROOT / "outputs/selected-renders-20260921/input"
CANVAS = 1024.0
PLAY = 10.0
MIN_ELEMENT = 1.05
MAX_SPAN = 11.5
MAX_SPAN_OPEN = 42.0
OPEN_ENVS = {
    "container_yard", "warehouse_floor", "survey_ground", "stage_deck",
    "climb_wall", "hospital_lane", "retail_floor", "sail_loft", "pool_deck",
}


def footprint(o: dict, s: float) -> tuple[float, float]:
    if o.get("sizes"):
        return o["sizes"][0][0] * s, o["sizes"][0][1] * s
    if o.get("size"):
        return o["size"][0] * s, o["size"][1] * s
    if o.get("bbox"):
        return o["bbox"][2] * s, o["bbox"][3] * s
    poly = np.asarray(o.get("polygon", [[0, 0], [10, 10]]), float)
    return max(np.ptp(poly[:, 0]), 1) * s, max(np.ptp(poly[:, 1]), 1) * s


def centre_of(o: dict) -> list[float]:
    if o.get("path"):
        return o["path"][0]
    if o.get("center"):
        return o["center"]
    poly = np.asarray(o["polygon"], float)
    return [poly[:, 0].mean(), poly[:, 1].mean()]


def calibrate(P: dict, open_ground: bool) -> tuple[float, tuple[float, float]]:
    """Re-derive the canvas->world transform the renderer used (scale, canvas centre)."""
    s = PLAY / CANVAS

    def to_world(q):
        return (q[0] - CANVAS / 2) * s, -(q[1] - CANVAS / 2) * s

    xs, ys = [], []
    for o in P.get("objects", []):
        w, h = footprint(o, s)
        for p in o.get("path") or [centre_of(o)]:
            x, y = to_world(p)
            xs += [x - w / 2, x + w / 2]
            ys += [y - h / 2, y + h / 2]
    # The renderer's extent also spans annotation, markers and structured payloads; leaving
    # them out shifts the centre and the scale, which is most of the reprojection error.
    for key in ("annotation", "red_annotations"):
        for frame in P.get(key) or []:
            for item in frame or []:
                pl = item.get("polygon") if isinstance(item, dict) else item
                for q in pl or []:
                    x, y = to_world(q)
                    xs.append(x)
                    ys.append(y)
    for mk in P.get("markers", []) or []:
        for k in mk.get("path") or []:
            x, y = to_world(k.get("center", [512, 512]))
            r = max(k.get("size", [40, 40])) / 2 * s
            xs += [x - r, x + r]
            ys += [y - r, y + r]
    for c in P.get("cells", []) or []:
        if c.get("bbox"):
            bx = c["bbox"]
            x, y = to_world([bx[0] + bx[2] / 2, bx[1] + bx[3] / 2])
            xs += [x - bx[2] * s / 2, x + bx[2] * s / 2]
            ys += [y - bx[3] * s / 2, y + bx[3] * s / 2]
    if P.get("grid_bounds"):
        gx0, gy0, gx1, gy1 = P["grid_bounds"]
        for q in ((gx0, gy0), (gx1, gy1)):
            x, y = to_world(q)
            xs.append(x)
            ys.append(y)
    for rm in P.get("rooms", []) or []:
        bx = rm["bbox"]
        for q in ((bx[0], bx[1]), (bx[0] + bx[2], bx[1] + bx[3])):
            x, y = to_world(q)
            xs.append(x)
            ys.append(y)
    for c in P.get("circles", []) or []:
        # Two spellings: an explicit radius, or a measured blob with a size box.
        x, y = to_world(c["center"])
        r = (c.get("radius") or max(c.get("size", [40, 40])) / 2) * s
        xs += [x - r, x + r]
        ys += [y - r, y + r]
    for num in P.get("numbers", []) or []:
        bx = num["bbox"]
        x, y = to_world([bx[0] + bx[2] / 2, bx[1] + bx[3] / 2])
        xs += [x - bx[2] * s, x + bx[2] * s]
        ys += [y - bx[3] * s, y + bx[3] * s]
    if not xs:
        return s, (CANVAS / 2, CANVAS / 2)
    x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
    span = max(x1 - x0, y1 - y0, 1e-6)
    sizes = [max(footprint(o, s)) for o in P.get("objects", []) if max(footprint(o, s)) > 0]
    for c in P.get("cells", []) or []:
        if c.get("bbox"):
            sizes.append(max(c["bbox"][2], c["bbox"][3]) * s)
    med = float(np.median(sizes)) if sizes else span
    ceiling = MAX_SPAN_OPEN if open_ground else MAX_SPAN
    factor = min(max(min(MIN_ELEMENT / max(med, 1e-6), ceiling / span), 0.35), 6.0)
    cx = (x0 + x1) / 2 / s + CANVAS / 2
    cy = CANVAS / 2 - (y0 + y1) / 2 / s
    return s * factor, (cx, cy)


def project(world: np.ndarray, cam: dict, width: int, height: int) -> tuple[float, float]:
    """World point -> image pixel, using Blender's camera convention (-Z forward, +Y up)."""
    m = np.array(cam["matrix_world"], float)
    rot, loc = m[:3, :3], m[:3, 3]
    local = rot.T @ (world - loc)  # camera space: looks down -Z
    depth = -local[2]
    if depth <= 1e-6:
        return float("nan"), float("nan")
    f_px = cam["lens_mm"] / cam["sensor_width_mm"] * width  # square sensor fit
    return width / 2 + local[0] / depth * f_px, height / 2 - local[1] / depth * f_px


def blob_near(img: np.ndarray, rgb, expect: tuple[float, float], radius: int = 260):
    """The centroid of the largest connected region matching `rgb` near `expect`."""
    target = np.array(rgb[::-1], float)  # cv2 is BGR
    dist = np.linalg.norm(img.astype(float) - target, axis=2)
    mask = (dist < 60).astype(np.uint8)
    if mask.sum() < 20:
        return None, int(mask.sum())
    n, labels, stats, centroids = cv2.connectedComponentsWithStats(mask, 8)
    best, best_score = None, 1e18
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] < 20:
            continue
        cx, cy = centroids[i]
        d = math.hypot(cx - expect[0], cy - expect[1])
        if d < radius and d < best_score:
            best, best_score = (cx, cy), d
    return best, int(mask.sum())


def self_check(root: Path, limit: int = 12) -> None:
    """Project the play rectangle itself: its rendered width must equal `fill` x frame.

    This tests the projection math alone. Blob matching can pick the wrong region, but the
    play rectangle's size is fixed by the renderer's own framing rule, so a mismatch here
    means the camera model is being inverted incorrectly rather than the scene misread.
    """
    print(f"\n{'design':<12}{'span u':>8}{'proj px':>9}{'expect px':>11}{'ratio':>7}")
    for rj in sorted(root.glob("*/00000/render.json"))[:limit]:
        r = json.loads(rj.read_text())
        if r.get("schema") != "pilot-real/v2":
            continue
        f = r.get("framing", {})
        span, w = f.get("span"), r["width"]
        if not span:
            continue
        n = r.get("elements", 0)
        fill = 0.72 if n <= 2 else 0.52
        half = span / 2
        left = project(np.array([-half, 0.0, 0.0]), r["camera"], w, w)
        right = project(np.array([half, 0.0, 0.0]), r["camera"], w, w)
        got = abs(right[0] - left[0])
        expect = fill * w
        print(f"{r['design']:<12}{span:>8.2f}{got:>9.1f}{expect:>11.1f}{got / expect:>7.2f}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=ROOT / "outputs/pilot-real-20260921/probe")
    ap.add_argument("--limit", type=int, default=40)
    args = ap.parse_args()
    rows, per_design = [], []
    for rj in sorted(args.root.glob("*/00000/render.json"))[: args.limit]:
        r = json.loads(rj.read_text())
        if r.get("schema") != "pilot-real/v2":
            continue
        frame = rj.parent / "first.png"
        if not frame.exists():
            continue
        P = json.loads((INPUTS / r["family"] / r["sample"] / "input.json").read_text())
        img = cv2.imread(str(frame))
        if img is None:
            continue
        h_img, w_img = img.shape[:2]
        s, (cx, cy) = calibrate(P, r["environment"] in OPEN_ENVS)
        heights = r.get("object_heights", {})
        errs = []
        sweep = globals().setdefault("_sweep", [])
        for i, o in enumerate(P.get("objects", [])):
            rgb = o.get("rgb")
            if not rgb:
                continue
            p = centre_of(o)
            world_xy = ((p[0] - cx) * s, -(p[1] - cy) * s)
            z = float(heights.get(str(o.get("id", i)), heights.get(str(i), 0.0))) / 2
            u, v = project(np.array([world_xy[0], world_xy[1], z]), r["camera"], w_img, h_img)
            if math.isnan(u):
                continue
            found, npx = blob_near(img, rgb, (u, v))
            if found:
                err = math.hypot(found[0] - u, found[1] - v)
                errs.append(err)
                rows.append(err)
                hgt = float(heights.get(str(o.get("id", i)), heights.get(str(i), 0.0)))
                best = min(
                    (
                        (
                            math.hypot(*(np.array(found) - np.array(
                                project(np.array([world_xy[0], world_xy[1], hgt * k]),
                                        r["camera"], w_img, h_img)))),
                            k,
                        )
                        for k in np.linspace(0.0, 1.5, 31)
                    ),
                    default=(err, 0.0),
                )
                sweep.append((best[1], best[0], err, hgt))
        if errs:
            per_design.append((r["design"], len(errs), float(np.median(errs)), max(errs), w_img))
    per_design.sort(key=lambda t: t[2])
    print(f"{'design':<12}{'n':>3}{'median px':>11}{'max px':>9}  (frame width {per_design[0][4] if per_design else 0})")
    for d, n, med, mx, _ in per_design:
        print(f"{d:<12}{n:>3}{med:>11.1f}{mx:>9.1f}")
    if rows:
        a = np.array(rows)
        print(f"\nall elements matched: {len(a)}   median {np.median(a):.1f}px   "
              f"p90 {np.percentile(a, 90):.1f}px   max {a.max():.1f}px")
        print(f"designs with a median under 10px: {sum(1 for _, _, m, _, _ in per_design if m < 10)}"
              f" of {len(per_design)}")
    sw = globals().get("_sweep", [])
    if sw:
        ks = np.array([k for k, _, _, _ in sw])
        best_err = np.array([b for _, b, _, _ in sw])
        base_err = np.array([e for _, _, e, _ in sw])
        print(f"\nanchor sweep over {len(sw)} elements:")
        print(f"  best-fit height fraction: median {np.median(ks):.2f}  (0 = ground contact, 1 = object top)")
        print(f"  error at best-fit z: median {np.median(best_err):.1f}px   at z=h/2: median {np.median(base_err):.1f}px")
    self_check(args.root, args.limit)


if __name__ == "__main__":
    main()


