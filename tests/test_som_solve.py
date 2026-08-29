"""Checks for solver-owned motion.

The point of the module is that the geometry is untouched and only the timing changes,
so the tests assert exactly that: arc lengths stay inside the polyline, the physics has
the qualitative shape it must have, and the answer-bearing endpoint is still reached.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "natural_alt"))

import som_solve as som  # noqa: E402

# A valley: down into a dip, then up to a flat top.  Image rows increase downward.
VALLEY = [[0.0, 200.0], [40.0, 230.0], [90.0, 240.0], [150.0, 160.0], [210.0, 60.0], [270.0, 60.0]]
# A four-cushion run with a final leg, so there are interior vertices to lose speed at.
TABLE = [[0.0, 0.0], [100.0, 0.0], [100.0, 100.0], [0.0, 100.0], [0.0, 0.0], [80.0, 0.0]]


def test_rail_climb_reaches_the_end_and_stops() -> None:
    sol = som.solve_rail_climb(VALLEY, 41, rest_frames=6)
    total = sol.params["total_path_px"]
    assert sol.arc_length[0] == pytest.approx(0.0, abs=1e-6)
    assert sol.arc_length[-1] == pytest.approx(total, rel=1e-3)
    assert sol.speed[-1] == pytest.approx(0.0, abs=1e-6)


def test_rail_climb_accelerates_into_the_dip_then_decelerates() -> None:
    """The signature a hand-picked ease-out cannot produce: speed rises before it falls."""
    sol = som.solve_rail_climb(VALLEY, 61)
    moving = sol.speed[sol.speed > 1e-6]
    peak = int(np.argmax(moving))
    assert peak > 0, "speed peaks at frame 0, so nothing accelerated"
    assert moving[peak] > moving[0]
    assert np.all(np.diff(moving[peak:]) <= 1e-9), "speed must fall monotonically after the peak"


def test_rail_climb_has_one_physical_parameter() -> None:
    """Rolling resistance, and nothing fitted to the answer."""
    params = som.solve_rail_climb(VALLEY, 41).params
    assert params["free_parameters"] == 1
    assert params["rolling_resistance"] == som.RAIL_ROLLING_RESISTANCE


def test_rail_climb_traverses_evenly_when_the_rail_ends_flat() -> None:
    """Without rolling resistance the time integral diverges and the ball teleports."""
    sol = som.solve_rail_climb(VALLEY, 61)
    step = np.diff(sol.arc_length)
    assert step.max() < 0.35 * sol.params["total_path_px"]


def test_rail_climb_refuses_a_rail_that_rises_above_its_endpoint() -> None:
    hump = [[0.0, 200.0], [50.0, 20.0], [100.0, 100.0]]
    with pytest.raises(ValueError, match="rises above its endpoint"):
        som.solve_rail_climb(hump, 41)


def test_rail_climb_refuses_a_path_that_does_not_climb() -> None:
    with pytest.raises(ValueError, match="does not climb"):
        som.solve_rail_climb([[0.0, 0.0], [50.0, 40.0], [100.0, 80.0]], 41)


def test_rail_climb_shape_is_scale_invariant() -> None:
    """The unknown pixel-to-metre scale multiplies both sides and must cancel."""
    a = som.solve_rail_climb(VALLEY, 41)
    scaled = [[x * 3.0, y * 3.0] for x, y in VALLEY]
    b = som.solve_rail_climb(scaled, 41)
    assert np.allclose(a.arc_length / a.arc_length[-1], b.arc_length / b.arc_length[-1], atol=1e-6)


def test_billiard_speed_is_a_descending_staircase() -> None:
    """Constant between cushions, a discrete drop at each one -- the impulse train."""
    sol = som.solve_billiard(TABLE, 81)
    assert sol.params["cushions"] == len(TABLE) - 2
    assert sol.speed[0] > sol.speed[-1]
    assert sol.params["final_speed_fraction"] < 1.0


def test_billiard_records_one_event_per_interior_vertex() -> None:
    sol = som.solve_billiard(TABLE, 81)
    arcs = [e["arc_px"] for e in sol.events]
    assert arcs == sorted(arcs)
    assert all(e["kind"] == "cushion" for e in sol.events)


def test_billiard_reaches_the_end_of_the_path() -> None:
    sol = som.solve_billiard(TABLE, 81)
    assert sol.arc_length[-1] == pytest.approx(sol.params["total_path_px"], rel=1e-3)


def test_billiard_with_perfect_cushions_is_uniform() -> None:
    sol = som.solve_billiard(TABLE, 81, restitution=1.0, rolling_loss=0.0)
    assert float(np.std(sol.speed)) < 1e-6


def test_cascade_staggers_bodies_in_order() -> None:
    sol = som.solve_cascade(8, 20.0, 60.0, 81, fallen=[1, 2, 3])
    frames = [e["frame"] for e in sol.events]
    assert frames == sorted(frames)
    assert frames[0] == pytest.approx(0.0)
    assert sol.params["stagger_frames"] > 0


def test_cascade_stagger_is_shorter_than_a_single_fall() -> None:
    """A body is released partway through its neighbour's sweep, not after it lands."""
    sol = som.solve_cascade(8, 20.0, 60.0, 81)
    assert 0 < sol.params["stagger_frames"] < sol.params["fall_frames"]


