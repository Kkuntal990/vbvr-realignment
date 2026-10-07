"""Turn a square Blender clip into the 16:9 / 24 fps guide video Omni edits.

Omni's documented sweet spot is 720p, 24 fps, at most 10 s, and its output is 16:9. So the guide
is built in that exact format:

* the 1024x1024 frame is scaled to 720x720 and centred in a 1280x720 canvas; the two 280 px side
  bands are filled with a *static* image (the camera is locked, so a static band is valid for
  every frame): either an outpaint of frame 0 (``band_image``) or, offline, a mirrored and
  blurred edge (``mirror``);
* the clip is retimed to 24 fps by nearest-frame repetition, with a start hold (only when the clip
  is under 3 s) and an end hold (1 s by default; without it the endings drift);
* the exact output-frame -> source-frame map is recorded, so every Omni frame can be traced back
  to the native frame it depicts.
"""

import json
import logging
import math
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path

import cv2
import numpy as np

logger = logging.getLogger(__name__)

OUT_W, OUT_H, OUT_FPS = 1280, 720, 24
MIN_S, MAX_S = 3.0, 10.0
# A native clip longer than MAX_S is refused unless this is above 1: then it is played up to this
# many times faster so the guide lasts MAX_S (the nine bench clips of 10.8-15.2 s, 2026-10-07).
MAX_GUIDE_SPEED = 1.0
FEATHER_PX = 12


@dataclass
class GuideSpec:
    """How a guide was built; saved next to it as ``guide.json``.

    Attributes:
        width: Guide width in px.
        height: Guide height in px.
        fps: Guide frame rate.
        content_box: (x, y, w, h) of the Blender frame inside the guide.
        start_hold_s: Seconds the first frame is held before motion starts.
        end_hold_s: Seconds the last frame is held after motion ends.
        source_fps: Native frame rate.
        source_frames: Native frame count.
        timemap: For each guide frame, the native frame index it shows.
        band: Side-band fill used (``"mirror"`` or ``"image"``).
        native_start: First native frame the guide covers (after head trimming).
        native_end: Last native frame the guide covers (after tail trimming).
    """

    width: int
    height: int
    fps: int
    content_box: tuple[int, int, int, int]
    start_hold_s: float
    end_hold_s: float
    source_fps: float
    source_frames: int
    timemap: list[int]
    band: str
    native_start: int = 0
    native_end: int = -1

    @property
    def duration(self) -> float:
        """Guide duration in seconds."""
        return len(self.timemap) / self.fps

    def to_dict(self) -> dict:
        """JSON-serialisable view."""
        return asdict(self)


def plan_timing(
    frames: int, fps: float, end_hold_s: float = 1.0, max_start_hold_s: float = 0.5
) -> tuple[float, float, list[int]]:
    """Choose holds and the guide-frame -> native-frame map.

    The guide must last between 3 and 10 s. A short clip first gets up to ``max_start_hold_s`` of
    start hold, then a longer end hold. A long clip gives up end hold first.

    Args:
        frames: Native frame count.
        fps: Native frame rate.
        end_hold_s: Preferred end hold.
        max_start_hold_s: Largest start hold a short clip may get.

    Returns:
        (start_hold_s, end_hold_s, timemap).

    Raises:
        ValueError: If the native clip alone is longer than 10 s (it must be segmented).
    """
    native = frames / fps
    if native > MAX_S * MAX_GUIDE_SPEED:
        raise ValueError(f"native clip is {native:.2f} s; clips over {MAX_S:g} s need segmenting")
    if native > MAX_S:  # no holds; the whole clip, evenly faster
        count = int(round(MAX_S * OUT_FPS))
        return 0.0, 0.0, [min(frames - 1, j * frames // count) for j in range(count)]
    start = 0.0
    end = min(end_hold_s, MAX_S - native)
    if native + end < MIN_S:
        start = min(max_start_hold_s, MIN_S - native - end)
        end = MIN_S - native - start
    total = start + native + end
    count = int(math.ceil(total * OUT_FPS - 1e-9))
    timemap = []
    for j in range(count):
        t = j / OUT_FPS - start
        if t < 0:
            timemap.append(0)
        else:
            timemap.append(min(frames - 1, int(math.floor(t * fps + 1e-6))))
    return start, end, timemap


def read_frames(video: Path, side: int | None = None) -> list[np.ndarray]:
    """Decode every frame of a video (BGR), optionally resized to ``side`` x ``side``."""
    capture = cv2.VideoCapture(str(video))
    frames = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        if side is not None:
            frame = cv2.resize(frame, (side, side), interpolation=cv2.INTER_AREA)
        frames.append(frame)
    capture.release()
    if not frames:
        raise RuntimeError(f"no frames decoded from {video}")
    return frames


def native_motion_window(
    frames: list[np.ndarray], diff: float = 8.0, area: float = 0.0005
) -> tuple[int, int] | None:
    """First and last native frame that differ visibly from their predecessor.

    A pixel moves when its grey level changes by more than ``diff``; a frame moves when more than
    ``area`` of its pixels do. Measured on all 500 final clips: 169 have over a second of
    stillness after the last motion (O-24/00000: 4.2 s), and 77 never move at all.
    """
    previous = None
    moving = []
    for index, frame in enumerate(frames):
        small = cv2.resize(frame, (256, 256), interpolation=cv2.INTER_AREA)
        gray = cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), (3, 3), 0)
        gray = gray.astype(np.float32)
        if previous is not None and (np.abs(gray - previous) > diff).mean() > area:
            moving.append(index)
        previous = gray
    return (moving[0], moving[-1]) if moving else None


def content_box() -> tuple[int, int, int, int]:
    """(x, y, w, h) of the square content inside the 16:9 guide."""
    side = OUT_H
    return (OUT_W - side) // 2, 0, side, side


