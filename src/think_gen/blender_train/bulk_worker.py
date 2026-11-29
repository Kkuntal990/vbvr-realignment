"""Bulk render worker: runs inside a bulk Job container (stdlib only, Python 3.10+).

Each pod runs ``LANES`` lanes; a lane repeatedly claims the next unfinished shard, renders
it with one Blender process, encodes and verifies every clip in the pod, and publishes one
tar and one sidecar per shard. Shards are claimed dynamically, so fast GPUs take more of
them and a preempted pod's shard is taken over once its heartbeat is stale.

Layout under ``$REMOTE/runs/$RUN_NAME``::

    jobs/<stem>.jsonl.gz       100 render jobs; stem = <rank>_<family>_<index>
    claims/<stem>/hb           heartbeat, touched every minute by the owning lane
    done/<stem>.json           written last; a shard with it is never rendered again
    out/<family>/<stem>.tar    <clip>/video.mp4 + manifest.json (+ frames/masks for audit clips)
    out/<family>/<stem>.jsonl  one row per clip: verifier result, controls, flags, timing
    halt/<family>              present -> lanes skip that family's shards (gates G4-G6)
    logs/<stem>.log            Blender log of the shard
"""

from __future__ import annotations

import gzip
import json
import os
import shutil
import socket
import subprocess
import tarfile
import threading
import time
from collections import Counter
from pathlib import Path

W = Path("/tmp/bt")
FFMPEG = "/usr/bin/ffmpeg"
STALE_S = int(os.environ.get("STALE_S", "2700"))
AUDIT_PER_SHARD = 1
AUDIT_PER_PILOT_SHARD = 4  # shards 0-1 of a family are its pilot (gate G4 sheet)
# Fresh Blender every N clips of a shard (0 = one Blender per shard). A persistent Blender grows
# ~80-100 MB per O-87 clip (dye sim), so a 100-clip shard OOMed 4-lane pods at 10 and 16 GiB.
CLIPS_PER_BLENDER = int(os.environ.get("CLIPS_PER_BLENDER", "0"))
POD = socket.gethostname()
NODE = os.environ.get("NODE_NAME", "?")
# A Blender error containing one of these is a GPU/driver fault of the node, not a clip
# defect: the shard is released for another pod and this pod stops taking work.
GPU_FAULTS = (
    "illegal address",
    "CUDA error",
    "cuda error",
    "OPTIX_ERROR",
    "out of memory",
    "Failed to create CUDA context",
    "System is out of GPU memory",
    # A node whose driver is broken fails at device init, before any clip (k8s-chase-ci-07,
    # 2026-11-26: "CUDA cuInit: Driver not initialized" marked 115 bulk3f shards done empty).
    "cuInit",
    "Driver not initialized",
    "no CUDA-capable device",
)

# Nautilus utilisation policy (owner, 2026-11-24, after several warning emails): a pod must keep
# its GPU above 40 % and use more than 20 % of its CPU/memory requests. The per-shard
# ``gpu_util_mean`` cannot show a violation: a hung shard never writes one, and start-up and
# drain time sit outside every shard. So the pod measures itself over its whole life
# (``podstats/<pod>.json``) and a governor acts on a rolling window:
#   below GOV_TARGET -> add a lane (up to MAX_LANES) while CPU, memory and GPU memory allow;
#   below GOV_FLOOR with no lane to add, for a full window -> stop claiming, drain and exit.
MAX_LANES = int(os.environ.get("MAX_LANES", os.environ.get("LANES", "3")))
GOV_WINDOW_S = int(os.environ.get("GOV_WINDOW_S", "1200"))
GOV_TARGET = float(os.environ.get("GOV_TARGET", "60"))
GOV_FLOOR = float(os.environ.get("GOV_FLOOR", "45"))
# Blender silent (no log line, no file written) this long = hung; the GPU then idles while
# the heartbeat keeps the claim alive, which is how a pod sat at 0 % for hours in bulk2.
HANG_S = int(os.environ.get("HANG_S", "900"))
ENCODE_TIMEOUT_S = 600
VERIFY_TIMEOUT_S = int(os.environ.get("VERIFY_TIMEOUT_S", "3600"))
# Fill lanes: GPU-light families are CPU-bound in a pod of their own (O-10/O-33/O-34/O-45 read
# 37-61 % GPU at 8 lanes with 8 of 8 cores busy), while main-family pods are GPU-bound
# (80-98 %) with 2-3 cores spare. FILL_LANES extra lanes claim from FILL_RUN (a run with the
# same design bundle) first and fall back to the main run once it is empty.
FILL_RUN = os.environ.get("FILL_RUN", "")
FILL_LANES = int(os.environ.get("FILL_LANES", "0") or 0)
MAIN_RUN: Path | None = None  # set by main(); bad-node marks always land here too


