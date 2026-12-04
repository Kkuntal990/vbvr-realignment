"""Image-only, answer-blind object inventories and deterministic count checks."""

from __future__ import annotations

import math
from collections import Counter
from pathlib import Path

from .core import check
from .judge import BOX, STRING, call, media, obj, payload, text_part

ROLES = {
    "G-12": "agent (robot or agent marker), reward (loose colored paper/object), "
    "start_marker, goal_marker",
    "O-15": "ball",
    "O-17": "colored_entity (every separate colored disc, blob, spot or other task object)",
    "O-18": "incident_ray, refracted_ray, interface",
    "O-39": "agent (moving vehicle/object if present), start_marker, goal_marker, path_mark",
    "G-21": "object (stationary foreground shape/object), panel (opaque moving occluder)",
}
ENTITY = obj({"role": STRING, "description": STRING, "color": STRING, "bbox": BOX})
FRAME = obj(
    {
        "exhaustive": {"type": "boolean"},
        "entities": {"type": "array", "items": ENTITY},
        "agent_goal_relation": {
            "type": "string",
            "enum": ["centered", "off_goal", "unobservable", "not_applicable"],
        },
        "uncertainties": {"type": "array", "items": STRING},
    }
)
SCHEMA = obj({"opening": FRAME, "last": FRAME})


def inventory(evidence: Path, family: str, model: str, cache: Path) -> dict:
    """Inspect two stills without reference, task answer, video narrative or expected counts."""
    prompt = (
        "Make an exhaustive inventory of the task objects in EACH supplied still independently. "
        "You are not told the expected number, desired colors, or intended outcome. Do not "
        "assume the scene obeys a task or that objects were collected. Enumerate EVERY visible "
        "instance separately; a tiny robot and a large robot are two objects. List every "
        "loose colored paper, including those away from the main agent. Ignore furniture, "
        "ordinary floor tiles, shadows, texture, and printed labels. Use ONLY these role names: "
        + ROLES.get(family, "object")
        + ". Give a tight bounding box for each instance [left,top,right,bottom] normalized "
        "0..1 relative to the FULL supplied image including black side bars. Count overlapping "
        "but distinct entities separately; a completely fused single patch is one entity. "
        "If a goal marker exists, report whether the agent's CENTER is centered on it or "
        "off it. Touching its edge, covering only the boundary, or stopping above/beside it "
        "is off_goal. Use unobservable when the marker is fully hidden and cannot be located "
        "from visible pixels; do not invent a hidden marker box. For tasks without a goal, "
        "use not_applicable. Exhaustive means all relevant objects are visible and identified; "
        "if cropping, ambiguity, or occlusion prevents that, set false and explain. The stills "
        "are independent observations; a likely video story is not evidence."
    )
    inputs = [
        text_part(prompt),
        text_part("OPENING still"),
        media(evidence / "first.png", "image"),
        text_part("ACTUAL LAST still"),
        media(evidence / "terminal-2.png", "image"),
    ]
    return call(payload(model, inputs, SCHEMA), cache / "inventory")


def validate_inventory(value: dict) -> dict:
    """Require complete, finite image evidence before counts can be decisive."""
    for key in ("opening", "last"):
        frame = value.get(key, {})
        if type(frame.get("exhaustive")) is not bool or not isinstance(frame.get("entities"), list):
            raise ValueError(f"Malformed image inventory: {key}")
        for entity in frame["entities"]:
            box = entity.get("bbox", [])
            if (
                not entity.get("role")
                or len(box) != 4
                or any(type(v) not in (int, float) or not math.isfinite(v) for v in box)
                or not (0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1)
            ):
                raise ValueError(f"Invalid observed entity: {key}")
        if frame.get("agent_goal_relation") not in {
            "centered",
            "off_goal",
            "unobservable",
            "not_applicable",
        }:
            raise ValueError(f"Invalid goal relation: {key}")
    return value


def inventory_checks(value: dict, family: str, last_time: float) -> dict:
    """Compare observed counts to task predicates without asking the model for a verdict."""
    expected = {
        "G-12": {"opening": {"agent": 1, "reward": 3}, "last": {"agent": 1, "reward": 0}},
        "O-15": {"opening": {"ball": 1}, "last": {"ball": 1}},
        "O-17": {"opening": {"colored_entity": 2}, "last": {"colored_entity": 1}},
        "G-21": {"opening": {"object": 3}, "last": {"object": 3, "panel": 0}},
    }.get(family, {})
    counts = {
        k: dict(Counter(e["role"] for e in value[k]["entities"])) for k in ("opening", "last")
    }
    failures, uncertainties = [], []
    for phase, roles in expected.items():
        for role, count in roles.items():
            found = counts[phase].get(role, 0)
            if found != count and (value[phase]["exhaustive"] or found > count):
                failures.append(f"{phase}: observed {found} {role}, expected {count}")
            elif not value[phase]["exhaustive"]:
                uncertainties.append(f"{phase}: incomplete {role} inventory")
    if family in {"G-12", "O-39"}:
        relation = value["last"]["agent_goal_relation"]
        if relation == "off_goal":
            failures.append("Actual last-frame agent center is off the goal")
        elif relation != "centered":
            uncertainties.append("Image inventory cannot establish an agent centered at the goal")
    if failures:
        status, reason = "FAIL", "; ".join(failures)
    elif uncertainties:
        status, reason = "REVIEW", "; ".join(uncertainties)
    else:
        status = "PASS"
        reason = "Observed image inventories satisfy the applicable count/goal predicates"
        if not expected and family != "O-39":
            reason = "Image inventory recorded; this family has no separate count predicate"
    return {"state_inventory": check(status, reason, counts=counts, times=[0.0, last_time])}


def measured_result_region(value: dict, family: str, observation: dict) -> dict:
    """Use the more focused independent still inventory to localize an O-17 result."""
    observed = dict(observation)
    if family == "O-17":
        entities = [e for e in value["last"]["entities"] if e["role"] == "colored_entity"]
        unique = value["last"]["exhaustive"] and len(entities) == 1
        observed["unique_final_result"] = unique
        observed["final_result_bbox"] = entities[0]["bbox"] if unique else []
    return observed
