#!/usr/bin/env python3
"""Client for the bench500 GPU probe queue on the PVC (see ``probe_worker.py``).

Runs on a workstation with ``kubectl`` access; every PVC read/write goes through the
``think-gen-mon`` pod with ``kubectl exec -i``.

Subcommands:

* ``submit`` -- write ``probe-queue/<id>.json`` atomically (dotfile then rename). ``--plan`` is
  inlined when it is a local file, referenced when it is a ``/outputs/...`` path.
* ``wait`` -- poll ``probe-results/<id>/done.json`` until it appears or the timeout passes.
* ``fetch`` -- copy ``probe-results/<id>/`` back to a local directory.
* ``run`` -- submit, wait and fetch; exit 0 only when the probe rendered (``status: ok``).
* ``status`` -- queue / claimed / results counts and the b500 probe worker pods.

Example:
    .venv/bin/python scripts/bench500/probe_client.py run \
        --plan outputs/bench500-blender/plans/O-27/00000/0.json \
        --state /outputs/bench500-blender/state/O-27/00000/state.json \
        --snapshot-tag engine-v3 --samples 16 --timeout 1800
"""

from __future__ import annotations

import argparse
import io
import json
import logging
import secrets
import shlex
import subprocess
import sys
import tarfile
import time
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

REPO = Path(__file__).resolve().parents[2]
NAMESPACE = "svcl-self-improve"
MON_POD = "think-gen-mon"
PVC_ROOT = "/outputs/bench500-blender"
PROD_SRC = "/outputs/think-gen-src-blender500"
REQUEST_SCHEMA = "bench500-probe-request/v1"
EXIT_TIMEOUT = 124


def kexec(
    script: str, stdin: bytes | None = None, pod: str = MON_POD, timeout: float = 300
) -> subprocess.CompletedProcess:
    """Run a shell script in the monitor pod, piping ``stdin`` with ``kubectl exec -i``.

    Args:
        script: POSIX sh script.
        stdin: Bytes to pipe in, or None.
        pod: Pod to exec into.
        timeout: Seconds before giving up.

    Returns:
        The completed process with bytes stdout/stderr.
    """
    cmd = ["kubectl", "exec", "-i", pod, "-n", NAMESPACE, "--", "sh", "-c", script]
    return subprocess.run(
        cmd, input=stdin if stdin is not None else b"", capture_output=True, timeout=timeout
    )


def make_id(plan: dict[str, Any] | None) -> str:
    """A unique, filesystem-safe request id, prefixed with family/sample/domain when known."""
    stamp = time.strftime("%Y%m%dT%H%M%S")
    parts = []
    if plan:
        for key, fmt in (("family", "{}"), ("sample", "{}"), ("domain_index", "d{}")):
            if plan.get(key) is not None:
                parts.append(fmt.format(plan[key]))
    prefix = "-".join(parts) if parts else "probe"
    safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in prefix)
    return f"{safe}-{stamp}-{secrets.token_hex(3)}"


def build_request(
    plan: str,
    state: str | None,
    snapshot: str,
    probe: bool = True,
    samples: int | None = None,
    device: str | None = None,
    timeout_s: float | None = None,
    extra_args: list[str] | None = None,
    rid: str | None = None,
) -> dict[str, Any]:
    """Build a ``bench500-probe-request/v1`` document.

    Args:
        plan: A local plan file (inlined) or a cluster ``/outputs/...`` plan path (referenced).
        state: Cluster path of the state.json to use, overriding the plan's ``state``; or None.
        snapshot: Cluster path of the staged source snapshot the worker must run.
        probe: Render only the probe frames (engine ``--probe``).
        samples: Cycles samples override.
        device: ``optix``/``cuda``/``cpu``; None uses the worker default.
        timeout_s: Per-request render timeout; None uses the worker default.
        extra_args: Extra engine arguments.
        rid: Explicit request id; generated when None.

    Returns:
        The request document.

    Raises:
        ValueError: When the plan is neither a local file nor a cluster path.
    """
    local = Path(plan)
    plan_inline: dict[str, Any] | None = None
    plan_ref: str | None = None
    if local.is_file():
        plan_inline = json.loads(local.read_text())
    elif plan.startswith("/outputs/"):
        plan_ref = plan
    else:
        raise ValueError(f"plan {plan!r} is neither a local file nor a /outputs/ path")
    if state is not None and not state.startswith("/outputs/"):
        raise ValueError(f"state must be a cluster /outputs/ path, got {state!r}")
    if not snapshot.startswith("/outputs/"):
        raise ValueError(f"snapshot must be a cluster /outputs/ path, got {snapshot!r}")
    return {
        "schema": REQUEST_SCHEMA,
        "id": rid or make_id(plan_inline),
        "submitted": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "plan": plan_ref,
        "plan_inline": plan_inline,
        "state": state,
        "snapshot": snapshot.rstrip("/"),
        "probe": probe,
        "samples": samples,
        "device": device,
        "timeout_s": timeout_s,
        "extra_args": list(extra_args or []),
        "attempts": 0,
    }


