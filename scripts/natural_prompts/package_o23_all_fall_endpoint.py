#!/usr/bin/env python3
"""Stage O23/00001 endpoint/action plan from its independently accepted actual photo."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import shutil

import cv2
import numpy as np
from scipy.spatial.transform import Rotation

from run_omni_round10_codex import save
from package_o23_stopped_endpoint import make_guide


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


EDIT_PROMPT="""Edit Image 1 into the final photographic frame after one completed phone domino cascade, preserving the same scene and all nine physical phones.

Image 1 is the actual approved photograph: it alone defines photographic appearance, phone identity and physical proportions, colored cases, paper labels, camera, workbench, window, props and illumination. Image 2 is ONLY a labeled engineering sketch of plausible settled rigid-body poses. Use it as approximate placement, face-orientation and support guidance; never copy its plain background, graphics, outlines, colors, labels or text into the photograph. Match the original real phone proportions, including the slightly narrower red A1, rather than stretching them to the sketch's equal boxes.

There are exactly nine phones: the green rear START phone, the single gray T1 in front of it, three red phones A1,A2,A3 along the left branch, and four blue phones B1,B2,B3,B4 along the right. The existing paper labels identify those branch phones in Image 1; do not add a second gray or any connector phone. All nine have now fallen after one push: START hit T1; T1 physically triggered both A1 and B1; the red branch continued A1 to A2 to A3, and the blue branch B1 to B2 to B3 to B4. This sample has no stopping gap. No phone remains standing or suspended halfway through a fall.

The phones have tipped forward onto their initially visible camera backs. Consequently all nine show their previously hidden FRONT SCREENS upward: dark inactive glass with gentle window reflections, surrounded by their SAME original green/gray/red/blue cases. The rear camera clusters AND the physical paper labels stay attached to the rear faces underneath. Do not transplant rear cameras or paper names onto the upward screens. No floating text or new labels. Preserve each rigid body's original physical size, thickness, color and camera-case identity through the change of pose.

Arrange the fallen green and gray as the supported continuation of the central trunk, with the green's forward end resting naturally over the gray. The gray may rest partly on a branch-start phone. The three fallen reds spread toward the lower left from their original supports, and the four fallen blues toward the lower right; their small slips and yaw changes follow collision dynamics, not a rearrangement into a grid. Follow the approximate sketch poses and occlusion order: the successive blue phones can form a shallow supported overlap, ending with B4 flat on the desk. On the red side A2 may yaw and partly overlap A3 while A1 lies nearer the fork. Every body must visibly touch the tabletop or an actual supporting neighbor. Keep all nine countable through visible separate screen regions and case edges. No interpenetrating rigid bodies, hovering ends, folded phones or merged screens.

Keep every phone and its full landing footprint on the actual tabletop, well inside the diagonal front-right desk edge. Keep B4 clear of that edge and all pencils, notebook, eraser, shavings and coffee cup. No falling object leaves the frame. Erase the vacated upright silhouettes and their obsolete tall shadows, reconstructing continuous natural wood grain underneath; retain the photographic scratches and warm window light. New low cast shadows and tight contact shadows follow the actual final supports. Preserve the same camera, crop, focus, window, tabletop boundaries and every peripheral prop. No hands remain. Output one continuous 1280x720 photographic final frame with exactly one green, one gray, three red and four blue original phones, all fallen and settled."""

MOTION_PROMPT="""One uninterrupted six-second fixed-camera photographic shot of the supplied wooden workbench, from the exact upright start photo to the settled end photo. Keep the window light, desk edge, wood grain, coffee cup, stationery, notebook, eraser and shavings still.

At first all nine original phones stand upright: one green at the back of the central line, one gray immediately in front, three reds branching left and four blues branching right. During about the first half-second one adult hand enters from the top edge and briefly tips the green phone forward toward the gray, releases it, and withdraws clear. That single touch starts the entire event; the hand touches no other phone.

