#!/usr/bin/env python3
"""Fail closed on the five-family deterministic-plate construction contract."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageStat

ROWS = (
    ("G-12", "allotment_plots"),
    ("O-15", "billiards_table"),
    ("O-17", "watercolour_paper"),
    ("O-18", "aquarium_tank"),
    ("O-39", "corn_maze"),
)


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("outputs/deterministic-plate-smoke"))
    parser.add_argument("--output", type=Path, default=None)
    return parser.parse_args()


def probe(path: Path) -> dict[str, Any]:
    """Read the encoded video contract with ffprobe."""
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,avg_frame_rate,nb_frames",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    stream = json.loads(result.stdout)["streams"][0]
    numerator, denominator = (int(value) for value in stream["avg_frame_rate"].split("/"))
    return {
        "width": int(stream["width"]),
        "height": int(stream["height"]),
        "fps": numerator / denominator,
        "frames": int(stream["nb_frames"]),
    }


def sha256(path: Path) -> str:
    """Hash an artifact for an identity check."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check(name: str, passed: bool, actual: Any, expected: Any) -> dict[str, Any]:
    """Create one serializable check record."""
    return {"name": name, "pass": bool(passed), "actual": actual, "expected": expected}


def timeline_deltas(item: Path) -> list[float]:
    """Measure visible change across the encoded first, middle, and final frames."""
    frames = [
        Image.open(item / name).convert("RGB") for name in ("first.png", "middle.png", "final.png")
    ]
    deltas: list[float] = []
    for first, second in zip(frames, frames[1:]):
        channel_means = ImageStat.Stat(ImageChops.difference(first, second)).mean[:3]
        deltas.append(sum(channel_means) / len(channel_means))
    return deltas


def main() -> None:
    """Gate every family and write a review-oriented summary."""
    args = parse_args()
    families: list[dict[str, Any]] = []
    for family, variant in ROWS:
        item = args.root / family / "00" / "variants" / variant
        layer_manifest_path = item / "layer" / "layer_manifest.json"
        render_manifest_path = item / "render_manifest.json"
        layer = json.loads(layer_manifest_path.read_text())
        render = json.loads(render_manifest_path.read_text())
        composition = json.loads((item / "final.composition.json").read_text())
        video = probe(item / "final.mp4")
        motion_deltas = timeline_deltas(item)
        plate_size = Image.open(item / "natural_plate.png").size
        expected_size = tuple(int(value) for value in render["renderer"]["resolution"])
        expected_frames = int(render["renderer"]["frame_count"])
        expected_fps = float(render["renderer"]["fps"])
        semantic_flags = {
            key: value
            for key, value in render.get("verification", {}).items()
            if isinstance(value, bool)
        }
        checks = [
            check("family", layer.get("family") == family, layer.get("family"), family),
            check("variant", layer.get("variant_id") == variant, layer.get("variant_id"), variant),
            check(
                "task_foreground_scope",
                layer.get("foreground_scope") == "task",
                layer.get("foreground_scope"),
                "task",
            ),
            check(
                "source_identity",
                layer.get("source_metadata_sha256") == render.get("source_metadata_sha256"),
                layer.get("source_metadata_sha256"),
                render.get("source_metadata_sha256"),
            ),
            check("plate_resolution", plate_size == expected_size, plate_size, expected_size),
            check(
                "encoded_resolution",
                (video["width"], video["height"]) == expected_size,
                (video["width"], video["height"]),
                expected_size,
            ),
            check(
                "frame_count",
                video["frames"] == expected_frames,
                video["frames"],
                expected_frames,
            ),
            check("fps", abs(video["fps"] - expected_fps) < 1e-6, video["fps"], expected_fps),
            check(
                "encoded_motion",
                max(motion_deltas) > 0.08,
                [round(value, 4) for value in motion_deltas],
                "at least one timeline delta > 0.08",
            ),
            check(
                "composition_family",
                composition.get("family") == family,
                composition.get("family"),
                family,
            ),
            check(
                "composition_variant",
                composition.get("variant_id") == variant,
                composition.get("variant_id"),
                variant,
            ),
            check(
                "composition_layer_identity",
                composition.get("layer_manifest_sha256") == sha256(layer_manifest_path),
                composition.get("layer_manifest_sha256"),
                sha256(layer_manifest_path),
            ),
            check(
                "composition_render_identity",
                composition.get("render_manifest_sha256") == sha256(render_manifest_path),
                composition.get("render_manifest_sha256"),
                sha256(render_manifest_path),
            ),
            check(
                "analytic_invariants",
                bool(semantic_flags) and all(semantic_flags.values()),
                semantic_flags,
                "all true",
            ),
        ]
        passed = all(item["pass"] for item in checks)
        families.append(
            {
                "family": family,
                "variant": variant,
                "verdict": "REVIEW" if passed else "REJECT",
                "construction_passed": passed,
                "detail": (
                    "Construction contract passed; human realism and artifact review required."
                    if passed
                    else "One or more construction or state invariants failed."
                ),
                "checks": checks,
            }
        )

    report = {
        "schema": "vbvr-deterministic-plate-gate/v1",
        "passed": all(item["construction_passed"] for item in families),
        "policy": "A construction pass advances to human review; it is never an automatic admit.",
        "families": families,
    }
    destination = args.output or args.root / "gate_report.json"
    destination.write_text(json.dumps(report, indent=2) + "\n")
    print(destination)
    if not report["passed"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
