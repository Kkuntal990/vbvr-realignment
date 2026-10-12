"""O-22 re-staged: a gantry crane restacks shipping containers to match a plan (no hand).

The owner replaced the toy stacking set and the hand with a real container terminal
(2026-10-12). The abstract clip's CURRENT panel gives the three stacks and, state by state, the
moves; its TARGET panel gives the plan. Here the blocks are container door ends in the abstract
block's colours under a photographed rail-mounted gantry (``design/plate.png``, a bare girder):
a trolley runs along the girder, lowers a spreader on cables, lifts the top container of one
stack and sets it on another, move by move as in the abstract clip. A sign board on the apron
shows the plan, as the abstract TARGET panel does.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o22_crane.py
"""

from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from think_gen.omni_photoreal import restage

REPO = Path(__file__).resolve().parents[3]
BENCH = Path(glob.glob(str(REPO / "outputs/bench500/vbvr-bench/*/O-22_*"))[0])
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
# abstract block colours: letter -> (OpenCV hue on the abstract block, hue, saturation and mean
# brightness of the painted container)
PAINT = {
    "R": (0, 3, 205, 150),
    "O": (13, 13, 225, 205),
    "Y": (24, 26, 215, 215),
    "G": (70, 70, 175, 120),
    "B": (104, 108, 195, 140),
}
STACK_X = (80, 160, 240)  # block centres of the three CURRENT stacks in the abstract frame
LEVEL_Y, LEVEL_STEP = 381, 40  # centre of a bottom block, and the rise per level
# per photograph: girder underside (y), clear span between the legs (x from, x to), apron (y)
YARD = {
    "00000": (112, 240, 1045, 640),
    "00001": (150, 245, 1045, 632),
    "00002": (170, 215, 1075, 612),
    "00003": (150, 200, 1085, 612),
    "00004": (142, 235, 1045, 640),
}
# Seconds. The old clips were cut to Omni's 10 s; polished in parts a clip may be longer, so the
# six-move sample runs its abstract clip's own 15 s (at 10 s, 1.4 s a move, 0 of 10 draws kept
# the state between moves).
DURATION = {"00000": 10, "00001": 15, "00002": 10, "00003": 10, "00004": 7}
START_HOLD_S, END_HOLD_S = 0.4, 0.9
STILL_FRAMES = 8  # between two moves nothing moves for this long; the clip is cut in its middle
HANG = 78  # px from the girder underside to the top of a carried container at travel height
ASPECT = 2.44 / 2.59  # a container's door end, width over height
PROMPT = (
    "Make Video1 look like real camera footage of the container terminal in Image1: the gantry "
    "crane's trolley runs along the girder, lowers its spreader on steel cables, lifts one "
    "container at a time by its top and sets it down on another stack. Image1 is the first "
    "frame. Keep every container's exact place, colour and size in every frame the same as in "
    "Video1, and keep the trolley, the cables and the spreader moving exactly as in Video1. A "
    "container moves only while the spreader holds it; all other containers stay still, and no "
    "container changes colour. There are exactly {count} containers in every frame: {names}. "
    "The sign board with the stacking plan never changes." + restage.LOCK
)
NAMES = {"R": "red", "O": "orange", "Y": "yellow", "G": "green", "B": "blue"}


