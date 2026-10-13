"""O-34/00004 rebuilt as an exact composite: a spool on a cane lays the string from head to head.

The opening two seconds of the best Omni take were wrong (the string started from head 4 and a
false 4-1-5 line stood for a second). Here the order is fixed by construction, from the sample's
own two photographs (the garden lawn with five numbered stakes, with and without the red string):

* every laid stretch is the LAST photograph's own pixels inside that segment's mask (the thin red
  pixels, grown a few pixels to take the shadow), revealed from the segment's first head towards
  its second as far as the spool has gone, so the visible string between two heads is exactly the
  part between the first head and the spool;
* the tool is a photographed spool of red thread on the end of a bamboo cane (cut out from an
  image-model photograph on green, ``assets/o34_spool.png``). The cane always points from the
  spool at one fixed point far below the frame, so it swings a little as the spool moves, and no
  hand is in the picture;
* the clip stands still for 8 frames after every segment; the cuts for the part-by-part Omni
  polish lie in the middle of those still moments;
* frame 0 is the first photograph; the last frames fade the lawn from the first photograph's
  rendering to the last one's, so the last frame is the last photograph, pixel for pixel.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o34_string.py
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

ITEM = "O-34/00004"
SOURCE = restage.RUN.parent / "eval500-r12" / "O-34" / "00004" / "design"
SHEET = restage.RUN / "assets" / "o34_spool_a.png"
CUTOUT = restage.RUN / "assets" / "o34_spool.png"
# the five heads as read from the photographs (blue discs with a white number), rough pixels
ROUGH = {1: (631, 479), 2: (715, 474), 3: (557, 620), 4: (562, 507), 5: (774, 380)}
ROI = (slice(360, 670), slice(520, 800))  # rows, columns of the lawn that holds the string
SEGMENTS = [(1, 2), (2, 3), (3, 4), (4, 5)]
SPOOL_PX = 26.0  # the spool's length across the cane, in the 1280x720 frame
GROW = 3  # px by which a segment's red pixels are grown (takes the string's shadow)
FRAMES = 8 * restage.FPS
HOLD0, ENTER, CATCH, STILL, LEAVE = 10, 20, 6, 8, 20  # frames
LAY = {1: 14, 2: 24, 3: 16, 4: 28}  # frames the spool takes to lay each segment
START = (640, 782)  # where the spool starts, just below the frame (the cane is below it)
EXIT = (830, 800)  # where the spool leaves the frame
POLE = np.float32([640, 2300])  # the fixed point, far below the frame, the cane points at
SHADE = ((11, 7), 3.5, 0.4)  # offset, blur and strength of the tool's shadow


def heads(first: np.ndarray) -> dict[int, tuple[float, float]]:
    """Centres of the five blue discs of the first photograph, each matched to its number."""
    hsv = cv2.cvtColor(first, cv2.COLOR_BGR2HSV)
    blue = (hsv[..., 0] > 95) & (hsv[..., 0] < 120) & (hsv[..., 1] > 120) & (hsv[..., 2] > 110)
    blue = cv2.morphologyEx(blue.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    count, _, stats, centres = cv2.connectedComponentsWithStats(blue, 8)
    found = [centres[k] for k in range(1, count) if stats[k][4] > 200]
    out = {}
    for number, rough in ROUGH.items():
        near = min(found, key=lambda c: np.hypot(c[0] - rough[0], c[1] - rough[1]))
        out[number] = (float(near[0]), float(near[1]))
    if len(found) != 5 or len({tuple(v) for v in out.values()}) != 5:
        raise RuntimeError(f"{len(found)} blue discs found, expected five")
    return out


def to_line(points: np.ndarray, a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Distance to the infinite line through ``a`` and ``b`` and the position along it."""
    direction = (b - a) / np.linalg.norm(b - a)
    rel = points - a
    along = rel @ direction
    return np.abs(rel[:, 0] * direction[1] - rel[:, 1] * direction[0]), along


