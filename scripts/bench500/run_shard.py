#!/usr/bin/env python3
"""Run one shard of bench500 Blender work units inside a Kubernetes pod.

Two stages, selected by ``--stage`` (or the ``stage`` field of the units):

* ``render`` (GPU Indexed Job): for each (sample, domain) unit, skip it when ``render.json``
  says ``complete``, ``video.mp4`` probes (ffprobe) at the unit's native size and frame count
  AND the gate file parses; re-gate a verified render whose gate is missing; otherwise clean the
  partial output directory and run ``blender_engine.py`` under Blender, then ``gate_render.py``,
  then -- once all five domain gates of the sample exist -- ``make_sheets.py`` for that sample
  (when the script is staged). Units whose plan status is not renderable (``needs_plugin``, or a
  sample ``blocked.json`` instead of plans) are logged as ``not_renderable`` / ``blocked`` and
  not attempted.
* ``state`` (CPU Indexed Job): for each sample, ``extract_state.py`` unless ``state.json``
  exists, then ``compile_plans.py`` unless every domain plan exists (skipped, not failed, when
  the family has no card yet).

Every unit appends one JSON line (timings, return codes, stderr tail, outcome) to
``<log-dir>/<shard>.jsonl``; a unit failure is recorded and the shard carries on. The process
exits non-zero only for configuration errors (exit 2), a missing GPU under ``--require-gpu``
(exit 4), or when more than ``--max-fail-frac`` of the attempted units failed (exit 3) -- that
last case is what a bad node looks like, so the Indexed Job retries the index elsewhere.

The command lines of the sibling scripts are templates (see ``DEFAULT_COMMANDS``) and can be
overridden with ``--commands-json`` if a sibling's CLI differs from the interface doc.

Examples:
    # production shard inside the render Job
    python run_shard.py --stage render --shard-index "$JOB_COMPLETION_INDEX" --require-gpu

    # probe a hand-picked list of units (engine --probe only, no gate)
    python run_shard.py --units-file my_units.json --probe --log-dir /outputs/bench500-blender/logs
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

SRC_ROOT = Path(__file__).resolve().parents[2]
PVC_ROOT = "/outputs/bench500-blender"
BLENDER = "/outputs/tools/blender-4.3.2-linux-x64/blender"
PVC_BENCH = "/outputs/vbvr-bench"
ASSETS = "/outputs/theme-real-v3-workspace/assets/theme-real-v3"
DOMAINS_PER_SAMPLE = 5
TAIL_LINES = 40
VIDEO_PROBE_TIMEOUT = 300.0
RENDERABLE_PLAN_STATUSES = ("ready",)

DEFAULT_COMMANDS: dict[str, list[str]] = {
    "extract": [
        "{python}",
        "{src}/scripts/bench500/extract_state.py",
        "--clip",
        "{clip}",
        "--family",
        "{family}",
        "--sample",
        "{sample}",
        "--split",
        "{split}",
        "--out",
        "{state_dir}",
    ],
    "compile": [
        "{python}",
        "{src}/scripts/bench500/compile_plans.py",
        "--state",
        "{state}",
        "--card",
        "{card}",
        "--out",
        "{plans_dir}",
    ],
    "engine": [
        "{blender}",
        "-b",
        "--python-exit-code",
        "1",
        "--python",
        "{src}/scripts/bench500/blender_engine.py",
        "--",
        "--plan",
        "{plan}",
        "--out",
        "{render_dir}",
        "--assets-root",
        "{assets}",
        "--device",
        "{device}",
    ],
    "gate": [
        "{python}",
        "{src}/scripts/bench500/gate_render.py",
        "--plan",
        "{plan}",
        "--state",
        "{state}",
        "--render",
        "{render_dir}",
        "--out",
        "{gate}",
    ],
    "sheets": [
        "{python}",
        "{src}/scripts/bench500/make_sheets.py",
        "--root",
        "{root}",
        "--family",
        "{family}",
        "--sample",
        "{sample}",
        "--bench",
        "{bench}",
    ],
}
SCRIPT_OF = {
    "extract": "scripts/bench500/extract_state.py",
    "compile": "scripts/bench500/compile_plans.py",
    "engine": "scripts/bench500/blender_engine.py",
    "gate": "scripts/bench500/gate_render.py",
    "sheets": "scripts/bench500/make_sheets.py",
}
FAILED = {
    "engine_failed",
    "engine_timeout",
    "engine_incomplete",
    "gate_error",
    "extract_failed",
    "compile_failed",
    "missing_plan",
    "invalid_plan",
    "publish_failed",
    "missing_script",
    "error",
}
# Neither a failure nor an attempt: nothing to do for these units in this shard.
NOT_ATTEMPTED = {"skipped", "not_renderable", "blocked"}


@dataclass
class StepResult:
    """Outcome of one subprocess step."""

    name: str
    rc: int | None
    seconds: float
    timed_out: bool = False
    stderr_tail: str = ""
    log: str = ""

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready view."""
        return {
            "rc": self.rc,
            "seconds": round(self.seconds, 2),
            "timed_out": self.timed_out,
            "stderr_tail": self.stderr_tail,
            "log": self.log,
        }


