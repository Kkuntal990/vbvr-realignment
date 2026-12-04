"""Prepare safe three-domain inputs and run a bounded Wan2.2-TI2V-5B smoke."""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import math
import os
import platform
import signal
import subprocess
import time
from pathlib import Path

from omni_evalkit_wan_smoke import atomic_json, atomic_text, safe_image_path, sha256
from PIL import Image
from run_vbvr_bench import NEGATIVE_PROMPT

MODEL = "Wan-AI/Wan2.2-TI2V-5B"
DIFFSYNTH = "a205acb1f907cf49e1065f90cde372260a06ed5a"
PROFILES = {"abstract": "r1", "blender": "r1", "photoreal": "r15"}
SELECTION = (
    ("abstract", "G-131", "00000"),
    ("blender", "G-131", "00000"),
    ("photoreal", "G-131", "00000"),
    ("blender", "O-22", "00001"),
    ("photoreal", "O-58", "00000"),
)
INPUT_FIELDS = {
    "domain",
    "first_frame",
    "paired_item_id",
    "prompt_revision",
    "prompt_sha256",
    "prompt_text",
    "record_id",
}
ITEM_FIELDS = INPUT_FIELDS | {"key", "duration_s", "frames", "content_box", "source_size"}
SETTINGS = {
    "model": MODEL,
    "width": 384,
    "height": 384,
    "fps": 24,
    "seed": 1,
    "num_inference_steps": 50,
    "cfg_scale": 5.0,
    "sigma_shift": 5.0,
    "tiled": True,
    "offload": True,
    "negative_prompt": NEGATIVE_PROMPT,
    "diffsynth_commit": DIFFSYNTH,
    "purpose": "base_5b_pipeline_smoke_diagnostic_only",
}


