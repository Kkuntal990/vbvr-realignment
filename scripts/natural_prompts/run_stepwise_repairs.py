"""Isolated, resumable repair campaign: composed anchors, per-action Omni, agent gates.
Source themes and campaign files are read-only. All image/video calls are receipted.
"""
from __future__ import annotations
import argparse, fcntl, hashlib, importlib.util, json, logging, os, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import cv2
import numpy as np
import eval500_protocol as protocol
from run_omni_round10_codex import API, Hold, RetryLater, read, save, digest, frame_samples

BASE=Path(__file__).resolve().parents[2]
ROOT=BASE/'outputs/omni-photoreal/runs/codex-stepwise-repair-20261005'
CLIENT_PATH=BASE/'outputs/omni-photoreal/runs/codex20-three-frame-20261002/provenance/source_snapshot/think_gen/omni_photoreal/client.py'
LOG=logging.getLogger('stepwise-repair')
ACTOR='the same adult right hand with natural light tan skin, short clean nails, no rings or bracelets, and a bare forearm with no visible sleeve'

class RepairAPI(API):
    """Keep a busy continuation's backoff local; fresh calls have succeeded beside it.

    Temporary 503 overload retries use intervals up to three minutes. A 429
    retains the original global backoff, and uncertain POSTs are never resent.
    """
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.model_cooldowns={}
        for p in self.root.glob('*/*/calls/*/call.json'):
            r=read(p,{});b=read(p.parent/'request.json',{})
            if r.get('state')!='retry' or r.get('retry_at',0)<=time.time() or r.get('status')==429:continue
            r=self.cap_overload_retry(p.parent,r)
            if r.get('status')==503 and self.policy.get('503_backoff_scope')=='request':continue
            if r.get('status')==503 and b.get('previous_interaction_id'):continue
            model=b.get('model');old=self.model_cooldowns.get(model,(0,''))
            at=r['retry_at']
            if r.get('status')==503:
                # The request retains its full exponential backoff. Other
                # requests wait at least a minute after the overloaded reply.
                failure_time=(p.parent/f"failure-{r.get('posts',0):02d}.json").stat().st_mtime
                at=min(at,failure_time+60)
            if at>old[0]:self.model_cooldowns[model]=(at,r.get('error','Provider cooldown'))

    def cap_overload_retry(self,folder,r):
        failure=folder/f"failure-{r.get('posts',0):02d}.json"
        if r.get('state')=='retry' and r.get('status')==503 and failure.exists():
            cap=failure.stat().st_mtime+180
            if r.get('retry_at',0)>cap:
                r.setdefault('scheduler_adjustments',[]).append({'old_retry_at':r['retry_at'],'new_retry_at':cap,
                    'reason':'Cap temporary503 overload intervals at3min; successful unrelated requests show service remains available.429 and unknown outcomes unchanged.'})
                r['retry_at']=cap;save(folder/'call.json',r)
        return r

    def _call(self,folder,body,kind='json',key_name=None):
        try:return super()._call(folder,body,kind,key_name)
        except RetryLater as exc:
            r=read(folder/'call.json',{})
            previous_retry=r.get('retry_at')
            r=self.cap_overload_retry(folder,r)
            if body.get('previous_interaction_id') and r.get('state')=='retry' and r.get('status')==503:
                at,_=self.model_cooldowns.get(body['model'],(0,''))
                if at==previous_retry:self.model_cooldowns.pop(body['model'],None)
            elif r.get('state')=='retry' and r.get('status')==503:
                at,reason=self.model_cooldowns.get(body['model'],(0,''))
                if at==previous_retry:
                    if self.policy.get('503_backoff_scope')=='request':
                        self.model_cooldowns.pop(body['model'],None)
                    else:self.model_cooldowns[body['model']]=(min(at,time.time()+60),reason)
            if r.get('status')==503:
                raise RetryLater(str(exc),max(r.get('retry_at',0),self.cooldown_at,self.model_cooldowns.get(body['model'],(0,''))[0])) from None
            raise

def load_client():
    spec=importlib.util.spec_from_file_location('stepwise_frozen_client',CLIENT_PATH)
    c=importlib.util.module_from_spec(spec);sys.modules[spec.name]=c;spec.loader.exec_module(c);return c

