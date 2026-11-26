"""O-55 adapter: orbit timing and direction, generator projection, hidden-block flag."""

from __future__ import annotations

import math

import numpy as np
import pytest

from think_gen.blender_train import adapters
from think_gen.blender_train.adapters import o55
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import entity_polygons
from think_gen.blender_train.verify import ClipCheck, check_o55

PROMPT = (
    "A 6-block sculpture sits fixed on a table. The camera is tilted at a fixed elevation and "
    "makes a 180-degree horizontal rotation around the sculpture. Create a smooth video "
    "showing the camera's horizontal rotation around the sculpture, and try to maintain the "
    "tilted viewing angle throughout."
)
CELLS = [[1, 0, 0], [1, 1, 0], [1, 2, 0], [0, 0, 0], [0, 0, 1], [0, 0, 2]]  # clip 00000051


def params(a0: float = 150, elevation: float = 22, cells: list | None = None) -> dict:
    cells = cells or CELLS
    col = [0.6, 0.7, 0.55]
    return {
        "num_voxels": len(cells),
        "rotation_angle": 180,
        "initial_view": {"elevation": elevation, "azimuth": a0},
        "final_view": {"elevation": elevation, "azimuth": (a0 + 180) % 360},
        "voxel_color": col,
        "objects": [
            {"symbol": f"voxel_{i}", "index": i, "position_3d": c, "color": col}
            for i, c in enumerate(cells)
        ],
    }


def clip(p: dict) -> SourceClip:
    return SourceClip("O-55", "00000051", "O-55_x/t/x_00000051/ground_truth.mp4", PROMPT, p)


def test_timing_and_direction_from_parameters() -> None:
    up = adapters.build(clip(params(150)))
    assert up.frames == 21 and up.fps == 16.0
    az = up.scene["azimuth"]
    assert az[:4] == [150] * 4 and az[17:] == [330] * 4
    assert az[10] == pytest.approx(150 + 180 * 7 / 14)
    # The generator interpolates the raw numbers: from 200 it turns down to 20.
    down = adapters.build(clip(params(200)))
    assert down.scene["azimuth"][-1] == 20 and down.answer["turn"] == -180


def test_true_elevation_undoes_the_z_squash() -> None:
    e = o55.true_elevation(22)
    assert math.tan(math.radians(e)) * 0.75 == pytest.approx(math.tan(math.radians(22)))
    assert 25 < o55.true_elevation(20) < o55.true_elevation(40) < 49


def test_block_tracks_follow_the_projection() -> None:
    rec = adapters.build(clip(params()))
    assert [e.id for e in rec.entities] == [f"block_{i}" for i in range(6)]
    b = rec.entity("block_0")
    # Held frames are identical, turning frames differ.
    assert b.state(0) == b.state(3) and b.state(17) == b.state(20)
    assert b.state(5)["points"] != b.state(6)["points"]
    # The per-state outline is what the rasteriser draws.
    ((_, pts),) = entity_polygons(b, b.state(10))
    corners = o55.project_source(np.array(CELLS), rec.scene["azimuth"][10], 22)[0]
    assert max(p[0] for p in pts) == pytest.approx(corners[:, 0].max(), abs=0.05)


def test_hidden_block_is_flagged() -> None:
    # Seen from +x at 30 deg, block (0,0,0) sits behind the column (1,0,0)/(1,0,1): its front
    # face is covered by (1,0,0), its top by (1,0,1), its sides are edge-on.
    cells = np.array([[0, 0, 0], [1, 0, 0], [1, 0, 1]])
    px = o55.visible_px(cells, 0.0, 30.0)
    assert px[0] < o55.HIDDEN_PX and min(px[1:]) > 10 * o55.HIDDEN_PX
    rec = adapters.build(clip(params(150)))
    assert set(rec.flags) <= {"block_hidden_at_start", "block_hidden_at_end"}


def test_refuses_a_turn_that_is_not_180() -> None:
    p = params()
    p["final_view"]["azimuth"] = 300
    with pytest.raises(ValueError):
        adapters.build(clip(p))


def _camera(az: float, el: float, target: list[float], dist: float = 12.5) -> list[list[float]]:
    """World matrix of a camera at az/el looking at target (Blender track -Z, up Y)."""
    a, e = math.radians(az), math.radians(el)
    off = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
    z = off  # camera +Z points away from the target
    x = np.cross([0, 0, 1], z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, y, z, np.asarray(target) + dist * off
    return m.tolist()


def test_camera_orbit_check_and_its_controls() -> None:
    rec = adapters.build(clip(params())).to_dict()
    target = [0.0, 0.0, 1.5]
    kf = [0, 3, 10, 17, 20]
    te = rec["scene"]["true_elevation"]

    def manifest(az_of) -> dict:
        return {
            "key_frames": kf,
            "audit": {"camera_target": target},
            "camera_key_frames": {str(f): _camera(az_of(f), te, target) for f in kf},
        }

    az = rec["scene"]["azimuth"]
    ok = ClipCheck("c", False)
    check_o55(manifest(lambda f: az[f]), rec, ok)
    assert ok.checks["camera_orbit"]
    # Controls: the opposite turn direction, and a camera that never moves, must fail.
    for wrong in (lambda f: 2 * az[0] - az[f], lambda f: az[0]):
        r = ClipCheck("c", False)
        check_o55(manifest(wrong), rec, r)
        assert not r.checks["camera_orbit"]


def test_translucent_entities_are_measured_on_their_whole_outline() -> None:
    """G1 opt-in: a block drawn first and nearly covered by a later one is scored on its full
    outline (the generator's faces are see-through), not on the sliver the draw order leaves,
    which lies on the dark edge stroke."""
    from think_gen.blender_train.gate_g1 import compare_frame
    from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track

    def rec(translucent: bool) -> TaskRecord:
        attrs = {"translucent": True} if translucent else {}
        ents = [
            Entity("back", "b", "task", Geom("rect", {"w": 200, "h": 200}), (150, 180, 140),
                   constant_track(1, x=500, y=500), attrs=attrs),
            Entity("front", "b", "task", Geom("rect", {"w": 200, "h": 192}), (150, 180, 140),
                   constant_track(1, x=500, y=504), attrs=attrs),
        ]  # fmt: skip
        return TaskRecord("O-55", "1", "v", 1, 16.0, "p", ents, {}, background=(251, 253, 250))

    src = np.full((1024, 1024, 3), 251, np.uint8)
    src[400:600, 400:600] = (150, 180, 140)
    src[400:408, 400:600] = (50, 70, 40)  # the dark top edge stroke, where the sliver is
    opaque, _ = compare_frame(rec(False), 0, src)
    seen, _ = compare_frame(rec(True), 0, src)
    assert opaque["back"] < 0.3 < 0.9 < seen["back"]
    assert o55.build(clip(params())).entities[0].attrs["translucent"] is True
