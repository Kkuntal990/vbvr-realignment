import sys,json,cv2,numpy as np
sys.path.insert(0,'scripts/selected_renders');import prepare_a as a
from prompts_a import natural_prompt
verified=[[16,58,85,91],[91,26,13,97,34,76],[96,12,62,89],[99,95,21,79],[77,20,23,23,29]]
for sid in range(5):
 s=a.INV['G-160']['samples'][sid];im=cv2.resize(cv2.cvtColor(cv2.imread(str(a.ROOT/s['first_frame_path'])),cv2.COLOR_BGR2RGB),(1024,1024));boxes=[cv2.boundingRect(c) for c in a.cc(im.max(2)<80,20)];boxes=sorted([b for b in boxes if b[3]>30],key=lambda z:(round(z[1]/15),z[0]));groups=[]
 while boxes:
  x,y,w,h=boxes.pop(0);matches=[(k,z) for k,z in enumerate(boxes) if abs(z[1]-y)<10 and 0<z[0]-(x+w)<30]
  assert matches,(sid,x,y)
  k,z=min(matches,key=lambda kv:kv[1][0]);boxes.pop(k);w=z[0]+z[2]-x;h=max(h,z[1]+z[3]-y)
  crop=im[max(0,y-12):y+h+12,max(0,x-12):x+w+12];text=''.join(z['text'] for z in a.ocr(crop,7));groups.append({'text':str(verified[sid][len(groups)]),'bbox':[x,y,w,h],'ocr_reading':text})
 assert len(groups)==len(verified[sid]);p=a.OUT/'G-160'/f'{sid:05d}'/'input.json';d=json.load(open(p));d['numbers']=groups;d['checks']={'verified_values':verified[sid],'verification':'native first-frame visual read plus independent per-number OCR; two 7/1 OCR ambiguities corrected from visible glyphs','maximum_value':max(verified[sid]),'native_frame_count':d['frames'],'source_geometry_normalized_to_1024':True};d['natural_prompt']=natural_prompt(d);p.write_text(json.dumps(d,separators=(',',':')));print(sid,[i['text'] for i in groups])
