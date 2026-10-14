"""O-13/00000 re-staged as an exact composite: two cork boards laid on a workbench by one hand.

Abstract O-13 ("become an outline, then move"): an example row shows a shape, then the same shape
as an outline, then that outline moved down; the second row shows another shape and the answer
must do the same to it. The staging (kept; four siblings are accepted) is a workbench with a green
mat: a top row of three cork boards holding hexagon dies (solid, outline, outline moved down) and
a bottom row with one board holding a pink-rimmed square die at the left, then two white arrows
with bare mat between and after them. In the last photograph a second board with an EMPTY square
die lies between the two arrows and a third identical board lies past the second arrow, lower
than the row by the same amount as the third hexagon board is lower than its row. The earlier takes
slid the third board down by itself, pulled the middle board away and pushed it back for no
reason, and showed a second hand. Here nothing is left to Omni:

* each new board is the last photograph's own (cut out where the two photographs differ, its rim
  and baked shadow with it) and is moved by a pure shift, never turned or resized except that a
  board held off the bench is ``LIFT`` (4 percent) larger with a softer, shifted shadow;
* one photographed hand and forearm (the G-3 hand, see ``g240_rings.py``) comes up over the
  bottom edge carrying the first new board, lays it between the two arrows and goes back out;
  between the two moves nothing moves for eight frames and the clip is cut there;
* the same hand comes up carrying the second board and lays it past the second arrow's tip LEVEL
  WITH THE ROW (its final place shifted up by the drop measured in the last photograph), pauses six
  frames with the hand still on the board, then, without letting go, pulls the board straight down
  to its final place at an eased steady pace, lets go and goes back out. The board moves only while
  the hand holds it. The pause is cut in the middle, so the pull is its own part
  (``cuts`` in ``polish.json``: ``restage.polish`` sends each part to Omni as its own request);
* the closing frames settle onto the last photograph itself.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o13_boards.py build
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import g240_rings as hands  # noqa: E402

from think_gen.omni_photoreal import restage  # noqa: E402

ITEM = "O-13/00000"
EARLIER = restage.RUN.parent / "eval500-r12" / ITEM / "design"
FIRST, LAST = EARLIER / "natural_first.png", EARLIER / "natural_last.png"
W, H = restage.SIZE

# ---- the scene (pixels of the 1280x720 photographs)
BOARDS = [  # in the order they are laid: the window that holds the board in the last photograph
    {"name": "middle", "window": (540, 436, 745, 606)},
    {"name": "last", "window": (736, 492, 962, 672)},
]
ROW_WINDOWS = [(340, 440, 545, 600), (545, 440, 745, 600)]  # the two boards of the row (cork)
LAST_WINDOW = (745, 492, 962, 672)  # the third board's cork, for the drop
ROW_BOX = (363, 458, 524, 530)  # the first board of the row (it never moves): its top part
CORK = ((6, 22), (45, 106), 185)  # hue, saturation, least V of a cork top
DIFF = 24  # difference between the photographs (blurred, max over channels) that marks a board

# ---- the hand
LIFT = 0.04  # a board held off the bench is this much larger, with a softer, shifted shadow
CARRY_SPEED = 210.0  # px per second, at most, while a board is carried
PULL_SPEED = 120.0  # px per second, at most, while the hand pulls the board down
EXIT_SPEED = 330.0  # px per second, at most, for the empty hand going out
START_HOLD, END_HOLD, STILL, LOWER, OPEN, PAUSE = 10, 19, 8, 8, 3, 6  # frames
ARRIVE_FADE = 14  # frames over which the picture settles onto the last photograph at the end

VARIANTS = {  # calibration videos for the check: every one of them must fail it
    "right": {},
    "no_pull": {"no_pull": True},
    "middle_pulled": {"middle_pulled": True},
    "extra_board": {"extra": True},
    "early_drop": {"early_drop": True},
}


# ---- the boards
def cork_mask(image: np.ndarray, window: tuple) -> np.ndarray:
    """The cork top(s) inside a window of an image (binary, full frame)."""
    x0, y0, x1, y1 = window
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    mask = ((h >= CORK[0][0]) & (h <= CORK[0][1]) & (s >= CORK[1][0]) & (s <= CORK[1][1])
            & (v >= CORK[2])).astype(np.uint8)  # fmt: skip
    box = np.zeros_like(mask)
    box[y0:y1, x0:x1] = 1
    mask = cv2.morphologyEx(mask * box, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    if count < 2:
        return np.zeros_like(mask)
    return (labels == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))).astype(np.uint8)


def box_centre(mask: np.ndarray) -> np.ndarray:
    """Middle of the bounding box of a binary mask (x, y); (nan, nan) if it is empty.

    The box, not the centre of mass: the die standing on a board is not in the middle of it.
    """
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return np.array([np.nan, np.nan])
    return np.array([(xs.min() + xs.max()) / 2.0, (ys.min() + ys.max()) / 2.0])


def board_sprite(first: np.ndarray, last: np.ndarray, spec: dict) -> dict:
    """A board cut out of the last photograph where it differs from the first, with its rim.

    The mask is the filled region of the difference (the board lies on bare mat or on leather);
    its edge is eroded by a pixel and softened. The window is even-sized so that the sprite's
    middle is a pixel: at an integer place the board is an exact copy of the last photograph.
    """
    x0, y0, x1, y1 = spec["window"]
    blur = lambda im: cv2.GaussianBlur(im, (0, 0), 1.0).astype(np.int16)  # noqa: E731
    diff = np.abs(blur(last) - blur(first)).max(axis=2)
    mask = (diff > DIFF).astype(np.uint8)
    box = np.zeros_like(mask)
    box[y0:y1, x0:x1] = 1
    mask = cv2.morphologyEx(mask * box, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    outline, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    filled = np.zeros_like(mask)
    cv2.drawContours(filled, [max(outline, key=cv2.contourArea)], -1, 1, -1)
    filled = cv2.morphologyEx(filled, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    x, y, w, h = cv2.boundingRect(filled)
    solid = cv2.erode(filled, np.ones((3, 3), np.uint8)).astype(np.float32)
    alpha = cv2.GaussianBlur(solid, (0, 0), 1.0)
    cx, cy = int(round(x + w / 2)), int(round(y + h / 2))
    pad = 10
    half_w, half_h = w // 2 + pad, h // 2 + pad
    window = (slice(cy - half_h, cy + half_h), slice(cx - half_w, cx + half_w))
    return {"bgr": last[window].copy(), "alpha": alpha[window].astype(np.float32),
            "centre": (float(cx), float(cy)), "size": (float(w), float(h))}  # fmt: skip


def measure_drop(last: np.ndarray) -> dict:
    """How far lower than its row the third board lies, from the last photograph's cork tops."""
    row = [box_centre(cork_mask(last, w)) for w in ROW_WINDOWS]
    third = box_centre(cork_mask(last, LAST_WINDOW))
    level = float(np.mean([c[1] for c in row]))
    return {"row_y": [round(float(c[1]), 2) for c in row], "third_y": round(float(third[1]), 2),
            "drop": int(round(float(third[1]) - level))}  # fmt: skip