def submit(req: dict[str, Any], root: str = PVC_ROOT) -> str:
    """Write a request into the queue atomically; refuses an id that already exists."""
    rid = req["id"]
    q = shlex.quote
    queue, results = f"{root}/probe-queue", f"{root}/probe-results"
    script = (
        "set -eu; "
        f"mkdir -p {q(queue)} {q(results)}; "
        f"if [ -e {q(results + '/' + rid)} ] || [ -e {q(queue + '/' + rid + '.json')} ]; "
        "then echo 'id exists' >&2; exit 17; fi; "
        f"cat > {q(queue + '/.' + rid + '.json.tmp')}; "
        f"mv {q(queue + '/.' + rid + '.json.tmp')} {q(queue + '/' + rid + '.json')}"
    )
    res = kexec(script, json.dumps(req, indent=1).encode())
    if res.returncode != 0:
        raise RuntimeError(
            f"submit {rid} failed rc={res.returncode}: {res.stderr.decode().strip()}"
        )
    return rid


def read_done(rid: str, root: str = PVC_ROOT) -> dict[str, Any] | None:
    """done.json of a request, or None when it has not finished."""
    res = kexec(
        f"cat {shlex.quote(f'{root}/probe-results/{rid}/done.json')} 2>/dev/null || true",
        timeout=120,
    )
    text = res.stdout.decode().strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:  # never partial (atomic rename), but be safe
        return None


def where(rid: str, root: str = PVC_ROOT) -> str:
    """Where a request currently is: queued, claimed by <worker>, done or unknown."""
    q = shlex.quote
    script = (
        f"if [ -e {q(f'{root}/probe-results/{rid}/done.json')} ]; then echo done; "
        f"elif [ -e {q(f'{root}/probe-queue/{rid}.json')} ]; then echo queued; "
        f"else c=$(ls -d {q(root)}/probe-claimed/*/{q(rid + '.json')} 2>/dev/null | head -1); "
        'if [ -n "$c" ]; then echo "claimed by $(basename $(dirname $c))"; '
        "else echo unknown; fi; fi"
    )
    return kexec(script, timeout=120).stdout.decode().strip() or "unknown"


def wait(rid: str, timeout: float, poll: float, root: str = PVC_ROOT) -> dict[str, Any] | None:
    """Poll until done.json appears; returns it, or None on timeout."""
    t0 = time.monotonic()
    last = ""
    while True:
        done = read_done(rid, root)
        if done is not None:
            return done
        state = where(rid, root)
        if state != last:
            logger.info("%s: %s (%.0fs)", rid, state, time.monotonic() - t0)
            last = state
        if time.monotonic() - t0 >= timeout:
            return None
        time.sleep(poll)


def extract_results(tar_bytes: bytes, rid: str, out: Path) -> list[Path]:
    """Extract a ``<rid>/...`` tar stream so its contents land directly in ``out``.

    Args:
        tar_bytes: Uncompressed tar holding one top-level ``<rid>`` directory.
        rid: Request id (the top-level directory name).
        out: Local destination directory (created).

    Returns:
        Local files written.

    Raises:
        RuntimeError: On a member outside ``<rid>/`` or a path escaping ``out``.
    """
    out.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:") as tar:
        for m in tar.getmembers():
            parts = Path(m.name).parts
            if not parts or parts[0] != rid or ".." in parts or m.name.startswith("/"):
                raise RuntimeError(f"unsafe tar member {m.name!r}")
            if not m.isfile():
                continue
            dest = out.joinpath(*parts[1:])
            dest.parent.mkdir(parents=True, exist_ok=True)
            src = tar.extractfile(m)
            if src is not None:
                dest.write_bytes(src.read())
                written.append(dest)
    return sorted(written)


def fetch(rid: str, out: Path, root: str = PVC_ROOT) -> list[Path]:
    """Copy ``probe-results/<id>/`` into ``out`` and return the local files."""
    q = shlex.quote
    res = kexec(f"tar -c -C {q(root + '/probe-results')} {q(rid)}", timeout=900)
    if res.returncode != 0:
        raise RuntimeError(f"fetch {rid} failed rc={res.returncode}: {res.stderr.decode().strip()}")
    return extract_results(res.stdout, rid, out)


