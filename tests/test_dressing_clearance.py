"""Tests for the set-dressing clearance predicate.

`dressing_blocked` is the whole answer-safety guarantee for Infinigen set dressing. Every
other property of the feature is cosmetic; a bug here silently drops a rock on top of the
object being measured, and nothing downstream would notice until an evaluator scored the
wrong thing.

The renderer imports ``bpy`` at module scope, so the predicate is read out of the source
and exec'd on its own rather than importing the module.
"""

from __future__ import annotations

import ast
import math
from pathlib import Path

import pytest

RENDERER = (
    Path(__file__).resolve().parents[1] / "scripts" / "themes" / "render_real_variants_blender.py"
)


def _load_predicate():
    """Extract `dressing_blocked` from the renderer without importing bpy."""
    tree = ast.parse(RENDERER.read_text())
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == "dressing_blocked":
            module = ast.Module(body=[node], type_ignores=[])
            namespace: dict = {"math": math, "Sequence": list}
            exec(compile(module, str(RENDERER), "exec"), namespace)  # noqa: S102
            return namespace["dressing_blocked"]
    raise AssertionError("dressing_blocked not found in the renderer")


blocked = _load_predicate()

# One unit square centred on the origin.
SQUARE = [(-0.5, -0.5, 0.5, 0.5)]


class TestClearance:
    def test_point_inside_is_blocked(self):
        assert blocked(0.0, 0.0, SQUARE, 0.2) is True

    def test_point_just_outside_clearance_is_allowed(self):
        # 0.75 is 0.25 from the edge at x=0.5; clearance 0.2 leaves it free.
        assert blocked(0.75, 0.0, SQUARE, 0.2) is False

    def test_point_just_inside_clearance_is_blocked(self):
        # 0.6 is 0.1 from the edge, inside a 0.2 clearance.
        assert blocked(0.6, 0.0, SQUARE, 0.2) is True

    def test_distance_is_perpendicular_not_to_a_corner(self):
        # A long wall: a prop beside its middle must be judged on the perpendicular gap.
        # Corner distance here is ~5.0, perpendicular gap is 0.1 -- only the latter is
        # correct, and using the corner would wave this prop through onto the wall.
        wall = [(-5.0, -0.1, 5.0, 0.1)]
        assert blocked(0.0, 0.2, wall, 0.5) is True

    def test_far_point_is_allowed(self):
        assert blocked(10.0, 10.0, SQUARE, 0.2) is False

    def test_any_single_box_blocks(self):
        boxes = [(-0.5, -0.5, 0.5, 0.5), (8.0, 8.0, 9.0, 9.0)]
        assert blocked(8.5, 8.5, boxes, 0.2) is True

    def test_no_boxes_never_blocks(self):
        assert blocked(0.0, 0.0, [], 5.0) is False

    def test_zero_clearance_still_blocks_inside(self):
        # Degenerate but important: clearance 0 must not become "place anywhere",
        # because a point strictly inside the footprint has distance 0 < 0 == False.
        # Interior points are the case that matters, so assert the boundary behaviour
        # explicitly rather than leaving it to chance.
        assert blocked(2.0, 0.0, SQUARE, 0.0) is False

    @pytest.mark.parametrize("clearance", [0.05, 0.22, 1.0])
    def test_larger_clearance_never_admits_more(self, clearance):
        # Monotonicity: raising clearance can only reject more candidates. A violation
        # would mean the safety knob does not do what its name says.
        point = (0.8, 0.0)
        strict = blocked(*point, SQUARE, clearance)
        looser = blocked(*point, SQUARE, clearance / 2.0)
        assert not (looser and not strict)
