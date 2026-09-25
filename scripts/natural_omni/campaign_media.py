"""Five-seed video jobs, including complete-source segmented edits."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from .benchmark_pipeline import latest, read, sample, snapshot
from .benchmark_pipeline import worker as pipeline_worker
from .benchmark_segments import prepare as prepare_segments
from .bounded import run as bounded_run
from .campaign_data import DEFAULT_ROOT
from .client import generate, media, sha256, write_json
from .smoke import probe


def completed(base: Path) -> Path | None:
    for path in sorted(base.glob("attempt-*/response.json"), reverse=True):
        if (path.parent / "superseded.json").exists():
            continue
        response = read(path)
        output = path.parent / "raw.mp4"
        if response.get("status") == "completed" and output.exists():
            if sha256(output) != response["output_sha256"]:
                raise ValueError(f"Changed completed video: {output}")
            return path.parent
    return None


def freeze(root: Path, family: str, number: str):
    manifest, item = sample(root, family, number)
    plan_dir = latest(root, "plans", family, number)
    if not plan_dir:
        raise ValueError("Source plan is not ready")
    plan_file = plan_dir / "reviewed-plan.json"
    if not plan_file.exists():
        plan_file = plan_dir / "raw.txt"
    selection = read(root / "selections" / family / f"{number}.json")
    reference = root / selection["image_attempt"] / "reference.png"
    spec = {
        "family": family,
        "sample": number,
        "seeds": manifest["seeds"],
        "domain_id": item["natural_domain"]["domain_id"],
        "domain_catalog_sha256": manifest["domain_catalog_sha256"],
        "source_sha256": item["source_sha256"],
        "padded_sha256": item["padded_sha256"],
        "reference": str(reference.relative_to(root)),
        "reference_sha256": sha256(reference),
        "plan": str(plan_file.relative_to(root)),
        "plan_sha256": sha256(plan_file),
        "same_reference_and_prompt_across_seeds": True,
    }
    if spec["reference_sha256"] != selection["reference_sha256"]:
        raise ValueError("Selected reference changed")
    path = root / "generation-specs" / family / f"{number}.json"
    if path.exists() and read(path) != spec:
        raise ValueError("Frozen generation inputs changed between seeds")
    if not path.exists():
        write_json(path, spec)
    return spec


def chunk_worker(root: Path, family: str, number: str, seed: int, index: int, attempt: int):
    manifest, _ = sample(root, family, number)
    spec = read(root / "generation-specs" / family / f"{number}.json")
    segmented = prepare_segments(root, family, number)
    chunk = segmented["chunks"][index - 1]
    plan_file = root / spec["plan"]
    if sha256(plan_file) != spec["plan_sha256"]:
        raise ValueError("Frozen source plan changed")
    plan = read(plan_file)
    base = root / "segments" / family / number / f"seed-{seed}"
    if index == 1:
        reference = root / spec["reference"]
        if sha256(reference) != spec["reference_sha256"]:
            raise ValueError("Frozen natural reference changed")
    else:
        previous = completed(base / f"chunk-{index - 1:02d}")
        if previous is None:
            raise ValueError("Previous segment is incomplete")
        snapshot(previous / "raw.mp4", previous / "qa")
        reference = previous / "qa/final.png"
    prompt = (
        "[# Sources <VIDEO_0>@Video1] [# References <IMAGE_REF_0>@Image1]\n"
        f"Convert the full source segment to this natural setting: {plan['scene']}. "
        f"Object correspondence: {plan['object_mapping']}\n"
        f"Segment {index}/{len(segmented['chunks'])} spans source time "
        f"{chunk['offset_s']:g}–{chunk['offset_s'] + chunk['duration']:g} seconds of "
        f"the full {segmented['source_duration']:g}-second action. "
        f"Full-source event description: {plan['events']}\n"
        "Reproduce only the events actually visible in this segment, on its local clock. "
        "Preserve source object count, projected centers, dimensions, identities, motion, "
        "contacts, occlusion and opening/ending state. Do not restart the overall action "
        "or jump to its final answer. Use Image1 for materials and scene continuity; the "
        "source video defines geometry and movement. Do not make task objects smaller to "
        "add background details. Keep all task labels and symbols readable and unchanged. "
        f"Camera: {plan['camera']}. Preserve framing and black margins. "
        "One uninterrupted shot. No extra transitions, narration or music."
    )
    if index == len(segmented["chunks"]):
        prompt += "\nActual final state to reach: " + plan["final_state"]
    directory = base / f"chunk-{index:02d}" / f"attempt-{attempt:02d}"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "prompt.txt").write_text(prompt)
    write_json(
        directory / "input-policy.json",
        {
            "source": chunk,
            "reference": str(reference.relative_to(root)),
            "reference_sha256": sha256(reference),
            "plan_sha256": spec["plan_sha256"],
        },
    )
    request = {
        "model": manifest["video_model"],
        "input": [
            {
                "type": "user_input",
                "content": [
                    media(root / chunk["source"], "video"),
                    media(reference, "image"),
                    {"type": "text", "text": prompt},
                ],
            }
        ],
        "response_format": {"type": "video", "resolution": "720p", "delivery": "inline"},
        "generation_config": {"video_config": {"task": "edit"}, "seed": seed},
        "store": False,
        "background": False,
    }
    generate(request, directory, "video", root / "ledger.json", manifest["reservation_ceiling_usd"])
    snapshot(directory / "raw.mp4", directory / "qa")


def worker(root: Path, family: str, number: str, seed: int, attempt: int):
    manifest, item = sample(root, family, number)
    if seed not in manifest["seeds"]:
        raise ValueError("Unknown campaign seed")
    spec = read(root / "generation-specs" / family / f"{number}.json")
    if (
        sha256(root / spec["plan"]) != spec["plan_sha256"]
        or sha256(root / spec["reference"]) != spec["reference_sha256"]
    ):
        raise ValueError("Frozen generation specification changed")
    if item["video_edit_eligible"]:
        pipeline_worker(root, "videos", family, number, attempt, seed)
        return
    directory = root / "videos" / family / number / f"seed-{seed}" / f"attempt-{attempt:02d}"
    directory.mkdir(parents=True, exist_ok=True)
    segmented = prepare_segments(root, family, number)
    selected = []
    for chunk in segmented["chunks"]:
        base = root / "segments" / family / number / f"seed-{seed}" / f"chunk-{chunk['index']:02d}"
        done = completed(base)
        if done is None:
            target = base / f"attempt-{attempt:02d}"
            response = target / "response.json"
            if response.exists():
                raise RuntimeError("Unresolved segment attempt; an explicit new attempt is needed")
            code = bounded_run(
                [
                    sys.executable,
                    "-m",
                    "scripts.natural_omni.campaign_media",
                    "chunk",
                    "--root",
                    str(root),
                    "--family",
                    family,
                    "--sample",
                    number,
                    "--seed",
                    str(seed),
                    "--attempt",
                    str(attempt),
                    "--chunk",
                    str(chunk["index"]),
                ],
                # Let the 1200-second HTTP deadline return before local termination.
                # Two calls fit within the controller's 2700-second worker bound.
                1300,
                response,
            )
            if code:
                error = (
                    read(response).get("error", "Segment worker failed")
                    if response.exists()
                    else "Segment worker failed before request"
                )
                write_json(
                    directory / "response.json",
                    {
                        "status": "request_failed_or_unknown",
                        "kind": "video",
                        "provider_request": False,
                        "error": error,
                        "failed_segment": str(response.relative_to(root)),
                    },
                )
                raise RuntimeError(error)
            done = target
        verification = snapshot(done / "raw.mp4", done / "qa")
        selected.append(
            {
                "path": str((done / "raw.mp4").relative_to(root)),
                "sha256": verification["sha256"],
                "stream": verification["stream"],
                "source": chunk,
            }
        )
    layouts = {tuple(s["stream"][k] for k in ("width", "height", "fps", "codec")) for s in selected}
    if len(layouts) != 1:
        raise ValueError("Incompatible segment layouts")
    concat = directory / "concat.txt"
    concat.write_text("".join(f"file '{(root / s['path']).resolve()}'\n" for s in selected))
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
            str(concat),
            "-map",
            "0:v:0",
            "-c",
            "copy",
            "-an",
            "-movflags",
            "+faststart",
            str(directory / "raw.mp4"),
        ],
        check=True,
    )
    verification = snapshot(directory / "raw.mp4", directory / "qa")
    if verification["decoded_frames"] != sum(s["stream"]["frames"] for s in selected):
        raise ValueError("Segment assembly changed returned frame count")
    write_json(
        directory / "assembly.json",
        {
            **segmented,
            "seed": seed,
            "selected_outputs": selected,
            "output_duration": probe(directory / "raw.mp4")["duration"],
            "output_frames_dropped": 0,
            "output_retimed": False,
        },
    )
    (directory / "prompt.txt").write_text(
        "\n\n".join((root / s["path"]).with_name("prompt.txt").read_text() for s in selected)
    )
    write_json(
        directory / "response.json",
        {
            "status": "completed",
            "kind": "video",
            "provider_request": False,
            "assembly": "consecutive_segments",
            "output_sha256": verification["sha256"],
            "output_bytes": (directory / "raw.mp4").stat().st_size,
        },
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["worker", "chunk"])
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--family", required=True)
    parser.add_argument("--sample", required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--attempt", type=int, default=1)
    parser.add_argument("--chunk", type=int)
    args = parser.parse_args()
    if args.command == "chunk":
        chunk_worker(args.root, args.family, args.sample, args.seed, args.chunk, args.attempt)
    else:
        worker(args.root, args.family, args.sample, args.seed, args.attempt)
    print(
        json.dumps(
            {"family": args.family, "sample": args.sample, "seed": args.seed, "status": "completed"}
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
