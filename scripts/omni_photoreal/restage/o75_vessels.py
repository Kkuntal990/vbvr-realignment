"""O-75/00004 fixed: the levelling is built from the sample's own two photographs.

The owner kept this family's staging (five glass tubes on a common pipe, blue liquid finding its
level) and asked for the one open sample's error to go (2026-10-12): in every Omni take a few
bubble clusters rose through the liquid, which a sealed rig cannot show. Here Omni does not move
the liquid. The natural first and last photographs of the sample are the same rig at the start
levels and at rest, so every in-between frame is cut from the two: inside each tube, a row under
the moving surface is taken from the photograph that has liquid there, a row above it from the
one that has empty glass there (where both do, the two are cross-faded), and the meniscus is the
photographed one, moved to the surface. Frame 0 is the first photograph and the last frame the
last photograph, pixel for pixel. Each tube's level follows the abstract clip's own curve.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o75_vessels.py
"""

from __future__ import annotations

import glob
import json
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import median_filter

from think_gen.omni_photoreal import restage

REPO = Path(__file__).resolve().parents[3]
SAMPLE = "00004"
OLD = restage.RUN.parent / "real20-r11" / "O-75" / SAMPLE / "design"
BENCH = Path(glob.glob(str(REPO / "outputs/bench500/vbvr-bench/*/O-75_*"))[0]) / SAMPLE
DURATION_S = 5
STRETCH = DURATION_S / 3.25  # the abstract clip's 3.25 s spread over the natural clip's length
BAND = 9  # half-height of the meniscus band (px)
EDGE = 3  # px over which a tube's strip is feathered into the frame at its glass walls
CAST = 52  # px to the right of a column over which it tints the back panel
CAST_SOFT = 26  # px over which that tint's top fades
SPECK = 20  # a pixel this far (grey levels) from its column's vertical median is a speck
ROWS = (250, 646)  # rows of the frame the tubes' liquid can occupy
PROMPT = (
    "Make Video1 look like real camera footage of the laboratory rig in Image1: five glass tubes "
    "joined at the bottom by one pipe and filled with blue liquid, which runs through the pipe "
    "until all five stand at the same level. Image1 is the first frame. Keep each tube's liquid "
    "surface exactly where Video1 has it in every frame. The liquid stays clear, calm and "
    "evenly blue the whole time: no bubbles, no foam, no splashing, no ripples, no droplets and "
    "no air anywhere in the tubes or the pipe. The scales, the note and everything around the "
    "rig never move or change." + restage.LOCK
)


def liquid(image: np.ndarray) -> np.ndarray:
    """Pixels of the blue liquid."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    return (hsv[..., 0] > 88) & (hsv[..., 0] < 118) & (hsv[..., 1] > 90) & (hsv[..., 2] > 60)


def tubes(first: np.ndarray, last: np.ndarray) -> list[dict]:
    """Each tube's liquid columns (strongly blue) and its surface row in the two photographs."""
    found = []
    strong = [cv2.cvtColor(image, cv2.COLOR_BGR2HSV)[..., 1] > 180 for image in (first, last)]
    share = (strong[0][240:590] | strong[1][240:590]).mean(axis=0)
    edges = np.flatnonzero(np.diff(np.concatenate([[0], (share > 0.25).astype(int), [0]])))
    for x0, x1 in zip(edges[::2], edges[1::2]):
        if x1 - x0 <= 25:
            continue
        surface = []
        for wet in strong:
            rows = np.flatnonzero(wet[:, x0 + 6 : x1 - 6].mean(axis=1) > 0.5)
            surface.append(int(rows[(rows > 200) & (rows < 640)].min()))
        found.append({"x0": int(x0) - 2, "x1": int(x1) + 2, "first": surface[0],
                      "last": surface[1]})  # fmt: skip
    return found


