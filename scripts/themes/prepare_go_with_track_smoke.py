#!/usr/bin/env python3
"""Prepare a four-family Go-with-the-Track natural-domain smoke.

The upstream model expects 49-frame videos and dense point correspondences between one
or more reference images and the generated sequence.  VBVR gives us a cleaner source
than an in-the-wild tracker: simple rendered motion plus an item-matched natural first
frame.  This script resamples the source, builds dense 2D tracks with deterministic
optical flow, and writes the exact upstream input schema.

The source VBVR video is never overwritten.  Browser-safe review derivatives and track
visualizations are separate artifacts.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOT = ROOT / "outputs" / "natural-vace-50" / "batch"
DEFAULT_OUTPUT = ROOT / "outputs" / "go-with-track-smoke" / "input"
FRAME_COUNT = 49
MODEL_HEIGHT = 480
MODEL_WIDTH = 832
SQUARE_SIZE = 480
SIDE_PAD = (MODEL_WIDTH - SQUARE_SIZE) // 2


@dataclass(frozen=True)
class SmokeItem:
    """One item-matched natural reference and source-video pair."""

    family: str
    variant: str
    prompt: str


ITEMS = (
    SmokeItem(
        "O-15",
        "air_hockey",
        "A fixed overhead documentary view of a real white air-hockey table with "
        "brushed aluminum rails. A single dark puck travels across the table, making "
        "five clean cushion bounces before stopping. A small orange direction marker "
        "moves with the puck. Stable camera, realistic contact shadow and materials.",
    ),
    SmokeItem(
        "O-24",
        "wood_dominoes",
        "A fixed front-facing documentary view of eight numbered blue wooden dominoes "
        "on a walnut tabletop. The first domino tips and the falling chain propagates "
        "from left to right until it reaches the existing wide gap, where the chain "
        "stops. Exactly eight dominoes, stable camera, realistic wood and contact.",
    ),
    SmokeItem(
        "O-39",
        "corn_maze",
        "A fixed straight-down drone view of a real mature corn maze with compacted "
        "soil corridors. A single green route marker travels through the open corridors "
        "from the green start to the red goal and leaves a subtle visited-route trace. "
        "The maze walls and camera remain completely stationary.",
    ),
    SmokeItem(
        "O-55",
        "stone_sculpture",
        "A photoreal limestone sculpture assembled from exactly eight rigid blocks on "
        "a dark stone plinth. The camera makes a smooth horizontal half-orbit around "
        "the motionless sculpture at constant elevation and distance. The object shape, "
        "block count, lighting, and framing remain coherent throughout the orbit.",
    ),
)


def parse_args() -> argparse.Namespace:
    """Parse command-line options."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def sha256(path: Path) -> str:
    """Return a streaming SHA-256 digest."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_resampled_frames(path: Path) -> list[np.ndarray]:
    """Decode a source video and sample exactly 49 RGB frames over its full duration."""
    capture = cv2.VideoCapture(str(path))
    frames: list[np.ndarray] = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    capture.release()
    if not frames:
        raise ValueError(f"no frames decoded from {path}")
    indices = np.rint(np.linspace(0, len(frames) - 1, FRAME_COUNT)).astype(int)
    return [frames[index] for index in indices]


def model_canvas(frame: np.ndarray) -> np.ndarray:
    """Resize a frame to a central square and edge-pad it to upstream 480P shape."""
    square = cv2.resize(frame, (SQUARE_SIZE, SQUARE_SIZE), interpolation=cv2.INTER_AREA)
    return cv2.copyMakeBorder(
        square,
        0,
        0,
        SIDE_PAD,
        SIDE_PAD,
        borderType=cv2.BORDER_REPLICATE,
    )


def write_h264(path: Path, frames: list[np.ndarray], fps: int = 15) -> None:
    """Encode RGB frames through a temporary MP4V file into browser-safe H.264."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.stem}.mp4v.mp4")
    height, width = frames[0].shape[:2]
    writer = cv2.VideoWriter(str(temporary), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height))
    if not writer.isOpened():
        raise RuntimeError(f"could not open video writer for {temporary}")
    for frame in frames:
        writer.write(cv2.cvtColor(frame, cv2.COLOR_RGB2BGR))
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
            "medium",
            "-crf",
            "14",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(path),
        ],
        check=True,
    )
    temporary.unlink()


