#!/usr/bin/env python3
"""Decode actual complete control streams using the exact Cosmos runtime helper."""

import argparse
import gc
import importlib.metadata
import json
from pathlib import Path


def sample_specs(root: Path) -> list[Path]:
    """Match native inference file selection, excluding macOS metadata sidecars."""
    return sorted(path for path in (root / "specs").glob("*.json") if not path.name.startswith("."))


def run(root: Path, report: Path) -> None:
    """Fail before model allocation if any complete media stream cannot decode."""
    import numpy as np
    import torch
    from cosmos_framework.inference import transfer
    from cosmos_framework.utils.generator.torchcodec_video import (
        decode_frames_nhwc_uint8,
        probe_video,
    )
    from PIL import Image
    from run_cosmos_transfer import install_photo_timing_fix

    install_photo_timing_fix()

    versions = {name: importlib.metadata.version(name) for name in ("torch", "torchcodec")}
    assert versions["torch"] == "2.10.0+cu128", versions
    assert versions["torchcodec"] == "0.10.0", versions
    rows = []
    # macOS transfer metadata (._*.json) is not an experiment specification.
    # Match the non-hidden files selected by the native inference glob.
    specs = sample_specs(root)
    assert len(specs) == 5, f"Expected five specs, found {len(specs)}"
    for path in specs:
        spec = json.loads(path.read_text())
        expected = spec["num_frames"]
        anchor = Path(spec["vision_path"])
        photo = np.asarray(Image.open(anchor).convert("RGB"))
        native_anchor, native_fps, _, _ = transfer.read_and_resize_media(
            anchor,
            resolution=spec["resolution"],
            aspect_ratio=spec["aspect_ratio"],
            max_frames=expected,
        )
        effective_fps = native_fps if native_fps > 0 else float(spec["fps"])
        assert native_anchor.shape[1] == 1 and effective_fps == 24
        assert np.array_equal(native_anchor[:, 0].permute(1, 2, 0).numpy(), photo)
        print("ANCHOR_PASS", spec["name"], "one pixel-identical frame at 24 fps", flush=True)
        for kind, media in (
            ("source", root / "input" / spec["name"] / "source.mp4"),
            ("edge", Path(spec["edge"]["control_path"])),
            ("appearance", Path(spec["blur"]["control_path"])),
        ):
            metadata = probe_video(media, include_dimensions=True)
            assert metadata.num_frames == expected, (media, metadata, expected)
            assert abs(metadata.average_fps - 24) < 1e-6, (media, metadata)
            frames, _ = decode_frames_nhwc_uint8(media, list(range(expected)))
            assert frames.shape == (expected, metadata.height, metadata.width, 3)
            assert str(frames.dtype) == "uint8"
            row = {"family": spec["name"], "stream": kind, "shape": list(frames.shape)}
            rows.append(row)
            print("DECODE_PASS", json.dumps(row), flush=True)
            del frames
            gc.collect()
    result = {
        "status": "PASS",
        "versions": versions,
        "cuda_available": torch.cuda.is_available(),
        "streams": rows,
    }
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, indent=2) + "\n")
    print("COSMOS_MEDIA_PREFLIGHT_PASS", str(report), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    run(args.root, args.report)
