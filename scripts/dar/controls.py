#!/usr/bin/env python3
"""Load and pack DAR's camera-plus-geometry control representation.

The public Wan2.2-Fun camera model supplies six Pluecker values per source frame and
temporally packs four frames into 24 channels.  DAR retains those 24 channels and adds
nine scene-aligned channels at the VAE temporal rate: persistent tracking RGB,
scene-normalized world-position RGB, and normal RGB.
"""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

import cv2
import numpy as np

GEOMETRY_LABELS: tuple[str, ...] = ("tracking", "world_pos", "normal")
CAMERA_CHANNELS = 6
PACK_FACTOR = 4
PACKED_CAMERA_CHANNELS = CAMERA_CHANNELS * PACK_FACTOR
GEOMETRY_CHANNELS = 9
DAR_CHANNELS = PACKED_CAMERA_CHANNELS + GEOMETRY_CHANNELS


def latent_frame_count(source_frames: int) -> int:
    """Return Wan's temporal-latent length for a ``4n+1`` source video."""
    if source_frames < 1 or (source_frames - 1) % PACK_FACTOR:
        raise ValueError(f"DAR expects a 4n+1 timeline, got {source_frames} frames")
    return (source_frames - 1) // PACK_FACTOR + 1


def pack_plucker(plucker: np.ndarray) -> np.ndarray:
    """Pack ``[F,H,W,6]`` Pluecker rays into ``[F_lat,H,W,24]``.

    This is byte-for-byte equivalent to VideoX-Fun's camera-control rearrangement: repeat
    the first frame four times, append frames 1..F-1, then fold each four-frame group into
    channels.
    """
    if plucker.ndim != 4 or plucker.shape[-1] != CAMERA_CHANNELS:
        raise ValueError(f"expected [F,H,W,6], got {plucker.shape}")
    source_frames = int(plucker.shape[0])
    latent_frame_count(source_frames)
    padded = np.concatenate([np.repeat(plucker[0:1], PACK_FACTOR, axis=0), plucker[1:]], axis=0)
    latent_frames = padded.shape[0] // PACK_FACTOR
    return (
        padded.reshape(latent_frames, PACK_FACTOR, *plucker.shape[1:])
        .transpose(0, 2, 3, 1, 4)
        .reshape(latent_frames, plucker.shape[1], plucker.shape[2], PACKED_CAMERA_CHANNELS)
    )


def resample_geometry(geometry: np.ndarray) -> np.ndarray:
    """Resample ``[F,H,W,9]`` geometry onto Wan's temporal latent grid.

    The first source frame owns the first latent.  Subsequent latents align to source
    frames 4, 8, ...; this is the causal anchor schedule of Wan's ``4n+1`` VAE.
    """
    if geometry.ndim != 4 or geometry.shape[-1] != GEOMETRY_CHANNELS:
        raise ValueError(f"expected [F,H,W,9], got {geometry.shape}")
    count = latent_frame_count(int(geometry.shape[0]))
    indices = np.arange(count, dtype=np.int64) * PACK_FACTOR
    return geometry[indices]


def combine_control(plucker: np.ndarray, geometry: np.ndarray) -> np.ndarray:
    """Return DAR's ``[F_lat,H,W,33]`` camera-plus-geometry tensor."""
    if plucker.shape[:3] != geometry.shape[:3]:
        raise ValueError(f"camera/geometry grids differ: {plucker.shape} vs {geometry.shape}")
    control = np.concatenate([pack_plucker(plucker), resample_geometry(geometry)], axis=-1)
    if control.shape[-1] != DAR_CHANNELS:
        raise AssertionError(control.shape)
    return control


def _read_rgb(path: Path) -> np.ndarray:
    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(path)
    return cv2.cvtColor(image, cv2.COLOR_BGR2RGB)


def load_geometry_frames(
    directory: Path, source_indices: Sequence[int] | None = None
) -> np.ndarray:
    """Load renderer AOVs as float32 ``[F,H,W,9]`` in ``[0,1]``."""
    if source_indices is None:
        tracking = sorted(directory.glob("frame_*.tracking.png"))
        source_indices = range(len(tracking))
    frames: list[np.ndarray] = []
    for index in source_indices:
        channels = [
            _read_rgb(directory / f"frame_{int(index):04d}.{label}.png")
            for label in GEOMETRY_LABELS
        ]
        shapes = {channel.shape for channel in channels}
        if len(shapes) != 1:
            raise ValueError(f"unaligned G-buffers at frame {index}: {sorted(shapes)}")
        frames.append(np.concatenate(channels, axis=-1))
    if not frames:
        raise ValueError(f"no DAR G-buffer frames in {directory}")
    return np.stack(frames).astype(np.float32) / 255.0
