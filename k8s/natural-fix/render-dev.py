"""Emit the Job manifest for one interactive render pod (Blender 4.3.2 + assets on local disk).

    python3 k8s/natural-fix/render-dev.py <index> | kubectl apply -f -

Agents send single renders to these pods with outputs/owner-review-20260922/local-o12-o13/pod_render.py.
Same image, libraries, GPU list and memory cap as scripts/pilot_real/cluster.py render jobs.
"""
import json, sys
idx = sys.argv[1] if len(sys.argv) > 1 else "0"
affinity = json.load(open("k8s/selected-renders/selected-correction-r1.json"))["spec"]["template"]["spec"]["affinity"]
setup = r"""set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq ffmpeg xz-utils libx11-6 libxi6 libxrender1 libxfixes3 libxxf86vm1 libgl1 libegl1 libsm6 libxkbcommon0 libwayland-client0 util-linux >/tmp/apt.log
mkdir -p /tmp/blender /tmp/assets /tmp/req
tar -xJf /outputs/bench500-blender/tools/blender-4.3.2-linux-x64.tar.xz -C /tmp/blender --strip-components=1
tar -xzf /outputs/design-previews-v2-20260917/source/design-assets.tar.gz -C /tmp/assets
pip install -q pillow numpy >/dev/null 2>&1 || true
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
touch /tmp/READY
sleep 43200
"""
job = {
    "apiVersion": "batch/v1", "kind": "Job",
    "metadata": {"name": f"natfix-render-dev-{idx}", "namespace": "svcl-self-improve",
                 "labels": {"app": "think-gen", "task": "natfix-render"}},
    "spec": {"backoffLimit": 0, "ttlSecondsAfterFinished": 3600, "template": {
        "metadata": {"labels": {"app": "think-gen", "task": "natfix-render"}},
        "spec": {"restartPolicy": "Never", "affinity": affinity, "containers": [{
            "name": "render", "image": "pytorch/pytorch:2.4.0-cuda12.4-cudnn9-devel",
            "command": ["bash", "-lc", setup],
            "resources": {"requests": {"cpu": "6", "memory": "20Gi", "nvidia.com/gpu": "1", "ephemeral-storage": "20Gi"},
                          "limits": {"cpu": "6", "memory": "24Gi", "nvidia.com/gpu": "1", "ephemeral-storage": "24Gi"}},
            "volumeMounts": [{"name": "outputs", "mountPath": "/outputs"}]}],
            "volumes": [{"name": "outputs", "persistentVolumeClaim": {"claimName": "think-gen-outputs-pvc"}}]}}}}
print(json.dumps(job))
