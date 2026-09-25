"""Blender-free tests for the bench500 engine's pure code (``scripts/bench500/engine_geometry.py``).

Covers the pixel <-> world plane mapping, camera framing (tilt, azimuth, the fit, the exported
matrices and homography), ray compensation, mask packing and the ID-pass statistics, paint-order
stacking, the turned (lathe) solids, the plan refusal rule and the low-contrast diagnostic, plus
two static checks that need no ``bpy``: the archetype vocabulary in the interface doc is exactly
what ``archetypes.py`` registers, and the synthetic engine fixture binds all of it.
"""

from __future__ import annotations

import ast
import colorsys
import math
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts" / "bench500"))

import engine_geometry as eg  # noqa: E402

VIEWS = ("top_down", "side")


def _corners_edge(mapping: eg.PlaneMapping) -> np.ndarray:
    """Plane corners at n = 0, in the order TL, TR, BR, BL of the abstract image."""
    a, b = mapping.half_a, mapping.half_b
    return np.array([[-a, b, 0.0], [a, b, 0.0], [a, -b, 0.0], [-a, -b, 0.0]])


# --------------------------------------------------------------------------------------------
# Plane mapping
# --------------------------------------------------------------------------------------------


@pytest.mark.parametrize("view", VIEWS)
def test_uv_plane_round_trip_and_scale(view: str) -> None:
    mapping = eg.PlaneMapping(800, 400, view)
    assert mapping.k == pytest.approx(eg.WORLD_SIDE / 800)
    assert (mapping.half_a, mapping.half_b) == pytest.approx((5.0, 2.5))
    rng = np.random.default_rng(0)
    u, v = rng.uniform(-0.5, 799.5, 200), rng.uniform(-0.5, 399.5, 200)
    a, b = mapping.uv_to_plane(u, v)
    back_u, back_v = mapping.plane_to_uv(a, b)
    assert back_u == pytest.approx(u, abs=1e-9)
    assert back_v == pytest.approx(v, abs=1e-9)
    # Interface doc formula: (x, y) = ((u - W/2) k, (H/2 - v) k) on EDGE coordinates.
    assert mapping.edge_to_plane(0.0, 0.0) == pytest.approx((-5.0, 2.5))
    assert mapping.edge_to_plane(800.0, 400.0) == pytest.approx((5.0, -2.5))
    # Index coordinates put the pixel centre half a pixel inside the edge.
    assert mapping.uv_to_plane(0.0, 0.0) == pytest.approx((-5.0 + 0.5 * 0.0125, 2.5 - 0.00625))
    pts = mapping.points_to_plane([[0.0, 0.0], [799.0, 399.0]])
    assert pts.shape == (2, 2)


def test_plane_basis_views() -> None:
    top = eg.PlaneMapping(64, 64, "top_down")
    side = eg.PlaneMapping(64, 64, "side")
    for mapping in (top, side):
        basis = mapping.basis()
        assert basis.T @ basis == pytest.approx(np.eye(3))
        assert np.linalg.det(basis) == pytest.approx(1.0)
    # top_down: the plane is z = 0 with its normal up.
    assert top.plane_to_world([[1.0, 2.0, 0.0]])[0] == pytest.approx([1.0, 2.0, 0.0])
    # side: image-up is world +z (gravity -z), the plane is y = 0, the normal faces -y.
    assert side.plane_to_world([[1.0, 2.0, 0.0]])[0] == pytest.approx([1.0, 0.0, 2.0])
    assert side.plane_to_world([[0.0, 0.0, 1.0]])[0] == pytest.approx([0.0, -1.0, 0.0])
    assert side.to_dict()["plane"].startswith("y=0")
    with pytest.raises(ValueError):
        eg.PlaneMapping(64, 64, "oblique_low")
    with pytest.raises(ValueError):
        eg.PlaneMapping(0, 64, "top_down")


# --------------------------------------------------------------------------------------------
# Camera
# --------------------------------------------------------------------------------------------


@pytest.mark.parametrize("view", VIEWS)
@pytest.mark.parametrize("size", [(512, 512), (800, 200), (600, 800)])
def test_zero_tilt_camera_fills_the_frame_exactly(view: str, size: tuple[int, int]) -> None:
    width, height = size
    mapping = eg.PlaneMapping(width, height, view)
    cam = eg.fit_camera(mapping, 105.0, 0.0, azimuth_deg=13.0)
    assert cam.distance == pytest.approx(cam.focal_px * mapping.k)
    assert cam.centre_local() == pytest.approx([0.0, 0.0, cam.distance])  # azimuth ignored
    px = cam.project_local(_corners_edge(mapping))
    expected = [
        [-0.5, -0.5],
        [width - 0.5, -0.5],
        [width - 0.5, height - 0.5],
        [-0.5, height - 0.5],
    ]
    assert px == pytest.approx(np.array(expected), abs=1e-9)
    # Every pixel centre lands on itself: the render is pixel-registered with the state.
    rng = np.random.default_rng(1)
    u, v = rng.uniform(0, width - 1, 50), rng.uniform(0, height - 1, 50)
    a, b = mapping.uv_to_plane(u, v)
    got = cam.project_local(np.stack([a, b, np.zeros_like(a)], axis=1))
    assert got == pytest.approx(np.stack([u, v], axis=1), abs=1e-9)
    assert cam.sensor_fit == ("HORIZONTAL" if width >= height else "VERTICAL")
    assert cam.intrinsics()[:2, 2] == pytest.approx([width / 2 - 0.5, height / 2 - 0.5])


