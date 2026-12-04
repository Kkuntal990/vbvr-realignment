"""Three-photo experiment: native endpoints plus an explicitly timed image reference.

The middle photograph is a soft semantic reference, not an undocumented hard keyframe.
All three images require Pro review and a hash-bound independent agent verdict.
"""
from copy import deepcopy
import json
import time

METHOD = "round11_first_middle_last_reference"


def enabled(campaign):
    return campaign.manifest.get("method") == METHOD


def obj(properties):
    return {"type": "object", "properties": properties, "required": list(properties)}


S = {"type": "string"}
B = {"type": "boolean"}
STRINGS = {"type": "array", "items": S}
MID_SCHEMA = obj({
    "midpoint_time_ms": {"type": "integer", "minimum": 1000, "maximum": 9000},
    "source_time_ms": {"type": "integer", "minimum": 0},
    "checkpoint": S, "source_evidence": S, "before_checkpoint": STRINGS,
    "after_checkpoint": STRINGS, "static_landmarks": STRINGS,
    "objects": {"type": "array", "items": obj({
        "id": S, "appearance": S, "first_state": S, "middle_state": S,
        "last_state": S, "size_invariant": S, "support_at_middle": S})},
    "middle_photo_prompt": S,
})

MID_PLAN = """Plan ONE physically meaningful intermediate photograph for a three-photo video.
Image1 = approved natural FIRST photo. Image2 = approved natural LAST photo.
Image3 = abstract temporal middle; Video1 = full abstract answer; Video2 = Blender guidance.
TASK: {task}
Object/action ledger: {endpoint}
Planned duration: {duration} seconds. Independent family guidance: {guidance}

The abstract task/video determines the ordered task, not Blender errors. Locate a real intermediate
state around 40-60 percent of the planned video, BEFORE its final result. For an object transfer,
prefer the difficult supported lift/transit or placement; for multi-step tasks choose a meaningful
partial completion; for drawing choose a partial persistent real stroke with nib touching its end;
for physical displays choose a task-critical intermediate value. Do not add gratuitous actions.
Specify a precise midpoint_time_ms in the generated clip and source_time_ms as evidence, allowing
different pacing. Never confuse arbitrary visual interpolation with a physically possible state.
List every task object individually with three states, exact counts and stable size/material.
Static landmarks and untouched objects MUST have the same location in all three photographs.
Explain contact/support: if an object is airborne, a coherent hand or the task's natural mechanism
supports it. A real object must not fade, resize or change colour to emulate diagram effects.
If source motion is schematic, preserve the task relationships through a filmable physical action.

middle_photo_prompt is a complete editing request; Nano Banana will receive ONLY Image1 and Image2.
Start 'Edit Image1 into an intermediate moment of the same continuous photographic scene.'
Image1 is authority for every object's size, material and the static background. Image2 gives the
endpoint identity, NOT permission to finish the action prematurely. Describe the exact partial
progress, each moved object's position/orientation, support and visible hand contact if applicable.
Leave all untouched props fixed. Keep the same camera, lighting, real textured working surface and
detailed full-width background. No grey borders, split panels, synthetic overlays or extra objects.
Do not show three moments in one image. Return a single coherent photographic middle moment.
"""

TRIPLET_SCHEMA = obj({
    "approve": B, "first_pass": B, "middle_pass": B, "last_pass": B,
    "source_consistent": B, "physical_continuity": B, "photographic_pass": B,
    "redo": {"type": "string", "enum": ["none", "first", "middle", "last", "source"]},
    "objects": {"type": "array", "items": obj({
        "identity": S, "first_extent": S, "middle_extent": S, "last_extent": S,
        "static_or_moving": S, "evidence": S, "consistent": B})},
    "problems": STRINGS, "repair": S, "summary": S,
})

TRIPLET_REVIEW = """Independently review all THREE photographs BEFORE any video generation.
Image1 FIRST, Image2 MIDDLE, Image3 LAST. Image4/5/6 are abstract start/middle/end.
Video1 is the complete abstract answer. TASK: {task}
Intended midpoint/action ledger (verify; not ground truth): {middle}

Count every task object and match its actual photographic identity across all photos and source.
The first setup, intermediate task progress and final answer must be correct for THIS instance.
Intermediate support/contact must be physically achievable. A hand-held object may occlude others;
do not confuse normal occlusion with deletion. Flexible materials can fold; rigid parts cannot grow.
For EVERY identity estimate actual normalized width/height in all photos and compare to static
landmarks. Explain depth/rotation when projected size changes. Untouched objects MUST NOT MOVE,
even a modest shift that would force an unplanned slide in the video. Record their relative positions.
Require the same camera, lighting, detailed real environment and consistent contact shadows.
Explicitly inspect LEFT and RIGHT image edges: no flat grey padded strips, letterboxing or pasted
render panels. Real objects should look photographic at real human scale, not a miniature render.
The middle must show the stated partial progress, not just a near duplicate of an endpoint. Every
lifted object needs visible plausible support or source-appropriate real dynamics. Ink persists on
its support and ends at the pen tip when drawing; no levitating tools or disconnected handwriting.
Abstract positions can map to approximate photographic coordinates while topology/order remain
correct. Diagram arrows/trails are not extra objects. Do not require Blender mistakes. A static
object visible through a moving ring is NOT a duplicate. Cite visible evidence for every defect;
uncertain counts require closer inspection rather than an invented confident count.
Approve only if all fields pass and problems are empty. Choose the earliest defective photograph
to repair, with precise instructions preserving valid task content and stationary landmarks.
"""


