#!/usr/bin/env python3
"""Policy check for bench500 Kubernetes manifests (Nautilus namespace svcl-self-improve).

Errors (exit 1):

* ``namespace`` -- ``metadata.namespace`` missing or not ``svcl-self-improve``.
* ``name`` -- name longer than 63 characters; for an Indexed Job also ``<name>-<max index>``
  (the pod hostname) longer than 63; name not starting with ``b500-`` (``--require-prefix``).
* ``tolerations`` -- any ``tolerations`` key anywhere (admin policy 2026-06-26).
* ``priorityClassName`` -- present on anything but an H100 pod (``nvidia.com/h100`` requested
  and pinned to ``NVIDIA-H100-80GB-HBM3``, class ``opportunistic``).
* ``a100`` -- ``nvidia.com/a100`` without the ``NVIDIA-A100-SXM4-80GB`` product pin.
* ``quota-lane`` -- a ``b500-`` manifest requesting ``nvidia.com/a100`` or ``nvidia.com/h100``
  (the route renders on generic cards only and never spends the training quota).
* ``gpu-product`` -- a generic ``nvidia.com/gpu`` pod without a required
  ``nvidia.com/gpu.product In [...]`` node-affinity pin, or pinning any product outside
  ``RENDER_GPU_PRODUCTS`` (fast RT-core render cards; label values read from the cluster).
* ``bad-host`` -- a generic ``nvidia.com/gpu`` pod that does not exclude every ``BAD_HOSTS`` entry.
* ``blender-install`` -- a reference to the unpacked PVC Blender directory
  (``/outputs/tools/blender-*``), a per-pod ``download.blender.org`` fetch, ``BLENDER`` pointing
  into ``/outputs``, or a container that runs Blender without untarring the single staged
  tarball under ``/outputs/bench500-blender/tools/`` (``B500_BLENDER_TAR``) to local disk.
* ``pipefail`` -- a container running a ``sh``/``bash -c`` script without ``set -e`` and
  ``pipefail``.
* ``protected`` -- a reference to the concurrent Omni run's paths or jobs
  (``/outputs/natural-bench500``, ``/outputs/think-gen-src-bench500``, ``natural-omni-500x5``).

Warnings: GPU/CPU/memory requests differing from limits, a Job without
``ttlSecondsAfterFinished``.

Example:
    .venv/bin/python scripts/bench500/check_manifests.py k8s/bench500/*.yaml
"""

from __future__ import annotations

import argparse
import logging
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator

import yaml

logger = logging.getLogger(__name__)

NAMESPACE = "svcl-self-improve"
PREFIX = "b500-"
MAX_NAME = 63
# Hosts every GPU pod must exclude: NVML driver/library mismatch; "GPU is lost" admission error.
BAD_HOSTS = ("uicnrp-fiona2.evl.uic.edu", "nautilus-ext-gpu01.fullerton.edu")
H100_PRODUCT = "NVIDIA-H100-80GB-HBM3"
A100_PRODUCT = "NVIDIA-A100-SXM4-80GB"
# Fast RT-core render cards, as `kubectl get nodes -L nvidia.com/gpu.product` spells them
# (2026-09-15).  Deliberately absent: GTX 10-series / TITAN Xp / Quadro Turing / 16 GB V100 /
# Tesla T4 / V100 (slow or <= 16 GB -- the 2026-09-14 smoke drew a 1080 Ti at 5.6 s/frame), MIG
# slices, the A100/H100/H200/GH200 quota and HPC cards, and RTX PRO 6000 Blackwell (not validated
# with Blender 4.3.2's kernels).
RENDER_GPU_PRODUCTS = (
    "NVIDIA-GeForce-RTX-4090",
    "NVIDIA-L40S",
    "NVIDIA-L40",
    "NVIDIA-RTX-5000-Ada-Generation",
    "NVIDIA-GeForce-RTX-3090",
    "NVIDIA-RTX-A6000",
    "NVIDIA-A40",
    "NVIDIA-RTX-A5000",
    "NVIDIA-A10",
    "NVIDIA-L4",
    "NVIDIA-GeForce-RTX-2080-Ti",
    "Tesla-V100-SXM2-32GB",
)
BLENDER_TOOLS = "/outputs/bench500-blender/tools/"
BLENDER_TAR_ENV = "B500_BLENDER_TAR"
UNPACKED_PVC_BLENDER = "/outputs/tools/blender-"
RUNS_BLENDER_RE = re.compile(r"--blender\b|blender_engine\.py|\bBLENDER=")
TAR_EXTRACT_RE = re.compile(r"\btar\s+(?:-[A-Za-z]*x|x[A-Za-z]*\s|--extract)")
BLENDER_ON_PVC_RE = re.compile(r"\bBLENDER=[\"']?/outputs/")
PROTECTED = ("/outputs/natural-bench500", "/outputs/think-gen-src-bench500", "natural-omni-500x5")


