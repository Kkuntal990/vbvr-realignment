#!/usr/bin/env python3
"""Bounded offline endpoint02 phone-material matte repair, preserving supported source shadows."""
import argparse,hashlib,json,shutil
from pathlib import Path
import cv2,numpy as np
from scipy.spatial.transform import Rotation
from run_omni_round10_codex import save
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--item',type=Path,required=True);ap.add_argument('--revision',default='c2');args=ap.parse_args();item=args.item.resolve();out=item/'design'/('refined-endpoint-candidate-'+args.revision);out.mkdir(exist_ok=False)
    refp=item/'design/photographic-endpoint-repair-c3/derived-endpoint.png';bgp=item/'design/photographic-endpoint-repair-c4/supported-background-before-fallen-phones.png';rawp=item/'design/repairs/endpoint-02.png';firstp=item/'design/natural_first.png';proposal=item/'review/endpoint-refinement-02-proposed-c2'
    ref=cv2.imread(str(refp));bg=cv2.imread(str(bgp));raw=cv2.imread(str(rawp));assert ref.shape==bg.shape==raw.shape==(720,1280,3)
    reportp=item/'review/rounded-endpoint-support-c1/settle_original_endpoint.json';poses=json.loads(reportp.read_text())['final'];layoutp=item/'review/a2-closer-full-preflight-c-v3/full-layout-contact-report.json';layout=json.loads(layoutp.read_text());W=.075;H=layout['phone_height_over_width']*W;T=.08*W;M=np.column_stack((layout['camera_ground_projection'],layout['height_projection']))/W;origin=np.asarray(layout['camera_origin_px']);corners=np.asarray([[x*W/2,y*T/2,z*H/2] for x in [-1,1] for y in [-1,1] for z in [-1,1]])
    oldbody=np.zeros((720,1280),np.uint8)
    for name,row in poses.items():
        if name=='A3':continue
        points=origin+(corners@Rotation.from_quat(row['quaternion_xyzw']).as_matrix().T+row['position_m'])@M.T;cv2.fillConvexPoly(oldbody,cv2.convexHull(np.rint(points).astype(np.int32)),255)
    roi=cv2.dilate(oldbody,np.ones((17,17),np.uint8))>0
    inner=cv2.erode(oldbody,np.ones((9,9),np.uint8))>0
    b,g,r=[raw[:,:,i].astype(float) for i in range(3)]
    wood=(r>g+14)&(g>b+17)&(r-g<78)
    likely_case=((abs(r-g)<25)&(abs(g-b)<30))|(b>r+9)|((g>r+7)&(g>b+4))|((r>g+70)&(r>b+70))
    seeds=np.zeros((720,1280),np.uint8);seeds[roi]=cv2.GC_PR_BGD;seeds[oldbody>0]=cv2.GC_PR_FGD;seeds[roi&likely_case]=cv2.GC_PR_FGD;seeds[inner]=cv2.GC_FGD;seeds[roi&wood&(oldbody==0)]=cv2.GC_BGD
    protect=cv2.imread(str(refp.parent/'A3-protected-visible-mask.png'),0)>0;props=cv2.imread(str(refp.parent/'peripheral-props-protected-mask.png'),0)>0;seeds[protect|props]=cv2.GC_BGD
    cv2.grabCut(raw,seeds,None,np.zeros((1,65)),np.zeros((1,65)),4,cv2.GC_INIT_WITH_MASK)
    body=np.uint8(((seeds==cv2.GC_FGD)|(seeds==cv2.GC_PR_FGD))&roi)*255
    # Keep photographed rounded external boundaries; fill internal glass/port holes, never a bounding rectangle.
    cc,_=cv2.findContours(body,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE);matte=np.zeros_like(body)
    for contour in cc:
        if cv2.contourArea(contour)>80:cv2.drawContours(matte,[contour],-1,255,-1)
    # Native-reviewed full external case contours retain light rims that a chroma
    # classifier confuses with warm wood. These are source photographic cutouts.
    contours={
      'central_three':[[587,240],[589,236],[594,233],[686,231],[692,233],[695,237],[712,342],[712,348],[708,352],[702,355],[709,423],[709,430],[705,436],[701,439],[714,519],[713,527],[708,533],[703,535],[608,538],[601,535],[597,531],[592,474],[588,449],[585,441],[585,423],[586,418],[584,365],[582,350],[582,330],[584,323],[588,319],[585,256],[585,245]],
      'red_A1':[[331,477],[333,472],[339,467],[551,449],[559,450],[563,454],[578,494],[579,500],[577,508],[570,512],[357,526],[349,523],[343,517],[334,486]],
      'red_A2':[[326,591],[329,585],[332,581],[335,577],[350,569],[375,554],[400,540],[425,527],[450,513],[489,509],[500,515],[548,538],[555,542],[557,547],[554,555],[551,558],[420,632],[410,636],[403,635],[332,608],[328,601]],
      'blue_B1':[[703,477],[707,454],[714,448],[722,445],[939,457],[946,461],[947,470],[939,518],[936,525],[931,529],[925,530],[711,518],[706,515]],
      'blue_B2':[[798,548],[801,543],[807,540],[886,520],[895,519],[902,524],[997,623],[1001,630],[1000,640],[996,648],[986,653],[913,669],[903,671],[896,669],[799,558]],
      'blue_B3':[[931,563],[936,558],[940,555],[945,554],[950,553],[955,554],[965,558],[1000,575],[1040,595],[1080,615],[1115,633],[1119,640],[1119,650],[1115,659],[1074,686],[1064,692],[1054,693],[1000,670],[957,650],[889,608],[885,600],[889,592]]
    }
    hi=np.zeros((2880,5120),np.uint8)
    for points in contours.values():cv2.fillPoly(hi,[np.rint(np.asarray(points)*4).astype(np.int32)],255)
    matte=cv2.resize(hi,(1280,720),interpolation=cv2.INTER_AREA)
    matte[protect|props]=0;alpha=cv2.GaussianBlur(matte.astype(float)/255,(3,3),.35)
    permitted=cv2.imread(str(proposal/'refinement-alpha.png'),0)>0
    alpha[~permitted|protect|props]=0
    cleanup=cv2.dilate(oldbody,np.ones((5,5),np.uint8))>0;cleanup&=permitted&~protect&~props
    clean=ref.copy();clean[cleanup]=bg[cleanup]
    final=np.uint8(np.clip(np.rint(clean*(1-alpha[:,:,None])+raw*alpha[:,:,None]),0,255));final[~permitted|protect|props]=ref[~permitted|protect|props]
    shutil.copy2(firstp,out/'k00.png');cv2.imwrite(str(out/'k01.png'),final);cv2.imwrite(str(out/'raw-phone-body-alpha.png'),np.uint8(np.rint(alpha*255)));cv2.imwrite(str(out/'old-body-cleanup-mask.png'),np.uint8(cleanup)*255)
    for name,box in {'central':(545,215,730,550),'red':(210,390,585,675),'blue':(695,425,1135,710)}.items():
        x0,y0,x1,y1=box;cv2.imwrite(str(out/(name+'-native3x.png')),cv2.resize(final[y0:y1,x0:x1],None,fx=3,fy=3,interpolation=cv2.INTER_NEAREST))
    shutil.copy2(item/'design/refined-endpoint-candidate-c1/steps.json',out/'steps.json');shutil.copy2(__file__,out/'build.py')
    delta=np.any(final!=ref,axis=2);provenance={'item':'O-23/00002','stage':'Offline material-only recomposite awaiting actual full-frame gate','author':'/root/pilot_frame_review_c','api_calls':0,'source_sha256':json.loads((item/'input.json').read_text())['source_sha256'],'reference_sha256':sha(refp),'raw_sha256':sha(rawp),'supported_background_sha256':sha(bgp),'supported_background_builder_sha256':sha(bgp.parent/'build.py'),'rounded_poses_sha256':sha(reportp),'raw_body_alpha_sha256':sha(out/'raw-phone-body-alpha.png'),'cleanup_mask_sha256':sha(out/'old-body-cleanup-mask.png'),'reviewed_outer_mask_sha256':sha(proposal/'refinement-alpha.png'),'build_sha256':sha(out/'build.py'),'frame_sha256':{f:sha(out/f) for f in ['k00.png','k01.png']},'steps_sha256':sha(out/'steps.json'),'manual_native_case_contours':contours,'changed_pixels':int(delta.sum()),'outside_permitted_changes':int((delta&~permitted).sum()),'A3_changes':int((delta&protect).sum()),'prop_changes':int((delta&props).sum()),'method':'Exact photographed raw endpoint02 phone bodies and within-body inter-phone shadows are bounded by actual native case-contour mattes; old case fringe is replaced with the identical source-wood supported scene; original reference cast/contact light remains on tabletop. No broad raw shadow or raw global illumination transferred.','limits':['The actual segmented case contour and every original/new silhouette junction require native review.','The supported tabletop shadows remain a photographic approximation from source wood and measured fixed-world light, not a calibrated optical renderer.','No raw receipt, first photo, plan, job, budget or installed steps are changed.']};save(out/'provenance.json',provenance)
    request=json.loads((item/'review/refined-endpoint-c1-full.request.json').read_text());request.update({'stage':'actual_refined_endpoint_offline_shadow_repair_full_packet','frames':[str(out/f) for f in ['k00.png','k01.png']],'frame_sha256':provenance['frame_sha256'],'steps':str(out/'steps.json'),'steps_sha256':sha(out/'steps.json'),'provenance':str(out/'provenance.json'),'provenance_sha256':sha(out/'provenance.json'),'verdict_path':str(item/'review'/('refined-endpoint-'+args.revision+'-full.verdict.json'))});save(item/'review'/('refined-endpoint-'+args.revision+'-full.request.json'),request);print(json.dumps({'out':str(out),'sha256':sha(out/'k01.png'),'outside_mask':provenance['outside_permitted_changes']}))
if __name__=='__main__':main()
