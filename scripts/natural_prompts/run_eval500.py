#!/usr/bin/env python3
"""Resumable canonical 500-item photo/atomic-action campaign with independent agent gates.

prepare is offline. work performs the authorized planning/image calls, stops at agent gates,
and continues approved items to composed anchors. videos delegates to the audited step runner.
No unknown POST is automatically replayed. All imported/source campaigns are read-only.
"""
from __future__ import annotations
import argparse, copy, csv, fcntl, hashlib, json, logging, os, shutil, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2
import numpy as np
import run_stepwise_repairs as stepwise
from run_omni_round10_codex import read,save,digest,Hold,RetryLater,frame_samples
from eval500_prompts import PLAN_PROMPT,PLAN_SCHEMA,ANCHOR_PROMPT,ANCHOR_SCHEMA,FRAME_REVIEW_PROMPT,FRAME_REVIEW_SCHEMA
from omni_budget import reserve, slot_lock, amend_rejected_request, evidence_state, dispatch_held, request_hash
import eval500_protocol as protocol
import eval500_dedupe as dedupe

BASE=Path(__file__).resolve().parents[2]
ROOT=BASE/'outputs/omni-photoreal/runs/codex-eval500-20261005'
BENCH=BASE/'outputs/bench500/vbvr-bench'
NATURAL=BASE/'outputs/natural-eval/hf-44dc965'
LOG=logging.getLogger('eval500')
METHOD_CONFIG=BASE/'configs/omni-eval500-method-v1.json'
BUDGET_ROOT=BASE/'outputs/omni-photoreal/budgets/eval500-method-v1'
POLICY={'max_concurrent_paid_calls':3,'disabled_key_names':['key-05'],
 'primary_transport_json':'generateContent','primary_transport_image':'interactions',
 '503_backoff_scope':'request',
 'transport_retry_delays_s':[60,180,600],'provider_failure_pause_s':[900,1800,3600],
 'disk_reserve_bytes':2*1024**3,'max_quality_attempts':3,'accept_score':4,
 'independent_agent_first_gate':True,'independent_agent_anchor_gate':True,
 'independent_agent_video_gate':True,'family_pilot_before_siblings':True,
 'preserve_source_semantics':True,'force_source_duration':True}

def code_hashes():
    names=['eval500_protocol.py','eval500_stages.py','run_eval500.py','eval500_prompts.py','omni_budget.py','eval500_dedupe.py','run_stepwise_repairs.py',
      'run_omni_round10_codex.py','round11_google_transport.py','round10_codex_prompts.py',
      'round10_codex_quality.py','round11_three_frames.py','supervise_round10_codex.py']
    return {**{n:digest(Path(__file__).parent/n)for n in names},'frozen_client.py':digest(stepwise.CLIENT_PATH)}

def input_hashes():
    files={'family_policy':'review/family-policy-b.json','source_readiness':'review/source-readiness-a.json',
      'source_inventory':'source-inventory.json'}
    values={k:digest(ROOT/v) for k,v in files.items() if (ROOT/v).exists()}
    cfg=read(METHOD_CONFIG,{})
    policy={k:cfg.get(k)for k in ['scope','max_omni_tries','omni_try_unit','max_revision_rounds','source_authority','theme_authority','independent_agent_reviews','acceptance','transport','timing','protocol','strategy','qualification_policy']}
    if cfg.get('protocol')==protocol.PROTOCOL and cfg.get('qualification_cohort'):
        cohort=ROOT/cfg['qualification_cohort']
        if cohort.exists():values['qualification_cohort']=digest(cohort)
    values['method_policy']=hashlib.sha256(json.dumps(policy,sort_keys=True).encode()).hexdigest()
    values['scene_cards']=digest(BASE/'configs/pilot_real/cards.json')
    return values

def keyorder(k):
    f,s=k.split('/'); return (f[0],int(f.split('-')[1]),int(s))

def relsource(p): return str(Path(p).resolve())

def family_references():
    refs={}
    # Current Codex scenes take precedence over the older Blender idea catalog.
    for run in ['codex20-r10-last-20260930','codex20-extra-r10-20261001']:
        for p in (BASE/'outputs/omni-photoreal/runs'/run).glob('*/*/design.json'):
            d=read(p);f=p.parent.parent.name
            state=read(p.parent/'state.json',{})
            photo=(p.parents[2]/state['first']) if state.get('first') else None
            if photo and not photo.exists():photo=None
            refs.setdefault(f,{'design':str(p),'theme':d.get('setting',''),'design_sha256':digest(p),
                              'photo':str(photo) if photo else None})
    for p in (BASE/'outputs/omni-photoreal/runs/codex-stepwise-repair-20261005').glob('*/*/final.json'):
        if read(p).get('status')!='accepted':continue
        f=p.parent.parent.name;photo=p.parent/'design/natural_first.png'
        if photo.exists():refs.setdefault(f,{})['photo']=str(photo)
    return refs

def frame(video,index,out):
    if out.exists():return
    cap=cv2.VideoCapture(str(video));n=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.set(cv2.CAP_PROP_POS_FRAMES,max(0,n-1) if index=='last' else int(index));ok,im=cap.read();cap.release()
    if not ok:raise ValueError(f'Could not read source {video}')
    h,w=im.shape[:2];scale=min(1280/w,720/h);im=cv2.resize(im,(round(w*scale),round(h*scale)))
    canvas=np.full((720,1280,3),235,np.uint8);y=(720-im.shape[0])//2;x=(1280-im.shape[1])//2
    canvas[y:y+im.shape[0],x:x+im.shape[1]]=im;out.parent.mkdir(parents=True,exist_ok=True)
    cv2.imwrite(str(out),canvas)

