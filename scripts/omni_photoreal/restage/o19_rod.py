"""O-19/00001 fixed: the reflected ray is the photographed red rod, slid in along its own line.

The owner kept this family's staging (a mirror on a bench, a blue incident ray, a pin on the
normal; a red rod is brought in as the reflected ray) and asked for the one open sample's error
to go (2026-10-12). In the best Omni take the rod came in level and too low, swung up through 15
degrees across the duck and the vase, showed a reflection in the mirror and cross-faded into its
place. Here the rod is the last photograph's own, cut out along its line and translated along
that line: it enters at the right edge, tip first, already at the reflection angle, and stops
with its tip on the mirror at the pin. It never leaves the final line, so it crosses nothing
and no reflection appears.

Omni, asked to make this look filmed, adds the rod's reflection in the mirror glass in every
draw (3 of 3), which the sample's last photograph does not have. ``settle`` therefore keeps
Omni's picture only in a narrow band along the rod while it travels and takes everything else,
the mirror included, from the composite in Omni's tone.

``build`` writes the composite; ``settle <draw numbers>`` writes ``draws/draw<k>.band.mp4``;
``check <video names>`` measures videos in ``draws/``.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o19_rod.py build
"""

from __future__ import annotations

import json
import sys

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

SAMPLE = "00001"
OLD = restage.RUN.parent / "real20-r11" / "O-19" / SAMPLE / "design"
DURATION_S = 5
HOLD_S, SLIDE_S = 0.4, 2.6
PROMPT = (
    "Make Video1 look like real camera footage of the bench in Image1: a thin, straight, rigid "
    "red rod, held from outside the picture, slides in from the right edge along its own length, "
    "tip first, and stops with its tip on the mirror at the foot of the black pin. Image1 is the "
    "first frame. Keep the rod exactly where Video1 has it in every frame: it stays on one "
    "straight line the whole time, never tilts, bends or swings, and never touches the duck, the "
    "vase or the fish tank. The mirror shows no red reflection at any time. The blue line, the "
    "pin and everything else never move or change." + restage.LOCK
)


def redness(image: np.ndarray) -> np.ndarray:
    """How much red exceeds the other two channels, per pixel."""
    image = image.astype(np.float32)
    return image[..., 2] - np.maximum(image[..., 1], image[..., 0])


