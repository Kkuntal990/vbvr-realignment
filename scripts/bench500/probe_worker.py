#!/usr/bin/env python3
"""GPU probe worker: serve Blender probe requests from a queue on the PVC.

Queue protocol (all under ``--root``, default ``/outputs/bench500-blender``):

* ``probe-queue/<id>.json`` -- a request (schema ``bench500-probe-request/v1``) written
  atomically by ``probe_client.py``. Dotfiles are in-flight writes and are ignored.
* ``probe-claimed/<worker>/<id>.json`` -- a worker claims a request with ``os.rename`` from the
  queue; the rename is atomic on CephFS, so exactly one worker wins. ``.heartbeat`` in the same
  directory is touched every ``--heartbeat-s`` while the worker lives.
* ``probe-results/<id>/`` -- what the engine wrote (``probe_*.png``, ``render.json``, ...), plus
  ``plan.json`` (the effective plan), ``engine.log``, ``request.json`` and, written LAST and
  atomically, ``done.json`` (schema ``bench500-probe-done/v1``). Clients wait for ``done.json``.

A request names the source snapshot to run (``/outputs/bench500-blender/src-snapshots/<tag>`` or
the production ``/outputs/think-gen-src-blender500``), so concurrent agents never race on staged
code. Claims left behind by a worker whose heartbeat is older than ``--stale-claim-s`` are put
back on the queue (at most ``--max-attempts`` times, then failed with ``status: abandoned``).

The worker exits 0 after ``--idle-exit-min`` minutes without work, which ends a work-queue Job.

Example:
    python probe_worker.py --root /outputs/bench500-blender --idle-exit-min 30
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

PVC_ROOT = "/outputs/bench500-blender"
PROD_SRC = "/outputs/think-gen-src-blender500"
BLENDER = "/outputs/tools/blender-4.3.2-linux-x64/blender"
ASSETS = "/outputs/theme-real-v3-workspace/assets/theme-real-v3"
ENGINE_REL = "scripts/bench500/blender_engine.py"
REQUEST_SCHEMA = "bench500-probe-request/v1"
DONE_SCHEMA = "bench500-probe-done/v1"
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$")
TAIL_LINES = 60


def queue_dirs(root: Path) -> dict[str, Path]:
    """The three queue directories under ``root``."""
    return {
        "queue": root / "probe-queue",
        "claimed": root / "probe-claimed",
        "results": root / "probe-results",
    }


def write_json_atomic(path: Path, data: dict[str, Any]) -> None:
    """Write JSON to a dotfile then rename it into place."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".{path.name}.{os.getpid()}.tmp"
    tmp.write_text(json.dumps(data, indent=1, default=str))
    os.replace(tmp, path)


def list_queue(queue: Path) -> list[Path]:
    """Pending requests, oldest first (by mtime, then name)."""
    items = []
    for p in queue.glob("*.json"):
        if p.name.startswith("."):
            continue
        try:
            items.append((p.stat().st_mtime, p.name, p))
        except FileNotFoundError:  # claimed by another worker meanwhile
            continue
    return [p for _, _, p in sorted(items)]


def claim(request: Path, claimed_dir: Path) -> Path | None:
    """Claim a request by atomic rename; None when another worker got there first."""
    claimed_dir.mkdir(parents=True, exist_ok=True)
    target = claimed_dir / request.name
    try:
        os.rename(request, target)
    except (FileNotFoundError, PermissionError):
        return None
    return target