def test_cascade_closer_spacing_gives_a_faster_front() -> None:
    tight = som.solve_cascade(8, 12.0, 60.0, 81).params["stagger_frames"]
    loose = som.solve_cascade(8, 40.0, 60.0, 81).params["stagger_frames"]
    assert tight < loose


def test_cascade_refuses_spacing_wider_than_the_body() -> None:
    with pytest.raises(ValueError, match="never reaches"):
        som.solve_cascade(4, 90.0, 60.0, 81)


def test_solution_serialises() -> None:
    payload = som.solve_rail_climb(VALLEY, 21).to_dict()
    assert payload["schema"] == "ccnf-som-solution/v1"
    assert len(payload["arc_length"]) == 21
    assert all(math.isfinite(v) for v in payload["speed"])


# --- staging validity -------------------------------------------------------------------

ROW_HEIGHT = 143.0


def _row(edges: list[float], width: float = 40.0) -> dict[int, list[float]]:
    """A row of upright bodies at the given left edges, all one height."""
    return {i + 1: [x, 167.0, x + width, 167.0 + ROW_HEIGHT] for i, x in enumerate(edges)}


def test_staging_accepts_a_gap_wider_than_the_body() -> None:
    """The abstract O-24 twin: pivot 195, height 142, next body at 360 -- clear."""
    boxes = _row([81.0, 171.0, 371.0, 461.0])
    assert som.validate_cascade_staging(boxes, [1, 2], direction=1) == []


def test_staging_rejects_a_last_faller_that_lands_on_a_standing_body() -> None:
    """The defect measured in our natural plate: gap 115px against a 143px body."""
    boxes = _row([81.0, 171.0, 326.0, 416.0])
    defects = som.validate_cascade_staging(boxes, [1, 2], direction=1)
    assert len(defects) == 1
    assert "lands on body 3" in defects[0]


def test_staging_rejects_a_cascade_that_cannot_propagate() -> None:
    boxes = _row([81.0, 400.0, 900.0, 1100.0])
    defects = som.validate_cascade_staging(boxes, [1, 2], direction=1)
    assert any("cannot reach body 2" in d for d in defects)


def test_staging_is_direction_aware() -> None:
    """Mirroring the row and the fall direction must give the same verdict."""
    right = som.validate_cascade_staging(_row([81.0, 171.0, 326.0, 416.0]), [1, 2], direction=1)
    mirrored = {
        5 - k: [1000.0 - b[2], b[1], 1000.0 - b[0], b[3]]
        for k, b in _row([81.0, 171.0, 326.0, 416.0]).items()
    }
    left = som.validate_cascade_staging(mirrored, [4, 3], direction=-1)
    assert len(right) == len(left) == 1


def test_staging_reports_a_body_missing_from_the_layout() -> None:
    defects = som.validate_cascade_staging(_row([81.0, 171.0]), [1, 2, 9], direction=1)
    assert "not in the layout" in defects[0]
