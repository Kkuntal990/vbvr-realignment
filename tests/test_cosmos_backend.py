"""Unit checks for the Cosmos3 backend's pure logic and the analytic motion prefix.

Nothing here touches torch, diffusers or the 33 GB checkpoint: the backend keeps every
heavy import inside a function precisely so the size/frame legalisation, the conditioning
index derivation and the guardrail policy can be checked on a laptop.  The numbers the
tests assert against come from the staged checkpoint's own config files (verified
2026-08-27) and are documented in ``docs/cosmos-env-notes.md``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "natural_alt"))

import render_prefix_frames as rpf  # noqa: E402
from backends import base, cosmos  # noqa: E402

REAL_INPUT_ROOT = REPO_ROOT / "outputs" / "natural-alt" / "input"


# ---------------------------------------------------------------------------------------
# Size / frame arithmetic -- vae/config.json scale_factor_spatial 16 x latent patch 2,
# scale_factor_temporal 4, card range 5-400 frames.
# ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(("height", "width"), [(480, 480), (480, 832), (704, 704), (32, 32)])
def test_check_size_accepts_legal_sizes(height: int, width: int) -> None:
    note = cosmos.check_size(height, width)
    assert note == {"height": height, "width": width, "multiple": cosmos.SIZE_MULTIPLE}


@pytest.mark.parametrize(("height", "width"), [(481, 480), (480, 833), (0, 480), (-32, 480)])
def test_check_size_raises_rather_than_rounding(height: int, width: int) -> None:
    """Silently resampling the plate is the error class that cropped every VBVR clip once."""
    with pytest.raises(ValueError):
        cosmos.check_size(height, width)


@pytest.mark.parametrize(
    ("requested", "generated"),
    [
        (189, 189),  # the card's default, 4*47+1
        (81, 81),  # the Goal Force contract length, 4*20+1
        (80, 81),  # rounded UP, then the caller trims 1 frame
        (33, 33),
        (5, 5),  # the minimum
        (3, 5),  # below the minimum: generate 5, return 3
        (397, 397),  # the largest legal length
    ],
)
def test_plan_frames_rounds_up_so_the_trim_is_exact(requested: int, generated: int) -> None:
    used, note = cosmos.plan_frames(requested)
    assert used == generated
    assert used >= requested, "rounding DOWN would return fewer frames than were asked for"
    assert (used - 1) % cosmos.TEMPORAL_STRIDE == 0
    assert note["trimmed"] == used - requested


@pytest.mark.parametrize("bad", [0, -5, 398, 1000])
def test_plan_frames_rejects_what_it_cannot_satisfy(bad: int) -> None:
    with pytest.raises(ValueError):
        cosmos.plan_frames(bad)


# ---------------------------------------------------------------------------------------
# Conditioning -- "Max number of frames = 5" is latent index 0 (frame 0) + 1 (frames 1-4).
# ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(("count", "expected"), [(1, (0,)), (2, (0, 1)), (5, (0, 1))])
def test_condition_frame_indexes(count: int, expected: tuple[int, ...]) -> None:
    assert cosmos.condition_frame_indexes(count) == expected


@pytest.mark.parametrize("bad", [0, 6, -1])
def test_condition_frame_indexes_rejects_out_of_range(bad: int) -> None:
    with pytest.raises(ValueError):
        cosmos.condition_frame_indexes(bad)


def test_trim_prefix_keeps_the_first_five() -> None:
    frames = list(range(7))
    kept, note = cosmos.trim_prefix(frames)
    assert kept == [0, 1, 2, 3, 4], "the trim must drop the TAIL so frame 0 stays the plate"
    assert note == {"supplied": 7, "used": 5, "max": 5, "trimmed": True, "keep": "first"}


def test_trim_prefix_passes_a_legal_prefix_through() -> None:
    kept, note = cosmos.trim_prefix([0, 1, 2])
    assert kept == [0, 1, 2]
    assert note["trimmed"] is False


# ---------------------------------------------------------------------------------------
# Guardrail policy -- OpenMDW-1.1 terminates on bypass, so there is no disable switch.
# ---------------------------------------------------------------------------------------


def test_no_bypass_switch_is_exposed() -> None:
    """No call in the module may pass a falsey safety flag -- prose about it is fine."""
    import ast

    tree = ast.parse(Path(cosmos.__file__).read_text())
    offenders = [
        f"line {node.lineno}: {keyword.arg}=False"
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        for keyword in node.keywords
        if keyword.arg in {"enable_safety_checker", "enable_safety_check"}
        and isinstance(keyword.value, ast.Constant)
        and keyword.value.value is not True
    ]
    assert not offenders, f"guardrail bypass in backends/cosmos.py: {offenders}"
    assert cosmos.guardrail_status()["bypass_allowed"] is False


@pytest.mark.parametrize(
    "env",
    [
        {"COSMOS_DISABLE_GUARDRAIL": "1"},
        {"COSMOS_DISABLE_SAFETY_CHECKER": "true"},
        {"DISABLE_COSMOS_GUARDRAIL": "yes"},
        {"COSMOS_ENABLE_SAFETY_CHECKER": "0"},
        {"COSMOS_ENABLE_SAFETY_CHECKER": "false"},
    ],
)
def test_guardrail_bypass_is_refused(env: dict[str, str]) -> None:
    with pytest.raises(cosmos.GuardrailUnavailableError, match="OpenMDW|Refused|bypass"):
        cosmos.assert_no_guardrail_bypass(env)


@pytest.mark.parametrize(
    "env", [{}, {"COSMOS_DISABLE_GUARDRAIL": "0"}, {"COSMOS_ENABLE_SAFETY_CHECKER": "1"}]
)
def test_guardrail_bypass_allows_the_enabled_states(env: dict[str, str]) -> None:
    cosmos.assert_no_guardrail_bypass(env)


def test_guardrail_status_records_that_the_repo_is_gated() -> None:
    status = cosmos.guardrail_status()
    assert status["gated"] is True
    assert status["repo"].endswith("Cosmos-Guardrail1")
    assert isinstance(status["available"], bool)


# ---------------------------------------------------------------------------------------
# Preflight -- a failed spike must say WHICH check failed, not just raise.
# ---------------------------------------------------------------------------------------


def test_preflight_reports_per_check_instead_of_raising(tmp_path: Path) -> None:
    report = cosmos.preflight(tmp_path / "not-staged")
    assert report["ok"] is False
    assert report["checks"]["model_dir_exists"]["ok"] is False
    assert report["checks"]["has_transformer"]["ok"] is False
    assert "guardrail" in report
    for check in report["checks"].values():
        assert isinstance(check["ok"], bool)


def test_preflight_refuses_a_bypassing_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COSMOS_DISABLE_GUARDRAIL", "1")
    with pytest.raises(cosmos.GuardrailUnavailableError):
        cosmos.preflight(REPO_ROOT)


def test_preflight_reads_the_staged_config_when_present(tmp_path: Path) -> None:
    (tmp_path / "vae").mkdir(parents=True)
    (tmp_path / "model_index.json").write_text(
        json.dumps({"_class_name": "Cosmos3OmniDiffusersPipeline", "_diffusers_version": "0.37.1"})
    )
    (tmp_path / "vae" / "config.json").write_text(
        json.dumps(
            {"_class_name": "AutoencoderKLWan", "_name_or_path": "Wan-AI/Wan2.2-TI2V-5B-Diffusers"}
        )
    )
    report = cosmos.preflight(tmp_path)
    assert report["model_index_class"] == "Cosmos3OmniDiffusersPipeline"
    assert report["vae_class"] == "AutoencoderKLWan"
    assert "Wan" in report["vae_name_or_path"]


# ---------------------------------------------------------------------------------------
# Aspect guard -- the pipeline CENTRE-CROPS a conditioning image to the output aspect.
# ---------------------------------------------------------------------------------------


def test_check_aspect_passes_when_the_plate_matches() -> None:
    note = cosmos.check_aspect((832, 480), 480, 832, allow_aspect_change=False)
    assert note["aspect_changed"] is False


def test_check_aspect_refuses_a_silent_centre_crop() -> None:
    """832x480 -> 1:1 discards the left and right thirds; on O-24 that is dominoes 1 and 8."""
    with pytest.raises(ValueError, match="centre-crops"):
        cosmos.check_aspect((832, 480), 480, 480, allow_aspect_change=False)


def test_check_aspect_allows_an_explicit_opt_in() -> None:
    note = cosmos.check_aspect((832, 480), 480, 480, allow_aspect_change=True)
    assert note["aspect_changed"] is True and note["allowed"] is True


def test_fit_image_is_identity_at_the_target_size() -> None:
    plate = Image.new("RGB", (480, 480), (10, 20, 30))
    assert cosmos.fit_image(plate, 480, 480) is plate


def test_fit_image_resizes_to_the_exact_target() -> None:
    plate = Image.new("RGB", (832, 480), (10, 20, 30))
    assert cosmos.fit_image(plate, 480, 480).size == (480, 480)


class _VideoResult:
    def __init__(self, value: object, attr: str) -> None:
        setattr(self, attr, value)


def test_extract_frames_prefers_the_card_s_video_attribute() -> None:
    frames = [Image.new("RGB", (8, 8)) for _ in range(3)]
    got, attr = cosmos._extract_frames(_VideoResult(frames, "video"))
    assert attr == "video" and len(got) == 3


def test_extract_frames_unwraps_a_nested_frames_list() -> None:
    frames = [Image.new("RGB", (8, 8)) for _ in range(3)]
    got, attr = cosmos._extract_frames(_VideoResult([frames], "frames"))
    assert attr == "frames[0]" and got == frames


def test_extract_frames_fails_loudly_on_an_unknown_shape() -> None:
    with pytest.raises(RuntimeError, match="could not find frames"):
        cosmos._extract_frames(object())


# ---------------------------------------------------------------------------------------
# Backend contract (backends.base.Backend)
# ---------------------------------------------------------------------------------------


@pytest.fixture
def backend(monkeypatch: pytest.MonkeyPatch) -> cosmos.CosmosBackend:
    for name in cosmos._BYPASS_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    return cosmos.CosmosBackend(model_dir="/nonexistent")


def test_spec_carries_the_verified_constants(backend: cosmos.CosmosBackend) -> None:
    spec = backend.spec
    assert spec.name == "cosmos" and spec.family == "cosmos-3"
    assert spec.family in base.FAMILIES
    assert spec.native_fps == 24, "transformer/config.json base_fps is 24, not 16"
    assert spec.size_multiple == 32
    assert spec.frame_quantum == cosmos.TEMPORAL_STRIDE
    assert spec.max_prefix_frames == 5
    assert spec.licence == "OpenMDW-1.1"
    assert "AutoencoderKLWan" in spec.notes, "the shared-VAE caveat must ride on the spec"


def test_backend_is_a_base_backend(backend: cosmos.CosmosBackend) -> None:
    assert isinstance(backend, base.Backend)
    assert backend.name == "cosmos" and backend.family == "cosmos-3"
    assert backend.last_stats() is None


def test_construction_touches_no_weights(backend: cosmos.CosmosBackend) -> None:
    assert backend.pipe is None
    assert backend.fps == cosmos.NATIVE_FPS


def test_from_args_reads_the_cosmos_prefixed_namespace() -> None:
    args = argparse.Namespace(
        cosmos_model_dir="/outputs/models/Cosmos3-Nano",
        cosmos_steps=20,
        cosmos_cfg=4.5,
        cosmos_fps=24,
        cosmos_offload=True,
        device="cuda:1",
        magi_variant="base",  # a sibling backend's arg must not confuse this one
    )
    built = cosmos.CosmosBackend.from_args(args)
    assert built.steps == 20 and built.cfg == 4.5 and built.offload is True
    assert built.device == "cuda:1"


def test_generate_rejects_an_unknown_option(backend: cosmos.CosmosBackend) -> None:
    """A silently dropped control signal is a wrong clip that looks right (base.Backend)."""
    with pytest.raises(ValueError, match="unknown option"):
        backend.generate(
            Path("plate.png"), None, "p", "", 1, 33, 480, 480, control_signal="force.csv"
        )


def test_provenance_before_a_run_still_identifies_the_family(
    backend: cosmos.CosmosBackend,
) -> None:
    prov = backend.provenance()
    assert prov["backend"] == "cosmos" and prov["family"] == "cosmos-3"
    assert prov["licence"] == "OpenMDW-1.1"
    assert prov["stats"] is None
    assert prov["call"]["fps"] == 24.0
    assert prov["call"]["prompt_format"] == "plain"


# ---------------------------------------------------------------------------------------
# Analytic motion prefix
# ---------------------------------------------------------------------------------------


def _write_ball_item(root: Path) -> Path:
    """A minimal O-32-shaped item: an 832x480 plate with one ball and a straight path."""
    item = root / "O-32"
    (item / "images").mkdir(parents=True)
    plate = np.full((480, 832, 3), 60, dtype=np.uint8)
    plate[:, :, 1] = np.linspace(0, 255, 832, dtype=np.uint8)[None, :]  # non-flat background
    cv2 = pytest.importorskip("cv2")
    cv2.circle(plate, (120, 240), 20, (30, 30, 220), -1)
    cv2.imwrite(str(item / "images" / "plate.png"), plate)
    layout = {
        "family": "O-32",
        "variant": "unit_test",
        "objects": [
            {
                "name": "ball",
                "role": "projectile",
                "bbox": [100, 220, 140, 260],
                "centroid": [120.0, 240.0],
                "hsv_lo": [0, 80, 40],
                "hsv_hi": [180, 255, 255],
            }
        ],
        "expected": {
            "path": [[120.0, 240.0], [700.0, 240.0]],
            "endpoint_xy": [700.0, 240.0],
            "at_rest_last_frames": 8,
        },
    }
    (item / "layout.json").write_text(json.dumps(layout))
    return item


def test_total_frames_for_puts_the_twin_schedule_on_the_generator_time_base() -> None:
    # 5.4 s of Goal Force motion at Cosmos's native 24 fps is 130 frames, not 81.
    assert rpf.total_frames_for(24.0, rpf.SOURCE_DURATION_S, 5) == 130
    assert rpf.total_frames_for(15.0, rpf.SOURCE_DURATION_S, 5) == 81


@pytest.mark.parametrize("bad_fps", [0.0, -24.0])
def test_total_frames_for_rejects_a_nonpositive_rate(bad_fps: float) -> None:
    with pytest.raises(ValueError):
        rpf.total_frames_for(bad_fps, 5.4, 5)


def test_motion_onset_finds_the_first_moved_frame() -> None:
    base = np.zeros((16, 16, 3), dtype=np.uint8)
    frames = [base.copy() for _ in range(6)]
    frames[3][4:8, 4:8] = 255
    frames[4][4:8, 4:8] = 255
    assert rpf.motion_onset(frames) == 3


def test_motion_onset_reports_a_still_clip() -> None:
    frames = [np.zeros((16, 16, 3), dtype=np.uint8) for _ in range(5)]
    assert rpf.motion_onset(frames) == 5


def test_render_prefix_frames_starts_on_the_plate_and_then_moves(tmp_path: Path) -> None:
    item = _write_ball_item(tmp_path)
    frames, result = rpf.render_prefix_frames(item, 5, fps=24.0)
    assert len(frames) == 5
    assert all(f.size == (832, 480) for f in frames)
    assert result.total_frames == 130
    assert result.padded_frames == 0
    # Frame 0 is (within the inpaint round trip) the plate: the G1 anchor gate needs it.
    assert result.frame_mad[0] < 0.5
    # ...and the window is strictly opening motion, not five copies of the plate.
    assert result.frame_mad[-1] > result.frame_mad[0]
    assert result.onset_index >= 1


def test_render_prefix_frames_refuses_more_than_cosmos_accepts(tmp_path: Path) -> None:
    item = _write_ball_item(tmp_path)
    with pytest.raises(ValueError, match="MAX_PREFIX_FRAMES"):
        rpf.render_prefix_frames(item, 6, fps=24.0)


def test_render_prefix_frames_rejects_a_nonpositive_count(tmp_path: Path) -> None:
    item = _write_ball_item(tmp_path)
    with pytest.raises(ValueError):
        rpf.render_prefix_frames(item, 0, fps=24.0)


def test_write_prefix_round_trips_its_manifest(tmp_path: Path) -> None:
    item = _write_ball_item(tmp_path)
    paths, result = rpf.write_prefix(item, 5, fps=24.0)
    assert len(paths) == 5 and all(p.exists() for p in paths)
    manifest = json.loads((item / rpf.PREFIX_DIR / rpf.MANIFEST_NAME).read_text())
    assert manifest["num_frames"] == 5 and manifest["fps"] == 24.0
    assert manifest["family"] == "O-32"
    kept_paths, kept = rpf.write_prefix(item, 5, fps=24.0)
    assert kept_paths == paths
    assert kept.onset_index == result.onset_index


@pytest.mark.parametrize("family", ["O-24", "O-32", "G-21", "O-15"])
def test_render_prefix_frames_on_the_real_items(family: str) -> None:
    """The four prepared CCNF items must each yield a moving 5-frame prefix at 24 fps."""
    item = REAL_INPUT_ROOT / family
    if not (item / "layout.json").exists():
        pytest.skip(f"{item} is not staged in this checkout")
    frames, result = rpf.render_prefix_frames(item, 5, fps=24.0)
    assert len(frames) == 5
    assert result.frame_mad[0] < 0.5, "prefix frame 0 must still be the plate"
    assert max(result.frame_mad) > result.frame_mad[0], f"{family}: the prefix never moves"
    assert cosmos.condition_frame_indexes(len(frames)) == (0, 1)
