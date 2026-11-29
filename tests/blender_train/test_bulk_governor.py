"""Bulk worker utilisation governor, hang watchdog and manifest sizing (Nautilus policy)."""

from __future__ import annotations

import importlib.util
import json
import sys
import time
from pathlib import Path

import pytest

from think_gen.blender_train import cluster

ROOT = Path(__file__).resolve().parents[2]


def _worker(monkeypatch: pytest.MonkeyPatch, **env: str):
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    path = ROOT / "src/think_gen/blender_train/bulk_worker.py"
    spec = importlib.util.spec_from_file_location("bulk_worker_t", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["bulk_worker_t"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_governor_waits_a_full_window(monkeypatch: pytest.MonkeyPatch) -> None:
    w = _worker(monkeypatch, GOV_WINDOW_S="1200")
    assert w.governor_decision(10, 5, 8, 0.3, 0.3, 20000, 600) == "hold"
    assert w.governor_decision(None, 5, 8, 0.3, 0.3, 20000, 5000) == "hold"


def test_governor_adds_then_drains(monkeypatch: pytest.MonkeyPatch) -> None:
    w = _worker(monkeypatch, GOV_TARGET="60", GOV_FLOOR="45")
    assert w.governor_decision(50, 5, 8, 0.4, 0.3, 20000, 1300) == "add"
    assert w.governor_decision(70, 5, 8, 0.4, 0.3, 20000, 1300) == "hold"
    # at the cap: under the floor drains, between floor and target holds
    assert w.governor_decision(30, 8, 8, 0.4, 0.3, 20000, 1300) == "drain"
    assert w.governor_decision(50, 8, 8, 0.4, 0.3, 20000, 1300) == "hold"
    # no headroom (CPU, memory or GPU memory) counts as the cap
    assert w.governor_decision(30, 5, 8, 0.9, 0.3, 20000, 1300) == "drain"
    assert w.governor_decision(30, 5, 8, 0.4, 0.7, 20000, 1300) == "drain"
    assert w.governor_decision(30, 5, 8, 0.4, 0.3, 2000, 1300) == "drain"


def test_lifetime_mean_counts_startup_as_idle(monkeypatch: pytest.MonkeyPatch) -> None:
    w = _worker(monkeypatch, POD_T0=str(time.time() - 100))
    g = w.GpuSampler()
    t = time.time()
    g.samples, g.times = [80.0] * 20, [t + 5 * i for i in range(20)]
    # 100 s of start-up = 20 idle 5-s samples, then 20 samples at 80 %
    assert g.lifetime_mean() == pytest.approx(40.0, abs=0.5)
    assert g.window_mean(10**6) == 80.0


def test_hung_blender_is_killed(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    w = _worker(monkeypatch, HANG_S="2")
    out = tmp_path / "out"
    out.mkdir()
    blog = tmp_path / "b.log"
    t0 = time.time()
    with pytest.raises(w.GpuFault):
        w.run_blender(["sleep", "300"], blog, out)
    assert time.time() - t0 < 120


def test_quiet_success_returns_rc(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    w = _worker(monkeypatch, HANG_S="900")
    assert w.run_blender(["true"], tmp_path / "b.log", tmp_path) == 0
    assert w.run_blender(["false"], tmp_path / "b.log", tmp_path) == 1


def test_bulk_manifest_meets_policy() -> None:
    m = cluster.bulk_manifest("r", "0" * 64, pods=4)
    c = m["spec"]["template"]["spec"]["containers"][0]
    assert c["resources"]["requests"] == c["resources"]["limits"]
    env = {e["name"]: e.get("value") for e in c["env"]}
    assert env["LANES"] == "5" and env["MAX_LANES"] == "8"
    assert float(env["REQ_CPU"]) == 8.0 and float(env["REQ_MEM_GIB"]) == 12.0
    exprs = m["spec"]["template"]["spec"]["affinity"]["nodeAffinity"][
        "requiredDuringSchedulingIgnoredDuringExecution"
    ]["nodeSelectorTerms"][0]["matchExpressions"]
    assert {"key": "nvidia.com/gpu.memory", "operator": "Gt", "values": ["22000"]} in exprs
    assert "tolerations" not in m["spec"]["template"]["spec"]
    assert "priorityClassName" not in m["spec"]["template"]["spec"]
    assert "POD_T0" in cluster.BULK_POD_SCRIPT


def test_worker_patch_replaces_only_the_worker(tmp_path: Path) -> None:
    import io
    import tarfile

    spec = importlib.util.spec_from_file_location(
        "patch_bundle_t", ROOT / "scripts/blender_train/patch_bundle.py"
    )
    pb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pb)
    tree = tmp_path / "src" / "think_gen" / "blender_train"
    (tree / "blender").mkdir(parents=True)
    (tree / "bulk_worker.py").write_text("old worker\n")
    (tree / "blender" / "design.py").write_text("design v1\n")
    base, _ = cluster.source_bundle(tmp_path)
    w = "src/think_gen/blender_train/bulk_worker.py"
    new = pb.patch(base, {w: b"new worker\n"})

    def members(b: bytes) -> dict[str, bytes]:
        t = tarfile.open(fileobj=io.BytesIO(b), mode="r:gz")
        return {m.name: t.extractfile(m).read() for m in t.getmembers() if m.isfile()}

    old_m, new_m = members(base), members(new)
    assert new_m[w] == b"new worker\n"
    assert {k: v for k, v in new_m.items() if k != w} == {k: v for k, v in old_m.items() if k != w}
    with pytest.raises(SystemExit):
        pb.patch(base, {"src/think_gen/blender_train/extra.py": b"x"})


def _fake_run(tmp_path: Path, n: int) -> Path:
    run = tmp_path / "runs" / "r"
    (run / "jobs").mkdir(parents=True)
    for i in range(n):
        (run / "jobs" / f"{i:05d}_G-1_{i:03d}.jsonl.gz").write_bytes(b"")
    return run


def test_main_drains_all_shards(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    run = _fake_run(tmp_path, 3)
    w = _worker(monkeypatch, REMOTE=str(tmp_path), RUN_NAME="r", LANES="1", NODE_NAME="n1")

    def render(run_, stem, lane, gpu):
        return {"stem": stem, "hb": w.Heartbeat(run_ / "claims" / stem / "hb"), "run": run_}

    def finalize(ctx):
        (ctx["run"] / "done").mkdir(exist_ok=True)
        (ctx["run"] / "done" / f"{ctx['stem']}.json").write_text("{}\n")

    monkeypatch.setattr(w, "render", render)
    monkeypatch.setattr(w, "finalize", finalize)
    w.main()
    assert len(list((run / "done").glob("*.json"))) == 3
    assert json.loads((run / "podstats" / f"{w.POD}.json").read_text())["state"] == "exit"


def test_gpu_fault_exits_nonzero(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _fake_run(tmp_path, 2)
    w = _worker(monkeypatch, REMOTE=str(tmp_path), RUN_NAME="r", LANES="1", NODE_NAME="n1")

    def render(run_, stem, lane, gpu):
        (run_ / "badnodes").mkdir(exist_ok=True)
        (run_ / "badnodes" / "n1").write_text("x")
        raise w.GpuFault("hung")

    monkeypatch.setattr(w, "render", render)
    with pytest.raises(SystemExit) as e:
        w.main()
    assert e.value.code == 3
    # the next pod on that node refuses work at once
    w2 = _worker(monkeypatch, REMOTE=str(tmp_path), RUN_NAME="r", NODE_NAME="n1")
    monkeypatch.setattr(w2.time, "sleep", lambda s: None)
    with pytest.raises(SystemExit):
        w2.main()


def test_memory_is_working_set_not_page_cache(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    w = _worker(monkeypatch)
    (tmp_path / "memory.current").write_text(f"{11 * 2**30}\n")
    (tmp_path / "memory.stat").write_text(f"anon {4 * 2**30}\ninactive_file {6 * 2**30}\n")
    files = ((str(tmp_path / "memory.current"), str(tmp_path / "memory.stat"), "inactive_file"),)
    assert w.cgroup_mem_bytes(files) == 5 * 2**30
    assert w.cgroup_mem_bytes(((str(tmp_path / "missing"), "", "x"),)) is None


def test_drain_aborts_render_and_releases_the_shard(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    w = _worker(monkeypatch, HANG_S="900")
    out = tmp_path / "out"
    out.mkdir()
    w.DRAIN.set()
    t0 = time.time()
    with pytest.raises(w.Aborted):
        w.run_blender(["sleep", "300"], tmp_path / "b.log", out)
    assert time.time() - t0 < 60


def test_fill_lane_takes_the_fill_run_first(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    run = _fake_run(tmp_path, 2)
    fill = tmp_path / "runs" / "f"
    (fill / "jobs").mkdir(parents=True)
    for i in range(3):
        (fill / "jobs" / f"{i:05d}_O-10_{i:03d}.jsonl.gz").write_bytes(b"")
    for r in (run, fill):
        (r / "bundle.txt").write_text("d" * 64 + "\n")
    w = _worker(
        monkeypatch, REMOTE=str(tmp_path), RUN_NAME="r", LANES="1", NODE_NAME="n1",
        FILL_RUN="f", FILL_LANES="1", DESIGN_BUNDLE="d" * 64,
    )  # fmt: skip
    order: list[str] = []

    def render(run_, stem, lane, gpu):
        order.append(f"{run_.name}/{stem}")
        return {"stem": stem, "hb": w.Heartbeat(run_ / "claims" / stem / "hb"), "run": run_}

    def finalize(ctx):
        (ctx["run"] / "done").mkdir(exist_ok=True)
        (ctx["run"] / "done" / f"{ctx['stem']}.json").write_text("{}\n")

    monkeypatch.setattr(w, "render", render)
    monkeypatch.setattr(w, "finalize", finalize)
    w.main()
    assert len(list((fill / "done").glob("*.json"))) == 3
    assert len(list((run / "done").glob("*.json"))) == 2
    # with a different design bundle the fill run is refused
    (fill / "bundle.txt").write_text("e" * 64 + "\n")
    w2 = _worker(
        monkeypatch, REMOTE=str(tmp_path), RUN_NAME="r", FILL_RUN="f", FILL_LANES="1",
        DESIGN_BUNDLE="d" * 64,
    )  # fmt: skip
    assert w2.fill_run(run) is None


def _start_failure_setup(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, log_text: str):
    """One shard whose Blender exits 1 before any clip, writing ``log_text`` to its log."""
    import gzip
    import types

    run = tmp_path / "runs" / "r"
    (run / "jobs").mkdir(parents=True)
    stem = "00000_G-1_000"
    rec = {"design": "G-1", "record": {"family": "G-1", "clip_id": "00000001"}, "seed": 1}
    with gzip.open(run / "jobs" / f"{stem}.jsonl.gz", "wt") as f:
        f.write(json.dumps(rec) + "\n")
    (run / "claims" / stem).mkdir(parents=True)
    w = _worker(monkeypatch, REMOTE=str(tmp_path), RUN_NAME="r", NODE_NAME="n1",
                BLENDER_THREADS="1", SIZE="64", SPP="1")  # fmt: skip
    monkeypatch.setattr(w, "W", tmp_path / "bt")

    def fake_blender(cmd: list, blog: Path, out: Path) -> int:
        blog.write_text(log_text)
        return 1

    monkeypatch.setattr(w, "run_blender", fake_blender)
    return w, run, stem, types.SimpleNamespace(samples=[], gpu_name="X")


def test_broken_driver_is_a_node_fault_not_an_empty_done(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    w, run, stem, gpu = _start_failure_setup(
        monkeypatch, tmp_path, "CUDA cuInit: Driver not initialized\nError: no device\n"
    )
    with pytest.raises(w.GpuFault):
        w.render(run, stem, 0, gpu)
    assert (run / "badnodes" / "n1").exists()
    assert not (run / "claims" / stem).exists()  # released for another node
    assert not (run / "done").exists()


def test_blender_start_failure_releases_shard_without_node_mark(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    w, run, stem, gpu = _start_failure_setup(monkeypatch, tmp_path, "Segmentation fault\n")
    with pytest.raises(w.StartFailure):
        w.render(run, stem, 0, gpu)
    assert not (run / "badnodes").exists()
    assert not (run / "claims" / stem).exists()
    assert not (run / "done").exists()


def test_shard_renders_in_fresh_blender_chunks(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """CLIPS_PER_BLENDER=2 over 5 clips runs Blender 3 times (2, 2, 1 clips), one shard log."""
    import gzip
    import types

    run = tmp_path / "runs" / "r"
    (run / "jobs").mkdir(parents=True)
    stem = "00000_G-1_000"
    with gzip.open(run / "jobs" / f"{stem}.jsonl.gz", "wt") as f:
        for i in range(5):
            rec = {"design": "G-1", "record": {"family": "G-1", "clip_id": f"{i:08d}"}, "seed": i}
            f.write(json.dumps(rec) + "\n")
    (run / "claims" / stem).mkdir(parents=True)
    w = _worker(monkeypatch, REMOTE=str(tmp_path), RUN_NAME="r", NODE_NAME="n1",
                BLENDER_THREADS="1", SIZE="64", SPP="1", CLIPS_PER_BLENDER="2")  # fmt: skip
    monkeypatch.setattr(w, "W", tmp_path / "bt")
    calls: list[list[str]] = []

    def fake_blender(cmd: list, blog: Path, out: Path) -> int:
        part = Path(cmd[cmd.index("--jobs") + 1])
        ids = [json.loads(x)["record"]["clip_id"] for x in part.read_text().splitlines()]
        calls.append(ids)
        for c in ids:
            (out / f"G-1_{c}").mkdir(parents=True, exist_ok=True)
            (out / f"G-1_{c}" / "manifest.json").write_text("{}")
        blog.write_text(f"part {len(calls)}\n")
        return 0

    monkeypatch.setattr(w, "run_blender", fake_blender)
    ctx = w.render(run, stem, 0, types.SimpleNamespace(samples=[], gpu_name="X"))
    ctx["hb"].stop.set()
    assert [len(c) for c in calls] == [2, 2, 1]
    assert sum(calls, []) == [f"{i:08d}" for i in range(5)]
    assert ctx["rc"] == 0 and len(ctx["records"]) == 5
    assert ctx["blog"].read_text() == "part 1\npart 2\npart 3\n"
    assert [json.loads(x)["seed"] for x in ctx["jobs"].read_text().splitlines()] == list(range(5))
