# ruff: noqa: E501 - RUNTIME below is the render pod's shell/Python source, kept verbatim.
"""Package the G-168 fix as a frozen bundle and render it on the cluster.

    uv run python scripts/pilot_real/g168_fix/submit.py package
    uv run python scripts/pilot_real/g168_fix/submit.py submit --name g168-fix-probe-r1 --mode probe
    uv run python scripts/pilot_real/g168_fix/submit.py fetch --mode videos

The package is the frozen bundle that rendered the published G-168 clips
(a2e8da568d824ba6feb30549d6216bf27522096108a0f8796775ce4039cbc75b, pulled from the PVC and
verified by sha256) plus exactly two added files: render_g168_fix.py and
g168_mark_plan.json. Nothing in the live scripts/pilot_real tree is read, so other families'
concurrent edits cannot leak in. Outputs go to /outputs/g168-rerender-20260925/<mode>/G-168/<s>/.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import shutil
import subprocess
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
RUN = ROOT / "outputs/g168-rerender-20260925"
WORK = RUN / "_work"
REMOTE = "/outputs/g168-rerender-20260925"
BASE_SHA = "a2e8da568d824ba6feb30549d6216bf27522096108a0f8796775ce4039cbc75b"
BASE_REMOTE = f"/outputs/pilot-real-20260921/source/{BASE_SHA}/bundle.tar.gz"
ASSET_SHA = "edc74f2d0173c960ac3b20e695e523cf0b0fab6d33e4829f1d5a60d64216ecfa"
K = ["kubectl", "-n", "svcl-self-improve"]
POD = "pilot-real-stage"  # shared staging pod: exec only, never recreate or delete
SAMPLES = ["00000", "00001", "00002", "00003", "00004"]
BAD_NODES = [
    "uicnrp-fiona2.evl.uic.edu",
    "nautilus-ext-gpu01.fullerton.edu",
    "gpu-18.nrp.mghpcc.org",
    "k8s-haosu-22.sdsc.optiputer.net",
    "gpn-fiona-mizzou-8.rnet.missouri.edu",
    "hcc-nrp-shor-c6017.unl.edu",
]


def run(args, **kw):
    return subprocess.run([str(a) for a in args], check=True, **kw)


def package() -> str:
    base = WORK / "bundles/a2e8.tar.gz"
    if not base.exists():
        base.parent.mkdir(parents=True, exist_ok=True)
        with base.open("wb") as fh:
            run(K + ["exec", POD, "--", "cat", BASE_REMOTE], stdout=fh)
    assert hashlib.sha256(base.read_bytes()).hexdigest() == BASE_SHA
    plan = WORK / "pkg/g168_mark_plan.json"
    run(
        [
            "uv",
            "run",
            "python",
            HERE / "plan_marks.py",
            "--inputs",
            WORK / "bundles/a2e8/input/G-168",
            "--out",
            plan,
        ],
        cwd=ROOT,
    )
    tar_path = WORK / "pkg/bundle.tar.gz"
    added = {
        "render_g168_fix.py": (HERE / "render_g168_fix.py").read_bytes(),
        "g168_mark_plan.json": plan.read_bytes(),
    }
    # Re-emit the base members byte-for-byte, then the two overlay files; fixed mtimes keep
    # the package sha a function of content only.
    with tarfile.open(base) as src, tarfile.open(tar_path, "w:gz", compresslevel=6) as dst:
        for member in src.getmembers():
            if member.isfile():
                data = src.extractfile(member).read()
                assert member.name not in added, member.name
                info = tarfile.TarInfo(member.name)
                info.size, info.mtime, info.mode = len(data), 0, 0o644
                dst.addfile(info, io.BytesIO(data))
        for name, data in added.items():
            info = tarfile.TarInfo(name)
            info.size, info.mtime, info.mode = len(data), 0, 0o644
            dst.addfile(info, io.BytesIO(data))
    sha = hashlib.sha256(tar_path.read_bytes()).hexdigest()
    dest = f"{REMOTE}/source/{sha}"
    with tar_path.open("rb") as fh:
        run(
            K
            + [
                "exec",
                "-i",
                POD,
                "--",
                "sh",
                "-c",
                f"mkdir -p {dest} && cat > {dest}/bundle.tar.gz.part && mv {dest}/bundle.tar.gz.part {dest}/bundle.tar.gz",
            ],
            stdin=fh,
        )
    remote = subprocess.check_output(
        K + ["exec", POD, "--", "sha256sum", f"{dest}/bundle.tar.gz"], text=True
    ).split()[0]
    assert remote == sha, (remote, sha)
    info = {
        "sha256": sha,
        "path": f"{dest}/bundle.tar.gz",
        "bytes": tar_path.stat().st_size,
        "base_bundle_sha256": BASE_SHA,
        "added": {n: hashlib.sha256(d).hexdigest() for n, d in added.items()},
    }
    (WORK / "pkg/package.json").write_text(json.dumps(info, indent=2))
    print(json.dumps(info, indent=2))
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
 assert fam=='G-168',unit
 out=pathlib.Path(os.environ['OUT_ROOT'])/MODE/fam/sid;out.mkdir(parents=True,exist_ok=True)
 if (out/'complete.json').exists():
  if json.loads((out/'complete.json').read_text()).get('bundle_sha256')==os.environ['BUNDLE_SHA']:
   print('G168_ALREADY_COMPLETE',design,sid,flush=True);return
  (out/'complete.json').unlink()
 work=pathlib.Path('/tmp/pilot/work');shutil.rmtree(work,ignore_errors=True);work.mkdir()
 cmd=['/tmp/pilot/blender/blender','-b','-t','1','--python-exit-code','1','--python','/tmp/pilot/source/render_g168_fix.py','--',
      '--design',design,'--family',fam,'--sample',sid,'--cards','/tmp/pilot/source/cards.json',
      '--out',str(work),'--assets','/tmp/pilot/source/assets','--inputs','/tmp/pilot/source/input',
      '--size',os.environ['SIZE'],'--samples',os.environ['SPP'],'--device','gpu']
 if MODE=='probe':cmd+=['--probe']
 start=time.time();local_log=work/'render.log';gpu=[]
 with local_log.open('w') as log:
  p=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT)
  while p.poll() is None:
   try:gpu.append({'s':round(time.time()-start,1),'v':subprocess.check_output(['nvidia-smi','--query-gpu=utilization.gpu,memory.used','--format=csv,noheader,nounits'],text=True).strip()})
   except Exception:pass
   time.sleep(3)
  shutil.copy2(local_log,out/'render.log')
  if p.returncode:
   print(local_log.read_text()[-6000:]);raise RuntimeError('Blender failed '+str(p.returncode))
 assert 'G168_FIX_COMPLETE' in local_log.read_text()
 meta=json.load(open(work/'render.json'))
 vals=[float(str(g['v']).split(',')[0]) for g in gpu if str(g.get('v','')).split(',')[0].strip().isdigit()]
 meta.update(bundle_sha256=os.environ['BUNDLE_SHA'],elapsed_seconds=round(time.time()-start,1),namespace='svcl-self-improve',
             gpu_utilization_mean=round(sum(vals)/len(vals),1) if vals else None,gpu_utilization_peak=max(vals) if vals else None)
 rendered=sorted((work/'frames').glob('frame_*.png'))
 marks=[('first',rendered[0]),('middle',rendered[len(rendered)//2]),('last',rendered[-1])]
 for label,f in marks:shutil.copy2(f,out/(label+'.png'))
 if MODE=='probe':
  for f in rendered:shutil.copy2(f,out/f.name)
 sheet=Image.new('RGB',(1152,412),'#eeece7');draw=ImageDraw.Draw(sheet)
 for col,(label,f) in enumerate(marks):
  im=Image.open(f);im.thumbnail((384,384));sheet.paste(im,(col*384,28));draw.text((col*384+8,9),f'{fam} {sid} {label}',fill='black')
 sheet.save(out/'contact.jpg',quality=92)
 if MODE=='videos':
  fps=str(meta['fps'])
  subprocess.run(['/usr/bin/ffmpeg','-nostdin','-hide_banner','-loglevel','error','-threads','1','-y','-framerate',fps,'-i',str(work/'frames/frame_%04d.png'),'-c:v','libx264','-threads','1','-crf','17','-pix_fmt','yuv420p','-r',fps,'-movflags','+faststart','-an',str(work/'video.mp4')],check=True)
  probe=json.loads(subprocess.check_output(['/usr/bin/ffprobe','-v','error','-count_frames','-select_streams','v:0','-show_entries','stream=nb_read_frames,width,height,r_frame_rate,codec_name,pix_fmt','-of','json',str(work/'video.mp4')],text=True))['streams'][0]
  assert int(probe['nb_read_frames'])==meta['frames'],probe
  subprocess.run(['/usr/bin/ffmpeg','-v','error','-threads','1','-i',str(work/'video.mp4'),'-f','null','-'],check=True)
  meta['video_sha256']=hashlib.sha256((work/'video.mp4').read_bytes()).hexdigest();meta['video_probe']=probe
  shutil.copy2(work/'video.mp4',out/'video.mp4')
 (out/'render.json').write_text(json.dumps(meta,indent=2))
 (out/'complete.json').write_text(json.dumps(meta,indent=2));print('G168_COMPLETE',design,sid,round(time.time()-start,1),flush=True)
failed=[]
for unit in units[idx::shards]:
 try:do_unit(unit)
 except Exception as e:print('UNIT_FAILED',unit,repr(e),flush=True);failed.append(unit)
if failed:raise SystemExit(1)
WORK
"""


