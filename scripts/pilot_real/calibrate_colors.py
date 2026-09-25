"""Calibrate per-colour albedo so rendered analogy tiles display as their source colours.

The scenes render through Blender's AgX view transform under warm studio light, which
lightens and desaturates dark saturated colours (O-12 review: source maroon 125,0,0
rendered tomato red; dark teal rendered light cyan). This tool closes the loop:

1. render probe frames of every sample on the cluster render pods (pod_render.py);
2. find each tile in the frame (saturated connected regions, assigned to the
   2-row x 3-column layout by position) and take its robust median colour;
3. compare with the cell's recovered source colour at that frame (CIEDE2000);
4. update the albedo for that source colour in linear light
   (``new = old * target / measured`` per channel) and write the table into the
   card's ``base_color_map``; repeat.

    uv run python scripts/pilot_real/calibrate_colors.py --design O-12-S1 --family O-12 \\
        --iterations 4 --work outputs/owner-review-20260922/local-o12-o13/work/calib-o12

The final table and the per-tile errors of every iteration are written to
``<work>/calibration.json``; the card is updated in place.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Tuple

import cv2
import numpy as np
from skimage.color import deltaE_ciede2000, rgb2lab

ROOT = Path(__file__).resolve().parents[2]
CARDS = ROOT / "configs/pilot_real/cards.json"
INPUTS = ROOT / "outputs/selected-renders-20260921/input"


def lin(v: np.ndarray) -> np.ndarray:
    v = np.asarray(v, dtype=float) / 255.0
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def enc(v: np.ndarray) -> np.ndarray:
    v = np.clip(np.asarray(v, dtype=float), 0.0, 1.0)
    return 255.0 * np.where(v <= 0.0031308, 12.92 * v, 1.055 * v ** (1 / 2.4) - 0.055)


def delta_e(a: np.ndarray, b: np.ndarray) -> float:
    la = rgb2lab(np.asarray(a, dtype=float).reshape(1, 1, 3) / 255.0)
    lb = rgb2lab(np.asarray(b, dtype=float).reshape(1, 1, 3) / 255.0)
    return float(deltaE_ciede2000(la, lb)[0, 0])


POD_RENDER = ROOT / "scripts/pilot_real/pod_render.py"


def render_probes(design: str, family: str, samples: List[str], outs: List[Path], size: int, spp: int) -> None:
    """Render probe frames for several samples in parallel on the cluster render pods.

    Owner rule (2026-09-24): renders run on pods, never on the laptop. pod_render.py ships the
    current code, cards and inputs, renders with Blender 4.3.2 on a GPU and copies frames back.
    """
    procs = []
    for s, out in zip(samples, outs):
        out.mkdir(parents=True, exist_ok=True)
        cmd = ["python3", str(POD_RENDER), "--design", design, "--family", family, "--sample", s,
               "--cards", str(CARDS), "--inputs", str(INPUTS), "--out", str(out),
               "--size", str(size), "--samples", str(spp), "--probe"]
        procs.append(subprocess.Popen(cmd, stdout=open(out / "client.log", "w"), stderr=subprocess.STDOUT))
        time.sleep(2)
    for p, s in zip(procs, samples):
        if p.wait() != 0:
            raise RuntimeError(f"pod render failed for {family}/{s}")


UNITS_PER_PX = 12 / 1024
"""review_objects.S: world units per recovered-state pixel."""


def cell_world(cells: List[Dict[str, object]], cell: Dict[str, object], f: int) -> Tuple[float, float, float, float]:
    """World (x, y) of a cell's tile at frame ``f`` and its half-size, mirroring analogy()."""
    cols = max(c["col"] for c in cells) + 1
    row, col = cell["row"], cell["col"]
    x = (col - (cols - 1) / 2) * (3.65 if cols == 3 else 7.4)
    y = 2.25 if row == 0 else -1.6
    if row == 0:
        reference_y = cells[0]["states"][0]["center"][1]
    else:
        reference_y = next(c for c in cells if c["row"] == 1 and c["col"] == 0)["states"][0]["center"][1]
    state = cell["states"][f - 1]
    initial = cell["states"][0]
    dy = -(state["center"][1] - reference_y) * UNITS_PER_PX
    dx = (state["center"][0] - initial["center"][0]) * UNITS_PER_PX
    half = 0.5 * min(state["size"]) * UNITS_PER_PX
    return x + dx, y + dy, 0.2, half


def project(camera: Dict[str, object], size: int, p: Tuple[float, float, float]) -> Tuple[float, float, float]:
    """Pixel (u, v) of a world point and pixels per world unit, for the recorded ORTHO camera."""
    m = np.asarray(camera["matrix_world"], dtype=float)
    rot, t = m[:3, :3], m[:3, 3]
    pc = rot.T @ (np.asarray(p, dtype=float) - t)
    scale = size / float(camera["ortho_scale"])
    return size / 2 + pc[0] * scale, size / 2 - pc[1] * scale, scale


def measure_tile(frame_bgr: np.ndarray, u: float, v: float, radius_px: float) -> np.ndarray:
    """Robust tile colour: saturated pixels inside the tile disc, middle half by value."""
    h, w = frame_bgr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    disc = (xx - u) ** 2 + (yy - v) ** 2 <= radius_px ** 2
    hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
    sel = disc & (hsv[..., 1] > 110) & (hsv[..., 2] > 30)
    px = frame_bgr[sel][:, ::-1].astype(float)
    if len(px) < 12:
        return None
    val = px.max(axis=1)
    lo, hi = np.percentile(val, [25, 75])
    core = px[(val >= lo) & (val <= hi)]
    return np.median(core if len(core) else px, axis=0)


