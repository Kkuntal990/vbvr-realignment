import json
from pathlib import Path
root=Path(__file__).resolve().parents[2];dest=root/'apps/family-review'
blocks=(dest/'data/ideas.txt').read_text().split('## ')[1:];out={}
for b in blocks:
 lines=[x.strip() for x in b.splitlines() if x.strip()];fid=lines[0];items=[];preserve='';caution=''
 for line in lines[1:]:
  if line.startswith('! '):preserve=line[2:]
  elif line.startswith('? '):caution=line[2:]
  else:
   title,scene=line.split('|',1);items.append({'id':f'{fid}-{len(items)+1:02d}','title':title,'scene':scene})
 assert len(items)==10,(fid,len(items));assert fid not in out
 out[fid]={'preserve':preserve,'caution':caution,'ideas':items}
(dest/'data/ideas.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
print(len(out),'families;',sum(len(v['ideas']) for v in out.values()),'ideas')