def strings(first: np.ndarray, last: np.ndarray, centres: dict[int, tuple[float, float]]) -> list:
    """The four string segments: fitted line, ends and soft mask, from where the photographs differ.

    A pixel is string where the last photograph is strongly red AND differs from the first; it
    belongs to the segment whose head-to-head line is nearest, and each line is then fitted to its
    own pixels twice (the 4-5 string passes behind head 1, so its pixels come in two pieces).
    """
    f = last.astype(np.int16)
    red = (f[..., 2] - f[..., 1] > 60) & (f[..., 2] > 150)
    red &= np.abs(f - first.astype(np.int16)).max(axis=2) > 40
    roi = np.zeros(red.shape, bool)
    roi[ROI] = True
    ys, xs = np.nonzero(red & roi)
    points = np.stack([xs, ys], axis=1).astype(np.float32)
    lines = [(np.float32(centres[i]), np.float32(centres[j])) for i, j in SEGMENTS]
    for sweep in range(3):
        cost = np.stack([to_line(points, a, b)[0] for a, b in lines])
        for k, (a, b) in enumerate(lines):
            _, along = to_line(points, a, b)
            span = np.linalg.norm(b - a)
            cost[k][(along < -5) | (along > span + 5)] = 1e9  # strings end at the stakes
        owner = cost.argmin(axis=0)
        limit = 6.0 if sweep else 30.0
        keep = cost.min(axis=0) < limit
        refit = []
        for k in range(len(lines)):
            mine = points[(owner == k) & keep]
            vx, vy, x0, y0 = cv2.fitLine(mine, cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
            centre = np.float32([x0, y0])
            direction = np.float32([vx, vy])
            a0, b0 = np.float32(centres[SEGMENTS[k][0]]), np.float32(centres[SEGMENTS[k][1]])
            if (b0 - a0) @ direction < 0:
                direction = -direction
            # the fitted line, between the feet of the two heads' centres on it
            refit.append(
                (
                    centre + direction * ((a0 - centre) @ direction),
                    centre + direction * ((b0 - centre) @ direction),
                )
            )
        lines = refit
    found = []
    for k, (i, j) in enumerate(SEGMENTS):
        mine = points[(owner == k) & keep]
        a_line, b_line = lines[k]
        direction = (b_line - a_line) / np.linalg.norm(b_line - a_line)
        _, along_all = to_line(mine, a_line, b_line)
        origin = a_line + direction * float(along_all.min())
        end = a_line + direction * float(along_all.max())
        core = np.zeros(red.shape, np.uint8)
        core[mine[:, 1].astype(int), mine[:, 0].astype(int)] = 1
        core = cv2.morphologyEx(core, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        size = 2 * GROW + 1
        grown = cv2.dilate(core, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size)))
        soft = cv2.GaussianBlur(grown.astype(np.float32), (0, 0), 1.0)
        ys, xs = np.nonzero(grown)
        found.append(
            {"name": f"{i}-{j}", "from": i, "to": j, "a": origin, "b": end,
             "length": float(np.linalg.norm(end - origin)), "mask": np.clip(soft * 1.6, 0, 1),
             "direction": direction,
             "box": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
             "core_px": int(core.sum())}
        )  # fmt: skip
    return found


