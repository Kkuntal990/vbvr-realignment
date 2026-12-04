"""Offline behavior tests for the source-duration method; never call a provider."""
import copy
import json
import multiprocessing
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, Mock
import cv2
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts/natural_prompts'))
import eval500_protocol as p
import eval500_stages as stages
import run_eval500 as campaign
import run_stepwise_repairs as stepwise
from omni_budget import reserve, evidence_state, dispatch_held, amend_rejected_request, slot_lock, request_hash
from run_omni_round10_codex import Hold, save, read, digest


def clip(path, n=72, fps=24, marker=False):
    path.parent.mkdir(parents=True,exist_ok=True)
    writer=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'mp4v'),fps,(96,64))
    for i in range(n):
        frame=np.zeros((64,96,3),np.uint8)
        if marker:
            frame[:]=255 if i==n-1 else 20
        else:
            x=8+min(50,max(0,i-5)*3)
            frame[24:42,x:x+10]=(100,200,240)
        writer.write(frame)
    writer.release()


def locked_dispatch(item_string):
    """Model two restarted API workers sharing an immutable receipt and slot lock."""
    item=Path(item_string);folder=item/'calls/step-00-a1'
    with slot_lock(item,folder.name):
        if read(folder/'call.json',{}).get('state')=='complete':return
        with (item/'posts.txt').open('a') as f:f.write('POST\n')
        save(folder/'call.json',{'state':'complete'})