def make_api():
    c=load_client();api=RepairAPI(ROOT,c,{'max_concurrent_paid_calls':3,'disabled_key_names':['key-05'],
        'primary_transport_json':'generateContent','primary_transport_image':'generateContent',
        'transport_retry_delays_s':[60,180,600],'provider_failure_pause_s':[900,1800,3600],
        'disk_reserve_bytes':1024**3})
    return c,api

def image_job(c,api,job):
    d=ROOT/job['item'];slot=d/'calls'/job['name'];refs=[d/p if not Path(p).is_absolute() else Path(p) for p in job['refs']]
    prompt=job['prompt'];body=c.image_edit_request(refs,prompt)
    result=api.call(slot,body,'image');out=ROOT/result['path']
    if job.get('output'):
        dst=d/job['output'];dst.parent.mkdir(parents=True,exist_ok=True)
        if not dst.exists():shutil.copy2(out,dst)
        elif digest(dst)!=digest(out):raise Hold(f'Refusing to overwrite independently modified output: {dst}')
    return {'item':job['item'],'job':job['name'],'state':'complete','path':str(out)}

def step_references(d,spec,i):
    """Optional reviewed detail images; never substitute for temporal anchors."""
    refs=spec['steps'][i].get('reference_images',[])
    if not isinstance(refs,list) or len(refs)>2 or any(not isinstance(p,str) for p in refs):
        raise Hold('Each segment permits at most two reviewed image references.')
    root=(d/'design').resolve()
    for name in refs:
        p=Path(name)
        if (p.is_absolute() or '..' in p.parts or p.suffix.lower() not in {'.png','.jpg','.jpeg'}
            or not (root/p).resolve().is_relative_to(root) or not (root/p).is_file()):
            raise Hold('Reference image must be an existing image inside this item design directory.')
    return refs

def hashes(d,spec):
    names=list(spec['frames'])
    for i in range(len(spec['steps'])):names.extend(step_references(d,spec,i))
    return {p:digest(d/'design'/p) for p in dict.fromkeys(names)}

def approved_frames(d,spec):
    g=read(d/'review/keyframes-verdict.json',{})
    return (g.get('approve') is True and bool(g.get('reviewer')) and bool(g.get('evidence'))
        and g.get('frame_sha256')==hashes(d,spec)
        and g.get('steps_sha256')==digest(d/'design/steps.json'))

def segment_binding(d,spec,i):
    plan={'step':spec['steps'][i], 'actor':spec.get('actor',ACTOR)}
    if 'hand_policy' in spec:plan['hand_policy']=spec['hand_policy']
    if spec.get('protocol')==protocol.PROTOCOL:
        plan.update({k:spec[k] for k in ('protocol','category','strategy','source_timing')})
    binding={'start_frame_sha256':digest(d/'design'/spec['frames'][i]),
      'end_frame_sha256':digest(d/'design'/spec['frames'][i+1]),
      'step_plan_sha256':hashlib.sha256(json.dumps(plan,sort_keys=True).encode()).hexdigest(),
      'source_sha256':read(d/'input.json',{}).get('source_sha256')}
    refs=step_references(d,spec,i)
    if refs:binding['reference_image_sha256']={p:digest(d/'design'/p) for p in refs}
    return binding

def segment_matches(d,spec,i,n):
    p=d/f'segments/s{i}_a{n}.mp4';meta=read(p.with_suffix('.json'),{})
    return (p.exists() and meta.get('binding')==segment_binding(d,spec,i) and meta.get('video_sha256')==digest(p))

def preview(d,spec):
    imgs=[]
    for i,p in enumerate(spec['frames']):
        f=cv2.imread(str(d/'design'/p));assert f is not None and f.shape[:2]==(720,1280)
        f=cv2.resize(f,(640,360));f=cv2.copyMakeBorder(f,28,0,0,0,cv2.BORDER_CONSTANT)
        cv2.putText(f,f'{i}: {p}',(8,21),cv2.FONT_HERSHEY_SIMPLEX,.55,(255,255,255),1);imgs.append(f)
    if len(imgs)%2:imgs.append(np.zeros_like(imgs[-1]))
    cv2.imwrite(str(d/'design/keyframes_preview.jpg'),np.vstack([np.hstack(imgs[i:i+2]) for i in range(0,len(imgs),2)]))
    save(d/'review/keyframes-request.json',{'item':str(d.relative_to(ROOT)),
        'input':read(d/'input.json'),'frames':[str(d/'design'/p) for p in spec['frames']],
        'reference_images':{str(i):[str(d/'design'/p) for p in step_references(d,spec,i)]
                            for i in range(len(spec['steps'])) if step_references(d,spec,i)},
        'steps':spec['steps'],'frame_sha256':hashes(d,spec),'steps_sha256':digest(d/'design/steps.json'),
        'verdict_path':str(d/'review/keyframes-verdict.json')})

