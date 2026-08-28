"""Synthetic-fixture checks for the CCNF+ gates, natural controls, corruptions and battery.

Task A's real inputs may not exist when this runs, so every family gets a synthetic
832x480 plate + layout.json + fit.json + an abstract-style twin clip drawn here.  The
battery must read 100 % correct on them (positives ACCEPT, every corruption caught).
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "natural_alt"))

import ccnf_controls as controls  # noqa: E402
import ccnf_make_natural_controls as make  # noqa: E402
import gate_ccnf as gate  # noqa: E402

W, H = 832, 480
N_FRAMES = 61
FAMILIES = ("O-24", "O-32", "G-21", "O-15")

_BLUE = ([95, 80, 40], [130, 255, 255])
_RED_FLAT = ([0, 120, 70], [180, 255, 255])  # Task A's flattened two-piece red wrap
_YELLOW = ([18, 90, 120], [38, 255, 255])
_GREEN = ([40, 60, 80], [95, 255, 255])
_DARK = ([0, 0, 0], [180, 90, 80])
_BALL_GREEN = ([40, 150, 140], [85, 255, 255])


# ---------------------------------------------------------------------------------------
# Drawing helpers
# ---------------------------------------------------------------------------------------


def textured(colour: tuple[int, int, int], seed: int, amplitude: int = 14) -> np.ndarray:
    rng = np.random.default_rng(seed)
    noise = rng.integers(-amplitude, amplitude + 1, size=(H, W, 1))
    base = np.full((H, W, 3), colour, dtype=np.int32) + noise
    return np.clip(base, 0, 255).astype(np.uint8)


def rotated_rect(bbox: list[int], angle_deg: float, direction: int = 1) -> np.ndarray:
    """Corners of ``bbox`` rotated about its base corner so the top swings in ``direction``."""
    x0, y0, x1, y1 = bbox
    px, py = (x1, y1) if direction >= 0 else (x0, y1)
    theta = math.radians(angle_deg) * direction
    pts = []
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        dx, dy = x - px, y - py
        pts.append(
            [
                px + dx * math.cos(theta) - dy * math.sin(theta),
                py + dx * math.sin(theta) + dy * math.cos(theta),
            ]
        )
    return np.asarray(pts, dtype=np.int32).reshape(-1, 1, 2)


def fall_angle(t: int, n: int, start: float, end: float, final: float = 80.0) -> float:
    u = (t / max(1, n - 1) - start) / (end - start)
    return final * make.smoothstep(u)


def bezier(
    p0: tuple[float, float], p1: tuple[float, float], p2: tuple[float, float], count: int = 60
) -> list[list[float]]:
    pts = []
    for k in range(count):
        u = k / (count - 1)
        x = (1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * p1[0] + u * u * p2[0]
        y = (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * p1[1] + u * u * p2[1]
        pts.append([x, y])
    return pts


def bounce_polyline(
    start: tuple[float, float],
    direction: tuple[float, float],
    walls: list[int],
    radius: float,
    bounces: int,
) -> tuple[list[list[float]], list[str]]:
    x, y = start
    dx, dy = direction
    lo_x, lo_y = walls[0] + radius, walls[1] + radius
    hi_x, hi_y = walls[2] - radius, walls[3] - radius
    points = [[x, y]]
    labels = []
    for _ in range(bounces):
        tx = ((hi_x - x) / dx) if dx > 0 else ((lo_x - x) / dx) if dx < 0 else math.inf
        ty = ((hi_y - y) / dy) if dy > 0 else ((lo_y - y) / dy) if dy < 0 else math.inf
        travel = min(t for t in (tx, ty) if t > 1e-7)
        x += dx * travel
        y += dy * travel
        hit = []
        if abs(travel - tx) < 1e-5:
            x = hi_x if dx > 0 else lo_x
            hit.append("right" if dx > 0 else "left")
            dx = -dx
        if abs(travel - ty) < 1e-5:
            y = hi_y if dy > 0 else lo_y
            hit.append("bottom" if dy > 0 else "top")
            dy = -dy
        points.append([x, y])
        labels.append("+".join(hit))
    return points, labels


def write_fit(input_dir: Path, family: str) -> None:
    fit = {
        "family": family,
        "variant": "synthetic",
        "source_plate": "synthetic",
        "source_size": [W, H],
        "target_size": [W, H],
        "mode": "pad",
        "scale": 1.0,
        "scaled_size": [W, H],
        "pad": [0, 0, 0, 0],
        "source_to_fitted": {"scale": 1.0, "offset": [0.0, 0.0]},
        "abstract_to_source": {"kind": "affine", "matrix": [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]},
        "abstract_size": [W, H],
        "notes": ["synthetic test fixture"],
    }
    (input_dir / "fit.json").write_text(json.dumps(fit))


def write_item(
    input_dir: Path, plate: np.ndarray, layout: dict, abstract_frames: list[np.ndarray]
) -> Path:
    (input_dir / "images").mkdir(parents=True, exist_ok=True)
    (input_dir / "abstract").mkdir(parents=True, exist_ok=True)
    (input_dir / "controls").mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(input_dir / "images" / "plate.png"), plate)
    (input_dir / "layout.json").write_text(json.dumps(layout))
    write_fit(input_dir, layout["family"])
    cv2.imwrite(str(input_dir / "abstract" / "first_frame.png"), abstract_frames[0])
    make.write_clip(abstract_frames, input_dir / "controls" / "abstract_gt.mp4")
    return input_dir


def obj(name: str, role: str, bbox: list[int], hsv: tuple[list[int], list[int]], **extra) -> dict:
    x0, y0, x1, y1 = bbox
    data = {
        "name": name,
        "role": role,
        "bbox": bbox,
        "centroid": [(x0 + x1) / 2.0, (y0 + y1) / 2.0],
        "hsv_lo": hsv[0],
        "hsv_hi": hsv[1],
        "area": (x1 - x0) * (y1 - y0),
    }
    data.update(extra)
    return data


# ---------------------------------------------------------------------------------------
# Family fixtures
# ---------------------------------------------------------------------------------------

DOMINO_X = [80, 150, 290, 360, 430, 500, 570, 640]
DOMINO_W, DOMINO_H, TABLE_Y = 26, 96, 330
DOMINO_BOXES = [
    [cx - DOMINO_W // 2, TABLE_Y - DOMINO_H, cx + DOMINO_W // 2, TABLE_Y] for cx in DOMINO_X
]
ABSTRACT_SCHEDULE = {1: (0.10, 0.28), 2: (0.26, 0.44)}


def o24_plate() -> np.ndarray:
    plate = textured((205, 200, 196), 1)
    plate[TABLE_Y - 8 :] = textured((40, 70, 120), 2, 18)[TABLE_Y - 8 :]
    for y in range(TABLE_Y, H, 23):
        cv2.line(plate, (0, y), (W, y), (30, 55, 100), 1)
    for index, box in enumerate(DOMINO_BOXES, start=1):
        x0, y0, x1, y1 = box
        cv2.rectangle(plate, (x0, y0), (x1 - 1, y1 - 1), (170, 60, 20), -1)
        cv2.putText(
            plate,
            str(index),
            (x0 + 6, y0 + 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )
    return plate


def o24_layout() -> dict:
    objects = [
        obj(f"domino_{i}", "projectile" if i == 1 else "target", box, _BLUE, index=i)
        for i, box in enumerate(DOMINO_BOXES, start=1)
    ]
    return {
        "family": "O-24",
        "variant": "synthetic",
        "fitted_size": [W, H],
        "objects": objects,
        "cause": {"projectile_xy": [80, 260], "angle_deg": 0.0, "magnitude": 200.0, "mass": -1},
        "wrong_cause": {
            "projectile_xy": [640, 260],
            "angle_deg": 180.0,
            "magnitude": 200.0,
            "mass": -1,
        },
        "expected": {
            "fallen": [1, 2],
            "standing": [3, 4, 5, 6, 7, 8],
            "order": [f"domino_{i}" for i in range(1, 9)],
            "fall_direction": "right",
            "table_y": TABLE_Y,
        },
        "caption": "synthetic dominoes",
        "negative_prompt": "",
    }


def o24_abstract_clip(
    n: int,
    schedule: dict[int, tuple[float, float]] | None = None,
    final: dict[int, float] | None = None,
) -> list[np.ndarray]:
    schedule = schedule or ABSTRACT_SCHEDULE
    final = final or {}
    frames = []
    for t in range(n):
        frame = np.full((H, W, 3), 250, dtype=np.uint8)
        cv2.putText(
            frame,
            "Where does the chain stop?",
            (300, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (30, 30, 30),
            1,
        )
        cv2.circle(frame, (700, 40), 14, (40, 200, 240), -1)
        cv2.line(frame, (0, TABLE_Y), (W, TABLE_Y), (60, 90, 140), 2)
        for index, box in enumerate(DOMINO_BOXES, start=1):
            angle = 0.0
            if index in schedule:
                angle = fall_angle(t, n, *schedule[index], final=final.get(index, 80.0))
            colour = (0, 0, 255) if angle >= 60 else (255, 0, 0)
            cv2.fillPoly(frame, [rotated_rect(box, angle)], colour)
        if t > n // 2:
            cv2.putText(
                frame,
                "TOO FAR!",
                (150, TABLE_Y + 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.4,
                (0, 0, 255),
                1,
            )
        frames.append(frame)
    return frames


O32_PATH = bezier((220.0, 300.0), (400.0, 380.0), (560.0, 140.0))


def o32_plate() -> np.ndarray:
    plate = textured((178, 175, 175), 3)
    for k in range(0, len(O32_PATH), 3):
        x, y = (int(round(v)) for v in O32_PATH[k])
        cv2.rectangle(plate, (x - 5, y - 5), (x + 5, y + 5), (200, 80, 20), -1)
    cv2.circle(plate, (220, 300), 14, (30, 30, 210), -1, lineType=cv2.LINE_AA)
    cv2.circle(plate, (215, 295), 4, (120, 120, 240), -1, lineType=cv2.LINE_AA)
    return plate


def o32_layout() -> dict:
    xs = [p[0] for p in O32_PATH]
    ys = [p[1] for p in O32_PATH]
    return {
        "family": "O-32",
        "variant": "synthetic",
        "fitted_size": [W, H],
        "objects": [
            obj("ball", "projectile", [206, 286, 234, 314], _RED_FLAT),
            obj(
                "track",
                "static",
                [int(min(xs)) - 6, int(min(ys)) - 6, int(max(xs)) + 6, int(max(ys)) + 6],
                _BLUE,
            ),
        ],
        "cause": {"projectile_xy": [220, 300], "angle_deg": -20.0, "magnitude": 250.0, "mass": -1},
        "wrong_cause": {
            "projectile_xy": [220, 300],
            "angle_deg": 160.0,
            "magnitude": 250.0,
            "mass": -1,
        },
        "expected": {"endpoint_xy": O32_PATH[-1], "path": O32_PATH, "path_frames": len(O32_PATH)},
        "caption": "synthetic ball",
        "negative_prompt": "",
    }


def o32_abstract_clip(n: int) -> list[np.ndarray]:
    path = np.asarray(O32_PATH)
    seg = np.linalg.norm(np.diff(path, axis=0), axis=1)
    total = float(seg.sum())
    frames = []
    for t in range(n):
        frame = np.full((H, W, 3), 250, dtype=np.uint8)
        for k in range(0, len(O32_PATH), 3):
            x, y = (int(round(v)) for v in O32_PATH[k])
            cv2.rectangle(frame, (x - 5, y - 5), (x + 5, y + 5), (255, 0, 0), -1)
        u = min(1.0, t / max(1, n - 11))
        pos = make.polyline_position(path, total * (1 - (1 - u) ** 2))
        cv2.circle(frame, (int(round(pos[0])), int(round(pos[1]))), 14, (0, 0, 255), -1)
        frames.append(frame)
    return frames


DOOR_BOX = [200, 0, 630, 150]
G21_OBJECTS = {
    "obj_circle": [270, 350, 330, 410],
    "obj_triangle": [386, 350, 446, 410],
    "obj_square": [500, 350, 560, 410],
}


def _draw_g21_objects(
    frame: np.ndarray, yellow: tuple[int, int, int], green: tuple[int, int, int]
) -> None:
    x0, y0, x1, y1 = G21_OBJECTS["obj_circle"]
    cv2.circle(
        frame, ((x0 + x1) // 2, (y0 + y1) // 2), (x1 - x0) // 2, yellow, -1, lineType=cv2.LINE_AA
    )
    x0, y0, x1, y1 = G21_OBJECTS["obj_triangle"]
    cv2.fillPoly(
        frame,
        [np.array([[(x0 + x1) // 2, y0], [x1, y1], [x0, y1]], np.int32).reshape(-1, 1, 2)],
        green,
    )
    x0, y0, x1, y1 = G21_OBJECTS["obj_square"]
    cv2.rectangle(frame, (x0, y0), (x1 - 1, y1 - 1), yellow, -1)


def g21_plate() -> np.ndarray:
    plate = textured((215, 215, 215), 4, 8)
    plate[300:] = textured((150, 150, 152), 5, 16)[300:]
    x0, y0, x1, y1 = DOOR_BOX
    cv2.rectangle(plate, (x0, y0), (x1 - 1, y1 - 1), (32, 30, 30), -1)
    for y in range(y0 + 6, y1, 12):
        cv2.line(plate, (x0, y), (x1, y), (48, 46, 46), 2)
    _draw_g21_objects(plate, (40, 210, 230), (150, 200, 120))
    return plate


def g21_layout() -> dict:
    objects = [obj("door", "occluder", DOOR_BOX, _DARK)]
    for name, box in G21_OBJECTS.items():
        hsv = _GREEN if name == "obj_triangle" else _YELLOW
        objects.append(
            obj(name, "static", box, hsv, colour="green" if name == "obj_triangle" else "yellow")
        )
    return {
        "family": "G-21",
        "variant": "synthetic",
        "fitted_size": [W, H],
        "objects": objects,
        "cause": {"projectile_xy": [415, 75], "angle_deg": 270.0, "magnitude": 300.0, "mass": -1},
        "wrong_cause": {
            "projectile_xy": [415, 75],
            "angle_deg": 90.0,
            "magnitude": 300.0,
            "mass": -1,
        },
        "expected": {
            "door_exits": True,
            "door_direction": "down",
            "objects_final": [{"name": o["name"], "centroid": o["centroid"]} for o in objects[1:]],
            "object_count": 3,
        },
        "caption": "synthetic door",
        "negative_prompt": "",
    }


def g21_abstract_clip(n: int) -> list[np.ndarray]:
    frames = []
    x0, y0, x1, y1 = DOOR_BOX
    exit_frame = int(round(0.95 * (n - 1)))
    for t in range(n):
        frame = np.full((H, W, 3), 250, dtype=np.uint8)
        _draw_g21_objects(frame, (110, 225, 240), (170, 210, 150))
        dy = int(round((H - y0) * min(1.0, t / exit_frame)))
        if y0 + dy < H:
            cv2.rectangle(
                frame, (x0, y0 + dy), (x1 - 1, min(H - 1, y1 - 1 + dy)), (210, 210, 210), -1
            )
        frames.append(frame)
    return frames


O15_WALLS = [200, 24, 632, 456]
O15_RADIUS = 14.0
_dir = np.array([0.18, -0.98])
_dir = _dir / np.linalg.norm(_dir)
O15_POINTS, O15_WALL_ORDER = bounce_polyline(
    (260.0, 400.0), (float(_dir[0]), float(_dir[1])), O15_WALLS, O15_RADIUS, 4
)


def o15_plate() -> np.ndarray:
    plate = textured((30, 30, 110), 6, 10)
    cv2.rectangle(plate, (176, 0), (655, 479), (30, 40, 60), -1)
    x0, y0, x1, y1 = O15_WALLS
    plate[y0:y1, x0:x1] = textured((40, 110, 30), 7, 12)[y0:y1, x0:x1]
    cv2.line(plate, (300, 440), (420, 300), (120, 170, 210), 3, lineType=cv2.LINE_AA)
    cv2.circle(plate, (260, 400), int(O15_RADIUS), (40, 220, 90), -1, lineType=cv2.LINE_AA)
    return plate


def o15_layout() -> dict:
    r = int(O15_RADIUS)
    return {
        "family": "O-15",
        "variant": "synthetic",
        "fitted_size": [W, H],
        "objects": [
            obj("ball", "projectile", [260 - r, 400 - r, 260 + r, 400 + r], _BALL_GREEN),
            obj("table", "static", O15_WALLS, ([0, 0, 0], [0, 0, 0])),
        ],
        "cause": {"projectile_xy": [260, 400], "angle_deg": 79.6, "magnitude": 350.0, "mass": -1},
        "wrong_cause": {
            "projectile_xy": [260, 400],
            "angle_deg": 169.6,
            "magnitude": 350.0,
            "mass": -1,
        },
        "expected": {
            "endpoint_xy": O15_POINTS[-1],
            "bounce_points": O15_POINTS[1:],
            "wall_order": O15_WALL_ORDER,
            "path": O15_POINTS,
            "num_bounces": 4,
            "ball_radius_fitted_px": O15_RADIUS,
        },
        "caption": "synthetic billiards",
        "negative_prompt": "",
    }


def o15_abstract_clip(n: int) -> list[np.ndarray]:
    path = np.asarray(O15_POINTS)
    total = float(np.linalg.norm(np.diff(path, axis=0), axis=1).sum())
    frames = []
    x0, y0, x1, y1 = O15_WALLS
    for t in range(n):
        frame = np.full((H, W, 3), 250, dtype=np.uint8)
        cv2.rectangle(frame, (x0, y0), (x1, y1), (110, 110, 110), 3)
        pos = make.polyline_position(path, total * t / max(1, n - 1))
        if t == 0:
            cv2.arrowedLine(frame, (260, 400), (275, 320), (0, 140, 255), 3)
        cv2.circle(
            frame, (int(round(pos[0])), int(round(pos[1]))), int(O15_RADIUS), (0, 128, 0), -1
        )
        frames.append(frame)
    return frames


BUILDERS = {
    "O-24": (o24_plate, o24_layout, o24_abstract_clip),
    "O-32": (o32_plate, o32_layout, o32_abstract_clip),
    "G-21": (g21_plate, g21_layout, g21_abstract_clip),
    "O-15": (o15_plate, o15_layout, o15_abstract_clip),
}


def make_item(tmp_path: Path, family: str) -> Path:
    plate_fn, layout_fn, abstract_fn = BUILDERS[family]
    return write_item(tmp_path / family, plate_fn(), layout_fn(), abstract_fn(N_FRAMES))


# ---------------------------------------------------------------------------------------
# Unit tests
# ---------------------------------------------------------------------------------------


def test_red_wrap_guard_splits_flattened_range() -> None:
    ranges = gate.hsv_ranges_for(
        {"name": "ball", "hsv_lo": [0, 120, 70], "hsv_hi": [180, 255, 255]}, "O-32", False
    )
    assert len(ranges) == 2
    frame = np.zeros((4, 4, 3), dtype=np.uint8)
    frame[:2] = (30, 30, 210)  # red
    frame[2:] = (200, 80, 20)  # blue
    mask = gate.hsv_mask(frame, ranges)
    assert mask[:2].all() and not mask[2:].any()


def test_dark_range_is_not_treated_as_red() -> None:
    assert (
        len(
            gate.hsv_ranges_for(
                {"name": "door", "hsv_lo": [0, 0, 0], "hsv_hi": [180, 90, 80]}, "G-21", False
            )
        )
        == 1
    )


def test_abstract_to_fitted_matrix_composes_fit() -> None:
    fit = {
        "source_to_fitted": {"scale": 0.5, "offset": [-10.0, -20.0]},
        "abstract_to_source": {"matrix": [[2.0, 0.0, 4.0], [0.0, 2.0, 6.0]]},
    }
    matrix = gate.abstract_to_fitted_matrix(fit)
    np.testing.assert_allclose(matrix, [[1.0, 0.0, -8.0], [0.0, 1.0, -17.0]])


def test_domino_readout_accepts_expected_chain(tmp_path: Path) -> None:
    item = make_item(tmp_path, "O-24")
    frames = np.stack(o24_abstract_clip(N_FRAMES))
    result = gate.gate_candidate(
        item / "controls" / "abstract_gt.mp4", item, gates=["G3"], abstract=True, frames=frames
    )
    g3 = result.gate("G3")
    assert g3 is not None and g3.status == gate.PASS, g3.reason
    assert g3.measurements["fallen"] == [1, 2]
    assert g3.measurements["fall_time_frame"][1] < g3.measurements["fall_time_frame"][2]


def test_domino_readout_rejects_longer_chain(tmp_path: Path) -> None:
    item = make_item(tmp_path, "O-24")
    schedule = {1: (0.10, 0.28), 2: (0.26, 0.44), 3: (0.42, 0.60)}
    frames = np.stack(o24_abstract_clip(N_FRAMES, schedule))
    result = gate.gate_candidate(
        item / "controls" / "abstract_gt.mp4", item, gates=["G3"], abstract=True, frames=frames
    )
    g3 = result.gate("G3")
    assert g3 is not None and g3.status == gate.FAIL
    assert 3 in g3.measurements["fallen"]


def test_domino_readout_flags_half_fallen_as_review(tmp_path: Path) -> None:
    item = make_item(tmp_path, "O-24")
    frames = np.stack(o24_abstract_clip(N_FRAMES, final={2: 40.0}))
    result = gate.gate_candidate(
        item / "controls" / "abstract_gt.mp4", item, gates=["G3"], abstract=True, frames=frames
    )
    g3 = result.gate("G3")
    assert g3 is not None and g3.status == gate.AMBIGUOUS
    assert result.verdict == gate.REVIEW


def test_o15_wall_contacts_follow_bounce_order(tmp_path: Path) -> None:
    item = make_item(tmp_path, "O-15")
    frames = np.stack(o15_abstract_clip(N_FRAMES))
    result = gate.gate_candidate(
        item / "controls" / "abstract_gt.mp4", item, gates=["G3"], abstract=True, frames=frames
    )
    g3 = result.gate("G3")
    assert g3 is not None and g3.status == gate.PASS, g3.reason
    # The path ends ON the last wall, so the final contact is an arrival, not a reflection.
    assert g3.measurements["wall_order_observed"] == O15_WALL_ORDER[:-1]
    assert g3.measurements["arrival_event"]["walls"] == [O15_WALL_ORDER[-1]]


def test_report_is_json_serialisable(tmp_path: Path) -> None:
    item = make_item(tmp_path, "O-32")
    positive, _ = make.build_positive(item, N_FRAMES)
    result = gate.gate_candidate(positive, item)
    text = json.dumps(result.to_dict())
    assert '"frozen_thresholds"' in text
    assert result.verdict == gate.ACCEPT, [(g.name, g.reason) for g in result.gates]


# ---------------------------------------------------------------------------------------
# The battery: positives accept, every corruption is caught
# ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("family", FAMILIES)
def test_control_battery_reads_100_percent(tmp_path: Path, family: str) -> None:
    item = make_item(tmp_path, family)
    report = controls.battery_for_item(item, n_frames=N_FRAMES)
    wrong = [(e["control"], e["problems"]) for e in report["controls"] if not e["correct"]]
    assert report["all_correct"], wrong
    assert report["n_controls"] == 4 + len(controls.NEGATIVE_KINDS)


def test_merge_fragments_joins_split_ball_but_not_second_ball() -> None:
    """Fragments within 2 r fold into the ball; a body one diameter away stays separate."""
    best = {"area": 100, "centroid": [100.0, 100.0], "bbox": [95, 95, 105, 105]}
    fragment = {"area": 80, "centroid": [110.0, 100.0], "bbox": [105, 95, 115, 105]}
    other = {"area": 90, "centroid": [140.0, 100.0], "bbox": [135, 95, 145, 105]}
    merged, comps = gate.merge_fragments(best, [best, fragment, other], merge_px=26.0)
    assert merged["area"] == 180
    assert math.isclose(merged["centroid"][0], (100.0 * 100 + 110.0 * 80) / 180)
    assert merged["bbox"] == [95, 95, 115, 105]
    assert len(comps) == 2 and comps[1] is other
    same, untouched = gate.merge_fragments(best, [best, other], merge_px=0.0)
    assert same is best and untouched == [best, other]


def test_g2b_vector_median_is_unbiased_on_a_locked_camera() -> None:
    """Static noisy texture reads ~0 shift; a 2 px translation is still caught."""
    rng = np.random.default_rng(3)
    base = cv2.GaussianBlur(rng.integers(0, 255, (480, 832), dtype=np.uint8), (0, 0), 1.5)
    frames = []
    for _ in range(9):
        noisy = np.clip(base.astype(np.int16) + rng.integers(-12, 13, base.shape), 0, 255)
        frames.append(cv2.cvtColor(noisy.astype(np.uint8), cv2.COLOR_GRAY2BGR))
    empty = np.zeros((480, 832), dtype=bool)
    tube = gate.TubeInfo(tube=empty, lobe=empty, shadow_direction=(0.0, 1.0), info={})
    locked = gate.gate_g2b(np.stack(frames), tube)
    assert locked.status == gate.PASS, locked.reason
    assert locked.measurements["max_shift_px"] < 0.25
    shifted = [frames[0]] + [np.roll(f, 2, axis=1) for f in frames[1:]]
    drift = gate.gate_g2b(np.stack(shifted), tube)
    assert drift.status == gate.FAIL
    assert drift.measurements["max_shift_px"] > 1.5


def _empty_tube() -> gate.TubeInfo:
    empty = np.zeros((H, W), dtype=bool)
    return gate.TubeInfo(tube=empty, lobe=empty, shadow_direction=(0.0, 1.0), info={})


def test_g2c_counts_real_frames_not_samples() -> None:
    """A 6-frame intruder (0.4 s at 15 fps) must be caught; 3 frames stays under the bar."""
    plate = textured((120, 130, 140), seed=11)

    def clip(intruder_frames: int) -> np.ndarray:
        frames = [plate.copy() for _ in range(81)]
        for t in range(20, 20 + intruder_frames):
            cv2.circle(frames[t], (400 + 3 * t, 240), 30, (30, 30, 30), -1)
        return np.stack(frames)

    caught = gate.gate_g2c(clip(6), _empty_tube())
    assert caught.status == gate.FAIL, caught.reason
    assert caught.measurements["persistence_unit"] == "real_frames"
    assert caught.measurements["frames_evaluated"] == 81
    assert caught.measurements["longest_persistence"] == 6
    short = gate.gate_g2c(clip(3), _empty_tube())
    assert short.status == gate.PASS, short.reason
    assert short.measurements["longest_persistence"] == 3


def test_g1_excludes_the_pad_region(tmp_path: Path) -> None:
    """Edge-replicated pad columns are trivially reproducible and must not count."""
    plate = textured((90, 140, 110), seed=5)
    fit = {"mode": "pad", "pad": [176, 0, 176, 0]}
    inputs = gate.ItemInputs(tmp_path, "O-15", "synthetic", {}, fit, plate)
    assert gate.unpadded_region(fit) == (176, 0, W - 176, H)
    frame0 = plate.copy()
    rng = np.random.default_rng(1)
    frame0[:, :176] = rng.integers(0, 255, (H, 176, 3), dtype=np.uint8)
    frame0[:, W - 176 :] = rng.integers(0, 255, (H, 176, 3), dtype=np.uint8)
    report = gate.gate_g1(np.stack([frame0]), inputs)
    assert report.status == gate.PASS, report.reason
    assert report.measurements["ssim"] > 0.99
    assert report.measurements["pad_masked_fraction"] == pytest.approx(352 / 832)
    whole = gate.gate_g1(np.stack([frame0]), gate.ItemInputs(tmp_path, "O-15", "s", {}, {}, plate))
    assert whole.measurements["ssim"] < report.measurements["ssim"]
    assert whole.measurements["pad_masked_fraction"] == 0.0


def test_intruder_is_not_testable_when_no_disc_fits(tmp_path: Path) -> None:
    """A tube leaving only a thin strip gets NOT_TESTABLE, never a half-off-frame disc."""
    import ccnf_corruptions as corr

    plate = textured((120, 130, 140), seed=2)
    frames = np.stack([plate.copy() for _ in range(30)])
    inputs = gate.ItemInputs(tmp_path, "G-21", "synthetic", {}, {}, plate)
    tube = np.ones((H, W), dtype=bool)
    tube[:, :20] = False  # 20 px strip: a radius-30 disc cannot lie fully inside
    ctx = corr.CorruptionContext(inputs=inputs, tube=gate.TubeInfo(tube, tube, (0.0, 1.0), {}))
    out, meta = corr.intruder(frames, ctx)
    assert meta["not_testable"] and "radius 30" in meta["not_testable_reason"]
    assert np.array_equal(out, frames)
    tube[:, :100] = False  # 100 px strip: fits, and the disc must lie fully inside it
    ctx = corr.CorruptionContext(inputs=inputs, tube=gate.TubeInfo(tube, tube, (0.0, 1.0), {}))
    _, meta = corr.intruder(frames, ctx)
    assert meta["fully_outside_tube_and_lobe"]
    assert meta["x_range"][0] >= 30 and meta["x_range"][1] <= 100 - 30 + 1


def test_domino_pose_fits_both_fall_directions() -> None:
    """A leftward fall gets a leftward pose (and a large angle), not a rightward guess."""
    bbox = [400, 200, 440, 340]
    domino = {"bbox": bbox, "centroid": [420.0, 270.0], "width": 40, "height": 140}
    mask = np.zeros((H, W), dtype=np.uint8)
    cv2.fillPoly(mask, [rotated_rect(bbox, 75.0, direction=-1)], 1)
    angle, coverage, direction = gate.fit_domino_pose(mask.astype(bool), domino)
    assert direction == -1 and angle >= 60 and coverage > 0.8
    angle_r, coverage_r, _ = gate.fit_domino_pose(mask.astype(bool), domino, direction=1)
    assert coverage_r < coverage


# ---------------------------------------------------------------------------------------
# G-21 door tracking: the two defects the 2026-08-27 restage plates exposed
# ---------------------------------------------------------------------------------------


def _g21_descent(
    n: int,
    dark_strip: tuple[int, int] | None = None,
    lateral_jump: tuple[float, float] | None = None,
) -> list[np.ndarray]:
    """A purely vertical door descent over ``g21_plate``'s geometry.

    Args:
        n: Frame count.
        dark_strip: ``(x0, x1)`` of a background column below y=300 painted inside the door's
            own colour window, i.e. the theatre_curtain plate's dark-floor hazard -- the
            frame-0 static-dark subtraction then punches that column out of the descending
            door and splits it in two.
        lateral_jump: ``(from_fraction, dx)`` -- shift the door sideways from that point on.
    """
    frames = []
    x0, y0, x1, y1 = DOOR_BOX
    exit_frame = int(round(0.95 * (n - 1)))
    for t in range(n):
        frame = g21_plate()
        cv2.rectangle(
            frame, (x0, y0), (x1 - 1, y1 - 1), (215, 215, 215), -1
        )  # erase the plate door
        if dark_strip is not None:
            frame[300:, dark_strip[0] : dark_strip[1]] = (30, 28, 28)
        u = min(1.0, t / exit_frame)
        dy = int(round((H - y0) * u))
        dx = int(round(lateral_jump[1])) if lateral_jump and u >= lateral_jump[0] else 0
        if y0 + dy < H:
            cv2.rectangle(
                frame,
                (x0 + dx, y0 + dy),
                (x1 - 1 + dx, min(H - 1, y1 - 1 + dy)),
                (32, 30, 30),
                -1,
            )
        frames.append(frame)
    return frames


def _g21_g3(tmp_path: Path, frames: list[np.ndarray], name: str) -> gate.GateReport:
    item = write_item(tmp_path / name, frames[0], g21_layout(), g21_abstract_clip(N_FRAMES))
    result = gate.gate_candidate(
        item / "images" / "plate.png", item, gates=["G3"], frames=np.stack(frames)
    )
    report = result.gate("G3")
    assert report is not None
    return report


def test_merge_components_sums_area_and_unions_the_bbox() -> None:
    merged = gate._merge_components(
        [
            {"area": 300, "bbox": [10, 20, 40, 60], "centroid": [20.0, 40.0]},
            {"area": 100, "bbox": [50, 10, 90, 50], "centroid": [70.0, 30.0]},
        ]
    )
    assert merged["area"] == 400 and merged["pieces"] == 2
    assert merged["bbox"] == [10, 10, 90, 60]
    assert merged["cx"] == pytest.approx((300 * 20.0 + 100 * 70.0) / 400.0)


def test_split_door_is_one_object_not_a_sideways_drift(tmp_path: Path) -> None:
    """A vertical descent cut in two by the static-dark subtraction is not lateral motion.

    On the theatre_curtain plate the single-largest-component tracker read a purely vertical
    curtain as drifting 71 px sideways, failing its own positive control.
    """
    frames = _g21_descent(N_FRAMES, dark_strip=(395, 425))
    report = _g21_g3(tmp_path, frames, "g21_split")
    assert report.measurements["door_max_pieces"] >= 2, "fixture did not actually split the door"
    tolerance = gate.FROZEN_THRESHOLDS["g21_x_drift_frac"] * gate.FRAME_DIAG
    assert report.measurements["door_x_drift_px"] < tolerance
    assert report.status == gate.PASS, report.reason


def test_narrow_door_still_reports_a_lateral_jump(tmp_path: Path) -> None:
    """A full-width but low-area door slab is still a reliable x-centroid, so drift counts.

    On the lab_scanner plate the offending frames sat at area fraction 0.199 against the 0.20
    area bar, so a 55.7 px lateral jump went unmeasured and a corrupted clip was ACCEPTed.
    The jump here starts at 0.94 of the descent, where this fixture's door is down to ~0.17 of
    its initial area -- below the area bar, so only the width admission can see it.
    """
    jump = 1.6 * gate.FROZEN_THRESHOLDS["g21_x_drift_frac"] * gate.FRAME_DIAG
    frames = _g21_descent(N_FRAMES, lateral_jump=(0.94, jump))
    report = _g21_g3(tmp_path, frames, "g21_jump")
    jumped = [t for t in report.measurements["door_track"] if t and abs(t["cx"] - 415.0) > 20.0]
    assert jumped, "fixture never moved the door sideways"
    assert (
        max(t["area"] for t in jumped)
        < gate.FROZEN_THRESHOLDS["g21_drift_area_frac"]
        * report.measurements["door_initial_area_px"]
    ), "jump is visible to the area bar alone"
    assert report.status == gate.FAIL and "drifted sideways" in report.reason
    assert report.measurements["door_drift_frames_measured"] > 0


def test_vertical_descent_alone_reads_no_drift(tmp_path: Path) -> None:
    """Control for the two tests above: the same builder with neither hazard must PASS."""
    report = _g21_g3(tmp_path, _g21_descent(N_FRAMES), "g21_clean")
    assert report.status == gate.PASS, report.reason
    assert report.measurements["door_max_pieces"] == 1
