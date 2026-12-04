#!/usr/bin/env python3
"""Offline staged evaluation, and reviewed single-take -> composed-repair installation.

No provider calls. Does not reset prior videos, receipts, canonical ownership or budgets.
"""
from __future__ import annotations
import argparse
import json
import shutil
import time
from pathlib import Path
from run_omni_round10_codex import Hold, read, save, digest
import eval500_protocol as protocol


def summarize(root, cohort):
    members=cohort.get('items',[])
    if len({m['item'] for m in members})!=len(members):raise Hold('Duplicate canonical cohort item.')
    rows=[]
    for member in cohort.get('items', []):
        d=root/member['item']; info=read(d/'input.json',{}); plan=read(d/'plan.json',{})
        if info.get('source_sha256')!=member['source_sha256']:
            raise Hold('Staged evaluation cohort source changed.')
        row={'item':member['item'],'category':plan.get('category','unclassified'),
             'first_reviewed':False,'first_passed':False,'accepted':False,'repair_eligible':False,
             'first_resolved':False,'repair_resolved':False,'state':'pending','evidence':{}}
        if plan and plan.get('protocol')!=protocol.PROTOCOL:
            row['state']='historical_method_excluded';rows.append(row);continue
        lineage_valid=True
        for n in range(1,4):
            vp=d/f'review/a{n}.verdict.json';req=read(d/f'review/a{n}.request.json',{})
            if not vp.exists() or req.get('protocol')!=protocol.PROTOCOL:
                lineage_valid=False;continue
            if not lineage_valid:
                row['state']='review_hold';lineage_valid=False;continue
            try:
                v=protocol.valid_verdict(d,n);protocol.validate_final_review(d,n,v)
            except Hold:
                row['state']='review_hold';lineage_valid=False;continue
            row['evidence'][str(n)]={'verdict_sha256':digest(vp),'video_sha256':v['video_sha256']}
            if n==1:
                row.update(first_reviewed=True,first_resolved=True,first_passed=protocol.passing(v))
            if protocol.passing(v):row.update(accepted=True,repair_resolved=True,state='accepted')
            elif n==3:row.update(repair_resolved=True,state='rejected_at_limit')
            elif not row['accepted']:row['state']='awaiting_repair'
        decision_path=d/'review/repair-eligibility.json'
        decision=read(decision_path,{})
        if (decision.get('reviewer') and decision.get('evidence') and (d/'review/a1.verdict.json').exists()
                and decision.get('first_verdict_sha256')==digest(d/'review/a1.verdict.json')):
            row['repair_eligible']=decision.get('eligible') is True
            row['evidence']['repair_eligibility']=digest(decision_path)
            if decision.get('eligible') is False and row['first_reviewed'] and not row['accepted']:
                row.update(repair_resolved=True,state='repair_ineligible')
        unsupported=d/'review/unsupported.json'; u=read(unsupported,{})
        if (not row['accepted'] and row['state']!='review_hold' and u.get('protocol')==protocol.PROTOCOL
                and u.get('plan_sha256')==(digest(d/'plan.json') if (d/'plan.json').exists() else None)
                and u.get('reviewer') and u.get('evidence') and u.get('source_sha256')==info.get('source_sha256')
                and u.get('status') in {'unsupported_composition','unsupported_duration','rejected_frames'}):
            row.update(first_resolved=True,repair_resolved=True,state=u['status'])
            if u.get('category') in protocol.CATEGORIES:row['category']=u['category']
            row['evidence']['unsupported']=digest(unsupported)
        if any(read(p,{}).get('state') in {'submitting','unknown','invalid','received'} for p in d.glob('calls/step-*/call.json')):
            row.update(state='transport_held',repair_resolved=False)
        rows.append(row)
    def metrics(items):
        total=len(items); reviewed=sum(x['first_reviewed']for x in items)
        first=sum(x['first_passed']for x in items); accepted=sum(x['accepted']for x in items)
        failures=sum(x['first_reviewed'] and not x['first_passed']for x in items)
        recovered=sum(x['accepted'] and not x['first_passed']for x in items)
        eligible=[x for x in items if x['repair_eligible'] and x['first_reviewed'] and not x['first_passed']]
        def rate(n,d):return {'numerator':n,'denominator':d,'rate':n/d if d else None}
        return {'assigned':total,'first_pass_yield':rate(first,total),'first_video_pass_rate':rate(first,reviewed),
          'repair_recovery':rate(recovered,failures),'eligible_repair_recovery':rate(sum(x['accepted']for x in eligible),len(eligible)),
          'cumulative_yield':rate(accepted,total),'first_pass_complete':bool(total) and all(x['first_resolved'] for x in items),
          'repair_pass_complete':bool(total) and all(x['repair_resolved'] for x in items),
          'states':{k:sum(x['state']==k for x in items)for k in sorted({x['state']for x in items})},
          'production_authorized':False}
    cats={c:metrics([r for r in rows if r['category']==c])for c in sorted(protocol.CATEGORIES|{'unclassified'})}
    return {'schema':'vbvr-staged-qualification/v2','protocol':protocol.PROTOCOL,
        'omni_try_unit':'candidate_revision_rounds','production_authorized':False,
        **metrics(rows),'categories':cats,'items':rows,
        'comparison_only':{'user_reported_first_pass':.50,'user_reported_after_repair':.85,
                           'note':'Comparison benchmarks, not launch thresholds or independently verified rates.'}}


