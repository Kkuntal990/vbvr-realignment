"""Shard runner behaviour with stub engine/gate/extract/compile commands (no Blender)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "bench500"))

import run_shard as rs  # noqa: E402

STUB = r"""
import json, os, sys, time
args = sys.argv[1:]
step = args[0]
kv = {args[i]: args[i + 1] for i in range(1, len(args) - 1) if args[i].startswith("--")}
mode = os.environ.get("STUB_MODE_" + step.upper(), "ok")
with open(os.environ["STUB_CALLS"], "a") as fh:
    fh.write(step + " " + " ".join(args[1:]) + "\n")
if mode == "fail":
    print("boom from", step, file=sys.stderr)
    sys.exit(7)
if mode == "hang":
    time.sleep(30)
if step == "engine":
    os.makedirs(kv["--out"], exist_ok=True)
    status = "incomplete" if mode == "incomplete" else "complete"
    frames = int(os.environ.get("STUB_VIDEO_FRAMES", "3"))
    json.dump({"width": 64, "height": 64, "frames": frames},
              open(os.path.join(kv["--out"], "video.mp4"), "w"))
    json.dump({"status": status, "device": "optix", "gpu_name": "Fake"},
              open(os.path.join(kv["--out"], "render.json"), "w"))
elif step == "gate":
    os.makedirs(os.path.dirname(kv["--out"]), exist_ok=True)
    json.dump({"schema": "bench500-gate/v1", "verdict": "FAIL", "failed": ["colour"]},
              open(kv["--out"], "w"))
elif step == "extract":
    os.makedirs(kv["--out"], exist_ok=True)
    json.dump({"roundtrip": {"pass": True}}, open(os.path.join(kv["--out"], "state.json"), "w"))
elif step == "compile":
    os.makedirs(kv["--out"], exist_ok=True)
    for d in range(5):
        open(os.path.join(kv["--out"], f"{d}.json"), "w").write("{}")
