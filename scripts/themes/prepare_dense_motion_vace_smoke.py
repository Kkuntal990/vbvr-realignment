#!/usr/bin/env python3
"""Prepare a one-shot VACE composition smoke with dense VBVR motion control.

The rejected keyframe smoke asked VACE to invent four complete intervals from endpoint
images.  This preparation instead converts every source frame into an object-layout
condition and combines that 81-frame condition with one reviewed natural first frame.
No abstract text, arrows, annotations, or background pixels enter the control stream.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
MODEL_FRAMES = 81
MODEL_FPS = 16
CANVAS = 512


@dataclass(frozen=True)
class Item:
    family: str
    title: str
    source: Path
    natural_first: Path
    native_frames: int
    native_fps: int
    prompt: str


ITEMS = (
    Item(
        family="O-15",
        title="Billiards: dense single-ball trajectory",
        source=ROOT / "outputs/keyframe-vace-smoke/input/O-15/original_vbvr.mp4",
        natural_first=ROOT
        / "outputs/keyframe-vace-smoke/input/O-15/natural_keyframes/anchor_0.png",
        native_frames=80,
        native_fps=16,
        prompt=(
            "Locked overhead documentary footage of exactly one real dark-green carom ball "
            "rolling on a regulation pocketless billiards table with dark green wool felt and "
            "walnut rails. Follow the supplied per-frame object layout exactly, including every "
            "turn and the final position. The same ball persists throughout. Fixed camera and "
            "fixed table; realistic rolling, contact shadow, and no other objects."
        ),
    ),
    Item(
        family="O-24",
        title="Dominoes: dense pose and stop-state control",
        source=ROOT / "outputs/keyframe-vace-smoke/input/O-24/original_vbvr.mp4",
        natural_first=ROOT
        / "outputs/keyframe-vace-smoke/input/O-24/natural_keyframes/anchor_0.png",
        native_frames=99,
        native_fps=15,
        prompt=(
            "Locked-off realistic test footage of exactly eight identical walnut domino blocks "
            "on a matte warm-gray workbench. Follow every supplied domino silhouette and pose at "
            "every frame. The first two blocks tip, contact, and settle; the large gap stops the "
            "chain, so blocks three through eight remain upright and still. Preserve the exact "
            "count, spacing, order, material, surface, lighting, and fixed camera."
        ),
    ),
)

NEGATIVE_PROMPT = (
    "animation, illustration, CGI, diagram, toy, miniature, morphing, melting, duplicated "
    "objects, missing objects, extra objects, changed color, changed material, bent dominoes, "
    "floating objects, camera movement, zoom, crop, flicker, motion trail, text, labels, arrows, "
    "watermark, blur, halo, outline in the rendered scene"
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT / "outputs/dense-motion-vace-smoke")
    return parser.parse_args()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_video(path: Path) -> tuple[list[np.ndarray], float]:
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise RuntimeError(f"failed to open {path}")
    fps = float(capture.get(cv2.CAP_PROP_FPS))
    frames: list[np.ndarray] = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    if not frames:
        raise RuntimeError(f"decoded no frames from {path}")
    return frames, fps


def encode_frames(frames: list[np.ndarray], output: Path, fps: int) -> None:
    """Loss-controlled H.264 encoding, portable across the workstation and cluster."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise RuntimeError("ffmpeg is required to prepare the dense controls")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dense-motion-control-") as temporary:
        frame_root = Path(temporary)
        for index, frame in enumerate(frames):
            if not cv2.imwrite(str(frame_root / f"{index:05d}.png"), frame):
                raise RuntimeError("failed to write a temporary control frame")
        subprocess.run(
            [
                ffmpeg,
                "-nostdin",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-framerate",
                str(fps),
                "-i",
                str(frame_root / "%05d.png"),
                "-an",
                "-c:v",
                "libx264",
                "-preset",
                "slow",
                "-crf",
                "12",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(output),
            ],
            check=True,
        )


