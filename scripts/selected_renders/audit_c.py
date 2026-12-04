"""CPU-only immutable input readiness manifest for agent C's 170 sources."""
import hashlib,json
from pathlib import Path
from prepare_c import FAMILIES,ROOT
EXPECTED={'G-222':[2,3,2,2,3],'G-247':[4,5,6,7,7],'G-248':[4,4,6,3,6],'G-273':[2]*5,'O-5':[4,6,5,4,4],'O-6':[1]*5,'O-9':[4]*5,'O-11':[6]*5,'O-22':[6,8,8,6,6],'O-27':[2]*5,'O-39':[1]*5,'O-43':[8,5,6,6,7],'O-46':[3,5,5,4,3],'O-49':[0]*5,'O-54':[0]*5,'O-56':[18,9,18,18,18],'O-58':[6,6,7,9,6],'O-59':[6,6,7,9,6],'O-60':[7,9,7,6,8],'O-61':[6,7,6,8,8],'O-62':[1]*5,'O-64':[4]*5,'O-65':[5,3,5,3,4],'O-85':[2,3,4,5,5]}
base=ROOT/'outputs/selected-renders-20260921'
audit={'agent':'c','status':'all_inputs_source_audited_ready_for_cluster_pilots','scene_file':'scripts/selected_renders/scene_c.py','scene_sha256':hashlib.sha256((ROOT/'scripts/selected_renders/scene_c.py').read_bytes()).hexdigest(),'sample_count':170,'families':{},'notes':['All170 native prompts and all-five first-frame contact sheets reviewed. Source-dependent counts, predicate parameters, direction, removal sets, indices and insertion totals audited.','Full visual approval requires cluster first/middle/final pilots. No local Blender invoked.','O9 native final camera/bicycle dimensions have matching ratios; the answer includes an intermediate scaling animation. No benchmark inconsistency was found.','G248 overlapping pruning envelopes are color-separated; an occluded convex envelope receives convex completion.','O62 retains numerical parameters and no-bounce stop but displays the complete case above the floor, unlike the cropped native endpoint.']}
for f in FAMILIES:
 audit['families'][f]={}
 for i in range(5):
  sid=f'{i:05d}';p=base/'input'/f/sid/'input.json';b=p.read_bytes();q=json.loads(b);n=len(q['objects']);assert q['frames']>0 and q['fps']>0,(f,sid,'timing')
  if f in EXPECTED:assert n==EXPECTED[f][i],(f,sid,'count',n)
  for o in q['objects']:
   for k in ['path','alpha','sizes','rgb_path']:
    if k in o:assert len(o[k])==q['frames'],(f,sid,k)
  if f=='O-43':assert sum(o['alpha'][-1]<.1 for o in q['objects'])==[1,1,3,1,1][i],(f,sid,'removal')
  if f in ['O-59','O-60']:assert sum(o['birth']>0 for o in q['objects'])==1,(f,sid,'insertion')
  if f=='O-61':assert sum(o['birth']>0 for o in q['objects'])==[2,3,2,3,2][i],(f,sid,'quota')
  if f=='G-223':assert len(q['markers'])==[2,1,1,2,1][i],(f,sid,'horizontal marks')
  audit['families'][f][sid]={'input_sha256':hashlib.sha256(b).hexdigest(),'source_sha256':q['source_sha256'],'object_records':n,'frames':q['frames'],'status':'approved_input_for_pilot'}
out=base/'readiness-c.json';out.write_text(json.dumps(audit,indent=2));print(out,len(audit['families']),sum(len(v) for v in audit['families'].values()))