class GpuFault(RuntimeError):
    """The node's GPU failed (or hung) while rendering a shard."""


class Aborted(RuntimeError):
    """A render stopped because the pod is draining or faulted; its shard was released."""


class StartFailure(RuntimeError):
    """Blender exited non-zero before any clip left a manifest or error (an environment fault,
    not a design one: the runtime writes ``error.txt`` for every clip it fails). The shard was
    released, never published as done."""


def log(*a: object) -> None:
    """Print one flushed log line."""
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def _read(path: str) -> str | None:
    try:
        return Path(path).read_text().strip()
    except OSError:
        return None


def cgroup_cpu_usec() -> float | None:
    """CPU time used by this container so far, in microseconds (cgroup v2, then v1)."""
    s = _read("/sys/fs/cgroup/cpu.stat")
    if s:
        for line in s.splitlines():
            k, _, v = line.partition(" ")
            if k == "usage_usec":
                return float(v)
    v1 = _read("/sys/fs/cgroup/cpuacct/cpuacct.usage") or _read(
        "/sys/fs/cgroup/cpu,cpuacct/cpuacct.usage"
    )
    return float(v1) / 1000 if v1 else None


CGROUP_MEM = (
    ("/sys/fs/cgroup/memory.current", "/sys/fs/cgroup/memory.stat", "inactive_file"),
    (
        "/sys/fs/cgroup/memory/memory.usage_in_bytes",
        "/sys/fs/cgroup/memory/memory.stat",
        "total_inactive_file",
    ),
)


def cgroup_mem_bytes(files: tuple = CGROUP_MEM) -> float | None:
    """Working set of this container now: usage minus inactive page cache (cgroup v2, then v1).

    Raw usage counts the file cache of every frame and clip written to the PVC, which read
    0.84-0.98 of the request on the calibration fleet while ``kubectl top`` (cAdvisor's
    working set, the number Nautilus sees) read 0.29-0.51. The kernel drops that cache under
    pressure, so counting it only stopped the governor from adding lanes.
    """
    for usage, stat, key in files:
        v = _read(usage)
        if not v:
            continue
        inactive = 0.0
        for line in (_read(stat) or "").splitlines():
            name, _, n = line.partition(" ")
            if name == key:
                inactive = float(n)
        return max(float(v) - inactive, 0.0)
    return None


def _qty(env: str) -> float:
    """``REQ_CPU``/``REQ_MEM_GIB`` as injected by the manifest (0 when absent)."""
    try:
        return float(os.environ.get(env, "0"))
    except ValueError:
        return 0.0


