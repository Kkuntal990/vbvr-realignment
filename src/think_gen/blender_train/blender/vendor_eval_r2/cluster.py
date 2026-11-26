# ruff: noqa: E501 - RUNTIME below is a shell/Python heredoc executed in the render pod;
# its lines are the pod's source, not this module's, and rewrapping them changes the script.
"""Stage the real-object pilot source to the PVC and submit GPU render jobs.

    uv run python scripts/pilot_real/cluster.py stage
    uv run python scripts/pilot_real/cluster.py submit --name pilot-real-r1 \
        --units '[["G-3","00000"],["O-15","00000"]]' --mode videos --parallel 5

Same shape as `scripts/selected_renders/cluster.py`: a frozen bundle pinned by sha256,
finite Indexed Jobs, 1 CPU / 1 permitted GPU per worker, node-local Blender logs, outputs
published to `/outputs/pilot-real-20260921/<mode>/<family>/<sample>/`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "outputs/pilot-real-20260921"
REMOTE = "/outputs/pilot-real-20260921"
K = ["kubectl", "--context", "nautilus", "-n", "svcl-self-improve"]
POD = "pilot-real-stage"
ASSET_SHA = "edc74f2d0173c960ac3b20e695e523cf0b0fab6d33e4829f1d5a60d64216ecfa"
FAMILIES = ["G-3", "O-15", "O-22", "G-206", "G-158"]


def run(args, **kw):
    return subprocess.run([str(a) for a in args], check=True, **kw)


def ensure_pod() -> None:
    """A 1-CPU staging pod with the PVC mounted; bare pods get reaped, so recreate freely."""
    spec = {
        "apiVersion": "v1",
        "kind": "Pod",
        "metadata": {
            "name": POD,
            "namespace": "svcl-self-improve",
            "labels": {"app": "pilot-real"},
        },
        "spec": {
            "restartPolicy": "Never",
            "containers": [
                {
                    "name": "stage",
                    "image": "python:3.11-slim",
                    "command": ["sleep", "21000"],
                    "resources": {
                        "requests": {"cpu": "500m", "memory": "1Gi"},
                        "limits": {"cpu": "1", "memory": "2Gi"},
                    },
                    "volumeMounts": [{"name": "outputs", "mountPath": "/outputs"}],
                }
            ],
            "volumes": [
                {"name": "outputs", "persistentVolumeClaim": {"claimName": "think-gen-outputs-pvc"}}
            ],
        },
    }
    p = ROOT / "k8s/pilot-real/pod-stage.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(spec, indent=2))
    subprocess.run([*map(str, K), "delete", "pod", POD, "--ignore-not-found"], check=False)
    run(K + ["apply", "-f", str(p)])
    run(K + ["wait", "--for=condition=Ready", f"pod/{POD}", "--timeout=180s"])


def stage() -> str:
    build = RUN / "bundle"
    shutil.rmtree(build, ignore_errors=True)
    build.mkdir(parents=True)
    # `review_closeups` reaches 32 sibling modules transitively, and a hand-kept list of
    # 12 silently omitted the builders for O-46, O-52 and O-58/59/60 — the pod died on
    # import after a clean local render. Ship every review module; they are a few KB each.
    for name in ("render_pilot.py", "render_any.py", "kits.py", "stage.py"):
        shutil.copy2(ROOT / "scripts/pilot_real" / name, build / name)
    for path in sorted((ROOT / "scripts/pilot_real").glob("review_*.py")):
        shutil.copy2(path, build / path.name)
    shutil.copy2(ROOT / "configs/pilot_real/cards.json", build / "cards.json")
    shutil.copy2(
        ROOT / "scripts/selected_renders/harness_tracks_a.py", build / "harness_tracks_a.py"
    )
    for name in ("render_designs.py", "v2_assets.py"):
        shutil.copy2(ROOT / "scripts/design_previews" / name, build / name)
    src = ROOT / "outputs/selected-renders-20260921/input"
    # Every family, not just the five the pilot hand-built: a card can name any of them.
    for fam in sorted(p.name for p in src.iterdir() if p.is_dir()):
        for smp in sorted(p.name for p in (src / fam).iterdir() if p.is_dir()):
            dst = build / "input" / fam / smp
            dst.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src / fam / smp / "input.json", dst / "input.json")
    tar = RUN / "bundle.tar.gz"
    with tarfile.open(tar, "w:gz") as t:
        for p in sorted(build.rglob("*")):
            if p.is_file():
                t.add(p, arcname=str(p.relative_to(build)), recursive=False)
    sha = hashlib.sha256(tar.read_bytes()).hexdigest()
    dest = f"{REMOTE}/source/{sha}"
    ensure_pod()
    run(K + ["exec", POD, "--", "mkdir", "-p", dest])
    run(K + ["cp", str(tar), f"{POD}:{dest}/bundle.tar.gz"])
    (RUN / "bundle.json").write_text(
        json.dumps(
            {"sha256": sha, "path": f"{dest}/bundle.tar.gz", "bytes": tar.stat().st_size}, indent=2
        )
    )
    print(sha, flush=True)
    return sha


RUNTIME = r"""set -euo pipefail
export DEBIAN_FRONTEND=noninteractive OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
python - <<'CHECK'
import subprocess,ctypes
for row in subprocess.check_output(['nvidia-smi','--query-gpu=name,memory.total','--format=csv,noheader,nounits'],text=True).splitlines():
 name,mem=row.rsplit(',',1)
 assert 'A100' not in name.upper() and float(mem)<=49152,row
