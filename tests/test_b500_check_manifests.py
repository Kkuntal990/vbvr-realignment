"""Manifest policy checks and the Job parameter renderer."""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts" / "bench500"))

import check_manifests as cm  # noqa: E402
import launch_job as lj  # noqa: E402

MANIFESTS = sorted((REPO / "k8s" / "bench500").glob("*.yaml"))


def base_job() -> dict:
    return yaml.safe_load((REPO / "k8s/bench500/job-b500-render.yaml").read_text())


def rules(doc: dict, level: str = "error") -> set[str]:
    return {f.rule for f in cm.check_doc(doc, "t.yaml") if f.level == level}


def test_repo_manifests_are_clean() -> None:
    assert MANIFESTS, "no bench500 manifests found"
    found = cm.check_files(MANIFESTS)
    assert [str(f) for f in found] == []


def test_render_manifest_meets_the_contract() -> None:
    doc = base_job()
    spec = doc["spec"]
    pod = spec["template"]["spec"]
    c = pod["containers"][0]
    assert doc["metadata"]["name"].startswith("b500-")
    assert spec["completionMode"] == "Indexed" and spec["backoffLimitPerIndex"] == 2
    assert spec["ttlSecondsAfterFinished"] == 172800
    assert (spec["completions"], spec["parallelism"]) == (60, 40)
    env = {e["name"]: e.get("value") for e in c["env"]}
    assert env["B500_NUM_SHARDS"] == str(spec["completions"])
    for key, val in (("cpu", "4"), ("memory", "16Gi"), ("nvidia.com/gpu", "1")):
        assert str(c["resources"]["requests"][key]) == val == str(c["resources"]["limits"][key])
    assert "priorityClassName" not in pod and "tolerations" not in pod
    assert any(
        v["name"] == "dev-shm" and v["emptyDir"]["medium"] == "Memory" for v in pod["volumes"]
    )
    script = c["args"][0]
    assert script.lstrip().startswith("set -euo pipefail")
    assert env["B500_BLENDER_TAR"] == (
        "/outputs/bench500-blender/tools/blender-4.3.2-linux-x64.tar.xz"
    )
    assert "/outputs/tools/blender-" not in str(doc)
    assert 'tar -xJf "${B500_BLENDER_TAR}" -C /opt/blender' in script
    pins = cm.product_pins(pod)
    assert pins and set(pins) <= set(cm.RENDER_GPU_PRODUCTS)
    assert {"NVIDIA-RTX-A6000", "NVIDIA-L40S", "NVIDIA-GeForce-RTX-3090"} <= set(pins)


def test_tolerations_anywhere_is_an_error() -> None:
    doc = base_job()
    doc["spec"]["template"]["spec"]["tolerations"] = [{"key": "nautilus.io/issue"}]
    assert "tolerations" in rules(doc)


def test_priority_class_only_on_pinned_h100() -> None:
    doc = base_job()
    pod = doc["spec"]["template"]["spec"]
    pod["priorityClassName"] = "opportunistic"
    assert "priorityClassName" in rules(doc)
    c = pod["containers"][0]["resources"]
    for part in ("limits", "requests"):
        c[part].pop("nvidia.com/gpu")
        c[part]["nvidia.com/h100"] = "1"
    assert "priorityClassName" in rules(doc)  # h100 requested but not pinned
    pod["affinity"]["nodeAffinity"]["requiredDuringSchedulingIgnoredDuringExecution"][
        "nodeSelectorTerms"
    ][0]["matchExpressions"].append(
        {"key": "nvidia.com/gpu.product", "operator": "In", "values": [cm.H100_PRODUCT]}
    )
    assert "priorityClassName" not in rules(doc)
    pod["priorityClassName"] = "high"
    assert "priorityClassName" in rules(doc)


@pytest.mark.parametrize(
    ("script", "ok"),
    [
        ("set -euo pipefail\necho hi", True),
        ("set -e\nset -o pipefail\necho", True),
        ("set -o errexit -o pipefail\n", True),
        ("set -e\necho hi | tee log", False),
        ("set -o pipefail\necho", False),
        ("echo no set at all", False),
    ],
)
def test_pipefail_rule(script: str, ok: bool) -> None:
    doc = base_job()
    doc["spec"]["template"]["spec"]["containers"][0]["args"] = [script]
    assert ("pipefail" not in rules(doc)) is ok


def test_name_namespace_prefix_and_indexed_hostname() -> None:
    doc = base_job()
    doc["metadata"]["namespace"] = "default"
    doc["metadata"]["name"] = "natural-omni-500x5-v2"
    assert {"namespace", "name", "protected"} <= rules(doc)
    doc = base_job()
    doc["metadata"]["name"] = "b500-" + "x" * 56  # 61 chars: ok alone, not with "-59"
    assert "name" in rules(doc)
    doc["spec"]["completions"] = 1
    assert "name" not in rules(doc)
    doc["metadata"]["name"] = "b500-" + "x" * 59
    assert "name" in rules(doc)


def test_protected_paths_and_missing_bad_host_warning() -> None:
    doc = base_job()
    doc["spec"]["template"]["spec"]["containers"][0]["env"].append(
        {"name": "X", "value": "/outputs/think-gen-src-bench500"}
    )
    assert "protected" in rules(doc)
    doc = base_job()
    doc["spec"]["template"]["spec"]["affinity"] = {}
    assert {"bad-host", "gpu-product"} <= rules(doc)