@dataclass
class Settings:
    """Resolved run settings shared by every unit of the shard."""

    src: Path
    root: str
    bench: str
    python: str
    blender: str
    assets: str
    device: str
    samples: int | None
    threads: int
    probe: bool
    overwrite: bool
    sheets: bool
    engine_timeout_min: float
    engine_timeout_per_frame: float
    step_timeout: float
    extra_engine_args: list[str]
    log_dir: Path
    commands: dict[str, list[str]] = field(default_factory=lambda: dict(DEFAULT_COMMANDS))
    plan_statuses: tuple[str, ...] = RENDERABLE_PLAN_STATUSES
    scratch: Path | None = None


def read_json(path: str | Path) -> dict[str, Any] | None:
    """Load a JSON object, returning None if missing or unreadable."""
    try:
        with open(path) as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def tail(text: str, n: int = TAIL_LINES) -> str:
    """Last ``n`` lines of ``text``."""
    return "\n".join(text.splitlines()[-n:])


def format_cmd(template: list[str], values: dict[str, Any]) -> list[str]:
    """Fill a command template; raises KeyError on an unknown placeholder."""
    return [part.format_map(values) for part in template]


def read_tail(path: Path, n: int = TAIL_LINES, max_bytes: int = 65536) -> str:
    """Last ``n`` lines of a (possibly huge) log file."""
    try:
        with open(path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            fh.seek(max(0, size - max_bytes))
            data = fh.read().decode("utf-8", errors="replace")
    except OSError:
        return ""
    return tail(data, n)


def run_step(
    name: str, cmd: list[str], timeout: float, log_path: Path, env: dict[str, str]
) -> StepResult:
    """Run one subprocess in its own process group, streaming its output to a log file.

    Output is streamed rather than buffered: a 228-frame Cycles render prints megabytes of
    progress lines.

    Args:
        name: Step name for the record.
        cmd: Command line.
        timeout: Seconds before the whole process group is killed.
        log_path: Where combined stdout/stderr is written (parent created).
        env: Environment for the child.

    Returns:
        The StepResult; ``rc`` is None when the step timed out or could not start.
    """
    t0 = time.monotonic()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    timed_out = False
    with open(log_path, "w") as log:
        log.write(f"$ {' '.join(cmd)}\n")
        log.flush()
        try:
            proc = subprocess.Popen(
                cmd, stdout=log, stderr=subprocess.STDOUT, env=env, start_new_session=True
            )
        except OSError as exc:
            log.write(f"failed to start: {exc}\n")
            return StepResult(
                name,
                None,
                time.monotonic() - t0,
                stderr_tail=f"failed to start: {exc}",
                log=str(log_path),
            )
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            log.write(f"\n=== killed after {timeout:.0f}s timeout ===\n")
    rc = None if timed_out else proc.returncode
    return StepResult(
        name, rc, time.monotonic() - t0, timed_out, read_tail(log_path), str(log_path)
    )


def child_env(s: Settings) -> dict[str, str]:
    """Environment for sibling scripts: staged source on PYTHONPATH, route roots exported."""
    env = dict(os.environ)
    extra = [
        str(s.src / "scripts" / "bench500"),
        str(s.src / "scripts" / "themes"),
        str(s.src / "src"),
    ]
    env["PYTHONPATH"] = os.pathsep.join(
        extra + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else [])
    )
    env["B500_ROOT"] = s.root
    env["B500_SRC"] = str(s.src)
    env.setdefault("PYTHONUNBUFFERED", "1")
    return env


