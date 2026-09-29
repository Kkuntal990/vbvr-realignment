"""Compare physically grounded I2V and video edits without changing the existing campaign.

The manifest is an audited scene specification, not an unconstrained caption. Each request
gets an exclusive directory before submission; an interrupted or unknown submission is never
automatically repeated. This runner does not decide whether a returned video is correct.
"""

import argparse
import hashlib
import json
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from think_gen.omni_photoreal import client

REPO = Path(__file__).resolve().parents[3]
ARMS = ("i2v", "i2v-ref-blender", "i2v-ref-vbvr", "edit-blender", "edit-vbvr")


def write_json(path: Path, value: Any) -> None:
    """Persist a small, readable record."""
    path.write_text(json.dumps(value, indent=2) + "\n")


def media_info(path: Path) -> dict[str, Any]:
    """Read actual media duration and dimensions."""
    data = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            str(path),
        ],
        text=True,
    )
    value = json.loads(data)
    stream = value["streams"][0]
    return {
        "duration_s": float(value["format"]["duration"]),
        "width": stream["width"],
        "height": stream["height"],
        "fps": stream["avg_frame_rate"],
    }


def digest(path: Path) -> str:
    """Fingerprint source assets for a reproducible comparison."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_reference(source: Path, target: Path) -> dict[str, Any]:
    """Fit the FULL source event sequence into the documented three-second reference limit.

    This is an event-order reference, not a real-time physics guide. Record the compression
    and explain it in the prompt. Truncating the opening would hide later collisions/endings.
    """
    seconds = media_info(source)["duration_s"]
    factor = min(1.0, 2.9 / seconds)
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(source),
            "-an",
            "-vf",
            f"setpts={factor:.9f}*PTS,fps=24",
            "-t",
            "2.95",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(target),
        ],
        check=True,
    )
    return {"source_duration_s": seconds, "time_factor": factor, **media_info(target)}


def prepare_inputs(spec: dict[str, Any], out: Path) -> dict[str, Any]:
    """Copy first frame and prepare source videos without changing source geometry."""
    folder = out / spec["id"] / "inputs"
    record_file = folder / "provenance.json"
    source_paths = {key: REPO / value for key, value in spec["inputs"].items()}
    fingerprints = {key: digest(path) for key, path in source_paths.items()}
    if record_file.exists():
        record = json.loads(record_file.read_text())
        if record["source_sha256"] != fingerprints:
            raise ValueError("Source assets changed; use a new run directory")
        return record
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source_paths["first"], folder / "first.png")
    record: dict[str, Any] = {"source_sha256": fingerprints, "sources": spec["inputs"]}
    for name in ("blender", "vbvr"):
        target = folder / f"{name}.mp4"
        info = media_info(source_paths[name])
        if info["duration_s"] > 10:
            raise ValueError(f"{name} exceeds the 10-second edit limit; select a coherent event")
        if not target.exists():
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-i",
                    str(source_paths[name]),
                    "-an",
                    "-vf",
                    "scale=1280:720:force_original_aspect_ratio=decrease,"
                    "pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=gray,fps=24",
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    "-movflags",
                    "+faststart",
                    str(target),
                ],
                check=True,
            )
        ref = folder / f"{name}-reference.mp4"
        if ref.exists():
            raise ValueError("Interrupted input preparation: inspect before retrying")
        record[name] = {"guide": media_info(target), "reference": make_reference(target, ref)}
    write_json(record_file, record)
    return record


def compile_prompt(spec: dict[str, Any], arm: str, detail: str) -> str:
    """Separate appearance, causal action, and input roles; preserve task semantics."""
    if arm not in ARMS or detail not in ("detailed", "compact"):
        raise ValueError("Unknown arm or prompt level")
    if arm.startswith("edit"):
        source = "Blender rendering" if arm == "edit-blender" else "abstract diagram animation"
        prefix = (
            f"Turn this {source} into photographic footage of {spec['setting_short']}. "
            "Use the source for the object roles and order of events. Natural timing and "
            "small path changes are allowed where needed for plausible real-world motion. "
        )
        appearance = spec["appearance"] + " " + spec["mapping"][arm.removeprefix("edit-")]
    else:
        prefix = "Animate Image1 as the first frame of real photographic footage. "
        appearance = spec["appearance"]
    action = spec["action_detailed"] if detail == "detailed" else spec["action_compact"]
    text = prefix + (appearance + " " if detail == "detailed" else "") + action
    text += " " + spec["invariants"]
    if "-ref-" in arm:
        text += (
            " Video1 is a time-compressed reference showing the complete event order; it is "
            "not the appearance or speed to copy. Use Image1 for appearance and the written "
            "action for natural pacing."
        )
    if arm.startswith("edit"):
        text += " Keep the remaining scene consistent."
    return " ".join(text.split())


def build_request(spec: dict[str, Any], inputs: Path, arm: str, detail: str) -> dict[str, Any]:
    """Build one supported input combination; never put both source videos in a call."""
    prompt = compile_prompt(spec, arm, detail)
    if arm.startswith("edit"):
        source = inputs / f"{arm.removeprefix('edit-')}.mp4"
        body = client.video_edit_request(source, prompt, task=None, thinking="high")
    else:
        refs = None
        if "-ref-" in arm:
            refs = [inputs / f"{arm.split('-ref-')[1]}-reference.mp4"]
        body = client.video_generate_request(
            inputs / "first.png", prompt, duration_s=spec["duration_s"], video_refs=refs
        )
    body["model"] = spec.get("model", client.VIDEO_MODEL)
    return body


def send(
    body: dict[str, Any], folder: Path, key: client.Key, metadata: dict[str, Any]
) -> dict[str, Any]:
    """Make one request, recording unknown outcomes without resubmitting them."""
    folder.mkdir(parents=True, exist_ok=False)
    write_json(folder / "request.json", client.sanitize(body))
    write_json(folder / "result.json", {**metadata, "status": "submitted", "key": key.name})
    started = time.monotonic()
    result = {
        **metadata,
        "key": key.name,
        "model": body.get("model"),
        "review_status": "unreviewed",
    }
    try:
        response, log = client.interact(body, key, timeout=900, attempts=1)
        write_json(folder / "response.json", client.sanitize(response))
        result.update(interaction_id=response.get("id"), call=log)
        raw = client.output_bytes(response, "video", key)
        (folder / "omni.mp4").write_bytes(raw)
        result.update(status="returned", output=media_info(folder / "omni.mp4"))
    except client.UnknownOutcomeError as exc:
        result.update(status="unknown_outcome", error=str(exc))
    except client.GoogleApiError as exc:
        result.update(status="api_error", http_status=exc.status, error=str(exc))
    except Exception as exc:
        # Preserve successful-response metadata if decoding/probing failed. Do not resubmit.
        result.update(status="processing_error", error=str(exc))
    result["elapsed_s"] = round(time.monotonic() - started, 2)
    write_json(folder / "result.json", result)
    print(json.dumps({"folder": str(folder), **result}), flush=True)
    return result


def run_job(job: tuple[dict[str, Any], Path, str, str, int, client.Key]) -> dict[str, Any]:
    """Run one predeclared cell of the comparison."""
    spec, root, arm, detail, draw, key = job
    folder = root / spec["id"] / f"{arm}-{detail}-{draw:02d}"
    metadata = {"item": spec["id"], "arm": arm, "detail": detail, "draw": draw}
    if folder.exists():
        return {**metadata, "status": "skipped_existing"}
    body = build_request(spec, root / spec["id"] / "inputs", arm, detail)
    result = send(body, folder, key, metadata)
    (folder / "prompt.txt").write_text(compile_prompt(spec, arm, detail) + "\n")
    return result


def main() -> None:
    """Prepare, run, or repair an explicitly selected comparison."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--items", nargs="+")
    parser.add_argument("--arms", nargs="+", choices=ARMS, default=list(ARMS))
    parser.add_argument("--detail", choices=("detailed", "compact"), default="detailed")
    parser.add_argument("--draws", type=int, default=1)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--repair", type=Path, help="returned parent attempt directory")
    parser.add_argument("--correction", type=Path, help="audited one-change correction text")
    parser.add_argument("--keys-file", default=client.DEFAULT_KEYS_FILE)
    args = parser.parse_args()
    if args.workers not in (1, 2) or args.draws < 1:
        parser.error("Use one or two workers and a positive draw count")
    args.out.mkdir(parents=True, exist_ok=True)
    if args.repair:
        if not args.correction:
            parser.error("--repair requires --correction")
        parent = json.loads((args.repair / "result.json").read_text())
        if parent["status"] != "returned" or not parent.get("interaction_id"):
            parser.error("Parent must have a stored successful response")
        body = client.continue_request(parent["interaction_id"], args.correction.read_text())
        body["model"] = parent.get("model") or client.VIDEO_MODEL
        if not args.execute:
            print(json.dumps(client.sanitize(body), indent=2))
            return
        keys = client.load_keys(args.keys_file)
        key = next(k for k in keys if k.name == parent["key"])
        target = args.repair.with_name(args.repair.name + "-turn")
        send(
            body,
            target,
            key,
            {
                "item": parent["item"],
                "arm": parent["arm"] + "+turn",
                "parent": str(args.repair),
                "detail": parent["detail"],
            },
        )
        shutil.copyfile(args.correction, target / "prompt.txt")
        return
    manifest = json.loads(args.manifest.read_text())
    selected = [s for s in manifest["scenes"] if not args.items or s["id"] in args.items]
    for spec in selected:
        spec["model"] = manifest["model"]
    if not selected or (args.items and set(args.items) - {s["id"] for s in selected}):
        parser.error("Unknown or empty item selection")
    manifest_target = args.out / "manifest.json"
    if manifest_target.exists() and manifest_target.read_bytes() != args.manifest.read_bytes():
        parser.error("Manifest changed; use a new run directory")
    if not manifest_target.exists():
        shutil.copyfile(args.manifest, manifest_target)
    plan = []
    for spec in selected:
        prepare_inputs(spec, args.out)
        for arm in args.arms:
            prompt = compile_prompt(spec, arm, args.detail)
            for draw in range(1, args.draws + 1):
                plan.append(
                    {
                        "item": spec["id"],
                        "arm": arm,
                        "detail": args.detail,
                        "draw": draw,
                        "words": len(prompt.split()),
                        "prompt": prompt,
                    }
                )
    # A separate plan per invocation preserves earlier phases of a growing comparison.
    plan_path = args.out / f"plan-{time.time_ns()}.json"
    write_json(plan_path, plan)
    print(f"Prepared {len(plan)} calls; plan: {plan_path}", flush=True)
    if args.execute:
        keys = client.load_keys(args.keys_file)
        specs = {s["id"]: s for s in selected}
        jobs = [
            (specs[p["item"]], args.out, p["arm"], p["detail"], p["draw"], keys[i % len(keys)])
            for i, p in enumerate(plan)
        ]
        with ThreadPoolExecutor(max_workers=args.workers) as executor:
            list(executor.map(run_job, jobs))


if __name__ == "__main__":
    main()
