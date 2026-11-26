"""Run a CPU command from this worktree on a Nautilus CPU pod instead of locally.

Usage (from the worktree)::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/cluster_run.py --name g6-g1 \
        [--cpu 8] [--memory 16Gi] [--fetch PATH ...] [--include PATH ...] -- \
        .venv/bin/python scripts/blender_train/gate_g1.py --family G-6 \
            --source outputs/blender-train-1m/source --limit 200 --controls 20 --workers 8

What happens:

* ``src/``, ``scripts/``, ``tests/`` and ``pyproject.toml`` (plus every ``--include`` file or
  folder, recreated at the same absolute path) are packed and staged to
  ``/outputs/blender-train-1m/cpu/<name>-<stamp>/`` on the PVC.
* A CPU-only Job (no GPU) installs numpy / opencv / pillow / pyarrow / pandas / pytest from
  the PVC wheel folder, links the data in at the paths the code expects, and runs the
  command from the worktree root with ``PYTHONPATH=src`` (``.venv/bin/python`` works):

  - ``outputs/blender-train-1m``  -> ``/outputs/blender-train-1m`` (PVC; staged sources in
    ``source/``, G1 results in ``g1/``, render runs in ``runs/``)
  - ``outputs/vbvr-1m/inputs/vbvr_data_metadata.parquet`` and ``outputs/vbvr-1m/hf/metadata.csv``
    -> the identical PVC copies, with per-family caches kept on the PVC
  - ``outputs/omni-train/train-r1/source`` -> ``/outputs/blender-train-1m/source`` (the PVC
    staging; every family has 200 clips there)

* The local side waits for the exit code, prints the log tail, and copies back every
  ``--fetch`` path plus every absolute path argument under the session scratchpad and
  ``outputs/blender-train-1m/g1/<F>.json`` when the command is ``gate_g1.py --family F``.
  The command's exit code is this script's exit code.

Writes under ``outputs/blender-train-1m/`` land on the PVC (shared by all pods), not on the
local disk; fetch what you need locally.
"""

from __future__ import annotations

import argparse
import gzip
import io
import json
import re
import shlex
import subprocess
import sys
import tarfile
import time
from pathlib import Path

from think_gen.blender_train import cluster

ROOT = Path(__file__).resolve().parents[2]
REMOTE = "/outputs/blender-train-1m/cpu"
SCRATCH = "/tmp/claude-1003/"
IMAGE = "pytorch/pytorch:2.4.0-cuda12.4-cudnn9-devel"

POD_SCRIPT = r"""set -uo pipefail
D=$RUN_DIR; W=/work/wt; mkdir -p $W /work/pylib; cd $W
tar -xzf $D/code.tar.gz -C /
python3 -m pip install -q --no-index --find-links /outputs/blender-train-1m/tools/wheels \
    --target /work/pylib numpy opencv-python-headless pillow pyarrow pandas pytest \
    > $D/pip.txt 2>&1 || { echo pip failed; cat $D/pip.txt; echo 97 > $D/exit; exit 0; }
mkdir -p /usr/share/fonts/truetype && cp -r /outputs/blender-train-1m/tools/fonts/dejavu /usr/share/fonts/truetype/
export LD_LIBRARY_PATH=/outputs/blender-train-1m/tools/libs:${LD_LIBRARY_PATH:-}  # libfribidi: Pillow raqm text layout, as on the host
export PYTHONPATH=$W/src:/work/pylib OMP_NUM_THREADS=1 OPENCV_NUM_THREADS=1
mkdir -p .venv/bin outputs/vbvr-1m outputs/omni-train/train-r1
ln -sf "$(command -v python3)" .venv/bin/python
ln -sfn /outputs/blender-train-1m outputs/blender-train-1m
ln -sfn /outputs/blender-train-1m/data/vbvr-1m/inputs outputs/vbvr-1m/inputs
ln -sfn /outputs/blender-train-1m/data/vbvr-1m/hf outputs/vbvr-1m/hf
ln -sfn /outputs/blender-train-1m/source outputs/omni-train/train-r1/source
for p in $(cat $D/mkdirs.txt); do mkdir -p "$p"; done
echo "node $(hostname) cpus $(nproc)" > $D/log.txt
bash -c "$CMD" >> $D/log.txt 2>&1; rc=$?
if [ -s $D/fetch.txt ]; then
  tar -cf $D/fetch.tar $(for f in $(cat $D/fetch.txt); do [ -e "$f" ] && echo "$f"; done) 2>/dev/null
fi
echo $rc > $D/exit
"""


