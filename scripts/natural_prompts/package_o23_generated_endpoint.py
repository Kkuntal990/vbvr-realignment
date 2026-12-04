#!/usr/bin/env python3
"""Prepare an immutable local O23 endpoint packet after an existing governed image job returns.

No API calls, queue updates, active gates, plan updates or installed-step changes.
The raw image remains untouched. The candidate uses the already-reviewed runner box blend.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

import cv2
import numpy as np

from run_omni_round10_codex import save


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--item',type=Path,required=True)
    ap.add_argument('--revision',default='c1');a=ap.parse_args();item=a.item.resolve()
    is_phone=item.parent.name=='O-23'
    assert (is_phone and item.name in ('00001','00002')) or (item.parent.name=='O-54' and item.name=='00001')
    raw=item/'design/repairs/endpoint-01.png';first=item/'design/natural_first.png'
    if not raw.exists():raise SystemExit('Endpoint has not returned; no files written.')
    result_path=item/'calls/repair-endpoint-01/result.json'
    if not result_path.exists():raise SystemExit('Endpoint result receipt absent; no packet written.')
    receipt=json.loads(result_path.read_text());assert receipt['sha256']==sha(raw),'Raw endpoint/receipt mismatch'
    folder=item/'design'/('generated-endpoint-candidate-'+a.revision);folder.mkdir(parents=True,exist_ok=False)
    active_spec=json.loads((item/'anchor-plan.json').read_text())
    assert len(active_spec['anchors'])==len(active_spec['steps'])==1
    assert active_spec['anchors'][0]['method']=='edit' and active_spec['steps'][0]['seconds']==(6 if is_phone else 10)
    start=cv2.imread(str(first));end=cv2.imread(str(raw));assert start.shape==end.shape==(720,1280,3)
    mask=np.zeros((720,1280),np.uint8)
    boxes=active_spec['anchors'][0]['patch_boxes']
    for x0,y0,x1,y1 in boxes:
        assert 0<=x0<x1<=1280 and 0<=y0<y1<=720
        mask[y0:y1,x0:x1]=1
    alpha=cv2.GaussianBlur(mask.astype(np.float32),(5,5),0)
    composed=np.clip(start*(1-alpha[:,:,None])+end*alpha[:,:,None],0,255).astype(np.uint8)
    shutil.copy2(first,folder/'k00.png')
    cv2.imwrite(str(folder/'k01.png'),composed)
    cv2.imwrite(str(folder/'allowed-edit-alpha.png'),np.rint(alpha*255).astype(np.uint8))
    cv2.imwrite(str(folder/'first-endpoint-preview.jpg'),np.concatenate((start,composed),axis=1),[cv2.IMWRITE_JPEG_QUALITY,94])
    cv2.imwrite(str(folder/'raw-endpoint-preview.jpg'),end,[cv2.IMWRITE_JPEG_QUALITY,94])
    delta=np.max(abs(composed.astype(int)-start.astype(int)),axis=2).astype(np.uint8)
    cv2.imwrite(str(folder/'changed-pixel-magnitude.png'),delta)
    steps={'frames':['k00.png','k01.png'],'steps':active_spec['steps'],'actor':active_spec['actor'],'join_fade_s':0,
           'preserve_theme':True,'composition':'One governed generated 3D endpoint localized with the exact independently reviewed workspace boxes; actual-media review required.'}
    save(folder/'steps.json',steps)
    info=json.loads((item/'input.json').read_text())
    diagnostics={'changed_pixels_vs_first':int(np.sum(delta>0)),
                 'changed_pixels_outside_blended_workspace':int(np.sum((delta>0)&(alpha==0))),
                 'raw_image_changed_pixels_outside_workspace':int(np.sum(np.any(start!=end,axis=2)&(alpha==0)))}
    if is_phone and item.name=='00002':
        A3mask=cv2.imread(str(item/'design/a2-b3-repair-c6/A3-target-alpha.png'),cv2.IMREAD_GRAYSCALE)
        assert A3mask is not None
        opaque=A3mask>250
        diagnostics['A3_protection']={'source_mask_sha256':sha(item/'design/a2-b3-repair-c6/A3-target-alpha.png'),
            'opaque_pixels':int(opaque.sum()),'changed_opaque_pixels':int(np.sum((delta>0)&opaque)),
            'opaque_mean_absolute_rgb_error':float(np.abs(composed.astype(float)-start).mean(axis=2)[opaque].mean()),
            'note':'Difference statistics are inspection aids, not automatic identity/pose approval. A3 is not silently repainted over a moved or duplicated generated body.'}
        cv2.imwrite(str(folder/'A3-source-native.png'),start[390:690,200:365])
        cv2.imwrite(str(folder/'A3-endpoint-native.png'),composed[390:690,200:365])
    shutil.copy2(__file__,folder/'build.py')
    provenance={'item':info['item'],'stage':'Actual generated endpoint candidate awaiting independent review','author':'/root/pilot_frame_review_c','api_calls_by_packager':0,
        'first_photo':str(first),'first_photo_sha256':sha(first),'raw_endpoint':str(raw),'raw_endpoint_sha256':sha(raw),
        'raw_result_receipt':str(result_path),'raw_result_receipt_sha256':sha(result_path),
        'active_plan_sha256':sha(item/'plan.json'),'active_anchor_plan_sha256':sha(item/'anchor-plan.json'),
        'source_sha256':info['source_sha256'],'workspace_boxes':boxes,'composition':'Exact run_eval500 five-pixel Gaussian box-mask blend, original outside pixels restored; no object repair or recoloring.',
        'candidate_frames_sha256':{n:sha(folder/n) for n in ['k00.png','k01.png']},'steps_sha256':sha(folder/'steps.json'),
        'edit_alpha_sha256':sha(folder/'allowed-edit-alpha.png'),'build_sha256':sha(folder/'build.py'),'diagnostics':diagnostics,
        'approved_for_omni':False,'scope':'Independent native first/end/photo/task/support and exact prompt gate required before root installation.'}
    save(folder/'provenance.json',provenance)
    extra_checks=([
            'Count exactly nine persistent original cases; verify new screen faces, plausible rigid proportions, real table/neighbor contact and no interpenetration.',
            'For00002, original A3 must remain in exactly the same upright pose with unchanged task gap; reject perspective overlap that becomes fusion/contact.',
            'For00001, all nine fallen and rear paper labels remain underneath; all bodies remain within actual tabletop edge.'] if is_phone else [
            'Independently measure the one front meniscus against the fixed58% tick at y396.45, rear/side surface continuity and whole water refraction.',
            'Distinguish physically justified submerged refraction/reflection from a duplicated/moved probe; hardware and scale stay fixed.',
            'Only the original two indicator lenses glow green; pipe is dry, valve closed, no hand, no overflow or duplicate free surface.'])
    request={'item':info['item'],'stage':'generated_endpoint_and_full_start_end_motion_packet',
        'source':info['source'],'source_sha256':info['source_sha256'],
        'first_photo':str(first),'first_photo_sha256':sha(first),'raw_endpoint':str(raw),'raw_endpoint_sha256':sha(raw),
        'plan':str(item/'plan.json'),'plan_sha256':sha(item/'plan.json'),
        'anchor_plan':str(item/'anchor-plan.json'),'anchor_plan_sha256':sha(item/'anchor-plan.json'),
        'frames':[str(folder/n) for n in ['k00.png','k01.png']],
        'frame_sha256':{n:sha(folder/n) for n in ['k00.png','k01.png']},
        'steps':str(folder/'steps.json'),'steps_sha256':sha(folder/'steps.json'),
        'provenance':str(folder/'provenance.json'),'provenance_sha256':sha(folder/'provenance.json'),
        'verdict_path':str(item/'review'/('generated-endpoint-'+a.revision+'-full.verdict.json')),
        'review_checks':active_spec['review_checks']+extra_checks+[
            'Inspect actual raw generated endpoint and localized candidate at native resolution; theoretical guide/plan is not photographic approval.',
            'Compare the full unchanged scene and every box boundary for lighting drift, ghosts, crop seams or altered props.',
            'Bind accepted actual frame hashes and exact continuous prompt to the final gate; no frame-only pass can prove generated motion.']}
    request_path=item/'review'/('generated-endpoint-'+a.revision+'-full.request.json');save(request_path,request)
    print(json.dumps({'folder':str(folder),'request':str(request_path),'raw_endpoint_sha256':sha(raw),'endpoint_sha256':sha(folder/'k01.png'),'steps_sha256':sha(folder/'steps.json')}))


if __name__=='__main__':main()
