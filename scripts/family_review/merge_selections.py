"""Merge research agents' reviewed briefs without modifying the original ideation set."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
SITE=ROOT/'apps/family-review'
IN=ROOT/'outputs/family-review-selection-20260919'
original=json.loads((SITE/'data/families.json').read_text())
previous=json.loads((SITE/'data/ideas.json').read_text())
families={};sources={}
for name in ('agent-a.json','agent-b.json','agent-c.json'):
 payload=json.loads((IN/name).read_text())
 for source in payload['sources']:
  assert source['id'] not in sources,source['id']
  assert source['url'].startswith('https://')
  for key in ('title','finding','application','scope_limit'):assert source.get(key), (name,key)
  sources[source['id']]=source
 for fid,entry in payload['families'].items():
  assert fid not in families,fid
  assert len(entry['ideas'])==5,(fid,len(entry['ideas']))
  assert len({i['title'].casefold() for i in entry['ideas']})==5,fid
  assert [i['rank'] for i in entry['ideas']]==[1,2,3,4,5],fid
  assert all(entry.get(k) for k in ('selection_summary','preserve','rejected_patterns')),fid
  for n,i in enumerate(entry['ideas'],1):
   assert i['id']==f'{fid}-S{n}',i['id']
   assert i['transfer_type'] in {'physical','instrumented','representational'}
   assert i['source_ids'] and all(s in sources for s in i['source_ids']),(fid,i['source_ids'])
   if i['origin_idea_id']:assert i['origin_idea_id'] in {v['id'] for v in previous[fid]['ideas']},i['origin_idea_id']
   for key in ('scene','domain_shift','mechanism','fidelity_note'):assert len(i[key].split())>=12,(fid,key)
  families[fid]=entry
assert set(families)=={f['id'] for f in original}
result={'schema':'vbvr-family-selection-v2','selection_status':'Research-informed design recommendations; not rendered or empirically ranked.','method':'Three research agents assessed all 100 families against VIPE and related primary publications. Five concepts per family prioritize substantive object and activity changes, sibling diversity, task fidelity, physical coherence and Blender feasibility. The original 1,000 proposals remain available for comparison.','families':{f['id']:families[f['id']] for f in original},'sources':list(sources.values())}
(SITE/'data/selections.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
(IN/'selected-500.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
lines=['# Research-informed domain-transfer selections','',result['selection_status'],'',result['method'],'']
for f in original:
 entry=families[f['id']];lines += [f"## {f['id']} — {f['name']}",'',entry['selection_summary'],'',f"**Preserve:** {entry['preserve']}",'',f"**Dropped approaches:** {entry['rejected_patterns']}",'']
 for i in entry['ideas']:
  refs=', '.join(f"[{sources[s]['title']}]({sources[s]['url']})" for s in i['source_ids'])
  lines += [f"### {i['id']} — {i['title']}",'',f"Rank {i['rank']} · {i['transfer_type']}",'',i['scene'],'',f"**Domain shift:** {i['domain_shift']}",'',f"**Mechanism:** {i['mechanism']}",'',f"**Fidelity:** {i['fidelity_note']}",'',f"Conceptual research basis: {refs}",'']
lines += ['## Research sources','']
for s in sources.values():lines += [f"### [{s['title']}]({s['url']})",'',s['finding'],'','Our application: '+s['application'],'','Scope: '+s['scope_limit'],'']
(IN/'selected-500.md').write_text('\n'.join(lines)+'\n')
print(f'Merged {len(families)} families, {sum(len(f["ideas"]) for f in families.values())} concepts, {len(sources)} source records.')