def submit(name: str, mode: str, samples: list[str], size: int, spp: int) -> None:
    info = json.loads((WORK / "pkg/package.json").read_text())
    base = json.loads((ROOT / "k8s/selected-renders/selected-correction-r1.json").read_text())
    affinity = base["spec"]["template"]["spec"]["affinity"]
    assert "tolerations" not in json.dumps(base["spec"]["template"]["spec"])
    # Nodes the concurrent pilot-real jobs exclude (slow image pulls / broken GPUs).
    affinity = json.loads(json.dumps(affinity))
    for term in affinity["nodeAffinity"]["requiredDuringSchedulingIgnoredDuringExecution"][
        "nodeSelectorTerms"
    ]:
        term["matchExpressions"].append(
            {"key": "kubernetes.io/hostname", "operator": "NotIn", "values": BAD_NODES}
        )
    units = [["G-168-S1", "G-168", s] for s in samples]
    shards = len(units)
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
                    {"name": "OUT_ROOT", "value": REMOTE},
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
            "labels": {"app": "g168-fix", "mode": mode},
        },
        "spec": {
            "completionMode": "Indexed",
            "completions": shards,
            "parallelism": shards,
            "backoffLimitPerIndex": 1,
            "maxFailedIndexes": shards,
            "activeDeadlineSeconds": 7200,
            "ttlSecondsAfterFinished": 86400,
            "template": {"metadata": {"labels": {"app": "g168-fix", "mode": mode}}, "spec": pod},
        },
    }
    p = WORK / "k8s" / f"{name}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(job, indent=2))
    run(K + ["apply", "-f", p])
    print(p)


def fetch(mode: str) -> None:
    dest = WORK / "fetch" / mode
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    cmd = f"cd {REMOTE}/{mode} && tar -cf - G-168"
    tar = dest / "_fetch.tar"
    with tar.open("wb") as fh:
        run(K + ["exec", POD, "--", "sh", "-c", cmd], stdout=fh)
    run(["tar", "-xf", tar, "-C", dest])
    tar.unlink()
    print(sorted(str(p.relative_to(dest)) for p in dest.rglob("*") if p.is_file()))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["package", "submit", "fetch"])
    ap.add_argument("--name")
    ap.add_argument("--mode", default="probe", choices=["probe", "videos"])
    ap.add_argument("--samples", default=",".join(SAMPLES))
    ap.add_argument("--size", type=int, default=1024)
    ap.add_argument("--spp", type=int, default=96)
    args = ap.parse_args()
    if args.action == "package":
        package()
    elif args.action == "submit":
        submit(args.name, args.mode, args.samples.split(","), args.size, args.spp)
    else:
        fetch(args.mode)


if __name__ == "__main__":
    main()
