"""Verify sequence readability scaling preserves disjoint candidates and answers."""
import json
from pathlib import Path
import numpy as np
root=Path('outputs/selected-renders-20260921');checks=[];factor=2.0
for f in ['G-131','G-134','G-135']:
 for s in range(5):
  p=json.load(open(root/'input'/f/f'{s:05d}'/'input.json'));rects=[];centers=[]
  for o in p['objects']:
   c=np.array(o['center']);x,y,w,h=o['bbox'];q=np.array([[x,y],[x+w,y+h]]);q=c+(q-c)*factor;rects.append(q);centers.append(c)
  overlap=[];gaps=[]
  for i,r in enumerate(rects):
   for j,q in enumerate(rects[i+1:],i+1):
    sep=np.maximum(r[0]-q[1],q[0]-r[1]);gap=float(np.linalg.norm(np.maximum(sep,0)));gaps.append(gap)
    if (sep<0).all():overlap.append([i,j])
  ann_hits=[];ann_clearances=[]
  for contour in p['annotation'][-1]:
   a=np.array(contour);ac=(a.min(0)+a.max(0))/2;ti=min(range(len(centers)),key=lambda j:np.linalg.norm(centers[j]-ac));c=centers[ti];a=c+(a-c)*factor;r=np.array([a.min(0),a.max(0)])
   for j,q in enumerate(rects):
    if j==ti:continue
    sep=np.maximum(r[0]-q[1],q[0]-r[1]);gap=float(np.linalg.norm(np.maximum(sep,0)));ann_clearances.append(gap)
    if (sep<0).all():ann_hits.append(j)
  assert not overlap and not ann_hits,(f,s,overlap,ann_hits)
  checks.append({'family':f,'sample':f'{s:05d}','products':len(rects),'product_overlaps':overlap,'annotation_intersections_with_other_products':ann_hits,'minimum_product_clearance_reference_px':round(min(gaps),2),'minimum_answer_clearance_reference_px':round(min(ann_clearances),2),'all_product_bounds_within_reference_frame':all((r[0]>=0).all() and (r[1]<=1024).all() for r in rects)})
assert all(c['all_product_bounds_within_reference_frame'] for c in checks)
out={'uniform_scale':factor,'cases_passed':len(checks),'method':'Conservative axis-aligned envelope checks after actual implemented center-based uniform scaling. Answer enclosure of its own target is intentional; every other product envelope must remain disjoint.','checks':checks}
(root/'sequence-scale-a-audit.json').write_text(json.dumps(out,indent=2));print(json.dumps({'passed':len(checks),'min_product_gap':min(c['minimum_product_clearance_reference_px'] for c in checks),'min_answer_otherproduct_gap':min(c['minimum_answer_clearance_reference_px'] for c in checks)}))
