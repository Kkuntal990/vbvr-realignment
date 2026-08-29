"""Solver-owned motion: the trajectory's *timing* re-derived from physics.

The abstract latent state under-determines the trajectory.  It fixes the answer -- which
walls are struck and in what order, which bodies fall, where the projectile comes to rest
-- and says nothing about the acceleration profile.  Every route this project has run so
far spent that freedom on nothing: ``ccnf_make_natural_controls._slide_ball`` walks the
analytic polyline with a hand-picked easing curve (a quadratic ease-out for O-32, a pure
linear ramp for O-15), and a diffusion model asked to fill between two pinned frames
interpolates.  Both produce a path that is geometrically right and kinematically dead.

This module spends that freedom on physics instead.  The *geometry* stays byte-exact --
every solution is a reparameterisation of the same analytic polyline, so the answer is
preserved by construction and cannot drift -- while the arc length reached at each frame
comes from a closed-form solve with no fitted parameters:

``solve_rail_climb``
    A ball pushed up a curved rail.  For a rolling sphere,
    ``v(s)^2 = (10/7) g (h_end - h(s)) + a (s_end - s)``, where the second term is rolling
    resistance and the whole expression is written so that ``v`` vanishes exactly at the
    far end -- which is what fixes the launch speed.  The profile's shape therefore falls
    out of the rail's height profile, and the unknown pixel-to-metre scale multiplies both
    sides and cancels.  The resistance term is not cosmetic: a rail that finishes on a
    flat has no height left to shed, so energy conservation alone stops the ball early and
    the traversal time diverges.

``solve_billiard``
    A ball struck across felt.  Speed is constant between cushions, drops by the
    coefficient of restitution at each one, and bleeds to rolling resistance in between --
    which is precisely the discrete impulse train a constant-speed tween cannot produce.

``solve_cascade``
    A row of toppling bodies.  Each rotates under gravity as a rigid inverted pendulum,
    and only starts once its predecessor has swept far enough to reach it, so the stagger
    is derived rather than assumed.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from typing import Any, Sequence

import numpy as np

# A solid sphere rolling without slipping carries 2/5 of its energy in rotation, so only
# 5/7 of the released potential energy shows up as translation: v^2 = (10/7) g dh.
ROLLING_SPHERE_FACTOR = 10.0 / 7.0
# Billiard cushions are lively; 0.85 is the usual measured range for a cloth-covered rail.
CUSHION_RESTITUTION = 0.85
# Rolling resistance on felt, as a fraction of the launch speed lost per unit path length.
FELT_ROLLING_LOSS = 0.18
# Rolling resistance of a ball on a machined rail, as a fraction of gravity.  Without it
# a rail that ends on a flat has v -> 0 over a whole stretch, the time integral diverges,
# and the ball teleports through the early path to spend every frame at the finish.
RAIL_ROLLING_RESISTANCE = 0.02
# A standing body is never perfectly upright; this is the tip that starts the topple.
INITIAL_TIP_RAD = 0.06
# Guard on the pendulum integration, in normalised time units.
MAX_FALL_TIME = 20.0
# A body has finished toppling when it lies flat.
FALL_END_ANGLE_DEG = 90.0
FALL_END_ANGLE_RAD = math.pi / 2


@dataclass
class MotionSolution:
    """Per-frame arc length along a fixed polyline, plus the model that produced it."""

    arc_length: np.ndarray
    speed: np.ndarray
    model: str
    params: dict[str, Any] = field(default_factory=dict)
    events: list[dict[str, Any]] = field(default_factory=list)
    angles: dict[int, np.ndarray] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "schema": "ccnf-som-solution/v1",
            "model": self.model,
            "params": self.params,
            "events": self.events,
            "n_frames": int(len(self.arc_length)),
            "arc_length": [round(float(v), 4) for v in self.arc_length],
            "speed": [round(float(v), 5) for v in self.speed],
        }
        if self.angles:
            payload["angles_deg"] = {
                str(k): [round(float(v), 3) for v in series] for k, series in self.angles.items()
            }
        return payload


def _cumulative(path: np.ndarray) -> tuple[np.ndarray, float]:
    """Arc length at each polyline vertex, and the total."""
    seg = np.linalg.norm(np.diff(path, axis=0), axis=1)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    return cum, float(cum[-1])


def _integrate_to_frames(
    s_grid: np.ndarray, speed: np.ndarray, move_frames: int, hold: float
) -> tuple[np.ndarray, np.ndarray]:
    """Invert ``ds/dt = v(s)`` onto a uniform frame grid.

    The speed profile is known only up to a constant (the pixel-to-metre scale is
    unknown and, for the rail, cancels), so time is normalised to the frame budget
    rather than to seconds.  ``hold`` frames are appended at the final arc length.
    """
    v = np.maximum(speed, 1e-9)
    ds = np.diff(s_grid)
    dt = ds / (0.5 * (v[:-1] + v[1:]))
    t = np.concatenate([[0.0], np.cumsum(dt)])
    if t[-1] <= 0:
        raise ValueError("degenerate speed profile: zero traversal time")
    t = t / t[-1] * float(move_frames)
    frames = np.arange(move_frames + 1, dtype=np.float64)
    arc = np.interp(frames, t, s_grid)
    spd = np.interp(arc, s_grid, v)
    if hold > 0:
        arc = np.concatenate([arc, np.full(int(hold), arc[-1])])
        spd = np.concatenate([spd, np.zeros(int(hold))])
    return arc, spd


def solve_rail_climb(
    path: Sequence[Sequence[float]],
    n_frames: int,
    rest_frames: int = 0,
    resistance: float = RAIL_ROLLING_RESISTANCE,
    samples: int = 2000,
) -> MotionSolution:
    """A rolling ball pushed up a curved rail, arriving at rest at the far end.

    Image rows increase downward, so height is ``-y``.  The launch speed is whatever
    exactly exhausts itself against the climb, which leaves no free parameter: the shape
    of ``v(s)`` is a property of the rail alone.
    """
    pts = np.asarray(path, dtype=np.float64)
    if len(pts) < 2:
        raise ValueError("rail path needs at least two points")
    cum, total = _cumulative(pts)
    if total <= 0:
        raise ValueError("rail path has zero length")
    s_grid = np.linspace(0.0, total, samples)
    height = np.interp(s_grid, cum, -pts[:, 1])
    climb = height[-1] - height
    if float(climb.max()) <= 0:
        raise ValueError("rail does not climb: solve_rail_climb does not apply")
    if float(climb.min()) < -1e-9:
        raise ValueError("rail rises above its endpoint: the ball cannot reach the far end")
    drag = ROLLING_SPHERE_FACTOR * resistance * (total - s_grid)
    speed = np.sqrt(ROLLING_SPHERE_FACTOR * climb + drag)
    move_frames = max(1, n_frames - 1 - rest_frames)
    arc, spd = _integrate_to_frames(s_grid, speed, move_frames, rest_frames)
    return MotionSolution(
        arc_length=arc[:n_frames],
        speed=spd[:n_frames],
        model="rail_climb",
        params={
            "rolling_sphere_factor": ROLLING_SPHERE_FACTOR,
            "rolling_resistance": resistance,
            "total_path_px": total,
            "total_climb_px": float(height[-1] - height[0]),
            "move_frames": move_frames,
            "rest_frames": rest_frames,
            "free_parameters": 1,
        },
    )


def solve_billiard(
    path: Sequence[Sequence[float]],
    n_frames: int,
    restitution: float = CUSHION_RESTITUTION,
    rolling_loss: float = FELT_ROLLING_LOSS,
    samples: int = 2000,
) -> MotionSolution:
    """A ball struck across felt, losing speed at each cushion and to rolling resistance.

    The polyline's interior vertices are the cushion contacts, so the discrete speed drops
    land exactly on the analytic bounce points and the wall order is untouched.
    """
    pts = np.asarray(path, dtype=np.float64)
    if len(pts) < 2:
        raise ValueError("billiard path needs at least two points")
    cum, total = _cumulative(pts)
    if total <= 0:
        raise ValueError("billiard path has zero length")
    s_grid = np.linspace(0.0, total, samples)
    # Rolling resistance first: v decays linearly in path length from 1.0.
    speed = 1.0 - rolling_loss * (s_grid / total)
    # Then one restitution step per interior vertex, applied to everything downstream.
    events: list[dict[str, Any]] = []
    for i, s_wall in enumerate(cum[1:-1], start=1):
        speed = np.where(s_grid >= s_wall, speed * restitution, speed)
        events.append({"kind": "cushion", "index": i, "arc_px": float(s_wall)})
    speed = np.maximum(speed, 1e-3)
    arc, spd = _integrate_to_frames(s_grid, speed, max(1, n_frames - 1), 0)
    return MotionSolution(
        arc_length=arc[:n_frames],
        speed=spd[:n_frames],
        model="billiard",
        params={
            "restitution": restitution,
            "rolling_loss": rolling_loss,
            "cushions": len(events),
            "total_path_px": total,
            "final_speed_fraction": float(spd[-1] / max(spd[0], 1e-9)),
            "free_parameters": 2,
        },
        events=events,
    )


def _pendulum_sweep(contact: float) -> tuple[np.ndarray, np.ndarray, float]:
    """Integrate ``theta'' = sin(theta)`` from a small tip to horizontal.

    Returns the time grid, the angle at each step in radians, and the time at which the
    body first reaches ``contact`` -- the angle at which it touches its neighbour, and so
    the moment that neighbour is released.  The physical coefficient ``3g/2L`` only
    rescales time, and time is renormalised onto the frame budget by the caller.
    """
    dt = 1e-3
    theta, omega, t = INITIAL_TIP_RAD, 0.0, 0.0
    ts, thetas, t_contact = [0.0], [theta], None
    while theta < FALL_END_ANGLE_RAD and t < MAX_FALL_TIME:
        omega += math.sin(theta) * dt
        theta += omega * dt
        t += dt
        ts.append(t)
        thetas.append(min(theta, FALL_END_ANGLE_RAD))
        if t_contact is None and theta >= contact:
            t_contact = t
    if t_contact is None:
        raise ValueError("body never reaches its neighbour: spacing exceeds height")
    return np.asarray(ts), np.asarray(thetas), t_contact


def solve_cascade(
    n_bodies: int,
    spacing_px: float,
    height_px: float,
    n_frames: int,
    fallen: Sequence[int] | None = None,
) -> MotionSolution:
    """A row of toppling bodies, each released by its predecessor's sweep.

    Each body is a rigid inverted pendulum about its contact edge, so its angle
    accelerates under gravity and is arrested at horizontal -- it never eases out, which
    is the tell of the ``smoothstep`` curve this replaces.  A body is released only once
    the one before it has rotated far enough to reach it, so the stagger is derived from
    the spacing and the body height rather than assumed.
    """
    if n_bodies < 1:
        raise ValueError("a cascade needs at least one body")
    if spacing_px >= height_px:
        raise ValueError("body never reaches its neighbour: spacing exceeds height")
    contact = math.asin(spacing_px / height_px)
    ts, thetas, t_contact = _pendulum_sweep(contact)
    fall_time = float(ts[-1])
    order = [int(b) for b in (fallen if fallen else range(1, n_bodies + 1))]
    releases = [k * t_contact for k in range(len(order))]
    span = releases[-1] + fall_time
    scale = (n_frames - 1) / span if span > 0 else 1.0
    frames = np.arange(n_frames, dtype=np.float64)
    angles: dict[int, np.ndarray] = {}
    for body, release in zip(order, releases):
        local = (frames - release * scale) / scale
        series = np.interp(local, ts, np.degrees(thetas), left=0.0, right=FALL_END_ANGLE_DEG)
        angles[body] = np.clip(series, 0.0, FALL_END_ANGLE_DEG)
    release_frames = np.asarray([r * scale for r in releases], dtype=np.float64)
    return MotionSolution(
        arc_length=release_frames,
        speed=np.full(len(release_frames), fall_time * scale),
        model="cascade",
        params={
            "n_bodies": n_bodies,
            "bodies_released": len(order),
            "contact_angle_deg": math.degrees(contact),
            "fall_frames": fall_time * scale,
            "stagger_frames": t_contact * scale,
            "free_parameters": 0,
        },
        events=[
            {"kind": "release", "body": int(b), "frame": float(f)}
            for b, f in zip(order, release_frames)
        ],
        angles=angles,
    )


def validate_cascade_staging(
    boxes: dict[int, Sequence[float]], fallen: Sequence[int], direction: int
) -> list[str]:
    """Defects that make a staged row's stated answer physically unrealisable.

    A body of height ``L`` pivoting about its base edge sweeps its tip ``L`` along the
    table, so reachability is a pure geometry question:

    * consecutive fallers must be within reach of each other, or the cascade stops early;
    * the last faller must NOT reach the first body that is meant to stay standing, or it
      lands on it and knocks it over.

    Only a solver asks this.  A sprite rotated by an easing curve overlaps its neighbour
    in the picture and nothing complains, which is how an impossible staging survives.
    """
    defects: list[str] = []
    # The cascade propagates along the fall direction, so a row toppling left runs from
    # the highest index down; sorting blindly ascending checks the wrong pairs.
    order = sorted((int(b) for b in fallen), reverse=direction < 0)
    for body in order:
        if body not in boxes:
            return [f"body {body} is listed as fallen but is not in the layout"]
    for a, b in zip(order, order[1:]):
        pivot, height, reach = _pivot_reach(boxes[a], direction)
        near = _near_edge(boxes[b], direction)
        gap = abs(near - pivot)
        if gap > height:
            defects.append(
                f"body {a} cannot reach body {b}: gap {gap:.0f}px exceeds height "
                f"{height:.0f}px, so the cascade stops before the stated answer"
            )
    standing = sorted(k for k in boxes if k not in set(order))
    if standing:
        last = order[-1]
        first_standing = standing[0] if direction >= 0 else standing[-1]
        pivot, height, reach = _pivot_reach(boxes[last], direction)
        near = _near_edge(boxes[first_standing], direction)
        gap = abs(near - pivot)
        if gap <= height:
            defects.append(
                f"body {last} lands on body {first_standing}: gap {gap:.0f}px is within "
                f"its height {height:.0f}px (tip reaches {reach:.0f}, edge at {near:.0f}), "
                f"so body {first_standing} cannot stay standing"
            )
    return defects


def _pivot_reach(box: Sequence[float], direction: int) -> tuple[float, float, float]:
    """Pivot x, body height, and the x its tip reaches when it lies flat."""
    x0, y0, x1, y1 = (float(v) for v in box)
    height = y1 - y0
    pivot = x1 if direction >= 0 else x0
    return pivot, height, pivot + direction * height


def _near_edge(box: Sequence[float], direction: int) -> float:
    """The edge of ``box`` that a body falling in ``direction`` meets first."""
    x0, _, x1, _ = (float(v) for v in box)
    return x0 if direction >= 0 else x1


def summarise(solution: MotionSolution) -> str:
    """One-line human summary, for logs."""
    return (
        f"{solution.model}: {len(solution.arc_length)} frames, "
        f"{solution.params.get('free_parameters', '?')} free parameters, "
        f"{len(solution.events)} events"
    )


if __name__ == "__main__":  # pragma: no cover - manual inspection helper
    demo = solve_rail_climb([[0.0, 100.0], [50.0, 80.0], [120.0, 20.0]], 41)
    print(json.dumps(demo.to_dict(), indent=2)[:600])