def seed_points(frames: list[np.ndarray]) -> np.ndarray:
    """Seed a uniform background grid plus denser points on temporally changing pixels."""
    grid_y, grid_x = np.mgrid[4:MODEL_HEIGHT:8, 4:MODEL_WIDTH:8]
    uniform = np.column_stack((grid_x.ravel(), grid_y.ravel()))

    stack = np.stack(frames, axis=0).astype(np.int16)
    median = np.median(stack, axis=0).astype(np.int16)
    change = np.max(np.abs(stack[0] - median), axis=2).astype(np.uint8)
    change = cv2.GaussianBlur(change, (5, 5), 0)
    change_mask = change > 12
    dense_y, dense_x = np.mgrid[2:MODEL_HEIGHT:4, 2:MODEL_WIDTH:4]
    dense = np.column_stack(
        (dense_x[change_mask[dense_y, dense_x]], dense_y[change_mask[dense_y, dense_x]])
    )

    first_gray = cv2.cvtColor(frames[0], cv2.COLOR_RGB2GRAY)
    edges = cv2.Canny(first_gray, 45, 120) > 0
    edge_y, edge_x = np.mgrid[2:MODEL_HEIGHT:4, 2:MODEL_WIDTH:4]
    edge_points = np.column_stack((edge_x[edges[edge_y, edge_x]], edge_y[edges[edge_y, edge_x]]))

    points = np.unique(np.concatenate((uniform, dense, edge_points), axis=0), axis=0)
    if len(points) > 10_000:
        # Keep the full uniform grid and deterministically subsample only extra points.
        uniform_set = {tuple(point) for point in uniform.tolist()}
        extras = np.array([point for point in points if tuple(point) not in uniform_set])
        keep = 10_000 - len(uniform)
        selection = np.linspace(0, len(extras) - 1, keep, dtype=int)
        points = np.concatenate((uniform, extras[selection]), axis=0)
    return points.astype(np.float32)


def sample_flow(flow: np.ndarray, points: np.ndarray) -> np.ndarray:
    """Bilinearly sample a dense optical-flow field at floating-point coordinates."""
    map_x = points[:, 0].astype(np.float32).reshape(-1, 1)
    map_y = points[:, 1].astype(np.float32).reshape(-1, 1)
    sampled_x = cv2.remap(
        flow[..., 0], map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT
    ).reshape(-1)
    sampled_y = cv2.remap(
        flow[..., 1], map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT
    ).reshape(-1)
    return np.column_stack((sampled_x, sampled_y))


def build_tracks(frames: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """Propagate point seeds through the source with deterministic dense optical flow."""
    points = seed_points(frames)
    count = len(points)
    uvz = np.full((FRAME_COUNT, count, 3), -1.0, dtype=np.float32)
    vis = np.zeros((FRAME_COUNT, count), dtype=bool)
    uvz[0, :, :2] = points
    vis[0] = True

    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    dis.setUseSpatialPropagation(True)
    grays = [cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY) for frame in frames]
    current = points.copy()
    visible = np.ones(count, dtype=bool)
    for frame_index in range(1, FRAME_COUNT):
        flow = dis.calc(grays[frame_index - 1], grays[frame_index], None)
        delta = sample_flow(flow, current)
        # DIS can propagate a small object's motion across a large textureless field.
        # VBVR cameras are static in these four sources, so allow displacement only near
        # pixels that actually changed between the two controlled frames.
        pair_change = cv2.absdiff(grays[frame_index - 1], grays[frame_index]) > 4
        pair_change = cv2.dilate(pair_change.astype(np.uint8), np.ones((13, 13), dtype=np.uint8))
        activity = cv2.remap(
            pair_change,
            current[:, 0].astype(np.float32).reshape(-1, 1),
            current[:, 1].astype(np.float32).reshape(-1, 1),
            cv2.INTER_NEAREST,
            borderMode=cv2.BORDER_CONSTANT,
        ).reshape(-1)
        delta[activity == 0] = 0
        magnitude = np.linalg.norm(delta, axis=1)
        excessive = magnitude > 48
        delta[excessive] *= (48 / magnitude[excessive])[:, None]
        candidate = current + delta
        in_bounds = (
            (candidate[:, 0] >= 1)
            & (candidate[:, 0] < MODEL_WIDTH - 1)
            & (candidate[:, 1] >= 1)
            & (candidate[:, 1] < MODEL_HEIGHT - 1)
        )
        visible &= in_bounds
        current = np.clip(candidate, (1, 1), (MODEL_WIDTH - 2, MODEL_HEIGHT - 2))
        uvz[frame_index, :, :2] = current
        vis[frame_index] = visible
    return uvz, vis


