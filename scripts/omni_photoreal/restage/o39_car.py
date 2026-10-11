"""O-39 re-staged: a toy car drives the maze's solution on its own (no hand, no trail).

The maze photograph (``design/plate.png``, the old natural first frame without its figure) is
registered to the abstract 15x15 grid by correlating its hedges with the abstract walls; the
abstract solution, cell by cell, becomes a pixel route with rounded corners, and a photographed
toy car is pasted along it, heading along the route. Writes the composite, its end frames, the
route report and the polish request of each sample.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o39_car.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mazes  # noqa: E402

from think_gen.omni_photoreal import restage  # noqa: E402

# Seconds: the old clips' lengths, which follow the abstract animation (owner: videos keep the
# original length). On the three long routes (63 to 87 cells) the car therefore runs at about
# 390 px/s, three corners a second. A half-speed build (14 to 18 s) was tried and cannot be
# polished in one piece: Omni refuses an edit source longer than 10 s (HTTP 400).
DURATION = {"00000": 8, "00001": 10, "00002": 9, "00003": 10, "00004": 8}
START_HOLD_S, END_HOLD_S, RAMP_S = 0.4, 1.0, 0.5
CAR_LENGTH = 0.95  # in cells (of the smaller side)
FILLET = 0.42  # corner radius in cells
TEMPLATE_PX = 8  # cell size at which the registration correlates
PROMPT = (
    "Make Video1 look like real camera footage of the scene in Image1, with the one small blue "
    "toy car of Video1 driving through the maze on its own: a real die-cast toy car with a white "
    "roof, its wheels turning, and a soft contact shadow. It follows the open ground between the "
    "green walls, never touches or crosses a wall, and stops where Video1 stops it. Keep the "
    "car's exact path, speed, heading and size the same as in Video1. There is exactly one car "
    "in every frame; the walls, the markers and everything around the maze never move or change."
    + restage.LOCK
)
# 00001 (plastic-brick walls): 4 of 4 draws with the car-less photograph as Image1 drew the car
# four to six times too large. There the first frame is Image1 and the size is spelled out.
SIZE_NOTE = (
    " Image1 is the first frame: the car stays exactly as small as it is in Image1, narrower "
    "than the paths between the walls, in every frame."
)
FIRST_AS_REFERENCE = ("00001",)
# ... and 3 more draws with that still enlarged it (1.4 to 4.4 times), so its composite car is
# itself a quarter longer: the size Omni keeps drawing is then nearer the one it is given.
LONGER_CAR = {"00001": 1.2}


# 00003: taking the toy farmer out of the old first frame turned the green flag he held, beside
# the start ring, red; a red flag there reads as a second goal. Red inside this box (x0, y0, x1,
# y1) is turned back to green when the plate is loaded.
REGREEN = {"00003": (466, 168, 548, 224)}


def load_plate(folder: Path, sample: str) -> np.ndarray:
    """The maze photograph, with a sample's known repair applied."""
    plate = cv2.imread(str(folder / "plate.png"))
    if sample in REGREEN:
        x0, y0, x1, y1 = REGREEN[sample]
        hsv = cv2.cvtColor(plate[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
        red = ((hsv[..., 0] < 12) | (hsv[..., 0] > 168)) & (hsv[..., 1] > 70)
        hsv[..., 0][red] = 62
        hsv[..., 2][red] = (hsv[..., 2][red] * 0.8).astype(np.uint8)
        plate[y0:y1, x0:x1] = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    return plate


def hedges(plate: np.ndarray) -> np.ndarray:
    """Where the photograph shows the maze's green walls (0-1)."""
    hsv = cv2.cvtColor(plate, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, (32, 60, 40), (90, 255, 255))
    return (
        cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8)).astype(np.float32) / 255
    )


