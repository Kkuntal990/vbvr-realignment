"""CPU-only source measurement for 34 individually authored selected designs.
No rendering or cluster operations. Coordinates use a centered isotropic 1024 canvas.
"""
from pathlib import Path
import argparse, hashlib, json, math, re
import cv2
import numpy as np
from scipy.optimize import linear_sum_assignment
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'outputs/selected-renders-20260921/input'
FAMILIES='G-206 G-212 G-217 G-218 G-219 G-221 G-222 G-223 G-240 G-247 G-248 G-250 G-273 O-2 O-5 O-6 O-9 O-11 O-22 O-27 O-39 O-43 O-46 O-49 O-54 O-56 O-58 O-59 O-60 O-61 O-62 O-64 O-65 O-85'.split()
INDEX={x['id']:x for x in json.loads((ROOT/'apps/family-review/data/families.json').read_text())}
BRIEFS=json.loads((ROOT/'apps/family-review/data/selections.json').read_text())['families']
def cc(mask,minimum=15):
 cs,_=cv2.findContours(mask.astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
 return [c for c in cs if cv2.contourArea(c)>=minimum]
def info(c,im):
 x,y,w,h=cv2.boundingRect(c);mask=np.zeros(im.shape[:2],np.uint8);cv2.drawContours(mask,[c],0,1,-1)
 v=im[(mask>0)&((im.max(2).astype(float)-im.min(2))>20)]
 rgb=np.median(v,axis=0).astype(int).tolist() if len(v) else [30,30,30]
 mom=cv2.moments(c);center=[mom['m10']/max(mom['m00'],1),mom['m01']/max(mom['m00'],1)]
 poly=cv2.approxPolyDP(c,max(.8,cv2.arcLength(c,True)*.009),True).reshape(-1,2).tolist()
 return {'center':center,'bbox':[x,y,w,h],'rgb':rgb,'polygon':poly,'area':float(cv2.contourArea(c)),'hue':float(cv2.cvtColor(np.uint8([[rgb]]),cv2.COLOR_RGB2HSV)[0,0,0])}
def colored(im,minimum=15,split=False):
 hsv=cv2.cvtColor(im,cv2.COLOR_RGB2HSV);mask=(hsv[:,:,1]>35)&(hsv[:,:,2]>45)
 if split:
  hist=np.bincount((hsv[:,:,0][mask]//5).ravel(),minlength=36);peaks=[]
  for k in np.argsort(hist)[::-1]:
   if hist[k]<minimum:break
   if all(min(abs(int(k)-z),36-abs(int(k)-z))>1 for z in peaks):peaks.append(int(k))
  cs=[]
  if peaks:
   distances=np.stack([np.minimum(abs(hsv[:,:,0].astype(int)-(k*5+2)),180-abs(hsv[:,:,0].astype(int)-(k*5+2))) for k in peaks])
   assignment=distances.argmin(0)
   for ki,k in enumerate(peaks):cs.extend(cc(mask&(assignment==ki),minimum))
 else:cs=cc(mask,minimum)
 return [info(c,im) for c in cs]
def convert(o,scale,off):
 o=dict(o);o['center']=(np.array(o['center'])*scale+off).tolist()
 x,y,w,h=o['bbox'];o['bbox']=[x*scale+off[0],y*scale+off[1],w*scale,h*scale]
 o['polygon']=(np.array(o['polygon'])*scale+off).tolist();o['area']*=scale**2
 return o
def mark_series(frames,scale,off,blue=False,dark=False):
 first=frames[0].astype(float);masks=[]
 for im in frames:
  v=im.astype(float)
  mask=((v[:,:,2]>100)&(v[:,:,2]>v[:,:,0]*1.4)&(v[:,:,2]>v[:,:,1]*1.15)) if blue else ((v[:,:,0]>90)&(v[:,:,0]>v[:,:,1]*1.65)&(v[:,:,0]>v[:,:,2]*1.65))
  if dark:mask=(v.max(2)<150)
  mask &= np.linalg.norm(v-first,axis=2)>30
  masks.append(mask.astype(np.uint8))
 final=cv2.morphologyEx(masks[-1],cv2.MORPH_CLOSE,np.ones((5,5),np.uint8));regions=cc(final,15);ans=[]
 for c in regions:
  x,y,w,h=cv2.boundingRect(c)
  if max(w,h)<8:continue
  path=[]
  for mask in masks:
   yy,xx=np.where(mask[max(0,y-3):y+h+3,max(0,x-3):x+w+3])
   if len(xx)<3:path.append({'alpha':0,'center':[(x+w/2)*scale+off[0],(y+h/2)*scale+off[1]],'size':[w*scale,h*scale]});continue
   x0=xx.min()+max(0,x-3);x1=xx.max()+max(0,x-3);y0=yy.min()+max(0,y-3);y1=yy.max()+max(0,y-3)
   path.append({'alpha':min(1,len(xx)/max(1,int(masks[-1][y:y+h,x:x+w].sum()))),'center':[(x0+x1)/2*scale+off[0],(y0+y1)/2*scale+off[1]],'size':[(x1-x0+1)*scale,(y1-y0+1)*scale]})
  ans.append({'center':[(x+w/2)*scale+off[0],(y+h/2)*scale+off[1]],'size':[w*scale,h*scale],'path':path})
 return ans

def track_frames(frames,split=False,color_weight=5,join_parts=False,quadrants=False):
 """Instance tracks from native colored components, with hue and position matching."""
 tracks=[];active=[]
 for fi,im in enumerate(frames):
  obs=colored(im,10,split)
  if join_parts:
   hsv=cv2.cvtColor(im,cv2.COLOR_RGB2HSV);mask=((hsv[:,:,1]>35)&(hsv[:,:,2]>45)).astype(np.uint8);mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((7,7),np.uint8));obs=[info(c,im) for c in cc(mask,10)]
   if quadrants:
    obs=[];hh,ww=im.shape[:2]
    for row in range(2):
     for col in range(2):
      y0,y1=row*hh//2,(row+1)*hh//2;x0,x1=col*ww//2,(col+1)*ww//2;yy,xx=np.where(mask[y0:y1,x0:x1])
      if len(xx)>10:
       pts=np.c_[xx+x0,yy+y0].astype(np.int32);obs.append(info(cv2.convexHull(pts),im))
  # Suppress compression crumbs and thin colored status labels.
  obs=[o for o in obs if min(o['bbox'][2:])>=4 and o['area']>=12]
  if not obs:continue
  pool=[i for i,t in enumerate(tracks) if fi-t['last']<len(frames)+1]
  cost=np.full((len(pool),len(obs)),1e5)
  for a,ti in enumerate(pool):
   t=tracks[ti];prev=t['data'][t['last']]
   for j,o in enumerate(obs):
    hue=min(abs(t['hue']-o['hue']),180-abs(t['hue']-o['hue']))
    ratio=abs(math.log(max(o['area'],1)/max(t['area'],1)))
    cost[a,j]=np.linalg.norm(np.array(o['center'])-prev['center'])+hue*color_weight+ratio*18
  used=set()
  if cost.size:
   aa,bb=linear_sum_assignment(cost)
   for a,j in zip(aa,bb):
    ti=pool[a]
    if cost[a,j]>130:continue
    tracks[ti]['data'][fi]=obs[j];tracks[ti]['last']=fi;used.add(j)
  for j,o in enumerate(obs):
   if j not in used:tracks.append({'data':{fi:o},'last':fi,'hue':o['hue'],'area':o['area']})
 good=[]
 for t in tracks:
  if len(t['data'])<3 or max(o['area'] for o in t['data'].values())<30:continue
  t['first']=min(t['data']);good.append(t)
 return good

def prepare(fid,sid):
 ds=ROOT/Path(INDEX[fid]['source']['firstFrame']).parent.parent/sid
 raw=cv2.cvtColor(cv2.imread(str(ds/'first_frame.png')),cv2.COLOR_BGR2RGB);h,w=raw.shape[:2]
 processing_scale=min(1,512/max(w,h));pw,ph=round(w*processing_scale),round(h*processing_scale)
 cap=cv2.VideoCapture(str(ds/'ground_truth.mp4'));fps=cap.get(cv2.CAP_PROP_FPS);frames=[]
 while True:
  ok,im=cap.read()
  if not ok:break
  frames.append(cv2.resize(cv2.cvtColor(im,cv2.COLOR_BGR2RGB),(pw,ph)))
 cap.release();scale=1024/max(pw,ph);off=np.array([(1024-pw*scale)/2,(1024-ph*scale)/2]);im=cv2.resize(raw,(pw,ph));final=frames[-1]
 P={'family':fid,'sample':sid,'width':w,'height':h,'fps':fps,'frames':len(frames),'source_sha256':hashlib.sha256((ds/'ground_truth.mp4').read_bytes()).hexdigest(),'source_prompt':(ds/'prompt.txt').read_text(),'objects':[],'markers':[],'coordinate_mapping':{'isotropic_scale':1024/max(w,h),'centered_canvas':1024},'selected_design':BRIEFS[fid]['ideas'][0],'source_checks':['Read all native sample prompts; preserved sample-specific counts and indices.','Native first/final frames inspected in five-sample family contact sheets.'],'limits':[]}
 def cv(o):return convert(o,scale,off)
 if fid in ['G-206','G-219','G-240','G-221']:
  obs=colored(im,4 if fid=='G-248' else 20,split=fid in ['G-222','G-221','G-248'])
  for o in obs:
   x,y,ww,hh=map(int,o['bbox']);edge=np.zeros(im.shape[:2],np.uint8);cv2.polylines(edge,[np.array(o['polygon'],np.int32)],True,1,4)
   o['has_border']=bool(((im.max(2)<80)&(edge>0)).sum()>max(8,cv2.arcLength(np.array(o['polygon'],np.int32),True)*.15));P['objects'].append(cv(o))
  P['objects'].sort(key=lambda o:o['center'][0]);P['markers']=mark_series(frames,scale,off,blue=fid=='G-221',dark=fid=='G-222')
  if fid=='G-240':
   for o in P['objects']:
    x,y,ww,hh=o['bbox'];o['border_alpha']=[];pts=(np.array(o['polygon'])-off)/scale;ed=np.zeros((ph,pw),np.uint8);cv2.polylines(ed,[pts.astype(np.int32)],True,1,3)
    vals=[float(((f.max(2)<100)&(ed>0)).sum()) for f in frames];a=min(vals);z=max(vals)
    o['border_alpha']=[1.0]*len(frames) if o['has_border'] else [max(0,min(1,(v-a)/max(1,z-a))) for v in vals]
 elif fid=='G-248':
  # Choose dominant native flat-fill colors before nearest-color segmentation.
  # Global k-means let small crosses disappear into larger stars and fit JPEG edges.
  values,freq=np.unique(raw.reshape(-1,3),axis=0,return_counts=True);count=[4,4,6,3,6][int(sid)];centers=[]
  for j in np.argsort(freq)[::-1]:
   color=values[j].astype(float)
   if color.max()>240 or color.max()<45 or color.max()-color.min()<8:continue
   if all(np.linalg.norm(color-old)>40 for old in centers):centers.append(color)
   if len(centers)==count:break
  distances=np.linalg.norm(im[:,:,None,:].astype(float)-np.array(centers)[None,None,:,:],axis=3);labels=distances.argmin(2);valid=distances.min(2)<38;P['objects']=[]
  for ki in range(count):
   cluster=((labels==ki)&valid).astype(np.uint8);cluster=cv2.morphologyEx(cluster,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8));cs=cc(cluster,4)
   assert cs,(fid,sid,ki,'missing native palette object')
   c=max(cs,key=cv2.contourArea)
   if sid=='00000' and ki==0:c=cv2.convexHull(c) # restore convex envelope occluded by foreground star
   o=info(c,im);o['rgb']=np.array(centers[ki],int).tolist();o['source_palette_rgb']=o['rgb'];P['objects'].append(cv(o))
  assert len(P['objects'])==count;P['markers']=mark_series(frames,scale,off)
 elif fid=='G-222':
  gray=cv2.cvtColor(im,cv2.COLOR_RGB2GRAY);circs=cv2.HoughCircles(gray,cv2.HOUGH_GRADIENT,1,35,param1=80,param2=20,minRadius=15,maxRadius=180)
  assert circs is not None;P['objects']=[];kept=[]
  for cx,cy,r in sorted(circs[0],key=lambda v:-v[2]):
   if any(np.linalg.norm(np.array([cx,cy])-v[:2])<v[2]*.7 for v in kept):continue
   kept.append(np.array([cx,cy,r]))
   pp=np.array([[[cx+r*math.cos(a),cy+r*math.sin(a)]] for a in np.linspace(0,math.tau,72,endpoint=False)],np.int32);o=info(pp,im);o['center']=[float(cx),float(cy)];o['bbox']=[float(cx-r),float(cy-r),float(2*r),float(2*r)];P['objects'].append(cv(o))
  assert len(P['objects'])==[2,3,2,2,3][int(sid)],(fid,sid,'circle count',len(P['objects']));P['markers']=mark_series(frames,scale,off,dark=True)
 elif fid=='G-217':
  P['objects']=[cv(info(c,im)) for c in cc(im.max(2)<100,12)];P['markers']=mark_series(frames,scale,off)
 elif fid=='G-218':
  c=max(cc(im.max(2)<130,100),key=cv2.contourArea);P['objects']=[cv(info(c,im))];P['markers']=mark_series(frames,scale,off)
 elif fid=='G-223':
  mask=(im.min(2)<235).astype(np.uint8);segments=[]
  for vertical in [False,True]:
   kernel=np.ones((10,1) if vertical else (1,10),np.uint8);straight=cv2.morphologyEx(mask,cv2.MORPH_OPEN,kernel)
   for c in cc(cv2.dilate(straight,np.ones((2,2),np.uint8)),4):
    o=info(c,im)
    if max(o['bbox'][2:])>12:segments.append(cv(o))
  P['objects']=segments;P['markers']=mark_series(frames,scale,off,dark=True)
 elif fid=='G-247':
  dark=(im.max(2)<140).astype(np.uint8);group=cv2.dilate(dark,np.ones((13,13),np.uint8))
  for c in cc(group,20):
   o=info(c,im);x,y,ww,hh=o['bbox'];o=cv(o);runs=[]
   for yy in range(y,y+hh):
    a=np.flatnonzero(dark[yy,x:x+ww]);groups=np.split(a,np.flatnonzero(np.diff(a)>1)+1)
    for g in groups:
     if len(g):runs.append([(x+g[0])*scale+off[0],yy*scale+off[1],len(g)*scale,scale])
   o['ink_runs']=runs;P['objects'].append(o)
  P['markers']=mark_series(frames,scale,off)
 elif fid=='G-212':
  mask=(im.max(2)<150).astype(np.uint8);points=np.column_stack(np.where(mask)[::-1]);cen=points.mean(0);rad=np.median(np.linalg.norm(points-cen,axis=1));P['circle_center']=(cen*scale+off).tolist();P['circle_radius']=float(rad*scale)
  from scipy.signal import find_peaks
  from scipy.ndimage import gaussian_filter1d
  delta=points-cen;angles=np.arctan2(delta[:,1],delta[:,0]);radii=np.linalg.norm(delta,axis=1)
  hist=np.bincount(((angles+np.pi)/math.tau*720).astype(int)%720,weights=np.maximum(0,abs(radii-rad)-2),minlength=720)
  sm=gaussian_filter1d(hist,2,mode='wrap');peaks,_=find_peaks(np.tile(sm,3),distance=35,prominence=max(4,float(sm.max())*.35))
  for peak in peaks:
   if not 720<=peak<1440:continue
   ang=(peak-720)/720*math.tau-np.pi
   P['objects'].append({'center':((cen+rad*np.array([math.cos(ang),math.sin(ang)]))*scale+off).tolist(),'angle':ang,'rgb':[237,186,76],'bbox':[0,0,80,115]})
  assert 4<=len(P['objects'])<=15,('Arrow count',len(P['objects']))
  P['markers']=mark_series(frames,scale,off)
  if not P['markers']:raise ValueError('Missing direction-exception source marker')
  target=min(range(len(P['objects'])),key=lambda i:np.linalg.norm(np.array(P['objects'][i]['center'])-P['markers'][-1]['center']));P['exception']=target
  # Arrow direction can be remapped globally without changing the odd-direction relation.
  for i,o in enumerate(P['objects']):o['direction']=(-1 if i==target else 1)
  P['limits'].append('Common circulation remapped to clockwise; exception identity and circular positions preserved, source arrow glyphs replaced with van front/rear anatomy.')
 elif fid=='G-250':
  gray=cv2.cvtColor(im,cv2.COLOR_RGB2GRAY);circ=cv2.HoughCircles(gray,cv2.HOUGH_GRADIENT,1,45,param1=100,param2=28,minRadius=50,maxRadius=200)
  if circ is None or len(circ[0])<3:raise ValueError('Three source circles not recovered')
  P['circles']=[{'center':(v[:2]*scale+off).tolist(),'radius':float(v[2]*scale)} for v in circ[0][:3]];P['markers']=mark_series(frames,scale,off)
 elif fid=='O-39':
  size=15;cells=[]
  for r in range(size):
   for c in range(size):
    ys=slice(round((r+.25)*ph/size),round((r+.75)*ph/size));xs=slice(round((c+.25)*pw/size),round((c+.75)*pw/size));blk=bool((im[ys,xs].max(2)<100).mean()>.5)
    cells.append({'row':r,'col':c,'blocked':blk})
  coloredobs=colored(im,3);start=min(coloredobs,key=lambda o:o['rgb'][0]-o['rgb'][1]);goal=max(coloredobs,key=lambda o:o['rgb'][0]-o['rgb'][1]);cell=lambda o:(min(14,int(o['center'][1]/ph*15)),min(14,int(o['center'][0]/pw*15)))
  a,z=cell(start),cell(goal);blocked={(c['row'],c['col']) for c in cells if c['blocked']};queue=[a];parent={a:None}
  for u in queue:
   if u==z:break
   for dr,dc in [(0,1),(1,0),(0,-1),(-1,0)]:
    v=(u[0]+dr,u[1]+dc)
    if 0<=v[0]<15 and 0<=v[1]<15 and v not in blocked and v not in parent:parent[v]=u;queue.append(v)
  assert z in parent,'No source maze route';route=[];u=z
  while u is not None:route.append(u);u=parent[u]
  route.reverse();P['cells']=cells;P['route']=route;P['maze_start']=a;P['maze_goal']=z
  P['objects']=[{'rgb':[50,170,72],'path':[(np.array([(route[min(len(route)-1,int(fi/max(1,len(frames)-1)*(len(route)-1)))][1]+.5)*pw/15,(route[min(len(route)-1,int(fi/max(1,len(frames)-1)*(len(route)-1)))][0]+.5)*ph/15])*scale+off).tolist() for fi in range(len(frames))]}]
  P['limits'].append('Unique shortest route recovered by BFS from exact 15x15 occupancy; progress resampled uniformly over native duration.')
 elif fid=='O-49':
  g=cv2.cvtColor(im,cv2.COLOR_RGB2GRAY);mask=(g<230).astype(np.uint8);cs=cc(mask,100);c=max(cs,key=cv2.contourArea);x,y,ww,hh=cv2.boundingRect(c)
  # Recover grid pitch from Hough line candidates and repeated gray boundaries.
  edges=cv2.Canny(g,15,35);ls=cv2.HoughLinesP(edges,1,np.pi/180,25,minLineLength=50,maxLineGap=10)
  xs=[];ys=[]
  if ls is not None:
   for a,b,c,d in ls.reshape(-1,4):
    if abs(a-c)<2:xs.append((a+c)/2)
    if abs(b-d)<2:ys.append((b+d)/2)
  def uniq(vals):
   vals=sorted(vals);groups=[]
   for v in vals:
    if not groups or v-groups[-1][-1]>5:groups.append([v])
    else:groups[-1].append(v)
   return [float(np.mean(a)) for a in groups]
  xs=uniq(xs);ys=uniq(ys)
  if len(xs)<5 or len(ys)<5:raise ValueError('Mosaic grid lines unavailable')
  dx=np.median(np.diff(xs));dy=np.median(np.diff(ys));nx=round((max(xs)-min(xs))/dx);ny=round((max(ys)-min(ys))/dy)
  P['grid_bounds']=[min(xs)*scale+off[0],min(ys)*scale+off[1],(max(xs)-min(xs))*scale,(max(ys)-min(ys))*scale];P['grid_shape']=[ny,nx];P['cells']=[]
  for r in range(ny):
   for c in range(nx):
    cx=min(xs)+(c+.5)*dx;cy=min(ys)+(r+.5)*dy;states=[bool(f[round(cy),round(cx)].max()<130) for f in frames];P['cells'].append({'row':r,'col':c,'on':states})
 elif fid=='O-43':
  first=frames[0];hs0=cv2.cvtColor(first,cv2.COLOR_RGB2HSV);hs1=cv2.cvtColor(final,cv2.COLOR_RGB2HSV);removed=((hs0[:,:,1]>35)&(hs1[:,:,1]<25)).astype(np.uint8);removed=cv2.morphologyEx(removed,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8));components=[(info(c,final),None) for c in cc((hs1[:,:,1]>35).astype(np.uint8),30)]
  for c in cc(removed,30):components.append((info(c,first),c))
  for oi,(o,removed_contour) in enumerate(components):
   q=cv(o);q['id']=str(oi);q['birth']=0;q['death']=len(frames)-1;q['path']=[q['center']]*len(frames);q['alpha']=[1]*len(frames)
   if removed_contour is not None:
    mask=np.zeros((ph,pw),np.uint8);cv2.drawContours(mask,[removed_contour],0,1,-1);mask=cv2.erode(mask,np.ones((3,3),np.uint8))>0;v=first[mask].astype(float);ref=np.median(v.max(1)-v.min(1));q['alpha']=[float(min(1,np.median(fr[mask].max(1).astype(float)-fr[mask].min(1))/max(1,ref))) for fr in frames]
   P['objects'].append(q)
  assert len(P['objects'])==[8,5,6,6,7][int(sid)],(fid,sid,'removal count',len(P['objects']));P['removal_predicate']=P['source_prompt'];P['source_checks'].append('Source first/final difference separates disappearing objects from fixed survivors even when same-color silhouettes touch.')
 elif fid in ['O-64','O-65']:
  ref=final if fid=='O-64' else im
  bg=np.median(ref.reshape(-1,3),axis=0);mask=(np.linalg.norm(ref.astype(float)-bg,axis=2)>24).astype(np.uint8)
  if fid=='O-64':mask[:,:pw//2+6]=0
  mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8));mask=cv2.dilate(mask,np.ones((3,3),np.uint8))
  candidates=[info(c,ref) for c in cc(mask,22) if 8<min(cv2.boundingRect(c)[2:]) and cv2.boundingRect(c)[2]<pw*.35 and cv2.boundingRect(c)[3]<ph*.55]
  candidates.sort(key=lambda o:(round(o['center'][1]/(ph*.35)),o['center'][0]) if fid=='O-64' else o['center'][0])
  names64=[['bear','rabbit','dog','cat'],['cat','dog','bear','rabbit'],['cat','dog','rabbit','bear'],['bear','rabbit','cat','dog'],['bear','cat','dog','rabbit']]
  names65=[['dog','cat','rabbit','fox','panda'],['bear','fox','panda'],['cat','pig','dog','fox','frog'],['rabbit','fox','cat'],['frog','rabbit','cat','fox']]
  names=(names64 if fid=='O-64' else names65)[int(sid)]
  assert len(candidates)==len(names),(fid,sid,'animal count',len(candidates),len(names))
  for oi,(o,name) in enumerate(zip(candidates,names)):
   x,y,ww,hh=map(int,o['bbox']);template=ref[y:y+hh,x:x+ww];q=cv(o);q['id']=str(oi);q['animal']=name;q['path']=[];q['confidence']=[];q['alpha']=[1]*len(frames)
   for fr in frames:
    match=cv2.matchTemplate(fr,template,cv2.TM_CCOEFF_NORMED);_,score,_,at=cv2.minMaxLoc(match);q['path'].append((np.array([at[0]+ww/2,at[1]+hh/2])*scale+off).tolist());q['confidence'].append(float(score))
   q['target']=q['path'][-1];P['objects'].append(q)
  P['limits'].append('Animal identities audited from all five native contact sheets. Source image template matching recovers translation; partial starting occlusions require pilot review of minimum confidence.')
 elif fid=='O-54':
  values=list(map(int,re.findall(r'(\d+)%',P['source_prompt'])));assert len(values)==3;P['levels']={'start':values[0],'end':values[1],'threshold':values[2]}
  obs=colored(im,15);button=max(obs,key=lambda o:o['area']);x,y,ww,hh=map(int,button['bbox']);P['activation']=[bool(np.mean(f[y:y+hh,x:x+ww,1].astype(float)-f[y:y+hh,x:x+ww,2])>15) for f in frames]
 elif fid=='O-56':
  # Read each cell independently; contours are symbolic groups, mapped to bowls/utensils.
  P['matrix']=[]
  for r in range(3):
   for c in range(3):
    x0,x1=round(c*pw/3+4),round((c+1)*pw/3-4);y0,y1=round(r*ph/3+4),round((r+1)*ph/3-4)
    crop=final[y0:y1,x0:x1]
    if int(sid)==1:cs=cc(crop.max(2)<145,3)
    else:
     rawcs,_=cv2.findContours((crop.max(2)<145).astype(np.uint8),cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE);cs=[]
     for cand in sorted(rawcs,key=cv2.contourArea,reverse=True):
      ar=cv2.contourArea(cand);pp=cv2.approxPolyDP(cand,cv2.arcLength(cand,True)*.025,True)
      if ar<15 or not cv2.isContourConvex(pp):continue
      rect=cv2.boundingRect(cand);cen=np.array([rect[0]+rect[2]/2,rect[1]+rect[3]/2])
      if any(np.linalg.norm(cen-np.array([cv2.boundingRect(v)[0]+cv2.boundingRect(v)[2]/2,cv2.boundingRect(v)[1]+cv2.boundingRect(v)[3]/2]))<4 for v in cs):continue
      cs.append(cand)
    for shape in cs:
     shape=shape+np.array([[[x0,y0]]]);o=info(shape,final);o['row']=r;o['col']=c;o['answer']=r==2 and c==2;o['birth']=0
     if o['answer']:
      xx,yy,ww,hh=map(int,o['bbox']);values=[int((fr[yy:yy+hh,xx:xx+ww].max(2)<145).sum()) for fr in frames];o['alpha']=[v/max(1,max(values)) for v in values]
     else:o['alpha']=[1]*len(frames)
     P['matrix'].append(cv(o))
  P['objects']=P['matrix']
 else:
  split=fid in ['G-273','O-22']
  tracks=track_frames(frames,split,1 if fid=='O-11' else 5,fid in ['O-9','O-11'],fid=='O-9')
  if fid=='G-273':tracks=[t for t in tracks if t['first']==0 and t['data'][0]['rgb'][0]>180 and t['data'][0]['rgb'][1]>150 and t['data'][0]['rgb'][2]<80]
  if fid=='O-22':tracks=[t for t in tracks if t['first']==0 and t['data'][0]['area']>350]
  if fid=='O-62':tracks=[t for t in tracks if t['first']==0 and t['data'][0]['rgb'][0]>150 and max(t['data'][0]['rgb'][1:])<120]
  if fid=='O-46':tracks=[t for t in tracks if t['first']==0 and max(t['data'][0]['rgb'])-min(t['data'][0]['rgb'])>85]
  if fid in ['O-9','O-11','O-5','O-58','O-59','O-60','O-61']:
   P['limits'].append('Detailed object renderings are an explicitly labeled planning composite; source glyph identities map bijectively to named real-object roles. Opacity changes are representational, not physical disappearance.')
  for ti,t in enumerate(tracks):
   vals=t['data'];key=min(vals) if fid in ['O-22','O-46','O-43','O-6','O-27','G-273'] else max(vals,key=lambda k:vals[k]['area']);base=vals[key];o=cv(base);o['id']=str(ti);o['birth']=min(vals);o['death']=max(vals);o['path']=[];o['alpha']=[];o['sizes']=[];o['rgb_path']=[]
   native_rgb=np.array(base['rgb'],float);base_chroma=max(native_rgb)-min(native_rgb)
   for fi in range(len(frames)):
    q=vals.get(fi)
    if q is None:
     keys=np.array(list(vals));near=int(keys[np.argmin(abs(keys-fi))]);q=vals[near]
    qn=cv(q);o['path'].append(qn['center']);o['sizes'].append(qn['bbox'][2:]);o['rgb_path'].append(q['rgb'])
    present=fi in vals;o['alpha'].append(min(1,(max(q['rgb'])-min(q['rgb']))/max(1,base_chroma)) if present else 0)
   
   if fid=='O-43':o['path']=[o['path'][0]]*len(frames)
   P['objects'].append(o)
  if fid=='O-60' and int(sid)==3:
   old=max(colored(frames[0],10),key=lambda q:q['center'][0]);new=max(colored(final,10),key=lambda q:q['center'][0]);target=max(P['objects'],key=lambda q:q['path'][0][0]);original_id=target['id'];P['objects'].remove(target)
   h0=cv2.cvtColor(frames[0],cv2.COLOR_RGB2HSV)[:,:,1];h1=cv2.cvtColor(final,cv2.COLOR_RGB2HSV)[:,:,1]
   for which,base,support in [('original',old,(h0>40)&(h1<20)),('replacement',new,(h1>40)&(h0<20))]:
    roi=np.zeros((ph,pw),bool);x,y,w0,h=map(int,base['bbox']);roi[max(0,y-1):y+h+1,max(0,x-1):x+w0+1]=True;support &= roi;ref=frames[0] if which=='original' else final;den=np.median(ref[support].max(1).astype(float)-ref[support].min(1));alpha=[float(np.clip(np.median(fr[support].max(1).astype(float)-fr[support].min(1))/max(1,den),0,1)) for fr in frames];alpha=[float(np.clip((v-alpha[0])/max(.001,1-alpha[0]),0,1)) for v in alpha] if which=='replacement' else alpha;q=cv(base);q.update({'id':original_id if which=='original' else 'replacement','path':[cv(base)['center']]*len(frames),'alpha':alpha,'sizes':[cv(base)['bbox'][2:]]*len(frames),'rgb_path':[base['rgb']]*len(frames),'birth':0 if which=='original' else next(i for i,v in enumerate(alpha) if v>.03),'death':max(i for i,v in enumerate(alpha) if v>.03)});P['objects'].append(q)
   assert len(P['objects'])==6
  if fid=='G-273':
   P['liquids']=[cv(o) for o in colored(im,200,True) if o['bbox'][3]>ph*.25];assert len(P['objects'])==2,(sid,len(P['objects']))
  if fid=='O-2':
   P['pigments']=[im[ph//2,pw//4].tolist(),im[ph//2,3*pw//4].tolist()];P['mixture']=[f[ph//2,pw//2].tolist() for f in frames]
  if fid=='O-85':
   candidates=[o for o in colored(im,30) if max(o['rgb'])-min(o['rgb'])>50];P['objects']=[cv(o) for o in candidates]
   for o in P['objects']:o['path']=[o['center']]*len(frames);o['alpha']=[1]*len(frames)
   assert len(P['objects'])==[2,3,4,5,5][int(sid)],(fid,sid,len(P['objects']))
  # Sample-specific details are retained even where their original wording is abstract.
  if fid=='O-62':P['physics']={'numbers':list(map(float,re.findall(r'\d+(?:\.\d+)?',P['source_prompt']))),'downward':'downward' in P['source_prompt']}
  if fid=='O-85':
   params={0:(77,1),1:(113,1),2:(171,-1),3:(121,1),4:(179,1)};P['rotation_degrees'],P['rotation_sign']=params[int(sid)]
  if fid=='G-273':P['markers']=mark_series(frames,scale,off);P['higher_density_side']='left' if 'left container has higher' in P['source_prompt'] else 'right'
  if fid=='O-5':P['markers']=mark_series(frames,scale,off);P['initial_red_frames']=[cv(info(c,im)) for c in cc((im[:,:,0]>150)&(im[:,:,1]<90)&(im[:,:,2]<100),10)]
  if fid=='O-6':
   path=np.array(max(P['objects'],key=lambda o:o['area'])['path']);A=np.c_[2*path,np.ones(len(path))];sol=np.linalg.lstsq(A,(path**2).sum(1),rcond=None)[0];P['pivot']=sol[:2].tolist();P['source_checks'].append('Fixed hinge pivot fitted from the native video centroid circular trajectory, avoiding independent first-PNG orientation discrepancies.')
  if fid=='O-43':P['removal_predicate']=P['source_prompt'];P['source_checks'].append('Per-sample removal type differs: inferred removals from each native video, never assumed all samples are odd-one-out.')
  if fid=='O-65':P['sort_direction']='descending' if 'largest to smallest' in P['source_prompt'] else 'ascending'
  if fid in ['O-58','O-59','O-60','O-61']:P['edit_indices']=list(map(int,re.findall(r'position(?:s)?\s+(\d+)',P['source_prompt'])))
 P['objects']=[o for o in P['objects'] if o.get('area',100)>25 or 'path' in o]
 for i,o in enumerate(P['objects']):o.setdefault('id',str(i))
 assert P['objects'] or fid in ['G-250','O-49','O-54'],(fid,sid,'No objects')
 out=OUT/fid/sid;out.mkdir(parents=True,exist_ok=True);(out/'input.json').write_text(json.dumps(P,separators=(',',':')))
 print(fid,sid,'objects',len(P['objects']),'frames',len(frames),flush=True)
 return P
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('families',nargs='*');ap.add_argument('--samples',nargs='*',default=[f'{i:05}' for i in range(5)]);a=ap.parse_args()
 for f in a.families or FAMILIES:
  for s in a.samples:prepare(f,s)
