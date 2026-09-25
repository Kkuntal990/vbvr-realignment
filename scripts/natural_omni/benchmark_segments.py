"""Full-duration two-segment fallback for source clips exceeding Omni's upload limit."""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

from .benchmark_batch import DEFAULT_ROOT
from .benchmark_pipeline import latest, read, sample, snapshot
from .bounded import run as bounded_run
from .client import generate, media, sha256, write_json
from .smoke import probe


def intervals(frames: int, fps: float, maximum_seconds: float = 10) -> list[tuple[int, int]]:
    """Partition all source frames once, on the native clock, into similarly sized clips."""
    if frames <= 0 or fps <= 0:
        raise ValueError("Positive source frame count and FPS required")
    maximum_frames = math.floor(maximum_seconds * fps + 1e-9)
    if maximum_frames < 1:
        raise ValueError("Upload duration cannot hold one source frame")
    count = math.ceil(frames / maximum_frames)
    boundaries = [round(i * frames / count) for i in range(count + 1)]
    result = list(zip(boundaries[:-1], boundaries[1:], strict=True))
    if any((end - start) / fps > maximum_seconds for start, end in result):
        raise ValueError("A frame-rounded segment exceeded the upload limit")
    return result


def prepare(root: Path, family: str, number: str) -> dict:
    _, item = sample(root, family, number)
    source = root / "inputs" / family / number / "padded.mp4"
    if sha256(source) != item["padded_sha256"]:
        raise ValueError("Changed full source")
    path = root / "segments" / family / number / "manifest.json"
    if path.exists():
        result = read(path)
        for chunk in result["chunks"]:
            if sha256(root / chunk["source"]) != chunk["source_sha256"]:
                raise ValueError("Changed source segment")
        return result
    stream = item["stream"]
    chunks = []
    for index, (start, end) in enumerate(intervals(stream["frames"], stream["fps"]), 1):
        directory = path.parent / f"chunk-{index:02d}"
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / "source.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-i",
                str(source),
                "-an",
                "-vf",
                f"trim=start_frame={start}:end_frame={end},setpts=PTS-STARTPTS",
                "-fps_mode",
                "passthrough",
                "-c:v",
                "libx264",
                "-crf",
                "17",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(target),
            ],
            check=True,
        )
        actual = probe(target)
        if actual["frames"] != end - start or abs(actual["fps"] - stream["fps"]) > 0.0001:
            raise ValueError("Segment lost frames or changed speed")
        chunks.append(
            {
                "index": index,
                "source": str(target.relative_to(root)),
                "source_sha256": sha256(target),
                "start_frame": start,
                "end_frame_exclusive": end,
                "offset_s": start / stream["fps"],
                "duration": (end - start) / stream["fps"],
                "stream": actual,
            }
        )
    result = {
        "family": family,
        "sample": number,
        "full_source_sha256": sha256(source),
        "source_frames": stream["frames"],
        "source_duration": stream["duration"],
        "source_frames_dropped": 0,
        "speed_changed": False,
        "method": "Consecutive source edits with appearance continuity; native-clock joins.",
        "chunks": chunks,
    }
    write_json(path, result)
    return result


def worker(root: Path, family: str, number: str, chunk_index: int, attempt: int):
    manifest, _ = sample(root, family, number)
    segmented = prepare(root, family, number)
    chunk = segmented["chunks"][chunk_index - 1]
    plan_dir = latest(root, "plans", family, number)
    plan_file = plan_dir / "reviewed-plan.json"
    plan = read(plan_file if plan_file.exists() else plan_dir / "raw.txt")
    if chunk_index == 1:
        selected = read(root / "selections" / family / f"{number}.json")
        reference = root / selected["image_attempt"] / "reference.png"
        if sha256(reference) != selected["reference_sha256"]:
            raise ValueError("Changed selected reference")
    else:
        previous = root / "segments" / family / number / f"chunk-{chunk_index - 1:02d}"
        completed = [
            p.parent
            for p in sorted(previous.glob("attempt-*/response.json"))
            if read(p).get("status") == "completed"
        ]
        if not completed:
            raise ValueError("Previous segment incomplete")
        previous_dir = completed[-1]
        snapshot(previous_dir / "raw.mp4", previous_dir / "qa")
        reference = previous_dir / "qa/final.png"
    source = root / chunk["source"]
    prompt = (
        "[# Sources <VIDEO_0>@Video1] [# References <IMAGE_REF_0>@Image1]\n"
        f"Convert this complete {chunk['duration']:g}-second source segment into the "
        f"natural scene: {plan['scene']}. {plan['object_mapping']}\n"
        f"This is segment {chunk_index}/{len(segmented['chunks'])} of one continuous "
        f"{segmented['source_duration']:g}-second action, beginning at source time "
        f"{chunk['offset_s']:g}s. Events in the full source: {plan['events']}\n"
        "Reproduce ONLY the events actually visible in this segment, using its local "
        "source clock. Preserve every source frame's object positions, count, dimensions, "
        "movement, occlusion and state. Match the exact opening and ending state of this "
        "source segment; do not restart the overall action or jump to the overall answer. "
        "Use Image1 for natural materials, object appearance and setting continuity. "
        "It is an appearance reference, not an instruction to replace the source geometry. "
        f"Camera requirement: {plan['camera']}. Preserve scene framing and any black bars. "
        "One uninterrupted shot with no extra transitions, fade, narration or music."
    )
    if chunk_index == len(segmented["chunks"]):
        prompt += "\nRequired final state at the end of this last segment: " + plan["final_state"]
    directory = (
        root / "segments" / family / number / f"chunk-{chunk_index:02d}" / f"attempt-{attempt:02d}"
    )
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "prompt.txt").write_text(prompt)
    request = {
        "model": manifest["video_model"],
        "input": [
            {
                "type": "user_input",
                "content": [
                    media(source, "video"),
                    media(reference, "image"),
                    {"type": "text", "text": prompt},
                ],
            }
        ],
        "response_format": {"type": "video", "resolution": "720p", "delivery": "inline"},
        "generation_config": {"video_config": {"task": "edit"}, "seed": manifest["seed"]},
        "store": False,
        "background": False,
    }
    write_json(
        directory / "input-policy.json",
        {
            "source": chunk,
            "reference": str(reference.relative_to(root)),
            "reference_sha256": sha256(reference),
        },
    )
    generate(request, directory, "video", root / "ledger.json", manifest["reservation_ceiling_usd"])
    snapshot(directory / "raw.mp4", directory / "qa")