class GpuSampler(threading.Thread):
    """Samples the pod's GPU (utilisation, memory) every 5 s and its CPU and memory use every
    30 s, for the whole life of the pod."""

    def __init__(self) -> None:
        super().__init__(daemon=True)
        self.samples: list[float] = []
        self.times: list[float] = []
        self.gpu_mem_mb: tuple[float, float] = (0.0, 0.0)  # used, total
        self.gpu_name = "?"
        self.cpu: list[tuple[float, float]] = []  # (time, cumulative usec)
        self.mem_gib: list[float] = []
        # Pod start (set first thing by the pod script), so start-up counts as idle time.
        self.t_start = float(os.environ.get("POD_T0") or time.time())

    def run(self) -> None:
        n = 0
        while True:
            try:
                out = subprocess.check_output(
                    [
                        "nvidia-smi",
                        "--query-gpu=utilization.gpu,memory.used,memory.total,name",
                        "--format=csv,noheader,nounits",
                    ],
                    text=True,
                    timeout=30,
                )
                first = out.strip().splitlines()[0]
                u, used, total, name = (x.strip() for x in first.split(",", 3))
                self.samples.append(float(u))
                self.times.append(time.time())
                self.gpu_mem_mb, self.gpu_name = (float(used), float(total)), name
            except (subprocess.SubprocessError, ValueError, OSError):
                pass
            if n % 6 == 0:
                c, m = cgroup_cpu_usec(), cgroup_mem_bytes()
                if c is not None:
                    self.cpu.append((time.time(), c))
                if m is not None:
                    self.mem_gib.append(m / 2**30)
            n += 1
            time.sleep(5)

    def mean_since(self, i: int) -> float | None:
        s = self.samples[i:]
        return round(sum(s) / len(s), 1) if s else None

    def window_mean(self, seconds: float) -> float | None:
        """Mean GPU utilisation over the last ``seconds``."""
        cut = time.time() - seconds
        s = [u for t, u in zip(self.times, self.samples) if t >= cut]
        return round(sum(s) / len(s), 1) if s else None

    def lifetime_mean(self) -> float | None:
        """Mean GPU utilisation since the pod started, counting the time before the first
        sample (start-up: archives, wheels, Blender) as 0 %, as the cluster's meter does."""
        if not self.samples:
            return 0.0
        idle = max(0.0, self.times[0] - self.t_start) / 5.0
        return round(sum(self.samples) / (len(self.samples) + idle), 1)

    def cpu_cores(self, seconds: float) -> float | None:
        """Mean CPU cores in use over the last ``seconds``."""
        cut = time.time() - seconds
        pts = [p for p in self.cpu if p[0] >= cut]
        if len(pts) < 2:
            return None
        (t0, c0), (t1, c1) = pts[0], pts[-1]
        return round((c1 - c0) / 1e6 / max(1e-6, t1 - t0), 2)

    def mem_now(self) -> float | None:
        return round(self.mem_gib[-1], 2) if self.mem_gib else None


class Heartbeat(threading.Thread):
    """Touches a claim's heartbeat file every minute until stopped."""

    def __init__(self, hb: Path) -> None:
        super().__init__(daemon=True)
        self.hb, self.stop = hb, threading.Event()

    def run(self) -> None:
        while not self.stop.wait(60):
            try:
                self.hb.touch()
            except OSError:
                pass


def family_of(stem: str) -> str:
    """``00012_G-15_003`` -> ``G-15``."""
    return stem.split("_")[1]


def claim(run: Path, stem: str) -> bool:
    """Atomically claim a shard; take over a claim whose heartbeat is stale."""
    c = run / "claims" / stem
    try:
        c.mkdir(parents=True)
    except FileExistsError:
        hb = c / "hb"
        age = time.time() - (hb.stat().st_mtime if hb.exists() else c.stat().st_mtime)
        if age < STALE_S:
            return False
        try:  # only one lane wins the rename
            c.rename(run / "claims" / f"{stem}.stale.{POD}.{int(time.time())}")
        except OSError:
            return False
        try:
            c.mkdir()
        except FileExistsError:
            return False
        log("TAKEOVER", stem, f"stale {age:.0f}s")
    (c / "hb").write_text(POD + "\n")
    return True


def next_shard(run: Path) -> tuple[str | None, bool]:
    """Claim the next shard in rank order; returns (stem, others_still_working)."""
    busy = False
    halted = {p.name for p in (run / "halt").iterdir()} if (run / "halt").exists() else set()
    for jf in sorted((run / "jobs").glob("*.jsonl.gz")):
        stem = jf.name[: -len(".jsonl.gz")]
        if family_of(stem) in halted or (run / "done" / f"{stem}.json").exists():
            continue
        if claim(run, stem):
            return stem, busy
        busy = True
    return None, busy


def encode(frames_dir: Path, fps: float, dest: Path) -> None:
    """H.264 yuv420p, native frame rate, faststart."""
    subprocess.run(
        [
            FFMPEG, "-nostdin", "-v", "error", "-y", "-threads", "2",
            "-framerate", str(fps), "-i", str(frames_dir / "frame_%04d.png"),
            "-c:v", "libx264", "-crf", os.environ.get("CRF", "20"), "-preset", "medium",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dest),
        ],
        check=True, timeout=ENCODE_TIMEOUT_S,
    )  # fmt: skip