def current(d,spec):
    n=spec.get('start_round',1);used=[n]*len(spec['steps']);prompts={};modes={}
    while (d/f'review/a{n}.verdict.json').exists():
        v=read(d/f'review/a{n}.verdict.json')
        request=read(d/f'review/a{n}.request.json',{})
        video=d/f'attempts/a{n}.mp4'
        if (not video.exists() or not v.get('reviewer') or not v.get('evidence') or
            not v.get('video_sha256') or v['video_sha256']!=request.get('video_sha256') or
            v['video_sha256']!=digest(video)):
            save(d/'review/verdict-hold.json',{'attempt':n,'reason':'Independent verdict must bind to the actual requested video hash and contain reviewer/evidence.'})
            return None
        passing=(v.get('accept') is True and type(v.get('overall_score')) is int and 4<=v['overall_score']<=5
          and all(type(v.get(k)) is int and 4<=v[k]<=5 for k in ('task_score','physics_score','identity_score','photographic_score','background_score'))
          and not any(x.get('severity') in {'major','critical'} for x in v.get('issues',[]) if isinstance(x,dict)))
        if v.get('accept') is True and not passing:
            save(d/'review/verdict-hold.json',{'attempt':n,'reason':'Acceptance requires all rubric dimensions>=4 and no major issue.'})
            return None
        if spec.get('protocol')==protocol.PROTOCOL:
            try:protocol.validate_final_review(d,n,v)
            except Hold as e:
                save(d/'review/verdict-hold.json',{'attempt':n,'reason':str(e)});return None
        if passing:
            if request.get('keyframes')!=hashes(d,spec) or request.get('steps_sha256')!=digest(d/'design/steps.json'):
                save(d/'review/verdict-hold.json',{'attempt':n,'reason':'Accepted video review refers to different anchor photos or step specification.'})
                return None
            save(d/'final.json',{'status':'accepted','attempt':n,'score':v['overall_score'],'video':f'attempts/a{n}.mp4','review':f'review/a{n}.verdict.json'});return None
        if n>=3:
            candidates=[(read(d/f'review/a{k}.verdict.json').get('overall_score',0),-k) for k in range(1,n+1)]
            best=-max(candidates)[1]
            save(d/'final.json',{'status':'rejected','attempt':best,'score':max(candidates)[0],'video':f'attempts/a{best}.mp4','review':f'review/a{best}.verdict.json'});return None
        retry=read(d/f'review/a{n}.retry.json')
        if not retry:return None
        bad=retry.get('bad_steps',[])
        if (not bad or any(type(i) is not int or not 0<=i<len(spec['steps']) for i in bad)
            or any(not isinstance(retry.get('step_prompts',{}).get(str(i)),str)
                   or not retry['step_prompts'][str(i)].strip()
                   or retry.get('step_modes',{}).get(str(i)) not in {'fresh','previous'} for i in bad)):
            save(d/'review/verdict-hold.json',{'attempt':n,
              'reason':'Retry requires explicit bad_steps, step_prompts and step_modes for every regenerated segment; proposal steps lists are not executable.'})
            return None
        if spec.get('protocol')==protocol.PROTOCOL and (not retry.get('reviewer') or not retry.get('evidence') or retry.get('previous_verdict_sha256')!=digest(d/f'review/a{n}.verdict.json')):
            save(d/'review/verdict-hold.json',{'attempt':n,'reason':'Retry must bind independent reviewer/evidence to the exact previous full-video verdict.'});return None
        for i in retry['bad_steps']:used[i]=n+1
        prompts.update(retry.get('step_prompts',{}));modes.update(retry.get('step_modes',{}));n+=1
    return n,used,prompts,modes

def actor_instruction(spec):
    if spec.get('hand_policy')=='forbid':
        return ' No person, hand or tool enters; motion follows only the reviewed nonhuman physical mechanism. '
    if 'hand_policy' in spec and spec['hand_policy']!='allowed':
        raise Hold('Unknown explicit hand policy.')
    return f' Whenever a hand appears, it is {spec.get("actor",ACTOR)}. '

