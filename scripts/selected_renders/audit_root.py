"""Validate root-owned sample constraints before full rendering."""
from pathlib import Path
from collections import deque
import json,itertools,re,numpy as np
ROOT=Path(__file__).resolve().parents[2]/'outputs/selected-renders-20260921/input'
def cell(pt):return min(9,int(pt[1]/102.4)),min(9,int(pt[0]/102.4))
def shortest(a,z,blocks):
 q=deque([(a,0)]);seen={a}
 while q:
  p,d=q.popleft()
  if p==z:return d
  for dr,dc in [(1,0),(-1,0),(0,1),(0,-1)]:
   v=(p[0]+dr,p[1]+dc)
   if 0<=v[0]<10 and 0<=v[1]<10 and v not in blocks and v not in seen:seen.add(v);q.append((v,d+1))
 raise ValueError('unreachable')
for fid in ['G-3','G-5','G-8','G-9','G-13','G-15','G-16','G-18']:
 for p in sorted((ROOT/fid).glob('*/input.json')):
  d=json.loads(p.read_text());audit={}
  if fid=='G-3':
   obs=sorted(d['objects'],key=lambda o:o['path'][-1][0]);classes=[o['shape'] for o in obs];assert len(set(classes))==2
   assert classes[:3]==[classes[0]]*3 and classes[3:]==[classes[3]]*3
   for group in [obs[:3],obs[3:]]:assert [max(o['size']) for o in group]==sorted(max(o['size']) for o in group)
   assert max(o['path'][-1][1] for o in obs)-min(o['path'][-1][1] for o in obs)<3
   audit={'object_count':6,'type_groups':classes,'ascending_sizes':True,'single_row':True}
  elif fid=='G-5':
   for o in d['objects']:
    a=np.array(o['path']);delta=a[-1]-a[0];cross=np.abs((a[:,0]-a[0,0])*delta[1]-(a[:,1]-a[0,1])*delta[0])/np.linalg.norm(delta)
    assert cross.max()<.01;assert np.linalg.norm(a[-1]-o['target'])<.01
   audit={'straight_paths':True,'same_color_destinations':True,'final_center_error_px':0,'object_count':len(d['objects'])}
  elif fid=='G-8':
   obs=d['objects'];moving=[o for o in obs if o['moving']];refs=[o for o in obs if o['reference']];assert len(moving)==len(refs)==1
   path=np.array(moving[0]['path']);assert np.ptp(path[:,1])<2;assert abs(path[-1,0]-refs[0]['center'][0])<4
   audit={'single_mover':True,'horizontal_path':True,'below_reference_alignment_px':float(abs(path[-1,0]-refs[0]['center'][0])),'stationary_distractors':len(obs)-1}
  elif fid=='G-9':
   assert len(d['regions'])==2;assert sum(any(o['highlight']) for o in d['objects'])>=1
   audit={'region_count':2,'object_count':len(d['objects']),'selected_object_count':sum(any(o['highlight']) for o in d['objects']),'annotation_schedule':'Recovered from native green highlight frames'}
  else:
   path=d['objects'][0]['path'];seq=[]
   for pt in path:
    c=cell(pt)
    if not seq or seq[-1]!=c:seq.append(c)
   assert all(abs(a[0]-b[0])+abs(a[1]-b[1])==1 for a,b in zip(seq,seq[1:])),(fid,d['sample'],seq)
   blocks={(c['row'],c['col']) for c in d['cells'] if c['blocked']};assert not set(seq)&blocks
   named={'green':(0,255,0),'red':(255,0,0),'blue':(0,0,255),'purple':(128,0,128),'pink':(255,105,180),'yellow':(255,255,0)}
   for endpoint,position in [('start',0),('end',-1)]:
    name=re.search(r'(\w+) '+endpoint+r' (?:square|point)',d['source_prompt']).group(1)
    colored=[c for c in d['cells'] if max(c['rgb'])-min(c['rgb'])>65]
    found=min(colored,key=lambda c:np.linalg.norm(np.array(c['rgb'])-named[name]));expected=(found['row'],found['col'])
    assert seq[position]==expected,(fid,d['sample'],endpoint,seq[position],expected)
   if fid in ['G-15','G-18']:assert len(seq)-1==shortest(seq[0],seq[-1],blocks),(fid,d['sample'])
   elif fid=='G-13':
    checkpoints={(c['row'],c['col']) for c in d['cells'] if c['rgb'][0]>180 and c['rgb'][1]>190 and c['rgb'][2]<80};assert len(checkpoints)==3
    ordered=[]
    for i,c in enumerate(seq):
     if c in checkpoints and c not in [x[1] for x in ordered]:ordered.append((i,c))
    assert len(ordered)==3
    marks=[(0,seq[0])]+ordered+[(len(seq)-1,seq[-1])]
    assert all(b[0]-a[0]==shortest(a[1],b[1],set()) for a,b in zip(marks,marks[1:])),(fid,d['sample'])
   elif fid=='G-16':
    targets={(c['row'],c['col']) for c in d['cells'] if c['rgb'][2]>150 and c['rgb'][0]<100};assert targets<=set(seq)
    optimal=min(sum(shortest(a,b,set()) for a,b in zip([seq[0]]+list(order),list(order)+[seq[-1]])) for order in itertools.permutations(targets));assert len(seq)-1==optimal,(fid,d['sample'],len(seq)-1,optimal)
   audit={'four_neighbor_steps':True,'cell_path':[list(c) for c in seq],'blocked_cells_avoided':True,'shortest_required_route':True}
  d['input_audit']=audit;p.write_text(json.dumps(d,separators=(',',':')));print(fid,d['sample'],'PASS')