def text_hash(value: str) -> str:
    """Hash exact UTF-8 prompt bytes, without trimming whitespace."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def frame_count(duration: float, fps: int = 24) -> int:
    """Round duration up to the WAN 4n+1 temporal shape without shortening it."""
    if not math.isfinite(duration) or not 0 < duration <= 30:
        raise ValueError("Smoke duration must be positive and at most 30 seconds")
    requested = math.ceil(duration * fps)
    return 4 * math.ceil((requested - 1) / 4) + 1


def content_box(size: tuple[int, int], canvas: int = 384) -> list[int]:
    """Fit the full image, rejecting aspect ratios that require pixel distortion."""
    width, height = size
    scale = min(canvas / width, canvas / height)
    w, h = round(width * scale), round(height * scale)
    if w * height != h * width or w % 2 or h % 2:
        raise ValueError("Aspect ratio is not exactly representable by this smoke profile")
    return [(canvas - w) // 2, (canvas - h) // 2, w, h]


def prepare(manifests: Path, data_root: Path, out: Path) -> dict:
    """Export only selected first frames, exact prompts and timing metadata."""
    items, sources = [], {}
    for domain, revision in PROFILES.items():
        directory = manifests / f"{domain}-{revision}"
        manifest_path = directory / "manifest.json"
        manifest = json.loads(manifest_path.read_text())
        safe_path = directory / "generation_inputs.jsonl"
        rows = [json.loads(line) for line in safe_path.read_text().splitlines()]
        records = manifest["records"]
        if len(rows) != 500 or len({r["record_id"] for r in rows}) != 500:
            raise ValueError("Expected 500 unique generation inputs")
        if len(records) != 500 or len({r["record_id"] for r in records}) != 500:
            raise ValueError("Expected 500 unique manifest records")
        families = {r["family"] for r in records}
        if len(families) != 100 or any(
            sum(r["family"] == family for r in records) != 5 for family in families
        ):
            raise ValueError("Expected 100 families with five samples each")
        safe = {r["record_id"]: r for r in rows}
        if set(safe) != {r["record_id"] for r in records}:
            raise ValueError("Manifest and generation input inventories disagree")
        sources[domain] = {
            "manifest_sha256": sha256(manifest_path),
            "generation_inputs_sha256": sha256(safe_path),
            "release_revision": manifest["source"]["revision"],
        }
        for record in records:
            if (domain, record["family"], record["sample"]) not in SELECTION:
                continue
            row = safe[record["record_id"]]
            if set(row) != INPUT_FIELDS or row != {k: record[k] for k in INPUT_FIELDS}:
                raise ValueError("Unsafe or inconsistent generation input")
            if row["prompt_sha256"] != text_hash(row["prompt_text"]):
                raise ValueError("Prompt hash mismatch")
            source = safe_image_path(data_root, row["first_frame"]["path"])
            if sha256(source) != row["first_frame"]["sha256"]:
                raise ValueError("First frame hash mismatch")
            key = f"{domain}/{record['family']}/{record['sample']}"
            destination = out / "images" / f"{key}.png"
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(source.read_bytes())
            with Image.open(source) as image:
                size = image.size
            duration = record["media"]["duration_seconds"]
            items.append(
                {
                    **row,
                    "key": key,
                    "duration_s": duration,
                    "frames": frame_count(duration),
                    "source_size": list(size),
                    "content_box": content_box(size),
                    "first_frame": {
                        "path": str(destination.relative_to(out)),
                        "sha256": row["first_frame"]["sha256"],
                    },
                }
            )
    expected = ["/".join(selection) for selection in SELECTION]
    if sorted(i["key"] for i in items) != sorted(expected):
        raise ValueError("Missing or duplicate smoke selections")
    items.sort(key=lambda item: expected.index(item["key"]))
    payload = {"settings": SETTINGS, "items": items, "sources": sources}
    atomic_json(out / "inputs.json", payload)
    return payload


def validate_inputs(root: Path, *, selection=SELECTION, revisions=None, settings=SETTINGS) -> dict:
    """Check the strict generation boundary and all supplied input hashes."""
    payload = json.loads((root / "inputs.json").read_text())
    revisions = revisions or {d: f"prompts-{r}" for d, r in PROFILES.items()}
    if set(payload) != {"settings", "items", "sources"} or payload["settings"] != settings:
        raise ValueError("Unknown input settings or fields")
    expected = ["/".join(item) for item in selection]
    if [item["key"] for item in payload["items"]] != expected:
        raise ValueError("Unexpected smoke item inventory")
    for item in payload["items"]:
        if set(item) != ITEM_FIELDS:
            raise ValueError("Unexpected generation item fields")
        domain, family, sample = item["key"].split("/")
        paired_parts = item["paired_item_id"].split("/")
        if (
            item["domain"] != domain
            or item["prompt_revision"] != revisions[domain]
            or item["record_id"] != f"{domain}/{item['prompt_revision']}/{item['paired_item_id']}"
            or len(paired_parts) != 3
            or not paired_parts[1].startswith(f"{family}_")
            or paired_parts[2] != sample
        ):
            raise ValueError("Inconsistent item identity")
        if item["prompt_sha256"] != text_hash(item["prompt_text"]):
            raise ValueError("Prompt hash mismatch")
        source = safe_image_path(root, item["first_frame"]["path"])
        if sha256(source) != item["first_frame"]["sha256"]:
            raise ValueError("First frame hash mismatch")
        with Image.open(source) as image:
            if list(image.size) != item["source_size"]:
                raise ValueError("Source size mismatch")
            if content_box(image.size, canvas=settings["width"]) != item["content_box"]:
                raise ValueError("Content box mismatch")
        if item["frames"] != frame_count(item["duration_s"]):
            raise ValueError("Frame count mismatch")
    return payload


def inspect_video(path: Path, frames: int, size: tuple[int, int]) -> dict:
    """Fully stream-decode a video, with bounded memory and exact format checks."""
    import imageio_ffmpeg

    reader = imageio_ffmpeg.read_frames(str(path), pix_fmt="rgb24", output_params=["-xerror"])
    try:
        metadata = next(reader)
        count = sum(1 for _ in reader)
    finally:
        reader.close()
    if count != frames or tuple(metadata["size"]) != size or metadata["fps"] != 24:
        raise ValueError(f"Output shape/timing mismatch: {count}, {metadata}")
    return {
        "frames": count,
        "width": size[0],
        "height": size[1],
        "fps": 24,
        "duration_s": count / 24,
        "video_sha256": sha256(path),
        "bytes": path.stat().st_size,
    }


def verify_resume(
    receipt: dict,
    fingerprint: str,
    raw: Path,
    view: Path,
    item: dict,
    *,
    canvas_size=(384, 384),
) -> None:
    """Reject changed or incomplete outputs rather than skipping existing MP4s."""
    if receipt.get("fingerprint") != fingerprint or receipt.get("status") != "ready":
        raise ValueError("Existing attempt cannot be silently reused or retried")
    for path, stored, size in (
        (raw, receipt["raw"], canvas_size),
        (view, receipt["view"], tuple(item["content_box"][2:])),
    ):
        measured = inspect_video(path, item["frames"], size)
        if measured["video_sha256"] != stored["video_sha256"]:
            raise ValueError("Existing output hash mismatch")


def prediction(item: dict, receipt: dict, out: Path) -> dict:
    """Emit the current domain evaluator contract from an actual generation receipt."""
    row = {
        "record_id": item["record_id"],
        "status": receipt["status"],
        "prompt_sha256": receipt["prompt_sha256"],
        "first_frame_sha256": receipt["first_frame_sha256"],
        "run_id": out.name,
        "seed": 1,
    }
    if receipt["status"] == "ready":
        row.update(
            video_path=str((out / "views" / f"{item['key']}.mp4").resolve()),
            video_sha256=receipt["view"]["video_sha256"],
        )
    else:
        row["error"] = receipt["error"]
    return row


def generate(
    inputs: Path,
    out: Path,
    model_dir: Path,
    identity: Path,
    *,
    selection=SELECTION,
    revisions=None,
    settings=SETTINGS,
    extra_sources=(),
    stop_on_failure=False,
    selected_keys=None,
) -> None:
    """Load the base 5B model once, generate five attempts and publish receipts."""
    import imageio_ffmpeg
    import torch
    from diffsynth.utils.data import save_video
    from run_vbvr_bench import build_pipeline

    payload = validate_inputs(inputs, selection=selection, revisions=revisions, settings=settings)
    assigned = payload["items"]
    if selected_keys is not None:
        if len(set(selected_keys)) != len(selected_keys) or not selected_keys:
            raise ValueError("Empty or duplicate worker assignment")
        assigned = [i for i in assigned if i["key"] in selected_keys]
        if len(assigned) != len(selected_keys):
            raise ValueError("Worker assignment outside declared inventory")
    weights = json.loads(identity.read_text())
    if weights["model"] != MODEL or os.environ.get("DIFFSYNTH_COMMIT") != DIFFSYNTH:
        raise ValueError("Model or DiffSynth identity mismatch")
    for record in weights["files"]:
        path = model_dir / record["path"]
        # Full hashes are computed on the CPU staging pod before GPU admission.
        # Check those files have not changed without idling a GPU on a second scan.
        if (path.stat().st_size, path.stat().st_mtime_ns) != (record["bytes"], record["mtime_ns"]):
            raise ValueError(f"Model file changed: {record['path']}")
    source_hashes = {
        name: sha256(Path(__file__).with_name(name))
        for name in (
            "wan_domain_smoke.py",
            "run_vbvr_bench.py",
            "omni_evalkit_wan_smoke.py",
            *extra_sources,
        )
    }
    fingerprint = text_hash(json.dumps([payload, weights, source_hashes], sort_keys=True))
    plan_path = out / "generation_plan.json"
    if plan_path.exists() and json.loads(plan_path.read_text())["fingerprint"] != fingerprint:
        raise ValueError("Output directory contains another generation plan")
    atomic_json(
        plan_path,
        {
            **payload,
            "fingerprint": fingerprint,
            "model_identity": weights,
            "source_hashes": source_hashes,
            "assigned_keys": [i["key"] for i in assigned],
        },
    )
    atomic_json(
        out / "environment.json",
        {
            "torch": torch.__version__,
            "cuda": torch.version.cuda,
            "gpu": torch.cuda.get_device_name(0),
            "hostname": platform.node(),
            "python": platform.python_version(),
            "diffsynth_commit": DIFFSYNTH,
            "container_image": os.environ.get("CONTAINER_IMAGE"),
        },
    )
    canvas_size = (settings["width"], settings["height"])
    pipe = build_pipeline(str(model_dir), "", offload=settings["offload"])
    predictions = {item["domain"]: [] for item in payload["items"]}

    def timeout_handler(signum: int, frame: object) -> None:
        raise TimeoutError("Generation attempt exceeded 1800 seconds")

    signal.signal(signal.SIGALRM, timeout_handler)
    for item in assigned:
        key = item["key"]
        receipt_path = out / "records" / f"{key}.json"
        raw = out / "raw" / f"{key}.mp4"
        view = out / "views" / f"{key}.mp4"
        if receipt_path.exists():
            receipt = json.loads(receipt_path.read_text())
            verify_resume(receipt, fingerprint, raw, view, item, canvas_size=canvas_size)
        else:
            if raw.exists() or view.exists():
                raise ValueError("Output without receipt; preserve and reconcile before retry")
            receipt = {
                "record_id": item["record_id"],
                "fingerprint": fingerprint,
                "prompt_sha256": item["prompt_sha256"],
                "first_frame_sha256": item["first_frame"]["sha256"],
                "status": "generation_failed",
                "error": "Attempt interrupted",
                "settings": settings,
                "requested_duration_s": item["duration_s"],
                "content_box": item["content_box"],
                "seed": 1,
            }
            atomic_json(receipt_path, receipt)
            started = time.monotonic()
            torch.cuda.reset_peak_memory_stats()
            print(json.dumps({"event": "start", "key": key, "frames": item["frames"]}), flush=True)
            try:
                signal.alarm(1800)
                source = safe_image_path(inputs, item["first_frame"]["path"])
                if sha256(source) != receipt["first_frame_sha256"]:
                    raise ValueError("Input changed after planning")
                x, y, width, height = item["content_box"]
                with Image.open(source) as image:
                    canvas = Image.new("RGB", canvas_size, "black")
                    canvas.paste(
                        image.convert("RGB").resize((width, height), Image.Resampling.LANCZOS),
                        (x, y),
                    )
                prepared = out / "conditioning" / f"{key}.png"
                prepared.parent.mkdir(parents=True, exist_ok=True)
                canvas.save(prepared)
                receipt["conditioning_sha256"] = sha256(prepared)
                tokenizer = pipe.tokenizer
                text = (
                    tokenizer._clean(item["prompt_text"])
                    if hasattr(tokenizer, "_clean")
                    else item["prompt_text"]
                )
                tokens = tokenizer.tokenizer(text, truncation=False, add_special_tokens=True)
                receipt["prompt_tokens"] = len(tokens["input_ids"])
                if receipt["prompt_tokens"] > 512:
                    raise ValueError("Prompt would be truncated at 512 tokens")
                video = pipe(
                    prompt=item["prompt_text"],
                    negative_prompt=NEGATIVE_PROMPT,
                    input_image=canvas,
                    height=settings["height"],
                    width=settings["width"],
                    num_frames=item["frames"],
                    seed=1,
                    tiled=True,
                    num_inference_steps=50,
                    cfg_scale=5.0,
                    sigma_shift=5.0,
                )
                raw.parent.mkdir(parents=True, exist_ok=True)
                partial = raw.with_name(f".{raw.stem}.partial.mp4")
                save_video(video, str(partial), fps=24, quality=5)
                del video
                receipt["raw"] = inspect_video(partial, item["frames"], canvas_size)
                partial.replace(raw)
                view.parent.mkdir(parents=True, exist_ok=True)
                partial_view = view.with_name(f".{view.stem}.partial.mp4")
                subprocess.run(
                    [
                        imageio_ffmpeg.get_ffmpeg_exe(),
                        "-y",
                        "-v",
                        "error",
                        "-i",
                        str(raw),
                        "-vf",
                        f"crop={width}:{height}:{x}:{y}",
                        "-c:v",
                        "libx264",
                        "-crf",
                        "0",
                        "-pix_fmt",
                        "yuv420p",
                        str(partial_view),
                    ],
                    check=True,
                    timeout=120,
                )
                receipt["view"] = inspect_video(partial_view, item["frames"], (width, height))
                partial_view.replace(view)
                receipt.update(status="ready", error=None)
            except Exception as exc:
                receipt.update(status="generation_failed", error=f"{type(exc).__name__}: {exc}")
            finally:
                signal.alarm(0)
                receipt["seconds"] = time.monotonic() - started
                receipt["peak_allocated_bytes"] = torch.cuda.max_memory_allocated()
                receipt["peak_reserved_bytes"] = torch.cuda.max_memory_reserved()
                atomic_json(receipt_path, receipt)
                torch.cuda.empty_cache()
        predictions[item["domain"]].append(prediction(item, receipt, out))
        for domain, rows in predictions.items():
            atomic_text(
                out / f"predictions-{domain}.jsonl", "".join(json.dumps(row) + "\n" for row in rows)
            )
        print(
            json.dumps(
                {
                    "event": "complete",
                    "key": key,
                    "status": receipt["status"],
                    "seconds": receipt.get("seconds"),
                    "error": receipt.get("error"),
                }
            ),
            flush=True,
        )
        if stop_on_failure and receipt["status"] != "ready":
            raise SystemExit("Generation failed; preserve the attempt and inspect before retrying")
    counts = {
        domain: {"attempted": len(rows), "ready": sum(r["status"] == "ready" for r in rows)}
        for domain, rows in predictions.items()
    }
    atomic_json(out / "summary.json", counts)
    if sum(c["ready"] for c in counts.values()) != len(assigned):
        raise SystemExit("One or more smoke attempts failed; inspect receipts")


def main() -> None:
    """Dispatch CPU preparation or GPU generation."""
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare")
    prep.add_argument("--manifests", type=Path, required=True)
    prep.add_argument("--data-root", type=Path, required=True)
    prep.add_argument("--out", type=Path, required=True)
    gen = sub.add_parser("generate")
    gen.add_argument("--inputs", type=Path, required=True)
    gen.add_argument("--out", type=Path, required=True)
    gen.add_argument("--model-dir", type=Path, required=True)
    gen.add_argument("--model-identity", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "prepare":
        result = prepare(args.manifests, args.data_root, args.out)
        validate_inputs(args.out)
        print(json.dumps({"items": len(result["items"]), "out": str(args.out)}))
    else:
        args.out.mkdir(parents=True, exist_ok=True)
        with (args.out / ".generation.lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            generate(args.inputs, args.out, args.model_dir, args.model_identity)


if __name__ == "__main__":
    main()
