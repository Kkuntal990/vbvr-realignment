"""G-189/00004 rebuilt as an exact composite: a spool on a cane lays the perpendicular yarn.

The earlier take brought the yarn in as a short piece that grew to more than twice its length.
Here the length is fixed by construction, from the sample's own two photographs (the workbench
seen from above, with two steel rods and blue bricks between them, without and with a straight
red yarn from the top rod over the centre brick to the bottom rod):

* the yarn is the LAST photograph's own pixels inside the yarn's mask (the red pixels where the
  two photographs differ, grown a few pixels to take the shadow), revealed from the top rod
  downwards as far as the spool has gone, so the visible yarn is exactly the part between the top
  rod and the spool and can never grow, shrink or jump;
* the tool is a photographed spool of red yarn on a long thin cane (cut out from an image-model
  photograph on green, ``assets/g189_spool.png``; the cane is straightened and lengthened so that
  it always reaches below the frame). The cane always points from the spool at one fixed point far
  below and to the right of the frame, so it swings a little as the spool moves, and no hand is
  in the picture. The yarn lies above the spool and the cane below it, so the cane never hides
  yarn that has been laid;
* the spool comes up from the bottom edge beside the yarn's line to the yarn's end on the top
  rod (nothing is visible before that), pauses 3 frames, travels straight down the line at an
  eased steady pace of at most 200 px per second to the yarn's end on the bottom rod, pauses 3
  frames and draws back out of the bottom edge; 0.4 s still at the start and 0.8 s at the end;
* frame 0 is the first photograph; the last frames fade the picture from the first photograph's
  rendering to the last one's, so the last frame is the last photograph, pixel for pixel.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g189_yarn.py
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

ITEM = "G-189/00004"
SOURCE = restage.RUN.parent / "eval500-r12" / "G-189" / "00004" / "design"
SHEET = restage.RUN / "assets" / "g189_spool_a.png"
CUTOUT = restage.RUN / "assets" / "g189_spool.png"
ROI = (slice(285, 485), slice(610, 672))  # rows, columns of the picture that hold the yarn
GROW = 3  # px by which the yarn's red pixels are grown (takes its shadow)
SPOOL_PX = 18.0  # the spool's length across the cane, in the 1280x720 frame
CANE_PX = 1300  # px of cane at least behind the spool (it must reach below the frame)
POLE = np.float32([1200, 2300])  # the fixed point, far below the frame, the cane points at
SHADE = ((5, 4), 2.5, 0.35)  # offset, blur and strength of the tool's shadow
START = (715, 775)  # where the spool starts, below the frame (beside the yarn's line)
EXIT = (700, 800)  # where the spool leaves, below the frame
HOLD0, CATCH, STILL, FADE = 10, 3, 8, 12  # frames: first still, pauses, last still, tone fade
RAMP = 7  # frames of speeding up and slowing down
PACE = {"enter": 280.0, "lay": 190.0, "leave": 280.0}  # px per second at the steadiest
OFF_FRAME = 748  # the spool's centre below this row: the tool is out of the picture


def yarn(first: np.ndarray, last: np.ndarray) -> dict:
    """The yarn: fitted line, ends, soft mask and its core, from where the photographs differ."""
    f = last.astype(np.int16)
    red = (f[..., 2] - f[..., 1] > 60) & (f[..., 2] > 150)
    red &= np.abs(f - first.astype(np.int16)).max(axis=2) > 40
    roi = np.zeros(red.shape, bool)
    roi[ROI] = True
    ys, xs = np.nonzero(red & roi)
    points = np.stack([xs, ys], axis=1).astype(np.float32)
    vx, vy, x0, y0 = cv2.fitLine(points, cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
    direction = np.float32([vx, vy])
    if direction[1] < 0:
        direction = -direction
    centre = np.float32([x0, y0])
    along_px = (points - centre) @ direction
    top = centre + direction * float(along_px.min())  # the yarn's end on the top rod
    bottom = centre + direction * float(along_px.max())  # its end on the bottom rod
    core = np.zeros(red.shape, np.uint8)
    core[points[:, 1].astype(int), points[:, 0].astype(int)] = 1
    core = cv2.morphologyEx(core, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    size = 2 * GROW + 1
    grown = cv2.dilate(core, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size)))
    soft = cv2.GaussianBlur(grown.astype(np.float32), (0, 0), 1.0)
    ys, xs = np.nonzero(grown)
    length = float(np.linalg.norm(bottom - top))
    return {"a": top, "b": bottom, "direction": direction, "length": length,
            "mask": np.clip(soft * 1.6, 0, 1), "core": core.astype(bool),
            "box": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
            "core_px": int(core.sum())}  # fmt: skip


def tool_sprite() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The spool-and-cane cut-out at the frame's scale: bgr, alpha, spool centre (x, y).

    Cut from the photograph on green once and kept as ``assets/g189_spool.png`` (BGRA). The cane
    is turned level (it lay a little askew), the sprite is scaled so that the spool is
    ``SPOOL_PX`` long, and a strip of the cane is repeated behind it so the cane is ``CANE_PX``
    long. The cane runs left from the spool, so the sprite is later turned to point at the pole.
    """
    if not CUTOUT.exists():
        found = restage.cutouts(cv2.imread(str(SHEET)), 20000)
        sprite = max(found, key=lambda c: c["bgr"].shape[1])
        rgba = np.dstack([sprite["bgr"], (sprite["alpha"] * 255).astype(np.uint8)])
        cv2.imwrite(str(CUTOUT), rgba)
    rgba = cv2.imread(str(CUTOUT), cv2.IMREAD_UNCHANGED)
    pad = 40
    rgba = cv2.copyMakeBorder(rgba, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
    bgr, alpha = rgba[..., :3], rgba[..., 3].astype(np.float32) / 255
    b, g, r = (bgr[..., k].astype(np.int16) for k in range(3))
    thread = (r - g > 90) & (r > 150) & (alpha > 0.9)
    ys, xs = np.nonzero(thread)
    # level the cane: its centre line over the columns between the left edge and the spool
    cols = np.arange(int(rgba.shape[1] * 0.06) + pad, int(xs.min() * 0.8))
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
    b, g, r = (bgr[..., k].astype(np.int16) for k in range(3))
    thread = (r - g > 90) & (r > 150) & (alpha > 0.9)
    ys, xs = np.nonzero(thread)
    scale = SPOOL_PX / (
        (ys.max() - ys.min()) * 1.12
    )  # the flanges stand a little beyond the thread
    centre = np.float32([xs.mean(), ys.mean()]) * scale
    small = (int(bgr.shape[1] * scale), int(bgr.shape[0] * scale))
    bgr = cv2.resize(bgr, small, interpolation=cv2.INTER_AREA)
    alpha = cv2.resize(alpha, small, interpolation=cv2.INTER_AREA)
    # lengthen the cane to the left with a strip of its own length, from where it is solid
    first = int(np.nonzero(alpha.max(axis=0) > 0.5)[0].min()) + 6
    strip = slice(first, first + 48)
    repeats = int(np.ceil(CANE_PX / 48))
    bgr = np.hstack([np.tile(bgr[:, strip], (1, repeats, 1)), bgr[:, first:]])
    alpha = np.hstack([np.tile(alpha[:, strip], (1, repeats)), alpha[:, first:]])
    centre[0] += 48 * repeats - first  # the sprite now starts at column ``first`` of the old one
    return bgr, alpha, centre


def with_tool(canvas: np.ndarray, sprite: tuple, at: tuple[float, float]) -> np.ndarray:
    """The tool at ``at`` (the spool's centre), its cane pointing at the pole."""
    bgr, alpha, centre = sprite
    pull = POLE - np.float32(at)
    pull /= np.linalg.norm(pull)
    turn = np.arctan2(-pull[1], -pull[0])  # the sprite's cane points left: (-1, 0) -> pull
    c, s = np.cos(turn), np.sin(turn)
    rotation = np.float32([[c, -s], [s, c]])
    matrix = np.hstack([rotation, (np.float32(at) - rotation @ centre)[:, None]])
    size = (canvas.shape[1], canvas.shape[0])
    laid_bgr = cv2.warpAffine(bgr, matrix, size, flags=cv2.INTER_CUBIC,
                              borderMode=cv2.BORDER_REPLICATE)  # fmt: skip
    laid_alpha = np.clip(cv2.warpAffine(alpha, matrix, size, flags=cv2.INTER_LINEAR), 0, 1)
    canvas = restage.shadow(canvas, laid_alpha, SHADE[0], SHADE[1], SHADE[2])
    return restage.over(canvas, laid_bgr, laid_alpha)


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
    mark = yarn(first, last)
    a, b, direction, length = mark["a"], mark["b"], mark["direction"], mark["length"]
    sprite = tool_sprite()
    f32, l32 = first.astype(np.float32), last.astype(np.float32)
    grid = np.dstack(np.meshgrid(np.arange(1280), np.arange(720))).astype(np.float32)
    rel = grid - a
    along = rel @ direction  # position along the yarn from its end on the top rod
    across = np.abs(rel[..., 0] * direction[1] - rel[..., 1] * direction[0])
    reach = np.clip(along, 0.0, length)  # the grown ends of the mask appear with the ends

    laid = 0.0
    spool: np.ndarray | None = None
    frames, track, lengths, stills, cuts, phases = [], [], [], [], [], {}

    def shoot(count: int = 1, fade: float = 0.0) -> None:
        for _ in range(count):
            base = f32 * (1 - fade) + l32 * fade
            if laid > 0:
                gate = np.clip((laid - reach) / 2.0 + 0.5, 0, 1)
                if laid >= length - 0.01:
                    gate = np.ones_like(gate)
                alpha = (mark["mask"] * gate)[..., None]
                base = base * (1 - alpha) + l32 * alpha
            if spool is not None and spool[1] < OFF_FRAME:
                base = with_tool(base, sprite, (float(spool[0]), float(spool[1])))
            frames.append(np.clip(base + 0.5, 0, 255).astype(np.uint8))
            track.append([round(float(spool[0]), 2), round(float(spool[1]), 2)]
                         if spool is not None else None)  # fmt: skip
            lengths.append(round(laid, 2))

    def move(name: str, here: np.ndarray, there: np.ndarray, lays: bool = False) -> None:
        nonlocal spool, laid
        distance = float(np.linalg.norm(there - here))
        first_frame = len(frames)
        for covered in glide(distance, PACE[name]):
            spool = here + (there - here) * (covered / distance)
            if lays:
                laid = float(covered)
            shoot()
        phases[name] = [first_frame, len(frames) - 1]

    shoot(HOLD0)
    spool = np.float32(START)
    move("enter", spool, a)
    spool = a.copy()
    shoot(CATCH)
    stills.append({"frame": len(frames) - 2, "laid": 0, "name": "top"})
    move("lay", a, b, lays=True)
    spool, laid = b.copy(), length
    shoot(CATCH)
    stills.append({"frame": len(frames) - 2, "laid": length, "name": "bottom"})
    move("leave", b, np.float32(EXIT))
    spool = None
    cuts.append(len(frames) + STILL // 2)  # the empty bench after the tool has gone
    stills.append({"frame": cuts[-1], "laid": length, "name": "empty"})
    shoot(STILL)
    # a straight ramp, not an eased one: no pixel then changes by more than one step of it between
    # two frames, so the picture counts as still when the composite's still parts are taken back
    for step in range(1, FADE + 1):
        shoot(1, step / FADE)
    frames[0], frames[-1] = first, last
    seconds = len(frames) / restage.FPS
    prompt = (
        "Make Video1 look like real camera footage of the workbench in Image1, seen from above: "
        "a small spool of red yarn on the end of a long cane, worked from below the picture, "
        "goes to the top rod and then runs straight down to the bottom rod, leaving the yarn "
        "stretched behind it. Image1 is the first frame. Keep the spool, the cane and the yarn "
        "exactly where Video1 has them in every frame: the yarn lies only where Video1 has it, "
        "it is as long as Video1 shows and no longer, and once laid it never moves. Once the "
        "cane has left the picture it does not come back. The bricks, the rods and everything "
        "else never move or change." + restage.LOCK.replace(", and show no people or hands", "")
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
        "mark": {"kind": "yarn", "box": mark["box"], "a": [round(float(v), 2) for v in a],
                 "b": [round(float(v), 2) for v in b],
                 "direction": [round(float(v), 4) for v in direction],
                 "length": round(length, 2), "core_px": mark["core_px"], "grow": GROW},
        "cuts": cuts, "stills": stills, "phases": phases, "fade_from": len(frames) - FADE,
        "peak_speed_px_s": speeds, "pole": [float(v) for v in POLE], "spool_px": SPOOL_PX,
        "spool": track, "laid": lengths,
        "revealed": [round(v / length, 4) for v in lengths],
    }  # fmt: skip
    write_exact(frames, folder / "composite.exact.mp4")
    np.savez_compressed(folder / "mark.npz", mask=mark["mask"].astype(np.float16),
                        core=mark["core"], along=along.astype(np.float32),
                        across=across.astype(np.float32))  # fmt: skip
    (folder / "composite.json").write_text(json.dumps(report))
    return report


if __name__ == "__main__":
    r = build()
    m = r["mark"]
    print(
        r["item"], "frames", r["frames"], "(%.2f s)" % (r["frames"] / r["fps"]), "cuts", r["cuts"]
    )
    print("yarn from", m["a"], "to", m["b"], "length", m["length"], "core px", m["core_px"])
    print("phases", r["phases"], "peak px/s", r["peak_speed_px_s"])
