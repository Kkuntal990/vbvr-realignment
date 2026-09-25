"""Probe queue protocol: claiming, stale-claim recovery, request validation, result layout."""

from __future__ import annotations

import io
import json
import os
import sys
import tarfile
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "bench500"))

import probe_client as pc  # noqa: E402
import probe_worker as pw  # noqa: E402

FAKE_BLENDER = r"""#!/usr/bin/env python3
import json, os, sys
argv = sys.argv[sys.argv.index("--") + 1:]
kv = {argv[i]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith("--")}
plan = json.load(open(kv["--plan"]))
if plan.get("explode"):
    print("Traceback: engine exploded", file=sys.stderr)
    sys.exit(1)
for name in ("first", "mid", "last"):
    open(os.path.join(kv["--out"], f"probe_{name}.png"), "wb").write(b"png")
json.dump({"status": "probe", "state": plan.get("state"), "probe": "--probe" in argv,
           "samples": kv.get("--samples")}, open(os.path.join(kv["--out"], "render.json"), "w"))
"""


def make_root(tmp_path: Path) -> tuple[Path, Path, dict[str, Path]]:
    root = tmp_path / "root"
    snap = root / "src-snapshots" / "tag1"
    (snap / "scripts/bench500").mkdir(parents=True)
    (snap / "scripts/bench500/blender_engine.py").write_text("# engine")
    dirs = pw.queue_dirs(root)
    for d in dirs.values():
        d.mkdir(parents=True)
    return root, snap, dirs


def fake_blender(tmp_path: Path) -> Path:
    exe = tmp_path / "blender"
    exe.write_text(FAKE_BLENDER.replace("/usr/bin/env python3", sys.executable, 1))
    exe.chmod(0o755)
    return exe


def enqueue(dirs: dict[str, Path], req: dict) -> Path:
    path = dirs["queue"] / f"{req['id']}.json"
    path.write_text(json.dumps(req))
    return path


def request(tmp_path: Path, snap: Path, rid: str, **plan_extra: object) -> dict:
    plan = tmp_path / f"{rid}-plan.json"
    plan.write_text(
        json.dumps({"family": "O-27", "sample": "00000", "domain_index": 1, **plan_extra})
    )
    req = pc.build_request(str(plan), "/outputs/x/state.json", "/outputs/snap", samples=8, rid=rid)
    state = tmp_path / "state.json"
    state.write_text("{}")
    req["snapshot"] = str(snap)  # local tmp paths stand in for /outputs/
    req["state"] = str(state)
    return req


def worker_args(root: Path, blender: Path, *extra: str) -> list[str]:
    return [
        "--root",
        str(root),
        "--blender",
        str(blender),
        "--device",
        "cpu",
        "--once",
        "--no-gpu-check",
        "--poll-s",
        "0.01",
        *extra,
    ]


def test_build_request_inlines_local_plan_and_refs_cluster_plan(tmp_path: Path) -> None:
    plan = tmp_path / "p.json"
    plan.write_text(json.dumps({"family": "G-12", "sample": "00003", "domain_index": 4}))
    req = pc.build_request(str(plan), None, "/outputs/bench500-blender/src-snapshots/t/")
    assert req["plan_inline"]["family"] == "G-12" and req["plan"] is None
    assert req["id"].startswith("G-12-00003-d4-") and pw.ID_RE.match(req["id"])
    assert req["snapshot"] == "/outputs/bench500-blender/src-snapshots/t"
    ref = pc.build_request("/outputs/bench500-blender/plans/G-12/00003/4.json", None, "/outputs/s")
    assert ref["plan"].endswith("4.json") and ref["plan_inline"] is None
    with pytest.raises(ValueError):
        pc.build_request("relative/missing.json", None, "/outputs/s")
    with pytest.raises(ValueError):
        pc.build_request(str(plan), None, "/Users/me/snap")


def test_claim_is_exclusive(tmp_path: Path) -> None:
    root, snap, dirs = make_root(tmp_path)
    req = enqueue(dirs, {"id": "r1"})
    first = pw.claim(req, dirs["claimed"] / "w1")
    second = pw.claim(req, dirs["claimed"] / "w2")
    assert first is not None and first.exists()
    assert second is None
    assert pw.list_queue(dirs["queue"]) == []