def newest_activity(paths: list[Path]) -> float:
    """Latest mtime among ``paths`` (a directory's mtime moves when a file is added to it)."""
    best = 0.0
    for p in paths:
        try:
            best = max(best, p.stat().st_mtime)
        except OSError:
            continue
    return best


def _end(p: subprocess.Popen) -> None:
    """Terminate a Blender process, killing it if it ignores SIGTERM for 30 s."""
    p.terminate()
    try:
        p.wait(timeout=30)
    except subprocess.TimeoutExpired:
        p.kill()
        p.wait()


def run_blender(cmd: list[str], blog: Path, out: Path) -> int:
    """Run Blender, killing it when it has been silent for ``HANG_S`` (no log output and no
    new clip directory or frame). Raises :class:`GpuFault` on a hang and :class:`Aborted` when
    the pod starts draining or another lane faulted."""
    with blog.open("w") as fh:
        p = subprocess.Popen(cmd, stdout=fh, stderr=subprocess.STDOUT)
        last, last_seen = time.time(), 0.0
        while True:
            try:
                return p.wait(timeout=30)
            except subprocess.TimeoutExpired:
                pass
            if STOP.is_set() or DRAIN.is_set():  # a draining pod must not hold its GPU for
                _end(p)  # a whole shard (a drained pod sat 50 min at ~3 % GPU, bulk2l)
                raise Aborted("pod draining or faulted")
            try:  # Blender re-creates a clip directory it retries: tolerate the race
                clips = [max(out.iterdir(), key=lambda q: q.stat().st_mtime)]
            except (OSError, ValueError):
                clips = []
            probe = [blog, out, *clips, *[c / "frames" for c in clips]]
            seen = newest_activity(probe)
            if seen > last_seen:
                last_seen, last = seen, time.time()
            elif time.time() - last > HANG_S:
                _end(p)
                raise GpuFault(f"Blender silent for {HANG_S}s (hung GPU or driver)")


def render(run: Path, stem: str, lane: int, gpu: GpuSampler) -> dict:
    """Render one shard on the GPU; returns the context :func:`finalize` needs."""
    hb = Heartbeat(run / "claims" / stem / "hb")
    hb.start()
    t0, g0 = time.time(), len(gpu.samples)
    work = W / f"lane{lane}-{stem}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    jobs = work / f"{stem}.jsonl"
    with gzip.open(run / "jobs" / f"{stem}.jsonl.gz", "rb") as src, jobs.open("wb") as dst:
        shutil.copyfileobj(src, dst)
    lines = [x for x in jobs.read_text().splitlines() if x.strip()]
    records = [json.loads(x) for x in lines]
    out = work / "out"
    threads = os.environ["BLENDER_THREADS"]

    def blender_cmd(part: Path) -> list[str]:
        return [
            str(W / "blender/blender"), "-b", "-t", threads, "--python-exit-code", "1",
            "--python", str(W / "src/src/think_gen/blender_train/blender/runtime.py"), "--",
            "--jobs", str(part), "--out", str(out), "--assets", str(W / "assets"),
            "--size", os.environ["SIZE"], "--samples", os.environ["SPP"], "--device", "gpu",
            "--threads", threads,
        ]  # fmt: skip

    blog = work / "blender.log"
    step = CLIPS_PER_BLENDER if 0 < CLIPS_PER_BLENDER < len(lines) else max(len(lines), 1)
    parts: list[tuple[Path, list[dict], Path]] = []  # (jobs file, its records, its log)
    for k, i in enumerate(range(0, max(len(lines), 1), step)):
        if step >= len(lines):
            parts.append((jobs, records, blog))
            break
        part = work / f"{stem}.part{k:02d}.jsonl"
        part.write_text("".join(x + "\n" for x in lines[i : i + step]))
        parts.append((part, records[i : i + step], work / f"blender.part{k:02d}.log"))

    def fault(detail: str) -> GpuFault:
        hb.stop.set()
        for r in {run, MAIN_RUN or run}:  # main() checks the main run's marks
            (r / "badnodes").mkdir(exist_ok=True)
            (r / "badnodes" / NODE).write_text(f"{POD} {stem} {gpu.gpu_name}\n{detail[-1500:]}")
        shutil.rmtree(run / "claims" / stem, ignore_errors=True)  # release the shard
        return GpuFault(f"{NODE}: GPU fault in {stem}")

    rc = 0
    for pjobs, precs, plog in parts:
        try:
            prc = run_blender(blender_cmd(pjobs), plog, out)
        except Aborted:
            hb.stop.set()
            shutil.rmtree(run / "claims" / stem, ignore_errors=True)  # another pod takes it now
            shutil.rmtree(work, ignore_errors=True)
            raise
        except GpuFault as e:
            tail = plog.read_text(errors="replace")[-1200:] if plog.exists() else ""
            raise fault(f"{e}\n{tail}") from e
        if plog != blog:  # one shard log, as without chunking
            with blog.open("a") as fh:
                fh.write(plog.read_text(errors="replace") if plog.exists() else "")
        started = any(
            (out / f"{j['record']['family']}_{j['record']['clip_id']}" / f).exists()
            for j in precs
            for f in ("manifest.json", "error.txt")
        )
        if prc != 0 and not started:
            tail = plog.read_text(errors="replace")[-1500:] if plog.exists() else ""
            if any(s in tail for s in GPU_FAULTS):
                raise fault(f"Blender exited {prc} before any clip\n{tail}")
            hb.stop.set()
            shutil.rmtree(run / "claims" / stem, ignore_errors=True)  # never publish an empty shard
            raise StartFailure(f"Blender exited {prc} before any clip: {tail[-300:]}")
        rc = rc or prc
    t_render = time.time() - t0
    for j in records:
        err = out / f"{j['record']['family']}_{j['record']['clip_id']}" / "error.txt"
        if err.exists() and any(s in err.read_text() for s in GPU_FAULTS):
            raise fault(err.read_text())
    return {
        "run": run,
        "stem": stem,
        "hb": hb,
        "t0": t0,
        "g0": g0,
        "gpu": gpu,
        "work": work,
        "jobs": jobs,
        "records": records,
        "out": out,
        "blog": blog,
        "rc": rc,
        "t_render": t_render,
    }