def run(root: Path, family: str, number: str):
    segmented = prepare(root, family, number)
    selected = []
    for chunk in segmented["chunks"]:
        chunk_root = root / "segments" / family / number / f"chunk-{chunk['index']:02d}"
        completed = [
            p.parent
            for p in sorted(chunk_root.glob("attempt-*/response.json"))
            if read(p).get("status") == "completed"
        ]
        if completed:
            directory = completed[-1]
        else:
            directory = chunk_root / "attempt-01"
            response = directory / "response.json"
            if response.exists():
                raise RuntimeError("Segment outcome needs review before another POST")
            code = bounded_run(
                [
                    sys.executable,
                    "-m",
                    "scripts.natural_omni.benchmark_segments",
                    "worker",
                    "--root",
                    str(root),
                    "--family",
                    family,
                    "--sample",
                    number,
                    "--chunk",
                    str(chunk["index"]),
                ],
                420,
                response,
            )
            if code:
                raise RuntimeError(f"Segment worker failed: {family}/{number}/{chunk['index']}")
        response = read(directory / "response.json")
        video = directory / "raw.mp4"
        if sha256(video) != response["output_sha256"]:
            raise ValueError("Changed segment output")
        selected.append(
            {
                "path": str(video.relative_to(root)),
                "sha256": sha256(video),
                "stream": probe(video),
                "source": chunk,
            }
        )
    dest = root / "videos" / family / number / "attempt-01"
    dest.mkdir(parents=True, exist_ok=True)
    if (dest / "response.json").exists():
        existing = read(dest / "response.json")
        if existing.get("assembly") != "consecutive_segments":
            raise ValueError("Existing video uses a different method")
        return
    concat_file = dest / "concat.txt"
    layouts = {
        tuple(segment["stream"][field] for field in ("width", "height", "fps", "codec"))
        for segment in selected
    }
    if len(layouts) != 1:
        raise ValueError("Provider segments have incompatible video layouts; cannot join unchanged")
    concat_file.write_text("".join(f"file '{root / s['path']}'\n" for s in selected))
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_file),
            "-map",
            "0:v:0",
            "-c",
            "copy",
            "-an",
            "-movflags",
            "+faststart",
            str(dest / "raw.mp4"),
        ],
        check=True,
    )
    verification = snapshot(dest / "raw.mp4", dest / "qa")
    if verification["decoded_frames"] != sum(s["stream"]["frames"] for s in selected):
        raise ValueError("Concatenation changed output frame count")
    write_json(
        dest / "assembly.json",
        {
            **segmented,
            "selected_outputs": selected,
            "output_duration": verification["stream"]["duration"],
            "output_frames": verification["decoded_frames"],
            "output_frames_dropped": 0,
            "output_retimed": False,
            "join_review": "pending; reference continuity does not guarantee a seamless join",
        },
    )
    (dest / "prompt.txt").write_text(
        "\n\n".join((root / s["path"]).with_name("prompt.txt").read_text() for s in selected)
    )
    write_json(
        dest / "response.json",
        {
            "status": "completed",
            "kind": "video",
            "assembly": "consecutive_segments",
            "output_sha256": sha256(dest / "raw.mp4"),
            "output_bytes": (dest / "raw.mp4").stat().st_size,
            "provider_request": False,
            "segments": selected,
        },
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "worker", "run"])
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--family", required=True)
    parser.add_argument("--sample", required=True)
    parser.add_argument("--chunk", type=int, default=1)
    parser.add_argument("--attempt", type=int, default=1)
    args = parser.parse_args()
    if args.command == "worker":
        worker(args.root, args.family, args.sample, args.chunk, args.attempt)
    elif args.command == "run":
        run(args.root, args.family, args.sample)
    else:
        print(json.dumps(prepare(args.root, args.family, args.sample)))


if __name__ == "__main__":
    main()