def touch(path: Path) -> None:
    """Create or bump a heartbeat file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a"):
        pass
    os.utime(path, None)


def return_claim(req: Path, dirs: dict[str, Path], max_attempts: int, why: str) -> str:
    """Put one orphaned claim back on the queue, or fail it after ``max_attempts``.

    Args:
        req: The claimed request file.
        dirs: Queue directories.
        max_attempts: Claims already attempted this many times are failed, not requeued.
        why: Human-readable reason recorded when the request is abandoned.

    Returns:
        The request id.
    """
    rid = req.stem
    try:
        data = json.loads(req.read_text())
    except (OSError, json.JSONDecodeError):
        data = {"id": rid}
    attempts = int(data.get("attempts", 0)) + 1
    if attempts >= max_attempts:
        res = dirs["results"] / rid
        write_json_atomic(res / "request.json", data)
        write_json_atomic(
            res / "done.json",
            {
                "schema": DONE_SCHEMA,
                "id": rid,
                "status": "abandoned",
                "error": f"{why}; attempt {attempts} of {max_attempts}",
                "finished": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            },
        )
    else:
        data["attempts"] = attempts
        write_json_atomic(dirs["queue"] / f"{rid}.json", data)
    req.unlink(missing_ok=True)
    return rid


def requeue_stale_claims(
    dirs: dict[str, Path], me: str, stale_s: float, max_attempts: int
) -> list[str]:
    """Return claims of dead workers to the queue (or fail them after too many attempts).

    Args:
        dirs: Queue directories.
        me: This worker's id (its own directory is never treated as stale).
        stale_s: Heartbeat age beyond which a worker is considered dead.
        max_attempts: Claims already attempted this many times are failed, not requeued.

    Returns:
        Ids that were requeued or abandoned.
    """
    moved: list[str] = []
    if not dirs["claimed"].is_dir():
        return moved
    now = time.time()
    for wdir in dirs["claimed"].iterdir():
        if not wdir.is_dir() or wdir.name == me:
            continue
        try:
            age = now - (wdir / ".heartbeat").stat().st_mtime
        except FileNotFoundError:
            try:
                age = now - wdir.stat().st_mtime
            except FileNotFoundError:
                continue
        if age < stale_s:
            continue
        for req in wdir.glob("*.json"):
            if not req.name.startswith("."):
                why = f"worker {wdir.name} stopped heartbeating while holding it"
                moved.append(return_claim(req, dirs, max_attempts, why))
        for stale_plan in wdir.glob("*.plan"):
            stale_plan.unlink(missing_ok=True)
        try:
            (wdir / ".heartbeat").unlink(missing_ok=True)
            wdir.rmdir()
        except OSError:
            pass
    return moved


def validate_request(data: dict[str, Any], rid: str, allowed_snapshot_roots: list[str]) -> str:
    """Return an error message for an invalid request, or ``""`` when it is valid."""
    if data.get("schema") != REQUEST_SCHEMA:
        return f"schema {data.get('schema')!r} != {REQUEST_SCHEMA}"
    if data.get("id") != rid or not ID_RE.match(rid):
        return f"bad id {data.get('id')!r} for file {rid!r}"
    if bool(data.get("plan")) == bool(data.get("plan_inline")):
        return "exactly one of plan / plan_inline is required"
    snap = str(data.get("snapshot") or "")
    norm = os.path.normpath(snap)
    if not any(norm == r or norm.startswith(r.rstrip("/") + "/") for r in allowed_snapshot_roots):
        return f"snapshot {snap!r} is not under {allowed_snapshot_roots}"
    if not (Path(norm) / ENGINE_REL).exists():
        return f"snapshot {snap!r} has no {ENGINE_REL}"
    if data.get("plan") and not Path(data["plan"]).exists():
        return f"plan {data['plan']!r} does not exist"
    if data.get("state") and not Path(data["state"]).exists():
        return f"state {data['state']!r} does not exist"
    return ""


def effective_plan(data: dict[str, Any], path: Path) -> Path:
    """Write the plan the engine will run (inline or referenced, with the state override)."""
    if data.get("plan_inline"):
        plan = data["plan_inline"]
    else:
        plan = json.loads(Path(data["plan"]).read_text())
    if data.get("state"):
        plan["state"] = data["state"]
    write_json_atomic(path, plan)
    return path


def read_tail(path: Path, n: int = TAIL_LINES, max_bytes: int = 65536) -> str:
    """Last ``n`` lines of a log file."""
    try:
        with open(path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            fh.seek(max(0, fh.tell() - max_bytes))
            text = fh.read().decode("utf-8", errors="replace")
    except OSError:
        return ""
    return "\n".join(text.splitlines()[-n:])


def gpu_name() -> str:
    """First GPU name from nvidia-smi, or ``""``."""
    try:
        res = subprocess.run(
            ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return res.stdout.strip().splitlines()[0] if res.returncode == 0 and res.stdout.strip() else ""


class Heartbeat:
    """Background thread that touches the worker's heartbeat file."""

    def __init__(self, path: Path, every_s: float) -> None:
        """Start beating ``path`` every ``every_s`` seconds."""
        self.path = path
        self.every_s = every_s
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        touch(path)
        self._thread.start()

    def _run(self) -> None:
        while not self._stop.wait(self.every_s):
            try:
                touch(self.path)
            except OSError as exc:
                logger.warning("heartbeat failed: %s", exc)

    def stop(self) -> None:
        """Stop the thread."""
        self._stop.set()
        self._thread.join(timeout=5)


