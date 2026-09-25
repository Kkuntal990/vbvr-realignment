"""Keep review outcomes and blocked provider counts visible in the gallery."""

import importlib.util
import json
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "build_v2v_gallery",
    Path(__file__).parents[1] / "scripts/natural_frontier/build_v2v_comparison.py",
)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_review_status_and_provider_counts(tmp_path, monkeypatch):
    item = {
        "family": "O-17",
        "task": "colour merging",
        "source_frames": 80,
        "source_fps": 16,
        "source_duration": 5,
        "tail_padding_frames": 1,
        "reviews": {
            "cosmos3": {
                "status": "FIDELITY_FAIL",
                "notes": "Expected cyan; got pink. <not a pass>",
            }
        },
    }
    manifest = {
        "items": [item],
        "providers": {
            "cosmos3": "COMPLETE",
            "aleph2": "BLOCKED_CREDENTIALS",
            "kling3_omni": "BLOCKED_CREDENTIALS",
        },
    }
    (tmp_path / "comparison_manifest.json").write_text(json.dumps(manifest))
    output = tmp_path / "results/cosmos3/O-17/vision.mp4"
    output.parent.mkdir(parents=True)
    output.touch()
    monkeypatch.setattr(MODULE, "video", lambda path, root, label: f"<figure>{label}</figure>")
    page = MODULE.build(tmp_path).read_text()
    assert "FIDELITY FAIL" in page
    assert "&lt;not a pass&gt;" in page
    assert "1/1 generated (complete)" in page
    assert "0/1 generated (blocked credentials)" in page
    assert "Supplied baseline — original VBVR provenance unverified" in page
    assert "not validated natural ground truth" in page