@dataclass
class Finding:
    """One policy finding."""

    level: str  # "error" | "warn"
    rule: str
    where: str
    message: str

    def to_dict(self) -> dict[str, str]:
        """JSON-ready view."""
        return {
            "level": self.level,
            "rule": self.rule,
            "where": self.where,
            "message": self.message,
        }

    def __str__(self) -> str:
        return f"{self.level.upper():5s} [{self.rule}] {self.where}: {self.message}"


def walk_keys(node: Any, key: str, path: str = "") -> Iterator[str]:
    """Yield the dotted paths of every occurrence of ``key`` in a nested structure."""
    if isinstance(node, dict):
        for k, v in node.items():
            here = f"{path}.{k}" if path else str(k)
            if k == key:
                yield here
            yield from walk_keys(v, key, here)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from walk_keys(v, key, f"{path}[{i}]")


def walk_strings(node: Any) -> Iterator[str]:
    """Yield every string value in a nested structure."""
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for v in node.values():
            yield from walk_strings(v)
    elif isinstance(node, list):
        for v in node:
            yield from walk_strings(v)


def pod_spec(doc: dict[str, Any]) -> dict[str, Any] | None:
    """The pod spec of a Pod, Job, CronJob or workload controller."""
    kind = doc.get("kind")
    spec = doc.get("spec") or {}
    if kind == "Pod":
        return spec
    if kind == "CronJob":
        return ((spec.get("jobTemplate") or {}).get("spec") or {}).get("template", {}).get("spec")
    if "template" in spec:
        return (spec.get("template") or {}).get("spec")
    return None


def match_expressions(spec: dict[str, Any]) -> list[dict[str, Any]]:
    """All required node-affinity match expressions of a pod spec."""
    na = ((spec.get("affinity") or {}).get("nodeAffinity") or {}).get(
        "requiredDuringSchedulingIgnoredDuringExecution"
    ) or {}
    out: list[dict[str, Any]] = []
    for term in na.get("nodeSelectorTerms") or []:
        out.extend(term.get("matchExpressions") or [])
    return out


def pins_product(spec: dict[str, Any], product: str) -> bool:
    """True when node affinity (or a nodeSelector) requires this GPU product."""
    if (spec.get("nodeSelector") or {}).get("nvidia.com/gpu.product") == product:
        return True
    return any(
        e.get("key") == "nvidia.com/gpu.product"
        and e.get("operator") == "In"
        and product in (e.get("values") or [])
        for e in match_expressions(spec)
    )


def product_pins(spec: dict[str, Any]) -> list[str] | None:
    """GPU products a pod is restricted to, or None when it is not restricted.

    Every ``nvidia.com/gpu.product`` ``In`` expression (and a ``nodeSelector`` value) must hold,
    so the effective allow-list is their intersection.
    """
    sets: list[set[str]] = []
    selector = (spec.get("nodeSelector") or {}).get("nvidia.com/gpu.product")
    if selector:
        sets.append({str(selector)})
    for e in match_expressions(spec):
        if e.get("key") == "nvidia.com/gpu.product" and e.get("operator") == "In":
            sets.append({str(v) for v in e.get("values") or []})
    if not sets:
        return None
    return sorted(set.intersection(*sets))


def excludes_bad_host(spec: dict[str, Any]) -> bool:
    """True when node affinity excludes every known-bad host."""
    excluded: set[str] = set()
    for e in match_expressions(spec):
        if e.get("key") == "kubernetes.io/hostname" and e.get("operator") == "NotIn":
            excluded.update(str(v) for v in e.get("values") or [])
    return set(BAD_HOSTS) <= excluded


def containers(spec: dict[str, Any]) -> list[dict[str, Any]]:
    """Init and regular containers of a pod spec."""
    return list(spec.get("initContainers") or []) + list(spec.get("containers") or [])