def without_specks(image: np.ndarray, found: list[dict], surface: str) -> tuple[np.ndarray, int]:
    """The photograph with bubbles and droplets inside the tubes painted out; their pixel count.

    A speck is a pixel far from the vertical median of its own column (a glass highlight runs
    down the tube and stays; a bubble does not). The meniscus is left alone.
    """
    mask = np.zeros(image.shape[:2], np.uint8)
    for tube in found:
        region = image[ROWS[0] : ROWS[1], tube["x0"] + 3 : tube["x1"] - 3].astype(np.int16)
        smooth = median_filter(region, size=(21, 1, 1), mode="nearest")
        speck = (np.abs(region - smooth).max(axis=2) > SPECK).astype(np.uint8)
        top = tube[surface] - ROWS[0]
        speck[max(top - 14, 0) : top + 14] = 0
        mask[ROWS[0] : ROWS[1], tube["x0"] + 3 : tube["x1"] - 3] = speck
    mask = cv2.dilate(mask, np.ones((3, 3), np.uint8))
    return cv2.inpaint(image, mask * 255, 3, cv2.INPAINT_TELEA), int(mask.sum())


def progress(count: int) -> np.ndarray:
    """Each tube's share of its way from the first level to the last, per video frame."""
    capture = cv2.VideoCapture(str(BENCH / "ground_truth.mp4"))
    fps = capture.get(cv2.CAP_PROP_FPS)
    rows, columns = [], None
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        wet = (hsv[..., 1] > 120) & (hsv[..., 2] > 80)
        if columns is None:
            share = wet[100:420].mean(axis=0)
            edges = np.flatnonzero(np.diff(np.concatenate([[0], (share > 0.1).astype(int), [0]])))
            columns = [(a, b) for a, b in zip(edges[::2], edges[1::2]) if 12 < b - a < 80]
        rows.append([np.flatnonzero(wet[:, a + 3 : b - 3].mean(axis=1) > 0.5).min()
                     for a, b in columns])  # fmt: skip
    levels = np.array(rows, float)
    share = (levels - levels[0]) / (levels[-1] - levels[0])
    share = np.clip(cv2.GaussianBlur(share, (1, 5), 0, borderType=cv2.BORDER_REPLICATE), 0, 1)
    times = np.arange(count) / restage.FPS / STRETCH  # video time in the abstract clip's time
    source = np.arange(len(share)) / fps
    return np.stack([np.interp(times, source, share[:, k]) for k in range(share.shape[1])], axis=1)


def cut(a: np.ndarray, b: np.ndarray, tube: dict, mix: float, wet: bool) -> np.ndarray:
    """A tube's rows as liquid (``wet``) or as empty glass, from the two photographs.

    Where both photographs show that state the two are cross-faded; where only one does, its
    rows are used, shifted in tone (per column) to meet the cross-faded rows next to them, so no
    seam shows where the other photograph's surface was.
    """
    rows = np.arange(ROWS[0], ROWS[1])
    if wet:
        in_a, in_b = rows > tube["first"] + BAND, rows > tube["last"] + BAND
        edge = max(tube["first"], tube["last"]) + BAND + 1 - ROWS[0]
        window = slice(edge, edge + 12)
    else:
        in_a, in_b = rows < tube["first"] - BAND, rows < tube["last"] - BAND
        edge = min(tube["first"], tube["last"]) - BAND - ROWS[0]
        window = slice(edge - 12, edge)
    out = a * (1 - mix) + b * mix
    # per column, on rows both show; small by nature (two photographs of one rig)
    apart = np.clip(b[window].mean(axis=0) - a[window].mean(axis=0), -14, 14)
    out[in_a & ~in_b] = a[in_a & ~in_b] + mix * apart
    out[~in_a & in_b] = b[~in_a & in_b] - (1 - mix) * apart
    return out


def strip(first: np.ndarray, last: np.ndarray, tube: dict, y: int, mix: float) -> np.ndarray:
    """One tube's columns with the liquid surface at row ``y`` (see the module docstring)."""
    rows = np.arange(ROWS[0], ROWS[1])
    a = first[ROWS[0] : ROWS[1], tube["x0"] : tube["x1"]].astype(np.float32)
    b = last[ROWS[0] : ROWS[1], tube["x0"] : tube["x1"]].astype(np.float32)
    liquid_rows, glass_rows = cut(a, b, tube, mix, True), cut(a, b, tube, mix, False)
    out = np.where((rows > y)[:, None, None], liquid_rows, glass_rows)
    for k in range(-BAND, BAND + 1):  # the meniscus: the photographed ones, moved to the surface
        if ROWS[0] <= y + k < ROWS[1]:
            out[y + k - ROWS[0]] = (a[tube["first"] + k - ROWS[0]] * (1 - mix)
                                    + b[tube["last"] + k - ROWS[0]] * mix)  # fmt: skip
    return out