def tool_sprite() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The spool-and-cane cut-out, shrunk to the frame's scale: bgr, alpha, spool centre (x, y).

    Cut from the photograph on green once and kept as ``assets/o34_spool.png`` (BGRA); the cane
    runs left from the spool, so the sprite is later turned to point the cane at the pole.
    """
    if not CUTOUT.exists():
        found = restage.cutouts(cv2.imread(str(SHEET)), 20000)
        sprite = max(found, key=lambda c: c["bgr"].shape[1])
        rgba = np.dstack([sprite["bgr"], (sprite["alpha"] * 255).astype(np.uint8)])
        cv2.imwrite(str(CUTOUT), rgba)
    rgba = cv2.imread(str(CUTOUT), cv2.IMREAD_UNCHANGED)
    bgr, alpha = rgba[..., :3], rgba[..., 3].astype(np.float32) / 255
    b, g, r = (bgr[..., k].astype(np.int16) for k in range(3))
    thread = (r - g > 90) & (r > 150) & (alpha > 0.9)
    ys, xs = np.nonzero(thread)
    spool_length = float(ys.max() - ys.min())  # the spool's axis is across the cane (vertical)
    scale = SPOOL_PX / (spool_length * 1.12)  # the flanges stand a little beyond the thread
    centre = np.float32([xs.mean(), ys.mean()]) * scale
    size = (int(bgr.shape[1] * scale), int(bgr.shape[0] * scale))
    return (cv2.resize(bgr, size, interpolation=cv2.INTER_AREA),
            cv2.resize(alpha, size, interpolation=cv2.INTER_AREA), centre)  # fmt: skip


def with_tool(canvas: np.ndarray, sprite: tuple, at: tuple[float, float]) -> np.ndarray:
    """The tool at ``at`` (the spool's centre), its cane pointing at the pole; None if off-frame."""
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


def travel(path: list[np.ndarray], count: int) -> list[tuple[np.ndarray, float]]:
    """``count`` positions along a polyline with a smooth start and stop, and the arc length."""
    steps = [np.linalg.norm(path[k + 1] - path[k]) for k in range(len(path) - 1)]
    total = float(sum(steps))
    out = []
    for u in restage.ease(np.arange(1, count + 1) / count):
        s, k = float(u) * total, 0
        while k < len(steps) - 1 and s > steps[k]:
            s -= steps[k]
            k += 1
        t = s / max(steps[k], 1e-6)
        out.append((path[k] + (path[k + 1] - path[k]) * min(t, 1.0), float(u) * total))
    return out


def write_exact(frames: list[np.ndarray], path: Path) -> None:
    """The composite again, lossless: the reference for taking its still parts back (settling).

    The lossy ``composite.mp4`` flickers by a few grey levels at sharp edges, and the settling
    reads a pixel that changes by more than 14 between two frames as moving, which hands a patch
    of Omni's frame (grown by 36 px) back for 10 frames; the lossless one flags nothing in the
    slow fade at the end.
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
    centres = heads(first)
    found = strings(first, last, centres)
    sprite = tool_sprite()
    f32, l32 = first.astype(np.float32), last.astype(np.float32)
    grid = np.dstack(np.meshgrid(np.arange(1280), np.arange(720))).astype(np.float32)
    along = [(grid - s["a"]) @ s["direction"] for s in found]  # position along each segment

    laid = [0.0] * 4
    spool: np.ndarray | None = None
    frames, track, lengths, stills, cuts = [], [], [], [], []

    def shoot(count: int = 1, fade: float = 0.0) -> None:
        for _ in range(count):
            base = f32 * (1 - fade) + l32 * fade
            for k, s in enumerate(found):
                if laid[k] <= 0:
                    continue
                gate = np.clip((laid[k] - along[k]) / 2.0 + 0.5, 0, 1)
                if laid[k] >= s["length"] - 0.01:
                    gate = np.ones_like(gate)
                alpha = (s["mask"] * gate)[..., None]
                base = base * (1 - alpha) + l32 * alpha
            if spool is not None and spool[1] < 760:
                base = with_tool(base, sprite, (float(spool[0]), float(spool[1])))
            frames.append(np.clip(base + 0.5, 0, 255).astype(np.uint8))
            track.append([round(float(spool[0]), 2), round(float(spool[1]), 2)]
                         if spool is not None else None)  # fmt: skip
            lengths.append([round(v, 2) for v in laid])

    shoot(HOLD0)
    spool = np.float32(START)
    for position, _ in travel([spool, found[0]["a"]], ENTER):
        spool = position
        shoot()
    shoot(CATCH)
    for k, s in enumerate(found):
        path = [spool, s["a"], s["b"]]
        hop = float(np.linalg.norm(s["a"] - spool))
        for position, arc in travel(path, LAY[k + 1]):
            spool = position
            laid[k] = float(np.clip(arc - hop, 0, s["length"]))
            shoot()
        spool = np.float32(s["b"])
        laid[k] = s["length"]
        cuts.append(len(frames) + STILL // 2)  # the middle of the still moment after the segment
        stills.append({"frame": cuts[-1], "laid": k + 1})
        shoot(STILL)
    exit_at = np.float32(EXIT)
    for position, _ in travel([spool, exit_at], LEAVE):
        spool = position
        shoot()
    spool = None
    cuts.append(len(frames) + STILL // 2)  # the empty lawn after the cane has gone
    stills.append({"frame": cuts[-1], "laid": len(found)})
    shoot(STILL)
    fade = FRAMES - len(frames)
    if fade < 8:
        raise RuntimeError(f"{len(frames)} frames before the fade, {FRAMES} wanted")
    # a straight ramp, not an eased one: no pixel then changes by more than one step of it between
    # two frames, so the lawn counts as still when the composite's still parts are taken back
    for step in range(1, fade + 1):
        shoot(1, step / fade)
    frames[0], frames[-1] = first, last
    seconds = len(frames) / restage.FPS
    prompt = (
        "Make Video1 look like real camera footage of the garden lawn in Image1, seen from above: "
        "a spool of red string on the end of a long bamboo cane, worked from below the picture, "
        "carries the string from one numbered stake to the next, and the string stays stretched "
        "between the stakes it has passed. Image1 is the first frame. Keep the spool, the cane "
        "and every stretch of string exactly where Video1 has them in every frame: the string "
        "that lies between stakes in the first frame stays there, thin, red and taut, until the "
        "end; string lies only where Video1 has it, a laid stretch never moves, fades or "
        "disappears, and no other line appears. Once the cane has left the picture it does not "
        "come back and the lawn stays empty. The stakes, their numbers, the lawn and everything "
        "around never move or change." + restage.LOCK.replace(", and show no people or hands", "")
    )
    folder = restage.write_design(ITEM, frames, {"prompt": prompt, "references": ["first.png"],
                                                 "duration_s": round(seconds, 3),
                                                 "cuts": cuts})  # fmt: skip
    report = {
        "item": ITEM, "frames": len(frames), "fps": restage.FPS,
        "heads": {str(k): [round(x, 1), round(y, 1)] for k, (x, y) in centres.items()},
        "segments": [{"name": s["name"], "from": s["from"], "to": s["to"],
                      "a": [round(float(v), 1) for v in s["a"]],
                      "b": [round(float(v), 1) for v in s["b"]],
                      "length": round(s["length"], 1), "box": s["box"], "core_px": s["core_px"]}
                     for s in found],
        "cuts": cuts, "stills": stills, "fade_from": len(frames) - fade,
        "pole": [float(v) for v in POLE], "spool_px": SPOOL_PX,
        "spool": track, "laid": lengths,
    }  # fmt: skip
    write_exact(frames, folder / "composite.exact.mp4")
    (folder / "composite.json").write_text(json.dumps(report))
    return report


if __name__ == "__main__":
    r = build()
    print(
        r["item"], "frames", r["frames"], "(%.1f s)" % (r["frames"] / r["fps"]), "cuts", r["cuts"]
    )
    for s in r["segments"]:
        print(
            s["name"], "from", s["a"], "to", s["b"], "length", s["length"], "core px", s["core_px"]
        )
