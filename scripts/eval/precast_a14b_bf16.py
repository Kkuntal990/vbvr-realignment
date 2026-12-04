"""Precast the Wan2.2-I2V-A14B fp32 expert shards to bf16, bit-exact with DiffSynth's load cast.

The A14B run loads both experts through DiffSynth a205acb's offload path:
``ModelPool.load_model_file`` -> ``load_model(use_disk_map=True)`` -> ``DiskMap(path, "cpu",
torch_dtype=bfloat16)``, whose ``__getitem__`` reads each fp32 tensor with ``safe_open.get_tensor``
and casts it with ``Tensor.to(torch.bfloat16)`` on the CPU. Model detection hashes tensor names and
shapes only (``hash_model_file``), never dtypes. Storing the cast once therefore halves the bytes a
GPU pod reads (57 GB instead of 115 GB) without changing one loaded value.

Per source shard: one sequential, parallel read of the fp32 file with its sha256 checked against
the model identity in the same pass; every tensor cast with the loader's call and streamed to a
bf16 safetensors file in a staging directory. The copy is then read back cold (page cache dropped)
and hashed, and loaded through DiffSynth's own ``DiskMap``: every tensor's dtype, shape and bytes
must equal the cast. On the first ``--sample-shards`` shards, ~256 MB of the copy is also loaded
cold through ``DiskMap`` (the old mmap load path's throughput), and ~1 GiB of the ORIGINAL fp32
tensors is loaded through ``DiskMap`` with the loader's own cast and compared with the copy. Both
are bounded: a full cold mmap read on cephfs runs at a few MB/s with the CPU idle (11-25: >35 min
for one 5 GB shard on a remote node). Only a verified shard is moved into place. A cgroup sampler
records memory and CPU use for sizing later pods.

Usage (in-pod)::

    python precast_a14b_bf16.py --identity model-identity-wan.json \
        --diffsynth /tmp/DiffSynth-Studio-<sha> --dst /outputs/models/Wan2.2-I2V-A14B-bf16 \
        --report /outputs/<run>/bf16-precast
"""

import argparse
import copy
import gc
import hashlib
import importlib.util
import json
import logging
import math
import os
import platform
import re
import resource
import struct
import sys
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import torch

logger = logging.getLogger(__name__)

CHUNK = 16 * 1024**2
IN_FLIGHT = 16
EXPERTS = ("high_noise_model", "low_noise_model")
SHARD = re.compile(r"^(high|low)_noise_model/diffusion_pytorch_model[^/]*\.safetensors$")
DTYPES = {"F32": torch.float32, "F16": torch.float16, "BF16": torch.bfloat16}


def atomic_json(path: Path, value: object) -> None:
    """Write JSON through a temporary file and rename it into place."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(value, indent=1, sort_keys=True))
    os.replace(tmp, path)


def sha256_file(path: Path) -> str:
    """Return the sha256 of a small file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_module(name: str, path: Path) -> object:
    """Import one DiffSynth source file directly, without running the package ``__init__``."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def blocks(fd: int, size: int):
    """Yield a file's bytes in order, keeping IN_FLIGHT parallel CHUNK-sized preads ahead."""
    offset, pending = 0, deque()
    with ThreadPoolExecutor(max_workers=IN_FLIGHT) as pool:
        while offset < size or pending:
            while offset < size and len(pending) < IN_FLIGHT:
                length = min(CHUNK, size - offset)
                pending.append((length, pool.submit(os.pread, fd, length, offset)))
                offset += length
            length, future = pending.popleft()
            block = future.result()
            if len(block) != length:
                raise OSError("short read")
            yield block


class OrderedReader:
    """Hand out exact byte counts from the parallel block stream, hashing every block in order."""

    def __init__(self, fd: int, size: int) -> None:
        self.sha = hashlib.sha256()
        self._blocks = blocks(fd, size)
        self._view = memoryview(b"")

    def read(self, n: int) -> bytearray:
        """Return the next ``n`` bytes of the file."""
        out, filled = bytearray(n), 0
        while filled < n:
            if not len(self._view):
                block = next(self._blocks, None)
                if block is None:
                    raise ValueError("file ends before its header says")
                self.sha.update(block)
                self._view = memoryview(block)
            take = min(n - filled, len(self._view))
            out[filled : filled + take] = self._view[:take]
            self._view = self._view[take:]
            filled += take
        return out

    def finish(self) -> str:
        """Require that the whole file was consumed and return its sha256."""
        if len(self._view) or next(self._blocks, None) is not None:
            raise ValueError("bytes after the last tensor")
        return self.sha.hexdigest()


