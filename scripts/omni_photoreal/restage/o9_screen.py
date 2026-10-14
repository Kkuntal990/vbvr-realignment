"""O-9/00000 fixed: the tablet's animation is built from the sample's own two photographs.

The owner asked for this one sample to be fixed with a previous-turn correction (2026-10-13).
Two follow-up turns on the best take came back with the same fault as before, measured: the new
rhombus appears 146 px wide beside a 112 px original, 1.3 times too large, and only then
shrinks. The clip is a screen animation on a tablet lying on a board, so nothing physical has
to move: here the new rhombus IS the left one, cut from the first photograph, faded in at the
same size in the empty place and then scaled evenly about its centre to the size the last
photograph gives it. The clip ends on the last photograph.

``build`` writes ``restage-r14/O-9/00000/draws/screen.mp4`` and its measurements.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o9_screen.py
"""

from __future__ import annotations

import json

import cv2
import numpy as np

from think_gen.omni_photoreal import prepare, restage

OLD = restage.RUN.parent / "eval500-r12" / "O-9" / "00000" / "design"
SECONDS = 7
FADE = (1.0, 1.6)  # s: the copy fades in, full size
SHRINK = (2.4, 5.6)  # s: it shrinks to its final size, then holds
SETTLE = 10  # frames over which the clip settles onto the last photograph
PAD = 12  # px round the rhombus taken with it (its thin rim)


def shapes(image: np.ndarray) -> list[dict]:
    """The blue shapes on the screen: box, centre and mask, left to right, top row first."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    blue = (hsv[..., 0] > 95) & (hsv[..., 0] < 130) & (hsv[..., 1] > 70) & (hsv[..., 2] > 60)
    blue = cv2.morphologyEx(blue.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    count, labels, stats, centres = cv2.connectedComponentsWithStats(blue, 8)
    found = [{"box": [int(v) for v in stats[k, :4]], "centre": centres[k], "mask": labels == k}
             for k in range(1, count) if stats[k, 4] > 600]  # fmt: skip
    return sorted(found, key=lambda s: (round(s["centre"][1] / 100), s["centre"][0]))


def widths(frame: np.ndarray) -> list[int]:
    """Widths of the lower row's blue shapes, left to right."""
    found = shapes(frame)
    low = max(s["centre"][1] for s in found) - 60
    return [s["box"][2] for s in found if s["centre"][1] > low]


def build() -> dict:
    """Write the clip and measure it."""
    first = cv2.imread(str(OLD / "natural_first.png"))
    last = cv2.imread(str(OLD / "natural_last.png"))
    source = shapes(first)[-1]  # the lower row's one shape in the first photograph
    target = shapes(last)[-1]  # the new, smaller one in the last photograph
    x, y, w, h = source["box"]
    patch = first[y - PAD : y + h + PAD, x - PAD : x + w + PAD].astype(np.float32)
    grown = cv2.dilate(source["mask"].astype(np.uint8), np.ones((9, 9), np.uint8))
    alpha = grown[y - PAD : y + h + PAD, x - PAD : x + w + PAD].astype(np.float32)
    alpha = cv2.GaussianBlur(alpha, (0, 0), 1.2)
    centre = np.array(target["centre"], float)
    size = (first.shape[1], first.shape[0])
    half = np.array([patch.shape[1], patch.shape[0]], float) / 2

    def drawn(scale: float, shown: float) -> np.ndarray:
        matrix = np.float32([[scale, 0, centre[0] - half[0] * scale],
                             [0, scale, centre[1] - half[1] * scale]])  # fmt: skip
        how = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
        body = cv2.warpAffine(patch, matrix, size, flags=how)
        cover = cv2.warpAffine(alpha, matrix, size)[..., None] * shown
        return first.astype(np.float32) * (1 - cover) + body * cover

    # the final scale is the one at which the drawn copy measures what the last photograph's
    # rhombus measures (a shrunk picture's edge is softer, so the plain ratio came out 4 px small)
    wanted = widths(last)[1]
    trials = np.linspace(0.5, 0.75, 51)
    measured = [widths(np.clip(drawn(float(v), 1.0), 0, 255).astype(np.uint8))[1] for v in trials]
    scale_end = float(trials[int(np.argmin(np.abs(np.array(measured) - wanted)))])
    count = SECONDS * restage.FPS
    frames = []
    for k in range(count):
        t = k / restage.FPS
        shown = float(restage.ease(np.clip((t - FADE[0]) / (FADE[1] - FADE[0]), 0, 1)))
        u = float(restage.ease(np.clip((t - SHRINK[0]) / (SHRINK[1] - SHRINK[0]), 0, 1)))
        frame = drawn(1 + (scale_end - 1) * u, shown)
        settle = float(np.clip((k - (count - 1 - SETTLE)) / SETTLE, 0, 1))
        frame = frame * (1 - settle) + last * settle
        frames.append(np.clip(frame + 0.5, 0, 255).astype(np.uint8))
    frames[0], frames[-1] = first, last
    folder = restage.item_dir("O-9/00000") / "draws"
    folder.mkdir(parents=True, exist_ok=True)
    prepare.write_video(frames, folder / "screen.mp4", restage.FPS)
    seen = restage.read_frames(folder / "screen.mp4")
    track = [widths(f) for f in seen[:: restage.FPS // 4]]
    # the copy's width once it has faded in fully (a half-faded shape measures narrow)
    begin = int(FADE[1] * 4) + 1
    copy = [w[1] for w in track[begin:] if len(w) > 1]
    left = [w[0] for w in track]
    report = {"item": "O-9/00000", "frames": len(seen), "left_width_px": source["box"][2],
              "copy_width_first_seen_px": copy[0], "copy_width_max_px": max(copy),
              "copy_width_end_px": copy[-1], "final_width_wanted_px": wanted,
              "final_scale": round(scale_end, 3),
              "copy_never_grows": bool(all(b <= a + 2 for a, b in zip(copy, copy[1:]))),
              "left_width_range_px": [min(left), max(left)]}  # fmt: skip
    report["size_kept"] = bool(report["copy_width_max_px"] <= report["left_width_px"] * 1.04
                               and report["copy_never_grows"]
                               and abs(report["copy_width_end_px"] - wanted) <= 3)  # fmt: skip
    (folder / "screen.check.json").write_text(json.dumps(report, indent=1))
    return report


if __name__ == "__main__":
    print(build())
