#!/usr/bin/env python3
"""Inactive north localization from actual west02 north-facing pixels; no calls/install."""
from pathlib import Path
import argparse,json,hashlib,shutil
import cv2,numpy as np
from run_omni_round10_codex import save
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
ap=argparse.ArgumentParser();ap.add_argument('--revision',default='c1');args=ap.parse_args()
I=Path('outputs/omni-photoreal/runs/codex-eval500-20261005/O-39/00001').resolve();D=I/'design'/('west02-as-north-'+args.revision);D.mkdir(exist_ok=False)
H,W=720,1280;rawp=I/'design/repairs/view-west-02.png';raw=cv2.imread(str(rawp)).astype(float)
receipt=I/'calls/repair-view-west-02/result.json';assert sha(rawp)==json.loads(receipt.read_text())['sha256']
S=.33;src=np.array([816.,450.]);a=np.zeros((H,W),np.float32)
polys={
 'front_applicator':[[815,449],[818,451],[819,458],[820,461],[821,464],[820,467],[819,477],[814,477],[814,466],[813,463],[815,460]],
 'hopper_and_chassis':[[807,477],[833,477],[835,481],[835,506],[831,509],[828,512],[815,512],[810,509],[806,506],[805,482]],
 'adult_body_head':[[809,536],[813,537],[816,540],[818,537],[821,536],[824,538],[825,542],[829,541],[831,537],[834,537],[836,543],[834,549],[831,553],[829,557],[825,560],[817,560],[813,557],[811,553],[808,549],[807,544]],
 'rear_leg_foot':[[813,554],[818,556],[817,562],[817,566],[815,568],[811,567],[810,564],[812,561]],
 'forward_leg_foot':[[810,534],[813,534],[814,537],[814,543],[812,546],[809,542],[808,538]]
}
for pts in polys.values():cv2.fillPoly(a,[np.array(pts,np.int32)],1)
# Exact separate tires, axle, handle rails, both hands/arms; no soil rectangle.
for center,axes in [((800,470),(5,10)),((831,470),(5,10)),((800,506),(5,12)),((835,506),(5,10))]:cv2.ellipse(a,center,axes,0,0,360,1,-1)
for p,q,w in [((800,469),(832,469),2),((809,508),(809,523),2),((831,508),(833,523),2),((809,523),(833,523),2),((809,523),(810,539),3),((833,523),(835,539),3)]:cv2.line(a,p,q,1,w)
# The open handle interior is genuinely background; feet remain below it.
cv2.fillPoly(a,[np.array([[812,513],[829,513],[830,521],[812,521]],np.int32)],0)
a=cv2.GaussianBlur(a,(0,0),.35);cv2.imwrite(str(D/'source-actor-alpha.png'),np.uint8(np.rint(a*255)))
source_mat=raw*a[:,:,None];source_view=raw.copy();source_view[a<.05]=[225,225,225]
cv2.imwrite(str(D/'source-physical-matte-native6x.png'),cv2.resize(np.uint8(source_view[443:574,787:850]),None,fx=6,fy=6,interpolation=cv2.INTER_NEAREST))
# Read-only reuse of the already reviewed obstacle/flag/old-envelope definitions.
geomdir=I/'review/east-measured-route-proposal-b-v2';geomscript=geomdir/'build.py'
assert sha(geomscript)=='f868bc0ee66c80caad63811ba7ea41e5d0f24fef9d8ac3d07ba91fbfa9247936'
ns={'__file__':str(geomscript)};exec(geomscript.read_text().split('def bez(')[0],ns)
df,fd,ob,flags=ns['df'],ns['fd'],ns['ob'],ns['flags']
posespath=geomdir/'measured-route-with-exact-anchors.json';poses=json.loads(posespath.read_text());alignment=json.loads((geomdir/'anchor-alignment-and-chalk-impact.json').read_text())
plates=I/'design/anchor-candidates-a2-measured-route/plates';records=[]
def cast(mask,dx,dy,opacity,sigma):return cv2.GaussianBlur(cv2.warpAffine(mask,np.float32([[1,0,dx],[0,1,dy]]),(W,H)),(0,0),sigma)*opacity
contacts={'wheels':[[800,470],[831,470],[800,506],[835,506]],'feet':[[812,538],[814,564]],'applicator':[[816,450]]}
for idx,prefix in [(15,41),(3,9),(5,13),(9,23)]:
 row=alignment['anchors'][idx];dst=np.array(row['nozzle']);assert row['heading']==[0.,-1.]
 basep=plates/f'scene-k{idx:02}.png';base=cv2.imread(str(basep));M=np.float32([[S,0,dst[0]-S*src[0]],[0,S,dst[1]-S*src[1]]])
 alpha=cv2.warpAffine(a,M,(W,H));prem=cv2.warpAffine(source_mat,M,(W,H));rgb=prem/np.maximum(alpha[:,:,None],1e-8)
 shadow=cast(alpha,-3,4,.23,1.1)
 adult=np.zeros_like(a)
 for name in ['adult_body_head','rear_leg_foot','forward_leg_foot']:cv2.fillPoly(adult,[np.array(polys[name],np.int32)],1)
 adult=cv2.warpAffine(cv2.GaussianBlur(adult,(0,0),.35),M,(W,H));shadow=np.maximum(shadow,cast(adult,-6,8,.20,1.3))
 contact=np.zeros_like(a)
 for group in contacts.values():
  for point in group:
   p=(np.array(point)-src)*S+dst;cv2.ellipse(contact,tuple(np.rint(p).astype(int)),(1,1),0,0,360,.24,-1)
 shadow=np.maximum(shadow,cv2.GaussianBlur(contact,(0,0),.65))
 photo=np.uint8(np.clip(np.rint(base*(1-shadow[:,:,None])*(1-alpha[:,:,None])+rgb*alpha[:,:,None]),0,255))
 allowed=(alpha>0)|(shadow>0);photo[~allowed]=base[~allowed]
 f=D/f'k{idx:02}.png';cv2.imwrite(str(f),photo);cv2.imwrite(str(D/f'alpha-k{idx:02}.png'),np.uint8(np.rint(alpha*255)));cv2.imwrite(str(D/f'shadow-k{idx:02}.png'),np.uint8(np.rint(shadow*255)))
 ys,xs=np.where(alpha>.1);mask=alpha>.1;delta=np.any(photo!=base,axis=2)
 coords=np.argwhere(mask);clear={'obstacle_min_px':float(df[mask].min()),'flag_min_px':float(fd[mask].min()),'obstacle_overlap_px':int((mask&(ob>0)).sum()),'flag_overlap_px':int((mask&(flags>0)).sum())}
 x0,x1=int(dst[0])-27,int(dst[0])+25;y0,y1=int(dst[1])-25,int(dst[1])+54
 cv2.imwrite(str(D/f'k{idx:02}-native8x.png'),cv2.resize(photo[y0:y1,x0:x1],None,fx=8,fy=8,interpolation=cv2.INTER_NEAREST))
 records.append({'anchor':idx,'source_prefix':prefix,'photo_sha256':sha(f),'plate':str(basep),'plate_sha256':sha(basep),'source_applicator':src.tolist(),'target_applicator':dst.tolist(),'M':M.tolist(),'bbox':[int(xs.min()),int(ys.min()),int(xs.max()),int(ys.max())],'body_clearance':clear,'changed_pixels':int(delta.sum()),'outside_allowed_changes':int((delta&~allowed).sum()),'alpha_sha256':sha(D/f'alpha-k{idx:02}.png'),'shadow_sha256':sha(D/f'shadow-k{idx:02}.png')})
