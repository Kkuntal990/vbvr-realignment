#!/usr/bin/env python3
"""Package raw endpoint02 and exact reviewed reference/alpha localization; no API or active writes."""
import argparse,hashlib,json,shutil
from pathlib import Path
import cv2,numpy as np
from run_omni_round10_codex import save
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--item',type=Path,required=True);ap.add_argument('--revision',default='c1');args=ap.parse_args();item=args.item.resolve()
    proposed=item/'review/endpoint-refinement-02-proposed-c2';proposal=json.loads((proposed/'review-request.json').read_text());gate=json.loads((proposed/'independent-plan.verdict.json').read_text());assert gate.get('approve',gate.get('accept',False)) is True
    jobs=json.loads((proposed/'repair-image-jobs.json').read_text());assert len(jobs)==1 and len(jobs[0]['refs'])==1
    base=Path(jobs[0]['refs'][0]);assert sha(base)==jobs[0]['ref_sha256'][str(base)]
    alpha_path=proposed/'refinement-alpha.png';assert sha(alpha_path)==proposal['refinement_alpha_sha256']
    raw=item/'design/repairs/endpoint-02.png';receipt=item/'calls/repair-endpoint-02/result.json';assert sha(raw)==json.loads(receipt.read_text())['sha256']
    first=item/'design/natural_first.png';out=item/'design'/('refined-endpoint-candidate-'+args.revision);out.mkdir(exist_ok=False)
    b=cv2.imread(str(base));r=cv2.imread(str(raw));a=cv2.imread(str(alpha_path),0).astype(float)/255;assert b.shape==r.shape==(720,1280,3)
    candidate=np.uint8(np.clip(np.rint(b*(1-a[:,:,None])+r*a[:,:,None]),0,255));candidate[a==0]=b[a==0]
    shutil.copy2(first,out/'k00.png');cv2.imwrite(str(out/'k01.png'),candidate);shutil.copy2(alpha_path,out/'reviewed-alpha.png')
    cv2.imwrite(str(out/'raw-vs-localized.jpg'),np.concatenate([r,candidate],axis=1),[cv2.IMWRITE_JPEG_QUALITY,95])
    for name,box in {'central':(545,215,725,550),'red':(210,390,585,675),'blue':(695,425,1135,710)}.items():
        x0,y0,x1,y1=box;cv2.imwrite(str(out/(name+'-native2x.png')),cv2.resize(candidate[y0:y1,x0:x1],None,fx=2,fy=2,interpolation=cv2.INTER_NEAREST))
    spec=json.loads((item/'anchor-plan.json').read_text());info=json.loads((item/'input.json').read_text());steps={'frames':['k00.png','k01.png'],'steps':spec['steps'],'actor':spec['actor'],'join_fade_s':0,'preserve_theme':True,'composition':'One governed single-reference material refinement localized onto the reviewed settled endpoint reference with the exact independently reviewed alpha; unchanged upright initial photograph.'};save(out/'steps.json',steps)
    delta=np.any(candidate!=b,axis=2);a3=cv2.imread(str(base.parent/'A3-protected-visible-mask.png'),0)>0;props=cv2.imread(str(base.parent/'peripheral-props-protected-mask.png'),0)>0
    diagnostics={'changed_pixels_vs_settled_reference':int(delta.sum()),'changes_outside_reviewed_alpha':int((delta&(a==0)).sum()),'original_visible_A3_pixels_changed':int((delta&a3).sum()),'peripheral_props_pixels_changed':int((delta&props).sum()),'raw_changes_outside_reviewed_alpha':int((np.any(r!=b,axis=2)&(a==0)).sum())}
    shutil.copy2(__file__,out/'build.py');provenance={'item':info['item'],'stage':'Actual raw and localized endpoint02 awaiting full independent review','author':'/root/pilot_frame_review_c','api_calls':0,'raw_endpoint':str(raw),'raw_endpoint_sha256':sha(raw),'receipt_sha256':sha(receipt),'settled_reference':str(base),'settled_reference_sha256':sha(base),'reviewed_alpha_sha256':sha(alpha_path),'proposal_request_sha256':sha(proposed/'review-request.json'),'proposal_gate_sha256':sha(proposed/'independent-plan.verdict.json'),'first_photo_sha256':sha(first),'source_sha256':info['source_sha256'],'active_plan_sha256':sha(item/'plan.json'),'active_anchor_plan_sha256':sha(item/'anchor-plan.json'),'candidate_frames_sha256':{f:sha(out/f) for f in ['k00.png','k01.png']},'steps_sha256':sha(out/'steps.json'),'build_sha256':sha(out/'build.py'),'diagnostics':diagnostics,'approved_for_omni':False,'limits':['Review actual new case/support appearance and every alpha boundary; localization does not itself establish count or physical correctness.','Raw output is preserved unchanged; outside-alpha raw changes are discarded exactly according to the approved proposal.']};save(out/'provenance.json',provenance)
    request={'item':info['item'],'stage':'actual_refined_endpoint_and_full_motion_packet','source':info['source'],'source_sha256':info['source_sha256'],'first_photo':str(first),'first_photo_sha256':sha(first),'raw_endpoint':str(raw),'raw_endpoint_sha256':sha(raw),'plan':str(item/'plan.json'),'plan_sha256':sha(item/'plan.json'),'anchor_plan':str(item/'anchor-plan.json'),'anchor_plan_sha256':sha(item/'anchor-plan.json'),'frames':[str(out/f) for f in ['k00.png','k01.png']],'frame_sha256':provenance['candidate_frames_sha256'],'steps':str(out/'steps.json'),'steps_sha256':sha(out/'steps.json'),'provenance':str(out/'provenance.json'),'provenance_sha256':sha(out/'provenance.json'),'review_checks':spec['review_checks']+['Inspect raw and exact localized endpoint natively, including mask-boundary continuity and any newly expanded shadows.','Score actual first/end/support/reflection/background quality; exact endpoint must pass before video generation.'],'verdict_path':str(item/'review'/('refined-endpoint-'+args.revision+'-full.verdict.json'))};save(item/'review'/('refined-endpoint-'+args.revision+'-full.request.json'),request)
    print(json.dumps({'output':str(out),'endpoint_sha256':sha(out/'k01.png'),'diagnostics':diagnostics}))
if __name__=='__main__':main()