def triplet_passed(value):
    return (value.get("redo") == "none" and not value.get("problems")
            and value.get("objects") and all(x.get("consistent") is True for x in value["objects"])
            and all(value.get(k) is True for k in ("approve", "first_pass", "middle_pass", "last_pass",
                "source_consistent", "physical_continuity", "photographic_pass")))


def middle_instruction(state):
    mid = state["middle_plan"]
    return (f"Use Image3 (<IMAGE_REF_0>) as the photographic intermediate-state reference near "
            f"{mid['midpoint_time_ms']/1000:g}s, between Image1 and Image2. "
            f"Reach this checkpoint through continuous physical motion: {mid['checkpoint']} "
            "Do not cut, dissolve, freeze or display a reference panel. Preserve all three photos' "
            "object identities, dimensions, static landmarks and detailed photographic surroundings. "
            "Use Image1 as the first frame and Image2 as the last frame.")


def video_request(client, first, middle, last, prompt, state):
    body = client.video_generate_request(first, prompt + "\n" + middle_instruction(state), last,
                                         duration_s=state["duration_s"])
    parts = body["input"][0]["content"]
    parts.insert(2, client.media_part(middle))
    parts[-1]["text"] = parts[-1]["text"].replace(
        "[# Sources <FIRST_FRAME>@Image1 <LAST_FRAME>@Image2]",
        "[# Sources <FIRST_FRAME>@Image1 <LAST_FRAME>@Image2] [# References <IMAGE_REF_0>@Image3]", 1)
    return body


def video_schema(base):
    result = deepcopy(base)
    result["properties"].update({"midpoint_pass": B, "midpoint_observed_time": S, "midpoint_evidence": S})
    result["required"] += ["midpoint_pass", "midpoint_observed_time", "midpoint_evidence"]
    return result


def video_addition(state):
    return ("\nImage3 is the approved natural MIDDLE photograph; the later timestamped images sample Video1. "
            "Check the actual video reaches the intermediate task state near the planned time, within "
            "roughly one second; small timing variation is acceptable but skipping or reversing this "
            "state is not. Record observed time and visible evidence in the midpoint fields. "
            "Do not let correct endpoints conceal wrong intermediate motion. "
            "Any revised prompt MUST retain the Image3 middle reference and its checkpoint. "
            "Source diagram fades and ordinary occlusion do not prove physical disappearance. "
            "Check at least two adjacent timestamps before alleging a transient defect; report uncertainty. "
            + middle_instruction(state))


def hashes(campaign, state):
    from run_omni_round10_codex import digest
    return {f"{key}_sha256": digest(campaign.root / state[key]) for key in ("first", "middle", "last")}


def independent_verdict(campaign, folder, state):
    from run_omni_round10_codex import read
    current = hashes(campaign, state)
    for verdict in reversed(read(folder / "independent-triplet-reviews.json", [])):
        if (all(verdict.get(k) == v for k, v in current.items())
                and verdict.get("reviewer") and verdict.get("evidence")
                and type(verdict.get("approve")) is bool):
            return verdict
    return None


def assert_gate(campaign, state):
    from run_omni_round10_codex import read, Hold
    gate = state.get("frame_gate", {})
    if any(gate.get(k) != v for k, v in hashes(campaign, state).items()):
        raise Hold("Three-photo gate hashes do not match current images")
    check = read(campaign.root / gate.get("triplet_review", "MISSING") / "result.json", {}).get("value", {})
    folder = (campaign.root / state["first"]).parents[2]
    verdict = independent_verdict(campaign, folder, state)
    if not triplet_passed(check) or not verdict or verdict.get("approve") is not True:
        raise Hold("All three unchanged photos must pass Pro and independent agent review before Omni")