class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.d=self.root/'G-1/00000'
        self.d.mkdir(parents=True)
        self.source=self.d/'source.mp4';clip(self.source,n=48)
        save(self.d/'input.json',{'item':'G-1/00000','family':'G-1','sample':'00000','source':str(self.source),'source_sha256':digest(self.source),'task':'Move the block.'})
        save(self.d/'plan.json',{'protocol':p.PROTOCOL,'category':'discrete_rigid'})
        self.spec={'protocol':p.PROTOCOL,'category':'discrete_rigid','strategy':'single_take','start_round':1,
          'source_timing':p.source_info(self.d),'actor':p.ACTOR,'hand_policy':'allowed','frames':['first.png','end.png'],
          'steps':[{'prompt':'Move the one block and withdraw.','seconds':3}],'join_fade_s':0}
        save(self.d/'design/steps.json',self.spec)
    def tearDown(self):self.tmp.cleanup()
    def test_declared_normalized_grounding_matches_actual_o22_native_geometry(self):
        original={'coordinate_space':'normalized_yx_1000','objects':[
          {'id':'yellow','box':[392,611,554,694]}, {'id':'blue','box':[323,280,501,370]}],
          'anchors':[{'ops':[{'op':'move','dx':-156,'dy':0},{'op':'move','dx':322,'dy':63}]}]}
        result=campaign.native_anchor_spec(original)
        self.assertEqual(result['objects'][0]['box'],[782,282,888,399])
        self.assertEqual(result['objects'][1]['box'],[358,233,474,361])
        self.assertEqual([(o['dx'],o['dy']) for o in result['anchors'][0]['ops']],[(-200,0),(412,45)])
        self.assertEqual(campaign.native_anchor_spec(result),result)
        self.assertEqual(original['objects'][0]['box'],[392,611,554,694])
        with self.assertRaises(Hold):campaign.native_anchor_spec(original,'unspecified')
    def test_prompt_upgrade_reuses_immutable_json_request_and_checks_media(self):
        frozen=campaign.stepwise.load_client()
        body={'model':'gemini','input':[{'type':'user_input','content':[
          {'type':'image','mime_type':'image/jpeg','data':'YWJj'}, {'type':'text','text':'old prompt'}]}],
          'response_format':{'schema':{'old':True}}}
        original=frozen.sanitize(body);save(self.d/'calls/anchor-plan-01/request.json',original)
        fresh=copy.deepcopy(body);fresh['input'][0]['content'][-1]['text']='new prompt';fresh['response_format']['schema']={'new':True}
        client=SimpleNamespace(sanitize=frozen.sanitize,json_request=lambda *args:fresh)
        restored=campaign.frozen_json_request(client,self.d/'calls/anchor-plan-01',[], 'new prompt',{})
        self.assertEqual(frozen.sanitize(restored),original)
        fresh['input'][0]['content'][0]['data']='ZGVm'
        with self.assertRaises(Hold):campaign.frozen_json_request(client,self.d/'calls/anchor-plan-01',[],'new prompt',{})
    def test_rejected_first_photo_requires_delivered_correction(self):
        with self.assertRaises(Hold):campaign.first_correction({'approve':False,'score':3})
        text=campaign.first_correction({'approve':False,'required_correction':['Lay strips flat.','Preserve horizontal orientation.']})
        self.assertIn('Lay strips flat. Preserve horizontal orientation.',text)
        self.assertIn('wrong count',campaign.first_correction({'approve':False,'problems':['wrong count']}))
    def ink_op(self):
        return {'op':'ink_stroke','points':[[100,100],[300,100],[200,300]],'closed':True,
          'width_px':3,'opacity':.8,'rgb':[180,35,25],
          'occluders':[[[170,80],[230,80],[230,120],[170,120]]],
          'surface_evidence':'A planar table; reviewed triangle path lies outside the target footprint.'}
    def test_ink_composition_preserves_background_texture_and_foreground(self):
        rng=np.random.default_rng(23)
        base=rng.integers(110,240,(720,1280,3),dtype=np.uint8)
        result=campaign.ink_stroke(base,self.ink_op())
        self.assertTrue(np.array_equal(result[80:121,170:231],base[80:121,170:231]))
        self.assertTrue(np.array_equal(result[400:],base[400:]))
        self.assertFalse(np.array_equal(result[100,110],base[100,110]))
        # Pigment darkens the existing textured photograph, rather than replacing it.
        self.assertTrue((result<=base).all())
        self.assertGreater(np.unique(result[100,110:150],axis=0).shape[0],10)
    def test_ink_composition_rejects_unbounded_or_unevidenced_geometry(self):
        base=np.full((720,1280,3),220,np.uint8)
        for field,value in [('points',[[0,0],[1280,30]]),('width_px',80),('opacity',float('nan')),
                            ('surface_evidence',''),('occluders',[[[0,0],[1,1]]])]:
            op=self.ink_op();op[field]=value
            with self.assertRaises(Hold):campaign.ink_stroke(base,op)
    def rejected(self,n=1):
        clip(self.d/f'attempts/a{n}.mp4')
        sha=digest(self.d/f'attempts/a{n}.mp4')
        save(self.d/f'review/a{n}.request.json',{'protocol':p.PROTOCOL,'video_sha256':sha,
            'timing':{'protocol':p.PROTOCOL,'eligible_for_acceptance':True,'ranges':[]}})
        save(self.d/f'review/a{n}.verdict.json',{'accept':False,'reviewer':'agent','evidence':['full motion checked'],
            'video_sha256':sha,'overall_score':3,'raw_clips_reviewed':True})
    def test_source_caps_and_baseline(self):
        self.assertEqual([p.step_cap(t) for t in (8.6,3.2,.8,3.5)],[7,2,1,2])
        p.validate_spec(self.d,self.spec,1)
        bad=copy.deepcopy(self.spec);bad['steps']*=2;bad['frames'].append('third.png')
        with self.assertRaises(Hold):p.validate_spec(self.d,bad,1)
        with self.assertRaises(Hold):p.requested_seconds(14)
    def test_repair_requires_failed_review_and_discrete_category(self):
        spec=copy.deepcopy(self.spec);spec.update(strategy='stepwise_repair',start_round=2)
        save(self.d/'design/steps.json',spec)
        with self.assertRaises(Hold):p.validate_spec(self.d,spec,2)
        self.rejected()
        save(self.d/'review/strategy-r2.verdict.json',{'approve':True,'reviewer':'agent','evidence':['one rigid move'],
            'previous_verdict_sha256':digest(self.d/'review/a1.verdict.json'),'steps_sha256':digest(self.d/'design/steps.json')})
        p.validate_spec(self.d,spec,2)
        spec['category']='continuous_physics';save(self.d/'plan.json',{'category':'continuous_physics'})
        with self.assertRaises(Hold):p.validate_spec(self.d,spec,2)
    def test_extra_images_rejected_before_any_api_or_claim(self):
        body={'input':[{'type':'image'}]*3}
        api=object.__new__(campaign.EvaluationAPI)
        with patch.object(campaign,'method_policy') as method:
            with self.assertRaises(Hold):api.call(self.d/'calls/step-00-a1',body,'video')
            method.assert_not_called()
        self.assertFalse((self.d/'omni-budget.json').exists())
        p.video_preflight({'input':[{'type':'image'}]*2})
        p.video_preflight({'previous_interaction_id':'id','input':'Correct the grasp'})
    def test_keyframe_edit_is_rejected_before_compositor_writes(self):
        with self.assertRaises(Hold):campaign.compose(self.d,{'anchors':[{'method':'edit'}]})
        self.assertFalse((self.d/'design/k00.png').exists())
    def test_whole_person_and_stale_timing_are_blocked(self):
        for key,val in [('actor','a farmer pushing a cart'),('source_timing',{'duration_s':8})]:
            bad={**self.spec,key:val}
            with self.assertRaises(Hold):p.validate_spec(self.d,bad)
    def test_compact_source_duration_export_and_final_state_survive(self):
        raw=self.d/'raw.mp4';clip(raw,n=25,marker=True)
        source={'frames':12,'fps':24.,'duration_s':.5}
        timing={'source_timing':source,'output_timing':source,'target_frames':12,'pad_frames':0,
                'ranges':[{'video':str(raw),'start_frame':0,'end_frame':25,'output_frames':12}]}
        out=self.d/'joined.mp4';p.render_join(out,timing)
        self.assertEqual(p.video_info(out)['frames'],12)
        cap=cv2.VideoCapture(str(out));cap.set(cv2.CAP_PROP_POS_FRAMES,11);ok,im=cap.read();cap.release()
        self.assertTrue(ok);self.assertGreater(float(im.mean()),230,'Unique last state must survive speedup')
    def test_multiple_odd_spans_quantized_before_join(self):
        ranges=[]
        for i,n in enumerate([25,26,26,27,27]):
            raw=self.d/f'raw{i}.mp4';clip(raw,n=n,marker=True)
            ranges.append({'video':str(raw),'start_frame':0,'end_frame':n,'output_frames':23})
        source={'frames':120,'fps':24.,'duration_s':5.}
        timing={'source_timing':source,'output_timing':source,'target_frames':120,'pad_frames':5,'ranges':ranges}
        out=self.d/'joined.mp4';p.render_join(out,timing)
        self.assertEqual(p.video_info(out)['frames'],120)
        cap=cv2.VideoCapture(str(out))
        for index in [22,45,68,91,114,119]:
            cap.set(cv2.CAP_PROP_POS_FRAMES,index);ok,im=cap.read();self.assertTrue(ok);self.assertGreater(float(im.mean()),230)
        cap.release()
    def test_continuous_does_not_shift_initial_pause_or_speed_up(self):
        spec={**self.spec,'category':'continuous_physics','hand_policy':'forbid'}
        save(self.d/'plan.json',{'category':'continuous_physics'});save(self.d/'design/steps.json',spec)
        raw=self.d/'raw.mp4';clip(raw,n=72)
        with patch.object(p,'active_range',return_value=(20,40)):
            result=p.fit_segments(self.d,spec,[raw])
        self.assertEqual(result['ranges'][0]['start_frame'],0)
        self.assertEqual(result['ranges'][0]['end_frame'],48)
        self.assertEqual(result['speed'],1.)
        with patch.object(p,'active_range',return_value=(20,70)):
            bad=p.fit_segments(self.d,spec,[raw])
        self.assertFalse(bad['eligible_for_acceptance']);self.assertEqual(bad['speed'],1.)
    def test_rejection_still_requires_full_raw_review(self):
        self.rejected()
        v=read(self.d/'review/a1.verdict.json');p.validate_final_review(self.d,1,v)
        del v['raw_clips_reviewed']
        with self.assertRaises(Hold):p.validate_final_review(self.d,1,v)
    def test_acceptance_cannot_delete_required_checks_from_request(self):
        self.rejected();r=read(self.d/'review/a1.request.json');r['timing']['required_review_checks']=[]
        save(self.d/'review/a1.request.json',r)
        with self.assertRaises(Hold):p.validate_final_review(self.d,1,{'accept':True,'raw_clips_reviewed':True})
    def test_low_source_fps_keeps_duration_without_low_fps_export(self):
        self.assertEqual(p.output_timing({'frames':86,'fps':10.,'duration_s':8.6}),{'frames':258,'fps':30.,'duration_s':8.6})
    def test_report_has_fixed_denominator_and_rejects_duplicate_items(self):
        cohort={'items':[{'item':'G-1/00000','source_sha256':digest(self.source)}]}
        self.rejected();r=stages.summarize(self.root,cohort)
        self.assertEqual(r['first_video_pass_rate']['denominator'],1)
        self.assertEqual(r['cumulative_yield']['denominator'],1)
        self.assertFalse(r['production_authorized'])
        with self.assertRaises(Hold):stages.summarize(self.root,{'items':cohort['items']*2})
    def test_round_two_without_round_one_cannot_be_a_recovered_success(self):
        self.rejected(2);v=read(self.d/'review/a2.verdict.json');v.update(accept=True,**{k:4 for k in ['overall_score','task_score','physics_score','identity_score','photographic_score','background_score']})
        save(self.d/'review/a2.verdict.json',v)
        r=stages.summarize(self.root,{'items':[{'item':'G-1/00000','source_sha256':digest(self.source)}]})
        self.assertEqual(r['cumulative_yield']['numerator'],0)
        self.assertEqual(r['repair_recovery']['numerator'],0)
        self.assertEqual(r['states'],{'review_hold':1})
    def test_source_content_mutation_invalidates_routing(self):
        self.source.write_bytes(b'changed')
        with self.assertRaises(Hold):p.validate_spec(self.d,self.spec)

    def prepare_composed_first(self):
        photo=np.full((720,1280,3),110,np.uint8);photo[220:280,220:280]=(60,160,230)
        cv2.imwrite(str(self.d/'design/natural_first.png'),photo)
        cv2.imwrite(str(self.d/'design/plate_all.png'),np.full_like(photo,110))
        anchor={'suitable':True,'actor':p.ACTOR,'hand_policy':'allowed',
                'objects':[{'id':'block','description':'wooden block','box':[210,210,290,290]}],
                'removal_prompt':'Remove the block and shadow.',
                'anchors':[{'method':'compose','ops':[{'op':'move','object':'block','dx':100,'dy':0,'angle':0}]}],
                'steps':[{'prompt':'Move the block right; hand leaves by1.4s.','seconds':3}]}
        save(self.d/'anchor-plan.json',anchor)
        with patch.object(stepwise,'ROOT',self.root):campaign.compose(self.d,anchor)
        return anchor
    def test_reviewed_repair_install_preserves_previous_spec_and_round(self):
        anchor=self.prepare_composed_first();self.rejected()
        old_sha=digest(self.d/'design/steps.json')
        plan=self.d/'repair.json';save(plan,{**anchor,'strategy':'stepwise_repair'})
        a=stages.prepare_repair(self.root,'G-1/00000',plan)
        b=stages.prepare_repair(self.root,'G-1/00000',plan)
        self.assertNotEqual(a['proposal'],b['proposal'],'A rejected proposal may be revised without spending an Omni round')
        proposal=Path(b['proposal']);approval=self.d/'approval.json'
        save(approval,{'approve':True,'reviewer':'independent agent','evidence':['all frames and motion prompts checked'],
                      'request_sha256':digest(proposal/'review/install-request.json')})
        result=stages.install_repair(self.root,'G-1/00000',proposal,approval)
        self.assertEqual(result['installed_round'],2)
        self.assertEqual(digest(self.d/'design/spec-history/before-r2/design/steps.json'),old_sha)
        spec=read(self.d/'design/steps.json');self.assertTrue(stepwise.approved_frames(self.d,spec))
        self.assertEqual(stepwise.current(self.d,spec)[:2],(2,[2]))
    def test_invalid_repair_install_cannot_change_active_plan(self):
        anchor=self.prepare_composed_first();self.rejected()
        old_sha=digest(self.d/'design/steps.json')
        plan=self.d/'repair.json';save(plan,{**anchor,'strategy':'stepwise_repair','hand_policy':'whole_person'})
        request=stages.prepare_repair(self.root,'G-1/00000',plan);proposal=Path(request['proposal'])
        approval=self.d/'approval.json';save(approval,{'approve':True,'reviewer':'agent','evidence':['proposal review'],
                      'request_sha256':digest(proposal/'review/install-request.json')})
        with self.assertRaises(Hold):stages.install_repair(self.root,'G-1/00000',proposal,approval)
        self.assertEqual(digest(self.d/'design/steps.json'),old_sha)
        self.assertFalse((self.d/'design/spec-history/before-r2').exists())
    def test_production_authorization_is_cohort_bound(self):
        cohort=self.d/'cohort.json';save(cohort,{'protocol':p.PROTOCOL,'items':[]})
        with self.assertRaises(Hold):stages.validate_authorization(self.root,cohort,{'cohort_sha256':'old','categories':{}})
    def test_legacy_unsupported_evidence_cannot_resolve_v2(self):
        save(self.d/'review/unsupported.json',{'reviewer':'agent','evidence':['old finding'],
             'source_sha256':digest(self.source),'status':'unsupported_composition'})
        r=stages.summarize(self.root,{'items':[{'item':'G-1/00000','source_sha256':digest(self.source)}]})
        self.assertFalse(r['first_pass_complete']);self.assertEqual(r['states'],{'pending':1})

    def test_strategy_switch_requires_complete_prior_raw_review(self):
        anchor=self.prepare_composed_first();self.rejected()
        v=read(self.d/'review/a1.verdict.json');del v['raw_clips_reviewed'];save(self.d/'review/a1.verdict.json',v)
        plan=self.d/'repair.json';save(plan,{**anchor,'strategy':'stepwise_repair'})
        with self.assertRaises(Hold):stages.prepare_repair(self.root,'G-1/00000',plan)
    def test_continuous_fractional_source_frame_does_not_fail(self):
        clip(self.source,n=32,fps=10)
        info=read(self.d/'input.json');info['source_sha256']=digest(self.source);save(self.d/'input.json',info)
        spec={**self.spec,'category':'continuous_camera_state','hand_policy':'forbid',
              'source_timing':p.source_info(self.d),'steps':[{'prompt':'Preserve timed event.','seconds':4}]}
        save(self.d/'plan.json',{'category':'continuous_camera_state'});save(self.d/'design/steps.json',spec)
        raw=self.d/'raw.mp4';clip(raw,n=96)
        with patch.object(p,'active_range',return_value=(10,65)):timing=p.fit_segments(self.d,spec,[raw])
        self.assertTrue(timing['eligible_for_acceptance']);self.assertEqual(timing['speed'],1.)
        self.assertEqual(timing['ranges'][0]['start_frame'],0);self.assertEqual(timing['target_frames'],96)

    def test_equal_aggregate_cannot_reauthorize_changed_item_evidence(self):
        cohort=self.d/'cohort.json';save(cohort,{'protocol':p.PROTOCOL,'items':[]})
        metrics={'first_pass_complete':True,'repair_pass_complete':True,'cumulative_yield':{'numerator':1,'denominator':1},'production_authorized':False}
        current={'categories':{'discrete_rigid':metrics},'items':[{'category':'discrete_rigid','evidence':'new reviewed hash'}]}
        report={'cohort_sha256':digest(cohort),'categories':{'discrete_rigid':{**metrics,'production_authorized':True}},
                'items':[{'category':'discrete_rigid','evidence':'old reviewed hash'}]}
        with patch.object(stages,'summarize',return_value=current):
            with self.assertRaises(Hold):stages.validate_authorization(self.root,cohort,report)
    def test_round_three_install_binds_all_prior_reviews_before_mutation(self):
        anchor=self.prepare_composed_first();self.rejected(1);self.rejected(2)
        old_sha=digest(self.d/'design/steps.json')
        plan=self.d/'repair.json';save(plan,{**anchor,'strategy':'stepwise_repair'})
        request=stages.prepare_repair(self.root,'G-1/00000',plan);proposal=Path(request['proposal'])
        approval=self.d/'approval.json';save(approval,{'approve':True,'reviewer':'agent','evidence':['proposal reviewed'],
                      'request_sha256':digest(proposal/'review/install-request.json')})
        first=read(self.d/'review/a1.verdict.json');first['evidence']=['replaced assessment'];save(self.d/'review/a1.verdict.json',first)
        with self.assertRaises(Hold):stages.install_repair(self.root,'G-1/00000',proposal,approval)
        self.assertEqual(digest(self.d/'design/steps.json'),old_sha)
        self.assertFalse((self.d/'design/spec-history/before-r3').exists())

    def test_overlapping_semantic_beats_do_not_sum_into_sequential_clips(self):
        campaign.validate_action_beats([{'seconds':6},{'seconds':1},{'seconds':2},{'seconds':3},{'seconds':4},{'seconds':5}],6)
        campaign.validate_action_beats([{'seconds':.5},{'seconds':1.0}],3)
        with self.assertRaises(Hold):campaign.validate_action_beats([{'seconds':7}],6)

    def test_corrected_first_prompt_preserves_no_output_request(self):
        client=SimpleNamespace(sanitize=lambda body:body);body={'corrected':'source layout'}
        old=self.d/'calls/first-01';save(old/'call.json',{'state':'retry','status':503,'retry_at':0})
        save(old/'request.json',{'original':'wrong layout'})
        gate={'attempt':1,'slot':'first-01-source-v1','prior_slot':'first-01','approve':True,
              'reviewer':'independent','evidence':['Source layout correction before any returned image'],
              'prior_receipt_sha256':digest(old/'call.json'),'prior_request_sha256':digest(old/'request.json'),
              'plan_sha256':digest(self.d/'plan.json'),'corrected_request_sha256':request_hash(client,body)}
        save(self.d/'review/first-request-version.json',gate)
        self.assertEqual(campaign.first_request_slot(self.d,1,body,client),self.d/'calls/first-01-source-v1')
        self.assertEqual(read(old/'request.json'),{'original':'wrong layout'})
        with self.assertRaises(Hold):campaign.first_request_slot(self.d,1,{'different':True},client)
        save(old/'call.json',{'state':'unknown','status':503})
        with self.assertRaises(Hold):campaign.first_request_slot(self.d,1,body,client)

class RequestAccountingTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.item=Path(self.tmp.name);self.folder=self.item/'calls/step-00-a3'
        self.client=SimpleNamespace(sanitize=lambda x:x)
        self.body={'input':[{'type':'image'},{'type':'image'}],'model':'test'}
        save(self.folder/'call.json',{'state':'fatal','status':400,'posts':1})
        save(self.folder/'request.json',{'input':[{'type':'image'}]*3})
        save(self.item/'design/steps.json',{'reviewed':'two endpoints'})
    def tearDown(self):self.tmp.cleanup()
    def approve(self):
        save(self.item/'review/request-amendments/step-00-a3.json',{'approve':True,'reviewer':'agent','evidence':['exact format correction'],
            'rejected_receipt_sha256':digest(self.folder/'call.json'),'rejected_request_sha256':digest(self.folder/'request.json'),
            'corrected_request_sha256':request_hash(self.client,self.body),'steps_sha256':digest(self.item/'design/steps.json')})
    def test_no_candidate_rejection_and_successful_mixed_round(self):
        save(self.item/'calls/step-01-a3/call.json',{'state':'complete'})
        ledger=reserve(self.item,'step-00-a3','candidate_revision_rounds')
        self.assertEqual(ledger['generated_rounds'],[3]);self.assertEqual(ledger['generated_slots'],1)
        self.assertEqual(ledger['confirmed_request_rejections'],1)
        self.approve()
        with slot_lock(self.item,'step-00-a3'):amend_rejected_request(self.item,self.folder,self.body,self.client)
        self.assertEqual(len(list((self.item/'request-history/step-00-a3').glob('rejected-*/call.json'))),1)
        with self.assertRaises(Hold):reserve(self.item,'step-00-a4','candidate_revision_rounds')
    def test_unknown_with_stale_400_or_503_is_never_refunded(self):
        for state in ['unknown','submitting','received','invalid']:
            for status in [400,503]:
                save(self.folder/'call.json',{'state':state,'status':status})
                self.assertEqual(evidence_state(self.folder),'outcome_held')
    def test_surviving_segment_is_generated_even_with_rejected_receipt(self):
        segment=self.item/'segments/s0_a3.mp4';segment.parent.mkdir();segment.write_bytes(b'returned video')
        self.assertEqual(evidence_state(self.folder),'generated')
        ledger=reserve(self.item,'step-00-a3','candidate_revision_rounds');self.assertEqual(ledger['generated_slots'],1)
        segment.unlink();ledger=reserve(self.item,'step-00-a3','candidate_revision_rounds');self.assertEqual(ledger['generated_slots'],1)
    def test_response_evidence_prevents_refund(self):
        save(self.folder/'call.json',{'state':'fatal','status':400,'response_id':'provider-result'})
        self.assertEqual(evidence_state(self.folder),'outcome_held')
    def test_amendment_body_remains_bound_after_dns_or_crash(self):
        self.approve();amend_rejected_request(self.item,self.folder,self.body,self.client)
        with self.assertRaises(Hold):amend_rejected_request(self.item,self.folder,{**self.body,'changed':True},self.client)
        # Simulate the crash after directory move and before new manifest installation.
        (self.folder/'amendment.json').unlink();self.folder.rmdir()
        self.assertTrue(amend_rejected_request(self.item,self.folder,self.body,self.client))
        self.assertTrue((self.folder/'amendment.json').exists())
    def test_reactivated_known_slot_cannot_bypass_total_call_cap(self):
        reserve(self.item,'step-00-a3','generation_calls_per_item')
        for i in range(1,4):reserve(self.item,f'step-{i:02}-a1','generation_calls_per_item')
        self.approve();amend_rejected_request(self.item,self.folder,self.body,self.client)
        with self.assertRaises(Hold):reserve(self.item,'step-00-a3','generation_calls_per_item')

    def test_invalid_partial_video_remains_a_dispatch_hold(self):
        save(self.folder/'call.json',{'state':'invalid','status':503})
        (self.folder/'video.tmp.mp4').write_bytes(b'partial download')
        self.assertEqual(evidence_state(self.folder),'generated')
        self.assertTrue(dispatch_held(self.folder))
        api=object.__new__(campaign.EvaluationAPI)
        with patch.object(campaign.stepwise.RepairAPI,'_call') as submit:
            with self.assertRaises(Hold):api._call(self.item/'calls/step-01-a3',self.body,'video')
            submit.assert_not_called()
    def test_amended_generated_slot_cannot_replay_after_receipt_loss(self):
        self.approve();amend_rejected_request(self.item,self.folder,self.body,self.client)
        reserve(self.item,'step-00-a3','candidate_revision_rounds')
        save(self.folder/'call.json',{'state':'complete'})
        reserve(self.item,'step-00-a3','candidate_revision_rounds')
        (self.folder/'call.json').unlink()
        with self.assertRaises(Hold):amend_rejected_request(self.item,self.folder,self.body,self.client)
    def test_damaged_rejection_history_blocks_amendment_recovery(self):
        self.approve();amend_rejected_request(self.item,self.folder,self.body,self.client)
        archived=next((self.item/'request-history/step-00-a3').glob('rejected-*/call.json'))
        save(archived,{'changed':'history'})
        with self.assertRaises(Hold):amend_rejected_request(self.item,self.folder,self.body,self.client)
    def test_two_processes_dispatch_logical_slot_once_and_alias_is_rejected(self):
        workers=[multiprocessing.get_context('spawn').Process(target=locked_dispatch,args=(str(self.item),))for _ in range(2)]
        for worker in workers:worker.start()
        for worker in workers:worker.join(10);self.assertEqual(worker.exitcode,0)
        self.assertEqual((self.item/'posts.txt').read_text().splitlines(),['POST'])
        with self.assertRaises(Hold):
            with slot_lock(self.item,'step-0-a1'):pass

if __name__=='__main__':unittest.main()