def lay_board(canvas: np.ndarray, sprite: dict, centre: tuple, scale: float,
              lift: float) -> np.ndarray:  # fmt: skip
    """A board at ``centre`` (lifted: larger, a soft shadow moved off; on the bench: its own)."""
    bgr, alpha = restage.placed(sprite, centre, 0.0, scale, canvas.shape)
    if lift > 0:
        canvas = restage.shadow(canvas, alpha, (5 + 9 * lift, 7 + 13 * lift), 5 + 6 * lift,
                                0.06 + 0.18 * lift)  # fmt: skip
    return restage.over(canvas, bgr, alpha)


# ---- the hold
def hold_offset(hand: dict, grip: np.ndarray, scale: float, sprite: dict) -> np.ndarray:
    """From the thumb tip to the board's middle: the tip lies a little inside the near edge."""
    toward = hands.pose(hand, grip, 1.0)[:, :2] @ hand["u"]
    toward = toward * np.array([0.4, 1.0])  # a board is held by the middle of its near side
    toward /= np.linalg.norm(toward)
    w, h = sprite["size"]
    reach = min((h / 2) / max(abs(toward[1]), 1e-3), (w / 2) / max(abs(toward[0]), 1e-3))
    inset = min(hand["inset"], 0.3 * h / 2)
    return toward * scale * (reach - inset)


def grip_for(hand: dict, centre: np.ndarray, scale: float, sprite: dict) -> np.ndarray:
    """The thumb-tip position that holds the board with its middle at ``centre``."""
    grip = centre + np.array([0.0, sprite["size"][1] / 2 * scale])
    for _ in range(6):
        grip = centre - hold_offset(hand, grip, scale, sprite)
    return grip