def status(root: str = PVC_ROOT) -> str:
    """Human-readable queue status plus the probe worker pods."""
    q = shlex.quote
    script = (
        f"cd {q(root)} 2>/dev/null || {{ echo 'no queue yet'; exit 0; }}; "
        "echo queued: $(ls probe-queue/*.json 2>/dev/null | wc -l); "
        'for w in probe-claimed/*/; do [ -d "$w" ] && echo "claimed $(basename $w): '
        '$(ls $w*.json 2>/dev/null | wc -l)"; done; '
        "echo results: $(ls -d probe-results/*/ 2>/dev/null | wc -l)"
    )
    text = kexec(script, timeout=120).stdout.decode()
    pods = subprocess.run(
        ["kubectl", "get", "pods", "-n", NAMESPACE, "-l", "b500-role=probe-worker", "-o", "wide"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    return text + (pods.stdout or pods.stderr)


def snapshot_path(args: argparse.Namespace) -> str:
    """Resolve ``--snapshot`` / ``--snapshot-tag`` into a cluster path."""
    if args.snapshot:
        return args.snapshot
    if args.snapshot_tag:
        return f"{args.root}/src-snapshots/{args.snapshot_tag}"
    return PROD_SRC


def add_submit_args(p: argparse.ArgumentParser) -> None:
    """Arguments shared by ``submit`` and ``run``."""
    p.add_argument("--plan", required=True, help="local plan file (inlined) or /outputs/ plan path")
    p.add_argument("--state", default=None, help="cluster state.json path overriding the plan's")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--snapshot", default=None, help="cluster source snapshot dir")
    g.add_argument("--snapshot-tag", default=None, help=f"{PVC_ROOT}/src-snapshots/<tag>")
    p.add_argument("--full", action="store_true", help="full render instead of --probe")
    p.add_argument("--samples", type=int, default=None)
    p.add_argument("--device", choices=("optix", "cuda", "cpu"), default=None)
    p.add_argument("--render-timeout", type=float, default=None, help="worker-side timeout (s)")
    p.add_argument("--extra-arg", action="append", default=[])
    p.add_argument("--id", default=None)


def request_from(args: argparse.Namespace) -> dict[str, Any]:
    """Build a request from parsed ``submit``/``run`` arguments."""
    return build_request(
        plan=args.plan,
        state=args.state,
        snapshot=snapshot_path(args),
        probe=not args.full,
        samples=args.samples,
        device=args.device,
        timeout_s=args.render_timeout,
        extra_args=args.extra_arg,
        rid=args.id,
    )


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--root", default=PVC_ROOT)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_submit = sub.add_parser("submit")
    add_submit_args(p_submit)
    p_wait = sub.add_parser("wait")
    p_wait.add_argument("--id", required=True)
    p_wait.add_argument("--timeout", type=float, default=1800)
    p_wait.add_argument("--poll", type=float, default=15)
    p_fetch = sub.add_parser("fetch")
    p_fetch.add_argument("--id", required=True)
    p_fetch.add_argument("--out", type=Path, default=None)
    p_run = sub.add_parser("run")
    add_submit_args(p_run)
    p_run.add_argument("--timeout", type=float, default=1800)
    p_run.add_argument("--poll", type=float, default=15)
    p_run.add_argument("--out", type=Path, default=None)
    sub.add_parser("status")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    local_results = REPO / "outputs/bench500-blender/probe-results"

    if args.cmd == "status":
        print(status(args.root))
        return 0
    if args.cmd in ("submit", "run"):
        req = request_from(args)
        rid = submit(req, args.root)
        print(rid, flush=True)
        if args.cmd == "submit":
            return 0
    else:
        rid = args.id
    if args.cmd in ("wait", "run"):
        done = wait(rid, args.timeout, args.poll, args.root)
        if done is None:
            logger.error(
                "%s: no done.json after %.0fs (%s)", rid, args.timeout, where(rid, args.root)
            )
            return EXIT_TIMEOUT
        logger.info("%s: %s in %ss", rid, done.get("status"), done.get("seconds"))
        if done.get("status") != "ok":
            sys.stderr.write((done.get("error") or done.get("stderr_tail") or "") + "\n")
        if args.cmd == "wait":
            print(json.dumps(done, indent=1))
            return 0 if done.get("status") == "ok" else 1
    out = args.out or local_results / rid
    files = fetch(rid, out, args.root)
    logger.info("fetched %d files into %s", len(files), out)
    if args.cmd == "fetch":
        return 0
    return 0 if done.get("status") == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
