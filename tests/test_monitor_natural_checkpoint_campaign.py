"""Safety boundaries for the authorized finite cluster campaign."""

import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts/eval"))
from monitor_natural_checkpoint_campaign import state, validate_gpu_job


def test_job_conditions_do_not_confuse_running_with_finished():
    assert state(None) == "absent"
    assert state({"status": {"active": 1}}) == "running"
    assert state({"status": {"conditions": [{"type": "Complete", "status": "True"}]}}) == "complete"
    assert state({"status": {"conditions": [{"type": "Failed", "status": "True"}]}}) == "failed"


@pytest.mark.parametrize(
    "change", ["namespace", "retry", "toleration", "priority", "gpus", "resources"]
)
def test_unsafe_manifest_cannot_be_launched(change):
    path = Path(__file__).parents[1] / "k8s/natural-evalkit/campaign-20261102/wan-smoke-0.json"
    original = json.loads(path.read_text())
    validate_gpu_job(original)
    job = copy.deepcopy(original)
    spec = job["spec"]["template"]["spec"]
    if change == "namespace":
        job["metadata"]["namespace"] = "other"
    elif change == "retry":
        job["spec"]["backoffLimit"] = 6
    elif change == "toleration":
        spec["tolerations"] = [{"key": "nautilus.io/issue", "operator": "Exists"}]
    elif change == "priority":
        spec["priorityClassName"] = "high"
    elif change == "gpus":
        for r in spec["containers"][0]["resources"].values():
            r["nvidia.com/a100"] = "4"
    else:
        del spec["containers"][0]["resources"]["requests"]["memory"]
    with pytest.raises(ValueError):
        validate_gpu_job(job)
