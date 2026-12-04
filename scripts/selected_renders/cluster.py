"""Freeze selected scene source and submit finite, low-CPU GPU jobs."""
import argparse,json,hashlib,tarfile,subprocess,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];CAM=ROOT/'outputs/selected-renders-20260921';REMOTE='/outputs/selected-renders-20260921'
K=['kubectl','--context','nautilus','-n','svcl-self-improve'];POD='selected-render-stage-20260921'
def run(a,**kw):return subprocess.run(a,check=True,**kw)
def stage():
 build=CAM/'bundle';build.mkdir(exist_ok=True)
 for p in (ROOT/'scripts/selected_renders').glob('*.py'):
  if p.name not in ['cluster.py']:shutil.copy2(p,build/p.name)
 shutil.copy2(ROOT/'scripts/design_previews/render_designs.py',build/'render_designs.py')
 shutil.copytree(CAM/'input',build/'input',dirs_exist_ok=True)
 if (build/'assets').exists():shutil.rmtree(build/'assets')
 tar=CAM/'bundle.tar.gz'
 with tarfile.open(tar,'w:gz') as t:
  for p in sorted(build.rglob('*')):
   if p.is_file():t.add(p,arcname=str(p.relative_to(build)),recursive=False)
 sha=hashlib.sha256(tar.read_bytes()).hexdigest();dest=REMOTE+'/source/'+sha
 run(K+['exec',POD,'--','mkdir','-p',dest])
 run(K+['cp',str(tar),POD+':'+dest+'/bundle.tar.gz'])
 (CAM/'bundle.json').write_text(json.dumps({'sha256':sha,'path':dest+'/bundle.tar.gz','bytes':tar.stat().st_size},indent=2))
 print(sha,flush=True);return sha