@pytest.mark.parametrize("view", VIEWS)
@pytest.mark.parametrize("tilt,azimuth", [(6.0, 0.0), (12.0, -15.0), (9.0, 11.3)])
def test_tilted_camera_fits_tightly_and_exports_consistent_matrices(
    view: str, tilt: float, azimuth: float
) -> None:
    width, height = 640, 480
    mapping = eg.PlaneMapping(width, height, view)
    cam = eg.fit_camera(mapping, 105.0, tilt, azimuth_deg=azimuth)
    px = cam.project_local(_corners_edge(mapping))
    lo, hi_x, hi_y = -0.5 - 1e-6, width - 0.5 + 1e-6, height - 0.5 + 1e-6
    assert (px[:, 0] >= lo).all() and (px[:, 0] <= hi_x).all()
    assert (px[:, 1] >= lo).all() and (px[:, 1] <= hi_y).all()
    slack = np.min(
        np.abs(
            np.concatenate(
                [
                    px[:, 0] + 0.5,
                    px[:, 0] - (width - 0.5),
                    px[:, 1] + 0.5,
                    px[:, 1] - (height - 0.5),
                ]
            )
        )
    )
    assert slack < 1e-3, "the fit must touch the frame (fit, never crop, never waste)"

    # Tilt and azimuth geometry of the camera centre.
    centre = cam.centre_local()
    assert np.linalg.norm(centre) == pytest.approx(cam.distance)
    assert centre[2] == pytest.approx(cam.distance * math.cos(math.radians(tilt)))
    sign = -1.0 if view == "top_down" else 1.0
    offset = cam.distance * math.sin(math.radians(tilt))
    z = math.radians(azimuth)
    assert centre[:2] == pytest.approx([-sign * math.sin(z) * offset, sign * math.cos(z) * offset])

    record = cam.to_dict(mapping)
    assert record["azimuth_deg"] == azimuth and record["tilt_deg"] == tilt
    rot = np.asarray(record["R_world_to_cam_opencv"])
    assert rot @ rot.T == pytest.approx(np.eye(3), abs=1e-12)
    # World projection matrix == plane-local projection.
    rng = np.random.default_rng(2)
    local = np.column_stack(
        [
            rng.uniform(-mapping.half_a, mapping.half_a, 30),
            rng.uniform(-mapping.half_b, mapping.half_b, 30),
            rng.uniform(0.0, 0.8, 30),
        ]
    )
    world = mapping.plane_to_world(local)
    proj = np.asarray(record["P_world_to_pixel"]) @ np.column_stack([world, np.ones(30)]).T
    assert (proj[:2] / proj[2]).T == pytest.approx(cam.project_local(local), abs=1e-7)
    # The state-to-pixel homography agrees with the camera on the plane.
    hom = np.asarray(record["state_uv_to_pixel_homography"])
    u, v = rng.uniform(0, width - 1, 30), rng.uniform(0, height - 1, 30)
    a, b = mapping.uv_to_plane(u, v)
    h = hom @ np.stack([u, v, np.ones(30)])
    on_plane = cam.project_local(np.stack([a, b, np.zeros(30)], axis=1))
    assert (h[:2] / h[2]).T == pytest.approx(on_plane, abs=1e-7)
    # Blender matrix: orthonormal axes, located at the centre, looking at the plane centre.
    matrix = np.asarray(record["blender_matrix_world"])
    assert matrix[:3, :3].T @ matrix[:3, :3] == pytest.approx(np.eye(3), abs=1e-12)
    assert matrix[:3, 3] == pytest.approx(record["centre_world"])
    look = -matrix[:3, 2]
    to_centre = -np.asarray(record["centre_world"]) / np.linalg.norm(record["centre_world"])
    assert look == pytest.approx(to_centre, abs=1e-12)


def test_ray_compensation_keeps_raised_points_on_their_footprint_pixel() -> None:
    mapping = eg.PlaneMapping(512, 512, "top_down")
    cam = eg.fit_camera(mapping, 105.0, 10.0, azimuth_deg=-8.0)
    rng = np.random.default_rng(3)
    base = np.column_stack([rng.uniform(-5, 5, 40), rng.uniform(-5, 5, 40), np.zeros(40)])
    raised = base.copy()
    raised[:, 2] = rng.uniform(0.05, 1.5, 40)
    moved = eg.ray_compensate(raised, cam.centre_local())
    assert moved[:, 2] == pytest.approx(raised[:, 2])
    assert cam.project_local(moved) == pytest.approx(cam.project_local(base), abs=1e-9)
    # Uncompensated, the same points drift by a visible amount at this height.
    drift = np.linalg.norm(cam.project_local(raised) - cam.project_local(base), axis=1)
    assert drift.max() > 1.0


# --------------------------------------------------------------------------------------------
# Masks and the ID pass
# --------------------------------------------------------------------------------------------


