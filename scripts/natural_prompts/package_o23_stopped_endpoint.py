#!/usr/bin/env python3
"""Stage the reviewed O23/00002 endpoint request; never calls an API or installs it."""
from __future__ import annotations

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


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


EDIT_PROMPT = """Create the final photographic frame of the SAME physical scene after one domino-like phone cascade.

REFERENCE ROLES: Image 1 is the approved actual initial photograph and is the authority for photographic appearance, camera, nine object identities, physical dimensions, colored cases, workbench, props and lighting. Image 2 is ONLY a labeled engineering sketch of a plausible settled pose. It is not a photograph and supplies no new objects, textures, labels or background. Do not copy any sketch markings into the photograph. Its outlines and positions are approximate guidance for the same nine phones; preserve the real phones' original proportions and coherent perspective.

In Image 1 the green phone at the rear of the central line is START; the dark-gray phone immediately in front is T1 and the next dark-gray junction phone is T2. The red phone closest to that junction is A1, the red phone immediately in front of it is A2, and the isolated red phone at the far lower left is A3. On the right, the blue phone nearest the junction is B1, the middle blue phone is B2, and the outermost blue phone is B3. These identifiers are instructions only; add no printed labels.

The event has already finished: START hit T1, T1 hit T2, and T2 physically started both branches. A1 hit A2 but A2 could not reach the separated A3; B1 hit B2 and B2 hit B3. Show exactly EIGHT of these original phones fallen and settled: one green, two dark gray, two red, three blue. Keep the SAME isolated red A3 standing in its exact original place, yaw, physical size and camera-back appearance. Do not tip, slide, rotate, shrink or replace A3, and keep the clear stopping gap.

All eight fallen phones lie on their previously visible camera backs, so their previously hidden FRONT SCREENS now face upward. Show ordinary dark inactive glass screens with restrained window reflections, enclosed by the same green/gray/red/blue case edges. Rear camera clusters belong underneath these fallen devices, never pasted onto the upward screen face. Preserve rigid phone width, length, thickness and case shape. A3 alone still shows its original red rear face and cameras.

Follow Image 2's supported settled arrangement: the green phone and two gray phones form a gently overlapping forward-tipped central run; the green is behind the first gray, which is behind the gray junction. They may rest at a shallow angle on the following device rather than float. The fallen red A1 extends left from the fork, with a slight collision-induced yaw, and rests partly on the upper end of red A2. Red A2 extends toward the lower left but stops well short of the upright A3, with no contact. On the right the fallen B1 extends out from the fork, the fallen B2 points down the right branch and rests partly on B3, and B3 lies farther toward the lower right, wholly clear of the cup, saucer, shavings, ruler and image edge. Partial overlaps retain visible separate case edges so all eight fallen phones remain countable. No intersecting solid bodies, unsupported corners, hovering, folded screens or merged devices.

Erase the vacated upright silhouettes and their old cast/contact shadows, revealing coherent photographed wood beneath. Give every fallen phone a tight contact shadow at its actual table or phone support, and shorter cast shadows consistent with the original warm window light. Preserve the original detailed workbench grain, scratches, all stationery, ruler, wood shavings, both cups and saucers, camera position, crop, focus and illumination. Leave A3 and its shadow unchanged. No person or hand remains. Output one clean continuous 1280x720 photographic final frame, without arrows, diagrams, captions, boxes or extra objects."""

MOTION_PROMPT = """One continuous six-second fixed-camera photographically realistic shot of the exact wooden workbench and nine phones in the supplied start image, ending at the supplied settled photograph. Preserve the cups, saucers, stationery, ruler, wood grain, warm window light and camera throughout.

At the start all nine phones stand on their short bottom edges. During about the first half-second, one adult hand enters from the top edge, briefly tips the top of the single GREEN phone at the rear of the central row forward toward the two dark-gray phones, then releases and withdraws clear. This one touch starts the entire event; the hand never touches another phone.

Let the cascade then run rapidly at natural speed without pauses: green strikes the first gray, the first gray strikes the second gray at the junction, and that same junction phone physically contacts both the nearest red phone on its left and the nearest blue phone on its right in one fork event. The nearest red strikes the next red; the nearest blue strikes the middle blue, which strikes the outer blue. Every downstream phone stays standing until struck. The two branches continue together, with no separate triggers.

The second red falls into the empty stopping gap and cannot reach the isolated red at far lower left. That original isolated red stays perfectly upright and still. Exactly eight original phones settle: green, two gray, two red and three blue; only the isolated third red remains standing. Each falling phone is a rigid object tipping under gravity through a continuous contact-driven rotation, with small natural collision slip and supported overlap. As the phones tip forward, their camera backs rotate downward and their dark front screens become the upward faces. No body changes shape, duplicates, vanishes, floats or snaps into position. Once the quick cascade has settled, hold the final state still for the remainder of the six seconds, with the hand fully absent. No cuts, zoom, slow-motion hold, captions or downstream intervention."""