def prepare_repair(root,item,plan_path):
    import run_eval500 as campaign
    import run_stepwise_repairs as stepwise
    d=root/item; old=read(d/'design/steps.json',{})
    protocol.validate_spec(d,old)
    if (d/'final.json').exists():raise Hold('Do not reopen an accepted or exhausted terminal item.')
    existing=[n for n in range(1,4) if (d/f'review/a{n}.verdict.json').exists()]
    n=max(existing,default=0)+1
    if not 2<=n<=3:raise Hold('Repair needs a failed first pass and a remaining round.')
    for k in range(1,n):
        if protocol.valid_verdict(d,k).get('accept') is not False:raise Hold('Do not repair a passing video.')
    if list(d.glob(f'calls/step-*-a{n}/call.json')):
        raise Hold('The next round already has request history; reconcile it without replacing its specification.')
    proposed=read(plan_path);source=protocol.source_info(d)
    strategy=proposed.get('strategy')
    if strategy=='stepwise_repair':
        if old['category']!='discrete_rigid' or len(proposed['steps'])>protocol.step_cap(source['duration_s']):
            raise Hold('Repair strategy is ineligible for task category or source-duration step cap.')
        if any(s.get('seconds')!=3 for s in proposed['steps']):raise Hold('Use brisk3s clips for stepwise repair.')
    elif strategy=='single_take':
        if len(proposed['steps'])!=1 or proposed['steps'][0].get('seconds')!=protocol.requested_seconds(source['duration_s']):
            raise Hold('Revised continuous single take must preserve source timing.')
    else:raise Hold('Declare single_take or stepwise_repair.')
    if not proposed.get('suitable') or len(proposed['anchors'])!=len(proposed['steps']):raise Hold('Incomplete repair composition.')
    if any(a.get('method')!='compose' for a in proposed['anchors']):raise Hold('No generated keyframe edits.')
    old_anchor=read(d/'anchor-plan.json')
    if proposed['objects']!=old_anchor['objects']:
        raise Hold('Keep the reviewed first-photo cutouts and clean plate. New mutable assets require a separately reviewed preparation, not silent plate reuse.')
    proposed.update(start_round=n,actor=protocol.ACTOR)
    revision=1
    while (d/f'design/repair-proposals/r{n}-v{revision}').exists():revision+=1
    proposal=d/f'design/repair-proposals/r{n}-v{revision}'
    proposal.mkdir(parents=True)
    for name in ['input.json','plan.json','design/natural_first.png','design/plate_all.png']:
        src=d/name
        if src.exists():
            dest=proposal/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dest)
    save(proposal/'anchor-plan.json',proposed)
    previous_root=stepwise.ROOT;stepwise.ROOT=root
    try:campaign.compose(proposal,proposed)
    finally:stepwise.ROOT=previous_root
    request={'item':item,'proposal':str(proposal),'previous_verdict_sha256':digest(d/f'review/a{n-1}.verdict.json'),
      'prior_verdict_sha256':{str(k):digest(d/f'review/a{k}.verdict.json') for k in range(1,n)},
      'prior_steps_sha256':digest(d/'design/steps.json'),'anchor_plan_sha256':digest(proposal/'anchor-plan.json'),
      'steps_sha256':digest(proposal/'design/steps.json'),
      'frame_sha256':stepwise.hashes(proposal,read(proposal/'design/steps.json')),
      'first_photo_sha256':digest(d/'design/natural_first.png'),'source_sha256':source['sha256'],
      'checks':'Review cumulative composed frames, full prompt sequence, source action coverage, capped step count, hand/forearm only and no inserted stops in continuous physics.'}
    save(proposal/'review/install-request.json',request)
    return request