def panel(frame: np.ndarray, left: bool) -> list[tuple[str, float, float]]:
    """Blocks of the CURRENT (left) or TARGET panel: (letter, centre x, centre y)."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = ((hsv[..., 1] > 110) & (hsv[..., 2] > 110)).astype(np.uint8)
    half = frame.shape[1] // 2
    mask[:, half:] = 0 if left else mask[:, half:]
    mask[:, :half] = mask[:, :half] if left else 0
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    count, labels, stats, centres = cv2.connectedComponentsWithStats(mask, 8)
    found = []
    for k in range(1, count):
        if stats[k, cv2.CC_STAT_AREA] < 400:
            continue
        hue = float(np.median(hsv[..., 0][labels == k]))
        letter = min(PAINT, key=lambda c: min(abs(hue - PAINT[c][0]), 180 - abs(hue - PAINT[c][0])))
        found.append((letter, float(centres[k][0]), float(centres[k][1])))
    return found


def stacks_of(blocks: list[tuple[str, float, float]], shift: float) -> tuple | None:
    """Three stacks (bottom first) if every block sits on a stack at a level, else None."""
    stacks: list[list[tuple[int, str]]] = [[], [], []]
    for letter, x, y in blocks:
        column = int(np.argmin([abs(x - shift - sx) for sx in STACK_X]))
        level = (LEVEL_Y - y) / LEVEL_STEP
        if abs(x - shift - STACK_X[column]) > 4 or abs(level - round(level)) > 0.08:
            return None
        stacks[column].append((round(level), letter))
    return tuple(tuple(letter for _, letter in sorted(stack)) for stack in stacks)


def read(sample: str) -> dict:
    """Start stacks, plan and the moves (from stack, to stack) of the abstract clip."""
    capture = cv2.VideoCapture(str(BENCH / sample / "ground_truth.mp4"))
    states, target = [], None
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        if target is None:
            target = stacks_of(panel(frame, left=False), frame.shape[1] // 2)
        state = stacks_of(panel(frame, left=True), 0.0)
        count = sum(len(s) for s in state) if state else 0
        if state and count == sum(len(s) for s in target) and (not states or states[-1] != state):
            states.append(state)
    moves = []
    for before, after in zip(states, states[1:]):
        source = [i for i in range(3) if len(after[i]) < len(before[i])]
        dest = [i for i in range(3) if len(after[i]) > len(before[i])]
        if len(source) != 1 or len(dest) != 1:
            raise RuntimeError(f"{sample}: not one move between {before} and {after}")
        moves.append((source[0], dest[0]))
    if states[-1] != target:
        raise RuntimeError(f"{sample}: the clip ends on {states[-1]}, the plan is {target}")
    return {"start": states[0], "target": target, "moves": moves}


def painted(end: dict, letter: str, size: tuple[int, int]) -> dict:
    """The grey container end painted in a block's colour and sized (width, height)."""
    _, hue, saturation, bright = PAINT[letter]
    bgr = cv2.resize(end["bgr"], size, interpolation=cv2.INTER_AREA)
    alpha = cv2.resize(end["alpha"], size, interpolation=cv2.INTER_AREA)
    grey = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    value = np.clip(grey * (bright / max(float(grey[alpha > 0.5].mean()), 1.0)), 0, 255)
    hsv = np.stack([np.full_like(value, hue), np.full_like(value, saturation), value], axis=2)
    return {"bgr": cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR), "alpha": alpha}