def segment_job(c,api,d,spec,i,n,prompt,mode='fresh'):
    assert approved_frames(d,spec),'Unapproved or modified frames: no Omni submission'
    if step_references(d,spec,i):
        raise Hold('Provider rejected extra images in image_to_video mode (HTTP400: maximum2 images). Detail-reference packets are audit-only until a supported mode is independently established; no submission.')
    if spec.get('protocol')==protocol.PROTOCOL:
        protocol.validate_spec(d,spec,n);protocol.validate_composition(d,spec)
    slot=d/'calls'/f'step-{i:02}-a{n}'
    text=(prompt.strip()+actor_instruction(spec)+
        'Follow the camera motion explicitly required by this task and segment plan; otherwise keep the camera fixed. '
        'Preserve object identities and unchanging materials/dimensions; any task-required state, optical or deformation change must follow the reviewed physical mechanism. '
        'Object counts change only through the planned physical insertion or removal. '
        'Maintain the planned real physical causes, including gravity, collision or illumination when required. '
        'No cuts, captions, music, unplanned camera changes, identity swaps, uncaused motion or invented objects. '
        'Use Image1 as the first frame and Image2 as the last frame.')
    key=None;requested_mode=mode;fallback=None;binding=segment_binding(d,spec,i)
    if n>1 and mode=='previous':
        previous_n=next((k for k in range(n-1,0,-1) if (d/'calls'/f'step-{i:02}-a{k}'/'result.json').exists()),None)
        prev=read(d/'calls'/f'step-{i:02}-a{previous_n}'/'result.json') if previous_n else None
        if not prev or not prev.get('response_id'):raise Hold('No stored prior interaction available')
        old_binding=read(d/f'segments/s{i}_a{previous_n}.json',{}).get('binding',{})
        if old_binding!=binding:
            mode='fresh';fallback='The prior interaction uses different or unverified endpoint/plan hashes; use the current approved photographs.'
        else:
            text='Revise the previous video clip, preserving its original first and last photographs and duration. Correct only this step as follows. '+text
            body=c.continue_request(prev['response_id'],text);key=prev['key']
    if mode!='previous' or n==1:
        body=c.video_generate_request(d/'design'/spec['frames'][i],text,last=d/'design'/spec['frames'][i+1],duration_s=int(spec['steps'][i].get('seconds',4)))
    if spec.get('protocol')==protocol.PROTOCOL:protocol.video_preflight(body)
    result=api.call(slot,body,'video',key)
    dest=d/'segments'/f's{i}_a{n}.mp4';dest.parent.mkdir(exist_ok=True)
    if not dest.exists():os.link(ROOT/result['path'],dest)
    if digest(dest)!=result['sha256']:raise Hold('Existing segment artifact differs from received result; do not overwrite.')
    save(dest.with_suffix('.json'),{'prompt':text,'step':i,'attempt':n,'mode':mode,'requested_mode':requested_mode,
      'mode_fallback_reason':fallback,'binding':binding,'video_sha256':digest(dest),'api_result':result})
    return {'item':str(d.relative_to(ROOT)),'step':i,'attempt':n,'state':'complete'}