def prepare():
    ROOT.mkdir(parents=True,exist_ok=True)
    rows=list(csv.DictReader((NATURAL/'metadata.csv').open()));bykey={f"{r['family']}/{r['sample']}":r for r in rows}
    refs=family_references();cards=read(BASE/'configs/pilot_real/cards.json')['cards']
    requests=read(BASE/'outputs/selected-renders-20260921/requests.json')['requests']
    designs={r['family']:r for r in requests if r.get('selection')=='first_choice'}
    inputs=[]
    for v in sorted(BENCH.glob('*/*/*/ground_truth.mp4')):
        f=v.parent.parent.name.split('_')[0];s=v.parent.name;k=f'{f}/{s}';r=bykey[k];nv=NATURAL/r['video']
        assert nv.exists(),nv
        source_sha=digest(v);assert source_sha==r['source_sha256'],k
        assert digest(nv)==r['video_sha256'],k
        recovered=BASE/f'outputs/selected-renders-20260921/input/{k}/input.json'
        inp=read(recovered,{});assert not inp or inp.get('source_sha256')==source_sha,k
        theme_ref=refs.get(f,{})
        data={'item':k,'family':f,'sample':s,'split':v.parents[2].name,
          'source':str(v),'source_sha256':source_sha,'task':(v.parent/'prompt.txt').read_text().strip(),
          'abstract_first':str(v.parent/'first_frame.png'),'abstract_last':str(v.parent/'final_frame.png'),
          'natural_video':str(nv),'natural_video_sha256':r['video_sha256'],
          'natural_prompt':r['prompt'],'design':designs.get(f,{}),'card':cards.get(f'{f}-S1',{}),
          'recovered_input':str(recovered),'recovered_input_sha256':digest(recovered) if recovered.exists() else None,
          'family_reference':theme_ref,'mapping':{},'source_review_status':r['review_status']}
        assert data['task']==r['source_prompt'].strip(),f'Task differs: {k}'
        d=ROOT/k;old=read(d/'input.json')
        if old and old!=data:raise ValueError(f'Immutable source manifest changed: {k}')
        save(d/'input.json',data);inputs.append(data)
    assert len(inputs)==500 and len({x['family']for x in inputs})==100
    inputs.sort(key=lambda x:keyorder(x['item']))
    manifest={'schema':'vbvr-eval500/v1','created_at':time.time(),'scope':'500 canonical benchmark items, one natural video each',
      'method':'reviewed natural photos and per-action composed anchors; atomic Omni clips; full-trajectory agent gate',
      'policy':POLICY,'items':[{k:x[k]for k in ['item','family','sample','split','source_sha256','natural_video_sha256']}for x in inputs]}
    old=read(ROOT/'manifest.json')
    if old:manifest['created_at']=old['created_at']
    save(ROOT/'manifest.json',manifest)
    save(ROOT/'source-inventory.json',{'items':500,'families':100,'source_hashes_verified':500,
      'natural_reference_hashes_verified':500,'split_counts':{x:sum(r['split']==x for r in inputs)for x in sorted({r['split']for r in inputs})},
      'note':'Natural reference metadata is a reference, not approval of photographic generated outputs.'})
    snapshot=ROOT/'provenance';snapshot.mkdir(exist_ok=True)
    for name in code_hashes():
        p=stepwise.CLIENT_PATH if name=='frozen_client.py' else Path(__file__).parent/name
        shutil.copy2(p,snapshot/name)
    save(snapshot/'script-hashes.json',code_hashes())
    save(snapshot/'input-hashes.json',input_hashes())
    status();print(json.dumps({'prepared':500,'families':100}))

def method_policy():
    method=read(METHOD_CONFIG,{})
    if method.get('generation_enabled') is not True:
        raise Hold(method.get('hold_reason','Full-set generation is disabled until method qualification.'))
    if method.get('omni_try_unit') not in {'generation_calls_per_item','candidate_revision_rounds'}:
        raise Hold('The three-try accounting unit has not been established.')
    if method.get('phase')=='qualification':
        if not method.get('qualification_items'):raise Hold('Predeclare qualification items before enabling paid calibration calls.')
        selected=method.get('execution_items')
        if selected is not None and (not isinstance(selected,list) or not selected
            or any(not isinstance(k,str) for k in selected)
            or not set(selected)<=set(method['qualification_items'])):
            raise Hold('The execution subset must be a nonempty subset of the unchanged qualification cohort.')
    elif method.get('phase')=='production':
        if 'execution_items' in method:
            raise Hold('Remove the temporary qualification execution subset before production qualification.')
        report=read(BASE/method.get('production_qualification_report',''),{}) if method.get('production_qualification_report') else {}
        authorized=(report.get('schema')=='vbvr-staged-qualification/v2' and report.get('protocol')==protocol.PROTOCOL
            and report.get('production_authorized') is True and bool(report.get('categories'))) if method.get('protocol')==protocol.PROTOCOL else report.get('qualified') is True
        if not (authorized and report.get('reviewer') and report.get('evidence')
          and report.get('omni_try_unit')==method['omni_try_unit']):
            raise Hold('Production needs an independent qualification report for this budget policy.')
        if method.get('protocol')==protocol.PROTOCOL:
            from eval500_stages import validate_authorization
            validate_authorization(ROOT,ROOT/method['qualification_cohort'],report)
        for name,sha in code_hashes().items():
            if report.get('script_sha256',{}).get(name)!=sha:
                raise Hold(f'Production qualification does not match current code/prompt: {name}')
        if report.get('input_sha256')!=input_hashes():
            raise Hold('Production qualification does not match current method/source/family policies.')
    else:raise Hold('Unknown method phase')
    return method

