"""Validate G-45 re-renders against the abstract ground truth and build contact sheets.

Measures, per frame, the rendered green robot centroid against the projected abstract
path, the presence of every key and door at its projected location, key pickup timing,
the final robot position inside the target door, and element hue/saturation versus the
abstract colours.

    .venv/bin/python scripts/g45_rerender/validate.py --sample 00000 --frames work/00000/probe
    .venv/bin/python scripts/g45_rerender/validate.py --sample 00000 --video G-45/00000/video.mp4
"""

import argparse
import json
import logging
import math
from pathlib import Path

import cv2
import numpy as np

logger = logging.getLogger(__name__)

REPO = Path(__file__).resolve().parents[2]
ROOT = REPO / "outputs/g45-rerender-20260924"
ABSTRACT_HUE = {"red": 0.0, "yellow": 60.0, "green": 120.0, "blue": 240.0}


def masks(bgr: np.ndarray) -> dict[str, np.ndarray]:
    """Saturated colour masks tuned for the rendered paints (OpenCV hue units 0-180)."""
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[..., 0].astype(int), hsv[..., 1], hsv[..., 2]
    sat = (s > 130) & (v > 80)
    return {
        "red": sat & ((h < 8) | (h > 172)),
        "yellow": sat & (h >= 22) & (h <= 36),
        "green": sat & (h >= 45) & (h <= 80),
        "blue": sat & (h >= 105) & (h <= 130),
    }


def hue_sat(bgr: np.ndarray, m: np.ndarray) -> tuple[float, float]:
    """Circular mean hue (degrees) and median saturation (0-1) of masked pixels."""
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    h = hsv[..., 0][m].astype(float) * 2.0
    s = hsv[..., 1][m].astype(float) / 255.0
    if h.size == 0:
        return float("nan"), float("nan")
    ang = np.deg2rad(h)
    mean = math.degrees(math.atan2(np.sin(ang).mean(), np.cos(ang).mean())) % 360
    return round(mean, 1), round(float(np.median(s)), 3)


def hue_err(a: float, b: float) -> float:
    """Absolute circular hue difference in degrees."""
    d = abs(a - b) % 360
    return round(min(d, 360 - d), 1)


def window(m: np.ndarray, c: list, r: float) -> np.ndarray:
    """Restrict a mask to a square window of half-size r around pixel c."""
    out = np.zeros_like(m)
    x0, x1 = max(0, int(c[0] - r)), min(m.shape[1], int(c[0] + r))
    y0, y1 = max(0, int(c[1] - r)), min(m.shape[0], int(c[1] + r))
    out[y0:y1, x0:x1] = m[y0:y1, x0:x1]
    return out


def load_frames(frames_dir: Path | None, video: Path | None) -> dict[int, np.ndarray]:
    """Frames keyed by abstract frame index."""
    if video is not None:
        cap = cv2.VideoCapture(str(video))
        out, i = {}, 0
        while True:
            ok, fr = cap.read()
            if not ok:
                break
            out[i] = fr
            i += 1
        return out
    return {
        int(p.stem.split("_")[1]): cv2.imread(str(p))
        for p in sorted(frames_dir.glob("frame_*.png"))
    }


def abstract_frames(S: dict) -> list[np.ndarray]:
    """Decode the abstract ground truth."""
    cap = cv2.VideoCapture(str(REPO / S["source"]))
    out = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        out.append(fr)
    return out


