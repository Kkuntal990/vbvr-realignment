#!/usr/bin/env python3
"""Read-only complete four-view projected envelope audit for a frozen WEST repair."""
from pathlib import Path
import argparse,hashlib,json,shutil
import cv2,numpy as np
from run_omni_round10_codex import save
h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
ap=argparse.ArgumentParser();ap.add_argument('--candidate',type=Path,required=True);ap.add_argument('--provenance-sha',required=True);ap.add_argument('--out',type=Path,required=True);ap.add_argument('--conditional-west-adult',action='store_true');args=ap.parse_args()
C=args.candidate.resolve();I=C.parent.parent;D=args.out.resolve();assert h(C/'provenance.json')==args.provenance_sha;D.mkdir(exist_ok=False)
prov=json.loads((C/'provenance.json').read_text());assert prov['adult_or_cart_rotation']==0 and prov['relative_body_cart_resize'] is False
G=I/'review/east-measured-route-proposal-b-v2';builder=G/'build.py';assert h(builder)=='f868bc0ee66c80caad63811ba7ea41e5d0f24fef9d8ac3d07ba91fbfa9247936'
ns={'__file__':str(builder)};exec(builder.read_text().split('def bez(')[0],ns)
posespath=G/'measured-route-with-exact-anchors.json';poses=json.loads(posespath.read_text());assert h(posespath)=='bba4c7f65f7e5614cc5c663c88c6fd0b01c2f1a1a2d89211f0508bdfef957ea1'
P=np.array([z['nozzle'] for z in poses]);V=np.array([z['heading'] for z in poses]);df,fd=ns['df'],ns['fd']
# WEST is real west photography. Rotate only its geometric point envelope for
# conservative clearance checks; no photograph is rotated or rescaled here.
ma=cv2.imread(str(C/'assembled-source-alpha.png'),0);wy,wx=np.where(ma>25.5);s=prov['uniform_complete_group_world_scale'];tip=np.array(prov['source_nozzle']);west=np.c_[wy-tip[1],-(wx-tip[0])]*s
dx=prov['adult_and_original_grip_raw_translation'][0]
feet=np.array([[997+dx,356],[1070+dx,426]],float);foot_local=np.c_[feet[:,1]-tip[1],-(feet[:,0]-tip[0])]*s
yy,xx=np.mgrid[-6:6.001:.4,-4:4.001:.4];west_gait=np.c_[xx.ravel(),yy.ravel()]+foot_local.mean(axis=0)
# Preserve the exact independently approved north mask and its full long-foot sweep.
N=I/'design/west02-as-north-c1';na=cv2.imread(str(N/'source-actor-alpha.png'),0);ny,nx=np.where(na>25.5);north=np.c_[-(nx-816),-(ny-450)]*.33;north_gait=np.c_[xx.ravel(),yy.ravel()]+[.99,-33.33]
parts={'west_complete':west,'west_gait':west_gait,'north_complete':north,'north_gait':north_gait,'old_east_south_union':ns['union']}
union=np.unique(np.rint(np.concatenate(list(parts.values()))/.2).astype(int),axis=0)*.2
cart_mask=cv2.imread(str(C/'source-cart-alpha.png'),0);cy,cx=np.where(cart_mask>25.5);west_cart=np.c_[cy-tip[1],-(cx-tip[0])]*s
without_west_adult=np.unique(np.rint(np.concatenate([west_cart,west_gait,north,north_gait,ns['union']])/.2).astype(int),axis=0)*.2
def sweep(q,policy):
 result={'pose_count':len(poses),'minimum_obstacle_px':1e9,'minimum_flag_px':1e9,'obstacle_collision_count':0,'flag_collision_count':0,'first_collisions':[],'first_flag_collisions':[],'per_turn':{},'policy':policy}
 for j,z in enumerate(poses):
  pts=ns['south_envelope'] if policy in ['exact_south_straights','conditional_west_adult'] and np.linalg.norm(V[j]-[0,1])<1e-9 and z['turn']==0 else q
  if policy=='conditional_west_adult' and not(V[j,0]<-1e-9 or z['turn'] in [11,12]) and not(np.linalg.norm(V[j]-[0,1])<1e-9 and z['turn']==0):pts=without_west_adult
  xy=np.rint(P[j]+pts[:,0,None]*[V[j,1],-V[j,0]]+pts[:,1,None]*V[j]).astype(int)
  assert np.all((xy[:,0]>=0)&(xy[:,0]<1280)&(xy[:,1]>=0)&(xy[:,1]<720))
  distances=df[xy[:,1],xy[:,0]];f=fd[xy[:,1],xy[:,0]];m=float(distances.min());mf=float(f.min())
  if m<result['minimum_obstacle_px']:result['minimum_obstacle_px']=m;result['worst_obstacle']={'pose_index':j,'turn':z['turn'],'point':xy[int(distances.argmin())].tolist()}
  if mf<result['minimum_flag_px']:result['minimum_flag_px']=mf;result['worst_flag']={'pose_index':j,'turn':z['turn'],'point':xy[int(f.argmin())].tolist()}
  result['obstacle_collision_count']+=int(m==0);result['flag_collision_count']+=int(mf==0)
  if m==0 and len(result['first_collisions'])<20:result['first_collisions'].append(j)
  if mf==0 and len(result['first_flag_collisions'])<20:result['first_flag_collisions'].append(j)
  t=result['per_turn'].setdefault(str(z['turn']),{'poses':0,'minimum_obstacle_px':1e9,'minimum_flag_px':1e9,'collisions':0,'flag_collisions':0});t['poses']+=1;t['minimum_obstacle_px']=min(t['minimum_obstacle_px'],m);t['minimum_flag_px']=min(t['minimum_flag_px'],mf);t['collisions']+=int(m==0);t['flag_collisions']+=int(mf==0)
 return result
