"""Unit checks for the LTX-2.5 backend's pure logic.

Nothing here touches torch, diffusers or the staged checkpoint: the backend keeps every
heavy import inside a function so the size/frame legalisation, the VAE quanta derivation
and -- most importantly -- the prompt-enhancer refusal can be checked on a laptop.  The
quanta asserted against come from the real ``vae/config.json`` of
``Lightricks/LTX-2.5-Diffusers`` (read 2026-09-01): ``patch_size`` 4 with
``downsample_type`` ``[spatial, temporal, spatiotemporal, spatiotemporal]``, giving 32 px
spatially and 8 frames temporally.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "natural_alt"))

from backends import base, ltx  # noqa: E402

REAL_VAE_CONFIG = {
    "patch_size": 4,
    "downsample_type": ["spatial", "temporal", "spatiotemporal", "spatiotemporal"],
}


# ---------------------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------------------


def test_backend_is_registered() -> None:
    """The registry resolves ``ltx`` and the family is in the closed vocabulary."""
    assert "ltx" in base.BACKEND_REGISTRY
    assert "ltx-2" in base.FAMILIES


def test_spec_declares_no_prefix_and_no_end_image() -> None:
    """LTX-2 is plate-only; the spec must say so rather than silently drop conditioning."""
    spec = ltx.LtxBackend().spec
    assert spec.max_prefix_frames == 0
    assert spec.supports_end_image is False
    assert spec.family == "ltx-2"
    assert spec.native_fps == 24


def test_from_args_reads_defaults_off_a_bare_namespace() -> None:
    """One namespace carries every family's flags, so each must have a default."""
    backend = ltx.LtxBackend.from_args(argparse.Namespace())
    assert backend.model_dir == ltx.DEFAULT_MODEL_DIR
    assert backend.offload is True


# ---------------------------------------------------------------------------------------
# Frame and size quantisation
# ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("requested", "generated", "trimmed"),
    [(1, 1, 0), (9, 9, 0), (81, 81, 0), (80, 81, 1), (99, 105, 6), (121, 121, 0)],
)
def test_plan_frames_rounds_up_to_8k_plus_1(requested: int, generated: int, trimmed: int) -> None:
    """LTX emits 8k+1 frames; the overshoot is reported, never hidden."""
    got, note = ltx.plan_frames(requested)
    assert (got, note["trimmed"]) == (generated, trimmed)
    assert note["requested"] == requested
    assert (got - 1) % ltx.TEMPORAL_STRIDE == 0 or got == 1


def test_plan_frames_rejects_non_positive() -> None:
    """A zero-length clip is a caller bug, not something to round up."""
    with pytest.raises(ValueError, match="must be positive"):
        ltx.plan_frames(0)


def test_check_size_accepts_the_plate_grid() -> None:
    """832x480 -- the size the natural plates are fitted to -- is legal."""
    assert ltx.check_size(480, 832)["size_multiple"] == 32


@pytest.mark.parametrize(("height", "width"), [(480, 833), (470, 832), (1254, 1254)])
def test_check_size_refuses_off_grid(height: int, width: int) -> None:
    """Off-grid sizes raise rather than round, which would resample the plate."""
    with pytest.raises(ValueError, match="multiple of 32"):
        ltx.check_size(height, width)


def test_vae_quanta_matches_module_constants() -> None:
    """The constants must equal what the shipped VAE config implies."""
    derived = ltx.vae_quanta(REAL_VAE_CONFIG)
    assert derived == {"size_multiple": ltx.SIZE_MULTIPLE, "temporal_stride": ltx.TEMPORAL_STRIDE}


def test_vae_quanta_is_undeterminable_without_the_fields() -> None:
    """A config we cannot read yields zeros, which preflight reports as a failed check."""
    assert ltx.vae_quanta({}) == {"size_multiple": 0, "temporal_stride": 0}


# ---------------------------------------------------------------------------------------
# Aspect guard
# ---------------------------------------------------------------------------------------


def test_check_aspect_passes_a_matched_plate() -> None:
    """A plate already at the generation aspect is unchanged."""
    note = ltx.check_aspect((832, 480), 480, 832, allow_change=False)
    assert note["changed"] is False


def test_check_aspect_refuses_an_unapproved_change() -> None:
    """Cropping and stretching every clip is an error this project already shipped once."""
    with pytest.raises(ValueError, match="crop"):
        ltx.check_aspect((1254, 1254), 480, 832, allow_change=False)


def test_check_aspect_allows_an_approved_change() -> None:
    """The guard is opt-out, and records that it was opted out of."""
    note = ltx.check_aspect((1254, 1254), 480, 832, allow_change=True)
    assert note["changed"] is True
    assert note["allowed"] is True


# ---------------------------------------------------------------------------------------
# The prompt enhancer -- the point of this backend's paranoia
# ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "param",
    ["enable_prompt_enhancement", "enhance_prompt", "use_prompt_enhancer", "prompt_enhancer"],
)
def test_resolve_enhancer_kwarg_finds_each_spelling(param: str) -> None:
    """Diffusers has spelled this differently; the name is discovered, not hard-coded."""
    assert ltx.resolve_enhancer_kwarg(["prompt", "image", param]) == param


def test_resolve_enhancer_kwarg_refuses_when_absent() -> None:
    """No provable way to disable it means no generation: the caption is the variable."""
    with pytest.raises(ltx.PromptEnhancerError, match="cannot be proven off"):
        ltx.resolve_enhancer_kwarg(["prompt", "image", "num_frames"])


