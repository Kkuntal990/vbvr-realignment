"""Blind candidate observation and stricter reference comparison."""

from __future__ import annotations

import json
import math
from pathlib import Path

from think_gen.verification.judge import call, media, obj, payload, text_part

STRING = {"type": "string"}
TIMES = {"type": "array", "items": {"type": "number"}}
BOX = {"type": "array", "items": {"type": "number"}}
RATING = obj({"score": {"type": "integer"}, "reason": STRING, "candidate_times": TIMES})
ENTITIES = {
    "type": "array",
    "items": obj(
        {
            "role": STRING,
            "count": {"type": "integer"},
            "color": STRING,
            "description": STRING,
        }
    ),
}
OBS_SCHEMA = obj(
    {
        "domain": RATING,
        "coherence": RATING,
        "opening_entities": ENTITIES,
        "ending_entities": ENTITIES,
        "opening_description": STRING,
        "ending_description": STRING,
        "events": {
            "type": "array",
            "items": obj({"time": {"type": "number"}, "description": STRING}),
        },
        "unique_final_result": {"type": "boolean"},
        "final_result_bbox": BOX,
        "isolated_refracted_ray": {"type": "boolean"},
        "refracted_ray_bbox": BOX,
        "horizontal_interface_overhead_view": {"type": "boolean"},
        "uncertainties": {"type": "array", "items": STRING},
    }
)
COMPARE_RATING = obj(
    {
        "score": {"type": "integer"},
        "reason": STRING,
        "candidate_times": TIMES,
        "reference_times": TIMES,
    }
)
CMP_SCHEMA = obj(
    {
        "initial": COMPARE_RATING,
        "final": COMPARE_RATING,
        "trajectory": COMPARE_RATING,
        "reference_route": STRING,
        "candidate_route": STRING,
        "source_to_natural_mapping": STRING,
        "uncertainties": {"type": "array", "items": STRING},
    }
)

OBS_PROMPT = """Inspect the CANDIDATE video without any reference answer or generation prompt.
First inspect the explicit opening and actual last images. Count ALL task-relevant entities
by role, not just those convenient for a coherent story. Furniture, backgrounds, shadows and
contact highlights are not task entities. Group repeated entities by role/color and give
count=-1 if not reliably countable. Cumulative path dots can be one group; do not invent their
count. Record what is actually visible, then describe the observed event/route sequence with
timestamps. Never infer unseen events from an intended story.

Rate DOMAIN quality and COHERENCE independently on 1..5 (0 only when unobservable).
DOMAIN: 1=abstract diagram/untransferred; 2=texture/material skin on an otherwise flat diagram
or obviously artificial scene; 3=plausible material/objects but weak natural setting or conspicuous
synthetic appearance; 4=convincing real-world staging with recognizable natural objects/materials,
lighting and grounding, minor artifacts; 5=compelling coherent photographic scene and appropriate
natural counterparts, little residual diagram appearance. A lab apparatus, projected-light
demonstration or tabletop puzzle CAN be natural. A pretty background alone cannot make an
abstract foreground natural. Do not require furniture or penalize a clean laboratory setup.
COHERENCE: 1=broken/unreadable; 2=major object morphing/duplication/scale change, unexplained
disappearances or discontinuous motion; 3=noticeable but interpretable defects; 4=minor defects,
clear stable objects and interpretable movement; 5=clean, consistent and readable throughout.
These are appearance judgments, not task-success judgments. A frozen clip can be clear but
does not prove any required motion. Assess endpoint readability, cuts, camera drift, changing
object count/size, and whether earlier trail marks remain present. Do not declare persistence
without checking actual late images. Report uncertainty rather than making up precision.

For color merging, if exactly one resulting colored entity is visible in the ending, set
unique_final_result=true and box that entity; otherwise false and []. For optics, box only the
isolated straight refracted ray BELOW the interface and indicate whether its view is overhead
with a horizontal interface. All boxes are [left,top,right,bottom], normalized over the FULL
image including black margins. Boxes come from observation, never desired color/angle.
Black side bars and fixed overhead cameras are acceptable. No desired output is supplied.
"""