assert ctypes.CDLL('libcuda.so.1').cuInit(0)==0
CHECK
mkdir -p /tmp/pilot/{source,blender,work}
apt-get update -qq
apt-get install -y -qq ffmpeg xz-utils libx11-6 libxi6 libxrender1 libxfixes3 libxxf86vm1 libgl1 libegl1 libsm6 libxkbcommon0 libwayland-client0 >/tmp/pilot/apt.log
python - <<'UNPACK'
import os,hashlib,tarfile,pathlib
p=pathlib.Path(os.environ['BUNDLE']);assert hashlib.sha256(p.read_bytes()).hexdigest()==os.environ['BUNDLE_SHA']
with tarfile.open(p) as t:t.extractall('/tmp/pilot/source',filter='data')
a=pathlib.Path('/outputs/design-previews-v2-20260917/source/design-assets.tar.gz');assert hashlib.sha256(a.read_bytes()).hexdigest()==os.environ['ASSET_SHA']
with tarfile.open(a) as t:t.extractall('/tmp/pilot/source/assets',filter='data')
b=pathlib.Path('/outputs/bench500-blender/tools/blender-4.3.2-linux-x64.tar.xz');assert hashlib.sha256(b.read_bytes()).hexdigest()==b.with_name(b.name+'.sha256').read_text().split()[0]
UNPACK
tar -xJf /outputs/bench500-blender/tools/blender-4.3.2-linux-x64.tar.xz -C /tmp/pilot/blender --strip-components=1
python -u - <<'WORK'
import os,json,subprocess,pathlib,shutil,hashlib,time
from PIL import Image,ImageDraw
units=json.loads(os.environ['UNITS']);idx=int(os.environ.get('JOB_COMPLETION_INDEX','0'));shards=int(os.environ['WORKER_SHARDS'])
MODE=os.environ['MODE']
def do_unit(unit):
 design,fam,sid=unit
 card=json.load(open('/tmp/pilot/source/cards.json'))['cards'][design]
 scene=card.get('scene')
 out=pathlib.Path('/outputs/pilot-real-20260921')/MODE/design/sid;out.mkdir(parents=True,exist_ok=True)
 if (out/'complete.json').exists():
  if json.loads((out/'complete.json').read_text()).get('bundle_sha256')==os.environ['BUNDLE_SHA']:
   print('PILOT_ALREADY_COMPLETE',design,sid,flush=True);return
  (out/'complete.json').unlink()
 work=pathlib.Path('/tmp/pilot/work');shutil.rmtree(work,ignore_errors=True);work.mkdir()
 base=['/tmp/pilot/blender/blender','-b','-t','1','--python-exit-code','1','--python']
 common=['--out',str(work),'--assets','/tmp/pilot/source/assets','--inputs','/tmp/pilot/source/input',
         '--size',os.environ['SIZE'],'--samples',os.environ['SPP'],'--device','gpu']
 if scene:
  cmd=base+['/tmp/pilot/source/render_pilot.py','--','--family',fam,'--sample',sid]+common
 else:
  cmd=base+['/tmp/pilot/source/render_any.py','--','--design',design,'--family',fam,'--sample',sid,
            '--cards','/tmp/pilot/source/cards.json']+common
 if MODE=='probe':cmd+=['--probe']
 start=time.time();local_log=work/'render.log';gpu=[]
 # Blender floods stdout; keep the log on node-local disk or the shared PVC stalls the GPU.
 with local_log.open('w') as log:
  p=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT)
  while p.poll() is None:
   try:gpu.append({'s':round(time.time()-start,1),'v':subprocess.check_output(['nvidia-smi','--query-gpu=utilization.gpu,memory.used','--format=csv,noheader,nounits'],text=True).strip()})
   except Exception:pass
   time.sleep(3)
  shutil.copy2(local_log,out/'render.log')
  if p.returncode:
   print(local_log.read_text()[-6000:]);raise RuntimeError('Blender failed '+str(p.returncode))
 meta=json.load(open(work/'render.json'))
 vals=[float(str(g['v']).split(',')[0]) for g in gpu if str(g.get('v','')).split(',')[0].strip().isdigit()]
 meta.update(bundle_sha256=os.environ['BUNDLE_SHA'],elapsed_seconds=round(time.time()-start,1),namespace='svcl-self-improve',
             gpu_utilization_samples=gpu[:400],gpu_utilization_mean=round(sum(vals)/len(vals),1) if vals else None,
             gpu_utilization_peak=max(vals) if vals else None)
 # A probe renders three frames (1, 45%, last), not the median, so take what exists.
 rendered=sorted((work/'frames').glob('frame_*.png'))
 marks=[('first',rendered[0]),('middle',rendered[len(rendered)//2]),('last',rendered[-1])]
 for label,f in marks:shutil.copy2(f,out/(label+'.png'))
 sheet=Image.new('RGB',(1152,412),'#eeece7');draw=ImageDraw.Draw(sheet)
 for col,(label,f) in enumerate(marks):
  im=Image.open(f);im.thumbnail((384,384));sheet.paste(im,(col*384,28));draw.text((col*384+8,9),f'{fam} {sid} {label}',fill='black')
 sheet.save(out/'contact.jpg',quality=92)
 if MODE=='videos':
  subprocess.run(['/usr/bin/ffmpeg','-nostdin','-hide_banner','-loglevel','error','-threads','1','-y','-framerate',str(meta['fps']),'-i',str(work/'frames/frame_%04d.png'),'-c:v','libx264','-threads','1','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',str(work/'video.mp4')],check=True)
  probe=json.loads(subprocess.check_output(['/usr/bin/ffprobe','-v','error','-count_frames','-select_streams','v:0','-show_entries','stream=nb_read_frames,width,height','-of','json',str(work/'video.mp4')],text=True))['streams'][0]
  assert int(probe['nb_read_frames'])==meta['frames'],probe
  subprocess.run(['/usr/bin/ffmpeg','-v','error','-threads','1','-i',str(work/'video.mp4'),'-f','null','-'],check=True)
  meta['video_sha256']=hashlib.sha256((work/'video.mp4').read_bytes()).hexdigest()
  shutil.copy2(work/'video.mp4',out/'video.mp4')
  subprocess.run(['/usr/bin/ffmpeg','-y','-v','error','-i',str(out/'video.mp4'),'-vf','scale=768:768:flags=lanczos','-c:v','libx264','-crf','26','-preset','slow','-pix_fmt','yuv420p','-movflags','+faststart','-an',str(out/'web.mp4')],check=True)
 (out/'render.json').write_text(json.dumps(meta,indent=2))
 (out/'complete.json').write_text(json.dumps(meta,indent=2));print('PILOT_COMPLETE',design,sid,round(time.time()-start,1),flush=True)
failed=[]
for unit in units[idx::shards]:
 try:do_unit(unit)
 except Exception as e:print('UNIT_FAILED',unit,repr(e),flush=True);failed.append(unit)
if failed:raise SystemExit(1)
WORK
"""


def submit(name: str, units: list, mode: str, parallel: int, size: int, spp: int) -> None:
    # Always ship the current code and cards: submitting against the last staged bundle
    # silently re-rendered two families with the previous round's scene code.
    stage()
    info = json.loads((RUN / "bundle.json").read_text())
    base = json.loads((ROOT / "k8s/selected-renders/selected-correction-r1.json").read_text())
    affinity = base["spec"]["template"]["spec"]["affinity"]
    shards = min(parallel, len(units))
    pod = {
        "restartPolicy": "Never",
        "affinity": affinity,
        "containers": [
            {
                "name": "render",
                "image": "pytorch/pytorch:2.4.0-cuda12.4-cudnn9-devel",
                "command": ["bash", "-lc", RUNTIME],
                "env": [
                    {"name": "BUNDLE", "value": info["path"]},
                    {"name": "BUNDLE_SHA", "value": info["sha256"]},
                    {"name": "ASSET_SHA", "value": ASSET_SHA},
                    {"name": "UNITS", "value": json.dumps(units)},
                    {"name": "MODE", "value": mode},
                    {"name": "SIZE", "value": str(size)},
                    {"name": "SPP", "value": str(spp)},
                    {"name": "WORKER_SHARDS", "value": str(shards)},
                    {"name": "NVIDIA_DRIVER_CAPABILITIES", "value": "compute,utility,graphics"},
                ],
                "resources": {
                    "requests": {
                        "cpu": "1",
                        "memory": "2Gi",
                        "nvidia.com/gpu": "1",
                        "ephemeral-storage": "6Gi",
                    },
                    # NRP policy: every limit must stay within 20% of its request.
                    "limits": {
                        "cpu": "1",
                        "memory": "2400Mi",
                        "nvidia.com/gpu": "1",
                        "ephemeral-storage": "7Gi",
                    },
                },
                "volumeMounts": [{"name": "outputs", "mountPath": "/outputs"}],
            }
        ],
        "volumes": [
            {"name": "outputs", "persistentVolumeClaim": {"claimName": "think-gen-outputs-pvc"}}
        ],
    }
    job = {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {
            "name": name,
            "namespace": "svcl-self-improve",
            "labels": {"app": "pilot-real", "mode": mode},
        },
        "spec": {
            "completionMode": "Indexed",
            "completions": shards,
            "parallelism": shards,
            "backoffLimitPerIndex": 0,
            "maxFailedIndexes": shards,
            "activeDeadlineSeconds": 14400,
            "ttlSecondsAfterFinished": 86400,
            "template": {"metadata": {"labels": {"app": "pilot-real", "mode": mode}}, "spec": pod},
        },
    }
    p = ROOT / "k8s/pilot-real" / f"{name}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(job, indent=2))
    run(K + ["apply", "-f", str(p)])
    print(p)


def fetch(mode: str, what: str = "web.mp4,contact.jpg,render.json,complete.json") -> None:
    """Pull finished artifacts off the PVC in one tar stream.

    515 samples x 7 files is ~3,600 `kubectl cp` round trips; one `tar` over `kubectl exec`
    is a single connection and finishes in under a minute.
    """
    ensure_pod()
    wanted = what.split(",")
    dest = RUN / mode
    dest.mkdir(parents=True, exist_ok=True)
    patterns = " -o ".join(f"-name '{w}'" for w in wanted)
    cmd = (
        f"cd {REMOTE}/{mode} 2>/dev/null && "
        f"find . -type f \\( {patterns} \\) -print0 | tar -czf - --null -T -"
    )
    tar = dest / "_fetch.tar.gz"
    with tar.open("wb") as fh:
        rc = subprocess.call([*map(str, K), "exec", POD, "--", "sh", "-c", cmd], stdout=fh)
    if rc or tar.stat().st_size < 100:
        print(f"fetch failed (rc {rc}, {tar.stat().st_size} bytes)")
        return
    subprocess.run(["tar", "-xzf", str(tar), "-C", str(dest)], check=True)
    tar.unlink()
    got = sorted(dest.glob("*/*/web.mp4"))
    print(f"fetched {len(got)} web clips into {dest}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["stage", "submit", "fetch", "pod"])
    ap.add_argument("--name")
    ap.add_argument("--units")
    ap.add_argument("--mode", default="probe")
    ap.add_argument("--parallel", type=int, default=5)
    ap.add_argument("--size", type=int, default=1024)
    ap.add_argument("--spp", type=int, default=96)
    ap.add_argument("--what", default="web.mp4,contact.jpg,render.json,complete.json")
    args = ap.parse_args()
    if args.action == "stage":
        stage()
    elif args.action == "pod":
        ensure_pod()
    elif args.action == "fetch":
        fetch(args.mode, args.what)
    else:
        submit(args.name, json.loads(args.units), args.mode, args.parallel, args.size, args.spp)


if __name__ == "__main__":
    main()
