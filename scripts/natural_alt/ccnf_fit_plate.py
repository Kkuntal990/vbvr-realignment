#!/usr/bin/env python3
"""Fit an accepted natural plate to Goal Force's hard-coded 832x480 frame.

Two modes, chosen per item in ``ccnf_items.py``:

* ``crop`` -- width-fit (scale so the plate is 832 wide) then take a 480-row band starting
  at ``crop_y0`` (in scaled-plate pixels).  Used for the 1254x1254 plates; the band is chosen
  so every answer-bearing object stays inside with margin.
* ``pad`` -- height-fit (scale so the plate is 480 high) then extend left/right to 832 with
  ``cv2.BORDER_REPLICATE`` (edge extension, never grey bars).  Used for O-15 so the WHOLE
  square table survives.

The fit is recorded in ``fit.json`` as an exact ``source_to_fitted`` similarity
(``fitted = source * scale + offset``) so that every twin coordinate and tolerance can be
expressed in 832x480 space, and so that a clip rendered in the plate's geometry (Arm C, a
VACE clip generated from the same plate at 512) can be fitted with the same transform.  The
``abstract_to_source`` map is derived from object correspondences by
``ccnf_plate_layout.py``, which fills that field in afterwards.

Outputs per item under ``outputs/natural-alt/input/<fam>/``: ``images/plate.png`` (exactly
832x480 RGB), ``fit.json``, ``abstract/`` (verbatim copy of the twin files) and ``controls/``
(``abstract_gt.mp4`` verbatim; ``natural_positive*.mp4`` fitted when the clip lives in the
plate's geometry, copied otherwise).

Example:
    python scripts/natural_alt/ccnf_fit_plate.py --family O-24 O-15
"""

from __future__ import annotations

import argparse
import json
import logging
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ccnf_items import (  # noqa: E402
    INPUT_ROOT,
    TARGET_HEIGHT,
    TARGET_WIDTH,
    CcnfItem,
    ControlClip,
    selected_items,
)

logger = logging.getLogger(__name__)

IDENTITY_2X3 = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]


@dataclass
class PlateFit:
    """A recorded plate-to-832x480 fit, serialisable as ``fit.json``."""

    family: str
    variant: str
    source_plate: str
    source_size: list[int]
    mode: str
    scale: float
    scaled_size: list[int]
    crop: list[int] | None = None
    pad: list[int] | None = None
    target_size: list[int] = field(default_factory=lambda: [TARGET_WIDTH, TARGET_HEIGHT])
    abstract_to_source: dict[str, Any] | None = None
    abstract_size: list[int] | None = None
    notes: list[str] = field(default_factory=list)

    @property
    def offset(self) -> tuple[float, float]:
        """Translation of ``source_to_fitted`` (``fitted = source * scale + offset``)."""
        if self.mode == "crop":
            assert self.crop is not None
            return (-float(self.crop[0]), -float(self.crop[1]))
        assert self.pad is not None
        return (float(self.pad[0]), float(self.pad[1]))

    def to_dict(self) -> dict[str, Any]:
        ox, oy = self.offset
        data: dict[str, Any] = {
            "family": self.family,
            "variant": self.variant,
            "source_plate": self.source_plate,
            "source_size": list(self.source_size),
            "target_size": list(self.target_size),
            "mode": self.mode,
            "scale": self.scale,
            "scaled_size": list(self.scaled_size),
        }
        if self.crop is not None:
            data["crop"] = list(self.crop)
        if self.pad is not None:
            data["pad"] = list(self.pad)
        data["source_to_fitted"] = {"scale": self.scale, "offset": [ox, oy]}
        data["abstract_to_source"] = self.abstract_to_source
        data["abstract_size"] = list(self.abstract_size) if self.abstract_size else None
        data["notes"] = list(self.notes)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PlateFit:
        return cls(
            family=data["family"],
            variant=data["variant"],
            source_plate=data["source_plate"],
            source_size=list(data["source_size"]),
            mode=data["mode"],
            scale=float(data["scale"]),
            scaled_size=list(data["scaled_size"]),
            crop=list(data["crop"]) if data.get("crop") is not None else None,
            pad=list(data["pad"]) if data.get("pad") is not None else None,
            target_size=list(data.get("target_size", [TARGET_WIDTH, TARGET_HEIGHT])),
            abstract_to_source=data.get("abstract_to_source"),
            abstract_size=list(data["abstract_size"]) if data.get("abstract_size") else None,
            notes=list(data.get("notes", [])),
        )