def validate(sample: str, frames: dict[int, np.ndarray], rep: dict) -> dict:
    """Run every check; returns a JSON-serialisable result."""
    S = json.loads((ROOT / "work" / sample / "scene.json").read_text())
    cell = rep["cell_px_at_floor"]
    exp = rep["robot_px"]
    res: dict = {"sample": sample, "frames_checked": len(frames), "cell_px": round(cell, 1)}
    # Robot trajectory.
    errs, vis = {}, {}
    for i, fr in frames.items():
        g = masks(fr)["green"].astype(np.uint8)
        n, lab, stats, cents = cv2.connectedComponentsWithStats(g)
        if n <= 1:
            errs[i], vis[i] = None, 0
            continue
        j = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        vis[i] = int(stats[j, cv2.CC_STAT_AREA])
        errs[i] = round(math.dist(cents[j], exp[i]) / cell, 3)
    good = [e for e in errs.values() if e is not None]
    res["robot"] = {
        "visible_frame0_px": vis.get(0),
        "visible_frame0_diameter_cells": round(2 * math.sqrt(vis.get(0, 0) / math.pi) / cell, 2)
        if vis.get(0)
        else None,
        "min_visible_px": min(vis.values()),
        "max_err_cells": max(good) if good else None,
        "mean_err_cells": round(float(np.mean(good)), 3) if good else None,
        "frames_err_gt_0.25": [i for i, e in errs.items() if e is None or e > 0.25],
    }
    # Items.
    by_key = {(it["kind"], it["colour"]): it for it in rep["items"]}
    src = {(it["kind"], it["colour"]): it for it in S["items"]}
    abs0 = abstract_frames(S)[0]
    items = []
    f0 = min(frames)
    for (kind, colour), it in by_key.items():
        s_it = src[(kind, colour)]
        r = 0.48 * cell
        counts = {
            i: int(
                window(masks(fr)[colour], it["px_floor"] if kind == "key" else it["px"], r).sum()
            )
            for i, fr in frames.items()
        }
        base = counts[f0]
        m0 = window(masks(frames[f0])[colour], it["px_floor"] if kind == "key" else it["px"], r)
        hue, sat = hue_sat(frames[f0], m0)
        # Abstract reference hue/sat measured on the abstract first frame at the same cell.
        ac = s_it["center_px"]
        ahsv = cv2.cvtColor(abs0, cv2.COLOR_BGR2HSV)
        win = np.zeros(abs0.shape[:2], bool)
        cp = S["cell_px"]
        win[
            int(ac[1] - cp / 2) : int(ac[1] + cp / 2), int(ac[0] - cp / 2) : int(ac[0] + cp / 2)
        ] = True
        amask = win & (ahsv[..., 1] > 100) & (ahsv[..., 2] > 100)
        ahue, asat = hue_sat(abs0, amask)
        rec = {
            "kind": kind,
            "colour": colour,
            "cell": s_it["cell"],
            "px_frame0": base,
            "hue": hue,
            "sat": sat,
            "abstract_hue": ahue,
            "abstract_sat": asat,
            "hue_err": hue_err(hue, ahue),
        }
        present = {i: c >= 0.35 * base for i, c in counts.items()}
        near = {
            i: exp[i]
            and math.dist(exp[i], it["px_floor"] if kind == "key" else it["px"]) < 0.9 * cell
            for i in frames
        }
        if kind == "key":
            pf = s_it["pickup_frame"]
            rec["pickup_frame_abstract"] = pf
            if pf is None:
                rec["missing_frames"] = [i for i in frames if not present[i] and not near[i]]
                rec["occluded_by_robot_frames"] = [i for i in frames if not present[i] and near[i]]
            else:
                rec["present_before_pickup"] = all(present[i] or near[i] for i in frames if i < pf)
                rec["absent_after_pickup"] = all(
                    (not present[i]) or near[i] for i in frames if i >= pf
                )
                gone = [i for i in frames if i >= pf and not near[i]]
                rec["floor_px_after_pickup_max"] = max((counts[i] for i in gone), default=None)
        else:
            rec["missing_frames"] = [i for i in frames if not present[i]]
            rec["min_px_ratio"] = round(min(counts.values()) / max(base, 1), 2)
        items.append(rec)
    res["items"] = items
    # Robot colour and final position.
    g0 = masks(frames[f0])["green"]
    hue, sat = hue_sat(frames[f0], g0)
    res["robot"].update(
        {"hue": hue, "sat": sat, "abstract_hue": 120.0, "hue_err": hue_err(hue, 120.0)}
    )
    last = S["frames"] - 1
    tgt = [it for it in rep["items"] if it["kind"] == "door" and it["cell"] == S["final_cell"]]
    res["target_door_colour"] = S["target_door_colour"]
    res["prompt_colour"] = S["prompt_colour"]
    if tgt and last in frames:
        door = tgt[0]
        g = masks(frames[last])["green"].astype(np.uint8)
        n, lab, stats, cents = cv2.connectedComponentsWithStats(g)
        j = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        d_floor = math.dist(cents[j], door["px_floor"]) / cell
        d_top = math.dist(cents[j], door["px"]) / cell
        res["final_robot_to_door_centre_cells"] = round(min(d_floor, d_top), 3)
        res["final_inside_target_door"] = bool(min(d_floor, d_top) < 0.30)
        res["final_cell_abstract"] = S["final_cell"]
    return res