def handle_stage(campaign, folder, source, state):
    from run_omni_round10_codex import read, save, RetryLater, Hold
    stage = state["stage"]
    if stage not in {"middle_plan", "middle", "triplet_review", "independent_frame_review", "independent_video_review"}:
        return False
    calls = folder / "calls"
    first, last = [campaign.root / state[k] for k in ("first", "last")]
    src = folder / "source"
    task = source["source_prompt"] or source["prompt"]
    pair = f"{state['first_n']:02d}-{state['last_n']:02d}"
    if stage == "middle_plan":
        guidance = campaign.manifest.get("family_guidance", {}).get(source["family"], "")
        guidance += " " + " ".join(read(folder / "independent-review-guidance.json", {}).get("physical_constraints", []))
        mid = campaign.json_call(calls / f"middle-plan-{pair}",
            [first, last, src / "abstract/middle.png", src / "abstract/video.mp4", src / "blender/video.mp4"],
            MID_PLAN.format(task=task, endpoint=json.dumps(state["endpoint"]),
                            duration=state["duration_s"], guidance=guidance), MID_SCHEMA)
        if not 0 < mid["midpoint_time_ms"] < state["duration_s"] * 1000 or not mid["objects"]:
            raise Hold("Invalid intermediate timing or empty object ledger")
        state.update(middle_plan=mid, stage="middle", middle_feedback="")
        save(folder / "middle-plan.json", mid)
    elif stage == "middle":
        n = state.get("middle_n", 0) + 1
        if n > campaign.policy.get("middle_image_max", 3):
            state.update(stage="rejected_frames", reason="Middle-photo budget exhausted")
        else:
            prompt = state["middle_plan"]["middle_photo_prompt"] + "\nSpecific repairs: " + state.get("middle_feedback", "none")
            previous = read(calls / f"middle-{n:02d}/request.json", {})
            if previous:
                prompt = previous["input"][0]["content"][-1]["text"]
            result = campaign.api.call(calls / f"middle-{n:02d}", campaign.client.image_edit_request([first, last], prompt), "image")
            state.update(middle_n=n, middle=result["path"], stage="triplet_review")
    elif stage == "triplet_review":
        slot = calls / f"triplet-{pair}-{state['middle_n']:02d}-review"
        check = campaign.json_call(slot, [first, campaign.root / state["middle"], last,
            src / "abstract/first.png", src / "abstract/middle.png", src / "abstract/last.png", src / "abstract/video.mp4"],
            TRIPLET_REVIEW.format(task=task, middle=json.dumps(state["middle_plan"])), TRIPLET_SCHEMA)
        if triplet_passed(check):
            state["frame_gate"].update(hashes(campaign, state), triplet_review=str(slot.relative_to(campaign.root)))
            state["stage"] = "independent_frame_review"
        elif check["redo"] == "source":
            state.update(stage="rejected_source", reason=check["summary"])
        else:
            redo = check["redo"] if check["redo"] in {"first", "middle", "last"} else "middle"
            state.update(stage=redo, **{redo + "_feedback": check["repair"] + " " + "; ".join(check["problems"])})
    elif stage == "independent_frame_review":
        verdict = independent_verdict(campaign, folder, state)
        if not verdict:
            raise RetryLater("Waiting for independent agent three-photo review", time.time() + 60)
        if verdict["approve"]:
            state["frame_gate"]["independent_review"] = str((folder / "independent-triplet-reviews.json").relative_to(campaign.root))
            state["stage"] = "plan"
        else:
            redo = verdict.get("redo", "middle")
            if redo not in {"first", "middle", "last"}:
                raise Hold("Independent frame rejection needs an explicit repair target")
            state.update(stage=redo, **{redo + "_feedback": verdict.get("repair", "") + " " + str(verdict["evidence"])})
    else:
        from run_omni_round10_codex import digest, accepted, schema_check, next_mode
        path = folder / f"independent-video-{state['video_n']:02d}-review.json"
        verdict = read(path, {})
        if not (verdict.get("video_sha256") == digest(campaign.root / state["video"])
                and verdict.get("reviewer") and verdict.get("evidence")):
            raise RetryLater("Waiting for independent agent video review", time.time() + 60)
        review = verdict["value"]
        from round10_codex_prompts import VIDEO_SCHEMA
        schema_check(review, video_schema(VIDEO_SCHEMA))
        state.setdefault("video_adjudications", {})[str(state["video_n"])] = str(path.relative_to(campaign.root))
        state["latest_review"] = review
        if accepted(review) and review["midpoint_pass"]:
            state.update(stage="accepted", selected_video=state["video"], accepted_attempt=state["video_n"])
        elif state["video_n"] >= campaign.policy["video_attempt_max"]:
            state.update(stage="rejected_video", reason=review["summary"])
        else:
            result = read(calls / f"video-{state['video_n']:02d}/result.json", {})
            mode = next_mode(review, result.get("response_id"))
            state.update(stage="video", mode=mode,
                         prompt=(review["revised_prompt"] or state["prompt"]) if mode == "regenerate" else state["prompt"])
    return True
