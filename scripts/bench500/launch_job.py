#!/usr/bin/env python3
"""Render a bench500 Job manifest with parameters, policy-check it, and apply it.

Manifests under ``k8s/bench500/`` are valid as written (their defaults are the parameters);
this tool changes ``completions``/``parallelism``/name/env without hand-editing YAML and keeps
``B500_NUM_SHARDS`` equal to ``completions`` so ``run_shard.py`` can refuse a mismatch with
``units.json``. Every rendered manifest goes through ``check_manifests.py`` and
``kubectl apply --dry-run=client`` before a real apply.

Examples:
    .venv/bin/python scripts/bench500/launch_job.py k8s/bench500/job-b500-render.yaml \
        --completions 60 --parallelism 40            # dry run: prints YAML + checks
    .venv/bin/python scripts/bench500/launch_job.py k8s/bench500/job-b500-probe.yaml \
        --parallelism 4 --env B500_WORKER_SRC=/outputs/bench500-blender/src-snapshots/t1 --apply
"""

from __future__ import annotations

import argparse
import copy
import logging
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_manifests  # noqa: E402

logger = logging.getLogger(__name__)

NAMESPACE = "svcl-self-improve"


def render(
    doc: dict[str, Any],
    name: str | None = None,
    completions: int | None = None,
    parallelism: int | None = None,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Apply parameters to a Job document (the input is not modified).

    Args:
        doc: Parsed Job manifest.
        name: New ``metadata.name``, or None.
        completions: New ``spec.completions`` (Indexed Jobs), or None.
        parallelism: New ``spec.parallelism``, or None.
        env: Container env overrides (added when absent).

    Returns:
        The rendered document.

    Raises:
        ValueError: On a non-Job document, or completions on a non-Indexed Job.
    """
    out = copy.deepcopy(doc)
    if out.get("kind") != "Job":
        raise ValueError(f"expected a Job, got {out.get('kind')!r}")
    spec = out["spec"]
    if name:
        out["metadata"]["name"] = name
    if completions is not None:
        if spec.get("completionMode") != "Indexed":
            raise ValueError("--completions only applies to Indexed Jobs")
        spec["completions"] = completions
    if parallelism is not None:
        spec["parallelism"] = parallelism
    overrides = dict(env or {})
    if spec.get("completionMode") == "Indexed":
        overrides.setdefault("B500_NUM_SHARDS", str(spec["completions"]))
    for c in spec["template"]["spec"].get("containers", []):
        c_env = c.setdefault("env", [])
        for key, value in overrides.items():
            if key == "B500_NUM_SHARDS" and not any(e.get("name") == key for e in c_env):
                continue  # only keep an existing shard-count variable in sync
            for e in c_env:
                if e.get("name") == key:
                    e.pop("valueFrom", None)
                    e["value"] = value
                    break
            else:
                c_env.append({"name": key, "value": value})
    if spec.get("completionMode") == "Indexed" and spec.get("parallelism", 1) > spec["completions"]:
        spec["parallelism"] = spec["completions"]
    return out


class _BlockDumper(yaml.SafeDumper):
    """SafeDumper that writes multi-line strings (container scripts) as literal blocks."""


def _str_presenter(dumper: yaml.SafeDumper, data: str) -> yaml.ScalarNode:
    style = "|" if "\n" in data else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", data, style=style)


_BlockDumper.add_representer(str, _str_presenter)


def dump(doc: dict[str, Any]) -> str:
    """YAML text with container scripts kept readable as literal blocks."""
    return yaml.dump(doc, Dumper=_BlockDumper, sort_keys=False, width=1000)


def parse_env(pairs: list[str]) -> dict[str, str]:
    """``KEY=VALUE`` strings to a dict."""
    out: dict[str, str] = {}
    for pair in pairs:
        key, sep, value = pair.partition("=")
        if not sep or not key:
            raise SystemExit(f"--env expects KEY=VALUE, got {pair!r}")
        out[key] = value
    return out


def kubectl_apply(text: str, dry_run: bool) -> int:
    """Pipe a manifest to ``kubectl apply`` (client dry run when asked)."""
    cmd = ["kubectl", "apply", "-n", NAMESPACE, "-f", "-"]
    if dry_run:
        cmd.append("--dry-run=client")
    res = subprocess.run(cmd, input=text, text=True, capture_output=True)
    sys.stdout.write(res.stdout)
    sys.stderr.write(res.stderr)
    return res.returncode


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("manifest", type=Path)
    ap.add_argument("--name", default=None)
    ap.add_argument("--completions", type=int, default=None)
    ap.add_argument("--parallelism", type=int, default=None)
    ap.add_argument("--env", action="append", default=[], help="KEY=VALUE (repeatable)")
    ap.add_argument("--apply", action="store_true", help="really apply (default: dry run)")
    ap.add_argument("--print", action="store_true", help="print the rendered YAML")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    doc = yaml.safe_load(args.manifest.read_text())
    out = render(doc, args.name, args.completions, args.parallelism, parse_env(args.env))
    text = dump(out)
    if args.print or not args.apply:
        sys.stdout.write(text)
    findings = check_manifests.check_doc(out, str(args.manifest))
    for f in findings:
        logger.info("%s", f)
    if any(f.level == "error" for f in findings):
        logger.error("policy check failed; not applying")
        return 1
    rc = kubectl_apply(text, dry_run=True)
    if rc != 0 or not args.apply:
        return rc
    return kubectl_apply(text, dry_run=False)


if __name__ == "__main__":
    sys.exit(main())
