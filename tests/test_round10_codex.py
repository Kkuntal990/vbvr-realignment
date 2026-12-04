"""Paid submission safety and strict selection gates; all provider calls are mocked."""
from pathlib import Path
import multiprocessing
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/natural_prompts"))
import run_omni_round10_codex as pipeline
import supervise_round10_codex as supervisor


def simultaneous_save(path, marker, barrier):
    original_replace = pipeline.os.replace

    def replace_together(source, destination):
        barrier.wait(timeout=20)
        original_replace(source, destination)

    with patch.object(pipeline.os, "replace", side_effect=replace_together):
        pipeline.save(Path(path), {"writer": marker, "payload": marker * 10000})


class AtomicSaveTests(unittest.TestCase):
    def test_independent_processes_can_publish_the_same_file(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "status.json"
            context = multiprocessing.get_context("spawn")
            barrier = context.Barrier(2)
            workers = [context.Process(target=simultaneous_save,
                       args=(str(path), marker, barrier)) for marker in ["a", "b"]]
            try:
                for worker in workers:
                    worker.start()
                for worker in workers:
                    worker.join(timeout=30)
                    self.assertEqual(worker.exitcode, 0)
                value = pipeline.read(path)
                self.assertIn(value["writer"], ["a", "b"])
                self.assertEqual(value["payload"], value["writer"] * 10000)
                self.assertEqual(list(Path(temp).glob("*.tmp")), [])
            finally:
                for worker in workers:
                    if worker.is_alive():
                        worker.terminate()
                        worker.join(timeout=5)

    def test_failed_replace_preserves_old_file_and_cleans_temporary(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "status.json"
            pipeline.save(path, {"version": 1})
            with patch.object(pipeline.os, "replace", side_effect=OSError("failed")):
                with self.assertRaises(OSError):
                    pipeline.save(path, {"version": 2})
            self.assertEqual(pipeline.read(path), {"version": 1})
            self.assertEqual(list(Path(temp).glob("*.tmp")), [])


class Unknown(Exception):
    pass


class ProviderError(Exception):
    def __init__(self, status):
        self.status = status
        super().__init__(f"HTTP {status}")


class FakeClient:
    API = "https://generativelanguage.googleapis.com/v1beta"
    RETRYABLE = {429, 503}
    UnknownOutcomeError = Unknown
    GoogleApiError = ProviderError
    sanitize = staticmethod(lambda body: body)
    load_keys = staticmethod(lambda: [SimpleNamespace(name="project-a", secret="fake"),
                                     SimpleNamespace(name="project-b", secret="fake")])
    output_text = staticmethod(lambda response: '{"ok": true}')

    def __init__(self):
        self.posts = []
        self.error = None

    def interact(self, body, key, **options):
        self.posts.append((body, key.name, options))
        if self.error:
            raise self.error
        return {"id": "fake-interaction"}, {"attempts": [{"status": 200}]}


class APISafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.client = FakeClient()
        self.api = pipeline.API(self.root, self.client, {"transport_retry_delays_s": [60, 180, 600],
            "provider_failure_pause_s": [900, 1800, 3600]})
        self.body = {"model": "fake", "response_format": {"schema": {"type": "object",
            "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]}}}
        self.dns = patch.object(self.api, "preflight")
        self.dns.start()
        self.disk = patch.object(pipeline.shutil, 'disk_usage', return_value=SimpleNamespace(free=10*1024**3))
        self.disk.start()

    def tearDown(self):
        self.dns.stop()
        self.disk.stop()
        self.temp.cleanup()

    def test_cached_success_does_not_resubmit(self):
        first = self.api.call(self.root / "call", self.body)
        self.assertTrue(first["value"]["ok"])
        self.assertEqual(first, self.api.call(self.root / "call", self.body))
        self.assertEqual(len(self.client.posts), 1)
        self.assertEqual(self.client.posts[0][2]["attempts"], 1)

    def test_unknown_outcome_stays_held_after_restart(self):
        self.client.error = Unknown("connection lost")
        with self.assertRaises(pipeline.Hold):
            self.api.call(self.root / "call", self.body)
        self.client.error = None
        restarted = pipeline.API(self.root, self.client, self.api.policy)
        with self.assertRaises(pipeline.Hold):
            restarted.call(self.root / "call", self.body)
        self.assertEqual(len(self.client.posts), 1)

    def test_interrupted_submitting_call_is_not_sent_again(self):
        self.client.error = KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.api.call(self.root / "call", self.body)
        with self.assertRaises(pipeline.Hold):
            self.api.call(self.root / "call", self.body)
        self.assertEqual(len(self.client.posts), 1)

    def test_confirmed_transient_failure_requires_interval(self):
        self.client.error = ProviderError(503)
        with self.assertRaises(pipeline.RetryLater):
            self.api.call(self.root / "call", self.body)
        self.client.error = None
        with self.assertRaises(pipeline.RetryLater):
            self.api.call(self.root / "call", self.body)
        self.assertEqual(len(self.client.posts), 1)
        record = pipeline.read(self.root / "call/call.json")
        self.assertGreater(record["retry_at"], time.time()+50)
        with self.assertRaises(pipeline.RetryLater):
            self.api.call(self.root / "other-sample", self.body)
        with patch.object(pipeline.time, "time", return_value=record["retry_at"]+1):
            self.api.call(self.root / "call", self.body)
        self.assertEqual(len(self.client.posts), 2)

    def test_previous_turn_uses_parent_project(self):
        self.api.call(self.root / "call", self.body, key_name="project-b")
        self.assertEqual(self.client.posts[0][1], "project-b")

    def test_429_retry_keeps_project_and_continuation_503_stays_pinned(self):
        for status, key_name in [(429, None), (503, 'project-b')]:
            with self.subTest(status=status):
                self.api.cooldown_at = 0
                folder = self.root / str(status)
                self.client.error = ProviderError(status)
                with self.assertRaises(pipeline.RetryLater):
                    self.api.call(folder, self.body, key_name=key_name)
                first_key = self.client.posts[-1][1]
                self.client.error = None
                retry_at = pipeline.read(folder / 'call.json')['retry_at']
                with patch.object(pipeline.time, 'time', return_value=retry_at+1):
                    self.api.call(folder, self.body, key_name=key_name)
                self.assertEqual(self.client.posts[-1][1], first_key)

    def test_parallel_paid_calls_obey_concurrency_cap(self):
        policy = {**self.api.policy, 'max_concurrent_paid_calls': 2}
        api = pipeline.API(self.root, self.client, policy)
        lock = threading.Lock()
        active, peak = 0, 0
        original = self.client.interact
        def delayed(*args, **kwargs):
            nonlocal active, peak
            with lock:
                active += 1
                peak = max(peak, active)
            try:
                time.sleep(.03)
                return original(*args, **kwargs)
            finally:
                with lock:
                    active -= 1
        with patch.object(api, 'preflight'), patch.object(self.client, 'interact', side_effect=delayed):
            with ThreadPoolExecutor(max_workers=4) as pool:
                list(pool.map(lambda i: api.call(self.root / str(i), self.body), range(8)))
        self.assertEqual(len(self.client.posts), 8)
        self.assertEqual(peak, 2)

    def test_dns_failure_never_records_a_submission(self):
        self.api.preflight.side_effect = pipeline.RetryLater("DNS failed", time.time()+60)
        with self.assertRaises(pipeline.RetryLater):
            self.api.call(self.root / "call", self.body)
        self.assertFalse((self.root / "call/call.json").exists())
        self.assertEqual(self.client.posts, [])

    def test_low_disk_never_submits_or_spends_an_attempt(self):
        with patch.object(pipeline.shutil, 'disk_usage', return_value=SimpleNamespace(free=100)):
            with self.assertRaises(pipeline.RetryLater):
                self.api.call(self.root / 'call', self.body)
        self.assertEqual(self.client.posts, [])
        self.assertFalse((self.root / 'call/call.json').exists())

    def test_request_mutation_does_not_reuse_cached_result(self):
        self.api.call(self.root / "call", self.body)
        with self.assertRaises(pipeline.Hold):
            self.api.call(self.root / "call", {**self.body, "input": "different"})

    def test_image_route_fallback_keeps_cooldown_and_unknown_outcome_hold(self):
        import round11_google_transport as transport
        self.api.policy.update(primary_transport_image='generateContent',
            overload_retry_transport_image='interactions', overload_retry_transport_after=3)
        body = {'model': 'image-model', 'response_format': {'type': 'image'},
            'input': [{'type': 'user_input', 'content': [{'type': 'text', 'text': 'unchanged scene'}]}]}
        folder = self.root/'image'
        with patch.object(transport, 'call', side_effect=ProviderError(503)) as alternate:
            now = time.time()
            for _ in range(3):
                with patch.object(pipeline.time, 'time', return_value=now):
                    with self.assertRaises(pipeline.RetryLater):self.api.call(folder, body, 'image')
                now = pipeline.read(folder/'call.json')['retry_at']+1
            self.assertEqual(alternate.call_count, 3)
            with patch.object(pipeline.time, 'time', return_value=now-2):
                with self.assertRaises(pipeline.RetryLater):self.api.call(folder, body, 'image')
            self.assertEqual(self.client.posts, [])
            self.client.error = Unknown('lost response')
            with patch.object(pipeline.time, 'time', return_value=now):
                with self.assertRaises(pipeline.Hold):self.api.call(folder, body, 'image')
            self.assertEqual(len(self.client.posts), 1)
            self.assertEqual(self.client.posts[0][0], body)
            self.assertEqual(alternate.call_count, 3)
            self.client.error = None
            with self.assertRaises(pipeline.Hold):self.api.call(folder, body, 'image')
            self.assertEqual(len(self.client.posts), 1)

    def test_image_route_fallback_does_not_switch_after_429(self):
        import round11_google_transport as transport
        self.api.policy.update(primary_transport_image='generateContent',
            overload_retry_transport_image='interactions', overload_retry_transport_after=3)
        body = {'model': 'image-model', 'response_format': {'type': 'image'},
            'input': [{'type': 'user_input', 'content': [{'type': 'text', 'text': 'unchanged scene'}]}]}
        folder = self.root/'image'
        with patch.object(transport, 'call', side_effect=ProviderError(429)) as alternate:
            now = time.time()
            for _ in range(4):
                with patch.object(pipeline.time, 'time', return_value=now):
                    with self.assertRaises(pipeline.RetryLater):self.api.call(folder, body, 'image')
                now = pipeline.read(folder/'call.json')['retry_at']+1
            self.assertEqual(alternate.call_count, 4)
            self.assertEqual(self.client.posts, [])

    def test_image_fallback_counts_confirmed_503_not_total_posts(self):
        import round11_google_transport as transport
        self.api.policy.update(primary_transport_image='generateContent',
            overload_retry_transport_image='interactions', overload_retry_transport_after=3)
        body = {'model': 'image-model', 'response_format': {'type': 'image'},
            'input': [{'type': 'user_input', 'content': [{'type': 'text', 'text': 'unchanged scene'}]}]}
        folder = self.root/'image'
        with patch.object(transport, 'call') as alternate:
            now = time.time()
            for status in [429, 429, 503, 503, 503]:
                alternate.side_effect = ProviderError(status)
                with patch.object(pipeline.time, 'time', return_value=now):
                    with self.assertRaises(pipeline.RetryLater):self.api.call(folder, body, 'image')
                now = pipeline.read(folder/'call.json')['retry_at']+1
            self.assertEqual(alternate.call_count, 5)
            self.assertEqual(self.client.posts, [])
            self.client.error = Unknown('lost response')
            with patch.object(pipeline.time, 'time', return_value=now):
                with self.assertRaises(pipeline.Hold):self.api.call(folder, body, 'image')
            self.assertEqual(len(self.client.posts), 1)

    def test_request_local_503_does_not_pause_unrelated_work_or_replay_early(self):
        import run_stepwise_repairs as repairs
        policy={**self.api.policy,'503_backoff_scope':'request'}
        api=repairs.RepairAPI(self.root,self.client,policy)
        failed=self.root/'F/00000/calls/first';other=self.root/'F/00001/calls/first'
        self.client.error=ProviderError(503)
        with patch.object(api,'preflight'):
            with self.assertRaises(pipeline.RetryLater):api.call(failed,self.body)
            self.client.error=None
            api.call(other,self.body)
            with self.assertRaises(pipeline.RetryLater):api.call(failed,self.body)
        self.assertEqual(len(self.client.posts),2)
        restarted=repairs.RepairAPI(self.root,self.client,policy)
        with patch.object(restarted,'preflight'):
            restarted.call(self.root/'F/00002/calls/first',self.body)
            with self.assertRaises(pipeline.RetryLater):restarted.call(failed,self.body)
        self.assertEqual(len(self.client.posts),3)

    def test_request_local_503_policy_preserves_shared_429_after_restart(self):
        import run_stepwise_repairs as repairs
        policy={**self.api.policy,'503_backoff_scope':'request'}
        api=repairs.RepairAPI(self.root,self.client,policy)
        self.client.error=ProviderError(429)
        with patch.object(api,'preflight'):
            with self.assertRaises(pipeline.RetryLater):api.call(self.root/'F/00000/calls/first',self.body)
        self.client.error=None
        restarted=repairs.RepairAPI(self.root,self.client,policy)
        with patch.object(restarted,'preflight'):
            with self.assertRaises(pipeline.RetryLater):restarted.call(self.root/'F/00001/calls/first',self.body)
        self.assertEqual(len(self.client.posts),1)


class QualityGateTests(unittest.TestCase):
    def test_independent_adjudication_is_bound_to_both_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            first, abstract = folder/'first.png', folder/'abstract.png'
            first.write_bytes(b'photo'); abstract.write_bytes(b'source')
            verdict = {'reviewer':'independent agent', 'evidence':'Nine distinct objects counted',
                       'approve':True, 'first_sha256':pipeline.digest(first),
                       'abstract_sha256':pipeline.digest(abstract)}
            pipeline.save(folder/'independent-first-adjudications.json', [verdict])
            self.assertEqual(pipeline.first_adjudication(folder, first, abstract), verdict)
            first.write_bytes(b'different photo')
            self.assertIsNone(pipeline.first_adjudication(folder, first, abstract))

    def test_initial_photo_repair_does_not_leak_final_actions(self):
        design = {"task_contract": "REMOVE_THE_RED_BALL", "physical_setup": "HAND_REMOVES_BALL",
                  "instance_map": [{"id": "ball", "real_identity": "red rubber ball", "start": "upper right",
                                    "end": "ABSENT_AT_END", "operation": "LIFT_AND_REMOVE"}]}
        prompt = pipeline.quality.first_repair_prompt(design, "Restore the missing ball")
        self.assertIn("upper right", prompt)
        self.assertIn("red rubber ball", prompt)
        for leaked in ("REMOVE_THE_RED_BALL", "HAND_REMOVES_BALL", "ABSENT_AT_END", "LIFT_AND_REMOVE"):
            self.assertNotIn(leaked, prompt)

    def test_supervisor_never_expands_or_restarts_a_completed_pilot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = {"items": [{"key": "A/1", "directory": "A/1"}, {"key": "B/1", "directory": "B/1"}]}
            pipeline.save(root / "A/1/state.json", {"stage": "first"})
            pipeline.save(root / "B/1/state.json", {"stage": "design"})
            process = {"selected_samples": ["A/1"]}
            self.assertEqual(supervisor.resume_scope(root, manifest, process, "pilot_retry_deferred"), ["A/1"])
            self.assertIsNone(supervisor.resume_scope(root, manifest, process, "pilot_complete"))
            pipeline.save(root / "A/1/state.json", {"stage": "accepted"})
            self.assertIsNone(supervisor.resume_scope(root, manifest, process, "pilot_retry_deferred"))

    def test_score_cannot_override_physics_failure(self):
        review = {"score": 5, "action": "accept", "task_pass": True, "physics_pass": False,
                  "identity_pass": True, "appearance_pass": True}
        self.assertFalse(pipeline.accepted(review))
        review["physics_pass"] = True
        self.assertTrue(pipeline.accepted(review))
        review['issues'] = [{'detail': 'Object vanishes at 2s'}]
        self.assertFalse(pipeline.accepted(review))
        review['issues'] = []
        review["score"] = 3
        self.assertFalse(pipeline.accepted(review))

    def test_pair_must_pass_every_check(self):
        review = {"approve": True, "first_pass": True, "last_pass": True,
                  "source_consistent": True, "redo": "none", "problems": []}
        self.assertTrue(pipeline.pair_passed(review))
        review["source_consistent"] = False
        self.assertFalse(pipeline.pair_passed(review))

    def test_previous_turn_requires_reviewed_local_correction(self):
        review = {"action": "correct", "issues": [{"detail": "small defect at 2s"}],
                  "correction": "Fix the defect. Keep everything else the same."}
        self.assertEqual(pipeline.next_mode(review, "interaction-id"), "correct")
        self.assertEqual(pipeline.next_mode(review, None), "regenerate")
        review["issues"].append({"detail": "Second symptom of the same local defect"})
        self.assertEqual(pipeline.next_mode(review, "interaction-id"), "correct")
        review['action'] = 'regenerate'
        self.assertEqual(pipeline.next_mode(review, "interaction-id"), "regenerate")

    def test_altered_endpoint_invalidates_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("first", "last"):
                (root / name).write_bytes(name.encode())
            review = {"approve": True, "first_pass": True, "last_pass": True,
                      "source_consistent": True, "redo": "none", "problems": []}
            pipeline.save(root / "pair/result.json", {"value": review})
            pipeline.save(root / "sizes/result.json", {"value": {"approve": True, "problems": [],
                "objects": [{"same_physical_size": True}]}})
            state = {"first": "first", "last": "last", "frame_gate": {"review": "pair",
                     "size_review": "sizes",
                     "first_sha256": pipeline.digest(root / "first"), "last_sha256": pipeline.digest(root / "last")}}
            campaign = pipeline.Campaign.__new__(pipeline.Campaign)
            campaign.manifest = {}
            campaign.references = {}
            campaign.root = root
            campaign.assert_frame_gate(state)
            (root / "last").write_bytes(b"changed")
            with self.assertRaises(pipeline.Hold):
                campaign.assert_frame_gate(state)

    def test_schema_rejects_incomplete_review(self):
        with self.assertRaises(ValueError):
            pipeline.schema_check({"score": True}, {"type": "object", "required": ["score"],
                "properties": {"score": {"type": "integer", "minimum": 1, "maximum": 5}}})


class CampaignTransitionsTests(unittest.TestCase):
    """Exercise the complete review/correction chain without network, videos or image models."""
    def make_campaign(self, root, first_good=True, last_good=True, video_good_after=1):
        campaign = pipeline.Campaign.__new__(pipeline.Campaign)
        campaign.manifest = {}
        campaign.references = {}
        campaign.root = root
        campaign.policy = {"first_image_max": 3, "last_image_max": 5, "video_attempt_max": 3}
        campaign.gallery = lambda: None
        campaign.design = SimpleNamespace(DESIGN_INSTRUCTION="{notes} {defects_note}", DESIGN_SCHEMA={},
            NATURAL_FIRST_PROMPT="{viewpoint} {setting} {swaps}", swaps_text=lambda x: "a book",
            LAYOUT_CHECK="{mapping}", LAYOUT_SCHEMA={})
        campaign.planned = SimpleNamespace(mapping_text=lambda x: "box -> book", LAST_PROMPT="last frame",
            LAST_CHECK="{mapping} {markers}", PLAN_INSTRUCTION="{mapping} {task} {dur} {reach}",
            PLAN_SCHEMA={}, LAST_TAIL="Use Image1 as the first frame and Image2 as the last frame.")
        campaign.client = SimpleNamespace(
            image_edit_request=lambda media, prompt: {"media": media, "prompt": prompt},
            video_generate_request=lambda first, prompt, last, duration_s: {"first": first, "last": last, "duration_s": duration_s},
            continue_request=lambda previous_id, prompt: {"previous_id": previous_id})
        submissions = []

        def call(folder, body, kind, key_name=None):
            folder.mkdir(parents=True, exist_ok=True)
            artifact = folder / ("image.png" if kind == "image" else "video.mp4")
            artifact.write_bytes(folder.name.encode())
            result = {"path": str(artifact.relative_to(root)), "response_id": folder.name, "key": "parent-key"}
            pipeline.save(folder / "result.json", result)
            submissions.append((folder.name, body, key_name))
            return result

        def json_call(folder, media, instruction, schema):
            name = folder.name
            if name == "design":
                value = {"viewpoint": "above", "setting": "library", "objects": []}
            elif name.startswith("first-") or name.startswith("last-"):
                good = first_good if name.startswith("first-") else last_good
                value = {"same_layout": good, "problems": [] if good else ["wrong layout"]}
            elif name.startswith("pair-"):
                value = {"approve": True, "first_pass": True, "last_pass": True, "source_consistent": True,
                         "redo": "none", "problems": []}
            elif name == "plan":
                value = {"omni_prompt": "Move the book with one hand. Use this image as the starting frame."}
            elif name.startswith("size-"):
                value = {"approve": True, "problems": [], "repair": "", "objects": [
                    {"identity": "book", "same_physical_size": True}]}
            else:
                n = int(name.split("-")[1])
                good = n >= video_good_after
                value = {"score": 4 if good else 3, "action": "accept" if good else "correct",
                         "task_pass": True, "physics_pass": good, "identity_pass": True, "appearance_pass": True,
                         "issues": [] if good else [{"type": "contact", "time": "2s", "detail": "grip slips"}],
                         "correction": "Fix the grip at 2s. Keep everything else the same.",
                         "revised_prompt": "", "summary": "Passed" if good else "Bad grip"}
            pipeline.save(folder / "result.json", {"value": value})
            return value

        campaign.api = SimpleNamespace(call=call)
        campaign.json_call = json_call
        sample = root / "G-test/00000"
        pipeline.save(sample / "source.json", {"family": "G-test", "sample": "00000", "source_prompt": "Move one book",
            "prompt": "Move one book", "design_caption": "library", "render_flags": [], "frames": 60, "fps": 12})
        pipeline.save(sample / "state.json", {"stage": "design", "first_n": 0, "last_n": 0, "video_n": 0})
        return campaign, sample, submissions

    @patch.object(pipeline, "frame_samples", return_value=[])
    def test_initial_video_is_reviewed_then_local_correction_accepts(self, _):
        with tempfile.TemporaryDirectory() as tmp:
            campaign, sample, calls = self.make_campaign(Path(tmp), video_good_after=2)
            campaign.process(sample)
            state = pipeline.read(sample / "state.json")
            self.assertEqual((state["stage"], state["video_n"]), ("accepted", 2))
            self.assertEqual(calls[-1][1]["previous_id"], "video-01")
            self.assertEqual(calls[-1][2], "parent-key")

    @patch.object(pipeline, "frame_samples", return_value=[])
    def test_three_bad_videos_stop_without_accepting_best_bad_draw(self, _):
        with tempfile.TemporaryDirectory() as tmp:
            campaign, sample, calls = self.make_campaign(Path(tmp), video_good_after=99)
            campaign.process(sample)
            state = pipeline.read(sample / "state.json")
            self.assertEqual((state["stage"], state["video_n"]), ("rejected_video", 3))
            self.assertNotIn("selected_video", state)

    def test_failed_first_or_last_frame_never_reaches_omni(self):
        for first_good, last_good, expected_first, expected_last in [(False, True, 3, 0), (True, False, 1, 5)]:
            with self.subTest(first_good=first_good), tempfile.TemporaryDirectory() as tmp:
                campaign, sample, calls = self.make_campaign(Path(tmp), first_good, last_good)
                campaign.process(sample)
                state = pipeline.read(sample / "state.json")
                self.assertEqual(state["stage"], "rejected_frames")
                self.assertEqual((state["first_n"], state["last_n"]), (expected_first, expected_last))
                self.assertFalse(any(name.startswith("video-") for name, _, _ in calls))

    def enable_physical_profile(self, campaign, first_suitable=True):
        campaign.policy["quality_profile"] = pipeline.quality.PROFILE
        campaign.design.DESIGN_SCHEMA = {"type": "object", "properties": {}, "required": []}
        original = campaign.json_call

        def reviewed(folder, media, instruction, schema):
            if folder.name.startswith("endpoint-"):
                value = {"first_suitable": first_suitable, "problems": [] if first_suitable else ["Occluder cannot pass"],
                         "first_repair": "Provide clearance", "duration_s": 10,
                         "identity_ledger": [{"id": "book"}], "physical_actions": ["Slide the book"],
                         "last_photo_prompt": "Edit Image1: slide the same book onto the red coaster."}
                pipeline.save(folder / "result.json", {"value": value})
                return value
            value = original(folder, media, instruction, schema)
            if folder.name == "design":
                value.update(first_photo_prompt="A photograph of a real book.", task_contract="Move one book",
                             physical_setup="Accessible desk", annotation_policy="No diagram arrows", instance_map=[])
                pipeline.save(folder / "result.json", {"value": value})
            return value
        campaign.json_call = reviewed

    @patch.object(pipeline, "frame_samples", return_value=[])
    def test_physical_profile_uses_photo_only_endpoint_and_action_duration(self, _):
        with tempfile.TemporaryDirectory() as tmp:
            campaign, sample, calls = self.make_campaign(Path(tmp))
            self.enable_physical_profile(campaign)
            campaign.process(sample)
            state = pipeline.read(sample / "state.json")
            last_call = next(body for name, body, _ in calls if name == "last-01")
            self.assertEqual(last_call["media"], [Path(tmp) / state["first"]])
            video_call = next(body for name, body, _ in calls if name == "video-01")
            self.assertEqual(video_call["duration_s"], 10)
            self.assertEqual(state["stage"], "accepted")

    def test_unfilmable_first_photo_never_generates_endpoint_or_video(self):
        with tempfile.TemporaryDirectory() as tmp:
            campaign, sample, calls = self.make_campaign(Path(tmp))
            self.enable_physical_profile(campaign, first_suitable=False)
            campaign.process(sample)
            state = pipeline.read(sample / "state.json")
            self.assertEqual((state["stage"], state["first_n"]), ("rejected_frames", 3))
            self.assertFalse(any(name.startswith(("last-", "video-")) for name, _, _ in calls))


if __name__ == "__main__":
    unittest.main()