def shell_script(c: dict[str, Any]) -> str | None:
    """The inline script of a container that runs ``sh -c``/``bash -lc``, else None."""
    cmd = [str(x) for x in (c.get("command") or [])]
    args = [str(x) for x in (c.get("args") or [])]
    argv = cmd + args
    if not argv:
        return None
    exe = Path(argv[0]).name if argv[0] != "/usr/bin/env" else (argv[1] if len(argv) > 1 else "")
    if exe not in {"sh", "bash"}:
        return None
    for i, a in enumerate(argv[1:], start=1):
        if a.startswith("-") and "c" in a.lstrip("-") and not a.startswith("--"):
            return argv[i + 1] if i + 1 < len(argv) else ""
    return None


def has_errexit_pipefail(script: str) -> bool:
    """True when a script's ``set`` lines enable both errexit and pipefail."""
    errexit = pipefail = False
    for line in script.splitlines():
        toks = line.strip().split()
        if not toks or toks[0] != "set":
            continue
        for i, tok in enumerate(toks[1:], start=1):
            short = tok.startswith("-") and not tok.startswith("--")
            if short and "e" in tok[1:]:
                errexit = True
            if tok == "errexit" and toks[i - 1] == "-o":
                errexit = True
            if tok == "pipefail":
                pipefail = True
    return errexit and pipefail


def check_doc(doc: dict[str, Any], source: str, require_prefix: bool = True) -> list[Finding]:
    """Check one manifest document.

    Args:
        doc: Parsed YAML document.
        source: File name for messages.
        require_prefix: Require names to start with ``b500-``.

    Returns:
        Findings (errors and warnings).
    """
    found: list[Finding] = []
    meta = doc.get("metadata") or {}
    kind = doc.get("kind", "?")
    name = str(meta.get("name") or meta.get("generateName") or "")
    where = f"{source}:{kind}/{name}"

    def err(rule: str, msg: str) -> None:
        found.append(Finding("error", rule, where, msg))

    def warn(rule: str, msg: str) -> None:
        found.append(Finding("warn", rule, where, msg))

    if meta.get("namespace") != NAMESPACE:
        err("namespace", f"metadata.namespace is {meta.get('namespace')!r}, must be {NAMESPACE!r}")
    if not name:
        err("name", "no metadata.name")
    if len(name) > MAX_NAME:
        err("name", f"name is {len(name)} chars (> {MAX_NAME})")
    if require_prefix and not name.startswith(PREFIX):
        err("name", f"name must start with {PREFIX!r}")
    spec = doc.get("spec") or {}
    if kind == "Job" and spec.get("completionMode") == "Indexed":
        last = max(0, int(spec.get("completions") or 1) - 1)
        host = f"{name}-{last}"
        if len(host) > MAX_NAME:
            err("name", f"indexed pod hostname {host!r} is {len(host)} chars (> {MAX_NAME})")
    if kind == "Job" and "ttlSecondsAfterFinished" not in spec:
        warn("ttl", "Job has no ttlSecondsAfterFinished")

    for p in walk_keys(doc, "tolerations"):
        err("tolerations", f"tolerations are forbidden (found at {p})")
    for s in walk_strings(doc):
        for bad in PROTECTED:
            if bad in s:
                err("protected", f"references {bad!r}, owned by the concurrent Omni run")

    ps = pod_spec(doc)
    if ps is None:
        return found
    limits_all: dict[str, Any] = {}
    requests_all: dict[str, Any] = {}
    for c in containers(ps):
        res = c.get("resources") or {}
        lim, req = res.get("limits") or {}, res.get("requests") or {}
        limits_all.update(lim)
        requests_all.update(req)
        for key in ("nvidia.com/gpu", "nvidia.com/a100", "nvidia.com/h100", "cpu", "memory"):
            if key in lim or key in req:
                if str(lim.get(key)) != str(req.get(key)):
                    warn(
                        "resources",
                        f"container {c.get('name')}: {key} request {req.get(key)} "
                        f"!= limit {lim.get(key)}",
                    )
        script = shell_script(c)
        if script is not None and not has_errexit_pipefail(script):
            err("pipefail", f"container {c.get('name')}: shell script lacks `set -euo pipefail`")

    wants = {
        k
        for k in ("nvidia.com/gpu", "nvidia.com/a100", "nvidia.com/h100")
        if k in limits_all or k in requests_all
    }
    pcn = ps.get("priorityClassName")
    if pcn is not None:
        is_h100 = "nvidia.com/h100" in wants and pins_product(ps, H100_PRODUCT)
        if not is_h100:
            err("priorityClassName", f"priorityClassName {pcn!r} is only allowed on H100 pods")
        elif pcn != "opportunistic":
            err("priorityClassName", f"H100 priorityClassName must be 'opportunistic', got {pcn!r}")
    if "nvidia.com/a100" in wants and not pins_product(ps, A100_PRODUCT):
        err("a100", f"nvidia.com/a100 must pin nvidia.com/gpu.product={A100_PRODUCT}")
    if require_prefix and wants & {"nvidia.com/a100", "nvidia.com/h100"}:
        err("quota-lane", f"b500 pods must not request {sorted(wants - {'nvidia.com/gpu'})}")
    if "nvidia.com/gpu" in wants:
        if not excludes_bad_host(ps):
            err("bad-host", f"generic GPU pod does not exclude all of {list(BAD_HOSTS)}")
        pins = product_pins(ps)
        if pins is None:
            err(
                "gpu-product",
                "generic GPU pod must pin nvidia.com/gpu.product In RENDER_GPU_PRODUCTS",
            )
        elif not pins:
            err("gpu-product", "nvidia.com/gpu.product constraints admit no product")
        else:
            outside = [p for p in pins if p not in RENDER_GPU_PRODUCTS]
            if outside:
                err("gpu-product", f"products outside the render-card allow-list: {outside}")
    found.extend(check_blender_install(ps, where))
    return found