def cast(first: np.ndarray, last: np.ndarray, tube: dict, y: float, mix: float) -> np.ndarray:
    """The back panel beside one tube, tinted below the surface at ``y`` with a soft top."""
    rows = np.arange(ROWS[0], ROWS[1])
    columns = slice(tube["x1"], tube["x1"] + CAST)
    a = first[ROWS[0] : ROWS[1], columns].astype(np.float32)
    b = last[ROWS[0] : ROWS[1], columns].astype(np.float32)
    tinted, plain = cut(a, b, tube, mix, True), cut(a, b, tube, mix, False)
    under = restage.ease((rows - (y - CAST_SOFT / 2)) / CAST_SOFT)[:, None, None]
    return plain * (1 - under) + tinted * under


def build() -> dict:
    """Composite, end frames, report and polish request."""
    item = f"O-75/{SAMPLE}"
    first = cv2.imread(str(OLD / "natural_first.png"))
    last = cv2.imread(str(OLD / "natural_last.png"))
    found = tubes(first, last)
    first, specks_first = without_specks(first, found, "first")
    last, specks_last = without_specks(last, found, "last")
    count = DURATION_S * restage.FPS
    share = progress(count)
    if share.shape[1] != len(found):
        raise RuntimeError(
            f"{share.shape[1]} tubes in the abstract clip, {len(found)} in the photo"
        )
    moving = np.flatnonzero((share > 0.01).any(axis=1) & (share < 0.99).any(axis=1))
    fade = np.clip((np.arange(count) - moving[0]) / max(moving[-1] - moving[0], 1), 0, 1)
    frames, surfaces = [], []
    for k in range(count):
        mix = float(restage.ease(fade[k]))
        frame = first.astype(np.float32) * (1 - mix) + last.astype(np.float32) * mix
        now = []
        for tube, u in zip(found, share[k]):
            y = tube["first"] + u * (tube["last"] - tube["first"])
            low = int(np.floor(y))
            piece = strip(first, last, tube, low, mix) * (1 - (y - low))
            piece += strip(first, last, tube, low + 1, mix) * (y - low)
            width = tube["x1"] - tube["x0"]
            ramp = np.clip(np.minimum(np.arange(width) + 1, width - np.arange(width)) / EDGE, 0, 1)
            alpha = ramp[None, :, None]
            region = frame[ROWS[0] : ROWS[1], tube["x0"] : tube["x1"]]
            frame[ROWS[0] : ROWS[1], tube["x0"] : tube["x1"]] = region * (1 - alpha) + piece * alpha
            beside = cast(first, last, tube, y, mix)
            fade_out = np.clip((CAST - np.arange(CAST)) / 8, 0, 1)[None, :, None]
            panel = frame[ROWS[0] : ROWS[1], tube["x1"] : tube["x1"] + CAST]
            frame[ROWS[0] : ROWS[1], tube["x1"] : tube["x1"] + CAST] = (
                panel * (1 - fade_out) + beside * fade_out
            )
            now.append(round(float(y), 2))
        frames.append(np.clip(frame + 0.5, 0, 255).astype(np.uint8))
        surfaces.append(now)
    frames[0], frames[-1] = first, last
    restage.write_design(item, frames, {"prompt": PROMPT, "references": ["first.png"],
                                        "duration_s": DURATION_S})  # fmt: skip
    report = {"item": item, "tubes": found, "rows": list(ROWS), "band": BAND,
              "speck_px_retouched": [specks_first, specks_last],
              "moves_from_s": round(moving[0] / restage.FPS, 2),
              "moves_until_s": round(moving[-1] / restage.FPS, 2),
              "surfaces": surfaces}  # fmt: skip
    (restage.item_dir(item) / "design" / "composite.json").write_text(json.dumps(report, indent=1))
    return report


if __name__ == "__main__":
    r = build()
    print(
        r["item"],
        "tubes",
        [(t["x0"], t["x1"], t["first"], t["last"]) for t in r["tubes"]],
        "moves",
        r["moves_from_s"],
        "to",
        r["moves_until_s"],
        "s",
    )