def test_queue_ignores_in_flight_dotfiles_and_orders_by_age(tmp_path: Path) -> None:
    _, _, dirs = make_root(tmp_path)
    (dirs["queue"] / ".r0.json.tmp").write_text("{}")
    old = enqueue(dirs, {"id": "b-old"})
    new = enqueue(dirs, {"id": "a-new"})
    past = time.time() - 100
    os.utime(old, (past, past))
    assert [p.name for p in pw.list_queue(dirs["queue"])] == ["b-old.json", "a-new.json"]
    assert new.exists()


def test_worker_renders_writes_results_and_done_last(tmp_path: Path) -> None:
    root, snap, dirs = make_root(tmp_path)
    req = request(tmp_path, snap, "ok-1")
    enqueue(dirs, req)
    assert pw.main(worker_args(root, fake_blender(tmp_path))) == 0
    res = dirs["results"] / "ok-1"
    done = json.loads((res / "done.json").read_text())
    assert done["status"] == "ok" and done["rc"] == 0
    assert {"probe_first.png", "probe_mid.png", "probe_last.png", "render.json"} <= set(
        done["outputs"]
    )
    render = json.loads((res / "render.json").read_text())
    assert render["state"] == str(tmp_path / "state.json")  # request state overrides the plan
    assert render["probe"] is True and render["samples"] == "8"
    plan = json.loads((res / "plan.json").read_text())
    assert plan["family"] == "O-27" and plan["state"] == str(tmp_path / "state.json")
    assert f"{snap}/scripts/bench500/blender_engine.py" in done["cmd"]
    assert (res / "engine.log").exists() and (res / "request.json").exists()
    assert not list(dirs["claimed"].rglob("*.json"))  # claim released
    assert not list(dirs["claimed"].rglob("*.plan"))


def test_engine_that_wipes_its_out_dir_keeps_plan_and_log(tmp_path: Path) -> None:
    root, snap, dirs = make_root(tmp_path)
    wiper = tmp_path / "wiper"
    wiper.write_text(
        FAKE_BLENDER.replace("/usr/bin/env python3", sys.executable, 1).replace(
            'plan = json.load(open(kv["--plan"]))',
            "import shutil; shutil.rmtree(kv['--out'], ignore_errors=True); "
            "os.makedirs(kv['--out']); plan = json.load(open(kv[\"--plan\"]))",
        )
    )
    wiper.chmod(0o755)
    enqueue(dirs, request(tmp_path, snap, "wipe-1"))
    pw.main(worker_args(root, wiper))
    res = dirs["results"] / "wipe-1"
    done = json.loads((res / "done.json").read_text())
    assert done["status"] == "ok", done
    assert (res / "plan.json").exists() and (res / "engine.log").exists()
    assert "probe_last.png" in done["outputs"]


def test_worker_records_engine_failure_and_invalid_requests(tmp_path: Path) -> None:
    root, snap, dirs = make_root(tmp_path)
    enqueue(dirs, request(tmp_path, snap, "boom-1", explode=True))
    bad = request(tmp_path, snap, "bad-snap")
    bad["snapshot"] = "/outputs/think-gen-src-bench500"
    enqueue(dirs, bad)
    wrong_id = request(tmp_path, snap, "wrong-id")
    wrong_id["id"] = "something-else"
    (dirs["queue"] / "wrong-id.json").write_text(json.dumps(wrong_id))
    assert pw.main(worker_args(root, fake_blender(tmp_path))) == 0
    boom = json.loads((dirs["results"] / "boom-1/done.json").read_text())
    assert boom["status"] == "failed" and boom["rc"] == 1
    assert "engine exploded" in boom["stderr_tail"]
    snapd = json.loads((dirs["results"] / "bad-snap/done.json").read_text())
    assert snapd["status"] == "invalid" and "not under" in snapd["error"]
    wid = json.loads((dirs["results"] / "wrong-id/done.json").read_text())
    assert wid["status"] == "invalid" and "bad id" in wid["error"]


