"""Consecutive dominoes must not occupy the same space.

`domino_rest_angles` solves each faller's resting angle. Its original form solved one
contact mode analytically -- this domino's top-front corner against its neighbour's back
face -- and treated that as the answer. There are two modes: as the front domino rotates
toward flat its bottom-back corner LIFTS OFF THE GROUND and drives into the face of the
one behind it, and which mode binds depends on both angles. MEASURED on all five real O-24
samples before the fix: 4.61% to 10.99% of a domino's area shared with its neighbour, with
each one's corner inside the other.

The renderer imports ``bpy`` at module scope, so the functions are read out of the source
and exec'd on their own rather than importing the module.
"""

from __future__ import annotations

import ast
import math
from itertools import pairwise
from pathlib import Path
from typing import Sequence

import pytest

RENDERER = (
    Path(__file__).resolve().parents[1] / "scripts" / "themes" / "render_real_variants_blender.py"
)
WANTED = ("domino_outline", "convex_overlap_area", "largest_clear_angle", "domino_rest_angles")


def _load() -> dict:
    """Extract the domino geometry helpers without importing bpy."""
    tree = ast.parse(RENDERER.read_text())
    namespace: dict = {"math": math, "Sequence": Sequence, "FLAT_REST_DEGREES": 86.0}
    found = set()
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in WANTED:
            exec(  # noqa: S102 - reading our own source, not user input
                compile(ast.Module(body=[node], type_ignores=[]), str(RENDERER), "exec"),
                namespace,
            )
            found.add(node.name)
    missing = set(WANTED) - found
    if missing:
        raise AssertionError(f"renderer no longer defines {sorted(missing)}")
    return namespace


NS = _load()
outline = NS["domino_outline"]
overlap = NS["convex_overlap_area"]
rest_angles = NS["domino_rest_angles"]

UNIT = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]


@pytest.mark.parametrize(
    ("other", "expected"),
    [
        (UNIT, 1.0),
        ([(0.5, 0.0), (1.5, 0.0), (1.5, 1.0), (0.5, 1.0)], 0.5),
        ([(0.5, 0.5), (1.5, 0.5), (1.5, 1.5), (0.5, 1.5)], 0.25),
        ([(2.0, 0.0), (3.0, 0.0), (3.0, 1.0), (2.0, 1.0)], 0.0),
        ([(1.0, 0.0), (2.0, 0.0), (2.0, 1.0), (1.0, 1.0)], 0.0),
        ([(0.25, 0.25), (0.75, 0.25), (0.75, 0.75), (0.25, 0.75)], 0.25),
    ],
)
def test_overlap_area_is_correct(other: list, expected: float) -> None:
    """The instrument first. An overlap test that cannot measure overlap proves nothing."""
    assert overlap(UNIT, other) == pytest.approx(expected, abs=1e-9)


def test_upright_domino_outline_is_the_body() -> None:
    """At zero rotation the outline is the body itself, standing on the ground."""
    corners = outline(0.0, 0.0, 0.2, 1.0)
    assert min(x for x, _ in corners) == pytest.approx(-0.2)
    assert max(x for x, _ in corners) == pytest.approx(0.0)
    assert min(z for _, z in corners) == pytest.approx(0.0)
    assert max(z for _, z in corners) == pytest.approx(1.0)


def test_flat_domino_lies_down_on_its_width() -> None:
    """At 90 degrees the body lies flat, so its height becomes reach and width becomes rise."""
    width, height = 0.2, 1.0
    corners = outline(0.0, 90.0, width, height)
    assert max(x for x, _ in corners) == pytest.approx(height)
    assert max(z for _, z in corners) == pytest.approx(width)
    assert min(z for _, z in corners) == pytest.approx(0.0)


# (label, gaps, height, width, count) drawn from the five real O-24 bench samples' shapes.
CHAINS = [
    ("tight", [0.5] * 7, 0.95, 0.20, 8),
    ("wide", [0.85] * 7, 0.95, 0.20, 8),
    ("mixed", [0.62, 1.40, 0.52, 0.50, 0.64, 0.62, 0.50], 0.95, 0.20, 2),
    ("mixed-deep", [0.62, 0.55, 0.52, 0.50, 0.64, 0.62, 0.50], 0.95, 0.20, 6),
    ("thick body", [0.55] * 5, 0.90, 0.45, 4),
    ("stops at one", [0.5] * 5, 0.95, 0.20, 1),
    ("all fall", [0.5] * 5, 0.95, 0.20, 6),
]


def _worst_overlap(angles, gaps, width, height) -> float:
    pivots = [0.0]
    for gap in gaps:
        pivots.append(pivots[-1] + gap)
    polygons = [outline(p, a, width, height) for p, a in zip(pivots, angles)]
    return max((overlap(a, b) for a, b in pairwise(polygons)), default=0.0)


@pytest.mark.parametrize(("label", "gaps", "height", "width", "count"), CHAINS)
def test_no_two_dominoes_share_space(
    label: str, gaps: list[float], height: float, width: float, count: int
) -> None:
    """The property the user reported missing: a solid body may not enter another."""
    angles = rest_angles(gaps, height, width, count)
    worst = _worst_overlap(angles, gaps, width, height)
    assert worst == pytest.approx(0.0, abs=1e-9), (
        f"{label}: consecutive dominoes overlap by {worst / (width * height) * 100:.2f}% "
        f"of a body; angles={[round(a, 2) for a in angles]}"
    )


@pytest.mark.parametrize(("label", "gaps", "height", "width", "count"), CHAINS)
def test_only_the_fallen_are_rotated(
    label: str, gaps: list[float], height: float, width: float, count: int
) -> None:
    """Dominoes past the stop index stay upright; the chain's answer is which ones fell."""
    angles = rest_angles(gaps, height, width, count)
    assert all(angle == 0.0 for angle in angles[count:]), f"{label}: a standing domino moved"
    assert all(angle > 0.0 for angle in angles[:count]), f"{label}: a faller did not move"


def test_a_faller_never_passes_flat() -> None:
    """No domino rests beyond flat; that would be rotating up the far side."""
    angles = rest_angles([0.5] * 6, 0.95, 0.20, 7)
    assert max(angles) <= 86.0 + 1e-9


def test_last_faller_lies_flat_when_nothing_is_in_front() -> None:
    """With no standing neighbour the final domino has nothing to rest on but the ground."""
    angles = rest_angles([0.5] * 4, 0.95, 0.20, 5)
    assert angles[4] == pytest.approx(86.0)


def test_last_faller_is_held_up_by_a_standing_neighbour() -> None:
    """And with one close in front it must come to rest against it, not through it.

    This is the case the original solver never considered: it set the last faller flat
    unconditionally, and a flat domino reaches almost its full height forward.
    """
    gaps = [0.5, 0.5, 0.5]
    angles = rest_angles(gaps, 0.95, 0.20, 2)
    assert angles[1] < 86.0, "the last faller ignored the domino standing in front of it"
    assert _worst_overlap(angles, gaps, 0.20, 0.95) == pytest.approx(0.0, abs=1e-9)
