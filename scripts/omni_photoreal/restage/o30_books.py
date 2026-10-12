"""O-30 re-staged: real books on a real bookcase shelf; the loose books are stood in the gaps.

The owner asked for a bookshelf instead of the toy books (2026-10-12). The abstract first frame
gives the row (books of one colour with one-book gaps) and the loose books of the second colour
at the right; the final frame gives the gap each loose book ends in. Here the books are
photographed cloth spines, coloured and sized as the abstract books, standing on one shelf of a
photographed bookcase (``design/plate.png``). The first and the last frame are built exactly.
A hand has to move the books, which a composite cannot give, so the motion between the two
frames is Omni's (``restage.generate``): one hand, one book at a time.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o30_books.py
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
BENCH = Path(glob.glob(str(REPO / "outputs/bench500/vbvr-bench/*/O-30_*"))[0])
# per photograph: the line the books stand on (y); row colour and loose colour as words and as
# (OpenCV hue, saturation, mean brightness) of the cloth
SHELF = {
    "00000": {
        "base": 612,
        "row": ("mustard-yellow", (24, 160, 170)),
        "loose": ("blue", (108, 170, 140)),
    },
    "00001": {
        "base": 606,
        "row": ("lemon-yellow", (29, 140, 200)),
        "loose": ("indigo", (122, 160, 115)),
    },
    "00002": {
        "base": 650,
        "row": ("royal-blue", (112, 180, 150)),
        "loose": ("purple", (146, 140, 135)),
    },
}
SCALE = 1.2  # photograph pixels per abstract pixel
LEFT = 28  # where abstract x = 0 falls in the photograph
DURATION_S = 5
ORDINAL = ["first", "second", "third", "fourth", "fifth"]


def bars(frame: np.ndarray) -> list[dict]:
    """The abstract books of a frame, left to right: x, width, height, hue."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = ((hsv[..., 1] > 60) & (hsv[..., 2] > 40)).astype(np.uint8)
    shelf = int(np.argmax(mask.sum(axis=1) > 0.9 * frame.shape[1]))  # the shelf line
    row = mask[shelf - 4]
    runs = np.flatnonzero(np.diff(np.concatenate([[0], row, [0]])))
    found = []
    for x0, x1 in zip(runs[::2], runs[1::2]):
        top = int(np.argmax(mask[:shelf, x0:x1].any(axis=1)))
        hue = int(np.median(hsv[top + 3 : shelf - 4, x0 + 1 : x1 - 1, 0]))
        found.append({"x": int(x0), "w": int(x1 - x0), "h": shelf - top, "hue": hue})
    return found


def read(sample: str) -> dict:
    """Row books, loose books and, for each loose book, the gap (abstract x) it ends in."""
    first = bars(cv2.imread(str(BENCH / sample / "first_frame.png")))
    final = bars(cv2.imread(str(BENCH / sample / "final_frame.png")))
    row_hue = first[0]["hue"]
    row = [b for b in first if abs(b["hue"] - row_hue) < 8]
    loose = [b for b in first if abs(b["hue"] - row_hue) >= 8]
    placed = [b for b in final if abs(b["hue"] - row_hue) >= 8]
    free = list(placed)
    for book in loose:  # the same book is the one of (nearly) the same height
        match = min(free, key=lambda b: abs(b["h"] - book["h"]))
        book["to_x"] = match["x"]
        free.remove(match)
    return {"row": row, "loose": loose}


def spine(sprite: dict, size: tuple[int, int], paint: tuple[int, int, int]) -> dict:
    """A photographed grey cloth spine sized (width, height), its cloth dyed, its trim kept.

    Only the grey cloth takes the colour; the leather title label and the gilt lines keep their
    own, which is what makes the spines read as books (plain dyed spines read as toy blocks).
    """
    hue, saturation, bright = paint
    bgr = cv2.resize(sprite["bgr"], size, interpolation=cv2.INTER_AREA)
    alpha = cv2.resize(sprite["alpha"], size, interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.float32)
    cloth = hsv[..., 1] < 70
    level = max(float(hsv[..., 2][cloth & (alpha > 0.5)].mean()), 1.0)
    hsv[..., 0][cloth] = hue
    hsv[..., 1][cloth] = saturation
    hsv[..., 2][cloth] = np.clip(hsv[..., 2][cloth] * (bright / level), 0, 255)
    return {"bgr": cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR), "alpha": alpha}


