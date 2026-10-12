"""O-49 re-staged: windows of a building's front light up until the facade is mirror-symmetric.

The abstract task is a grid of filled and empty cells whose missing right half is filled in by
mirroring the left half. Here the grid is the front of a building at dusk, seen straight on, whose
windows are the cells (same columns, same rows): a lit window is a filled cell, a dark window an
empty one. The windows of the cells filled at the start are lit in the first frame; the missing
right-half windows then light up one at a time, from the centre line outward, column by column
and top to bottom, and stay lit (the abstract clip fills them all at once). No hand, no counter:
the answer holds by construction.

The photograph (``design/plate.png``) is an image-model edit of a plan drawn here
(``design/layout.png``: grey facade, one dark rectangle per window), so its windows are found again
by registering the regular grid to it (as ``o39_car.py`` does for a maze) and refining each window
to its own outline. A window is lit in linear light: a warm interior with a lamp, a blind and a
different tone per window shows through the glass, the photograph's own frame and mullions stay on
top, and a faint glow spills on the wall around it.

Run from the worktree root, in this order (the photographs are made between the first two):

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o49_windows.py layout
    PYTHONPATH=src .venv/bin/python -m think_gen.omni_photoreal.restage photos \\
        --jobs outputs/omni-photoreal/runs/restage-r14/O-49/photo_jobs.json --workers 4
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o49_windows.py verify
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o49_windows.py build
"""

from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

REPO = Path(__file__).resolve().parents[3]
BENCH = Path(glob.glob(str(REPO / "outputs/bench500/vbvr-bench/*/O-49_*"))[0])
FAMILY = restage.RUN / "O-49"
DURATION_S = 5
START_HOLD_S, END_HOLD_S, RAMP_S = 0.5, 1.0, 0.15
SAMPLES = ("00000", "00001", "00002", "00003", "00004")
# the abstract frame: the grid's outer lines (594 x 396 pixels) and the fill threshold
GRID_X, GRID_Y = (177.5, 416.0), (78.0, 316.0)
FILLED_BELOW = 128
# the plan: window and pitch (pixels) of the 1280 x 720 layout, by number of columns
PLAN = {6: {"window": 56, "pitch": 76, "pad": 36}, 8: {"window": 46, "pitch": 60, "pad": 32}}
CENTRE = (640, 331)
PHOTO_PROMPT = (
    "Turn this plan into a realistic photograph, taken straight on at dusk, of the front of a "
    "concrete office building standing in a city street. Every dark rectangle is one window, "
    "unlit and dark, exactly where the plan has it: keep the same number of windows in every row "
    "and column, the same sizes and spacing. Add a little sky above and neighbouring buildings "
    "and a street around it. No lit windows anywhere in the picture, no people, no text."
)
PROMPT = (
    "Make Video1 look like real camera footage of the building in Image1 at dusk. Image1 is the "
    "first frame: some windows are already lit, wherever they are on the building, and they stay "
    "lit in every frame. During the shot the other windows that Video1 lights come on one at a "
    "time, each at exactly the moment Video1 lights it, and stay lit to the end. Keep every "
    "window exactly where Video1 has it: never light a window early, never switch a lit window "
    "off, never leave a window dark that Video1 lights, and never light a window that Video1 "
    "leaves dark. The building, the street and the sky stay as they are." + restage.LOCK
)