# ---------------------------------------------------------------------------------------
# Conditioning refusals
# ---------------------------------------------------------------------------------------


def test_generate_refuses_a_motion_prefix(tmp_path: Path) -> None:
    """A dropped prefix would file a plate-only clip under the prefix arm."""
    plate = tmp_path / "plate.png"
    Image.new("RGB", (832, 480), "grey").save(plate)
    backend = ltx.LtxBackend(model_dir=tmp_path)
    with pytest.raises(ValueError, match="plate only"):
        backend.generate(plate, [Image.new("RGB", (832, 480))], "p", "", 0, 81, 480, 832)


def test_generate_refuses_an_end_image(tmp_path: Path) -> None:
    """A dropped terminal condition looks like endpoint evidence and is not."""
    plate = tmp_path / "plate.png"
    Image.new("RGB", (832, 480), "grey").save(plate)
    backend = ltx.LtxBackend(model_dir=tmp_path)
    with pytest.raises(NotImplementedError, match="terminal-frame"):
        backend.generate(
            plate, None, "p", "", 0, 81, 480, 832, end_image=Image.new("RGB", (832, 480))
        )


def test_generate_refuses_an_unknown_option(tmp_path: Path) -> None:
    """A silently dropped option is a wrong clip that looks right."""
    plate = tmp_path / "plate.png"
    Image.new("RGB", (832, 480), "grey").save(plate)
    backend = ltx.LtxBackend(model_dir=tmp_path)
    with pytest.raises(ValueError, match="unknown option"):
        backend.generate(plate, None, "p", "", 0, 81, 480, 832, flow_shift=3.0)


# ---------------------------------------------------------------------------------------
# Preflight
# ---------------------------------------------------------------------------------------


def test_preflight_flags_a_missing_checkpoint(tmp_path: Path) -> None:
    """An absent model_index is reported as a failed check, not an exception."""
    report = ltx.preflight(tmp_path)
    assert report["ok"] is False
    names = {c["name"]: c["ok"] for c in report["checks"]}
    assert names["model_index"] is False


def test_preflight_accepts_the_real_configs(tmp_path: Path) -> None:
    """With the shipped configs in place, only the diffusers check can still fail."""
    (tmp_path / "vae").mkdir()
    (tmp_path / "model_index.json").write_text(
        json.dumps({"_class_name": "LTX2Pipeline", "prompt_enhancer": ["transformers", "X"]})
    )
    (tmp_path / "vae" / "config.json").write_text(json.dumps(REAL_VAE_CONFIG))
    report = ltx.preflight(tmp_path)
    names = {c["name"]: c["ok"] for c in report["checks"]}
    assert names["pipeline_class"] is True
    assert names["vae_quanta"] is True
    assert names["has_prompt_enhancer"] is True


def test_fit_image_is_a_noop_at_target_size() -> None:
    """Resizing a correctly sized plate would cost quality for nothing."""
    image = Image.new("RGB", (832, 480), "grey")
    assert ltx.fit_image(image, 480, 832) is image


def test_resolve_enhancer_prefers_the_real_diffusers_name() -> None:
    """diffusers 0.40.0 spells it enable_prompt_enhancement; that must win."""
    params = ["prompt", "image", "enable_prompt_enhancement", "enhance_prompt"]
    assert ltx.resolve_enhancer_kwarg(params) == "enable_prompt_enhancement"


def test_to_pil_accepts_float_and_uint8_frames() -> None:
    """LTX can hand back numpy in either range; both must become RGB images."""
    import numpy as np
    from backends.ltx import _to_pil

    assert _to_pil(np.zeros((4, 4, 3), dtype=np.uint8)).mode == "RGB"
    assert _to_pil(np.ones((4, 4, 3), dtype=np.float32)).getpixel((0, 0)) == (255, 255, 255)


# ---------------------------------------------------------------------------------------
# Timing: the ltx-v1 defect this arm exists to fix
# ---------------------------------------------------------------------------------------


def test_frames_for_covers_the_twin_event() -> None:
    """Each family must be given enough frames to depict its WHOLE event.

    ltx-v1 asked for a fixed 81 frames at 24 fps (3.38 s) against twin events of 4.0-6.6 s.
    O-32's ball then covered 91% of its analytic path and scored "still moving at the end",
    because the clip stopped before the deceleration being scored.
    """
    import run_ltx_families as R

    for key in ("O-32__physics_ramp", "O-15", "O-24__nb", "G-21__theatre_curtain"):
        frames, note = R.frames_for(key, 24.0)
        assert (frames - 1) % 8 == 0, f"{key}: {frames} is not on LTX's 8k+1 grid"
        assert note["depicted_s"] >= note["twin_duration_s"], (
            f"{key}: {note['depicted_s']}s depicted < {note['twin_duration_s']}s twin"
        )
        assert frames > 81, f"{key}: {frames} is no better than the ltx-v1 default"


def test_frames_for_tracks_frame_rate() -> None:
    """Halving the frame rate must halve the frame count, not the depicted duration."""
    import run_ltx_families as R

    fast, fast_note = R.frames_for("O-24__nb", 24.0)
    slow, slow_note = R.frames_for("O-24__nb", 12.0)
    assert slow < fast
    assert abs(slow_note["depicted_s"] - fast_note["depicted_s"]) < 0.25