CMP_PROMPT = """Compare the REFERENCE ground-truth video with the CANDIDATE domain-transfer video.
Judge strict preservation of initial state, actual terminal state, and the demonstrated spatial
trajectory/state evolution. This task is stricter than merely reaching a valid goal: a different
legal route does NOT preserve the reference trajectory. Do not copy reference events into the
candidate description. Generation prompts, previous verdicts, method identity, and quality scores
are deliberately hidden. Separately extracted candidate image counts may be wrong; check pixels.

Rate INITIAL, FINAL and TRAJECTORY on 1..5. Use 0 when the dimension cannot be assessed.
INITIAL: 5=all task entities/counts, bindings, locations, relative sizes and scene geometry closely
match; 4=only small discrepancies that retain the same task configuration; 3=recognizable layout
but meaningful position/size/attribute differences; 2=major wrong counts, object/goal placement,
geometry or task attributes; 1=different/missing initial problem.
FINAL: 5=all answer objects, count, location, attribute/color and final relationships closely match;
4=minor geometric/appearance discrepancies, same clear answer; 3=partial outcome or meaningful
endpoint discrepancy; 2=major wrong answer/color/count/position or incomplete event; 1=missing,
opposite or unrelated outcome. Inspect ACTUAL LAST frame and contradictions before it; never
choose an earlier correct-looking image. Presence of the right color somewhere is insufficient.
TRAJECTORY: 5=same ordered path/turns, intermediate states, event sequence and extent, with only
tiny visual deviations; 4=same route and essential intermediate states/events with small deviations;
3=recognizable partial route but meaningful missing/displaced segments, changed turn/event sequence
or timing inconsistencies; 2=major shortcuts, diagonal corner cutting, wrong bounces, duplicated
movers, teleports, changed action or incorrect state progression; 1=no relevant motion, reversed
action or an unrelated path. An accurate endpoint alone cannot raise this score.

TIMING_POLICY
Use role correspondence: an abstract agent can become a robot, marker a small natural selector,
reward a colored physical object; irrelevant scenery may change. Preserve task-relevant colors,
counts, sizes, spatial relationships and motion. Do not punish a permitted natural object class.
Position similarity is relative to the task scene; ignore black padding, not zoom/crop/scene drift.
Small depth/contact shadows are harmless; large unexplained footprint changes are not.
For G-12 inspect the ordered collection path and pickups; for O-15 the bounce sequence, wall
locations and stopping state; for O-17 both object tracks and the evolving merged region/color.
For O-18 compare incident/refracted ray geometry and growth, not a generic physics story.
For O-39 compare BOTH maze connectivity and the full ordered path. A moving agent may replace
cumulative dots, but must demonstrate the SAME reference route. Name source row/column locations
for alleged missing walls or path crossings; do not guess by counting visual corridors.
For G-21 compare the finite screen's downward passage, occlusion and reveal,
not merely end visibility.
For O-24 compare which dominoes fall, their order and where propagation stops. For O-55 compare
camera orbit direction/extent/view sequence with a rigid structure; object rotation is not an
equivalent camera orbit in a visible environment. For O-32/O-62 compare the full moving-object path
and extrema. For G-22 compare selector path and stationary targets. For O-45 compare token identity
and the fixed-position reveal/state sequence. No numerical pixel error, color difference or
physical angle may be invented. Qualitative judgments must name visible discrepancies and times.
"""


def validate_rating(value: dict, duration: float, require_times: bool = True) -> None:
    """Reject unavailable/out-of-range values and unsupported timestamps."""
    score = value.get("score")
    if type(score) is not int or score not in range(6):
        raise ValueError("Rating must be an integer in 0..5")
    if not isinstance(value.get("reason"), str) or not value["reason"].strip():
        raise ValueError("Rating requires evidence")
    times = value.get("candidate_times")
    if not isinstance(times, list) or (require_times and score and not times):
        raise ValueError("Observed rating requires candidate timestamps")
    if any(
        not isinstance(t, (int, float)) or not math.isfinite(t) or t < 0 or t > duration + 0.08
        for t in times
    ):
        raise ValueError("Candidate timestamp outside clip")


