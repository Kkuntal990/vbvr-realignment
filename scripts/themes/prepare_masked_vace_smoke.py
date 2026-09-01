#!/usr/bin/env python3
"""Prepare a two-family masked natural-proxy VACE smoke.

The neural model is deliberately not allowed to redraw task-bearing objects or the
static scene.  A deterministic natural-domain proxy supplies the exact motion.  VACE
receives a narrow, per-frame halo around those objects so it may improve contact,
shadow, and seams.  The same halo is retained for a hard post-composite after inference.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE = ROOT / "outputs" / "natural-alt" / "input"
DEFAULT_BASELINE = ROOT / "outputs" / "natural-vace-50" / "batch"
DEFAULT_OUTPUT = ROOT / "outputs" / "masked-vace-smoke"
SEEDS = (20260827,)


@dataclass(frozen=True)
class Item:
    family: str
    variant: str
    native_frames: int
    fps: int
    halo_px: int
    prompt: str


ITEMS = (
    Item(
        family="O-15",
        variant="billiards_table",
        native_frames=80,
        fps=16,
        halo_px=24,
        prompt=(
            "Locked overhead documentary footage of a real square billiards table with "
            "green felt and dark wooden rails. One bright green billiard ball rolls and "
            "rebounds cleanly from the cushions. Real felt, wood, contact shadow, and "
            "stable exposure."
        ),
    ),
    Item(
        family="O-24",
        variant="wood_dominoes",
        native_frames=99,
        fps=15,
        halo_px=18,
        prompt=(
            "Locked front-facing documentary footage of eight numbered blue wooden "
            "dominoes on a walnut table against a plain light-grey wall. The first two "
            "dominoes fall to the right while dominoes three through eight remain "
            "standing. Real wood, contact shadows, and stable exposure."
        ),
    ),
)

NEGATIVE_PROMPT = (
    "animation, illustration, CGI, videogame, toy, synthetic plastic, camera motion, "
    "zoom, crop, flicker, background motion, extra object, duplicated object, missing "
    "object, changed count, changed color, wrong path, wrong endpoint, changed timing, "
    "text corruption, watermark, heavy blur, trajectory line"
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--baseline-root", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_video(path: Path) -> tuple[list[np.ndarray], float]:
    capture = cv2.VideoCapture(str(path))
    fps = float(capture.get(cv2.CAP_PROP_FPS))
    frames: list[np.ndarray] = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    if not frames:
        raise RuntimeError(f"no frames decoded from {path}")
    return frames, fps


def write_h264(path: Path, frames: list[np.ndarray], fps: int, *, crf: int = 10) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    height, width = frames[0].shape[:2]
    temporary = path.with_name(f".{path.stem}.mp4v.mp4")
    writer = cv2.VideoWriter(
        str(temporary), cv2.VideoWriter_fourcc(*"mp4v"), float(fps), (width, height)
    )
    if not writer.isOpened():
        raise RuntimeError(f"could not create {temporary}")
    for frame in frames:
        if frame.shape[:2] != (height, width):
            raise RuntimeError(f"frame shape changed while writing {path}")
        writer.write(frame)
    writer.release()
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(temporary),
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "slow",
            "-crf",
            str(crf),
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(path),
        ],
        check=True,
    )
    temporary.unlink()


def fitted_proxy(frames: list[np.ndarray], native_frames: int) -> list[np.ndarray]:
    """Preserve every proxy frame and extend only the final hold when needed."""
    if len(frames) > native_frames:
        raise RuntimeError(
            f"proxy has {len(frames)} frames but native contract has {native_frames}; "
            "refusing to discard task motion"
        )
    return frames + [frames[-1].copy() for _ in range(native_frames - len(frames))]


def detector_core(frame: np.ndarray, layout: dict[str, Any]) -> np.ndarray:
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    core = np.zeros(frame.shape[:2], dtype=np.uint8)
    for detector in layout["detectors"]:
        for interval in detector["hsv"]:
            lower = np.asarray(interval["hsv_lo"], dtype=np.uint8)
            upper = np.asarray(interval["hsv_hi"], dtype=np.uint8)
            core = cv2.bitwise_or(core, cv2.inRange(hsv, lower, upper))
    core = cv2.morphologyEx(core, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    core = cv2.morphologyEx(core, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(core)
    minimum = min(int(detector["min_area"]) for detector in layout["detectors"])
    cleaned = np.zeros_like(core)
    for index in range(1, count):
        if int(stats[index, cv2.CC_STAT_AREA]) >= max(20, minimum // 8):
            cleaned[labels == index] = 255
    return cleaned


def halo_mask(core: np.ndarray, halo_px: int) -> np.ndarray:
    diameter = halo_px * 2 + 1
    outer = cv2.dilate(
        core,
        cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (diameter, diameter)),
    )
    # Preserve the exact task-bearing object.  VACE may alter only its neighbourhood.
    halo = cv2.bitwise_and(outer, cv2.bitwise_not(core))
    halo = cv2.GaussianBlur(halo, (0, 0), sigmaX=1.2)
    return np.where(halo >= 16, 255, 0).astype(np.uint8)


def padded_count(native_frames: int) -> int:
    return int(math.ceil((native_frames - 1) / 4) * 4 + 1)


def prepare_item(args: argparse.Namespace, item: Item) -> dict[str, Any]:
    source = args.source_root / item.family
    destination = args.output_root / "input" / f"{item.family}_{item.variant}"
    destination.mkdir(parents=True, exist_ok=True)
    proxy_source = source / "controls" / "natural_positive.mp4"
    abstract_source = source / "controls" / "abstract_gt.mp4"
    plate_source = source / "images" / "plate.png"
    layout_source = source / "layout.json"
    baseline_source = (
        args.baseline_root / item.family / "00" / "variants" / item.variant / "vace_a14b.mp4"
    )
    for path in (proxy_source, abstract_source, plate_source, layout_source, baseline_source):
        if not path.is_file():
            raise FileNotFoundError(path)

    proxy_decoded, decoded_fps = read_video(proxy_source)
    if not math.isclose(decoded_fps, item.fps, abs_tol=0.02):
        raise RuntimeError(f"{proxy_source} is {decoded_fps} fps, expected {item.fps}")
    proxy_native = fitted_proxy(proxy_decoded, item.native_frames)
    height, width = proxy_native[0].shape[:2]
    if (width, height) != (832, 480):
        raise RuntimeError(f"{proxy_source} is {width}x{height}, expected 832x480")

    layout = json.loads(layout_source.read_text())
    masks_native: list[np.ndarray] = []
    core_areas: list[int] = []
    mask_areas: list[int] = []
    for frame in proxy_native:
        core = detector_core(frame, layout)
        mask = halo_mask(core, item.halo_px)
        if not np.any(core):
            raise RuntimeError(f"task-bearing object detector failed for {item.family}")
        core_areas.append(int(np.count_nonzero(core)))
        mask_areas.append(int(np.count_nonzero(mask)))
        masks_native.append(cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR))

    model_frames = padded_count(item.native_frames)
    proxy_padded = proxy_native + [
        proxy_native[-1].copy() for _ in range(model_frames - item.native_frames)
    ]
    masks_padded = masks_native + [
        masks_native[-1].copy() for _ in range(model_frames - item.native_frames)
    ]

    write_h264(destination / "proxy_native.mp4", proxy_native, item.fps)
    write_h264(destination / "proxy_padded.mp4", proxy_padded, item.fps)
    write_h264(destination / "mask_padded.mp4", masks_padded, item.fps, crf=0)
    cv2.imwrite(str(destination / "reference.png"), proxy_native[0])
    cv2.imwrite(str(destination / "mask_first.png"), masks_native[0])
    cv2.imwrite(str(destination / "mask_middle.png"), masks_native[item.native_frames // 2])
    cv2.imwrite(str(destination / "mask_final.png"), masks_native[-1])
    shutil.copy2(abstract_source, destination / "original_vbvr.mp4")
    shutil.copy2(baseline_source, destination / "baseline_vace.mp4")
    shutil.copy2(layout_source, destination / "layout.json")
    shutil.copy2(plate_source, destination / "plate.png")
    (destination / "prompt.txt").write_text(item.prompt + "\n")
    (destination / "negative_prompt.txt").write_text(NEGATIVE_PROMPT + "\n")

    record: dict[str, Any] = {
        "family": item.family,
        "variant": item.variant,
        "directory": destination.name,
        "native_frames": item.native_frames,
        "model_frames": model_frames,
        "fps": item.fps,
        "width": width,
        "height": height,
        "halo_px": item.halo_px,
        "proxy_source": str(proxy_source),
        "abstract_source": str(abstract_source),
        "baseline_source": str(baseline_source),
        "proxy_source_sha256": sha256(proxy_source),
        "abstract_source_sha256": sha256(abstract_source),
        "baseline_source_sha256": sha256(baseline_source),
        "proxy_native_sha256": sha256(destination / "proxy_native.mp4"),
        "proxy_padded_sha256": sha256(destination / "proxy_padded.mp4"),
        "mask_padded_sha256": sha256(destination / "mask_padded.mp4"),
        "reference_sha256": sha256(destination / "reference.png"),
        "mask_fraction_min": round(min(mask_areas) / (width * height), 6),
        "mask_fraction_max": round(max(mask_areas) / (width * height), 6),
        "core_area_min": min(core_areas),
        "core_area_max": max(core_areas),
        "prompt": item.prompt,
        "negative_prompt": NEGATIVE_PROMPT,
        "seeds": list(SEEDS),
        "input_gate": "ACCEPT",
        "postprocess": "generated halo over exact natural proxy; all other pixels restored",
    }
    (destination / "spec.json").write_text(json.dumps(record, indent=2) + "\n")
    return record


def main() -> None:
    args = parse_args()
    args.output_root.mkdir(parents=True, exist_ok=True)
    records = [prepare_item(args, item) for item in ITEMS]
    manifest = {
        "schema_version": 1,
        "method": "Wan2.2 VACE-Fun A14B masked natural-proxy refinement",
        "model_id": "alibaba-pai/Wan2.2-VACE-Fun-A14B",
        "official_videox_fun_commit": "6f3fb60dad9b6a60ff6f962e62cffa11cafb084b",
        # Match the accepted natural-vace-50 batch so the smoke compares the
        # refinement method rather than a different denoising budget.
        "steps": 16,
        "cfg_scale": 5.0,
        "vace_context_scale": 1.0,
        "seeds": list(SEEDS),
        "items": records,
    }
    manifest_path = args.output_root / "input" / "manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"prepared {len(records)} families and {len(records) * len(SEEDS)} runs")
    print(manifest_path)


if __name__ == "__main__":
    main()
