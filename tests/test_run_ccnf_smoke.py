"""Pure-function checks for the CCNF+ Goal Force runner (no torch, no model)."""

from __future__ import annotations

import importlib.util
import json
import sys
import types
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "natural_alt"))

import run_ccnf_smoke as runner  # noqa: E402

BASE_ROW = {
    "image": "plate.png",
    "projectile_force_angle": "94.9",
    "projectile_force_magnitude": "350",
    "projectile_coordx": "138",
    "projectile_coordy": "145",
    "projectile_mass": "-1",
    "target_indirect_force_angle": "-1.0",
    "target_indirect_force_magnitude": "-1.0",
    "target_coordx": "-1",
    "target_coordy": "-1",
    "target_mass": "-1",
    "width": "832",
    "height": "480",
    "caption": "A green billiard ball on a table, locked camera.",
}


def test_seed_plan_is_canonical_order_and_paired() -> None:
    plan = runner.build_seed_plan(
        ["nocause", "cause", "wrong"], 20260826, {"cause": 3, "wrong": 2, "nocause": 2}
    )
    assert plan == [
        ("cause", 20260826),
        ("cause", 20260827),
        ("cause", 20260828),
        ("wrong", 20260826),
        ("wrong", 20260827),
        ("nocause", 20260826),
        ("nocause", 20260827),
    ]
    assert runner.build_seed_plan(["cause"], 1, {"cause": 1, "wrong": 4}) == [("cause", 1)]
    with pytest.raises(ValueError):
        runner.build_seed_plan(["bogus"], 1, {})


def test_endpoint_runs_first_so_a_preempted_run_still_carries_the_new_arm() -> None:
    """Ordering is the whole reason ARMS is a tuple: a pod is preempted mid-plan.

    ``endpoint`` is the arm this run exists to measure, so it must be complete before a
    single CAUSE seed is spent -- 75 min/clip means a partial run is the normal case.
    """
    assert runner.ARMS[:2] == ("endpoint", "endpoint_cause")
    plan = runner.build_seed_plan(
        ["cause", "nocause", "endpoint_cause", "endpoint"],
        500,
        {"endpoint": 2, "endpoint_cause": 1, "cause": 1, "nocause": 1},
    )
    assert plan == [
        ("endpoint", 500),
        ("endpoint", 501),
        ("endpoint_cause", 500),
        ("cause", 500),
        ("nocause", 500),
    ]
    # Arms are paired on identical noise, endpoint arms included.
    assert plan[0][1] == plan[2][1] == plan[3][1] == plan[4][1] == 500


def test_endpoint_isolates_the_answer_frame_from_the_impulse() -> None:
    """``endpoint`` = end frame only; ``endpoint_cause`` = end frame AND impulse.

    If ``endpoint`` also carried the ControlNet the run could not say which mechanism
    moved the number -- two failed cause-conditioning runs are exactly why the arms are
    separated.
    """
    assert runner.arm_uses_end_image("endpoint") and runner.arm_uses_end_image("endpoint_cause")
    assert not any(runner.arm_uses_end_image(a) for a in ("cause", "wrong", "nocause"))
    assert not runner.arm_uses_controlnet("endpoint")
    assert runner.arm_uses_controlnet("endpoint_cause")
    assert runner.arm_uses_controlnet("cause") and runner.arm_uses_controlnet("wrong")
    assert not runner.arm_uses_controlnet("nocause")
    # The control-free endpoint arm reads the control-free CSV; every arm has one.
    assert set(runner.ARM_CSV) == set(runner.ARMS)
    assert runner.ARM_CSV["endpoint"] == "nocause.csv"
    assert runner.ARM_CSV["endpoint_cause"] == "cause.csv"


def test_answer_frame_is_found_where_render_answer_frame_writes_it(tmp_path: Path) -> None:
    """``render_answer_frame.write_answer_frame`` writes to the ITEM dir, not ``images/``.

    Both locations resolve, but the item directory wins and is what a missing-frame error
    names, so the message points at the file the renderer would have produced.
    """
    from PIL import Image

    item = tmp_path / "O-32__physics_ramp"
    (item / "images").mkdir(parents=True)
    assert runner.answer_frame_path(tmp_path, "O-32__physics_ramp") == item / "answer_frame.png"

    Image.new("RGB", (8, 8)).save(item / "images" / "answer_frame.png")
    assert runner.answer_frame_path(tmp_path, "O-32__physics_ramp") == (
        item / "images" / "answer_frame.png"
    )
    Image.new("RGB", (8, 8)).save(item / "answer_frame.png")
    assert runner.answer_frame_path(tmp_path, "O-32__physics_ramp") == item / "answer_frame.png"
    assert runner.answer_frame_path(tmp_path, "O-32__physics_ramp", "alt.png").name == "alt.png"