def values_for(unit: dict[str, Any], s: Settings, **extra: Any) -> dict[str, Any]:
    """Placeholder values for command templates."""
    card = unit.get("card", "")
    if card and not os.path.isabs(card):
        card = str(s.src / card)
    return {
        **unit,
        "card": card,
        "python": s.python,
        "blender": s.blender,
        "src": str(s.src),
        "root": s.root,
        "bench": s.bench,
        "assets": s.assets,
        "device": s.device,
        **extra,
    }


def engine_cmd(unit: dict[str, Any], s: Settings, out_dir: str) -> list[str]:
    """Build the Blender engine command line for a unit."""
    cmd = format_cmd(s.commands["engine"], values_for(unit, s, render_dir=out_dir))
    if s.threads > 0 and cmd and cmd[0] == s.blender:
        cmd[1:1] = ["-t", str(s.threads)]
    if s.probe:
        cmd.append("--probe")
    if s.samples:
        cmd += ["--samples", str(s.samples)]
    if s.overwrite:
        cmd.append("--overwrite")
    return cmd + list(s.extra_engine_args)


def script_present(s: Settings, step: str) -> bool:
    """True when the step's sibling script is staged (template overrides always count)."""
    if s.commands.get(step) != DEFAULT_COMMANDS.get(step):
        return True
    return (s.src / SCRIPT_OF[step]).exists()


def gate_verdict(gate: dict[str, Any] | None) -> Any:
    """Overall verdict of a gate report (``verdict`` + ``failed`` in bench500-gate/v1)."""
    if not gate:
        return None
    if "verdict" in gate:
        failed = gate.get("failed") or []
        return f"{gate['verdict']}[{','.join(failed)}]" if failed else gate["verdict"]
    for key in ("pass", "hard_pass", "status"):
        if key in gate:
            return gate[key]
    return None


def unit_logs(s: Settings, unit: dict[str, Any]) -> Path:
    """Per-unit subprocess log directory, kept out of the engine's output directory."""
    return s.log_dir / "units" / str(unit["id"]) / ("probe" if s.probe else "")


def ffprobe_exe() -> str | None:
    """Path of ``ffprobe`` on PATH, or None (the render pods install it with ffmpeg)."""
    return shutil.which("ffprobe")


def video_info(path: Path) -> dict[str, int] | None:
    """Width, height and packet count of a video's first video stream.

    ``-count_packets`` demuxes the whole file without decoding, so a truncated or moov-less MP4
    (a pod killed during the encode) reads as None or as too few packets; the x264 MP4s the
    engine writes carry exactly one packet per frame.

    Args:
        path: Video file.

    Returns:
        ``{"width", "height", "frames"}``, or None when the file is missing or unreadable.
    """
    exe = ffprobe_exe()
    if exe is None or not path.is_file():
        return None
    cmd = [
        exe,
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-count_packets",
        "-show_entries",
        "stream=width,height,nb_read_packets",
        "-of",
        "json",
        str(path),
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=VIDEO_PROBE_TIMEOUT)
        streams = json.loads(res.stdout or "{}").get("streams") or []
        if res.returncode != 0 or not streams:
            return None
        s0 = streams[0]
        return {
            "width": int(s0["width"]),
            "height": int(s0["height"]),
            "frames": int(s0["nb_read_packets"]),
        }
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return None


def verify_video(unit: dict[str, Any], video: Path) -> tuple[bool, dict[str, Any] | None]:
    """Check an encoded video against the unit's native width, height and frame count.

    Args:
        unit: Render unit (``frames`` required; ``width``/``height`` checked when present).
        video: The unit's ``video.mp4``.

    Returns:
        ``(ok, info)`` where ``info`` is :func:`video_info`'s result.
    """
    info = video_info(video)
    if info is None or info["frames"] <= 0:
        return False, info
    for key in ("width", "height", "frames"):
        if unit.get(key) is not None and int(unit[key]) != info[key]:
            return False, info
    return True, info