def join(d,spec,n,used):
    for i,a in enumerate(used):
        if not segment_matches(d,spec,i,a):
            raise Hold(f'Segment{i} attempt{a} does not match the approved current endpoints/plan; cannot reuse or relabel it.')
    out=d/f'attempts/a{n}.mp4';out.parent.mkdir(exist_ok=True)
    timing=None
    if spec.get('protocol')==protocol.PROTOCOL:
        timing=protocol.fit_segments(d,spec,[d/f'segments/s{i}_a{a}.mp4' for i,a in enumerate(used)])
    join_binding={'segment_sha256':[digest(d/f'segments/s{i}_a{a}.mp4')for i,a in enumerate(used)],
      'segment_bindings':[segment_binding(d,spec,i)for i in range(len(used))],
      'steps_sha256':digest(d/'design/steps.json'),'join_fade_s':spec.get('join_fade_s',.125),'retimed':False}
    if timing:join_binding.update(timing=timing,retimed=True)
    old=read(d/f'attempts/a{n}.json',{})
    if out.exists() and (old.get('join_binding')!=join_binding or old.get('video_sha256')!=digest(out)):
        raise Hold('Existing joined video has different or unverified provenance; cannot relabel it with current segments/settings.')
    if timing and not out.exists():protocol.render_join(out,timing)
    if not out.exists():
        segs=[d/f'segments/s{i}_a{a}.mp4' for i,a in enumerate(used)]
        ins=[];filters=[];lengths=[]
        for i,p in enumerate(segs):
            ins+=['-i',str(p)];cap=cv2.VideoCapture(str(p));lengths.append(cap.get(cv2.CAP_PROP_FRAME_COUNT)/cap.get(cv2.CAP_PROP_FPS));cap.release()
            filters.append(f'[{i}:v]setpts=PTS-STARTPTS,fps=24,scale=1280:720,setsar=1,settb=1/24[v{i}]')
        last='v0';offset=0;fade=spec.get('join_fade_s',0.125)
        for i in range(1,len(segs)):
            if fade:
                offset+=lengths[i-1]-fade;filters.append(f'[{last}][v{i}]xfade=transition=fade:duration={fade}:offset={offset:.5f}[x{i}]')
            else:filters.append(f'[{last}][v{i}]concat=n=2:v=1:a=0,settb=1/24[x{i}]')
            last=f'x{i}'
        subprocess.run(['ffmpeg','-v','error','-y',*ins,'-filter_complex',';'.join(filters),'-map',f'[{last}]','-an','-c:v','libx264','-crf','18','-pix_fmt','yuv420p',str(out)],check=True)
    grids=frame_samples(out,d/f'review/a{n}-frames',count=max(24,len(used)*8))
    save(d/f'attempts/a{n}.json',{'segments':used,'segment_bindings':[segment_binding(d,spec,i) for i in range(len(used))],
      'frames':hashes(d,spec),'join_fade_s':spec.get('join_fade_s',.125),'retimed':bool(timing),
      'timing':timing,'join_binding':join_binding,'video_sha256':digest(out)})
    save(d/f'review/a{n}.request.json',{'item':str(d.relative_to(ROOT)),'attempt':n,'video':str(out),'video_sha256':digest(out),
       'protocol':spec.get('protocol'),'timing':timing,
       'source':protocol.runtime_info(d)['source'],'task':read(d/'input.json')['task'],'frames':[str(p) for p in grids],'keyframes':hashes(d,spec),
       'reference_images':{str(i):[str(d/'design'/p) for p in step_references(d,spec,i)]
                           for i in range(len(spec['steps'])) if step_references(d,spec,i)},
       'steps':spec['steps'],'delivered_prompts':[read(d/f'segments/s{i}_a{a}.json',{}).get('prompt')for i,a in enumerate(used)],
       'steps_sha256':digest(d/'design/steps.json'),'segments':[str(d/f'segments/s{i}_a{a}.mp4') for i,a in enumerate(used)],'verdict_path':str(d/f'review/a{n}.verdict.json')})
    return out

def overview():
    result=[]
    for inp in sorted(ROOT.glob('*/*/input.json')):
        d=inp.parent;spec=read(d/'design/steps.json');final=read(d/'final.json')
        result.append({'item':str(d.relative_to(ROOT)),'frames':len(spec['frames']) if spec else 0,
           'frames_approved':approved_frames(d,spec) if spec else False,'segments':len(list(d.glob('segments/*.mp4'))),
           'videos':len(list(d.glob('attempts/a*.mp4'))),'final':final})
    save(ROOT/'status.json',{'updated_at':time.time(),'items':result});return result