def test_clip_dir_contract(tmp_path: Path) -> None:
    assert runner.clip_dir(tmp_path, "O-24", "cause", 7) == tmp_path / "O-24" / "cause" / "seed_7"
    multi = runner.clip_dir(tmp_path, "O-24", "wrong", 7, row_index=1, n_rows=2)
    assert multi == tmp_path / "O-24" / "wrong" / "row1_seed_7"


def test_resume_detection_needs_video_and_generated_report(tmp_path: Path) -> None:
    directory = tmp_path / "seed_1"
    directory.mkdir()
    assert not runner.is_complete(directory)
    (directory / runner.CANDIDATE_NAME).write_bytes(b"\x00" * 16)
    assert not runner.is_complete(directory)
    (directory / runner.REPORT_NAME).write_text(json.dumps({"status": "dry_run"}))
    assert not runner.is_complete(directory)
    (directory / runner.REPORT_NAME).write_text(json.dumps({"status": "generated"}))
    assert runner.is_complete(directory)
    (directory / runner.REPORT_NAME).write_text("{not json")
    assert not runner.is_complete(directory)


def test_csv_round_trip_and_typing(tmp_path: Path) -> None:
    path = tmp_path / "cause.csv"
    row = dict(BASE_ROW, caption='Dominoes, "eight" of them,\nlocked camera.')
    runner.write_csv_rows([row], path)
    rows = runner.read_csv_rows(path)
    assert rows == [row]
    typed = runner.typed_csv_row(rows[0])
    assert typed["projectile_force_angle"] == 94.9
    assert typed["projectile_force_magnitude"] == 350 and isinstance(
        typed["projectile_force_magnitude"], int
    )
    assert typed["target_indirect_force_angle"] == -1 and isinstance(
        typed["target_indirect_force_angle"], int
    )
    assert typed["caption"] == row["caption"]
    assert typed["image"] == "plate.png"


def test_read_csv_rejects_missing_columns_and_empty(tmp_path: Path) -> None:
    path = tmp_path / "bad.csv"
    path.write_text("image,caption\nplate.png,x\n")
    with pytest.raises(ValueError, match="missing Goal Force columns"):
        runner.read_csv_rows(path)
    empty = tmp_path / "empty.csv"
    empty.write_text(",".join(runner.CSV_COLUMNS) + "\n")
    with pytest.raises(ValueError, match="no rows"):
        runner.read_csv_rows(empty)


def test_expected_blob_path_matches_goal_force_convention() -> None:
    # coordy from the BOTTOM: coordy=480 is the top row; angle 90 moves UP the screen.
    up = runner.expected_blob_path(
        dict(BASE_ROW, projectile_coordy="480", projectile_force_angle="90")
    )
    assert up["start_xy"] == pytest.approx([138.0, 0.0])
    assert up["screen_dx"] == pytest.approx(0.0, abs=1e-9)
    assert up["screen_dy"] < 0
    right = runner.expected_blob_path(dict(BASE_ROW, projectile_force_angle="0"))
    assert right["screen_dx"] > 0 and right["screen_dy"] == pytest.approx(0.0, abs=1e-9)
    # Displacement spans W/8 .. W/2 over the 30..400 magnitude range.
    weakest = runner.expected_blob_path(dict(BASE_ROW, projectile_force_magnitude="30"))
    strongest = runner.expected_blob_path(dict(BASE_ROW, projectile_force_magnitude="400"))
    assert weakest["displacement_px"] == pytest.approx(832 / 8)
    assert strongest["displacement_px"] == pytest.approx(832 / 2)
    none = runner.expected_blob_path(dict(BASE_ROW, projectile_force_magnitude="-1"))
    assert none["direct_force"] is False


def test_calibration_rows() -> None:
    rows = runner.build_calibration_rows(BASE_ROW)
    ids = [cid for cid, _ in rows]
    assert ids == ["angle_0", "angle_90", "angle_180", "mag_100", "mag_250", "mag_400"]
    for cid, row in rows:
        assert row["image"] == "plate.png" and row["caption"] == BASE_ROW["caption"]
        assert row["target_indirect_force_magnitude"] == "-1.0"
    assert rows[0][1]["projectile_force_magnitude"] == "250"
    assert rows[3][1]["projectile_force_angle"] == "94.9"
    with pytest.raises(ValueError):
        runner.build_calibration_rows(dict(BASE_ROW, projectile_force_magnitude="-1"))
    with pytest.raises(ValueError):
        runner.build_calibration_rows(dict(BASE_ROW, target_indirect_force_magnitude="200"))


def test_frame_contract() -> None:
    assert runner.frame_contract(81) == 81
    for bad in (80, 4, 82):
        with pytest.raises(ValueError):
            runner.frame_contract(bad)


def test_expected_weight_paths() -> None:
    paths = runner.expected_weight_paths(Path("/m"))
    assert len(paths) == 14
    assert paths[0] == Path(
        "/m/high_noise_model/diffusion_pytorch_model-00001-of-00006.safetensors"
    )
    assert paths[11] == Path(
        "/m/low_noise_model/diffusion_pytorch_model-00006-of-00006.safetensors"
    )
    assert paths[12].name == "models_t5_umt5-xxl-enc-bf16.pth"
    assert paths[13].name == "Wan2.1_VAE.pth"


