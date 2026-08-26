"""Contract post-process, bench tree, report aggregation and gallery on synthetic runs."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "natural_alt"))

import build_ccnf_gallery as gallery  # noqa: E402
import ccnf_postprocess as post  # noqa: E402
import report_ccnf as report  # noqa: E402

needs_ffmpeg = pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
    reason="ffmpeg/ffprobe not on PATH",
)

WIDTH, HEIGHT = 64, 48


def synthetic_frames(count: int, seed: int = 0) -> list[np.ndarray]:
    """Return ``count`` distinct BGR frames with a moving square on a textured plate."""
    rng = np.random.default_rng(seed)
    plate = rng.integers(40, 200, size=(HEIGHT, WIDTH, 3), dtype=np.uint8)
    frames = []
    for index in range(count):
        frame = plate.copy()
        x = 4 + index * 3
        frame[10:20, x : x + 8] = (0, 0, 230)
        frames.append(frame)
    return frames


def gate_payload(verdict: str, failing: str | None = None, residual: float = 3.0) -> dict[str, Any]:
    """A plausible ``gate_ccnf.json`` payload."""
    gates: dict[str, Any] = {}
    for gate in ("G1", "G2", "G2b", "G2c", "G3", "G4"):
        status = "FAIL" if gate == failing else "PASS"
        gates[gate] = {"status": status}
    gates["G1"]["ssim"] = 0.91
    gates["G3"]["endpoint_residual_px"] = residual
    gates["G5"] = {"status": "REPORTED", "place_rate": 0.4}
    return {"verdict": verdict, "gates": gates, "freeze_commit": "abc1234"}


def write_seed(
    run_root: Path,
    family: str,
    arm: str,
    seed: int,
    verdict: str | None,
    failing: str | None = None,
    frames: int = 0,
    gpu: str = "NVIDIA-L40",
) -> Path:
    """Write one synthetic seed directory (clip optional)."""
    seed_dir = run_root / family / arm / f"seed_{seed}"
    seed_dir.mkdir(parents=True, exist_ok=True)
    (seed_dir / "gen_report.json").write_text(
        json.dumps(
            {
                "family": family,
                "arm": arm,
                "seed": seed,
                "elapsed_s": 600.0 + seed,
                "gpu_product": gpu,
                "torch_version": "2.4.0+cu124",
                "goal_force_commit": "deadbeef",
                "controlnet": arm != "nocause",
            }
        )
    )
    if verdict is not None:
        # An ACCEPT never carries a failing gate, whatever the fixture default says.
        failing = None if verdict == "ACCEPT" else failing
        (seed_dir / "gate_ccnf.json").write_text(json.dumps(gate_payload(verdict, failing)))
    if frames:
        post.encode_frames(synthetic_frames(frames, seed), seed_dir / post.SOURCE_NAME, fps=15)
    return seed_dir


def write_input(input_root: Path, family: str) -> np.ndarray:
    """Write a minimal prepared-input tree for a family; returns the plate."""
    plate = synthetic_frames(1, seed=99)[0]
    plate[:, :] = (30, 120, 60)
    (input_root / family / "images").mkdir(parents=True, exist_ok=True)
    (input_root / family / "abstract").mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(input_root / family / "images" / "plate.png"), plate)
    (input_root / family / "abstract" / "prompt.txt").write_text("Examine the spacing.\n")
    (input_root / family / "caption.txt").write_text("Eight blue dominoes.\n")
    return plate


# --------------------------------------------------------------------------------------
# post-process
# --------------------------------------------------------------------------------------


@needs_ffmpeg
def test_relabel_keeps_frame_count_and_sets_16fps(tmp_path: Path) -> None:
    run_root = tmp_path / "run"
    seed_dir = write_seed(run_root, "O-24", "cause", 20260826, verdict=None, frames=13)
    seed = post.iter_seed_dirs(run_root)[0]
    assert post.probe_video(seed.source)["fps"] == 15
    result = post.process_seed(seed, None, None, None, splice=False)
    assert result.status == "ok"
    probe = post.probe_video(seed_dir / "candidate.mp4")
    assert probe["frames"] == 13
    assert probe["fps"] == 16
    assert (seed_dir / "first_frame.png").is_file()
    record = json.loads((seed_dir / "postprocess.json").read_text())
    assert record["frames"] == 13 and record["encoded_frames"] == 13
    assert record["spliced"] is False
    assert abs(record["speed_relabel"] - 16 / 15) < 1e-6
    assert record["crf"] == 12 and record["pix_fmt"] == "yuv420p"


@needs_ffmpeg
def test_splice_only_when_g1_passes(tmp_path: Path) -> None:
    run_root = tmp_path / "run"
    plate = synthetic_frames(1, seed=5)[0]
    plate[:, :] = (30, 120, 60)
    write_seed(run_root, "O-24", "cause", 1, verdict="ACCEPT", frames=5)
    write_seed(run_root, "O-24", "cause", 2, verdict="REJECT", failing="G1", frames=5)
    passing, failing = post.iter_seed_dirs(run_root)

    ok = post.process_seed(passing, plate, Path("plate.png"), post.read_gate(passing.gate), True)
    assert ok.spliced is True
    assert ok.pre_splice_frame0_psnr is not None and ok.pre_splice_frame0_psnr < post.PSNR_CAP
    first = cv2.imread(str(passing.path / "first_frame.png"))
    assert np.array_equal(first, plate)

    bad = post.process_seed(failing, plate, Path("plate.png"), post.read_gate(failing.gate), True)
    assert bad.spliced is False
    assert bad.g1_status == "FAIL"
    first = cv2.imread(str(failing.path / "first_frame.png"))
    assert not np.array_equal(first, plate)
    # PSNR against the plate is still recorded for the unspliced clip.
    assert bad.frame0_psnr_vs_plate is not None


@needs_ffmpeg
def test_bench_tree_layout_for_accepted_cause_seeds(tmp_path: Path) -> None:
    run_root, input_root, bench = tmp_path / "run", tmp_path / "input", tmp_path / "bench"
    plate = write_input(input_root, "O-24")
    write_seed(run_root, "O-24", "cause", 3, verdict="ACCEPT", frames=5)
    write_seed(run_root, "O-24", "cause", 1, verdict="REJECT", failing="G3", frames=5)
    write_seed(run_root, "O-24", "cause", 2, verdict="ACCEPT", frames=5)
    write_seed(run_root, "O-24", "wrong", 1, verdict="ACCEPT", frames=5)  # never shipped
    write_seed(run_root, "O-32", "cause", 1, verdict="REVIEW", frames=5)  # not accepted

    summary = post.run(run_root, input_root, bench, {}, True, ["cause"], None, None)

    split = bench / "In-Domain_50"
    assert [p.name for p in bench.iterdir()] == ["In-Domain_50"]
    item = split / "O-24_domino_chain_gap_analysis" / "00"
    for name in ("first_frame.png", "prompt.txt", "ground_truth.mp4"):
        assert (item / name).is_file(), name
    assert not (split / "O-32_rolling_ball").exists()
    assert np.array_equal(cv2.imread(str(item / "first_frame.png")), plate)
    assert (item / "prompt.txt").read_text() == "Examine the spacing.\n"
    assert post.probe_video(item / "ground_truth.mp4")["frames"] == 5
    assert summary["bench_items"]["O-24"]["seed"] == 2  # lowest accepted seed, equal G5
    assert summary["bench_items"]["O-24"]["accepted_seeds"] == [2, 3]

    # Exactly what run_vbvr_bench.list_samples enumerates.
    found = [
        (folder.name, task.name, sample.name)
        for folder in sorted(p for p in bench.iterdir() if p.is_dir())
        if folder.name in ("In-Domain_50", "Out-of-Domain_50")
        for task in sorted(p for p in folder.iterdir() if p.is_dir())
        for sample in sorted(p for p in task.iterdir() if p.is_dir())
        if (sample / "first_frame.png").is_file() and (sample / "prompt.txt").is_file()
    ]
    assert found == [("In-Domain_50", "O-24_domino_chain_gap_analysis", "00")]


def test_task_dir_resolution_precedence(tmp_path: Path) -> None:
    assert post.resolve_task_dir("O-24", None, {}) == ("O-24_domino_chain_gap_analysis", "00")
    assert post.resolve_task_dir("O-24", None, {"O-24": "X_custom"}) == ("X_custom", "00")
    assert post.resolve_task_dir("O-24", None, {"O-24": {"task_dir": "Y", "idx": "07"}}) == (
        "Y",
        "07",
    )
    source = tmp_path / "O-32_rolling_ball_data" / "task" / "sample_0001"
    source.mkdir(parents=True)
    (tmp_path / "input" / "O-32").mkdir(parents=True)
    (tmp_path / "input" / "O-32" / "abstract").symlink_to(source, target_is_directory=True)
    assert post.resolve_task_dir("O-32", tmp_path / "input", {}) == ("O-32_rolling_ball_data", "00")
    assert post.resolve_task_dir("Z-99", None, {}) == ("Z-99", "00")


def test_summarise_gate_accepts_list_layout_and_derives_verdict() -> None:
    listed = {
        "gates": [
            {"gate": "g1_anchor", "status": "pass"},
            {"gate": "G2 background", "status": "PASS"},
            {"gate": "G2b_camera", "status": "PASS"},
            {"gate": "G2c_intruder", "status": "PASS"},
            {"gate": "G3_readout", "status": "FAIL", "fall_angle_residual_deg": 12.5},
            {"gate": "G4_colour", "status": "PASS"},
        ]
    }
    summary = post.summarise_gate(listed)
    assert summary.verdict == "REJECT"
    assert summary.first_failure == "G3"
    assert summary.numbers == {"G3.fall_angle_residual_deg": 12.5}
    assert post.summarise_gate({"gates": {"G1": {"status": "PASS"}}}).verdict == "REVIEW"
    assert post.summarise_gate({"verdict": "accept", "gates": {}}).verdict == "ACCEPT"


# --------------------------------------------------------------------------------------
# report
# --------------------------------------------------------------------------------------


def synthetic_run(run_root: Path) -> None:
    """O-24 promotes, O-32 is voided by K2, G-21 has zero acceptance."""
    for seed in range(8):
        write_seed(run_root, "O-24", "cause", seed, "ACCEPT" if seed < 3 else "REJECT", "G3")
    for seed in range(4):
        write_seed(run_root, "O-24", "wrong", seed, "REJECT", "G3")
        write_seed(run_root, "O-24", "nocause", seed, "ACCEPT" if seed == 0 else "REJECT", "G2")
    for seed in range(8):
        write_seed(run_root, "O-32", "cause", seed, "ACCEPT" if seed < 2 else "REJECT", "G2c")
    for seed in range(4):
        write_seed(run_root, "O-32", "wrong", seed, "ACCEPT" if seed < 2 else "REJECT", "G3")
        write_seed(run_root, "O-32", "nocause", seed, "REJECT", "G3")
    for seed in range(8):
        write_seed(run_root, "G-21", "cause", seed, "REJECT", "G3", gpu="NVIDIA-A10")
    for seed in range(4):
        write_seed(run_root, "G-21", "wrong", seed, "REJECT", "G3")
        write_seed(run_root, "G-21", "nocause", seed, "REJECT", "G1")


def test_report_aggregates_and_decides(tmp_path: Path) -> None:
    run_root = tmp_path / "smoke"
    synthetic_run(run_root)
    controls = tmp_path / "controls.json"
    controls.write_text(json.dumps({"results": [{"name": "a", "correct": True}] * 5}))
    expected = {"cause": 8, "wrong": 4, "nocause": 4}
    out = report.build_report(run_root, controls, expected, None, "cafe0000")

    assert out["controls"]["status"] == "OK" and out["controls"]["correct"] == 5
    o24 = out["families"]["O-24"]
    assert o24["arms"]["cause"]["accepted"] == 3
    assert o24["arms"]["cause"]["n_gated"] == 8 and o24["arms"]["cause"]["complete"]
    assert o24["arms"]["cause"]["first_failure_histogram"] == {"G3": 5}
    assert o24["arms"]["cause"]["failures_by_gate"] == {"G3": 5}
    assert o24["arms"]["cause"]["g3_residual_medians"] == {"G3.endpoint_residual_px": 3.0}
    assert o24["arms"]["cause"]["gpu_products"] == {"NVIDIA-L40": 8}
    assert o24["arms"]["cause"]["elapsed_median_s"] == 603.5
    assert o24["decision"]["status"] == "PROMOTE"

    o32 = out["families"]["O-32"]
    assert o32["decision"]["status"] == "K2_VOID" and o32["decision"]["k2_void"]
    g21 = out["families"]["G-21"]
    assert g21["decision"]["status"] == "NO_PROMOTE"
    assert g21["arms"]["cause"]["gpu_products"] == {"NVIDIA-A10": 8}

    assert out["kills"]["K0"]["status"] == "NOT_TRIGGERED"
    assert out["kills"]["K1"]["status"] == "NOT_TRIGGERED"
    assert out["kills"]["K2"]["status"] == "TRIGGERED"
    assert out["kills"]["K3"]["status"] == "NOT_TRIGGERED"
    assert out["source_commit"] == "cafe0000"
    assert out["provenance"]["torch_version"] == {"2.4.0+cu124": 48}
    assert out["provenance"]["gate_freeze_commit"] == {"abc1234": 48}

    table = report.markdown_table(out)
    assert "| O-24 | CAUSE | 8/8 | 3 | 0.38 | 3 | - | G3:5 |" in table
    assert "**PROMOTE**" in table and "**K2_VOID**" in table


def test_report_blocks_on_missing_controls_and_flags_partial_runs(tmp_path: Path) -> None:
    run_root = tmp_path / "partial"
    for seed in range(3):
        write_seed(run_root, "O-24", "cause", seed, "ACCEPT")
    write_seed(run_root, "O-24", "cause", 3, None)  # generated, not gated
    expected = {"cause": 8, "wrong": 4, "nocause": 4}
    out = report.build_report(run_root, None, expected, None, "x")
    assert out["kills"]["K0"]["status"] == "TRIGGERED"
    assert out["families"]["O-24"]["decision"]["status"] == "K0_BLOCKED"
    assert out["families"]["O-24"]["arms"]["cause"]["n_dirs"] == 4
    assert out["families"]["O-24"]["arms"]["cause"]["n_gated"] == 3
    assert out["families"]["O-24"]["arms"]["cause"]["complete"] is False
    assert out["families"]["O-24"]["arms"]["wrong"]["n_dirs"] == 0
    assert out["kills"]["K1"]["status"] == "NOT_TRIGGERED"  # something was accepted
    assert out["kills"]["K3"]["status"] == "PENDING"

    controls = tmp_path / "controls.json"
    controls.write_text(json.dumps({"all_correct": True}))
    out = report.build_report(run_root, controls, expected, None, "x")
    assert out["families"]["O-24"]["decision"]["status"] == "PENDING"


def test_k1_and_k3_trigger_on_complete_zero_acceptance(tmp_path: Path) -> None:
    run_root = tmp_path / "dead"
    for family in ("O-24", "O-32"):
        for seed in range(8):
            write_seed(run_root, family, "cause", seed, "REJECT", "G3")
        for seed in range(4):
            write_seed(run_root, family, "wrong", seed, "REJECT", "G3")
            write_seed(run_root, family, "nocause", seed, "REJECT", "G3")
    controls = tmp_path / "controls.json"
    controls.write_text(json.dumps({"correct": 12, "total": 12}))
    out = report.build_report(run_root, controls, {"cause": 8, "wrong": 4, "nocause": 4}, None, "x")
    assert out["kills"]["K1"]["status"] == "TRIGGERED"
    assert out["kills"]["K2"]["status"] == "NOT_TRIGGERED"  # nothing to void
    assert out["kills"]["K3"]["status"] == "TRIGGERED"
    assert all(e["decision"]["status"] == "NO_PROMOTE" for e in out["families"].values())


def test_k1_counts_g3_passes_not_full_accepts(tmp_path: Path) -> None:
    """Spec section 8: K1 is '0/16 CAUSE candidates pass G3', not 0/16 ACCEPT."""
    run_root = tmp_path / "g2wall"
    for family in ("O-24", "O-32"):
        for seed in range(8):
            # G3 pins the final state but G2 rejects every clip (chroma flicker).
            write_seed(run_root, family, "cause", seed, "REJECT", "G2")
        for seed in range(4):
            write_seed(run_root, family, "wrong", seed, "REJECT", "G3")
            write_seed(run_root, family, "nocause", seed, "REJECT", "G3")
    controls = tmp_path / "controls.json"
    controls.write_text(json.dumps({"all_correct": True}))
    out = report.build_report(run_root, controls, {"cause": 8, "wrong": 4, "nocause": 4}, None, "x")
    assert out["kills"]["K1"]["status"] == "NOT_TRIGGERED"
    assert "G3-pass 16/16" in out["kills"]["K1"]["detail"]
    assert "full ACCEPT 0" in out["kills"]["K1"]["detail"]
    assert out["families"]["O-24"]["arms"]["cause"]["g3_passed"] == 8
    assert out["families"]["O-24"]["decision"]["status"] == "NO_PROMOTE"


def test_k2_suspect_when_wrong_accepts_and_cause_does_not(tmp_path: Path) -> None:
    run_root = tmp_path / "blind"
    for seed in range(8):
        write_seed(run_root, "O-24", "cause", seed, "REJECT", "G3")
    for seed in range(4):
        write_seed(run_root, "O-24", "wrong", seed, "ACCEPT" if seed < 2 else "REJECT", "G3")
        write_seed(run_root, "O-24", "nocause", seed, "REJECT", "G3")
    for seed in range(8):
        write_seed(run_root, "O-32", "cause", seed, "REJECT", "G3")
    controls = tmp_path / "controls.json"
    controls.write_text(json.dumps({"all_correct": True}))
    out = report.build_report(run_root, controls, {"cause": 8, "wrong": 4, "nocause": 4}, None, "x")
    decision = out["families"]["O-24"]["decision"]
    assert decision["k2_suspect"] and not decision["k2_void"]
    assert any(r.startswith("K2_SUSPECT") for r in decision["reasons"])
    assert out["kills"]["K2"]["status"] == "SUSPECT"
    assert out["kills"]["K1"]["status"] == "TRIGGERED"
    assert "K2_SUSPECT on O-24" in out["kills"]["K1"]["detail"]


def test_caption_confound_is_reported(tmp_path: Path) -> None:
    run_root = tmp_path / "confound"
    for seed in range(8):
        d = write_seed(run_root, "O-24", "cause", seed, "ACCEPT" if seed < 3 else "REJECT", "G3")
        gen = json.loads((d / "gen_report.json").read_text())
        gen["caption"] = "first domino tipped right"
        (d / "gen_report.json").write_text(json.dumps(gen))
    for seed in range(4):
        d = write_seed(run_root, "O-24", "wrong", seed, "REJECT", "G3")
        gen = json.loads((d / "gen_report.json").read_text())
        gen["caption"] = "last domino tipped left"
        (d / "gen_report.json").write_text(json.dumps(gen))
        write_seed(run_root, "O-24", "nocause", seed, "REJECT", "G3")
    controls = tmp_path / "controls.json"
    controls.write_text(json.dumps({"all_correct": True}))
    out = report.build_report(run_root, controls, {"cause": 8, "wrong": 4, "nocause": 4}, None, "x")
    decision = out["families"]["O-24"]["decision"]
    assert decision["status"] == "PROMOTE" and decision["caption_confound"]
    assert any("caption confound" in r for r in decision["reasons"])
    assert "caption confound on O-24" in out["kills"]["K2"]["detail"]


def test_controls_reader_rejects_partial_batteries(tmp_path: Path) -> None:
    path = tmp_path / "c.json"
    path.write_text(json.dumps({"controls": [{"status": "PASS"}, {"status": "FAIL"}]}))
    assert report.read_controls(path)["status"] == "FAIL"
    path.write_text(json.dumps({"status": "OK"}))
    assert report.read_controls(path)["status"] == "OK"
    assert report.read_controls(tmp_path / "absent.json")["status"] == "MISSING"


# --------------------------------------------------------------------------------------
# gallery
# --------------------------------------------------------------------------------------


@needs_ffmpeg
def test_gallery_builds_on_a_partial_run(tmp_path: Path) -> None:
    run_root, input_root, out_dir = (
        tmp_path / "runs" / "smoke",
        tmp_path / "input",
        tmp_path / "page",
    )
    write_input(input_root, "O-24")
    write_input(input_root, "G-21")  # inputs only, nothing generated yet
    write_seed(run_root, "O-24", "cause", 1, "ACCEPT", frames=4)
    write_seed(run_root, "O-24", "cause", 2, "REJECT", "G2b", frames=4)
    write_seed(run_root, "O-24", "cause", 3, None, frames=4)  # ungated
    write_seed(run_root, "O-24", "wrong", 1, None)  # report only, no clip
    page = gallery.build(run_root, input_root, out_dir, None, None, transcode=False)
    (out_dir / "index.html").write_text(page)
    assert 'data-family="O-24"' in page and 'data-family="G-21"' in page
    assert page.count('class="badge accept"') == 1
    assert page.count('class="badge reject"') == 1
    assert 'class="badge ungated"' in page
    assert "fails G2b" in page
    assert "not generated" in page  # pending placeholders
    assert (out_dir / "media" / "O-24" / "cause" / "seed_1.mp4").is_file()
    assert (out_dir / "media" / "O-24" / "plate.png").is_file()
    assert gallery.default_out_dir(run_root) == tmp_path / "smoke"
