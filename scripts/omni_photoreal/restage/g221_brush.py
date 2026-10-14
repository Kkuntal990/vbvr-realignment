"""G-221/00004 rebuilt as an exact composite: a brush paints the blue band round the painting.

The earlier take had a brush paint one side and the other three sides wiped in at once. Here the
band is built by construction, from the sample's own two photographs (a wall with shelves seen
straight on, nested square felt frames and a small painting in the middle, without and with a
blue painted band round the painting):

* the band is the LAST photograph's own pixels inside the band's mask (the blue pixels where the
  two photographs differ, grown a pixel or two to take the shadow), revealed by distance along the
  perimeter, the full width of the band at once, as far as the brush's tip has gone: up the left
  side, along the top, down the right side and back along the bottom to where it began. The tip
  follows the band's centre line, so the band is exactly as long as the tip's path and can never
  come in ahead of it;
* the tool is a photographed fine round paintbrush with blue paint on its tip, on a long thin
  handle (cut out from an image-model photograph on green, ``assets/g221_brush.png``; the handle
  is straightened and lengthened so that it always reaches below the frame). The handle always
  points from the tip at one fixed point far below and to the right of the frame, so it swings a
  little as the tip moves, and no hand is in the picture. It slants down to the right at about
  40 degrees from the vertical, so it almost never covers band that has been painted (at most
  0.4% of it, measured; at 1500 px it was 12%, with the pole straight below 41%);
* the brush comes up from the bottom edge to the band's bottom-left corner, pauses 3 frames, goes
  once round the square at an eased steady pace of at most 200 px per second, pauses 3 frames and
  draws back out of the bottom edge; 0.4 s still at the start and 0.8 s at the end;
* frame 0 is the first photograph; the last frames fade the picture from the first photograph's
  rendering to the last one's, so the last frame is the last photograph, pixel for pixel.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g221_brush.py
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

ITEM = "G-221/00004"
SOURCE = restage.RUN.parent / "eval500-r12" / "G-221" / "00004" / "design"
SHEET = restage.RUN / "assets" / "g221_brush_a.png"
CUTOUT = restage.RUN / "assets" / "g221_brush.png"
ROI = (slice(300, 395), slice(590, 690))  # rows, columns of the picture that hold the band
GROW = 2  # px by which the band's blue pixels are grown (takes its shadow)
BRUSH_SCALE = 0.06  # the sheet's brush (a 2752 px wide photograph) at the frame's scale
HANDLE_PX = 1300  # px of handle at least behind the tip (it must reach below the frame)
POLE = np.float32([2300, 2300])  # the fixed point, far below and to the right, the handle points at
SHADE = ((3, 3), 2.0, 0.35)  # offset, blur and strength of the tool's shadow
START = (590, 765)  # where the tip starts, below the frame
EXIT = (590, 775)  # where the tip leaves, below the frame
HOLD0, CATCH, STILL, FADE = 10, 3, 8, 12  # frames: first still, pauses, last still, tone fade
RAMP = 7  # frames of speeding up and slowing down
PACE = {"enter": 260.0, "loop": 190.0, "leave": 260.0}  # px per second at the steadiest
OFF_FRAME = 722  # the tip below this row: the whole brush is out of the picture
FRONT_BACK = 7  # px of band behind the tip not counted as hidden by the brush's head


def band(first: np.ndarray, last: np.ndarray) -> dict:
    """The band: its centre line (a square), soft mask and core, from where photographs differ."""
    f = last.astype(np.int16)
    blue = (f[..., 0] - f[..., 2] > 60) & (f[..., 0] > 140)
    blue &= np.abs(f - first.astype(np.int16)).max(axis=2) > 40
    roi = np.zeros(blue.shape, bool)
    roi[ROI] = True
    ys, xs = np.nonzero(blue & roi)
    core = np.zeros(blue.shape, np.uint8)
    core[ys, xs] = 1
    core = cv2.morphologyEx(core, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    ys, xs = np.nonzero(core)
    box = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]
    # the width of the band: the median run of core pixels down the middle of the top and bottom
    middle = slice(box[0] + 12, box[2] - 11)
    widths = [int(core[box[1] : box[1] + 12, x].sum()) for x in range(middle.start, middle.stop)]
    widths += [
        int(core[box[3] - 11 : box[3] + 1, x].sum()) for x in range(middle.start, middle.stop)
    ]
    thick = float(np.median(widths))
    left, right = box[0] + (thick - 1) / 2, box[2] - (thick - 1) / 2
    top, bottom = box[1] + (thick - 1) / 2, box[3] - (thick - 1) / 2
    corners = np.float32([[left, bottom], [left, top], [right, top], [right, bottom]])
    size = 2 * GROW + 1
    grown = cv2.dilate(core, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size)))
    soft = cv2.GaussianBlur(grown.astype(np.float32), (0, 0), 1.0)
    # arc length along the square, from the bottom-left corner up the left side, of the centre-line
    # point nearest to every pixel of the box around it (the corner pixels belong to the start)
    legs = [float(np.linalg.norm(corners[(i + 1) % 4] - corners[i])) for i in range(4)]
    perimeter = float(sum(legs))
    samples = np.arange(0.0, perimeter + 0.001, 0.25)
    cum = np.cumsum([0.0, *legs])
    path = np.zeros((len(samples), 2), np.float32)
    for n, s in enumerate(samples):
        i = min(int(np.searchsorted(cum, s, side="right")) - 1, 3)
        path[n] = corners[i] + (corners[(i + 1) % 4] - corners[i]) * ((s - cum[i]) / legs[i])
    y0, y1, x0, x1 = ROI[0].start, ROI[0].stop, ROI[1].start, ROI[1].stop
    gy, gx = np.mgrid[y0:y1, x0:x1]
    pts = np.stack([gx.ravel(), gy.ravel()], axis=1).astype(np.float32)
    arc = np.full(blue.shape, -1.0, np.float32)
    dist = np.full(blue.shape, 999.0, np.float32)
    nearest = np.empty(len(pts), np.int32)
    nearest_d = np.empty(len(pts), np.float32)
    for lo in range(0, len(pts), 1000):
        d = np.linalg.norm(pts[lo : lo + 1000, None, :] - path[None], axis=2)
        nearest[lo : lo + 1000] = d.argmin(axis=1)
        nearest_d[lo : lo + 1000] = d.min(axis=1)
    arc[y0:y1, x0:x1] = samples[nearest].reshape(gy.shape)
    dist[y0:y1, x0:x1] = nearest_d.reshape(gy.shape)
    return {"corners": corners, "legs": legs, "perimeter": perimeter, "thick": thick, "box": box,
            "mask": np.clip(soft * 1.6, 0, 1), "core": core.astype(bool), "arc": arc,
            "dist": dist, "core_px": int(core.sum())}  # fmt: skip


def tool_sprite() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The brush-and-handle cut-out at the frame's scale: bgr, alpha, the tip (x, y).

    Cut from the photograph on green once and kept as ``assets/g221_brush.png`` (BGRA). The
    handle is turned level (it lay a little askew), the sprite is scaled by ``BRUSH_SCALE`` and a
    strip of the handle is repeated behind it so the handle is ``HANDLE_PX`` long. The handle
    runs left from the tip, so the sprite is later turned to point the handle at the pole.
    """
    if not CUTOUT.exists():
        found = restage.cutouts(cv2.imread(str(SHEET)), 5000)
        sprite = max(found, key=lambda c: c["bgr"].shape[1])
        rgba = np.dstack([sprite["bgr"], (sprite["alpha"] * 255).astype(np.uint8)])
        cv2.imwrite(str(CUTOUT), rgba)
    rgba = cv2.imread(str(CUTOUT), cv2.IMREAD_UNCHANGED)
    pad = 40
    rgba = cv2.copyMakeBorder(rgba, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
    bgr, alpha = rgba[..., :3], rgba[..., 3].astype(np.float32) / 255
    # level the handle: its centre line over the columns of the black handle (left third)
    cols = np.arange(pad + 20, pad + int((rgba.shape[1] - 2 * pad) * 0.3))
    middles = [
        (x, np.nonzero(alpha[:, x] > 0.5)[0].mean()) for x in cols if (alpha[:, x] > 0.5).any()
    ]
    slope = float(np.polyfit(*zip(*middles), 1)[0])
    turn = cv2.getRotationMatrix2D(
        (rgba.shape[1] / 2, rgba.shape[0] / 2), np.degrees(np.arctan(slope)), 1.0
    )
    size = (rgba.shape[1], rgba.shape[0])
    bgr = cv2.warpAffine(bgr, turn, size, flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    alpha = np.clip(cv2.warpAffine(alpha, turn, size, flags=cv2.INTER_LINEAR), 0, 1)
    small = (int(bgr.shape[1] * BRUSH_SCALE), int(bgr.shape[0] * BRUSH_SCALE))
    bgr = cv2.resize(bgr, small, interpolation=cv2.INTER_AREA)
    alpha = cv2.resize(alpha, small, interpolation=cv2.INTER_AREA)
    solid = np.nonzero(alpha.max(axis=0) > 0.5)[0]
    tip_x = float(solid.max()) + 0.5
    rows = np.nonzero(alpha[:, int(solid.max()) - 1] > 0.3)[0]
    tip = np.float32([tip_x, rows.mean() + 0.5])
    # lengthen the handle to the left with a strip of its own, from where it is solid
    first = int(solid.min()) + 6
    strip = slice(first, first + 48)
    repeats = int(np.ceil(HANDLE_PX / 48))
    bgr = np.hstack([np.tile(bgr[:, strip], (1, repeats, 1)), bgr[:, first:]])
    alpha = np.hstack([np.tile(alpha[:, strip], (1, repeats)), alpha[:, first:]])
    tip[0] += 48 * repeats - first  # the sprite now starts at column ``first`` of the old one
    return bgr, alpha, tip


def with_tool(canvas: np.ndarray, sprite: tuple, at: tuple[float, float]) -> tuple:
    """The tool with its tip at ``at``, its handle pointing at the pole: (canvas, tool alpha)."""
    bgr, alpha, tip = sprite
    pull = POLE - np.float32(at)
    pull /= np.linalg.norm(pull)
    turn = np.arctan2(-pull[1], -pull[0])  # the sprite's handle points left: (-1, 0) -> pull
    c, s = np.cos(turn), np.sin(turn)
    rotation = np.float32([[c, -s], [s, c]])
    matrix = np.hstack([rotation, (np.float32(at) - rotation @ tip)[:, None]])
    size = (canvas.shape[1], canvas.shape[0])
    laid_bgr = cv2.warpAffine(bgr, matrix, size, flags=cv2.INTER_CUBIC,
                              borderMode=cv2.BORDER_REPLICATE)  # fmt: skip
    laid_alpha = np.clip(cv2.warpAffine(alpha, matrix, size, flags=cv2.INTER_LINEAR), 0, 1)
    canvas = restage.shadow(canvas, laid_alpha, SHADE[0], SHADE[1], SHADE[2])
    return restage.over(canvas, laid_bgr, laid_alpha), laid_alpha


def glide(distance: float, pace: float) -> np.ndarray:
    """Distance covered after each frame of a move: linear ramps up and down, steady between.

    The steady speed is at most ``pace`` px per second (after the last frame is fitted so that the
    move ends exactly on ``distance``); the ramps are ``RAMP`` frames long.
    """
    step = pace / restage.FPS
    for count in range(2, 400):
        speed = np.minimum(1.0, np.minimum(np.arange(1, count + 1), np.arange(count, 0, -1)) / RAMP)
        if step * speed.sum() >= distance:
            return np.cumsum(speed) * (distance / speed.sum())
    raise RuntimeError("move too long")


def write_exact(frames: list[np.ndarray], path: Path) -> None:
    """The composite again, lossless: the reference for taking its still parts back (settling).

    The lossy ``composite.mp4`` flickers by a few grey levels at sharp edges, and the settling
    reads a pixel that changes by more than 14 between two frames as moving; the lossless one
    flags nothing in the slow fade at the end.
    """
    height, width = frames[0].shape[:2]
    command = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
               "-s", f"{width}x{height}", "-r", str(restage.FPS), "-i", "-",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "0", "-pix_fmt", "yuv444p",
               str(path)]  # fmt: skip
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    assert process.stdin is not None
    for frame in frames:
        process.stdin.write(np.ascontiguousarray(frame).tobytes())
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError(f"ffmpeg failed writing {path}")


def build() -> dict:
    """Composite, end frames, report and polish request."""
    first = cv2.imread(str(SOURCE / "natural_first.png"))
    last = cv2.imread(str(SOURCE / "natural_last.png"))
    mark = band(first, last)
    corners, legs, perimeter = mark["corners"], mark["legs"], mark["perimeter"]
    sprite = tool_sprite()
    f32, l32 = first.astype(np.float32), last.astype(np.float32)
    arc = mark["arc"]
    solid = (mark["mask"] > 0.5) & (arc >= 0)  # the band's own pixels, for the share hidden

    path = [corners[0], corners[1], corners[2], corners[3], corners[0]]
    cum = np.cumsum([0.0, *legs])

    def on_square(covered: float) -> np.ndarray:
        """The tip after ``covered`` px of the loop."""
        i = min(int(np.searchsorted(cum, covered, side="right")) - 1, 3)
        return path[i] + (path[i + 1] - path[i]) * ((covered - cum[i]) / legs[i])

    front = 0.0  # arc length of the band painted so far
    tip: np.ndarray | None = None
    frames, track, fronts, hidden, stills, cuts, phases = [], [], [], [], [], [], {}

    def shoot(count: int = 1, fade: float = 0.0) -> None:
        for _ in range(count):
            base = f32 * (1 - fade) + l32 * fade
            if front > 0:
                gate = np.clip((front - arc) / 2.0 + 0.5, 0, 1)
                if front >= perimeter - 0.01:
                    gate = np.ones_like(gate)
                alpha = (mark["mask"] * gate)[..., None]
                base = base * (1 - alpha) + l32 * alpha
            cover = 0.0
            if tip is not None and tip[1] < OFF_FRAME:
                base, tool = with_tool(base, sprite, (float(tip[0]), float(tip[1])))
                done = solid & (arc <= front - FRONT_BACK)
                cover = float((tool[done] > 0.5).mean()) if done.any() else 0.0
            frames.append(np.clip(base + 0.5, 0, 255).astype(np.uint8))
            track.append([round(float(tip[0]), 2), round(float(tip[1]), 2)]
                         if tip is not None else None)  # fmt: skip
            fronts.append(round(front, 2))
            hidden.append(round(cover, 3))

    def move(name: str, here: np.ndarray, there: np.ndarray) -> None:
        nonlocal tip
        distance = float(np.linalg.norm(there - here))
        first_frame = len(frames)
        for covered in glide(distance, PACE[name]):
            tip = here + (there - here) * (covered / distance)
            shoot()
        phases[name] = [first_frame, len(frames) - 1]

    shoot(HOLD0)
    tip = np.float32(START)
    move("enter", tip, corners[0])
    tip = corners[0].copy()
    shoot(CATCH)
    stills.append({"frame": len(frames) - 2, "front": 0.0, "name": "start"})
    first_frame = len(frames)
    for covered in glide(perimeter, PACE["loop"]):
        tip = on_square(float(covered))
        front = float(covered)
        shoot()
    phases["loop"] = [first_frame, len(frames) - 1]
    tip, front = corners[0].copy(), perimeter
    shoot(CATCH)
    stills.append({"frame": len(frames) - 2, "front": perimeter, "name": "end"})
    move("leave", tip, np.float32(EXIT))
    tip = None
    cuts.append(len(frames) + STILL // 2)  # the empty wall after the brush has gone
    stills.append({"frame": cuts[-1], "front": perimeter, "name": "empty"})
    shoot(STILL)
    # a straight ramp, not an eased one: no pixel then changes by more than one step of it between
    # two frames, so the picture counts as still when the composite's still parts are taken back
    for step in range(1, FADE + 1):
        shoot(1, step / FADE)
    frames[0], frames[-1] = first, last
    seconds = len(frames) / restage.FPS
    prompt = (
        "Make Video1 look like real camera footage of the wall in Image1, seen straight on: a "
        "fine paintbrush on a long handle, worked from below the picture, paints a blue band "
        "once round the small painting in the middle, up the left side, along the top, down the "
        "right side and back along the bottom; the band is there only where the brush has "
        "passed. Image1 is the first frame. Keep the brush, its handle and the band exactly "
        "where Video1 has them in every frame: the band lies only where Video1 has it, it is as "
        "wide as Video1 shows, and once painted it never moves or changes. Once the brush has "
        "left the picture it does not come back. The painting, the frames, the shelves and "
        "everything else never move or change."
        + restage.LOCK.replace(", and show no people or hands", "")
    )
    folder = restage.write_design(ITEM, frames, {"prompt": prompt, "references": ["first.png"],
                                                 "duration_s": round(seconds, 3),
                                                 "cuts": cuts})  # fmt: skip
    speeds = {}
    for name, (lo, hi) in phases.items():
        moved = [np.linalg.norm(np.float32(track[k]) - np.float32(track[k - 1]))
                 for k in range(lo, hi + 1) if k > 0 and track[k] and track[k - 1]]  # fmt: skip
        speeds[name] = round(float(max(moved)) * restage.FPS, 1)
    report = {
        "item": ITEM, "frames": len(frames), "fps": restage.FPS,
        "mark": {"kind": "band", "box": mark["box"], "thick": mark["thick"],
                 "corners": [[round(float(v), 2) for v in c] for c in corners],
                 "legs": [round(v, 2) for v in legs], "perimeter": round(perimeter, 2),
                 "core_px": mark["core_px"], "grow": GROW},
        "cuts": cuts, "stills": stills, "phases": phases, "fade_from": len(frames) - FADE,
        "peak_speed_px_s": speeds, "pole": [float(v) for v in POLE],
        "tip": track, "front": fronts, "revealed": [round(v / perimeter, 4) for v in fronts],
        "hidden_share": hidden,
    }  # fmt: skip
    write_exact(frames, folder / "composite.exact.mp4")
    np.savez_compressed(folder / "mark.npz", mask=mark["mask"].astype(np.float16),
                        core=mark["core"], arc=arc, dist=mark["dist"])  # fmt: skip
    (folder / "composite.json").write_text(json.dumps(report))
    return report


if __name__ == "__main__":
    r = build()
    m = r["mark"]
    print(
        r["item"], "frames", r["frames"], "(%.2f s)" % (r["frames"] / r["fps"]), "cuts", r["cuts"]
    )
    print(
        "band box",
        m["box"],
        "thick",
        m["thick"],
        "corners",
        m["corners"],
        "perimeter",
        m["perimeter"],
    )
    print("phases", r["phases"], "peak px/s", r["peak_speed_px_s"])
    print(
        "hidden share max %.3f mean(non-zero) %.3f"
        % (max(r["hidden_share"]), float(np.mean([h for h in r["hidden_share"] if h > 0] or [0])))
    )
