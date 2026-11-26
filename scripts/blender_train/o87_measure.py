"""O-87 source measurements (run on the cluster: cluster_run.py ... o87_measure.py OUT_DIR).

Per staged clip: the drop's centroid per frame before entry (fall model y = 176 + 0.9 f +
0.3 f^2), the first frame with dye in the water (entry), and every 2 frames the dyed area,
the disc radius about the entry point with the same area inside the water, and its IoU with
the dyed region. Dyed = frame-0 water pixels whose projection on (ink - water) exceeds 0.25.
Fits printed at the end: fall coefficients, entry rule, front speed, dyed colour blend.
Re-uses the session measurement code of 2026-11-23 (o87_batch / o87_fit / o87_excess).
"""

import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np

SRC = "outputs/blender-train-1m/source/O-87/"
OUT = sys.argv[1]
WATER = np.array([217, 233, 242], np.float32)


def one(cid):
    cv2.setNumThreads(1)
    dst = os.path.join(OUT, cid + ".json")
    if os.path.exists(dst):
        return
    p = json.load(open(SRC + cid + "/params.json"))["parameters"]
    ink = np.array(p["ink_color_rgb"], np.float32)
    bk = p["objects"]["beaker"]
    ws = bk["water_surface_y"]
    x0, y0 = p["objects"]["droplet"]["initial_position"]
    cap = cv2.VideoCapture(SRC + cid + "/ground_truth.mp4")
    dv = ink - WATER
    dn = dv / max(float(dv @ dv), 1e-6)
    water = None
    dist = None
    dw = None
    rows = []
    entry = None
    i = -1
    while True:
        ok, f = cap.read()
        if not ok:
            break
        i += 1
        f = cv2.cvtColor(f, cv2.COLOR_BGR2RGB).astype(np.float32)
        if water is None:
            water = np.linalg.norm(f - WATER, axis=-1) < 16
            water[:ws] = False
            H, W = water.shape
            yy, xx = np.mgrid[:H, :W]
            dist = np.hypot(xx - x0, yy - ws)
            dw = np.sort(dist[water])
        row = {"f": i}
        dd = np.linalg.norm(f[: ws - 1] - ink, axis=-1) < 60
        ys, xs = np.nonzero(dd)
        if len(xs):
            row["drop"] = [
                round(float(xs.mean()), 2),
                round(float(ys.mean()), 2),
                int(len(xs)),
                int(xs.max() - xs.min() + 1),
                int(ys.max() - ys.min() + 1),
            ]
        if entry is None or i % 2 == 0 or i == 127:
            a = (f - WATER) @ dn
            dyed = water & (a > 0.25)
            dyed = cv2.morphologyEx(
                dyed.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)
            ).astype(bool)
            n = int(dyed.sum())
            row["area"] = n
            if entry is None and n > 20:
                entry = i
            if n > 50:
                r = float(dw[min(n, len(dw)) - 1])
                disc = water & (dist <= r)
                row["r"] = round(r, 1)
                row["iou"] = round(float((disc & dyed).sum() / (disc | dyed).sum()), 3)
                row["a"] = round(float(np.median(a[dyed])), 4)
                ys2, xs2 = np.nonzero(dyed)
                row["ymax"] = int(np.percentile(ys2, 99.5))
                row["out"] = int((dyed & ~disc).sum())
                row["miss"] = int((disc & ~dyed).sum())
        rows.append(row)
    json.dump(
        {
            "cid": cid,
            "n": i + 1,
            "entry": entry,
            "water_px": int(water.sum()),
            "ws": ws,
            "x0": x0,
            "params": p,
            "rows": rows,
        },
        open(dst, "w"),
    )


def fit() -> None:
    """Summarise the per-clip files: fall coefficients, entry rule, front speed, blend."""
    import glob

    g, v, bad, a = [], [], 0, []
    for f in sorted(glob.glob(os.path.join(OUT, "*.json"))):
        d = json.load(open(f))
        e, ws = d["entry"], d["ws"]
        ys = [
            (r["f"], r["drop"][1])
            for r in d["rows"]
            if "drop" in r and r["f"] < e and r["drop"][1] < ws - 8
        ]
        if len(ys) > 5:
            fr = np.array([q for q, _ in ys], float)
            g.append(
                np.linalg.lstsq(np.stack([fr**0, fr, fr**2], 1), [y for _, y in ys], rcond=None)[0]
            )
        bad += next(k for k in range(200) if 0.3 * k * k + 0.9 * k >= ws - 176 - 1.5) != e
        pts = [
            (r["f"] - e, r["r"])
            for r in d["rows"]
            if "r" in r and r["f"] >= e + 6 and r["area"] < 0.8 * d["water_px"]
        ]
        if len(pts) > 4:
            v.append(np.polyfit(*zip(*pts), 1))
        a += [r["a"] for r in d["rows"] if "a" in r and r["area"] > 2000]
    print("fall y = c0 + c1 f + c2 f^2, median", np.median(g, 0).round(4))
    print("entry rule mismatches", bad)
    print(
        "front r = r0 + v t: median v %.3f r0 %.2f"
        % (np.median([q[0] for q in v]), np.median([q[1] for q in v]))
    )
    print("dyed blend median %.4f" % np.median(a))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    ids = sorted(os.listdir(SRC))
    with ProcessPoolExecutor(int(sys.argv[2]) if len(sys.argv) > 2 else 4) as ex:
        list(ex.map(one, ids))
    fit()