def hash_cold(path: Path) -> tuple[str, float]:
    """Drop the file's cached pages, then sha256 it with one parallel sequential read."""
    drop_cache(path)
    started = time.monotonic()
    fd = os.open(path, os.O_RDONLY)
    try:
        sha = hashlib.sha256()
        for block in blocks(fd, os.fstat(fd).st_size):
            sha.update(block)
    finally:
        os.close(fd)
    return sha.hexdigest(), time.monotonic() - started


def drop_cache(path: Path) -> None:
    """Ask the kernel to drop this file's clean cached pages, so the next read is cold."""
    fd = os.open(path, os.O_RDONLY)
    try:
        os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
    finally:
        os.close(fd)


def tensor_bytes(tensor: torch.Tensor) -> np.ndarray:
    """Return a bf16 tensor's raw little-endian bytes as a flat uint8 array (no copy)."""
    return tensor.contiguous().view(torch.int16).numpy().reshape(-1).view(np.uint8)


def digest(tensor: torch.Tensor) -> list:
    """Dtype, shape and sha256 of a tensor's bytes: what two loads must agree on."""
    return [str(tensor.dtype), list(tensor.shape), hashlib.sha256(tensor_bytes(tensor)).hexdigest()]


def read_header(reader: OrderedReader, size: int) -> tuple[dict | None, list, int]:
    """Parse a safetensors header; return its metadata, entries in data order, and data start."""
    (length,) = struct.unpack("<Q", bytes(reader.read(8)))
    if length > 100 * 1024**2:
        raise ValueError("implausible safetensors header")
    header = json.loads(bytes(reader.read(length)))
    meta = header.pop("__metadata__", None)
    entries = sorted(header.items(), key=lambda kv: kv[1]["data_offsets"][0])
    position = 0
    for _, entry in entries:
        start, end = entry["data_offsets"]
        if start != position or end < start:
            raise ValueError("tensors are not contiguous")
        position = end
    if 8 + length + position != size:
        raise ValueError("file size disagrees with its header")
    return meta, entries, 8 + length


def bf16_header(meta: dict | None, entries: list) -> bytes:
    """Serialise the bf16 copy's header: same names, shapes and order; dtype BF16."""
    out, position = {}, 0
    for name, entry in entries:
        nbytes = 2 * math.prod(entry["shape"])
        out[name] = {
            "dtype": "BF16",
            "shape": entry["shape"],
            "data_offsets": [position, position + nbytes],
        }
        position += nbytes
    if meta is not None:
        out["__metadata__"] = meta
    raw = json.dumps(out, separators=(",", ":")).encode()
    raw += b" " * (-len(raw) % 8)
    return struct.pack("<Q", len(raw)) + raw


def loader_cast(raw: bytearray, entry: dict) -> tuple[torch.Tensor, int]:
    """Rebuild a stored tensor from its bytes; cast it exactly as ``DiskMap.__getitem__`` does."""
    dtype = DTYPES[entry["dtype"]]
    if raw:
        source = torch.frombuffer(raw, dtype=dtype).reshape(entry["shape"])
    else:
        source = torch.empty(entry["shape"], dtype=dtype)
    nonfinite = int((~torch.isfinite(source)).sum())
    return source.to(torch.bfloat16), nonfinite


def loader_digests(
    disk_map_class: type, path: Path, names: list | None = None
) -> tuple[dict, float]:
    """Load tensors of one file (all, or ``names``) through DiffSynth's DiskMap and digest them."""
    started = time.monotonic()
    disk_map = disk_map_class(str(path), "cpu", torch_dtype=torch.bfloat16)
    out = {name: digest(disk_map[name]) for name in (names if names is not None else disk_map)}
    del disk_map
    gc.collect()
    return out, time.monotonic() - started


