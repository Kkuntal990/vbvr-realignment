"""Stage the G-45 re-render bundle on the PVC and submit an Indexed GPU Job (one sample per index).

Follows scripts/selected_renders/cluster.py: namespace svcl-self-improve, generic <=48 GB
GPUs via node affinity copied from k8s/blender-natural-2500/final-pilot-r27.json, no
tolerations, no priorityClassName. Each index renders one sample with scene.py on CUDA,
encodes H.264 yuv420p +faststart at the native fps, and writes to
/outputs/g45-rerender-20260924/cluster/<sample>/.

    .venv/bin/python scripts/g45_rerender/cluster.py stage
    .venv/bin/python scripts/g45_rerender/cluster.py submit --name g45-rerender-20260924-videos \
        --samples 00001,00002,00003,00004 [--probe 0,30]
    .venv/bin/python scripts/g45_rerender/cluster.py fetch --samples 00001,00002,00003,00004
"""

import argparse
import hashlib
import json
import subprocess
import tarfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ROOT = REPO / "outputs/g45-rerender-20260924"
REMOTE = "/outputs/g45-rerender-20260924"
K = ["kubectl", "--context", "nautilus", "-n", "svcl-self-improve"]
POD = "g45-rerender-fetch"  # k8s/g45-rerender/pod-fetch.yaml (think-gen-mon died mid-task)
ASSETS = REPO / "assets/theme-real-v3"
ASSET_FILES = ["pbr/Concrete034", "pbr/Metal032", "pbr/Metal046A", "hdri/storeroom_2k.hdr"]


def run(a: list[str], **kw) -> subprocess.CompletedProcess:
    """subprocess.run with check=True."""
    return subprocess.run(a, check=True, **kw)


def stage() -> str:
    """Tar scene.py + every sample's scene.json + the four assets and copy it to the PVC."""
    tar = ROOT / "work/bundle.tar.gz"
    with tarfile.open(tar, "w:gz") as t:
        t.add(REPO / "scripts/g45_rerender/scene.py", arcname="scene.py")
        for sj in sorted((ROOT / "work").glob("0000?/scene.json")):
            t.add(sj, arcname=f"work/{sj.parent.name}/scene.json")
        for rel in ASSET_FILES:
            t.add(ASSETS / rel, arcname=f"assets/{rel}")
    sha = hashlib.sha256(tar.read_bytes()).hexdigest()
    dest = f"{REMOTE}/source/{sha}"
    run(K + ["exec", POD, "--", "mkdir", "-p", dest])
    run(K + ["cp", str(tar), f"{POD}:{dest}/bundle.tar.gz"])
    info = {"sha256": sha, "path": f"{dest}/bundle.tar.gz", "bytes": tar.stat().st_size}
    (ROOT / "work/bundle.json").write_text(json.dumps(info, indent=2))
    print(sha, flush=True)
    return sha


RUNTIME = r"""set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
S=$(python -c "import json,os;print(json.loads(os.environ['SAMPLES'])[int(os.environ.get('JOB_COMPLETION_INDEX','0'))])")
OUT=/outputs/g45-rerender-20260924/cluster${PROBE:+-probe}/$S
mkdir -p /tmp/g45/{src,blender,frames} $OUT
apt-get update -qq
apt-get install -y -qq ffmpeg xz-utils libx11-6 libxi6 libxrender1 libxfixes3 libxxf86vm1 libgl1 libegl1 libsm6 libxkbcommon0 libwayland-client0 >/tmp/g45/apt.log
python - <<'UNPACK'
import os,hashlib,tarfile,pathlib
p=pathlib.Path(os.environ['BUNDLE']);assert hashlib.sha256(p.read_bytes()).hexdigest()==os.environ['BUNDLE_SHA']
with tarfile.open(p) as t:t.extractall('/tmp/g45/src',filter='data')
b=pathlib.Path('/outputs/bench500-blender/tools/blender-4.3.2-linux-x64.tar.xz')
assert hashlib.sha256(b.read_bytes()).hexdigest()==b.with_name(b.name+'.sha256').read_text().split()[0]
UNPACK
tar -xJf /outputs/bench500-blender/tools/blender-4.3.2-linux-x64.tar.xz -C /tmp/g45/blender --strip-components=1
PROBE_ARGS=""
if [ -n "${PROBE:-}" ]; then PROBE_ARGS="--probe $PROBE"; fi
/tmp/g45/blender/blender -b --factory-startup --python-exit-code 1 -P /tmp/g45/src/scene.py -- \
  --scene /tmp/g45/src/work/$S/scene.json --out /tmp/g45/frames --samples $SAMPLES_SPP \
  --device CUDA --assets /tmp/g45/src/assets $PROBE_ARGS > /tmp/g45/render.log 2>&1 || { tail -80 /tmp/g45/render.log; exit 1; }
grep -E "G45_DONE" /tmp/g45/render.log
cp /tmp/g45/render.log $OUT/render.log
cp /tmp/g45/frames/render_report.json $OUT/render_report.json
if [ -z "${PROBE:-}" ]; then
  FPS=$(python -c "import json;d=json.load(open('/tmp/g45/src/work/$S/scene.json'));f=d['fps'];print(int(f) if float(f).is_integer() else f)")
  /usr/bin/ffmpeg -nostdin -v error -y -framerate $FPS -start_number 0 -i /tmp/g45/frames/frame_%04d.png \
    -c:v libx264 -preset slow -crf 16 -pix_fmt yuv420p -r $FPS -movflags +faststart /tmp/g45/video.mp4
  cp /tmp/g45/video.mp4 $OUT/video.mp4
fi
mkdir -p $OUT/frames
cp /tmp/g45/frames/frame_*.png $OUT/frames/
python -c "import json,hashlib,os;print(json.dumps({'sample':'$S','bundle_sha256':os.environ['BUNDLE_SHA'],'node':os.environ.get('NODE_NAME')}))" > $OUT/complete.json
echo G45_COMPLETE $S
"""


