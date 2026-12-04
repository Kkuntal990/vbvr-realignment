#!/usr/bin/env python3
"""Stage one single-reference material refinement. No API, queue or active mutation."""
import argparse,copy,hashlib,json,shutil
from pathlib import Path
import cv2,numpy as np
from scipy.spatial.transform import Rotation
from run_omni_round10_codex import save

PROMPT="""Refine the attached completed workbench photograph locally so the eight fallen cellphones have fully natural photographed case edges, glass and physical contact shadows. This image is the sole reference and already has the correct final state. Keep its exact camera, crop, object count, case colors, dimensions, phone positions, orientations, overlaps and detailed wooden background. Do not redesign or rearrange the scene.

There are exactly NINE phones: the one green phone at the rear of the central run; TWO distinct gray phones in front of it; TWO fallen red phones on the left; ONE unchanged upright red phone at far lower left; and THREE fallen blue phones on the right. Eight fronts face upward and the isolated red phone alone stands with its original rear cameras visible. Preserve each separate body. The central run contains three phones, never two. The right branch contains three phones, never two. Add, remove, duplicate, merge, recolor or move none of them. Add no writing or phone labels.

Repair the visible compositing artifacts only: make each rigid thin case a continuous molded shell with naturally rounded corners and fine photographed surface detail. Clean the hard squared or stepped cap-to-side junctions, especially at the near end of the bottom gray phone, while keeping the same footprint and thickness. All eight upward faces are dark inactive glass enclosed by their original colored rims. Give the glass subtle coherent reflections of the same warm window environment, appropriate to these nearly horizontal front faces; no illuminated UI, rear camera pasted onto a screen, strong painted reflection stripe or featureless vector-like fill.

Keep the already supported contact arrangement. The green overlaps the first gray; that gray overlaps the second gray. The second gray has its rear edge on the table and its right edge supported by the adjacent horizontal blue phone. The upper red rests partly on the lower red. The diagonal middle blue rests partly on the lower-right blue. Preserve the exact separate case boundaries and realistic tight shadows at these contacts. Resting bodies must not hover, sink, bend, fuse or intersect. The isolated standing red phone remains exactly in place, with its original camera cluster, body, clear stopping gap and shadow unchanged.

Preserve both cups and saucers, pencils, notebook, ruler, wood shavings, all original background detail and the existing warm illumination. Do not change the wood outside the tiny areas needed to make an existing phone contact shadow natural. No hand or person. Return the same1280x720 photographic frame, with no border, diagram, caption or added object."""

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--item',type=Path,required=True);ap.add_argument('--revision',default='c1');args=ap.parse_args();item=args.item.resolve()
    out=item/'review'/('endpoint-refinement-02-proposed-'+args.revision);out.mkdir(exist_ok=False)
    candidate=item/'design/photographic-endpoint-repair-c3';reference=candidate/'derived-endpoint.png';first=item/'design/natural_first.png'
    geom=item/'review/rounded-endpoint-support-c1';layout_path=item/'review/a2-closer-full-preflight-c-v3/full-layout-contact-report.json'
    layout=json.loads(layout_path.read_text());poses=json.loads((geom/'settle_original_endpoint.json').read_text())['final'];info=json.loads((item/'input.json').read_text());plan=json.loads((item/'plan.json').read_text())
    shutil.copy2(item/'plan.json',out/'plan.json')
    spec=copy.deepcopy(json.loads((item/'anchor-plan.json').read_text()))
    spec['anchors'][0].update({'method':'edit','ops':[],'edit_prompt':PROMPT,'patch_boxes':[[312,215,1129,703]],'state':'Exactly eight original phones fallen with supported upward dark screens and original isolated red A3 upright, complete natural case/glass material.'})
    spec['reference_refinement']={'reference':str(reference),'sha256':sha(reference),'method':'one governed repair image job with a single already-correct final-state reference; do not invoke ordinary first-photo anchor edit','postprocess':'Localize returned pixels onto this same reference with the reviewed refinement alpha, not onto the initial upright photograph.'}
    spec['review_checks']=[
        'Exactly nine persistent original phones: eight fallen (1green,2gray,2red,3blue) and isolated original red A3 upright.',
        'The single complete final-state reference fixes pose/count/identity; this job changes only photographic material and local contact appearance.',
        'Rounded-shell support, initial seven-contact cascade, table and prop margins have separate bound offline evidence; generated photos still need actual inspection.',
        'Case edges are continuous natural shells; no square extrusion, pasted cap, rubbery body, planar vector-like screen or incompatible reflections.',
        'All intended final table/phone contacts remain, with visible separation of touching bodies and no hovering or interpenetration.',
        'Standing A3, its shadow, peripheral props and detailed original background remain exactly preserved by localized composition.',
        'Inspect both complete raw returned image and localized candidate before any endpoint or exact start/end/steps approval.',
        'Original initial photograph and six-second single-trigger cascade prompt remain unchanged; zero Omni calls are authorized by this image-job gate.'
    ];save(out/'anchor-plan.json',spec)
    jobs=[{'name':'repair-endpoint-02','refs':[str(reference)],'ref_sha256':{str(reference):sha(reference)},'prompt':PROMPT,'output':'design/repairs/endpoint-02.png'}];save(out/'repair-image-jobs.json',jobs)
    # Bound any model material edit to the eight fallen phones and their nearby existing contacts.
    W=.075;H=layout['phone_height_over_width']*W;T=.08*W;M=np.column_stack((layout['camera_ground_projection'],layout['height_projection']))/W;origin=np.asarray(layout['camera_origin_px'])
    corners=np.asarray([[x*W/2,y*T/2,z*H/2] for x in [-1,1] for y in [-1,1] for z in [-1,1]])
    mask=np.zeros((720,1280),np.uint8)
    for name,row in poses.items():
        if name=='A3':continue
        world=corners@Rotation.from_quat(row['quaternion_xyzw']).as_matrix().T+row['position_m'];px=origin+world@M.T;cv2.fillConvexPoly(mask,cv2.convexHull(np.rint(px).astype(np.int32)),255)
    mask=cv2.dilate(mask,np.ones((21,21),np.uint8));alpha=cv2.GaussianBlur(mask.astype(float)/255,(13,13),2)
    protected_a3=cv2.imread(str(candidate/'A3-protected-visible-mask.png'),0)>0;protected_props=cv2.imread(str(candidate/'peripheral-props-protected-mask.png'),0)>0
    alpha[protected_a3|protected_props]=0;cv2.imwrite(str(out/'refinement-alpha.png'),np.uint8(np.rint(alpha*255)))
    (out/'endpoint-edit-prompt.md').write_text(PROMPT+'\n');shutil.copy2(__file__,out/'build.py')
    evidence=[geom/'report.json',geom/'margin-audit.json',geom/'settle_original_endpoint.json',geom/'single_start_push_from_initial.json',candidate/'provenance.json',candidate/'build.py',item/'review/generated-endpoint-c1-full.verdict.json',item/'calls/repair-endpoint-01/result.json']
    record={'stage':'Inactive proposal; one endpoint material refinement only','api_calls':0,'author':'/root/pilot_frame_review_c','item':info['item'],'source_sha256':info['source_sha256'],
        'current_plan_sha256':sha(item/'plan.json'),'proposed_plan_sha256':sha(out/'plan.json'),'first_photo_sha256':sha(first),'historical_first_photo_prompt_unchanged':True,
        'reference':str(reference),'reference_sha256':sha(reference),'composition_provenance_sha256':sha(candidate/'provenance.json'),'anchor_plan_sha256':sha(out/'anchor-plan.json'),'repair_jobs_sha256':sha(out/'repair-image-jobs.json'),
        'refinement_alpha_sha256':sha(out/'refinement-alpha.png'),'bound_evidence_sha256':{str(p):sha(p) for p in evidence},'build_sha256':sha(out/'build.py'),
        'endpoint_budget':{'maximum':5,'used':1,'this_candidate':2,'remaining_before_this_job':4,'previous_calls_not_reset':True},'omni_revision_budget':{'maximum':3,'used':0},
        'reference_limit':'Correct count and support construction with source photographic donor pixels; material seams and flat glass remain visibly below endpoint acceptance, so it is a refinement reference rather than an accepted final photograph.',
        'installation_contract':['Root independently gates the exact single reference, proposed plan, anchor plan, job and localization mask before scheduling.','Use the governed repair_image_job under the existing campaign claim. Preserve endpoint01 and all first-photo receipts, failures, geometry and free offline revisions.','Keep needs-attention stop after this one image response. No ordinary anchor generation, automatic next endpoint or Omni follows.','Raw candidate02 is immutable. Compose its reviewed local refinement onto the c3 endpoint reference with the exact alpha, preserving all outside pixels and the original standing A3/props.','The raw and localized endpoint, unchanged initial frame and unchanged six-second prompt must pass independent actual full-packet review before Omni.']};save(out/'provenance.json',record)
    request={'item':info['item'],'stage':'proposed_endpoint_refinement_plan_and_image_job','approve_scope':'One governed endpoint candidate02 only; no actual endpoint or Omni approval','source_sha256':info['source_sha256'],'first_photo':str(first),'first_photo_sha256':sha(first),
        'proposed_plan':str(out/'plan.json'),'proposed_plan_sha256':sha(out/'plan.json'),'anchor_plan':str(out/'anchor-plan.json'),'anchor_plan_sha256':sha(out/'anchor-plan.json'),'repair_jobs':str(out/'repair-image-jobs.json'),'repair_jobs_sha256':sha(out/'repair-image-jobs.json'),
        'provenance':str(out/'provenance.json'),'provenance_sha256':sha(out/'provenance.json'),'reference_sha256':jobs[0]['ref_sha256'],'refinement_alpha':str(out/'refinement-alpha.png'),'refinement_alpha_sha256':sha(out/'refinement-alpha.png'),'bound_evidence_sha256':record['bound_evidence_sha256'],'review_checks':spec['review_checks'],'verdict_path':str(out/'independent-plan.verdict.json')};save(out/'review-request.json',request)
    print(out)

if __name__=='__main__':main()