def pack(includes: list[Path]) -> bytes:
    """tar.gz of the worktree code (at its absolute path) plus extra paths."""
    buf = io.BytesIO()
    with (
        gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz,
        tarfile.open(fileobj=gz, mode="w") as t,
    ):

        def keep(ti: tarfile.TarInfo) -> tarfile.TarInfo | None:
            return None if "__pycache__" in ti.name or ti.name.endswith(".pyc") else ti

        for rel in ("src", "scripts", "tests", "pyproject.toml"):
            t.add(ROOT / rel, arcname=f"work/wt/{rel}", filter=keep)
        for p in includes:
            t.add(p, arcname=str(p.resolve()).lstrip("/"), filter=keep)
    return buf.getvalue()


def manifest(name: str, run_dir: str, cmd: str, cpu: str, memory: str, deadline: int) -> dict:
    """A CPU-only Job; requests == limits (Nautilus policy), no GPU, no tolerations."""
    return {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {
            "name": name,
            "namespace": cluster.NS,
            "labels": {"app": "blender-train-cpu"},
        },  # fmt: skip
        "spec": {
            "backoffLimit": 2,
            "activeDeadlineSeconds": deadline,
            "ttlSecondsAfterFinished": 3600,
            "template": {
                "metadata": {"labels": {"app": "blender-train-cpu", "job": name}},
                "spec": {
                    "restartPolicy": "Never",
                    "affinity": {
                        "nodeAffinity": {
                            "requiredDuringSchedulingIgnoredDuringExecution": {
                                "nodeSelectorTerms": [
                                    {
                                        "matchExpressions": [
                                            {
                                                "key": "kubernetes.io/hostname",
                                                "operator": "NotIn",
                                                "values": cluster.BAD_HOSTS,
                                            },
                                            # cephfs reads from other regions ran ~3x
                                            # slower with the CPU idle (measured 11-25).
                                            {
                                                "key": "topology.kubernetes.io/region",
                                                "operator": "In",
                                                "values": ["us-west"],
                                            },
                                        ]
                                    }
                                ]
                            }
                        }
                    },  # fmt: skip
                    "containers": [
                        {
                            "name": "cpu",
                            "image": IMAGE,
                            "command": ["bash", "-c", POD_SCRIPT],
                            "env": [
                                {"name": "RUN_DIR", "value": run_dir},
                                {"name": "CMD", "value": cmd},
                            ],
                            "resources": {
                                "requests": {
                                    "cpu": cpu,
                                    "memory": memory,
                                    "ephemeral-storage": "20Gi",
                                },
                                "limits": {
                                    "cpu": cpu,
                                    "memory": memory,
                                    "ephemeral-storage": "24Gi",
                                },
                            },
                            "volumeMounts": [{"name": "outputs", "mountPath": "/outputs"}],
                        }
                    ],  # fmt: skip
                    "volumes": [
                        {
                            "name": "outputs",
                            "persistentVolumeClaim": {"claimName": "think-gen-outputs-pvc"},
                        }
                    ],  # fmt: skip
                },
            },
        },
    }


def pvc(sh: str) -> str:
    """Run a shell snippet in the monitor pod; stdout ('' on failure)."""
    r = subprocess.run(["kubectl", "-n", cluster.NS, "exec", cluster.POD, "--", "sh", "-c", sh],
                       capture_output=True, text=True, check=False)  # fmt: skip
    return r.stdout