def submit(name: str, samples: list[str], probe: str, spp: int) -> None:
    """Write k8s/g45-rerender/<name>.json and apply it."""
    info = json.loads((ROOT / "work/bundle.json").read_text())
    tmpl = json.loads((REPO / "k8s/blender-natural-2500/final-pilot-r27.json").read_text())
    affinity = tmpl["spec"]["template"]["spec"]["affinity"]
    env = [
        {"name": "BUNDLE", "value": info["path"]},
        {"name": "BUNDLE_SHA", "value": info["sha256"]},
        {"name": "SAMPLES", "value": json.dumps(samples)},
        {"name": "SAMPLES_SPP", "value": str(spp)},
        {"name": "PROBE", "value": probe},
        {"name": "NVIDIA_DRIVER_CAPABILITIES", "value": "compute,utility,graphics"},
        {"name": "NODE_NAME", "valueFrom": {"fieldRef": {"fieldPath": "spec.nodeName"}}},
    ]
    pod = {
        "restartPolicy": "Never",
        "affinity": affinity,
        "containers": [
            {
                "name": "render",
                "image": "pytorch/pytorch:2.4.0-cuda12.4-cudnn9-devel",
                "command": ["bash", "-lc", RUNTIME],
                "env": env,
                "resources": {
                    "requests": {
                        "cpu": "2",
                        "memory": "6Gi",
                        "nvidia.com/gpu": "1",
                        "ephemeral-storage": "8Gi",
                    },
                    "limits": {
                        "cpu": "2",
                        "memory": "6Gi",
                        "nvidia.com/gpu": "1",
                        "ephemeral-storage": "8Gi",
                    },
                },
                "volumeMounts": [{"name": "outputs", "mountPath": "/outputs"}],
            }
        ],
        "volumes": [
            {"name": "outputs", "persistentVolumeClaim": {"claimName": "think-gen-outputs-pvc"}}
        ],
    }
    n = len(samples)
    job = {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {
            "name": name,
            "namespace": "svcl-self-improve",
            "labels": {"app": "g45-rerender"},
        },
        "spec": {
            "completionMode": "Indexed",
            "completions": n,
            "parallelism": n,
            "backoffLimitPerIndex": 1,
            "maxFailedIndexes": n,
            "activeDeadlineSeconds": 7200,
            "ttlSecondsAfterFinished": 86400,
            "template": {"metadata": {"labels": {"app": "g45-rerender"}}, "spec": pod},
        },
    }
    d = REPO / "k8s/g45-rerender"
    d.mkdir(exist_ok=True)
    p = d / f"{name}.json"
    p.write_text(json.dumps(job, indent=2))
    run(K + ["apply", "-f", str(p)])
    print(p)


def fetch(samples: list[str], probe: bool) -> None:
    """Copy each sample's cluster output into work/<S>/cluster/."""
    for s in samples:
        dst = ROOT / "work" / s / ("cluster-probe" if probe else "cluster")
        dst.mkdir(parents=True, exist_ok=True)
        src = f"{REMOTE}/{'cluster-probe' if probe else 'cluster'}/{s}"
        with (dst / "bundle.tar").open("wb") as f:
            run(K + ["exec", POD, "--", "tar", "-C", src, "-cf", "-", "."], stdout=f)
        run(["tar", "-xf", str(dst / "bundle.tar"), "-C", str(dst)])
        (dst / "bundle.tar").unlink()
        print("fetched", s, dst)


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["stage", "submit", "fetch"])
    ap.add_argument("--name", default="")
    ap.add_argument("--samples", default="00001,00002,00003,00004")
    ap.add_argument("--probe", default="")
    ap.add_argument("--spp", type=int, default=32)
    a = ap.parse_args()
    samples = a.samples.split(",")
    if a.action == "stage":
        stage()
    elif a.action == "submit":
        submit(a.name, samples, a.probe, a.spp)
    else:
        fetch(samples, bool(a.probe))


if __name__ == "__main__":
    main()