class EvaluationAPI(stepwise.RepairAPI):
    def call(self,folder,body,kind='json',key_name=None):
        if kind=='video':protocol.video_preflight(body)
        method=method_policy()  # Recheck the live stop switch before every paid operation.
        item=folder.parent.parent
        if (ROOT/'.defer-submissions').exists():raise Hold((ROOT/'.defer-submissions').read_text())
        if method.get('execution_items') is not None and str(item.relative_to(ROOT)) not in method['execution_items']:
            raise Hold('This item is outside the reconciled execution subset; preserve missing or uncertain prior submissions.')
        if kind=='image' and (item/'image-generation-hold.json').exists():
            raise Hold(read(item/'image-generation-hold.json').get('reason','Image generation held after independent review.'))
        if method['phase']=='qualification' and str(item.relative_to(ROOT)) not in method['qualification_items']:
            raise Hold('This item is outside the predeclared qualification cohort.')
        info=read(item/'input.json')
        dedupe.claim(ROOT,info['item'],info['source_sha256'])
        # work/videos may run in separate processes; observe newly recorded429s live.
        for p in ROOT.glob('*/*/calls/*/call.json'):
            receipt=read(p,{})
            if receipt.get('status')==429 and receipt.get('retry_at',0)>self.cooldown_at:
                self.cooldown_at=receipt['retry_at'];self.cooldown_reason=receipt.get('error','Shared429 cooldown')
        if kind=='video':
            protocol.video_preflight(body)
            spec=read(item/'design/steps.json',{})
            if method.get('protocol')==protocol.PROTOCOL:
                protocol.validate_spec(item,spec,int(folder.name.rsplit('-a',1)[1]))
                protocol.validate_composition(item,spec)
                if not stepwise.approved_frames(item,spec):raise Hold('Current photographs and prompt require independent approval.')
                if method['phase']=='production':
                    report=read(BASE/method['production_qualification_report'])
                    if report['categories'].get(spec['category'],{}).get('production_authorized') is not True:
                        raise Hold('This task category has not completed its separate method review.')
            # One canonical logical-slot lock covers immutable correction, reservation AND POST.
            with slot_lock(item,folder.name):
                unresolved=[p for p in (item/'calls').glob('step-*/call.json') if dispatch_held(p.parent)]
                if unresolved:raise Hold('An Omni outcome in this item needs reconciliation before more generation.')
                ledger=BUDGET_ROOT/info['family']/(info['sample']+'.json')
                reserve(item,folder.name,method['omni_try_unit'],method['max_omni_tries'],ledger,info['source_sha256'])
                amend_rejected_request(item,folder,body,self.client)
                reserve(item,folder.name,method['omni_try_unit'],method['max_omni_tries'],ledger,info['source_sha256'])
                try:return super().call(folder,body,kind,key_name)
                finally:reserve(item,folder.name,method['omni_try_unit'],method['max_omni_tries'],ledger,info['source_sha256'])
        if kind=='image' and method.get('protocol')==protocol.PROTOCOL:
            if not (folder.name.startswith('first-') or folder.name.startswith('plate-')):
                raise Hold('v2 forbids generated endpoint edits; only first-photo and clean-background-plate image slots are allowed.')
        return super().call(folder,body,kind,key_name)
    def _call(self,folder,body,kind='json',key_name=None):
        # This runs after acquiring the API semaphore. Observe failures that arose
        # while this independent segment was queued.
        if kind=='video':
            for p in folder.parent.glob('step-*/call.json'):
                if dispatch_held(p.parent):
                    raise Hold('An uncertain or contradictory item outcome appeared while queued; reconcile before dispatch.')
        return super()._call(folder,body,kind,key_name)


def make_api():
    method_policy()
    c=stepwise.load_client();return c,EvaluationAPI(ROOT,c,POLICY)

def first_repair(d):
    repair=read(d/'review/first-repair.json')
    if not repair:return None
    if type(repair.get('original_attempt')) is not int or not 1<=repair['original_attempt']<=3:
        raise Hold('Derived first must identify one of the existing three paid candidates.')
    for key,subdir in [('photo','design'),('verdict','review'),('provenance','design')]:
        value=Path(repair.get(key,''));resolved=(d/value).resolve()
        if value.is_absolute() or '..' in value.parts or not resolved.is_relative_to((d/subdir).resolve()) or not resolved.is_file():
            raise Hold('Derived first paths must exist within the item and preserve originals.')
    parent=d/f"design/first-{repair['original_attempt']:02}.png"
    if repair.get('original_photo_sha256')!=digest(parent):
        raise Hold('Derived first parent no longer matches its preserved original.')
    if (d/repair['photo']).resolve()==parent.resolve():
        raise Hold('Derived first must use a separate artifact, not replace a paid photo.')
    if repair.get('provenance_sha256')!=digest(d/repair['provenance']):
        raise Hold('Derived first provenance changed.')
    return repair

def first_photo(d,n):
    repair=first_repair(d)
    return d/repair['photo'] if repair else d/f'design/first-{n:02}.png'

def first_verdict_path(d,n):
    repair=first_repair(d)
    return d/repair['verdict'] if repair else d/f'review/first-{n:02}.verdict.json'

def first_gate(d,n,plan):
    photo=first_photo(d,n);g=read(first_verdict_path(d,n),{})
    return (g.get('approve') is True and g.get('reviewer') and g.get('evidence') and
      g.get('photo_sha256')==digest(photo) and g.get('plan_sha256')==digest(d/'plan.json') and
      g.get('source_sha256')==read(d/'input.json')['source_sha256'])

def first_candidate(d):
    repair=first_repair(d)
    if repair:return repair['original_attempt']
    for n in range(1,4):
        photo=d/f'design/first-{n:02}.png';v=read(d/f'review/first-{n:02}.verdict.json')
        if not photo.exists() or not v or v.get('approve'):return n
    return 3

def clean_plate_prompt(removal):
    if not isinstance(removal,str) or not removal.strip():
        raise Hold('A clean plate requires explicit removal targets.')
    return ('Edit the supplied photograph into a clean background plate. REMOVE the '
      'specified objects completely, including their own contact and cast shadows. '
      'Reconstruct only the background surface revealed behind them, with matching '
      'texture, perspective and light. Keep all other objects and the camera exactly '
      'unchanged. Do not add, duplicate, move or recolor anything. Do not depict the '
      'listed objects in the result. Return the full photograph, without labels, '
      'arrows, borders or masks. Removal targets and details: '+removal.strip())