def register(plate: np.ndarray, walls: np.ndarray) -> dict[str, float]:
    """Cell width, cell height and grid origin (pixels) laying the abstract walls on the hedges.

    The photographed cells are not square (the old render's maze is wider than tall), so the two
    sizes are searched separately.
    """
    mask = hedges(plate)
    template = cv2.resize(walls.astype(np.float32), None, fx=TEMPLATE_PX, fy=TEMPLATE_PX,
                          interpolation=cv2.INTER_NEAREST)  # fmt: skip
    best = {"score": -1.0}
    for step, around in ((1.0, None), (0.25, 1.0)):
        wide = (
            np.arange(32.0, 58.0, step)
            if around is None
            else np.arange(best["cw"] - around, best["cw"] + around + 1e-6, step)
        )
        tall = (
            np.arange(32.0, 58.0, step)
            if around is None
            else np.arange(best["ch"] - around, best["ch"] + around + 1e-6, step)
        )
        for cw in wide:
            for ch in tall:
                fx, fy = TEMPLATE_PX / cw, TEMPLATE_PX / ch
                small = cv2.resize(mask, None, fx=fx, fy=fy, interpolation=cv2.INTER_AREA)
                if small.shape[0] < template.shape[0] or small.shape[1] < template.shape[1]:
                    continue
                scores = cv2.matchTemplate(small, template, cv2.TM_CCOEFF_NORMED)
                _, score, _, where = cv2.minMaxLoc(scores)
                if score > best["score"]:
                    best = {"score": float(score), "cw": float(cw), "ch": float(ch),
                            "x0": where[0] / fx, "y0": where[1] / fy}  # fmt: skip
    return best


def agreement(plate: np.ndarray, walls: np.ndarray, grid: dict[str, float]) -> float:
    """Share of cells whose centre is wall in both the photograph and the abstract maze."""
    mask = hedges(plate)
    same = 0
    for r in range(mazes.CELLS):
        for c in range(mazes.CELLS):
            x, y = (
                int(grid["x0"] + (c + 0.5) * grid["cw"]),
                int(grid["y0"] + (r + 0.5) * grid["ch"]),
            )
            hx, hy = int(grid["cw"] * 0.2), int(grid["ch"] * 0.2)
            seen = mask[max(y - hy, 0) : y + hy, max(x - hx, 0) : x + hx]
            same += bool(seen.size and (seen.mean() > 0.5) == bool(walls[r, c]))
    return same / mazes.CELLS**2


def rounded(points: np.ndarray, radius: float) -> np.ndarray:
    """A polyline with every corner replaced by a quarter circle, sampled every half pixel."""
    out = [points[0]]
    for before, corner, after in zip(points, points[1:], points[2:]):
        d_in = (corner - before) / np.linalg.norm(corner - before)
        d_out = (after - corner) / np.linalg.norm(after - corner)
        if np.allclose(d_in, d_out):
            out.append(corner)
            continue
        centre = corner - radius * d_in + radius * d_out
        for u in np.linspace(0.0, np.pi / 2, 24):
            out.append(centre + radius * (np.sin(u) * d_in - np.cos(u) * d_out))
    out.append(points[-1])
    path = np.array(out)
    lengths = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    marks = np.arange(0.0, lengths[-1], 0.5)
    return np.stack([np.interp(marks, lengths, path[:, k]) for k in (0, 1)], axis=1)


def progress(count: int) -> np.ndarray:
    """Share of the route covered at each frame: hold, speed up, steady, slow down, hold."""
    t = np.arange(count) / restage.FPS
    drive = count / restage.FPS - START_HOLD_S - END_HOLD_S
    speed = np.clip(np.minimum(t - START_HOLD_S, START_HOLD_S + drive - t) / RAMP_S, 0.0, 1.0)
    covered = np.cumsum(speed)
    return covered / covered[-1]


