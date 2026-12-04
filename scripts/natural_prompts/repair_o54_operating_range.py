#!/usr/bin/env python3
"""Offline initial-photo salvage with an explicit amended fixed operating range."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import shutil

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from run_omni_round10_codex import save


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def amended_plan(old):
    plan=copy.deepcopy(old)
    plan['task_contract']='In one uninterrupted ten-second photographic shot, raise water monotonically from37% to58% of one fixed explicitly printed OPERATING RANGE. This normalized process range has a real permanent reserve below its MIN and is not total tank capacity. At its fixed47% calibrated point-level threshold, POWER and ACTIVATE illuminate green together automatically. A hand operates only the inlet valve; inflow stops at58%.'
    plan['physical_setup']='One fixed transparent laboratory process tank contains pale blue water. Its initial front meniscus is y450 in the1280×720 photograph. One physically printed OPERATING RANGE (%) gauge has fixed0MIN at y544.35 and100MAX at y289.35, so its37,47,58 readings are y450,424.5,396.45 respectively. The reserve below MIN remains real water, not an implied empty tank. The supported side-mounted stainless probe and cable retain their existing pose; only its active nose has a small attached cream dielectric sensing face. The proposed generic capacitive point-level sensor is prepowered and configured before the shot, with an effective sensing zone near the front15% of tank depth; the observed initial front-to-rear water-plane projection is approximately90px. Initial water at that local sensing depth is approximately y436.5, below the sensing nose at y411 and below its lower edge near417. The taught electrical trip corresponds to front level47 at424.5, with no intentional ON delay; this is a fixed local construction, not a recovered commercial model or globally calibrated camera. A shared fast solid-state output drives the same two fixed indicator lenses together. The metal inlet, red handwheel, supply hose, sensor support, cable, controller and bench remain unchanged. Gentle visible inflow raises the real water body, with final local water above the sensing tip; flow stops before the final hold.'
    plan['annotation_policy']='Exactly one coherent physically printed gauge labelled OPERATING RANGE (%), with visible0MIN and100MAX, ordinary1-unit subdivisions and10-unit marks, and separately readable37%,47% TRIP and58% references. All old incompatible scale marks, duplicate37/58 annotations and the old threshold line are removed in the derived initial photograph. No label or calibration moves during the video.'
    for row in plan['instance_map']:
        if row['id']=='glass_tank':
            row['real_identity']='One fixed glass process tank with an explicitly normalized operating-range gauge and capacitive point-level probe'
            row['start']='Same original water volume; front meniscus at37 of the printed fixed operating span, with a reserve below0MIN'
            row['end']='Same tank, operating span, probe position and physical dimensions'
        elif row['id']=='blue_water':
            row['start']='Front meniscus at37% of the fixed operating range (y450)'
            row['end']='Front meniscus at58% of the same fixed operating range (y396.45), with raised whole water volume'
        elif row['id']=='inlet_valve':
            row['real_identity']='The original red valve handwheel on the fixed supplied inlet'
    for a in plan['actions']:
        a['action']=a['action'].replace('red quarter-turn valve','red inlet valve').replace('fixed47% line','fixed47% operating-range mark and its calibrated sensing plane')
        a['required_before']='Front meniscus37 of the fixed operating range; sensing face initially dry and outside its taught field; no flow; valve closed; POWER and ACTIVATE unlit; no hand. The below-MIN reserve and all original supports are visible.'
        a['required_after']='Actual raised water volume at58 of the same fixed span; probe sensing zone wetted/submerged as appropriate; valve closed and no inlet stream; both indicators green; no hand; same tank, gauge, sensor, hardware and background.'
        a['physical_cause']='Visible supplied inflow raises the water. A prepowered, preconfigured generic capacitive point-level probe with dielectric active face and fast shared solid-state driver switches both fixed indicators at the taught47 plane, without controller touch or intentional delay. The hand closes the valve during the final approach so inflow ceases at58.'
    plan['invariants'].extend(['Percent means the fixed printed operating span, never total tank capacity;0MIN lies above a permanent reserve.',
                               'One calibration for the entire video: front_y(L)=544.35−2.55L; sensor depth and effective trip plane stay fixed.',
                               'The initial water volume and all original metal hardware/cables stay as photographed; only obsolete printed ink and the small sensing-face material are repaired.',
                               'Capacitive architecture and fast driver are proposed generic mechanisms, not an assertion that the synthetic probe is a particular manufacturer model.'])
    plan['review_checks'].extend(['Read OPERATING RANGE (%) and both MIN/MAX endpoints; measure all new ticks from the one span and reject any remaining old ink.',
                                  'Inspect actual small dielectric face attachment/shading while metal shank, support, bulkhead and cable stay original.',
                                  'Check front meniscus versus probe depth consistently; do not equate probe axis y411 with the front-gauge threshold y424.5.',
                                  'Endpoint and video must show real water-volume/refraction/meniscus changes, not translated colored rectangles or moved labels.'])
    plan['source_ambiguities'].append('Explicit adaptive physical-mapping amendment: the abstract task specifies a normalized slider37→58 with threshold47, not tank capacity. Earlier three photos remain rejected against their original capacity contract. This derived candidate openly uses a visibly labeled fixed operating span and preserves that historical paid prompt as provenance.')
    return plan


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--item',type=Path,required=True)
    ap.add_argument('--revision',default='c1');a=ap.parse_args();item=a.item.resolve()
    folder=item/'design'/('operating-range-repair-'+a.revision);folder.mkdir(parents=True,exist_ok=False)
    srcpath=item/'design/first-02.png';src=cv2.imread(str(srcpath));assert src.shape==(720,1280,3)
    assert sha(srcpath)=='9affcaae80fcf499b3190f379ea2ac32bf1fc201cd066303ba6d1d5d689c0bd4'
    old=json.loads((item/'plan.json').read_text());plan=amended_plan(old)
    # The amended semantic contract is saved before any derived photographic pixels are authored.
    save(folder/'plan.json',plan)
    geometry=item/'review/point-level-geometry-preflight-b.json';mechanism=item/'review/fast-capacitive-mechanism-preflight-b.json'
    calibration={'units':'percent of fixed explicitly labelled operating range, not tank capacity','front_y_0_MIN':544.35,'front_y_100_MAX':289.35,
        'pixels_per_unit':2.55,'front_y_37':450.,'front_y_47':424.5,'front_y_58':396.45,
        'probe_effective_depth_fraction':.15,'observed_front_to_back_surface_y_difference':90.,'probe_axis_y':411.,
        'local_initial_surface_y':436.5,'local_final_surface_y':382.95,'approx_probe_lower_edge_y':417.,
        'initial_dry_gap_below_lower_edge_px':19.5,'scale_x_at_y450':423.,'front_plane_x_slope_per_y':.033,
        'status':'Frozen constructive local mapping for actual-photo review; not unique/global camera reconstruction.'}
    save(folder/'mapping-amendment.json',{'old_plan_sha256':sha(item/'plan.json'),'new_plan_sha256':sha(folder/'plan.json'),
        'old_first_photo_prompt_preserved':plan['first_photo_prompt']==old['first_photo_prompt'],
        'reason':plan['source_ambiguities'][-1],'calibration':calibration,
        'preflight_sha256':{'geometry':sha(geometry),'mechanism':sha(mechanism)},'historical_rejections_unchanged':True})

    gray=cv2.cvtColor(src,cv2.COLOR_BGR2GRAY).astype(float)
    low=cv2.GaussianBlur(gray,(21,21),0)
    ink=((gray<72)|((gray<150)&(low-gray>20))).astype(np.uint8)
    permitted=np.zeros(gray.shape,np.uint8)
    boxes=[(413,218,457,640),(443,211,506,235),(444,254,478,275),(446,296,479,318),
           (446,338,480,360),(447,380,479,401),(448,421,480,443),(450,462,479,484),
           (450,502,481,524),(452,542,482,564),(454,581,482,603),(454,620,475,641),
           (481,379,532,402),(347,461,396,484),(482,461,536,484)]
    for x0,y0,x1,y1 in boxes:permitted[y0:y1,x0:x1]=1
    for y,x0 in [(221,388),(265,391),(307,392),(349,394),(391,396),(432,397),(473,399),(513,400),(553,402),(592,404),(631,405)]:
        permitted[y-3:y+4,x0:447]=1
    black=ink*permitted
    red=np.zeros_like(black)
    b,g,r=cv2.split(src.astype(float));region=np.zeros_like(black);region[420:448,420:600]=1
    red[((r-g>22)&(r-b>12)&(r>75)&(region>0))]=1
    oldmask=cv2.dilate((black|red),np.ones((3,3),np.uint8))*255
    clean=cv2.inpaint(src,oldmask,4,cv2.INPAINT_NS)
    cv2.imwrite(str(folder/'old-ink-removal-mask.png'),oldmask)
    cv2.imwrite(str(folder/'old-ink-removed.png'),clean)

    S=4;layer=Image.new('RGBA',(1280*S,720*S));d=ImageDraw.Draw(layer)
    regular='/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf'
    def text(x,y,s,size=13,color=(28,32,32,233),weight=False,anchor='lm'):
        d.text((x*S,y*S),s,font=ImageFont.truetype(bold if weight else regular,round(size*S)),fill=color,anchor=anchor)
    def line(coords,color=(27,31,31,230),width=.85):d.line(tuple(v*S for v in coords),fill=color,width=max(1,round(width*S)))
    def xy(level):
        y=544.35-2.55*level;return 423+(y-450)*.033,y
    x0,y0=xy(0);x1,y1=xy(100);line((x0,y0,x1,y1),width=1.15)
    for val in range(101):
        x,y=xy(val);length=20 if val%10==0 else 13 if val%5==0 else 7
        line((x-length,y,x+2,y),width=1 if val%10==0 else .6)
        if val%10==0 and val not in (0,100):text(x-25,y,str(val),12,anchor='rm')
    text(424,254,'OPERATING RANGE',14,weight=True,anchor='mm')
    text(424,272,'(%)',11,anchor='mm')
    for val,label in [(0,'0 MIN'),(100,'100 MAX')]:
        x,y=xy(val);line((x-22,y,x+14,y),width=1.25);text(x+20,y,label,14,weight=True)
    for val,label in [(37,'37%'),(47,'47% TRIP'),(58,'58%')]:
        x,y=xy(val);redcolor=(139,44,36,237) if val==47 else (26,34,34,237)
        line((x,y,x+18,y),color=redcolor,width=1.2);text(x+23,y,label,14,color=redcolor,weight=True)
    rgba=np.asarray(layer.resize((1280,720),Image.Resampling.LANCZOS))
    alpha=rgba[:,:,3:4].astype(float)/255
    out=np.rint(clean*(1-alpha)+rgba[:,:,:3][:,:,::-1]*alpha).clip(0,255).astype(np.uint8)
    cv2.imwrite(str(folder/'new-printed-scale-alpha.png'),rgba[:,:,3])

    # Preserve the existing rounded nose silhouette and its shading; use only the distal end surface.
    cap_hi=np.zeros((720*S,1280*S),np.uint8)
    cap_points=np.array([[555.7,411.4],[556.8,407.8],[559.8,405.1],[563.4,404.3],
                         [567.3,404.7],[566.6,414.7],[562.7,416.0],[558.7,415.6]])
    cv2.fillConvexPoly(cap_hi,np.rint(cap_points*S).astype(np.int32),255)
    cap=cv2.resize(cap_hi,(1280,720),interpolation=cv2.INTER_AREA).astype(float)/255
    lum=cv2.cvtColor(src,cv2.COLOR_BGR2GRAY).astype(float)
    dielectric=np.stack((np.clip(lum*.70+57,0,255),np.clip(lum*.73+58,0,255),np.clip(lum*.75+62,0,255)),axis=-1)
    # A narrow joint at the dielectric/metal boundary makes this an attached material face.
    seam=np.zeros_like(cap_hi);cv2.line(seam,(round(567.0*S),round(405*S)),(round(566.3*S),round(414.6*S)),255,round(.65*S),cv2.LINE_AA)
    joint=cv2.resize(seam,(1280,720),interpolation=cv2.INTER_AREA)/255.
    dielectric*=1-.23*joint[:,:,None]
    out=np.rint(out*(1-cap[:,:,None])+dielectric*cap[:,:,None]).clip(0,255).astype(np.uint8)
    capmask=np.rint(cap*255).astype(np.uint8);cv2.imwrite(str(folder/'sensing-face-alpha.png'),capmask)
    allowed=((oldmask>0)|(rgba[:,:,3]>0)|(capmask>0)).astype(np.uint8)*255
    cv2.imwrite(str(folder/'allowed-change-mask.png'),allowed)
    cv2.imwrite(str(folder/'derived-first.png'),out)
    cv2.imwrite(str(folder/'native-gauge-2x.png'),cv2.resize(out[235:563,345:585],None,fx=2,fy=2,interpolation=cv2.INTER_NEAREST))
    cv2.imwrite(str(folder/'native-sensor-6x.png'),cv2.resize(out[393:428,545:625],None,fx=6,fy=6,interpolation=cv2.INTER_NEAREST))
    shutil.copy2(__file__,folder/'build.py')
    diff=np.any(src!=out,axis=2);assert np.sum(diff&(allowed==0))==0
    provenance={'item':'O-54/00001','author':'/root/pilot_frame_review_c','stage':'Offline derived first photo with explicit amended mapping; unapproved',
        'api_calls':0,'source_photo':str(srcpath),'source_photo_sha256':sha(srcpath),'derived_photo_sha256':sha(folder/'derived-first.png'),
        'original_plan_sha256':sha(item/'plan.json'),'proposed_plan_sha256':sha(folder/'plan.json'),'amendment_sha256':sha(folder/'mapping-amendment.json'),
        'historical_first_photo_prompt_preserved':plan['first_photo_prompt']==old['first_photo_prompt'],
        'paid_initial_candidates_used':3,'new_paid_initial_candidates':0,'calibration':calibration,
        'changed_pixels':int(diff.sum()),'outside_allowed_changed_pixels':int(np.sum(diff&(allowed==0))),
        'old_ink_removal':'Threshold exact dark/red original ink within manually bounded glyph/tick regions, dilate1px for antialiasing, localized radius4 Navier-Stokes reconstruction from neighboring original glass/water pixels.',
        'new_scale':'One physically printed, antialiased dark/red operating gauge, slightly slanted with the photographed front plane. All tick centers use the one fixed calibration.',
        'water_volume_change':False,'sensor_change':'Only small rounded active end surface to an attached cream dielectric face, original luminance/highlight retained with narrow joint; no axis, support, metal shank, cable or controller change.',
        'preflight_sha256':{'geometry':sha(geometry),'mechanism':sha(mechanism)},
        'build_sha256':sha(folder/'build.py'),'masks_sha256':{p.name:sha(p) for p in folder.glob('*mask.png')},
        'alpha_sha256':{p.name:sha(p) for p in folder.glob('*alpha.png')},
        'limits':['Local weak-perspective geometry is a constructive interpretation of a synthetic photograph, not a unique full camera calibration.',
                  'Generic fast capacitive mechanism is supported by primary architecture examples, without identifying the original synthetic capsule as a particular product.',
                  'Both first-photo appearance/calibration and later true water endpoint/full motion require independent actual-media gates.']}
    save(folder/'provenance.json',provenance)
    info=json.loads((item/'input.json').read_text());reqpath=item/'review'/('operating-range-'+a.revision+'-first-b.request.json')
    request={'item':'O-54/00001','stage':'derived_first','attempt':3,'paid_photo_attempt_count_unchanged':True,'derived_revision':'operating-range-'+a.revision,
        'photo':str(folder/'derived-first.png'),'photo_sha256':sha(folder/'derived-first.png'),
        'source':info['source'],'source_sha256':info['source_sha256'],'source_photo':str(srcpath),'source_photo_sha256':sha(srcpath),
        'plan':str(folder/'plan.json'),'plan_sha256':sha(folder/'plan.json'),'active_plan_unchanged':True,
        'mapping_amendment':str(folder/'mapping-amendment.json'),'mapping_amendment_sha256':sha(folder/'mapping-amendment.json'),
        'repair_record':str(folder/'provenance.json'),'repair_record_sha256':sha(folder/'provenance.json'),
        'build':str(folder/'build.py'),'build_sha256':sha(folder/'build.py'),
        'geometry_preflight':str(geometry),'geometry_preflight_sha256':sha(geometry),
        'mechanism_preflight':str(mechanism),'mechanism_preflight_sha256':sha(mechanism),
        'verdict_path':str(item/'review'/('operating-range-'+a.revision+'-first-b.verdict.json')),
        'review_checks':['Explicit operating-range amendment preserves source37→58/trip47 and historical failed capacity contract.',
            'Actual initial front meniscus unchanged at450 and printed37 matches it; fixed0MIN544.35/100MAX289.35 make every tick consistent.',
            'All original contradictory glyphs/ticks/red threshold line are removed with no visible ghosts or damaged water/glass.',
            'One scale is legible and looks physically printed, including37/47/58 and both endpoint labels.',
            'Small cream sensing face is attached, shaded and plausible; metal body, depth, support, cable and all other apparatus stay unchanged.',
            'Initial sensing face has a plausible dry depth clearance; actual47 is taught to the fixed front-gauge plane, not equated with axis y.',
            'No water-volume change, no new stream, no green indicator, no hand; detailed background unchanged.',
            'First-photo approval only; endpoint must physically raise water/refraction and video must show causal inflow and automatic threshold.']}
    save(reqpath,request)
    print(json.dumps({'folder':str(folder),'request':str(reqpath),'photo_sha256':sha(folder/'derived-first.png'),'plan_sha256':sha(folder/'plan.json'),'changed_pixels':int(diff.sum())}))


if __name__=='__main__':main()
