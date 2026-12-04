"""No provider calls: verify conditioning roles and immutable three-photo approval gate."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/natural_prompts"))
import round11_three_frames as three
import run_omni_round10_codex as base
import round11_google_transport as transport


class Client:
    @staticmethod
    def media_part(path):
        return {"type": "image", "path": str(path)}

    @classmethod
    def video_generate_request(cls, first, prompt, last, duration_s):
        return {"input": [{"content": [cls.media_part(first), cls.media_part(last),
            {"type": "text", "text": "[# Sources <FIRST_FRAME>@Image1 <LAST_FRAME>@Image2]\n" + prompt}]}]}


class ThreeFrameTests(unittest.TestCase):
    def test_real_cli_waiting_review_is_deferred_not_crashed(self):
        # Exercise __main__, which unit imports do not cover: the helper's exception
        # must have the same identity as the CLI worker's caught RetryLater class.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); folder = root / "A/00000"; folder.mkdir(parents=True)
            snapshot = root / "provenance/source_snapshot/think_gen/omni_photoreal"
            snapshot.mkdir(parents=True)
            (snapshot.parent / "__init__.py").write_text("")
            (snapshot / "__init__.py").write_text("")
            (snapshot / "client.py").write_text('API = "https://example.invalid/v1beta"\n')
            (snapshot / "design.py").write_text("")
            (snapshot / "planned.py").write_text('PLAN_SCHEMA = {}\nPLAN_INSTRUCTION = ""\nLAST_PROMPT = ""\nLAST_TAIL = ""\nLAST_CHECK = ""\n')
            state = {"stage": "independent_frame_review", "first_n": 1, "middle_n": 1, "last_n": 1, "video_n": 0}
            for key in ("first", "middle", "last"):
                path = folder / f"calls/{key}-01/image.png"; path.parent.mkdir(parents=True); path.write_bytes(key.encode())
                state[key] = str(path.relative_to(root))
            base.save(folder / "state.json", state)
            base.save(folder / "design.json", {"objects": []})
            base.save(folder / "source.json", {"source_prompt": "Move the object", "prompt": "Move the object",
                "family": "A", "sample": "00000", "design_caption": "A real desk", "render_flags": []})
            manifest = {"run": "offline-cli-test", "output": str(root), "method": three.METHOD,
                "families": ["A"], "items": [{"family": "A", "sample": "00000", "key": "A/00000", "directory": "A/00000"}],
                "policy": {"max_concurrent_paid_calls": 1}, "excluded_claude_families": [], "comparison_note": "Test fixture"}
            path = root / "manifest.json"; base.save(path, manifest)
            result = subprocess.run([sys.executable, str(Path(base.__file__)), "run", "--manifest", str(path),
                "--workers", "1", "--samples", "A/00000", "--max-wait-minutes", "0"], capture_output=True, text=True, timeout=20)
            self.assertEqual(result.returncode, 75, result.stderr)
            self.assertEqual(base.read(folder / "state.json")["stage"], "independent_frame_review")
            self.assertEqual(base.read(root / "runtime.json")["status"], "pilot_retry_deferred")
            self.assertNotIn("Traceback", result.stderr)

    def test_stateless_transport_preserves_schema_and_media_order(self):
        schema = {"type": "object", "properties": {"approve": {"type": "boolean"}}, "required": ["approve"]}
        body = {"model": "gemini-3.1-pro-preview", "store": False,
            "input": [{"type": "user_input", "content": [{"type": "image", "mime_type": "image/png", "data": "aW1hZ2U="},
                {"type": "video", "mime_type": "video/mp4", "data": "dmlkZW8="}, {"type": "text", "text": "Check both."}]}],
            "response_format": {"type": "text", "mime_type": "application/json", "schema": schema}}
        out = transport.convert(body)
        self.assertEqual(out["generationConfig"]["responseFormat"]["text"]["schema"], schema)
        self.assertEqual(out["generationConfig"]["responseFormat"]["text"]["mimeType"], "APPLICATION_JSON")
        parts = out["contents"][0]["parts"]
        self.assertEqual(parts[0]["inlineData"]["mimeType"], "image/png")
        self.assertEqual(parts[1]["inlineData"]["data"], "dmlkZW8=")
        self.assertEqual(parts[2]["text"], "Check both.")
        for extra in ({"store": True}, {"previous_interaction_id": "parent"}, {"model": "gemini-omni-1.1-flash"}):
            with self.assertRaises(ValueError): transport.convert({**body, **extra})

    def test_transport_normalization_excludes_thoughts_and_preserves_image(self):
        result = transport.normalize({"responseId": "id", "candidates": [{"content": {"parts": [
            {"thought": True, "text": "private reasoning"}, {"text": "result"},
            {"inlineData": {"mimeType": "image/png", "data": "aW1hZ2U="}}]}}]})
        parts = result["steps"][0]["content"]
        self.assertEqual(len(parts), 2)
        self.assertEqual(parts[0], {"type": "text", "text": "result"})
        self.assertEqual(parts[1]["data"], "aW1hZ2U=")

    def test_image_transport_requests_same_resolution_and_aspect_ratio(self):
        body = {"model": "gemini-3-pro-image", "store": False,
            "input": [{"type": "user_input", "content": [{"type": "text", "text": "Edit the photograph."}]}],
            "response_format": {"type": "image", "image_size": "2K", "aspect_ratio": "16:9"}}
        config = transport.convert(body)["generationConfig"]
        self.assertEqual(config["responseModalities"], ["TEXT", "IMAGE"])
        self.assertEqual(config["imageConfig"], {"aspectRatio": "16:9", "imageSize": "2K"})

    def test_explicit_middle_reference_preserves_endpoint_roles(self):
        state = {"duration_s": 8, "middle_plan": {"midpoint_time_ms": 4000, "checkpoint": "The hand supports the lifted jar."}}
        parts = three.video_request(Client, Path("first"), Path("middle"), Path("last"), "Move jar", state)["input"][0]["content"]
        self.assertEqual([x["path"] for x in parts[:3]], ["first", "last", "middle"])
        self.assertIn("<FIRST_FRAME>@Image1 <LAST_FRAME>@Image2", parts[-1]["text"])
        self.assertIn("<IMAGE_REF_0>@Image3", parts[-1]["text"])
        self.assertIn("4s", parts[-1]["text"])
        self.assertNotIn("MIDDLE_FRAME", parts[-1]["text"])

    def test_gate_requires_current_agent_verdict_and_middle_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); folder = root / "A/00000"; state = {"frame_gate": {}}
            campaign = SimpleNamespace(root=root)
            for key in ("first", "middle", "last"):
                p = folder / f"calls/{key}-01/image.png"; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(key.encode())
                state[key] = str(p.relative_to(root))
            gate = state["frame_gate"]
            gate.update(three.hashes(campaign, state), triplet_review="A/00000/calls/triplet-review")
            check = {k: True for k in ("approve", "first_pass", "middle_pass", "last_pass", "source_consistent", "physical_continuity", "photographic_pass")}
            check.update(redo="none", problems=[], objects=[{"consistent": True}])
            base.save(root / gate["triplet_review"] / "result.json", {"value": check})
            with self.assertRaises(base.Hold): three.assert_gate(campaign, state)
            verdict = {**three.hashes(campaign, state), "reviewer": "independent", "approve": True, "evidence": ["Inspected each identity and support."]}
            base.save(folder / "independent-triplet-reviews.json", [verdict])
            three.assert_gate(campaign, state)
            (root / state["middle"]).write_bytes(b"different photo")
            with self.assertRaises(base.Hold): three.assert_gate(campaign, state)

    def test_partial_triplet_or_size_failure_never_passes(self):
        check = {k: True for k in ("approve", "first_pass", "middle_pass", "last_pass", "source_consistent", "physical_continuity", "photographic_pass")}
        check.update(redo="none", problems=[], objects=[{"consistent": True}])
        self.assertTrue(three.triplet_passed(check))
        check["middle_pass"] = False
        self.assertFalse(three.triplet_passed(check))
        check["middle_pass"] = True; check["objects"][0]["consistent"] = False
        self.assertFalse(three.triplet_passed(check))

    def test_independent_video_review_binds_actual_video_before_correction(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); folder = root / "A/00000"; folder.mkdir(parents=True)
            video = folder / "video.mp4"; video.write_bytes(b"generated-video")
            state = {"stage": "independent_video_review", "first": "first.png", "last": "last.png",
                "first_n": 1, "last_n": 1, "video_n": 1, "video": str(video.relative_to(root)), "prompt": "Original motion plan"}
            campaign = SimpleNamespace(root=root, policy={"video_attempt_max": 3})
            review = {"score": 3, "task_pass": True, "physics_pass": False, "identity_pass": True,
                "appearance_pass": True, "action": "correct", "issues": [{"type": "contact", "time": "4s", "detail": "One release intersects lid."}],
                "correction": "At4s, withdraw the fingers cleanly after releasing the lid. Keep everything else the same.",
                "revised_prompt": "", "summary": "One local release defect.", "midpoint_pass": True,
                "midpoint_observed_time": "4s", "midpoint_evidence": "Object passes correct checkpoint."}
            path = folder / "independent-video-01-review.json"
            verdict = {"reviewer": "quality_review", "evidence": ["Inspected timed release frames."],
                "video_sha256": "wrong-video", "value": review}
            base.save(path, verdict)
            with self.assertRaises(base.RetryLater): three.handle_stage(campaign, folder, {"source_prompt": "Move object"}, state)
            self.assertEqual(state["stage"], "independent_video_review")
            verdict["video_sha256"] = base.digest(video); base.save(path, verdict)
            base.save(folder / "calls/video-01/result.json", {"response_id": "stored-parent"})
            three.handle_stage(campaign, folder, {"source_prompt": "Move object"}, state)
            self.assertEqual(state["stage"], "video")
            self.assertEqual(state["mode"], "correct")
            self.assertEqual(state["video_n"], 1)


if __name__ == "__main__": unittest.main()