def finalize(ctx: dict) -> None:
    """Encode, verify, pack and publish a rendered shard (CPU only; runs while the lane's
    GPU renders the next shard)."""
    run, stem, hb, t0, g0, gpu = (ctx[k] for k in ("run", "stem", "hb", "t0", "g0", "gpu"))
    work, jobs, records, out, blog = (ctx[k] for k in ("work", "jobs", "records", "out", "blog"))
    rc, t_render = ctx["rc"], ctx["t_render"]
    fam = family_of(stem)
    tf0 = time.time()
    encoded: list[str] = []
    for j in records:
        name = f"{j['record']['family']}_{j['record']['clip_id']}"
        d = out / name
        if (d / "manifest.json").exists() and not (d / "error.txt").exists():
            m = json.loads((d / "manifest.json").read_text())
            try:
                encode(d / "frames", m["fps"], d / "video.mp4")
                encoded.append(name)
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
                (d / "error.txt").write_text(f"encode failed: {e!r}\n")
    t_encode = time.time() - tf0
    # Verification in the pod (cv2/numpy/PIL from the wheel dir, never the image's own).
    results_path = work / "verify.json"
    env = dict(os.environ, PYTHONPATH=str(W / "pylib"))
    subprocess.run(
        [
            "python3", str(W / "src/src/think_gen/blender_train/bulk_verify.py"),
            str(jobs), str(out), str(results_path), os.environ.get("VERIFY_WORKERS", "2"),
        ],
        env=env, check=False, timeout=VERIFY_TIMEOUT_S,
    )  # fmt: skip
    results = json.loads(results_path.read_text()) if results_path.exists() else {}
    t_verify = time.time() - tf0 - t_encode
    rows, audit = [], 0
    n_audit = AUDIT_PER_PILOT_SHARD if int(stem.rsplit("_", 1)[1]) <= 1 else AUDIT_PER_SHARD
    tar_tmp = work / f"{stem}.tar"
    with tarfile.open(tar_tmp, "w") as t:
        for j in records:
            rec = j["record"]
            name = f"{rec['family']}_{rec['clip_id']}"
            d = out / name
            row = {
                "clip": name,
                "family": rec["family"],
                "clip_id": rec["clip_id"],
                # design bundle (a worker patch keeps its base's designs; patch_bundle.py)
                "bundle": os.environ.get("DESIGN_BUNDLE") or os.environ["BUNDLE_SHA"],
                "worker_bundle": os.environ["BUNDLE_SHA"],
                "flags": rec.get("flags", []),
                "shard": stem,
            }
            if name not in encoded:
                err = (d / "error.txt").read_text() if (d / "error.txt").exists() else "missing"
                row.update(status="refused", error=err[-1500:])
                rows.append(row)
                continue
            m = json.loads((d / "manifest.json").read_text())
            v = results.get(name, {"passed": False, "reasons": ["verifier did not run"]})
            row.update(
                status="ok" if v.get("passed") else "failed",
                passed=bool(v.get("passed")),
                reasons=v.get("reasons", []),
                checks=v.get("checks", {}),
                controls_wrongly_passed=v.get("controls_wrongly_passed", []),
                frames=m["frames"],
                fps=m["fps"],
                unique_renders=m["unique_renders"],
                seconds=m["seconds"],
                design_version=m["design_version"],
                natural_prompt=m["natural_prompt"],
                video_bytes=(d / "video.mp4").stat().st_size,
            )
            t.add(d / "video.mp4", arcname=f"{name}/video.mp4")
            t.add(d / "manifest.json", arcname=f"{name}/manifest.json")
            if audit < n_audit:
                keep = {0, m["frames"] - 1, *m["key_frames"]}
                for f in sorted((d / "frames").glob("frame_*.png")):
                    if int(f.stem.split("_")[1]) - 1 in keep:
                        t.add(f, arcname=f"{name}/frames/{f.name}")
                t.add(d / "masks", arcname=f"{name}/masks")
                row["audit"] = True
                audit += 1
            rows.append(row)
    dest = run / "out" / fam
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy2(tar_tmp, dest / f"{stem}.tar.tmp")
    (dest / f"{stem}.tar.tmp").replace(dest / f"{stem}.tar")
    side = "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows)
    (dest / f"{stem}.jsonl.tmp").write_text(side)
    (dest / f"{stem}.jsonl.tmp").replace(dest / f"{stem}.jsonl")
    (run / "logs").mkdir(exist_ok=True)
    shutil.copy2(blog, run / "logs" / f"{stem}.log")
    summary = {
        "pod": POD,
        "seconds": round(time.time() - t0, 1),
        "render_seconds": round(t_render, 1),
        "encode_seconds": round(t_encode, 1),
        "verify_seconds": round(t_verify, 1),
        "finalize_seconds": round(time.time() - tf0, 1),
        "blender_rc": rc,
        "gpu_util_mean": gpu.mean_since(g0),
        "gpu": gpu.gpu_name,
        "lanes": LANES_ALIVE(),
        "clips": len(rows),
        "passed": sum(r.get("passed", False) for r in rows),
        "failed": sum(r["status"] == "failed" for r in rows),
        "refused": sum(r["status"] == "refused" for r in rows),
        "blind": sum(bool(r.get("controls_wrongly_passed")) for r in rows),
        "reasons": dict(Counter(x.split(":", 1)[0] for r in rows for x in r.get("reasons", []))),
        "refusals": dict(
            Counter(
                (r.get("error", "").strip().splitlines() or ["?"])[-1][:120]
                for r in rows
                if r["status"] == "refused"
            )
        ),
        "clip_seconds": round(
            sum(r.get("seconds", {}).get("total", 0) for r in rows) / max(1, len(encoded)), 1
        ),
        "video_bytes": sum(r.get("video_bytes", 0) for r in rows),
    }
    (run / "done").mkdir(exist_ok=True)
    (run / "done" / f"{stem}.json").write_text(json.dumps(summary) + "\n")
    hb.stop.set()
    shutil.rmtree(work, ignore_errors=True)
    log("SHARD_DONE", stem, json.dumps(summary))


