"""Pinned, sharded Wan/LTX checkpoint generation over the full abstract + natural inventory.

Generalisation of ``natural_checkpoint_campaign.py`` (the frozen 11-02 two-family campaign,
left unchanged): any family set, any subset of the available checkpoint configurations,
smoke keys chosen at prepare time, and a worker that records a failed attempt and moves on
(stopping only after three consecutive failures). Generation settings are the frozen
11-02 profile. Inputs carry only the first frame, exact prompt and clip timing.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import re
import signal
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from omni_evalkit_wan_smoke import atomic_json, safe_image_path, sha256
from PIL import Image
from wan_domain_smoke import content_box

DIFFSYNTH = "a205acb1f907cf49e1065f90cde372260a06ed5a"
EXPERT_SHARD = re.compile(r"^(high|low)_noise_model/diffusion_pytorch_model[^/]*\.safetensors$")
BASE_FIELDS = {
    "domain",
    "first_frame",
    "paired_item_id",
    "prompt_revision",
    "prompt_sha256",
    "prompt_text",
    "record_id",
}
ITEM_FIELDS = BASE_FIELDS | {"key", "source_size", "content_box", "duration_s", "frames"}
SETTINGS = {
    "width": 384,
    "height": 384,
    "fps": 24,
    "seed": 1,
    "num_inference_steps": {"wan": 50, "ltx": 40},
    "cfg_scale": {"wan": 5.0, "ltx": 3.0},
    "sigma_shift_wan": 5.0,
    "wan_expert_boundary": 0.875,
    "lora_merge_strength": 1.0,
    "negative_prompt": "",
    "tiled": True,
    "dtype": "bfloat16",
    "diffsynth_commit": DIFFSYNTH,
    "purpose": "natural_domain_checkpoint_compatibility_evaluation",
    "training_recipe_reproduced": False,
    "duration_policy": "ceil_to_8n_plus_1_at_24fps_without_shortening",
    "geometry_policy": "384_square_full_frame_letterbox_then_unpad_for_scoring",
}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def frames_for(duration):
    if not math.isfinite(duration) or not 0 < duration <= 30:
        raise ValueError("duration outside frozen 0-30 second profile")
    return 8 * math.ceil((math.ceil(duration * 24) - 1) / 8) + 1


def configuration_id(config):
    arch = "wan" if config["model"].startswith("Wan") else "ltx"
    return f"{arch}-{config['variant']}-step{config['step']}"


DOMAIN_ORDER = {"abstract": 0, "blender": 1, "photoreal": 2}


def prepare(manifests, checkpoint_path, out, configuration_ids, families=None, smoke_keys=()):
    items, sources = [], []
    for path in manifests:
        manifest = json.loads(path.read_text())
        root = Path(manifest["source"]["root"])
        if len(manifest["records"]) != 500:
            raise ValueError("expected complete 500-item source inventory")
        sources.append({"manifest": str(path.resolve()), "sha256": sha256(path)})
        for row in manifest["records"]:
            if families and row["family"] not in families:
                continue
            item = {k: row[k] for k in BASE_FIELDS}
            source = safe_image_path(root, item["first_frame"]["path"])
            if sha256(source) != item["first_frame"]["sha256"]:
                raise ValueError("first-frame hash mismatch")
            key = f"{row['domain']}/{row['family']}/{row['sample']}"
            target = out / "images" / f"{key}.png"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read_bytes())
            with Image.open(source) as im:
                size = im.size
            duration = row["media"]["duration_seconds"]
            items.append(
                {
                    **item,
                    "key": key,
                    "source_size": list(size),
                    "content_box": content_box(size),
                    "duration_s": duration,
                    "frames": frames_for(duration),
                    "first_frame": {"path": str(target.relative_to(out)), "sha256": sha256(source)},
                }
            )
    # Interleave so a partial run completes whole abstract/blender/photoreal triplets.
    items.sort(
        key=lambda r: (r["key"].split("/")[2], r["key"].split("/")[1], DOMAIN_ORDER[r["domain"]])
    )
    matrix = json.loads(checkpoint_path.read_text())
    configs = [
        dict(c, configuration_id=configuration_id(c))
        for c in matrix["configurations"]
        if c["status"] == "available" and configuration_id(c) in configuration_ids
    ]
    if {c["configuration_id"] for c in configs} != set(configuration_ids):
        raise ValueError("requested configuration is not an available checkpoint")
    keys = {i["key"] for i in items}
    if not set(smoke_keys) <= keys:
        raise ValueError("smoke key outside the item inventory")
    payload = {
        "expected": {"items": len(items), "configurations": len(configs)},
        "smoke_keys": sorted(smoke_keys),
        "settings": SETTINGS,
        "items": items,
        "configurations": configs,
        "checkpoint_repository": matrix["repository"],
        "checkpoint_revision": matrix["revision"],
        "sources": sources,
        "pending_configurations": [
            c for c in matrix["configurations"] if c["status"] != "available"
        ],
    }
    atomic_json(out / "inputs.json", payload)
    validate_inputs(out)
    return payload


def validate_inputs(root):
    payload = json.loads((root / "inputs.json").read_text())
    if payload["settings"] != SETTINGS:
        raise ValueError("generation settings differ from frozen profile")
    n = payload["expected"]["items"]
    if len(payload["items"]) != n or len({i["record_id"] for i in payload["items"]}) != n:
        raise ValueError("unexpected item inventory")
    if len(payload["configurations"]) != payload["expected"]["configurations"]:
        raise ValueError("unexpected checkpoint matrix")
    for item in payload["items"]:
        if set(item) != ITEM_FIELDS:
            raise ValueError("unexpected generation fields; evaluator-only information forbidden")
        if hashlib.sha256(item["prompt_text"].encode()).hexdigest() != item["prompt_sha256"]:
            raise ValueError("exact prompt hash mismatch")
        source = safe_image_path(root, item["first_frame"]["path"])
        if sha256(source) != item["first_frame"]["sha256"]:
            raise ValueError("conditioning image hash mismatch")
        with Image.open(source) as im:
            if list(im.size) != item["source_size"] or content_box(im.size) != item["content_box"]:
                raise ValueError("conditioning geometry changed")
        if item["frames"] != frames_for(item["duration_s"]):
            raise ValueError("duration/frame-count mismatch")
    for c in payload["configurations"]:
        expected = 2 if c["model"].startswith("Wan") else 1
        if len(c["artifacts"]) != expected or c["configuration_id"] != configuration_id(c):
            raise ValueError("checkpoint expert pairing or identity mismatch")
        if any(f"step-{c['step']}.safetensors" not in a["path"] for a in c["artifacts"]):
            raise ValueError("checkpoint steps are not paired")
        if expected == 2 and {a["path"].split("/")[-2] for a in c["artifacts"]} != {
            "high_noise",
            "low_noise",
        }:
            raise ValueError("both distinct Wan noise experts are required")
    return payload


def selected_items(payload, shard, shards, smoke=False):
    if shards < 1 or not 0 <= shard < shards:
        raise ValueError("invalid deterministic shard")
    if smoke:
        return [i for i in payload["items"] if i["key"] in set(payload["smoke_keys"])]
    return [item for n, item in enumerate(payload["items"]) if n % shards == shard]


def inspect_video(path, frames, size):
    import imageio_ffmpeg

    reader = imageio_ffmpeg.read_frames(str(path), pix_fmt="rgb24", output_params=["-xerror"])
    try:
        meta = next(reader)
        count = sum(1 for _ in reader)
    finally:
        reader.close()
    if count != frames or tuple(meta["size"]) != tuple(size) or meta["fps"] != 24:
        raise ValueError("generated video failed complete decode/shape/timing verification")
    return {
        "sha256": sha256(path),
        "frames": count,
        "size": list(size),
        "fps": 24,
        "bytes": path.stat().st_size,
    }


def prefetch_verified_file(path, expected_sha256):
    """Warm the bounded container's file cache using parallel sequential reads.

    Ceph-backed mmap page faults are expensive. Read-ahead preserves the original
    file and verifies its complete checksum before the unchanged model loader.
    Sixteen 16-MiB chunks bound transient Python buffers at 256 MiB.
    """
    started = time.monotonic()
    checksum = hashlib.sha256()
    with path.open("rb") as source:
        size = os.fstat(source.fileno()).st_size
        chunk, offset = 16 * 1024**2, 0
        pending = deque()
        with ThreadPoolExecutor(max_workers=16) as pool:
            while offset < size or pending:
                while offset < size and len(pending) < 16:
                    length = min(chunk, size - offset)
                    pending.append((length, pool.submit(os.pread, source.fileno(), length, offset)))
                    offset += length
                length, future = pending.popleft()
                block = future.result()
                if len(block) != length:
                    raise ValueError("model shortened during prefetch")
                checksum.update(block)
    if checksum.hexdigest() != expected_sha256:
        raise ValueError("prefetched model bytes differ from CPU verification")
    return {
        "path": str(path),
        "bytes": size,
        "sha256": checksum.hexdigest(),
        "seconds": time.monotonic() - started,
    }


def read_verified_bf16_safetensors(path, expected_sha256):
    """Read one precast bf16 safetensors shard once; verify it and return its tensors.

    Sixteen 16-MiB preads stay in flight straight into one buffer, hashed in order, so the
    checksum and the load share a single sequential read. This replaces prefetch plus
    DiffSynth's mmap re-read, whose cold page faults on cephfs ran at ~6 MB/s (11-25 precast
    measurement). Each tensor is cloned out of the verified bytes, as DiskMap clones its reads;
    the values equal DiskMap's (verified tensor by tensor when the copy was made).
    """
    import torch

    started = time.monotonic()
    checksum = hashlib.sha256()
    with path.open("rb") as source:
        fd = source.fileno()
        size = os.fstat(fd).st_size
        buffer = bytearray(size)
        view = memoryview(buffer)
        chunk, offset, pending = 16 * 1024**2, 0, deque()
        with ThreadPoolExecutor(max_workers=16) as pool:
            while offset < size or pending:
                while offset < size and len(pending) < 16:
                    length = min(chunk, size - offset)
                    target = [view[offset : offset + length]]
                    pending.append((offset, length, pool.submit(os.preadv, fd, target, offset)))
                    offset += length
                start, length, future = pending.popleft()
                if future.result() != length:
                    raise ValueError("model shortened during read")
                checksum.update(view[start : start + length])
        # The bytes now live in `buffer`; drop this file's page cache so 57 GB of expert reads
        # do not evict the cache-warmed T5/VAE (DiffSynth reads T5 twice when it loads).
        os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
    read_seconds = time.monotonic() - started
    if checksum.hexdigest() != expected_sha256:
        raise ValueError("model bytes differ from the precast identity")
    header_length = int.from_bytes(view[:8], "little")
    header = json.loads(bytes(view[8 : 8 + header_length]))
    header.pop("__metadata__", None)
    data = 8 + header_length
    tensors = {}
    for name, entry in header.items():
        if entry["dtype"] != "BF16":
            raise ValueError(f"{path}: {name} is {entry['dtype']}, not a bf16 precast")
        begin, end = entry["data_offsets"]
        if end == begin:
            tensors[name] = torch.empty(entry["shape"], dtype=torch.bfloat16)
            continue
        stored = torch.frombuffer(
            buffer, dtype=torch.bfloat16, count=(end - begin) // 2, offset=data + begin
        )
        tensors[name] = stored.reshape(entry["shape"]).clone()
        del stored
    view.release()
    del buffer
    return tensors, {
        "path": str(path),
        "bytes": size,
        "sha256": checksum.hexdigest(),
        "read_seconds": read_seconds,
        "seconds": time.monotonic() - started,
    }


def infrastructure_error(exc):
    """True when a failed attempt belongs to the node, GPU or storage rather than to the item.

    Such attempts stay retryable and the worker exits 75 (EX_TEMPFAIL) so the controller can
    resubmit on another node. CUDA out-of-memory is deterministic for an item at fixed settings
    and stays a recorded outcome, like any other failure.
    """
    import subprocess

    import torch

    if isinstance(exc, torch.cuda.OutOfMemoryError):
        return False
    if isinstance(exc, (OSError, subprocess.SubprocessError)):  # includes TimeoutError
        return True
    text = str(exc)
    return isinstance(exc, RuntimeError) and any(
        marker in text for marker in ("CUDA error", "CUBLAS_STATUS", "cuDNN error", "ECC error")
    )


def validate_lora_mapping(tensors, modules, expected_pairs):
    names = {k.removesuffix(".lora_A.weight") for k in tensors if k.endswith(".lora_A.weight")}
    if len(names) != expected_pairs or len(tensors) != 2 * expected_pairs:
        raise ValueError("incomplete or unexpected LoRA tensor inventory")
    for name in names:
        a, b = tensors[name + ".lora_A.weight"], tensors[name + ".lora_B.weight"]
        if name not in modules:
            raise ValueError(f"LoRA module absent in base model: {name}")
        m = modules[name]
        if tuple(a.shape) != (32, m.in_features) or tuple(b.shape) != (m.out_features, 32):
            raise ValueError(f"LoRA/base shape mismatch: {name}")
    return names


def apply_adapter(pipe, module, path, expected_pairs):
    import torch
    from diffsynth.core.vram.layers import AutoWrappedLinear
    from safetensors.torch import load_file

    state = load_file(str(path), device="cpu")
    converted = pipe.lora_loader(torch_dtype=torch.bfloat16, device="cpu").convert_state_dict(state)
    if len(converted) != len(state):
        raise ValueError("LoRA conversion omitted saved tensor keys")
    modules = {m.name: m for m in module.modules() if isinstance(m, AutoWrappedLinear)}
    names = validate_lora_mapping(converted, modules, expected_pairs)
    if any(m.lora_A_weights or m.lora_B_weights for m in modules.values()):
        raise ValueError("previous adapter remains active")
    pipe.load_lora(module, state_dict=state, alpha=1.0, hotload=True)
    for name in names:
        m = modules[name]
        if len(m.lora_A_weights) != 1 or len(m.lora_B_weights) != 1:
            raise ValueError("adapter failed to attach to every expected module")
        if not torch.equal(m.lora_A_weights[0].cpu(), converted[name + ".lora_A.weight"].cpu()):
            raise ValueError("attached LoRA A values differ")
        if not torch.equal(m.lora_B_weights[0].cpu(), converted[name + ".lora_B.weight"].cpu()):
            raise ValueError("attached LoRA B values differ")
    return {
        "path": str(path),
        "sha256": sha256(path),
        "pairs_attached": len(names),
        "all_tensor_values_verified": True,
        "merge_strength": 1.0,
        "training_alpha": None,
    }


def build_pipeline(arch, identity, state_dicts=None):
    import torch

    if arch == "wan":
        from run_vbvr_bench import build_pipeline_a14b

        return build_pipeline_a14b(
            identity["models"]["wan"]["directory"], offload=True, state_dicts=state_dicts
        )
    from diffsynth.pipelines.ltx2_audio_video import LTX2AudioVideoPipeline, ModelConfig

    vram = dict(
        offload_dtype=torch.bfloat16,
        offload_device="cpu",
        onload_dtype=torch.bfloat16,
        onload_device="cuda",
        preparing_dtype=torch.bfloat16,
        preparing_device="cuda",
        computation_dtype=torch.bfloat16,
        computation_device="cuda",
    )
    gemma = Path(identity["models"]["gemma"]["directory"])
    ltx = Path(identity["models"]["ltx"]["directory"]) / "ltx-2.3-22b-dev.safetensors"
    return LTX2AudioVideoPipeline.from_pretrained(
        torch_dtype=torch.bfloat16,
        device="cuda",
        model_configs=[
            ModelConfig(path=[str(p) for p in sorted(gemma.glob("model-*.safetensors"))], **vram),
            ModelConfig(path=str(ltx), **vram),
        ],
        tokenizer_config=ModelConfig(path=str(gemma)),
    )


def generate(args):
    import imageio_ffmpeg
    import torch
    from diffsynth.utils.data import save_video

    payload = validate_inputs(args.inputs)
    identity = json.loads(args.identity.read_text())
    if os.environ.get("DIFFSYNTH_COMMIT") != DIFFSYNTH:
        raise ValueError("unrecognized DiffSynth revision")
    for model in identity["models"].values():
        for f in model["files"]:
            stat = (Path(model["directory"]) / f["path"]).stat()
            if (stat.st_size, stat.st_mtime_ns) != (f["bytes"], f["mtime_ns"]):
                raise ValueError("base weights changed after CPU verification")
    source_hashes = {
        n: sha256(Path(__file__).with_name(n))
        for n in [
            "natural_checkpoint_full.py",
            "wan_domain_smoke.py",
            "omni_evalkit_wan_smoke.py",
            "run_vbvr_bench.py",
        ]
    }
    import subprocess

    gpu_name = torch.cuda.get_device_name(0)
    driver = subprocess.run(
        ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    # A resumed shard must not mix GPU products (one product per campaign; H100-vs-A100 moved
    # a sample's score by up to 0.29 here).
    fingerprint = digest([payload, identity, source_hashes, gpu_name])
    items = selected_items(payload, args.shard, args.shards, args.smoke)
    if args.key:
        # Validation runs: only these items (e.g. the short smoke items, to reproduce them).
        items = [i for i in items if i["key"] in set(args.key)]
        if len(items) != len(set(args.key)):
            raise ValueError("a requested --key is not in this shard's items")
    configs = [
        c for c in payload["configurations"] if c["configuration_id"].startswith(args.arch + "-")
    ]
    if args.configuration:
        # One job per (checkpoint, shard): restrict to the named prepared configurations.
        wanted = set(args.configuration)
        configs = [c for c in configs if c["configuration_id"] in wanted]
        if {c["configuration_id"] for c in configs} != wanted:
            raise ValueError("a requested --configuration is not a prepared checkpoint of --arch")
    job = os.environ.get("JOB_NAME", f"{args.arch}-{args.shard}")
    atomic_json(
        args.out / "workers" / f"{job}-{platform.node()}.json",
        {
            "fingerprint": fingerprint,
            "source_hashes": source_hashes,
            "model_identity": identity,
            "settings": SETTINGS,
            "torch": torch.__version__,
            "cuda": torch.version.cuda,
            "gpu": gpu_name,
            "driver": driver,
            "hostname": platform.node(),
            "node": os.environ.get("NODE_NAME"),
            "job": job,
            "shard": args.shard,
            "shards": args.shards,
            "smoke": args.smoke,
        },
    )
    prefetch, state_dicts = [], {}
    load_started = time.monotonic()
    precast = args.arch == "wan" and "precast" in identity["models"]["wan"]
    if precast:
        # Expert shards: one verified read straight into tensors. The other large files
        # (T5, VAE) are cache-warmed by a second stream at the same time, as before.
        experts, others = [], []
        for model in identity["models"].values():
            for source in model["files"]:
                if source["bytes"] < 16 * 1024**2:
                    continue
                path = Path(model["directory"]) / source["path"]
                (experts if EXPERT_SHARD.match(source["path"]) else others).append((path, source))

        def warm_others():
            results = []
            for path, source in others:
                result = prefetch_verified_file(path, source["sha256"])
                print(json.dumps({"event": "prefetched_verified_model", **result}), flush=True)
                results.append(result)
            return results

        with ThreadPoolExecutor(max_workers=1) as warm_pool:
            warm = warm_pool.submit(warm_others)
            for path, source in experts:
                tensors, result = read_verified_bf16_safetensors(path, source["sha256"])
                expert = source["path"].split("/")[0]
                if state_dicts.setdefault(expert, {}).keys() & tensors.keys():
                    raise ValueError(f"{path}: tensor names repeat across shards")
                state_dicts[expert].update(tensors)
                del tensors
                prefetch.append(result)
                atomic_json(args.out / "workers" / f"{job}-prefetch.json", prefetch)
                print(json.dumps({"event": "read_verified_model", **result}), flush=True)
            prefetch.extend(warm.result())
        if set(state_dicts) != {"high_noise_model", "low_noise_model"}:
            raise ValueError("precast identity did not yield both expert state dicts")
        atomic_json(args.out / "workers" / f"{job}-prefetch.json", prefetch)
    else:
        for model in identity["models"].values():
            for source in model["files"]:
                if source["bytes"] < 16 * 1024**2:
                    continue
                result = prefetch_verified_file(
                    Path(model["directory"]) / source["path"], source["sha256"]
                )
                prefetch.append(result)
                atomic_json(args.out / "workers" / f"{job}-prefetch.json", prefetch)
                print(json.dumps({"event": "prefetched_verified_model", **result}), flush=True)
    print(json.dumps({"event": "loading_pipeline", "arch": args.arch}), flush=True)
    pipe = build_pipeline(args.arch, identity, state_dicts or None)
    state_dicts.clear()
    peak = Path("/sys/fs/cgroup/memory.peak")
    print(
        json.dumps(
            {
                "event": "pipeline_built",
                "load_seconds": time.monotonic() - load_started,
                "cgroup_memory_peak": int(peak.read_text()) if peak.exists() else None,
            }
        ),
        flush=True,
    )
    expert_calls = {}
    if args.arch == "wan":
        # Wan's model_fn calls blocks directly, so a hook on the top-level
        # transformer would incorrectly report zero calls.
        def count_expert(name):
            def hook(module, inputs):
                expert_calls[name] = expert_calls.get(name, 0) + 1

            return hook

        pipe.dit.blocks[0].register_forward_pre_hook(count_expert("high_noise"))
        pipe.dit2.blocks[0].register_forward_pre_hook(count_expert("low_noise"))
    tokenizer = pipe.tokenizer.tokenizer
    max_tokens = 512 if args.arch == "wan" else 1024
    token_counts = {
        i["key"]: len(tokenizer(i["prompt_text"], truncation=False)["input_ids"]) for i in items
    }
    if max(token_counts.values()) > max_tokens:
        raise ValueError("conditioning prompt would be truncated")
    atomic_json(args.out / "workers" / f"{job}-tokens.json", token_counts)

    def timeout_handler(signum, frame):
        raise TimeoutError("generation attempt exceeded its time limit")

    signal.signal(signal.SIGALRM, timeout_handler)
    consecutive_failures = 0
    for config in configs:
        cid = config["configuration_id"]
        pipe.clear_lora()
        audits = []
        for artifact in config["artifacts"]:
            path = args.assets / "adapters" / artifact["path"]
            if sha256(path) != artifact["lfs"]["sha256"]:
                raise ValueError("adapter identity mismatch")
            module = pipe.dit2 if "/low_noise/" in artifact["path"] else pipe.dit
            audits.append(apply_adapter(pipe, module, path, 400 if args.arch == "wan" else 1152))
        atomic_json(args.out / cid / f"adapter-audit-{job}.json", audits)
        for item in items:
            key = item["key"]
            record_path = args.out / cid / "records" / f"{key}.json"
            raw = args.out / cid / "raw" / f"{key}.mp4"
            view = args.out / cid / "views" / f"{key}.mp4"
            if record_path.exists():
                existing = json.loads(record_path.read_text())
                if existing["fingerprint"] != fingerprint:
                    raise ValueError("existing attempt belongs to a different run")
                if existing["status"] != "ready" and (
                    existing["error"] == "attempt interrupted" or existing.get("retryable")
                ):
                    # The pod died mid-attempt (preemption/eviction): nothing was decided, so
                    # retry it. Completed failures keep their record and are not retried.
                    for stale in (
                        raw,
                        view,
                        raw.with_suffix(".partial.mp4"),
                        view.with_suffix(".partial.mp4"),
                    ):
                        stale.unlink(missing_ok=True)
                    record_path.unlink()
                    print(json.dumps({"event": "retry_interrupted", "key": key}), flush=True)
            if record_path.exists():
                existing = json.loads(record_path.read_text())
                if existing["status"] == "ready":
                    for path, label, size in [
                        (raw, "raw", [384, 384]),
                        (view, "view", item["content_box"][2:]),
                    ]:
                        if inspect_video(path, item["frames"], size) != existing[label]:
                            raise ValueError("existing video failed resume verification")
                print(
                    json.dumps(
                        {
                            "event": "existing_attempt",
                            "configuration": cid,
                            "key": key,
                            "status": existing["status"],
                        }
                    ),
                    flush=True,
                )
                continue
            if raw.exists() or view.exists():
                raise ValueError("orphan output requires reconciliation")
            receipt = {
                "record_id": item["record_id"],
                "key": key,
                "configuration": cid,
                "fingerprint": fingerprint,
                "prompt_sha256": item["prompt_sha256"],
                "first_frame_sha256": item["first_frame"]["sha256"],
                "seed": 1,
                "status": "generation_failed",
                "error": "attempt interrupted",
                "job": job,
                "requested_duration_s": item["duration_s"],
                "frames": item["frames"],
                "content_box": item["content_box"],
                "adapter_audit": audits,
                "gpu": gpu_name,
                "driver": driver,
                "pod": platform.node(),
                "node": os.environ.get("NODE_NAME"),
            }
            atomic_json(record_path, receipt)
            started = time.monotonic()
            receipt["started_unix_s"] = time.time()
            expert_calls.clear()
            torch.cuda.reset_peak_memory_stats()
            print(
                json.dumps(
                    {"event": "start", "configuration": cid, "key": key, "frames": item["frames"]}
                ),
                flush=True,
            )
            try:
                signal.alarm(max(3600, 15 * item["frames"]))
                x, y, w, h = item["content_box"]
                with Image.open(safe_image_path(args.inputs, item["first_frame"]["path"])) as image:
                    canvas = Image.new("RGB", (384, 384), "black")
                    canvas.paste(
                        image.convert("RGB").resize((w, h), Image.Resampling.LANCZOS), (x, y)
                    )
                condition = args.out / cid / "conditioning" / f"{key}.png"
                condition.parent.mkdir(parents=True, exist_ok=True)
                canvas.save(condition)
                receipt["prepared_image_sha256"] = sha256(condition)
                kwargs = dict(
                    prompt=item["prompt_text"],
                    negative_prompt="",
                    seed=1,
                    height=384,
                    width=384,
                    num_frames=item["frames"],
                    tiled=True,
                    num_inference_steps=SETTINGS["num_inference_steps"][args.arch],
                    cfg_scale=SETTINGS["cfg_scale"][args.arch],
                )
                if args.arch == "wan":
                    video = pipe(
                        **kwargs, input_image=canvas, sigma_shift=5.0, switch_DiT_boundary=0.875
                    )
                else:
                    video, _audio = pipe(
                        **kwargs,
                        input_images=[canvas],
                        input_images_indexes=[0],
                        input_images_strength=1.0,
                        frame_rate=24,
                    )
                if args.arch == "wan" and (
                    expert_calls.get("high_noise", 0) == 0 or expert_calls.get("low_noise", 0) == 0
                ):
                    raise ValueError("both adapted Wan experts must execute")
                raw.parent.mkdir(parents=True, exist_ok=True)
                view.parent.mkdir(parents=True, exist_ok=True)
                temporary = raw.with_suffix(".partial.mp4")
                save_video(video, str(temporary), fps=24, quality=8)
                receipt["raw"] = inspect_video(temporary, item["frames"], [384, 384])
                temporary.replace(raw)
                temporary = view.with_suffix(".partial.mp4")
                import subprocess

                subprocess.run(
                    [
                        imageio_ffmpeg.get_ffmpeg_exe(),
                        "-v",
                        "error",
                        "-y",
                        "-i",
                        str(raw),
                        "-vf",
                        f"crop={w}:{h}:{x}:{y}",
                        "-an",
                        "-c:v",
                        "libx264",
                        "-crf",
                        "18",
                        "-pix_fmt",
                        "yuv420p",
                        str(temporary),
                    ],
                    check=True,
                    timeout=120,
                )
                receipt["view"] = inspect_video(temporary, item["frames"], [w, h])
                temporary.replace(view)
                receipt.update(status="ready", error=None)
            except Exception as exc:
                receipt["error"] = f"{type(exc).__name__}: {exc}"
                receipt["retryable"] = infrastructure_error(exc)
            finally:
                signal.alarm(0)
                receipt["seconds"] = time.monotonic() - started
                receipt["finished_unix_s"] = time.time()
                receipt["wan_expert_block_calls"] = dict(expert_calls)
                receipt["peak_allocated_bytes"] = torch.cuda.max_memory_allocated()
                receipt["peak_reserved_bytes"] = torch.cuda.max_memory_reserved()
                atomic_json(record_path, receipt)
                print(
                    json.dumps(
                        {
                            "event": "finished",
                            "configuration": cid,
                            "key": key,
                            "status": receipt["status"],
                            "seconds": receipt["seconds"],
                            "error": receipt["error"],
                        }
                    ),
                    flush=True,
                )
            if receipt.get("retryable"):
                print(
                    json.dumps(
                        {"event": "infrastructure_error", "key": key, "error": receipt["error"]}
                    ),
                    flush=True,
                )
                raise SystemExit(75)
            consecutive_failures = 0 if receipt["status"] == "ready" else consecutive_failures + 1
            if receipt["status"] != "ready":
                torch.cuda.empty_cache()
            if consecutive_failures >= 3:
                raise RuntimeError("three consecutive failed attempts; inspect before continuing")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare")
    prep.add_argument("--manifest", action="append", type=Path, required=True)
    prep.add_argument("--checkpoints", type=Path, required=True)
    prep.add_argument("--out", type=Path, required=True)
    prep.add_argument("--configuration", action="append", required=True)
    prep.add_argument("--family", action="append")
    prep.add_argument("--smoke-key", action="append", default=[])
    run = sub.add_parser("generate")
    for arg in ["inputs", "identity", "assets", "out"]:
        run.add_argument("--" + arg, type=Path, required=True)
    run.add_argument("--arch", choices=["wan", "ltx"], required=True)
    run.add_argument("--shard", type=int, default=0)
    run.add_argument("--shards", type=int, default=1)
    run.add_argument("--smoke", action="store_true")
    run.add_argument("--key", action="append", default=[], help="restrict to these item keys")
    run.add_argument(
        "--configuration", action="append", default=[], help="restrict to these checkpoints"
    )
    args = p.parse_args()
    if args.command == "prepare":
        result = prepare(
            args.manifest,
            args.checkpoints,
            args.out,
            args.configuration,
            set(args.family) if args.family else None,
            args.smoke_key,
        )
        print(
            json.dumps(
                {"items": len(result["items"]), "configurations": len(result["configurations"])}
            )
        )
    else:
        generate(args)


if __name__ == "__main__":
    main()