def anchor_plan_gate(d):
    g=read(d/'review/anchor-plan.verdict.json',{})
    return (g.get('approve') is True and g.get('reviewer') and g.get('evidence') and
      g.get('anchor_plan_sha256')==digest(d/'anchor-plan.json') and
      g.get('first_photo_sha256')==digest(d/'design/natural_first.png') and
      g.get('source_sha256')==read(d/'input.json')['source_sha256'])

def pending_repair_jobs(d):
    pending=[]
    for job in read(d/'repair-image-jobs.json',[]):
        name=job.get('name','');output=Path(job.get('output',''))
        if (not name.startswith('repair-') or '/' in name or '..' in name or
            output.is_absolute() or '..' in output.parts or
            output.parts[:2]!=('design','repairs')):
            raise Hold('Repair jobs require a new repair-* slot and design/repairs output.')
        result=read(d/'calls'/name/'result.json',{})
        target=d/output
        if not target.exists() or not result or digest(target)!=result.get('sha256'):
            pending.append(job)
    return pending

def repair_image_job(c,api,d,job):
    if read(METHOD_CONFIG,{}).get('protocol')==protocol.PROTOCOL:
        raise Hold('Legacy image-edit repair queue is disabled. Recompose keyframes from the first photograph.')
    n=first_candidate(d)
    if not first_gate(d,n,read(d/'plan.json')):
        raise Hold('Anchor repair requires the current independently approved first photograph.')
    refs=[Path(p) if Path(p).is_absolute() else d/p for p in job['refs']]
    if job.get('ref_sha256')!={str(p):digest(p) for p in refs}:
        raise Hold('Repair reference hashes changed; review the proposed repair before submission.')
    result=api.call(d/'calls'/job['name'],c.image_edit_request(refs,job['prompt']),'image')
    target=d/job['output'];target.parent.mkdir(parents=True,exist_ok=True)
    if not target.exists():shutil.copy2(ROOT/result['path'],target)
    elif digest(target)!=result['sha256']:raise Hold('A repair output was modified; preserve it and use a new derived path.')
    return 'repair_image_ready_for_independent_review'

def first_request_slot(d,n,body,client):
    """A reviewed source correction may supersede a confirmed rejected image request.

    Images are still capped at three returned candidates. Preserve the original
    no-output receipt instead of changing its immutable request or resending it.
    """
    default=f'first-{n:02}'
    gate=read(d/'review/first-request-version.json',{})
    if not gate or gate.get('attempt')!=n:return d/'calls'/default
    name=gate.get('slot','');prior_name=gate.get('prior_slot','')
    import re
    if not re.fullmatch(default+r'-source-v[1-9][0-9]*',name) or not re.fullmatch(default+r'(?:-source-v[1-9][0-9]*)?',prior_name) or name==prior_name:
        raise Hold('First-photo correction uses a distinct owned request version, with the same returned-candidate attempt.')
    prior=d/'calls'/prior_name;r=read(prior/'call.json',{})
    if (r.get('state') not in {'retry','fatal'} or r.get('status') not in {400,500,502,503,504}
        or r.get('response_id') or (prior/'result.json').exists() or list(prior.glob('response*.json'))
        or list(prior.glob('*.png')) or list(prior.glob('*.jpg')) or list(prior.glob('*.jpeg'))):
        raise Hold('A submitted, uncertain or returned image cannot be superseded as a no-output source correction.')
    if (gate.get('approve') is not True or not gate.get('reviewer') or not gate.get('evidence')
        or gate.get('prior_receipt_sha256')!=digest(prior/'call.json')
        or gate.get('prior_request_sha256')!=digest(prior/'request.json')
        or gate.get('plan_sha256')!=digest(d/'plan.json')
        or gate.get('corrected_request_sha256')!=request_hash(client,body)):
        raise Hold('First-photo correction needs exact independent source/plan/request approval.')
    if r.get('retry_at',0)>time.time():raise RetryLater('Wait out the confirmed failure interval before the corrected image request.',r['retry_at'])
    return d/'calls'/name

def validate_action_beats(actions,seconds):
    # A continuous background event and task beats may overlap. Summing their
    # durations falsely rejects valid single takes (e.g. a moving wave + markers).
    if not actions or any(type(a.get('seconds')) not in (int,float) or not 0<a['seconds']<=seconds for a in actions):
        raise Hold('Plan actions need valid positive timing within the requested single take; full timeline is independently reviewed.')

def first_correction(verdict):
    correction=verdict.get('correction') or verdict.get('required_correction')
    if isinstance(correction,list) and all(isinstance(x,str) for x in correction):
        correction=' '.join(correction)
    problems=verdict.get('problems',[])
    if not (isinstance(correction,str) and correction.strip()) and not problems:
        raise Hold('A rejected first photo needs concrete reviewer corrections before another paid candidate.')
    return '\nCorrect these initial-frame defects from the previous attempt: '+str(correction or '')+' '+json.dumps(problems)

def frozen_json_request(client,folder,media,prompt,schema):
    """Keep pending JSON requests immutable across prompt/schema improvements.

    Reconstruct only their inline media, checking the original hashes. Reuse the
    original text/schema/configuration; changed sources require a reviewed slot.
    """
    fresh=client.json_request(media,prompt,schema)
    original=read(folder/'request.json',{})
    if not original:return fresh
    body=copy.deepcopy(original)
    try:
        old_parts=body['input'][0]['content']
        current=[p for p in fresh['input'][0]['content'] if p.get('type')!='text']
        old=[p for p in old_parts if p.get('type')!='text']
        if client.sanitize(current)!=old:raise Hold('Pending JSON request media changed; preserve its original outcome and use a reviewed request version.')
        it=iter(current)
        body['input'][0]['content']=[p if p.get('type')=='text' else next(it) for p in old_parts]
    except (KeyError,IndexError,TypeError) as exc:
        raise Hold('Cannot reconstruct the stored JSON request envelope safely.') from exc
    if client.sanitize(body)!=original:raise Hold('Reconstructed JSON request differs from its preserved request.')
    return body

