"""A ball rolled along a multi-cushion path: photographic composite, Omni polish and path check.

O-15 (one ball on a pocketless billiard table, several cushion touches): every single-take Omni
video of ``eval500-r12`` O-15/00000-00004 broke the route (wrong first rail, a second ball,
skipped touches). Here the route is fixed before Omni sees anything:

1. ``build``: the ball is tracked in the Blender guide and a billiard path (straight legs, mirror
   rebounds in the table plane) is fitted to the track, which gives the order of the cushions.
   The same route is then solved exactly between the photographed start and end of the natural
   ball, in a box whose sides are where a real ball touches each cushion in the photograph (the
   Blender ball sinks about a radius into the side cushions; a real one touches them). The natural
   ball's own pixels are pasted along that route on the photograph without the ball, with a soft
   contact shadow, its size following the perspective, slowing to rest
   (``design/physics_composite.mp4``; frame 0 is the natural first frame, the hold is the natural
   last frame).
2. ``polish``: one Omni edit of the composite (``task=edit``, a short prompt with a source lock,
   the photograph without the ball as the image reference), saved with its record in ``--out``.
3. ``check``: the ball is tracked in a video and compared with the composite frame by frame
   (cushion touches, one ball in every frame, nothing added or lost beside it, size, static
   camera, start and end frames). White patches on the ball are reported but not judged: look.
4. ``install``: a checked draw becomes ``attempts/a<N>.mp4`` with its record.

The item needs ``design/composite_spec.json`` with a ``ball`` object and its removal plate
(``composed plates``). ``composite.py`` tracks straight single segments only; this module is its
multi-bounce sibling.

Measured on the five items (15 Omni draws, 2026-10-07): in the 11 draws with one ball the ball
stayed within 12 px of the route, so what a draw can still break is the rest: an extra ball
(4 draws), the arrow erased (3), white pool-ball patches on the rolling ball (most draws). The
plate reference gave 6 of 6 draws with one ball, the arrow and the route; the 3 of them made with
the "rubber ball" wording have the fewest patches.
"""

import argparse
import datetime
import hashlib
import json
import logging
import shutil
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from scipy.optimize import least_squares

from think_gen.omni_photoreal import campaign, cleanup, client, composed, prepare

logger = logging.getLogger(__name__)

RECT = 800.0  # side of the rectified table square (px)
# Cushion nose lines of the O-15 table in rectified pixels, measured on the rectified guide; each
# photograph's own lines are searched within NOSE_SEARCH of these (they differ by up to 4 px).
NOSE = {"far": 25.0, "left": 26.0, "near": 787.5, "right": 776.0}
NOSE_SEARCH = 8
# Where the ball's centre is when it touches a cushion, in ball radii from the nose line as seen:
# a radius beside a side cushion; 0.6 of one (the sine of the camera's 37 degrees above the table)
# in front of the near or far one, so the near cushion's top hides the foot of the ball.
CONTACT = {"far": 0.6, "left": 0.95, "near": 0.6, "right": 0.95}
SIZE_POWER = 0.85  # apparent radius ~ depth ** -SIZE_POWER (0.87 and 0.79 on the composed frames)
MOVE_S = 5.0  # the ball rolls for this long, then rests
SLOWING = 1.5  # progress = 1 - (1 - t / MOVE_S) ** SLOWING: slows steadily and stops
SETTLE = 6  # frames over which the hold dissolves into the natural last frame
SHADOW = {"offset": (-0.05, 0.95), "axes": (1.08, 0.38), "strength": 0.5}  # in ball radii
END_ON_CUSHION = 0.4  # ball radii: a photographed end this close to a cushion rests against it
TOLERANCE_PX = 30.0  # a cushion touch may miss its place by this much
CHANGE_DE = 28.0  # Lab distance to the composite's frame that marks a changed pixel
EXTRA_BALL_AREAS = 0.35  # a changed piece this large (in ball areas) is an added or lost object
LIGHT_GREY = 120  # grey level above which a pixel inside the black ball is light
LIGHT_PATCH = 0.12  # share of the ball that may be light beyond the composite's highlight
# What goes to Omni beside the composite: "first" the natural first frame as an image reference
# (the round-9 recipe), "plate" the same photograph without the ball, "frames" the natural first
# and last frames in the frame roles, "none". Measured 2026-10-07 on O-15/00000-00004: with
# "first", 3 of 5 draws grew a second ball (twice it stood where Image1 shows the ball); with
# "none" one of three put a giant ball on the table.
REFERENCES = ("plate", "first", "frames", "none")
# The ball is a "rubber ball": "billiard ball" drew white pool-ball spots on it, and a described
# glossy black ball still got them in 3 of 3 draws. No "unmarked" / "no markings": 3 of 7 draws
# with those words erased the arrow from the cloth (0 of 8 without), so the arrow is counted and
# pinned. {look} is "glossy" or "dull matte", as the photographed ball is.
EDIT_PROMPT = (
    "Make Video1 look like real camera footage{scene}, with the one black ball of Video1 "
    "rolling on the green cloth: a real solid rubber ball, the same plain {look} black from "
    "every side, with no white spot, patch or number on it at any time, and a soft contact "
    "shadow; it rebounds off the cushions and comes to rest. This is a re-texture of the "
    "existing shot, not a new generation: keep the camera, framing, timing and the ball's exact "
    "path, speed and size the same as in Video1. There are exactly one ball and one arrow on "
    "the table in every frame; the arrow lies flat on the cloth and never moves or changes. "
    "Static locked-off camera, one continuous shot, no scene cuts. Do not add, remove, enlarge "
    "or duplicate any object. No dialogue. No music. Keep everything else the same."
)


