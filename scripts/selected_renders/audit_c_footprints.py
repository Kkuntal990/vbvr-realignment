"""Conservative projected product-footprint clearance audit; no Blender needed."""
import json
from pathlib import Path
import numpy as np
from prepare_c import ROOT
CAMERA=[(-.325,.325,-.215,.235),(-.264,.264,-.22,.225),(-.245,.245,-.365,.31),(-.19,.19,-.33,.49),(-.25,.25,-.275,.275)]
CAMP=[(-.31,.32,-.265,.265),(-.2,.2,-.448,.36),(-.245,.245,-.36,.36),(-.21,.21,-.255,.245),(-.26,.26,-.26,.26),(-.255,.255,-.34,.34)]
HELMET=(-.30,.30,-.423,.345)
results=[]
for fid in ['O-5','O-58','O-59','O-60','O-61']:
 for si in range(5):
  p=json.loads((ROOT/f'outputs/selected-renders-20260921/input/{fid}/{si:05d}/input.json').read_text());obs=p['objects'];initial=sorted([o for o in obs if o['birth']==0],key=lambda o:o['path'][0][0]);mapping={o['id']:j for j,o in enumerate(initial)};target=initial[[1,1,2,4,4][si]]['id'] if fid=='O-61' else None;items=[];scale=1.2 if fid=='O-61' else 1.32;stretch=(1.25,3) if fid=='O-61' else (1.2,2.2) if fid=='O-59' else (1,1)
  for oi,o in enumerate(obs):
   idx=mapping.get(o['id'],len(initial)+oi);new=o['birth']>0
   bounds=CAMP[idx%6] if fid=='O-58' else (HELMET if new or o['id']==target else CAMP[idx%6]) if fid=='O-61' else CAMERA[(1 if fid=='O-59' and new else 2 if fid=='O-60' and new else idx)%5]
   q=np.array(o['path']);q[:,0]=(q[:,0]-512)*.01*stretch[0];q[:,1]=(512-(544+(q[:,1]-544)*stretch[1]))*.01
   rect=np.tile(np.array(bounds)*scale,(len(q),1));rect[:,0:2]+=q[:,0,None];rect[:,2:4]+=q[:,1,None];items.append((o,rect))
  if fid=='O-5':
   for o,rect in items:
    if max(o['alpha'][-3:])<.15:
     cx=(o['path'][0][0]-512)*.01;cy=(512-o['path'][0][1])*.01;r=rect[0]
     assert r[0]>cx-.52+.02 and r[1]<cx+.52-.02 and r[2]>cy-.625+.02 and r[3]<cy+.625-.02,(fid,si,'annotation covers item')
  failures=[];min_gap=100
  for fi in range(p['frames']):
   for j,(a,ra) in enumerate(items):
    if a['alpha'][fi]<.05:continue
    assert np.max(np.abs(ra[fi]))<(5.9 if fid in ['O-59','O-61'] else 5.4),(fid,si,'framing',a['id'],fi,ra[fi])
    for b,rb in items[j+1:]:
     if b['alpha'][fi]<.05:continue
     if fid=='O-60' and (a['birth']>0 or b['birth']>0) and np.linalg.norm(np.array(a['path'][fi])-b['path'][fi])<20:continue
     gap=max(rb[fi,0]-ra[fi,1],ra[fi,0]-rb[fi,1],rb[fi,2]-ra[fi,3],ra[fi,2]-rb[fi,3]);min_gap=min(min_gap,float(gap))
     if gap<0:failures.append([fi,a['id'],b['id'],float(gap)])
  results.append({'family':fid,'sample':f'{si:05d}','minimum_clearance_world_units':min_gap,'overlap_frames':failures,'status':'pass' if not failures else 'fail'})
  print(fid,si,'minclearance',round(min_gap,4),'overlaps',len(failures))
out=ROOT/'outputs/selected-renders-20260921/footprint-audit-c.json';out.write_text(json.dumps({'method':'Conservative full modeled product AABBs, all native frames, visible alpha>=0.05. Only explicit original/replacement crossfades may overlap. Framing within ortho10.8 (11.8 for insertion/quota layouts).','results':results},indent=2));assert all(x['status']=='pass' for x in results)
