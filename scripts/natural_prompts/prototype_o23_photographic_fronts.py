#!/usr/bin/env python3
"""Bounded offline material/pose proof using existing photographed endpoint donor pixels.

This is deliberately a construction diagnostic, not an approved endpoint or a job.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

import cv2
import numpy as np
from PIL import Image,ImageDraw
from scipy.spatial.transform import Rotation

from run_omni_round10_codex import save


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--item',type=Path,required=True)
    ap.add_argument('--revision',default='c1');args=ap.parse_args();item=args.item.resolve()
    p=item/'review'/('photographic-front-prototype-'+args.revision);p.mkdir(parents=True,exist_ok=False)
    rawpath=item/'design/repairs/endpoint-01.png';raw=cv2.imread(str(rawpath));first=cv2.imread(str(item/'design/natural_first.png'))
    layout_path=item/'review/a2-closer-full-preflight-c-v3/full-layout-contact-report.json'
    poses_path=item/'review/a2-closer-full-preflight-c-v3/nominal-settled-pose-guide.json'
    layout=json.loads(layout_path.read_text());poses=json.loads(poses_path.read_text())
    W=.075;T=.08*W;H=layout['phone_height_over_width']*W
    M=np.column_stack((np.asarray(layout['camera_ground_projection']),layout['height_projection']))/W
    origin=np.asarray(layout['camera_origin_px']);eye=np.cross(M[0],M[1]);eye/=np.linalg.norm(eye)
    if eye[2]<0:eye=-eye
    # Source quadrilateral order: physical bottom-left,bottom-right,top-right,top-left.
    quad=np.float32([[706.5,233],[785,181],[572,84],[497,139]])
    texw,texh=400,824
    uv=np.float32([[0,0],[texw-1,0],[texw-1,texh-1],[0,texh-1]])
    rectH=cv2.getPerspectiveTransform(quad,uv)
    texture=cv2.warpPerspective(raw,rectH,(texw,texh),flags=cv2.INTER_CUBIC)
    cv2.imwrite(str(p/'START-front-rectified.png'),texture)
    # Rounded mask follows the photographed shell; no donor scene or neighboring phone is admitted.
    alpha=Image.new('L',(texw,texh));dr=ImageDraw.Draw(alpha);dr.rounded_rectangle((0,0,texw-1,texh-1),radius=35,fill=255)
    alpha=np.asarray(alpha).copy()
    # Exclude photographed wood leaked into the extrapolated rounded corners.
    tb,tg,tr=[texture[:,:,i].astype(float) for i in range(3)]
    wood_leak=((tr>tg+12)&(tg>tb+15)&(alpha>0)).astype(np.uint8)*255
    texture=cv2.inpaint(texture,wood_leak,3,cv2.INPAINT_NS)
    cv2.imwrite(str(p/'START-front-rectified.png'),texture)
    cv2.imwrite(str(p/'START-front-alpha.png'),alpha)
    # Use original-scale photographed wood only for this isolated material test.
    wood_path=item/'design/a2-b3-repair-c6/rebuilt-unshadowed-tabletop.png'
    scale=2;rw,rh=1280*scale,720*scale
    canvas=cv2.resize(cv2.imread(str(wood_path)),(rw,rh),interpolation=cv2.INTER_CUBIC).astype(float)
    zbuf=np.full((rh,rw),-np.inf)
    yy,xx=np.mgrid[:rh,:rw]
    def project(points):return (origin+np.asarray(points)@M.T)*scale
    def polygon_surface(points,color=None,rgb=None,al=None):
        xy=project(points);dep=np.asarray(points)@eye
        coeff=np.linalg.lstsq(np.column_stack((xy,np.ones(len(xy)))),dep,rcond=None)[0]
        depth=xx*coeff[0]+yy*coeff[1]+coeff[2]
        mask=np.zeros((rh,rw),np.uint8);cv2.fillConvexPoly(mask,np.rint(xy).astype(np.int32),255)
        mask=mask.astype(float)/255
        if al is not None:mask*=al
        visible=(depth>=zbuf-1e-7)&(mask>0)
        a=mask*visible
        nonlocal canvas
        layer=np.asarray(color) if rgb is None else rgb
        canvas=canvas*(1-a[:,:,None])+layer*a[:,:,None]
        zbuf[visible]=depth[visible]
    names=['START','T1','T2']
    perimeters={};surface_records=[]
    # Actual photographed top-cap materials from the corresponding ORIGINAL upright identities.
    # These caps become the near thickness faces after falling; do not transplant a bottom charging port there.
    top_boxes={'START':[598,36,687,41],'T1':[598,118,686,125],'T2':[596,208,690,214]}
    top_material={n:first[b[1]:b[3],b[0]:b[2]].astype(float) for n,b in top_boxes.items()}
    side_quad=np.float32([[706.5,233],[497,139],[493,150],[703,248]])
    side_uv=np.float32([[0,0],[0,texh-1],[59,texh-1],[59,0]])
    side_texture=cv2.warpPerspective(raw,cv2.getPerspectiveTransform(side_quad,side_uv),(60,texh),flags=cv2.INTER_CUBIC).astype(float)
    cv2.imwrite(str(p/'photographic-long-side.png'),np.uint8(np.clip(side_texture,0,255)))
    # Separate a photographed broad reflected environment strip from case-local texture/shape.
    # All screens sample one image/world direction; rotating a case does not rotate this reflection band.
    reflection=cv2.GaussianBlur(texture.astype(float),(0,0),35)[:,95:305].mean(axis=1)
    q=np.clip(((xx/scale)*.32+(yy/scale)-170)/600,0,1)*(texh-1)
    world_reflection=np.stack([np.interp(q,np.arange(texh),reflection[:,c]) for c in range(3)],axis=-1)
    inner=Image.new('L',(texw,texh));ImageDraw.Draw(inner).rounded_rectangle((25,25,texw-26,texh-70),radius=30,fill=255)
    glass=np.asarray(inner).astype(float)/255
    glass=cv2.GaussianBlur(glass,(0,0),3)
    local_smooth=cv2.GaussianBlur(texture.astype(float),(0,0),35)
    local_detail=(texture.astype(float)-local_smooth)*.7
    # Preserve actual floor-relative short shadows; this is a construction scene without the other support phones yet.
    groundM=np.asarray(layout['camera_ground_projection'])/W
    cast_per_m=np.linalg.solve(groundM,np.array([-185.,24.]))/H
    shadow=np.zeros((rh,rw),np.float32)
    for name in names:
        row=poses['nodes'][name];R=Rotation.from_quat(row['quaternion_xyzw']).as_matrix();pos=np.asarray(row['position_m'])
        corners=np.asarray([[x*W/2,y*T/2,z*H/2] for x in [-1,1] for y in [-1,1] for z in [-1,1]])@R.T+pos
        ground=corners[:,:2]+corners[:,2,None]*cast_per_m
        points=(origin+ground@groundM.T)*scale
        mask=np.zeros((rh,rw),np.uint8);cv2.fillConvexPoly(mask,cv2.convexHull(np.rint(points).astype(np.int32)),255)
        shadow=np.maximum(shadow,cv2.GaussianBlur(mask.astype(np.float32)/255,(0,0),1.5*scale)*.25)
    canvas*=1-shadow[:,:,None]
    for name in names:
        row=poses['nodes'][name];R=Rotation.from_quat(row['quaternion_xyzw']).as_matrix();pos=np.asarray(row['position_m'])
        front_local=np.array([[-W/2,-T/2,-H/2],[W/2,-T/2,-H/2],[W/2,-T/2,H/2],[-W/2,-T/2,H/2]])
        face=front_local@R.T+pos;target=project(face).astype(np.float32)
        hom=cv2.getPerspectiveTransform(uv,target)
        material=texture.astype(float).copy()
        rim_green=(material[:,:,1]>material[:,:,2]+3)&(material[:,:,1]>material[:,:,0]+2)
        if name!='START':
            target_color=np.median(top_material[name].reshape(-1,3),axis=0)
            source_color=np.median(material[rim_green],axis=0)
            material[rim_green]*=target_color/source_color
        rgb=cv2.warpPerspective(material,hom,(rw,rh),flags=cv2.INTER_CUBIC)
        a=cv2.warpPerspective(alpha.astype(float)/255,hom,(rw,rh),flags=cv2.INTER_LINEAR)
        glass_alpha=cv2.warpPerspective(glass,hom,(rw,rh),flags=cv2.INTER_LINEAR)
        detail=cv2.warpPerspective(local_detail,hom,(rw,rh),flags=cv2.INTER_CUBIC)
        rgb=rgb*(1-glass_alpha[:,:,None])+(world_reflection+detail)*glass_alpha[:,:,None]
        # Rounded physical perimeter and separate thin side faces; the interior is never stretched into thickness.
        radius=.0875*W;corners=[(-W/2+radius,-H/2+radius),(W/2-radius,-H/2+radius),(W/2-radius,H/2-radius),(-W/2+radius,H/2-radius)]
        angles=[(180,270),(270,360),(0,90),(90,180)]
        perimeter=[]
        for (cx,cz),(a0,a1) in zip(corners,angles):
            for ang in np.linspace(a0,a1,9):perimeter.append([cx+radius*np.cos(np.deg2rad(ang)),cz+radius*np.sin(np.deg2rad(ang))])
        perimeter=np.asarray(perimeter)
        base=np.median(top_material[name].reshape(-1,3),axis=0)
        for i in range(len(perimeter)):
            c1=perimeter[i];c2=perimeter[(i+1)%len(perimeter)]
            local=np.array([[c1[0],-T/2,c1[1]],[c2[0],-T/2,c2[1]],[c2[0],T/2,c2[1]],[c1[0],T/2,c1[1]]])
            world=local@R.T+pos
            normal=-np.cross(world[1]-world[0],world[2]-world[0]);normal/=np.linalg.norm(normal)
            if normal@eye<=0:continue
            light=np.array([.8,-.2,1.]);light/=np.linalg.norm(light)
            tone=np.clip((.60+.40*max(0,normal@light))/(.60+.40*light[2]),.55,1.2)
            side_xy=project(world).astype(np.float32)
            if abs((c1[1]+c2[1])/2) > H/2-radius*1.1:
                source=top_material[name]
                sw,sh=source.shape[1],source.shape[0]
                source_quad=np.float32([[(c1[0]/W+.5)*(sw-1),0],[(c2[0]/W+.5)*(sw-1),0],[(c2[0]/W+.5)*(sw-1),sh-1],[(c1[0]/W+.5)*(sw-1),sh-1]])
            else:
                source=side_texture.copy();sw,sh=source.shape[1],source.shape[0]
                if name!='START':source*=base/np.median(top_material['START'].reshape(-1,3),axis=0)
                source_quad=np.float32([[0,(c1[1]/H+.5)*(sh-1)],[0,(c2[1]/H+.5)*(sh-1)],[sw-1,(c2[1]/H+.5)*(sh-1)],[sw-1,(c1[1]/H+.5)*(sh-1)]])
            if cv2.contourArea(source_quad)>1e-4:
                hs=cv2.getPerspectiveTransform(source_quad,side_xy)
                side_rgb=cv2.warpPerspective(source* tone,hs,(rw,rh),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
                polygon_surface(world,rgb=side_rgb)
            else:polygon_surface(world,color=np.clip(base*tone,0,255))
        polygon_surface(face,rgb=rgb,al=np.clip(a,0,1))
        surface_records.append({'phone':name,'source_top_plane_quad':quad.tolist(),'target_front_plane_quad':target.tolist(),
                                'front_homography_at_render_scale':hom.tolist(),'pose':row,'original_top_cap_box':top_boxes[name],'top_cap_base_BGR':base.tolist()})
    canvas=cv2.resize(np.clip(canvas,0,255).astype(np.uint8),(1280,720),interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(p/'material-pose-proof.png'),canvas)
    cv2.imwrite(str(p/'material-pose-proof-native4x.png'),cv2.resize(canvas[210:550,565:735],None,fx=3,fy=3,interpolation=cv2.INTER_NEAREST))
    shutil.copy2(__file__,p/'build.py')
    save(p/'provenance.json',{'stage':'Central three-phone material/overlap construction proof only; full support neighbors not yet drawn, no endpoint approval',
        'api_calls':0,'author':'/root/pilot_frame_review_c','raw_donor_sha256':sha(rawpath),'approved_first_sha256':sha(item/'design/natural_first.png'),
        'layout_sha256':sha(layout_path),'poses_sha256':sha(poses_path),'photographed_wood_sha256':sha(wood_path),'build_sha256':sha(p/'build.py'),
        'render_scale':scale,'source_side_quad':side_quad.tolist(),'surface_records':surface_records,
        'reflection_method':'Separate broad photographed environment strip sampled along one shared image/world direction, preserving local device texture independently of case yaw.',
        'limits':['Three central phones are tested. The full physical endpoint also needs the branch neighbors supporting T2, original A3, all eight fallen identities and consistent scene restoration.',
            'Thin top caps use the corresponding original upright phone cap pixels; long sides use the photographed green side template with measured gray material normalization, approximate common-light diffuse change.',
            'Shared reflection treatment is a bounded photographic approximation, not a calibrated environment map or ray tracer. Inspect actual highlight and material continuity.',
            'No extra identity, new endpoint call, active plan/queue/step or approval is produced.']})
    print(p)


if __name__=='__main__':main()