def test_provenance_helpers(tmp_path: Path) -> None:
    assert runner.goal_force_commit(tmp_path) == "unknown"
    (tmp_path / "COMMIT").write_text("abc123\n")
    assert runner.goal_force_commit(tmp_path) == "abc123"
    ckpt = tmp_path / "step-3000.safetensors"
    assert runner.checkpoint_sha256(ckpt) is None
    (tmp_path / "step-3000.sha256").write_text("deadbeef  step-3000.safetensors\n")
    assert runner.checkpoint_sha256(ckpt) == "deadbeef"


def test_shim_only_fills_missing_modules() -> None:
    fake = "think_gen_definitely_missing_module"
    sys.modules.pop(fake, None)
    shimmed = runner.shim_optional_modules(("json", fake))
    assert shimmed == [fake]
    assert isinstance(sys.modules[fake], types.ModuleType)
    # transformers calls importlib.util.find_spec("wandb") at import; a spec-less shim makes
    # that raise "wandb.__spec__ is None" (this killed the first smoke pod).
    assert importlib.util.find_spec(fake) is not None
    assert sys.modules["json"].dumps is json.dumps
    sys.modules.pop(fake, None)


def test_control_unit_guard_skips_none_and_delegates_otherwise() -> None:
    calls: list[tuple] = []

    class WanVideoUnit_ControlVideoEmbedder:  # noqa: N801 -- mirrors the vendored name
        def process(self, pipe, control_signal_video, tiled, tile_size, tile_stride):
            calls.append((control_signal_video, tiled))
            return {"control_signal_video_latents": "latents"}

    class OtherUnit:
        def process(self, pipe):
            return {}

    pipe = SimpleNamespace(units=[OtherUnit(), WanVideoUnit_ControlVideoEmbedder()])
    runner.guard_control_unit(pipe)
    unit = pipe.units[1]
    assert (
        unit.process(pipe, control_signal_video=None, tiled=True, tile_size=1, tile_stride=1) == {}
    )
    assert calls == []
    out = unit.process(pipe, control_signal_video="video", tiled=True, tile_size=1, tile_stride=1)
    assert out == {"control_signal_video_latents": "latents"}
    assert calls == [("video", True)]
    with pytest.raises(RuntimeError):
        runner.guard_control_unit(SimpleNamespace(units=[OtherUnit()]))


def test_controlnet_disabled_removes_and_restores() -> None:
    pipe = SimpleNamespace(
        in_iteration_models=("dit", "motion_controller", "vace", "controlnet"),
        in_iteration_models_2=("dit2", "motion_controller", "vace", "controlnet2"),
    )
    with runner.controlnet_disabled(pipe):
        assert pipe.in_iteration_models == ("dit", "motion_controller", "vace")
        assert pipe.in_iteration_models_2 == ("dit2", "motion_controller", "vace")
    assert pipe.in_iteration_models == ("dit", "motion_controller", "vace", "controlnet")
    assert pipe.in_iteration_models_2 == ("dit2", "motion_controller", "vace", "controlnet2")


def test_measure_travel_reads_upward_motion_as_90_degrees() -> None:
    frames = []
    for index in range(runner.TRAVEL_FRAMES):
        frame = np.full((120, 160, 3), 40, dtype=np.uint8)
        cv2.circle(frame, (80, 100 - 4 * index), 6, (230, 30, 30), -1)  # RGB red, moving up
        frames.append(frame)
    hsv_lo, hsv_hi = [0, 120, 120], [10, 255, 255]
    measured = runner.measure_travel(frames, hsv_lo, hsv_hi)
    assert measured["measured"] is True
    assert measured["coverage"] == 1.0
    assert measured["screen_dy"] < 0
    assert measured["angle_deg_ccw_yup"] == pytest.approx(90.0, abs=2.0)
    assert measured["travel_px"] == pytest.approx(4 * (runner.TRAVEL_FRAMES - 1), abs=1.5)
    blank = [np.zeros((120, 160, 3), dtype=np.uint8)] * 5
    assert runner.measure_travel(blank, hsv_lo, hsv_hi)["measured"] is False


def test_projectile_hsv() -> None:
    layout = {
        "objects": [
            {"name": "table", "role": "static"},
            {
                "name": "ball",
                "role": "projectile",
                "hsv_lo": [40, 80, 80],
                "hsv_hi": [80, 255, 255],
            },
        ]
    }
    assert runner.projectile_hsv(layout) == ([40, 80, 80], [80, 255, 255])
    assert runner.projectile_hsv({"objects": [{"role": "projectile"}]}) is None


