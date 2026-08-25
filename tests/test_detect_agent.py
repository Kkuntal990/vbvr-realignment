"""Tests for the colour-based agent detector.

The detector exists because CoTracker point tracking reads ``tracked_travel_frac = 0.00``
on O-39 -- it latches onto the static start marker instead of the smooth low-texture
agent. Its two load-bearing behaviours are therefore: it must FOLLOW a moving coloured
object, and when the colour is absent it must fail in a way that both of the gate's guards
catch rather than returning a plausible-looking track.

The second property is the one worth a test. A detector that quietly returns the seed
position with high confidence would sail through a paired gate as "no divergence" and
certify a broken clip.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "themes"))

import detect_agent as da  # noqa: E402

AGENT_RGB = (220, 40, 40)
STEP_PX = 12
AGENT_SIZE = 30
N_FRAMES = 12


def moving_agent_clip() -> np.ndarray:
    """Build a clip of a coloured square sliding left to right on a flat ground.

    Returns:
        ``(T, H, W, 3)`` uint8 RGB frames.
    """
    frames = np.zeros((N_FRAMES, 200, 200, 3), dtype=np.uint8)
    frames[..., 1] = 120
    for index in range(N_FRAMES):
        x = 20 + index * STEP_PX
        # NOTE the leading time index. Omitting it slices the TIME axis with pixel
        # coordinates, silently drawing nothing -- which looks exactly like a detector
        # that cannot see the agent.
        frames[index, 90:120, x : x + AGENT_SIZE] = AGENT_RGB
    return frames


def test_follows_a_moving_agent() -> None:
    """The detector tracks the agent's displacement to within a pixel."""
    frames = moving_agent_clip()
    model = da.ColourAgentModel(target_rgb=AGENT_RGB)
    positions, confidence = da.track_point_by_colour(frames, (35.0, 105.0), model)

    expected_travel = STEP_PX * (N_FRAMES - 1)
    assert positions.shape == (N_FRAMES, 2)
    assert float(positions[-1][0] - positions[0][0]) == pytest.approx(expected_travel, abs=1.0)
    # The agent never changes row, so any vertical drift is detector error.
    assert float(abs(positions[-1][1] - positions[0][1])) < 1.0
    assert confidence.mean() > 0.9


def test_absent_colour_trips_both_gate_guards() -> None:
    """A colour that is not in the clip yields a static, zero-confidence track.

    ``gate_trajectory`` rejects on either signal: zero confidence fails
    ``MIN_VISIBLE_FRACTION`` and zero displacement fails ``DEAD_TRACK_FRACTION``. Both
    must fire, so a missing agent can never be reported as a pass.
    """
    frames = moving_agent_clip()
    model = da.ColourAgentModel(target_rgb=(10, 10, 240))
    positions, confidence = da.track_point_by_colour(frames, (35.0, 105.0), model)

    assert np.isfinite(positions).all(), "NaN would slide past every tolerance comparison"
    assert float(np.abs(np.diff(positions, axis=0)).sum()) == pytest.approx(0.0)
    assert float(confidence.max()) == pytest.approx(0.0)


def test_rgb_to_hsv_matches_across_dtypes() -> None:
    """The conversion must not depend on whether frames arrive as uint8 or float."""
    frame = np.zeros((2, 2, 3), dtype=np.uint8)
    frame[0, 0] = AGENT_RGB
    np.testing.assert_allclose(
        da.rgb_to_hsv(frame), da.rgb_to_hsv(frame.astype(np.float64)), rtol=0, atol=1e-12
    )