def temporal_indices(source_length: int, target_length: int = MODEL_FRAMES) -> np.ndarray:
    """Sample the complete source duration, retaining both exact endpoints."""
    return np.rint(np.linspace(0, source_length - 1, target_length)).astype(np.int32)


def green_ball_mask(frame: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, (35, 80, 20), (95, 255, 255))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    choices = [index for index in range(1, count) if stats[index, cv2.CC_STAT_AREA] >= 500]
    if not choices:
        raise RuntimeError("O-15 green ball was not found")
    chosen = max(choices, key=lambda index: int(stats[index, cv2.CC_STAT_AREA]))
    return np.where(labels == chosen, 255, 0).astype(np.uint8)


def domino_mask(frame: np.ndarray) -> np.ndarray:
    """Keep only the saturated red/blue task blocks, excluding all annotations."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    # The task fills are bright cyan-blue and bright red. The long floor line is
    # darker brown (H~=15, V~=135), so both hue and value are needed to exclude it.
    blue = cv2.inRange(hsv, (90, 90, 130), (120, 255, 255))
    red_a = cv2.inRange(hsv, (0, 90, 170), (10, 255, 255))
    red_b = cv2.inRange(hsv, (175, 90, 170), (179, 255, 255))
    raw = cv2.bitwise_or(blue, cv2.bitwise_or(red_a, red_b))
    raw[:240] = 0
    raw[338:] = 0
    count, labels, stats, _ = cv2.connectedComponentsWithStats(raw)
    result = np.zeros_like(raw)
    for index in range(1, count):
        area = int(stats[index, cv2.CC_STAT_AREA])
        width = int(stats[index, cv2.CC_STAT_WIDTH])
        height = int(stats[index, cv2.CC_STAT_HEIGHT])
        # Real task blocks are long components. This rejects red captions and the
        # green stop annotation without depending on their wording or location.
        if area >= 90 and max(width, height) >= 18:
            result[labels == index] = 255
    return cv2.morphologyEx(result, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))


def place_mask(mask: np.ndarray, family: str) -> np.ndarray:
    if family == "O-15":
        return cv2.resize(mask, (CANVAS, CANVAS), interpolation=cv2.INTER_NEAREST)
    if family == "O-24":
        # The reviewed natural plate maps the 800x400 VBVR stage to the lower half
        # of a square image: 0.64 spatial scale and 128 px vertical letterbox.
        scaled = cv2.resize(mask, (CANVAS, 256), interpolation=cv2.INTER_NEAREST)
        placed = np.zeros((CANVAS, CANVAS), dtype=np.uint8)
        placed[128:384] = scaled
        return placed
    raise KeyError(family)


def layout_frame(mask: np.ndarray) -> np.ndarray:
    """Match VACE LayoutTrackAnnotator: black contours on a white canvas."""
    canvas = np.full((CANVAS, CANVAS, 3), 255, dtype=np.uint8)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(canvas, contours, -1, (0, 0, 0), thickness=3, lineType=cv2.LINE_AA)
    return canvas


def canny_frame(mask: np.ndarray) -> np.ndarray:
    """Also freeze the inverse convention used by Wan-Fun generic controls."""
    canvas = np.zeros((CANVAS, CANVAS, 3), dtype=np.uint8)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(canvas, contours, -1, (255, 255, 255), thickness=2, lineType=cv2.LINE_AA)
    return canvas


def count_components(mask: np.ndarray) -> int:
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask)
    return sum(int(stats[index, cv2.CC_STAT_AREA]) >= 40 for index in range(1, count))


def prepare_item(root: Path, item: Item) -> dict[str, object]:
    frames, fps = read_video(item.source)
    if len(frames) != item.native_frames or abs(fps - item.native_fps) > 0.05:
        raise RuntimeError(
            f"unexpected source contract for {item.family}: {len(frames)} frames at {fps} fps"
        )
    first = cv2.imread(str(item.natural_first), cv2.IMREAD_COLOR)
    if first is None or first.shape[:2] != (CANVAS, CANVAS):
        raise RuntimeError(f"invalid natural first frame: {item.natural_first}")

    indices = temporal_indices(len(frames))
    masks: list[np.ndarray] = []
    for index in indices:
        source_mask = (
            green_ball_mask(frames[int(index)])
            if item.family == "O-15"
            else domino_mask(frames[int(index)])
        )
        masks.append(place_mask(source_mask, item.family))

    if item.family == "O-15" and any(count_components(mask) != 1 for mask in masks):
        raise RuntimeError("O-15 control must contain exactly one object in every frame")
    # The two falling blocks touch in the source and legitimately form one connected
    # silhouette. Seven or eight components therefore both encode eight blocks; a
    # ninth component would mean an annotation leaked into the control.
    if item.family == "O-24" and any(not 7 <= count_components(mask) <= 8 for mask in masks):
        counts = [count_components(mask) for mask in masks]
        raise RuntimeError(f"O-24 control object count changed: {counts}")

    destination = root / "input" / item.family
    destination.mkdir(parents=True, exist_ok=True)
    original = destination / "original_vbvr.mp4"
    start = destination / "natural_start.png"
    shutil.copy2(item.source, original)
    shutil.copy2(item.natural_first, start)
    source_81 = [cv2.resize(frames[int(index)], (CANVAS, CANVAS)) for index in indices]
    layout = [layout_frame(mask) for mask in masks]
    canny = [canny_frame(mask) for mask in masks]
    encode_frames(source_81, destination / "source_resampled_81.mp4", MODEL_FPS)
    encode_frames(layout, destination / "layout_control_81.mp4", MODEL_FPS)
    encode_frames(canny, destination / "canny_control_81.mp4", MODEL_FPS)
    cv2.imwrite(str(destination / "control_mask_first.png"), masks[0])
    (destination / "prompt.txt").write_text(item.prompt + "\n")
    (destination / "negative_prompt.txt").write_text(NEGATIVE_PROMPT + "\n")

    return {
        "family": item.family,
        "title": item.title,
        "directory": item.family,
        "native_frames": item.native_frames,
        "native_fps": item.native_fps,
        "model_frames": MODEL_FRAMES,
        "model_fps": MODEL_FPS,
        "source_indices": indices.tolist(),
        "original_sha256": sha256(original),
        "natural_start_sha256": sha256(start),
        "layout_control_sha256": sha256(destination / "layout_control_81.mp4"),
        "control_representation": "VACE layout-track: white canvas, black object contours",
        "object_count_per_frame": 1 if item.family == "O-15" else 8,
        "prompt": item.prompt,
        "negative_prompt": NEGATIVE_PROMPT,
        "excluded_inputs": [
            "abstract background",
            "abstract text and labels",
            "arrows and answer annotations",
            "unverified intermediate natural keyframes",
        ],
    }


def main() -> None:
    args = parse_args()
    args.root.mkdir(parents=True, exist_ok=True)
    items = [prepare_item(args.root, item) for item in ITEMS]
    manifest = {
        "schema_version": 1,
        "status": "prepared_not_generated",
        "method": "single continuous VACE Frame-R2V + dense Layout-V2V composition",
        "rejected_method": "four endpoint-only VACE interpolations stitched together",
        "video_model_id": "alibaba-pai/Wan2.2-VACE-Fun-A14B",
        "official_videox_fun_commit": "6f3fb60dad9b6a60ff6f962e62cffa11cafb084b",
        "steps": 50,
        "cfg_scale": 5.0,
        "vace_context_scale": 1.0,
        "seed": 20260828,
        "items": items,
    }
    path = args.root / "input" / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(path)


if __name__ == "__main__":
    main()