def install_repair(root,item,proposal,approval):
    import run_stepwise_repairs as stepwise
    d=root/item;proposal=proposal.resolve();allowed=(d/'design/repair-proposals').resolve()
    if not proposal.is_relative_to(allowed):raise Hold('Only an owned item repair proposal can be installed.')
    request=read(proposal/'review/install-request.json');g=read(approval,{})
    spec=read(proposal/'design/steps.json');n=spec['start_round']
    if (g.get('approve') is not True or not g.get('reviewer') or not g.get('evidence')
            or g.get('request_sha256')!=digest(proposal/'review/install-request.json')):
        raise Hold('Independent exact-proposal approval required before installation.')
    if (request.get('prior_verdict_sha256')!={str(k):digest(d/f'review/a{k}.verdict.json') for k in range(1,n)}
        or request['prior_steps_sha256']!=digest(d/'design/steps.json')
        or request['previous_verdict_sha256']!=digest(d/f'review/a{n-1}.verdict.json')
        or request['first_photo_sha256']!=digest(d/'design/natural_first.png')
        or request['steps_sha256']!=digest(proposal/'design/steps.json')
        or request['anchor_plan_sha256']!=digest(proposal/'anchor-plan.json')
        or request['frame_sha256']!=stepwise.hashes(proposal,spec)):
        raise Hold('Proposal or prior evidence changed after review.')
    if (d/'final.json').exists() or list(d.glob(f'calls/step-*-a{n}/call.json')):
        raise Hold('An active or terminal round cannot be replaced.')
    # Validate in the isolated proposal before any active file is changed.
    for name in [name for k in range(1,n) for name in (f'attempts/a{k}.mp4',f'review/a{k}.request.json',f'review/a{k}.verdict.json')]:
        target=proposal/name;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(d/name,target)
    gate={**g,**request,'approve':True}
    save(proposal/f'review/strategy-r{n}.verdict.json',gate)
    protocol.validate_spec(proposal,spec,n);protocol.validate_composition(proposal,spec)
    for name in spec['frames']:
        if (d/'design'/name).exists():raise Hold('Round-specific keyframe already exists; never overwrite approved evidence.')
    archive=d/f'design/spec-history/before-r{n}'
    if archive.exists():raise Hold('This repair installation has prior history; reconcile rather than overwrite.')
    for name in ['anchor-plan.json','design/steps.json','design/composition-record.json','review/keyframes-verdict.json','review/anchor-plan.verdict.json']:
        src=d/name
        if src.exists():
            dest=archive/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dest)
    for name in spec['frames']:
        dst=d/'design'/name
        if dst.exists():raise Hold('Round-specific keyframe already exists; never overwrite approved evidence.')
        shutil.copy2(proposal/'design'/name,dst)
    for name in ['anchor-plan.json','design/steps.json','design/composition-record.json']:
        shutil.copy2(proposal/name,d/name)
    gate={**g,**request,'approve':True}
    save(d/f'review/strategy-r{n}.verdict.json',gate)
    save(d/'review/anchor-plan.verdict.json',gate)
    protocol.validate_spec(d,spec,n);protocol.validate_composition(d,spec)
    previous_root=stepwise.ROOT;stepwise.ROOT=root
    try:stepwise.preview(d,spec)
    finally:stepwise.ROOT=previous_root
    save(d/'review/keyframes-verdict.json',gate) # Publish the dispatch gate LAST.
    return {'item':item,'installed_round':n,'strategy':spec['strategy'],'paid_calls':0}


def validate_authorization(root,cohort_path,report):
    cohort=read(cohort_path,{})
    if cohort.get('protocol')!=protocol.PROTOCOL or report.get('cohort_sha256')!=digest(cohort_path):
        raise Hold('Production authorization must bind the unchanged predeclared v2 cohort.')
    current=summarize(root,cohort)
    approved=[]
    for category,stats in report.get('categories',{}).items():
        if stats.get('production_authorized') is not True:continue
        actual=current['categories'].get(category,{})
        if (category not in protocol.CATEGORIES or not actual.get('first_pass_complete')
                or not actual.get('repair_pass_complete') or actual.get('cumulative_yield',{}).get('numerator',0)<1):
            raise Hold('An authorized category needs resolved first/repair passes and independently accepted method evidence.')
        if {k:v for k,v in stats.items() if k!='production_authorized'}!={k:v for k,v in actual.items() if k!='production_authorized'}:
            raise Hold('Category authorization no longer matches the reviewed staged results.')
        if [x for x in report.get('items',[]) if x.get('category')==category]!=[x for x in current['items'] if x['category']==category]:
            raise Hold('Authorized item verdicts, videos or stage evidence changed even though aggregate rates may match.')
        approved.append(category)
    if not approved:raise Hold('No task category has an independently validated production method.')
    return approved