def compare(expected: dict, got: dict, what: str) -> None:
    """Raise unless two digest maps agree on every tensor name, dtype, shape and byte."""
    if expected.keys() != got.keys():
        raise ValueError(f"{what}: tensor names differ")
    bad = [name for name in expected if expected[name] != got[name]]
    if bad:
        raise ValueError(f"{what}: {len(bad)} tensors differ, e.g. {bad[:3]}")


class CgroupSampler(threading.Thread):
    """Sample this container's cgroup memory and CPU every ``period`` seconds."""

    def __init__(self, period: float = 30.0) -> None:
        super().__init__(daemon=True)
        self.period, self.samples, self._halt = period, [], threading.Event()
        self.root = Path("/sys/fs/cgroup")

    def read(self) -> dict:
        """Return one sample: memory.current, anon/file split, cumulative CPU and throttling."""
        sample = {"t": time.time()}
        pages = int(Path("/proc/self/statm").read_text().split()[1])
        sample["rss"] = pages * resource.getpagesize()
        try:
            sample["memory_current"] = int((self.root / "memory.current").read_text())
            stat = dict(
                line.split() for line in (self.root / "memory.stat").read_text().splitlines()
            )
            for key in ("anon", "file", "file_dirty", "active_file", "inactive_file"):
                sample[key] = int(stat.get(key, 0))
            cpu = dict(line.split() for line in (self.root / "cpu.stat").read_text().splitlines())
            for key in ("usage_usec", "throttled_usec", "nr_throttled"):
                sample[key] = int(cpu.get(key, 0))
        except OSError as error:
            sample["error"] = str(error)
        return sample

    def run(self) -> None:
        while not self._halt.wait(self.period):
            self.samples.append(self.read())

    def stop(self) -> None:
        self._halt.set()


def precast_shard(src: Path, staging: Path, source_entry: dict) -> dict:
    """Stream one fp32 shard into a bf16 copy; verify the source sha256 in the same read."""
    started = time.monotonic()
    out_sha, digests, nonfinite_source, nonfinite_cast = hashlib.sha256(), {}, 0, 0
    fd = os.open(src, os.O_RDONLY)
    try:
        size = os.fstat(fd).st_size
        reader = OrderedReader(fd, size)
        meta, entries, data_start = read_header(reader, size)
        head = bf16_header(meta, entries)
        staging.parent.mkdir(parents=True, exist_ok=True)
        with staging.open("wb") as out:
            out.write(head)
            out_sha.update(head)
            for name, entry in entries:
                start, end = entry["data_offsets"]
                cast, bad = loader_cast(reader.read(end - start), entry)
                nonfinite_source += bad
                nonfinite_cast += int((~torch.isfinite(cast)).sum())
                data = tensor_bytes(cast)
                out.write(data)
                out_sha.update(data)
                digests[name] = [
                    str(cast.dtype),
                    list(cast.shape),
                    hashlib.sha256(data).hexdigest(),
                ]
            out.flush()
            os.fsync(out.fileno())
        source_sha = reader.finish()
    finally:
        os.close(fd)
    if source_sha != source_entry["sha256"]:
        raise ValueError(f"{src}: sha256 differs from the model identity")
    stat = src.stat()
    if (stat.st_size, stat.st_mtime_ns) != (source_entry["bytes"], source_entry["mtime_ns"]):
        raise ValueError(f"{src}: changed after CPU verification")
    seconds = time.monotonic() - started
    return {
        "source": str(src),
        "source_bytes": size,
        "source_sha256": source_sha,
        "source_dtypes": sorted({entry["dtype"] for _, entry in entries}),
        "tensors": len(entries),
        "nonfinite_source": nonfinite_source,
        "nonfinite_cast": nonfinite_cast,
        "bytes": staging.stat().st_size,
        "sha256": out_sha.hexdigest(),
        "precast_seconds": seconds,
        "precast_source_mb_s": size / seconds / 1e6,
        "digests": digests,
        "source_ranges": {
            name: [data_start + e["data_offsets"][0], data_start + e["data_offsets"][1]]
            for name, e in entries
        },
    }