STOP = threading.Event()  # GPU fault or hang: abort renders, finalize what is rendered, exit
DRAIN = threading.Event()  # governor: this pod cannot keep its GPU busy; same, then exit 0
NO_WORK = threading.Event()  # a lane found nothing claimable
FAULTED = threading.Event()
_LANES: list[threading.Thread] = []
_LANES_LOCK = threading.Lock()


def LANES_ALIVE() -> int:  # noqa: N802 - read like a constant in the summary
    """Lanes currently running in this pod."""
    with _LANES_LOCK:
        return sum(t.is_alive() for t in _LANES)


def finalize_safe(ctx: dict) -> None:
    """:func:`finalize`, logging failures (the claim then goes stale and is retried)."""
    try:
        finalize(ctx)
    except Exception as e:  # noqa: BLE001
        ctx["hb"].stop.set()
        log("SHARD_ERROR", ctx["stem"], "finalize", repr(e)[:500])


def lane_loop(runs: list[Path], lane: int, gpu: GpuSampler) -> None:
    """Claim and render shards until none is left in ``runs`` (tried in order), the GPU
    faulted, or the governor drains the pod; a drain or fault aborts the render in progress
    and releases its shard. Each rendered shard is finalized in a background thread while the
    next one renders; at most one finalize per lane is outstanding."""
    pending: threading.Thread | None = None
    while not (STOP.is_set() or DRAIN.is_set()):
        run, stem = runs[0], None
        for r in runs:
            stem, _busy = next_shard(r)
            if stem is not None:
                run = r
                break
        if stem is None:  # every lane's list ends with the main run
            NO_WORK.set()
            log("LANE_EXIT", lane, "no claimable shard")
            break
        log("CLAIM", lane, stem if run == runs[-1] else f"{run.name}/{stem}")
        try:
            ctx = render(run, stem, lane, gpu)
        except Aborted:
            log("ABORT", lane, stem, "released (pod draining or faulted)")
            break
        except GpuFault as e:
            log("GPU_FAULT", str(e)[:300])
            FAULTED.set()
            STOP.set()
            break
        except StartFailure as e:  # stop the pod (exit 3) rather than spin on every shard
            log("START_FAILURE", stem, str(e)[:300])
            FAULTED.set()
            STOP.set()
            break
        except Exception as e:  # noqa: BLE001 - leave the claim to go stale, keep going
            log("SHARD_ERROR", stem, repr(e)[:500])
            time.sleep(30)
            continue
        if pending is not None:
            pending.join()
        pending = threading.Thread(target=finalize_safe, args=(ctx,))
        pending.start()
    if pending is not None:
        pending.join()


