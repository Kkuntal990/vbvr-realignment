"""O-30 with a photographed hand: the loose books are carried into their gaps in a composite.

Omni's own motion between the two built frames (``o30_books.py``) failed all twelve draws
(books doubled, vanished, changed size). Here the motion is built too: a photographed hand and
forearm come up from the bottom edge, take one loose book by its foot, lift it a little towards
the camera, carry it in front of the row and stand it in its gap, then go back down, book after
book. Between two books the hand is out of the picture and nothing moves; the clip is cut there
and polished one book at a time (``restage.polish``).

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o30_hand.py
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

HAND_WIDTH = 112  # px across the knuckles
GRIP = 26  # px of the book's foot inside the fist
LIFT, NEARER = 26, 1.05  # a carried book rises this much and is this much larger (nearer)
START_HOLD, END_HOLD = 10, 20  # frames
RISE, CLOSE, UP, DOWN, OPEN, SINK, STILL = 7, 3, 5, 5, 3, 7, 8  # frames of each phase
PROMPT = (
    "Make Video1 look like real camera footage of the bookcase shelf in Image1: a person's hand "
    "and bare forearm come up from the bottom edge, take one book by its foot, carry it in front "
    "of the row and stand it upright in an empty gap, then go back down out of the picture. "
    "Image1 is the first frame. Keep every book exactly where Video1 has it in every frame, with "
    "the same height, thickness and colour; the books that are not being carried never move. "
    "Keep the hand moving exactly as in Video1: one hand only, coming from the bottom edge, with "
    "no second hand, no face and no body. No book appears, vanishes, bends or changes."
    + restage.LOCK.replace(", and show no people or hands", "")
)


def hand_sprite() -> dict:
    """The photographed hand and forearm without the book it held, and where it grips."""
    sheet = cv2.imread(str(restage.RUN / "assets/hand_a.png"))
    whole = max(restage.cutouts(sheet, 50000), key=lambda c: c["alpha"].size)
    hsv = cv2.cvtColor(whole["bgr"], cv2.COLOR_BGR2HSV)
    skin = ((hsv[..., 1] > 45) & ((hsv[..., 0] < 28) | (hsv[..., 0] > 168))).astype(np.uint8)
    skin = cv2.morphologyEx(skin, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(skin, 8)
    skin = (labels == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))).astype(np.float32)
    grey = ((hsv[..., 1] < 40) & (whole["alpha"] > 0.5) & (skin < 0.5)).astype(np.uint8)
    grey = cv2.morphologyEx(grey, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(grey, 8)
    book = labels == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))  # the grey book it holds
    ys, xs = np.nonzero(book)
    foot = np.array([xs[ys > ys.max() - 60].mean(), ys.max()])  # where the book enters the fist
    rows = np.nonzero(skin.any(axis=1))[0]
    knuckles = skin[rows[0] : rows[0] + (rows[-1] - rows[0]) // 3].sum(axis=1).max()
    factor = HAND_WIDTH / float(knuckles)
    alpha = cv2.GaussianBlur(skin, (0, 0), 2.0) * whole["alpha"]
    size = (int(alpha.shape[1] * factor), int(alpha.shape[0] * factor))
    return {"bgr": cv2.resize(whole["bgr"], size, interpolation=cv2.INTER_AREA),
            "alpha": cv2.resize(alpha, size, interpolation=cv2.INTER_AREA),
            "grip": foot * factor}  # fmt: skip


def lay(canvas: np.ndarray, sprite: dict, anchor: np.ndarray, at: tuple[float, float],
        scale: float = 1.0, shade: float = 0.0) -> np.ndarray:  # fmt: skip
    """Draw a sprite with its ``anchor`` point at ``at`` (optionally larger, with a shadow)."""
    matrix = np.float32(
        [[scale, 0, at[0] - anchor[0] * scale], [0, scale, at[1] - anchor[1] * scale]]
    )
    size = (canvas.shape[1], canvas.shape[0])
    bgr = cv2.warpAffine(sprite["bgr"], matrix, size, borderMode=cv2.BORDER_REPLICATE)
    alpha = cv2.warpAffine(sprite["alpha"], matrix, size)
    if shade:
        canvas = restage.shadow(canvas, alpha, (7, 5), 7.0, shade)
    return restage.over(canvas, bgr, alpha)


def build(sample: str, sprites: list[dict], hand: dict) -> dict:
    """Composite, end frames, report and polish request of one sample."""
    item = f"O-30/{sample}"
    spec = o30_books.SHELF[sample]
    task = o30_books.read(sample)
    folder = restage.item_dir(item) / "design"
    plate = cv2.imread(str(folder / "plate.png")).astype(np.float32)
    rng = np.random.default_rng(int(sample) + 30)
    scale, left, base = o30_books.SCALE, o30_books.LEFT, spec["base"]

    def book(b: dict, paint: tuple[int, int, int]) -> dict:
        tone = (paint[0], paint[1], int(paint[2] * rng.uniform(0.9, 1.08)))
        size = (int(b["w"] * scale * 0.95), int(b["h"] * scale))
        return o30_books.spine(sprites[int(rng.integers(len(sprites)))], size, tone)

    row = [(b["x"], book(b, spec["row"][1])) for b in task["row"]]
    loose = [{"from": b["x"], "to": b["to_x"], "sprite": book(b, spec["loose"][1])}
             for b in task["loose"]]  # fmt: skip

    def foot(x: float, sprite: dict) -> np.ndarray:  # middle of a standing book's foot
        return np.array([left + x * scale + sprite["alpha"].shape[1] / 2, float(base)])

    def scene(
        placed: dict[int, float], carried: tuple | None, hand_at: np.ndarray | None
    ) -> np.ndarray:
        canvas = plate.copy()
        standing = list(row) + [(x, loose[k]["sprite"]) for k, x in placed.items()]
        for x, sprite in sorted(standing, key=lambda pair: pair[0]):
            o30_books.stand(canvas, sprite, left + x * scale, base)
        if carried is not None:
            k, where, lifted = carried
            sprite = loose[k]["sprite"]
            h, w = sprite["alpha"].shape
            canvas = lay(canvas, sprite, np.array([w / 2, h]), (where[0], where[1]),
                         1 + (NEARER - 1) * lifted, 0.3 * lifted)  # fmt: skip
        if hand_at is not None:
            canvas = lay(canvas, hand, hand["grip"], (hand_at[0], hand_at[1] - GRIP), shade=0.25)
        return np.clip(canvas, 0, 255).astype(np.uint8)

    placed = {k: b["from"] for k, b in enumerate(loose)}
    below = np.array([0.0, 260.0])  # the hand waits this far below its grip, out of the picture
    frames, cuts, places = [], [], []

    def shoot(carried: tuple | None, hand_at: np.ndarray | None, count: int = 1) -> None:
        image = scene({k: x for k, x in placed.items() if carried is None or k != carried[0]},
                      carried, hand_at)  # fmt: skip
        frames.extend([image] * count)
        places.extend([dict(placed)] * count)

    shoot(None, None, START_HOLD)
    for k, one in enumerate(loose):
        start, end = foot(one["from"], one["sprite"]), foot(one["to"], one["sprite"])
        for u in restage.ease(np.arange(1, RISE + 1) / RISE):
            shoot(None, start + below * (1 - u))
        shoot(None, start, CLOSE)
        for u in restage.ease(np.arange(1, UP + 1) / UP):
            shoot((k, start - [0, LIFT * u], float(u)), start - [0, LIFT * u])
        carry = int(np.clip(abs(end[0] - start[0]) / 26, 12, 22))
        for u in restage.ease(np.arange(1, carry + 1) / carry):
            here = start + (end - start) * u - [0, LIFT]
            shoot((k, here, 1.0), here)
        for u in restage.ease(np.arange(1, DOWN + 1) / DOWN):
            shoot((k, end - [0, LIFT * (1 - u)], float(1 - u)), end - [0, LIFT * (1 - u)])
        placed[k] = one["to"]
        shoot(None, end, OPEN)
        for u in restage.ease(np.arange(1, SINK + 1) / SINK):
            shoot(None, end + below * u)
        if k < len(loose) - 1:
            cuts.append(len(frames) + STILL // 2)
            shoot(None, None, STILL)
    shoot(None, None, END_HOLD)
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
    hand = hand_sprite()
    for sample in sys.argv[1:] or sorted(o30_books.SHELF):
        r = build(sample, sprites, hand)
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
