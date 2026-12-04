#!/usr/bin/env python3
"""Prepare/run an abstract-only Omni comparison and rebuild its local review page.

The default prepares media and prompts without spending API calls. --execute is explicit.
No Blender media is read. Primary I2V prompts omit the planning correspondence record.
Completed and uncertain submissions are never repeated. Explicit retries of confirmed API
errors archive the failed attempt first.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import shutil
import socket
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ROUTES = ("i2v", "i2v-ref-vbvr", "edit-vbvr")
DETAILS = ("task", "planned", "concise", "causal")


def write_json(path: Path, data: dict | list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n")
    temporary.replace(path)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def media_info(path: Path) -> dict:
    import subprocess

    result = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration:stream=width,height,avg_frame_rate,nb_frames", "-of", "json", str(path)
    ]))
    return {"duration_s": float(result["format"]["duration"]), **result["streams"][0]}


def compile_prompt(scene: dict, route: str, detail: str) -> str:
    if route not in ROUTES or detail not in DETAILS:
        raise ValueError("Unsupported route or prompt variant")
    if detail in ("task", "planned"):
        if route == "edit-vbvr":
            raise ValueError("First-frame plans are generation prompts, not edit prompts")
        prompt = (scene["natural_task_prompt"] if detail == "task"
                  else scene["plan"]["omni_prompt"])
        if route == "i2v-ref-vbvr":
            # Optional comparison only. The primary I2V request has no video, mapping block,
            # source timestamps or references to unseen diagrams in its prompt.
            mapping = " ".join(f"{m['abstract']} corresponds to {m['natural']}."
                               for m in scene["mapping"])
            prompt += (" Video1 is a time-compressed reference for event order only. "
                       "Use the photographed appearance and natural timing. " + mapping)
        return prompt
    mapping = scene["mapping"]
    ids = [entry["id"] for entry in mapping]
    if not mapping or len(ids) != len(set(ids)):
        raise ValueError("Correspondence must have unique, nonempty stable IDs")
    for entry in mapping:
        if not all(entry.get(key, "").strip() for key in ("id", "abstract", "natural")):
            raise ValueError("Every correspondence needs source and natural identities")
    if route == "i2v":
        raise ValueError("Use task or planned prompts for first-frame-only generation")
    if route == "i2v-ref-vbvr":
        prefix = (
            "Animate Image1 as the photographic first frame. Video1 is the abstract reference "
            "for the same mapped entities and complete ordered events. It is time-compressed; "
            "use natural physical timing rather than its speed."
        )
    else:
        prefix = (
            "Transform abstract source Video1 into real photographic footage. Use Image1 as "
            "an appearance reference for the mapped natural objects, setting and viewpoint. "
            "Replace source entities one-to-one while preserving their roles and event order."
        )
    identity = "\n".join(
        f"{entry['id']}: {entry['abstract']} corresponds to {entry['natural']}."
        for entry in mapping
    )
    sections = [prefix, "Object correspondence (IDs are not labels to render):\n" + identity,
                "The source and photograph depict the same entities, not two sets of objects.",
                scene["annotations"], "Ordered action:\n" + "\n".join(
                    f"{i}. {event}" for i, event in enumerate(scene["events"], 1))]
    if detail == "causal":
        sections.append("Physical mechanism:\n" + scene["causal"])
    # Adaptations and invariants remain mandatory even in the concise variant.
    sections += ["Allowed physical adaptations:\n" + " ".join(scene["adaptations"]),
                 scene["appearance"], scene["invariants"]]
    return "\n\n".join(sections)


def prepare_scene(scene: dict, out: Path) -> None:
    import subprocess

    folder = out / scene["family"]
    folder.mkdir(parents=True, exist_ok=True)
    original = ROOT / scene["source"] / "ground_truth.mp4"
    original_first = ROOT / scene["source"] / "first_frame.png"
    photo = ROOT / scene["first"]
    hashes = {"abstract": digest(original), "abstract_first": digest(original_first),
              "photograph": digest(photo)}
    provenance_path = folder / "input-provenance.json"
    if provenance_path.exists():
        previous = json.loads(provenance_path.read_text())
        if previous["sha256"] != hashes or previous["target_duration_s"] != scene["duration_s"]:
            raise ValueError("Prepared inputs changed; use a new output directory")
        return
    shutil.copy2(original, folder / "source.mp4")
    shutil.copy2(original_first, folder / "abstract-first.png")
    shutil.copy2(ROOT / scene["source"] / "prompt.txt", folder / "source-task.txt")
    if photo.resolve() != (folder / "natural-first.png").resolve():
        shutil.copy2(photo, folder / "natural-first.png")
        image_record = photo.parent / "image-request.json"
        if image_record.exists():
            shutil.copy2(image_record, folder / "image-request.json")
    source_info = media_info(original)
    factor = scene["duration_s"] / source_info["duration_s"]
    # Uniform retiming preserves the entire sequence; white padding never adds reflected movers.
    common = ["ffmpeg", "-n", "-v", "error", "-i"]
    edit = folder / "edit-source.mp4"
    if not edit.exists():
        subprocess.run(common + [str(original), "-an", "-vf",
            f"setpts={factor:.10f}*(PTS-STARTPTS),"
            "scale=1280:720:force_original_aspect_ratio=decrease,"
            "pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=white,"
            "fps=24,tpad=stop_mode=clone:stop_duration=1",
            "-t", str(scene["duration_s"]), "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(edit)], check=True)
    reference = folder / "abstract-reference.mp4"
    reference_factor = 2.9 / scene["duration_s"]
    if not reference.exists():
        subprocess.run(common + [str(edit), "-an", "-vf",
            f"setpts={reference_factor:.10f}*(PTS-STARTPTS),fps=24,"
            "tpad=stop_mode=clone:stop_duration=0.2", "-t", "2.95",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            str(reference)], check=True)
    write_json(provenance_path, {
        "sha256": hashes, "motion_authority": "abstract VBVR only", "source": str(original),
        "source_info": source_info, "target_duration_s": scene["duration_s"],
        "source_to_edit_time_factor": factor, "edit_to_reference_time_factor": reference_factor,
        "edit_info": media_info(edit), "reference_info": media_info(reference),
        "reference_sha256": digest(reference), "edit_sha256": digest(edit),
        "image_generation": json.loads((folder / "image-request.json").read_text())
            if (folder / "image-request.json").exists() else None,
    })


def trials(manifest: dict) -> list[dict]:
    if not set(manifest["routes"]).issubset(ROUTES):
        raise ValueError("Unsupported route in manifest")
    if not set(manifest["details"]).issubset(DETAILS):
        raise ValueError("Unsupported prompt variant in manifest")
    return [{"family": scene["family"], "route": route, "detail": detail, "draw": draw,
             "path": f"{scene['family']}/{route}-{detail}-{draw:02d}"}
            for scene in manifest["scenes"] for route in manifest["routes"]
            for detail in manifest["details"]
            for draw in range(1, manifest["draws_per_cell"] + 1)]


def prepare(manifest: dict, out: Path) -> None:
    serialized = json.dumps(manifest, sort_keys=True)
    previous = out / "manifest.json"
    if previous.exists():
        saved = json.dumps(json.loads(previous.read_text()), sort_keys=True)
        if saved != serialized:
            raise ValueError("Manifest changed; preserve this run and use a new output directory")
    write_json(previous, manifest)
    for scene in manifest["scenes"]:
        prepare_scene(scene, out)
        if "plan" in scene:
            write_json(out / scene["family"] / "plan.json", scene["plan"])
        for route in manifest["routes"]:
            for detail in manifest["details"]:
                (out / scene["family"] / f"{route}-{detail}.txt").write_text(
                    compile_prompt(scene, route, detail) + "\n")
    for trial in trials(manifest):
        folder = out / trial["path"]
        folder.mkdir(parents=True, exist_ok=True)
        result = folder / "result.json"
        if not result.exists():
            write_json(result, {**trial, "status": "not_submitted", "model": manifest["model"]})


def load_client(path: Path):
    spec = importlib.util.spec_from_file_location("vbvr_omni_client", path)
    if spec is None or spec.loader is None:
        raise ValueError("Omni client could not be loaded")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def build_request(client, scene: dict, trial: dict, out: Path, model: str) -> dict:
    folder = out / scene["family"]
    prompt = compile_prompt(scene, trial["route"], trial["detail"])
    if trial["route"] == "edit-vbvr":
        request = client.video_edit_request(
            folder / "edit-source.mp4", prompt, reference=folder / "natural-first.png",
            task=None, thinking="high")
    else:
        request = client.video_generate_request(
            folder / "natural-first.png", prompt, duration_s=scene["duration_s"],
            video_refs=([folder / "abstract-reference.mp4"]
                        if trial["route"] == "i2v-ref-vbvr" else None))
    request["model"] = model
    return request


def refresh(manifest: dict, out: Path) -> dict:
    from vbvr_omni_review import build_page

    ledger = []
    for trial in trials(manifest):
        record = json.loads((out / trial["path"] / "result.json").read_text())
        ledger.append(record)
    summary = {
        "planned": len(ledger),
        "submitted": sum(t["status"] != "not_submitted" for t in ledger),
        "returned": sum(t["status"] == "returned" for t in ledger),
        "api_requests": sum(len(t.get("prior_attempts", []))
                            + (t["status"] != "not_submitted") for t in ledger),
        "review": "No returned clip is accepted without explicit task, physics and realism review.",
        "trials": ledger,
    }
    write_json(out / "campaign-summary.json", summary)
    build_page(manifest, summary, out)
    return summary


def requeue_api_errors(manifest: dict, out: Path) -> int:
    count = 0
    for trial in trials(manifest):
        folder = out / trial["path"]
        record = json.loads((folder / "result.json").read_text())
        if record["status"] != "api_error" or (folder / "omni.mp4").exists():
            continue
        history = record.get("prior_attempts", [])
        archive = folder / "attempts" / f"{len(history) + 1:02d}"
        archive.mkdir(parents=True, exist_ok=False)
        for name in ("result.json", "request.json", "prompt.txt", "response.json", "call.json"):
            if (folder / name).exists():
                shutil.copy2(folder / name, archive / name)
        history = [*history, {"path": str(archive.relative_to(out)),
                              "status": record["status"],
                              "http_status": record.get("http_status")}]
        write_json(folder / "result.json", {**trial, "model": manifest["model"],
                   "status": "not_submitted", "prior_attempts": history})
        count += 1
    return count


def execute(manifest: dict, out: Path, client_path: Path) -> int:
    # Test DNS before reading keys or marking any trial submitted. A local network failure is
    # neither an API request nor a generation-quality failure.
    try:
        socket.getaddrinfo("generativelanguage.googleapis.com", 443, type=socket.SOCK_STREAM)
    except OSError as exc:
        write_json(out / "environment.json", {
            "checked_at": datetime.now(timezone.utc).isoformat(), "status": "blocked",
            "reason": "Google API hostname cannot be resolved in this session.",
            "error_type": type(exc).__name__, "api_requests_submitted": 0,
            "browser": "Browser control unavailable: CUA_REPL_ENABLED_SURFACES is required",
        })
        refresh(manifest, out)
        print("Blocked before submission: Google API DNS unavailable; 0 new requests sent.")
        return 2
    client = load_client(client_path)
    keys = client.load_keys()
    if not keys:
        raise ValueError("No configured Google API keys")
    write_json(out / "environment.json", {"status": "running", "reason": "Generation in progress"})
    scene_map = {s["family"]: s for s in manifest["scenes"]}
    stop = threading.Event()

    def run(trial: dict, key) -> None:
        folder = out / trial["path"]
        old = json.loads((folder / "result.json").read_text())
        if old["status"] != "not_submitted" or stop.is_set():
            return
        scene = scene_map[trial["family"]]
        if scene["plate_review"]["status"] != "ready":
            return
        request = build_request(client, scene, trial, out, manifest["model"])
        write_json(folder / "request.json", client.sanitize(request))
        (folder / "prompt.txt").write_text(request["input"][0]["content"][-1]["text"] + "\n")
        record = {**trial, "model": manifest["model"], "key": key.name, "status": "submitted",
                  "prior_attempts": old.get("prior_attempts", [])}
        write_json(folder / "result.json", record)
        started = time.monotonic()
        try:
            response, log = client.interact(request, key, attempts=1)
            write_json(folder / "response.json", client.sanitize(response))
            write_json(folder / "call.json", log)
            video = client.output_bytes(response, "video", key)
            (folder / "omni.mp4").write_bytes(video)
            record.update(status="returned", interaction_id=response.get("id"),
                          sha256=digest(folder / "omni.mp4"), review_status="unreviewed")
        except client.GoogleApiError as exc:
            record.update(status="api_error", http_status=exc.status, error=str(exc))
        except client.UnknownOutcomeError as exc:
            record.update(status="unknown_outcome", error=str(exc))
            stop.set()
        except Exception as exc:
            # A provider response or local output failure can still correspond to a billed
            # request. Preserve it and never automatically repeat it.
            record.update(status="output_error", error_type=type(exc).__name__)
            stop.set()
        record["elapsed_s"] = round(time.monotonic() - started, 1)
        write_json(folder / "result.json", record)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(run, trial, keys[i % len(keys)])
                   for i, trial in enumerate(trials(manifest))]
        for future in as_completed(futures):
            future.result()
            result = refresh(manifest, out)
            print(f"Submitted {result['submitted']}; returned {result['returned']}", flush=True)
    write_json(out / "environment.json", {
        "status": "stopped" if stop.is_set() else "finished",
        "reason": "Inspect uncertain outcomes before resuming." if stop.is_set()
                  else "Submitted requests finished; review returned clips before acceptance.",
    })
    refresh(manifest, out)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path,
                        default=ROOT / "configs/omni-vbvr-first-frame-planned-20260929.json")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--retry-api-errors", action="store_true",
                        help="With --execute, archive and retry confirmed API errors once")
    parser.add_argument("--client-path", type=Path, default=ROOT.parent /
                        "vbvr-natural-omni-photoreal/src/think_gen/omni_photoreal/client.py")
    args = parser.parse_args()
    if args.retry_api_errors and not args.execute:
        parser.error("--retry-api-errors requires --execute")
    manifest = json.loads(args.manifest.read_text())
    out = ROOT / manifest["output"]
    prepare(manifest, out)
    if args.retry_api_errors:
        print(f"Requeued {requeue_api_errors(manifest, out)} confirmed API errors.", flush=True)
    refresh(manifest, out)
    if args.execute:
        return execute(manifest, out, args.client_path)
    print(f"Prepared {len(trials(manifest))} trials; no API calls. Review: {out / 'index.html'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