def test_mask_helpers() -> None:
    rng = np.random.default_rng(4)
    mask = rng.random((37, 29)) > 0.6
    packed = eg.pack_mask(mask)
    assert packed.shape == (37, 4)
    assert (eg.unpack_mask(packed, 29) == mask).all()
    boxes = eg.mask_to_boxes(mask)
    rebuilt = np.zeros_like(mask)
    for x0, y0, x1, y1 in boxes:
        assert not rebuilt[y0 : y1 + 1, x0 : x1 + 1].any(), "boxes must not overlap"
        rebuilt[y0 : y1 + 1, x0 : x1 + 1] = True
    assert (rebuilt == mask).all()

    blob = np.zeros((20, 30), dtype=bool)
    blob[4:9, 10:21] = True
    assert eg.mask_bbox(blob) == (10, 4, 20, 8)
    assert eg.mask_bbox(np.zeros((3, 3), dtype=bool)) is None
    cx, cy, count = eg.mask_moments(blob)
    assert (cx, cy, count) == (15.0, 6.0, 55)
    grown = eg.dilate(blob, 2)
    assert eg.mask_bbox(grown) == (8, 2, 22, 10)
    assert (eg.erode(grown, 2) == blob).all()

    quarter = np.zeros((8, 10), dtype=bool)
    quarter[0:2, 0:2] = True  # 4 of 16 pixels in block (0, 0): below half
    quarter[4:8, 4:6] = True  # 8 of 16 in block (1, 1): exactly half counts
    quarter[0:4, 8:10] = True  # the ragged last column block: 8 of 16
    down = eg.downsample_majority(quarter, 4)
    assert down.shape == (2, 3)
    assert down.tolist() == [[False, False, True], [False, True, False]]


