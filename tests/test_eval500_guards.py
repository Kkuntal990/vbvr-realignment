"""No-network tests for strict budget and the user-requested pre-launch stop."""
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch,Mock
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts/natural_prompts'))
from omni_budget import reserve
from run_omni_round10_codex import Hold,save
import run_eval500 as campaign
import run_stepwise_repairs as stepwise
from run_omni_round10_codex import digest
import eval500_dedupe as dedupe

class BudgetTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.item=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def test_noun_only_removal_becomes_an_explicit_clean_plate_edit(self):
        prompt=campaign.clean_plate_prompt('three iced biscuits and their shadows')
        self.assertIn('REMOVE',prompt)
        self.assertIn('Keep all other objects',prompt)
        self.assertIn('three iced biscuits and their shadows',prompt)
        with self.assertRaises(Hold):campaign.clean_plate_prompt('')
    def test_repair_queue_recovers_missing_copy_but_never_overwrites_original(self):
        job={'name':'repair-plate-02','output':'design/repairs/plate-02.png'}
        save(self.item/'repair-image-jobs.json',[job])
        save(self.item/'calls/repair-plate-02/result.json',{'sha256':'pending'})
        self.assertEqual(campaign.pending_repair_jobs(self.item),[job])
        output=self.item/job['output'];output.parent.mkdir(parents=True);output.write_bytes(b'plate')
        save(self.item/'calls/repair-plate-02/result.json',{'sha256':digest(output)})
        self.assertEqual(campaign.pending_repair_jobs(self.item),[])
        for unsafe in ['design/natural_first.png','../outside.png','/tmp/outside.png']:
            save(self.item/'repair-image-jobs.json',[{**job,'output':unsafe}])
            with self.assertRaises(Hold):campaign.pending_repair_jobs(self.item)
    def test_anchor_repair_cannot_submit_without_current_first_approval(self):
        client,api=Mock(),Mock()
        with patch.object(campaign,'first_candidate',return_value=1),patch.object(campaign,'first_gate',return_value=False):
            with self.assertRaises(Hold):campaign.repair_image_job(client,api,self.item,{})
        api.call.assert_not_called()
    def test_four_parallel_segments_cannot_exceed_three(self):
        def go(i):
            try:reserve(self.item,f'step-{i:02}-a1','generation_calls_per_item');return True
            except Hold:return False
        with ThreadPoolExecutor(max_workers=4) as p:self.assertEqual(sum(p.map(go,range(4))),3)
    def test_transport_retry_reuses_slot_but_previous_turn_costs_one(self):
        for _ in range(5):reserve(self.item,'step-00-a1','generation_calls_per_item')
        reserve(self.item,'step-00-a2','generation_calls_per_item')
        ledger=reserve(self.item,'step-00-a3','generation_calls_per_item')
        self.assertEqual(len(ledger['slots']),3)
        with self.assertRaises(Hold):reserve(self.item,'step-01-a1','generation_calls_per_item')
    def test_receipts_survive_missing_ledger_and_unknown_cannot_refund(self):
        for i,state in enumerate(['complete','unknown','submitting']):
            save(self.item/f'calls/step-{i:02}-a1/call.json',{'state':state})
        with self.assertRaises(Hold):reserve(self.item,'step-03-a1','generation_calls_per_item')
    def test_revision_budget_is_explicit_and_no_fourth_round(self):
        for i in range(6):reserve(self.item,f'step-{i:02}-a1','candidate_revision_rounds')
        with self.assertRaises(Hold):reserve(self.item,'step-00-a4','candidate_revision_rounds')
        with self.assertRaises(Hold):reserve(self.item,'step-00-a2','generation_calls_per_item')
    def test_disabled_campaign_cannot_even_load_credentials(self):
        with patch.object(campaign,'read',return_value={'generation_enabled':False,'hold_reason':'User requested qualification first'}),patch.object(campaign.stepwise,'load_client') as client:
            with self.assertRaises(Hold):campaign.make_api()
            client.assert_not_called()
    def test_stale_video_review_cannot_accept_or_start_retry(self):
        video=self.item/'attempts/a1.mp4';video.parent.mkdir();video.write_bytes(b'candidate bytes')
        save(self.item/'review/a1.request.json',{'video_sha256':digest(video)})
        save(self.item/'review/a1.verdict.json',{'accept':True,'overall_score':5,'reviewer':'independent','evidence':['inspected'],'video_sha256':'stale'})
        self.assertIsNone(stepwise.current(self.item,{'steps':[{}]}))
        self.assertFalse((self.item/'final.json').exists())
        self.assertTrue((self.item/'review/verdict-hold.json').exists())
    def test_full_generation_needs_hash_bound_qualification(self):
        cfg={'generation_enabled':True,'omni_try_unit':'generation_calls_per_item','phase':'production','production_qualification_report':None}
        with patch.object(campaign,'read',return_value=cfg):
            with self.assertRaises(Hold):campaign.method_policy()
    def test_calibration_needs_predeclared_items(self):
        cfg={'generation_enabled':True,'omni_try_unit':'generation_calls_per_item','phase':'qualification','qualification_items':[]}
        with patch.object(campaign,'read',return_value=cfg):
            with self.assertRaises(Hold):campaign.method_policy()
    def test_execution_subset_cannot_replace_or_expand_the_pilot(self):
        cfg={'generation_enabled':True,'omni_try_unit':'candidate_revision_rounds',
             'phase':'qualification','qualification_items':['O-29/00000','G-16/00000']}
        for selected in [[],['G-999/00000'],'O-29/00000',[None]]:
            with patch.object(campaign,'read',return_value={**cfg,'execution_items':selected}):
                with self.assertRaises(Hold):campaign.method_policy()
        with patch.object(campaign,'read',return_value={**cfg,'execution_items':['O-29/00000']}):
            self.assertEqual(campaign.method_policy()['qualification_items'],cfg['qualification_items'])
    def test_missing_migration_receipts_block_before_claim_or_budget_reservation(self):
        cfg={'execution_items':['O-29/00000']}
        api=campaign.EvaluationAPI(self.item,SimpleNamespace(),{})
        with patch.object(campaign,'ROOT',self.item),patch.object(campaign,'method_policy',return_value=cfg),patch.object(campaign.dedupe,'claim') as claim,patch.object(campaign,'reserve') as budget:
            with self.assertRaises(Hold):
                api.call(self.item/'G-16/00000/calls/step-00-a2',{'model':'omni'},'video')
            claim.assert_not_called();budget.assert_not_called()
        self.assertFalse((self.item/'G-16').exists())
    def test_supervisor_only_launches_the_reconciled_subset(self):
        import supervise_eval500 as supervisor
        cfg={'phase':'qualification','qualification_items':['O-29/00000','G-16/00000'],
             'execution_items':['O-29/00000']}
        with patch.object(supervisor,'read',return_value=cfg):
            commands=supervisor.commands()
        for worker in ['work','videos']:
            argv=commands[worker][0]
            self.assertEqual(argv[argv.index('--items')+1:],['O-29/00000'])
    def test_new_campaign_directory_cannot_reset_canonical_budget(self):
        ledger=self.item/'canonical/G-3/00000.json';a=self.item/'run-a/G-3/00000';b=self.item/'run-b/G-3/00000'
        reserve(a,'step-00-a1','candidate_revision_rounds',ledger_path=ledger,source_sha256='source')
        with self.assertRaises(Hold):reserve(b,'step-00-a1','candidate_revision_rounds',ledger_path=ledger,source_sha256='source')
    def test_scores_above_five_do_not_pass(self):
        video=self.item/'attempts/a1.mp4';video.parent.mkdir();video.write_bytes(b'candidate bytes');sha=digest(video)
        save(self.item/'review/a1.request.json',{'video_sha256':sha})
        v={k:6 for k in ['overall_score','task_score','physics_score','identity_score','photographic_score','background_score']}
        save(self.item/'review/a1.verdict.json',{**v,'accept':True,'reviewer':'independent','evidence':['inspected'],'video_sha256':sha})
        self.assertIsNone(stepwise.current(self.item,{'steps':[{}]}));self.assertFalse((self.item/'final.json').exists())
    def test_cross_session_failed_video_and_active_reservation_are_excluded(self):
        root=self.item/'runs/current';root.mkdir(parents=True)
        save(root/'manifest.json',{'items':[{'item':f'G-3/{i:05}'}for i in range(3)]})
        save(root/'review/cross-session-dedupe-c.json',{'blocked_items':['G-3/00002']})
        failed=self.item/'runs/other/G-3/00000/attempts/a1.mp4';failed.parent.mkdir(parents=True);failed.write_bytes(b'rejected video')
        save(root/'G-3/00001/input.json',{'prepared_only':True})
        with patch.object(dedupe,'active_allocations',return_value={'G-3/00001':[{'run':'active-other'}]}):
            result=dedupe.discover(root);self.assertEqual(result['blocked_count'],3);self.assertEqual(result['remaining_count'],0)
            with self.assertRaises(Hold):dedupe.claim(root,'G-3/00000','source')
    def test_offline_inventory_does_not_reserve_but_claim_is_exclusive(self):
        runs=self.item/'runs';a=runs/'run-a';b=runs/'run-b'
        for root in [a,b]:
            save(root/'manifest.json',{'items':[{'item':'G-3/00000'}]})
            save(root/'review/cross-session-dedupe-c.json',{'blocked_items':[]})
            save(root/'G-3/00000/input.json',{'prepared_only':True})
        with patch.object(dedupe,'active_allocations',return_value={}):
            self.assertEqual(dedupe.discover(a)['remaining_items'],['G-3/00000'])
            dedupe.claim(a,'G-3/00000','source')
            with self.assertRaises(Hold):dedupe.claim(b,'G-3/00000','source')
            dedupe.claim(a,'G-3/00000','source')  # Same owner can continue its reviewed revisions.
    def segment_fixture(self):
        d=self.item;spec={'frames':['k00.png','k01.png'],'steps':[{'prompt':'Move one object','seconds':4}], 'actor':'one adult hand','join_fade_s':0}
        (d/'design').mkdir();(d/'design/k00.png').write_bytes(b'first');(d/'design/k01.png').write_bytes(b'last')
        save(d/'design/steps.json',spec);save(d/'input.json',{'source_sha256':'canonical'})
        p=d/'segments/s0_a1.mp4';p.parent.mkdir();p.write_bytes(b'segment-one')
        save(p.with_suffix('.json'),{'binding':stepwise.segment_binding(d,spec,0),'video_sha256':digest(p)})
        return d,spec,p
    def test_changed_anchor_invalidates_existing_segment(self):
        d,spec,p=self.segment_fixture();self.assertTrue(stepwise.segment_matches(d,spec,0,1))
        (d/'design/k01.png').write_bytes(b'changed ending')
        self.assertFalse(stepwise.segment_matches(d,spec,0,1))
        with self.assertRaises(Hold):stepwise.join(d,spec,1,[1])
    def test_existing_join_cannot_be_relabelled(self):
        d,spec,p=self.segment_fixture();out=d/'attempts/a1.mp4';out.parent.mkdir();out.write_bytes(b'old join')
        save(out.with_suffix('.json'),{'join_binding':{'different':'inputs'},'video_sha256':digest(out)})
        with self.assertRaises(Hold):stepwise.join(d,spec,1,[1])
        self.assertEqual(out.read_bytes(),b'old join')
    def test_changed_endpoints_force_fresh_instead_of_previous_turn(self):
        d,spec,p=self.segment_fixture()
        save(d/'calls/step-00-a1/result.json',{'response_id':'previous','key':'original-project'})
        (d/'design/k01.png').write_bytes(b'new approved ending')
        generated=d/'calls/output.mp4';generated.write_bytes(b'new generation')
        result={'path':'calls/output.mp4','sha256':digest(generated)}
        client=SimpleNamespace(continue_request=Mock(),video_generate_request=Mock(return_value={'fresh':True}))
        api=SimpleNamespace(call=Mock(return_value=result))
        with patch.object(stepwise,'ROOT',d),patch.object(stepwise,'approved_frames',return_value=True):
            stepwise.segment_job(client,api,d,spec,0,2,'Use revised endpoint','previous')
        client.continue_request.assert_not_called();client.video_generate_request.assert_called_once()
        self.assertEqual(campaign.read(d/'segments/s0_a2.json')['mode'],'fresh')
    def test_detail_reference_mutation_invalidates_gate_and_segment_reuse(self):
        d,spec,p=self.segment_fixture()
        (d/'design/detail.png').write_bytes(b'reviewed crop')
        spec['steps'][0]['reference_images']=['detail.png'];save(d/'design/steps.json',spec)
        save(p.with_suffix('.json'),{'binding':stepwise.segment_binding(d,spec,0),'video_sha256':digest(p)})
        save(d/'review/keyframes-verdict.json',{'approve':True,'reviewer':'independent','evidence':['all anchors and detail inspected'],
             'frame_sha256':stepwise.hashes(d,spec),'steps_sha256':digest(d/'design/steps.json')})
        self.assertTrue(stepwise.approved_frames(d,spec));self.assertTrue(stepwise.segment_matches(d,spec,0,1))
        (d/'design/detail.png').write_bytes(b'unreviewed different crop')
        self.assertFalse(stepwise.approved_frames(d,spec));self.assertFalse(stepwise.segment_matches(d,spec,0,1))
    def test_provider_rejected_extra_images_block_before_submission(self):
        d,spec,p=self.segment_fixture()
        (d/'design/detail.png').write_bytes(b'reviewed crop')
        spec['steps'][0]['reference_images']=['detail.png'];save(d/'design/steps.json',spec)
        save(d/'review/keyframes-verdict.json',{'approve':True,'reviewer':'independent','evidence':['all anchors and detail inspected'],
             'frame_sha256':stepwise.hashes(d,spec),'steps_sha256':digest(d/'design/steps.json')})
        client,api=Mock(),Mock()
        with self.assertRaisesRegex(Hold,'maximum2 images'):
            stepwise.segment_job(client,api,d,spec,0,3,'Identify this target','fresh')
        client.video_generate_request.assert_not_called();api.call.assert_not_called()
        self.assertFalse((d/'calls/step-00-a3').exists())
    def test_reference_cannot_escape_reviewed_design_directory(self):
        d,spec,p=self.segment_fixture();outside=d/'private.png';outside.write_bytes(b'not a task image')
        (d/'design/escape.png').symlink_to(outside)
        for value in [['../private.png'],[str(outside)],['escape.png'],['missing.png'],'detail.png']:
            spec['steps'][0]['reference_images']=value
            with self.assertRaises(Hold):stepwise.step_references(d,spec,0)

if __name__=='__main__':unittest.main()