def write_card_map(design: str, table: Dict[str, List[float]]) -> None:
    """Set one card's base_color_map, re-reading cards.json first.

    Other sessions edit cards.json concurrently; re-reading right before the write
    keeps their changes (the first version held a copy for the whole run and could
    overwrite them).
    """
    cards = json.loads(CARDS.read_text())
    card = cards["cards"][design]
    if table:
        card["base_color_map"] = table
    else:
        card.pop("base_color_map", None)
    tmp = CARDS.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(cards, indent=1) + "\n")
    tmp.replace(CARDS)


def key_of(rgb) -> str:
    return ",".join(str(int(round(v))) for v in rgb)


def cluster_keys(colors: List[Tuple[float, float, float]], tol: float = 12.0) -> List[np.ndarray]:
    keys: List[np.ndarray] = []
    for c in colors:
        c = np.asarray(c, dtype=float)
        if not any(np.linalg.norm(c - k) < tol for k in keys):
            keys.append(c)
    return keys


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--design", required=True)
    ap.add_argument("--family", required=True)
    ap.add_argument("--samples", nargs="+", default=["00000", "00001", "00002", "00003", "00004"])
    ap.add_argument("--iterations", type=int, default=4)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--size", type=int, default=512)
    ap.add_argument("--spp", type=int, default=48)
    ap.add_argument("--target", type=float, default=6.0, help="stop when every tile's dE00 is below this")
    args = ap.parse_args()
    args.work = args.work.resolve()
    args.work.mkdir(parents=True, exist_ok=True)

    card = json.loads(CARDS.read_text())["cards"][args.design]
    inputs = {s: json.loads((INPUTS / args.family / s / "input.json").read_text()) for s in args.samples}
    # every source colour a tile shows at a probe frame (first, 45 %, last)
    history = []
    table: Dict[str, List[float]] = dict(card.get("base_color_map") or {})
    for it in range(args.iterations + 1):
        write_card_map(args.design, table)
        observations = []
        outs = [args.work / f"it{it}" / s for s in args.samples]
        render_probes(args.design, args.family, args.samples, outs, args.size, args.spp)
        for s in args.samples:
            P = inputs[s]
            out = args.work / f"it{it}" / s
            n = P["frames"]
            camera = json.loads((out / "render.json").read_text())["camera"]
            cells = P["review_cells"]
            for f in (1, round(n * 0.45), n):
                frame = cv2.imread(str(out / "frames" / f"frame_{f:04d}.png"))
                for cell in cells:
                    state = cell["states"][f - 1]
                    if not state["visible"]:
                        continue
                    wx, wy, wz, half = cell_world(cells, cell, f)
                    u, v, scale = project(camera, args.size, (wx, wy, wz))
                    measured = measure_tile(frame, u, v, 0.9 * half * scale)
                    if measured is None:
                        continue
                    target = np.asarray(state["rgb"], dtype=float)
                    # a colour is "settled" if the cell shows it at the first or last frame;
                    # the in-between colours of a colour change are reported, not fitted
                    settled = any(np.linalg.norm(target - np.asarray(cell["states"][g]["rgb"])) < 12
                                  for g in (0, n - 1))
                    observations.append(dict(sample=s, frame=f, row=cell["row"], col=cell["col"],
                                             target=target.tolist(), measured=measured.tolist(),
                                             pixel=[round(u, 1), round(v, 1)], settled=bool(settled),
                                             de=delta_e(measured, target)))
        errs = [o["de"] for o in observations if o["settled"]]
        summary = dict(iteration=it, table=dict(table), n=len(observations),
                       de_median=float(np.median(errs)), de_max=float(np.max(errs)),
                       worst=sorted(observations, key=lambda o: -o["de"])[:6])
        history.append(summary)
        print(f"[calib] it{it}: {len(errs)} tile observations, dE00 median {summary['de_median']:.1f} "
              f"max {summary['de_max']:.1f}", flush=True)
        (args.work / "calibration.json").write_text(json.dumps(dict(history=history), indent=1))
        if summary["de_max"] < args.target or it == args.iterations:
            break
        # update: per source colour, mean measured over its observations (settled colours only)
        fit = [o for o in observations if o["settled"]]
        keys = cluster_keys([tuple(o["target"]) for o in fit])
        new_table: Dict[str, List[float]] = {}
        for k in keys:
            obs = [o for o in fit if np.linalg.norm(np.asarray(o["target"]) - k) < 12]
            measured = np.mean([o["measured"] for o in obs], axis=0)
            kk = next((key for key in table if np.linalg.norm(np.asarray([float(v) for v in key.split(",")]) - k) < 12), key_of(k))
            current = np.asarray(table.get(kk, k), dtype=float)
            t_lin, m_lin, c_lin = lin(k), lin(measured), lin(current)
            ratio = np.where(m_lin > 1e-4, t_lin / np.maximum(m_lin, 1e-4), 1.0)
            ratio = np.clip(ratio, 0.25, 4.0)
            # a channel the source has at ~0 can only be pushed down, never up
            new_lin = np.where(t_lin < 0.002, c_lin * np.minimum(ratio, 0.5), c_lin * ratio)
            new_table[kk] = [round(float(v), 2) for v in enc(np.clip(new_lin, 0.0, 1.0))]
        table = new_table
    print(json.dumps(history[-1]["table"], indent=1))


if __name__ == "__main__":
    main()
