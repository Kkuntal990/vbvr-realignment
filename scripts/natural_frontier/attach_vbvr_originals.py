#!/usr/bin/env python3
"""Attach parameter-matched original generator clips without altering model inputs."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path


def check_identity(original: dict, supplied: dict) -> None:
    """A familiar filename or family ID alone does not establish sample identity."""
    for key in ("task_id", "generator", "param_hash", "parameters"):
        if key not in original or key not in supplied or original[key] != supplied[key]:
            raise ValueError(f"Original and supplied sample differ at {key}")
    for key in ("seed", "git"):
        if original.get("generation", {}).get(key) != supplied.get("generation", {}).get(key):
            raise ValueError(f"Original and supplied generation differ at {key}")


def digest(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def probe(path: Path) -> dict:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-count_frames",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_name,pix_fmt,width,height,r_frame_rate,nb_read_frames,duration",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)["streams"][0]


def attach(root: Path, supplied_root: Path, originals_root: Path) -> None:
    manifest_path = root / "comparison_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    for item in manifest["items"]:
        family = item["family"]
        original_dir = originals_root / family / "00/abstract"
        supplied_dir = supplied_root / family / "00/variants" / item["variant"]
        original = original_dir / "ground_truth.mp4"
        original_metadata = original_dir / "metadata.json"
        if not original.is_file() or not original_metadata.is_file():
            print("NO_MATCHING_ORIGINAL", family)
            continue
        supplied_metadata = supplied_dir / "metadata.json"
        metadata = json.loads(original_metadata.read_text())
        check_identity(metadata, json.loads(supplied_metadata.read_text()))
        source_info = probe(original)
        source_sha = digest(original)
        destination = root / "input" / family / "original_vbvr.mp4"
        if destination.exists():
            recorded = item.get("original_vbvr", {})
            if recorded.get("source_sha256") != source_sha or recorded.get(
                "browser_sha256"
            ) != digest(destination):
                raise ValueError(
                    f"Refusing to overwrite an unverified existing original: {destination}"
                )
        else:
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-n",
                    "-i",
                    str(original),
                    "-map",
                    "0:v:0",
                    "-an",
                    "-c:v",
                    "libx264",
                    "-crf",
                    "18",
                    "-pix_fmt",
                    "yuv420p",
                    "-movflags",
                    "+faststart",
                    str(destination),
                ],
                check=True,
            )
        browser_info = probe(destination)
        for key in ("width", "height", "r_frame_rate", "nb_read_frames"):
            if browser_info[key] != source_info[key]:
                raise ValueError(f"Browser conversion changed {key}: {family}")
        subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(destination), "-f", "null", "-"], check=True
        )
        item["original_vbvr"] = {
            "file": "original_vbvr.mp4",
            "source_path": str(original),
            "source_sha256": source_sha,
            "browser_sha256": digest(destination),
            "metadata_sha256": digest(original_metadata),
            "task_id": metadata["task_id"],
            "param_hash": metadata["param_hash"],
            "identity_check": "matching task/generator/parameters/seed/git",
            "source_video": source_info,
            "browser_video": browser_info,
            "benchmark_membership": "not established; matched generator smoke sample",
        }
        # Checkpoint after each verified attachment so a later failure is resumable.
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
        print("VERIFIED_ORIGINAL_ATTACHED", family, metadata["param_hash"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--supplied-root", type=Path, required=True)
    parser.add_argument("--originals-root", type=Path, required=True)
    args = parser.parse_args()
    attach(args.root, args.supplied_root, args.originals_root)
