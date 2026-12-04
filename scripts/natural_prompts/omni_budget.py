"""Atomic, persistent Omni budget accounting shared by workers and restarts."""
import fcntl
import hashlib
import json
import os
from contextlib import contextmanager
import re
import time
from pathlib import Path
from run_omni_round10_codex import Hold, read, save

UNITS={'generation_calls_per_item','candidate_revision_rounds'}

def evidence_state(folder):
    """State outranks stale status fields; media outranks an error receipt."""
    r=read(folder/'call.json',{})
    match=re.fullmatch(r'step-(\d+)-a([1-3])',folder.name)
    linked=bool(match and (folder.parent.parent/f'segments/s{int(match[1])}_a{match[2]}.mp4').exists())
    media=linked or bool(list(folder.glob('*.mp4'))) or (folder/'result.json').exists()
    if media or r.get('state')=='complete':return 'generated'
    if r.get('state') in {'submitting','unknown','received','invalid'}:return 'outcome_held'
    if (r.get('state')=='fatal' and r.get('status')==400 and not r.get('response_id')
        and not list(folder.glob('response*.json'))):
        return 'rejected_without_candidate'
    if r.get('response_id') or list(folder.glob('response*.json')):return 'outcome_held'
    if r.get('state')=='retry':return 'transport_retry'
    return 'reserved'

def dispatch_held(folder):
    """Output accounting and dispatch uncertainty are separate dimensions."""
    r=read(folder/'call.json',{});state=r.get('state')
    if state in {'unknown','received','invalid'}:return True
    observed=evidence_state(folder)
    if observed=='generated' and state!='complete':return True
    return observed=='outcome_held' and state!='submitting'

@contextmanager
def slot_lock(item,slot):
    if not re.fullmatch(r'step-(?:0[0-9]|[1-9][0-9]+)-a[1-3]',slot):raise Hold('Invalid logical generation slot.')
    path=item/'calls'/'.locks'/f'{slot}.lock';path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        yield

def request_hash(client,body):
    return hashlib.sha256(json.dumps(client.sanitize(body),sort_keys=True).encode()).hexdigest()

def amend_rejected_request(item,folder,body,client):
    """Caller holds slot_lock through amendment AND dispatch. Never refund a mixed round."""
    approval=item/'review/request-amendments'/f'{folder.name}.json'
    history=item/'request-history'/folder.name
    pointer=history/'active-amendment.json'
    def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
    r=read(folder/'call.json',{})
    prior=read(item/'omni-budget.json',{})
    generated=evidence_state(folder)=='generated' or any(row.get('slot')==folder.name and row.get('outcome')=='generated' for row in prior.get('slots',[]))
    if generated and r.get('state')!='complete':
        raise Hold('The durable ledger already proves this slot generated a video; no amendment can refund it.')
    active=read(pointer,{})
    # Durable intent is written BEFORE the old folder moves. It covers DNS/defer
    # failures and crashes between rename, mkdir and the new immutable call receipt.
    pending=active and (not r or sha(folder/'call.json')==active['approval']['rejected_receipt_sha256'])
    if pending:
        gate=active['approval']
        if (gate['corrected_request_sha256']!=request_hash(client,body)
                or gate['steps_sha256']!=sha(item/'design/steps.json')):
            raise Hold('Pending corrected request must match its durable independent amendment approval.')
        version=Path(active['previous_request_directory'])
        if r:
            if evidence_state(folder)!='rejected_without_candidate' or version.exists():
                raise Hold('Amendment history needs reconciliation; do not overwrite existing request evidence.')
            os.rename(folder,version)
        elif not version.is_dir():raise Hold('The archived rejected request is missing; hold for reconciliation.')
        if (sha(version/'call.json')!=gate['rejected_receipt_sha256'] or sha(version/'request.json')!=gate['rejected_request_sha256']):
            raise Hold('Archived request or rejection receipt changed; reconcile before dispatch.')
        folder.mkdir(exist_ok=True);save(folder/'amendment.json',active)
        return True
    if not approval.exists() or r.get('state')!='fatal':return False
    if evidence_state(folder)!='rejected_without_candidate':
        raise Hold('Only a confirmed HTTP400 with no output can be corrected within the same logical slot.')
    match=re.fullmatch(r'step-(\d+)-a([1-3])',folder.name)
    if (item/f'segments/s{int(match[1])}_a{match[2]}.mp4').exists():
        raise Hold('This logical slot already produced a segment; it cannot be amended or refunded.')
    gate=read(approval,{})
    if (gate.get('approve') is not True or not gate.get('reviewer') or not gate.get('evidence')
        or gate.get('rejected_receipt_sha256')!=sha(folder/'call.json')
        or gate.get('rejected_request_sha256')!=sha(folder/'request.json')
        or gate.get('corrected_request_sha256')!=request_hash(client,body)
        or gate.get('steps_sha256')!=sha(item/'design/steps.json')):
        raise Hold('Request-format correction needs an independent approval of both immutable old receipts and the exact corrected request/specification.')
    history.mkdir(parents=True,exist_ok=True)
    version=history/f'rejected-{time.time_ns()}'
    active={'previous_request_directory':str(version),'approval':gate,
        'reason':'Confirmed request rejection produced no candidate; preserve logical step and revision round.'}
    save(pointer,active)
    os.rename(folder,version)
    folder.mkdir();save(folder/'amendment.json',active)
    return True