def spread_sample(ranges: dict, budget: int, scale: float = 1.0) -> list:
    """Pick tensors spread evenly through a file, up to ``budget`` bytes (source bytes x scale)."""
    names = sorted(ranges, key=lambda n: ranges[n][0])
    step, picked, total = max(1, len(names) // 64), [], 0
    for name in names[::step]:
        nbytes = int((ranges[name][1] - ranges[name][0]) * scale)
        if nbytes and total + nbytes <= budget:
            picked.append(name)
            total += nbytes
    return picked


def warm_ranges(path: Path, ranges: list) -> float:
    """Read byte ranges with parallel preads so the next mmap of them is served from cache."""
    started = time.monotonic()
    fd = os.open(path, os.O_RDONLY)
    try:
        jobs = [
            (offset, min(CHUNK, end - offset))
            for start, end in ranges
            for offset in range(start, end, CHUNK)
        ]
        with ThreadPoolExecutor(max_workers=IN_FLIGHT) as pool:
            for (offset, length), block in zip(
                jobs, pool.map(lambda job: os.pread(fd, job[1], job[0]), jobs)
            ):
                if len(block) != length:
                    raise OSError(f"short read at {offset}")
    finally:
        os.close(fd)
    return time.monotonic() - started


def verify_shard(record: dict, staging: Path, disk_map_class: type, sample: bool) -> dict:
    """Check the written copy cold on disk and through DiffSynth's loader, before it is used.

    Every shard: the copy is re-read cold and must hash to the bytes written, then every tensor is
    loaded through DiskMap and must equal the cast. Sample shards add two bounded checks: a cold
    DiskMap read of ~256 MB of the copy (the old mmap load path's throughput), and the loader's own
    cast of ~1 GiB of the ORIGINAL fp32 tensors (pre-read into cache) against the copy.
    """
    checks = {}
    src = Path(record["source"])
    if sample:
        names = spread_sample(record["source_ranges"], 256 * 1024**2, scale=0.5)
        drop_cache(staging)
        got, seconds = loader_digests(disk_map_class, staging, names)
        compare({n: record["digests"][n] for n in names}, got, "DiskMap(bf16 copy, cold)")
        nbytes = sum(r[1] - r[0] for n, r in record["source_ranges"].items() if n in got) // 2
        checks["diskmap_bf16_cold_sample"] = {
            "tensors": len(names),
            "bytes": nbytes,
            "seconds": seconds,
            "mb_s": nbytes / seconds / 1e6,
        }
    sha, seconds = hash_cold(staging)
    if sha != record["sha256"]:
        raise ValueError(f"{staging}: bytes on disk differ from bytes written")
    checks["pread_bf16_cold"] = {"seconds": seconds, "mb_s": record["bytes"] / seconds / 1e6}
    got, seconds = loader_digests(disk_map_class, staging)
    compare(record["digests"], got, "DiskMap(bf16 copy, after read)")
    checks["diskmap_bf16_warm"] = {"seconds": seconds, "mb_s": record["bytes"] / seconds / 1e6}
    drop_cache(staging)
    if sample:
        names = spread_sample(record["source_ranges"], 1024**3)
        ranges = [record["source_ranges"][n] for n in names]
        warm_seconds = warm_ranges(src, ranges)
        got, seconds = loader_digests(disk_map_class, src, names)
        compare({n: record["digests"][n] for n in names}, got, "DiskMap(fp32 original -> bf16)")
        checks["diskmap_fp32_sample"] = {
            "tensors": len(names),
            "source_bytes": sum(r[1] - r[0] for r in ranges),
            "warm_seconds": warm_seconds,
            "seconds": seconds,
        }
    drop_cache(src)
    return checks


def build_aux(src_dir: Path, dst: Path, records: dict) -> list:
    """Symlink every non-shard entry to the original; rewrite shard indexes for the bf16 sizes."""
    made = []
    for entry in sorted(src_dir.iterdir()):
        if entry.name in EXPERTS:
            continue
        link = dst / entry.name
        if not link.exists() and not link.is_symlink():
            link.symlink_to(entry)
            made.append({"link": str(link), "target": str(entry)})
    for expert in EXPERTS:
        for entry in sorted((src_dir / expert).iterdir()):
            target = dst / expert / entry.name
            if f"{expert}/{entry.name}" in records:
                continue
            if entry.name.endswith(".safetensors.index.json"):
                index = json.loads(entry.read_text())
                total = sum(r["bytes"] for k, r in records.items() if k.startswith(expert + "/"))
                index.setdefault("metadata", {})["total_size"] = total
                index["metadata"]["precast"] = "bf16 copy of the fp32 shards; weight_map unchanged"
                tmp = target.with_name(target.name + ".tmp")
                tmp.write_text(json.dumps(index, indent=2))
                os.replace(tmp, target)
                made.append({"rewritten": str(target), "total_size": total})
            elif not target.exists() and not target.is_symlink():
                target.symlink_to(entry)
                made.append({"link": str(target), "target": str(entry)})
    return made


def bf16_identity(identity: dict, dst: Path, records: dict, provenance: dict) -> dict:
    """Copy the model identity, pointing at the bf16 directory with the copies' bytes and hashes."""
    out = copy.deepcopy(identity)
    wan = out["models"]["wan"]
    wan["directory"] = str(dst)
    for entry in wan["files"]:
        path = dst / entry["path"]
        stat = path.stat()
        if entry["path"] in records:
            record = records[entry["path"]]
            entry["derived_from_sha256"] = entry["sha256"]
            entry.update(bytes=record["bytes"], sha256=record["sha256"], mtime_ns=stat.st_mtime_ns)
        elif path.name.endswith(".safetensors.index.json") and not path.is_symlink():
            entry["derived_from_sha256"] = entry["sha256"]
            entry.update(bytes=stat.st_size, sha256=sha256_file(path), mtime_ns=stat.st_mtime_ns)
        elif (stat.st_size, stat.st_mtime_ns) != (entry["bytes"], entry["mtime_ns"]):
            raise ValueError(f"{path}: file reached through a symlink does not match the identity")
    wan["precast"] = provenance
    return out


def main() -> None:
    """Precast both experts, verify every shard, and write the report and the bf16 identity."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--identity", type=Path, required=True)
    parser.add_argument(
        "--diffsynth", type=Path, required=True, help="DiffSynth-Studio source root"
    )
    parser.add_argument("--dst", type=Path, required=True, help="new bf16 model directory")
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument(
        "--sample-shards", type=int, default=1, help="shards given the cold fp32/bf16 loader checks"
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", stream=sys.stdout)
    if sys.byteorder != "little":
        raise SystemExit("safetensors bytes are little-endian; this host is not")
    torch.set_num_threads(1)

    disk_map_file = args.diffsynth / "diffsynth/core/vram/disk_map.py"
    loader_file = args.diffsynth / "diffsynth/core/loader/file.py"
    disk_map_class = load_module("diffsynth_disk_map", disk_map_file).DiskMap
    hash_model_file = load_module("diffsynth_loader_file", loader_file).hash_model_file

    identity = json.loads(args.identity.read_text())
    wan = identity["models"]["wan"]
    src_dir = Path(wan["directory"]).absolute()
    dst = args.dst
    if dst.resolve() == src_dir.resolve() or src_dir.resolve() in dst.resolve().parents:
        raise SystemExit("destination must be outside the source model directory")
    shards = {f["path"]: f for f in wan["files"] if SHARD.match(f["path"])}
    on_disk = {
        f"{e}/{p.name}"
        for e in EXPERTS
        for p in (src_dir / e).glob("diffusion_pytorch_model*.safetensors")
    }
    if not shards or set(shards) != on_disk:
        raise SystemExit(f"identity shards {sorted(shards)} != files on disk {sorted(on_disk)}")

    sampler = CgroupSampler()
    sampler.samples.append(sampler.read())
    sampler.start()
    started = time.monotonic()
    records = {}
    order = sorted(shards)
    for i, rel in enumerate(order):
        record_path = args.report / "shards" / (rel.replace("/", "__") + ".json")
        final = dst / rel
        if record_path.exists() and final.exists():
            record = json.loads(record_path.read_text())
            stat = final.stat()
            if (stat.st_size, stat.st_mtime_ns) == (record["bytes"], record["mtime_ns"]):
                logger.info("verified earlier, keeping: %s", rel)
                records[rel] = record
                continue
        staging = dst / ".staging" / rel
        logger.info(
            "precast %d/%d: %s (%.2f GB)", i + 1, len(order), rel, shards[rel]["bytes"] / 1e9
        )
        record = precast_shard(src_dir / rel, staging, shards[rel])
        logger.info(
            "  wrote %.2f GB at %.0f MB/s source",
            record["bytes"] / 1e9,
            record["precast_source_mb_s"],
        )
        record["checks"] = verify_shard(
            record, staging, disk_map_class, sample=i < args.sample_shards
        )
        logger.info("  verified: %s", json.dumps(record["checks"]))
        final.parent.mkdir(parents=True, exist_ok=True)
        os.replace(staging, final)
        record["mtime_ns"] = final.stat().st_mtime_ns
        record["usage_at_end"] = sampler.read()
        atomic_json(record_path, record)
        records[rel] = record

    model_hashes = {}
    for expert in EXPERTS:
        rels = [r for r in order if r.startswith(expert + "/")]
        source_hash = hash_model_file([str(src_dir / r) for r in rels])
        copy_hash = hash_model_file([str(dst / r) for r in rels])
        if source_hash != copy_hash:
            raise ValueError(
                f"{expert}: DiffSynth model hash changed ({source_hash} -> {copy_hash})"
            )
        model_hashes[expert] = source_hash
    aux = build_aux(src_dir, dst, records)
    staging_root = dst / ".staging"
    if staging_root.exists() and not any(p.is_file() for p in staging_root.rglob("*")):
        for p in sorted(staging_root.rglob("*"), reverse=True):
            p.rmdir()
        staging_root.rmdir()

    provenance = {
        "derived_from": str(src_dir),
        "cast": "torch.Tensor.to(torch.bfloat16) on CPU, as DiffSynth DiskMap.__getitem__",
        "diffsynth_commit": os.environ.get("DIFFSYNTH_COMMIT"),
        "diffsynth_files": {str(p): sha256_file(p) for p in (disk_map_file, loader_file)},
        "torch": torch.__version__,
        "numpy": np.__version__,
        "script_sha256": sha256_file(Path(__file__)),
        "model_hashes": model_hashes,
    }
    new_identity = bf16_identity(identity, dst, records, provenance)
    atomic_json(args.report / "model-identity-wan-bf16.json", new_identity)

    sampler.stop()
    sampler.samples.append(sampler.read())
    cpu_model = next(
        (
            line.split(":", 1)[1].strip()
            for line in Path("/proc/cpuinfo").read_text().splitlines()
            if line.startswith("model name")
        ),
        None,
    )
    peak = Path("/sys/fs/cgroup/memory.peak")
    summary = {
        "ok": True,
        "seconds": time.monotonic() - started,
        "source_bytes": sum(r["source_bytes"] for r in records.values()),
        "bytes": sum(r["bytes"] for r in records.values()),
        "tensors": sum(r["tensors"] for r in records.values()),
        "nonfinite_source": sum(r["nonfinite_source"] for r in records.values()),
        "nonfinite_cast": sum(r["nonfinite_cast"] for r in records.values()),
        "provenance": provenance,
        "aux": aux,
        "shards": {
            k: {kk: vv for kk, vv in r.items() if kk not in ("digests", "source_ranges")}
            for k, r in records.items()
        },
        "host": {"hostname": platform.node(), "cpu": cpu_model, "python": sys.version},
        "max_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        "cgroup_memory_peak": int(peak.read_text()) if peak.exists() else None,
        "cgroup_samples": sampler.samples,
    }
    atomic_json(args.report / "report.json", summary)
    logger.info(
        "DONE: %d shards, %.1f GB -> %.1f GB in %.0f s; peak cgroup memory %s",
        len(records),
        summary["source_bytes"] / 1e9,
        summary["bytes"] / 1e9,
        summary["seconds"],
        summary["cgroup_memory_peak"],
    )


if __name__ == "__main__":
    main()
