#!/usr/bin/env python3
"""Freeze the five-keyframe inputs for the O-15/O-24 VACE interpolation smoke."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Item:
    family: str
    title: str
    source: Path
    source_anchor_indices: tuple[int, ...]
    native_frames: int
    fps: int
    prompt: str


ITEMS = (
    Item(
        family="O-15",
        title="One ball follows the exact VBVR trajectory",
        source=ROOT / "outputs/masked-vace-smoke/input/O-15_billiards_table/original_vbvr.mp4",
        source_anchor_indices=(0, 20, 40, 60, 79),
        native_frames=80,
        fps=16,
        prompt=(
            "Locked overhead documentary footage of one real dark-green carom ball rolling "
            "on a regulation pocketless billiards table with dark green wool felt and walnut "
            "rails. The table and camera remain completely fixed. The same single ball moves "
            "smoothly through the supplied endpoint positions with physically plausible rolling, "
            "contact shadow, and no other objects."
        ),
    ),
    Item(
        family="O-24",
        title="Domino chain stops at the source gap",
        source=ROOT / "outputs/masked-vace-smoke/input/O-24_wood_dominoes/original_vbvr.mp4",
        source_anchor_indices=(0, 25, 49, 74, 98),
        native_frames=99,
        fps=15,
        prompt=(
            "Locked-off realistic product-test footage of eight identical walnut domino blocks "
            "on a matte warm-gray workbench. The first block tips into the second; the first two "
            "fall with rigid-body contact and settle naturally. The gap after the second block is "
            "too large, so blocks three through eight remain upright and completely still. The "
            "camera, surface, lighting, block count, material, and spacing remain fixed."
        ),
    ),
)

NEGATIVE_PROMPT = (
    "animation, illustration, CGI, diagram, toy, miniature, halos, outlines, cut-out edges, "
    "morphing, melting, duplicated objects, missing objects, changed color, changed material, "
    "camera movement, zoom, crop, flicker, motion trail, text, labels, watermark, blur"
)
MODEL_ANCHOR_INDICES = (0, 20, 40, 60, 80)
SEGMENT_FRAMES = 21


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT / "outputs/keyframe-vace-smoke")
    return parser.parse_args()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def video_contract(path: Path) -> dict[str, int | float]:
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise RuntimeError(f"failed to open {path}")
    contract = {
        "frames": int(capture.get(cv2.CAP_PROP_FRAME_COUNT)),
        "fps": float(capture.get(cv2.CAP_PROP_FPS)),
        "width": int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)),
        "height": int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)),
    }
    capture.release()
    return contract


def anchor_background_check(paths: list[Path]) -> dict[str, float | bool]:
    frames = [cv2.imread(str(path), cv2.IMREAD_COLOR) for path in paths]
    if any(frame is None for frame in frames):
        raise RuntimeError("failed to decode one or more natural anchors")
    assert all(frame is not None for frame in frames)
    reference = frames[0].astype(np.int16)
    mean_errors: list[float] = []
    changed_fractions: list[float] = []
    for frame in frames[1:]:
        delta = np.abs(frame.astype(np.int16) - reference)
        mean_errors.append(float(delta.mean()))
        changed_fractions.append(float(np.mean(np.max(delta, axis=2) > 15)))
    # This is only a cheap camera/background drift screen. It intentionally leaves
    # object count and semantic state for the human preflight card.
    passed = max(mean_errors) <= 12.0 and max(changed_fractions) <= 0.15
    return {
        "pass": passed,
        "max_global_mean_abs_error": round(max(mean_errors), 4),
        "max_fraction_changed_over_15": round(max(changed_fractions), 6),
    }


def prepare_item(root: Path, item: Item) -> dict[str, object]:
    destination = root / "input" / item.family
    natural_root = destination / "natural_keyframes"
    anchors = [natural_root / f"anchor_{index}.png" for index in range(5)]
    missing = [path for path in anchors if not path.is_file()]
    if missing:
        raise FileNotFoundError(
            "joint natural keyframe edit must be reviewed and split before preparation: "
            + ", ".join(str(path) for path in missing)
        )
    for path in anchors:
        image = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if image is None or image.shape[:2] != (512, 512):
            raise RuntimeError(f"{path} must be a decodable 512x512 RGB image")

    source_contract = video_contract(item.source)
    if source_contract["frames"] != item.native_frames:
        raise RuntimeError(f"unexpected source length for {item.family}: {source_contract}")
    original = destination / "original_vbvr.mp4"
    shutil.copy2(item.source, original)
    (destination / "prompt.txt").write_text(item.prompt + "\n")
    (destination / "negative_prompt.txt").write_text(NEGATIVE_PROMPT + "\n")
    preflight = anchor_background_check(anchors)
    if not preflight["pass"]:
        raise RuntimeError(f"natural anchor drift preflight failed for {item.family}: {preflight}")

    record: dict[str, object] = {
        "family": item.family,
        "title": item.title,
        "directory": item.family,
        "original_vbvr": str(original),
        "original_sha256": sha256(original),
        "source_contract": source_contract,
        "native_frames": item.native_frames,
        "native_fps": item.fps,
        "source_anchor_indices": list(item.source_anchor_indices),
        "model_anchor_indices": list(MODEL_ANCHOR_INDICES),
        "segment_frames": SEGMENT_FRAMES,
        "natural_anchors": [str(path) for path in anchors],
        "natural_anchor_sha256": [sha256(path) for path in anchors],
        "joint_edit_contact_sheet": str(destination / "natural_keyframes_contact_sheet.png"),
        "anchor_preflight": preflight,
        "human_semantic_review": "REQUIRED_BEFORE_PRODUCTION; smoke may proceed for comparison",
        "prompt": item.prompt,
        "negative_prompt": NEGATIVE_PROMPT,
    }
    (destination / "spec.json").write_text(json.dumps(record, indent=2) + "\n")
    return record


def main() -> None:
    args = parse_args()
    records = [prepare_item(args.root, item) for item in ITEMS]
    manifest = {
        "schema_version": 1,
        "method": "joint five-frame natural edit + four hard-endpoint VACE interpolations",
        "image_stage": (
            "one jointly edited 3x2 contact sheet per family; five 512x512 panels split "
            "without independent re-generation"
        ),
        "video_model_id": "alibaba-pai/Wan2.2-VACE-Fun-A14B",
        "official_videox_fun_commit": "6f3fb60dad9b6a60ff6f962e62cffa11cafb084b",
        "steps": 50,
        "cfg_scale": 5.0,
        "vace_context_scale": 1.0,
        "seed": 20260828,
        "items": records,
    }
    path = args.root / "input" / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(path)


if __name__ == "__main__":
    main()