def test_a100_requires_sxm4_pin() -> None:
    doc = base_job()
    res = doc["spec"]["template"]["spec"]["containers"][0]["resources"]
    for part in ("limits", "requests"):
        res[part].pop("nvidia.com/gpu")
        res[part]["nvidia.com/a100"] = "1"
    assert "a100" in rules(doc)


def test_launch_render_keeps_shard_count_in_sync() -> None:
    doc = base_job()
    before = copy.deepcopy(doc)
    out = lj.render(doc, completions=12, parallelism=40, env={"B500_SRC": "/outputs/s"})
    assert doc == before  # input untouched
    spec = out["spec"]
    assert spec["completions"] == 12 and spec["parallelism"] == 12  # clamped
    env = {e["name"]: e.get("value") for e in spec["template"]["spec"]["containers"][0]["env"]}
    assert env["B500_NUM_SHARDS"] == "12" and env["B500_SRC"] == "/outputs/s"
    assert cm.check_doc(out, "rendered") == []
    text = lj.dump(out)
    assert "- |\n" in text and yaml.safe_load(text) == out


def test_launch_render_rejects_completions_on_work_queue_job() -> None:
    probe = yaml.safe_load((REPO / "k8s/bench500/job-b500-probe.yaml").read_text())
    with pytest.raises(ValueError):
        lj.render(probe, completions=3)
    out = lj.render(probe, parallelism=4)
    assert out["spec"]["parallelism"] == 4 and "completions" not in out["spec"]
    env = {e["name"] for e in out["spec"]["template"]["spec"]["containers"][0]["env"]}
    assert "B500_NUM_SHARDS" not in env


def expressions(doc: dict) -> list[dict]:
    return doc["spec"]["template"]["spec"]["affinity"]["nodeAffinity"][
        "requiredDuringSchedulingIgnoredDuringExecution"
    ]["nodeSelectorTerms"][0]["matchExpressions"]


def test_render_card_allow_list_excludes_slow_and_quota_cards() -> None:
    bad = (
        "A100",
        "H100",
        "H200",
        "GH200",
        "1080",
        "TITAN",
        "T4",
        "V100-SXM2-16GB",
        "V100-PCIE",
        "MIG",
        "Quadro",
    )
    assert not [p for p in cm.RENDER_GPU_PRODUCTS if any(b in p for b in bad)]


@pytest.mark.parametrize("manifest", ["job-b500-render.yaml", "job-b500-probe.yaml"])
def test_gpu_product_pin_is_required_and_allow_listed(manifest: str) -> None:
    doc = yaml.safe_load((REPO / "k8s/bench500" / manifest).read_text())
    assert "gpu-product" not in rules(doc)
    exprs = expressions(doc)
    pin = next(e for e in exprs if e["key"] == "nvidia.com/gpu.product")
    pin["values"].append("NVIDIA-GeForce-GTX-1080-Ti")
    assert "gpu-product" in rules(doc)
    exprs.remove(pin)
    assert "gpu-product" in rules(doc)  # memory-only or unrestricted generic lanes are refused
    doc["spec"]["template"]["spec"]["nodeSelector"] = {"nvidia.com/gpu.product": "NVIDIA-L40S"}
    assert "gpu-product" not in rules(doc)
    exprs.append({"key": "nvidia.com/gpu.product", "operator": "In", "values": ["NVIDIA-A10"]})
    assert "gpu-product" in rules(doc)  # L40S selector AND A10 affinity admit nothing


def test_quota_lanes_are_refused_for_b500_jobs() -> None:
    doc = base_job()
    res = doc["spec"]["template"]["spec"]["containers"][0]["resources"]
    for part in ("limits", "requests"):
        res[part]["nvidia.com/h100"] = "1"
    assert "quota-lane" in rules(doc)
    assert "quota-lane" not in {
        f.rule for f in cm.check_doc(doc, "t.yaml", require_prefix=False) if f.level == "error"
    }


@pytest.mark.parametrize(
    ("mutate", "bad"),
    [
        (lambda s: s, False),
        (lambda s: s.replace('tar -xJf "${B500_BLENDER_TAR}"', "true"), True),
        (lambda s: s + "\ncp -a /outputs/tools/blender-4.3.2-linux-x64 /opt/\n", True),
        (lambda s: s + "\ncurl -O https://download.blender.org/x.tar.xz\n", True),
        (lambda s: s.replace("BLENDER=/opt/blender/blender", "BLENDER=/outputs/b/blender"), True),
    ],
)
def test_blender_install_rule(mutate, bad: bool) -> None:
    doc = base_job()
    c = doc["spec"]["template"]["spec"]["containers"][0]
    c["args"] = [mutate(c["args"][0])]
    assert ("blender-install" in rules(doc)) is bad


def test_blender_tarball_env_must_live_under_the_route_tools_dir() -> None:
    doc = base_job()
    c = doc["spec"]["template"]["spec"]["containers"][0]
    for e in c["env"]:
        if e["name"] == "B500_BLENDER_TAR":
            e["value"] = "/outputs/natural/blender.tar.xz"
    assert "blender-install" in rules(doc)
    state = yaml.safe_load((REPO / "k8s/bench500/job-b500-state.yaml").read_text())
    assert "blender-install" not in rules(state)  # CPU state job never runs Blender


def test_every_known_bad_host_must_be_excluded() -> None:
    doc = base_job()
    host = next(e for e in expressions(doc) if e["key"] == "kubernetes.io/hostname")
    assert set(cm.BAD_HOSTS) <= set(host["values"])
    host["values"] = [cm.BAD_HOSTS[0]]
    assert "bad-host" in rules(doc)
