#!/usr/bin/env python3
"""Offline rounded-shell support audit; no image/API/job or active state writes."""
import argparse,hashlib,json,shutil,sys
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from run_omni_round10_codex import save

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--item',type=Path,required=True);ap.add_argument('--revision',default='c1');args=ap.parse_args();item=args.item.resolve()
    sys.path.insert(0,'/tmp/vbvr-physics-validation');import pybullet as pb
    out=item/'review'/('rounded-endpoint-support-'+args.revision);out.mkdir(exist_ok=False)
    lp=item/'review/c3-geometry-preflight-c/compact-layout-contact-report.json';pp=item/'review/endpoint-plan-proposed-c2/settled-pose-evidence.json'
    layout=json.loads(lp.read_text());guide=json.loads(pp.read_text());W=.075;T=layout['phone_thickness_over_width']*W;H=layout['phone_height_over_width']*W;r=.0875*W
    dims_path=lp.parent/'independent-contact-recompute-a.json';relative_dims=json.loads(dims_path.read_text())['results']['approx_actual_donor_dimensions']['relative_width_height']
    M=np.column_stack((layout['camera_ground_projection'],layout['height_projection']))/W;origin=np.asarray(layout['camera_origin_px'])
    perimeter=[]
    for (cx,cz),(a0,a1) in zip([(-W/2+r,-H/2+r),(W/2-r,-H/2+r),(W/2-r,H/2-r),(-W/2+r,H/2-r)],[(180,270),(270,360),(0,90),(90,180)]):
        for ang in np.linspace(a0,a1,17):perimeter.append([cx+r*np.cos(np.deg2rad(ang)),cz+r*np.sin(np.deg2rad(ang))])
    vertices=np.asarray([[x,y,z] for x,z in perimeter for y in [-T/2,T/2]])
    physical_vertices={name:vertices*np.array([sc[0],1,sc[1]]) for name,sc in relative_dims.items()}
    results={}
    for mode in ['settle_original_endpoint','single_start_push_from_initial']:
        cid=pb.connect(pb.DIRECT);pb.setTimeStep(1/480);pb.setGravity(0,0,-9.81);pb.setPhysicsEngineParameter(numSolverIterations=100,deterministicOverlappingPairs=1)
        floor=pb.createMultiBody(baseMass=0,baseCollisionShapeIndex=pb.createCollisionShape(pb.GEOM_BOX,halfExtents=[1,1,.02]),basePosition=[0,0,-.02]);pb.changeDynamics(floor,-1,lateralFriction=.7,restitution=0)
        ids={}
        for name,node in layout['nodes'].items():
            shape=pb.createCollisionShape(pb.GEOM_MESH,vertices=physical_vertices[name].tolist())
            if mode=='settle_original_endpoint':pos=guide['nodes'][name]['position_m'];quat=guide['nodes'][name]['quaternion_xyzw']
            else:pos=[node['xy'][0]*W,node['xy'][1]*W,H*relative_dims[name][1]/2+.00001];quat=pb.getQuaternionFromEuler([0,0,node['yaw_rad']])
            ids[name]=pb.createMultiBody(baseMass=.190,baseCollisionShapeIndex=shape,basePosition=pos,baseOrientation=quat)
            pb.changeDynamics(ids[name],-1,lateralFriction=.7,rollingFriction=.0001,spinningFriction=.0001,restitution=.02,linearDamping=.015,angularDamping=.015,collisionMargin=0)
        rev={v:k for k,v in ids.items()};rev[floor]='TABLE';first_contacts={};first_tilts={};start_contacts=[];trajectory=[]
        pb.performCollisionDetection()
        for contact in pb.getContactPoints():
            start_contacts.append({'a':rev.get(contact[1]),'b':rev.get(contact[2]),'a_point_m':list(contact[5]),'b_point_m':list(contact[6]),'distance_m':contact[8]})
        for frame in range(6*480):
            t=frame/480
            if mode=='single_start_push_from_initial' and t<.06:
                pos=pb.getBasePositionAndOrientation(ids['START'])[0];pb.applyExternalForce(ids['START'],-1,[0,.1,0],[pos[0],pos[1],.85*H],pb.WORLD_FRAME)
            pb.stepSimulation()
            for cp in pb.getContactPoints():
                a,b=rev.get(cp[1]),rev.get(cp[2]);key='|'.join(sorted([a,b]));first_contacts.setdefault(key,t)
            current={}
            for name,bid in ids.items():
                pos,q=pb.getBasePositionAndOrientation(bid);R=Rotation.from_quat(q).as_matrix();tilt=float(np.degrees(np.arccos(np.clip(R[2,2],-1,1))))
                if tilt>5:first_tilts.setdefault(name,t)
                if frame%12==0:current[name]={'position_m':list(pos),'quaternion_xyzw':list(q),'tilt_deg':tilt}
            if current:trajectory.append({'time_s':t,'nodes':current})
        final={}
        for name,bid in ids.items():
            pos,q=pb.getBasePositionAndOrientation(bid);v,omega=pb.getBaseVelocity(bid);R=Rotation.from_quat(q).as_matrix();world=physical_vertices[name]@R.T+pos
            original=guide['nodes'][name];pixel_delta=M@(np.asarray(pos)-original['position_m'])
            final[name]={'position_m':list(pos),'quaternion_xyzw':list(q),'tilt_deg':float(np.degrees(np.arccos(np.clip(R[2,2],-1,1)))),'speed_m_s':float(np.linalg.norm(v)),'angular_speed_rad_s':float(np.linalg.norm(omega)),
                'minimum_height_m':float(world[:,2].min()),'projected_center_px':(origin+M@pos).tolist(),'projected_center_delta_from_box_guide_px':pixel_delta.tolist(),'projected_hull_points_px':(origin+world@M.T).tolist()}
        contacts=[]
        for cp in pb.getContactPoints():
            contacts.append({'a':rev.get(cp[1]),'b':rev.get(cp[2]),'a_point_m':list(cp[5]),'b_point_m':list(cp[6]),'distance_m':cp[8],'normal_force_N':cp[9],'a_pixel':(origin+M@cp[5]).tolist(),'b_pixel':(origin+M@cp[6]).tolist()})
        graph=[]
        for edge in layout['source_graph_contacts']:
            a,b=edge['source'],edge['target'];tc=first_contacts.get('|'.join(sorted([a,b])));tt=first_tilts.get(b)
            graph.append({'source':a,'target':b,'contact_s':tc,'target_5deg_s':tt,'precedes_tilt':tc is not None and tt is not None and tc<=tt+1/480})
        result={'mode':mode,'initial_contacts':start_contacts,'final':final,'final_contacts':contacts,'first_contacts':first_contacts,'first_tilts':first_tilts,'graph':graph,
            'standing':[n for n,x in final.items() if x['tilt_deg']<5],'fallen':[n for n,x in final.items() if 70<x['tilt_deg']<115],
            'A3_phone_contacts':[key for key in first_contacts if 'A3' in key.split('|') and 'TABLE' not in key.split('|')]}
        results[mode]=result;save(out/(mode+'.json'),result);save(out/(mode+'-trajectory.json'),trajectory);pb.disconnect(cid)
    shutil.copy2(__file__,out/'build.py');save(out/'report.json',{'stage':'Rounded-shell diagnostic, not actual photograph approval','api_calls':0,'layout_sha256':sha(lp),'box_guide_sha256':sha(pp),'build_sha256':sha(out/'build.py'),
        'dimensions_m':{'width':W,'height':H,'thickness':T,'corner_radius':r},'per_phone_relative_width_height':relative_dims,'actual_dimension_evidence_sha256':sha(dims_path),'collision':'convex rounded rectangle prism, original photographed width/height factors retained per body,17vertices per corner per depth plane, collisionMargin=0','uniform_mass_kg':.190,'friction':.7,'timestep':1/480,'results':results,
        'limits':['Geometric and mass/light calibration remain approximate; this refines rectangular box corners to the same rounded silhouette used by the photographic composite.','Settling from the old endpoint alone does not establish initial motion causality; a separate single START push case is included.','No plan, job, claim, approval or budget is changed.']})
    print(out)

if __name__=='__main__':main()