RUNTIME=r'''set -euo pipefail
export DEBIAN_FRONTEND=noninteractive OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
python - <<'CHECK'
import subprocess,ctypes
for row in subprocess.check_output(['nvidia-smi','--query-gpu=name,memory.total','--format=csv,noheader,nounits'],text=True).splitlines():
 name,mem=row.rsplit(',',1)
 assert 'A100' not in name.upper() and float(mem)<=49152,row
assert ctypes.CDLL('libcuda.so.1').cuInit(0)==0
CHECK
mkdir -p /tmp/selected/{source,blender,work}
apt-get update -qq
apt-get install -y -qq ffmpeg xz-utils libx11-6 libxi6 libxrender1 libxfixes3 libxxf86vm1 libgl1 libegl1 libsm6 libxkbcommon0 libwayland-client0 >/tmp/selected/apt.log
python - <<'UNPACK'
import os,hashlib,tarfile,pathlib
p=pathlib.Path(os.environ['BUNDLE']);assert hashlib.sha256(p.read_bytes()).hexdigest()==os.environ['BUNDLE_SHA']
with tarfile.open(p) as t:t.extractall('/tmp/selected/source',filter='data')
a=pathlib.Path('/outputs/design-previews-v2-20260917/source/design-assets.tar.gz');assert hashlib.sha256(a.read_bytes()).hexdigest()=='edc74f2d0173c960ac3b20e695e523cf0b0fab6d33e4829f1d5a60d64216ecfa'
with tarfile.open(a) as t:t.extractall('/tmp/selected/source/assets',filter='data')
b=pathlib.Path('/outputs/bench500-blender/tools/blender-4.3.2-linux-x64.tar.xz');assert hashlib.sha256(b.read_bytes()).hexdigest()==b.with_name(b.name+'.sha256').read_text().split()[0]
UNPACK
tar -xJf /outputs/bench500-blender/tools/blender-4.3.2-linux-x64.tar.xz -C /tmp/selected/blender --strip-components=1
python -u - <<'WORK'
import os,json,subprocess,pathlib,shutil,hashlib,time
from PIL import Image,ImageDraw
units=json.loads(os.environ['UNITS']);idx=int(os.environ.get('JOB_COMPLETION_INDEX','0'));shards=int(os.environ['WORKER_SHARDS'])
def do_unit(unit):
 fid,sid,design=unit
 out=pathlib.Path('/outputs/selected-renders-20260921')/os.environ['MODE']/design/sid;out.mkdir(parents=True,exist_ok=True)
 if (out/'complete.json').exists():
  existing=json.loads((out/'complete.json').read_text())
  if existing.get('bundle_sha256')==os.environ['BUNDLE_SHA']:
   print('SELECTED_ALREADY_COMPLETE',design,sid,flush=True);return
  (out/'complete.json').unlink()
 work=pathlib.Path('/tmp/selected/work');shutil.rmtree(work,ignore_errors=True);work.mkdir();inp=pathlib.Path('/tmp/selected/source/input')/fid/sid/'input.json'
 data=json.loads(inp.read_text())
 if 'natural_prompts' in data:data['natural_prompt']=data['natural_prompts'][design]
 local_input=work/'input.json';local_input.write_text(json.dumps(data));inp=local_input
 cmd=['/tmp/selected/blender/blender','-b','-t','1','--python-exit-code','1','--python','/tmp/selected/source/render.py','--','--input',str(inp),'--out',str(work),'--assets','/tmp/selected/source/assets','--size','1280','--samples','96','--design',design]
 if os.environ['MODE']=='probe':cmd+=['--probe']
 start=time.time()
 # Blender flushes thousands of progress lines. Keep this on node-local disk;
 # writing each line through the shared PVC stalls GPU scene preparation.
 local_log=work/'render.log'
 gpu_samples=[]
 with local_log.open('w') as log:
  p=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT)
  while p.poll() is None:
   try:
    stat=subprocess.check_output(['nvidia-smi','--query-gpu=utilization.gpu,memory.used','--format=csv,noheader,nounits'],text=True).strip()
    gpu_samples.append({'seconds':round(time.time()-start,2),'value':stat})
   except Exception:pass
   time.sleep(2)
  shutil.copy2(local_log,out/'render.log')
  if p.returncode:
   print(local_log.read_text()[-6000:]);raise RuntimeError('Blender process failed '+str(p.returncode))
 meta=json.load(open(work/'render.json'));meta.update(design_id=design,bundle_sha256=os.environ['BUNDLE_SHA'],elapsed_seconds=time.time()-start,namespace='svcl-self-improve',gpu_utilization_samples=gpu_samples)
 (out/'render.json').write_text(json.dumps(meta,indent=2))
 for label,f in [('first',1),('middle',(meta['frames']+1)//2),('last',meta['frames'])]:shutil.copy2(work/'frames'/f'frame_{f:04d}.png',out/(label+'.png'))
 contact=Image.new('RGB',(1080,398),'#eeece7');draw=ImageDraw.Draw(contact)
 for col,(label,f) in enumerate([('first',1),('middle',(meta['frames']+1)//2),('last',meta['frames'])]):
  im=Image.open(work/'frames'/f'frame_{f:04d}.png');im.thumbnail((360,360));contact.paste(im,(col*360,28));draw.text((col*360+8,9),design+' '+sid+' '+label,fill='black')
 contact.save(out/'contact.jpg',quality=92)
 if os.environ['MODE']=='videos':
  subprocess.run(['/usr/bin/ffmpeg','-nostdin','-hide_banner','-loglevel','error','-threads','1','-y','-framerate',str(meta['fps']),'-i',str(work/'frames/frame_%04d.png'),'-c:v','libx264','-threads','1','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',str(work/'video.mp4')],check=True)
  probe=json.loads(subprocess.check_output(['/usr/bin/ffprobe','-v','error','-count_frames','-select_streams','v:0','-show_entries','stream=nb_read_frames,width,height,r_frame_rate','-of','json',str(work/'video.mp4')],text=True))['streams'][0]
  assert int(probe['nb_read_frames'])==meta['frames'] and int(probe['width'])==1280
  subprocess.run(['/usr/bin/ffmpeg','-v','error','-threads','1','-i',str(work/'video.mp4'),'-f','null','-'],check=True)
  meta['video_sha256']=hashlib.sha256((work/'video.mp4').read_bytes()).hexdigest()
  shutil.copy2(work/'video.mp4',out/'video.mp4')
 shutil.copy2(work/'scene.blend',out/'scene.blend')
 (out/'complete.json').write_text(json.dumps(meta,indent=2));print('SELECTED_COMPLETE',design,sid,flush=True)
failed=[]
for unit in units[idx::shards]:
 try:do_unit(unit)
 except Exception as e:print('UNIT_FAILED',unit,repr(e),flush=True);failed.append(unit)
if failed:raise SystemExit(1)
WORK
'''
def submit(name,units,mode,parallel):
 info=json.loads((CAM/'bundle.json').read_text());old=json.load(open(ROOT/'k8s/blender-natural-2500/final-pilot-r27.json'))
 affinity=old['spec']['template']['spec']['affinity']
 for term in affinity['nodeAffinity']['requiredDuringSchedulingIgnoredDuringExecution']['nodeSelectorTerms']:
  for expr in term['matchExpressions']:
   if expr['key']=='nvidia.com/gpu.product':expr['values']+=['Tesla-T4','Tesla-V100-PCIE-16GB','NVIDIA-GeForce-GTX-1080-Ti','NVIDIA-GeForce-GTX-1080','NVIDIA-TITAN-Xp','NVIDIA-TITAN-X-Pascal','NVIDIA-A2']
   if expr['key']=='kubernetes.io/hostname' and expr['operator']=='NotIn':expr['values']+=['patternlab.calit2.optiputer.net','k8s-chase-ci-03.calit2.optiputer.net']
 pod={'restartPolicy':'Never','affinity':affinity,'containers':[{'name':'render','image':'pytorch/pytorch:2.4.0-cuda12.4-cudnn9-devel','command':['bash','-lc',RUNTIME],'env':[{'name':'BUNDLE','value':info['path']},{'name':'BUNDLE_SHA','value':info['sha256']},{'name':'UNITS','value':json.dumps(units)},{'name':'MODE','value':mode},{'name':'WORKER_SHARDS','value':str(min(parallel,len(units)))},{'name':'NVIDIA_DRIVER_CAPABILITIES','value':'compute,utility,graphics'}],'resources':{'requests':{'cpu':'1','memory':'1536Mi','nvidia.com/gpu':'1','ephemeral-storage':'5Gi'},'limits':{'cpu':'1','memory':'1843Mi','nvidia.com/gpu':'1','ephemeral-storage':'6Gi'}},'volumeMounts':[{'name':'outputs','mountPath':'/outputs'}]}],'volumes':[{'name':'outputs','persistentVolumeClaim':{'claimName':'think-gen-outputs-pvc'}}]}
 job={'apiVersion':'batch/v1','kind':'Job','metadata':{'name':name,'namespace':'svcl-self-improve','labels':{'app':'selected-renders','mode':mode}},'spec':{'completionMode':'Indexed','completions':min(parallel,len(units)),'parallelism':min(parallel,len(units)),'backoffLimitPerIndex':0,'maxFailedIndexes':min(parallel,len(units)),'activeDeadlineSeconds':14400,'ttlSecondsAfterFinished':86400,'template':{'metadata':{'labels':{'app':'selected-renders','mode':mode}},'spec':pod}}}
 p=ROOT/'k8s/selected-renders'/f'{name}.json';p.write_text(json.dumps(job,indent=2));run(K+['apply','-f',str(p)]);print(p)
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('action',choices=['stage','submit']);ap.add_argument('--name');ap.add_argument('--units');ap.add_argument('--mode',default='probe');ap.add_argument('--parallel',type=int,default=2);a=ap.parse_args()
 if a.action=='stage':stage()
 else:submit(a.name,json.loads(a.units),a.mode,a.parallel)