def test_clip_report_round_trip() -> None:
    report = runner.ClipReport(
        family="O-24",
        arm="cause",
        seed=20260826,
        csv_row=runner.typed_csv_row(BASE_ROW),
        caption="c",
        negative_prompt="n",
        elapsed_s=12.345,
        peak_vram_gb=17.1234,
    )
    payload = report.to_dict()
    assert payload["fps"] == 15 and payload["height"] == 480 and payload["width"] == 832
    assert payload["num_frames"] == 81 and payload["controlnet"] is True
    assert payload["elapsed_s"] == 12.35 and payload["peak_vram_gb"] == 17.123
    json.dumps(payload)


def test_parse_args_index_and_arms() -> None:
    args = runner.parse_args(["--index", "3", "--arms", "cause, nocause", "--dry-run"])
    assert args.families == ["O-15"] and args.arms == ["cause", "nocause"] and args.dry_run
    args = runner.parse_args([])
    assert args.families == list(runner.FAMILIES)
    # --index is a frozen address into the four smoke items and must not have moved.
    assert [runner.parse_args(["--index", str(i)]).families[0] for i in range(4)] == [
        "O-24",
        "O-32",
        "G-21",
        "O-15",
    ]
    # ...and --family still reaches every registry key, re-stagings included.
    for key in runner.SELECTABLE:
        assert runner.parse_args(["--family", key]).families == [key]
    with pytest.raises(SystemExit):
        runner.parse_args(["--index", "4"])
    with pytest.raises(SystemExit):
        runner.parse_args(["--index", "0", "--family", "O-24"])
    with pytest.raises(SystemExit):
        runner.parse_args(["--arms", "cause,bogus"])


def test_parse_args_allows_unregistered_plain_i2v_only_explicitly() -> None:
    args = runner.parse_args(
        [
            "--family",
            "O-15__vipe_unconstrained",
            "--arms",
            "nocause",
            "--allow-unregistered-nocause",
        ]
    )
    assert args.families == ["O-15__vipe_unconstrained"]
    with pytest.raises(SystemExit):
        runner.parse_args(["--family", "O-15__vipe_unconstrained", "--arms", "nocause"])
    with pytest.raises(SystemExit):
        runner.parse_args(
            [
                "--family",
                "O-15__vipe_unconstrained",
                "--arms",
                "cause",
                "--allow-unregistered-nocause",
            ]
        )
    with pytest.raises(SystemExit):
        runner.parse_args(
            [
                "--family",
                "../escape",
                "--arms",
                "nocause",
                "--allow-unregistered-nocause",
            ]
        )


def test_the_arms_default_did_not_grow_so_smoke_v1_resumes_unchanged() -> None:
    """Adding an arm to ARMS must not change what an existing command line plans.

    ``smoke-v1`` and ``restage-v1`` are resumed by their original invocation; a default
    that quietly grew two arms would start generating clips those runs never planned, on a
    budget of ~75 min/clip.
    """
    assert runner.parse_args([]).arms == ["cause", "wrong", "nocause"]
    assert runner.DEFAULT_ARMS == ("cause", "wrong", "nocause")
    assert set(runner.DEFAULT_ARMS) < set(runner.ARMS)


def test_parse_args_accepts_the_endpoint_arms_and_their_seed_counts() -> None:
    args = runner.parse_args(
        [
            "--arms",
            "endpoint, endpoint_cause",
            "--seeds-endpoint",
            "6",
            "--seeds-endpoint-cause",
            "2",
            "--answer-frame-name",
            "answer.png",
        ]
    )
    assert args.arms == ["endpoint", "endpoint_cause"]
    assert args.seeds_endpoint == 6 and args.seeds_endpoint_cause == 2
    assert args.answer_frame_name == "answer.png"


class _FakeTensor:
    """Stands in for the (81, 480, 832, 3) bf16 control video."""

    def to(self, *args, **kwargs):  # noqa: ANN001, ANN002, ANN003, ANN202
        return self

    def numpy(self) -> np.ndarray:
        return np.zeros((2, 4, 4, 3), dtype=np.float32)


class _FakeDataset:
    """Mimics ControlSignalDataset_Balls' validation path without torch."""

    def __init__(self, base_path, metadata_path, is_validation_dataset, num_frames, height, width):  # noqa: ANN001, ANN204
        assert is_validation_dataset and (num_frames, height, width) == (81, 480, 832)
        images = Path(base_path) / "images"
        self.rows = [
            r for r in runner.read_csv_rows(Path(metadata_path)) if (images / r["image"]).is_file()
        ]

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, index: int) -> dict:
        from PIL import Image

        return {
            "video": [Image.new("RGB", (832, 480), (10, 20, 30))],
            "prompt": self.rows[index]["caption"],
            "control_video": _FakeTensor(),
        }


def _fake_goal_force(*_args, **_kwargs) -> runner.GoalForce:
    def save_video(frames, path, fps, quality):  # noqa: ANN001, ANN202
        Path(path).write_bytes(b"stub")

    torch = SimpleNamespace(
        float32="f32",
        bfloat16="bf16",
        __version__="0.0-stub",
        cuda=SimpleNamespace(is_available=lambda: False),
    )
    return runner.GoalForce(
        torch=torch,
        pipeline_cls=object,
        model_config_cls=object,
        dataset_cls=_FakeDataset,
        save_video=save_video,
        diffsynth_file="stub",
        shimmed=[],
    )


