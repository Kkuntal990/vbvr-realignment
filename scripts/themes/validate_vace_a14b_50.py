#!/usr/bin/env python3
"""Validate the technical contract for the 10 x 5 VACE A14B batch."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path


def probe(path: Path) -> dict[str, str]:
    """Return the first video stream reported by ffprobe."""
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-count_frames",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_name,width,height,pix_fmt,avg_frame_rate,nb_read_frames",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)["streams"][0]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "root",
        nargs="?",
        type=Path,
        default=Path("outputs/natural-vace-50/batch"),
    )
    parser.add_argument("--allow-incomplete", action="store_true")
    args = parser.parse_args()

    manifest = json.loads((args.root / "smoke_manifest.json").read_text())
    failures: list[dict[str, object]] = []
    passed = 0
    missing = 0
    for item in manifest["items"]:
        variant = args.root / item["family"] / "00" / "variants" / item["variant_id"]
        video = variant / "vace_a14b.mp4"
        label = f'{item["family"]}/{item["variant_id"]}'
        if not video.is_file():
            missing += 1
            if not args.allow_incomplete:
                failures.append({"item": label, "error": "missing video"})
            continue
        try:
            stream = probe(video)
        except (subprocess.CalledProcessError, KeyError, json.JSONDecodeError) as exc:
            failures.append({"item": label, "error": f"ffprobe failed: {exc}"})
            continue
        expected = {
            "codec_name": "h264",
            "width": 512,
            "height": 512,
            "pix_fmt": "yuv420p",
            "avg_frame_rate": "16/1",
            "nb_read_frames": str(item["native_frames"]),
        }
        mismatches = {
            key: {"expected": value, "actual": stream.get(key)}
            for key, value in expected.items()
            if stream.get(key) != value
        }
        if mismatches:
            failures.append({"item": label, "mismatches": mismatches})
            continue
        passed += 1

    result = {
        "expected": len(manifest["items"]),
        "passed": passed,
        "missing": missing,
        "failed": len(failures),
        "failures": failures,
    }
    (args.root / "technical_validation.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
