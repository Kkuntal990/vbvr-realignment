"""G-174/00004: settle an assembled Omni draw against the composite, then play it faster.

The draw (``draws/draw20.mp4``, parts of three Omni takes joined by ``restage.best_parts``) was
polished from the FIRST composite, in which a landed bowl cross-faded into the last photograph's
pixels (the pink bowl gained a blue rim, the batter's contents turned tan). The composite is now
built so that every bowl keeps the first photograph's sprite, and the draw is settled against it:

1. ``restage.keep_still(draw, composite, hold=False)``: only the moving region (the tongs and the
   carried bowl, grown) stays Omni's, everything still is the composite's;
2. every moved bowl's own region (where the composite has the bowl in the frame, grown ``GROW``
   px, soft edge) is put back from the composite in every frame from the moment the tongs
   grip it: Omni's pixels there still show the old look (a bowl carried with the gantry rod in
   it, a landed bowl cross-faded into the last photograph's rim and contents). The composite's
   pixels go in with the smooth tone difference between the two videos measured on a ring round
   the region. Omni keeps the tongs;
3. the settled video is played ``SPEED`` times faster by taking frames evenly.

No Omni call is made. Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g174_settle.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import prepare, restage

ITEM = "G-174/00004"
GROW = 12  # px the landed bowl's region extends beyond its outline (its shadow lies within)
SPEED = 2.6


def ellipse_soft(ell: list[float], grow: float, blur: float) -> np.ndarray:
    """A 0-1 mask of an ellipse ``(cx, cy, rx, ry)`` grown by ``grow`` px, soft edge ``blur``."""
    height, width = restage.SIZE[1], restage.SIZE[0]
    mask = np.zeros((height, width), np.uint8)
    centre = (round(ell[0] * 8), round(ell[1] * 8))
    axes = (round((ell[2] + grow) * 8), round((ell[3] + grow) * 8))
    cv2.ellipse(mask, centre, axes, 0, 0, 360, 1, -1, cv2.LINE_AA, 3)
    return (
        cv2.GaussianBlur(mask.astype(np.float32), (0, 0), blur) if blur else mask.astype(np.float32)
    )


def restore_bowls(mine: list[np.ndarray], theirs: list[np.ndarray], report: dict) -> list[int]:
    """Put every moved bowl back from the composite, from the moment the tongs grip it.

    In each frame from the grab to the end the region of the bowl (where the composite has it in
    that frame, grown ``GROW`` px, soft edge) is the composite's, with the smooth tone difference
    between the two videos measured on a ring round it. Returns the frames changed per bowl.
    """
    height, width = restage.SIZE[1], restage.SIZE[0]
    bowls = report["bowls"]
    changed = []
    for move in report["moves"]:
        i = move["index"]
        rx, ry = bowls[i]["first_ellipse"][2], bowls[i]["first_ellipse"][3]
        last_at, cache = None, None
        first = move["frames"]["grab"]
        for k in range(first, len(mine)):
            cx, cy = report["centres"][k][i]
            scale = report["scales"][k][i]
            if (cx, cy, scale) != last_at:
                ell = [cx, cy, rx * scale, ry * scale]
                reach = GROW + 30
                x0, x1 = max(int(cx - ell[2]) - reach, 0), min(int(cx + ell[2]) + reach, width)
                y0, y1 = max(int(cy - ell[3]) - reach, 0), min(int(cy + ell[3]) + reach, height)
                window = (slice(y0, y1), slice(x0, x1))
                weight = ellipse_soft(ell, GROW, 3.0)[window][..., None]
                outer = ellipse_soft(ell, GROW + 26, 0)[window] > 0.5
                inner = ellipse_soft(ell, GROW + 6, 0)[window] > 0.5
                cache, last_at = (window, weight, outer & ~inner), (cx, cy, scale)
            window, weight, ring = cache
            old = mine[k][window].astype(np.float32)
            new = theirs[k][window].astype(np.float32)
            offset = np.median(old[ring] - new[ring], axis=0)
            put = np.clip(new + offset, 0, 255)
            blended = old * (1 - weight) + put * weight + 0.5
            mine[k][window] = np.clip(blended, 0, 255).astype(np.uint8)
        changed.append(len(mine) - first)
    return changed


def retime(frames: list[np.ndarray], speed: float) -> tuple[list[np.ndarray], list[int]]:
    """``len / speed`` frames taken evenly (the first and the last included) and their indices."""
    count = int(round(len(frames) / speed))
    index = np.round(np.linspace(0, len(frames) - 1, count)).astype(int)
    return [frames[i] for i in index], [int(i) for i in index]


def settle(draw: str = "draw20.mp4", out: str = "draw20.still2.mp4",
           fast: str = "draw20.fast2.mp4") -> dict:  # fmt: skip
    """Settle ``draw`` against the composite, restore the landed bowls, retime."""
    folder = restage.item_dir(ITEM)
    composite = folder / "design" / "composite.mp4"
    report = json.loads((folder / "design" / "composite.json").read_text())
    kept = folder / "draws" / out.replace(".mp4", "a.mp4")
    stats = restage.keep_still(folder / "draws" / draw, composite, kept, hold=False)
    mine, theirs = restage.read_frames(kept), restage.read_frames(composite)
    changed = restore_bowls(mine, theirs, report)
    prepare.write_video(mine, folder / "draws" / out, restage.FPS)
    quick, index = retime(mine, SPEED)
    prepare.write_video(quick, folder / "draws" / fast, restage.FPS)
    record = {"draw": draw, "keep_still": stats, "bowl_frames_restored": changed,
              "speed": SPEED, "fast_frames": len(quick), "fast_source_index": index,
              "settled": out, "fast": fast}  # fmt: skip
    (folder / "draws" / fast.replace(".mp4", ".json")).write_text(json.dumps(record))
    return record


def landing_sheet(
    fast: str = "draw20.fast2.mp4", out: str = "g174_landings_fast2_sheet.jpg"
) -> Path:
    """Close crops of every move of the fast video: start, carry, landing, tongs out, still."""
    folder = restage.item_dir(ITEM)
    report = json.loads((folder / "design" / "composite.json").read_text())
    info = json.loads((folder / "draws" / fast.replace(".mp4", ".json")).read_text())
    frames = restage.read_frames(folder / "draws" / fast)
    index = np.array(info["fast_source_index"])

    def tile(source: int, at: list[float], text: str) -> np.ndarray:
        j = int(np.argmin(np.abs(index - source)))
        x0, y0 = int(np.clip(at[0] - 60, 0, 1280 - 120)), int(np.clip(at[1] - 52, 0, 720 - 104))
        crop = cv2.resize(frames[j][y0 : y0 + 104, x0 : x0 + 120], None, fx=1.5, fy=1.5,
                          interpolation=cv2.INTER_CUBIC)  # fmt: skip
        cv2.putText(crop, f"{text} f{j}", (3, 12), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (0, 0, 255), 1,
                    cv2.LINE_AA)  # fmt: skip
        return crop

    rows = []
    for move in report["moves"]:
        f, end, start = move["frames"], move["to"], move["from"]
        middle = [(start[0] + end[0]) / 2, (start[1] + end[1]) / 2]
        tiles = [
            tile(f["grab"] - 4, start, "start"),
            tile(f["carry"] + (f["lower"] - f["carry"]) // 2, middle, "carry"),
            tile(f["lower"], end, "lowering"),
            tile(f["lower"] + 3, end, "set down"),
            tile(f["release"] + 2, end, "released"),
            tile(f["retreat"] + 8, end, "tongs out"),
            tile(f["still"][0] + 3, end, "still"),
        ]
        cv2.putText(tiles[0], move["bowl"], (3, 148), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 128, 255),
                    1, cv2.LINE_AA)  # fmt: skip
        rows.append(np.hstack(tiles))
    path = folder / out
    cv2.imwrite(str(path), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 88])
    return path


if __name__ == "__main__":
    names = sys.argv[1:]
    result = settle(*names[:3])
    print(landing_sheet(result["fast"]))
    print(Path(result["settled"]).name, "->", result["fast"], "frames", result["fast_frames"],
          "(%.1f s)" % (result["fast_frames"] / restage.FPS), result["keep_still"])  # fmt: skip
