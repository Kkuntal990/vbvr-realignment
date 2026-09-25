"""Encode a complete local Blender frame sequence into one review clip."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("render_dir", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    src, out = args.render_dir, args.output_dir
    meta = json.loads((src / "render.json").read_text())
    assert meta["status"] == "frames_complete", meta["status"]
    for frame in range(1, meta["source_frames"] + 1):
        assert (src / "frames" / f"frame_{frame:04d}.png").is_file(), frame
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-framerate",
            str(meta["fps"]),
            "-i",
            str(src / "frames/frame_%04d.png"),
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-preset",
            "medium",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(out / "video.partial.mp4"),
        ],
        check=True,
    )
    (out / "video.partial.mp4").replace(out / "video.mp4")
    shutil.copy2(src / "render.json", out / "render.json")
    for name, frame in [
        ("first", 1),
        ("middle", round(meta["source_frames"] * 0.45)),
        ("last", meta["source_frames"]),
    ]:
        shutil.copy2(src / "frames" / f"frame_{frame:04d}.png", out / f"{name}.png")
    (out / "complete.json").write_text(
        json.dumps(
            {
                "status": "complete",
                "frames": meta["source_frames"],
                "fps": meta["fps"],
                "rendered_locally": True,
            }
        )
    )
    print(out / "video.mp4")


if __name__ == "__main__":
    main()