def spreader(width: int, yellow: np.ndarray) -> dict:
    """A drawn spreader seen from its end: head block, beam and two twist-lock housings."""
    tall = 24
    bgr = np.zeros((tall, width, 3), np.float32)
    alpha = np.zeros((tall, width), np.float32)
    shade = np.linspace(1.12, 0.78, 12, dtype=np.float32)[:, None, None]
    bgr[12:24] = yellow[None, None] * shade
    alpha[12:24] = 1.0
    head = slice(width // 2 - 22, width // 2 + 22)
    bgr[0:12, head] = yellow[None, None] * 0.82
    alpha[0:12, head] = 1.0
    for x0 in (0, width - 10):
        bgr[16:24, x0 : x0 + 10] = (38, 38, 40)
    bgr[11:13] *= 0.6
    return {"bgr": np.clip(bgr, 0, 255).astype(np.uint8), "alpha": alpha}


def paste(canvas: np.ndarray, sprite: dict, left: float, top: float) -> None:
    """Draw a sprite with its top-left corner at (left, top), in place."""
    h, w = sprite["alpha"].shape
    matrix = np.float32([[1, 0, left], [0, 1, top]])
    size = (canvas.shape[1], canvas.shape[0])
    bgr = cv2.warpAffine(sprite["bgr"], matrix, size, borderMode=cv2.BORDER_REPLICATE)
    alpha = cv2.warpAffine(sprite["alpha"], matrix, size)
    canvas[:] = restage.over(canvas, bgr, alpha)


def sign(canvas: np.ndarray, target: tuple, box: tuple[int, int, int, int], ground: int) -> None:
    """Stand a sign board with the stacking plan on the apron (box = x0, y0, x1, y1)."""
    x0, y0, x1, y1 = box
    wide, tall = x1 - x0, y1 - y0
    board = Image.new("RGB", (wide, tall), (238, 238, 232))
    draw = ImageDraw.Draw(board)
    draw.rectangle([2, 2, wide - 3, tall - 3], outline=(45, 45, 48), width=3)
    font = ImageFont.truetype(FONT, 22)
    draw.text(
        ((wide - draw.textlength("PLAN", font=font)) / 2, 10), "PLAN", font=font, fill=(25, 25, 28)
    )
    cell_w, cell_h = int(wide * 0.2), int(wide * 0.2 / ASPECT)
    cell_h = min(cell_h, (tall - 62) // 3)
    cell_w = int(cell_h * ASPECT)
    base = tall - 16
    draw.line([14, base, wide - 14, base], fill=(60, 60, 64), width=3)
    for column, stack in enumerate(target):
        centre = wide * (0.22 + 0.28 * column)
        for level, letter in enumerate(stack):
            _, hue, saturation, bright = PAINT[letter]
            colour = cv2.cvtColor(np.uint8([[[hue, saturation, bright]]]), cv2.COLOR_HSV2RGB)[0, 0]
            top = base - (level + 1) * cell_h
            draw.rectangle(
                [centre - cell_w / 2, top, centre + cell_w / 2, top + cell_h - 2],
                fill=tuple(int(v) for v in colour),
                outline=(30, 30, 30),
                width=2,
            )
    for post in (x0 + 22, x1 - 30):
        cv2.rectangle(canvas, (post, y1 - 4), (post + 8, ground), (78, 80, 84), -1)
    sprite = {"bgr": np.array(board)[..., ::-1].copy(), "alpha": np.ones((tall, wide), np.float32)}
    shade = np.zeros(canvas.shape[:2], np.float32)
    shade[y0 + 5 : y1 + 5, x0 + 5 : x1 + 5] = 0.3
    canvas[:] = canvas * (1 - cv2.GaussianBlur(shade, (0, 0), 4)[..., None])
    paste(canvas, sprite, x0, y0)


def phases(moves: list, tops: list[list[str]], bay_x: list[float], geo: dict) -> list[dict]:
    """The crane's work as timed segments: each moves the trolley or the hoist, maybe loaded."""
    work, heights = [], [len(stack) for stack in tops]
    x = bay_x[moves[0][0]]
    up = geo["travel"]
    for source, dest in moves:
        grab = geo["ground"] - heights[source] * geo["ch"]  # top of the source stack
        drop = geo["ground"] - (heights[dest] + 1) * geo["ch"]  # where the container's top ends
        if abs(bay_x[source] - x) > 1:
            work.append({"x": (x, bay_x[source]), "y": (up, up), "load": None})
        work.append({"x": (bay_x[source],) * 2, "y": (up, grab), "load": None})
        work.append({"x": (bay_x[source],) * 2, "y": (grab, grab), "load": None, "pause": True})
        work.append({"x": (bay_x[source],) * 2, "y": (grab, up), "load": source})
        work.append({"x": (bay_x[source], bay_x[dest]), "y": (up, up), "load": source})
        work.append({"x": (bay_x[dest],) * 2, "y": (up, drop), "load": source, "to": dest})
        work.append({"x": (bay_x[dest],) * 2, "y": (drop, drop), "load": None, "pause": True})
        work.append({"x": (bay_x[dest],) * 2, "y": (drop, up), "load": None})
        # nothing moves for a moment between two moves: the clip is cut there (see build)
        work.append({"x": (bay_x[dest],) * 2, "y": (up, up), "load": None, "still": True})
        heights[source] -= 1
        heights[dest] += 1
        x = bay_x[dest]
    for step in work:
        reach = (
            abs(step["x"][1] - step["x"][0]) / geo["pitch"] + abs(step["y"][1] - step["y"][0]) / 200
        )
        step["units"] = 0.22 if step.get("pause") else max(0.4, reach)
    return work[:-1]  # no still moment after the last move: the end hold follows


def build(sample: str, end: dict, trolley: dict) -> dict:
    """Composite, end frames, report and polish request of one sample."""
    item = f"O-22/{sample}"
    task = read(sample)
    folder = restage.item_dir(item) / "design"
    plate = cv2.imread(str(folder / "plate.png")).astype(np.float32)
    girder, left, right, ground = YARD[sample]
    tallest = max(max(len(s) for s in task["start"]), max(len(s) for s in task["target"]), 2) + 1
    ch = int(min(110, (ground - girder - HANG - 12) / tallest))
    cw = int(ch * ASPECT)
    pitch = cw + 30
    bay_x = [left + 34 + cw / 2 + k * pitch for k in range(3)]
    geo = {"ground": ground, "ch": ch, "pitch": pitch, "travel": girder + HANG}
    board = (int(bay_x[2] + cw / 2 + 60), ground - 250, right - 30, ground - 50)
    sign(plate, task["target"], board, ground)
    boxes = {letter: painted(end, letter, (cw, ch)) for stack in task["start"] for letter in stack}
    yellow = np.median(trolley["bgr"][trolley["alpha"] > 0.9], axis=0).astype(np.float32)
    beam = spreader(cw + 10, yellow)
    cab = {
        "bgr": cv2.resize(trolley["bgr"], (100, 62), interpolation=cv2.INTER_AREA),
        "alpha": cv2.resize(trolley["alpha"], (100, 62), interpolation=cv2.INTER_AREA),
    }
    stacks = [list(stack) for stack in task["start"]]
    work = phases(task["moves"], stacks, bay_x, geo)
    count = DURATION[sample] * restage.FPS
    busy = count - int((START_HOLD_S + END_HOLD_S) * restage.FPS)
    stills = sum(1 for step in work if step.get("still"))
    total = sum(step["units"] for step in work if not step.get("still"))
    frames, places = [], []
    lengths = [
        STILL_FRAMES
        if step.get("still")
        else step["units"] / total * (busy - stills * STILL_FRAMES)
        for step in work
    ]
    edges = np.concatenate([[0.0], np.cumsum(lengths)])
    carried = None
    done = -1
    for k in range(count):
        t = float(np.clip(k - START_HOLD_S * restage.FPS, 0, busy - 1e-3))
        index = int(np.searchsorted(edges, t, side="right") - 1)
        while done < index:  # entering a new segment: take or set down a container
            done += 1
            step = work[done]
            if step["load"] is not None and carried is None:
                carried = stacks[step["load"]].pop()
            if step["load"] is None and carried is not None:
                stacks[work[done - 1]["to"]].append(carried)
                carried = None
        step = work[index]
        u = float(restage.ease((t - edges[index]) / max(lengths[index], 1e-6)))
        x = step["x"][0] + (step["x"][1] - step["x"][0]) * u
        y = step["y"][0] + (step["y"][1] - step["y"][0]) * u  # top of the load = spreader's foot
        if k >= count - int(END_HOLD_S * restage.FPS):
            x, y = work[-1]["x"][1], geo["travel"]
        frame = plate.copy()
        now = {}
        for column, stack in enumerate(stacks):
            for level, letter in enumerate(stack):
                top = ground - (level + 1) * ch
                paste(frame, boxes[letter], bay_x[column] - cw / 2, top)
                now[letter] = [round(bay_x[column] - cw / 2, 1), float(top)]
        if carried is not None:
            paste(frame, boxes[carried], x - cw / 2, y)
            now[carried] = [round(x - cw / 2, 1), round(y, 1)]
        for dx_top, dx_foot in ((-30, -18), (-22, -12), (22, 12), (30, 18)):
            cv2.line(
                frame,
                (int(x + dx_top), girder + 48),
                (int(x + dx_foot), int(y - 22)),
                (40, 42, 46),
                1,
                cv2.LINE_AA,
            )
        paste(frame, beam, x - beam["alpha"].shape[1] / 2, y - 24)
        paste(frame, cab, x - 50, girder - 10)
        frames.append(np.clip(frame, 0, 255).astype(np.uint8))
        places.append(now)
    # the clip is polished one move at a time (see restage.polish): cut where a move has ended
    # and the spreader hangs still under the trolley
    middles = [(edges[k] + edges[k + 1]) / 2 for k, step in enumerate(work) if step.get("still")]
    cuts = [int(round(START_HOLD_S * restage.FPS + m)) for m in middles]
    letters = [letter for stack in task["start"] for letter in stack]
    words = ["one", "two", "three", "four", "five"]
    prompt = PROMPT.format(
        count=words[len(letters) - 1], names=", ".join(f"one {NAMES[c]}" for c in letters)
    )
    restage.write_design(
        item,
        frames,
        {
            "prompt": prompt,
            "references": ["first.png"],
            "duration_s": DURATION[sample],
            "cuts": cuts,
        },
    )
    report = {
        "item": item,
        "start": task["start"],
        "target": task["target"],
        "moves": task["moves"],
        "container": [cw, ch],
        "bay_x": bay_x,
        "ground": ground,
        "cuts": cuts,
        "sign_box": list(board),
        "places": places,
    }
    (folder / "composite.json").write_text(json.dumps(report, indent=1))
    return report


def main() -> None:
    """Build every sample named on the command line (default: all five)."""
    end = max(
        restage.cutouts(cv2.imread(str(restage.RUN / "assets/container_end.png"))),
        key=lambda found: found["alpha"].size,
    )
    parts = restage.cutouts(cv2.imread(str(restage.RUN / "assets/crane_parts.png")), 20000)
    lower = [p for p in parts if p["box"][1] > max(q["box"][1] for q in parts) * 0.7]
    trolley = min(lower, key=lambda found: found["box"][0])
    for sample in sys.argv[1:] or sorted(YARD):
        r = build(sample, end, trolley)
        print(
            r["item"],
            "start",
            r["start"],
            "plan",
            r["target"],
            "moves",
            r["moves"],
            "container",
            r["container"],
        )


if __name__ == "__main__":
    main()
