#!/usr/bin/env python3
"""Isolated, resumable round-10 first/last-photo experiment. No automatic unknown-POST retry.

prepare is entirely offline. run makes paid calls only after successful DNS preflight;
--watch retries confirmed transient failures at the recorded intervals. A process lock
prevents two runners from submitting the same work. Every frame/video attempt is retained.
"""
from __future__ import annotations

import argparse
import ast
import fcntl
import hashlib
import importlib
import json
import logging
import os
import shutil
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from types import SimpleNamespace
from urllib.parse import urlparse

# Helpers import this module for shared exceptions and I/O. When invoked as a script,
# make that import resolve to the running module, not a second copy with distinct
# RetryLater/Hold classes that the worker cannot catch.
if __name__ == "__main__":
    sys.modules["run_omni_round10_codex"] = sys.modules[__name__]

sys.dont_write_bytecode = True
import cv2
import numpy as np

from round10_codex_prompts import FIRST_REVIEW, PAIR_REVIEW, PAIR_SCHEMA, SIZE_REVIEW, SIZE_SCHEMA, PLAN_ADDITIONS, VIDEO_REVIEW, VIDEO_SCHEMA, motion_instruction
import round10_codex_quality as quality
import round11_three_frames as three_frames
from supervise_round10_codex import compact as compact_response

REPO = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST = REPO / "configs/omni-codex20-r10-last-20260930.json"
LOG = logging.getLogger("round10-codex")
TERMINAL = {"accepted", "rejected_frames", "rejected_source", "rejected_video", "hold"}
IO_LOCK = threading.RLock()


def read(path: Path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def save(path: Path, value):
    with IO_LOCK:
        path.parent.mkdir(parents=True, exist_ok=True)
        # The gallery and both workers can publish the same status file. A
        # thread lock cannot protect a shared temporary name across processes.
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8",
                    dir=path.parent, prefix=path.name + ".", suffix=".tmp",
                    delete=False) as stream:
                tmp = Path(stream.name)
                stream.write(json.dumps(value, indent=2, ensure_ascii=False) + "\n")
            os.replace(tmp, path)
        finally:
            if tmp is not None:
                tmp.unlink(missing_ok=True)


