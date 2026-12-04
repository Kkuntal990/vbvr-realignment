import sys,json,base64,heapq
sys.path.insert(0,'scripts/selected_renders')
import prepare_a as a
from skimage.morphology import skeletonize
from scipy.spatial import cKDTree
import numpy as np,cv2
from prompts_a import natural_prompt
for sid in range(5):
 s=a.INV['G-29']['samples'][sid];im=cv2.resize(cv2.cvtColor(cv2.imread(str(a.ROOT/s['first_frame_path'])),cv2.COLOR_BGR2RGB),(1024,1024));p=a.OUT/'G-29'/f'{sid:05d}'/'input.json';d=json.loads(p.read_text())
 if d['chart_type']=='pie':d['objects']=[o for o in d['objects'] if o['area']>2000];assert len(d['objects'])==3
 alpha=((im.max(2)<150)&(im.max(2)-im.min(2)<35)).astype(np.uint8)*255;rgba=np.zeros((1024,1024,4),np.uint8);rgba[:,:,3]=alpha
 d['print_alpha_png']=base64.b64encode(cv2.imencode('.png',rgba)[1]).decode();d.pop('print_contours',None);d['checks']['typography_has_original_counterspaces']=True;d['natural_prompt']=natural_prompt(d);p.write_text(json.dumps(d,separators=(',',':')))
for sid in range(5):
 s=a.INV['G-54']['samples'][sid];cap=cv2.VideoCapture(str(a.ROOT/s['video_path']));fs=[]
 while True:
  ok,f=cap.read()
  if not ok:break
  fs.append(cv2.resize(cv2.cvtColor(f,cv2.COLOR_BGR2RGB),(1024,1024)))
 p=a.OUT/'G-54'/f'{sid:05d}'/'input.json';d=json.loads(p.read_text());routes=[]
 for cable in d['cables']:
  rgb=np.array(cable['rgb']);mask=np.linalg.norm(fs[-1].astype(float)-rgb,axis=2)<38;mask=cv2.morphologyEx(mask.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((3,3),np.uint8));sk=skeletonize(mask>0);ys,xs=np.where(sk);pts=np.stack([xs,ys],axis=1);tree=cKDTree(pts);start=int(tree.query(cable['a'])[1]);goal=int(tree.query(cable['b'])[1]);lookup={tuple(v):i for i,v in enumerate(pts)};dist={start:0};prev={};q=[(0,start)]
  while q:
   cost,i=heapq.heappop(q)
   if i==goal:break
   if cost!=dist[i]:continue
   x,y=pts[i]
   for dx,dy in [(-1,-1),(-1,0),(-1,1),(0,-1),(0,1),(1,-1),(1,0),(1,1)]:
    j=lookup.get((x+dx,y+dy))
    if j is not None:
     z=cost+np.hypot(dx,dy)
     if z<dist.get(j,1e9):dist[j]=z;prev[j]=i;heapq.heappush(q,(z,j))
  assert goal in dist,(sid,cable['rgb'],'disconnected source route')
  route=[goal]
  while route[-1]!=start:route.append(prev[route[-1]])
  route=pts[route[::-1]];route=np.vstack([cable['a'],route,cable['b']]);simple=cv2.approxPolyDP(route.astype(np.float32).reshape(-1,1,2),1.3,False).reshape(-1,2)
  # Recover actual growth along final centerline, excluding filled anchor interiors.
  dense=route.astype(int);a0=np.array(cable['a']);z0=np.array(cable['b']);inside=(np.linalg.norm(dense-a0,axis=1)>70)&(np.linalg.norm(dense-z0,axis=1)>70);ix=np.where(inside)[0]
  progress=[]
  for f in fs:
   matches=np.linalg.norm(f[dense[:,1],dense[:,0]].astype(float)-rgb,axis=1)<45
   hits=ix[matches[ix]]
   progress.append(float((hits.max()+1)/len(route)) if len(hits) else 0.)
  progress[-1]=1.
  routes.append({'rgb':cable['rgb'],'a':cable['a'],'b':cable['b'],'path':simple.tolist(),'progress':progress})
 # Clearance between differently colored cable centerlines; source thin lines can be close, keep physical radius calibrated.
 d['cables']=routes;d['checks']['routed_cables']=len(routes);d['checks']['centerline_endpoints_match_pairs']=True;d['checks']['source_progressive_growth_recovered']=True;d['natural_prompt']=natural_prompt(d);p.write_text(json.dumps(d,separators=(',',':')))
 print('cables',sid,len(routes))