def abstract_grid(sample: str) -> dict:
    """Columns, rows and filled cells of the abstract first and final frames (0/1 arrays)."""
    cells = {}
    for name in ("first", "final"):
        gray = cv2.imread(str(BENCH / sample / f"{name}_frame.png")).mean(axis=2)
        line = ((gray > 195) & (gray < 238)).astype(float)  # the pale-blue grid lines
        cols = line[60:340].sum(axis=0)
        found = np.flatnonzero(cols > cols.max() * 0.5)
        n = int(np.sum(np.diff(found) > 10))  # the lines are grouped: one fewer cells than lines
        values = np.zeros((n, n), int)
        pitch_x = (GRID_X[1] - GRID_X[0]) / n
        pitch_y = (GRID_Y[1] - GRID_Y[0]) / n
        for r in range(n):
            for c in range(n):
                cx, cy = GRID_X[0] + (c + 0.5) * pitch_x, GRID_Y[0] + (r + 0.5) * pitch_y
                h = int(pitch_x * 0.25)
                box = gray[int(cy) - h : int(cy) + h + 1, int(cx) - h : int(cx) + h + 1]
                values[r, c] = box.mean() < FILLED_BELOW
        cells[name] = values
    first, final = cells["first"], cells["final"]
    n = first.shape[0]
    mirror = final[:, : n // 2][:, ::-1]
    if not (final[:, n - n // 2 :] == mirror).all() or (final < first).any():
        raise RuntimeError(f"{sample}: the final grid is not the mirror of its left half")
    order = [(r, c) for c in range(n // 2, n) for r in range(n) if final[r, c] and not first[r, c]]
    return {"n": n, "first": first, "final": final, "order": order}


def facade(n: int) -> tuple[int, int, int]:
    """Left, top and side (pixels) of the plan's grey facade for ``n`` columns."""
    spec = PLAN[n]
    side = (n - 1) * spec["pitch"] + spec["window"] + 2 * spec["pad"]
    return CENTRE[0] - side // 2, CENTRE[1] - side // 2, side


def layout(n: int) -> np.ndarray:
    """The plan handed to the image model: dusk background, grey facade, one dark box a window."""
    spec = PLAN[n]
    height, width = restage.SIZE[1], restage.SIZE[0]
    sky = np.linspace((150, 105, 70), (200, 150, 110), height)[:, None, :]  # BGR, light to the sill
    plan = np.broadcast_to(sky, (height, width, 3)).astype(np.uint8).copy()
    plan[int(height * 0.88) :] = (55, 55, 58)  # the street
    x0, y0, side = facade(n)
    cv2.rectangle(plan, (x0, y0), (x0 + side, y0 + side), (128, 128, 128), -1)
    for r in range(n):
        for c in range(n):
            x = x0 + spec["pad"] + c * spec["pitch"]
            y = y0 + spec["pad"] + r * spec["pitch"]
            cv2.rectangle(plan, (x, y), (x + spec["window"], y + spec["window"]), (28, 22, 20), -1)
    return plan


def write_layouts() -> None:
    """Every sample's plan and the jobs file for the image model."""
    jobs = []
    for sample in SAMPLES:
        n = abstract_grid(sample)["n"]
        folder = restage.item_dir(f"O-49/{sample}") / "design"
        folder.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(folder / "layout.png"), layout(n))
        jobs.append(
            {
                "out": str(folder / "plate.png"),
                "prompt": PHOTO_PROMPT,
                "sources": [str(folder / "layout.png")],
                "size": list(restage.SIZE),
            }
        )
    (FAMILY / "photo_jobs.json").write_text(json.dumps(jobs, indent=1))


# ---- finding the windows in the photograph
def window_mask(plate: np.ndarray, n: int) -> np.ndarray:
    """Pixels that look like window glass: darker than the wall, or bluer (a sky reflection).

    The wall's own gray and blueness are read from the plan's wall pixels (the photograph keeps
    the plan's place to a few pixels), so no global threshold is needed: glass in the upper
    floors reflects the sky, is no darker than concrete in shade, and is told apart by its blue.
    """
    blur = cv2.GaussianBlur(plate, (0, 0), 1.0).astype(np.float32)
    gray = blur @ np.float32([0.114, 0.587, 0.299])
    blue = blur[..., 0] - blur[..., 2]
    wall = cv2.erode(np.all(layout(n) == 128, axis=2).astype(np.uint8), np.ones((9, 9), np.uint8))
    wall_gray, wall_blue = float(np.median(gray[wall > 0])), float(np.median(blue[wall > 0]))
    glass = (gray < 0.55 * wall_gray) | ((blue > wall_blue + 15) & (gray < 1.8 * wall_gray))
    return glass.astype(np.uint8)


def register(mask: np.ndarray, n: int) -> dict[str, float]:
    """Cell pitch (x, y) and top-left corner laying a regular window grid on the dark mask.

    The template is ``n x n`` cells with a window in each (the plan's window-to-pitch ratio); it is
    correlated at a quarter and then at half resolution over the pitches around the plan's.
    """
    spec = PLAN[n]
    ratio = spec["window"] / spec["pitch"]
    best: dict[str, float] = {"score": -1.0}
    for scale, steps in ((0.25, np.arange(0.75, 1.31, 0.02)), (0.5, None)):
        small = cv2.resize(mask.astype(np.float32), None, fx=scale, fy=scale,
                           interpolation=cv2.INTER_AREA)  # fmt: skip
        if steps is None:  # refine around the coarse best
            wide = best["cw"] * scale + np.arange(-1.5, 1.51, 0.25)
            tall = best["ch"] * scale + np.arange(-1.5, 1.51, 0.25)
        else:
            wide = tall = spec["pitch"] * scale * steps
        for cw in wide:
            for ch in tall:
                template = np.zeros((int(round(n * ch)), int(round(n * cw))), np.float32)
                for r in range(n):
                    for c in range(n):
                        x0, y0 = (c + 0.5 - ratio / 2) * cw, (r + 0.5 - ratio / 2) * ch
                        template[int(round(y0)) : int(round(y0 + ratio * ch)),
                                 int(round(x0)) : int(round(x0 + ratio * cw))] = 1.0  # fmt: skip
                if small.shape[0] < template.shape[0] or small.shape[1] < template.shape[1]:
                    continue
                scores = cv2.matchTemplate(small, template, cv2.TM_CCOEFF_NORMED)
                _, score, _, where = cv2.minMaxLoc(scores)
                if score > best["score"]:
                    best = {"score": float(score), "cw": cw / scale, "ch": ch / scale,
                            "x0": where[0] / scale, "y0": where[1] / scale}  # fmt: skip
    return best


def find_windows(plate: np.ndarray, n: int) -> dict:
    """Every window's rectangle in a photograph, and whether the whole grid was found.

    A window is the largest dark blob inside its cell of the registered grid. It must be solid,
    near the cell's centre, of a size like the other windows' and unlit; every one of the
    ``n x n`` must pass, so a photograph with a missing or extra window in any row or column,
    or with a lamp already on, is refused.
    """
    mask = window_mask(plate, n)
    grid = register(mask, n)
    closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    found: list[dict | None] = []
    for r in range(n):
        for c in range(n):
            x0, y0 = int(grid["x0"] + c * grid["cw"]), int(grid["y0"] + r * grid["ch"])
            x1, y1 = int(x0 + grid["cw"]), int(y0 + grid["ch"])
            cell = closed[max(y0, 0) : y1, max(x0, 0) : x1]
            count, labels, stats, _ = cv2.connectedComponentsWithStats(cell, 8)
            if count < 2:
                found.append(None)
                continue
            k = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
            x, y, w, h, _ = (int(v) for v in stats[k])
            outline, _ = cv2.findContours((labels[y : y + h, x : x + w] == k).astype(np.uint8),
                                          cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)  # fmt: skip
            filled = np.zeros((h, w), np.uint8)
            cv2.drawContours(filled, outline, -1, 1, -1)  # holes (a glint, a reflection) count
            x, y = x + max(x0, 0), y + max(y0, 0)
            inside = plate[y : y + h, x : x + w].astype(int)
            warm = int(((inside[..., 2] > 90) & (inside[..., 2] - inside[..., 0] > 30)).sum())
            found.append({"cell": [r, c], "rect": [x, y, x + w, y + h], "warm_px": warm,
                          "solid": round(float(filled.mean()), 3)})  # fmt: skip
    sizes = np.array([[q["rect"][2] - q["rect"][0], q["rect"][3] - q["rect"][1]]
                      for q in found if q], float)  # fmt: skip
    median = np.median(sizes, axis=0) if len(sizes) else np.zeros(2)
    problems = []
    for index, q in enumerate(found):
        r, c = divmod(index, n)
        if q is None:
            problems.append(f"({r},{c}) no window")
            continue
        x0, y0, x1, y1 = q["rect"]
        cx, cy = grid["x0"] + (c + 0.5) * grid["cw"], grid["y0"] + (r + 0.5) * grid["ch"]
        off = max(abs((x0 + x1) / 2 - cx) / grid["cw"], abs((y0 + y1) / 2 - cy) / grid["ch"])
        small = (x1 - x0) < 0.7 * median[0] or (y1 - y0) < 0.7 * median[1]
        big = (x1 - x0) > 1.35 * median[0] or (y1 - y0) > 1.35 * median[1]
        if small or big or off > 0.2 or q["solid"] < 0.75:
            problems.append(f"({r},{c}) size {x1 - x0}x{y1 - y0} off {off:.2f} solid {q['solid']}")
        elif q["warm_px"] > 2:  # an unlit window must not show a lamp
            problems.append(f"({r},{c}) already lit: {q['warm_px']} warm pixels")
    return {"n": n, "grid": {k: round(float(v), 3) for k, v in grid.items()},
            "median_window_px": [float(median[0]), float(median[1])],
            "found": n * n - len(problems), "windows": found, "problems": problems,
            "complete": not problems}  # fmt: skip


def draw_found(plate: np.ndarray, found: dict) -> np.ndarray:
    """The photograph with every found window outlined (green; red where it failed)."""
    shown = plate.copy()
    bad = {p.split()[0] for p in found["problems"]}
    for q in found["windows"]:
        if q:
            colour = (0, 0, 255) if "(%d,%d)" % tuple(q["cell"]) in bad else (0, 255, 0)
            cv2.rectangle(shown, tuple(q["rect"][:2]), tuple(q["rect"][2:]), colour, 1)
    return shown


def verify() -> None:
    """Find the windows of every photograph; a photograph that fails is moved aside to redraw."""
    for sample in SAMPLES:
        n = abstract_grid(sample)["n"]
        folder = restage.item_dir(f"O-49/{sample}") / "design"
        plate = cv2.imread(str(folder / "plate.png"))
        found = find_windows(plate, n)
        cv2.imwrite(str(folder / "plate_found.png"), draw_found(plate, found))
        print(sample, f"{n}x{n}", "found", found["found"], "of", n * n,
              "score %.3f" % found["grid"]["score"], found["problems"][:4])  # fmt: skip
        if found["complete"]:
            (folder / "windows.json").write_text(json.dumps(found, indent=1))
            continue
        tries = len(list(folder.glob("plate.fail*.png"))) + 1
        for name in ("plate.png", "plate.json", "plate_found.png"):
            if (folder / name).exists():
                (folder / name).rename(folder / name.replace("plate", f"plate.fail{tries}", 1))


# ---- lighting a window
def interior(width: int, height: int, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Light of one room seen through its window: (height, width, 3) linear RGB, and its colour.

    Never flat and never the same twice: a warm tone and a brightness of its own, a lamp on the
    ceiling, and (by chance) a blind part way down, a curtain at one side or a dark piece of
    furniture at the sill.
    """
    u, v = np.meshgrid((np.arange(width) + 0.5) / width, (np.arange(height) + 0.5) / height)
    tone = rng.random()  # mostly tungsten, some amber, some cool-white office light
    if tone < 0.62:
        colour = np.array([1.0, 0.40 + 0.14 * rng.random(), 0.10 + 0.08 * rng.random()])
    elif tone < 0.80:
        colour = np.array([1.0, 0.30 + 0.08 * rng.random(), 0.05 + 0.05 * rng.random()])
    else:
        colour = np.array([1.0, 0.66 + 0.10 * rng.random(), 0.38 + 0.12 * rng.random()])
    colour = colour.astype(np.float32)
    level = 0.50 + 0.34 * rng.random()
    lamp_u, lamp_v = 0.25 + 0.5 * rng.random(), 0.07 + 0.12 * rng.random()
    cone = np.exp(-(((u - lamp_u) / 0.38) ** 2 + ((v - lamp_v) / 0.55) ** 2))
    bulb = np.exp(-(((u - lamp_u) / 0.07) ** 2 + ((v - lamp_v) / 0.05) ** 2))
    light = level * (0.62 + 0.38 * cone - 0.18 * v) + 0.55 * bulb
    kind = rng.random()
    if kind < 0.38:  # a blind pulled part way down: slats, and a darker rail at its foot
        foot = 0.16 + 0.26 * rng.random()
        slats = 0.62 + 0.38 * (0.5 + 0.5 * np.sin(2 * np.pi * v * height / 6.0))
        light *= np.where(v < foot, slats, 1.0) * np.where(np.abs(v - foot) < 0.03, 0.45, 1.0)
    elif kind < 0.62:  # a curtain at one side, in folds
        edge = 0.14 + 0.14 * rng.random()
        side = u if rng.random() < 0.5 else 1.0 - u
        folds = 0.7 + 0.3 * np.sin(2 * np.pi * side * width / 9.0)
        light *= np.where(side < edge, 0.45 * folds, 1.0)
    elif kind < 0.82:  # a dark shelf or sofa back at the sill
        top = 0.68 + 0.14 * rng.random()
        left = 0.5 * rng.random()
        right = left + 0.35 + 0.3 * rng.random()
        edge_u = np.clip(np.minimum(u - left, right - u) / 0.06, 0.0, 1.0)
        light *= 1.0 - 0.6 * np.clip((v - top) / 0.06, 0.0, 1.0) * edge_u  # soft sides and top
    edge = np.minimum(np.minimum(u, 1 - u) * width, np.minimum(v, 1 - v) * height)
    light *= 0.72 + 0.28 * np.clip(edge / 7.0, 0.0, 1.0)  # the recess shades the glass's rim
    light *= 0.55 + 0.45 * np.clip(v * height / 5.0, 0.0, 1.0)  # and its top most
    light = cv2.GaussianBlur(light.astype(np.float32), (0, 0), 0.8)
    return (light[..., None] * colour).astype(np.float32), colour * level


def glass_alpha(plate: np.ndarray, mask: np.ndarray, rect: list[int]) -> np.ndarray:
    """How much of a window's rectangle is clear glass (0-1): the photograph's own pattern.

    The rectangle itself, a little inset and soft; out of it the long thin lighter bars the
    photograph shows inside it (mullions and glazing bars), and the places where it is darker than
    the glass around (a mullion in front of a reflection, ``top`` bright), stay dark.
    """
    x0, y0, x1, y1 = rect
    h, w = y1 - y0, x1 - x0
    alpha = np.zeros((h, w), np.float32)
    alpha[2 : h - 2, 2 : w - 2] = 1.0
    alpha = cv2.GaussianBlur(alpha, (0, 0), 0.8)
    frame = (mask[y0:y1, x0:x1] == 0).astype(np.uint8)
    bars = cv2.morphologyEx(frame, cv2.MORPH_OPEN, np.ones((max(h // 2, 3), 2), np.uint8))
    bars |= cv2.morphologyEx(frame, cv2.MORPH_OPEN, np.ones((2, max(w // 2, 3)), np.uint8))
    bars = cv2.dilate(bars, np.ones((3, 3), np.uint8))
    alpha *= 1.0 - cv2.GaussianBlur(bars.astype(np.float32), (0, 0), 0.6)
    gray = cv2.GaussianBlur(plate[y0:y1, x0:x1], (0, 0), 0.7).astype(np.float32)
    gray = gray @ np.float32([0.114, 0.587, 0.299])
    top = float(np.percentile(gray[frame == 0], 80)) if (frame == 0).any() else 0.0
    if top < 20:  # dark glass: its pattern is noise, keep it all
        return alpha
    return alpha * (1.0 - 0.8 * np.clip((top - gray - 6) / top * 2.0, 0.0, 1.0))


def build(sample: str) -> dict:
    """Composite, end frames, report and polish request of one sample."""
    item = f"O-49/{sample}"
    folder = restage.item_dir(item) / "design"
    grid = abstract_grid(sample)
    n = grid["n"]
    found = json.loads((folder / "windows.json").read_text())
    if not found["complete"] or found["n"] != n:
        raise RuntimeError(f"{item}: the photograph's windows were not all found (run verify)")
    plate = cv2.imread(str(folder / "plate.png"))
    mask = window_mask(plate, n)
    base = restage.to_linear(plate[..., ::-1])
    height, width = base.shape[:2]
    rects = {tuple(q["cell"]): q["rect"] for q in found["windows"]}
    pitch = 0.5 * (found["grid"]["cw"] + found["grid"]["ch"])
    glass = np.zeros((height, width), np.float32)
    for (r, c), (x0, y0, x1, y1) in rects.items():
        glass[y0:y1, x0:x1] = glass_alpha(plate, mask, [x0, y0, x1, y1])
    wall = base * 1.8 + 0.006  # what a window's light does to the wall around it
    emission = {}
    for (r, c), (x0, y0, x1, y1) in rects.items():
        rng = np.random.default_rng([int(sample), r, c])
        room, colour = interior(x1 - x0, y1 - y0, rng)
        pad = int(1.6 * pitch)
        top, left = max(y0 - pad, 0), max(x0 - pad, 0)
        bottom, right = min(y1 + pad, height), min(x1 + pad, width)
        crop = np.zeros((bottom - top, right - left, 3), np.float32)
        own = np.zeros(crop.shape[:2], np.float32)
        own[y0 - top : y1 - top, x0 - left : x1 - left] = glass[y0:y1, x0:x1]
        crop[y0 - top : y1 - top, x0 - left : x1 - left] = (
            room * own[y0 - top : y1 - top, x0 - left : x1 - left, None]
        )
        halo = 0.55 * cv2.GaussianBlur(own, (0, 0), 0.11 * pitch)
        halo += 0.30 * cv2.GaussianBlur(own, (0, 0), 0.32 * pitch)
        crop += (colour * 0.75)[None, None, :] * (halo * (1.0 - glass[top:bottom, left:right]))[
            ..., None] * wall[top:bottom, left:right]  # fmt: skip
        crop += 0.22 * cv2.GaussianBlur(crop, (0, 0), 2.5)  # light bleeds over the frame
        emission[(r, c)] = (top, left, crop)
    first, final = grid["first"], grid["final"]
    start = [(r, c) for r in range(n) for c in range(n) if first[r, c]]
    count = DURATION_S * restage.FPS
    step = (DURATION_S - START_HOLD_S - END_HOLD_S - RAMP_S) / len(grid["order"])
    on_at = {cell: START_HOLD_S + (k + 0.5) * step for k, cell in enumerate(grid["order"])}
    still = np.zeros_like(base)
    for cell in start:
        top, left, crop = emission[cell]
        still[top : top + crop.shape[0], left : left + crop.shape[1]] += crop
    frames = []
    for k in range(count):
        light = still.copy()
        for cell, moment in on_at.items():
            level = float(restage.ease((k / restage.FPS - moment) / RAMP_S))
            if level > 0:
                top, left, crop = emission[cell]
                light[top : top + crop.shape[0], left : left + crop.shape[1]] += crop * level
        frames.append(restage.to_srgb(base + light)[..., ::-1].copy())
    restage.write_design(item, frames, {"prompt": PROMPT, "references": ["first.png"],
                                        "duration_s": DURATION_S})  # fmt: skip
    report = {
        "item": item, "columns": n, "rows": n, "duration_s": DURATION_S,
        "start_hold_s": START_HOLD_S, "end_hold_s": END_HOLD_S, "ramp_s": RAMP_S,
        "windows": [{"cell": [r, c], "rect": rect} for (r, c), rect in sorted(rects.items())],
        "lit_at_start": [list(cell) for cell in start],
        "come_on": [{"cell": list(cell), "at_s": round(t, 3), "half_s": round(t + RAMP_S / 2, 3)}
                    for cell, t in on_at.items()],
        "lit_at_end": [[r, c] for r in range(n) for c in range(n) if final[r, c]],
        "mirror_symmetric": bool((final == final[:, ::-1]).all()),
    }  # fmt: skip
    (folder / "composite.json").write_text(json.dumps(report, indent=1))
    return report


def main() -> None:
    """Build every sample named on the command line (default: all five)."""
    for sample in sys.argv[2:] or SAMPLES:
        r = build(sample)
        print(r["item"], f"{r['columns']}x{r['rows']}", "lit at start", len(r["lit_at_start"]),
              "come on", len(r["come_on"]), "last at %.2f s" % r["come_on"][-1]["at_s"],
              "symmetric", r["mirror_symmetric"])  # fmt: skip


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "layout"
    if command == "layout":
        write_layouts()
    elif command == "verify":
        verify()
    else:
        main()