def native_anchor_spec(spec,declared_space=None):
    """Convert explicitly declared grounding units once; never guess legacy units."""
    space=declared_space or spec.get('coordinate_space')
    result=copy.deepcopy(spec)
    if space is None:return result  # Historical/manual native specs still need the exact agent gate.
    if space=='native_xy_pixels':return result
    if space!='normalized_yx_1000':raise Hold('Unknown anchor coordinate space.')
    for obj in result['objects']:
        box=obj['box']
        if (len(box)!=4 or any(type(v) not in (int,float) or not np.isfinite(v) or not 0<=v<=1000 for v in box)
            or not box[0]<box[2] or not box[1]<box[3]):raise Hold('Invalid normalized grounding box.')
        y0,x0,y1,x1=box
        obj['box']=[round(x0*1.28),round(y0*.72),round(x1*1.28),round(y1*.72)]
    for anchor in result['anchors']:
        for op in anchor['ops']:
            if op['op'] not in {'move','copy','remove'}:raise Hold('Normalized grounding supports rigid operations only; author ink in native pixels.')
            for key,scale in [('dx',1.28),('dy',.72)]:
                value=op[key]
                if type(value) not in (int,float) or not np.isfinite(value):raise Hold('Invalid normalized displacement.')
                op[key]=round(value*scale)
            if 'ground_pivot' in op:
                pivot=op['ground_pivot']
                if len(pivot)!=2 or any(type(v) not in (int,float) or not np.isfinite(v) or not 0<=v<1000 for v in pivot):raise Hold('Invalid normalized ground pivot.')
                op['ground_pivot']=[pivot[0]*1.28,pivot[1]*.72]
    result['coordinate_space']='native_xy_pixels'
    result['coordinate_provenance']={'input_space':space,'output_space':'native_xy_pixels','width':1280,'height':720,
        'source_spec_sha256':hashlib.sha256(json.dumps(spec,sort_keys=True).encode()).hexdigest()}
    return result


def process(c,api,d):
    info=protocol.runtime_info(d);k=info['item']
    if (d/'final.json').exists():return 'terminal'
    first=d/'source/blender_first.png';frame(info['natural_video'],0,first)
    plan=read(d/'plan.json')
    timing=protocol.source_info(d)
    try:seconds=protocol.requested_seconds(timing['duration_s'])
    except Hold as exc:
        save(d/'needs-attention.json',{'stage':'unsupported_duration','problems':[str(exc)]})
        save(d/'review/unsupported.request.json',{'protocol':protocol.PROTOCOL,'status':'unsupported_duration','source':info['source'],'source_sha256':info['source_sha256'],'source_timing':timing,'reason':str(exc),'checks':'Confirm source duration and task category; retain this sample in the staged denominator.'})
        return 'awaiting_unsupported_review'
    if plan and plan.get('protocol')!=protocol.PROTOCOL:
        raise Hold('Preserve historical v1 plans. New method work must use untouched items or an explicit budget-preserving repair migration.')
    if not plan:
        policies=read(ROOT/'review/family-policy-b.json',{})
        families=policies.get('families',{})
        if isinstance(families,list):families={x.get('family'):x for x in families}
        source_audit=read(ROOT/'review/source-readiness-a.json',{})
        flags=next((x for x in source_audit.get('items',[]) if x['key']==k),{})
        prompt=PLAN_PROMPT.format(task=info['task']+'\nMeasured source timing: '+json.dumps(timing)+f'; requested single-take seconds={seconds}.',theme=json.dumps({'natural_prompt':info['natural_prompt'],
          'card':info['card'],'existing_family_theme':info['family_reference'], 'source_reference_cautions':flags},ensure_ascii=False),
          policy=json.dumps(families.get(info['family'],{})))
        media=[Path(info['source']),Path(info['natural_video']),Path(info['abstract_first']),first]
        ref=info['family_reference'].get('photo')
        if ref:media.append(Path(ref))
        slot=d/'calls/plan-01'
        plan=api.call(slot,frozen_json_request(c,slot,media,prompt,PLAN_SCHEMA))['value']
        validate_action_beats(plan['actions'],seconds)
        if plan.get('category') not in protocol.CATEGORIES:raise Hold('Planner must classify discrete/rigid versus continuous physics/state/camera explicitly.')
        plan.update(protocol=protocol.PROTOCOL,source_timing=timing,requested_seconds=seconds,strategy='single_take')
        save(d/'plan.json',plan)
        save(d/'review/plan-request.json',{'item':k,'plan_sha256':digest(d/'plan.json'),'source_sha256':info['source_sha256'],
          'source':info['source'],'plan':str(d/'plan.json'),'independent_review':'Review together with the first photographic candidate.'})
    method=method_policy()
    if method['phase']=='production':
        authorization=read(BASE/method['production_qualification_report'])
        if authorization['categories'].get(plan['category'],{}).get('production_authorized') is not True:
            save(d/'needs-attention.json',{'stage':'category_validation','problems':['This task category requires its own completed first-pass and repair validation before photo/video production.']})
            return 'awaiting_category_validation'
    n=first_candidate(d);photo=first_photo(d,n)
    if not photo.exists():
        prompt=plan['first_photo_prompt'];media=[first,Path(info['abstract_first'])]
        ref=info['family_reference'].get('photo')
        if ref:media.append(Path(ref))
        if n>1:
            prev=read(d/f'review/first-{n-1:02}.verdict.json');prompt+=first_correction(prev)
        body=c.image_edit_request(media,prompt)
        result=api.call(first_request_slot(d,n,body,c),body,'image')
        photo.parent.mkdir(exist_ok=True);os.link(ROOT/result['path'],photo)
    request={'item':k,'stage':'first','attempt':n,'photo':str(photo),'photo_sha256':digest(photo),
      'source':info['source'],'source_sha256':info['source_sha256'],'abstract_first':info['abstract_first'],
      'plan':str(d/'plan.json'),'plan_sha256':digest(d/'plan.json'),'verdict_path':str(first_verdict_path(d,n)),
      'derived_repair':bool(first_repair(d))}
    request_name='derived-first-active.request.json' if first_repair(d) else f'first-{n:02}.request.json'
    save(d/'review'/request_name,request)
    verdict=read(first_verdict_path(d,n))
    if not first_gate(d,n,plan):
        if verdict and verdict.get('approve') is False and n==3:
            save(d/'final.json',{'status':'rejected_frames','reason':'Initial photograph failed three independent reviews.'})
        return 'awaiting_first_review'
    natural=d/'design/natural_first.png'
    if not natural.exists():os.link(photo,natural)
    if digest(natural)!=digest(photo):raise Hold('Installed first photo differs from current approved first.')
    spec=read(d/'anchor-plan.json')
    if not spec:
        slot=d/'calls/anchor-plan-01'
        body=frozen_json_request(c,slot,[natural,Path(info['source']),Path(info['abstract_last'])],ANCHOR_PROMPT.format(plan=json.dumps(plan)),ANCHOR_SCHEMA)
        spec=native_anchor_spec(api.call(slot,body)['value']);save(d/'anchor-plan.json',spec)
    save(d/'review/anchor-plan.request.json',{'item':k,'source':info['source'],
      'source_sha256':info['source_sha256'],'first_photo':str(natural),
      'first_photo_sha256':digest(natural),'anchor_plan':str(d/'anchor-plan.json'),
      'anchor_plan_sha256':digest(d/'anchor-plan.json'),
      'checks':'Inspect native coordinates, full silhouettes/shadows, exact cumulative operations, explicit clean-plate removal instructions, physical clearance and timed step prompts before image calls.',
      'verdict_path':str(d/'review/anchor-plan.verdict.json')})
    if not anchor_plan_gate(d):return 'awaiting_anchor_plan_review'
    if not spec['suitable']:
        save(d/'needs-attention.json',{'stage':'anchor_plan','problems':spec['problems']});return 'needs_anchor_design'
    if len(spec['anchors'])!=len(spec['steps']) or not spec['steps']:raise Hold('Anchor/step count mismatch')
    if len(spec['steps'])!=1 or spec['steps'][0]['seconds']!=seconds:
        raise Hold('First pass must be one continuous source-compatible take.')
    if any(a['method']!='compose' for a in spec['anchors']):
        raise Hold('Every keyframe must be composed from the approved first photo. Image-edit fallback is forbidden.')
    if method_policy()['omni_try_unit']=='generation_calls_per_item' and len(spec['steps'])>3:
        save(d/'needs-attention.json',{'stage':'call_budget','problems':['This plan needs more than three initial segment generations. It cannot fit the current total-call cap. Replan without changing task semantics; do not silently truncate.']})
        return 'needs_budget_compatible_plan'
    if spec['objects'] and any(a['method']=='compose' for a in spec['anchors']):
        plate=d/'design/plate_all.png'
        if not plate.exists():
            r=api.call(d/'calls/plate-01',c.image_edit_request([natural],clean_plate_prompt(spec['removal_prompt'])),'image')
            os.link(ROOT/r['path'],plate)
    if not (d/'design/steps.json').exists():compose(d,spec)
    return 'awaiting_anchor_review'