def test_worker_timeout_kills_the_engine(tmp_path: Path) -> None:
    root, snap, dirs = make_root(tmp_path)
    hang = tmp_path / "hang"
    hang.write_text(f"#!{sys.executable}\nimport time\ntime.sleep(30)\n")
    hang.chmod(0o755)
    req = request(tmp_path, snap, "slow-1")
    req["timeout_s"] = 1
    enqueue(dirs, req)
    t0 = time.monotonic()
    pw.main(worker_args(root, hang))
    assert time.monotonic() - t0 < 20
    done = json.loads((dirs["results"] / "slow-1/done.json").read_text())
    assert done["status"] == "timeout" and done["rc"] is None


def test_stale_claims_are_requeued_then_abandoned(tmp_path: Path) -> None:
    _, _, dirs = make_root(tmp_path)
    dead = dirs["claimed"] / "dead-worker"
    dead.mkdir()
    (dead / "r9.json").write_text(json.dumps({"id": "r9", "attempts": 0}))
    (dead / ".heartbeat").write_text("")
    past = time.time() - 3600
    os.utime(dead / ".heartbeat", (past, past))
    live = dirs["claimed"] / "live-worker"
    live.mkdir()
    (live / "r8.json").write_text(json.dumps({"id": "r8"}))
    pw.touch(live / ".heartbeat")

    moved = pw.requeue_stale_claims(dirs, "me", stale_s=900, max_attempts=2)
    assert moved == ["r9"]
    requeued = json.loads((dirs["queue"] / "r9.json").read_text())
    assert requeued["attempts"] == 1
    assert (live / "r8.json").exists() and not dead.exists()

    dead.mkdir()
    (dead / "r9.json").write_text((dirs["queue"] / "r9.json").read_text())
    (dirs["queue"] / "r9.json").unlink()
    (dead / ".heartbeat").write_text("")
    os.utime(dead / ".heartbeat", (past, past))
    moved = pw.requeue_stale_claims(dirs, "me", stale_s=900, max_attempts=2)
    done = json.loads((dirs["results"] / "r9/done.json").read_text())
    assert moved == ["r9"] and done["status"] == "abandoned"
    assert not (dirs["queue"] / "r9.json").exists()


def test_extract_results_strips_id_and_rejects_escapes(tmp_path: Path) -> None:
    def tar_of(members: dict[str, bytes]) -> bytes:
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w") as tar:
            for name, data in members.items():
                info = tarfile.TarInfo(name)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
        return buf.getvalue()

    out = tmp_path / "local"
    files = pc.extract_results(
        tar_of({"rid1/done.json": b"{}", "rid1/probe_first.png": b"x"}), "rid1", out
    )
    assert sorted(p.name for p in files) == ["done.json", "probe_first.png"]
    assert (out / "done.json").exists()
    with pytest.raises(RuntimeError):
        pc.extract_results(tar_of({"rid1/../../evil": b"x"}), "rid1", tmp_path / "o2")
    with pytest.raises(RuntimeError):
        pc.extract_results(tar_of({"other/done.json": b"x"}), "rid1", tmp_path / "o3")


def test_worker_exits_zero_when_idle_and_releases_its_claim_dir(tmp_path: Path) -> None:
    root, snap, dirs = make_root(tmp_path)
    args = worker_args(
        root, fake_blender(tmp_path), "--idle-exit-min", "0.002", "--worker-id", "w1"
    )
    args.remove("--once")  # the long-running mode a probe pod uses
    t0 = time.monotonic()
    assert pw.main(args) == 0
    assert time.monotonic() - t0 < 10
    assert not (dirs["claimed"] / "w1").exists()


def test_idle_clock_restarts_after_work(tmp_path: Path) -> None:
    root, snap, dirs = make_root(tmp_path)
    enqueue(dirs, request(tmp_path, snap, "late-1"))
    args = worker_args(root, fake_blender(tmp_path), "--idle-exit-min", "0.002")
    args.remove("--once")
    assert pw.main(args) == 0
    done = json.loads((dirs["results"] / "late-1" / "done.json").read_text())
    assert done["status"] == "ok"  # served before the idle exit