def blue_components(image: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Return left-to-right blue-object bounding boxes for the domino reference mapping."""
    central = image[:, SIDE_PAD : SIDE_PAD + SQUARE_SIZE]
    hsv = cv2.cvtColor(central, cv2.COLOR_RGB2HSV)
    mask = cv2.inRange(hsv, np.array((90, 70, 45)), np.array((130, 255, 255)))
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask)
    boxes = [
        (int(stats[index, 0]) + SIDE_PAD, *map(int, stats[index, 1:4]))
        for index in range(1, count)
        if stats[index, 4] > 80
    ]
    return sorted(boxes, key=lambda box: box[0])


def reference_tracks(
    family: str, source_first: np.ndarray, reference: np.ndarray, uvz: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Map source-frame point identities to their locations in the natural reference."""
    source_points = uvz[0, :, :2]
    mapped = source_points.copy()
    visible = np.ones(len(source_points), dtype=bool)

    if family == "O-24":
        source_boxes = blue_components(source_first)
        reference_boxes = blue_components(reference)
        if len(source_boxes) != 8 or len(reference_boxes) != 8:
            raise ValueError(
                f"O-24 expected eight blue objects, found {len(source_boxes)} source "
                f"and {len(reference_boxes)} reference"
            )
        reference_blue = np.zeros((MODEL_HEIGHT, MODEL_WIDTH), dtype=np.uint8)
        for x, y, width, height in reference_boxes:
            reference_blue[y : y + height, x : x + width] = 1
        for source_box, target_box in zip(source_boxes, reference_boxes):
            sx, sy, sw, sh = source_box
            tx, ty, tw, th = target_box
            member = (
                (source_points[:, 0] >= sx)
                & (source_points[:, 0] < sx + sw)
                & (source_points[:, 1] >= sy)
                & (source_points[:, 1] < sy + sh)
            )
            mapped[member, 0] = tx + (source_points[member, 0] - sx) * tw / max(sw, 1)
            mapped[member, 1] = ty + (source_points[member, 1] - sy) * th / max(sh, 1)
        source_blue_membership = np.zeros(len(source_points), dtype=bool)
        for sx, sy, sw, sh in source_boxes:
            source_blue_membership |= (
                (source_points[:, 0] >= sx)
                & (source_points[:, 0] < sx + sw)
                & (source_points[:, 1] >= sy)
                & (source_points[:, 1] < sy + sh)
            )
        rounded = np.rint(mapped).astype(int)
        rounded[:, 0] = np.clip(rounded[:, 0], 0, MODEL_WIDTH - 1)
        rounded[:, 1] = np.clip(rounded[:, 1], 0, MODEL_HEIGHT - 1)
        conflicts = reference_blue[rounded[:, 1], rounded[:, 0]].astype(bool)
        visible &= source_blue_membership | ~conflicts

    reference_uvz = np.full((1, len(source_points), 3), -1.0, dtype=np.float32)
    reference_uvz[0, :, :2] = mapped
    return reference_uvz, visible[None]


def track_payload(uvz: np.ndarray, vis: np.ndarray) -> dict[str, object]:
    """Build the upstream `.npy` dictionary."""
    return {
        "uvz": uvz.astype(np.float32),
        "vis": vis.astype(bool),
        "F": int(uvz.shape[0]),
        "H": MODEL_HEIGHT,
        "W": MODEL_WIDTH,
    }


def color_for(index: int) -> tuple[int, int, int]:
    """Return a deterministic high-contrast RGB track colour."""
    hue = (index * 0.61803398875) % 1.0
    hsv = np.uint8([[[int(hue * 179), 210, 255]]])
    rgb = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)[0, 0]
    return tuple(map(int, rgb))