"""


def fake_video_info(path: Path) -> dict | None:
    """The stub engine writes its "video" as JSON; a real run uses ffprobe."""
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None


def setup(tmp_path: Path, monkeypatch) -> tuple[Path, Path]:
    monkeypatch.setattr(rs, "video_info", fake_video_info)
    monkeypatch.setattr(rs, "ffprobe_exe", lambda: "/usr/bin/ffprobe")
    stub = tmp_path / "stub.py"
    stub.write_text(STUB)
    calls = tmp_path / "calls.txt"
    monkeypatch.setenv("STUB_CALLS", str(calls))
    py = sys.executable
    commands = {
        "engine": [py, str(stub), "engine", "--plan", "{plan}", "--out", "{render_dir}"],
        "gate": [py, str(stub), "gate", "--render", "{render_dir}", "--out", "{gate}"],
        "extract": [py, str(stub), "extract", "--clip", "{clip}", "--out", "{state_dir}"],
        "compile": [py, str(stub), "compile", "--card", "{card}", "--out", "{plans_dir}"],
        "sheets": [py, str(stub), "sheets", "--family", "{family}", "--sample", "{sample}"],
    }
    cj = tmp_path / "commands.json"
    cj.write_text(json.dumps(commands))
    return cj, calls


def render_units(
    root: Path, n: int = 3, with_plans: bool = True, status: str = "ready"
) -> list[dict]:
    units = []
    for d in range(n):
        plan = root / "plans" / "G-1" / "00000" / f"{d}.json"
        if with_plans:
            plan.parent.mkdir(parents=True, exist_ok=True)
            plan.write_text(json.dumps({"schema": "bench500-plan/v1", "status": status}))
        units.append(
            {
                "id": f"G-1/00000/{d}",
                "stage": "render",
                "family": "G-1",
                "sample": "00000",
                "domain_index": d,
                "frames": 3,
                "width": 64,
                "height": 64,
                "cost": 10,
                "plan": str(plan),
                "state": str(root / "state/G-1/00000/state.json"),
                "render_dir": str(root / "renders/G-1/00000" / str(d)),
                "gate": str(root / "gates/G-1/00000" / f"{d}.json"),
            }
        )
    return units


def run(tmp_path: Path, cj: Path, units: list[dict], *extra: str) -> tuple[int, list[dict]]:
    uf = tmp_path / "units.json"
    uf.write_text(json.dumps({"name": "t-shard", "units": units}))
    logs = tmp_path / "logs"
    rc = rs.main(
        [
            "--units-file",
            str(uf),
            "--commands-json",
            str(cj),
            "--root",
            str(tmp_path),
            "--log-dir",
            str(logs),
            "--no-sheets",
            *extra,
        ]
    )
    lines = [json.loads(x) for x in (logs / "t-shard.jsonl").read_text().splitlines()]
    last_start = max(i for i, r in enumerate(lines) if r.get("event") == "start")
    return rc, lines[last_start:]  # the log appends across retries; keep this run only


def steps(calls: Path, step: str) -> int:
    """How many times a stub step was invoked."""
    return sum(1 for ln in calls.read_text().splitlines() if ln.split(" ", 1)[0] == step)


def outcomes(lines: list[dict]) -> list[str]:
    return [r["outcome"] for r in lines if "outcome" in r]


def test_render_then_skip_on_rerun(tmp_path: Path, monkeypatch) -> None:
    cj, calls = setup(tmp_path, monkeypatch)
    units = render_units(tmp_path)
    rc, lines = run(tmp_path, cj, units)
    assert rc == 0
    assert outcomes(lines) == ["complete"] * 3
    rec = lines[1]
    assert rec["gate_verdict"] == "FAIL[colour]"  # a failing gate is a result, not an error
    assert rec["engine"]["rc"] == 0 and rec["gpu_name"] == "Fake"
    assert lines[0]["event"] == "start" and lines[-1]["event"] == "end"
    rc, lines = run(tmp_path, cj, units)
    assert rc == 0 and outcomes(lines) == ["skipped"] * 3
    assert steps(calls, "engine") == 3  # nothing re-rendered


def test_missing_gate_reuses_complete_render(tmp_path: Path, monkeypatch) -> None:
    cj, calls = setup(tmp_path, monkeypatch)
    units = render_units(tmp_path, n=1)
    run(tmp_path, cj, units)
    Path(units[0]["gate"]).unlink()
    rc, lines = run(tmp_path, cj, units)
    assert outcomes(lines) == ["complete"]
    assert lines[1]["engine"] == "reused"
    assert steps(calls, "engine") == 1 and steps(calls, "gate") == 2


def test_one_failure_does_not_abort_the_shard(tmp_path: Path, monkeypatch) -> None:
    cj, _ = setup(tmp_path, monkeypatch)
    units = render_units(tmp_path, n=3)
    Path(units[1]["plan"]).unlink()
    rc, lines = run(tmp_path, cj, units)
    assert outcomes(lines) == ["complete", "missing_plan", "complete"]
    assert rc == 0  # 1/3 failed <= 0.5
    assert lines[-1]["failed"] == 1 and lines[-1]["attempted"] == 3


def test_systemic_failure_exits_3_with_stderr_tail(tmp_path: Path, monkeypatch) -> None:
    cj, _ = setup(tmp_path, monkeypatch)
    monkeypatch.setenv("STUB_MODE_ENGINE", "fail")
    rc, lines = run(tmp_path, cj, render_units(tmp_path, n=2))
    assert rc == 3
    assert outcomes(lines) == ["engine_failed"] * 2
    assert "boom from engine" in lines[1]["engine"]["stderr_tail"]
    assert Path(lines[1]["engine"]["log"]).exists()


def test_engine_incomplete_and_timeout(tmp_path: Path, monkeypatch) -> None:
    cj, _ = setup(tmp_path, monkeypatch)
    monkeypatch.setenv("STUB_MODE_ENGINE", "incomplete")
    _, lines = run(tmp_path, cj, render_units(tmp_path, n=1))
    assert outcomes(lines) == ["engine_incomplete"]
    monkeypatch.setenv("STUB_MODE_ENGINE", "hang")
    _, lines = run(
        tmp_path,
        cj,
        render_units(tmp_path, n=1),
        "--engine-timeout-min",
        "1",
        "--engine-timeout-per-frame",
        "0",
    )
    assert outcomes(lines) == ["engine_timeout"]
    assert lines[1]["engine"]["timed_out"] is True


def test_stale_gate_is_removed_before_rerender(tmp_path: Path, monkeypatch) -> None:
    cj, _ = setup(tmp_path, monkeypatch)
    units = render_units(tmp_path, n=1)
    gate = Path(units[0]["gate"])
    gate.parent.mkdir(parents=True)
    gate.write_text('{"verdict": "PASS"}')  # gate of an older render, render.json absent
    monkeypatch.setenv("STUB_MODE_GATE", "fail")
    _, lines = run(tmp_path, cj, units)
    assert outcomes(lines) == ["gate_error"]
    assert not gate.exists()


def test_state_stage_extracts_then_compiles_or_waits_for_card(tmp_path: Path, monkeypatch) -> None:
    cj, calls = setup(tmp_path, monkeypatch)
    src = tmp_path / "src"
    (src / "configs/bench500/families").mkdir(parents=True)
    (src / "configs/bench500/families/G-1.json").write_text("{}")
    units = []
    for fam in ("G-1", "O-9"):
        units.append(
            {
                "id": f"{fam}/00000",
                "stage": "state",
                "family": fam,
                "sample": "00000",
                "split": "In-Domain_50",
                "frames": 3,
                "cost": 1,
                "clip": "/nowhere/ground_truth.mp4",
                "state_dir": str(tmp_path / "state" / fam / "00000"),
                "state": str(tmp_path / "state" / fam / "00000" / "state.json"),
                "plans_dir": str(tmp_path / "plans" / fam / "00000"),
                "card": f"configs/bench500/families/{fam}.json",
            }
        )
    rc, lines = run(tmp_path, cj, units, "--src", str(src))
    assert rc == 0
    assert outcomes(lines) == ["complete", "state_only_no_card"]
    assert lines[1]["roundtrip_pass"] is True and lines[1]["plans"] == 5
    assert f"--card {src}/configs/bench500/families/G-1.json" in calls.read_text()
    rc, lines = run(tmp_path, cj, units, "--src", str(src))
    assert lines[1]["extract"] == "reused" and lines[1]["compile"] == "reused"
    # --overwrite must reach extract_state.py, which otherwise keeps an existing state.json.
    before = calls.read_text()
    rc, lines = run(tmp_path, cj, units, "--src", str(src), "--overwrite")
    assert rc == 0
    new_calls = calls.read_text()[len(before) :].splitlines()
    extract_calls = [c for c in new_calls if c.startswith("extract ")]
    assert extract_calls and all("--overwrite" in c for c in extract_calls)


def test_shard_selection_and_count_guard(tmp_path: Path, monkeypatch) -> None:
    doc = {
        "render": {
            "num_shards": 2,
            "units": [{"id": "a", "shard": 0}, {"id": "b", "shard": 1}, {"id": "c", "shard": 1}],
        }
    }
    uj = tmp_path / "units.json"
    uj.write_text(json.dumps(doc))
    parser = rs.build_parser()
    units, stage, name = rs.load_units(
        parser.parse_args(["--units-json", str(uj), "--shard-index", "1"])
    )
    assert [u["id"] for u in units] == ["b", "c"] and stage == "render" and name == "render-001"
    monkeypatch.setenv("B500_NUM_SHARDS", "60")
    try:
        rs.load_units(parser.parse_args(["--units-json", str(uj), "--shard-index", "1"]))
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("shard-count mismatch must exit 2")


def test_engine_cmd_threads_probe_samples(tmp_path: Path) -> None:
    s = rs.Settings(
        src=tmp_path,
        root="/r",
        bench="/outputs/vbvr-bench",
        python="python",
        blender="/b/blender",
        assets="/a",
        device="optix",
        samples=16,
        threads=12,
        probe=True,
        overwrite=False,
        sheets=False,
        engine_timeout_min=1,
        engine_timeout_per_frame=1,
        step_timeout=1,
        extra_engine_args=["--foo"],
        log_dir=tmp_path / "logs",
    )
    unit = {"plan": "/r/p.json", "render_dir": "/r/renders/x"}
    cmd = rs.engine_cmd(unit, s, "/r/renders/x/probe")
    assert cmd[:3] == ["/b/blender", "-t", "12"]
    assert cmd[cmd.index("--out") + 1] == "/r/renders/x/probe"
    assert cmd[-4:] == ["--probe", "--samples", "16", "--foo"]
    assert f"{tmp_path}/scripts/bench500/blender_engine.py" in cmd


def test_plans_that_are_not_renderable_are_recorded_not_attempted(
    tmp_path: Path, monkeypatch
) -> None:
    cj, calls = setup(tmp_path, monkeypatch)
    units = render_units(tmp_path, n=2, status="needs_plugin")
    rc, lines = run(tmp_path, cj, units)
    assert rc == 0 and outcomes(lines) == ["not_renderable"] * 2
    assert lines[1]["plan_status"] == "needs_plugin"
    assert lines[-1]["attempted"] == 0 and not calls.exists()
    rc, lines = run(tmp_path, cj, units, "--plan-status", "ready", "--plan-status", "needs_plugin")
    assert outcomes(lines) == ["complete"] * 2


def test_blocked_sample_is_recorded_not_failed(tmp_path: Path, monkeypatch) -> None:
    cj, _ = setup(tmp_path, monkeypatch)
    units = render_units(tmp_path, n=1, with_plans=False)
    blocked = Path(units[0]["plan"]).parent / "blocked.json"
    blocked.parent.mkdir(parents=True)
    blocked.write_text(json.dumps({"status": "blocked_roundtrip", "reasons": ["iou 0.2"]}))
    rc, lines = run(tmp_path, cj, units)
    assert rc == 0 and outcomes(lines) == ["blocked"]
    assert lines[1]["plan_reasons"] == ["iou 0.2"] and lines[-1]["failed"] == 0


def test_complete_render_with_bad_video_is_cleaned_and_rerendered(
    tmp_path: Path, monkeypatch
) -> None:
    cj, calls = setup(tmp_path, monkeypatch)
    units = render_units(tmp_path, n=1)
    run(tmp_path, cj, units)
    rdir = Path(units[0]["render_dir"])
    (rdir / "video.mp4").write_text('{"width": 64, "height": 64, "frames": 2}')  # truncated
    (rdir / "_frames").mkdir()
    (rdir / "probe").mkdir()
    (rdir / "probe" / "probe_last.png").write_text("x")
    rc, lines = run(tmp_path, cj, units)
    assert outcomes(lines) == ["complete"] and steps(calls, "engine") == 2
    assert "unverified" in lines[1]["resume"]["reason"]
    assert lines[1]["cleaned_entries"] == 3  # video.mp4, render.json, _frames
    assert not (rdir / "_frames").exists() and (rdir / "probe" / "probe_last.png").exists()


def test_corrupt_gate_is_regated_without_rerender(tmp_path: Path, monkeypatch) -> None:
    cj, calls = setup(tmp_path, monkeypatch)
    units = render_units(tmp_path, n=1)
    run(tmp_path, cj, units)
    Path(units[0]["gate"]).write_text('{"verdict": "PA')  # pod killed mid-write
    _, lines = run(tmp_path, cj, units)
    assert outcomes(lines) == ["complete"] and lines[1]["engine"] == "reused"
    assert steps(calls, "engine") == 1 and steps(calls, "gate") == 2


def test_engine_video_with_wrong_frame_count_is_incomplete(tmp_path: Path, monkeypatch) -> None:
    cj, calls = setup(tmp_path, monkeypatch)
    monkeypatch.setenv("STUB_VIDEO_FRAMES", "2")
    _, lines = run(tmp_path, cj, render_units(tmp_path, n=1))
    assert outcomes(lines) == ["engine_incomplete"]
    assert lines[1]["render_status"] == "video_unverified" and lines[1]["video"]["frames"] == 2
    assert steps(calls, "gate") == 0


def test_render_stage_requires_ffprobe(tmp_path: Path, monkeypatch) -> None:
    cj, _ = setup(tmp_path, monkeypatch)
    monkeypatch.setattr(rs, "ffprobe_exe", lambda: None)
    uf = tmp_path / "units.json"
    uf.write_text(json.dumps({"name": "t-shard", "units": render_units(tmp_path, n=1)}))
    assert (
        rs.main(["--units-file", str(uf), "--commands-json", str(cj), "--root", str(tmp_path)]) == 2
    )


def test_clean_partial_refuses_paths_outside_root(tmp_path: Path) -> None:
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    (outside / "keep.txt").write_text("x")
    with pytest.raises(ValueError):
        rs.clean_partial(outside, str(tmp_path / "root"))
    with pytest.raises(ValueError):
        rs.clean_partial(tmp_path, str(tmp_path))  # the root itself
    assert (outside / "keep.txt").exists()


def test_scratch_render_is_published_to_render_dir_json_last(tmp_path: Path, monkeypatch) -> None:
    cj, calls = setup(tmp_path, monkeypatch)
    scratch = tmp_path / "local-scratch"
    units = render_units(tmp_path, n=1)
    rdir = Path(units[0]["render_dir"])
    (rdir / "probe").mkdir(parents=True)
    (rdir / "stale.png").write_text("x")
    order: list[str] = []
    real_replace = rs.os.replace
    monkeypatch.setattr(
        rs.os, "replace", lambda a, b: (order.append(Path(b).name), real_replace(a, b))[1]
    )
    rc, lines = run(tmp_path, cj, units, "--scratch", str(scratch))
    assert rc == 0 and outcomes(lines) == ["complete"]
    rec = lines[1]
    assert rec["scratch"].startswith(str(scratch)) and rec["published_files"] == 2
    assert order[-1] == "render.json"
    assert {p.name for p in rdir.iterdir()} == {"probe", "render.json", "video.mp4"}
    assert not any(scratch.iterdir())  # work dir removed after publishing
    engine_line = next(ln for ln in calls.read_text().splitlines() if ln.startswith("engine"))
    gate_line = next(ln for ln in calls.read_text().splitlines() if ln.startswith("gate"))
    assert str(scratch) in engine_line and f"--render {rdir}" in gate_line
    _, lines = run(tmp_path, cj, units, "--scratch", str(scratch))
    assert outcomes(lines) == ["skipped"]


def test_gpu_mem_sampler_summary_thins_series() -> None:
    sampler = rs.GpuMemSampler(max_points=4)
    assert sampler.to_dict() is None
    sampler.samples = [(float(i), 1000 + 10 * i) for i in range(10)]
    sampler.total_mib = 24000
    out = sampler.to_dict()
    assert out["peak_mib"] == 1090 and out["last_mib"] == 1090 and out["total_mib"] == 24000
    assert len(out["series"]) <= 4 and out["series"][0] == [0.0, 1000]