# ---- table geometry
class Table:
    """The table plane: image pixels <-> a rectified square whose sides are the rails."""

    def __init__(self, frame: np.ndarray) -> None:
        """Find the green cloth-and-cushion quadrilateral in ``frame`` (a guide frame)."""
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        green = (hsv[..., 0] > 45) & (hsv[..., 0] < 95) & (hsv[..., 1] > 40) & (hsv[..., 2] > 40)
        mask = cv2.morphologyEx(green.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
        _, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
        main = (labels == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))).astype(np.uint8)
        contours, _ = cv2.findContours(main, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        hull = cv2.convexHull(max(contours, key=cv2.contourArea))
        quad = None
        for eps in np.linspace(0.005, 0.08, 30):
            approx = cv2.approxPolyDP(hull, eps * cv2.arcLength(hull, True), True)
            if len(approx) == 4:
                quad = approx.reshape(4, 2).astype(np.float32)
                break
        if quad is None:
            raise RuntimeError("the table's green quadrilateral was not found")
        quad = quad[np.argsort(quad[:, 1])]
        far, near = quad[:2][np.argsort(quad[:2, 0])], quad[2:][np.argsort(quad[2:, 0])]
        self.quad = np.float32([far[0], far[1], near[1], near[0]])
        square = np.float32([[0, 0], [RECT, 0], [RECT, RECT], [0, RECT]])
        self.to_rect_matrix = cv2.getPerspectiveTransform(self.quad, square).astype(np.float64)
        self.to_image_matrix = np.linalg.inv(self.to_rect_matrix)

    def to_rect(self, points: np.ndarray) -> np.ndarray:
        """Image points (Nx2) in rectified coordinates."""
        return cv2.perspectiveTransform(
            np.asarray(points, np.float64).reshape(1, -1, 2), self.to_rect_matrix
        )[0]

    def to_image(self, points: np.ndarray) -> np.ndarray:
        """Rectified points (Nx2) in image pixels."""
        return cv2.perspectiveTransform(
            np.asarray(points, np.float64).reshape(1, -1, 2), self.to_image_matrix
        )[0]

    def depth(self, rect_points: np.ndarray) -> np.ndarray:
        """Relative camera depth of rectified points (apparent size goes as its inverse)."""
        p = np.asarray(rect_points, np.float64).reshape(-1, 2)
        m = self.to_image_matrix
        return m[2, 0] * p[:, 0] + m[2, 1] * p[:, 1] + m[2, 2]

    def pixels_per_unit(self, rect_point: np.ndarray, axis: int) -> float:
        """Image pixels per rectified pixel along ``axis`` (0 across, 1 in depth) at a point."""
        step = np.zeros(2)
        step[axis] = 1.0
        ends = self.to_image(np.array([rect_point - step, rect_point + step]))
        return float(np.linalg.norm(ends[1] - ends[0]) / 2)

    def beyond_near_nose(self, shape: tuple[int, int], near_nose: float) -> np.ndarray:
        """Soft mask of the near cushion and rail, which hide the foot of a ball touching them."""
        ys, xs = np.mgrid[0 : shape[0], 0 : shape[1]]
        rect = self.to_rect(np.stack([xs.ravel(), ys.ravel()], axis=1).astype(np.float64))
        mask = (rect[:, 1] > near_nose) & (rect[:, 1] < 1.5 * RECT)
        return cv2.GaussianBlur(mask.reshape(shape).astype(np.float32), (3, 3), 0)

    def nose_lines(self, photo: np.ndarray) -> dict[str, float]:
        """Each cushion's nose line in ``photo`` (rectified px): the strongest edge near NOSE."""
        pad = 40
        shift = np.array([[1, 0, pad], [0, 1, pad], [0, 0, 1.0]])
        side = int(RECT) + 2 * pad
        flat = cleanup.lab(
            cv2.warpPerspective(
                photo, shift @ self.to_rect_matrix, (side, side), flags=cv2.INTER_CUBIC
            )
        )
        middle = slice(pad + int(0.2 * RECT), pad + int(0.8 * RECT))
        profiles = {"far": np.median(flat[:, middle], axis=1), "near": None,
                    "left": np.median(flat[middle], axis=0), "right": None}  # fmt: skip
        profiles["near"], profiles["right"] = profiles["far"], profiles["left"]
        lines = {}
        for rail, default in NOSE.items():
            smooth = cv2.GaussianBlur(profiles[rail].astype(np.float32), (1, 5), 0)
            edge = np.linalg.norm(np.diff(smooth, axis=0), axis=1)
            low = int(default) + pad - NOSE_SEARCH
            window = edge[low : low + 2 * NOSE_SEARCH + 1]
            lines[rail] = float(low + int(np.argmax(window)) + 0.5 - pad)
        return lines


# ---- the guide's route
def distinct_frames(guide_dir: Path) -> list[np.ndarray]:
    """The guide's native frames (the 24 fps guide repeats each one; see ``guide.json``)."""
    frames = prepare.read_frames(guide_dir / "guide.mp4")
    first: dict[int, int] = {}
    for index, native in enumerate(json.loads((guide_dir / "guide.json").read_text())["timemap"]):
        first.setdefault(native, index)
    return [frames[first[native]] for native in sorted(first)]


def dark_blobs(
    frame: np.ndarray,
    background: np.ndarray,
    region: np.ndarray | None,
    min_area: float,
    upper: bool = False,
) -> list[tuple[float, float, float]]:
    """Dark round bodies in ``frame`` that ``background`` lacks: (x, y, radius), largest first.

    ``upper`` fits a circle to the top of each body, so a dark contact shadow hanging below a
    ball (Omni draws heavy ones) moves neither its centre nor its radius.
    """
    grey = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.int32)
    base = cv2.cvtColor(background, cv2.COLOR_BGR2GRAY).astype(np.int32)
    body = ((base - grey) > 30) & (grey < 0.62 * base)
    if region is not None:
        body &= region
    mask = cv2.morphologyEx(body.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    blobs = []
    for index in range(1, count):
        if stats[index, cv2.CC_STAT_AREA] < min_area:
            continue
        contours, _ = cv2.findContours(
            (labels == index).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        hull = cv2.convexHull(max(contours, key=cv2.contourArea))
        moments = cv2.moments(hull)
        if moments["m00"] <= 0:
            continue
        blob = (
            moments["m10"] / moments["m00"],
            moments["m01"] / moments["m00"],
            float(np.sqrt(cv2.contourArea(hull) / np.pi)),
        )
        x, y, width, _ = cv2.boundingRect(hull)
        filled = np.zeros(mask.shape, np.uint8)  # the hull: a highlight notches the raw outline
        cv2.fillConvexPoly(filled, hull, 1)
        outline, _ = cv2.findContours(filled, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        rim = outline[0].reshape(-1, 2).astype(np.float64)
        rim = rim[rim[:, 1] <= y + 0.5 * width]
        if upper and len(rim) >= 8:  # algebraic circle through the rim above the equator
            system = np.c_[2 * rim, np.ones(len(rim))]
            (cx, cy, c), *_ = np.linalg.lstsq(system, (rim**2).sum(axis=1), rcond=None)
            radius = float(np.sqrt(max(c + cx * cx + cy * cy, 0.0)))
            if 0.3 * width <= radius <= 0.8 * width:
                blob = (float(cx), float(cy), radius + 0.5)  # the rim runs through pixel centres
        blobs.append(blob)
    return sorted(blobs, key=lambda blob: -blob[2])


def simulate(
    start: np.ndarray, angle: float, box: np.ndarray, length: float
) -> tuple[np.ndarray, list[str]]:
    """Billiard polyline of ``length`` from ``start`` in ``box`` = (left, right, far, near).

    Returns:
        The vertices (start, every cushion touch, end) and the cushions touched, in order.
    """
    point = np.array(start, np.float64)
    heading = np.array([np.cos(angle), np.sin(angle)])
    vertices, rails, left = [point.copy()], [], float(length)
    for _ in range(16):
        hits = []
        if heading[0] > 1e-9:
            hits.append(((box[1] - point[0]) / heading[0], "right"))
        if heading[0] < -1e-9:
            hits.append(((box[0] - point[0]) / heading[0], "left"))
        if heading[1] > 1e-9:
            hits.append(((box[3] - point[1]) / heading[1], "near"))
        if heading[1] < -1e-9:
            hits.append(((box[2] - point[1]) / heading[1], "far"))
        hits = [hit for hit in hits if hit[0] > 1e-6]
        if not hits or min(hits)[0] >= left - 1e-6:  # also: ending on a cushion is no rebound
            break
        run, rail = min(hits)
        point = point + heading * run
        left -= run
        vertices.append(point.copy())
        rails.append(rail)
        heading[0 if rail in ("left", "right") else 1] *= -1
    vertices.append(point + heading * left)
    return np.array(vertices), rails


def along(points: np.ndarray, vertices: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Distance of each point to the polyline, and the arc length of its nearest point."""
    a, b = vertices[:-1][None], vertices[1:][None]
    ab = b - a
    t = np.clip(((points[:, None] - a) * ab).sum(-1) / np.maximum((ab * ab).sum(-1), 1e-9), 0, 1)
    distance = np.linalg.norm(points[:, None] - (a + t[..., None] * ab), axis=-1)
    lengths = np.linalg.norm(ab, axis=-1)[0]
    before = np.concatenate([[0.0], np.cumsum(lengths)[:-1]])
    nearest = distance.argmin(axis=1)
    rows = np.arange(len(points))
    return distance[rows, nearest], before[nearest] + t[rows, nearest] * lengths[nearest]


def fit_guide(track: np.ndarray) -> dict[str, Any]:
    """Billiard path through the guide's tracked ball centres (rectified, in time order)."""
    steps = np.linalg.norm(np.diff(track, axis=0), axis=1)
    first = track[min(2, len(track) - 1)] - track[0]
    low, high = track.min(axis=0), track.max(axis=0)
    guess = np.array(
        [track[0, 0], track[0, 1], np.arctan2(first[1], first[0]),
         low[0] - 3, high[0] + 3, low[1] - 3, high[1] + 3, steps.sum()]
    )  # fmt: skip

    def residual(v: np.ndarray) -> np.ndarray:
        vertices, _ = simulate(v[:2], v[2], v[3:7], v[7])
        distance, _ = along(track, vertices)
        ends = [np.linalg.norm(vertices[-1] - track[-1]), np.linalg.norm(vertices[0] - track[0])]
        return np.concatenate([distance, 2 * np.array(ends)])

    best = None
    for extra in (0.0, 15.0, 30.0, -15.0):
        start = guess.copy()
        start[7] += extra
        result = least_squares(
            residual, start, loss="soft_l1", f_scale=3.0, x_scale=[10, 10, 0.02, 10, 10, 10, 10, 20]
        )
        if best is None or result.cost < best.cost:
            best = result
    assert best is not None
    vertices, rails = simulate(best.x[:2], best.x[2], best.x[3:7], best.x[7])
    distance, _ = along(track, vertices)
    # A last leg shorter than a step is the ball stopping on that cushion, not a rebound.
    if rails and np.linalg.norm(vertices[-1] - vertices[-2]) < 0.5 * np.median(steps):
        rails.pop()
        vertices = vertices[:-1]
    return {
        "vertices": vertices,
        "rails": rails,
        "box": best.x[3:7],
        "residual_max": float(distance.max()),
        "residual_median": float(np.median(distance)),
    }


def guide_route(item_dir: Path) -> tuple[Table, dict[str, Any]]:
    """The table and the fitted route of the ball in the item's Blender guide."""
    frames = distinct_frames(item_dir / "guide")
    background = np.median(np.stack(frames[::3]), axis=0).astype(np.uint8)
    table = Table(background)
    centres = []
    for frame in frames:
        blobs = dark_blobs(frame, background, None, 60)
        if blobs and (not centres or np.hypot(*np.subtract(blobs[0][:2], centres[-1])) > 0.5):
            centres.append(blobs[0][:2])
    if len(centres) < 6:
        raise RuntimeError(f"ball tracked in only {len(centres)} guide frames")
    fit = fit_guide(table.to_rect(np.array(centres)))
    fit["track_image"] = np.array(centres)
    return table, fit


# ---- the route in the photograph
def photo_ball(source: np.ndarray, plate: np.ndarray, box: list[int] | None) -> dict[str, Any]:
    """The ball in the natural first frame: centre, radius and the mask of ball plus shadow.

    The ball's dark contact shadow hangs below it, so the disc is read from the blob's widest
    rows (its diameter) and its top.
    """
    mask = composed.object_mask(source, plate, box)
    grey = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY).astype(np.int32)
    base = cv2.cvtColor(plate, cv2.COLOR_BGR2GRAY).astype(np.int32)
    dark = (mask & ((base - grey) > 30) & (grey < 0.62 * base)).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(dark)
    if count < 2:
        raise RuntimeError("no ball found where the photograph differs from its plate")
    body = labels == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    widths = body.sum(axis=1)
    radius = float(np.sort(widths)[-3:].mean()) / 2 - 0.5  # the threshold takes the soft edge
    wide = np.nonzero(widths >= widths.max() - 1)[0]
    xs = np.nonzero(body[wide].any(axis=0))[0]
    top = int(np.nonzero(widths)[0][0])
    centre = np.array([(xs[0] + xs[-1]) / 2, top + radius])
    return {"centre": centre, "radius": radius, "mask": mask}


def solve_route(
    start: np.ndarray, end: np.ndarray, box: np.ndarray, rails: list[str]
) -> np.ndarray:
    """Vertices of the billiard path from ``start`` to ``end`` touching ``rails`` in order."""
    image = np.array(end, np.float64)
    for rail in reversed(rails):  # unfold: mirror the end in each cushion, last touch first
        if rail == "left":
            image[0] = 2 * box[0] - image[0]
        elif rail == "right":
            image[0] = 2 * box[1] - image[0]
        elif rail == "far":
            image[1] = 2 * box[2] - image[1]
        else:
            image[1] = 2 * box[3] - image[1]
    line = image - start
    vertices, touched = simulate(start, np.arctan2(line[1], line[0]), box, np.linalg.norm(line))
    if touched != rails:
        raise RuntimeError(f"solved route touches {touched}, the guide touches {rails}")
    return vertices


def contact_box(
    table: Table, fit: dict[str, Any], radius_at: Any, end: np.ndarray, nose: dict[str, float]
) -> tuple[np.ndarray, list[str]]:
    """Where the ball's centre is when it touches each cushion, and the cushions it ends on.

    Args:
        table: The table plane.
        fit: The guide's fitted route (says where along each cushion the ball touches it).
        radius_at: Apparent ball radius (image px) at rectified points.
        end: The photographed end of the route (rectified).
        nose: Cushion nose lines (rectified px).

    Returns:
        ``(left, right, far, near)`` limits of the ball's centre, and the cushions the ball rests
        against at the end: there the photograph, not the nose line, says where the centre is.
    """
    guide = fit["vertices"]
    inward = {"left": 1.0, "right": -1.0, "far": 1.0, "near": -1.0}
    limits, ends_on = [], []
    for rail in ("left", "right", "far", "near"):
        axis = 0 if rail in ("left", "right") else 1
        # measured where the guide touches this cushion (the middle of it when it never does)
        where = np.array([RECT / 2, RECT / 2])
        touches = [guide[i + 1] for i, name in enumerate(fit["rails"]) if name == rail]
        if touches:
            where = np.mean(touches, axis=0)
        where[axis] = nose[rail]
        reach = radius_at(where[None])[0] / table.pixels_per_unit(where, axis)
        limit = nose[rail] + inward[rail] * CONTACT[rail] * reach
        if (end[axis] - limit) * inward[rail] < END_ON_CUSHION * reach:
            ends_on.append(rail)
            limit = float(end[axis])
        limits.append(limit)
    return np.array(limits), ends_on


def progress(count: int, fps: float) -> np.ndarray:
    """Fraction of the route covered at each frame: rolling from the first frame, slowing."""
    u = np.clip(np.arange(count) / fps / MOVE_S, 0.0, 1.0)
    return 1.0 - (1.0 - u) ** SLOWING


def place(vertices: np.ndarray, fractions: np.ndarray) -> np.ndarray:
    """Points at the given fractions of a polyline's length."""
    lengths = np.linalg.norm(np.diff(vertices, axis=0), axis=1)
    marks = np.concatenate([[0.0], np.cumsum(lengths)])
    s = fractions * marks[-1]
    return np.stack([np.interp(s, marks, vertices[:, k]) for k in (0, 1)], axis=1)


# ---- composite
def paste_ball(
    canvas: np.ndarray,
    source: np.ndarray,
    ball: dict[str, Any],
    centre: np.ndarray,
    scale: float,
    shadow: dict[str, Any],
) -> np.ndarray:
    """``canvas`` with the photographed ball at ``centre``, ``scale`` times its size, shadowed."""
    radius = ball["radius"] * scale
    canvas = composed.op_shadow(
        canvas,
        {
            "centre": centre + np.array(shadow["offset"]) * radius,
            "axes": np.maximum(np.array(shadow["axes"]) * radius, 1.0),
            "strength": shadow["strength"],
        },
    )
    disc = np.zeros(source.shape[:2], np.float32)
    cx, cy = ball["centre"]
    cv2.circle(disc, (int(round(cx * 16)), int(round(cy * 16))),
               int(round(ball["radius"] * 16)), 1.0, -1, cv2.LINE_AA, 4)  # fmt: skip
    matrix = cv2.getRotationMatrix2D((float(cx), float(cy)), 0.0, float(scale))
    matrix[:, 2] += centre - ball["centre"]
    alpha = composed.warp(cv2.GaussianBlur(disc, (3, 3), 0), matrix)
    return composed.blend(canvas, composed.warp(source, matrix), alpha)


def stage_build(
    item_dir: Path,
    nose_given: dict[str, float],
    retouch: list[int] | None = None,
    mirror: list[int] | None = None,
) -> dict[str, Any]:
    """Build ``design/physics_composite.mp4`` and its report ``design/physics_composite.json``.

    Args:
        item_dir: Campaign item folder; its ``design/composite_spec.json`` names the ``ball``
            object and its removal plate (see :mod:`composed`).
        nose_given: Cushion nose lines (rectified px) that replace the measured ones.
        retouch: Box ``[x0, y0, x1, y1]`` of the photograph inpainted on the moving ball: a
            reflection of something that lies beside the ball only where it starts.
        mirror: Box of the moving ball replaced by the ball's other side (mirrored left to
            right): the same, for a flaw on the ball's rim, where inpainting would pull in
            what lies beside the ball.

    Returns:
        The report that is also written next to the video.
    """
    design_dir = item_dir / "design"
    spec = composed.read_spec(item_dir)
    scene = composed.Scene(item_dir, spec)
    source, plate = scene.source, scene.plates["ball"]
    ball = photo_ball(source, plate, spec["objects"]["ball"].get("box"))
    sprite = source
    if retouch:
        flaw = np.zeros(source.shape[:2], np.uint8)
        flaw[retouch[1] : retouch[3], retouch[0] : retouch[2]] = 255
        sprite = cv2.inpaint(source, flaw, 3, cv2.INPAINT_TELEA)
    if mirror:
        flip = np.float64([[-1, 0, 2 * ball["centre"][0]], [0, 1, 0]])
        patch = np.zeros(source.shape[:2], np.float32)
        patch[mirror[1] : mirror[3], mirror[0] : mirror[2]] = 1.0
        sprite = composed.blend(sprite, composed.warp(sprite, flip), composed.soft(patch, 3))
    table, fit = guide_route(item_dir)
    background = composed.fill_hole(source, plate, ball["mask"])
    nose = {**table.nose_lines(background), **nose_given}

    last_photo = composed.load(design_dir / "natural_last.png")
    moves = [op for op in spec.get("last", []) if op.get("op") == "move" and "pivot" in op]
    shadow = dict(SHADOW)
    if moves:  # a composed last frame: the ball ends exactly where and as large as it was pasted
        move = moves[0]
        ball["centre"] = np.array(move["pivot"], np.float64)
        end_image = ball["centre"] + (move["dx"], move["dy"])
        end_scale = float(move.get("scale", 1.0))
        if move.get("shadow"):
            end_radius = ball["radius"] * end_scale
            shadow = {
                "offset": (np.array(move["shadow"]["centre"]) - end_image) / end_radius,
                "axes": np.array(move["shadow"]["axes"]) / end_radius,
                "strength": move["shadow"].get("strength", 0.45),
            }
    else:  # an image-model last frame: find its ball against the ball-free background
        found = dark_blobs(cleanup.align(last_photo, source), background, None, 60, upper=True)
        if not found:
            raise RuntimeError("no ball found in natural_last.png")
        end_image = np.array(found[0][:2])
        end_scale = found[0][2] / ball["radius"]
    start, end = table.to_rect(np.array([ball["centre"], end_image]))
    depth0 = table.depth(start[None])[0]
    power = SIZE_POWER
    if moves and abs(np.log(depth0 / table.depth(end[None])[0])) > 0.05:
        power = float(np.log(end_scale) / np.log(depth0 / table.depth(end[None])[0]))

    def scale_at(rect_points: np.ndarray) -> np.ndarray:
        return (depth0 / table.depth(rect_points)) ** power

    def radius_at(rect_points: np.ndarray) -> np.ndarray:
        return ball["radius"] * scale_at(rect_points)

    box, ends_on = contact_box(table, fit, radius_at, end, nose)
    vertices = solve_route(start, end, box, fit["rails"])
    prep = json.loads((item_dir / "prep.json").read_text())
    count = int(round(prep["duration_s"] * prepare.OUT_FPS))
    fractions = progress(count, prepare.OUT_FPS)
    centres = table.to_image(place(vertices, fractions))
    scales = scale_at(place(vertices, fractions))

    hidden = table.beyond_near_nose(source.shape[:2], nose["near"])
    first_photo = composed.load(design_dir / "natural_first.png")
    stop = int(np.argmax(fractions >= 1.0))
    frames = [first_photo]
    for index in range(1, count):
        frame = paste_ball(background, sprite, ball, centres[index], scales[index], shadow)
        frame = composed.blend(frame, background, hidden)
        if index >= stop:  # at rest: dissolve into the natural last frame, then hold it
            mix = min(1.0, (index - stop + 1) / SETTLE)
            frame = cv2.addWeighted(frame, 1 - mix, last_photo, mix, 0)
        frames.append(frame)
    prepare.write_video(frames, design_dir / "physics_composite.mp4")

    rest = paste_ball(background, sprite, ball, centres[stop], scales[stop], shadow)
    guide_vertices = table.to_image(fit["vertices"])
    route = table.to_image(vertices)
    report = {
        "item": f"{item_dir.parent.name}/{item_dir.name}",
        "frames": count,
        "fps": prepare.OUT_FPS,
        "moves_until_s": round(stop / prepare.OUT_FPS, 3),
        "rails": fit["rails"],
        "ends_on": ends_on,
        "ball": {"centre": ball["centre"].round(1).tolist(), "radius": round(ball["radius"], 2)},
        "end": {"centre": np.round(end_image, 1).tolist(), "scale": round(end_scale, 3)},
        "size_power": round(power, 3),
        "nose_lines_rect": nose,
        "contact_box_rect": box.round(1).tolist(),
        "vertices": route.round(1).tolist(),
        "guide_vertices": guide_vertices.round(1).tolist(),
        "vertex_shift_px": np.linalg.norm(route - guide_vertices, axis=1).round(1).tolist(),
        "guide_fit_residual_rect": [round(fit["residual_median"], 1),
                                    round(fit["residual_max"], 1)],
        "rest_vs_last_photo_max_de": round(float(cleanup.delta(rest, last_photo).max()), 1),
        "retouch": retouch,
        "mirror": mirror,
        "centres": centres.round(2).tolist(),
        "radii": (ball["radius"] * scales).round(2).tolist(),
        "table_quad": table.quad.round(1).tolist(),
    }  # fmt: skip
    (design_dir / "physics_composite.json").write_text(json.dumps(report, indent=1))
    return report


# ---- check
def light_share(frame: np.ndarray, centre: np.ndarray, radius: float) -> float:
    """Share of light pixels inside a ball: its highlight, or a white patch painted on it."""
    disc = np.zeros(frame.shape[:2], np.uint8)
    cv2.circle(disc, (int(round(centre[0])), int(round(centre[1]))), int(0.8 * radius), 1, -1)
    grey = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)[disc > 0]
    return float((grey > LIGHT_GREY).mean()) if len(grey) else 0.0


def stage_check(item_dir: Path, video: Path) -> dict[str, Any]:
    """Track the ball in ``video`` and compare it, frame by frame, with the composite.

    Beyond the route this looks for what an Omni edit adds: anything that differs from the
    composite away from the ball (a second ball standing where the photograph has one is
    invisible to a tracker that subtracts the video's own background; a vanished arrow), and
    light patches on the ball.
    """
    design_dir = item_dir / "design"
    plan = json.loads((design_dir / "physics_composite.json").read_text())
    frames = prepare.read_frames(video)
    composite = prepare.read_frames(design_dir / "physics_composite.mp4")
    wanted = np.array(plan["centres"])
    radii = np.array(plan["radii"])
    vertices = np.array(plan["vertices"])
    background = np.median(np.stack(frames[::4]), axis=0).astype(np.uint8)
    region = np.zeros(frames[0].shape[:2], np.uint8)
    quad = np.array(plan["table_quad"])
    cv2.fillPoly(region, [(quad + 0.06 * (quad - quad.mean(axis=0))).astype(np.int32)], 1)
    # The resting ball is part of a median background: add the last frame's ball back by hand.
    min_area = 0.3 * np.pi * radii.min() ** 2
    track, counts, sizes, extra, light = [], [], [], [], []
    # an object is solid: a band of changed shading along an edge (Omni relights the table's
    # dark apron) is thinner than half a ball and goes
    width = max(5, int(0.7 * radii.min()))
    solid = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (width, width))
    for index, frame in enumerate(frames):
        blobs = dark_blobs(frame, background, region > 0, min_area, upper=True)
        if not blobs:  # at rest the ball is in the background itself: look for it darkly
            grey = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            near = np.zeros_like(region)
            guess = wanted[min(index, len(wanted) - 1)]
            cv2.circle(near, (int(guess[0]), int(guess[1])), int(3 * radii[-1]), 1, -1)
            ys, xs = np.nonzero((grey < 60) & (near > 0))
            if len(xs) >= min_area:
                blobs = [(float(xs.mean()), float(ys.mean()), float(np.sqrt(len(xs) / np.pi)))]
        counts.append(len(blobs))
        track.append(blobs[0][:2] if blobs else (np.nan, np.nan))
        sizes.append(blobs[0][2] if blobs else np.nan)
        if index >= len(composite):
            continue
        # anything else that is not in the composite: its largest piece, in ball areas
        changed = (cleanup.delta(frame, composite[index]) > CHANGE_DE).astype(np.uint8)
        for centre in [wanted[index]] + ([blobs[0][:2]] if blobs else []):
            spot = (int(round(centre[0])), int(round(centre[1])))
            cv2.circle(changed, spot, int(3 * radii[index]), 0, -1)
        changed = cv2.morphologyEx(changed, cv2.MORPH_OPEN, solid)
        pieces, _, stats, _ = cv2.connectedComponentsWithStats(changed)
        largest = int(stats[1:, cv2.CC_STAT_AREA].max()) if pieces > 1 else 0
        extra.append(largest / (np.pi * radii[index] ** 2))
        if blobs:
            light.append(
                light_share(frame, np.array(blobs[0][:2]), blobs[0][2])
                - light_share(composite[index], wanted[index], radii[index])
            )
    path = np.array(track)
    seen = ~np.isnan(path[:, 0])
    n = min(len(path), len(wanted))
    timed = np.linalg.norm(path[:n] - wanted[:n], axis=1)
    off_route, _ = along(path[seen], vertices)
    touches = [float(np.linalg.norm(path[seen] - v, axis=1).min()) for v in vertices]
    ratio = np.array(sizes)[:n] / radii[:n]
    top = slice(0, int(quad[:, 1].min()) - 20)  # the wall above the table: no ball ever there
    drift = [
        float(np.hypot(*cv2.phaseCorrelate(
            np.float32(cv2.cvtColor(frames[0][top], cv2.COLOR_BGR2GRAY)),
            np.float32(cv2.cvtColor(frame[top], cv2.COLOR_BGR2GRAY)))[0]))
        for frame in frames[:: max(1, len(frames) // 12)]
    ]  # fmt: skip
    report = {
        "video": str(video),
        "frames": len(frames),
        "frames_expected": plan["frames"],
        "frames_without_ball": int((np.array(counts) == 0).sum()),
        "frames_with_two_balls": [i for i, c in enumerate(counts) if c > 1],
        "touch_miss_px": [round(t, 1) for t in touches],
        "off_route_px": {"median": round(float(np.median(off_route)), 1),
                         "max": round(float(off_route.max()), 1)},
        "off_schedule_px": {"median": round(float(np.nanmedian(timed)), 1),
                            "max": round(float(np.nanmax(timed)), 1)},
        # 5th to 95th percentile: the near cushion hides part of the ball for a few frames
        "size_ratio": {"median": round(float(np.nanmedian(ratio)), 2),
                       "min": round(float(np.nanpercentile(ratio, 5)), 2),
                       "max": round(float(np.nanpercentile(ratio, 95)), 2)},
        "camera_drift_px_max": round(max(drift), 2),
        "start_similarity": campaign.similarity(
            frames[0], composed.load(design_dir / "natural_first.png")),
        "end_similarity": campaign.similarity(
            frames[-1], composed.load(design_dir / "natural_last.png")),
        "end_miss_px": round(float(np.linalg.norm(path[seen][-1] - wanted[-1])), 1),
        # largest thing per frame that the composite lacks, away from the ball, in ball areas
        "extra_object": {"max_ball_areas": round(max(extra), 2),
                         "frames": [i for i, e in enumerate(extra) if e > EXTRA_BALL_AREAS]},
        # light pixels inside the ball beyond the composite's own highlight
        "ball_light_patch": {"max": round(max(light), 2),
                             "frames": int((np.array(light) > LIGHT_PATCH).sum())},
    }  # fmt: skip
    report["path_held"] = bool(
        report["frames"] == plan["frames"]
        and report["frames_without_ball"] == 0
        and not report["frames_with_two_balls"]
        and not report["extra_object"]["frames"]
        and max(touches) <= TOLERANCE_PX
        and report["off_route_px"]["max"] <= TOLERANCE_PX
        and 0.75 <= report["size_ratio"]["min"]
        and report["size_ratio"]["max"] <= 1.35
        and report["camera_drift_px_max"] <= 2.0
        and min(report["start_similarity"], report["end_similarity"]) >= 0.9
    )
    return report


# ---- Omni polish
def stage_polish(
    item_dir: Path,
    out: Path,
    draw: int,
    skip: list[str],
    reference: str = "plate",
    look: str = "glossy",
) -> dict[str, Any]:
    """One Omni edit of the composite into ``out/draw<k>.mp4`` (+ ``.json``).

    ``reference`` is one of :data:`REFERENCES`; ``look`` is the ball's finish in the prompt.

    A request that times out is never sent again on its key: the next key is tried once, and a
    second timeout is reported as the result.
    """
    design_dir = item_dir / "design"
    item = f"{item_dir.parent.name}/{item_dir.name}"
    keys = composed.usable_keys(skip)
    with_scene = reference in ("plate", "first")
    text = EDIT_PROMPT.format(scene=" of the scene in Image1" if with_scene else "", look=look)
    images = {
        "plate": [design_dir / "plate_ball.png"],
        "first": [design_dir / "natural_first.png"],
        "frames": [design_dir / "natural_first.png", design_dir / "natural_last.png"],
        "none": [],
    }[reference]
    body = client.video_edit_request(
        design_dir / "physics_composite.mp4",
        text,
        reference=images or None,
        task="edit",
        frame_roles=reference == "frames",
    )
    first = int(hashlib.sha256(f"{item}|rollpath|{draw}".encode()).hexdigest(), 16) % len(keys)
    out.mkdir(parents=True, exist_ok=True)
    record: dict[str, Any] = {
        "item": item,
        "draw": draw,
        "kind": "composite-edit",
        "text": text,
        "reference": reference,
        "started": datetime.datetime.now().isoformat(timespec="seconds"),
        "status": "error",
        "key": None,
        "interaction_id": None,
        "elapsed_s": None,
        "errors": [],
    }
    for key in (keys[first], keys[(first + 1) % len(keys)]):
        record["key"] = key.name
        started = time.time()
        try:
            response, _ = client.interact(body, key, attempts=3)
        except client.UnknownOutcomeError as exc:
            record["errors"].append(str(exc))
            logger.error("%s draw %d: %s", item, draw, exc)
            continue  # unknown outcome: one more key, never the same request on the same key
        except client.GoogleApiError as exc:
            record["errors"].append(str(exc))
            logger.error("%s draw %d: %s", item, draw, exc)
            break
        (out / f"draw{draw}.mp4").write_bytes(client.output_bytes(response, "video", key))
        record.update(
            status="ok",
            interaction_id=response.get("id"),
            elapsed_s=round(time.time() - started, 1),
        )
        break
    (out / f"draw{draw}.json").write_text(json.dumps(record, indent=1))
    return record


def stage_install(item_dir: Path, out: Path, draw: int) -> dict[str, Any]:
    """Copy a draw into ``attempts/`` as the next attempt, with its record."""
    record = json.loads((out / f"draw{draw}.json").read_text())
    if record["status"] != "ok":
        raise RuntimeError(f"draw {draw} is not a finished video")
    attempts = item_dir / "attempts"
    numbers = [int(p.stem[1:]) for p in attempts.glob("a*.mp4") if p.stem[1:].isdigit()]
    number = max(numbers, default=0) + 1
    shutil.copyfile(out / f"draw{draw}.mp4", attempts / f"a{number}.mp4")
    installed = {
        "item": record["item"],
        "attempt": number,
        "kind": "composite-edit",
        "text": record["text"],
        "started": record["started"],
        "status": "ok",
        "key": record["key"],
        "interaction_id": record["interaction_id"],
        "elapsed_s": record["elapsed_s"],
        "history": [],
        "derived_from": "design/physics_composite.mp4",
    }
    (attempts / f"a{number}.json").write_text(json.dumps(installed, indent=1))
    return installed


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("stage", choices=["build", "polish", "check", "install"])
    parser.add_argument("--run", default="eval500-r12")
    parser.add_argument("--item", required=True, help="F/S")
    parser.add_argument("--out", type=Path, help="polish/install: folder of the draws")
    parser.add_argument("--draw", type=int, default=1, help="polish/install: draw number")
    parser.add_argument("--video", type=Path, help="check: video (default: the composite)")
    parser.add_argument(
        "--nose", nargs="*", default=[], metavar="RAIL=PX",
        help="build: a cushion's nose line in rectified pixels (0-800), e.g. left=30",
    )  # fmt: skip
    parser.add_argument(
        "--retouch", type=int, nargs=4, metavar=("X0", "Y0", "X1", "Y1"),
        help="build: box of the photograph inpainted on the moving ball",
    )  # fmt: skip
    parser.add_argument(
        "--mirror", type=int, nargs=4, metavar=("X0", "Y0", "X1", "Y1"),
        help="build: box of the moving ball replaced by the ball's mirrored other side",
    )  # fmt: skip
    parser.add_argument(
        "--reference", choices=REFERENCES, default="plate",
        help="polish: images sent beside the composite (see REFERENCES)",
    )  # fmt: skip
    parser.add_argument("--look", default="glossy", help="polish: the ball's finish (prompt)")
    parser.add_argument("--skip-keys", nargs="*", default=["key-05"], help="key names not to use")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    d = composed.item_dir(args.run, args.item)
    if args.stage == "build":
        nose = {}
        for entry in args.nose:
            rail, value = entry.split("=")
            nose[rail] = float(value)
        report = stage_build(d, nose, args.retouch, args.mirror)
        print(json.dumps({k: v for k, v in report.items() if k not in ("centres", "radii")}))
    elif args.stage == "check":
        print(json.dumps(stage_check(d, args.video or d / "design" / "physics_composite.mp4")))
    elif args.out is None:
        parser.error(f"{args.stage} needs --out")
    elif args.stage == "polish":
        record = stage_polish(d, args.out, args.draw, args.skip_keys, args.reference, args.look)
        print(json.dumps(record))
    else:
        print(json.dumps(stage_install(d, args.out, args.draw)))


if __name__ == "__main__":
    main()