def stand(canvas: np.ndarray, book: dict, left: float, base: int) -> None:
    """Stand a spine on the shelf with its left edge at ``left``, with a contact shadow."""
    h, w = book["alpha"].shape
    matrix = np.float32([[1, 0, left], [0, 1, base - h]])
    size = (canvas.shape[1], canvas.shape[0])
    bgr = cv2.warpAffine(book["bgr"], matrix, size, borderMode=cv2.BORDER_REPLICATE)
    alpha = cv2.warpAffine(book["alpha"], matrix, size)
    canvas[:] = restage.shadow(canvas, alpha, (5, 3), 5.0, 0.35)
    canvas[:] = restage.over(canvas, bgr, alpha)


def build(sample: str, sprites: list[dict]) -> dict:
    """First and last frame, report and generation request of one sample."""
    item = f"O-30/{sample}"
    spec = SHELF[sample]
    task = read(sample)
    folder = restage.item_dir(item) / "design"
    plate = cv2.imread(str(folder / "plate.png")).astype(np.float32)
    rng = np.random.default_rng(int(sample) + 30)

    def book(b: dict, paint: tuple[int, int, int]) -> dict:
        tone = (paint[0], paint[1], int(paint[2] * rng.uniform(0.9, 1.08)))  # no two alike
        size = (int(b["w"] * SCALE * 0.95), int(b["h"] * SCALE))
        return spine(sprites[int(rng.integers(len(sprites)))], size, tone)

    row = [(b, book(b, spec["row"][1])) for b in task["row"]]
    loose = [(b, book(b, spec["loose"][1])) for b in task["loose"]]
    frames = []
    for moved in (False, True):
        canvas = plate.copy()
        standing = [(b["x"], s) for b, s in row] + [
            (b["to_x"] if moved else b["x"], s) for b, s in loose
        ]
        for x, s in sorted(standing, key=lambda pair: pair[0]):
            stand(canvas, s, LEFT + x * SCALE, spec["base"])
        frames.append(np.clip(canvas, 0, 255).astype(np.uint8))
    cv2.imwrite(str(folder / "first.png"), frames[0])
    cv2.imwrite(str(folder / "last.png"), frames[1])
    gaps = sorted(b["to_x"] for b in task["loose"])
    a, b_ = spec["row"][0], spec["loose"][0]
    count = len(task["loose"])
    step = (DURATION_S - 0.8) / count
    beats = []
    for k, (book_, _) in enumerate(loose):  # the loose books, left to right in their group
        gap = ORDINAL[gaps.index(book_["to_x"])]
        start, stop = 0.3 + k * step, 0.3 + (k + 1) * step
        which = ORDINAL[0] if k == 0 else "next"
        beats.append(
            f"[{start:.1f}-{stop:.1f}s] The hand takes the {which} {b_} book from the "
            f"left of the loose group, carries it in front of the row and stands it "
            f"upright in the {gap} gap from the left."
        )
    prompt = (
        f"In a single continuous shot with no cuts, a static camera looks straight at one shelf "
        f"of a wooden bookcase. A row of {a} books stands on the shelf with {count} empty gaps "
        f"in it, each one book wide, and {count} loose {b_} books stand together at the right "
        f"end of the shelf. One hand and bare forearm reach in from the lower right. "
        + " ".join(beats)
        + f" [{DURATION_S - 0.5:.1f}-{DURATION_S:.1f}s] The hand leaves by the lower right and "
        f"the shelf holds still: one unbroken row with the {b_} books in the gaps. Every book "
        f"keeps its size, height and colour, there are exactly {len(row) + count} books in every "
        f"frame, the {a} books never move, and no book appears, vanishes, bends or changes. Only "
        f"one hand and forearm, no face or body, nothing else enters. No scene cuts, no slow "
        f"motion, no captions or subtitles, no text, no music, no voice-over. Use Image1 as the "
        f"first frame and Image2 as the last frame."
    )
    (folder / "generate.json").write_text(
        json.dumps({"prompt": prompt, "duration_s": DURATION_S}, indent=1)
    )
    report = {
        "item": item,
        "row": task["row"],
        "loose": task["loose"],
        "scale": SCALE,
        "left": LEFT,
        "base": spec["base"],
        "words": len(prompt.split()),
    }
    (folder / "composite.json").write_text(json.dumps(report, indent=1))
    return report


def main() -> None:
    """Build every sample named on the command line (default: the three open ones)."""
    sheet = cv2.imread(str(restage.RUN / "assets/books_real.png"))
    sprites = [c for c in restage.cutouts(sheet, 20000) if c["box"][3] > 2.5 * c["box"][2]]
    for sample in sys.argv[1:] or sorted(SHELF):
        r = build(sample, sprites)
        print(
            r["item"],
            "row",
            len(r["row"]),
            "loose",
            len(r["loose"]),
            "to",
            [b["to_x"] for b in r["loose"]],
            "prompt words",
            r["words"],
        )


if __name__ == "__main__":
    main()
