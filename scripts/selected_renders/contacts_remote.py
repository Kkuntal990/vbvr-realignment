"""Generate preview sheets from finished cluster artifacts (CPU helper only)."""
from pathlib import Path
from PIL import Image,ImageDraw
import json,sys
from io import BytesIO
root=Path('/outputs/selected-renders-20260921');mode=sys.argv[1] if len(sys.argv)>1 else 'probe'
only=set(sys.argv[2:]);dest=root/(mode+'-contacts');dest.mkdir(exist_ok=True);rows=[]
for folder in sorted((root/mode).glob('*')):
 if only and folder.name not in only:continue
 metas=sorted(folder.glob('*/complete.json'))
 if not metas:continue
 out=dest/(folder.name+'.jpg')
 if out.exists() and out.stat().st_mtime>max(p.stat().st_mtime for p in metas):continue
 canvas=Image.new('RGB',(1080,398*len(metas)),'#eeece7');draw=ImageDraw.Draw(canvas)
 for row,meta in enumerate(metas):
  d=json.loads(meta.read_text());p=meta.parent
  if (p/'contact.jpg').exists():
   canvas.paste(Image.open(BytesIO((p/'contact.jpg').read_bytes())),(0,row*398));rows.append({'design':d['design_id'],'sample':d['sample'],'bundle':d['bundle_sha256'],'seconds':round(d['elapsed_seconds'],1)});continue
  for i,n in enumerate(['first','middle','last']):
   im=Image.open(BytesIO((p/(n+'.png')).read_bytes()));im.thumbnail((360,360));canvas.paste(im,(i*360,row*398+28));draw.text((i*360+8,row*398+9),d['design_id']+' '+d['sample']+' '+n,fill='black')
  rows.append({'design':d['design_id'],'sample':d['sample'],'bundle':d['bundle_sha256'],'seconds':round(d['elapsed_seconds'],1)})
 canvas.save(out,quality=90)
 print(folder.name,len(metas),flush=True)
(root/(mode+'-index.json')).write_text(json.dumps(rows))