def predeclare(root,items):
    import run_eval500 as campaign
    import eval500_dedupe as dedupe
    if not items or len(set(items))!=len(items):raise Hold('Predeclare a nonempty unique cohort.')
    path=root/'qualification-cohort-v2.json'
    if path.exists():raise Hold('The v2 cohort is immutable once declared; preserve its difficult items and denominator.')
    available=set(dedupe.discover(root)['remaining_items'])
    if not set(items)<=available:raise Hold('Every new cohort member must be untouched across both sessions.')
    rows=[]
    for item in items:
        d=root/item;info=read(d/'input.json',{})
        if not info or (d/'plan.json').exists() or list(d.glob('calls/*/call.json')):
            raise Hold('A new-method cohort may not reset an existing plan, reservation or generation history.')
        rows.append({'item':item,'source_sha256':info['source_sha256']})
    cohort={'schema':'vbvr-staged-cohort/v2','protocol':protocol.PROTOCOL,'created_at':time.time(),'items':rows,
      'assessment':'First-pass yield and reviewed repair recovery, separately for discrete/rigid, continuous physics and continuous camera/state; no fixed aggregate pass-rate threshold.'}
    save(path,cohort)
    cfg=read(campaign.METHOD_CONFIG)
    cfg.update(protocol=protocol.PROTOCOL,phase='qualification',qualification_items=items,
        qualification_cohort='qualification-cohort-v2.json',generation_enabled=True,
        status='v2_staged_pilot_predeclared',hold_reason='V2 first-pass and repair validation pending; historical v1 results are unchanged.')
    cfg.pop('execution_items',None);cfg.pop('execution_subset_reason',None)
    save(campaign.METHOD_CONFIG,cfg)
    (root/'qualification-items-v2.txt').write_text('\n'.join(items)+'\n')
    return {'predeclared_items':len(items),'cohort':str(path),'submission_hold_retained':(root/'.defer-submissions').exists()}


def authorize(root,report_path,approval,output):
    import run_eval500 as campaign
    report=read(report_path);gate=read(approval)
    if (gate.get('approve') is not True or not gate.get('reviewer') or not gate.get('evidence')
        or gate.get('report_sha256')!=digest(report_path) or not isinstance(gate.get('categories'),list) or not gate['categories']
        or len(set(gate['categories']))!=len(gate['categories'])):
        raise Hold('Independent staged-report approval must name categories and bind the exact report hash.')
    for category in gate['categories']:
        if category not in protocol.CATEGORIES:raise Hold('Unknown category authorization.')
        report['categories'][category]['production_authorized']=True
    report.update(production_authorized=True,reviewer=gate['reviewer'],evidence=gate['evidence'],approval_sha256=digest(approval))
    cfg=read(campaign.METHOD_CONFIG)
    validate_authorization(root,root/cfg['qualification_cohort'],report)
    if report.get('script_sha256')!=campaign.code_hashes() or report.get('input_sha256')!=campaign.input_hashes():
        raise Hold('Rebuild and independently review the staged report after code, prompts or policy changes.')
    if output.exists():raise Hold('Preserve the previous authorization; use a new versioned output.')
    save(output,report)
    return {'authorization':str(output),'categories':gate['categories'],'paid_calls':0}

def main():
    import run_eval500 as campaign
    p=argparse.ArgumentParser();p.add_argument('command',choices=['report','prepare-repair','install-repair','predeclare','authorize'])
    p.add_argument('--items',nargs='+');p.add_argument('--report',type=Path);p.add_argument('--item');p.add_argument('--plan',type=Path);p.add_argument('--proposal',type=Path);p.add_argument('--approval',type=Path)
    p.add_argument('--cohort',type=Path);p.add_argument('--output',type=Path);a=p.parse_args()
    if a.command=='predeclare':print(json.dumps(predeclare(campaign.ROOT,a.items),indent=2))
    elif a.command=='authorize':print(json.dumps(authorize(campaign.ROOT,a.report,a.approval,a.output),indent=2))
    elif a.command=='report':
        cfg=read(campaign.METHOD_CONFIG);path=a.cohort or campaign.ROOT/'qualification-cohort-v2.json'
        cohort=read(path,{})
        if cohort.get('protocol')!=protocol.PROTOCOL:raise Hold('Use a separately predeclared v2 cohort; never relabel historical v1 results.')
        r=summarize(campaign.ROOT,cohort)
        r.update(cohort_sha256=digest(path),script_sha256=campaign.code_hashes(),input_sha256=campaign.input_hashes())
        save(a.output or campaign.ROOT/'review/staged-results-v2.json',r)
        print(json.dumps({k:r[k]for k in ['assigned','first_pass_yield','repair_recovery','cumulative_yield','states']},indent=2))
    elif a.command=='prepare-repair':print(json.dumps(prepare_repair(campaign.ROOT,a.item,a.plan),indent=2))
    else:print(json.dumps(install_repair(campaign.ROOT,a.item,a.proposal,a.approval),indent=2))

if __name__=='__main__':main()