def start_lane(run: Path | list[Path], gpu: GpuSampler) -> int:
    """Start one more lane over ``run`` (or runs, tried in order); returns lanes started."""
    runs = [run] if isinstance(run, Path) else list(run)
    with _LANES_LOCK:
        t = threading.Thread(target=lane_loop, args=(runs, len(_LANES), gpu))
        _LANES.append(t)
        t.start()
        return len(_LANES)


def governor_decision(
    util: float | None,
    lanes: int,
    max_lanes: int,
    cpu_frac: float | None,
    mem_frac: float | None,
    gpu_mem_free_mb: float,
    since_change_s: float,
) -> str:
    """``add`` / ``drain`` / ``hold`` for one governor tick (pure, unit-tested).

    Acts only after a full window since the last lane change, so each decision reads the
    utilisation of the current lane count. A lane is added while the GPU is under the target
    and the pod has CPU (<75 % of its request), memory (<60 %) and GPU memory (>3 GB) to
    spare; at the cap, or with no headroom, a GPU still under the floor drains the pod.
    """
    if util is None or since_change_s < GOV_WINDOW_S:
        return "hold"
    room = (
        lanes < max_lanes
        and (cpu_frac is None or cpu_frac < 0.75)
        and (mem_frac is None or mem_frac < 0.60)
        and gpu_mem_free_mb > 3000
    )
    if util < GOV_TARGET and room:
        return "add"
    if util < GOV_FLOOR:
        return "drain"
    return "hold"