def test_idpass_frame_stats() -> None:
    height, width = 23, 37
    img = np.zeros((height, width), dtype=np.int32)
    img[2:6, 3:11] = 1
    img[10:21, 30:37] = 5
    img[0, 0] = 9  # a label nobody asked about
    stats = eg.idpass_frame_stats(img, [5, 1, 7, 300])
    assert stats["count"].tolist() == [77, 32, 0, 0]
    assert stats["centroid"][0] == pytest.approx([33.0, 15.0])
    assert stats["centroid"][1] == pytest.approx([6.5, 3.5])
    assert np.isnan(stats["centroid"][2]).all() and np.isnan(stats["centroid"][3]).all()
    assert stats["bbox"].tolist() == [[30, 10, 36, 20], [3, 2, 10, 5], [-1] * 4, [-1] * 4]
    hq, wq = -(-height // 4), -(-width // 4)
    assert stats["mask_q"].shape == (4, hq, -(-wq // 8))
    for i, label in enumerate([5, 1]):
        got = eg.unpack_mask(stats["mask_q"][i], wq)
        assert (got == eg.downsample_majority(img == label, 4)).all()
    assert not stats["mask_q"][2:].any()


def _idpass_stats_full_frame(img: np.ndarray, passes: list[int], factor: int = 4) -> dict:
    """The original per-pass full-frame implementation, kept as the exactness reference."""
    img = img.astype(np.int64)
    h, w = img.shape
    hq, wq = -(-h // factor), -(-w // factor)
    count = np.zeros(len(passes), dtype=np.int64)
    centroid = np.full((len(passes), 2), np.nan)
    bbox = np.full((len(passes), 4), -1, dtype=np.int32)
    mask_q = np.zeros((len(passes), hq, -(-wq // 8)), dtype=np.uint8)
    cols = np.tile(np.arange(w, dtype=np.float64), h)
    rows = np.repeat(np.arange(h, dtype=np.float64), w)
    for i, p in enumerate(passes):
        mask = img == p
        c = int(mask.sum())
        count[i] = c
        if c == 0:
            continue
        flat = mask.ravel()
        centroid[i] = (cols[flat].sum() / c, rows[flat].sum() / c)
        bbox[i] = eg.mask_bbox(mask)
        mask_q[i] = eg.pack_mask(eg.downsample_majority(mask, factor))
    return {"count": count, "centroid": centroid, "bbox": bbox, "mask_q": mask_q}


@pytest.mark.parametrize("shape", [(64, 64), (61, 47), (5, 3), (128, 97)])
def test_idpass_frame_stats_box_cropped_masks_match_the_full_frame(shape: tuple[int, int]) -> None:
    # The stats crop every pass to its (block-aligned) bounding box; nothing may change,
    # including blocks cut by the frame edge and labels scattered across the whole frame.
    rng = np.random.default_rng(sum(shape))
    h, w = shape
    img = np.zeros(shape, dtype=np.int32)
    for label in range(1, 12):
        y, x = rng.integers(0, h), rng.integers(0, w)
        img[y : y + rng.integers(1, 20), x : x + rng.integers(1, 20)] = label
    img[rng.random(shape) < 0.01] = 3
    img[-1, :] = 7
    img[:, -1] = 8
    passes = list(range(1, 12)) + [40, 0]
    got = eg.idpass_frame_stats(img, passes)
    ref = _idpass_stats_full_frame(img, passes)
    assert got["count"].tolist() == ref["count"].tolist()
    assert np.allclose(got["centroid"], ref["centroid"], equal_nan=True, rtol=0, atol=1e-9)
    assert got["bbox"].tolist() == ref["bbox"].tolist()
    assert np.array_equal(got["mask_q"], ref["mask_q"])


def test_trace_and_moments_are_translation_exact_inside_a_large_frame() -> None:
    # Tracing and moments work on the mask's bounding box; a mark embedded anywhere in a large
    # frame must give the small mask's rings and moments shifted by the offset, exactly.
    small = np.zeros((9, 12), dtype=bool)
    small[1:4, 2:9] = True
    small[5:8, 0:3] = True
    small[6, 1] = False  # a hole
    small[2, 11] = True  # an isolated pixel on the edge
    rings_small = eg.trace_mask_rings(small)
    cx, cy, n = eg.mask_moments(small)
    for oy, ox, size in ((0, 0, (9, 12)), (300, 211, (512, 512)), (503, 500, (512, 512))):
        big = np.zeros(size, dtype=bool)
        big[oy : oy + 9, ox : ox + 12] = small
        rings_big = eg.trace_mask_rings(big)
        assert len(rings_big) == len(rings_small)
        for a, b in zip(rings_small, rings_big):
            assert np.array_equal(a + np.array([ox, oy]), b)
        bx, by, bn = eg.mask_moments(big)
        assert (bn, bx, by) == (n, cx + ox, cy + oy)
    assert eg.trace_mask_rings(np.zeros((4, 4), dtype=bool)) == []
    assert math.isnan(eg.mask_moments(np.zeros((4, 4), dtype=bool))[0])


def test_frame_signature_detects_any_rebuild_input_change() -> None:
    item = {"f": 3, "cx": 10.5, "cy": 4.0, "bbox": [1, 2, 3, 4], "polygon": [[0, 0], [1, 0]]}
    rows = [b"\x01\x02", ("t9", True, b"\x00")]
    base = eg.frame_signature(item, rows, extra=(0, None))
    # The frame number and key order are not inputs.
    reordered = {"polygon": [[0, 0], [1, 0]], "bbox": [1, 2, 3, 4], "cy": 4.0, "cx": 10.5, "f": 7}
    assert eg.frame_signature(reordered, list(rows), extra=(0, None)) == base
    assert eg.frame_signature({**item, "cx": 10.6}, rows, extra=(0, None)) != base
    assert eg.frame_signature(item, [b"\x01\x03", rows[1]], extra=(0, None)) != base
    assert eg.frame_signature(item, [rows[0], ("t9", False, b"\x00")], extra=(0, None)) != base
    assert eg.frame_signature(item, rows, extra=(1, None)) != base
    assert eg.frame_signature(item, [None, rows[1]], extra=(0, None)) != base
    # Byte strings are length-prefixed, so concatenation boundaries cannot collide.
    assert eg.frame_signature(item, [b"\x01", b"\x02"]) != eg.frame_signature(item, [b"\x01\x02"])


def test_render_stdout_phases_splits_a_blender_frame() -> None:
    text = "\n".join(
        [
            "Fra:4 Mem:174.35M (Peak 174.35M) | Time:00:00.00 | Mem:146.10M | Scene, ViewLayer "
            "| Synchronizing object | ground_board",
            "Fra:4 Mem:174.12M (Peak 175.31M) | Time:00:00.21 | Mem:146.10M | Scene, ViewLayer "
            "| Updating Scene BVH | Building BVH 0%",
            "Fra:4 Mem:174.35M (Peak 175.31M) | Time:00:00.30 | Mem:146.10M | Scene, ViewLayer "
            "| Sample 0/16",
            "Fra:4 Mem:174.35M (Peak 174.35M) | Time:00:00.42 | Remaining:00:01.78 | Mem:146.10M "
            "| Scene, ViewLayer | Sample 1/16",
            "Fra:4 Mem:183.35M (Peak 196.36M) | Time:00:02.23 | Mem:146.10M | Scene, ViewLayer "
            "| Finished",
            "Fra:4 Mem:183.37M (Peak 196.36M) | Time:00:02.25 | Compositing | Operation 2-45",
            "Saved: '/tmp/x/_frames/0003.png'",
            "Time: 00:02.40 (Saving: 00:00.05)",
            "",
        ]
    )
    phases = eg.render_stdout_phases(text)
    assert phases["lines"] == 6
    assert phases["sync_s"] == pytest.approx(0.30)
    assert phases["path_trace_s"] == pytest.approx(1.93)
    assert phases["composite_s"] == pytest.approx(0.12)
    assert phases["save_s"] == pytest.approx(0.05)
    assert phases["total_s"] == pytest.approx(2.40)
    hours = eg.render_stdout_phases("Fra:1 M | Time:01:00:02.50 | Sample 1/4\nTime: 01:00:03.00")
    assert hours["sync_s"] == pytest.approx(3602.5) and hours["total_s"] == pytest.approx(3602.5)
    empty = eg.render_stdout_phases("nothing to see")
    assert empty["lines"] == 0 and empty["path_trace_s"] is None and empty["total_s"] is None


def test_stack_bases_follows_paint_order() -> None:
    def packed(box: tuple[int, int, int, int]) -> np.ndarray:
        mask = np.zeros((16, 16), dtype=bool)
        x0, y0, x1, y1 = box
        mask[y0:y1, x0:x1] = True
        return eg.pack_mask(mask)

    order = ["ground_decal", "puck", "label", "far"]
    unions = {
        "ground_decal": packed((0, 0, 16, 16)),
        "puck": packed((4, 4, 8, 8)),
        "label": packed((5, 5, 7, 7)),
        "far": packed((12, 0, 16, 2)),
    }
    depth = {"ground_decal": 0.0, "puck": 0.3, "label": 0.0, "far": 0.2}
    bases = eg.stack_bases(order, unions, dict.fromkeys(order, 0.0), depth, epsilon=0.001)
    assert bases["ground_decal"] == pytest.approx(0.001)
    assert bases["puck"] == pytest.approx(0.001 + 0.002)
    assert bases["label"] == pytest.approx(0.003 + 0.3 + 0.003)
    # "far" overlaps only the ground decal, so it rests on the decal, not on the puck.
    assert bases["far"] == pytest.approx(0.001 + 0.004)


def test_stack_bases_lifts_a_mark_painted_into_a_pocket_of_its_target() -> None:
    """G-8/00003: the red star is a hole in the purple block's mask; it hid under the block."""
    size = 64
    block = np.zeros((size, size), dtype=bool)
    block[10:50, 10:50] = True
    star = np.zeros_like(block)
    star[22:36, 25:33] = True
    star[27:31, 20:38] = True
    block &= ~star  # disjoint masks, as recovered
    walls = np.zeros_like(block)
    walls[4:60, 4:60] = True
    walls[8:56, 8:56] = False
    walls[30:32, 8:40] = True  # a maze: the agent below sits in a corridor, not a pocket
    agent = np.zeros_like(block)
    agent[51:54, 20:26] = True
    ring = np.zeros_like(block)
    ring[20:40, 51:53] = True  # a stroke just beside the block, on the floor
    order = ["block", "star", "walls", "agent", "ring"]
    unions = {
        "block": eg.pack_mask(block),
        "star": eg.pack_mask(star),
        "walls": eg.pack_mask(walls),
        "agent": eg.pack_mask(agent),
        "ring": eg.pack_mask(ring),
    }
    depth = {"block": 0.36, "star": 0.0, "walls": 0.5, "agent": 0.2, "ring": 0.0}
    bases = eg.stack_bases(order, unions, dict.fromkeys(order, 0.0), depth, epsilon=0.001)
    assert bases["star"] == pytest.approx(0.001 + 0.36 + 0.002)
    assert bases["agent"] == pytest.approx(0.004)  # on the floor, never on the walls' top
    assert bases["ring"] == pytest.approx(0.005)  # beside the block is not in a pocket of it
    # G-15: a start tile exactly filling a grid cell is ringed by the lines, but a grid holds no
    # pockets; only the filled shapes listed as pocket parents do.
    grid = np.zeros_like(block)
    grid[::16, :] = True
    grid[:, ::16] = True
    grid = (
        grid | np.roll(grid, 1, 0) | np.roll(grid, 1, 1) | np.roll(grid, 2, 0) | np.roll(grid, 2, 1)
    )
    grid = grid | np.roll(grid, 1, 0) | np.roll(grid, 1, 1)
    tile = np.zeros_like(block)
    tile[20:32, 20:32] = True
    grid &= ~tile
    order2 = ["grid", "tile"]
    unions2 = {"grid": eg.pack_mask(grid), "tile": eg.pack_mask(tile)}
    depth2 = {"grid": 0.3, "tile": 0.02}
    free = eg.stack_bases(order2, unions2, dict.fromkeys(order2, 0.0), depth2, epsilon=0.001)
    assert free["tile"] > 0.3  # without shape information every ringing layer holds pockets
    held = eg.stack_bases(
        order2, unions2, dict.fromkeys(order2, 0.0), depth2, epsilon=0.001, pocket_parents=[]
    )
    assert held["tile"] == pytest.approx(0.002)
    assert "grid" not in eg.POCKET_PARENT_SHAPES and "square" in eg.POCKET_PARENT_SHAPES


# --------------------------------------------------------------------------------------------
# Turned solids
# --------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "kind,radius,depth",
    [("puck", 0.5, 0.22), ("coin", 0.4, 0.05), ("peg", 0.2, 1.1), ("puck", 0.05, 0.4)],
)
def test_turned_solids_are_closed_and_stay_inside_the_footprint(
    kind: str, radius: float, depth: float
) -> None:
    profile = eg.turned_profile(kind, radius, depth)
    assert profile[0, 0] == 0.0 and profile[-1, 0] == 0.0
    assert profile[:, 0].max() == pytest.approx(radius)
    assert profile[:, 1].min() >= -1e-12 and profile[:, 1].max() <= depth + 1e-12
    verts, faces = eg.lathe_geometry(profile, 48)
    radial = np.hypot(verts[:, 0], verts[:, 1])
    assert radial.max() == pytest.approx(radius, rel=1e-9)
    edges: Counter = Counter()
    volume = 0.0
    for face in faces:
        assert len(set(face)) == len(face)
        for i, j in zip(face, face[1:] + face[:1]):
            edges[(min(i, j), max(i, j))] += 1
        for i in range(1, len(face) - 1):
            volume += np.dot(verts[face[0]], np.cross(verts[face[i]], verts[face[i + 1]])) / 6.0
    assert set(edges.values()) == {2}, "watertight: every edge borders exactly two faces"
    cylinder = math.pi * radius**2 * depth
    assert 0.5 * cylinder < volume <= cylinder, "outward-facing and no bigger than its cylinder"


def test_turned_profile_rejects_bad_input() -> None:
    with pytest.raises(ValueError):
        eg.turned_profile("vase", 1.0, 1.0)
    with pytest.raises(ValueError):
        eg.turned_profile("puck", 0.0, 1.0)
    capped, faces = eg.lathe_geometry([[0.5, 0.0], [0.5, 1.0]], 12)  # an open-ended tube
    assert len(capped) == 24 and len(faces) == 12 + 2


# --------------------------------------------------------------------------------------------
# Plan refusal and diagnostics
# --------------------------------------------------------------------------------------------


def test_plan_refusal() -> None:
    ready = {"schema": "bench500-plan/v1", "status": "ready"}
    assert eg.plan_refusal(ready) is None
    for status in ("needs_plugin", "blocked", "draft", None):
        plan = dict(ready, status=status)
        refusal = eg.plan_refusal(plan)
        assert refusal is not None and refusal["plan_status"] == status
        assert refusal["reason"]
    assert "plugin" in eg.plan_refusal(dict(ready, status="needs_plugin"))["reason"]
    blocked_file = {"schema": "bench500-blocked/v1", "status": "ready"}
    assert "schema" in eg.plan_refusal(blocked_file)["reason"]
    assert eg.plan_refusal(["not", "a", "plan"])["reason"] == "plan is not a JSON object"


def test_low_contrast_layers() -> None:
    layers = [
        ("s0", "decal_print", (195, 199, 195)),
        ("t0", "ball", (237, 188, 0)),
        ("t1", "tile", None),
    ]
    flagged = eg.low_contrast_layers((192, 192, 192), layers)
    assert [item["layer"] for item in flagged] == ["s0"]
    assert flagged[0]["distance"] == pytest.approx(math.sqrt(9 + 49 + 9), abs=0.01)
    assert eg.low_contrast_layers(None, layers) == []


def test_colour_and_seed_helpers() -> None:
    assert eg.srgb_to_linear((0, 255, 255)) == pytest.approx((0.0, 1.0, 1.0))
    assert eg.srgb_to_linear((10, 10, 10))[0] == pytest.approx(10 / 255 / 12.92)
    assert eg.seed_from("O-27", "00000", "k") == eg.seed_from("O-27", "00000", "k")
    assert eg.seed_from("O-27", "00000", "k") != eg.seed_from("O-27", "00001", "k")


# --------------------------------------------------------------------------------------------
# Static checks on the Blender-side modules (no bpy import)
# --------------------------------------------------------------------------------------------


def _doc_vocabulary() -> list[str]:
    doc = (REPO / "docs" / "bench500-blender-interfaces.md").read_text()
    section = doc.split("### Archetype vocabulary", 1)[1].split("`colour_rule`", 1)[0]
    return re.findall(r"^\| `([a-z_]+)` \|", section, flags=re.M)


def test_archetype_vocabulary_matches_the_engine_registry() -> None:
    vocab = _doc_vocabulary()
    assert len(vocab) == 20
    tree = ast.parse((REPO / "scripts" / "bench500" / "archetypes.py").read_text())
    registered: set[str] = set()
    names_tuple: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            for stmt in node.body:
                if (
                    isinstance(stmt, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == "name" for t in stmt.targets)
                    and isinstance(stmt.value, ast.Constant)
                ):
                    registered.add(stmt.value.value)
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "ARCHETYPE_NAMES" for t in node.targets
        ):
            names_tuple = [elt.value for elt in node.value.elts]
    assert set(vocab) == set(names_tuple)
    assert set(vocab) <= registered, f"no builder class for {set(vocab) - registered}"


def test_engine_fixture_binds_every_archetype_in_both_views(tmp_path: Path) -> None:
    pytest.importorskip("cv2")
    import make_engine_fixture as fx

    state, masks, _ = fx.build_state(64, 64, 3, 10.0)
    plans = fx.build_plans(state, tmp_path / "state.json")
    assert len(plans) == 5
    bound = {b["archetype"] for plan in plans for b in plan["bindings"]}
    assert bound == set(_doc_vocabulary())
    assert {plan["view"] for plan in plans} == set(VIEWS)
    assert all(eg.plan_refusal(plan) is None for plan in plans)
    assert any(plan["camera"]["azimuth_deg"] for plan in plans)
    assert any("tint_linear" in b for plan in plans for b in plan["bindings"])
    n_layers = len(state["static_layers"]) + len(state["tracks"])
    for plan in plans:
        assert sorted(b["pass_index"] for b in plan["bindings"]) == list(range(1, n_layers + 1))
    assert set(masks) >= {s.get("mask_key") or s["id"] for s in state["static_layers"]}


def test_texture_anchor_carries_translation_but_not_growth() -> None:
    ref = [10, 20, 30, 40]
    assert eg.texture_anchor_px(ref, [15, 23, 35, 43]) == (5.0, 3.0)  # pure translation
    assert eg.texture_anchor_px(ref, [10, 5, 30, 40]) == (0.0, 0.0)  # a level rising: top edge only
    assert eg.texture_anchor_px(ref, [8, 18, 32, 42]) == (0.0, 0.0)  # symmetric growth
    assert eg.texture_anchor_px(ref, [14, 20, 36, 40]) == (4.0, 0.0)  # travels right while growing
    assert eg.texture_anchor_px(ref, [4, 20, 29, 40]) == (-1.0, 0.0)  # travels left, stretching


def test_upper_hemisphere_gains_neutralise_the_sky_not_the_floor() -> None:
    """A white sky over a red floor lights a top-down ground white: gains stay (1, 1, 1)."""
    h, w = 64, 128
    env = np.ones((h, w, 3))
    env[: h // 2] = (1.0, 0.1, 0.1)  # rows 0.. are the nadir in Blender's bottom-up order
    gains = eg.upper_hemisphere_gains(env)
    assert gains == pytest.approx((1.0, 1.0, 1.0), abs=0.02)
    amber = np.ones((h, w, 3))
    amber[h // 2 :] = (1.29, 1.11, 0.60)  # circus_arena's measured upper light
    g = np.array(eg.upper_hemisphere_gains(amber))
    lit = np.array([1.29, 1.11, 0.60]) * g
    assert lit.max() / lit.min() == pytest.approx(1.0, abs=0.02)
    assert g.mean() == pytest.approx(1.0)
    mono = np.ones((h, w, 3))
    mono[h // 2 :] = (1.0, 0.02, 0.02)  # a red-only sky is not "corrected" past the cap ...
    g = np.array(eg.upper_hemisphere_gains(mono))
    assert g.max() / g.min() == pytest.approx(eg.WHITE_BALANCE_MAX_RATIO, abs=1e-6)
    assert g[1] == pytest.approx(g[2]) and g[0] < g[1]  # ... and only along its own direction


def test_upper_hemisphere_gains_fully_neutralise_a_tungsten_lounge() -> None:
    """lythwood_lounge (ratio 3.57): the old 2.5 clip left a red cast that yellowed pastels."""
    h, w = 64, 128
    light = np.array([1.0 / 0.502, 1.0 / 0.706, 1.0 / 1.792])  # measured upper-hemisphere mean
    env = np.ones((h, w, 3))
    env[h // 2 :] = light
    lit = light * np.array(eg.upper_hemisphere_gains(env))
    assert lit.max() / lit.min() == pytest.approx(1.0, abs=0.02)
    # a pastel mint lit by it keeps its hue (the clip turned (174, 208, 174) 45 deg yellow)
    mint = np.array([174.0, 208.0, 174.0]) / 255.0
    shown = mint * lit / lit.mean()
    hue = colorsys.rgb_to_hsv(*np.clip(shown, 0, 1))[0] * 360.0
    assert abs(hue - 120.0) < 3.0


@pytest.mark.parametrize("view", VIEWS)
@pytest.mark.parametrize("tilt", [0.0, 9.0])
def test_coverage_leaves_a_centred_margin_and_the_exported_homography_stays_exact(
    view: str, tilt: float
) -> None:
    """camera.coverage 0.82: the play area spans 82 % of each side; gates read render.json."""
    width, height = 640, 480
    mapping = eg.PlaneMapping(width, height, view)
    cam = eg.fit_camera(mapping, 105.0, tilt, azimuth_deg=5.0, coverage=0.82)
    px = cam.project_local(_corners_edge(mapping))
    inset_x, inset_y = 0.09 * width, 0.09 * height
    assert (px[:, 0] >= -0.5 + inset_x - 1e-6).all() and (
        px[:, 0] <= width - 0.5 - inset_x + 1e-6
    ).all()
    assert (px[:, 1] >= -0.5 + inset_y - 1e-6).all() and (
        px[:, 1] <= height - 0.5 - inset_y + 1e-6
    ).all()
    if tilt == 0.0:
        assert px[:, 0].min() == pytest.approx(-0.5 + inset_x, abs=1e-6)
        assert px[:, 1].max() == pytest.approx(height - 0.5 - inset_y, abs=1e-6)
    record = cam.to_dict(mapping)
    assert record["coverage"] == 0.82
    hom = np.asarray(record["state_uv_to_pixel_homography"])
    u, v = np.array([10.0, 320.0, 600.0]), np.array([20.0, 240.0, 470.0])
    a, b = mapping.uv_to_plane(u, v)
    direct = cam.project_local(np.stack([a, b, np.zeros_like(a)], axis=1))
    mapped = hom @ np.stack([u, v, np.ones_like(u)])
    assert (mapped[:2] / mapped[2]).T == pytest.approx(direct, abs=1e-6)
    assert eg.fit_camera(mapping, 105.0, tilt, azimuth_deg=5.0).coverage == 1.0


def test_bold_mask_and_grow_box() -> None:
    mask = np.zeros((9, 9), bool)
    mask[4, 2:7] = True  # a 1 px stroke
    bold = eg.bold_mask(mask)
    assert bold[3:6, 2:7].all() and bold[4, 1] and bold[4, 7] and not bold[3, 1]
    ys, xs = np.nonzero(bold)
    assert (xs.mean(), ys.mean()) == pytest.approx((4.0, 4.0))  # centre line unchanged
    assert eg.grow_box((2, 4, 6, 4), 1, mask.shape) == (1, 3, 7, 5)
    assert eg.grow_box((0, 0, 8, 8), 1, mask.shape) == (0, 0, 8, 8)
    assert eg.grow_box(None, 1, mask.shape) is None


# --------------------------------------------------------------------------------------------
# Disc acceptance and the plain-surface guard
# --------------------------------------------------------------------------------------------


def _traced(mask: np.ndarray) -> tuple[list[np.ndarray], list[bool], tuple[float, float], float]:
    rings = eg.trace_mask_rings(mask)
    flags = [eg.ring_signed_area(r) < 0 for r in rings]
    ys, xs = np.nonzero(mask)
    return rings, flags, (float(xs.mean()) + 0.5, float(ys.mean()) + 0.5), float(mask.sum())


def test_disc_circularity_accepts_a_traced_shaded_sphere_and_rejects_non_discs() -> None:
    """O-27/00001: a 57 px ball with a highlight hole, 1 px specks and a 3 px spur read 0.77.

    The max-radius ratio refused ``ball`` (< 0.8), so each ball became a 1.1-unit-tall cylinder
    whose sun shadow drew a black capsule on it in d2.
    """
    yy, xx = np.mgrid[0:120, 0:120]
    disc = (xx - 60) ** 2 + (yy - 60) ** 2 <= 28**2
    ball = disc & ~((abs(xx - 52) <= 5) & (abs(yy - 50) <= 5))  # the highlight track's hole
    ball[60, 60 + 28 : 60 + 32] = True  # a 3 px antialias spur
    for x, y in ((20, 100), (100, 20), (18, 60), (60, 97)):
        ball[y, x] = True  # isolated 1 px specks
    rings, flags, centre, area = _traced(ball)
    pts = np.vstack([r for r, h in zip(rings, flags) if not h])
    old = area / (math.pi * np.hypot(pts[:, 0] - centre[0], pts[:, 1] - centre[1]).max() ** 2)
    assert old < 0.8  # the production refusal
    assert eg.disc_circularity(rings, flags, centre, area) > 0.9
    assert eg.disc_circularity(*_traced(disc)) == pytest.approx(1.0, abs=0.05)  # staircase
    square = (abs(xx - 60) <= 30) & (abs(yy - 60) <= 30)
    assert eg.disc_circularity(*_traced(square)) == pytest.approx(0.67, abs=0.03)
    annulus = disc & ((xx - 60) ** 2 + (yy - 60) ** 2 >= 18**2)  # the hole is not filled
    assert eg.disc_circularity(*_traced(annulus)) < 0.8
    ellipse = ((xx - 60) / 40.0) ** 2 + ((yy - 60) / 24.0) ** 2 <= 1.0
    assert eg.disc_circularity(*_traced(ellipse)) < 0.8
    two = ((xx - 30) ** 2 + (yy - 60) ** 2 <= 15**2) | ((xx - 90) ** 2 + (yy - 60) ** 2 <= 15**2)
    assert eg.disc_circularity(*_traced(two)) < 0.5  # two bodies keep the plain ratio
    assert eg.disc_circularity([], [], (0.0, 0.0), 0.0) == 0.0


def test_engine_guard_builds_a_patterned_answer_surface_flat() -> None:
    sys.path.insert(0, str(REPO / "scripts" / "bench500"))
    import compile_plans as cp  # noqa: E402

    assert eg.PLAIN_SURFACE_EXCLUDED_HAZARDS == cp.PLAIN_SURFACE_EXCLUDED_HAZARDS
    index = {
        "pbr": [
            {"name": "CorrugatedSteel005", "ground_hazards": ["stripes"]},
            {"name": "Snow011", "ground_hazards": ["fine_noise"]},
            {"name": "Plastic010", "ground_hazards": ["flat"]},
            {"name": "Metal007", "ground_hazards": ["mirror"]},
        ]
    }
    ball = {"pbr": "CorrugatedSteel005", "answer_bearing": True, "colour_rule": "keep_hue"}
    assert eg.unplain_surface(ball, index) == ["stripes"]
    assert eg.unplain_surface({**ball, "pbr": "Snow011", "colour_rule": "keep_exact"}, index) == [
        "fine_noise"
    ]
    assert eg.unplain_surface({**ball, "pbr": "Plastic010"}, index) == []
    assert eg.unplain_surface({**ball, "pbr": "Metal007"}, index) == []
    assert eg.unplain_surface({**ball, "answer_bearing": False}, index) == []
    assert eg.unplain_surface({**ball, "colour_rule": "free"}, index) == []
    assert eg.unplain_surface({**ball, "pbr": None}, index) == []
    assert eg.unplain_surface(ball, {}) == []