def compute_fit(
    family: str,
    variant: str,
    source_plate: str,
    source_size: Sequence[int],
    mode: str,
    crop_y0: int | None,
) -> PlateFit:
    """Compute the crop-band or pad fit for a plate of ``source_size`` (W, H)."""
    width, height = int(source_size[0]), int(source_size[1])
    if mode == "crop":
        scale = TARGET_WIDTH / width
        scaled_h = int(round(height * scale))
        if scaled_h < TARGET_HEIGHT:
            raise ValueError(f"{family}: scaled height {scaled_h} < {TARGET_HEIGHT}; use pad")
        if crop_y0 is None:
            crop_y0 = (scaled_h - TARGET_HEIGHT) // 2
        if not 0 <= crop_y0 <= scaled_h - TARGET_HEIGHT:
            raise ValueError(f"{family}: crop_y0 {crop_y0} outside [0, {scaled_h - TARGET_HEIGHT}]")
        return PlateFit(
            family=family,
            variant=variant,
            source_plate=source_plate,
            source_size=[width, height],
            mode="crop",
            scale=scale,
            scaled_size=[TARGET_WIDTH, scaled_h],
            crop=[0, int(crop_y0), TARGET_WIDTH, int(crop_y0) + TARGET_HEIGHT],
        )
    if mode == "pad":
        scale = TARGET_HEIGHT / height
        scaled_w = int(round(width * scale))
        if scaled_w > TARGET_WIDTH:
            raise ValueError(f"{family}: scaled width {scaled_w} > {TARGET_WIDTH}; use crop")
        left = (TARGET_WIDTH - scaled_w) // 2
        right = TARGET_WIDTH - scaled_w - left
        return PlateFit(
            family=family,
            variant=variant,
            source_plate=source_plate,
            source_size=[width, height],
            mode="pad",
            scale=scale,
            scaled_size=[scaled_w, TARGET_HEIGHT],
            pad=[left, 0, right, 0],
        )
    raise ValueError(f"unknown fit mode {mode!r}")


def fit_frame(frame: np.ndarray, fit: PlateFit) -> np.ndarray:
    """Apply ``fit`` to one frame.

    The frame is first resized to ``fit.scaled_size`` regardless of its own resolution, so a
    clip rendered in the plate's geometry at another resolution (e.g. 512x512) receives the
    same crop/pad in fitted pixel space.
    """
    scaled_w, scaled_h = fit.scaled_size
    interpolation = cv2.INTER_AREA if frame.shape[1] > scaled_w else cv2.INTER_CUBIC
    scaled = cv2.resize(frame, (scaled_w, scaled_h), interpolation=interpolation)
    if fit.mode == "crop":
        assert fit.crop is not None
        x0, y0, x1, y1 = fit.crop
        out = scaled[y0:y1, x0:x1]
    else:
        assert fit.pad is not None
        left, top, right, bottom = fit.pad
        out = cv2.copyMakeBorder(scaled, top, bottom, left, right, cv2.BORDER_REPLICATE)
    if out.shape[:2] != (TARGET_HEIGHT, TARGET_WIDTH):
        raise RuntimeError(f"fitted frame is {out.shape[1]}x{out.shape[0]}")
    return np.ascontiguousarray(out)


def source_to_fitted(fit: PlateFit, points: np.ndarray) -> np.ndarray:
    """Map (N, 2) source-plate pixels to fitted pixels."""
    ox, oy = fit.offset
    pts = np.asarray(points, dtype=np.float64).reshape(-1, 2)
    return pts * fit.scale + np.array([ox, oy])


def fitted_to_source(fit: PlateFit, points: np.ndarray) -> np.ndarray:
    """Inverse of :func:`source_to_fitted`."""
    ox, oy = fit.offset
    pts = np.asarray(points, dtype=np.float64).reshape(-1, 2)
    return (pts - np.array([ox, oy])) / fit.scale


def apply_affine(matrix: Sequence[Sequence[float]], points: np.ndarray) -> np.ndarray:
    """Apply a 2x3 affine ``[[a, b, c], [d, e, f]]`` to (N, 2) points."""
    m = np.asarray(matrix, dtype=np.float64).reshape(2, 3)
    pts = np.asarray(points, dtype=np.float64).reshape(-1, 2)
    return pts @ m[:, :2].T + m[:, 2]


def source_to_fitted_matrix(fit: PlateFit) -> list[list[float]]:
    """``source_to_fitted`` as a 2x3 affine."""
    ox, oy = fit.offset
    return [[fit.scale, 0.0, ox], [0.0, fit.scale, oy]]


def compose_affine(
    outer: Sequence[Sequence[float]], inner: Sequence[Sequence[float]]
) -> list[list[float]]:
    """Return ``outer ∘ inner`` as a 2x3 affine."""
    a = np.vstack([np.asarray(outer, dtype=np.float64), [0.0, 0.0, 1.0]])
    b = np.vstack([np.asarray(inner, dtype=np.float64), [0.0, 0.0, 1.0]])
    return (a @ b)[:2].tolist()


def abstract_to_fitted_matrix(fit: PlateFit) -> list[list[float]]:
    """``source_to_fitted ∘ abstract_to_source`` (requires the layout step to have run)."""
    if not fit.abstract_to_source:
        raise ValueError(f"{fit.family}: abstract_to_source not yet derived; run the layout")
    return compose_affine(source_to_fitted_matrix(fit), fit.abstract_to_source["matrix"])


def abstract_to_fitted(fit: PlateFit, points: np.ndarray) -> np.ndarray:
    """Map abstract-twin pixels straight to fitted pixels."""
    return apply_affine(abstract_to_fitted_matrix(fit), points)