save(D/'photo-records.json',records)
ys,xs=np.where(a>.1);north=np.c_[-(xs-src[0]),-(ys-src[1])]*S
# Observed alternate foot positions span~8.6px fore-aft. Use the existing8x12
# gait envelope centered between them, retaining the complete photographed feet.
yy,xx=np.mgrid[-6:6.001:.4,-4:4.001:.4];gait=np.c_[xx.ravel(),yy.ravel()]+[.99,-33.33]
newpoints=np.r_[north,gait];old=ns['union'];union=np.unique(np.rint(np.r_[old,newpoints]/.2).astype(int),axis=0)*.2
def sweep(points,policy):
 mino,minf=1e9,1e9;bad=[];fbad=[];perturn={};worst=None
 for j,z in enumerate(poses):
  d=np.array(z['heading']);p=np.array(z['nozzle']);q=points
  if policy=='preserve_exact_south_straights' and np.linalg.norm(d-[0,1])<1e-9 and z['turn']==0:q=ns['south_envelope']
  xy=np.rint(p+q[:,0,None]*[d[1],-d[0]]+q[:,1,None]*d).astype(int);dist=df[xy[:,1],xy[:,0]];fl=fd[xy[:,1],xy[:,0]];v=float(dist.min());vf=float(fl.min())
  if v<mino:mino=v;worst={'pose':j,'point':xy[int(dist.argmin())].tolist(),'turn':z['turn']}
  minf=min(minf,vf)
  if v==0:bad.append(j)
  if vf==0:fbad.append(j)
  t=str(z['turn']);r=perturn.setdefault(t,{'min_obstacle_px':1e9,'min_flag_px':1e9,'poses':0,'obstacle_bad':0,'flag_bad':0});r['min_obstacle_px']=min(r['min_obstacle_px'],v);r['min_flag_px']=min(r['min_flag_px'],vf);r['poses']+=1;r['obstacle_bad']+=int(v==0);r['flag_bad']+=int(vf==0)
 return {'policy':policy,'poses':len(poses),'min_obstacle_px':mino,'min_flag_px':minf,'obstacle_collision_count':len(bad),'flag_collision_count':len(fbad),'first_obstacle_indices':bad[:20],'first_flag_indices':fbad[:20],'worst':worst,'per_turn':perturn}