def place_on_canvas(frame: np.ndarray, background: np.ndarray | None = None) -> np.ndarray:
    """Centre a square frame in a 1280x720 canvas, grey bands unless a background is given."""
    x, y, w, h = content_box()
    canvas = np.full((OUT_H, OUT_W, 3), 128, np.uint8) if background is None else background.copy()
    canvas[y : y + h, x : x + w] = cv2.resize(frame, (w, h), interpolation=cv2.INTER_AREA)
    return canvas


def mirror_band(frame: np.ndarray) -> np.ndarray:
    """Offline side fill: mirror the frame's outer columns outward and blur them heavily."""
    x, y, w, h = content_box()
    small = cv2.resize(frame, (w, h), interpolation=cv2.INTER_AREA)
    padded = cv2.copyMakeBorder(small, 0, 0, x, OUT_W - x - w, cv2.BORDER_REFLECT_101)
    blurred = cv2.GaussianBlur(padded, (0, 0), sigmaX=25)
    blurred[y : y + h, x : x + w] = small
    return blurred


def band_mask() -> np.ndarray:
    """Float alpha (H, W, 1): 1 where the Blender content wins, feathered at the two seams."""
    x, _, w, _ = content_box()
    alpha = np.zeros((OUT_H, OUT_W), np.float32)
    alpha[:, x : x + w] = 1.0
    ramp = np.linspace(0.0, 1.0, FEATHER_PX, dtype=np.float32)
    alpha[:, x : x + FEATHER_PX] = ramp
    alpha[:, x + w - FEATHER_PX : x + w] = ramp[::-1]
    return alpha[..., None]


def compose(frame: np.ndarray, band: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    """Blend one square frame into the static band image."""
    content = place_on_canvas(frame, band)
    mixed = alpha * content.astype(np.float32) + (1 - alpha) * band.astype(np.float32)
    return np.clip(mixed + 0.5, 0, 255).astype(np.uint8)


def write_video(frames: list[np.ndarray], path: Path, fps: int = OUT_FPS) -> None:
    """Encode BGR frames to H.264 yuv420p with ffmpeg (visually lossless, CRF 14)."""
    height, width = frames[0].shape[:2]
    path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{width}x{height}", "-r", str(fps), "-i", "-",
        "-c:v", "libx264", "-preset", "slow", "-crf", "14", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(path),
    ]  # fmt: skip
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    assert process.stdin is not None
    for frame in frames:
        process.stdin.write(np.ascontiguousarray(frame).tobytes())
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError(f"ffmpeg failed writing {path}")


def build_guide(
    video: Path,
    fps: float,
    out_dir: Path,
    band_image: Path | None = None,
    end_hold_s: float = 1.0,
    trim: bool = False,
    head_s: float = 0.5,
    tail_s: float = 0.25,
) -> GuideSpec:
    """Build ``guide.mp4``, ``guide_first.png`` and ``guide.json`` in ``out_dir``.

    Args:
        video: Square Blender clip.
        fps: Its native frame rate (the container's rate can be rounded; trust the metadata).
        out_dir: Destination folder.
        band_image: 16:9 image whose side bands fill the canvas (an outpaint of frame 0); the
            mirrored-blur fill is used when None.
        end_hold_s: Preferred end hold.
        trim: Cut the native clip to its motion window, keeping ``head_s`` before the first motion
            and ``tail_s`` after the last. Long still stretches invite Omni to invent events
            (measured 2026-09-25 on O-24: a wobble and a ninth domino, both in the still tail).
        head_s: Stillness kept before the first motion when trimming.
        tail_s: Stillness kept after the last motion when trimming (the end hold follows).

    Returns:
        The saved :class:`GuideSpec`.
    """
    source = read_frames(video, side=OUT_H)
    first, last = 0, len(source) - 1
    if trim:
        window = native_motion_window(source)
        if window is not None:
            first = max(0, window[0] - int(round(head_s * fps)))
            last = min(len(source) - 1, window[1] + int(round(tail_s * fps)))
    start, end, timemap = plan_timing(last - first + 1, fps, end_hold_s=end_hold_s)
    timemap = [first + index for index in timemap]
    if band_image is not None:
        band = cv2.resize(cv2.imread(str(band_image)), (OUT_W, OUT_H), interpolation=cv2.INTER_AREA)
        band_kind = "image"
    else:
        band = mirror_band(source[0])
        band_kind = "mirror"
    alpha = band_mask()
    composed = {index: compose(source[index], band, alpha) for index in sorted(set(timemap))}
    frames = [composed[index] for index in timemap]
    out_dir.mkdir(parents=True, exist_ok=True)
    write_video(frames, out_dir / "guide.mp4")
    cv2.imwrite(str(out_dir / "guide_first.png"), frames[0])
    spec = GuideSpec(
        width=OUT_W,
        height=OUT_H,
        fps=OUT_FPS,
        content_box=content_box(),
        start_hold_s=round(start, 4),
        end_hold_s=round(end, 4),
        source_fps=fps,
        source_frames=len(source),
        timemap=timemap,
        band=band_kind,
        native_start=first,
        native_end=last,
    )
    (out_dir / "guide.json").write_text(json.dumps(spec.to_dict(), indent=1))
    logger.info(
        "guide %s: %.2f s (%d frames), native %d-%d, holds %.2f/%.2f s, band=%s",
        out_dir,
        spec.duration,
        len(timemap),
        first,
        last,
        start,
        end,
        band_kind,
    )
    return spec


def outpaint_canvas(video: Path, path: Path) -> Path:
    """Write the frame-0 canvas (grey side bands) that the image model is asked to outpaint."""
    frame = read_frames(video)[0]
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), place_on_canvas(frame))
    return path