def live_videos(items=None):
    """A slow request does not stall completed-video review or unrelated ready jobs."""
    c,api=make_api();lock=(ROOT/'.videos.lock').open('w');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    active={};last_overview=0
    with ThreadPoolExecutor(max_workers=3) as pool:
        while True:
            for key,f in list(active.items()):
                if not f.done():continue
                try:print(json.dumps(f.result()),flush=True)
                except RetryLater as e:print(json.dumps({'job':key,'state':'cooldown','error':str(e),'retry_at':e.at}),flush=True)
                except Hold as e:
                    save(ROOT/key.rsplit('/',1)[0]/'generation-hold.json',{'job':key,'reason':str(e),'time':time.time()})
                    print(json.dumps({'job':key,'state':'held','error':str(e)}),flush=True)
                except Exception as e:print(json.dumps({'job':key,'state':'error','error':repr(e)}),flush=True)
                del active[key]
            for p in sorted(ROOT.glob('*/*/design/steps.json')):
                d=p.parent.parent;item=str(d.relative_to(ROOT));spec=read(p)
                if items and item not in items:continue
                if (d/'final.json').exists() or not approved_frames(d,spec):continue
                state=current(d,spec)
                if not state:continue
                n,used,prompts,modes=state
                if (d/f'review/a{n}.request.json').exists():continue
                missing=[(i,a) for i,a in enumerate(used) if not(d/f'segments/s{i}_a{a}.mp4').exists()]
                stale=[(i,a)for i,a in enumerate(used) if (d/f'segments/s{i}_a{a}.mp4').exists() and not segment_matches(d,spec,i,a)]
                if stale:
                    save(d/'generation-hold.json',{'reason':'Existing segment endpoints/plan do not match current approved anchors. Re-review affected adjacent segments and allocate corrections in the remaining revision round.','stale_segments':stale,'time':time.time()})
                    continue
                if not missing:
                    try:join(d,spec,n,used)
                    except Hold as e:save(d/'generation-hold.json',{'reason':str(e),'time':time.time()})
                    continue
                for i,a in missing:
                    if len(active)>=3:break
                    key=f'{item}/step-{i:02}-a{a}'
                    if key in active:continue
                    receipt=read(d/'calls'/f'step-{i:02}-a{a}'/'call.json',{})
                    # Preserve uncertain calls and complete cooldown intervals.
                    if receipt.get('state') in {'submitting','received','unknown','invalid'}:continue
                    if receipt.get('state')=='fatal' and not (d/'review/request-amendments'/f'step-{i:02}-a{a}.json').exists():continue
                    now=time.time()
                    if max(receipt.get('retry_at',0),api.cooldown_at,api.model_cooldowns.get('gemini-omni-1.1-flash',(0,''))[0])>now:continue
                    if (ROOT/'.defer-submissions').exists():continue
                    active[key]=pool.submit(segment_job,c,api,d,spec,i,a,prompts.get(str(i),spec['steps'][i]['prompt']),modes.get(str(i),'fresh'))
            if time.time()-last_overview>15:overview();last_overview=time.time()
            time.sleep(5)

def run(kind,watch=False,items=None):
    c,api=make_api();lock=(ROOT/f'.{kind}.lock').open('w');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    while True:
        tasks=[];waiting=False
        if kind=='images':
            for j in read(ROOT/'image-jobs.json',[]):
                if items and j['item'] not in items:continue
                if read(ROOT/j['item']/'calls'/j['name']/'call.json',{}).get('state')=='complete':continue
                tasks.append(lambda j=j:image_job(c,api,j))
        else:
            for p in sorted(ROOT.glob('*/*/design/steps.json')):
                d=p.parent.parent;key=str(d.relative_to(ROOT));spec=read(p)
                if items and key not in items:continue
                if not approved_frames(d,spec) or (d/'final.json').exists():continue
                state=current(d,spec)
                if not state:continue
                n,used,prompts,modes=state
                if (d/f'review/a{n}.request.json').exists():continue
                missing=[]
                for i,a in enumerate(used):
                    if not (d/f'segments/s{i}_a{a}.mp4').exists():missing.append((i,a))
                if not missing:join(d,spec,n,used)
                for i,a in missing:
                    prompt=prompts.get(str(i),spec['steps'][i]['prompt']);mode=modes.get(str(i),'fresh')
                    tasks.append(lambda d=d,spec=spec,i=i,a=a,prompt=prompt,mode=mode:segment_job(c,api,d,spec,i,a,prompt,mode))
        with ThreadPoolExecutor(max_workers=3) as pool:
            fs=[pool.submit(f) for f in tasks]
            for f in as_completed(fs):
                try:print(json.dumps(f.result()),flush=True)
                except RetryLater as e:waiting=True;print(json.dumps({'state':'cooldown','error':str(e),'retry_at':e.at}),flush=True)
                except Hold as e:print(json.dumps({'state':'held','error':str(e)}),flush=True)
                except Exception as e:print(json.dumps({'state':'error','error':repr(e)}),flush=True)
        overview()
        if not watch:break
        time.sleep(30)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['images','videos','status','previews']);p.add_argument('--watch',action='store_true');p.add_argument('--items',nargs='+');a=p.parse_args();logging.basicConfig(level=logging.INFO,format='%(asctime)s %(message)s')
    if a.command=='status':print(json.dumps(overview(),indent=2))
    elif a.command=='previews':
        for s in ROOT.glob('*/*/design/steps.json'):preview(s.parent.parent,read(s))
    elif a.command=='videos' and a.watch:live_videos(a.items)
    else:run(a.command,a.watch,a.items)
