#!/usr/bin/env python3
"""Prepare aligned 81-frame DAR training clips and held-out smoke cases."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

from scripts.dar.controls import load_geometry_frames

TARGET_FRAMES = 81
FPS = 16

FAMILY_VARIANTS: dict[str, tuple[str, ...]] = {
    "O-15": ("billiards_table", "air_hockey_table", "bowling_lane"),
    "O-24": ("wooden_dominoes", "slate_tiles", "brick_row"),
    "O-17": ("ink_rollers", "watercolour_paper", "petri_dish"),
    "O-39": ("corn_maze", "hedge_maze", "hay_bale_maze"),
}

PROMPTS: dict[str, str] = {
    "billiards_table": (
        "Locked overhead camera on a photorealistic billiards table; the same balls follow "
        "the supplied exact trajectories, with stable colours, identities, positions, and count."
    ),
    "air_hockey_table": (
        "Locked overhead camera on a photorealistic air-hockey table; the same pucks follow "
        "the supplied exact trajectories, with stable colours, identities, positions, and count."
    ),
    "bowling_lane": (
        "Locked overhead camera on a photorealistic bumper-bowling lane; the same balls "
        "follow the supplied exact trajectories, with stable colours, identities, positions, "
        "and count."
    ),
    "wooden_dominoes": (
        "Locked camera on a photorealistic row of wooden dominoes; preserve every tile and "
        "reproduce the supplied exact sequential fall without adding, deleting, or warping pieces."
    ),
    "slate_tiles": (
        "Locked camera on a photorealistic row of standing slate tiles; preserve every tile "
        "and reproduce the supplied exact sequential fall without adding, deleting, or warping "
        "pieces."
    ),
    "brick_row": (
        "Locked camera on a photorealistic row of standing bricks; preserve every brick and "
        "reproduce the supplied exact sequential fall without adding, deleting, or warping pieces."
    ),
    "ink_rollers": (
        "Locked overhead camera on photorealistic printing ink merging on paper; reproduce "
        "the supplied exact regions and colour evolution without changing their boundaries "
        "or timing."
    ),
    "watercolour_paper": (
        "Locked overhead camera on photorealistic watercolour pigments merging on textured "
        "paper; reproduce the supplied exact regions and colour evolution without changing "
        "their boundaries or timing."
    ),
    "petri_dish": (
        "Locked overhead camera on photorealistic coloured dyes merging in a glass petri dish; "
        "reproduce the supplied exact regions and colour evolution without changing their "
        "boundaries or timing."
    ),
    "corn_maze": (
        "Locked overhead camera on a photorealistic corn maze; preserve the exact supplied "
        "maze topology and marker trajectory with no camera motion or geometry changes."
    ),
    "hedge_maze": (
        "Locked overhead camera on a photorealistic hedge maze; preserve the exact supplied "
        "maze topology and marker trajectory with no camera motion or geometry changes."
    ),
    "hay_bale_maze": (
        "Locked overhead camera on a photorealistic hay-bale maze; preserve the exact supplied "
        "maze topology and marker trajectory with no camera motion or geometry changes."
    ),
}

# VideoX-Fun CameraCtrl format: first line is a header, followed by
# time fx fy cx cy and a row-major 3x4 camera-to-world transform.
STATIC_CAMERA_ROW = "0 0.532139961 0.946026558 0.5 0.5 0 0 1 0 0 0 0 1 0 0 0 0 1 0"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--train-samples", default="1,2,3,4")
    parser.add_argument("--heldout-sample", type=int, default=0)
    parser.add_argument(
        "--workers",
        type=int,
        default=1,
        help="Number of clips to prepare concurrently (each worker also runs ffmpeg).",
    )
    return parser.parse_args()


def read_video(path: Path) -> list[np.ndarray]:
    reader = cv2.VideoCapture(str(path))
    if not reader.isOpened():
        raise FileNotFoundError(path)
    frames: list[np.ndarray] = []
    while True:
        ok, frame = reader.read()
        if not ok:
            break
        frames.append(frame)
    reader.release()
    if not frames:
        raise ValueError(f"no decoded frames in {path}")
    return frames


def write_video(path: Path, frames: list[np.ndarray]) -> None:
    height, width = frames[0].shape[:2]
    path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{width}x{height}",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "slow",
        "-crf",
        "15",
        "-pix_fmt",
        "yuv420p",
        str(path),
    ]
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    assert process.stdin is not None
    for frame in frames:
        process.stdin.write(np.ascontiguousarray(frame).tobytes())
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError(f"ffmpeg failed for {path}")


def camera_text(frame_count: int) -> str:
    rows = [STATIC_CAMERA_ROW.replace("0 ", f"{index} ", 1) for index in range(frame_count)]
    return "Camera parameters\n" + "\n".join(rows) + "\n"


def prepare_item(source: Path, destination: Path, prompt: str) -> None:
    decoded = read_video(source / "ground_truth.mp4")
    indices = np.linspace(0, len(decoded) - 1, TARGET_FRAMES).round().astype(int)
    selected = [decoded[int(index)] for index in indices]
    if any(frame.shape[:2] != selected[0].shape[:2] for frame in selected):
        raise ValueError(f"variable frame sizes in {source}")
    write_video(destination / "target.mp4", selected)
    cv2.imwrite(str(destination / "reference.png"), selected[0])
    geometry = load_geometry_frames(source / "gbuffer", indices.tolist())
    np.savez_compressed(destination / "geometry.npz", geometry=geometry)
    (destination / "camera.txt").write_text(camera_text(TARGET_FRAMES))
    (destination / "case.json").write_text(json.dumps({"prompt": prompt}, indent=2) + "\n")
    summary = {
        "source": str(source),
        "source_frames": len(decoded),
        "selected_indices": indices.tolist(),
        "target_frames": TARGET_FRAMES,
        "resolution": list(selected[0].shape[1::-1]),
    }
    (destination / "prepare_manifest.json").write_text(json.dumps(summary, indent=2) + "\n")


def prepare_job(job: tuple[Path, Path, str]) -> None:
    """Prepare one clip; kept top-level so it is safe for ProcessPoolExecutor."""
    prepare_item(*job)


def main() -> None:
    args = parse_args()
    train_samples = [int(value) for value in args.train_samples.split(",") if value]
    records: list[dict[str, str]] = []
    cases: list[dict[str, str]] = []
    jobs: list[tuple[Path, Path, str]] = []
    for family, variants in FAMILY_VARIANTS.items():
        for sample in [args.heldout_sample, *train_samples]:
            for variant in variants:
                source = args.render_root / family / f"{sample:02d}" / "variants" / variant
                split = "heldout" if sample == args.heldout_sample else "train"
                destination = args.output_root / split / family / f"{sample:02d}" / variant
                jobs.append((source, destination, PROMPTS[variant]))
                record = {
                    "file_path": str(destination / "target.mp4"),
                    "control_file_path": str(destination / "target.mp4"),
                    "camera_file_path": str(destination / "camera.txt"),
                    "dar_geometry_path": str(destination / "geometry.npz"),
                    "text": PROMPTS[variant],
                    "type": "video",
                }
                if split == "train":
                    records.append(record)
                else:
                    cases.append({"family": family, "variant": variant, "path": str(destination)})
    if args.workers < 1:
        raise ValueError("--workers must be at least 1")
    if args.workers == 1:
        for job in jobs:
            prepare_job(job)
    else:
        # Reading thousands of small AOV files is storage-latency bound.  Independent
        # clip workers overlap that latency and use the CPUs reserved by the K8s job,
        # without changing any selected frame or output ordering.
        with concurrent.futures.ProcessPoolExecutor(max_workers=args.workers) as executor:
            list(executor.map(prepare_job, jobs))
    args.output_root.mkdir(parents=True, exist_ok=True)
    (args.output_root / "train.json").write_text(json.dumps(records, indent=2) + "\n")
    (args.output_root / "cases.json").write_text(json.dumps(cases, indent=2) + "\n")
    print(json.dumps({"train_clips": len(records), "heldout_cases": len(cases)}, indent=2))


if __name__ == "__main__":
    main()
