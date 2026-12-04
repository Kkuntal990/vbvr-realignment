"""Recover compact, auditable motion inputs for the selected natural scenes."""
from pathlib import Path
import cv2, numpy as np, json, hashlib, itertools,re
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'outputs/selected-renders-20260921/input'
BENCH=ROOT/'outputs/bench500/vbvr-bench/In-Domain_50'
STATE=ROOT/'outputs/bench500-blender/evidence-20260915b'

def contours(mask, minimum=200):
 cs,_=cv2.findContours(mask.astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
 return [c for c in cs if cv2.contourArea(c)>minimum]

def record(c,rgb):
 x,y,w,h=cv2.boundingRect(c);m=cv2.moments(c)
 return {'rgb':list(map(int,rgb)),'bbox':[x,y,w,h],'center':[x+(w-1)/2,y+(h-1)/2],'polygon':cv2.approxPolyDP(c,1.3,True).reshape(-1,2).tolist(),'area':cv2.contourArea(c)}

def state(fid,sid):
 for sub in ['_states_final','_states']:
  p=STATE/sub/fid/sid/'state.json'
  if p.exists():return json.loads(p.read_text())
 raise FileNotFoundError((fid,sid))

def prepare(fid):
 ds=next(BENCH.glob(fid+'_*'))
 for d in sorted(ds.iterdir()):
  if not d.is_dir():continue
  sid=d.name;s=json.loads((ROOT/'outputs/blender-natural-2500-20260917/state'/fid/sid/'state.json').read_text()) if fid=='G-3' else state(fid,sid);cap=cv2.VideoCapture(str(d/'ground_truth.mp4'));frames=[]
  while True:
   ok,bgr=cap.read()
   if not ok:break
   frames.append(cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB))
  fps=cap.get(cv2.CAP_PROP_FPS);cap.release();im=frames[0]
  p={'family':fid,'sample':sid,'width':im.shape[1],'height':im.shape[0],'fps':fps,'frames':len(frames),'source_sha256':hashlib.sha256((d/'ground_truth.mp4').read_bytes()).hexdigest(),'source_prompt':(d/'prompt.txt').read_text(),'objects':[],'regions':[]}
  palette=[x['rgb'] for x in s['palette'] if max(x['rgb'])-min(x['rgb'])>45 and max(x['rgb'])>90]
  if fid=='G-3':
   for t in s['tracks']:
    if t['shape_class'] not in ['disc','square','triangle']:continue
    p['objects'].append({'id':t['id'],'rgb':t['rgb'],'shape':t['shape_class'],'size':t['size_px'],'path':[[(v['bbox'][0]+v['bbox'][2])/2,(v['bbox'][1]+v['bbox'][3])/2] for v in t['frames']]})
   assert len(p['objects'])==6
   obs=p['objects'];p['placement_order']=[]
   for order in itertools.permutations(range(6)):
    poses=np.array([o['path'][0] for o in obs],float);valid=True
    for i in order:
     poses[i]=obs[i]['path'][-1]
     for j in range(6):
      if i!=j and all(abs(poses[i][k]-poses[j][k])<(obs[i]['size'][k]+obs[j]['size'][k])/2 for k in range(2)):valid=False;break
     if not valid:break
    if valid:p['placement_order']=list(order);break
   assert p['placement_order'],sid
  elif fid=='G-5':
   for rgb in palette:
    mask=(np.linalg.norm(im.astype(float)-np.array(rgb),axis=2)<35).astype('uint8')
    cs=contours(mask,150)
    if len(cs)<2:continue
    big=max(cs,key=cv2.contourArea);small=min(cs,key=cv2.contourArea);r=record(small,rgb)
    x,y,w,h=cv2.boundingRect(big);x-=8;y-=8;w+=16;h+=16;template=mask[y:y+h,x:x+w].astype('float32');path=[];confidence=[]
    for f in frames:
     binary=(np.linalg.norm(f.astype(float)-np.array(rgb),axis=2)<35).astype('float32')
     score=cv2.matchTemplate(binary,template,cv2.TM_CCOEFF_NORMED);_,v,_,xy=cv2.minMaxLoc(score)
     confidence.append(v)
     path.append([xy[0]+(w-1)/2,xy[1]+(h-1)/2])
    good=np.where(np.array(confidence)>.8)[0];assert len(good)>len(frames)*.5,(sid,rgb,confidence)
    path=np.stack([np.interp(np.arange(len(frames)),good,np.array(path)[good,axis]) for axis in [0,1]],axis=1).tolist()
    assert np.linalg.norm(np.array(path[-1])-r['center'])<4,(sid,rgb,path[-1],r['center'])
    p['objects'].append({'id':str(len(p['objects'])),'rgb':rgb,'target':r['center'],'star':r['polygon'],'path':path,'size':[w,h]})
   assert len(p['objects']) in [2,3]
  elif fid=='G-8':
   bounds=[]
   initial_mask=(im[:,:,1]>120)&(im[:,:,0]<60)&(im[:,:,2]<70)
   border=max(contours(initial_mask,200),key=cv2.contourArea)
   bx,by,bw,bh=cv2.boundingRect(border)
   fixed_y=by+(bh-1)/2
   for f in frames:
    mask=(f[:,:,1]>120)&(f[:,:,0]<60)&(f[:,:,2]<70)
    # This task is a horizontal translation. Restrict detection to the original
    # tracking border's vertical band, excluding green compression artifacts on
    # the stationary reference object above it.
    mask[:max(0,by-3)]=False;mask[min(mask.shape[0],by+bh+3):]=False
    yy,xx=np.where(mask);assert len(xx)>100
    assert abs((yy.min()+yy.max())/2-fixed_y)<2
    bounds.append([float((xx.min()+xx.max())/2),float(fixed_y)])
   for rgb in palette:
    if rgb[0]<60 and rgb[1]>120 and rgb[2]<70:continue
    for c in contours(np.linalg.norm(im.astype(float)-np.array(rgb),axis=2)<30,350):
     r=record(c,rgb)
     if min(r['bbox'][2:])<35:continue
     r['moving']=bool(np.linalg.norm(np.array(r['center'])-bounds[0])<25)
     if r['moving']:r['path']=bounds
     x,y,w,h=r['bbox'];crop=im[y:y+h,x:x+w];red=(crop[:,:,0]>190)&(crop[:,:,1]<65)&(crop[:,:,2]<70)
     r['reference']=bool(red.sum()>100 and max(rgb[1:])>90 or (red.sum()>100 and rgb[0]>180 and np.mean(red)<0.3))
     p['objects'].append(r)
   # Source reference is the star-containing component, identified by its prompt location and final target x.
   p['objects']=[o for o in p['objects'] if not any(v is not o and v['area']>o['area']*2 and v['bbox'][0]<=o['center'][0]<=v['bbox'][0]+v['bbox'][2] and v['bbox'][1]<=o['center'][1]<=v['bbox'][1]+v['bbox'][3] for v in p['objects'])]
   moving=[o for o in p['objects'] if o['moving']];assert len(moving)==1
   target_x=bounds[-1][0];ref=min([o for o in p['objects'] if not o['moving']],key=lambda o:abs(o['center'][0]-target_x)+max(0,o['center'][1]-bounds[0][1]))
   for o in p['objects']:o['reference']=o is ref
   p['tracking_color']=[0,198,0]
  elif fid=='G-9':
   for rgb in palette:
    if rgb[0]<60 and rgb[1]>120 and rgb[2]<70:continue
    for c in contours(np.linalg.norm(im.astype(float)-np.array(rgb),axis=2)<30,450):
     r=record(c,rgb);r['highlight']=[]
     edge=np.zeros(im.shape[:2],np.uint8);cv2.drawContours(edge,[c],-1,1,12)
     for f in frames:
      mask=(f[:,:,1]>105)&(f[:,:,0]<70)&(f[:,:,2]<75)
      r['highlight'].append(int((mask & (edge>0)).sum()))
     r['highlight']=[v>25 for v in r['highlight']]
     p['objects'].append(r)
   dark=(im.max(2)<180)&((im.max(2)-im.min(2))<35)
   for c in contours(dark,70000):
    r=record(c,[80,85,83]);p['regions'].append(r)
   assert len(p['regions'])==2,(sid,len(p['regions']))
  elif fid in ['G-13','G-15','G-16','G-18']:
   t=max([t for t in s['tracks'] if t['shape_class']=='disc'],key=lambda t:len(t['frames']))
   if fid=='G-18':
    named={'purple':(128,0,128),'pink':(255,20,147),'orange':(255,165,0)}
    agent_name=re.search(r'(\w+) circular agent',p['source_prompt']).group(1)
    rgb=min(palette,key=lambda c:np.linalg.norm(np.array(c)-named[agent_name]))
    t={'rgb':rgb,'frames':[]};p['agent_color_name']=agent_name
   if len(t['frames'])!=len(frames):
    observed=[]
    for f in frames:
     cs=contours(np.linalg.norm(f.astype(float)-np.array(t['rgb']),axis=2)<40,80);c=max(cs,key=cv2.contourArea);x,y,w,h=cv2.boundingRect(c);observed.append({'cx':x+(w-1)/2,'cy':y+(h-1)/2})
    t['frames']=observed
   p['objects']=[{'rgb':t['rgb'],'path':[[v['cx'],v['cy']] for v in t['frames']],'size':t.get('size_px')}]
   # Classify true cell interiors, excluding grid lines and the agent footprint.
   cells=[]
   for row in range(10):
    for col in range(10):
     y0,y1=round(row*im.shape[0]/10),round((row+1)*im.shape[0]/10);x0,x1=round(col*im.shape[1]/10),round((col+1)*im.shape[1]/10)
     crop=im[y0+12:y1-12,x0+12:x1-12]
     vals=crop.reshape(-1,3); sat=vals.max(1)-vals.min(1)
     not_agent=np.linalg.norm(vals.astype(float)-np.array(t['rgb']),axis=1)>45
     colorful=vals[(sat>70)&not_agent];rgb=np.median(colorful,axis=0).astype(int).tolist() if len(colorful)>200 else [230,230,230]
     dark=(crop.max(2)<65);blocked=bool(dark.sum()>100) if fid=='G-15' else False
     cells.append({'row':row,'col':col,'rgb':rgb,'blocked':blocked})
   p['cells']=cells
  else:continue
  out=OUT/fid/sid;out.mkdir(parents=True,exist_ok=True);(out/'input.json').write_text(json.dumps(p,separators=(',',':')))
  print(fid,sid,len(frames),'frames',len(p['objects']),'objects',len(p['regions']),'regions')
if __name__=='__main__':
 import sys
 for f in sys.argv[1:] or ['G-5','G-8','G-9','G-13','G-15','G-16','G-18']:prepare(f)