def build(sample: str, car: dict) -> dict:
    """Composite, end frames, report and polish request of one sample."""
    item = f"O-39/{sample}"
    folder = restage.item_dir(item) / "design"
    plate = load_plate(folder, sample)
    maze = mazes.read(sample)
    as_shot = cv2.imread(str(folder / "plate.png"))  # the grid is fitted before any repair
    grid = register(as_shot, maze["walls"])
    match = agreement(as_shot, maze["walls"], grid)
    cell = min(grid["cw"], grid["ch"])
    centres = np.array([[grid["x0"] + (c + 0.5) * grid["cw"], grid["y0"] + (r + 0.5) * grid["ch"]]
                        for r, c in maze["route"]])  # fmt: skip
    path = rounded(centres, FILLET * cell)
    count = DURATION[sample] * restage.FPS
    at = progress(count) * (len(path) - 1)
    lead = np.clip(at + 6, 0, len(path) - 1)  # heading: the chord over the next 3 px of route
    lag = np.clip(at - 6, 0, len(path) - 1)
    factor = LONGER_CAR.get(sample, CAR_LENGTH) * cell / car["alpha"].shape[1]
    small = {
        "bgr": cv2.resize(car["bgr"], None, fx=factor, fy=factor, interpolation=cv2.INTER_AREA),
        "alpha": cv2.resize(car["alpha"], None, fx=factor, fy=factor, interpolation=cv2.INTER_AREA),
    }
    frames = []
    for k in range(count):
        here = np.array([np.interp(at[k], np.arange(len(path)), path[:, i]) for i in (0, 1)])
        ahead = np.array([np.interp(lead[k], np.arange(len(path)), path[:, i]) for i in (0, 1)])
        behind = np.array([np.interp(lag[k], np.arange(len(path)), path[:, i]) for i in (0, 1)])
        heading = np.degrees(np.arctan2(ahead[1] - behind[1], ahead[0] - behind[0]))
        bgr, alpha = restage.placed(small, (here[0], here[1]), -heading, 1.0, plate.shape)
        frame = restage.shadow(plate.astype(np.float32), alpha, (2, 3), 2.0, 0.45)
        frames.append(np.clip(restage.over(frame, bgr, alpha), 0, 255).astype(np.uint8))
    spec = {"prompt": PROMPT, "references": ["plate.png"], "duration_s": DURATION[sample]}
    if sample in FIRST_AS_REFERENCE:
        spec.update(prompt=PROMPT.replace(restage.LOCK, SIZE_NOTE + restage.LOCK),
                    references=["first.png"])  # fmt: skip
    restage.write_design(item, frames, spec)
    if sample in REGREEN:  # the polish reference is the repaired photograph
        cv2.imwrite(str(folder / "plate_repaired.png"), plate)
        spec["references"] = ["plate_repaired.png"]
        (folder / "polish.json").write_text(json.dumps(spec, indent=1))
    report = {
        "item": item,
        "grid": {k: round(v, 2) for k, v in grid.items()},
        "wall_agreement": round(match, 3),
        "route_cells": [list(map(int, cell_rc)) for cell_rc in maze["route"]],
        "route_px": int(len(path) / 2),
        "peak_speed_px_s": round(float(np.max(np.diff(at)) / 2 * restage.FPS), 1),
        "car_px": [int(small["alpha"].shape[1]), int(small["alpha"].shape[0])],
        "centres": [
            [round(float(np.interp(a, np.arange(len(path)), path[:, i])), 1) for i in (0, 1)]
            for a in at
        ],  # fmt: skip
    }
    (folder / "composite.json").write_text(json.dumps(report, indent=1))
    return report


def main() -> None:
    """Build every sample named on the command line (default: all five)."""
    sheet = cv2.imread(str(restage.RUN / "assets/car.png"))
    car = max(restage.cutouts(sheet), key=lambda found: found["alpha"].size)
    for sample in sys.argv[1:] or sorted(DURATION):
        report = build(sample, car)
        print(
            report["item"],
            "cell %.2f x %.2f" % (report["grid"]["cw"], report["grid"]["ch"]),
            "walls agree %.3f" % report["wall_agreement"],
            "route %d px" % report["route_px"],
            "peak %.0f px/s" % report["peak_speed_px_s"],
            "car",
            report["car_px"],
        )


if __name__ == "__main__":
    main()