def boxmask(box):
    if len(box)!=4:raise Hold('Invalid bounding box')
    x0,y0,x1,y1=map(int,box)
    if not(0<=x0<x1<=1280 and 0<=y0<y1<=720):raise Hold(f'Out-of-bounds box {box}')
    m=np.zeros((720,1280),np.uint8);m[y0:y1,x0:x1]=1;return m

def blend(base,layer,alpha):
    a=np.clip(alpha,0,1)[...,None];return np.clip(base*(1-a)+layer*a,0,255).astype(np.uint8)

def object_transform(mask,op):
    ys,xs=np.nonzero(mask)
    if not len(xs):raise Hold('Cannot transform an empty object mask.')
    scale=float(op.get('scale',1))
    pivot=op.get('ground_pivot',[float(xs.mean()),float(ys.mean())])
    if (not np.isfinite(scale) or not .5<=scale<=2 or len(pivot)!=2 or
        not all(np.isfinite(v)for v in pivot) or not 0<=pivot[0]<1280 or not 0<=pivot[1]<720):
        raise Hold('Invalid bounded image projection or ground pivot.')
    if scale!=1 and (not op.get('projection_evidence') or 'ground_pivot' not in op):
        raise Hold('Apparent-size change needs explicit native perspective evidence and a ground pivot; physical resizing is not allowed.')
    mat=cv2.getRotationMatrix2D(tuple(map(float,pivot)),op['angle'],scale)
    mat[:,2]+=(op['dx'],op['dy'])
    return mat

def ink_stroke(canvas,op):
    """Compose reviewed surface ink without redrawing photographic pixels.

    This is a local marking primitive, never a way to invent surfaces, objects or
    camera views. The independent plan/frame review establishes its projection.
    Multiplication preserves the photographed surface texture under the pigment;
    explicit silhouette polygons keep foreground objects unchanged.
    """
    def points(value,minimum):
        if not isinstance(value,list) or not minimum<=len(value)<=256:
            raise Hold('Ink geometry needs a bounded native-coordinate path.')
        for pair in value:
            if (not isinstance(pair,list) or len(pair)!=2 or
                any(type(v) not in (int,float) or not np.isfinite(v) for v in pair) or
                not 0<=pair[0]<1280 or not 0<=pair[1]<720):
                raise Hold('Ink geometry must stay inside the native photograph.')
        return np.rint(value).astype(np.int32)
    path=points(op.get('points'),2)
    width=op.get('width_px');opacity=op.get('opacity')
    rgb=op.get('rgb')
    if (type(width) is not int or not 1<=width<=8 or type(opacity) not in (int,float)
        or not np.isfinite(opacity) or not 0<opacity<=1 or
        not isinstance(rgb,list) or len(rgb)!=3 or any(type(v) is not int or not 0<=v<=255 for v in rgb)
        or type(op.get('closed')) is not bool or not op.get('surface_evidence')):
        raise Hold('Ink requires reviewed surface evidence, pigment, opacity and a narrow physical nib width.')
    occluders=op.get('occluders',[])
    if not isinstance(occluders,list) or len(occluders)>32:raise Hold('Invalid ink occluders.')
    mask=np.zeros(canvas.shape[:2],np.uint8)
    cv2.polylines(mask,[path],op['closed'],255,width,cv2.LINE_AA)
    for polygon in occluders:cv2.fillPoly(mask,[points(polygon,3)],0)
    alpha=mask.astype(np.float32)[...,None]/255*opacity
    pigment=np.asarray(rgb[::-1],np.float32)/255
    result=canvas.astype(np.float32)*((1-alpha)+alpha*pigment)
    return np.rint(result).clip(0,255).astype(np.uint8)