# ---- the clip
def compose(variant: str = "right") -> tuple[list[np.ndarray], dict, np.ndarray, np.ndarray]:
    """The composite frames, the report and two per-frame masks (quarter size).

    The masks are what the hand and the moving board cover (``layers``) and where the hand's skin
    is (``hands``).

    ``variant`` other than ``"right"`` builds a wrong video for calibrating the check (see
    ``VARIANTS``).
    """
    options = VARIANTS[variant]
    first_image, last_image = cv2.imread(str(FIRST)), cv2.imread(str(LAST))
    first, last = first_image.astype(np.float32), last_image.astype(np.float32)
    hand = hands.hand_sprite()
    drop = measure_drop(last_image)
    plan = []
    for spec in BOARDS:
        sprite = board_sprite(first_image, last_image, spec)
        plan.append({"name": spec["name"], "sprite": sprite,
                     "end": np.array(sprite["centre"], np.float64)})  # fmt: skip
    plan[1]["level"] = plan[1]["end"] - np.array([0.0, float(drop["drop"])])
    frames: list[np.ndarray] = []
    layers: list[np.ndarray] = []
    skin: list[np.ndarray] = []
    record: dict[str, list] = {"centres": [], "scales": [], "states": [], "hands": []}
    state = {p["name"]: {"centre": None, "scale": 1.0, "mode": "absent"} for p in plan}
    cache: dict[tuple, np.ndarray] = {}

    def on_bench(names: tuple) -> np.ndarray:
        """The first photograph with the named boards lying where they are now."""
        key = tuple((n, tuple(np.rint(state[n]["centre"]))) for n in names)
        if key not in cache:
            canvas = first.copy()
            for p in plan:
                if p["name"] in names:
                    centre = tuple(np.rint(state[p["name"]]["centre"]))
                    canvas = lay_board(canvas, p["sprite"], centre, 1.0, 0.0)
            cache[key] = canvas
        return cache[key]

    def shoot(hold: np.ndarray | None = None, board: dict | None = None, lift: float = 0.0,
              count: int = 1, extra: tuple | None = None) -> None:  # fmt: skip
        """One frame, ``count`` times: the hand's thumb at ``hold``, ``board`` the one it holds."""
        every = tuple(p["name"] for p in plan if state[p["name"]]["mode"] == "set")
        others = tuple(n for n in every if board is None or n != board["name"])
        static, canvas = on_bench(every).copy(), on_bench(others).copy()
        if extra is not None:  # calibration only: a board that has no business there
            canvas = lay_board(canvas, plan[0]["sprite"], extra, 1.0, 0.0)
        thumb = None
        hand_alpha = None
        if hold is not None:
            scale = 1 + LIFT * lift
            matrix = hands.pose(hand, hold, scale)
            bgr, body, thumb_alpha = hands.warped(hand, matrix)
            canvas = restage.shadow(canvas, body, (13 + 5 * lift, 18 + 7 * lift), 9.0, 0.24)
            canvas = restage.over(canvas, bgr, body)
            thumb = (bgr, thumb_alpha)
            hand_alpha = body
        if board is not None:
            st = state[board["name"]]
            canvas = lay_board(canvas, board["sprite"], tuple(st["centre"]), st["scale"], lift)
        if thumb is not None:
            canvas = restage.shadow(canvas, thumb[1], (3, 4), 3.0, 0.25)
            canvas = restage.over(canvas, *thumb)
        image = np.clip(canvas + 0.5, 0, 255).astype(np.uint8)
        mask = (np.abs(canvas - static).max(axis=2) > 3).astype(np.uint8)
        small = cv2.resize(mask, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        hand_small = np.zeros((H // 4, W // 4), np.uint8)
        if hand_alpha is not None:
            wide = (hand_alpha > 0.1).astype(np.uint8)
            hand_small = cv2.resize(wide, (W // 4, H // 4), interpolation=cv2.INTER_AREA) > 0
        for _ in range(count):
            frames.append(image)
            layers.append((small > 0).astype(np.uint8))
            skin.append(hand_small.astype(np.uint8))
            record["centres"].append([None if st["centre"] is None else
                                      [round(float(st["centre"][0]), 2),
                                       round(float(st["centre"][1]), 2)]
                                      for st in state.values()])  # fmt: skip
            record["scales"].append([round(float(st["scale"]), 4) for st in state.values()])
            record["states"].append([st["mode"] for st in state.values()])
            record["hands"].append(None if hold is None else
                                   [round(float(v), 1) for v in hold])  # fmt: skip

    cuts: list[int] = []
    moves: list[dict] = []
    marks: dict[str, int] = {}
    extra_place = None
    shoot(count=START_HOLD)
    for number, p in enumerate(plan):
        sprite, end, name = p["sprite"], p["end"], p["name"]
        target = p.get("level", end)  # the place the board is laid at (level with the row)
        began = len(frames)
        # the board starts out of the picture, straight below its place
        centre = target.copy()
        for _ in range(400):
            top = centre[1] - sprite["size"][1] * (1 + LIFT) / 2
            grip = grip_for(hand, centre, 1 + LIFT, sprite)
            if top >= H + 4 and hands.hand_out(hand, grip, 1 + LIFT):
                break
            centre = centre + np.array([0.0, 6.0])
        start = centre
        state[name].update(mode="carried", scale=1 + LIFT)
        for share in hands.paced(float(np.linalg.norm(start - target)), CARRY_SPEED):
            state[name]["centre"] = start + (target - start) * share
            if number == 1 and options.get("middle_pulled"):
                bump = 70 * float(np.clip(np.sin(np.pi * (len(frames) - began - 8) / 24), 0, 1))
                state["middle"]["centre"] = plan[0]["end"] + np.array([bump, 0.0])
            shoot(grip_for(hand, state[name]["centre"], 1 + LIFT, sprite), p, 1.0)
        state["middle"]["centre"] = plan[0]["end"]
        carried = len(frames)
        state[name]["mode"] = "laid"
        for u in restage.ease(np.arange(1, LOWER + 1) / LOWER):
            lift = 1.0 - float(u)
            state[name]["scale"] = 1 + LIFT * lift
            shoot(grip_for(hand, target, state[name]["scale"], sprite), p, lift)
        state[name]["scale"] = 1.0
        lowered = len(frames)
        g1 = grip_for(hand, target, 1.0, sprite)
        pull = None
        if number == 1:  # the pause, then the pull, the hand never letting go
            shoot(g1, p, 0.0, count=PAUSE)
            marks["pause"] = [lowered, len(frames)]
            cuts.append(lowered + PAUSE // 2)
            state[name]["mode"] = "pull"
            gap = float(np.linalg.norm(end - target))
            pulled = len(frames)
            for share in hands.paced(gap, PULL_SPEED):
                if not options.get("no_pull") and not options.get("early_drop"):
                    state[name]["centre"] = target + (end - target) * share
                    shoot(grip_for(hand, state[name]["centre"], 1.0, sprite), p, 0.0)
                else:  # calibration: the hand pulls but the board stays level
                    shoot(grip_for(hand, target + (end - target) * share, 1.0, sprite), p, 0.0)
            pull = [pulled, len(frames)]
            marks["pull"] = pull
            if not options.get("no_pull") and not options.get("early_drop"):
                state[name]["centre"] = end
            g1 = grip_for(hand, end, 1.0, sprite)
        state[name]["mode"] = "set"
        shoot(g1, p, 0.0, count=OPEN)
        letting = len(frames)
        gone = hands.rest_grip(hand, g1)
        for share in hands.paced(float(np.linalg.norm(gone - g1)), EXIT_SPEED, 8):
            shoot(g1 + (gone - g1) * share, p, 0.0)
        moves.append({
            "board": name, "size": [round(v, 1) for v in sprite["size"]],
            "box": [round(float(end[0] - sprite["size"][0] / 2), 1),
                    round(float(end[1] - sprite["size"][1] / 2), 1),
                    round(float(end[0] + sprite["size"][0] / 2), 1),
                    round(float(end[1] + sprite["size"][1] / 2), 1)],
            "start": [round(float(start[0]), 1), round(float(start[1]), 1)],
            "level": [round(float(target[0]), 1), round(float(target[1]), 1)],
            "end": [round(float(end[0]), 1), round(float(end[1]), 1)],
            "frames": [began, len(frames)], "carry": [began, carried], "lower": [carried, lowered],
            "release": [lowered if pull is None else pull[1], letting],
            "exit": [letting, len(frames)], "pull": pull,
            "peak_speed_px_s": round(float(max(
                np.hypot(*(np.array(record["centres"][k + 1][number])
                           - np.array(record["centres"][k][number]))) * restage.FPS
                for k in range(began, carried - 1))), 1),
        })  # fmt: skip
        if number == 0:
            cuts.append(len(frames) + STILL // 2)
            shoot(count=STILL)
    if options.get("early_drop"):  # calibration: the board slides down by itself, hand away
        target, end = plan[1]["level"], plan[1]["end"]
        for share in restage.ease(np.arange(1, 13) / 12):
            state["last"]["centre"] = target + (end - target) * float(share)
            shoot()
        state["last"]["centre"] = end
    if options.get("extra"):  # calibration: a board nobody laid, below the middle one
        extra_place = tuple(plan[0]["end"] + np.array([0.0, 118.0]))
    cuts.sort()
    shoot(count=END_HOLD - (12 if options.get("early_drop") else 0), extra=extra_place)
    total = len(frames)
    if variant == "right":  # the picture settles onto the last photograph
        for index in range(total - ARRIVE_FADE, total):
            m = float(restage.ease((index - (total - ARRIVE_FADE) + 1) / ARRIVE_FADE))
            frames[index] = np.clip(frames[index] * (1 - m) + last * m + 0.5, 0, 255).astype(
                np.uint8
            )
        frames[0] = first_image.copy()
        frames[-1] = last_image.copy()
    report = {
        "item": ITEM, "variant": variant, "frames": len(frames), "fps": restage.FPS,
        "cuts": cuts, "hand_px": hands.HAND_WIDTH, "carry_speed_px_s": CARRY_SPEED,
        "pull_speed_px_s": PULL_SPEED, "lift": LIFT, "drop": drop, "drop_px": drop["drop"],
        "boards": [m["board"] for m in moves], "moves": moves, "marks": marks,
        "pause_frames": PAUSE, "windows": {b["name"]: list(b["window"]) for b in BOARDS},
        "row_windows": [list(w) for w in ROW_WINDOWS], "last_window": list(LAST_WINDOW),
        "row_box": list(ROW_BOX),
        "board_size": {p["name"]: [round(v, 1) for v in p["sprite"]["size"]] for p in plan},
        "centres": record["centres"], "scales": record["scales"], "states": record["states"],
        "hand": record["hands"], "stills": [START_HOLD // 2, *cuts[:1], len(frames) - 1],
    }  # fmt: skip
    return frames, report, np.stack(layers), np.stack(skin)


def build(variant: str = "right", out: Path | None = None) -> dict:
    """Write the composite, its end frames, report and polish request (or a calibration video)."""
    frames, report, layers, skin = compose(variant)
    if variant != "right":
        assert out is not None
        restage.prepare.write_video(frames, out, restage.FPS)
        return report
    seconds = len(frames) / restage.FPS
    spec = {"prompt": PROMPT, "references": ["first.png"], "duration_s": round(seconds, 3),
            "cuts": report["cuts"]}  # fmt: skip
    folder = restage.write_design(ITEM, frames, spec)
    (folder / "composite.json").write_text(json.dumps(report))
    np.savez_compressed(folder / "o13_layers.npz", layers=layers, hands=skin)
    return report


PROMPT = (
    "Make Video1 look like real camera footage of the workbench in Image1, seen from above: one "
    "hand comes up over the bottom edge carrying a small cork board, lays it on the mat exactly "
    "where Video1 lays it, and, where Video1 does, pulls it straight down without letting go; "
    "the board moves only while the hand holds it; one hand only; no board appears, vanishes or "
    "slides by itself. Image1 is the first frame. Keep the hand and every board exactly where "
    "Video1 has them in every frame, at exactly the size, shape and colour they have in Image1; "
    "everything else on the bench stays perfectly still."
    + restage.LOCK.replace(", and show no people or hands", "")
)


def main() -> None:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build", help="build the composite")
    args = parser.parse_args()
    if args.command == "build":
        r = build()
        print(r["item"], "frames", r["frames"], "(%.1f s)" % (r["frames"] / restage.FPS),
              "cuts", r["cuts"], "drop", r["drop_px"], r["drop"])  # fmt: skip
        for m in r["moves"]:
            print(" ", m["board"], "size", m["size"], "start", m["start"], "level", m["level"],
                  "end", m["end"], "frames", m["frames"], "pull", m["pull"],
                  "peak px/s", m["peak_speed_px_s"])  # fmt: skip


if __name__ == "__main__":
    main()
