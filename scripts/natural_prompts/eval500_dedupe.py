"""Read-only cross-session discovery and canonical, cooperative item reservations.

The independent audit covers legacy layouts. Live scans cover ordinary run layouts,
current producer CLI allocations and this shared claim registry. Existing Claude workers
are observed, not modified; future coordinators must use this registry for mutual locking.
"""
import fcntl
import re
import subprocess
import time
from pathlib import Path
from run_omni_round10_codex import Hold,read,save

KEY=re.compile(r'^[GO]-\d+/\d{5}$')

def generated_evidence(d):
    hits=[]
    for pattern in ['attempt-*/omni.mp4','attempts/a*.mp4','segments/s*_a*.mp4',
      'calls/video-*/video.mp4','calls/step-*/video.mp4']:
        hits.extend(str(p.resolve()) for p in d.glob(pattern) if p.stat().st_size>0)
    return hits

def submitted_evidence(d):
    hits=[str(p.resolve())for pattern in ['attempt-*/request.json','segments/s*.request.json']for p in d.glob(pattern)]
    for p in d.glob('calls/*/request.json'):
        try:request=read(p,{})
        except (ValueError,OSError):
            hits.append(str(p.resolve()));continue  # An in-progress/uncertain request cannot prove availability.
        if 'omni' in str(request.get('model','')).lower():hits.append(str(p.resolve()))
    return hits

def active_allocations(runs):
    active={}
    text=subprocess.check_output(['ps','-Ao','args'],text=True)
    for line in text.splitlines():
        if 'think_gen.omni_photoreal.' not in line:continue
        m=re.search(r'--run(?:=|\s+)([\w-]+)',line)
        if not m:continue
        run=runs/m[1]
        if not run.is_dir():continue
        explicit=re.search(r'--items\s+(.+?)(?=\s--|$)',line)
        keys=re.findall(r'[GO]-\d+/\d{5}',explicit[1]) if explicit else [str(p.relative_to(run)) for p in run.glob('*/*') if p.is_dir() and KEY.fullmatch(str(p.relative_to(run)))]
        for key in keys:active.setdefault(key,[]).append({'run':str(run.resolve()),'evidence':'active producer --items allocation' if explicit else 'active producer run allocation'})
    return active

def discover(root,require_audit=False):
    root=root.resolve();audit=read(root/'review/cross-session-dedupe-c.json',{})
    if require_audit and not audit:raise Hold('Independent cross-session inventory is required before any paid call.')
    known=set(audit.get('blocked_items',[]));reasons={k:['independent cross-session audit'] for k in known}
    runs=root.parent
    for run in runs.iterdir():
        if not run.is_dir() or run.resolve()==root:continue
        for d in run.glob('*/*'):
            k=str(d.relative_to(run))
            if not d.is_dir() or not KEY.fullmatch(k):continue
            produced=generated_evidence(d)
            submitted=submitted_evidence(d)
            if produced or submitted:
                known.add(k);reasons.setdefault(k,[]).append({'run':str(run.resolve()),'kind':'produced' if produced else 'submitted_or_reserved','evidence':(produced or submitted)[:3]})
    for key,why in active_allocations(runs).items():
        known.add(key);reasons.setdefault(key,[]).extend(why)
    claims=read(runs.parent/'evaluation-claims.json',{}).get('items',{})
    for key,claim in claims.items():
        if claim.get('owner_run')!=str(root) and claim.get('status') in {'reserved','producing','complete'}:
            known.add(key);reasons.setdefault(key,[]).append({'kind':'shared_claim','owner':claim.get('owner_run')})
    manifest=read(root/'manifest.json',{});universe={x['item']for x in manifest.get('items',[])}
    blocked=sorted(known&universe);remaining=sorted(universe-known)
    return {'updated_at':time.time(),'canonical_total':len(universe),'blocked_count':len(blocked),
      'remaining_count':len(remaining),'blocked_items':blocked,'remaining_items':remaining,
      'reasons':{k:reasons[k]for k in blocked},'audit_present':bool(audit),
      'coordination_limit':'Live discovery observes current legacy controllers. Mutual future allocation requires all launchers to honor evaluation-claims.json.'}

def claim(root,item,source_sha256):
    root=root.resolve();path=root.parent.parent/'evaluation-claims.json';path.parent.mkdir(parents=True,exist_ok=True)
    with path.with_suffix('.lock').open('a+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        inventory=discover(root,require_audit=True)
        if item in inventory['blocked_items']:
            raise Hold(f'Cross-session duplicate/reservation: {item} is already produced, submitted or owned elsewhere.')
        claims=read(path,{'schema':'vbvr-evaluation-claims/v1','items':{}});old=claims['items'].get(item)
        if old and (old.get('owner_run')!=str(root) or old.get('source_sha256')!=source_sha256):
            raise Hold('Canonical item claim belongs to another run/source; no silent takeover.')
        claims['items'][item]={**(old or {}),'owner_run':str(root),'source_sha256':source_sha256,
          'created_at':(old or {}).get('created_at',time.time()),'updated_at':time.time(),'status':'reserved'}
        save(path,claims)
        return claims['items'][item]