class GpuMemSampler:
    """Samples ``nvidia-smi`` GPU memory in a background thread while a step runs.

    A render whose device memory climbs frame after frame is a leak that ends in "System is out
    of GPU and shared host memory"; the peak and a short series make that visible in the log.
    """

    def __init__(self, interval_s: float = 10.0, max_points: int = 60) -> None:
        self.interval_s = interval_s
        self.max_points = max_points
        self.samples: list[tuple[float, int]] = []
        self.total_mib: int | None = None
        self._stop = threading.Event()
        self._t0 = time.monotonic()
        self._thread: threading.Thread | None = None

    @staticmethod
    def query() -> tuple[int, int] | None:
        """``(used, total)`` MiB of GPU 0, or None without a working ``nvidia-smi``."""
        try:
            res = subprocess.run(
                [
                    "nvidia-smi",
                    "--query-gpu=memory.used,memory.total",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                timeout=20,
            )
            used, total = (int(float(x)) for x in res.stdout.splitlines()[0].split(","))
        except (OSError, subprocess.SubprocessError, ValueError, IndexError):
            return None
        return (used, total) if res.returncode == 0 else None

    def _run(self) -> None:
        while not self._stop.is_set():
            got = self.query()
            if got is None:
                return
            self.samples.append((round(time.monotonic() - self._t0, 1), got[0]))
            self.total_mib = got[1]
            self._stop.wait(self.interval_s)

    def __enter__(self) -> GpuMemSampler:
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=30)

    def to_dict(self) -> dict[str, Any] | None:
        """Peak/last/total MiB and an evenly thinned ``[seconds, MiB]`` series."""
        if not self.samples:
            return None
        step = max(1, -(-len(self.samples) // self.max_points))
        return {
            "peak_mib": max(m for _, m in self.samples),
            "last_mib": self.samples[-1][1],
            "total_mib": self.total_mib,
            "series": [list(x) for x in self.samples[::step]],
        }


def publish_render(work_dir: Path, render_dir: Path, root: str) -> int:
    """Copy a finished scratch render onto the PVC, ``render.json`` last.

    The engine renders into node-local scratch (PNG/EXR frames written straight to CephFS cost
    6-21 s per 1024 px frame in the 2026-09-15 proof run); only the final products are copied.
    ``render.json`` goes last, so a copy interrupted part-way never reads as complete.

    Args:
        work_dir: The engine's scratch ``--out`` directory.
        render_dir: The unit's ``render_dir`` on the PVC.
        root: Route root (``render_dir`` must be inside it).

    Returns:
        Number of files published.
    """
    clean_partial(render_dir, root, keep=("probe",))
    render_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(
        (f for f in work_dir.iterdir() if f.is_file()), key=lambda f: f.name == "render.json"
    )
    for f in files:
        tmp = render_dir / f".{f.name}.partial"
        shutil.copyfile(f, tmp)
        os.replace(tmp, render_dir / f.name)
    return len(files)


def clean_partial(out_dir: Path, root: str, keep: tuple[str, ...] = ()) -> int:
    """Delete what an interrupted render left in its output directory.

    Args:
        out_dir: The engine's ``--out`` directory.
        root: Route root; refuses to delete anything that is not strictly inside it.
        keep: Entry names to leave in place (the ``probe/`` subdirectory of a production dir).

    Returns:
        Number of top-level entries removed.

    Raises:
        ValueError: When ``out_dir`` is not inside ``root``.
    """
    target, base = out_dir.resolve(), Path(root).resolve()
    if base not in target.parents:
        raise ValueError(f"refusing to clean {target}: not inside {base}")
    if not target.is_dir():
        return 0
    removed = 0
    for entry in target.iterdir():
        if entry.name in keep:
            continue
        if entry.is_dir() and not entry.is_symlink():
            shutil.rmtree(entry)
        else:
            entry.unlink()
        removed += 1
    return removed


def render_unit(unit: dict[str, Any], s: Settings, env: dict[str, str]) -> dict[str, Any]:
    """Render, gate and (when the sample is complete) sheet one (sample, domain) unit.

    A unit is complete only when ``render.json`` says ``complete``, ``video.mp4`` probes at the
    unit's native size and frame count, and the gate file parses. Anything short of that is
    re-done: a verified render with a missing or corrupt gate is re-gated, anything else has its
    output directory cleaned (``probe/`` kept) and is rendered again.
    """
    rec: dict[str, Any] = {"unit": unit["id"]}
    out_dir = Path(unit["render_dir"]) / "probe" if s.probe else Path(unit["render_dir"])
    logs = unit_logs(s, unit)
    render_json = out_dir / "render.json"
    video = out_dir / "video.mp4"
    gate_path = Path(unit["gate"])
    rj = read_json(render_json)
    render_complete = False
    if not s.probe and rj and rj.get("status") == "complete":
        render_complete, info = verify_video(unit, video)
        if not render_complete:
            rec["resume"] = {
                "reason": "render.json complete but video.mp4 unverified",
                "video": info,
            }

    if s.probe:
        if not s.overwrite and (out_dir / "probe_last.png").exists():
            rec["outcome"] = "skipped"
            return rec
    elif not s.overwrite and render_complete:
        gate = read_json(gate_path)
        if gate is not None:
            rec["outcome"] = "skipped"
            rec["gate_verdict"] = gate_verdict(gate)
            return rec

    plan_path = Path(unit["plan"])
    if not plan_path.exists():
        blocked = read_json(plan_path.parent / "blocked.json")
        if blocked is not None:
            rec["outcome"] = "blocked"
            rec["plan_status"] = blocked.get("status", "blocked")
            rec["plan_reasons"] = blocked.get("reasons")
        else:
            rec["outcome"] = "missing_plan"
        return rec
    plan = read_json(plan_path)
    if plan is None:
        rec["outcome"] = "invalid_plan"
        return rec
    if plan.get("status") not in s.plan_statuses:
        rec["outcome"] = "not_renderable"
        rec["plan_status"] = plan.get("status")
        rec["plan_reasons"] = plan.get("reasons") or plan.get("status_reasons")
        return rec
    if not script_present(s, "engine"):
        rec["outcome"] = "missing_script"
        rec["missing"] = SCRIPT_OF["engine"]
        return rec

    if render_complete and not s.overwrite and not s.probe:
        rec["engine"] = "reused"
    else:
        if not s.probe:
            gate_path.unlink(missing_ok=True)  # a gate of an earlier render must not outlive it
        removed = clean_partial(out_dir, s.root, keep=() if s.probe else ("probe",))
        if removed:
            rec["cleaned_entries"] = removed
        work_dir = out_dir
        if s.scratch is not None and not s.probe:
            work_dir = s.scratch / str(unit["id"]).replace("/", "__")
            shutil.rmtree(work_dir, ignore_errors=True)
            work_dir.mkdir(parents=True)
            rec["scratch"] = str(work_dir)
        timeout = max(s.engine_timeout_min, s.engine_timeout_per_frame * int(unit.get("frames", 1)))
        cmd = engine_cmd(unit, s, str(work_dir))
        sampler = GpuMemSampler()
        if s.device != "cpu":
            with sampler:
                step = run_step("engine", cmd, timeout, logs / "engine.log", env)
        else:
            step = run_step("engine", cmd, timeout, logs / "engine.log", env)
        rec["engine"] = step.to_dict()
        if sampler.to_dict():
            rec["gpu_mem"] = sampler.to_dict()
        rj = read_json(work_dir / "render.json")
        if step.timed_out:
            rec["outcome"] = "engine_timeout"
            return rec
        if step.rc != 0:
            rec["outcome"] = "engine_failed"
            return rec
        want = {"complete", "probe", "probe_complete"} if s.probe else {"complete"}
        if not rj or rj.get("status") not in want:
            rec["outcome"] = "engine_incomplete"
            rec["render_status"] = rj.get("status") if rj else None
            return rec
        if not s.probe:
            ok, info = verify_video(unit, work_dir / "video.mp4")
            rec["video"] = info
            if not ok:
                rec["outcome"] = "engine_incomplete"
                rec["render_status"] = "video_unverified"
                return rec
            if work_dir != out_dir:
                t_pub = time.monotonic()
                rec["published_files"] = publish_render(work_dir, out_dir, s.root)
                rec["publish_seconds"] = round(time.monotonic() - t_pub, 2)
                ok, info = verify_video(unit, video)
                if not ok:
                    rec["outcome"] = "publish_failed"
                    rec["video_published"] = info
                    return rec
                shutil.rmtree(work_dir, ignore_errors=True)
    if rj:
        rec["device"] = rj.get("device")
        rec["gpu_name"] = rj.get("gpu_name")
        dev = str(rj.get("device") or "").lower()
        if s.device != "cpu" and dev and "cpu" in dev and "gpu" not in dev:
            rec["device_warning"] = f"requested {s.device}, render.json device {rj.get('device')}"
        timings = rj.get("timings") or {}
        if timings:
            rec["render_timings"] = timings

    if s.probe:
        rec["outcome"] = "complete"
        return rec

    if not script_present(s, "gate"):
        rec["outcome"] = "missing_script"
        rec["missing"] = SCRIPT_OF["gate"]
        return rec
    gate_path.parent.mkdir(parents=True, exist_ok=True)
    gate_path.unlink(missing_ok=True)  # corrupt leftovers must not read as a result
    cmd = format_cmd(s.commands["gate"], values_for(unit, s, render_dir=str(out_dir)))
    step = run_step("gate", cmd, s.step_timeout, logs / "gate.log", env)
    rec["gate"] = step.to_dict()
    gate = read_json(gate_path)
    if gate is None:
        rec["outcome"] = "gate_error"
        return rec
    rec["gate_verdict"] = gate_verdict(gate)
    rec["outcome"] = "complete"

    if s.sheets and script_present(s, "sheets"):
        gates_dir = gate_path.parent
        if all((gates_dir / f"{d}.json").exists() for d in range(DOMAINS_PER_SAMPLE)):
            cmd = format_cmd(s.commands["sheets"], values_for(unit, s))
            rec["sheets"] = run_step(
                "sheets", cmd, s.step_timeout, logs / "sheets.log", env
            ).to_dict()
    return rec


def state_unit(unit: dict[str, Any], s: Settings, env: dict[str, str]) -> dict[str, Any]:
    """Extract state and compile plans for one sample."""
    rec: dict[str, Any] = {"unit": unit["id"]}
    logs = unit_logs(s, unit)
    state = Path(unit["state"])
    if s.overwrite or not state.exists():
        if not script_present(s, "extract"):
            rec["outcome"] = "missing_script"
            rec["missing"] = SCRIPT_OF["extract"]
            return rec
        state.parent.mkdir(parents=True, exist_ok=True)
        cmd = format_cmd(s.commands["extract"], values_for(unit, s))
        # extract_state.py keeps an existing state.json unless told otherwise, so an overwrite
        # run that does not forward the flag silently reuses the old state (2026-09-15: two
        # "--overwrite" state jobs left all 500 states from an older extractor in place).
        if s.overwrite and "--overwrite" not in cmd:
            cmd.append("--overwrite")
        step = run_step("extract", cmd, s.step_timeout, logs / "extract.log", env)
        rec["extract"] = step.to_dict()
        if step.rc != 0 or not state.exists():
            rec["outcome"] = "extract_failed"
            return rec
    else:
        rec["extract"] = "reused"
    sj = read_json(state) or {}
    rec["roundtrip_pass"] = (sj.get("roundtrip") or {}).get("pass")

    card = values_for(unit, s)["card"]
    if not card or not Path(card).exists():
        rec["outcome"] = "state_only_no_card"
        return rec
    plans_dir = Path(unit["plans_dir"])
    if not s.overwrite and all(
        (plans_dir / f"{d}.json").exists() for d in range(DOMAINS_PER_SAMPLE)
    ):
        rec["compile"] = "reused"
        rec["outcome"] = "complete"
        return rec
    if not script_present(s, "compile"):
        rec["outcome"] = "missing_script"
        rec["missing"] = SCRIPT_OF["compile"]
        return rec
    plans_dir.mkdir(parents=True, exist_ok=True)
    cmd = format_cmd(s.commands["compile"], values_for(unit, s))
    step = run_step("compile", cmd, s.step_timeout, logs / "compile.log", env)
    rec["compile"] = step.to_dict()
    n_plans = sum((plans_dir / f"{d}.json").exists() for d in range(DOMAINS_PER_SAMPLE))
    rec["plans"] = n_plans
    rec["outcome"] = (
        "complete" if step.rc == 0 and n_plans == DOMAINS_PER_SAMPLE else "compile_failed"
    )
    return rec


def load_units(args: argparse.Namespace) -> tuple[list[dict[str, Any]], str, str]:
    """Resolve the unit list, stage and shard name from the CLI.

    Returns:
        ``(units, stage, shard_name)``.

    Raises:
        SystemExit: With code 2 on any configuration inconsistency.
    """
    if args.units_file:
        data = json.loads(Path(args.units_file).read_text())
        units = data if isinstance(data, list) else data.get("units", [])
        stages = {u.get("stage") for u in units if u.get("stage")}
        stage = args.stage or (stages.pop() if len(stages) == 1 else "render")
        name = args.shard_name or (data.get("name") if isinstance(data, dict) else None)
        name = name or Path(args.units_file).stem
        return units, stage, name
    stage = args.stage or "render"
    index = args.shard_index
    if index is None and os.environ.get("JOB_COMPLETION_INDEX") is not None:
        index = int(os.environ["JOB_COMPLETION_INDEX"])
    if index is None:
        logger.error("no --shard-index and no $JOB_COMPLETION_INDEX")
        raise SystemExit(2)
    doc = json.loads(Path(args.units_json).read_text())
    block = doc.get(stage)
    if not block:
        logger.error("units file %s has no %r block", args.units_json, stage)
        raise SystemExit(2)
    expected = args.num_shards or (
        int(os.environ["B500_NUM_SHARDS"]) if os.environ.get("B500_NUM_SHARDS") else None
    )
    if expected is not None and expected != block["num_shards"]:
        logger.error(
            "units.json has %d %s shards but the job expects %d",
            block["num_shards"],
            stage,
            expected,
        )
        raise SystemExit(2)
    if not 0 <= index < block["num_shards"]:
        logger.error("shard index %d out of range 0..%d", index, block["num_shards"] - 1)
        raise SystemExit(2)
    units = [u for u in block["units"] if u["shard"] == index]
    return units, stage, args.shard_name or f"{stage}-{index:03d}"


def gpu_names() -> list[str]:
    """GPU names from ``nvidia-smi -L`` (empty when there is no usable GPU)."""
    try:
        res = subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return []
    return (
        [ln.strip() for ln in res.stdout.splitlines() if ln.startswith("GPU")]
        if res.returncode == 0
        else []
    )


def append_jsonl(path: Path, rec: dict[str, Any]) -> None:
    """Append one record and flush it to disk."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as fh:
        fh.write(json.dumps(rec, default=str) + "\n")
        fh.flush()
        os.fsync(fh.fileno())


def build_parser() -> argparse.ArgumentParser:
    """CLI definition."""
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    src = ap.add_mutually_exclusive_group()
    src.add_argument("--units-json", default=f"{PVC_ROOT}/units/units.json")
    src.add_argument(
        "--units-file", help="run every unit in this file (a shard list or a JSON list)"
    )
    ap.add_argument("--shard-index", type=int, default=None, help="default: $JOB_COMPLETION_INDEX")
    ap.add_argument(
        "--num-shards", type=int, default=None, help="default: $B500_NUM_SHARDS; must match"
    )
    ap.add_argument("--shard-name", default=None)
    ap.add_argument("--stage", choices=("render", "state"), default=None)
    ap.add_argument("--root", default=PVC_ROOT)
    ap.add_argument("--bench", default=PVC_BENCH, help="bench root (make_sheets --bench)")
    ap.add_argument("--src", type=Path, default=SRC_ROOT)
    ap.add_argument("--log-dir", default=None, help="default: <root>/logs")
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--blender", default=os.environ.get("B500_BLENDER", BLENDER))
    ap.add_argument("--assets-root", default=ASSETS)
    ap.add_argument("--device", choices=("optix", "cuda", "cpu"), default="optix")
    ap.add_argument("--samples", type=int, default=None, help="override Cycles samples")
    ap.add_argument("--threads", type=int, default=0, help="Blender -t; 0 leaves Blender's default")
    ap.add_argument(
        "--probe", action="store_true", help="engine --probe into <render_dir>/probe; no gate"
    )
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument(
        "--scratch",
        default=os.environ.get("B500_SCRATCH") or None,
        help="node-local directory the engine renders into before the finished video, idpass "
        "and render.json are copied to render_dir (default: $B500_SCRATCH; unset renders "
        "straight into render_dir). Not used with --probe",
    )
    ap.add_argument(
        "--plan-status",
        action="append",
        default=None,
        help="plan status the engine may render (repeatable; default: ready). Units whose plan "
        "has another status are logged as not_renderable and not attempted",
    )
    ap.add_argument("--no-sheets", action="store_true")
    ap.add_argument("--engine-timeout-min", type=float, default=1800.0)
    ap.add_argument("--engine-timeout-per-frame", type=float, default=45.0)
    ap.add_argument("--step-timeout", type=float, default=1800.0)
    ap.add_argument(
        "--engine-arg", action="append", default=[], help="extra engine arg (repeatable)"
    )
    ap.add_argument(
        "--commands-json", help="JSON {step: [argv template]} overriding DEFAULT_COMMANDS"
    )
    ap.add_argument("--require-gpu", action="store_true", help="exit 4 when nvidia-smi sees no GPU")
    ap.add_argument("--max-fail-frac", type=float, default=0.5)
    ap.add_argument("--limit", type=int, default=0, help="stop after this many attempted units")
    ap.add_argument("--dry-run", action="store_true", help="list the units and exit")
    return ap


def main(argv: list[str] | None = None) -> int:
    """Run a shard; returns the process exit code."""
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    units, stage, name = load_units(args)
    commands = dict(DEFAULT_COMMANDS)
    if args.commands_json:
        commands.update(json.loads(Path(args.commands_json).read_text()))
    s = Settings(
        src=args.src.resolve(),
        root=args.root,
        bench=args.bench,
        python=args.python,
        blender=args.blender,
        assets=args.assets_root,
        device=args.device,
        samples=args.samples,
        threads=args.threads,
        probe=args.probe,
        overwrite=args.overwrite,
        sheets=not args.no_sheets,
        engine_timeout_min=args.engine_timeout_min,
        engine_timeout_per_frame=args.engine_timeout_per_frame,
        step_timeout=args.step_timeout,
        extra_engine_args=args.engine_arg,
        log_dir=Path(args.log_dir or f"{args.root}/logs"),
        commands=commands,
        plan_statuses=tuple(args.plan_status or RENDERABLE_PLAN_STATUSES),
        scratch=Path(args.scratch) if args.scratch else None,
    )
    log_path = s.log_dir / f"{name}.jsonl"
    logger.info(
        "shard %s stage %s: %d units, src %s, log %s", name, stage, len(units), s.src, log_path
    )
    if args.dry_run:
        for u in units:
            print(u["id"], u.get("cost"))
        return 0

    if stage == "render" and not s.probe and ffprobe_exe() is None:
        logger.error("ffprobe not found: render units cannot be verified (install ffmpeg)")
        return 2
    host = socket.gethostname()
    gpus: list[str] = []
    if stage == "render" and s.device != "cpu":
        gpus = gpu_names()
        logger.info("GPUs: %s", gpus or "none")
        if args.require_gpu and not gpus:
            append_jsonl(
                log_path, {"ts": time.time(), "shard": name, "host": host, "event": "no_gpu"}
            )
            return 4
    append_jsonl(
        log_path,
        {
            "ts": time.time(),
            "shard": name,
            "host": host,
            "node": os.environ.get("NODE_NAME"),
            "event": "start",
            "stage": stage,
            "units": len(units),
            "gpus": gpus,
            "src": str(s.src),
        },
    )
    env = child_env(s)
    counts: dict[str, int] = {}
    attempted = failed = 0
    t_shard = time.monotonic()
    for i, unit in enumerate(units):
        t0 = time.monotonic()
        try:
            rec = render_unit(unit, s, env) if stage == "render" else state_unit(unit, s, env)
        except Exception as exc:  # one broken unit must never abort the shard
            logger.exception("unit %s raised", unit.get("id"))
            rec = {
                "unit": unit.get("id"),
                "outcome": "error",
                "error": f"{type(exc).__name__}: {exc}",
            }
        outcome = rec.get("outcome", "error")
        counts[outcome] = counts.get(outcome, 0) + 1
        if outcome not in NOT_ATTEMPTED:
            attempted += 1
            failed += outcome in FAILED
        rec.update(
            {
                "ts": time.time(),
                "shard": name,
                "host": host,
                "stage": stage,
                "index": i,
                "cost": unit.get("cost"),
                "frames": unit.get("frames"),
                "total_seconds": round(time.monotonic() - t0, 2),
            }
        )
        append_jsonl(log_path, rec)
        logger.info(
            "[%d/%d] %s -> %s (%.1fs)",
            i + 1,
            len(units),
            unit.get("id"),
            outcome,
            rec["total_seconds"],
        )
        if args.limit and attempted >= args.limit:
            break
    frac = failed / attempted if attempted else 0.0
    summary = {
        "ts": time.time(),
        "shard": name,
        "host": host,
        "event": "end",
        "counts": counts,
        "attempted": attempted,
        "failed": failed,
        "fail_frac": round(frac, 4),
        "seconds": round(time.monotonic() - t_shard, 1),
    }
    append_jsonl(log_path, summary)
    logger.info("shard %s done: %s", name, counts)
    return 3 if attempted and frac > args.max_fail_frac else 0


if __name__ == "__main__":
    sys.exit(main())
