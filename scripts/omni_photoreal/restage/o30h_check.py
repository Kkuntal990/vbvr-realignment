"""O-30 hand-carried book videos checked against their composites: every book's place."""

from __future__ import annotations

import json
import sys

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

DE_LIMIT = 24.0  # CIE76 distance between the two videos inside a standing book
EVERY = 2


def lab(pixels: np.ndarray) -> np.ndarray:
    """Mean colour of BGR pixels as CIE Lab."""
    pixel = np.uint8([[pixels.reshape(-1, 3).mean(axis=0)]])
    out = cv2.cvtColor(pixel, cv2.COLOR_BGR2LAB)[0, 0].astype(float)
    return np.array([out[0] * 100 / 255, out[1] - 128, out[2] - 128])


def check(item: str, draw: int) -> dict:
    """Compare every book's own rectangle in ``draws/draw<k>.mp4`` with the composite.

    At the still moments between two books and at the end, every book must stand where the
    composite has it (this fixes which book went to which gap). In between, the standing row is
    compared frame by frame (the hand passes in front of it in both videos at the same moments),
    and the shelf away from the hand must not gain or lose anything book-sized.
    """
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    scale, left, base = report["scale"], report["left"], report["base"]
    mine = restage.read_frames(folder / "draws" / f"draw{draw}.mp4")
    theirs = restage.read_frames(folder / "design" / "composite.mp4")
    count = min(len(mine), len(theirs))

    def box(book: dict, x: float) -> tuple[int, int, int, int]:
        x0, x1 = int(left + x * scale + 7), int(left + (x + book["w"]) * scale - 9)
        return x0, int(base - book["h"] * scale * 0.8), x1, int(base - book["h"] * scale * 0.2)

    def same(k: int, where: tuple[int, int, int, int]) -> bool:
        x0, y0, x1, y1 = where
        return (
            float(np.linalg.norm(lab(mine[k][y0:y1, x0:x1]) - lab(theirs[k][y0:y1, x0:x1])))
            <= DE_LIMIT
        )

    stops = [min(c, count - 1) for c in [*report["cuts"], count - 1]]
    states = []
    for k in stops:
        placed = report["places"][k]
        ok = all(same(k, box(b, b["x"])) for b in report["row"])
        ok &= all(same(k, box(b, placed[str(i)])) for i, b in enumerate(report["loose"]))
        states.append(bool(ok))
    right = total = 0
    for k in range(0, count, EVERY):
        for b in report["row"]:
            total += 1
            right += same(k, box(b, b["x"]))
    band = (slice(int(base - 330), int(base + 4)), slice(left, restage.SIZE[0] - 20))
    strays = []
    for k in stops:
        apart = (
            np.abs(mine[k][band].astype(np.float32) - theirs[k][band].astype(np.float32)).sum(
                axis=2
            )
            > 110
        )
        apart = cv2.morphologyEx(apart.astype(np.uint8), cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
        strays.append(int(apart.sum()))
    result = {
        "item": item,
        "draw": draw,
        "frames": count,
        "frames_wanted": len(theirs),
        "states_right_between_books": states,
        "row_right_share": round(right / max(total, 1), 3),
        "changed_px_at_stills_max": max(strays),
    }
    result["books_kept"] = bool(
        all(states)
        and result["row_right_share"] >= 0.93
        and max(strays) < 2500
        and count >= len(theirs) - 2
    )
    (folder / "draws" / f"draw{draw}.check.json").write_text(json.dumps(result, indent=1))
    return result


if __name__ == "__main__":
    for name in sys.argv[2:]:
        r = check(name, int(sys.argv[1]))
        print(
            r["item"],
            "d",
            r["draw"],
            "frames",
            r["frames"],
            "states",
            "".join("Y" if v else "n" for v in r["states_right_between_books"]),
            "row",
            r["row_right_share"],
            "changed px",
            r["changed_px_at_stills_max"],
            "kept",
            r["books_kept"],
        )