The cascade runs promptly at natural speed with no inserted pause. Green directly strikes gray. The gray's one forward fall physically strikes both the first red A1 on the left and first blue B1 on the right in the same fork event. The red sequence then runs A1 into A2 into A3 while the blue sequence runs B1 into B2 into B3 into B4. Every next phone stays upright until hit by its predecessor; neither branch starts by itself. The longer blue branch finishes naturally after the red branch.

All nine phones tip as rigid bodies under gravity, with believable collisions, slight slip and supported overlapping landings. Their initially visible camera backs rotate downward and their dark front screens become the upward faces; existing rear paper labels remain physically attached and disappear underneath instead of jumping onto the screens. No stretching, duplication, vanishing, floating, unexplained slide or snapping to the endpoint. No stopping gap: exactly one green, one gray, three reds and four blues finish fallen, all supported on the desk or a contacting fallen neighbor and clear of the desk edge and props. Hold this settled, hand-free final state for the rest of the six seconds. No cuts, camera movement, captions, downstream hand intervention or mid-fall freeze."""


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--item',type=Path,required=True)
    ap.add_argument('--revision',default='endpoint-plan-proposed-c1');args=ap.parse_args()
    item=args.item.resolve();folder=item/'review'/args.revision;folder.mkdir(parents=True,exist_ok=False)
    first=item/'design/natural_first.png'
    assert sha(first)=='6c745aea7fded0f90a1c7e24fb813f35f4ed94522285fee7214c59025e331fde'
    gdir=item/'review/c3-geometry-preflight-c'
    layout_path=gdir/'compact-layout-contact-report.json';dynamics_path=gdir/'rigid-dynamics-report.json'
    layout=json.loads(layout_path.read_text());dynamics=json.loads(dynamics_path.read_text())
    nominal=next(r for r in dynamics['cases'] if r['friction']==.7 and r['push_force_N']==.1)
    W=nominal['phone_width_m'];t=nominal['phone_thickness_m'];h=nominal['phone_height_m']
    M=np.column_stack((np.asarray(layout['camera_ground_projection']),layout['height_projection']))/W
    corners=np.asarray([[x*W/2,y*t/2,z*h/2] for x in (-1,1) for y in (-1,1) for z in (-1,1)])
    guide={'stage':'Nominal final rigid-body pose construction evidence; not a natural photo','standing':[],'nodes':{}}
    for name,row in nominal['final'].items():
        R=Rotation.from_quat(row['quaternion_xyzw']).as_matrix();pos=np.asarray(row['position_m'])
        points=np.asarray(layout['camera_origin_px'])+(corners@R.T+pos)@M.T
        guide['nodes'][name]={**row,'projected_corners_px':points.tolist(),
                             'projected_hull_px':cv2.convexHull(points.astype(np.float32)).reshape(-1,2).tolist(),
                             'projected_center_px':(np.asarray(layout['camera_origin_px'])+M@pos).tolist()}
    save(folder/'settled-pose-evidence.json',guide)
    face=make_guide(item,folder,layout,guide);assert face['all_fallen_front_screens_up']
    # The true diagonal tabletop boundary is useful spatial guidance, never a new photo marking.
    diagram=cv2.imread(str(folder/'endpoint-pose-guide.png'))
    edge=np.asarray(layout['table_support_polygon_px'][2:4],dtype=float)
    for u in np.arange(0,1,.07):
        a=edge[0]+u*(edge[1]-edge[0]);b=edge[0]+min(u+.035,1)*(edge[1]-edge[0])
        cv2.line(diagram,tuple(np.rint(a).astype(int)),tuple(np.rint(b).astype(int)),(135,141,148),2,cv2.LINE_AA)
    cv2.imwrite(str(folder/'endpoint-pose-guide.png'),diagram)
    face.update({'first_photo_sha256':sha(first),'layout_sha256':sha(layout_path),'dynamics_sha256':sha(dynamics_path),
                 'labels':'All physical rear paper labels remain on their original rear faces, which point downward at the endpoint; never migrate them onto upward screens.',
                 'limits':'Approximate equal-box guide; actual source aspect ratios, material details, support and contact require native endpoint and full-video review.'})
    save(folder/'face-and-support-evidence.json',face)
    current=json.loads((item/'plan.json').read_text());plan=copy.deepcopy(current);info=json.loads((item/'input.json').read_text())
    plan['physical_setup']='The installed independently reviewed compact-fork c3 photo contains exactly nine original rigid phones: START,T1,A1,A2,A3,B1,B2,B3,B4. All eight causal graph links and the two-branch fork have a finite-thickness geometry and one-START-force dynamics preflight, with full-table and prop clearance. This evidence supports construction but does not approve generated motion. Source contact topology and all-nine-fallen result govern the adaptation; exact original image-space positions do not.'
    for row in plan['instance_map']:row['end']='fallen and supported on the desk or a contacting fallen neighbor, front screen facing up; original rear camera/adhesive label remains underneath'
    plan['actions'][0]['action']=MOTION_PROMPT
    plan['actions'][0]['required_after']='All nine original phones fallen and supported: one green, one gray, three red, four blue. Front screens face up; rear camera details and physical adhesive labels stay underneath. None stands, floats, intersects another body, leaves the desk or contacts a peripheral prop.'
    plan['invariants'].extend(['All nine previously visible camera backs rotate downward; newly visible dark front screens face upward at the endpoint.',
                               'Original physical paper IDs stay on their rear surfaces and become hidden underneath; they never teleport onto a screen.',
                               'The complete landing footprints stay on the tabletop inside its true diagonal front-right edge.'])
    save(folder/'plan.json',plan)
    checks=['Exactly nine original phones, all fallen: 1 green, 1 gray, 3 red, 4 blue; no tenth phone.',
            'All nine front screens face up; camera backs and physical paper labels remain underneath.',
            'Real source body proportions are preserved, including narrower A1; box guide is approximate.',
            'One single-green push causes all eight live contacts in one continuous cascade; both branches originate from T1.',
            'Every final phone has plausible table or neighbor support and distinct countable case/screen area.',
            'Every body and landing footprint stays within the actual diagonal tabletop edge, clear of all props.',
            'No sketch labels/graphics are copied; original detailed scene, lighting and objects remain photographic.',
            'Exact generated endpoint and final start/end/motion packet need independent review before Omni.']
    spec={'suitable':True,'problems':[],'actor':'One adult hand briefly tips the original rear green phone, releases and withdraws without touching any other phone.',
          'objects':[],'removal_prompt':'Not used: true 3D pose changes reveal previously hidden front screens.',
          'anchors':[{'method':'edit','ops':[],'edit_prompt':EDIT_PROMPT,'patch_boxes':[[575,70,900,455],[125,180,760,680],[635,185,1278,715]],
                      'state':'All nine original phones fallen and supported, upward front screens, rear labels underneath; no hand or upright phone.'}],
          'steps':[{'prompt':MOTION_PROMPT,'seconds':6}],'review_checks':checks}
    save(folder/'anchor-plan.json',spec)
    refs=[first,folder/'endpoint-pose-guide.png']
    jobs=[{'name':'repair-endpoint-01','refs':[str(p) for p in refs],'ref_sha256':{str(p):sha(p) for p in refs},
           'prompt':EDIT_PROMPT,'output':'design/repairs/endpoint-01.png'}]
    save(folder/'repair-image-jobs.json',jobs)
    (folder/'endpoint-edit-prompt.md').write_text(EDIT_PROMPT+'\n');(folder/'motion-prompt.md').write_text(MOTION_PROMPT+'\n')
    shutil.copy2(__file__,folder/'build.py');shutil.copy2(Path(__file__).with_name('package_o23_stopped_endpoint.py'),folder/'guide-helper.py')
    provenance={'item':'O-23/00001','stage':'Proposed endpoint image request and motion plan; not queued or active','author':'/root/pilot_frame_review_c','api_calls':0,
        'source_sha256':info['source_sha256'],'original_plan_sha256':sha(item/'plan.json'),'proposed_plan_sha256':sha(folder/'plan.json'),
        'first_photo':str(first),'first_photo_sha256':sha(first),'first_photo_gate':str(item/'review/compact-fork-c3-first-a.verdict.json'),
        'first_photo_gate_sha256':sha(item/'review/compact-fork-c3-first-a.verdict.json'),'first_photo_prompt_preserved':plan['first_photo_prompt']==current['first_photo_prompt'],
        'layout':str(layout_path),'layout_sha256':sha(layout_path),'dynamics':str(dynamics_path),'dynamics_sha256':sha(dynamics_path),
        'independent_geometry_gate':str(gdir/'independent-preflight-v2-a.json'),'independent_geometry_gate_sha256':sha(gdir/'independent-preflight-v2-a.json'),
        'pose_evidence_sha256':sha(folder/'settled-pose-evidence.json'),'face_evidence_sha256':sha(folder/'face-and-support-evidence.json'),
        'guide_method':'Depth-buffered engineering diagram of nominal settled poses; not an endpoint photo. Only original real phone appearance comes from Image 1.',
        'guide_is_photographic_endpoint':False,'guide_sha256':sha(folder/'endpoint-pose-guide.png'),
        'anchor_plan_sha256':sha(folder/'anchor-plan.json'),'repair_jobs_sha256':sha(folder/'repair-image-jobs.json'),
        'build_sha256':sha(folder/'build.py'),'guide_helper_sha256':sha(folder/'guide-helper.py'),
        'endpoint_candidate_budget':{'maximum':3,'used_at_staging':0,'this_slot':1,'first_photo_budget_unchanged':True},
        'omni_revision_budget':{'maximum':3,'used_at_staging':0},
        'installation_contract':['Root must independently gate exact plan, anchor plan, references and repair job before scheduling.',
            'Existing repair_image_job performs this sole endpoint image call; keep automatic planning and Omni held afterward.',
            'Do not repeat the standard anchor edit. After acceptance, root installs the reviewed endpoint/cache with exact evidence.',
            'Localized patch boxes cover task bodies and their vacated/new shadows; actual endpoint must still preserve physical desk edges and all props within a box.',
            'Inspect generated endpoint and exact first/end/motion packet independently before Omni; theory alone cannot approve them.']}
    save(folder/'provenance.json',provenance)
    request={'item':'O-23/00001','stage':'proposed_endpoint_plan_and_image_job','approve_scope':'One governed endpoint image candidate only, not photographic endpoint or Omni approval',
        'source_sha256':info['source_sha256'],'first_photo':str(first),'first_photo_sha256':sha(first),
        'proposed_plan':str(folder/'plan.json'),'proposed_plan_sha256':sha(folder/'plan.json'),
        'anchor_plan':str(folder/'anchor-plan.json'),'anchor_plan_sha256':sha(folder/'anchor-plan.json'),
        'repair_jobs':str(folder/'repair-image-jobs.json'),'repair_jobs_sha256':sha(folder/'repair-image-jobs.json'),
        'provenance':str(folder/'provenance.json'),'provenance_sha256':sha(folder/'provenance.json'),
        'reference_sha256':jobs[0]['ref_sha256'],'face_evidence_sha256':sha(folder/'face-and-support-evidence.json'),
        'review_checks':checks,'verdict_path':str(folder/'independent-plan.verdict.json')}
    save(folder/'review-request.json',request)
    print(json.dumps({'folder':str(folder),'request_sha256':sha(folder/'review-request.json'),'anchor_plan_sha256':sha(folder/'anchor-plan.json'),'jobs_sha256':sha(folder/'repair-image-jobs.json')}))


if __name__=='__main__':main()
