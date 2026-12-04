#!/usr/bin/env python3
"""Independently bind the inactive O23/00002 round2 retry proposal; no dispatch."""
import hashlib,json
from pathlib import Path
from datetime import datetime,timezone
from run_omni_round10_codex import save
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
item=Path('outputs/omni-photoreal/runs/codex-eval500-20261005/O-23/00002').resolve()
proposal_path=item/'review/a1-retry-proposed-b.json'
proposal=json.loads(proposal_path.read_text())
verdict_path=item/'review/a1.verdict.json'
verdict=json.loads(verdict_path.read_text())
request_path=item/'review/a1.request.json'
request=json.loads(request_path.read_text())
spec_path=item/'design/steps.json'
spec=json.loads(spec_path.read_text())
info=json.loads((item/'input.json').read_text())
checks={
 'proposal_hash':sha(proposal_path)=='58a51eff7de77732a9dc361b9955d783ec3e3495928267a63e1be994ba22a475',
 'video':proposal['reviewed_video_sha256']==verdict['video_sha256']==request['video_sha256']==sha(item/'attempts/a1.mp4'),
 'verdict':proposal['reviewed_verdict_sha256']==sha(verdict_path),
 'review_request':verdict['review_request_sha256']==sha(request_path),
 'source':proposal['source_sha256']==verdict['source_sha256']==info['source_sha256'],
 'plan':proposal['plan_sha256']==verdict['plan_sha256']==sha(item/'plan.json'),
 'steps':proposal['steps_sha256']==verdict['steps_sha256']==request['steps_sha256']==sha(spec_path),
 'anchors':proposal['keyframes']==verdict['keyframes']==request['keyframes']=={f:sha(item/'design'/f) for f in spec['frames']},
 'segment':proposal['reviewed_segment_hashes']['0']==verdict['segment_sha256']['0']==sha(item/'segments/s0_a1.mp4'),
 'rejected_round1':verdict['accept'] is False and verdict['overall_score']==3,
 'round2_of3':proposal['attempt']==2 and proposal['maximum_total_attempts']==3,
 'single_fresh_segment':proposal['bad_steps']==[0] and proposal['step_modes']=={'0':'fresh'} and len(spec['steps'])==1 and proposal['retained_steps']==[],
 'duration_unchanged':proposal['duration_seconds']==spec['steps'][0]['seconds']==6,
 'inactive':proposal['approved_for_dispatch'] is False,
}
assert all(checks.values()),checks
out=item/'review/a1-retry-proposed-b-independent-c.verdict.json'
assert not out.exists()
save(out,{
 'reviewer':'/root/pilot_frame_review_c','reviewed_at':datetime.now(timezone.utc).isoformat(),
 'item':'O-23/00002','scope':'Exact inactive fresh round2 prompt proposal only; root installation required',
 'accept':True,'overall_score':4,'proposal':str(proposal_path),'proposal_sha256':sha(proposal_path),
 'bound_video_sha256':proposal['reviewed_video_sha256'],'bound_verdict_sha256':sha(verdict_path),
 'steps_sha256':sha(spec_path),'keyframes':proposal['keyframes'],'checks':checks,
 'evidence':[
  'Independently inspected the full-scene overview across six seconds and native f30/f48/f60: fingertip guides junction gray and then directly presses red. B independently inspected all144 decoded motion-region frames and bound the full rejection.',
  'The proposal replaces that human-driven interval with one brief green-only impulse, immediate upward withdrawal and contact-driven trunk/fork/branches. It explicitly keeps the hand absent during branch motion and preserves eight fallen plus isolated A3 upright.',
  'Short six-second prompt retains existing photographic references, natural rapid gravity, rigid bodies, sizes, counts, background and final state. No changed endpoint, segment split or added budget.',
  'Fresh round2 is preferred here because essentially the entire active phase has the wrong causal driver. The two original reviewed photos retain the successful visual content; a localized previous-turn correction remains an option for round3 if round2 has correct overall causality.'
 ],
 'limitations':[
  'Mode choice is a reasoned task-specific recommendation, not comparative empirical proof that fresh generation is generally superior.',
  'No future video acceptance: review the complete returned motion, all collision triggers, isolated A3, rigidity and background before selecting it.',
  'No active retry, worker state, approved photo, plan or budget changed by this review.'
 ],'review_build_sha256':sha(Path(__file__))
})
print(json.dumps({'verdict':str(out),'sha256':sha(out),'checks':checks}))
