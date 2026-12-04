"""Regression cases that would inflate costs or falsely report dataset coverage."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "scripts/analysis/audit_omni_scaling.py"
SPEC = importlib.util.spec_from_file_location("audit_omni_scaling", MODULE)
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


class ScalingAuditTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def put(self, relative, value):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))
        return path

    def test_csv_multiline_and_duplicate_identity(self):
        path = self.root / "train.csv"
        path.write_text('video,prompt\nG-1_task/a/ground_truth.mp4,"first\nsecond"\n')
        self.assertEqual(audit.training_inventory(path)["families"], {"G-1": 1})
        with path.open("a") as stream:
            stream.write("G-1_task/a/ground_truth.mp4,duplicate\n")
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            audit.training_inventory(path)

    def test_step_archives_misses_and_unconfirmed_accepts(self):
        item = "run/G-1/00000/"
        self.put(item + "attempts/a1.mp4", {})
        self.put(item + "attempts/v1/a1.mp4", {})
        self.put(item + "segments/s0_a1.mp4", {})
        self.put(item + "segments/s0_a1.json", {"seconds": 3, "elapsed_s": 10})
        self.put(item + "segments/s0_a1.miss1.mp4", {})
        self.put(item + "segments/v1/s0_a1.mp4", {})
        self.put(item + "review/a1.request.json", {})
        self.put(item + "review/a2.request.json", {})
        verdict = self.put(item + "review/a1.verdict.json",
                           {"score": 5, "reviewer": "gemini:test"})
        self.put(item + "review/v1/a1.verdict.json", {"score": 2})
        result = audit.audit_run(self.root / "run", stepwise=True)
        self.assertEqual(result["counts"]["retained_generation_videos"], 3)
        self.assertEqual(result["counts"]["assembled_video_files"], 2)
        self.assertEqual(result["counts"]["pending_reviews"], 1)
        self.assertEqual(result["counts"]["retained_miss_videos"], 1)
        self.assertEqual(result["accepted_items"], [])
        self.assertEqual(result["current_plan_reviewed_passes_by_attempt"]["1"]["reviewed"], 1)
        self.put(item + "review/a1.confirm.json", {"approve": True})
        self.assertTrue(audit.confirmed_pass(audit.read(verdict), verdict))
        self.assertEqual(audit.audit_run(self.root / "run", stepwise=True)["accepted_items"],
                         ["G-1/00000"])

    def test_missing_video_never_counts_as_pass(self):
        self.put("run/G-1/00000/review/a1.verdict.json", {"score": 5})
        result = audit.audit_run(self.root / "run")
        self.assertEqual(result["accepted_items"], [])
        self.assertEqual(result["counts"]["video_verdicts_without_media"], 1)

    def test_usage_deduplication_cache_and_time_window(self):
        session = self.root / "session.jsonl"

        def entry(identity, output, timestamp="2026-10-07T12:00:00Z"):
            return {"type": "assistant", "timestamp": timestamp,
                    "message": {"id": identity, "model": "test", "usage": {
                        "input_tokens": 10, "output_tokens": output,
                        "cache_read_input_tokens": 1000}}}

        session.write_text("\n".join(json.dumps(x) for x in [
            entry("stream", 3), entry("stream", 20),
            entry("old", 99, "2026-10-01T12:00:00Z")]))
        child = self.root / "session/subagents/agent.jsonl"
        child.parent.mkdir(parents=True)
        child.write_text(json.dumps(entry("child", 5)))
        result = audit.claude_usage(session, "2026-10-07T00:00:00Z")
        self.assertEqual(result["unique_messages"], 2)
        self.assertEqual(result["usage"]["input_tokens"], 20)
        self.assertEqual(result["usage"]["output_tokens"], 25)
        self.assertEqual(result["usage"]["cache_read_input_tokens"], 2000)

    def test_family_coverage_does_not_count_eval_as_training(self):
        training = {"families": {"G-1": 1000, "O-1": 1000}}
        runs = [{"accepted_items": ["G-1/00000"]}] * 2
        catalog = audit.family_catalog(training, {"cards": {"G-1-S1": {}}}, runs, 300)
        self.assertEqual(catalog[0]["reviewed_passes_in_audited_eval_runs"], 1)
        self.assertEqual(catalog[0]["minimum_accepted_training_samples"], 300)
        self.assertFalse(catalog[0]["production_enabled"])
        self.assertEqual(catalog[1]["design_status"], "new_design_required")


if __name__ == "__main__":
    unittest.main()