def observe(item: dict, facts: dict, evidence: Path, model: str, attempts: int) -> dict:
    """Obtain candidate-only inventory and appearance judgments."""
    inputs = [
        text_part(OBS_PROMPT + f"\nFamily: {item['family']}. Duration {facts['duration']:.4f}s."),
        text_part("CANDIDATE opening; inspect counts here first"),
        media(evidence / "first.png", "image"),
        text_part(f"CANDIDATE actual last image t={facts['last_frame_time']:.4f}s"),
        media(evidence / "terminal-2.png", "image"),
        text_part("CANDIDATE complete video"),
        media(Path(item["video"]), "video", min(30.0, facts["fps"])),
    ]
    record = call(
        payload(model, inputs, OBS_SCHEMA), evidence.parent / "api/observe", max_attempts=attempts
    )
    result = record["result"]
    for dimension in ["domain", "coherence"]:
        # Overall appearance/coherence can describe the whole clip without a local event.
        validate_rating(result[dimension], facts["duration"], require_times=False)
    for phase in ["opening_entities", "ending_entities"]:
        for entity in result[phase]:
            if type(entity.get("count")) is not int or entity["count"] < -1:
                raise ValueError("Invalid entity count")
    return record


def compare(
    item: dict,
    facts: dict,
    reference_facts: dict,
    evidence: Path,
    reference: Path,
    observation: dict,
    model: str,
    attempts: int,
    timing: str,
) -> dict:
    """Score strict state/trajectory fidelity with intended appearance hidden."""
    timing_text = (
        "Allow a global playback-speed difference and different initial/final hold lengths. "
        "Compare ordered path and events after monotonic progress alignment; "
        "a pause cannot excuse a missing "
        "route segment, bounce or event. Exact wall-clock timing is diagnostic, not a penalty."
        if timing == "aligned"
        else "Require original wall-clock timing as well as the same spatial route/event sequence. "
        "Meaningful speed changes, delayed events and changed duration reduce TRAJECTORY."
    )
    counts = {k: observation[k] for k in ["opening_entities", "ending_entities"]}
    prompt = CMP_PROMPT.replace("TIMING_POLICY", timing_text)
    prompt += f"\nFamily: {item['family']}; scope: {item['scope']}."
    prompt += "\nINDEPENDENT CANDIDATE IMAGE INVENTORY:\n" + json.dumps(counts)
    inputs = [
        text_part(prompt),
        text_part("REFERENCE ground-truth opening"),
        media(reference / "first.png", "image"),
        text_part(f"REFERENCE actual terminal state t={reference_facts['last_frame_time']:.4f}s"),
        media(reference / "terminal-2.png", "image"),
        text_part("REFERENCE complete ground-truth video"),
        media(Path(item["reference"]), "video", min(30.0, reference_facts["fps"])),
        text_part("CANDIDATE opening"),
        media(evidence / "first.png", "image"),
        text_part("CANDIDATE complete video"),
        media(Path(item["video"]), "video", min(30.0, facts["fps"])),
    ]
    for n, time in enumerate(facts["terminal_times"]):
        inputs += [
            text_part(f"CANDIDATE terminal t={time:.4f}s"),
            media(evidence / f"terminal-{n}.png", "image"),
        ]
    if (evidence / "aligned-reference.png").exists():
        inputs += [
            text_part(
                "Diagnostic sheet: REFERENCE above CANDIDATE at equal normalized times. "
                "Different speeds may shift events; inspect the full videos for alignment."
            ),
            media(evidence / "aligned-reference.png", "image"),
        ]
    record = call(
        payload(model, inputs, CMP_SCHEMA), evidence.parent / "api/compare", max_attempts=attempts
    )
    for dimension in ["initial", "final", "trajectory"]:
        validate_rating(record["result"][dimension], facts["duration"])
        if any(
            not isinstance(t, (int, float))
            or not math.isfinite(t)
            or t < 0
            or t > reference_facts["duration"] + 0.08
            for t in record["result"][dimension]["reference_times"]
        ):
            raise ValueError("Reference timestamp outside clip")
    return record