def compose(d,spec):
    if any(a.get('method')!='compose' for a in spec['anchors']):
        raise Hold('Generated keyframe edits are forbidden; compose every anchor from the first photograph.')
    base=cv2.imread(str(d/'design/natural_first.png'));assert base.shape==(720,1280,3)
    plate=cv2.imread(str(d/'design/plate_all.png'));masks={};objects={o['id']:o for o in spec['objects']}
    if plate is not None:
        a=cv2.cvtColor(base.astype(np.float32)/255,cv2.COLOR_BGR2LAB)
        b=cv2.cvtColor(plate.astype(np.float32)/255,cv2.COLOR_BGR2LAB)
        delta=np.linalg.norm(a-b,axis=2)
        for key,o in objects.items():
            m=((delta>12)&(boxmask(o['box'])>0)).astype(np.uint8)
            m=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((3,3),np.uint8))
            m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8))
            m=cv2.dilate(m,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(5,5)))
            m=m*boxmask(o['box'])
            if m.sum()<30:raise Hold(f'Empty cutout for {key}')
            masks[key]=m
            cv2.imwrite(str(d/f'design/mask-{key}.png'),m*255)
    prefix=f"r{spec.get('start_round',1)}-"
    paths=[prefix+'k00.png'];cv2.imwrite(str(d/'design'/paths[0]),base)
    for i,a in enumerate(spec['anchors'],1):
        canvas=base.copy()
        if a['method']=='compose':
            for op in a['ops']:
                if op['op']=='ink_stroke':continue
                if op['op'] not in ['move','remove','copy']:raise Hold('Unsupported composition operation')
                if op['object'] not in masks:raise Hold('Unknown object mask')
                if op['op'] in ['move','remove']:
                    m=cv2.dilate(masks[op['object']],np.ones((5,5),np.uint8))
                    canvas=blend(canvas,plate,cv2.GaussianBlur(m.astype(np.float32),(5,5),0))
            for op in a['ops']:
                if op['op'] in ['remove','ink_stroke']:continue
                m=masks[op['object']]
                mat=object_transform(m,op)
                layer=cv2.warpAffine(base,mat,(1280,720))
                alpha=cv2.warpAffine(cv2.GaussianBlur(m.astype(np.float32),(3,3),0),mat,(1280,720))
                canvas=blend(canvas,layer,alpha)
            for op in a['ops']:
                if op['op']=='ink_stroke':canvas=ink_stroke(canvas,op)
        path=prefix+f'k{i:02}.png';cv2.imwrite(str(d/'design'/path),canvas);paths.append(path)
    plan=read(d/'plan.json')
    steps={'protocol':protocol.PROTOCOL,'strategy':spec.get('strategy','single_take'),
      'category':plan['category'],'source_timing':protocol.source_info(d),'start_round':spec.get('start_round',1),
      'frames':paths,'steps':spec['steps'],'actor':protocol.ACTOR,'hand_policy':spec.get('hand_policy','allowed'),
      'join_fade_s':0,'preserve_theme':True,'composition':'Every keyframe rebuilt from the same first photograph; no generative endpoint edits.'}
    save(d/'design/steps.json',steps)
    # Strategy approval is supplied after composition; no dispatch until it matches this exact specification.
    save(d/'design/composition-record.json',{'protocol':protocol.PROTOCOL,'source_sha256':digest(d/'design/natural_first.png'),
      'anchor_plan_sha256':digest(d/'anchor-plan.json'),'frames':stepwise.hashes(d,steps),
      'methods':[a['method']for a in spec['anchors']]})
    stepwise.preview(d,steps)

def status():
    rows=[];allocation=dedupe.discover(ROOT);blocked=set(allocation['blocked_items'])
    save(ROOT/'remaining-manifest.json',allocation)
    (ROOT/'remaining-items.txt').write_text('\n'.join(allocation['remaining_items'])+'\n')
    for inp in ROOT.glob('*/*/input.json'):
        d=inp.parent;info=read(inp);final=read(d/'final.json');spec=read(d/'design/steps.json')
        n=first_candidate(d);photo=first_photo(d,n)
        if final:state=final['status']
        elif (d/'needs-attention.json').exists():state='needs_anchor_design'
        elif spec and stepwise.approved_frames(d,spec):state='ready_for_omni'
        elif spec:state='awaiting_anchor_review'
        elif photo.exists() and first_gate(d,n,read(d/'plan.json')):
            state='awaiting_anchor_plan_review' if (d/'anchor-plan.json').exists() and not anchor_plan_gate(d) else 'preparing_anchors'
        elif photo.exists():state='awaiting_first_review'
        elif (d/'plan.json').exists():state='preparing_first'
        else:state='queued'
        requests=list(d.glob('review/a[0-9]*.request.json'))
        if not final and requests:state='awaiting_video_review'
        calls=[read(p) for p in d.glob('calls/*/call.json')]
        held=[x for x in calls if x.get('state') in ['unknown','invalid','fatal','received']]
        if not final and held:state='api_hold'
        if not final and (d/'generation-hold.json').exists():state='generation_hold'
        if info['item'] in blocked:state='excluded_existing_or_reserved'
        rows.append({'item':info['item'],'family':info['family'],'sample':info['sample'],'state':state,
          'final':final,'photo':str(photo.relative_to(ROOT)) if photo.exists() else None,
          'plan':str((d/'plan.json').relative_to(ROOT)) if (d/'plan.json').exists() else None,
          'source':info['source'],'task':info['task'],'videos':len(list(d.glob('attempts/a*.mp4'))),
          'provider_active':sum(x.get('state')=='submitting' for x in calls),
          'provider_retries':sum(x.get('state')=='retry' for x in calls)})
    rows.sort(key=lambda r:keyorder(r['item']));counts={x:sum(r['state']==x for r in rows)for x in sorted({r['state']for r in rows})}
    result={'updated_at':time.time(),'total':len(rows),'counts':counts,'items':rows,
      'disk_free_gib':round(shutil.disk_usage(ROOT).free/1024**3,2)}
    save(ROOT/'status.json',result);return result