report={'new_north_and_long_gait_all_headings_diagnostic':sweep(newpoints,'all_headings'),'full_old_new_union_preserving_exact_south_straights':sweep(union,'preserve_exact_south_straights'),'north_body_points':len(north),'north_plus_gait_points':len(newpoints),'conservative_union_points':len(union),'source_nozzle':src.tolist(),'uniform_scale':S,'north_local_extents':{'minimum':north.min(axis=0).tolist(),'maximum':north.max(axis=0).tolist()},'gait_box_local':{'center':[.99,-33.33],'width':8,'length':12},'source_route_sha256':sha(posespath),'geometry_build_sha256':sha(geomscript),'limits':['Raster photographic visibility envelopes, not3D anatomy/contact reconstruction. Actual south original shape remains on exact south straights; full conservative old+north union is used throughout every turn.','No updated route or geometric model is silently introduced. A collision remains a failure requiring explicit resolution.','The raw west02 is directionally wrong as west and is not an accepted photo. Proposed reuse is NORTH pixels only.']}
save(D/'route-sweep.json',report);shutil.copy2(__file__,D/'build.py')
save(D/'provenance.json',{'item':'O-39/00001','author':'/root/pilot_frame_review_c','status':'Inactive actual north localization proof awaiting independent review','method':'reviewed_offline_composite_candidate','role_amendment':'Failed requested WEST donor02 actually depicts NORTH. Preserve raw west failure; propose using its complete unrotated north-facing photographed actor/cart only. No new paid image.','raw':str(rawp),'raw_sha256':sha(rawp),'receipt_sha256':sha(receipt),'first_sha256':sha(I/'design/natural_first.png'),'plan_sha256':sha(I/'plan.json'),'source_alpha_sha256':sha(D/'source-actor-alpha.png'),'source_contours':polys,'contact_points':contacts,'normalization':{'uniform_scale':S,'rotation_degrees':0,'anisotropic_stretch':False,'source_applicator':src.tolist()},'photo_records_sha256':sha(D/'photo-records.json'),'route_sweep_sha256':sha(D/'route-sweep.json'),'build_sha256':sha(D/'build.py'),'api_calls':0,'active_changes':False,'approved_for_reuse':False,'limits':['Entire adult including the long rear foot is retained. Open handle interior is excluded as background, not painted over.','No raw source soil/corn rectangle or raw cast shadow is transferred; fixed-world cast/contact shadows are reconstructed with the previously used approximate recipe.','Native mattes, toe/heel completeness, hardware scale, material/light and actual nozzle contact still require independent review.']})
print(json.dumps({'out':str(D),'photos':records,'sweep':report['full_old_new_union_preserving_exact_south_straights']},indent=2))
