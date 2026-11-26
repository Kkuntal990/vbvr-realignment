"""Render-pod worker: runs inside the Job container (stdlib only, Python 3.10+).

For each shard file assigned to this pod index (``JOB_COMPLETION_INDEX`` stepping by
``SHARD_STRIDE``) it runs one Blender process over the shard, encodes every finished clip,
copies the outputs to the PVC and writes the shard's ``.done`` marker last. A shard with a
marker is skipped, so resubmitting a run resumes it.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

W = Path("/tmp/bt")
FFMPEG = "/usr/bin/ffmpeg"  # the image also ships a conda ffmpeg without libx264


def gpu_sample() -> float | None:
    """Current GPU utilisation percent, or None if nvidia-smi fails."""
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
            text=True,
        )
        return float(out.strip().splitlines()[0])
    except (subprocess.SubprocessError, ValueError, OSError):
        return None


def encode(frames_dir: Path, fps: float, dest: Path) -> None:
    """H.264 yuv420p, native frame rate, faststart."""
    subprocess.run(
        [
            FFMPEG, "-nostdin", "-v", "error", "-y",
            "-framerate", str(fps), "-i", str(frames_dir / "frame_%04d.png"),
            "-c:v", "libx264", "-crf", "18", "-preset", "medium",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dest),
        ],
        check=True,
    )  # fmt: skip


def publish(clip: Path, dest: Path, util: list[float]) -> None:
    """Copy one rendered clip's outputs to the PVC."""
    dest.mkdir(parents=True, exist_ok=True)
    if (clip / "error.txt").exists():
        shutil.copy2(clip / "error.txt", dest / "error.txt")
        return
    m = json.loads((clip / "manifest.json").read_text())
    if not m["probe"]:
        encode(clip / "frames", m["fps"], dest / "video.mp4")
    keep = {0, m["frames"] - 1, *m["key_frames"]}
    (dest / "frames").mkdir(exist_ok=True)
    for f in sorted((clip / "frames").glob("frame_*.png")):
        if int(f.stem.split("_")[1]) - 1 in keep:
            shutil.copy2(f, dest / "frames" / f.name)
    shutil.copytree(clip / "masks", dest / "masks", dirs_exist_ok=True)
    m["gpu_util_mean"] = round(sum(util) / len(util), 1) if util else None
    (dest / "manifest.json").write_text(json.dumps(m, indent=1) + "\n")


def run_shard(jf: Path, run: Path) -> bool:
    """Render, encode and publish one shard; returns success."""
    shards = run / "shards"
    shards.mkdir(parents=True, exist_ok=True)
    out = W / "out" / jf.stem
    threads = os.environ["BLENDER_THREADS"]
    cmd = [
        str(W / "blender/blender"), "-b", "-t", threads, "--python-exit-code", "1",
        "--python", str(W / "src/src/think_gen/blender_train/blender/runtime.py"), "--",
        "--jobs", str(jf), "--out", str(out), "--assets", str(W / "assets"),
        "--size", os.environ["SIZE"], "--samples", os.environ["SPP"], "--device", "gpu",
        "--threads", threads,
    ]  # fmt: skip
    if os.environ.get("PROBE") == "1":
        cmd.append("--probe")
    t0 = time.time()
    util: list[float] = []
    log_path = W / f"{jf.stem}.log"
    with log_path.open("w") as log:
        p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
        while p.poll() is None:
            u = gpu_sample()
            if u is not None:
                util.append(u)
            time.sleep(5)
    for line in log_path.read_text().splitlines():
        if line.startswith(("CLIP_DONE", "CLIP_FAILED", "Traceback", "Error")):
            print(line[:400], flush=True)
    publish_failed = 0
    for clip in sorted(out.iterdir()) if out.exists() else []:
        try:
            publish(clip, run / "clips" / clip.name, util)
        except (subprocess.CalledProcessError, OSError) as e:
            publish_failed += 1
            dest = run / "clips" / clip.name
            dest.mkdir(parents=True, exist_ok=True)
            (dest / "error.txt").write_text(f"publish failed: {e!r}\n")
            print("PUBLISH_FAILED", clip.name, repr(e)[:300], flush=True)
    shutil.copy2(log_path, shards / f"{jf.stem}.log")
    seconds = round(time.time() - t0, 1)
    mean = round(sum(util) / len(util), 1) if util else None
    clips = sorted(out.iterdir()) if out.exists() else []
    failed = [c.name for c in clips if (c / "error.txt").exists()]
    expected = sum(1 for line in jf.read_text().splitlines() if line.strip())
    # Clip failures are deterministic (a refused outcome, a builder error): retrying the pod
    # reproduces them, so they are recorded and the shard completes. Only a Blender crash
    # that left clips unaccounted for is an infrastructure failure worth a retry.
    if len(clips) == expected and not publish_failed:
        (shards / f"{jf.stem}.done").write_text(
            json.dumps({"seconds": seconds, "gpu_util_mean": mean, "failed_clips": failed}) + "\n"
        )
        print("SHARD_DONE", jf.stem, seconds, mean, "failed", len(failed), flush=True)
        return True
    print("SHARD_FAILED", jf.stem, p.returncode, len(clips), "of", expected, flush=True)
    return False


def check_gpu() -> None:
    """Refuse A100/H100 and GPUs above 48 GiB, and fail fast on a broken CUDA driver."""
    import ctypes

    rows = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
        text=True,
    ).splitlines()
    for row in rows:
        name, mem = row.rsplit(",", 1)
        if "A100" in name.upper() or "H100" in name.upper() or float(mem) > 49152:
            raise SystemExit(f"GPU not permitted for rendering: {row}")
    if ctypes.CDLL("libcuda.so.1").cuInit(0) != 0:
        raise SystemExit("cuInit failed")
    print("GPU", rows, flush=True)


def main() -> None:
    """Process this pod's shards."""
    import sys

    if "--check-gpu" in sys.argv:
        check_gpu()
        return
    idx = int(os.environ.get("JOB_COMPLETION_INDEX", "0"))
    stride = int(os.environ["SHARD_STRIDE"])
    run = Path(os.environ["REMOTE"]) / "runs" / os.environ["RUN_NAME"]
    ok = True
    for jf in sorted((run / "jobs").glob("*.jsonl"))[idx::stride]:
        if (run / "shards" / f"{jf.stem}.done").exists():
            print("SHARD_SKIP", jf.stem, flush=True)
            continue
        ok = run_shard(jf, run) and ok
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