def digest(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def schema_check(value, schema):
    """Fail closed on malformed reviewer output, including booleans masquerading as scores."""
    kind = schema.get("type")
    types = {"object": dict, "array": list, "string": str, "boolean": bool, "integer": int}
    if kind in types and type(value) is not types[kind]:
        raise ValueError(f"Expected {kind}, got {type(value).__name__}")
    if "enum" in schema and value not in schema["enum"]:
        raise ValueError("Invalid enum in response")
    if kind == "integer" and not schema.get("minimum", value) <= value <= schema.get("maximum", value):
        raise ValueError("Score outside schema range")
    if kind == "object":
        for key in schema.get("required", []):
            if key not in value:
                raise ValueError(f"Missing response field: {key}")
        for key, val in value.items():
            if key in schema.get("properties", {}):
                schema_check(val, schema["properties"][key])
    if kind == "array":
        for val in value:
            schema_check(val, schema["items"])


def accepted(review):
    return (type(review.get("score")) is int and review["score"] >= 4
            and review.get("action") == "accept"
            and not review.get("issues")
            and all(review.get(k) is True for k in
                    ("task_pass", "physics_pass", "identity_pass", "appearance_pass")))


def pair_passed(review):
    return (review.get("redo") == "none" and not review.get("problems")
            and all(review.get(k) is True for k in
                    ("approve", "first_pass", "last_pass", "source_consistent")))


def first_adjudication(folder, first, abstract):
    """An explicit independent agent verdict applies only to the exact inspected images."""
    for verdict in read(folder / 'independent-first-adjudications.json', []):
        if (verdict.get('first_sha256') == digest(first)
                and verdict.get('abstract_sha256') == digest(abstract)
                and verdict.get('reviewer') and verdict.get('evidence')
                and verdict.get('approve') is True):
            return verdict
    return None


def next_mode(review, previous_id):
    # The reviewer can report several symptoms of the same local defect.
    if (review.get("action") == "correct" and previous_id
            and review.get("issues") and review.get("correction", "").strip()):
        return "correct"
    return "regenerate"


def frozen_planned(path):
    """Read the proven prompt constants without importing unrelated renderer/evaluation code."""
    names = {"PLAN_SCHEMA", "PLAN_INSTRUCTION", "LAST_PROMPT", "LAST_TAIL", "LAST_CHECK"}
    values = {}
    for node in ast.parse(path.read_text()).body:
        targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
        for target in targets:
            if isinstance(target, ast.Name) and target.id in names:
                values[target.id] = ast.literal_eval(node.value)
    if set(values) != names:
        raise ValueError("Frozen round-10 prompt constants missing")
    values["mapping_text"] = lambda design: "; ".join(
        f"the {o['rendered_as']} -> {o['count_in_words']} {o['real_object']}"
        for o in design["objects"] if o["role"] in ("moves", "changes", "marker"))
    return SimpleNamespace(**values)


class RetryLater(RuntimeError):
    def __init__(self, reason, at):
        super().__init__(reason)
        self.at = at


class Hold(RuntimeError):
    pass


def require_disk_space(root, reserve_bytes=1024**3):
    free = shutil.disk_usage(root).free
    if free < reserve_bytes:
        raise RetryLater(f"Low disk space: {free/1024**3:.2f} GiB free; reserving {reserve_bytes/1024**3:.1f} GiB",
                         time.time() + 300)


class API:
    """One audited POST per slot; cache successes and hold uncertain outcomes across restarts."""
    def __init__(self, root, client, policy):
        self.root, self.client, self.policy = root, client, policy
        self.keys = None
        self.slots = threading.BoundedSemaphore(policy.get("max_concurrent_paid_calls", 1))
        self.cooldown_at = 0.0
        self.cooldown_reason = ""
        self.model_cooldowns = {}
        # Restore cooldowns from audited failures on restart; an image-model call need
        # not stop because the text model is busy. A 429 remains a global cooldown.
        for receipt in root.glob('*/*/calls/*/call.json'):
            prior = read(receipt, {})
            if prior.get('state') != 'retry' or prior.get('retry_at', 0) <= time.time():
                continue
            if prior.get('status') == 429:
                self.cooldown_at = max(self.cooldown_at, prior['retry_at'])
                self.cooldown_reason = prior.get('error', 'Provider cooldown')
            else:
                model = read(receipt.parent / 'request.json', {}).get('model')
                previous = self.model_cooldowns.get(model, (0, ''))
                if prior['retry_at'] > previous[0]:
                    self.model_cooldowns[model] = (prior['retry_at'], prior.get('error', 'Provider cooldown'))

    def preflight(self):
        try:
            socket.getaddrinfo(urlparse(self.client.API).hostname, 443)
        except OSError as exc:
            raise RetryLater(f"Google API DNS unavailable: {exc}", time.time() + 60) from None

    def call(self, folder, body, kind="json", key_name=None):
        with self.slots:
            return self._call(folder, body, kind, key_name)

    def _call(self, folder, body, kind="json", key_name=None):
        folder.mkdir(parents=True, exist_ok=True)
        public_request = self.client.sanitize(body)
        request_hash = hashlib.sha256(json.dumps(public_request, sort_keys=True).encode()).hexdigest()
        record = read(folder / "call.json", {})
        if record and record["request_sha256"] != request_hash:
            raise Hold(f"Request changed in an existing slot: {folder}")
        if record.get("state") == "complete":
            return read(folder / "result.json")
        if record.get("state") in {"submitting", "received", "unknown", "invalid", "fatal"}:
            raise Hold(f"Unresolved {record['state']} call at {folder}; will not resend")
        if record.get("retry_at", 0) > time.time():
            raise RetryLater(record.get("error", "Provider cooldown"), record["retry_at"])
        if self.cooldown_at > time.time():
            raise RetryLater(self.cooldown_reason, self.cooldown_at)
        model_at, model_reason = self.model_cooldowns.get(body['model'], (0, ''))
        if model_at > time.time():
            raise RetryLater(model_reason, model_at)
        if (self.root / '.defer-submissions').exists():
            raise RetryLater('Submissions deferred for controller maintenance', time.time() + 30)
        require_disk_space(self.root, self.policy.get("disk_reserve_bytes", 1024**3))
        self.preflight()  # DNS failures occur BEFORE recording a submitted request.
        if self.keys is None:
            self.keys = self.client.load_keys()
            disabled = set(self.policy.get("disabled_key_names", []))
            self.keys = [key for key in self.keys if key.name not in disabled]
            if not self.keys:
                raise Hold("No usable configured credentials remain")
        # Distribute independent work over the already configured project pool. A stored
        # video continuation stays pinned to its parent. Never rotate to evade a 429;
        # a confirmed 503 may use another project only after its cooldown has elapsed.
        name = key_name or record.get("key")
        if name is None:
            bucket = int(hashlib.sha256(str(folder.relative_to(self.root)).encode()).hexdigest()[:8], 16)
            name = self.keys[bucket % len(self.keys)].name
        elif (record.get("state") == "retry" and record.get("status") == 503 and not key_name
              and len(self.keys) > 1):
            choices = [key.name for key in self.keys if key.name != name]
            bucket = int(hashlib.sha256(str(folder.relative_to(self.root)).encode()).hexdigest()[:8], 16)
            name = choices[(bucket + record.get("posts", 0)) % len(choices)]
        if record.get("key") and record["key"] != name:
            record.setdefault("key_changes", []).append({"from": record["key"], "to": name,
                "after_status": record.get("status"), "after_posts": record.get("posts", 0)})
        key = next((key for key in self.keys if key.name == name), None)
        if key is None or (key_name and name != key_name):
            raise Hold("Original project key is unavailable; previous turn cannot change projects")
        save(folder / "request.json", public_request)
        attempt = record.get("posts", 0) + 1
        alternate = (kind != "video" and not body.get("previous_interaction_id") and (
            self.policy.get("primary_transport_" + kind) == "generateContent" or (
                self.policy.get("retry_transport") == "generateContent" and record.get("state") == "retry"
                and ((record.get("status") in {500, 502, 503, 504} and record.get("posts", 0) >= 2)
                     or record.get("transport_schema_repaired") is True))))
        # Some image overloads affect one serving route. Only a confirmed503,
        # after the original cooldown above, permits this same-model retry.
        # Keep video/continuation routing and uncertain-outcome holds unchanged.
        prior_endpoint = (record.get("transports") or [{}])[-1].get("endpoint", "")
        if (alternate and kind == "image" and not body.get("store")
                and self.policy.get("overload_retry_transport_image") == "interactions"
                and record.get("state") == "retry" and record.get("status") == 503
                and sum(read(p, {}).get("status") == 503 for p in folder.glob("failure-*.json"))
                    >= self.policy.get("overload_retry_transport_after", 3)
                and prior_endpoint.endswith(":generateContent")):
            alternate = False
        if alternate:
            import round11_google_transport as alternate_transport
            converted = alternate_transport.convert(body)
            save(folder / f"request-generateContent-{attempt:02d}.json", self.client.sanitize(converted))
        record.setdefault("transports", []).append({"post": attempt,
            "endpoint": self.client.API + (f"/models/{body['model']}:generateContent" if alternate else "/interactions")})
        record.update(state="submitting", posts=attempt, key=name, started_at=time.time(),
                      request_sha256=request_hash)
        save(folder / "call.json", record)
        LOG.info("POST %s | %s | provider attempt %d", folder.relative_to(self.root), body["model"], attempt)
        try:
            if alternate:
                response, transport = alternate_transport.call(self.client, body, key, timeout=600)
            else:
                response, transport = self.client.interact(body, key, timeout=1200 if kind == "video" else 600,
                                                           attempts=1)
        except self.client.GoogleApiError as exc:
            record.update(error=str(exc), status=exc.status)
            if exc.status in self.client.RETRYABLE:
                short = self.policy["transport_retry_delays_s"]
                long = self.policy["provider_failure_pause_s"]
                delay = short[attempt - 1] if attempt <= len(short) else long[min(attempt-len(short)-1, len(long)-1)]
                record.update(state="retry", retry_at=time.time() + delay)
                with IO_LOCK:
                    if exc.status == 429:
                        self.cooldown_at = max(self.cooldown_at, record["retry_at"])
                        self.cooldown_reason = str(exc)
                    else:
                        at, _ = self.model_cooldowns.get(body['model'], (0, ''))
                        self.model_cooldowns[body['model']] = (max(at, record['retry_at']), str(exc))
                save(folder / f"failure-{attempt:02d}.json", record)
                save(folder / "call.json", record)
                LOG.info("HTTP %s for POST %d at %s; confirmed failure saved", exc.status, attempt, folder.relative_to(self.root))
                raise RetryLater(str(exc), record["retry_at"]) from None
            record["state"] = "fatal"
            save(folder / "call.json", record)
            raise Hold(str(exc)) from None
        except self.client.UnknownOutcomeError as exc:
            record.update(state="unknown", error=str(exc))
            save(folder / "call.json", record)
            raise Hold(f"Unknown POST outcome; held without resubmission: {folder}") from None
        # Persist a receipt before decoding; a decoding/download failure must not trigger another POST.
        record.update(state="received", response_id=response.get("id"), transport=transport)
        save(folder / "response.json", compact_response(self.client.sanitize(response)))
        save(folder / "call.json", record)
        try:
            if kind == "json":
                value = json.loads(self.client.output_text(response))
                schema_check(value, body["response_format"]["schema"])
                result = {"value": value}
            else:
                payload = self.client.output_bytes(response, kind, key)
                artifact = folder / ("image.png" if kind == "image" else "video.mp4")
                if kind == "image":
                    img = cv2.imdecode(np.frombuffer(payload, np.uint8), cv2.IMREAD_COLOR)
                    if img is None:
                        raise ValueError("Returned image cannot be decoded")
                    # Preserve the unmodified generated image as evidence.
                    original_name = "original.jpg" if payload[:2] == b'\xff\xd8' else "original.png"
                    (folder / original_name).write_bytes(payload)
                    if abs(img.shape[1] / img.shape[0] - 16/9) > .04:
                        raise ValueError("Image has wrong aspect ratio; do not distort object geometry")
                    cv2.imwrite(str(artifact), cv2.resize(img, (1280, 720), interpolation=cv2.INTER_AREA))
                else:
                    tmp = artifact.with_suffix(".tmp.mp4")
                    tmp.write_bytes(payload)
                    cap = cv2.VideoCapture(str(tmp))
                    ok, _ = cap.read()
                    cap.release()
                    if not ok:
                        raise ValueError("Returned video cannot be decoded")
                    os.replace(tmp, artifact)
                result = {"path": str(artifact.relative_to(self.root)), "sha256": digest(artifact)}
            result.update(key=name, response_id=response.get("id"))
            save(folder / "result.json", result)
            record.update(state="complete", status=200, completed_at=time.time())
            save(folder / "call.json", record)
            return result
        except Exception as exc:
            record.update(state="invalid", error=f"{type(exc).__name__}: {exc}")
            save(folder / "call.json", record)
            raise Hold(f"Response received but artifact needs inspection: {folder}") from None


def frame_samples(video, folder, count=24):
    folder.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(str(video))
    n, fps = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), cap.get(cv2.CAP_PROP_FPS)
    if not n or fps <= 0:
        raise ValueError(f"Cannot sample {video}")
    paths = []
    for i, index in enumerate(np.unique(np.linspace(0, n-1, count).astype(int))):
        path = folder / f"{i:02d}.jpg"
        if not path.exists():
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(index))
            ok, frame = cap.read()
            if not ok:
                raise ValueError(f"Cannot decode frame {index}: {video}")
            frame = cv2.resize(frame, (768, 432))
            frame = cv2.copyMakeBorder(frame, 30, 0, 0, 0, cv2.BORDER_CONSTANT, value=(20, 20, 20))
            cv2.putText(frame, f"t={index/fps:.3f}s", (10, 22), cv2.FONT_HERSHEY_SIMPLEX, .6,
                        (255, 255, 255), 1, cv2.LINE_AA)
            cv2.imwrite(str(path), frame)
        paths.append(path)
    cap.release()
    return paths