def main() -> None:
    """CLI entry point."""
    argv = sys.argv[1:]
    if "--" not in argv:
        raise SystemExit("usage: cluster_run.py [options] -- <command ...>")
    cut = argv.index("--")
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True, help="short name, e.g. g6-g1")
    ap.add_argument(
        "--cpu",
        default="2",
        help="match the command's --workers; single-process scripts need 1-2 (Nautilus throttles idle requests)",
    )
    ap.add_argument(
        "--memory",
        default="",
        help="default: cpu/4 + 1 GiB (Nautilus flags pods using under 20 %% of requests)",
    )
    ap.add_argument("--fetch", action="append", default=[], help="path to copy back")
    ap.add_argument("--include", action="append", default=[], help="extra file/folder to ship")
    ap.add_argument("--timeout", type=int, default=4 * 3600, help="seconds")
    ap.add_argument("--no-wait", action="store_true")
    a = ap.parse_args(argv[:cut])
    words = argv[cut + 1 :]
    cmd = shlex.join(words)
    if not a.memory:  # measured: single-process scripts < 1 GiB, 8-16 workers well under 4 GiB
        a.memory = f"{int(float(a.cpu)) // 4 + 1}Gi"
    name = re.sub(r"[^a-z0-9-]", "-", a.name.lower())[:40].strip("-")
    stamp = time.strftime("%m%d-%H%M%S")
    job = f"btc-{name}-{stamp}"[:63].rstrip("-")
    run_dir = f"{REMOTE}/{name}-{stamp}"
    # Ship scratchpad scripts the command runs; fetch scratchpad paths it writes.
    scratch_args = [w for w in words if w.startswith(SCRATCH)]
    includes = [Path(p) for p in a.include]
    includes += [Path(w) for w in scratch_args if Path(w).is_file() and w.endswith(".py")]
    fetch = [str(Path(f) if Path(f).is_absolute() else Path("/work/wt") / f) for f in a.fetch]
    fetch += [w for w in scratch_args if not w.endswith(".py")]
    m = re.search(r"gate_g1\.py.*--family\s+(\S+)", cmd)
    if m and "--out" not in words:
        fetch.append(f"/work/wt/outputs/blender-train-1m/g1/{m.group(1)}.json")
    mkdirs = sorted({str(Path(f).parent) for f in fetch if f.startswith(SCRATCH)})
    files = {
        "code.tar.gz": pack(includes),
        "fetch.txt": ("\n".join(fetch) + "\n").encode(),
        "mkdirs.txt": ("\n".join(mkdirs) + "\n").encode(),
        "cmd.txt": (cmd + "\n").encode(),
    }
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as t:
        for fn, data in files.items():
            ti = tarfile.TarInfo(fn)
            ti.size = len(data)
            t.addfile(ti, io.BytesIO(data))
    subprocess.run(["kubectl", "-n", cluster.NS, "exec", "-i", cluster.POD, "--", "sh", "-c",
                    f"mkdir -p {run_dir} && tar -xf - -C {run_dir}"],
                   input=buf.getvalue(), check=True)  # fmt: skip
    body = json.dumps(manifest(job, run_dir, cmd, a.cpu, a.memory, a.timeout + 1800))
    subprocess.run(["kubectl", "-n", cluster.NS, "apply", "-f", "-"], input=body.encode(),
                   check=True, capture_output=True)  # fmt: skip
    print(f"submitted {job}; log {run_dir}/log.txt", flush=True)
    if a.no_wait:
        return
    t0 = time.time()
    while True:
        rc = pvc(f"cat {run_dir}/exit 2>/dev/null").strip()
        if rc:
            break
        st = subprocess.run(
            ["kubectl", "-n", cluster.NS, "get", "job", job, "-o", "jsonpath={.status.failed}"],
            capture_output=True,
            text=True,
        ).stdout
        if st and int(st) >= 3:
            rc = "98"
            break
        if time.time() - t0 > a.timeout + 1800:
            rc = "99"
            break
        time.sleep(15)
    print(pvc(f"tail -c 6000 {run_dir}/log.txt"), flush=True)
    data = subprocess.run(
        [
            "kubectl",
            "-n",
            cluster.NS,
            "exec",
            cluster.POD,
            "--",
            "sh",
            "-c",
            f"cat {run_dir}/fetch.tar 2>/dev/null",
        ],
        capture_output=True,
    ).stdout
    if data:
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            for mem in t.getmembers():
                path = "/" + mem.name
                if path.startswith("/work/wt/"):
                    path = str(ROOT / path[len("/work/wt/") :])
                mem.name = path.lstrip("/")
                t.extract(mem, "/", filter="data")
                if mem.isfile():
                    print("fetched", path, flush=True)
    subprocess.run(["kubectl", "-n", cluster.NS, "delete", "job", job, "--wait=false"],
                   capture_output=True)  # fmt: skip
    print(f"exit {rc} ({time.time() - t0:.0f} s)", flush=True)
    sys.exit(int(rc))


if __name__ == "__main__":
    main()
