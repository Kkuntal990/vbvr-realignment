"""Unit checks for the hosted-API restyle arms' pure logic.

Nothing here touches the network, a key, or ffmpeg. The invariants under test are the ones
that would silently corrupt a *result* rather than crash a run:

* the letterbox that lets a square guide survive a 16:9-only model must be exactly
  reversible, or ``check_guided_answer.py`` reads the answer at the wrong pixels;
* a knob the API ignores must be refused, not dropped, or it looks like a controlled
  variable in the report when it controlled nothing;
* the Luma mode list must stay ordered weakest-transformation-first, because the sweep walks
  it forwards and reports the first mode that loses the answer.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "natural_alt"))

import google_client  # noqa: E402
import luma_client  # noqa: E402
import run_api_restyle  # noqa: E402

# ----------------------------------------------------------------------------------------
# The letterbox: square guide -> 16:9 model -> square again
# ----------------------------------------------------------------------------------------


def test_square_guide_needs_a_pad_for_a_wide_model() -> None:
    """Our guides are 1024x1024 and Omni emits 16:9 only; unpadded, every pixel moves."""
    box = google_client.aspect_pad_box(1024, 1024, "16:9")
    assert box is not None
    assert box.padded_height == 1024
    assert box.padded_width == 1820  # 1024 * 16/9, rounded to even
    assert box.top == 0
    assert box.left == (1820 - 1024) // 2


def test_pad_is_a_no_op_when_the_aspect_already_matches() -> None:
    """A 16:9 guide must not be re-encoded for nothing."""
    assert google_client.aspect_pad_box(1920, 1080, "16:9") is None


@pytest.mark.parametrize("size", [(1024, 1024), (832, 480), (720, 1280), (513, 407)])
def test_padded_dimensions_are_always_even(size: tuple[int, int]) -> None:
    """Odd dimensions make libx264/yuv420p resample, which moves the answer pixels."""
    box = google_client.aspect_pad_box(size[0], size[1], "16:9")
    if box is None:
        return
    assert box.padded_width % 2 == 0
    assert box.padded_height % 2 == 0


@pytest.mark.parametrize("aspect", ["16:9", "9:16"])
def test_content_survives_the_pad_intact(aspect: str) -> None:
    """The crop back must recover the original box exactly -- no rounding drift."""
    box = google_client.aspect_pad_box(1024, 1024, aspect)
    assert box is not None
    assert box.width == 1024
    assert box.height == 1024
    assert box.left + box.width <= box.padded_width
    assert box.top + box.height <= box.padded_height


@pytest.mark.parametrize("bad", ["16x9", "16:", "0:9", "-16:9", ""])
def test_a_malformed_aspect_is_refused(bad: str) -> None:
    """A silently-accepted aspect string would letterbox to nonsense."""
    with pytest.raises(ValueError):
        google_client.aspect_pad_box(1024, 1024, bad)


# ----------------------------------------------------------------------------------------
# Refusing knobs the API does not have
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("knob", google_client.UNSUPPORTED_VIDEO_KNOBS)
def test_omni_refuses_a_knob_it_cannot_honour(knob: str, tmp_path: Path) -> None:
    """A seed that does nothing would read as a controlled variable in the report."""
    with pytest.raises(ValueError, match="does not accept"):
        google_client.restyle_video(
            client=object(),
            guide=tmp_path / "g.mp4",
            instruction="p",
            dest=tmp_path / "o.mp4",
            **{knob: 1},
        )


def test_omni_refuses_an_unknown_option(tmp_path: Path) -> None:
    """A silently dropped option is a wrong clip that looks right."""
    with pytest.raises(ValueError, match="unknown option"):
        google_client.restyle_video(
            client=object(),
            guide=tmp_path / "g.mp4",
            instruction="p",
            dest=tmp_path / "o.mp4",
            bogus=1,
        )


@pytest.mark.parametrize("bad", ["480p", "8k", "720", ""])
def test_omni_refuses_an_unsupported_resolution(bad: str, tmp_path: Path) -> None:
    """Only 360p/720p/1080p/4k exist; anything else fails after the upload is paid for."""
    with pytest.raises(ValueError, match="resolution must be"):
        google_client.restyle_video(
            client=object(),
            guide=tmp_path / "g.mp4",
            instruction="p",
            dest=tmp_path / "o.mp4",
            resolution=bad,
        )


def test_omni_refuses_a_square_output_aspect(tmp_path: Path) -> None:
    """1:1 is not offered; accepting it would hide the pad this module exists to apply."""
    with pytest.raises(ValueError, match="aspect_ratio must be"):
        google_client.restyle_video(
            client=object(),
            guide=tmp_path / "g.mp4",
            instruction="p",
            dest=tmp_path / "o.mp4",
            aspect_ratio="1:1",
        )


# ----------------------------------------------------------------------------------------
# Luma: the dial is the experiment, so its ordering is load-bearing
# ----------------------------------------------------------------------------------------


def test_modes_are_ordered_weakest_transformation_first() -> None:
    """The sweep walks forwards and stops at the first failure; order IS the result."""
    assert luma_client.MODES[0] == "adhere_1"
    assert luma_client.MODES[-1] == "reimagine_3"
    families = [m.rsplit("_", 1)[0] for m in luma_client.MODES]
    assert families == ["adhere"] * 3 + ["flex"] * 3 + ["reimagine"] * 3
    for group in ("adhere", "flex", "reimagine"):
        levels = [int(m.rsplit("_", 1)[1]) for m in luma_client.MODES if m.startswith(group)]
        assert levels == [1, 2, 3]


@pytest.mark.parametrize("bad", ["adhere", "adhere_4", "ADHERE_1", "strict"])
def test_modify_refuses_an_unknown_mode(bad: str, tmp_path: Path) -> None:
    """A rejected mode after upload costs money; reject before the first byte moves."""
    with pytest.raises(ValueError, match="mode must be"):
        luma_client.modify_video(
            guide=tmp_path / "g.mp4", dest=tmp_path / "o.mp4", prompt="p", key="k", mode=bad
        )


def test_modify_refuses_an_unknown_model(tmp_path: Path) -> None:
    """Only ray-2 and ray-flash-2 accept modify_video."""
    with pytest.raises(ValueError, match="model must be"):
        luma_client.modify_video(
            guide=tmp_path / "g.mp4",
            dest=tmp_path / "o.mp4",
            prompt="p",
            key="k",
            model="ray-3",
        )


def test_missing_key_names_the_environment_variable() -> None:
    """The error has to say what to set, or it costs a round trip to find out."""
    with pytest.raises(luma_client.LumaApiError, match="LUMA_API_KEY"):
        luma_client.api_key(None if not __import__("os").environ.get("LUMA_API_KEY") else "")


def test_google_missing_key_names_the_secret_command() -> None:
    """In-cluster the fix is a kubectl secret; the message carries it."""
    import os  # noqa: PLC0415

    saved = {k: os.environ.pop(k, None) for k in ("GOOGLE_API_KEY", "GEMINI_API_KEY")}
    try:
        with pytest.raises(google_client.GoogleApiError, match="google-api-key"):
            google_client.api_key(None)
    finally:
        for k, v in saved.items():
            if v is not None:
                os.environ[k] = v


# ----------------------------------------------------------------------------------------
# Runner wiring
# ----------------------------------------------------------------------------------------


def test_omni_collapses_to_a_single_mode() -> None:
    """Omni has no adherence dial, so a sweep over it would bill N identical clips."""
    assert run_api_restyle.OMNI_MODE == "omni"
    assert run_api_restyle.OMNI_MODE not in luma_client.MODES


def test_every_provider_has_a_cost_estimate() -> None:
    """The pre-flight estimate is the guard against launching 500 items by accident."""
    parser_choices = ("luma", "omni")
    for provider in parser_choices:
        assert run_api_restyle.COST_PER_CLIP_USD.get(provider, 0.0) > 0


def test_plate_lookup_prefers_the_explicit_root(tmp_path: Path) -> None:
    """Stage-1 plates live outside the guide tree; the explicit root must win."""
    guide_dir = tmp_path / "guides"
    guide_dir.mkdir()
    guide = guide_dir / "ground_truth.mp4"
    guide.write_bytes(b"x")
    (guide_dir / "first_frame_natural.png").write_bytes(b"x")

    plates = tmp_path / "plates" / "O-15"
    plates.mkdir(parents=True)
    (plates / "air_hockey_table.png").write_bytes(b"x")

    found = run_api_restyle.plate_for(guide, tmp_path / "plates", "O-15", "air_hockey_table")
    assert found == plates / "air_hockey_table.png"


def test_plate_lookup_returns_none_when_there_is_no_plate(tmp_path: Path) -> None:
    """No plate is a legitimate state -- the guide's own frame 0 is then the anchor."""
    guide = tmp_path / "ground_truth.mp4"
    guide.write_bytes(b"x")
    assert run_api_restyle.plate_for(guide, None, "O-15", "air_hockey_table") is None


def test_captions_are_shared_with_the_ltx_arm() -> None:
    """Same words across arms, or a difference between them is the prompt, not the model."""
    import run_ltx_guided  # noqa: PLC0415

    assert run_api_restyle.APPEARANCE is run_ltx_guided.APPEARANCE


def test_runner_requires_a_provider() -> None:
    """Defaulting the provider would bill the wrong endpoint on a typo."""
    with pytest.raises(SystemExit):
        run_api_restyle.parse_args(["--out", "/tmp/x"])


def test_runner_defaults_to_the_most_adherent_mode() -> None:
    """The default must be the safest point on the dial, not the middle."""
    args = run_api_restyle.parse_args(["--provider", "luma", "--out", "/tmp/x"])
    assert args.modes == ["adhere_1"]


def test_unknown_provider_is_refused(tmp_path: Path) -> None:
    """restyle_one is reachable from tests and must not fall through silently."""
    args = argparse.Namespace(api_key=None)
    with pytest.raises(ValueError, match="unknown provider"):
        run_api_restyle.restyle_one(
            "runway", tmp_path / "g.mp4", tmp_path / "o.mp4", "cap", "adhere_1", args, None
        )