def make_guide(item, folder, layout, guide):
    """Render a diagram from actual box poses, not a photograph or generated image."""
    W = .075
    h = layout['phone_height_over_width'] * W
    t = layout['phone_thickness_over_width'] * W
    M = np.column_stack((np.asarray(layout['camera_ground_projection']), layout['height_projection'])) / W
    origin = np.asarray(layout['camera_origin_px'])
    eye = np.cross(M[0], M[1]); eye /= np.linalg.norm(eye)
    if eye[2] < 0: eye = -eye
    canvas = np.full((720, 1280, 3), (248, 249, 251), np.uint8)
    colors = {'START': (70, 121, 87), 'T1': (84, 84, 91), 'T2': (84, 84, 91)}
    colors.update({n: ((65, 73, 191) if n.startswith('A') else (188, 132, 74)) for n in guide['nodes'] if n[0] in 'AB'})
    faces = []
    face_checks = {}
    for name, row in guide['nodes'].items():
        R = Rotation.from_quat(row['quaternion_xyzw']).as_matrix()
        pos = np.asarray(row['position_m'])
        back_normal = R @ [0., 1., 0.]
        dot = float(back_normal @ eye)
        face_checks[name] = {'rear_face_dot_camera': dot, 'visible_broad_face': 'rear camera back' if dot > 0 else 'front screen', 'tilt_deg': row['tilt_deg']}
        for axis, half in enumerate((W / 2, t / 2, h / 2)):
            for sign in (-1, 1):
                norm = np.eye(3)[axis] * sign
                if float((R @ norm) @ eye) <= 0: continue
                others = [a for a in range(3) if a != axis]
                corners = []
                for u, v in [(-1,-1), (1,-1), (1,1), (-1,1)]:
                    p = np.zeros(3); p[axis] = half * sign
                    p[others[0]] = u * (W / 2, t / 2, h / 2)[others[0]]
                    p[others[1]] = v * (W / 2, t / 2, h / 2)[others[1]]
                    corners.append(R @ p + pos)
                corners = np.asarray(corners)
                xy = origin + corners @ M.T
                faces.append((corners @ eye, name, axis, sign, xy))
    zbuffer=np.full((720,1280),-np.inf)
    yy,xx=np.mgrid[:720,:1280]
    def surface(points, depths, color, border=False):
        mask=np.zeros((720,1280),np.uint8)
        pts=np.rint(points).astype(np.int32)
        cv2.fillConvexPoly(mask,pts,1)
        coeff=np.linalg.lstsq(np.column_stack((points,np.ones(len(points)))),depths,rcond=None)[0]
        z=xx*coeff[0]+yy*coeff[1]+coeff[2]
        visible=(mask>0)&(z>=zbuffer-1e-8)
        canvas[visible]=color;zbuffer[visible]=z[visible]
        if border:
            edge=np.zeros_like(mask);cv2.polylines(edge,[pts],True,1,2)
            canvas[visible&(edge>0)]=(28,35,39)
    for depths, name, axis, sign, points in faces:
        surface(points,depths,colors[name],True)
    for depths, name, axis, sign, points in faces:
        if axis == 1 and sign == -1:
            inner = points.mean(axis=0) + .87 * (points-points.mean(axis=0))
            innerdepth=depths.mean()+.87*(depths-depths.mean())+1e-7
            surface(inner,innerdepth,(38,42,45))
    for name, row in guide['nodes'].items():
        x,y = map(int, row['projected_center_px'])
        cv2.putText(canvas, name, (x-19,y+5), cv2.FONT_HERSHEY_SIMPLEX,.48,(255,255,255),2,cv2.LINE_AA)
    cv2.putText(canvas, 'ENGINEERING POSE GUIDE ONLY', (24,32), cv2.FONT_HERSHEY_SIMPLEX,.68,(36,41,45),2,cv2.LINE_AA)
    standing=guide.get('standing',['A3'])
    caption=('8 fallen with screens up; original A3 stays upright.' if standing else 'All 9 fallen with screens up; rear paper labels are underneath.')
    cv2.putText(canvas, caption, (24,61), cv2.FONT_HERSHEY_SIMPLEX,.52,(55,58,61),1,cv2.LINE_AA)
    cv2.putText(canvas, 'Approximate projected rigid-body poses. Use Image 1 for all photographic appearance.', (24,86), cv2.FONT_HERSHEY_SIMPLEX,.45,(70,72,76),1,cv2.LINE_AA)
    cv2.imwrite(str(folder/'endpoint-pose-guide.png'), canvas)
    return {'camera_to_eye_direction': eye.tolist(), 'body_local_rear_normal': [0,1,0], 'checks': face_checks,
            'all_fallen_front_screens_up': all(x['rear_face_dot_camera'] < 0 for n,x in face_checks.items() if n not in standing),
            'standing':standing}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--item',type=Path,required=True)
    parser.add_argument('--revision',default='endpoint-plan-proposed-c1')
    args=parser.parse_args()
    item=args.item.resolve(); folder=item/'review'/args.revision
    folder.mkdir(parents=True,exist_ok=False)
    first=item/'design/natural_first.png'
    assert sha(first)=='a5bcb9a37b15409da9be0af8578955d04b95f5a09052edc79522247d2003c35d'
    gdir=item/'review/a2-closer-full-preflight-c-v3'
    layout=json.loads((gdir/'full-layout-contact-report.json').read_text())
    guide=json.loads((gdir/'nominal-settled-pose-guide.json').read_text())
    info=json.loads((item/'input.json').read_text())
    current=json.loads((item/'plan.json').read_text())
    plan=copy.deepcopy(current)
    plan['physical_setup']=('The installed independently reviewed c6 photo contains nine original phones on their short bottom edges. '
        'The source contact graph is START→T1→T2, T2→A1 and T2→B1, A1→A2, B1→B2→B3. A2 cannot reach A3. '
        'A2 is placed closer to A1 and B3 closer to B2 to provide physical contact and clear landing space while preserving the source task. '
        'A finite-thickness, table-supported geometry preflight and one-START-force rigid-body simulation support this construction; actual video contact remains to be reviewed.')
    for row in plan['instance_map']:
        if row['id']!='a3_phone': row['end']='fallen and stably supported on the tabletop or a neighboring fallen phone, dark front screen facing up, original colored case retained'
    plan['actions'][0]['action']=MOTION_PROMPT
    plan['actions'][0]['required_after']='Exactly eight original phones fallen with upward dark front screens: green START, gray T1/T2, red A1/A2, blue B1/B2/B3. The same red A3 alone remains upright and unchanged beyond the stopping gap. Every body rests on the table or a contacting fallen neighbor.'
    plan['invariants'].extend(['The eight forward-fallen camera backs face downward; their front screens face up. Upright A3 retains its original visible red camera back.',
                               'No body or landing footprint touches a cup, saucer, ruler or shavings or exits the photograph.',
                               'No exact simultaneous timestamp is imposed at the fork; both branches begin from direct contacts during the same uninterrupted T2 fall.'])
    plan['review_checks']=[s.replace('simultaneously?','in the same continuous fork event, each after direct contact?') for s in plan['review_checks']]
    save(folder/'plan.json',plan)
    face=make_guide(item,folder,layout,guide)
    face.update({'first_photo_sha256':sha(first),'layout_sha256':sha(gdir/'full-layout-contact-report.json'),'settled_pose_evidence_sha256':sha(gdir/'nominal-settled-pose-guide.json'),
                 'limits':'Approximate box-pose construction evidence; actual dimensions, screen appearance, support and contacts require photographic/video review.'})
    save(folder/'face-and-support-evidence.json',face)
    spec={'suitable':True,'problems':[], 'actor':'One adult hand briefly tips the green rear phone, withdraws, and never touches another phone.',
          'objects':[], 'removal_prompt':'Not used: the final state changes three-dimensional poses and reveals previously hidden screen faces.',
          'anchors':[{'method':'edit','ops':[],'edit_prompt':EDIT_PROMPT,
                      'patch_boxes':[[345,18,760,585],[165,240,675,690],[615,245,1140,705]],
                      'state':'Exactly eight original phones fallen with front screens up and physical support, original red A3 alone upright and unchanged, no hand.'}],
          'steps':[{'prompt':MOTION_PROMPT,'seconds':6}],
          'review_checks':['Exactly nine persistent phones; final eight fallen and original isolated A3 upright.',
                           'All eight fallen show upper front screens with their original colored cases, not rear-camera faces.',
                           'Image 2 is geometry guidance only; no graphics, labels or diagram styling enter the photograph.',
                           'All final bodies are rigid, countable, correctly occluded and supported; no floating or interpenetration.',
                           'A3 and its source shadow are unchanged; clear stopping gap and all peripheral props remain.',
                           'All source upright remnants and obsolete shadows are removed cleanly; detailed wood and warm lighting remain coherent.',
                           'One six-second uninterrupted cascade; one green trigger and seven causal live contacts; no A3 contact.',
                           'A paid endpoint photo is not approved by this plan gate; inspect actual endpoint and exact start/end/spec before Omni.']}
    save(folder/'anchor-plan.json',spec)
    refs=[first,folder/'endpoint-pose-guide.png']
    jobs=[{'name':'repair-endpoint-01','refs':[str(p) for p in refs], 'ref_sha256':{str(p):sha(p) for p in refs},
           'prompt':EDIT_PROMPT,'output':'design/repairs/endpoint-01.png'}]
    save(folder/'repair-image-jobs.json',jobs)
    (folder/'endpoint-edit-prompt.md').write_text(EDIT_PROMPT+'\n')
    (folder/'motion-prompt.md').write_text(MOTION_PROMPT+'\n')
    shutil.copy2(__file__,folder/'build.py')
    provenance={'stage':'Proposed endpoint image request and motion plan; not queued or active', 'item':'O-23/00002', 'author':'/root/pilot_frame_review_c','api_calls':0,
        'source_sha256':info['source_sha256'],'original_plan_sha256':sha(item/'plan.json'),'proposed_plan_sha256':sha(folder/'plan.json'),
        'first_photo':str(first),'first_photo_sha256':sha(first),'first_photo_gate':str(item/'review/a2-b3-c6-first-b.verdict.json'),
        'first_photo_gate_sha256':sha(item/'review/a2-b3-c6-first-b.verdict.json'),
        'first_photo_prompt_preserved':plan['first_photo_prompt']==current['first_photo_prompt'],
        'layout':str(gdir/'full-layout-contact-report.json'),'layout_sha256':sha(gdir/'full-layout-contact-report.json'),
        'dynamics':str(gdir/'rigid-dynamics-report.json'),'dynamics_sha256':sha(gdir/'rigid-dynamics-report.json'),
        'independent_geometry_gate':str(item/'review/a2-closer-full-independent-b/preflight.verdict.json'),
        'independent_geometry_gate_sha256':sha(item/'review/a2-closer-full-independent-b/preflight.verdict.json'),
        'guide_method':'Separate engineering diagram of nominal f07 settled rigid boxes with correct visible broad faces; no upright photo backdrop or duplicate states.',
        'guide_is_photographic_endpoint':False,'guide_image_sha256':sha(folder/'endpoint-pose-guide.png'),
        'face_evidence_sha256':sha(folder/'face-and-support-evidence.json'),
        'anchor_plan_sha256':sha(folder/'anchor-plan.json'),'repair_jobs_sha256':sha(folder/'repair-image-jobs.json'),'build_sha256':sha(folder/'build.py'),
        'endpoint_candidate_budget':{'maximum':3,'used_at_staging':0,'this_slot':1,'first_photo_budget_unchanged':True},
        'omni_revision_budget':{'maximum':3,'used_at_staging':0},
        'installation_contract':['Root must independently gate exact proposed plan, anchor plan, both reference files and job before scheduling.',
            'Use the existing governed repair_image_job; keep needs-attention stop after it so no planner, unreviewed anchors or Omni dispatch follows.',
            'Do not also dispatch the ordinary anchor edit for this endpoint; if accepted, root installs the reviewed result as the endpoint/edit cache with its evidence.',
            'Patch boxes localize the photographic workspace, not a camera change. The actual endpoint must preserve A3 and props even where a broad workspace box overlaps them.',
            'The actual generated endpoint, its localized composite and the unchanged first photo require independent native review before exact steps/gates are installed.',
            'No claim that box-model timing, pixel coordinates or contact margins guarantee generated video physics.']}
    save(folder/'provenance.json',provenance)
    request={'item':'O-23/00002','stage':'proposed_endpoint_plan_and_image_job','approve_scope':'One governed endpoint image candidate only; not an endpoint/photo/Omni approval',
             'source_sha256':info['source_sha256'],'first_photo':str(first),'first_photo_sha256':sha(first),
             'proposed_plan':str(folder/'plan.json'),'proposed_plan_sha256':sha(folder/'plan.json'),
             'anchor_plan':str(folder/'anchor-plan.json'),'anchor_plan_sha256':sha(folder/'anchor-plan.json'),
             'repair_jobs':str(folder/'repair-image-jobs.json'),'repair_jobs_sha256':sha(folder/'repair-image-jobs.json'),
             'provenance':str(folder/'provenance.json'),'provenance_sha256':sha(folder/'provenance.json'),
             'reference_sha256':jobs[0]['ref_sha256'],'face_evidence_sha256':sha(folder/'face-and-support-evidence.json'),
             'review_checks':spec['review_checks'], 'verdict_path':str(folder/'independent-plan.verdict.json')}
    save(folder/'review-request.json',request)
    print(json.dumps({'folder':str(folder),'request_sha256':sha(folder/'review-request.json'),'anchor_plan_sha256':sha(folder/'anchor-plan.json'),'jobs_sha256':sha(folder/'repair-image-jobs.json')}))


if __name__=='__main__':
    main()
