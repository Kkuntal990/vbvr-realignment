"""G-45/00000 fixed in its earlier staging: the car's rushed final approach is re-timed.

The owner asked for this one video to be fixed "by using prompts and previous video"
(2026-10-12). Three Omni edits of the previous best video (steps-r12 attempt 6) with a
corrective prompt came back with the car's motion unchanged, frame for frame. Measured on that
video, the fault is in its last second: the car jumps 53 px back in one frame (6.2 s) and then
covers 100 px a frame, against 18 px a frame for the rest of the clip, to reach the door in
time. Here that stretch is rebuilt from the video's own pixels: the car is taken out of those
frames (the empty maze is the clip's temporal median), and the same car, cut from one of them,
is driven along the same two legs (down the corridor, then left to the door) at one eased pace
over the frames up to the end, turning at the corner.

The second fault is the key. The tongs that reach in to take the blue key only dragged it a
little way and left it lying, and it vanished when the car drove off. Here the key leaves with
the tongs: from the frame they cover it, it is painted out with the bare floor of the clip's
last frames. Every other pixel is the previous video.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g45_retime.py
"""

from __future__ import annotations

import json

import cv2
import numpy as np

from think_gen.omni_photoreal import prepare, restage

SOURCE = restage.RUN.parent / "steps-r12" / "G-45" / "00000" / "attempts" / "a6.mp4"
FIRST, ARRIVE = 144, 164  # the car leaves its corner at FIRST and stands at the door by ARRIVE
SPRITE_FRAME = 146  # the car driving down the corridor, clear of everything
REST_FRAME = 162  # the car standing at the door
HALF = 46  # half-size of the patch the car is cut with