def rod(first: np.ndarray, last: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The rod's soft mask in the last photograph, its tip and its end on the right edge."""
    gain = redness(last) - redness(first)
    count, labels, stats, _ = cv2.connectedComponentsWithStats((gain > 25).astype(np.uint8), 8)
    body = labels == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    near = cv2.dilate(body.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    alpha = cv2.GaussianBlur(np.clip(gain / 55.0, 0, 1) * near, (0, 0), 0.8)
    ys, xs = np.nonzero(body)
    slope, offset = np.polyfit(xs, ys, 1)
    tip = np.array([xs.min(), slope * xs.min() + offset])
    end = np.array([xs.max(), slope * xs.max() + offset])
    return alpha.astype(np.float32), tip, end


def build() -> dict:
    """Composite, end frames, report and polish request."""
    item = f"O-19/{SAMPLE}"
    first = cv2.imread(str(OLD / "natural_first.png")).astype(np.float32)
    last = cv2.imread(str(OLD / "natural_last.png")).astype(np.float32)
    alpha, tip, end = rod(first, last)
    wide = cv2.GaussianBlur(cv2.dilate(alpha, np.ones((11, 11), np.uint8)), (0, 0), 2)[..., None]
    bare = last * (1 - wide) + first * wide  # the last photograph without its rod
    # the rod's own colour, without the wall or mirror behind its soft edge (its lower end lies
    # over the white mirror; carried along the dark wall that edge showed as a pale fringe)
    core = (alpha > 0.6).astype(np.float32)
    colour = cv2.GaussianBlur(last * core[..., None], (0, 0), 3)
    colour /= np.maximum(cv2.GaussianBlur(core, (0, 0), 3), 1e-3)[..., None]
    # ... and one red along its whole length while it travels: the photographed rod is pale where
    # it lies over the mirror, which is right only once it is there (blended in as it arrives)
    upper = (alpha > 0.6) & (np.arange(first.shape[1])[None, :] > (tip[0] + end[0]) / 2)
    plain = np.broadcast_to(np.median(last[upper], axis=0), last.shape).astype(np.float32)
    travel = (end - tip) * 1.04  # the rod starts wholly outside the right edge
    count = DURATION_S * restage.FPS
    size = (first.shape[1], first.shape[0])
    frames, tips = [], []
    for k in range(count):
        u = float(np.clip((k / restage.FPS - HOLD_S) / SLIDE_S, 0, 1))
        done = 1 - (1 - u) ** 2  # slides in briskly and slows to a stop
        mix = float(restage.ease(u))
        base = first * (1 - mix) + bare * mix
        shift = travel * (1 - done)
        matrix = np.float32([[1, 0, shift[0]], [0, 1, shift[1]]])
        arrived = float(np.clip((done - 0.85) / 0.15, 0, 1))
        paint = plain * (1 - arrived) + colour * arrived
        moved = cv2.warpAffine(paint, matrix, size, borderMode=cv2.BORDER_REPLICATE)
        cover = cv2.warpAffine(alpha, matrix, size)[..., None]
        frames.append(np.clip(base * (1 - cover) + moved * cover + 0.5, 0, 255).astype(np.uint8))
        tips.append([round(float(v), 1) for v in tip + shift])
    frames[0], frames[-1] = first.astype(np.uint8), last.astype(np.uint8)
    restage.write_design(item, frames, {"prompt": PROMPT, "references": ["first.png"],
                                        "duration_s": DURATION_S})  # fmt: skip
    report = {"item": item, "tip": tip.round(1).tolist(), "edge_end": end.round(1).tolist(),
              "rod_px": int((alpha > 0.5).sum()), "tips": tips,
              "stops_at_s": HOLD_S + SLIDE_S}  # fmt: skip
    (restage.item_dir(item) / "design" / "composite.json").write_text(json.dumps(report, indent=1))
    return report


BAND = 11  # px either side of the rod that stay Omni's
NEAR = 5  # px on the mirror side near the tip


def settle(number: int) -> dict:
    """``draws/draw<k>.band.mp4``: Omni's rod, the composite's everything else."""
    folder = restage.item_dir(f"O-19/{SAMPLE}")
    report = json.loads((folder / "design" / "composite.json").read_text())
    mine = restage.read_frames(folder / "draws" / f"draw{number}.mp4")
    built = restage.read_frames(folder / "design" / "composite.mp4")
    end = np.array(report["edge_end"]) + (np.array(report["edge_end"]) - np.array(report["tip"]))
    yy, xx = np.mgrid[0 : built[0].shape[0], 0 : built[0].shape[1]].astype(np.float32)
    frames = []
    for k in range(min(len(mine), len(built))):
        tip = np.array(report["tips"][k], np.float32)
        axis = end - tip
        length = float(np.hypot(*axis))
        along = ((xx - tip[0]) * axis[0] + (yy - tip[1]) * axis[1]) / length  # px from the tip
        below = (
            (xx - tip[0]) * -axis[1] + (yy - tip[1]) * axis[0]
        ) / length  # px to the mirror side
        t = np.clip(along / length, 0, 1)
        distance = np.hypot(xx - (tip[0] + t * axis[0]), yy - (tip[1] + t * axis[1]))
        # the band stays Omni's after the rod stops too: handing the resting rod back to the
        # photograph made it turn thinner and paler in one frame. Near the tip it is narrow on
        # the mirror side and round the tip itself: that is where Omni's reflection of the rod
        # begins, and a wedge of it showed inside a full-width band
        narrow = NEAR + (BAND - NEAR) * np.clip((along - 120) / 80, 0, 1)
        limit = np.where(along < 0, NEAR + 1, np.where(below > 0, narrow, BAND))
        band = np.clip((limit + 1.5 - distance) / 3, 0, 1)
        a, b = mine[k].astype(np.float32), built[k].astype(np.float32)
        weight = (1 - band) + 1e-3
        tone = cv2.GaussianBlur((a - b) * weight[..., None], (0, 0), 30)
        tone /= cv2.GaussianBlur(weight, (0, 0), 30)[..., None]
        still = b + tone
        alpha = band[..., None]
        frames.append(np.clip(a * alpha + still * (1 - alpha), 0, 255).astype(np.uint8))
    out = folder / "draws" / f"draw{number}.band.mp4"
    restage.prepare.write_video(frames, out, restage.FPS)
    return {"draw": number, "frames": len(frames), "band_px": BAND}


def check(name: str) -> dict:
    """Measure ``draws/<name>.mp4``: the rod's tip per frame, its line, and red anywhere else."""
    folder = restage.item_dir(f"O-19/{SAMPLE}")
    report = json.loads((folder / "design" / "composite.json").read_text())
    frames = restage.read_frames(folder / "draws" / f"{name}.mp4")
    built = restage.read_frames(folder / "design" / "composite.mp4")
    first = frames[0]
    tip, end = np.array(report["tip"]), np.array(report["edge_end"])
    along = (end - tip) / np.linalg.norm(end - tip)
    yy, xx = np.mgrid[0 : first.shape[0], 0 : first.shape[1]]
    off_line = np.abs((xx - tip[0]) * -along[1] + (yy - tip[1]) * along[0])
    tip_off, stray, tilt = [], [], []
    for k in range(0, min(len(frames), len(report["tips"])), 2):
        red = (redness(frames[k]) - redness(first)) > 30
        # beyond what the composite itself reads there (the two photographs' blue line differs)
        planned = (redness(built[k]) - redness(built[0])) > 30
        stray.append(int((red & (off_line > 14)).sum()) - int((planned & (off_line > 14)).sum()))
        on = red & (off_line <= 14)
        wanted = np.array(report["tips"][k])
        if wanted[0] > first.shape[1] - 6 or on.sum() < 40:
            continue
        xs, ys = xx[on], yy[on]
        tip_off.append(abs(float(xs.min()) - wanted[0]))
        if on.sum() > 300:
            tilt.append(abs(float(np.degrees(np.arctan(np.polyfit(xs, ys, 1)[0])))
                            - float(np.degrees(np.arctan2(along[1], along[0])))))  # fmt: skip
    built_last = cv2.imread(str(folder / "design" / "last.png")).astype(np.float32)
    result = {
        "video": name,
        "frames": len(frames),
        "tip_off_px_median": round(float(np.median(tip_off)), 1),
        "tip_off_px_p95": round(float(np.percentile(tip_off, 95)), 1),
        "tilt_deg_max": round(max(tilt), 2) if tilt else None,
        "stray_red_px_max": max(stray),
        "end_diff": round(float(np.abs(frames[-1].astype(np.float32) - built_last).mean()), 1),
    }  # fmt: skip
    result["rod_kept"] = bool(
        result["tip_off_px_p95"] <= 24 and (result["tilt_deg_max"] or 0) <= 1.5
        and result["stray_red_px_max"] <= 150 and len(frames) >= len(report["tips"]) - 2
    )  # fmt: skip
    (folder / "draws" / f"{name}.check.json").write_text(json.dumps(result, indent=1))
    return result


if __name__ == "__main__":
    if sys.argv[1] == "build":
        r = build()
        print(r["item"], "tip", r["tip"], "edge end", r["edge_end"], "rod px", r["rod_px"])
    elif sys.argv[1] == "settle":
        for draw in sys.argv[2:]:
            print(settle(int(draw)))
    else:
        for video in sys.argv[2:]:
            print(check(video))
