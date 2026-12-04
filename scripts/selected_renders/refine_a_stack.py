import sys,json,numpy as np,cv2
sys.path.insert(0,'scripts/selected_renders');import prepare_a as a
from prompts_a import natural_prompt
for sid in range(5):
 path=a.OUT/'G-140'/f'{sid:05d}'/'input.json';p=json.load(open(path));sam=a.INV['G-140']['samples'][sid];im=cv2.resize(cv2.cvtColor(cv2.imread(str(a.ROOT/sam['first_frame_path'])),cv2.COLOR_BGR2RGB),(1024,1024));groups=[]
 for o in p['objects']:
  for g in groups:
   if np.linalg.norm(np.array(o['rgb'])-g['rgb'])<46:g['parts'].append(o);break
  else:groups.append({'rgb':o['rgb'],'parts':[o]})
 masks=[];visible=[];objs=[]
 for g in groups:
  pts=np.concatenate([np.array(o['polygon']) for o in g['parts']]).astype(np.int32);hull=cv2.convexHull(pts);poly=cv2.approxPolyDP(hull,2.5,True);o=a.rec(poly,g['rgb']);mask=np.zeros((1024,1024),np.uint8);cv2.fillPoly(mask,[poly],1);masks.append(mask>0);visible.append(np.linalg.norm(im.astype(float)-g['rgb'],axis=2)<45);objs.append(o)
 top=np.array(p['top_outline'],np.int32);mask=np.zeros((1024,1024),np.uint8);cv2.fillPoly(mask,[top],1);topid=int(np.argmax([np.count_nonzero(v&(mask>0)) for v in visible]));toprgb=np.median(im[visible[topid]&(mask>0)],axis=0).astype(int).tolist()
 above=[];wins=np.zeros(len(objs));
 for i in range(len(objs)):
  for j in range(i+1,len(objs)):
   overlap=masks[i]&masks[j];ci=np.count_nonzero(overlap&visible[i]);cj=np.count_nonzero(overlap&visible[j])
   if max(ci,cj)>50 and abs(ci-cj)>30:
    winner=i if ci>cj else j;loser=j if winner==i else i;above.append((loser,winner));wins[winner]+=1
 order=[];remaining=set(range(len(objs)))
 while remaining:
  candidates=[i for i in remaining if not any(z==i and aa in remaining for aa,z in above)]
  if not candidates:candidates=[min(remaining,key=lambda i:wins[i])]
  i=min(candidates,key=lambda i:objs[i]['area']*-1);order.append(i);remaining.remove(i)
 order=[i for i in order if i!=topid]+[topid]
 objs[topid]=a.rec(cv2.approxPolyDP(top.reshape(-1,1,2),2.0,True),toprgb);p['objects']=[objs[i] for i in order];p['top_rgb']=toprgb;p['checks']['physical_cloth_piece_count']=len(objs);p['checks']['topmost_piece_is_last']=True;p['checks']['occlusion_order_from_visible_overlap']=above;p['natural_prompt']=natural_prompt(p);path.write_text(json.dumps(p,separators=(',',':')));print(sid,len(objs),toprgb,order)
