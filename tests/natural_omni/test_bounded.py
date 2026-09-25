"""Exercise real worker termination without API calls."""

import json
import sys
import time

from scripts.natural_omni.bounded import run


def test_deadline_preserves_resume_id_and_stops_worker(tmp_path):
    report, late = tmp_path / "response.json", tmp_path / "late.txt"
    report.write_text(json.dumps({"status": "received", "interaction_id": "resume-me"}))
    worker = "import time,pathlib,sys;time.sleep(1);pathlib.Path(sys.argv[1]).touch()"
    assert run([sys.executable, "-c", worker, str(late)], 0.1, report) == 124
    saved = json.loads(report.read_text())
    assert saved["interaction_id"] == "resume-me"
    assert saved["status"] == "request_failed_or_unknown"
    time.sleep(1.1)
    assert not late.exists()


def test_completed_report_survives_worker_shutdown_timeout(tmp_path):
    report = tmp_path / "response.json"
    original = {"status": "completed", "output_sha256": "checked"}
    report.write_text(json.dumps(original))
    assert run([sys.executable, "-c", "import time;time.sleep(1)"], 0.1, report) == 124
    assert json.loads(report.read_text()) == original


def test_normal_worker_exit_does_not_change_report(tmp_path):
    report = tmp_path / "response.json"
    assert run([sys.executable, "-c", "pass"], 3, report) == 0
    assert not report.exists()
