"""Checks for the CCNF+ generator seam: the factory, provenance and the arithmetic.

Everything here runs in the local py3.12 venv (cv2 / numpy / PIL only).  That is the
point: the seam exists so a second, non-Wan ground-truth arm can be added without a GPU in
the loop, and the parts that decide what a family will actually emit -- frame quantisation,
resolution multiples, chunk plans -- are pure arithmetic that must be verifiable here
rather than discovered on a three-hour cluster queue.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "natural_alt"))

import backends  # noqa: E402
from backends import base as backend_base  # noqa: E402
from backends import goalforce as goalforce_backend  # noqa: E402
from backends import magi as magi_backend  # noqa: E402

# Every field MagiConfig requires.  ``MagiConfig._check_missing_fields`` raises on a config
# that omits ANY of them, so a partial template is a run-time failure 40 minutes into a pod,
# not a fallback to defaults.  Read off inference/common/config.py.
MAGI_MODEL_FIELDS = {
    "model_name",
    "num_layers",
    "hidden_size",
    "ffn_hidden_size",
    "num_attention_heads",
    "num_query_groups",
    "kv_channels",
    "layernorm_epsilon",
    "apply_layernorm_1p",
    "x_rescale_factor",
    "half_channel_vae",
    "params_dtype",
    "patch_size",
    "t_patch_size",
    "in_channels",
    "out_channels",
    "cond_hidden_ratio",
    "caption_channels",
    "caption_max_length",
    "xattn_cond_hidden_ratio",
    "cond_gating_ratio",
    "gated_linear_unit",
}
MAGI_RUNTIME_FIELDS = {
    "cfg_number",
    "cfg_t_range",
    "prev_chunk_scales",
    "text_scales",
    "noise2clean_kvrange",
    "clean_chunk_kvrange",
    "clean_t",
    "seed",
    "num_frames",
    "video_size_h",
    "video_size_w",
    "num_steps",
    "window_size",
    "fps",
    "chunk_width",
    "t5_pretrained",
    "t5_device",
    "vae_pretrained",
    "scale_factor",
    "temporal_downsample_factor",
    "load",
}
MAGI_ENGINE_FIELDS = {
    "distributed_backend",
    "distributed_timeout_minutes",
    "pp_size",
    "cp_size",
    "cp_strategy",
    "ulysses_overlap_degree",
    "fp8_quant",
    "distill_nearly_clean_chunk_threshold",
    "shortcut_mode",
    "distill",
    "kv_offload",
    "enable_cuda_graph",
}


def _args(**overrides: object) -> SimpleNamespace:
    """Return a namespace carrying both backends' arguments, as one CLI would."""
    defaults = dict(
        goal_force=Path("/nope/goal-force"),
        model_root=Path("/nope/Wan2.2-I2V-A14B"),
        ckpt=Path("/nope/step-3000.safetensors"),
        device="cuda:0",
        vram_reserve_gb=16.0,
        steps=50,
        cfg=5.0,
        dry_run=True,
        torch_fallback=0,
        magi_repo=Path("/nope/MAGI-1"),
        magi_root=Path("/nope/models/MAGI-1"),
        magi_variant="base",
        magi_steps=64,
        magi_fps=24,
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


# --------------------------------------------------------------------------------------
# Factory
# --------------------------------------------------------------------------------------


def test_factory_resolves_both_families_from_one_namespace() -> None:
    goalforce = backends.resolve_backend("goalforce", _args())
    magi = backends.resolve_backend("magi", _args())
    assert isinstance(goalforce, backends.Backend) and isinstance(magi, backends.Backend)
    assert (goalforce.name, goalforce.family) == ("goalforce", "wan2.2")
    assert (magi.name, magi.family) == ("magi", "magi-1")
    # The families must differ: that is the entire point of the second arm.
    assert goalforce.family != magi.family
    assert {"goalforce", "magi"} <= set(backends.backend_names())


def test_factory_is_case_insensitive_and_rejects_unknown_names() -> None:
    assert backends.resolve_backend("  GoalForce ", _args()).name == "goalforce"
    with pytest.raises(ValueError, match="unknown backend"):
        backends.resolve_backend("sora", _args())
    with pytest.raises(ValueError, match="unknown backend"):
        backends.resolve_backend("", _args())


def test_factory_reads_backend_specific_arguments() -> None:
    magi = backends.resolve_backend("magi", _args(magi_variant="distill", magi_steps=8))
    assert magi.variant == "distill" and magi.steps == 8
    assert magi.spec.model_id == "MAGI-1-4.5B-distill"
    goalforce = backends.resolve_backend("goalforce", _args(steps=12, cfg=3.5))
    assert goalforce.steps == 12 and goalforce.cfg == 3.5


def test_every_registered_backend_is_importable_and_declares_a_known_family() -> None:
    for name in backends.backend_names():
        backend = backends.resolve_backend(name, _args())
        assert backend.spec.family in backends.FAMILIES
        assert backend.spec.name == name
        assert backend.spec.size_multiple >= 1 and backend.spec.native_fps > 0


# --------------------------------------------------------------------------------------
# Provenance
# --------------------------------------------------------------------------------------


def test_provenance_carries_the_identity_fields_and_is_json_serialisable() -> None:
    for name in backends.backend_names():
        backend = backends.resolve_backend(name, _args())
        provenance = backend.provenance()
        assert {"backend", "family", "model_id", "licence", "spec"} <= set(provenance)
        assert provenance["backend"] == backend.name
        assert provenance["family"] == backend.family
        spec = provenance["spec"]
        assert set(spec) == set(backend.spec.to_dict())
        # A clip report is written as JSON; anything unserialisable fails on the pod.
        json.loads(json.dumps(provenance))


def test_provenance_names_the_licence_that_must_reach_the_dataset_card() -> None:
    assert backends.resolve_backend("magi", _args()).provenance()["licence"] == "Apache-2.0"
    goalforce = backends.resolve_backend("goalforce", _args()).provenance()
    assert "MIT" in goalforce["licence"] and "Apache-2.0" in goalforce["licence"]


def test_last_stats_is_none_before_anything_is_generated() -> None:
    for name in backends.backend_names():
        assert backends.resolve_backend(name, _args()).last_stats() is None


def test_generation_stats_round_trips_to_a_report_shaped_mapping() -> None:
    stats = backends.GenerationStats(
        elapsed_s=12.3456,
        peak_vram_gb=8.98765,
        frames_generated=120,
        frames_returned=96,
        frames_trimmed=24,
        extra={"mode": "i2v"},
    )
    payload = stats.to_dict()
    assert payload["elapsed_s"] == 12.35 and payload["peak_vram_gb"] == 8.988
    assert payload["frames_trimmed"] == 24 and payload["extra"] == {"mode": "i2v"}


# --------------------------------------------------------------------------------------
# Shared arithmetic
# --------------------------------------------------------------------------------------


def test_require_multiple_refuses_rather_than_rounds() -> None:
    assert backend_base.require_multiple(720, 16, "height", "magi") == 720
    with pytest.raises(ValueError, match="multiple of 16"):
        backend_base.require_multiple(721, 16, "height", "magi")
    with pytest.raises(ValueError, match="positive"):
        backend_base.require_multiple(0, 16, "height", "magi")
    # The message names the two legal neighbours so the fix is obvious in a pod log.
    with pytest.raises(ValueError, match="720 and 736"):
        backend_base.require_multiple(721, 16, "height", "magi")


def test_round_up_to_multiple() -> None:
    assert backend_base.round_up_to_multiple(0, 16) == 0
    assert backend_base.round_up_to_multiple(1, 16) == 16
    assert backend_base.round_up_to_multiple(480, 16) == 480
    assert backend_base.round_up_to_multiple(481, 16) == 496
    with pytest.raises(ValueError):
        backend_base.round_up_to_multiple(10, 0)
    with pytest.raises(ValueError):
        backend_base.round_up_to_multiple(-1, 16)


# --------------------------------------------------------------------------------------
# Goal Force arithmetic and guards
# --------------------------------------------------------------------------------------


def test_wan_frame_contract_is_4k_plus_1() -> None:
    assert goalforce_backend.frame_contract(81) == 81
    assert goalforce_backend.frame_contract(5) == 5
    for bad in (0, 4, 80, 82, 83, 84):
        with pytest.raises(ValueError, match="4k\\+1"):
            goalforce_backend.frame_contract(bad)


def test_goalforce_refuses_a_motion_prefix_before_touching_the_model() -> None:
    backend = backends.resolve_backend("goalforce", _args())
    assert backend.spec.max_prefix_frames == 0
    with pytest.raises(ValueError, match="ONE frame"):
        backend.generate(
            plate_png=Path("/nope/plate.png"),
            prefix_frames=[object()],
            prompt="p",
            negative_prompt="",
            seed=1,
            num_frames=81,
            height=480,
            width=832,
        )


def test_goalforce_refuses_an_unknown_option_rather_than_dropping_it() -> None:
    backend = backends.resolve_backend("goalforce", _args())
    with pytest.raises(TypeError, match="unknown option"):
        backend.generate(
            plate_png=Path("/nope/plate.png"),
            prefix_frames=None,
            prompt="p",
            negative_prompt="",
            seed=1,
            num_frames=81,
            height=480,
            width=832,
            controll_video="typo",
        )


def test_goalforce_refuses_controlnet_without_a_control_signal(tmp_path: Path) -> None:
    """A silently control-free CAUSE clip would look right and be a wrong result."""
    from PIL import Image

    plate = tmp_path / "plate.png"
    Image.new("RGB", (832, 480)).save(plate)
    backend = backends.resolve_backend("goalforce", _args())
    with pytest.raises(ValueError, match="no control video"):
        backend.generate(
            plate_png=plate,
            prefix_frames=None,
            prompt="p",
            negative_prompt="",
            seed=1,
            num_frames=81,
            height=480,
            width=832,
            use_controlnet=True,
        )


def test_vram_limit_never_falls_below_the_floor() -> None:
    assert goalforce_backend.vram_limit_gb(48.0, 16.0) == 32.0
    assert goalforce_backend.vram_limit_gb(24.0, 16.0) == 8.0
    assert goalforce_backend.vram_limit_gb(10.0, 16.0) == goalforce_backend.MIN_PARAM_VRAM_GB


# --------------------------------------------------------------------------------------
# MAGI frame-count quantisation
# --------------------------------------------------------------------------------------


def test_magi_chunk_plan_reproduces_upstream_arithmetic() -> None:
    # Upstream default: 96 frames requested -> 24 latent + 1 prefix latent = 25 -> 5 chunks
    # of 6 latent frames -> 30 latent -> 120 pixel frames written, 24 of them past the ask.
    plan = magi_backend.plan_chunks(96)
    assert plan.prefix_latent_frames == 1
    assert (plan.chunks, plan.latent_frames) == (5, 30)
    assert plan.frames_expected == 120 and plan.frames_trimmed == 24
    assert plan.to_dict()["num_frames_requested"] == 96


@pytest.mark.parametrize(
    ("num_frames", "chunks", "frames_expected"),
    [
        (1, 1, 24),
        (20, 1, 24),
        (24, 2, 48),  # 6 latent + 1 prefix = 7 -> spills into a second chunk
        (96, 5, 120),
        (120, 6, 144),
        (209, 9, 216),  # the longest VBVR bench item
    ],
)
def test_magi_chunk_plan_table(num_frames: int, chunks: int, frames_expected: int) -> None:
    plan = magi_backend.plan_chunks(num_frames)
    assert (plan.chunks, plan.frames_expected) == (chunks, frames_expected)
    assert plan.frames_trimmed == frames_expected - num_frames


def test_magi_chunk_plan_output_is_always_a_whole_number_of_chunks() -> None:
    for num_frames in range(1, 260):
        plan = magi_backend.plan_chunks(num_frames)
        assert plan.frames_expected % magi_backend.FRAMES_PER_CHUNK == 0
        assert plan.frames_expected >= num_frames
        assert plan.frames_trimmed == plan.frames_expected - num_frames


def test_magi_rejects_a_non_positive_frame_count() -> None:
    with pytest.raises(ValueError, match="positive"):
        magi_backend.plan_chunks(0)


def test_magi_prefix_quantisation_kills_the_five_frame_plan() -> None:
    """The decision doc's '5-frame analytic prefix' is not expressible on this family."""
    assert magi_backend.prefix_latent_frames(0) == 1
    assert magi_backend.prefix_latent_frames(1) == 1
    assert magi_backend.prefix_latent_frames(4) == 1
    assert magi_backend.prefix_latent_frames(8) == 2
    assert magi_backend.prefix_latent_frames(32) == 8
    with pytest.raises(ValueError, match="render 4 or 8"):
        magi_backend.prefix_latent_frames(5)
    with pytest.raises(ValueError, match="silently truncated"):
        magi_backend.prefix_latent_frames(36)


def test_magi_prefix_moves_the_chunk_boundary() -> None:
    plate_only = magi_backend.plan_chunks(96, prefix_pixel_frames=1)
    with_prefix = magi_backend.plan_chunks(96, prefix_pixel_frames=32)
    assert with_prefix.prefix_latent_frames == 8
    assert with_prefix.chunks > plate_only.chunks


# --------------------------------------------------------------------------------------
# MAGI config
# --------------------------------------------------------------------------------------


def test_magi_config_template_carries_every_field_magiconfig_requires() -> None:
    template = magi_backend.CONFIG_TEMPLATE
    assert set(template) == {"model_config", "runtime_config", "engine_config"}
    assert set(template["model_config"]) == MAGI_MODEL_FIELDS
    assert set(template["runtime_config"]) == MAGI_RUNTIME_FIELDS
    assert set(template["engine_config"]) == MAGI_ENGINE_FIELDS


def test_magi_build_config_patches_paths_size_and_seed() -> None:
    config = magi_backend.build_config(
        load_dir=Path("/outputs/models/MAGI-1/ckpt/magi/4.5B_base"),
        t5_dir=Path("/outputs/models/MAGI-1/ckpt/t5/t5-v1_1-xxl"),
        vae_dir=Path("/outputs/models/MAGI-1/ckpt/vae"),
        seed=7,
        num_frames=48,
        height=480,
        width=832,
        fps=15,
        steps=16,
    )
    runtime = config["runtime_config"]
    assert runtime["load"].endswith("4.5B_base") and runtime["t5_pretrained"].endswith("xxl")
    assert (runtime["video_size_h"], runtime["video_size_w"]) == (480, 832)
    assert (runtime["seed"], runtime["num_frames"], runtime["fps"]) == (7, 48, 15)
    assert runtime["num_steps"] == 16 and runtime["t5_device"] == "cpu"
    # The template must not be mutated by a build.
    assert magi_backend.CONFIG_TEMPLATE["runtime_config"]["seed"] == 1234


def test_magi_build_config_pairs_the_variant_with_its_mandatory_cfg_number() -> None:
    """MagiConfig.from_json asserts cfg_number==3 for base and ==1 for distill."""
    base = magi_backend.build_config(
        Path("l"), Path("t"), Path("v"), 1, 96, 720, 720, variant="base"
    )
    distill = magi_backend.build_config(
        Path("l"), Path("t"), Path("v"), 1, 96, 720, 720, variant="distill"
    )
    assert base["runtime_config"]["cfg_number"] == 3
    assert base["engine_config"]["distill"] is False
    assert distill["runtime_config"]["cfg_number"] == 1
    assert distill["engine_config"]["distill"] is True


def test_magi_build_config_enforces_the_size_multiple_and_rejects_bad_overrides() -> None:
    with pytest.raises(ValueError, match="multiple of 16"):
        magi_backend.build_config(Path("l"), Path("t"), Path("v"), 1, 96, 721, 720)
    with pytest.raises(ValueError, match="unknown variant"):
        magi_backend.build_config(Path("l"), Path("t"), Path("v"), 1, 96, 720, 720, variant="24B")
    with pytest.raises(ValueError, match="no key 'chnk_width'"):
        magi_backend.build_config(
            Path("l"),
            Path("t"),
            Path("v"),
            1,
            96,
            720,
            720,
            runtime_overrides={"chnk_width": 8},
        )


def test_magi_peak_vram_is_read_from_the_line_upstream_prints() -> None:
    log = (
        "Build DiTModel successfully\n"
        "Finish MagiPipeline, max memory allocated: 18.42 GB, max memory reserved: 21.00 GB\n"
    )
    assert magi_backend.parse_peak_vram_gb(log) == 18.42
    assert magi_backend.parse_peak_vram_gb("no such line") is None


# --------------------------------------------------------------------------------------
# MAGI paths and guards
# --------------------------------------------------------------------------------------


def _magi_tree(tmp_path: Path) -> tuple[Path, Path]:
    """Build a minimal MAGI checkout + weights tree so path checks pass."""
    repo = tmp_path / "MAGI-1"
    (repo / "inference" / "pipeline").mkdir(parents=True)
    (repo / "inference" / "pipeline" / "entry.py").write_text("# stub\n")
    (repo / "example" / "assets").mkdir(parents=True)
    (repo / "example" / "assets" / "special_tokens.npz").write_bytes(b"stub")
    root = tmp_path / "models" / "MAGI-1"
    (root / "ckpt" / "magi" / "4.5B_base" / "inference_weight").mkdir(parents=True)
    (root / "ckpt" / "t5" / "t5-v1_1-xxl").mkdir(parents=True)
    (root / "ckpt" / "vae").mkdir(parents=True)
    return repo, root


def test_magi_paths_report_exactly_what_is_missing(tmp_path: Path) -> None:
    repo, root = _magi_tree(tmp_path)
    backend = magi_backend.MagiBackend(repo=repo, weights_root=root)
    assert backend.paths().missing() == []
    backend.load()  # does not raise
    (repo / "example" / "assets" / "special_tokens.npz").unlink()
    missing = backend.paths().missing()
    assert missing == [str(repo / "example" / "assets" / "special_tokens.npz")]
    with pytest.raises(FileNotFoundError, match="special_tokens"):
        backend.load()


def test_magi_variant_selects_the_distill_weight_subdir(tmp_path: Path) -> None:
    repo, root = _magi_tree(tmp_path)
    (root / "ckpt" / "magi" / "4.5B_distill" / "inference_weight.distill").mkdir(parents=True)
    paths = magi_backend.MagiBackend(repo=repo, weights_root=root, variant="distill").paths()
    assert paths.weights.name == "inference_weight.distill"
    assert paths.load.name == "4.5B_distill"
    assert magi_backend.MagiBackend(repo=repo, weights_root=root).paths().weights.name == (
        "inference_weight"
    )


def test_magi_rejects_an_unknown_variant() -> None:
    with pytest.raises(ValueError, match="unknown variant"):
        magi_backend.MagiBackend(variant="24B_distill")


def test_magi_environment_pins_the_relative_special_token_path(tmp_path: Path) -> None:
    repo, root = _magi_tree(tmp_path)
    env = magi_backend.MagiBackend(repo=repo, weights_root=root, device="cuda:0").environment()
    assert env["SPECIAL_TOKEN_PATH"] == str(repo / "example" / "assets" / "special_tokens.npz")
    assert env["PYTHONPATH"].split(":")[0] == str(repo)
    assert env["CUDA_VISIBLE_DEVICES"] == "0"
    assert env["WORLD_SIZE"] == "1" and env["MASTER_ADDR"] == "localhost"
    assert env["OFFLOAD_T5_CACHE"] == "true"


def test_magi_refuses_to_stretch_the_plate_unless_told_to(tmp_path: Path) -> None:
    """ffmpeg_i2v('fit') is a bare scale filter -- it distorts, it does not letterbox."""
    from PIL import Image

    repo, root = _magi_tree(tmp_path)
    plate = tmp_path / "plate.png"
    Image.new("RGB", (832, 480)).save(plate)
    strict = magi_backend.MagiBackend(repo=repo, weights_root=root)
    with pytest.raises(ValueError, match="STRETCHES"):
        strict._check_aspect(plate, 720, 720)
    strict._check_aspect(plate, 480, 832)  # matching aspect is fine
    lenient = magi_backend.MagiBackend(repo=repo, weights_root=root, allow_aspect_change=True)
    lenient._check_aspect(plate, 720, 720)  # warns, does not raise


def test_magi_refuses_an_unknown_option_rather_than_dropping_it(tmp_path: Path) -> None:
    repo, root = _magi_tree(tmp_path)
    backend = magi_backend.MagiBackend(repo=repo, weights_root=root)
    with pytest.raises(TypeError, match="unknown option"):
        backend.generate(
            plate_png=tmp_path / "plate.png",
            prefix_frames=None,
            prompt="p",
            negative_prompt="",
            seed=1,
            control_signal_video="not a magi concept",
        )


def test_magi_weight_manifest_is_empty_rather_than_raising_off_a_missing_dir() -> None:
    assert magi_backend.weight_manifest(Path("/nope/inference_weight")) == []


def test_magi_plan_only_cli_prints_a_plan_without_a_model() -> None:
    rc = magi_backend.main(
        ["--plate", "/nope/plate.png", "--prompt", "p", "--out", "/nope/out", "--plan-only"]
    )
    assert rc == 0


# --------------------------------------------------------------------------------------
# The no-torch contract
# --------------------------------------------------------------------------------------


NO_TORCH_PROBE = """
import sys


class _Blocker:
    def find_module(self, name, path=None):
        return self.find_spec(name, path)

    def find_spec(self, name, path=None, target=None):
        if name == "torch" or name.startswith("torch."):
            raise AssertionError("importing backends pulled in " + name)
        return None


sys.meta_path.insert(0, _Blocker())
sys.path.insert(0, "__NATURAL_ALT__")

import backends
from backends import base, goalforce, magi

# Constructing a backend must not import torch either -- the factory has to work on a
# laptop so the frame arithmetic and the dry run are testable off-cluster.
args = type("A", (), {"dry_run": True})()
for name in backends.backend_names():
    backends.resolve_backend(name, args).provenance()

assert "torch" not in sys.modules, sorted(m for m in sys.modules if m.startswith("torch"))
print("NO_TORCH_OK")
"""


def test_importing_backends_never_imports_torch(tmp_path: Path) -> None:
    """The seam is only useful if it can be exercised without the model stack present."""
    natural_alt = str(Path(__file__).resolve().parents[1] / "scripts" / "natural_alt")
    script = tmp_path / "probe.py"
    script.write_text(NO_TORCH_PROBE.replace("__NATURAL_ALT__", natural_alt))
    result = subprocess.run(
        [sys.executable, str(script)], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "NO_TORCH_OK" in result.stdout


# --------------------------------------------------------------------------------------
# Endpoint conditioning: the terminal-frame condition through the seam
#
# The technique pins the two frames the benchmark actually scores -- the plate as frame 0
# and the analytically composited ANSWER FRAME as the last frame -- and lets the generator
# own everything between.  The open question is whether the Wan2.2-I2V-A14B checkpoint is
# COMPETENT at last-frame conditioning (Wan2.1 shipped a separate FLF2V checkpoint, so the
# code path existing is not proof), which is why ``has_image_pos_emb`` is read off the
# built pipeline rather than assumed, and why a backend that cannot take an ``end_image``
# must refuse instead of quietly generating a first-frame-only clip.
# --------------------------------------------------------------------------------------


def _end_image(size: tuple[int, int] = (832, 480)):  # noqa: ANN202
    from PIL import Image

    return Image.new("RGB", size, (12, 200, 34))


def test_only_goalforce_declares_a_terminal_frame_condition() -> None:
    supported = {
        name: backends.resolve_backend(name, _args()).spec.supports_end_image
        for name in backends.backend_names()
    }
    assert supported["goalforce"] is True
    assert supported["magi"] is False and supported["cosmos"] is False
    # The flag must reach the dataset card / clip report, not just live in memory.
    spec = backends.resolve_backend("goalforce", _args()).provenance()["spec"]
    assert spec["supports_end_image"] is True


def test_require_end_image_support_refuses_rather_than_drops() -> None:
    # No end image: nothing to refuse, whatever the backend supports.
    backend_base.require_end_image_support("magi", False, None)
    backend_base.require_end_image_support("goalforce", True, _end_image())
    with pytest.raises(NotImplementedError, match="end_image"):
        backend_base.require_end_image_support("magi", False, _end_image())


def test_the_protocol_defaults_end_image_to_none_so_old_call_sites_are_unchanged() -> None:
    import inspect

    parameter = inspect.signature(backend_base.Backend.generate).parameters["end_image"]
    assert parameter.default is None
    # It must sit before **options, or a caller's ``end_image=`` would land in the
    # backend-private option bag and be reported as an unknown option.
    names = list(inspect.signature(backend_base.Backend.generate).parameters)
    assert names.index("end_image") < names.index("options")


def test_a_backend_without_end_image_support_fails_loudly(tmp_path: Path) -> None:
    """A silently dropped answer frame is a first-frame-only clip filed as endpoint evidence.

    MAGI and Cosmos have no terminal-frame channel.  Neither may accept the argument and
    ignore it: both route it into their private option bag, which they refuse.  The
    message must NAME ``end_image`` so a pod log says what was rejected.
    """
    from PIL import Image

    plate = tmp_path / "plate.png"
    Image.new("RGB", (832, 480)).save(plate)
    call = dict(
        plate_png=plate,
        prefix_frames=None,
        prompt="p",
        negative_prompt="",
        seed=1,
        num_frames=96,
        height=480,
        width=832,
        end_image=_end_image(),
    )
    for name in ("magi", "cosmos"):
        backend = backends.resolve_backend(name, _args())
        with pytest.raises((NotImplementedError, TypeError, ValueError)) as caught:
            backend.generate(**call)
        assert "end_image" in str(caught.value), (name, str(caught.value))


class _StubPipe:
    """A pipeline that records its call, standing in for the vendored WanVideoPipeline."""

    def __init__(self, has_image_pos_emb: bool | None = True) -> None:
        self.dit = (
            SimpleNamespace()
            if has_image_pos_emb is None
            else SimpleNamespace(has_image_pos_emb=has_image_pos_emb)
        )
        self.calls: list[dict[str, object]] = []
        # ``controlnet_disabled`` (the NO-CAUSE / ENDPOINT path) rebinds these two tuples.
        self.in_iteration_models = ("dit", "controlnet")
        self.in_iteration_models_2 = ("dit2", "controlnet2")

    def __call__(
        self,
        *,
        prompt: str,
        negative_prompt: str,
        input_image: object,
        num_frames: int,
        height: int,
        width: int,
        seed: int,
        tiled: bool,
        cfg_scale: float,
        num_inference_steps: int,
        controlnet: object = None,
        control_signal_video: object = None,
        end_image: object = None,
    ) -> list[object]:
        self.calls.append({"end_image": end_image, "controlnet": controlnet, "seed": seed})
        return [input_image] * num_frames


class _StubPipeWithoutEndImage(_StubPipe):
    """A checkout that predates first-last-frame conditioning."""

    def __call__(  # type: ignore[override]
        self,
        *,
        prompt: str,
        negative_prompt: str,
        input_image: object,
        num_frames: int,
        height: int,
        width: int,
        seed: int,
        tiled: bool,
        cfg_scale: float,
        num_inference_steps: int,
        controlnet: object = None,
        control_signal_video: object = None,
    ) -> list[object]:
        self.calls.append({"end_image": None, "controlnet": controlnet, "seed": seed})
        return [input_image] * num_frames


def _stub_gf() -> object:
    """A ``GoalForce`` whose torch only has to answer the two memory calls."""
    cuda = SimpleNamespace(
        reset_peak_memory_stats=lambda: None,
        max_memory_allocated=lambda: 3 * 2**30,
        is_available=lambda: False,
    )
    return goalforce_backend.GoalForce(
        torch=SimpleNamespace(cuda=cuda, __version__="0.0-stub"),
        pipeline_cls=object,
        model_config_cls=object,
        dataset_cls=object,
        save_video=lambda *a, **k: None,
        diffsynth_file="stub",
        shimmed=[],
    )


def _stub_item() -> dict[str, object]:
    from PIL import Image

    return {"prompt": "p", "video": [Image.new("RGB", (832, 480))], "control_video": None}


def test_end_image_reaches_the_vendored_pipeline_call() -> None:
    pipe = _StubPipe()
    end_image = _end_image()
    frames, elapsed, peak = goalforce_backend.generate_clip(
        _stub_gf(),
        pipe,
        _stub_item(),
        seed=7,
        use_controlnet=False,
        negative_prompt="",
        steps=50,
        cfg=5.0,
        device="cpu",
        num_frames=5,
        end_image=end_image,
    )
    assert len(frames) == 5 and elapsed >= 0.0 and peak == 3.0
    assert pipe.calls[0]["end_image"] is end_image


def test_no_end_image_leaves_the_call_byte_identical_to_the_pre_endpoint_runner() -> None:
    """First-frame-only clips must not gain an ``end_image=None`` keyword.

    ``smoke-v1`` and ``restage-v1`` are resumable, and a keyword the vendored pipeline had
    to default itself is a difference between arms that is not the intervention.
    """
    pipe = _StubPipeWithoutEndImage()
    frames, _, _ = goalforce_backend.generate_clip(
        _stub_gf(),
        pipe,
        _stub_item(),
        seed=7,
        use_controlnet=False,
        negative_prompt="",
        steps=50,
        cfg=5.0,
        device="cpu",
        num_frames=5,
    )
    assert len(frames) == 5 and pipe.calls[0]["end_image"] is None


def test_a_pipeline_that_cannot_take_an_end_image_refuses_instead_of_dropping_it() -> None:
    with pytest.raises(ValueError, match="no end_image keyword"):
        goalforce_backend.generate_clip(
            _stub_gf(),
            _StubPipeWithoutEndImage(),
            _stub_item(),
            seed=7,
            use_controlnet=False,
            negative_prompt="",
            steps=50,
            cfg=5.0,
            device="cpu",
            num_frames=5,
            end_image=_end_image(),
        )


def test_pipeline_end_image_support_is_read_not_guessed() -> None:
    assert goalforce_backend.pipeline_accepts_end_image(_StubPipe()) is True
    assert goalforce_backend.pipeline_accepts_end_image(_StubPipeWithoutEndImage()) is False

    class _Kwargs:
        def __call__(self, **kwargs: object) -> None:  # pragma: no cover - never called
            return None

    # ``**kwargs`` could swallow it: undeterminable is None, never a refusal.
    assert goalforce_backend.pipeline_accepts_end_image(_Kwargs()) is None


def test_has_image_pos_emb_is_read_off_the_dit_and_never_invented() -> None:
    """The key diagnostic: does this checkpoint actually use the terminal frame?"""
    assert goalforce_backend.read_has_image_pos_emb(_StubPipe(has_image_pos_emb=True)) is True
    assert goalforce_backend.read_has_image_pos_emb(_StubPipe(has_image_pos_emb=False)) is False
    # No dit, or a dit without the flag: None, so an unread flag can never read as False.
    assert goalforce_backend.read_has_image_pos_emb(_StubPipe(has_image_pos_emb=None)) is None
    assert goalforce_backend.read_has_image_pos_emb(None) is None
