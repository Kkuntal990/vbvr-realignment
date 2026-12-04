#!/usr/bin/env python3
"""Resumable namespace-only renderer; node-local frames, atomic shared publication."""

from __future__ import annotations

import argparse
import ctypes
import gzip
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import time
import traceback
import uuid
from pathlib import Path

from prompt import rendered_prompt
from verify import verify_render

PUBLICATION_ID = uuid.uuid4().hex[:12]


def check_cuda_driver():
    """Reject broken GPU allocations before taking any shared render claims."""
    cuda = ctypes.CDLL("libcuda.so.1")
    code = cuda.cuInit(0)
    if code:
        raise RuntimeError(f"CUDA startup check failed: cuInit returned {code}")
    count = ctypes.c_int()
    code = cuda.cuDeviceGetCount(ctypes.byref(count))
    if code or count.value < 1:
        raise RuntimeError(f"CUDA startup check failed: code={code}, devices={count.value}")
    print(f"CUDA_DRIVER_READY devices={count.value}", flush=True)


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{PUBLICATION_ID}.tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(path)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for part in iter(lambda: f.read(1 << 20), b""):
            h.update(part)
    return h.hexdigest()


def source_identity(source, contract):
    identity = {
        name: digest(source / name) if (source / name).exists() else None
        for name in ("state.json", "masks.npz")
    }
    if contract is not None:
        identity["geometry_contract"] = digest(contract) if contract.exists() else None
    return identity