def process(
    claimed: Path, dirs: dict[str, Path], args: argparse.Namespace, worker: str, gpu: str
) -> dict[str, Any]:
    """Run one claimed request and write its results directory.

    Args:
        claimed: The claimed request file.
        dirs: Queue directories.
        args: Worker CLI arguments.
        worker: Worker id.
        gpu: GPU name for the record.

    Returns:
        The ``done.json`` document.
    """
    rid = claimed.stem
    res = dirs["results"] / rid
    started = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    t0 = time.monotonic()
    done: dict[str, Any] = {
        "schema": DONE_SCHEMA,
        "id": rid,
        "worker": worker,
        "node": os.environ.get("NODE_NAME"),
        "gpu": gpu,
        "started": started,
    }
    try:
        data = json.loads(claimed.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        data = {}
        err = f"unreadable request: {exc}"
    else:
        err = validate_request(data, rid, args.allowed_snapshot_root)
    if not err and (res / "done.json").exists():
        err = "duplicate id: probe-results/<id>/done.json already exists"
        res = dirs["results"] / f"{rid}.dup-{int(time.time())}"
    if err:
        done.update(status="invalid", error=err, seconds=0.0)
    else:
        # The engine owns probe-results/<id>/ while it runs (an --overwrite may wipe it), so the
        # plan lives next to the claim and the log in local scratch until the engine exits.
        plan = effective_plan(data, claimed.parent / f"{rid}.plan")
        scratch = Path(tempfile.mkdtemp(prefix=f"b500-probe-{rid}-"))
        res.mkdir(parents=True, exist_ok=True)
        snapshot = os.path.normpath(data["snapshot"])
        cmd = [
            args.blender,
            "-b",
            "--python-exit-code",
            "1",
            "--python",
            f"{snapshot}/{ENGINE_REL}",
            "--",
            "--plan",
            str(plan),
            "--out",
            str(res),
            "--assets-root",
            data.get("assets_root") or args.assets_root,
            "--device",
            data.get("device") or args.device,
        ]
        if args.threads > 0:
            cmd[1:1] = ["-t", str(args.threads)]
        if data.get("probe", True):
            cmd.append("--probe")
        if data.get("samples"):
            cmd += ["--samples", str(int(data["samples"]))]
        cmd.append("--overwrite")
        cmd += [str(a) for a in data.get("extra_args", [])]
        timeout = float(data.get("timeout_s") or args.request_timeout_s)
        log_path = scratch / "engine.log"
        env = dict(os.environ, PYTHONUNBUFFERED="1", B500_SRC=snapshot, B500_ROOT=str(args.root))
        timed_out = False
        with open(log_path, "w") as log:
            log.write(f"$ {' '.join(cmd)}\n")
            log.flush()
            try:
                proc = subprocess.Popen(
                    cmd, stdout=log, stderr=subprocess.STDOUT, env=env, start_new_session=True
                )
                try:
                    rc: int | None = proc.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    timed_out = True
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
                    rc = None
            except OSError as exc:
                log.write(f"failed to start: {exc}\n")
                rc = None
        res.mkdir(parents=True, exist_ok=True)
        outputs = sorted(p.name for p in res.iterdir() if not p.name.startswith("."))
        shutil.copyfile(log_path, res / "engine.log")
        shutil.copyfile(plan, res / "plan.json")
        plan.unlink(missing_ok=True)
        shutil.rmtree(scratch, ignore_errors=True)
        render = {}
        try:
            render = json.loads((res / "render.json").read_text())
        except (OSError, json.JSONDecodeError):
            pass
        status = "timeout" if timed_out else ("ok" if rc == 0 else "failed")
        done.update(
            status=status,
            rc=rc,
            cmd=cmd,
            snapshot=snapshot,
            plan=str(res / "plan.json"),
            render_status=render.get("status"),
            outputs=outputs,
            stderr_tail=read_tail(res / "engine.log"),
        )
    res.mkdir(parents=True, exist_ok=True)
    write_json_atomic(res / "request.json", data or {"id": rid})
    done["seconds"] = round(time.monotonic() - t0, 2)
    done["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    write_json_atomic(res / "done.json", done)
    claimed.unlink(missing_ok=True)
    return done


def serve(args: argparse.Namespace) -> int:
    """Main loop: claim, render, repeat; exit after the idle limit."""
    root = Path(args.root)
    dirs = queue_dirs(root)
    for d in dirs.values():
        d.mkdir(parents=True, exist_ok=True)
    worker = args.worker_id or socket.gethostname()
    my_claims = dirs["claimed"] / worker
    my_claims.mkdir(parents=True, exist_ok=True)
    for stale_plan in my_claims.glob("*.plan"):
        stale_plan.unlink(missing_ok=True)
    for leftover in my_claims.glob("*.json"):  # a restarted container keeps its hostname
        why = f"worker {worker} restarted while holding it"
        logger.info(
            "returning own leftover claim %s", return_claim(leftover, dirs, args.max_attempts, why)
        )
    beat = Heartbeat(my_claims / ".heartbeat", args.heartbeat_s)
    gpu = "" if args.no_gpu_check else gpu_name()
    logger.info("worker %s up (gpu=%r), root %s", worker, gpu, root)
    if not gpu and not args.no_gpu_check:
        logger.error("no GPU visible; exiting so the pod is rescheduled")
        beat.stop()
        return 4
    last_work = time.monotonic()
    served = 0
    try:
        while True:
            moved = requeue_stale_claims(dirs, worker, args.stale_claim_s, args.max_attempts)
            if moved:
                logger.info("requeued/abandoned stale claims: %s", moved)
            got = None
            for req in list_queue(dirs["queue"]):
                got = claim(req, my_claims)
                if got:
                    break
            if got is None:
                idle = time.monotonic() - last_work
                if idle >= args.idle_exit_min * 60:
                    logger.info("idle %.0f min, served %d; exiting", idle / 60, served)
                    return 0
                if args.once:
                    return 0
                time.sleep(args.poll_s)
                continue
            logger.info("claimed %s", got.stem)
            done = process(got, dirs, args, worker, gpu)
            served += 1
            logger.info("%s -> %s in %.1fs", got.stem, done.get("status"), done.get("seconds", 0))
            last_work = time.monotonic()
    finally:
        beat.stop()
        try:
            (my_claims / ".heartbeat").unlink(missing_ok=True)
            my_claims.rmdir()
        except OSError:
            pass


def build_parser() -> argparse.ArgumentParser:
    """CLI definition."""
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--root", default=PVC_ROOT)
    ap.add_argument("--worker-id", default=None, help="default: hostname (the pod name)")
    ap.add_argument("--blender", default=os.environ.get("B500_BLENDER", BLENDER))
    ap.add_argument("--assets-root", default=ASSETS)
    ap.add_argument("--device", choices=("optix", "cuda", "cpu"), default="optix")
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument(
        "--allowed-snapshot-root",
        action="append",
        default=None,
        help=f"repeatable; default {PVC_ROOT}/src-snapshots and {PROD_SRC}",
    )
    ap.add_argument("--idle-exit-min", type=float, default=30.0)
    ap.add_argument("--poll-s", type=float, default=10.0)
    ap.add_argument("--heartbeat-s", type=float, default=60.0)
    ap.add_argument("--stale-claim-s", type=float, default=900.0)
    ap.add_argument("--max-attempts", type=int, default=3)
    ap.add_argument("--request-timeout-s", type=float, default=1800.0)
    ap.add_argument("--once", action="store_true", help="drain the queue once and exit (tests)")
    ap.add_argument("--no-gpu-check", action="store_true")
    return ap


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    args = build_parser().parse_args(argv)
    if not args.allowed_snapshot_root:
        args.allowed_snapshot_root = [f"{args.root}/src-snapshots", PROD_SRC]
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    return serve(args)


if __name__ == "__main__":
    sys.exit(main())
