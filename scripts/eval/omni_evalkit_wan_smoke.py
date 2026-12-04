"""Bounded WAN smoke from the Omni safe-input manifest, with no reference-video reads.

This is a reduced-resolution pipeline diagnostic, not a benchmark model ranking.
The timing schedule contains only item IDs and requested output frame counts.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import re
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image

SAFE_FIELDS = {"item_id", "family", "sample_id", "bench_split", "first_frame", "prompt"}
DEFAULT_SCHEDULE = {
    "G-131/00000": 120,
    "G-18/00000": 144,
    "O-21/00000": 144,
    "O-58/00001": 120,
}
WIDTH, HEIGHT, FPS = 1024, 576, 24


def sha256(path: Path) -> str:
    """Hash a file without loading media into memory."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def atomic_text(path: Path, text: str) -> None:
    """Publish a whole artifact only after its replacement is complete."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temporary.write_text(text)
    temporary.replace(path)


def atomic_json(path: Path, value: object) -> None:
    """Publish a JSON artifact."""
    atomic_text(path, json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def safe_image_path(root: Path, relative: str) -> Path:
    """Reject absolute paths and paths escaping the dataset root."""
    path = (root / relative).resolve()
    if Path(relative).is_absolute() or not path.is_relative_to(root.resolve()):
        raise ValueError(f"Image path escapes dataset root: {relative}")
    if not path.is_file():
        raise ValueError(f"Missing input image: {path}")
    return path


def make_plan(root: Path, schedule: dict[str, int]) -> list[dict]:
    """Validate the manifest and bind each smoke item to a safe image and prompt."""
    records = {}
    for line in (root / "model_inputs.jsonl").read_text().splitlines():
        row = json.loads(line)
        if set(row) != SAFE_FIELDS:
            raise ValueError("model_inputs must contain exactly the six safe input fields")
        item_id = row["item_id"]
        if not isinstance(item_id, str) or not re.fullmatch(r"[GO]-[1-9]\d*/\d{5}", item_id):
            raise ValueError(f"Invalid canonical item ID: {item_id}")
        if item_id in records:
            raise ValueError(f"Duplicate input ID: {item_id}")
        if item_id != f"{row['family']}/{row['sample_id']}":
            raise ValueError(f"Inconsistent input ID: {item_id}")
        if not isinstance(row["prompt"], str) or not row["prompt"].strip():
            raise ValueError(f"Empty prompt: {item_id}")
        records[item_id] = row
    plan = []
    for item_id, requested in schedule.items():
        if item_id not in records:
            raise ValueError(f"Scheduled item missing from inputs: {item_id}")
        if type(requested) is not int or not 1 <= requested <= 8 * FPS:
            raise ValueError(f"Smoke timing must be 1–192 frames: {item_id}")
        row = records[item_id]
        path = safe_image_path(root, row["first_frame"])
        with Image.open(path) as image:
            if image.width * HEIGHT != image.height * WIDTH:
                raise ValueError(f"Image cannot be resized without aspect distortion: {item_id}")
            original_size = list(image.size)
        generated = 4 * ((requested - 1 + 3) // 4) + 1
        plan.append(
            {
                **row,
                "input_image_sha256": sha256(path),
                "source_dimensions": original_size,
                "requested_frames": requested,
                "generated_frames": generated,
                "requested_duration_s": requested / FPS,
                "expected_duration_s": generated / FPS,
            }
        )
    if not 1 <= len(plan) <= 8:
        raise ValueError("A bounded smoke requires 1–8 items")
    return plan


def inspect_video(path: Path, expected_frames: int) -> dict:
    """Fully decode output and validate dimensions, FPS, and exact frame count."""
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-count_frames",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,nb_read_frames,avg_frame_rate,duration",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    stream = json.loads(probe.stdout)["streams"][0]
    numerator, denominator = map(int, stream["avg_frame_rate"].split("/"))
    frames = int(stream["nb_read_frames"])
    if (stream["width"], stream["height"], frames) != (WIDTH, HEIGHT, expected_frames):
        raise ValueError(f"Unexpected output shape/count: {stream}")
    if numerator / denominator != FPS:
        raise ValueError(f"Unexpected output FPS: {stream['avg_frame_rate']}")
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-i",
            str(path),
            "-f",
            "null",
            "-",
        ],
        check=True,
        capture_output=True,
    )
    return {
        "width": WIDTH,
        "height": HEIGHT,
        "fps": FPS,
        "frames": frames,
        "duration_s": frames / FPS,
        "video_sha256": sha256(path),
        "bytes": path.stat().st_size,
    }


def main() -> None:
    """Generate the smoke and publish resumable per-item records."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--model-dir", type=Path, default=Path("/outputs/models/Wan2.2-TI2V-5B"))
    parser.add_argument("--schedule", type=Path, help="JSON object: item_id -> frame count")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    schedule = json.loads(args.schedule.read_text()) if args.schedule else DEFAULT_SCHEDULE
    plan = make_plan(args.dataset_root, schedule)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from run_vbvr_bench import NEGATIVE_PROMPT, build_pipeline

    settings = {
        "model": "Wan-AI/Wan2.2-TI2V-5B",
        "model_dir": str(args.model_dir),
        "width": WIDTH,
        "height": HEIGHT,
        "fps": FPS,
        "seed": 1,
        "num_inference_steps": 50,
        "cfg_scale": 5.0,
        "sigma_shift": 5.0,
        "offload": True,
        "tiled": True,
        "negative_prompt": NEGATIVE_PROMPT,
        "purpose": "reduced_resolution_pipeline_smoke_not_benchmark_ranking",
        "spatial_policy": "uniform resize 1280x720 to1024x576; no crop or stretch",
        "timing_policy": "24fps, round frame count up to4n+1; at most3 added frames",
        "manifest_sha256": sha256(args.dataset_root / "model_inputs.jsonl"),
        "runner_sha256": sha256(Path(__file__)),
        "pipeline_loader_sha256": sha256(Path(__file__).with_name("run_vbvr_bench.py")),
    }
    fingerprint = hashlib.sha256(json.dumps([settings, plan], sort_keys=True).encode()).hexdigest()
    run = {"settings": settings, "items": plan, "fingerprint": fingerprint}
    args.out.mkdir(parents=True, exist_ok=True)
    prior_path = args.out / "generation_plan.json"
    if prior_path.exists() and json.loads(prior_path.read_text())["fingerprint"] != fingerprint:
        raise ValueError("Output directory contains a different generation plan")
    atomic_json(prior_path, run)
    if args.dry_run:
        print(json.dumps({"items": len(plan), "fingerprint": fingerprint, "dry_run": True}))
        return

    import torch
    from diffsynth.utils.data import save_video

    provenance = {
        "python": platform.python_version(),
        "torch": torch.__version__,
        "cuda": torch.version.cuda,
        "gpu": torch.cuda.get_device_name(0),
        "hostname": platform.node(),
        "fingerprint": fingerprint,
        "packages": {},
        "diffsynth_commit": os.environ.get("DIFFSYNTH_COMMIT", "unrecorded"),
        "weights": [
            {"name": p.name, "bytes": p.stat().st_size, "mtime_ns": p.stat().st_mtime_ns}
            for p in sorted(args.model_dir.iterdir())
            if p.suffix in {".pth", ".safetensors"}
        ],
        "weight_identity_policy": "local file inventory; weight bytes not independently hashed",
    }
    for package in ["transformers", "diffsynth", "numpy", "Pillow", "imageio", "imageio-ffmpeg"]:
        try:
            provenance["packages"][package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            provenance["packages"][package] = "not_registered"
    atomic_json(args.out / "provenance.json", provenance)
    subprocess.run(
        [sys.executable, "-m", "pip", "freeze"],
        check=True,
        stdout=(args.out / "pip-freeze.txt").open("w"),
    )
    pipe = build_pipeline(str(args.model_dir), "", offload=True)
    records, predictions = [], []
    failures = 0
    for item in plan:
        item_id = item["item_id"]
        video_rel = Path("videos") / f"{item_id}.mp4"
        target = args.out / video_rel
        receipt_path = args.out / "records" / f"{item_id}.json"
        started = time.monotonic()
        record = {"item_id": item_id, "fingerprint": fingerprint}
        try:
            if target.exists() and receipt_path.exists():
                old = json.loads(receipt_path.read_text())
                if old.get("fingerprint") != fingerprint or old.get("status") != "ok":
                    raise ValueError("Existing output has incompatible provenance")
                measured = inspect_video(target, item["generated_frames"])
                if measured["video_sha256"] != old["video_sha256"]:
                    raise ValueError("Existing output digest changed")
                record = old
            else:
                image_path = safe_image_path(args.dataset_root, item["first_frame"])
                if sha256(image_path) != item["input_image_sha256"]:
                    raise ValueError("Input image changed after planning")
                with Image.open(image_path) as source:
                    input_image = source.convert("RGB").resize(
                        (WIDTH, HEIGHT), Image.Resampling.LANCZOS
                    )
                video = pipe(
                    prompt=item["prompt"],
                    negative_prompt=NEGATIVE_PROMPT,
                    input_image=input_image,
                    height=HEIGHT,
                    width=WIDTH,
                    num_frames=item["generated_frames"],
                    seed=1,
                    tiled=True,
                    num_inference_steps=50,
                    cfg_scale=5.0,
                    sigma_shift=5.0,
                )
                target.parent.mkdir(parents=True, exist_ok=True)
                partial = target.with_name(f".{target.stem}.partial.mp4")
                save_video(video, str(partial), fps=FPS, quality=5)
                measured = inspect_video(partial, item["generated_frames"])
                partial.replace(target)
                record.update(measured)
                record.update(
                    {
                        "status": "ok",
                        "seconds": time.monotonic() - started,
                        "requested_frames": item["requested_frames"],
                        "prediction_video": str(video_rel),
                    }
                )
            predictions.append({"item_id": item_id, "video": str(target.resolve())})
        except Exception as exc:
            failures += 1
            record.update(
                {"status": "error", "error": str(exc), "seconds": time.monotonic() - started}
            )
            torch.cuda.empty_cache()
        atomic_json(receipt_path, record)
        records.append(record)
        atomic_text(
            args.out / "generation_records.jsonl",
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records),
        )
        atomic_text(
            args.out / "predictions.jsonl", "".join(json.dumps(r) + "\n" for r in predictions)
        )
        print(json.dumps(record), flush=True)
    atomic_json(
        args.out / "summary.json",
        {
            "scheduled": len(plan),
            "generated": len(predictions),
            "failed": failures,
            "fingerprint": fingerprint,
        },
    )
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
