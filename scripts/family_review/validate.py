import json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];base=ROOT/'apps/family-review'
f=json.loads((base/'data/families.json').read_text());d=json.loads((base/'data/ideas.json').read_text())
assert len(f)==len(d)==100
assert set(x['id'] for x in f)==set(d)
ids=[]
for x in f:
 a=d[x['id']];assert a['preserve'] and a['caution'];assert len(a['ideas'])==10;assert len(set(y['title'] for y in a['ideas']))==10
 for y in a['ideas']:assert len(y['scene'])>80;ids.append(y['id'])
 assert hashlib.sha256(x['prompt'].encode()).hexdigest()==x['source']['promptSha256'],x['id']
 source=ROOT/x['source']['firstFrame'];dest=base/'public'/x['firstFrame'].lstrip('/');assert hashlib.sha256(source.read_bytes()).digest()==hashlib.sha256(dest.read_bytes()).digest()
 assert (base/'public'/x['video'].lstrip('/')).stat().st_size>1000
assert len(ids)==len(set(ids))==1000
print('Verified: 100 matched families, 1000 unique idea IDs, 100 exact prompts, 100 exact source first frames, 100 video assets.')
print('Media total MB:',round(sum(p.stat().st_size for p in (base/'public/media').rglob('*') if p.is_file())/1e6,2))
selected_path=base/'data/selections.json'
if selected_path.exists():
 selection=json.loads(selected_path.read_text());sf=selection['families'];source_ids={s['id'] for s in selection['sources']}
 assert set(sf)=={x['id'] for x in f},'Selected catalog is incomplete'
 selected_ids=[]
 for fid,entry in sf.items():
  assert len(entry['ideas'])==5
  assert [i['rank'] for i in entry['ideas']]==list(range(1,6))
  for i in entry['ideas']:
   selected_ids.append(i['id']);assert i['source_ids'] and all(s in source_ids for s in i['source_ids'])
   assert i['transfer_type'] in ('physical','instrumented','representational')
 assert len(selected_ids)==len(set(selected_ids))==500
 print('Verified 500 ranked selected briefs across 100 families, with resolved research references.')