def write_podstats(run: Path, gpu: GpuSampler, state: str) -> dict:
    """``podstats/<pod>.json``: this pod's whole-life and rolling usage against its requests."""
    req_cpu, req_mem = _qty("REQ_CPU"), _qty("REQ_MEM_GIB")
    cores, mem = gpu.cpu_cores(GOV_WINDOW_S), gpu.mem_now()
    used, total = gpu.gpu_mem_mb
    st = {
        "pod": POD,
        "node": NODE,
        "gpu": gpu.gpu_name,
        "state": state,
        "uptime_s": round(time.time() - gpu.t_start),
        "lanes": LANES_ALIVE(),
        "gpu_util_lifetime": gpu.lifetime_mean(),
        "gpu_util_window": gpu.window_mean(GOV_WINDOW_S),
        "gpu_mem_used_mb": used,
        "gpu_mem_total_mb": total,
        "cpu_cores_window": cores,
        "cpu_frac": round(cores / req_cpu, 2) if cores is not None and req_cpu else None,
        "cpu_cores_lifetime": gpu.cpu_cores(10**9),
        "mem_gib": mem,
        "mem_frac": round(mem / req_mem, 2) if mem is not None and req_mem else None,
        "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    try:
        (run / "podstats").mkdir(exist_ok=True)
        tmp = run / "podstats" / f"{POD}.json.tmp"
        tmp.write_text(json.dumps(st) + "\n")
        tmp.replace(run / "podstats" / f"{POD}.json")
    except OSError:
        pass
    return st


def governor(run: Path, gpu: GpuSampler) -> None:
    """Every minute: publish podstats; add a lane or drain the pod per :func:`governor_decision`."""
    last_change = time.time()
    while LANES_ALIVE() or not _LANES:
        time.sleep(60)
        try:
            last_change = governor_tick(run, gpu, last_change)
        except Exception as e:  # noqa: BLE001 - never let the governor die silently
            log("GOV_ERROR", repr(e)[:500])


def governor_tick(run: Path, gpu: GpuSampler, last_change: float) -> float:
    """One governor minute; returns the time of the latest lane change."""
    state = "stop" if STOP.is_set() else "drain" if DRAIN.is_set() else "run"
    st = write_podstats(run, gpu, state)
    if state != "run" or NO_WORK.is_set():
        return last_change
    used, total = gpu.gpu_mem_mb
    d = governor_decision(
        st["gpu_util_window"], st["lanes"], MAX_LANES, st["cpu_frac"], st["mem_frac"],
        total - used, time.time() - last_change,
    )  # fmt: skip
    if d == "add":
        n = start_lane(run, gpu)
        log("GOV_ADD_LANE", n, json.dumps(st))
        return time.time()
    if d == "drain":
        DRAIN.set()
        (run / "lowutil").mkdir(exist_ok=True)
        (run / "lowutil" / POD).write_text(json.dumps(st) + "\n")
        log("GOV_DRAIN", json.dumps(st))
    return last_change


def fill_run(run: Path) -> Path | None:
    """``FILL_RUN`` when it renders with this pod's designs, else None (logged)."""
    if not (FILL_RUN and FILL_LANES):
        return None
    fr = run.parent / FILL_RUN
    want = os.environ.get("DESIGN_BUNDLE") or os.environ.get("BUNDLE_SHA", "")
    have = _read(str(fr / "bundle.txt"))
    if fr == run or not (fr / "jobs").is_dir() or have != want:
        log("FILL_REFUSED", FILL_RUN, f"bundle {have} != {want} or no jobs")
        return None
    return fr


def main() -> None:
    """Run ``LANES`` lanes plus ``FILL_LANES`` fill lanes in this pod (the governor may add
    main-run lanes up to ``MAX_LANES``)."""
    run = Path(os.environ["REMOTE"]) / "runs" / os.environ["RUN_NAME"]
    if (run / "badnodes" / NODE).exists():
        log("BAD_NODE", NODE, "had a GPU fault in this run; not taking work")
        # Fail (not succeed) so the Indexed Job reschedules this index elsewhere; a clean exit
        # would complete the index and permanently cost the run one worker (bulk2, 11 lost).
        time.sleep(10)
        raise SystemExit(3)
    global MAIN_RUN
    MAIN_RUN = run
    fill = fill_run(run)
    gpu = GpuSampler()
    gpu.start()
    gov = threading.Thread(target=governor, args=(run, gpu), daemon=True)
    gov.start()
    n_fill = FILL_LANES if fill is not None else 0
    for i in range(int(os.environ.get("LANES", "2")) + n_fill):
        start_lane([fill, run] if i < n_fill else run, gpu)
        time.sleep(20)  # stagger the first Blender start-ups
    while LANES_ALIVE():
        time.sleep(10)
    write_podstats(run, gpu, "exit")
    if FAULTED.is_set():
        raise SystemExit(3)  # let the Job re-place this index on another node


if __name__ == "__main__":
    main()