def contact(sample: str, frames: dict[int, np.ndarray], out: Path) -> None:
    """Abstract (top row) vs render (bottom row) at start, pickup-1, pickup, mid-after, last."""
    S = json.loads((ROOT / "work" / sample / "scene.json").read_text())
    A = abstract_frames(S)
    pf = S["picked_keys"][0]["pickup_frame"]
    last = S["frames"] - 1
    want = [0, pf - 1, pf, (pf + last) // 2, last]
    idx = [min(frames, key=lambda k, w=w: abs(k - w)) for w in want]
    tile = 360
    cols = []
    for w, i in zip(want, idx):
        a = cv2.resize(A[w], (tile, tile), interpolation=cv2.INTER_AREA)
        b = cv2.resize(frames[i], (tile, tile), interpolation=cv2.INTER_AREA)
        for im, lab in ((a, f"abstract f{w}"), (b, f"render f{i}")):
            cv2.rectangle(im, (0, 0), (tile, 22), (20, 20, 20), -1)
            cv2.putText(
                im, lab, (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (240, 240, 240), 1, cv2.LINE_AA
            )
        cols.append(np.vstack([a, np.full((4, tile, 3), 255, np.uint8), b]))
    sheet = np.hstack([np.hstack([c, np.full((c.shape[0], 4, 3), 255, np.uint8)]) for c in cols])
    head = np.full((30, sheet.shape[1], 3), 30, np.uint8)
    cv2.putText(
        head,
        f"G-45/{sample}  prompt: {S['prompt_colour']} key  abstract target door: {S['target_door_colour']}  pickup f{pf}",
        (8, 21),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (255, 255, 255),
        1,
        cv2.LINE_AA,
    )
    cv2.imwrite(str(out), np.vstack([head, sheet]), [cv2.IMWRITE_JPEG_QUALITY, 90])


def main() -> None:
    """CLI entry point."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    p = argparse.ArgumentParser()
    p.add_argument("--sample", required=True)
    p.add_argument("--frames", default="")
    p.add_argument("--video", default="")
    p.add_argument("--report", default="", help="render_report.json (defaults next to frames)")
    p.add_argument("--out", default="")
    p.add_argument("--contact", default="")
    a = p.parse_args()
    frames_dir = Path(a.frames) if a.frames else None
    video = Path(a.video) if a.video else None
    rep_path = Path(a.report) if a.report else (frames_dir / "render_report.json")
    rep = json.loads(rep_path.read_text())
    frames = load_frames(frames_dir, video)
    res = validate(a.sample, frames, rep)
    txt = json.dumps(res, indent=1)
    if a.out:
        Path(a.out).write_text(txt)
    logger.info(txt)
    if a.contact:
        contact(a.sample, frames, Path(a.contact))


if __name__ == "__main__":
    main()