def publish(local, dest, metadata):
    dest.mkdir(parents=True, exist_ok=True)
    files = {}
    for path in sorted(local.iterdir()):
        if not path.is_file() or path.name.startswith("."):
            continue
        target = dest / path.name
        tmp = target.with_name(target.name + f".{PUBLICATION_ID}.tmp")
        shutil.copyfile(path, tmp)
        actual = digest(tmp)
        expected = digest(path)
        if actual != expected:
            raise RuntimeError(f"Publication hash mismatch {path.name}")
        tmp.replace(target)
        files[path.name] = {"bytes": target.stat().st_size, "sha256": actual}
    # Completion is written last. Rendered is deliberately distinct from accepted.
    write(dest / "complete.json", {**metadata, "files": files, "completed_unix": time.time()})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--campaign-root", type=Path, required=True)
    p.add_argument("--bundle-root", type=Path, required=True)
    p.add_argument("--shard-index", type=int, required=True)
    p.add_argument("--shards", type=int, required=True)
    p.add_argument("--phase", choices=("probe", "full"), required=True)
    p.add_argument("--limit", type=int)
    args = p.parse_args()
    if not Path("/var/run/secrets/kubernetes.io/serviceaccount/namespace").exists():
        raise RuntimeError("Rendering is authorized only on Kubernetes pods/jobs")
    namespace = Path("/var/run/secrets/kubernetes.io/serviceaccount/namespace").read_text().strip()
    if namespace != "svcl-self-improve":
        raise RuntimeError(f"Wrong namespace {namespace}")
    check_cuda_driver()
    if not 0 <= args.shard_index < args.shards:
        raise ValueError("Invalid shard index")
    root = args.bundle_root
    inventory_path = root / "configs/blender_natural_2500/inventory.json"
    if not inventory_path.exists():
        inventory_path = (
            root / "outputs/blender-natural-2500-20260917/planning/family-inventory.json"
        )
    inventory = read(inventory_path)
    families = inventory["families"]
    if len(families) != 100 or sum(len(f["samples"]) for f in families) != 500:
        raise RuntimeError("Frozen inventory must contain100families/500samples")
    spec = importlib.util.spec_from_file_location(
        "natural_compile", Path(__file__).with_name("compile.py")
    )
    compiler = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(compiler)
    bundle_id = os.environ["BN2500_BUNDLE_SHA256"]
    scratch = Path(os.environ["BN2500_SCRATCH"]) / f"shard-{args.shard_index}"
    scratch.mkdir(parents=True, exist_ok=True)
    source_states = Path(os.environ["BN2500_STATE_ROOT"])
    repaired_states = args.campaign_root / "state"
    blender = os.environ["BLENDER_BIN"]
    assets = Path(os.environ["BN2500_ASSETS_ROOT"])
    worker_name = os.environ.get("POD_NAME") or os.environ.get("HOSTNAME", "worker")
    ledger = (
        args.campaign_root
        / "progress"
        / f"{args.phase}-{bundle_id[:10]}-{worker_name}-{args.shard_index:03d}.json"
    )
    summary = {
        "phase": args.phase,
        "bundle_id": bundle_id,
        "shard": args.shard_index,
        "namespace": namespace,
        "started_unix": time.time(),
        "rendered": 0,
        "skipped": 0,
        "blocked": 0,
        "failed": 0,
        "awaiting_verification": 0,
        "units": [],
    }
    total_index = -1
    compile_cache = {}
    handled = 0
    selected = set(filter(None, os.environ.get("BN2500_SELECT_UNITS", "").split(",")))
    shared_queue = os.environ.get("BN2500_SHARED_QUEUE") == "1"
    defer_verification = args.phase == "full" and os.environ.get("BN2500_DEFER_VERIFY") == "1"
    for family in families:
        family_id = family["family_id"]
        samples = (
            family["samples"][:1] if args.phase == "probe" and not selected else family["samples"]
        )
        for sample in samples:
            sid = sample["sample_id"]
            if selected and not any(f"{family_id}/{sid}/{d}" in selected for d in range(5)):
                continue
            src = repaired_states / family_id / sid
            if os.environ.get("BN2500_USE_EXPLICIT_STATE_ROOT") == "1":
                src = source_states / family_id / sid
                if not (src / "state.json").is_file():
                    raise FileNotFoundError(f"Pinned recovered state is missing: {src}")
            elif not (src / "state.json").exists():
                src = source_states / family_id / sid
            contract_name = {
                "G-273": "buoyancy.json",
                "O-23": "toppling_contract.json",
                "O-25": "modular-scene.json",
                "O-44": "tiles.json",
                "O-55": "O55geometry.json",
            }.get(family_id)
            contract = repaired_states / family_id / sid / contract_name if contract_name else None
            if family_id == "O-32":
                contract = root / "configs/blender_natural_2500/routes" / f"{sid}.json"
            # Do not make every worker read large mask archives for tasks owned
            # by other pods. Hash lazily after a claim, or to verify a completion.
            source_fingerprint = None
            for d in range(5):
                key = f"{family_id}/{sid}/{d}"
                if selected and key not in selected:
                    continue
                total_index += 1
                if not shared_queue and total_index % args.shards != args.shard_index:
                    continue
                if args.limit is not None and handled >= args.limit:
                    break
                handled += 1
                destination = (
                    args.campaign_root / ("probes" if args.phase == "probe" else "videos") / key
                )
                completed = destination / "complete.json"
                if completed.exists():
                    marker = read(completed)
                    if marker.get("bundle_id") == bundle_id and source_fingerprint is None:
                        source_fingerprint = source_identity(src, contract)
                    if (
                        marker.get("bundle_id") == bundle_id
                        and marker.get("source_fingerprint") == source_fingerprint
                        and marker.get("status")
                        in {
                            "probe",
                            "rendered",
                        }
                    ):
                        valid = all(
                            (destination / n).is_file()
                            and (destination / n).stat().st_size == v["bytes"]
                            for n, v in marker.get("files", {}).items()
                        )
                        if valid:
                            summary["skipped"] += 1
                            print("SKIP", key, flush=True)
                            continue
                pending_destination = args.campaign_root / "pending-verification" / key
                pending_marker = pending_destination / "complete.json"
                if defer_verification and pending_marker.is_file():
                    pending = read(pending_marker)
                    if source_fingerprint is None:
                        source_fingerprint = source_identity(src, contract)
                    if (
                        pending.get("status") == "awaiting_verification"
                        and pending.get("bundle_id") == bundle_id
                        and pending.get("source_fingerprint") == source_fingerprint
                        and pending.get("files")
                        and all(
                            (pending_destination / name).is_file()
                            and (pending_destination / name).stat().st_size == info["bytes"]
                            for name, info in pending["files"].items()
                        )
                    ):
                        summary["skipped"] += 1
                        print("SKIP_PENDING_VERIFICATION", key, flush=True)
                        continue
                claim = None
                if shared_queue:
                    claim = args.campaign_root / "claims" / args.phase / bundle_id / key
                    claim.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        claim.mkdir()
                    except FileExistsError:
                        # Never steal a running lease. A killed pod's claim is reconciled
                        # against Kubernetes pod state before any later retry.
                        continue
                    write(
                        claim / "owner.json",
                        {
                            "owner": PUBLICATION_ID,
                            "pod": os.environ.get("POD_NAME") or os.environ.get("HOSTNAME"),
                            "pod_uid": os.environ.get("POD_UID"),
                            "pod_name_source": "downward_api"
                            if os.environ.get("POD_NAME")
                            else "hostname_alias",
                            "hostname": os.environ.get("HOSTNAME"),
                            "created_unix": time.time(),
                            "key": key,
                        },
                    )
                local = scratch / "current"
                shutil.rmtree(local, ignore_errors=True)
                local.mkdir()
                record = {"key": key, "started_unix": time.time()}
                try:
                    if source_fingerprint is None:
                        source_fingerprint = source_identity(src, contract)
                    cache_key = (family_id, sid)
                    if cache_key not in compile_cache:
                        state_local = scratch / "state" / family_id / sid
                        state_local.mkdir(parents=True, exist_ok=True)
                        for name in ("state.json", "masks.npz"):
                            if not (src / name).is_file():
                                raise FileNotFoundError(src / name)
                            shutil.copyfile(src / name, state_local / name)
                        if contract is not None:
                            if not contract.is_file():
                                raise FileNotFoundError(f"Required geometry contract: {contract}")
                            shutil.copyfile(contract, state_local / contract.name)
                        plans = scratch / "plans" / family_id / sid
                        compiler.compile_sample(
                            state_local / "state.json",
                            root / "configs/blender_natural_2500/families" / f"{family_id}.json",
                            plans,
                            sample["prompt"],
                        )
                        compile_cache[cache_key] = plans
                    plan = read(compile_cache[cache_key] / f"{d}.json")
                    if contract is not None:
                        plan["geometry_contract"] = str(
                            scratch / "state" / family_id / sid / contract.name
                        )
                    write(local / "plan.json", plan)
                    if plan["status"] != "ready":
                        record.update(status="blocked", reasons=plan["natural_audit"]["refusals"])
                        write(destination / "blocked.json", {**record, "bundle_id": bundle_id})
                        summary["blocked"] += 1
                    else:
                        # Pin a shipped HDRI instead of retaining a missing historical map.
                        env = str(plan["natural_design"]["environment"])
                        outdoor = any(
                            k in env
                            for k in ("orchard", "park", "canal", "yard", "outdoor", "garden")
                        )
                        plan["world"]["hdri"] = (
                            "farmland_overcast_2k.hdr" if outdoor else "art_studio_2k.hdr"
                        )
                        plan["world"]["hdri_strength"] = 0.55
                        plan["world"]["sun"] = {"enabled": False}
                        write(local / "plan.json", plan)
                        (local / "natural_prompt.txt").write_text(plan["natural_prompt"] + "\n")
                        (local / "source_prompt.txt").write_text(plan["source_prompt"] + "\n")
                        # H.264 4:2:0 requires even dimensions; retain the native aspect
                        # ratio while selecting the nearest suitable long edge to 1280.
                        width, height = plan["output"]["width"], plan["output"]["height"]
                        render_size = 1280
                        while any(
                            round(v * render_size / max(width, height)) % 2 for v in (width, height)
                        ):
                            render_size -= 2
                            if render_size < 1200:
                                raise ValueError("No even render size near 1280 for source aspect")
                        command = [
                            blender,
                            "--background",
                            "--python-exit-code",
                            "1",
                            "--threads",
                            "6",
                            "--python",
                            str(
                                Path(__file__).with_name(plan.get("natural_renderer", "render.py"))
                            ),
                            "--",
                            "--plan",
                            str(local / "plan.json"),
                            "--out",
                            str(local),
                            "--assets-root",
                            str(assets),
                            "--device",
                            "optix",
                            "--threads",
                            "6",
                            "--preview-size",
                            str(render_size),
                            "--samples",
                            "48",
                        ]
                        if args.phase == "probe":
                            command.append("--probe")
                        print("RENDER", key, flush=True)
                        with (local / "render.log").open("w") as log:
                            result = subprocess.run(
                                command,
                                stdout=log,
                                stderr=subprocess.STDOUT,
                                timeout=7200,
                                check=False,
                            )
                        if result.returncode:
                            raise RuntimeError(f"Blender exited {result.returncode}")
                        report = read(local / "render.json")
                        expected = "probe" if args.phase == "probe" else "rendered"
                        if report.get("status") != expected:
                            raise RuntimeError(f"Unexpected render status {report.get('status')}")
                        if not report.get("enabled_devices"):
                            raise RuntimeError("GPU requested but CPU render detected")
                        final_prompt = rendered_prompt(plan, report)
                        (local / "natural_prompt.txt").write_text(
                            final_prompt["natural_prompt"] + "\n"
                        )
                        write(local / "prompt-audit.json", final_prompt)
                        if defer_verification:
                            if contract is not None:
                                shutil.copyfile(contract, local / "source-contract.json")
                            publish(
                                local,
                                pending_destination,
                                {
                                    "status": "awaiting_verification",
                                    "bundle_id": bundle_id,
                                    "namespace": namespace,
                                    "family": family_id,
                                    "sample": sid,
                                    "variant": d,
                                    "plan_sha256": digest(local / "plan.json"),
                                    "source_fingerprint": source_fingerprint,
                                    "source_state": str(src / "state.json"),
                                    "video_verified": False,
                                    "visual_review": "pending",
                                    "semantic_review": "pending",
                                },
                            )
                            record.update(status="awaiting_verification")
                            summary["awaiting_verification"] += 1
                            record["elapsed_s"] = round(time.time() - record["started_unix"], 2)
                            summary["units"].append(record)
                            summary["updated_unix"] = time.time()
                            write(ledger, summary)
                            print("AWAITING_CPU_VERIFICATION", key, flush=True)
                            continue
                        measurements = verify_render(
                            local,
                            plan_path=local / "plan.json",
                            state_path=scratch / "state" / family_id / sid / "state.json",
                            check_video=args.phase == "full",
                        )
                        write(local / "geometry-measurements.json", measurements)
                        if measurements.get("status") == "error":
                            raise RuntimeError(
                                f"Render measurement failed: {measurements.get('error')}"
                            )
                        if args.phase == "full":
                            video = measurements.get("video", {})
                            if not video.get("format_verified") or video.get("black_frames"):
                                raise RuntimeError(f"Full sequence validation failed: {video}")
                        metadata = {
                            "status": expected,
                            "bundle_id": bundle_id,
                            "namespace": namespace,
                            "family": family_id,
                            "sample": sid,
                            "variant": d,
                            "plan_sha256": digest(local / "plan.json"),
                            "source_fingerprint": source_fingerprint,
                            "visual_review": "pending",
                            "semantic_review": "pending",
                            "geometry_measurements": measurements["status"],
                            "geometry_findings": measurements.get("finding_counts", {}),
                            "video_verified": args.phase == "full",
                        }
                        # Cycles repeats progress per sample/frame; compress the complete
                        # successful log before PVC publication instead of transferring
                        # megabytes of repeated terminal progress for every short clip.
                        with (local / "render.log").open("rb") as source_log:
                            with gzip.open(
                                local / "render.log.gz", "wb", compresslevel=5
                            ) as zipped:
                                shutil.copyfileobj(source_log, zipped)
                        (local / "render.log").unlink()
                        publish(local, destination, metadata)
                        (destination / "blocked.json").unlink(missing_ok=True)
                        (destination / "failure.json").unlink(missing_ok=True)
                        summary["rendered"] += 1
                        record["status"] = expected
                except Exception as exc:
                    summary["failed"] += 1
                    record.update(
                        status="failed",
                        error=f"{type(exc).__name__}: {exc}",
                        traceback=traceback.format_exc(),
                    )
                    destination.mkdir(parents=True, exist_ok=True)
                    for name in (
                        "render.log",
                        "render.json",
                        "plan.json",
                        "geometry-measurements.json",
                    ):
                        if (local / name).is_file():
                            shutil.copyfile(local / name, destination / name)
                    write(destination / "failure.json", {**record, "bundle_id": bundle_id})
                    print("FAILED", key, record["error"], flush=True)
                finally:
                    if claim is not None:
                        shutil.rmtree(claim)
                record["elapsed_s"] = round(time.time() - record["started_unix"], 2)
                summary["units"].append(record)
                summary["updated_unix"] = time.time()
                write(ledger, summary)
    summary["finished_unix"] = time.time()
    write(ledger, summary)
    print(json.dumps({k: v for k, v in summary.items() if k != "units"}), flush=True)
    # Blocked units are explicit campaign work, not transient infrastructure errors. Retrying
    # a whole shard cannot repair them. Failed renders, in contrast, make the Job fail.
    return 1 if summary["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
