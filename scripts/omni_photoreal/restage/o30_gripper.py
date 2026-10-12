"""O-30 with a shelving machine: a rail-mounted gripper stands the loose books in their gaps.

A hand moving the books did not survive Omni in 24 draws, whether Omni made the motion between
two built frames (``o30_books.py``) or polished a composite with a photographed hand
(``o30_hand.py``): the carried book changed colour or size, a second hand or a duplicate book
appeared, the hand vanished mid-carry. A machine is rigid, which a composite shows truthfully
and Omni keeps (the crane of O-22, the arm of O-64). So here a small gantry does the work, as in
an automated archive: a rail under the upper shelf, a carriage that runs along it, a rod that
comes down and a clamp that takes a book by its head, draws it a little towards the camera,
carries it in front of the row and stands it in its gap. Between two books the rod is drawn up
and nothing moves; the clip is cut there and polished one book at a time.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o30_gripper.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import o30_books  # noqa: E402

from think_gen.omni_photoreal import restage  # noqa: E402

RAIL_Y = {"00000": 46, "00001": 94, "00002": 110}  # the rail's centre line in each photograph
RAIL_X = (62, 1218)
LIFT, NEARER = 20, 1.04  # a carried book rises this much and is this much larger (nearer)
START_HOLD, END_HOLD, STILL = 10, 20, 8  # frames
EXTEND, CLOSE, UP, DOWN, OPEN, RETRACT = 6, 2, 3, 3, 2, 6  # frames of each phase
STEEL, DARK, LIGHT = (96, 98, 102), (44, 45, 48), (150, 152, 156)
PROMPT = (
    "Make Video1 look like real camera footage of the bookcase shelf in Image1, in an automated "
    "archive: a small shelving machine on a rail under the upper shelf lowers a steel rod with "
    "a clamp, takes one book by its head, carries it in front of the row and stands it upright "
    "in an empty gap, then draws the rod up again. Image1 is the first frame. Keep every book "
    "exactly where Video1 has it in every frame, with the same height, thickness and colour; "
    "the books that are not being carried never move. Keep the rail, the carriage, the rod and "
    "the clamp exactly as in Video1, moving as in Video1. A book moves only while the clamp "
    "holds it, and no book appears, vanishes, bends or changes." + restage.LOCK
)


def machine(canvas: np.ndarray, rail_y: int, x: float, clamp_y: float, width: float,
            jaws_open: bool) -> np.ndarray:  # fmt: skip
    """Draw the rail, the carriage at ``x``, the rod down to ``clamp_y`` and the clamp."""
    layer = np.zeros(canvas.shape[:2], np.float32)
    paint = canvas.copy()

    def box(x0: float, y0: float, x1: float, y1: float, colour: tuple) -> None:
        cv2.rectangle(paint, (int(x0), int(y0)), (int(x1), int(y1)), colour, -1)
        cv2.rectangle(layer, (int(x0), int(y0)), (int(x1), int(y1)), 1.0, -1)

    box(RAIL_X[0], rail_y - 6, RAIL_X[1], rail_y + 6, STEEL)
    box(RAIL_X[0], rail_y - 6, RAIL_X[1], rail_y - 4, LIGHT)
    box(x - 4, rail_y + 16, x + 4, clamp_y, STEEL)  # the rod
    box(x - 2, rail_y + 16, x - 1, clamp_y, LIGHT)
    box(x - 34, rail_y - 13, x + 34, rail_y + 17, DARK)  # the carriage
    box(x - 34, rail_y - 13, x + 34, rail_y - 11, STEEL)
    cv2.circle(paint, (int(x + 24), rail_y + 8), 3, (70, 200, 90), -1)
    half = width / 2 + (7 if jaws_open else 4)
    box(x - half - 3, clamp_y, x + half + 3, clamp_y + 10, DARK)  # the clamp's bar
    for side in (-1, 1):  # and its two jaws
        box(x + side * half - 3, clamp_y + 10, x + side * half + 3, clamp_y + 34, DARK)
    shade = np.float32([[1, 0, 9], [0, 1, 7]])
    soft = cv2.warpAffine(layer, shade, (canvas.shape[1], canvas.shape[0]))
    canvas = canvas * (1 - cv2.GaussianBlur(soft, (0, 0), 6)[..., None] * 0.35)
    alpha = cv2.GaussianBlur(layer, (0, 0), 0.7)[..., None]
    return canvas * (1 - alpha) + paint * alpha


def build(sample: str, sprites: list[dict]) -> dict:
    """Composite, end frames, report and polish request of one sample."""
    item = f"O-30/{sample}"
    spec = o30_books.SHELF[sample]
    task = o30_books.read(sample)
    folder = restage.item_dir(item) / "design"
    plate = cv2.imread(str(folder / "plate.png")).astype(np.float32)
    rng = np.random.default_rng(int(sample) + 30)
    scale, left, base, rail_y = o30_books.SCALE, o30_books.LEFT, spec["base"], RAIL_Y[sample]

    def book(b: dict, paint: tuple[int, int, int]) -> dict:
        tone = (paint[0], paint[1], int(paint[2] * rng.uniform(0.9, 1.08)))
        size = (int(b["w"] * scale * 0.95), int(b["h"] * scale))
        return o30_books.spine(sprites[int(rng.integers(len(sprites)))], size, tone)

    row = [(b["x"], book(b, spec["row"][1])) for b in task["row"]]
    loose = [{"from": b["x"], "to": b["to_x"], "sprite": book(b, spec["loose"][1])}
             for b in task["loose"]]  # fmt: skip
    placed = {k: b["from"] for k, b in enumerate(loose)}
    frames, cuts, places = [], [], []
    parked = rail_y + 26.0  # the clamp's height when the rod is drawn up

    def centre(x: float, sprite: dict) -> float:
        return left + x * scale + sprite["alpha"].shape[1] / 2

    def shoot(x: float, clamp_y: float, width: float, jaws_open: bool,
              carried: tuple | None = None, count: int = 1) -> None:  # fmt: skip
        canvas = plate.copy()
        standing = list(row) + [(v, loose[k]["sprite"]) for k, v in placed.items()
                                if carried is None or k != carried[0]]  # fmt: skip
        for at, sprite in sorted(standing, key=lambda pair: pair[0]):
            o30_books.stand(canvas, sprite, left + at * scale, base)
        if carried is not None:
            k, lifted = carried
            sprite = loose[k]["sprite"]
            h, w = sprite["alpha"].shape
            grow = 1 + (NEARER - 1) * lifted
            matrix = np.float32([[grow, 0, x - w / 2 * grow], [0, grow, clamp_y + 14]])
            size = (canvas.shape[1], canvas.shape[0])
            bgr = cv2.warpAffine(sprite["bgr"], matrix, size, borderMode=cv2.BORDER_REPLICATE)
            alpha = cv2.warpAffine(sprite["alpha"], matrix, size)
            canvas = restage.shadow(canvas, alpha, (8, 6), 7.0, 0.3 * lifted)
            canvas = restage.over(canvas, bgr, alpha)
        canvas = machine(canvas, rail_y, x, clamp_y, width, jaws_open)
        frames.extend([np.clip(canvas, 0, 255).astype(np.uint8)] * count)
        places.extend([dict(placed)] * count)

    x = centre(loose[0]["from"], loose[0]["sprite"])
    width = loose[0]["sprite"]["alpha"].shape[1]
    shoot(x, parked, width, True, count=START_HOLD)
    for k, one in enumerate(loose):
        sprite = one["sprite"]
        h, width = sprite["alpha"].shape
        start, end = centre(one["from"], sprite), centre(one["to"], sprite)
        head = base - h - 14.0  # the clamp's height when it holds the standing book's head
        travel = int(np.clip(abs(start - x) / 40, 0, 10))
        for u in restage.ease(np.arange(1, travel + 1) / max(travel, 1)):
            shoot(x + (start - x) * u, parked, width, True)
        for u in restage.ease(np.arange(1, EXTEND + 1) / EXTEND):
            shoot(start, parked + (head - parked) * u, width, True)
        shoot(start, head, width, False, count=CLOSE)
        for u in restage.ease(np.arange(1, UP + 1) / UP):
            shoot(start, head - LIFT * u, width, False, (k, float(u)))
        carry = int(np.clip(abs(end - start) / 32, 10, 18))
        for u in restage.ease(np.arange(1, carry + 1) / carry):
            shoot(start + (end - start) * u, head - LIFT, width, False, (k, 1.0))
        for u in restage.ease(np.arange(1, DOWN + 1) / DOWN):
            shoot(end, head - LIFT * (1 - u), width, False, (k, float(1 - u)))
        placed[k] = one["to"]
        shoot(end, head, width, True, count=OPEN)
        for u in restage.ease(np.arange(1, RETRACT + 1) / RETRACT):
            shoot(end, head + (parked - head) * u, width, True)
        x = end
        if k < len(loose) - 1:
            cuts.append(len(frames) + STILL // 2)
            shoot(x, parked, width, True, count=STILL)
    shoot(x, parked, width, True, count=END_HOLD)
    seconds = len(frames) / restage.FPS
    restage.write_design(item, frames, {"prompt": PROMPT, "references": ["first.png"],
                                        "duration_s": round(seconds, 3), "cuts": cuts})  # fmt: skip
    report = {"item": item, "row": task["row"], "loose": task["loose"], "scale": scale,
              "left": left, "base": base, "frames": len(frames), "cuts": cuts,
              "places": [{str(k): v for k, v in p.items()} for p in places]}  # fmt: skip
    (folder / "composite.json").write_text(json.dumps(report, indent=1))
    return report


def main() -> None:
    """Build every sample named on the command line (default: the three open ones)."""
    sheet = cv2.imread(str(restage.RUN / "assets/books_real.png"))
    sprites = [c for c in restage.cutouts(sheet, 20000) if c["box"][3] > 2.5 * c["box"][2]]
    for sample in sys.argv[1:] or sorted(o30_books.SHELF):
        r = build(sample, sprites)
        print(
            r["item"],
            "loose",
            len(r["loose"]),
            "frames",
            r["frames"],
            "(%.1f s)" % (r["frames"] / restage.FPS),
            "cuts",
            r["cuts"],
        )


if __name__ == "__main__":
    main()
