#!/usr/bin/env python3
"""Queue + Nautilus-policy monitor for the 14-checkpoint A100 campaign.

Run root: natural-ckpt-campaign-a100-20261126.

Runs locally (``setsid nohup ./controller.py run > controller.out 2>&1 < /dev/null &``) and touches
ONLY Jobs/pods labelled ``app=natural-ckpt-campaign-a100-20261126``, deleting them by exact name.

Work unit = (checkpoint configuration, shard). Units are submitted in ``queue.json`` order while
fewer than ``max_a100`` campaign A100 pods exist (Pending pods count against the namespace quota).
Each architecture starts with a CANARY (its first unit alone); the rest of that architecture is
released only after the canary has loaded within the load budget, finished an item ``ready`` and
kept its GPU above the utilisation bar.

Policy checks every poll (Nautilus: GPU > 40 %, CPU and memory > 20 % of requests,
limits == requests, no GPU idling through a long load):
  * load phase longer than ``load_warn_s`` -> warn; longer than ``load_kill_s`` -> delete the Job,
    exclude that node, requeue (the worker resumes; nothing finished is lost).
  * generation-phase GPU mean below 40 % over two consecutive (disjoint) 30-min windows -> delete
    + hold unit. (Before 11-28 the window was re-evaluated every poll, so "two windows" fired on
    two polls 2 min apart.)
  * shared-storage outage: a built pod whose GPU stayed < 5 % for 10 min triggers a PVC metadata
    round trip (create + delete a file); two failed probes in a row -> release EVERY A100 (delete
    all active Jobs, units back to queued, no hold), pause the queue (``pause_reason: storage``),
    and re-probe every 10 min from a 0.1-CPU throwaway pod; two good probes -> resume, submitting
    at most one Job per 5 min for the first hour so the reloads do not all hit the PVC at once.
    GPU/stall rules are suspended while a probe is failing (11-28: CephFS MDS stall).
  * a Job replacing its pod (eviction/preemption, DisruptionTarget) -> ``pod-replaced`` warning.
  * an item running past its own alarm + grace -> delete + requeue (the attempt is retried).
  * CPU / memory measured against requests -> recalibrate the requests of FUTURE submissions
    (never resizes a running pod); OOMKilled -> raise memory and requeue.
  * failed Jobs: deadline / preemption -> requeue; worker exit 75 (node fault) -> exclude the
    node and requeue; any other non-zero exit -> hold the unit and alert.
  * three forced deletions within 2 h -> pause the whole queue.
Edit ``queue.json`` live (order, pause, resources, arch_enabled); create ``STOP`` to exit.
Events: ``events.jsonl`` (every decision) + one stdout line each; ``status.json`` each poll.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

NS = "svcl-self-improve"
APP = "natural-ckpt-campaign-a100-20261126"
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
RUN_LOCAL = REPO / "outputs" / APP
STATE_DIR = RUN_LOCAL / "controller"
QUEUE = STATE_DIR / "queue.json"
STATE = STATE_DIR / "state.json"
EVENTS = STATE_DIR / "events.jsonl"
STATUS = STATE_DIR / "status.json"
STOP = STATE_DIR / "STOP"
LOCK = STATE_DIR / "controller.pid"
SHORT = {"vbvr": "vbvr", "vbvr-revised": "rev", "vbvr-inst": "inst", "vbvr-reason-only": "reason"}
GPU_BAR = 40.0
WINDOW_S = 1800
IDLE_GPU = 5.0  # a built pod below this for IDLE_S is "stuck", not "slow"
IDLE_S = 600
PROBE_EVERY_S = 600
RAMP_S = 3600  # after an outage: one submission per RAMP_GAP_S for this long
RAMP_GAP_S = 300
PROBE_IMAGE = "busybox:1.36.1"
PROBE_CMD = (
    f"d=/outputs/{APP}/.probe; mkdir -p $d && touch $d/$(hostname) && rm -f $d/$(hostname) "
    "&& echo PROBE_OK"
)
DRY = False


def now() -> float:
    return time.time()


def iso(t: float | None = None) -> str:
    return datetime.fromtimestamp(t if t is not None else now(), timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def parse_ts(s: str) -> float:
    s = re.sub(r"\.(\d{6})\d*", r".\1", s.replace("Z", "+00:00"))
    return datetime.fromisoformat(s).timestamp()


def event(sev: str, kind: str, msg: str, **data) -> None:
    rec = {"t": iso(), "sev": sev, "kind": kind, "msg": msg, **data}
    with EVENTS.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    print(f"{rec['t']} {sev.upper():6} {kind}: {msg}", flush=True)


def kubectl(*args: str, input: str | None = None, timeout: int = 90) -> tuple[int, str]:
    try:
        p = subprocess.run(
            ["kubectl", "-n", NS, *args],
            input=input,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return 124, "kubectl timed out"
    return p.returncode, (p.stdout if p.returncode == 0 else p.stderr + p.stdout)


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return default


def save_json(path: Path, value) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, indent=1, sort_keys=True))
    tmp.replace(path)


def mem_gi(q: str) -> float:
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(Ki|Mi|Gi|Ti)?", q)
    if not m:
        raise ValueError(q)
    scale = {"Ki": 1 / 1024**2, "Mi": 1 / 1024, "Gi": 1, "Ti": 1024, None: 1 / 1024**3}
    return float(m.group(1)) * scale[m.group(2)]


def cpu_cores(q: str) -> float:
    return float(q[:-1]) / 1000 if q.endswith("m") else float(q)


# ---------------------------------------------------------------- campaign model
def shard_sizes(shards: int) -> dict[int, int]:
    items = json.loads((RUN_LOCAL / "inputs" / "inputs.json").read_text())["items"]
    return {k: sum(1 for n in range(len(items)) if n % shards == k) for k in range(shards)}


def arch_of(cid: str) -> str:
    return cid.split("-", 1)[0]


def job_name(cid: str, shard: int, attempt: int) -> str:
    arch, rest = cid.split("-", 1)
    variant, step = rest.rsplit("-step", 1)
    return f"nc-{arch}-{SHORT[variant]}-{step}-s{shard}-a{attempt}"


def unit_id(cid: str, shard: int) -> str:
    return f"{cid}/{shard}"


# ---------------------------------------------------------------- cluster reads
def get_jobs() -> dict[str, dict] | None:
    rc, out = kubectl("get", "jobs", "-l", f"app={APP}", "-o", "json")
    if rc:
        event("warn", "kubectl", f"get jobs failed: {out[:200]}")
        return None
    return {j["metadata"]["name"]: j for j in json.loads(out)["items"]}


def get_pods() -> dict[str, dict] | None:
    rc, out = kubectl("get", "pods", "-l", f"app={APP}", "-o", "json")
    if rc:
        event("warn", "kubectl", f"get pods failed: {out[:200]}")
        return None
    return {p["metadata"]["name"]: p for p in json.loads(out)["items"]}


def get_top() -> dict[str, tuple[float, float]]:
    rc, out = kubectl("top", "pods", "-l", f"app={APP}", "--no-headers")
    res = {}
    if rc == 0:
        for line in out.splitlines():
            parts = line.split()
            if len(parts) >= 3:
                res[parts[0]] = (cpu_cores(parts[1]), mem_gi(parts[2]))
    return res


def gpu_sample(pod: str) -> float | None:
    rc, out = kubectl(
        "exec",
        pod,
        "-c",
        "generation",
        "--",
        "nvidia-smi",
        "--query-gpu=utilization.gpu",
        "--format=csv,noheader,nounits",
        timeout=40,
    )
    try:
        return float(out.strip().splitlines()[0]) if rc == 0 else None
    except (ValueError, IndexError):
        return None


def a100_quota_used() -> int | None:
    rc, out = kubectl("get", "resourcequota", "a100-limit", "-o", "json")
    if rc:
        return None
    return int(json.loads(out)["status"].get("used", {}).get("requests.nvidia.com/a100", "0"))


# ---------------------------------------------------------------- shared-storage probes
def exec_probe(pod: str) -> bool:
    """PVC metadata round trip (create + delete a file) from inside a running campaign pod.

    A plain ``stat`` can be answered from the CephFS client's cached caps; a create cannot.
    """
    rc, out = kubectl(
        "exec", pod, "-c", "generation", "--", "timeout", "20", "sh", "-c", PROBE_CMD, timeout=45
    )
    return rc == 0 and "PROBE_OK" in out


def pod_probe() -> bool:
    """The same round trip from a throwaway 0.1-CPU pod (no campaign pod left to exec into)."""
    if DRY:
        event("info", "dry-probe", "would start a storage probe pod")
        return False
    name = f"nc-probe-{int(now())}"
    region = {"key": "topology.kubernetes.io/region", "operator": "In", "values": ["us-west"]}
    small = {"cpu": "100m", "memory": "64Mi"}
    manifest = {
        "apiVersion": "v1",
        "kind": "Pod",
        "metadata": {"name": name, "namespace": NS, "labels": {"app": f"{APP}-probe"}},
        "spec": {
            "restartPolicy": "Never",
            "activeDeadlineSeconds": 300,
            "affinity": {
                "nodeAffinity": {
                    "requiredDuringSchedulingIgnoredDuringExecution": {
                        "nodeSelectorTerms": [{"matchExpressions": [region]}]
                    }
                }
            },
            "containers": [
                {
                    "name": "probe",
                    "image": PROBE_IMAGE,
                    "command": ["timeout", "60", "sh", "-c", PROBE_CMD],
                    "resources": {"requests": small, "limits": small},
                    "volumeMounts": [{"name": "outputs", "mountPath": "/outputs"}],
                }
            ],
            "volumes": [
                {"name": "outputs", "persistentVolumeClaim": {"claimName": "think-gen-outputs-pvc"}}
            ],
        },
    }
    rc, out = kubectl("apply", "-f", "-", input=json.dumps(manifest))
    if rc:
        event("warn", "storage-probe", f"{name}: could not create ({out.strip()[:160]})")
        return False
    ok = False
    deadline = now() + 240
    while now() < deadline:
        rc, phase = kubectl("get", "pod", name, "-o", "jsonpath={.status.phase}")
        if rc == 0 and phase.strip() in ("Succeeded", "Failed"):
            rc, log = kubectl("logs", name, "-c", "probe")
            ok = rc == 0 and "PROBE_OK" in log
            break
        time.sleep(10)
    kubectl("delete", "pod", name, "--wait=false")
    return ok


# ---------------------------------------------------------------- per-pod log tracking
def update_pod_log(pod: str, ps: dict) -> None:
    args = ["logs", pod, "-c", "generation", "--timestamps"]
    if ps.get("log_ts"):
        args += ["--since-time", iso(ps["log_ts"] - 1)]
    rc, out = kubectl(*args, timeout=120)
    if rc:
        return
    for line in out.splitlines():
        ts_s, _, text = line.partition(" ")
        try:
            ts = parse_ts(ts_s)
        except ValueError:
            continue
        if ts <= ps.get("log_ts", 0):
            continue
        ps["log_ts"] = ts
        if "Traceback" in text or text.startswith(("ValueError", "RuntimeError", "torch.")):
            ps.setdefault("errors", []).append(f"{iso(ts)} {text[:300]}")
            ps["errors"] = ps["errors"][-20:]
        if not text.startswith("{"):
            continue
        try:
            ev = json.loads(text)
        except json.JSONDecodeError:
            continue
        kind = ev.get("event")
        if kind == "pipeline_built":
            ps["built"] = {"t": ts, **ev}
        elif kind == "start":
            ps["current"] = {"t": ts, "key": ev["key"], "frames": ev["frames"]}
        elif kind == "finished":
            ps["current"] = None
            ps["last_finish_t"] = ts
            ok = ev.get("status") == "ready"
            ps["ready" if ok else "failed"] = ps.get("ready" if ok else "failed", 0) + 1
            ps.setdefault("seconds", []).append([ev["key"], round(ev.get("seconds", 0), 1)])
            ps["seconds"] = ps["seconds"][-400:]
            if not ok:
                ps.setdefault("item_errors", []).append([ev["key"], ev.get("error")])
        elif kind == "existing_attempt":
            ps["existing"] = ps.get("existing", 0) + 1


# ---------------------------------------------------------------- controller
class Controller:
    def __init__(self) -> None:
        self.q = load_json(QUEUE, None)
        if self.q is None:
            raise SystemExit(f"missing {QUEUE}")
        self.s = load_json(STATE, {"units": {}, "pods": {}, "canary": {}, "measured": {}})
        self.sizes = shard_sizes(self.q["shards"])
        self.last_submit = 0.0
        self.throttled_until = 0.0

    # -- helpers
    def unit(self, cid: str, shard: int) -> dict:
        return self.s["units"].setdefault(
            unit_id(cid, shard), {"status": "queued", "attempt": 0, "history": []}
        )

    def resources(self, arch: str) -> dict:
        return self.q["resources"][arch]

    def submit(self, cid: str, shard: int, reason: str) -> bool:
        u = self.unit(cid, shard)
        arch = arch_of(cid)
        attempt = u["attempt"] + 1
        name = job_name(cid, shard, attempt)
        r = self.resources(arch)
        excl = ",".join(self.q.get("exclude_nodes", [])) or "none"
        render = subprocess.run(
            [
                str(HERE / "render.sh"),
                name,
                arch,
                cid,
                str(shard),
                str(self.q["shards"]),
                str(self.q["deadline_s"]),
                str(r["cpu"]),
                f"{r['memory_gi']}Gi",
                excl,
            ],
            capture_output=True,
            text=True,
        )
        if render.returncode:
            event("error", "render", f"{name}: {render.stderr.strip()}")
            u["status"] = "held"
            return False
        manifest = render.stdout
        (HERE / "rendered" / f"{name}.yaml").write_text(manifest)
        if DRY:
            event("info", "dry-submit", f"{name} ({reason}) cpu={r['cpu']} mem={r['memory_gi']}Gi")
            return True
        rc, out = kubectl("apply", "-f", "-", input=manifest)
        if rc:
            if "utilization is too low" in out or "failed calling webhook" in out:
                self.throttled_until = now() + 600
                event("warn", "submit-refused", f"{name}: {out.strip()[:200]}; retry in 10 min")
            else:
                event("error", "submit-failed", f"{name}: {out.strip()[:300]}")
                u["status"] = "held"
            return False
        u.update(status="active", attempt=attempt, job=name, submitted=now())
        u["history"].append({"t": iso(), "job": name, "why": reason, **r})
        self.last_submit = now()
        event("notice", "submitted", f"{name} ({reason}) cpu={r['cpu']} mem={r['memory_gi']}Gi")
        return True

    def delete_job(self, name: str, why: str) -> None:
        if DRY:
            event("info", "dry-delete", f"{name}: {why}")
            return
        rc, out = kubectl("delete", "job", name, "--wait=false")
        event(
            "action", "deleted", f"{name}: {why}" + ("" if rc == 0 else f" ({out.strip()[:120]})")
        )
        # Circuit breaker: repeated forced deletions mean something systemic (storage, code, a
        # policy rule mis-tuned) -- stop submitting and wait for a person instead of churning GPUs.
        recent = [x for x in self.s.setdefault("deletions", []) if now() - x < 7200] + [now()]
        self.s["deletions"] = recent
        if len(recent) >= 3 and not self.q.get("paused"):
            self.q["paused"] = True
            save_json(QUEUE, self.q)
            event("error", "paused", f"{len(recent)} forced deletions within 2 h; queue PAUSED")

    # -- shared-storage outage
    def release_all(self, jobs: dict, why: str) -> None:
        """Delete every active Job (by exact name) and put its unit back in the queue.

        Not ``delete_job``: an outage is one event, not N forced deletions for the breaker.
        """
        for u in self.s["units"].values():
            if u["status"] != "active":
                continue
            if u.get("job") in jobs:
                if DRY:
                    event("info", "dry-delete", f"{u['job']}: {why}")
                else:
                    rc, out = kubectl("delete", "job", u["job"], "--wait=false")
                    event(
                        "action",
                        "deleted",
                        f"{u['job']}: {why}" + ("" if rc == 0 else f" ({out.strip()[:120]})"),
                    )
            u["status"] = "queued"
            u["requeue_reason"] = why

    def enter_outage(self, jobs: dict, why: str) -> None:
        self.s["outage"] = {"since": now(), "why": why, "last_probe": now(), "ok": 0}
        self.s["probe_fail"] = 0
        if not self.q.get("paused"):
            self.q["paused"] = True
            self.q["pause_reason"] = "storage"
            save_json(QUEUE, self.q)
        event(
            "error",
            "storage-outage",
            f"{why}; releasing every A100 and pausing the queue until the PVC answers",
        )
        self.release_all(jobs, "storage outage")

    def watch_outage(self, jobs: dict, t: float) -> None:
        o = self.s["outage"]
        self.release_all(jobs, "storage outage")  # anything submitted meanwhile
        if t - o.get("last_probe", 0) < PROBE_EVERY_S:
            return
        o["last_probe"] = t
        ok = pod_probe()
        o["ok"] = o.get("ok", 0) + 1 if ok else 0
        event(
            "info",
            "storage-probe",
            f"probe pod {'ok' if ok else 'FAILED'} ({o['ok']}/2 consecutive ok; outage "
            f"{(t - o['since']) / 60:.0f} min)",
        )
        if o["ok"] >= 2:
            event(
                "notice",
                "storage-recovered",
                f"PVC answered twice; outage lasted {(t - o['since']) / 60:.0f} min; queue resumes "
                f"at one submission per {RAMP_GAP_S // 60} min for {RAMP_S // 60} min",
            )
            self.s["outage"] = None
            self.s["ramp_until"] = t + RAMP_S
            if self.q.get("pause_reason") == "storage":
                self.q["paused"] = False
                self.q.pop("pause_reason", None)
                save_json(QUEUE, self.q)

    def requeue(self, u: dict, why: str) -> None:
        if u["attempt"] >= self.q.get("max_attempts", 5):
            u["status"] = "held"
            event("error", "held", f"{u.get('job')}: attempt limit reached ({why})")
        else:
            u["status"] = "queued"
            u["requeue_reason"] = why

    # -- canary gate
    def canary_unit(self, arch: str) -> tuple[str, int] | None:
        for cid in self.q["order"]:
            if arch_of(cid) == arch:
                return cid, 0
        return None

    def gate_open(self, arch: str) -> bool:
        return self.s["canary"].get(arch) == "passed"

    def judge_canary(self, arch: str, ps: dict) -> None:
        if self.s["canary"].get(arch) in ("passed", "failed"):
            return
        built = ps.get("built")
        gen = [u for t, u in ps.get("gpu", []) if built and t > built["t"]]
        if built and ps.get("ready", 0) >= 1 and len(gen) >= 3:
            mean = sum(gen) / len(gen)
            if built["load_seconds"] <= self.q["load_warn_s"] and mean >= GPU_BAR:
                self.s["canary"][arch] = "passed"
                event(
                    "notice",
                    "canary-passed",
                    f"{arch}: load {built['load_seconds']:.0f}s, GPU mean {mean:.0f}% over "
                    f"{len(gen)} samples, {ps['ready']} ready; releasing the {arch} queue",
                )
        if ps.get("failed", 0) >= 2 and ps.get("ready", 0) == 0:
            self.s["canary"][arch] = "failed"
            event("error", "canary-failed", f"{arch}: {ps.get('item_errors')}")

    # -- one poll
    def poll(self) -> None:
        self.q = load_json(QUEUE, self.q)
        jobs, pods = get_jobs(), get_pods()
        if jobs is None or pods is None:
            return
        t = now()
        if self.s.get("outage"):
            # Nothing can run while the PVC is down: keep every A100 released, probe, resume.
            self.watch_outage(jobs, t)
            self.write_status(jobs, pods)
            save_json(STATE, self.s)
            return
        top = get_top()
        idle: list[str] = []  # built pods whose GPU sat below IDLE_GPU for IDLE_S
        by_job: dict[str, list[str]] = {}
        for name, p in pods.items():
            by_job.setdefault(p["metadata"]["labels"].get("job-name", ""), []).append(name)

        for uid, u in self.s["units"].items():
            if u["status"] != "active":
                continue
            cid, shard = uid.rsplit("/", 1)
            arch = arch_of(cid)
            job = jobs.get(u["job"])
            if job is None:
                if DRY:
                    continue
                event("warn", "job-missing", f"{u['job']} vanished; requeue")
                self.requeue(u, "job missing")
                continue
            conds = {c["type"]: c for c in job.get("status", {}).get("conditions", [])}
            if conds.get("Complete", {}).get("status") == "True":
                u["status"] = "done"
                for p in u.get("pods", []):  # the last items land after the previous poll
                    if p in pods:
                        update_pod_log(p, self.s["pods"].setdefault(p, {"unit": uid}))
                tot = sum(self.s["pods"].get(p, {}).get("ready", 0) for p in u.get("pods", []))
                bad = sum(self.s["pods"].get(p, {}).get("failed", 0) for p in u.get("pods", []))
                event("notice", "unit-done", f"{u['job']}: {tot} ready, {bad} failed this run")
                continue
            if conds.get("Failed", {}).get("status") == "True":
                reason = conds["Failed"].get("reason", "")
                oom = any(
                    (cs.get("state", {}).get("terminated") or {}).get("reason") == "OOMKilled"
                    for p in by_job.get(u["job"], [])
                    for cs in pods[p].get("status", {}).get("containerStatuses", [])
                )
                errs = [
                    e
                    for p in u.get("pods", [])
                    for e in self.s["pods"].get(p, {}).get("errors", [])
                ]
                tempfail = [
                    pods[p]["spec"].get("nodeName")
                    for p in by_job.get(u["job"], [])
                    for cs in pods[p].get("status", {}).get("containerStatuses", [])
                    if (cs.get("state", {}).get("terminated") or {}).get("exitCode") == 75
                ]
                if tempfail:
                    # Worker exit 75: the node/GPU/storage failed an attempt (left retryable).
                    excl = self.q.setdefault("exclude_nodes", [])
                    node = tempfail[0]
                    if node and node not in excl and len(excl) < 3:
                        excl.append(node)
                        save_json(QUEUE, self.q)
                    event(
                        "warn",
                        "node-fault",
                        f"{u['job']}: infrastructure error on {node}; excluded {excl}; requeue",
                    )
                    self.requeue(u, "node fault")
                elif oom:
                    r = self.resources(arch)
                    r["memory_gi"] = min(
                        int(math.ceil(r["memory_gi"] * 1.15 / 4) * 4), r["max_memory_gi"]
                    )
                    save_json(QUEUE, self.q)
                    event(
                        "action",
                        "recalibrate",
                        f"{u['job']} OOMKilled -> {arch} memory {r['memory_gi']}Gi",
                    )
                    self.requeue(u, "oom")
                elif reason in ("DeadlineExceeded", "BackoffLimitExceeded") and not errs:
                    event("warn", "job-failed", f"{u['job']}: {reason}; requeue (resume)")
                    self.requeue(u, reason)
                else:
                    u["status"] = "held"
                    event(
                        "error",
                        "job-failed",
                        f"{u['job']}: {reason}; HELD for inspection: {errs[-3:]}",
                    )
                    if self.canary_unit(arch) == (cid, int(shard)) and not self.gate_open(arch):
                        self.s["canary"][arch] = "failed"
                continue
            # active job: inspect its pods
            for pname in by_job.get(u["job"], []):
                p = pods[pname]
                u.setdefault("pods", [])
                if pname not in u["pods"]:
                    if u["pods"] and u["pods"][-1].startswith(u["job"] + "-"):  # same Job
                        event(
                            "warn",
                            "pod-replaced",
                            f"{u['job']}: new pod {pname} after {u['pods'][-1]} "
                            "(eviction/preemption; the worker resumes)",
                        )
                    u["pods"].append(pname)
                ps = self.s["pods"].setdefault(pname, {"unit": uid})
                phase = p.get("status", {}).get("phase")
                if phase == "Pending":
                    msg = next(
                        (
                            c.get("message", "")
                            for c in p["status"].get("conditions", [])
                            if c.get("reason") == "Unschedulable"
                        ),
                        "",
                    )
                    if t - ps.get("pending_note", 0) > 3 * 3600:
                        ps["pending_note"] = t
                        event("info", "pending", f"{pname}: {msg[:220]}")
                    continue
                if phase != "Running":
                    continue
                cs = (p["status"].get("containerStatuses") or [{}])[0]
                started = cs.get("state", {}).get("running", {}).get("startedAt")
                if not started:
                    continue
                if "started" not in ps:
                    ps["started"] = parse_ts(started)
                    ps["node"] = p["spec"].get("nodeName")
                    event("notice", "running", f"{pname} on {ps['node']}")
                update_pod_log(pname, ps)
                g = gpu_sample(pname)
                if g is not None:
                    ps.setdefault("gpu", []).append([t, g])
                    ps["gpu"] = [x for x in ps["gpu"] if t - x[0] < 6 * 3600]
                if ps.get("built"):
                    recent = [g for x, g in ps.get("gpu", []) if t - x <= IDLE_S]
                    if len(recent) >= 4 and max(recent) < IDLE_GPU:
                        idle.append(pname)
                if pname in top:
                    cpu, mem = top[pname]
                    ps.setdefault("top", []).append([t, cpu, mem, bool(ps.get("built"))])
                    ps["top"] = ps["top"][-2000:]
                self.check_policy(u, uid, arch, pname, ps, t)
                if self.canary_unit(arch) == (cid, int(shard)):
                    self.judge_canary(arch, ps)

        if idle:
            if exec_probe(idle[0]):
                self.s["probe_fail"] = 0
            else:
                self.s["probe_fail"] = self.s.get("probe_fail", 0) + 1
                event(
                    "warn",
                    "storage-probe",
                    f"{idle[0]}: PVC metadata round trip failed ({self.s['probe_fail']}/2); "
                    f"{len(idle)} pod(s) at GPU < {IDLE_GPU:.0f}% for {IDLE_S // 60} min",
                )
                if self.s["probe_fail"] >= 2:
                    self.enter_outage(
                        jobs, f"{len(idle)} pod(s) stuck, PVC probe failed twice from {idle[0]}"
                    )
                    self.write_status(jobs, pods)
                    save_json(STATE, self.s)
                    return
        else:
            self.s["probe_fail"] = 0
        self.recalibrate(t)
        self.fill(t)
        self.write_status(jobs, pods)
        save_json(STATE, self.s)

    def check_policy(self, u: dict, uid: str, arch: str, pname: str, ps: dict, t: float) -> None:
        built = ps.get("built")
        age = t - ps["started"]
        if not built:
            if age > self.q["load_kill_s"]:
                node = ps.get("node")
                excl = self.q.setdefault("exclude_nodes", [])
                if node and node not in excl and len(excl) < 3:
                    excl.append(node)
                    save_json(QUEUE, self.q)
                self.delete_job(
                    u["job"], f"load phase {age / 60:.0f} min > budget on {node}; excluded {excl}"
                )
                self.requeue(u, "slow load")
            elif age > self.q["load_warn_s"] and not ps.get("load_warned"):
                ps["load_warned"] = True
                event(
                    "warn",
                    "slow-load",
                    f"{pname}: still loading after {age / 60:.0f} min on {ps.get('node')}",
                )
            return
        if not ps.get("built_noted"):
            ps["built_noted"] = True
            peak = built.get("cgroup_memory_peak")
            ps["mem_peak_gi"] = peak / 1024**3 if peak else None
            event(
                "notice",
                "loaded",
                f"{pname}: pipeline built in {built['load_seconds'] / 60:.1f} min, cgroup peak "
                f"{(peak or 0) / 1024**3:.1f} GiB",
            )
        if self.s.get("probe_fail"):
            return  # storage suspected down: an idle GPU here is not this pod's fault
        # GPU utilisation over the generation phase, in consecutive DISJOINT 30-min windows
        # (evaluated once per window, not every poll).
        start = ps.get("win_start") or built["t"] + 120
        if t - start >= WINDOW_S:
            ps["win_start"] = t
            win = [g for x, g in ps.get("gpu", []) if start < x <= t]
        else:
            win = []
        if len(win) >= 8:
            mean = sum(win) / len(win)
            if mean < GPU_BAR:
                ps["low_windows"] = ps.get("low_windows", 0) + 1
                event("warn", "gpu-low", f"{pname}: GPU mean {mean:.0f}% over last 30 min")
                if ps["low_windows"] >= 2:
                    self.delete_job(u["job"], f"GPU below {GPU_BAR:.0f}% for an hour")
                    u["status"] = "held"
                    event("error", "held", f"{uid}: under-utilised GPU, inspect before requeue")
                    return
            else:
                ps["low_windows"] = 0
        # stalled item: worker alarm is max(3600, 15 x frames)
        cur = ps.get("current")
        if cur and t - cur["t"] > max(3600, 15 * cur["frames"]) + 1200:
            self.delete_job(
                u["job"], f"item {cur['key']} running {(t - cur['t']) / 60:.0f} min past its alarm"
            )
            self.requeue(u, "stalled item")
            return
        if ps.get("item_errors") and len(ps["item_errors"]) > ps.get("errors_reported", 0):
            for key, err in ps["item_errors"][ps.get("errors_reported", 0) :]:
                event("warn", "item-failed", f"{pname} {key}: {err}")
            ps["errors_reported"] = len(ps["item_errors"])

    def recalibrate(self, t: float) -> None:
        """Size FUTURE requests from measured use (pods with >= 1 h of generation samples)."""
        for arch in ("wan", "ltx"):
            r = self.resources(arch)
            samples = [
                ps
                for ps in self.s["pods"].values()
                if arch_of(ps["unit"]) == arch
                and ps.get("built")
                and sum(1 for x in ps.get("top", []) if x[3]) >= 30
            ]
            if not samples:
                continue
            gen = [sorted(x[1] for x in ps["top"] if x[3]) for ps in samples]
            cpu_avg = max(sum(g) / len(g) for g in gen)
            cpu_p95 = max(g[int(0.95 * (len(g) - 1))] for g in gen)
            # Working set (kubectl top) only: memory.peak counts reclaimable page cache.
            mem_max = [max(x[2] for x in ps["top"]) for ps in samples]
            m = self.s["measured"].setdefault(arch, {})
            m.update(cpu_avg=cpu_avg, cpu_p95=cpu_p95, mem_peak_gi=max(mem_max), pods=len(samples))
            # CPU (generation phase; requests == limits): average must clear 20 % of the request,
            # and a p95 pinned at the limit means throttling.
            want_cpu = r["cpu"]
            if cpu_avg < 0.2 * r["cpu"]:
                want_cpu = max(1, math.ceil(cpu_avg * 2))
            elif cpu_p95 > 0.95 * r["cpu"]:
                want_cpu = r["cpu"] + 1
            if want_cpu != r["cpu"]:
                event(
                    "action",
                    "recalibrate",
                    f"{arch} cpu {r['cpu']} -> {want_cpu} "
                    f"(generation avg {cpu_avg:.2f}, p95 {cpu_p95:.2f} cores)",
                )
                r["cpu"] = want_cpu
                save_json(QUEUE, self.q)
            # Memory: working-set peak (load included) + 15 %, 4 Gi steps; shrink needs >= 2 pods.
            want_mem = int(math.ceil(max(mem_max) * 1.15 / 4) * 4)
            want_mem = max(r["min_memory_gi"], min(want_mem, r["max_memory_gi"]))
            if max(mem_max) > 0.92 * r["memory_gi"] or (
                len(samples) >= 2 and want_mem <= r["memory_gi"] - 8
            ):
                if want_mem != r["memory_gi"]:
                    event(
                        "action",
                        "recalibrate",
                        f"{arch} memory {r['memory_gi']}Gi -> {want_mem}Gi "
                        f"(measured peak {max(mem_max):.1f} GiB over {len(samples)} pods)",
                    )
                    r["memory_gi"] = want_mem
                    save_json(QUEUE, self.q)

    def fill(self, t: float) -> None:
        if self.q.get("paused") or t < self.throttled_until:
            return
        active = sum(1 for u in self.s["units"].values() if u["status"] == "active")
        used = a100_quota_used()
        if used is None:
            return
        room = min(self.q["max_a100"] - active, 8 - used)
        order = list(self.q["order"])
        for arch in ("wan", "ltx"):  # an unreleased architecture's canary goes first
            canary = self.canary_unit(arch)
            if canary and not self.gate_open(arch):
                order.remove(canary[0])
                order.insert(0, canary[0])
        gap = self.q["submit_gap_s"]
        if t < self.s.get("ramp_until", 0):  # just out of a storage outage: stagger the reloads
            gap = max(gap, RAMP_GAP_S)
        for cid in order:
            if room <= 0 or t - self.last_submit < gap:
                return
            arch = arch_of(cid)
            if not self.q["arch_enabled"].get(arch):
                continue
            if self.s["canary"].get(arch) == "failed":
                continue
            canary = self.canary_unit(arch)
            for shard in range(self.q["shards"]):
                if room <= 0 or t - self.last_submit < self.q["submit_gap_s"]:
                    return
                if not self.gate_open(arch) and (cid, shard) != canary:
                    continue
                u = self.unit(cid, shard)
                if u["status"] != "queued":
                    continue
                why = u.pop("requeue_reason", None) or (
                    "canary" if (cid, shard) == canary else "queue"
                )
                if self.submit(cid, shard, why):
                    room -= 1

    def write_status(self, jobs: dict, pods: dict) -> None:
        units = self.s["units"]
        per_cfg = {}
        for cid in self.q["order"]:
            st = [
                units.get(unit_id(cid, k), {}).get("status", "queued")
                for k in range(self.q["shards"])
            ]
            per_cfg[cid] = {s: st.count(s) for s in sorted(set(st))}
        live = {}
        for pname, ps in self.s["pods"].items():
            if pname not in pods:
                continue
            gen = [g for x, g in ps.get("gpu", []) if ps.get("built") and x > ps["built"]["t"]]
            live[pname] = {
                "phase": pods[pname]["status"].get("phase"),
                "node": ps.get("node"),
                "loaded_min": round(ps["built"]["load_seconds"] / 60, 1)
                if ps.get("built")
                else None,
                "ready": ps.get("ready", 0),
                "failed": ps.get("failed", 0),
                "gpu_mean_gen": round(sum(gen) / len(gen), 1) if gen else None,
                "last_top": ps.get("top", [[None] * 4])[-1][1:3],
            }
        save_json(
            STATUS,
            {
                "t": iso(),
                "canary": self.s["canary"],
                "configs": per_cfg,
                "pods": live,
                "resources": self.q["resources"],
                "exclude_nodes": self.q.get("exclude_nodes", []),
                "measured": self.s["measured"],
                "shard_items": self.sizes,
            },
        )


def main() -> None:
    global DRY
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("mode", choices=["run", "once"])
    ap.add_argument("--dry-run", action="store_true", help="render and log, never apply/delete")
    args = ap.parse_args()
    DRY = args.dry_run
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    if args.mode == "run" and not DRY:
        if LOCK.exists():
            try:
                os.kill(int(LOCK.read_text()), 0)
                raise SystemExit(f"controller already running (pid {LOCK.read_text().strip()})")
            except (ProcessLookupError, ValueError):
                pass
        LOCK.write_text(str(os.getpid()))
    c = Controller()
    event("notice", "controller", f"start mode={args.mode} dry={DRY} pid={os.getpid()}")
    while True:
        try:
            c.poll()
        except Exception as exc:  # keep watching; a monitor that dies silently is worse
            event("error", "controller", f"poll failed: {type(exc).__name__}: {exc}")
        if args.mode == "once" or STOP.exists():
            break
        time.sleep(c.q.get("poll_s", 120))
    event("notice", "controller", "exit")


if __name__ == "__main__":
    sys.exit(main())