def car_mask(frame: np.ndarray, plate: np.ndarray) -> np.ndarray | None:
    """The car in one frame: what differs from the empty maze and is green."""
    apart = (np.abs(frame.astype(np.float32) - plate).max(axis=2) > 32).astype(np.uint8)
    apart = cv2.morphologyEx(apart, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    green = ((hsv[..., 0] > 40) & (hsv[..., 0] < 85) & (hsv[..., 1] > 90)).astype(np.uint8)
    count, labels, _, _ = cv2.connectedComponentsWithStats(
        cv2.dilate(apart, np.ones((5, 5), np.uint8)), 8
    )
    best, most = None, 60
    for k in range(1, count):
        amount = int(green[labels == k].sum())
        if amount > most:
            best, most = k, amount
    return None if best is None else ((labels == best) & (apart > 0)).astype(np.uint8)


def centre(mask: np.ndarray) -> np.ndarray:
    """Centroid of a mask as (x, y)."""
    ys, xs = np.nonzero(mask)
    return np.array([xs.mean(), ys.mean()])


def track(frames: list[np.ndarray], plate: np.ndarray) -> list[np.ndarray | None]:
    """The car's centre in every frame."""
    masks = [car_mask(f, plate) for f in frames]
    return [None if m is None else centre(m) for m in masks]


def jumps(points: list[np.ndarray | None]) -> dict:
    """Largest step and number of steps against the direction of the two around them."""
    steps = [b - a for a, b in zip(points, points[1:]) if a is not None and b is not None]
    size = [float(np.hypot(*s)) for s in steps]
    back = sum(
        1 for a, b, c in zip(steps, steps[1:], steps[2:])
        if np.hypot(*b) > 20 and float(b @ (a + c)) < 0
    )  # fmt: skip
    return {"step_max_px": round(max(size), 1), "step_median_px": round(float(np.median(size)), 1),
            "steps_against_travel": back}  # fmt: skip


KEY_AREA = (860, 110, 1280, 270)  # x0, y0, x1, y1: where the blue key lies and is carried


def blue(frame: np.ndarray) -> np.ndarray:
    """The blue key's pixels inside ``KEY_AREA``."""
    x0, y0, x1, y1 = KEY_AREA
    hsv = cv2.cvtColor(frame[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
    mask = (hsv[..., 0] > 98) & (hsv[..., 0] < 126) & (hsv[..., 1] > 120) & (hsv[..., 2] > 70)
    return cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))


def carry_key(frames: list[np.ndarray]) -> dict:
    """Make the key leave with the tongs (in place); returns what was done.

    In the previous video the tongs cover the key for a few frames, leave it lying a little
    to the right, and it vanishes when the car drives off. From the frame the tongs first cover
    it, the key is painted out with the bare floor of the clip's last frames, so it is gone
    when the tongs draw back.
    """
    x0, y0, x1, y1 = KEY_AREA
    bare = np.median(np.stack(frames[-16:]).astype(np.float32), axis=0)[y0:y1, x0:x1]
    taken = next(k for k, f in enumerate(frames) if blue(f).sum() < 40)
    painted = 0
    for k in range(taken, len(frames)):
        there = blue(frames[k])
        if not there.any():
            continue
        gone = cv2.dilate(there, np.ones((9, 9), np.uint8)).astype(np.float32)
        gone = cv2.GaussianBlur(gone, (0, 0), 2)[..., None]
        area = frames[k][y0:y1, x0:x1].astype(np.float32)
        frames[k][y0:y1, x0:x1] = np.clip(area * (1 - gone) + bare * gone, 0, 255).astype(np.uint8)
        painted += 1
    return {"key_taken_at_frame": taken, "frames_key_painted_out": painted}


def main() -> None:
    """Write ``restage-r14/G-45/00000/draws/retime.mp4`` and its record."""
    frames = restage.read_frames(SOURCE)
    plate = np.median(np.stack(frames[::4]).astype(np.float32), axis=0)
    key = carry_key(frames)
    before = track(frames, plate)
    start, rest = before[FIRST], before[REST_FRAME]
    corner = np.array([start[0], rest[1]])
    legs = [float(np.hypot(*(corner - start))), float(np.hypot(*(rest - corner)))]
    at = centre(car_mask(frames[SPRITE_FRAME], plate)).round().astype(int)
    patch = frames[SPRITE_FRAME][at[1] - HALF : at[1] + HALF, at[0] - HALF : at[0] + HALF]
    alpha = car_mask(frames[SPRITE_FRAME], plate)[at[1] - HALF : at[1] + HALF,
                                                  at[0] - HALF : at[0] + HALF]  # fmt: skip
    alpha = cv2.GaussianBlur(cv2.dilate(alpha, np.ones((5, 5), np.uint8)).astype(np.float32),
                             (0, 0), 1.2)  # fmt: skip
    size = (frames[0].shape[1], frames[0].shape[0])
    out = [f.copy() for f in frames]
    for k in range(FIRST + 1, len(frames)):
        mask = car_mask(frames[k], plate)
        frame = frames[k].astype(np.float32)
        if mask is not None:  # the previous video's car out of this frame
            wide = cv2.dilate(mask, np.ones((21, 21), np.uint8)).astype(np.float32)
            gone = cv2.GaussianBlur(wide, (0, 0), 3)[..., None]
            frame = frame * (1 - gone) + plate * gone
        u = float(restage.ease(min((k - FIRST) / (ARRIVE - FIRST), 1.0)))
        travelled = u * sum(legs)
        if travelled <= legs[0]:
            here = start + (corner - start) * (travelled / legs[0])
        else:
            here = corner + (rest - corner) * ((travelled - legs[0]) / legs[1])
        turn = float(np.clip((travelled - legs[0] + 30) / 60, 0, 1))  # 0 down the corridor, 1 left
        angle = -90.0 * turn * (1 if rest[0] < corner[0] else -1)
        matrix = cv2.getRotationMatrix2D((HALF, HALF), angle, 1.0)
        matrix[:, 2] += here - HALF
        body = cv2.warpAffine(patch, matrix, size, flags=cv2.INTER_CUBIC,
                              borderMode=cv2.BORDER_REPLICATE).astype(np.float32)  # fmt: skip
        cover = cv2.warpAffine(alpha, matrix, size)[..., None]
        drawn = frame * (1 - cover) + body * cover
        # over its last frames of travel the drawn car gives way to the previous video's own
        # car standing at the door, so the clip ends on the frames it had
        settle = float(np.clip((k - (ARRIVE - 2)) / 3, 0, 1))
        standing = frames[max(k, REST_FRAME)].astype(np.float32)
        out[k] = np.clip(drawn * (1 - settle) + standing * settle, 0, 255).astype(np.uint8)
    folder = restage.item_dir("G-45/00000") / "draws"
    folder.mkdir(parents=True, exist_ok=True)
    prepare.write_video(out, folder / "retime.mp4", restage.FPS)
    after = track(restage.read_frames(folder / "retime.mp4"), plate)
    record = {"item": "G-45/00000", "source": str(SOURCE), "frames_rebuilt": [FIRST + 1, ARRIVE],
              "legs_px": [round(v, 1) for v in legs], "key": key,
              "before": jumps(before), "after": jumps(after),
              "car_lost_frames_after": sum(p is None for p in after)}  # fmt: skip
    (folder / "retime.json").write_text(json.dumps(record, indent=1))
    print(record)


if __name__ == "__main__":
    main()
