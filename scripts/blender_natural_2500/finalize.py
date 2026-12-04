#!/usr/bin/env python3
"""Validate GPU candidates in finite CPU jobs before publishing completed videos."""

from __future__ import annotations

import argparse
import gzip
import json
import os
import shutil
import time
from pathlib import Path

from verify import verify_render
from worker import digest, publish, read, write


def finalize_one(root: Path, bundle: str, key: str, scratch: Path) -> dict:
    """Hash-check a staged candidate, measure it, then publish completion last."""
    candidate = root / "pending-verification" / key
    destination = root / "videos" / key
    marker = candidate / "complete.json"
    before = marker.read_bytes()
    metadata = json.loads(before)
    if metadata.get("bundle_id") != bundle or metadata.get("status") != "awaiting_verification":
        raise ValueError("Candidate provenance or phase mismatch")
    family, sample, variant = key.split("/")
    if (metadata["family"], metadata["sample"], str(metadata["variant"])) != (
        family,
        sample,
        variant,
    ):
        raise ValueError("Candidate identity differs from queue key")
    complete = destination / "complete.json"
    if complete.is_file():
        old = read(complete)
        if (
            old.get("bundle_id") == bundle
            and old.get("source_fingerprint") == metadata["source_fingerprint"]
            and old.get("video_verified")
            and old.get("status") == "rendered"
            and old.get("files")
            and all(
                (destination / n).is_file() and (destination / n).stat().st_size == v["bytes"]
                for n, v in old["files"].items()
            )
        ):
            return {"key": key, "status": "already_verified"}
    local = scratch / "candidate"
    shutil.rmtree(local, ignore_errors=True)
    local.mkdir(parents=True)
    required = {"video.mp4", "plan.json", "render.json"}
    if not required.issubset(metadata.get("files", {})):
        raise ValueError("Candidate is missing required render artifacts")
    for name, expected in metadata["files"].items():
        if Path(name).name != name or name == "complete.json":
            raise ValueError("Invalid candidate artifact name")
        target = local / name
        shutil.copyfile(candidate / name, target)
        if target.stat().st_size != expected["bytes"] or digest(target) != expected["sha256"]:
            raise ValueError(f"Candidate artifact hash mismatch: {name}")
    if marker.read_bytes() != before:
        raise ValueError("Candidate changed during validation copy")
    if digest(local / "plan.json") != metadata["plan_sha256"]:
        raise ValueError("Candidate plan identity mismatch")
    (local / "complete.json").write_bytes(before)
    source = Path(metadata["source_state"]).resolve()
    allowed = [Path("/outputs/bench500-blender/state"), root.resolve()]
    if source.name != "state.json" or not any(source.is_relative_to(p) for p in allowed):
        raise ValueError("Source state lies outside campaign/source roots")
    state_local = scratch / "state" / family / sample
    state_local.mkdir(parents=True, exist_ok=True)
    for name in ["state.json", "masks.npz"]:
        target = state_local / name
        expected_hash = metadata["source_fingerprint"][name]
        if not target.exists() or digest(target) != expected_hash:
            shutil.copyfile(source.with_name(name), target)
        if digest(target) != expected_hash:
            raise ValueError(f"Source identity mismatch: {name}")
    expected_contract = metadata["source_fingerprint"].get("geometry_contract")
    if expected_contract and digest(local / "source-contract.json") != expected_contract:
        raise ValueError("Source geometry contract changed")
    measurements = verify_render(
        local, local / "plan.json", state_local / "state.json", check_video=True
    )
    if measurements.get("status") == "error":
        raise RuntimeError(f"Geometry measurement failed: {measurements.get('error')}")
    video = measurements.get("video", {})
    if not video.get("format_verified") or video.get("black_frames"):
        raise RuntimeError(f"Encoded video validation failed: {video}")
    write(local / "geometry-measurements.json", measurements)
    if (local / "render.log").exists():
        with (local / "render.log").open("rb") as src:
            with gzip.open(local / "render.log.gz", "wb", compresslevel=5) as dst:
                shutil.copyfileobj(src, dst)
        (local / "render.log").unlink()
    (local / "complete.json").unlink()
    metadata = {k: v for k, v in metadata.items() if k not in {"files", "completed_unix"}}
    metadata.update(
        status="rendered",
        video_verified=True,
        geometry_measurements=measurements["status"],
        geometry_findings=measurements.get("finding_counts", {}),
        verification_worker=os.environ.get("POD_NAME"),
        verification_completed_unix=time.time(),
    )
    publish(local, destination, metadata)
    (destination / "failure.json").unlink(missing_ok=True)
    (destination / "blocked.json").unlink(missing_ok=True)
    return {"key": key, "status": "rendered"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign-root", type=Path, required=True)
    parser.add_argument("--bundle-id", required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--shard-index", type=int, required=True)
    parser.add_argument("--shards", type=int, required=True)
    args = parser.parse_args()
    ns = Path("/var/run/secrets/kubernetes.io/serviceaccount/namespace").read_text().strip()
    if ns != "svcl-self-improve":
        raise RuntimeError("Verification publication is restricted to the campaign namespace")
    if not 0 <= args.shard_index < args.shards:
        raise ValueError("Invalid verification shard")
    keys = list(dict.fromkeys(filter(None, os.environ["BN2500_SELECT_UNITS"].split(","))))
    if any(len(k.split("/")) != 3 or ".." in k or k.startswith("/") for k in keys):
        raise ValueError("Invalid queue key")
    name = os.environ.get("POD_NAME", f"shard-{args.shard_index}")
    ledger = args.campaign_root / "progress" / f"verification-{args.bundle_id[:10]}-{name}.json"
    rows = []
    for i, key in enumerate(keys):
        if i % args.shards != args.shard_index:
            continue
        start = time.time()
        try:
            record = finalize_one(args.campaign_root, args.bundle_id, key, args.scratch)
        except Exception as exc:
            record = {"key": key, "status": "failed", "error": f"{type(exc).__name__}: {exc}"}
        record["elapsed_s"] = round(time.time() - start, 2)
        rows.append(record)
        write(ledger, {"bundle_id": args.bundle_id, "units": rows, "updated_unix": time.time()})
        print(json.dumps(record), flush=True)
    return int(any(r["status"] == "failed" for r in rows))


if __name__ == "__main__":
    raise SystemExit(main())