def eligible_items(items=None):
    ds=[p.parent for p in ROOT.glob('*/*/input.json')]
    blocked=set(dedupe.discover(ROOT)['blocked_items'])
    ds=[d for d in ds if str(d.relative_to(ROOT)) not in blocked and not (d/'final.json').exists() and (not items or str(d.relative_to(ROOT)) in items)]
    if items:return sorted(ds,key=lambda d:keyorder(str(d.relative_to(ROOT))))
    approved_families={p.parent.parent.name for p in ROOT.glob('*/*/final.json') if read(p).get('status')=='accepted'}
    byfamily={}
    for d in ds:byfamily.setdefault(d.parent.name,[]).append(d)
    chosen=[]
    for f,group in byfamily.items():
        group.sort(key=lambda d:d.name)
        if f in approved_families:chosen+=group
        else:chosen+=group[:1]
    # Advance approved frames to anchors before starting another initial photograph.
    return sorted(chosen,key=lambda d:(not (d/'design/natural_first.png').exists(),not (d/'plan.json').exists(),keyorder(str(d.relative_to(ROOT)))))

def work(watch=False,items=None):
    ROOT.mkdir(parents=True,exist_ok=True);lock=(ROOT/'.work.lock').open('w');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    c,api=make_api();active={};cooldown={}
    with ThreadPoolExecutor(max_workers=3) as pool:
        while True:
            for d,future in list(active.items()):
                if not future.done():continue
                try:LOG.info('%s %s',d.relative_to(ROOT),future.result());cooldown[d]=time.time()+30
                except RetryLater as e:
                    cooldown[d]=max(time.time()+15,e.at)
                    LOG.debug('%s waiting until %s: %s',d.relative_to(ROOT),time.strftime('%H:%M:%S',time.localtime(e.at)),e)
                except Hold as e:cooldown[d]=time.time()+300;save(d/'controller-hold.json',{'reason':str(e),'time':time.time()});LOG.warning('%s held: %s',d.relative_to(ROOT),e)
                except Exception as e:cooldown[d]=time.time()+300;save(d/'controller-error.json',{'reason':repr(e),'time':time.time()});LOG.exception('%s error',d.relative_to(ROOT))
                del active[d]
            for d in eligible_items(items):
                if (ROOT/'.defer-submissions').exists():break
                if len(active)>=3:break
                if d in active or cooldown.get(d,0)>time.time():continue
                if (d/'image-generation-hold.json').exists():continue
                repair_jobs=pending_repair_jobs(d)
                if repair_jobs:
                    active[d]=pool.submit(repair_image_job,c,api,d,repair_jobs[0]);continue
                if (d/'design/steps.json').exists() or (d/'needs-attention.json').exists():continue
                n=first_candidate(d);p=first_photo(d,n);v=read(first_verdict_path(d,n))
                if p.exists() and not v:continue
                # Keep at most twelve unreviewed initial photos resident at once.
                pending=sum(1 for p in ROOT.glob('*/*/review/first-*.request.json') if not p.with_name(p.name.replace('.request.','.verdict.')).exists())
                if pending>=12 and not p.exists():continue
                active[d]=pool.submit(process,c,api,d)
            status()
            if not watch:
                if not active:break
            time.sleep(5)

def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['prepare','work','videos','status','previews','fingerprint','dedupe']);p.add_argument('--watch',action='store_true');p.add_argument('--items',nargs='*');a=p.parse_args()
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(message)s');stepwise.ROOT=ROOT;stepwise.make_api=make_api
    if a.command in {'work','videos'}:
        method=method_policy()
        if method['phase']=='qualification' and (not a.items or not set(a.items)<=set(method['qualification_items'])):
            raise Hold('Qualification requires an explicit --items subset of the predeclared cohort; full-manifest launch remains blocked.')
        if method.get('execution_items') is not None and not set(a.items or [])<=set(method['execution_items']):
            raise Hold('Worker items must stay within the reconciled execution subset.')
    if a.command=='prepare':prepare()
    elif a.command=='work':work(a.watch,a.items)
    elif a.command=='videos':
        # The legacy helper's overview has a different status schema. Preserve
        # the canonical500-item status and exclusion accounting in both workers.
        stepwise.overview=status
        stepwise.live_videos(a.items)
    elif a.command=='previews':
        for p in ROOT.glob('*/*/design/steps.json'):
            d=p.parent.parent
            if not a.items or str(d.relative_to(ROOT)) in a.items:stepwise.preview(d,read(p))
    elif a.command=='fingerprint':print(json.dumps({'script_sha256':code_hashes(),'input_sha256':input_hashes()},indent=2))
    elif a.command=='dedupe':
        status();r=read(ROOT/'remaining-manifest.json');print(json.dumps({k:r[k]for k in ['canonical_total','blocked_count','remaining_count','audit_present']}))
    else:print(json.dumps(status()['counts']))

if __name__=='__main__':main()