def _input_tree(root: Path, family: str, angle: str = "0") -> Path:
    family_dir = root / family
    (family_dir / "images").mkdir(parents=True)
    from PIL import Image

    Image.new("RGB", (832, 480)).save(family_dir / "images" / "plate.png")
    for arm, csv_name in runner.ARM_CSV.items():
        runner.write_csv_rows([dict(BASE_ROW, projectile_force_angle=angle)], family_dir / csv_name)
    (family_dir / "negative_prompt.txt").write_text("hand, finger, camera motion")
    (family_dir / "layout.json").write_text(
        json.dumps(
            {
                "objects": [
                    {"name": "ball", "role": "projectile", "hsv_lo": [0, 0, 0], "hsv_hi": [1, 1, 1]}
                ]
            }
        )
    )
    return family_dir


def test_dry_run_orchestration_with_stubbed_goal_force(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(runner, "import_goal_force", _fake_goal_force)
    inputs = tmp_path / "input"
    _input_tree(inputs, "O-24")
    out = tmp_path / "runs" / "smoke-test"
    rc = runner.main(
        [
            "--dry-run",
            "--family",
            "O-24",
            "--input-root",
            str(inputs),
            "--out",
            str(out),
            "--goal-force",
            str(tmp_path / "gf"),
            "--ckpt",
            str(tmp_path / "step-3000.safetensors"),
            "--seeds-cause",
            "2",
            "--seeds-wrong",
            "1",
            "--seeds-nocause",
            "1",
            "--seed-base",
            "100",
        ]
    )
    assert rc == 0
    cause = json.loads((out / "O-24" / "cause" / "seed_101" / runner.REPORT_NAME).read_text())
    assert cause["status"] == "dry_run" and cause["controlnet"] is True and cause["seed"] == 101
    assert cause["negative_prompt"] == "hand, finger, camera motion"
    assert cause["csv_row"]["projectile_force_magnitude"] == 350
    assert cause["run_name"] == "smoke-test" and cause["fps"] == 15
    assert (out / "O-24" / "cause" / "seed_101" / runner.CONTROL_NAME).is_file()
    assert (out / "O-24" / "cause" / "seed_101" / runner.IMAGE_NAME).is_file()
    nocause = json.loads((out / "O-24" / "nocause" / "seed_100" / runner.REPORT_NAME).read_text())
    assert nocause["controlnet"] is False and nocause["control_signal"] is None
    assert not (out / "O-24" / "nocause" / "seed_100" / runner.CONTROL_NAME).exists()
    summary = json.loads((out / "O-24" / "run_report.json").read_text())
    assert summary["counts"] == {
        "cause": {"dry_run": 2},
        "wrong": {"dry_run": 1},
        "nocause": {"dry_run": 1},
    }


def test_dry_run_calibration_with_stubbed_goal_force(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(runner, "import_goal_force", _fake_goal_force)
    inputs = tmp_path / "input"
    _input_tree(inputs, "O-15", angle="94.9")
    out = tmp_path / "runs" / "calib-test"
    analysis = tmp_path / "analysis" / "ccnf_force_convention.json"
    rc = runner.main(
        [
            "--dry-run",
            "--calibrate",
            "--index",
            "3",
            "--input-root",
            str(inputs),
            "--out",
            str(out),
            "--goal-force",
            str(tmp_path / "gf"),
            "--ckpt",
            str(tmp_path / "step-3000.safetensors"),
            "--analysis-out",
            str(analysis),
        ]
    )
    assert rc == 0
    table = json.loads(analysis.read_text())
    assert [c["calibration_id"] for c in table["clips"]] == [
        "angle_0",
        "angle_90",
        "angle_180",
        "mag_100",
        "mag_250",
        "mag_400",
    ]
    assert all(c["status"] == "dry_run" and c["measured"] is None for c in table["clips"])
    assert table["clips"][1]["expected"]["screen_dy"] < 0  # angle 90 = up the screen
    assert table["clips"][3]["angle_deg"] == 94.9
    assert len(runner.read_csv_rows(out / "O-15" / "calibrate" / "calibrate.csv")) == 6
    assert (out / "O-15" / "calibrate" / "mag_400" / runner.REPORT_NAME).is_file()
    with pytest.raises(SystemExit):
        runner.main(
            [
                "--dry-run",
                "--calibrate",
                "--index",
                "0",
                "--input-root",
                str(inputs),
                "--out",
                str(out),
            ]
        )


def test_dry_run_falls_back_to_csv_only_without_the_vendored_stack(tmp_path: Path) -> None:
    """No diffsynth/torch on the machine: --dry-run still validates inputs and plans."""
    inputs = tmp_path / "input"
    _input_tree(inputs, "O-24")
    out = tmp_path / "runs" / "csv-only"
    rc = runner.main(
        [
            "--dry-run",
            "--family",
            "O-24",
            "--input-root",
            str(inputs),
            "--out",
            str(out),
            "--goal-force",
            str(tmp_path / "missing-goal-force"),
            "--ckpt",
            str(tmp_path / "step-3000.safetensors"),
            "--seeds-cause",
            "1",
            "--seeds-wrong",
            "1",
            "--seeds-nocause",
            "1",
            "--seed-base",
            "7",
        ]
    )
    assert rc == 0
    cause = json.loads((out / "O-24" / "cause" / "seed_7" / runner.REPORT_NAME).read_text())
    assert cause["status"] == "dry_run" and cause["torch_version"] == "none"
    assert cause["control_signal"] is None
    assert (out / "O-24" / "cause" / "seed_7" / runner.IMAGE_NAME).is_file()
    with pytest.raises(ImportError):
        runner.main(
            [
                "--family",
                "O-24",
                "--input-root",
                str(inputs),
                "--out",
                str(tmp_path / "runs" / "wet"),
                "--goal-force",
                str(tmp_path / "missing-goal-force"),
                "--ckpt",
                str(tmp_path / "step-3000.safetensors"),
            ]
        )


def test_vram_limit_keeps_an_activation_reserve() -> None:
    # L40 (44.4 GB): 28.4 GB of parameters stay resident, 16 GB free for activations.
    assert runner.vram_limit_gb(44.4, 16.0) == pytest.approx(28.4)
    # 24 GB card: most of the DiT streams from host RAM.
    assert runner.vram_limit_gb(24.0, 16.0) == pytest.approx(8.0)
    # never below the floor, even on a tiny card
    assert runner.vram_limit_gb(10.0, 16.0) == runner.MIN_PARAM_VRAM_GB


def test_is_oom_matches_cuda_messages() -> None:
    assert runner.is_oom(RuntimeError("CUDA out of memory. Tried to allocate 864.00 MiB"))
    assert not runner.is_oom(RuntimeError("shape mismatch"))


# --------------------------------------------------------------------------------------
# The gen_report.json field contract
#
# Four jobs generate against a staged copy of this file, and every downstream reader
# (ccnf_postprocess, report_ccnf, build_ccnf_gallery, report_passk) addresses the report by
# key.  A rename or a drop therefore corrupts a run that is already in flight, so the field
# set is pinned here rather than left to review.  Adding a key is allowed; both lists below
# must be updated together and deliberately.
# --------------------------------------------------------------------------------------

# Read off /outputs/natural-alt/runs/smoke-v1/O-24/cause/seed_20260826/gen_report.json,
# generated 2026-08-26 by the pre-seam runner.
SHIPPED_GEN_REPORT_FIELDS = frozenset(
    {
        "arm",
        "blob_end_in_frame",
        "calibration_id",
        "caption",
        "cfg_scale",
        "ckpt_sha256",
        "control_signal",
        "controlnet",
        "created_at",
        "csv",
        "csv_row",
        "elapsed_s",
        "error",
        "expected_blob_path",
        "family",
        "fps",
        "goal_force_commit",
        "gpu_product",
        "height",
        "image_condition",
        "negative_prompt",
        "num_frames",
        "num_frames_out",
        "num_inference_steps",
        "output",
        "peak_vram_gb",
        "row_index",
        "run_name",
        "seed",
        "status",
        "torch_fallback",
        "torch_version",
        "vram_limit_gb",
        "width",
    }
)

# Added by the backend seam so the two-arm agreement report can SHOW the model family
# instead of asserting it.
SEAM_GEN_REPORT_FIELDS = frozenset({"backend", "backend_family"})

# Added by endpoint conditioning.  ``end_image`` is the answer frame the model was actually
# handed (never inferred from the arm name), and ``has_image_pos_emb`` is the diagnostic for
# whether the Wan2.2-I2V-A14B checkpoint is competent at last-frame conditioning at all --
# the open question the run exists to answer, so it must reach disk.
ENDPOINT_GEN_REPORT_FIELDS = frozenset({"end_image", "has_image_pos_emb"})

ADDED_GEN_REPORT_FIELDS = SEAM_GEN_REPORT_FIELDS | ENDPOINT_GEN_REPORT_FIELDS


def _minimal_report(**kwargs: object) -> runner.ClipReport:
    """Build a ClipReport with only the fields that have no default."""
    base = dict(
        family="O-24",
        arm="cause",
        seed=20260826,
        csv_row=runner.typed_csv_row(BASE_ROW),
        caption="c",
        negative_prompt="n",
    )
    base.update(kwargs)
    return runner.ClipReport(**base)  # type: ignore[arg-type]


def test_gen_report_keeps_every_shipped_field() -> None:
    """No field the running jobs write may be renamed or dropped."""
    keys = set(_minimal_report().to_dict())
    assert SHIPPED_GEN_REPORT_FIELDS <= keys, sorted(SHIPPED_GEN_REPORT_FIELDS - keys)
    assert keys == SHIPPED_GEN_REPORT_FIELDS | ADDED_GEN_REPORT_FIELDS, sorted(
        keys ^ (SHIPPED_GEN_REPORT_FIELDS | ADDED_GEN_REPORT_FIELDS)
    )


def test_a_pre_seam_report_still_rebuilds_and_only_gains_the_seam_fields() -> None:
    """Resume re-reads reports written before the seam existed; they must still load."""
    legacy = {
        k: v for k, v in _minimal_report().to_dict().items() if k not in ADDED_GEN_REPORT_FIELDS
    }
    rebuilt = runner.ClipReport(
        **{k: v for k, v in legacy.items() if k in runner.ClipReport.__dataclass_fields__}
    )
    assert rebuilt.backend == "" and rebuilt.backend_family == ""
    # A pre-endpoint clip is first-frame-only and its checkpoint flag was never read; both
    # must default to None rather than to a value that reads as evidence.
    assert rebuilt.end_image is None and rebuilt.has_image_pos_emb is None
    round_tripped = rebuilt.to_dict()
    assert set(round_tripped) - set(legacy) == set(ADDED_GEN_REPORT_FIELDS)
    assert not set(legacy) - set(round_tripped)


def test_backend_family_is_not_named_family() -> None:
    """A bare ``family`` key in the provenance would collide and mislabel the model.

    ``ClipReport`` is built as ``ClipReport(family=<item code>, **provenance.to_dict())``,
    so a provenance key called ``family`` raises TypeError; and ``report_passk`` would read
    the VBVR item code (``O-24``) as the model family, reporting perfect family
    independence between two runs of the SAME generator.
    """
    provenance = runner.Provenance(
        goal_force_commit="abc",
        ckpt_sha256=None,
        torch_version="2.4.0",
        gpu_product="NVIDIA A10",
        torch_fallback=0,
        run_name="smoke-v1",
        backend="goalforce",
        backend_family="wan2.2",
    )
    payload = provenance.to_dict()
    assert "family" not in payload
    assert payload["backend_family"] == "wan2.2" and payload["backend"] == "goalforce"
    # The spread that would raise if the key were named ``family``.
    report = runner.ClipReport(
        family="O-24",
        arm="cause",
        seed=1,
        csv_row={},
        caption="c",
        negative_prompt="n",
        **payload,
    )
    assert report.family == "O-24" and report.backend_family == "wan2.2"


def test_backend_family_matches_the_backend_spec() -> None:
    """The stamped family must be the backend's own, from the closed vocabulary."""
    import backends
    from backends.base import FAMILIES, resolve_backend

    assert backends is not None
    backend = resolve_backend("goalforce", SimpleNamespace())
    assert backend.family in FAMILIES
    report = _minimal_report(backend=backend.name, backend_family=backend.family)
    assert report.to_dict()["backend_family"] == backend.spec.family == "wan2.2"


# --------------------------------------------------------------------------------------
# Endpoint conditioning through the runner
#
# The technique pins the two frames the EvalKit audit says carry the score: the plate as
# frame 0 and the analytically composited ANSWER FRAME as the last frame.  What must hold
# here is plumbing, and it is worth pinning because the failure mode is silent -- a clip
# generated WITHOUT the answer frame but filed under the ``endpoint`` arm would read as
# "endpoint conditioning does not help" when nothing was conditioned.
# --------------------------------------------------------------------------------------


def _write_answer_frame(family_dir: Path, size: tuple[int, int] = (832, 480)) -> Path:
    from PIL import Image

    path = family_dir / runner.ANSWER_FRAME_NAME
    Image.new("RGB", size, (200, 30, 30)).save(path)
    return path


def _endpoint_argv(
    inputs: Path,
    out: Path,
    tmp_path: Path,
    arms: str = "endpoint,endpoint_cause",
    family: str = "O-32",
) -> list[str]:
    """One seed per arm, seed 300, so a test asserts on clips rather than on counts."""
    return [
        "--family",
        family,
        "--arms",
        arms,
        "--input-root",
        str(inputs),
        "--out",
        str(out),
        "--goal-force",
        str(tmp_path / "gf"),
        "--ckpt",
        str(tmp_path / "step-3000.safetensors"),
        "--seeds-endpoint",
        "1",
        "--seeds-endpoint-cause",
        "1",
        "--seeds-cause",
        "1",
        "--seeds-wrong",
        "1",
        "--seeds-nocause",
        "1",
        "--seed-base",
        "300",
    ]


def test_dry_run_exercises_the_endpoint_path_without_a_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(runner, "import_goal_force", _fake_goal_force)
    inputs = tmp_path / "input"
    family_dir = _input_tree(inputs, "O-32")
    answer = _write_answer_frame(family_dir)
    out = tmp_path / "runs" / "endpoint-test"

    assert runner.main(["--dry-run", *_endpoint_argv(inputs, out, tmp_path)]) == 0

    endpoint = json.loads((out / "O-32" / "endpoint" / "seed_300" / runner.REPORT_NAME).read_text())
    assert endpoint["status"] == "dry_run"
    assert endpoint["end_image"] == str(answer)
    # ControlNet OFF: the endpoint arm isolates first-last-frame conditioning.
    assert endpoint["controlnet"] is False
    assert endpoint["control_signal"] is None
    # Never invented: nothing was built, so the checkpoint flag was never read.
    assert endpoint["has_image_pos_emb"] is None

    both = json.loads(
        (out / "O-32" / "endpoint_cause" / "seed_300" / runner.REPORT_NAME).read_text()
    )
    assert both["end_image"] == str(answer) and both["controlnet"] is True
    assert (out / "O-32" / "endpoint_cause" / "seed_300" / runner.CONTROL_NAME).is_file()

    counts = json.loads((out / "O-32" / "run_report.json").read_text())["counts"]
    assert counts == {"endpoint": {"dry_run": 1}, "endpoint_cause": {"dry_run": 1}}


def test_a_missing_answer_frame_fails_the_endpoint_arm_loudly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No silent fallback to a first-frame-only clip filed as endpoint evidence."""
    monkeypatch.setattr(runner, "import_goal_force", _fake_goal_force)
    inputs = tmp_path / "input"
    _input_tree(inputs, "O-32")  # deliberately no answer_frame.png
    out = tmp_path / "runs" / "endpoint-missing"

    assert runner.main(["--dry-run", *_endpoint_argv(inputs, out, tmp_path)]) == 1

    report = json.loads((out / "O-32" / "endpoint" / "seed_300" / runner.REPORT_NAME).read_text())
    assert report["status"] == "failed"
    assert runner.ANSWER_FRAME_NAME in report["error"] and report["end_image"] is None
    # The non-endpoint arms are untouched by a missing answer frame.
    assert runner.main(["--dry-run", *_endpoint_argv(inputs, out, tmp_path, arms="cause")]) == 0
    cause = json.loads((out / "O-32" / "cause" / "seed_300" / runner.REPORT_NAME).read_text())
    assert cause["status"] == "dry_run" and cause["end_image"] is None


def test_a_dataset_build_failure_writes_its_report_instead_of_killing_the_family() -> None:
    """The failure path builds a report from an EMPTY csv row; it must survive one.

    Found while wiring the endpoint arms: ``expected_blob_path({})`` raises ``KeyError``,
    so before the guard ANY dataset-build failure (a missing answer frame, an unreadable
    CSV) crashed the whole family run instead of recording which arm could not start.
    """
    report = _minimal_report(csv_row={})
    payload = runner.ClipReport(
        family="O-32",
        arm="endpoint",
        seed=1,
        csv_row={},
        caption="",
        negative_prompt="",
    ).to_dict()
    assert payload["expected_blob_path"] is None and payload["blob_end_in_frame"] is None
    assert report.to_dict()["csv_row"] == {}


def test_end_image_reaches_the_backend_and_the_checkpoint_flag_reaches_the_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The two facts a reader of ``endpoint-v1`` needs: was it conditioned, and did it count."""
    from backends.base import GenerationStats
    from PIL import Image

    monkeypatch.setattr(runner, "import_goal_force", _fake_goal_force)
    inputs = tmp_path / "input"
    family_dir = _input_tree(inputs, "O-32")
    answer = _write_answer_frame(family_dir)
    out = tmp_path / "runs" / "endpoint-wet"
    calls: list[dict] = []

    def fake_generate(self, **kwargs):  # noqa: ANN001, ANN003, ANN202
        calls.append(kwargs)
        self._last_stats = GenerationStats(
            elapsed_s=1.0,
            peak_vram_gb=8.9,
            frames_generated=runner.NUM_FRAMES,
            frames_returned=runner.NUM_FRAMES,
            extra={"has_image_pos_emb": True, "vram_limit_gb": 8.0},
        )
        return [Image.new("RGB", (832, 480))] * runner.NUM_FRAMES

    monkeypatch.setattr(runner.GoalForceBackend, "generate", fake_generate)
    assert runner.main(_endpoint_argv(inputs, out, tmp_path, arms="endpoint,cause")) == 0

    by_arm = {call["use_controlnet"]: call for call in calls}
    assert len(calls) == 2, calls
    endpoint_call = by_arm[False]
    cause_call = by_arm[True]
    assert endpoint_call["end_image"] is not None
    assert endpoint_call["end_image"].size == (832, 480)
    # The impulse arm is unchanged: no end image, so its clips stay comparable to smoke-v1.
    assert cause_call["end_image"] is None

    report = json.loads((out / "O-32" / "endpoint" / "seed_300" / runner.REPORT_NAME).read_text())
    assert report["status"] == "generated"
    assert report["end_image"] == str(answer)
    assert report["has_image_pos_emb"] is True
    cause_report = json.loads(
        (out / "O-32" / "cause" / "seed_300" / runner.REPORT_NAME).read_text()
    )
    assert cause_report["end_image"] is None and cause_report["has_image_pos_emb"] is True
