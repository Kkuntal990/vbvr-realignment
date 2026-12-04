"""Fetch validated outputs; publish only units explicitly accepted in reviews.json."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import subprocess,json,urllib.request,hashlib,shutil
ROOT=Path(__file__).resolve().parents[2];CAM=ROOT/'outputs/selected-renders-20260921';SITE=ROOT/'apps/family-review'
BASE='http://localhost:18081/'
code="""
from pathlib import Path
import json
r=Path('/outputs/selected-renders-20260921');rows=[]
for p in sorted((r/'videos').glob('*/*/complete.json')):
 try:d=json.loads(p.read_text())
 except (FileNotFoundError,json.JSONDecodeError):continue
 d.pop('gpu_utilization_samples',None);rows.append(d)
(r/'video-index.json').write_text(json.dumps(rows))
print(len(rows))
"""
subprocess.run(['kubectl','--context','nautilus','-n','svcl-self-improve','exec','-i','selected-render-stage-20260921','--','python','-'],input=code,text=True,check=True)
rows=json.load(urllib.request.urlopen(BASE+'video-index.json'));(CAM/'video-index.json').write_text(json.dumps(rows,indent=2))
reviews=json.loads((CAM/'reviews.json').read_text()) if (CAM/'reviews.json').exists() else {}
overrides={}
fidelity_overrides={}
for fidelity_file in CAM.glob('fidelity-overrides-*.json'):
 for key,value in json.loads(fidelity_file.read_text()).items():
  fidelity_overrides[key]={'fidelity_limits':[value]} if isinstance(value,str) else value
for prompt_file in CAM.glob('natural-prompts-*.json'):
 data=json.loads(prompt_file.read_text())
 if isinstance(data,list):overrides.update({(v['family'],v['sample']):v['natural_prompt'] for v in data})
 elif isinstance(data,dict):overrides.update({tuple(k.split('/')):v for k,v in data.items() if isinstance(v,str)})
catalog=json.loads((SITE/'data/renders.json').read_text());lookup={d['id']:d for d in catalog['designs']}
current={d['design_id']+'/'+d['sample']:d for d in rows}
holds=json.loads((CAM/'holds.json').read_text()) if (CAM/'holds.json').exists() else {}
for design in catalog['designs']:
 for sample in design['samples']:
  key=design['id']+'/'+sample['id'];review=reviews.get(key);artifact=current.get(key)
  if key in holds or not review or not artifact or review.get('video_sha256')!=artifact.get('video_sha256'):
   sample['status']='queued'
def collect(d):
 key=d['design_id']+'/'+d['sample'];review=reviews.get(key)
 if key in holds or not review or review['video_sha256']!=d['video_sha256']:return
 target=SITE/'public/rendered'/key;target.mkdir(parents=True,exist_ok=True)
 for name in ['video.mp4']:
  local=target/name
  if name=='video.mp4' and local.exists() and hashlib.sha256(local.read_bytes()).hexdigest()==d['video_sha256']:continue
  cached=CAM/'downloads'/key/name
  if cached.exists() and hashlib.sha256(cached.read_bytes()).hexdigest()==d['video_sha256']:shutil.copy2(cached,local)
  else:urllib.request.urlretrieve(BASE+'videos/'+key+'/'+name,local)
 assert hashlib.sha256((target/'video.mp4').read_bytes()).hexdigest()==d['video_sha256']
 first=CAM/'downloads'/key/'first.jpg'
 if first.exists():shutil.copy2(first,target/'first.jpg');poster='first.jpg'
 else:urllib.request.urlretrieve(BASE+'videos/'+key+'/first.png',target/'first.png');poster='first.png'
 native=next((ROOT/'outputs/bench500/vbvr-bench').glob('*/'+d['family']+'_*'))/d['sample']/'first_frame.png'
 shutil.copy2(native,target/'source.png')
 sample=next(s for s in lookup[d['design_id']]['samples'] if s['id']==d['sample'])
 notes=[]
 d={**d,**fidelity_overrides.get(d['family'],{}),**fidelity_overrides.get(key,{})}
 for field in ['motion_adaptation','timing_adaptation','geometry_adaptation','fidelity_limits']:
  value=d.get(field)
  if isinstance(value,str):notes.append(value)
  elif isinstance(value,list):notes.extend(str(v) for v in value)
 if not notes:notes=['A Blender reconstruction in a new setting. Object geometry and camera view differ from the original.']
 natural=overrides.get((d['family'],d['sample']),d['natural_prompt'])
 inp=CAM/'input'/d['family']/d['sample']/'input.json'
 if inp.exists():natural=json.loads(inp.read_text()).get('natural_prompts',{}).get(d['design_id'],natural)
 sample.update(status='reviewed',video='/rendered/'+key+'/video.mp4',first='/rendered/'+key+'/'+poster,sourceFirst='/rendered/'+key+'/source.png',naturalPrompt=natural,sourcePrompt=d['source_prompt'],fidelity=' '.join(notes),duration=d['frames']/d['fps'],resolution=str(d['width'])+' × '+str(d['height']))
 return key
with ThreadPoolExecutor(max_workers=6) as ex:accepted=[v for v in ex.map(collect,rows) if v]
(SITE/'data/renders.json').write_text(json.dumps(catalog,indent=2));print('Gallery accepted',len(accepted),'of',len(rows),'encoded outputs')
