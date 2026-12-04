#!/usr/bin/env python3
"""Stage one single-reference material refinement. No API, queue or active mutation."""
import argparse,copy,hashlib,json,shutil
from pathlib import Path
import cv2,numpy as np
from scipy.spatial.transform import Rotation
from run_omni_round10_codex import save

PROMPT="""Refine the attached final-state workbench photograph locally into a completely natural photograph. All NINE original phones are already correctly fallen and supported in this reference. Keep the exact camera, crop, original phone count, case colors, individual dimensions, positions, yaw, shallow resting angles, overlaps and detailed background. Improve photographic surface quality only; do not arrange the phones again.

Count exactly ONE green and ONE gray in the central run, THREE red phones on the left and FOUR blue phones on the right. All nine show their front screens facing upward. None stands. The green's forward end rests over the gray; the gray and three red phones rest on the wood in their shown separate positions. The blue nearest the gray lies flat, and the three farther blue phones form the shown shallow supported overlaps toward the lower right. Every original phone remains separate and countable. Add, remove, duplicate, merge, recolor or move none. Keep the first red phone's slightly narrower original proportions. Keep every phone within the actual diagonal tabletop edge, with the same existing clearance and no overhang.

Make the thin cases continuous molded photographic shells with naturally rounded corners, fine surface detail, plausible thickness and clean side/cap joins. Remove the current pasted or jagged edge appearance while preserving each exact footprint. All nine upward faces are ordinary dark inactive glass, with subtle coherent reflections of the same bright upper-left window appropriate to these nearly horizontal screens. Preserve real small speaker/front-camera details and colored rims. Remove the artificial broad pale bands around some donor glass edges, but do not paint a new hard stripe, featureless vector fill or illuminated user interface. Rear camera clusters and paper labels remain physically attached underneath the fallen phones; no rear-camera or paper label appears on an upward front screen, and no new writing is added.

Retain the existing support poses and distinct case boundaries. Preserve tight natural contact shadows where the green rests on gray and where the far blue phones overlap; keep low tabletop shadows consistent with the fixed upper-left sunlight and the shallow height of fallen phones. No hovering, intersecting, bending or fused bodies and no tall upright-object shadow. Keep all unoccupied photographed wood grain and scratches, the window and desk edge, coffee cup, pencils, notebook, eraser and shavings unchanged. No hand or person. Return the same1280x720 photograph without graphics, captions, borders or additional objects."""

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--item',type=Path,required=True);ap.add_argument('--revision',default='c1');args=ap.parse_args();item=args.item.resolve()
    out=item/'review'/('endpoint-refinement-02-proposed-'+args.revision);out.mkdir(exist_ok=False)
    candidate=item/'design/photographic-endpoint-repair-c1';reference=candidate/'derived-endpoint.png';first=item/'design/natural_first.png'
    geom=item/'review/rounded-endpoint-support-c1';layout_path=item/'review/c3-geometry-preflight-c/compact-layout-contact-report.json'
    layout=json.loads(layout_path.read_text());poses=json.loads((geom/'single_start_push_from_initial.json').read_text())['final'];info=json.loads((item/'input.json').read_text());plan=json.loads((item/'plan.json').read_text());dimension_factors=json.loads((geom/'report.json').read_text())['per_phone_relative_width_height']
    shutil.copy2(item/'plan.json',out/'plan.json')
    spec=copy.deepcopy(json.loads((item/'anchor-plan.json').read_text()))
    spec['anchors'][0].update({'method':'edit','ops':[],'edit_prompt':PROMPT,'state':'Exactly nine original phones fallen with supported upward dark screens, original per-phone dimensions retained and rear labels underneath, complete natural case/glass material.'})
    spec['reference_refinement']={'reference':str(reference),'sha256':sha(reference),'method':'one governed repair image job with a single already-correct final-state reference; do not invoke ordinary first-photo anchor edit','postprocess':'Localize returned pixels onto this same reference with the reviewed refinement alpha, not onto the initial upright photograph.'}
    spec['review_checks']=[
        'Exactly nine persistent original phones, all fallen (1green,1gray,3red,4blue); slightly narrower original A1 retained.',
        'The single complete final-state reference fixes pose/count/identity; this job changes only photographic material and local contact appearance.',
        'Rounded-shell support with actual per-phone dimensions, initial eight-contact cascade, table and prop margins have separate bound offline evidence; generated photos still need actual inspection.',
        'Case edges are continuous natural shells; no square extrusion, pasted cap, rubbery body, planar vector-like screen or incompatible reflections.',
        'All intended final table/phone contacts remain, with visible separation of touching bodies and no hovering or interpenetration.',
        'All nine camera backs and physical paper labels stay underneath, no standing source remnant; peripheral props and background preserved by localized composition.',
        'Inspect both complete raw returned image and localized candidate before any endpoint or exact start/end/steps approval.',
        'Original initial photograph and six-second single-trigger cascade prompt remain unchanged; zero Omni calls are authorized by this image-job gate.'
    ];save(out/'anchor-plan.json',spec)
    jobs=[{'name':'repair-endpoint-02','refs':[str(reference)],'ref_sha256':{str(reference):sha(reference)},'prompt':PROMPT,'output':'design/repairs/endpoint-02.png'}];save(out/'repair-image-jobs.json',jobs)
    # Bound any model material edit to the nine fallen phones and their nearby existing contacts.
    W=.075;H=layout['phone_height_over_width']*W;T=layout['phone_thickness_over_width']*W;M=np.column_stack((layout['camera_ground_projection'],layout['height_projection']))/W;origin=np.asarray(layout['camera_origin_px'])
    corners=np.asarray([[x*W/2,y*T/2,z*H/2] for x in [-1,1] for y in [-1,1] for z in [-1,1]])
    mask=np.zeros((720,1280),np.uint8)
    for name,row in poses.items():
        sw,sh=dimension_factors[name];world=(corners*[sw,1,sh])@Rotation.from_quat(row['quaternion_xyzw']).as_matrix().T+row['position_m'];px=origin+world@M.T;cv2.fillConvexPoly(mask,cv2.convexHull(np.rint(px).astype(np.int32)),255)
    mask=cv2.dilate(mask,np.ones((21,21),np.uint8));alpha=cv2.GaussianBlur(mask.astype(float)/255,(13,13),2)
    protected_props=cv2.imread(str(candidate/'peripheral-props-protected-mask.png'),0)>0
    alpha[protected_props]=0;alphabyte=np.uint8(np.rint(alpha*255));cv2.imwrite(str(out/'refinement-alpha.png'),alphabyte)
    ys,xs=np.where(alphabyte>0);spec['anchors'][0]['patch_boxes']=[[int(xs.min()),int(ys.min()),int(xs.max()+1),int(ys.max()+1)]];save(out/'anchor-plan.json',spec)
    (out/'endpoint-edit-prompt.md').write_text(PROMPT+'\n');shutil.copy2(__file__,out/'build.py')
    evidence=[geom/'report.json',geom/'margin-audit.json',geom/'settle_original_endpoint.json',geom/'single_start_push_from_initial.json',candidate/'provenance.json',candidate/'build.py',item/'review/generated-endpoint-c1-full.verdict.json',item/'calls/repair-endpoint-01/result.json']
    record={'stage':'Inactive proposal; one endpoint material refinement only','api_calls':0,'author':'/root/pilot_frame_review_c','item':info['item'],'source_sha256':info['source_sha256'],
        'current_plan_sha256':sha(item/'plan.json'),'proposed_plan_sha256':sha(out/'plan.json'),'first_photo_sha256':sha(first),'historical_first_photo_prompt_unchanged':True,
        'reference':str(reference),'reference_sha256':sha(reference),'composition_provenance_sha256':sha(candidate/'provenance.json'),'anchor_plan_sha256':sha(out/'anchor-plan.json'),'repair_jobs_sha256':sha(out/'repair-image-jobs.json'),
        'refinement_alpha_sha256':sha(out/'refinement-alpha.png'),'bound_evidence_sha256':{str(p):sha(p) for p in evidence},'build_sha256':sha(out/'build.py'),
        'endpoint_budget':{'maximum':5,'used':1,'this_candidate':2,'remaining_before_this_job':4,'previous_calls_not_reset':True},'omni_revision_budget':{'maximum':3,'used':0},
        'reference_limit':'Correct all-nine count and support construction with same-item photographic donor pixels, original per-phone dimensions and rounded-body full cascade. Green/gray fronts are inferred from available complete blue front material with original case color normalization because those exact hidden fronts were unavailable. Material seams and flat glass remain below endpoint acceptance; this is a refinement reference, not an accepted final photograph.',
        'installation_contract':['Root independently gates the exact single reference, proposed plan, anchor plan, job and localization mask before scheduling.','Use the governed repair_image_job under the existing campaign claim. Preserve endpoint01 and all first-photo receipts, failures, geometry and free offline revisions.','Keep needs-attention stop after this one image response. No ordinary anchor generation, automatic next endpoint or Omni follows.','Raw candidate02 is immutable. Compose its reviewed local refinement onto the exact c1 all-nine endpoint reference with the reviewed alpha, preserving all outside pixels, actual tabletop edge and original peripheral props.','The raw and localized endpoint, unchanged initial frame and unchanged six-second prompt must pass independent actual full-packet review before Omni.']};save(out/'provenance.json',record)
    request={'item':info['item'],'stage':'proposed_endpoint_refinement_plan_and_image_job','approve_scope':'One governed endpoint candidate02 only; no actual endpoint or Omni approval','source_sha256':info['source_sha256'],'first_photo':str(first),'first_photo_sha256':sha(first),
        'proposed_plan':str(out/'plan.json'),'proposed_plan_sha256':sha(out/'plan.json'),'anchor_plan':str(out/'anchor-plan.json'),'anchor_plan_sha256':sha(out/'anchor-plan.json'),'repair_jobs':str(out/'repair-image-jobs.json'),'repair_jobs_sha256':sha(out/'repair-image-jobs.json'),
        'provenance':str(out/'provenance.json'),'provenance_sha256':sha(out/'provenance.json'),'reference_sha256':jobs[0]['ref_sha256'],'refinement_alpha':str(out/'refinement-alpha.png'),'refinement_alpha_sha256':sha(out/'refinement-alpha.png'),'bound_evidence_sha256':record['bound_evidence_sha256'],'review_checks':spec['review_checks'],'verdict_path':str(out/'independent-plan.verdict.json')};save(out/'review-request.json',request)
    print(out)

if __name__=='__main__':main()