def visualize_tracks(
    frames: list[np.ndarray], uvz: np.ndarray, vis: np.ndarray
) -> list[np.ndarray]:
    """Overlay a stable subset of tracks for human preflight."""
    step = max(1, uvz.shape[1] // 600)
    selected = np.arange(0, uvz.shape[1], step)[:600]
    colors = [color_for(int(index)) for index in selected]
    output: list[np.ndarray] = []
    for frame_index, frame in enumerate(frames):
        canvas = frame.copy()
        for color, track_index in zip(colors, selected):
            if not vis[frame_index, track_index]:
                continue
            x, y = np.rint(uvz[frame_index, track_index, :2]).astype(int)
            cv2.circle(canvas, (x, y), 2, color, -1, lineType=cv2.LINE_AA)
        output.append(canvas)
    return output


def visualize_reference(reference: np.ndarray, uvz: np.ndarray, vis: np.ndarray) -> np.ndarray:
    """Overlay reference-correspondence points."""
    canvas = reference.copy()
    step = max(1, uvz.shape[1] // 600)
    selected = np.arange(0, uvz.shape[1], step)[:600]
    for track_index in selected:
        if not vis[0, track_index]:
            continue
        x, y = np.rint(uvz[0, track_index, :2]).astype(int)
        cv2.circle(canvas, (x, y), 2, color_for(int(track_index)), -1, lineType=cv2.LINE_AA)
    return canvas


def main() -> None:
    """Prepare all selected inputs and write a reproducibility manifest."""
    args = parse_args()
    output_root = args.output.resolve()
    output_root.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, object] = {
        "schema_version": 1,
        "method": "Eyeline-Labs/Go-with-the-Track 480P",
        "frame_count": FRAME_COUNT,
        "model_height": MODEL_HEIGHT,
        "model_width": MODEL_WIDTH,
        "items": [],
    }

    for item in ITEMS:
        source_dir = SOURCE_ROOT / item.family / "00" / "variants" / item.variant
        source_video = source_dir / "abstract_ground_truth.mp4"
        browser_video = source_dir / "abstract_ground_truth_browser.mp4"
        reference_path = source_dir / "reference.png"
        for required in (source_video, browser_video, reference_path):
            if not required.is_file():
                raise FileNotFoundError(required)

        item_dir = output_root / f"{item.family}_{item.variant}"
        ref_dir = item_dir / "ref"
        ref_dir.mkdir(parents=True, exist_ok=True)
        source_frames = [model_canvas(frame) for frame in read_resampled_frames(source_video)]
        reference_square = np.array(
            Image.open(reference_path).convert("RGB").resize((SQUARE_SIZE, SQUARE_SIZE))
        )
        reference = model_canvas(reference_square)
        uvz, vis = build_tracks(source_frames)
        ref_uvz, ref_vis = reference_tracks(item.family, source_frames[0], reference, uvz)

        np.save(item_dir / "track.npy", track_payload(uvz, vis), allow_pickle=True)
        np.save(ref_dir / "0.npy", track_payload(ref_uvz, ref_vis), allow_pickle=True)
        Image.fromarray(reference).save(ref_dir / "0.png")
        shutil.copy2(reference_path, item_dir / "reference_source.png")
        shutil.copy2(browser_video, item_dir / "original_vbvr.mp4")
        (item_dir / "stylized_prompt.txt").write_text(item.prompt + "\n")
        write_h264(item_dir / "video.mp4", source_frames)
        write_h264(item_dir / "track_overlay.mp4", visualize_tracks(source_frames, uvz, vis))
        Image.fromarray(visualize_reference(reference, ref_uvz, ref_vis)).save(
            item_dir / "reference_tracks.png"
        )

        displacement = np.linalg.norm(uvz[-1, :, :2] - uvz[0, :, :2], axis=1)
        item_record = {
            "family": item.family,
            "variant": item.variant,
            "directory": item_dir.name,
            "source_video": str(source_video.relative_to(ROOT)),
            "source_sha256": sha256(source_video),
            "reference": str(reference_path.relative_to(ROOT)),
            "reference_sha256": sha256(reference_path),
            "tracks": int(uvz.shape[1]),
            "reference_visible_tracks": int(ref_vis.sum()),
            "last_frame_visible_tracks": int(vis[-1].sum()),
            "median_endpoint_displacement": round(float(np.median(displacement)), 3),
            "max_endpoint_displacement": round(float(np.max(displacement)), 3),
            "prompt": item.prompt,
            "status": "prepared_not_generated",
        }
        manifest["items"].append(item_record)
        print(json.dumps(item_record, indent=2), flush=True)

    (output_root / "smoke_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