def prepare_item(folder):
    require_disk_space(folder)
    source = read(folder / "source.json")
    sources = [("blender", Path(source["video"]), source["blender_sha256"]),
               ("abstract", Path(source["abstract_dir"]) / "ground_truth.mp4", source["abstract_sha256"])]
    for name, video, expected_hash in sources:
        if digest(video) != expected_hash:
            raise ValueError(f"Source changed after selection: {video}")
        target = folder / "source" / name
        target.mkdir(parents=True, exist_ok=True)
        wide = target / "video.mp4"
        if not wide.exists():
            tmp = target / "video.tmp.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-an", "-vf",
                            "scale=720:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2:0xB4B4B4",
                            "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
                            "-movflags", "+faststart", str(tmp)], check=True)
            os.replace(tmp, wide)
        cap = cv2.VideoCapture(str(wide))
        n, fps = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), cap.get(cv2.CAP_PROP_FPS)
        for label, index in (("first", 0), ("middle", n//2), ("last", n-1)):
            cap.set(cv2.CAP_PROP_POS_FRAMES, index)
            ok, frame = cap.read()
            if not ok:
                raise ValueError(f"Missing {label} frame in {wide}")
            cv2.imwrite(str(target / f"{label}.png"), frame)
        cap.release()
        save(target / "provenance.json", {"original": str(video), "sha256": expected_hash,
             "frames": n, "fps": fps, "duration_s": n/fps, "operation": "pad only; full duration, no trim",
             "padding": "neutral grey replaced by photographic surroundings during the first-frame edit"})
    if not (folder / "state.json").exists():
        save(folder / "state.json", {"stage": "design", "first_n": 0, "last_n": 0, "video_n": 0})


class Campaign:
    def __init__(self, manifest_path):
        self.manifest_path = manifest_path
        self.manifest = read(manifest_path)
        self.root = REPO / self.manifest["output"]
        self.policy = self.manifest["policy"]
        for group in ("excluded_claude_families", "excluded_current_families", "excluded_prior_families"):
            overlap = set(self.manifest["families"]) & set(self.manifest.get(group, []))
            if overlap:
                raise ValueError(f"Family collision with {group}: {sorted(overlap)}")
        self.references = self.manifest.get("quality_references", {})
        for reference in self.references.values():
            if digest(self.root / reference["path"]) != reference["sha256"]:
                raise ValueError("Quality reference hash mismatch")
        snapshot = self.root / "provenance/source_snapshot"
        sys.path.insert(0, str(snapshot))
        self.client = importlib.import_module("think_gen.omni_photoreal.client")
        self.design = importlib.import_module("think_gen.omni_photoreal.design")
        self.planned = frozen_planned(snapshot / "think_gen/omni_photoreal/planned.py")
        self.api = API(self.root, self.client, self.policy)

    def json_call(self, folder, media, instruction, schema):
        previous_request = read(folder / "request.json", {})
        if previous_request:
            instruction = previous_request["input"][0]["content"][-1]["text"]
        return self.api.call(folder, self.client.json_request(media, instruction, schema))["value"]

    def process(self, folder):
        source = read(folder / "source.json")
        state_file = folder / "state.json"
        state = read(state_file)
        if state is None:
            prepare_item(folder)
            state = read(state_file)
        task = source["source_prompt"] or source["prompt"]
        src = folder / "source"
        bfirst, bmiddle, blast = [src / "blender" / f"{x}.png" for x in ("first", "middle", "last")]
        afirst, alast = [src / "abstract" / f"{x}.png" for x in ("first", "last")]
        bvideo, avideo = [src / name / "video.mp4" for name in ("blender", "abstract")]
        design = read(folder / "design.json")
        if (state["stage"] == "design" and not (folder / "calls/design/request.json").exists()
                and self.policy.get("quality_profile") == quality.PROFILE):
            state["quality_profile"] = quality.PROFILE
            save(state_file, state)
        improved = state.get("quality_profile") == quality.PROFILE
        reviewer_guidance = read(folder / 'independent-review-guidance.json', {})
        physical_guidance = '\nIndependent reviewer physical constraints: ' + ' '.join(reviewer_guidance.get('physical_constraints', []))
        physical_guidance += '\nFamily constraints: ' + self.manifest.get('family_guidance', {}).get(source['family'], '')
        benchmark = self.root / self.references.get("video", {}).get("path", "O-37/00001/calls/video-01/video.mp4")
        while state["stage"] not in TERMINAL:
            stage = state["stage"]
            LOG.info("%s/%s %s", source["family"], source["sample"], stage)
            save(self.root / "runtime.json", {"status": "running", "sample": f"{source['family']}/{source['sample']}",
                 "stage": stage, "updated_at": time.time()})
            mapping = self.planned.mapping_text(design) if design else ""
            first = self.root / state["first"] if state.get("first") else None
            last = self.root / state["last"] if state.get("last") else None
            calls = folder / "calls"
            if three_frames.enabled(self) and three_frames.handle_stage(self, folder, source, state):
                pass
            elif stage == "design":
                instruction = self.design.DESIGN_INSTRUCTION.format(
                    notes=source["design_caption"] + "\n" + source["prompt"],
                    defects_note="Known rendering issues to remove: " + json.dumps(source["render_flags"]))
                instruction += ("\nThe neutral grey side bands are unused framing; design a continuous detailed "
                                "real environment there. Image4 and Image5 show the original abstract start/end. "
                                "Preserve task-required numbers and labels. Task: " + task
                                + "\nUse everyday objects and a lived-in setting. Omit renderer-only task-title cards, "
                                "answer cues and synthetic motion apparatus such as gantry grippers when they are "
                                "not objects in the original task. The eventual real video uses people's hands for "
                                "manipulation. Only retain a machine when it is itself required by the task. "
                                "List omitted renderer-only apparatus as scenery with count zero, never as a mover.")
                media = [bfirst, bmiddle, blast, afirst, alast]
                schema = self.design.DESIGN_SCHEMA
                if improved:
                    instruction = quality.DESIGN.format(task=task, theme=source["design_caption"],
                                                        flags=json.dumps(source["render_flags"]))
                    instruction += "\nTask-specific physical constraints: " + self.manifest.get('family_guidance', {}).get(source['family'], '')
                    media += [self.root / self.references.get("first", {}).get("path", "O-37/00001/calls/first-02/image.png"), avideo, bvideo]
                    schema = quality.design_schema(schema)
                design = self.json_call(calls / "design", media, instruction, schema)
                save(folder / "design.json", design)
                state["stage"] = "first"
            elif stage == "first":
                if state["first_n"] >= self.policy["first_image_max"]:
                    state.update(stage="rejected_frames", reason="First-frame budget exhausted")
                else:
                    n = state["first_n"] + 1
                    prompt = self.design.NATURAL_FIRST_PROMPT.format(
                        viewpoint="at the reference camera's exact angle and elevation, with matching perspective and foreshortening",
                        setting=design["setting"],
                        swaps=self.design.swaps_text(design["objects"]))
                    prompt += (" Fill both grey side bands with the same continuous photographic setting. "
                               "Preserve task-required labels. Remove rendering-only flaws: "
                               + json.dumps(source["render_flags"]) + ". " + state.get("first_feedback", ""))
                    prompt += (" The photograph extends edge to edge across the entire 16:9 image: "
                                "no grey side panels, blank margins, borders or letterboxing. Full-sized real objects "
                                "on a real working surface, not a miniature diorama. No explanatory title cards.")
                    omitted = [o["rendered_as"] for o in design["objects"] if self.design.absent(o)]
                    if omitted:
                        prompt += " Remove these renderer-only elements completely: " + "; ".join(omitted) + "."
                    references = bfirst
                    if improved:
                        prompt = design["first_photo_prompt"]
                        references = [bfirst, afirst]
                        prompt += (" Image2 is the authoritative abstract INITIAL layout. Match its individual "
                                   "object positions, counts and task-relevant identities using the natural "
                                   "replacements described above. Image1 supplies the Blender theme/perspective; "
                                   "if its arrangement conflicts with Image2, follow Image2. Do not copy Image2's "
                                   "flat diagram appearance, white backdrop or grey padding.")
                        if first:
                            references = [first, afirst, bfirst]
                            prompt = quality.first_repair_prompt(design, state.get("first_feedback", ""))
                    # Resume a submitted/retryable image slot with its exact recorded prompt;
                    # the camera correction applies only to new image attempts.
                    previous_request = read(calls / f"first-{n:02d}" / "request.json", {})
                    if previous_request:
                        prompt = previous_request["input"][0]["content"][-1]["text"]
                    result = self.api.call(calls / f"first-{n:02d}", self.client.image_edit_request(references, prompt), "image")
                    state.update(first_n=n, first=result["path"], stage="first_review")
            elif stage == "first_review":
                instruction = FIRST_REVIEW.format(mapping=mapping, task=task, flags=json.dumps(source["render_flags"]))
                suffix = "v2"
                if improved:
                    instruction = quality.FIRST_CHECK.format(mapping=mapping, task=task,
                        flags=json.dumps(source["render_flags"]), design=json.dumps(design))
                    suffix = "physical-v1"
                instruction += '\nIndependent reviewer observations to VERIFY against the images: ' + reviewer_guidance.get('first_review_evidence', {}).get(str(state['first_n']), '')
                review_slot = state.get('first_review_override_slot', f"first-{state['first_n']:02d}-review-{suffix}")
                check = self.json_call(calls / review_slot,
                                       [bfirst, first, afirst], instruction, self.design.LAYOUT_SCHEMA)
                state.pop('first_review_override_slot', None)
                adjudication = first_adjudication(folder, first, afirst)
                if adjudication:
                    state['first_adjudication'] = adjudication
                    check = {'same_layout': True, 'problems': []}
                good = check["same_layout"] and not check["problems"]
                state.update(stage=("endpoint_plan" if improved else "last") if good else "first",
                             first_feedback="; ".join(check["problems"]))
                if good:
                    state["last_feedback"] = ""  # A new first photo requires a newly edited last photo.
            elif stage == "endpoint_plan":
                endpoint = self.json_call(calls / f"endpoint-{state['first_n']:02d}",
                    [first, blast, afirst, alast, avideo, bvideo],
                    quality.ENDPOINT.format(task=task, design=json.dumps(design)) + physical_guidance, quality.ENDPOINT_SCHEMA)
                state["endpoint"] = endpoint
                if endpoint["first_suitable"] and not endpoint["problems"] and endpoint["identity_ledger"]:
                    state.update(stage="last", duration_s=endpoint["duration_s"])
                else:
                    state.update(stage="first", first_feedback=endpoint["first_repair"] + " " + "; ".join(endpoint["problems"]))
            elif stage == "last":
                if state["last_n"] >= self.policy["last_image_max"]:
                    state.update(stage="rejected_frames", reason="Last-frame budget exhausted")
                else:
                    n = state["last_n"] + 1
                    prompt = self.planned.LAST_PROMPT.replace(
                        "No new objects, no copies, nothing left behind where a moved object used to be.",
                        "No unauthorized new objects, no copies, nothing left behind where a moved object used to be. "
                        "Include the additions, removals or replacements explicitly required by the task and later reference.")
                    prompt += " Correspondence: " + mapping
                    prompt += " Preserve the original task: " + task + ". " + state.get("last_feedback", "")
                    references = [first, blast]
                    if improved:
                        prompt = state["endpoint"]["last_photo_prompt"]
                        references = [first]
                        if last and state.get("last_based_on_first") == state["first_n"]:
                            references.append(last)
                            prompt += (" Image2 is a failed candidate final photo; repair its mistakes while using Image1 "
                                       "as the authority for physical identities, sizes, materials and unchanged background.")
                        prompt += " Specific corrections: " + state.get("last_feedback", "none")
                    result = self.api.call(calls / f"last-{n:02d}", self.client.image_edit_request(references, prompt), "image")
                    state.update(last_n=n, last=result["path"], stage="last_review", last_based_on_first=state["first_n"])
            elif stage == "last_review":
                instruction = self.planned.LAST_CHECK.format(mapping=mapping, markers="; ".join(
                        obj["real_object"] for obj in design["objects"] if obj["role"] == "marker") or "none")
                references = [first, blast, last]
                if improved:
                    instruction = quality.LAST_CHECK.format(task=task, endpoint=json.dumps(state["endpoint"]))
                    references = [first, last]
                check = self.json_call(calls / f"last-{state['last_n']:02d}-review", references,
                                       instruction, self.design.LAYOUT_SCHEMA)
                state.update(stage="pair_review" if check["same_layout"] and not check["problems"] else "last",
                             last_feedback="; ".join(check["problems"]))
            elif stage == "pair_review":
                slot = calls / state.get('pair_review_override_slot', f"pair-{state['first_n']:02d}-{state['last_n']:02d}")
                instruction = PAIR_REVIEW.format(task=task, mapping=mapping, flags=json.dumps(source["render_flags"]))
                if improved:
                    instruction = instruction.replace(
                        "If the Blender endpoint conflicts with the abstract answer, reject with redo=source. Do not\napprove a wrong endpoint just because it resembles Blender. Do not solve a different instance.",
                        "Correct Blender conflicts using the abstract answer. Reject photographs that solve a different instance.")
                    instruction += quality.PAIR_ADDITION.format(endpoint=json.dumps(state["endpoint"]))
                if state.get('first_adjudication'):
                    instruction += '\nIndependent first-photo evidence (verify against these images): ' + state['first_adjudication']['evidence']
                instruction += physical_guidance
                check = self.json_call(slot, [bfirst, first, blast, last, afirst, alast, avideo, bvideo], instruction, PAIR_SCHEMA)
                state.pop('pair_review_override_slot', None)
                if pair_passed(check):
                    state.update(stage="size_review", frame_gate={"review": str(slot.relative_to(self.root)),
                                 "first_sha256": digest(first), "last_sha256": digest(last)})
                elif not check["source_consistent"] or check["redo"] == "source":
                    state.update(stage="rejected_source", reason=check["summary"])
                else:
                    redo_first = not check["first_pass"] or check["redo"] in {"first", "both"}
                    state.update(stage="first" if redo_first else "last",
                                 first_feedback=check["first_note"], last_feedback=check["last_note"])
            elif stage == "size_review":
                slot = calls / f"size-{state['first_n']:02d}-{state['last_n']:02d}"
                check = self.json_call(slot, [first, last],
                    SIZE_REVIEW.format(task=task, mapping=mapping), SIZE_SCHEMA)
                if (check["approve"] and not check["problems"] and check["objects"]
                        and all(obj["same_physical_size"] for obj in check["objects"])):
                    state["frame_gate"]["size_review"] = str(slot.relative_to(self.root))
                    state["stage"] = "middle_plan" if three_frames.enabled(self) else "plan"
                else:
                    state.update(stage="last", last_feedback=check["repair"] + " " + "; ".join(check["problems"]))
            elif stage == "plan":
                dur = state["endpoint"]["duration_s"] if improved else min(10, max(5, round(source["frames"] / source["fps"]) + 1))
                instruction = motion_instruction(self.planned.PLAN_INSTRUCTION).format(mapping=mapping, task=task, dur=dur, reach=dur-1)
                instruction += PLAN_ADDITIONS + "\nImage2 is the approved final photograph; preserve these identities."
                if improved:
                    instruction = instruction.replace("3 to 5 timed beats", "as many timed beats as needed")
                    instruction = instruction.replace("110-190 words", "180-300 words when needed")
                    instruction += quality.PLAN_ADDITION.format(endpoint=json.dumps(state["endpoint"]))
                instruction += physical_guidance
                # Image numbering is per media type, independent of the intervening videos.
                plan_media = [first, avideo, bvideo, last]
                if three_frames.enabled(self):
                    plan_media.append(self.root / state["middle"])
                    instruction += ("\nImage3 is the approved natural MIDDLE photograph. Plan the complete continuous shot "
                        "through it, including the before/after checkpoint actions in this ledger: "
                        + json.dumps(state["middle_plan"]) + "\n" + three_frames.middle_instruction(state))
                plan = self.json_call(calls / "plan", plan_media, instruction, self.planned.PLAN_SCHEMA)
                prompt = plan["omni_prompt"].replace("Use this image as the starting frame.", "").strip()
                if self.planned.LAST_TAIL not in prompt:
                    prompt += " " + self.planned.LAST_TAIL
                save(folder / "plan.json", plan)
                (folder / "prompt.txt").write_text(prompt + "\n")
                state.update(stage="video", duration_s=dur, prompt=prompt, mode="generate")
            elif stage == "video":
                if state["video_n"] >= self.policy["video_attempt_max"]:
                    state.update(stage="rejected_video", reason="Video budget exhausted without a passing review")
                else:
                    self.assert_frame_gate(state)
                    n = state["video_n"] + 1
                    correction = ""
                    if state["mode"] == "correct":
                        previous = read(calls / f"video-{n-1:02d}" / "result.json")
                        prev_review = read(calls / f"video-{n-1:02d}-review" / "result.json")["value"]
                        adjudication = state.get("video_adjudications", {}).get(str(n-1))
                        if adjudication:
                            prev_review = read(self.root / adjudication)["value"]
                        if next_mode(prev_review, previous["response_id"]) != "correct":
                            raise Hold("Previous-turn correction has no qualifying review")
                        body = self.client.continue_request(previous["response_id"], prev_review["correction"])
                        correction = prev_review["correction"]
                        key_name = previous["key"]
                    else:
                        if three_frames.enabled(self):
                            body = three_frames.video_request(self.client, first, self.root / state["middle"],
                                                             last, state["prompt"], state)
                        else:
                            body = self.client.video_generate_request(first, state["prompt"], last, duration_s=state["duration_s"])
                        key_name = None
                    result = self.api.call(calls / f"video-{n:02d}", body, "video", key_name)
                    state.update(stage="video_review", video_n=n, video=result["path"])
                    save(calls / f"video-{n:02d}" / "context.json", {"mode": state["mode"],
                         "prompt": state["prompt"], "correction": correction, "frame_gate": state["frame_gate"]})
            elif stage == "video_review":
                n = state["video_n"]
                evidence = frame_samples(self.root / state["video"], calls / f"video-{n:02d}" / "frames")
                references = [first, last, self.root / state["video"], avideo]
                instruction = VIDEO_REVIEW.format(task=task, mapping=mapping, prompt=state["prompt"],
                                                   remaining=self.policy["video_attempt_max"]-n)
                context = read(calls / f"video-{n:02d}" / "context.json", {})
                if context.get("correction"):
                    instruction += "\nActual previous-turn correction applied to this draw: " + context["correction"]
                if improved:
                    references.append(benchmark)
                    instruction += quality.VIDEO_ADDITION
                review_schema = VIDEO_SCHEMA
                if three_frames.enabled(self):
                    references.insert(2, self.root / state["middle"])
                    instruction = instruction.replace("The subsequent images are consecutive", "Images after Image3 are consecutive")
                    instruction += three_frames.video_addition(state)
                    review_schema = three_frames.video_schema(VIDEO_SCHEMA)
                review = self.json_call(calls / f"video-{n:02d}-review", references + evidence, instruction, review_schema)
                state["latest_review"] = review
                if three_frames.enabled(self):
                    state.update(stage="independent_video_review")
                elif accepted(review):
                    state.update(stage="accepted", selected_video=state["video"], accepted_attempt=n)
                elif n >= self.policy["video_attempt_max"]:
                    state.update(stage="rejected_video", reason=review["summary"])
                else:
                    result = read(calls / f"video-{n:02d}" / "result.json")
                    mode = next_mode(review, result["response_id"])
                    if mode == "regenerate" and review["revised_prompt"].strip():
                        prompt = review["revised_prompt"].strip()
                        if self.planned.LAST_TAIL not in prompt:
                            prompt += " " + self.planned.LAST_TAIL
                        state["prompt"] = prompt
                    state.update(stage="video", mode=mode)
            else:
                raise Hold(f"Unknown stage: {stage}")
            state["updated_at"] = time.time()
            save(state_file, state)
            self.gallery()

    def assert_frame_gate(self, state):
        if three_frames.enabled(self):
            three_frames.assert_gate(self, state)
        gate = state.get("frame_gate", {})
        check = read(self.root / gate.get("review", "MISSING") / "result.json", {}).get("value", {})
        if (not pair_passed(check) or digest(self.root / state["first"]) != gate.get("first_sha256")
                or digest(self.root / state["last"]) != gate.get("last_sha256")):
            raise Hold("Both unchanged photographic endpoints must pass review before Omni")
        sizes = read(self.root / gate.get("size_review", "MISSING") / "result.json", {}).get("value", {})
        if (not sizes.get("approve") or sizes.get("problems") or not sizes.get("objects")
                or not all(obj.get("same_physical_size") is True for obj in sizes["objects"])):
            raise Hold("Physical object sizes must be consistent across both photographs")

    def gallery(self):
        from round10_codex_gallery import build_gallery
        with IO_LOCK:
            build_gallery(self.root, self.manifest)
            if three_frames.enabled(self):
                from round11_three_gallery import build
                build(self.root, self.manifest)

    def run_parallel(self, workers, max_wait_minutes, selected=None):
        """Disjoint sample ownership, one process lock, bounded shared API concurrency."""
        def work(item):
            folder = self.root / item["directory"]
            if read(folder / "state.json", {}).get("stage") in TERMINAL:
                return "already_done"
            waited = 0.0
            while True:
                try:
                    self.process(folder)
                    return "done"
                except RetryLater as exc:
                    save(folder / "waiting.json", {"reason": str(exc), "retry_at": exc.at})
                    save(self.root / 'runtime.json', {'status': 'waiting_review' if 'independent agent' in str(exc) else 'waiting_storage' if 'Low disk space' in str(exc) else 'waiting_provider',
                         'reason': str(exc), 'retry_at': exc.at, 'sample': item['key'],
                         'automatic_retry_active': True, 'updated_at': time.time()})
                    self.gallery()
                    LOG.warning("%s: %s; waiting %.0fs", item["key"], exc, max(0, exc.at-time.time()))
                    while time.time() < exc.at:
                        remaining = max_wait_minutes*60 - waited
                        if remaining <= 0:
                            return "retry_deferred"
                        started = time.monotonic()
                        time.sleep(min(30, remaining, max(.01, exc.at-time.time())))
                        waited += time.monotonic()-started
                except Hold as exc:
                    state = read(folder / "state.json", {"stage": "design"})
                    state.update(held_stage=state["stage"], stage="hold", reason=str(exc))
                    save(folder / "state.json", state)
                    LOG.error("%s: %s", item["key"], exc)
                    self.gallery()
                    return "hold"
        order = {family: i for i, family in enumerate(self.manifest["families"])}
        items = sorted(self.manifest["items"], key=lambda x: (x["sample"], order[x["family"]]))
        if selected:
            requested = set(selected)
            if requested - {item["key"] for item in items}:
                raise ValueError("Pilot contains sample keys absent from this manifest")
            items = [item for item in items if item["key"] in requested]
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(work, item): item for item in items}
            for future in as_completed(futures):
                item = futures[future]
                try:
                    result = future.result()
                    LOG.info("Sample finished %s: %s", item["key"], result)
                except Exception:
                    LOG.exception("Sample stopped unexpectedly: %s", item["key"])
                    # Preserve the precise prior stage and audit receipts for investigation.
                    state_path = self.root / item["directory"] / "state.json"
                    state = read(state_path, {})
                    state.update(held_stage=state.get("stage"), stage="hold", reason="Runner error; inspect runner.log")
                    save(state_path, state)
                self.gallery()
        states = [read(self.root / x["directory"] / "state.json", {}).get("stage") for x in items]
        finished = all(s in TERMINAL for s in states)
        status = ("pilot_complete" if finished else "pilot_retry_deferred") if selected else (
            "finished_with_holds" if finished and "hold" in states else "finished" if finished else "retry_deferred")
        save(self.root / "runtime.json", {"status": status, "selected_samples": selected,
             "automatic_retry_active": False, "updated_at": time.time()})
        self.gallery()
        return 0 if all(s in TERMINAL for s in states) else 75

    def defer(self):
        runtime = read(self.root / "runtime.json", {})
        runtime.update(status="blocked_network" if "DNS" in runtime.get("reason", "") else "retry_deferred",
                       automatic_retry_active=False, updated_at=time.time())
        runtime.pop("retry_at", None)
        save(self.root / "runtime.json", runtime)
        self.gallery()
        return 75

    def run(self, watch=False, limit=None, max_wait_minutes=60):
        waited = 0.0
        completed = 0
        for item in self.manifest["items"]:
            folder = self.root / item["directory"]
            if read(folder / "state.json", {}).get("stage") in TERMINAL:
                continue
            while True:
                try:
                    self.process(folder)
                    completed += 1
                    break
                except RetryLater as exc:
                    save(self.root / "runtime.json", {"status": "waiting", "reason": str(exc),
                         "retry_at": exc.at, "sample": item["key"], "updated_at": time.time()})
                    self.gallery()
                    LOG.warning("%s. Retry in %.0fs", exc, max(0, exc.at-time.time()))
                    if not watch or waited >= max_wait_minutes*60:
                        return self.defer()
                    while time.time() < exc.at:
                        remaining = max_wait_minutes*60 - waited
                        if remaining <= 0:
                            return self.defer()
                        started = time.monotonic()
                        time.sleep(min(30, remaining, max(.01, exc.at-time.time())))
                        waited += time.monotonic() - started
                except Hold as exc:
                    state = read(folder / "state.json", {"stage": "design"})
                    state.update(held_stage=state["stage"], stage="hold", reason=str(exc))
                    save(folder / "state.json", state)
                    LOG.error("%s", exc)
                    self.gallery()
                    completed += 1
                    break
            if limit and completed >= limit:
                break
        states = [read(self.root / x["directory"] / "state.json", {}).get("stage") for x in self.manifest["items"]]
        finished = all(s in TERMINAL for s in states)
        save(self.root / "runtime.json", {"status": "finished_with_holds" if "hold" in states and finished
             else "finished" if finished else "paused_after_limit", "updated_at": time.time()})
        self.gallery()
        return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "run", "gallery", "preflight"])
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--samples", nargs="+", help="Run only these manifest sample keys as a reviewed pilot")
    parser.add_argument("--max-wait-minutes", type=float, default=60)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    campaign = Campaign(args.manifest)
    with (campaign.root / ".runner.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("This campaign already has a running process")
        if args.command == "prepare":
            for i, item in enumerate(campaign.manifest["items"]):
                if args.limit and i >= args.limit:
                    break
                prepare_item(campaign.root / item["directory"])
                LOG.info("Prepared %s", item["key"])
            campaign.gallery()
        elif args.command == "gallery":
            campaign.gallery()
        elif args.command == "preflight":
            try:
                campaign.api.preflight()
            except RetryLater as exc:
                LOG.error("%s", exc)
                return 75
            LOG.info("Google API DNS resolves")
        else:
            if args.workers > 1 or args.samples:
                if args.limit:
                    raise SystemExit("--limit is a sequential pilot option")
                if args.workers > campaign.policy["max_concurrent_paid_calls"]:
                    raise SystemExit("Workers exceed the manifest concurrency limit")
                return campaign.run_parallel(args.workers, args.max_wait_minutes, args.samples)
            return campaign.run(args.watch, args.limit, args.max_wait_minutes)
    return 0


if __name__ == "__main__":
    sys.exit(main())