report={'candidate':str(C),'candidate_provenance_sha256':h(C/'provenance.json'),'photo_sha256':h(C/'k12.png'),'assembled_alpha_sha256':h(C/'assembled-source-alpha.png'),'actual_west_scale':s,'nozzle':tip.tolist(),'adult_translation_raw':[dx,0],'west_canonical_bounds':[west.min(axis=0).tolist(),west.max(axis=0).tolist()],'west_foot_contact_estimates_local':foot_local.tolist(),'west_gait_box':{'center':foot_local.mean(axis=0).tolist(),'width':8,'length':12},'north_source_alpha_sha256':h(N/'source-actor-alpha.png'),'north_gate_sha256':h(I/'review/west02-as-north-c1-independent-b.verdict.json'),'route_sha256':h(posespath),'geometry_builder_sha256':h(builder),'point_counts':{k:len(v) for k,v in parts.items()},'full_four_view_union':sweep(union,'exact_south_straights'),'west_alone_all_headings_diagnostic':sweep(np.r_[west,west_gait],'all_headings'),'api_calls':0,'active_changes':False,'limits':['Conservative projected photo/body/gait envelopes, not calibrated3D anatomy or a physical force simulation.','Retain original south photograph/envelope only on exactly-south straight poses, as in the independently approved route. Every turn uses the complete four-view union; preserve any contrary all-heading diagnostic.','Feet swing normally while walking; the swept8x12 box is geometric clearance, not a requirement that both feet remain planted.','Track/bar/body-size differences are explicit approximate monocular measurements and require actual photo review; no hidden clipping or independent actor shrinkage is permitted.']}
# Independently check local mask preservation and static k12 clearances.
photo=cv2.imread(str(C/'k12.png'));plate=cv2.imread(str(I/'design/anchor-candidates-a2-measured-route/plates/scene-k12.png'));alpha=cv2.imread(str(C/'alpha-k12.png'),0);shadow=cv2.imread(str(C/'shadow-k12.png'),0);delta=np.any(photo!=plate,2);mask=alpha>25.5
report['static_k12']={'outside_saved_alpha_shadow_changes':int((delta&~((alpha>0)|(shadow>0))).sum()),'changed_pixels':int(delta.sum()),'minimum_obstacle_px':float(df[mask].min()),'minimum_flag_px':float(fd[mask].min()),'obstacle_overlap_px':int((mask&(ns['ob']>0)).sum()),'flag_overlap_px':int((mask&(ns['flags']>0)).sum())}
cells=np.floor((P-[310,30])/44).astype(int)[:,::-1].tolist();seq=[]
for p in cells:
 if not seq or seq[-1]!=p:seq.append(p)
report['source41_cells_exact']=seq==ns['source']['route_zero_based'];report['turn_ids']=sorted(set(z['turn'] for z in poses if z['turn']))
if args.conditional_west_adult:
 report['conditional_west_adult_diagnostic']=sweep(union,'conditional_west_adult')
 report['conditional_policy_not_approved']={'retains_all_rigid_carts_and_gaits_every_turn':True,'west_adult_applies_to':'All westward headings and complete adjacent turns11/12. All other headings retain the previous E/N/S body union.','justification_status':'UNAPPROVED diagnostic. Opposite heading alone does not justify changing intrinsic shoulder width under an orthographic camera; actual bent stance/view/photo proportions and all in-between body postures require independent judgment.','full_all_view_union_3px_corn_requirement_met':report['full_four_view_union']['minimum_obstacle_px']>=3,'raw_buffer_units':'All margins are raw Euclidean pixel distances to occupied/canopy or physical flag masks, not distances after an inflated buffer.'}
assert h(C/'provenance.json')==args.provenance_sha,'Author modified candidate during read-only audit'
shutil.copy2(__file__,D/'build.py');report['audit_build_sha256']=h(D/'build.py');save(D/'geometry-recompute.json',report)
print(json.dumps({'out':str(D),'report_sha256':h(D/'geometry-recompute.json'),'static':report['static_k12'],'sweep':report['full_four_view_union']},indent=2))