def reserve(item: Path, slot: str, unit: str, limit: int=3, ledger_path: Path | None=None, source_sha256: str | None=None):
    """Reserve one generation slot, not one HTTP transport POST.

    A continuation is a new slot. Repeated confirmed503 retries of the identical slot
    retain its reservation. Unknown outcomes cannot release or reset the reservation.
    Flock covers the read/modify/write across concurrent workers and processes.
    """
    if unit not in UNITS or limit!=3:
        raise Hold('Unrecognized Omni budget policy; expected an explicit three-try unit.')
    match=re.fullmatch(r'step-(?:0[0-9]|[1-9][0-9]+)-a([1-3])',slot)
    if not match:raise Hold('Invalid Omni generation slot or attempt above three.')
    item.mkdir(parents=True,exist_ok=True)
    path=ledger_path or item/'omni-budget.json';path.parent.mkdir(parents=True,exist_ok=True)
    with path.with_suffix('.lock').open('a+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        ledger=read(path,{'unit':unit,'limit':limit,'slots':[], 'owner_item':str(item.resolve()),'source_sha256':source_sha256})
        if ledger['unit']!=unit or ledger['limit']!=limit:
            raise Hold('Cannot change a live item budget policy; retain original accounting.')
        if ledger.get('owner_item')!=str(item.resolve()) or ledger.get('source_sha256')!=source_sha256:
            raise Hold('Canonical item already has a budget owner/source. Moving to a new campaign cannot reset it; reconcile explicitly.')
        known={r['slot'] for r in ledger['slots']}
        # Existing receipts survive a missing ledger and must never reset the cap.
        for p in sorted((item/'calls').glob('step-*-a*/call.json')):
            name=p.parent.name
            if name not in known:
                ledger['slots'].append({'slot':name,'reserved_at':p.stat().st_mtime,'recovered_from_receipt':True})
                known.add(name)
        for p in sorted((item/'segments').glob('s*_a[1-3].mp4')):
            m=re.fullmatch(r's(\d+)_a([1-3])',p.stem)
            if m:
                name=f'step-{int(m[1]):02}-a{m[2]}'
                if name not in known:
                    ledger['slots'].append({'slot':name,'reserved_at':p.stat().st_mtime,'recovered_from_segment':True});known.add(name)
        for row in ledger['slots']:
            observed=evidence_state(item/'calls'/row['slot'])
            row['outcome']='generated' if row.get('outcome')=='generated' else observed
        charged=sum(row['outcome']!='rejected_without_candidate' for row in ledger['slots'])
        if unit=='generation_calls_per_item' and charged>limit:
            save(path,ledger)
            raise Hold('A corrected request cannot revive a released slot beyond the live three-call capacity.')
        if slot not in known:
            if unit=='generation_calls_per_item' and charged>=limit:
                save(path,ledger)
                raise Hold(f'Omni budget exhausted: {charged}/{limit} generation slots already reserved for this video.')
            ledger['slots'].append({'slot':slot,'reserved_at':time.time(),'revision_round':int(match[1]),'outcome':evidence_state(item/'calls'/slot)})
        # Reservation is capacity; generated quality draws and transport POSTs are separate.
        ledger['generated_slots']=sum(r.get('outcome')=='generated' for r in ledger['slots'])
        ledger['generated_rounds']=sorted({int(re.search(r'-a([1-3])$',r['slot'])[1]) for r in ledger['slots'] if r.get('outcome')=='generated'})
        ledger['confirmed_request_rejections']=sum(r.get('outcome')=='rejected_without_candidate' for r in ledger['slots'])+len(list((item/'request-history').glob('step-*/rejected-*/call.json')))
        save(path,ledger)
        if ledger_path:save(item/'omni-budget.json',{**ledger,'authoritative_ledger':str(path)})
        return ledger