def check_blender_install(spec: dict[str, Any], where: str) -> list[Finding]:
    """Blender must come from the single PVC tarball, untarred to local disk per pod.

    Args:
        spec: Pod spec.
        where: Location prefix for messages.

    Returns:
        ``blender-install`` errors.
    """
    found: list[Finding] = []

    def err(msg: str) -> None:
        found.append(Finding("error", "blender-install", where, msg))

    for text in walk_strings(spec):
        if UNPACKED_PVC_BLENDER in text:
            err(
                f"references the unpacked PVC Blender dir {UNPACKED_PVC_BLENDER}*; "
                "untar the staged tarball instead"
            )
            break
    for text in walk_strings(spec):
        code = [ln for ln in text.splitlines() if not ln.lstrip().startswith("#")]
        if any("download.blender.org" in ln for ln in code):
            err("downloads Blender per pod; stage it once with scripts/bench500/stage_blender.sh")
            break
    for c in containers(spec):
        script = shell_script(c) or ""
        if BLENDER_ON_PVC_RE.search(script):
            err(f"container {c.get('name')}: BLENDER points into /outputs; run it from local disk")
        if not RUNS_BLENDER_RE.search(script):
            continue
        env = {e.get("name"): e.get("value") for e in c.get("env") or []}
        tar = str(env.get(BLENDER_TAR_ENV) or "")
        if not tar.startswith(BLENDER_TOOLS) or ".tar" not in Path(tar).name:
            err(
                f"container {c.get('name')}: runs Blender but {BLENDER_TAR_ENV} is {tar!r}, "
                f"not a tarball under {BLENDER_TOOLS}"
            )
        extracts = any(
            TAR_EXTRACT_RE.search(line) and BLENDER_TAR_ENV in line for line in script.splitlines()
        )
        if not extracts:
            err(f"container {c.get('name')}: runs Blender without `tar -x` of ${BLENDER_TAR_ENV}")
    return found


def check_files(paths: list[Path], require_prefix: bool = True) -> list[Finding]:
    """Check every YAML document in the given files."""
    found: list[Finding] = []
    for path in paths:
        try:
            docs = [d for d in yaml.safe_load_all(path.read_text()) if d]
        except yaml.YAMLError as exc:
            found.append(Finding("error", "yaml", str(path), f"unparsable: {exc}"))
            continue
        if not docs:
            found.append(Finding("error", "yaml", str(path), "no documents"))
        for doc in docs:
            found.extend(check_doc(doc, str(path), require_prefix))
    return found


def main(argv: list[str] | None = None) -> int:
    """CLI entry point; returns 1 when any error is found."""
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("paths", nargs="+", type=Path)
    ap.add_argument("--no-require-prefix", action="store_true")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    found = check_files(args.paths, require_prefix=not args.no_require_prefix)
    for f in found:
        logger.info("%s", f)
    errors = sum(f.level == "error" for f in found)
    logger.info(
        "%d file(s): %d error(s), %d warning(s)", len(args.paths), errors, len(found) - errors
    )
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
