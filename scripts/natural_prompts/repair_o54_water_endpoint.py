#!/usr/bin/env python3
"""Offline projective fluid-surface/volume donor proof; no generated job or active update."""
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
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--item',type=Path,required=True);ap.add_argument('--revision',default='c1')
    a=ap.parse_args();item=a.item.resolve();p=item/'design'/('water-endpoint-repair-'+a.revision);p.mkdir(parents=True,exist_ok=False)
    first_path=item/'design/natural_first.png';raw_path=item/'design/repairs/endpoint-01.png'
    first=cv2.imread(str(first_path));raw=cv2.imread(str(raw_path));shape=first.shape[:2];yy,xx=np.indices(shape)
    assert sha(first_path)=='b961aefb8a949d4c52e13d2498d016ada804d38084c934a61ef100c5f1bdaae7'
    # Remove printed foreground material from the donor BEFORE moving any fluid optics.
    gray=cv2.cvtColor(raw,cv2.COLOR_BGR2GRAY).astype(float);smooth=cv2.GaussianBlur(gray,(21,21),0)
    region=np.zeros(shape,np.uint8);region[276:558,373:536]=1
    black=((gray<75)|((gray<160)&(smooth-gray>20)))&(region>0)
    b,g,r=[raw[:,:,c].astype(float) for c in range(3)]
    red=(r-g>20)&(r-b>12)&(region>0)
    remove=cv2.dilate(np.uint8(black|red)*255,np.ones((3,3),np.uint8))
    # Anti-aliased red lettering leaves low-chroma halos beyond a simple red threshold.
    # Clear its bounded full word footprint before it is moved with the photographed water.
    remove[411:439,440:523]=255
    # A possibly reflected upper capsule and a distorted lower capsule are excluded from transferable fluid.
    # Original supported sensor geometry is separately reinstated with a bounded underwater transmission treatment.
    for points in [[[550,339],[560,335],[596,336],[598,353],[561,356],[550,351]],
                   [[548,402],[556,397],[598,398],[599,437],[557,438],[549,429]]]:
        cv2.fillPoly(remove,[np.array(points,np.int32)],255)
    donor=cv2.inpaint(raw,remove,4,cv2.INPAINT_NS)
    # Metal removal also requires its optical shadow footprint. Use photographed clear water from
    # the same tank/column below the initial level; do not leave a shifted capsule-shaped ghost.
    clear_water=first[480:550,536:600].astype(float)
    destination=donor[386:456,536:600].astype(float)
    correction=np.median(destination[:,0:5],axis=(0,1))-np.median(clear_water[:,0:5],axis=(0,1))
    clear_water=np.clip(clear_water+correction,0,255)
    local=np.zeros((70,64),np.float32);local[4:65,4:62]=1
    local=cv2.GaussianBlur(local,(13,13),2.)
    donor[386:456,536:600]=np.rint(destination*(1-local[:,:,None])+clear_water*local[:,:,None]).astype(np.uint8)
    cv2.imwrite(str(p/'fluid-donor-removal-mask.png'),remove)
    cv2.imwrite(str(p/'fluid-donor-clean.png'),donor)
    scene=first.astype(float);allowed=np.zeros(shape,bool);records=[]
    # Source/destination order follows connected physical faces, rather than one moving rectangle.
    faces=[
        ('left_depth',[[311,292],[247,368],[258,651],[315,574]],[[312,306.45],[249,396.45],[258,651],[315,574]]),
        ('front_volume',[[247,368],[595,369],[596,651],[258,651]],[[249,396.45],[595,396.45],[596,651],[258,651]]),
        ('free_surface',[[311,292],[595,293],[595,369],[247,368]],[[312,306.45],[595,306.45],[595,396.45],[249,396.45]])]
    for name,src,dst in faces:
        src=np.float32(src);dst=np.float32(dst);H=cv2.getPerspectiveTransform(src,dst)
        warped=cv2.warpPerspective(donor.astype(float),H,(1280,720),flags=cv2.INTER_CUBIC)
        hi=np.zeros((1440,2560),np.uint8);cv2.fillConvexPoly(hi,np.rint(dst*2).astype(np.int32),255)
        alpha=cv2.resize(hi,(1280,720),interpolation=cv2.INTER_AREA).astype(float)/255
        # The lower water volume was already submerged at37. Retain its true fixed tank-floor/refraction geometry,
        # covering the old450 meniscus completely and fading only below it.
        if name!='free_surface':alpha*=np.clip((482-yy)/24,0,1)
        scene=scene*(1-alpha[:,:,None])+warped*alpha[:,:,None]
        allowed|=alpha>0
        cv2.imwrite(str(p/(name+'-alpha.png')),np.rint(alpha*255).astype(np.uint8))
        records.append({'name':name,'source_quad':src.tolist(),'target_quad':dst.tolist(),'homography':H.tolist(),
                        'lower_submerged_volume_policy':'Preserve original already-submerged pixels below482; erase old meniscus through458 before a24px optical blend.' if name!='free_surface' else 'One photographed full depth free surface at target level58.'})
    # Reapply the exact fixed physically printed front-glass gauge as an optical foreground layer.
    prior=item/'design/operating-range-repair-c2'
    ink_alpha=cv2.imread(str(prior/'new-printed-scale-alpha.png'),cv2.IMREAD_GRAYSCALE).astype(float)/255
    preink=cv2.imread(str(prior/'old-ink-removed.png')).astype(float)
    ink_rgb=np.divide(first.astype(float)-preink*(1-ink_alpha[:,:,None]),ink_alpha[:,:,None],out=np.zeros_like(preink),where=ink_alpha[:,:,None]>0)
    ink_rgb=np.clip(ink_rgb,0,255)
    scene=scene*(1-ink_alpha[:,:,None])+ink_rgb*ink_alpha[:,:,None];allowed|=ink_alpha>0
    # The mounted metal body/face keeps its exact outline and attachment; only transmission/reflection tint changes.
    probe=np.zeros(shape,np.uint8)
    points=np.array([[555,412],[556,408],[560,404],[566,403],[596,403],[596,419],[562,419],[557,417]],np.int32)
    cv2.fillConvexPoly(probe,points,255)
    probe_alpha=cv2.GaussianBlur(probe.astype(float)/255,(3,3),.4)
    transmission=np.clip(first.astype(float)*np.array([1.,.985,.955])[None,None,:]*.93+np.array([194,182,154])[None,None,:]*.07,0,255)
    scene=scene*(1-probe_alpha[:,:,None])+transmission*probe_alpha[:,:,None];allowed|=probe_alpha>0
    cv2.imwrite(str(p/'submerged-probe-alpha.png'),np.rint(probe_alpha*255).astype(np.uint8))
    # Transfer real generated green lens materials into the ORIGINAL hardware's local coordinates.
    lenses=[]
    for name,source_center,target_center,rad in [('POWER',[934.5,499.5],[934,499],[9.,10.]),('ACTIVATE',[934.8,564.4],[933.0,560.5],[22.,23.5])]:
        mat=np.array([[1,0,target_center[0]-source_center[0]],[0,1,target_center[1]-source_center[1]]],float)
        material=cv2.warpAffine(raw.astype(float),mat,(1280,720),flags=cv2.INTER_CUBIC)
        distance=np.sqrt(((xx-target_center[0])/rad[0])**2+((yy-target_center[1])/rad[1])**2)
        alpha=np.clip((1.03-distance)/.10,0,1)
        scene=scene*(1-alpha[:,:,None])+material*alpha[:,:,None];allowed|=alpha>0
        cv2.imwrite(str(p/(name+'-lens-alpha.png')),np.rint(alpha*255).astype(np.uint8))
        lenses.append({'name':name,'donor_center':source_center,'fixed_target_center':target_center,'radii':rad,'affine':mat.tolist()})
    scene=np.rint(np.clip(scene,0,255)).astype(np.uint8)
    scene[~allowed]=first[~allowed]
    cv2.imwrite(str(p/'derived-endpoint.png'),scene);cv2.imwrite(str(p/'allowed-change-mask.png'),np.uint8(allowed)*255)
    shutil.copy2(first_path,p/'k00.png');shutil.copy2(p/'derived-endpoint.png',p/'k01.png')
    cv2.imwrite(str(p/'tank-native2x.png'),cv2.resize(scene[280:490,230:616],None,fx=2,fy=2,interpolation=cv2.INTER_NEAREST))
    cv2.imwrite(str(p/'lenses-native4x.png'),cv2.resize(scene[475:605,900:970],None,fx=4,fy=4,interpolation=cv2.INTER_NEAREST))
    spec=json.loads((item/'anchor-plan.json').read_text());steps={'frames':['k00.png','k01.png'],'steps':spec['steps'],'actor':spec['actor'],'join_fade_s':0,
        'preserve_theme':True,'composition':'Photographic fluid free-surface/front/depth patches reprojected together; fixed gauge/hardware/background retained; exact actual-media gate required.'}
    save(p/'steps.json',steps);shutil.copy2(__file__,p/'build.py')
    info=json.loads((item/'input.json').read_text());diff=np.any(scene!=first,axis=2)
    provenance={'item':info['item'],'stage':'Offline water-donor endpoint proof awaiting independent actual-photo review','author':'/root/pilot_frame_review_c','api_calls':0,
        'source_sha256':info['source_sha256'],'first_photo_sha256':sha(first_path),'raw_endpoint_donor_sha256':sha(raw_path),
        'plan_sha256':sha(item/'plan.json'),'anchor_plan_sha256':sha(item/'anchor-plan.json'),'photographic_faces':records,'lens_material_transfers':lenses,
        'fixed_print_alpha_sha256':sha(prior/'new-printed-scale-alpha.png'),'fixed_print_background_sha256':sha(prior/'old-ink-removed.png'),
        'photo_sha256':sha(p/'k01.png'),'steps_sha256':sha(p/'steps.json'),'build_sha256':sha(p/'build.py'),
        'probe_shadow_clear_water_donor':{'source_first_box':[536,480,600,550],'donor_cleanup_target_box':[536,386,600,456],
            'boundary_color_correction_BGR':correction.tolist(),'method':'Same-tank photographed clear water, fixed-column correspondence, bounded13px feather; removes the moved metal shadow footprint before fluid reprojection.'},
        'mask_sha256':{q.name:sha(q) for q in p.glob('*alpha.png')},'allowed_change_mask_sha256':sha(p/'allowed-change-mask.png'),
        'changed_pixels':int(diff.sum()),'outside_mask_changed_pixels':int(np.sum(diff&~allowed)),
        'limits':['Local water-plane projection is a constructed fixed mapping, not unique full optical calibration.',
            'Raw front~69 is not accepted; actual photographed fluid content is separately projected to front58/rear306.45 with one joined free surface.',
            'Already-submerged lower volume and tank floor are preserved from the accepted initial photo; exact old-surface removal and all seams require native review.',
            'Sensor outline remains physically fixed with bounded blue transmission; this is not a ray-traced quantitative Snell model. Reject if actual optics or support read falsely.',
            'No whole-scene image generation, active install, queue change or Omni call; endpoint01 raw and its rejection stay intact.']}
    save(p/'provenance.json',provenance)
    request={'item':info['item'],'stage':'derived_water_endpoint_and_full_start_end_motion_packet','source':info['source'],'source_sha256':info['source_sha256'],
        'plan':str(item/'plan.json'),'plan_sha256':sha(item/'plan.json'),'anchor_plan':str(item/'anchor-plan.json'),'anchor_plan_sha256':sha(item/'anchor-plan.json'),
        'first_photo':str(first_path),'first_photo_sha256':sha(first_path),'raw_endpoint_donor':str(raw_path),'raw_endpoint_donor_sha256':sha(raw_path),
        'frames':[str(p/'k00.png'),str(p/'k01.png')],'frame_sha256':{n:sha(p/n) for n in ['k00.png','k01.png']},
        'steps':str(p/'steps.json'),'steps_sha256':sha(p/'steps.json'),'provenance':str(p/'provenance.json'),'provenance_sha256':sha(p/'provenance.json'),
        'review_checks':spec['review_checks']+['Review actual joined free/front/depth photographic patches at native scale; numerical plane mapping alone cannot approve water/refraction.',
              'No residual old450 meniscus, no duplicate free surface or displaced printed ink, no restored sensor floating in a different optical plane.',
              'Inspect matching fixed lens centers, real green emission, rim preservation and all fluid/glass blend boundaries.'],
        'verdict_path':str(item/'review'/('water-endpoint-'+a.revision+'-full.verdict.json'))}
    save(item/'review'/('water-endpoint-'+a.revision+'-full.request.json'),request)
    print(json.dumps({'folder':str(p),'photo_sha256':sha(p/'k01.png'),'steps_sha256':sha(p/'steps.json')}))


if __name__=='__main__':main()
