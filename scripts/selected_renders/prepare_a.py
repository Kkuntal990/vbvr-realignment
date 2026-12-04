"""CPU-only native-example recovery for scene_a. No Blender or cluster side effects."""
from pathlib import Path
import json,hashlib,math,re,subprocess,tempfile,sys
import cv2,numpy as np
from scipy.optimize import linear_sum_assignment
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'outputs/selected-renders-20260921/input'
IDS='G-21 G-25 G-29 G-31 G-39 G-41 G-43 G-45 G-51 G-131 G-134 G-138 G-158 G-194 G-24 G-47 G-54 G-135 G-136 G-140 G-147 G-160 G-161 G-167'.split()
INV={x['family_id']:x for x in json.load(open(ROOT/'outputs/blender-natural-2500-20260917/planning/family-inventory.json'))['families']}

def cc(mask,minarea=30,external=True):
 cs,_=cv2.findContours(mask.astype('uint8'),cv2.RETR_EXTERNAL if external else cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
 return [c for c in cs if cv2.contourArea(c)>=minarea]
def rec(c,rgb):
 x,y,w,h=cv2.boundingRect(c);a=cv2.contourArea(c);p=cv2.approxPolyDP(c,max(1.2,cv2.arcLength(c,True)*.012),True).reshape(-1,2)
 hull=cv2.convexHull(c);corners=cv2.approxPolyDP(hull,max(1.4,cv2.arcLength(hull,True)*.025),True)
 shape='circle' if len(corners)>7 else 'triangle' if len(corners)==3 else 'square' if len(corners)==4 else 'polygon'
 return dict(center=[x+(w-1)/2,y+(h-1)/2],bbox=[x,y,w,h],polygon=p.tolist(),rgb=list(map(int,rgb)),area=float(a),shape=shape)
def colorobjects(im,minarea=60):
 hsv=cv2.cvtColor(im,cv2.COLOR_RGB2HSV);mask=(hsv[:,:,1]>55)&(hsv[:,:,2]>65)
 # Cluster quantized fill colors; do not merge distinct nearby saturated categories.
 vals=im[mask];colors=[]
 if not len(vals):return []
 quant=(vals//12)*12;u,n=np.unique(quant,axis=0,return_counts=True)
 for k in np.argsort(n)[::-1]:
  col=u[k]+6
  if n[k]<20:break
  if all(np.linalg.norm(col.astype(float)-c)>42 for c in colors):colors.append(col.astype(float))
 out=[]
 for col in colors:
  m=np.linalg.norm(im.astype(float)-col,axis=2)<35
  for c in cc(m,minarea):
   z=np.zeros(m.shape,np.uint8);cv2.drawContours(z,[c],-1,1,-1)
   rgb=np.median(im[(z>0)&m],axis=0)
   if max(rgb)-min(rgb)<42:continue
   o=rec(c,rgb)
   if o['bbox'][2]<4 or o['bbox'][3]<4:continue
   if not any(np.linalg.norm(np.array(o['center'])-a['center'])<5 and abs(o['area']-a['area'])<o['area']*.3 for a in out):out.append(o)
 return out

def red(im):return (im[:,:,0]>150)&(im[:,:,1]<110)&(im[:,:,2]<120)
def green(im):return (im[:,:,1]>80)&(im[:,:,0]<im[:,:,1]*.80)&(im[:,:,2]<im[:,:,1]*.85)
def annotations(frames,kind='red'):
 first=frames[0];out=[]
 for im in frames:
  changed=np.max(np.abs(im.astype(int)-first.astype(int)),axis=2)>35
  mask=(red(im) if kind=='red' else green(im) if kind=='green' else im.max(2)<70)&changed
  cs=cc(mask,4)
  out.append([cv2.approxPolyDP(c,1.1,True).reshape(-1,2).tolist() for c in cs if len(c)>=4])
 return out

BACKGROUND=np.array([251,254,251])
def tracking(frames,o):
 rgb=np.array(o['rgb']);paths=[];polys=[]
 # G-24/00003 (2026-09-25): its cream square (252,253,221) is 30 RGB from the off-white
 # canvas, inside the 35 match radius, so the whole canvas matched and every frame tracked
 # the 1024-px frame itself (centre 511.5): the tool never moved and its outline sat on its
 # start. Only for a fill that close to the canvas, also require a pixel to differ from it.
 # Every other G-24/G-25 object is >=81 RGB from the canvas, so their masks are unchanged.
 near_canvas=np.linalg.norm(rgb-BACKGROUND)<35;areas=[]
 for f in frames:
  mask=np.linalg.norm(f.astype(float)-rgb,axis=2)<35
  if near_canvas:mask&=np.linalg.norm(f.astype(float)-BACKGROUND,axis=2)>=15
  cs=cc(mask,max(12,o['area']*.12))
  if not cs:paths.append(paths[-1] if paths else o['center']);polys.append(o['polygon']);areas.append(0.0);continue
  c=min(cs,key=lambda c:abs(cv2.contourArea(c)-o['area']))
  r=rec(c,rgb);paths.append(r['center']);polys.append(r['polygon']);areas.append(cv2.contourArea(c))
 if near_canvas:
  # The same square passes UNDER the green circle (frames 8-22 of 00003, hidden 13-17), so a
  # partial contour's centre lags. The source motion is rigid and uniform, so bridge every
  # frame whose fill area is <95% of the unoccluded area linearly between visible frames.
  full=max(areas);seen=[i for i,a in enumerate(areas) if a>=.95*full]
  for i in range(len(paths)):
   if i in seen:continue
   lo=max((k for k in seen if k<i),default=None);hi=min((k for k in seen if k>i),default=None)
   if lo is None or hi is None:continue
   t=(i-lo)/(hi-lo);paths[i]=[round(paths[lo][d]+(paths[hi][d]-paths[lo][d])*t,2) for d in (0,1)];polys[i]=polys[lo]
 o['path']=paths
 # Fit rigid rotations from equally sampled closed contour points; cyclic correspondence handles symmetric shapes.
 q0=np.array(o['polygon'],float);q0-=np.mean(q0,0);prev=0;angs=[]
 for q in polys:
  q=np.array(q,float);q-=np.mean(q,0)
  candidates=[]
  if len(q)==len(q0):
   for j in range(len(q)):
    z=q[:,0]+1j*q[:,1];z0=q0[:,0]+1j*q0[:,1];a=np.angle(np.vdot(z0,np.roll(z,j)));a+=round((prev-a)/(2*math.pi))*2*math.pi
    error=np.mean(np.abs(np.roll(z,j)-z0*np.exp(1j*a))**2)
    candidates.append((error+abs(a-prev)*.6,a))
  a=min(candidates)[1] if candidates else prev;angs.append(float(a));prev=a
 o['angles']=angs
 return o

def ocr(im,psm=6):
 with tempfile.TemporaryDirectory() as t:
  p=Path(t)/'im.png';cv2.imwrite(str(p),cv2.cvtColor(im,cv2.COLOR_RGB2BGR))
  text=subprocess.check_output(['tesseract',str(p),'stdout','--psm',str(psm),'tsv'],stderr=subprocess.DEVNULL,text=True)
 rows=[]
 for ln in text.splitlines()[1:]:
  a=ln.split('\t');
  if len(a)>=12 and a[11].strip() and float(a[10])>=0:rows.append({'text':a[11],'bbox':list(map(int,a[6:10])),'confidence':float(a[10])})
 return rows

def rectcover(mask):
 # Exact row-run rectangles merged vertically; unlike source pixel meshes these become genuine walls.
 active={};out=[]
 for y,row in enumerate(mask):
  edges=np.diff(np.pad(row.astype(int),(1,1)));runs=list(zip(np.where(edges==1)[0],np.where(edges==-1)[0]));new={}
  for a,z in runs:
   key=(int(a),int(z));r=active.pop(key,[int(a),y,int(z-a),0]);r[3]+=1;new[key]=r
  out.extend(active.values());active=new
 out.extend(active.values());return out

def prepare(fid):
 for sam in INV[fid]['samples']:
  sid=sam['sample_id'];path=ROOT/sam['video_path'];cap=cv2.VideoCapture(str(path));frames=[]
  while True:
   ok,f=cap.read()
   if not ok:break
   frames.append(cv2.resize(cv2.cvtColor(f,cv2.COLOR_BGR2RGB),(1024,1024),interpolation=cv2.INTER_NEAREST))
  fps=cap.get(cv2.CAP_PROP_FPS);cap.release();im=frames[0]
  p=dict(family=fid,sample=sid,width=sam['native_video']['width'],height=sam['native_video']['height'],fps=fps,frames=len(frames),source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),source_prompt=sam['prompt'],objects=[],coordinate_space='normalized1024',checks={},adaptations=[])
  p['annotation']=annotations(frames,'black' if fid=='G-138' else 'green' if fid=='G-43' else 'red')
  if fid in ['G-131','G-134','G-135','G-138','G-147','G-161','G-51','G-54','G-21','G-24','G-25','G-39']:
   obs=colorobjects(im,30 if fid in ['G-131','G-134','G-135'] else 120)
   if fid=='G-39':
    gm=np.linalg.norm(im.astype(float)-[70,139,70],axis=2)<35
    obs=[]
    for c in cc((im.min(2)<225)&~gm,140):
     mask=np.zeros(im.shape[:2],np.uint8);cv2.drawContours(mask,[c],-1,1,-1);vals=im[(mask>0)&~gm];obs.append(rec(c,np.median(vals,axis=0)))
    obs=sorted(obs,key=lambda o:o['area'],reverse=True)[:2]
   if fid=='G-51':
    obs=sorted(colorobjects(frames[-1],2000),key=lambda o:o['center'][0]);assert len(obs)==5
    for i,o in enumerate(obs):o['birth']=next((j for j,f in enumerate(frames) if np.linalg.norm(f[round(o['center'][1]),round(o['center'][0])].astype(float)-o['rgb'])<35),0)
    assert obs[-1]['birth']>=55;p['checks']['answer_birth']=obs[-1]['birth']
   if fid in ['G-24','G-25']:
    foreground=(np.linalg.norm(im.astype(float)-[251,254,251],axis=2)>38);foreground[:,512:]=False;obs=[]
    for c in cc(foreground,400):
     mask=np.zeros(im.shape[:2],np.uint8);cv2.drawContours(mask,[c],-1,1,-1);obs.append(rec(c,np.median(im[mask>0],axis=0)))
    expected=int(re.search(r'(\d+) objects',p['source_prompt'])[1]);assert len(obs)==expected,(fid,sid,len(obs),expected)
    for o in obs:tracking(frames,o)
    p['checks']['horizontal_motion']=max(float(np.ptp(np.array(o['path'])[:,1])) for o in obs)
   if fid=='G-21':
    expected=int(re.search(r'(\d+) objects',p['source_prompt'])[1]);assert len(obs)==expected
    mask=(im.max(2)-im.min(2)<15)&(im.mean(2)>130)&(im.mean(2)<235);r=rec(max(cc(mask,5000),key=cv2.contourArea),[80,82,80]);ys=[]
    for f in frames:
     cs=cc((f.max(2)-f.min(2)<15)&(f.mean(2)>130)&(f.mean(2)<235),3000)
     if cs:
      a=rec(max(cs,key=cv2.contourArea),[80,82,80]);ys.append((len(ys),a['bbox'][1]+r['bbox'][3]/2))
    pts=np.array(ys);coef=np.polyfit(pts[:,0],pts[:,1],1);r['path']=[[r['center'][0],float(np.polyval(coef,k))] for k in range(len(frames))];p['shield']=r
   if fid=='G-39':
    boxes=[[[240,414,199,197],[588,376,271,271]],[[596,390,245,243],[204,398,229,229]],[[602,385,251,253],[128,438,149,149]],[[86,412,201,201],[658,406,215,213]],[[150,404,217,217],[594,376,273,273]]][int(sid)]
    p['attention_boxes']=[dict(bbox=v,alpha=[float(1-min(1,max(0,(k-5)/14))) if i==0 else float(min(1,max(0,(k-5)/14))) for k in range(len(frames))]) for i,v in enumerate(boxes)]
    p['checks']['attention_event']='native two fixed boxes crossfade at frames6..19; no sliding box'
    obs=sorted(obs,key=lambda o:o['area'],reverse=True)[:2]
   if fid=='G-54':
    p['cables']=[]
    for o in obs:
     rgb=np.array(o['rgb']);same=[v for v in obs if np.linalg.norm(np.array(v['rgb'])-rgb)<35]
     assert len(same)==2,(fid,sid,rgb,len(same))
     if same[0] is not o:continue
     mask=(np.linalg.norm(frames[-1].astype(float)-rgb,axis=2)<35).astype(np.uint8)
     # Store final curve skeleton as ordered route through pixels between exact pair centers.
     mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8));thin=cv2.ximgproc.thinning(mask*255) if hasattr(cv2,'ximgproc') else mask*255
     p['cables'].append({'rgb':o['rgb'],'a':same[0]['center'],'b':same[1]['center'],'mask_contours':[c.reshape(-1,2).tolist() for c in cc(mask,40)]})
   p['objects']=obs
  elif fid=='G-158':
   for c in cc(im.max(2)<75,120):
    o=rec(c,[45,48,49]);x,y=map(round,o['center']);o['hollow']=bool(im[y,x].min()>180);p['objects'].append(o)
   assert len(p['objects'])>=5;p['checks']['hollow_count']=sum(o['hollow'] for o in p['objects'])
  elif fid=='G-167':
   c=max(cc(im.max(2)<100,500),key=cv2.contourArea);o=rec(c,[129,137,141]);poly=np.array(o['polygon']);edges=np.linalg.norm(np.roll(poly,-1,axis=0)-poly,axis=1);idx=int(np.argmax(edges));o['longest_midpoint']=((poly[idx]+poly[(idx+1)%len(poly)])/2).tolist();o['edge_lengths']=edges.tolist();p['objects']=[o];assert sorted(edges)[-1]-sorted(edges)[-2]>3
  elif fid=='G-160':
   words=ocr(im,11);nums=[w for w in words if re.fullmatch(r'\d{1,3}',w['text'])];p['numbers']=nums
   # Full-image OCR may concatenate nearby numbers; use known source first-frame values as an independent identity gate.
   expected=[[58,16,85,91],[26,91,13,76,34,97],[96,62,12,89],[99,95,21,79],[77,20,23,23,29]][int(sid)]
   p['checks']['expected_values']=expected;p['checks']['ocr_values']=[int(w['text']) for w in nums]
   if sorted(p['checks']['ocr_values'])!=sorted(expected):p['checks']['requires_ocr_repair']=True
  elif fid=='G-41':
   ymask=lambda f:(f[:,:,0]>180)&(f[:,:,1]>180)&(f[:,:,2]<65)
   path2=[]
   for f in frames:
    o=rec(max(cc(ymask(f),1500),key=cv2.contourArea),[245,245,5]);path2.append(o['center'])
   p['objects']=[{'id':'rover','rgb':[253,254,0],'path':path2,'center':path2[0]}]
   values=[]
   for row in range(4):
    line=[]
    for col in range(4):
     # Use a frame where this label is not covered by the mover.
     k=next(k for k,pt in enumerate(path2) if int(pt[0]//256)!=col or int(pt[1]//256)!=row)
     crop=frames[k][row*256+80:row*256+175,col*256+55:col*256+200]
     words=ocr(crop,7);number=''.join(w['text'] for w in words);v=int(re.sub(r'\D','',number));assert v in [10,20,30,40,50],(sid,row,col,number);line.append(v)
    values.append(line)
   route=[]
   for pt in path2:
    c=[int(pt[1]//256),int(pt[0]//256)]
    if not route or c!=route[-1]:route.append(c)
   assert len(route)==len(set(map(tuple,route))) and len(route)==15
   assert all(sum(abs(a[i]-z[i]) for i in range(2))==1 for a,z in zip(route,route[1:]))
   best=[-1];count=[0]
   def dfs(r,c,seen,total):
    if (r,c)==(3,3):best[0]=max(best[0],total);count[0]+=1;return
    for dr,dc in [(1,0),(0,1),(-1,0),(0,-1)]:
     rr,cc_=r+dr,c+dc
     if 0<=rr<4 and 0<=cc_<4 and not seen&(1<<(rr*4+cc_)):dfs(rr,cc_,seen|(1<<(rr*4+cc_)),total+values[rr][cc_])
   dfs(0,0,1,values[0][0]);score=sum(values[r][c] for r,c in route);assert score==best[0]
   p.update(costs=values,route=route);p['checks'].update(path_policy='simple path, no repeated cells; all costs counted once including endpoints',policy_provenance='existing audited family card plus independent exhaustive verification against source reference; original generator code not available',maximum_cost=best[0],source_cost=score,simple_paths_tested=count[0]);p['adaptations'].append('Native one-frame grid jumps are rendered as a visible robot stop-motion sequence; no invented continuous route.')
  elif fid in ['G-45','G-47']:
   path2=[]
   for f in frames:
    cs=cc((f[:,:,1]>180)&(f[:,:,0]<70)&(f[:,:,2]<70),100)
    assert cs;path2.append(rec(max(cs,key=cv2.contourArea),[0,253,0])['center'])
   p['objects']=[{'id':'courier','rgb':[0,240,30],'path':path2,'center':path2[0]}];wall=im.max(2)<60
   # Source mazes have a 13x13 square lattice.
   cells=[]
   for row in range(13):
    for col in range(13):
     cx,cy=(col+.5)*1024/13,(row+.5)*1024/13
     blocked=bool(wall[round(cy),round(cx)]);cells.append(dict(row=row,col=col,blocked=blocked))
   p['cells']=cells;p['maze_items']=[]
   for o in colorobjects(im,80):
    if o['rgb'][1]>180 and o['rgb'][0]<70 and o['rgb'][2]<70:continue
    x,y=map(round,o['center']);o['kind']='key' if np.linalg.norm(im[y,x].astype(float)-o['rgb'])<50 else 'door';o['pickup_frame']=next((k for k,pt in enumerate(path2) if np.linalg.norm(np.array(pt)-o['center'])<25),None);p['maze_items'].append(o)
   for pt in path2:
    cx,cy=map(lambda v:max(0,min(1023,int(round(v)))),pt);assert not wall[cy,cx],(fid,sid,pt)
   p['checks']['path_centers_inside_corridors']=True
  elif fid=='G-194':
   radii=[[331,194],[376,227],[311,232],[297,205],[407,142]][int(sid)]
   rgb=np.median(im[(im.max(2)-im.min(2)>65)],axis=0).astype(int).tolist()
   gray=cv2.cvtColor(im,cv2.COLOR_RGB2GRAY)
   for radius in radii:
    cs=cv2.HoughCircles(gray,cv2.HOUGH_GRADIENT,1,80,param1=80,param2=25,minRadius=radius-5,maxRadius=radius+5)
    assert cs is not None,(sid,radius)
    a=cs[0][0];assert abs(np.linalg.norm(a[:2]-[512,512])-150)<15,(sid,a)
    path2=[]
    for k in range(len(frames)):
     t=min(1,max(0,(k-5)/29));path2.append(((1-t)*a[:2]+t*np.array([512,512])).tolist())
    p['objects'].append(dict(rgb=rgb,center=a[:2].tolist(),radius=float(radius),path=path2))
   p['checks']['concentric_final_centers']=[512,512]
  elif fid=='G-29':
   p['objects']=colorobjects(im,70);p['labels']=ocr(im,11);p['chart_type']='pie' if 'pie chart' in p['source_prompt'] else 'scatter' if 'scatter chart' in p['source_prompt'] else 'bar';p['checks']['native_chart_type_preserved']=p['chart_type'];p['adaptations'].append('Retail physical data exhibit adapts to the native chart type: calibrated product towers, a segmented share platform or paired-score product pegs. Original axes, labels and values retained.')
   # Preserve original text as print artwork on exhibit, not source shape imagery.
   textmask=(im.max(2)<135)&(im.max(2)-im.min(2)<35)
   p['print_contours']=[c.reshape(-1,2).tolist() for c in cc(textmask,3)]
  elif fid=='G-43':
   dark=im.max(2)<85;horizontal=cv2.morphologyEx(dark.astype(np.uint8),cv2.MORPH_OPEN,np.ones((1,70),np.uint8));vertical=cv2.morphologyEx(dark.astype(np.uint8),cv2.MORPH_OPEN,np.ones((70,1),np.uint8));walls=horizontal|vertical
   p['wall_rects']=rectcover(walls>0)
   closed=cv2.morphologyEx(walls,cv2.MORPH_CLOSE,np.ones((65,65),np.uint8))
   # Furniture icons obscure parts of real partition lines. Directional completion
   # recovers room cells without mistaking those occlusions for merged rooms.
   closed|=cv2.morphologyEx(horizontal,cv2.MORPH_CLOSE,np.ones((1,181),np.uint8))|cv2.morphologyEx(vertical,cv2.MORPH_CLOSE,np.ones((181,1),np.uint8))
   n,labs,stats,cents=cv2.connectedComponentsWithStats((1-closed).astype(np.uint8),8)
   rooms=[]
   room_palette={'bedroom':[243,247,252],'bathroom':[235,247,252],'kitchen':[254,250,238],'living':[249,243,238],'storage':[238,245,238]}
   for i in range(1,n):
    x,y,w,h,a=map(int,stats[i])
    if a<18000 or x<10 or y<10 or x+w>=960 or y+h>=960:continue
    crop=im[y:y+h,x:x+w];vals=crop.reshape(-1,3);v=vals[(vals.min(1)>210)];rgb=np.median(v,axis=0).astype(int).tolist() if len(v) else [240,240,230]
    kind=min(room_palette,key=lambda k:np.linalg.norm(np.array(room_palette[k])-rgb));rooms.append(dict(bbox=[x,y,w,h],rgb=rgb,kind=kind))
   p['rooms']=rooms;assert 3<=len(rooms)<=10,(fid,sid,len(rooms))
   final=green(frames[-1])&(np.max(np.abs(frames[-1].astype(int)-im.astype(int)),axis=2)>35);ys,xs=np.where(final);p['target_room_bbox']=[int(xs.min()),int(ys.min()),int(xs.max()-xs.min()+1),int(ys.max()-ys.min()+1)];p['target_room_type']='bathroom' if 'bathroom' in p['source_prompt'].lower() else 'kitchen';p['checks']['target_room_type']=p['target_room_type']
   target=np.array([xs.mean(),ys.mean()]);ti=min(range(len(rooms)),key=lambda i:np.linalg.norm(np.array(rooms[i]['bbox'][:2])+np.array(rooms[i]['bbox'][2:])/2-target));p['target_room_index']=ti
   assert rooms[ti]['kind']==p['target_room_type'],(sid,ti,rooms[ti]);assert sum(r['kind']==p['target_room_type'] for r in rooms)==1,(sid,rooms)
   expected=[4,9,6,6,6][int(sid)];assert len(rooms)==expected,(sid,len(rooms));p['checks']['verified_room_count']=expected;p['checks']['unique_functional_target_room']=True
   delta=frames[-1][final].astype(float)-im[final].astype(float);den=float((delta*delta).sum());p['highlight_alpha']=[float(np.clip(((fr[final].astype(float)-im[final].astype(float))*delta).sum()/den,0,1)) for fr in frames]
  elif fid=='G-136':
   # Physical gobo footprints use the actual region union, plus calibrated original-color overlap.
   p['objects']=colorobjects(im,2000);dark=im.max(2)<85
   p['points']=[rec(c,[25,28,30])['center'] for c in cc(dark,1) if cv2.boundingRect(c)[2]<18 and cv2.boundingRect(c)[3]<18]
   p['checks']['point_count']=len(p['points']);assert len(p['points'])>20
  elif fid=='G-140':
   p['objects']=colorobjects(im,500);p['checks']['stationary_stack']=True
   finalmask=red(frames[-1])&(np.max(np.abs(frames[-1].astype(int)-im.astype(int)),axis=2)>30)
   cs=cc(finalmask,50);assert cs;p['top_outline']=max(cs,key=cv2.contourArea).reshape(-1,2).tolist()
  elif fid=='G-31':
   blue=lambda f:(f[:,:,2]>160)&(f[:,:,0]<60)&(f[:,:,1]<70)
   path2=[rec(max(cc(blue(f),50),key=cv2.contourArea),[0,0,250])['center'] for f in frames];p['objects']=[dict(rgb=[0,0,250],center=path2[0],path=path2)]
   gray=cv2.cvtColor(im,cv2.COLOR_RGB2GRAY);cir=cv2.HoughCircles(gray,cv2.HOUGH_GRADIENT,1,48,param1=80,param2=24,minRadius=23,maxRadius=38);assert cir is not None
   nodes=cir[0][:,:2];p['nodes']=nodes.tolist();black=(im.max(2)<110).astype(np.uint8);arrowmask=cv2.erode(black,np.ones((3,3),np.uint8));dil=cv2.dilate(black,np.ones((5,5),np.uint8));edges=[]
   for i,a in enumerate(nodes):
    for j,z in enumerate(nodes):
     if j<=i:continue
     v=z-a;dist=np.linalg.norm(v);u=v/dist;points=np.array([a+u*t for t in np.linspace(40,dist-40,100)]).astype(int)
     occupancy=np.mean(dil[points[:,1],points[:,0]])
     if occupancy<.82:continue
     # Arrowhead is the wider ink patch just before destination rim.
     def score(origin,axis):
      perp=np.array([-axis[1],axis[0]]);pts=np.array([origin+axis*t+perp*w for t in range(33,56) for w in [-2,-1,0,1,2]]).astype(int);return int(arrowmask[pts[:,1],pts[:,0]].sum())
     sa,sz=score(a,u),score(z,-u);edges.append(dict(a=int(i if sz>sa else j),b=int(j if sz>sa else i),arrow_scores=[sa,sz]))
   p['edges']=edges;p['checks']['graph_nodes']=len(nodes)
   start=int(np.argmin(np.linalg.norm(nodes-np.array(path2[0]),axis=1)));goal=int(np.argmin(np.linalg.norm(nodes-np.array(path2[-1]),axis=1)));route=[]
   for pt in path2:
    dist=np.linalg.norm(nodes-np.array(pt),axis=1);n=int(np.argmin(dist))
    if dist[n]<35 and (not route or n!=route[-1]):route.append(n)
   edgepairs={(e['a'],e['b']) for e in edges};assert all((a,z) in edgepairs for a,z in zip(route,route[1:])),(sid,route,edgepairs)
   distances={start:0};queue=[start]
   for n in queue:
    for a,z in edgepairs:
     if a==n and z not in distances:distances[z]=distances[n]+1;queue.append(z)
   assert goal in distances and distances[goal]==len(route)-1,(sid,route,distances)
   p.update(start_node=start,goal_node=goal,node_route=route);p['checks']['directed_shortest_steps']=distances[goal];p['checks']['all_arrow_directions_confident']=all(max(e['arrow_scores'])>=35 and min(e['arrow_scores'])<10 for e in edges)
   assert p['checks']['all_arrow_directions_confident']

  else:raise RuntimeError(fid)
  p['checks']['native_frame_count']=len(frames);p['checks']['source_geometry_normalized_to_1024']=True
  from prompts_a import natural_prompt
  p['natural_prompt']=natural_prompt(p)
  dest=OUT/fid/sid;dest.mkdir(parents=True,exist_ok=True);(dest/'input.json').write_text(json.dumps(p,separators=(',',':')))
  print(fid,sid,'objects',len(p['objects']),'frames',len(frames),flush=True)
if __name__=='__main__':
 for fid in sys.argv[1:] or IDS:prepare(fid)