def read_frames(path: Path) -> tuple[list[np.ndarray], float]:
    """Decode every frame of a clip (BGR) and return them with the container fps."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise FileNotFoundError(path)
    fps = float(cap.get(cv2.CAP_PROP_FPS)) or 16.0
    frames: list[np.ndarray] = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)
    cap.release()
    if not frames:
        raise RuntimeError(f"no frames decoded from {path}")
    return frames, fps


def write_h264(frames: Sequence[np.ndarray], path: Path, fps: float, crf: int = 12) -> None:
    """Encode BGR frames to H.264 yuv420p via an ffmpeg rawvideo pipe."""
    height, width = frames[0].shape[:2]
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{width}x{height}",
        "-r",
        f"{fps:g}",
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        str(crf),
        "-movflags",
        "+faststart",
        str(path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for frame in frames:
        proc.stdin.write(np.ascontiguousarray(frame).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed writing {path}")


def fit_video(src: Path, dst: Path, fit: PlateFit) -> dict[str, Any]:
    """Fit every frame of ``src`` with ``fit`` and write ``dst`` at the source fps."""
    frames, fps = read_frames(src)
    fitted = [fit_frame(frame, fit) for frame in frames]
    write_h264(fitted, dst, fps)
    return {"source": str(src), "frames": len(fitted), "fps": fps, "fitted": True}


def stage_controls(item: CcnfItem, fit: PlateFit, out_dir: Path) -> list[dict[str, Any]]:
    """Copy the abstract GT verbatim and fit/copy the natural positive-control clips."""
    controls_dir = out_dir / "controls"
    controls_dir.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    gt_src = item.abstract_path("ground_truth")
    gt_dst = controls_dir / "abstract_gt.mp4"
    shutil.copyfile(gt_src, gt_dst)
    records.append(
        {"label": "abstract_gt", "source": str(gt_src), "path": str(gt_dst), "fitted": False}
    )
    clip: ControlClip
    for clip in item.positive_controls:
        if not clip.path.exists():
            logger.warning("%s: control clip missing: %s", item.family, clip.path)
            continue
        dst = controls_dir / f"{clip.label}.mp4"
        if clip.fit:
            info = fit_video(clip.path, dst, fit)
        else:
            shutil.copyfile(clip.path, dst)
            info = {"source": str(clip.path), "fitted": False}
        info.update({"label": clip.label, "path": str(dst), "geometry": clip.geometry})
        records.append(info)
    return records


def stage_abstract(item: CcnfItem, out_dir: Path) -> None:
    """Copy the abstract twin files verbatim into ``abstract/``."""
    abstract_dir = out_dir / "abstract"
    abstract_dir.mkdir(parents=True, exist_ok=True)
    for key in item.abstract_files:
        src = item.abstract_path(key)
        shutil.copyfile(src, abstract_dir / src.name)


def fit_item(item: CcnfItem, input_root: Path) -> PlateFit:
    """Fit one item's plate and stage its twin and control clips."""
    plate = cv2.imread(str(item.plate), cv2.IMREAD_COLOR)
    if plate is None:
        raise FileNotFoundError(item.plate)
    height, width = plate.shape[:2]
    if (width, height) != tuple(item.plate_size):
        raise ValueError(
            f"{item.family}: plate is {width}x{height}, registry says {item.plate_size}"
        )
    fit = compute_fit(
        item.family, item.variant, str(item.plate), (width, height), item.fit_mode, item.crop_y0
    )
    fit.abstract_size = list(item.abstract_size)
    fit.notes.append(
        "crop band chosen so every answer-bearing object stays inside with margin"
        if fit.mode == "crop"
        else "pad mode keeps the whole plate; borders are edge-replicated"
    )
    out_dir = input_root / item.key
    (out_dir / "images").mkdir(parents=True, exist_ok=True)
    fitted = fit_frame(plate, fit)
    cv2.imwrite(str(out_dir / "images" / "plate.png"), fitted)
    stage_abstract(item, out_dir)
    controls = stage_controls(item, fit, out_dir)
    fit.notes.append(f"controls: {[c['label'] for c in controls]}")
    (out_dir / "fit.json").write_text(json.dumps(fit.to_dict(), indent=2))
    (out_dir / "controls" / "controls.json").write_text(json.dumps(controls, indent=2))
    logger.info(
        "%s (%s/%s): mode=%s scale=%.5f crop=%s pad=%s -> %s",
        item.key,
        item.family,
        item.variant,
        fit.mode,
        fit.scale,
        fit.crop,
        fit.pad,
        out_dir / "images" / "plate.png",
    )
    return fit


def load_fit(input_dir: Path) -> PlateFit:
    """Read ``fit.json`` from an item's input directory."""
    return PlateFit.from_dict(json.loads((input_dir / "fit.json").read_text()))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--family", nargs="*", help="registry keys to fit (default: every staging)")
    parser.add_argument("--input-root", type=Path, default=INPUT_ROOT)
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    for item in selected_items(args.family):
        fit_item(item, args.input_root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
