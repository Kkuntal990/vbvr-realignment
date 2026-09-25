"""Blender-free tests for the real-v2 procedural objects.

Covers ``scripts/bench500/real_object_shapes.py`` (the catalogue, kit resolution, the sRGB fix,
lathe profiles, feature layouts and the SPEC section 4.3 carrier rules -- every layout must
stay inside its footprint) and static checks on ``real_objects.py`` / ``real_objects_base.py``
/ ``archetypes.py`` that need no ``bpy``: every PILOT object key has a builder registered under
``proc:<key>``, the v1 vocabulary is untouched, no ``bpy.ops`` is used (context-free in ``-b``),
every emitted part is pass-tagged, and the finger holes really are booleans that get baked.
"""

from __future__ import annotations

import ast
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts" / "bench500"))

import real_object_shapes as shapes  # noqa: E402

PILOT = json.loads((REPO / "docs" / "real-v2" / "PILOT.json").read_text())
REAL_OBJECTS = REPO / "scripts" / "bench500" / "real_objects.py"
REAL_BASE = REPO / "scripts" / "bench500" / "real_objects_base.py"
ARCHETYPES = REPO / "scripts" / "bench500" / "archetypes.py"
SMOKE = REPO / "scripts" / "bench500" / "smoke" / "real_objects_smoke.py"


def _class_keys(path: Path) -> dict[str, str]:
    """``key -> class name`` for every class assigning a constant ``key`` in a module."""
    tree = ast.parse(path.read_text())
    keys: dict[str, str] = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        for stmt in node.body:
            if (
                isinstance(stmt, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == "key" for t in stmt.targets)
                and isinstance(stmt.value, ast.Constant)
                and stmt.value.value
            ):
                keys[stmt.value.value] = node.name
    return keys


# --------------------------------------------------------------------------------------------
# Catalogue and kits against PILOT.json
# --------------------------------------------------------------------------------------------


def test_every_pilot_object_key_is_in_the_catalogue_with_its_kind() -> None:
    for kind, keys in PILOT["objects"].items():
        if kind == "structure_bindings":
            continue  # environment structures are another builder's (SPEC section 3)
        for key in keys:
            assert key in shapes.CATALOGUE, f"{key} ({kind}) has no catalogue entry"
            spec = shapes.CATALOGUE[key]
            expected = {"flat_item": ("flat_item", "mark")}.get(kind, (kind,))
            assert spec.kind in expected, f"{key}: kind {spec.kind} is not {kind}"
            assert spec.archetype == f"proc:{key}"


def test_catalogue_finishes_obey_the_spec_material_limits() -> None:
    for key, spec in shapes.CATALOGUE.items():
        assert shapes.ROUGHNESS_FLOOR <= spec.roughness <= 0.9, key
        assert spec.coat_max <= shapes.COAT_MAX, key
    ball = shapes.CATALOGUE["billiard_ball"]
    assert ball.roughness == 0.35 and ball.coat_max == 0.0  # D11
    assert ball.size_m == pytest.approx(0.05715)


def test_kit_members_required_by_pilot_all_resolve() -> None:
    for kit, classes in PILOT["kit_members_required"].items():
        assert kit in shapes.KITS
        for shape_class in classes:
            member = shapes.kit_member(kit, shape_class)
            assert member in shapes.CATALOGUE, f"{kit}/{shape_class} -> {member}"
            assert shapes.CATALOGUE[member].kind != "kit"


def test_kit_member_unions_and_misses() -> None:
    assert shapes.kit_member("cookie_kit", "polygon|triangle") == "cookie_cutout"
    assert shapes.kit_member("wooden_block_kit", "square") == "wood_block"
    assert shapes.kit_member("wooden_block_kit", "disc|square") == "wooden_disc"
    assert shapes.kit_member("cookie_kit", "line") is None
    assert shapes.kit_member("cookie_kit", "disc|line") is None
    assert shapes.kit_member("not_a_kit", "disc") is None


def test_catalogue_keys_by_kind() -> None:
    assert set(shapes.catalogue_keys("kit")) == set(PILOT["objects"]["kit"])
    assert "bowling_ball" in shapes.catalogue_keys("solid")
    assert "lego_brick" in shapes.catalogue_keys("solid")
    assert len(shapes.catalogue_keys()) == len(shapes.CATALOGUE)
    record = shapes.CATALOGUE["cookie_kit"].to_dict()
    assert record["members"]["ring"] == "cookie_ring" and record["archetype"] == "proc:cookie_kit"


# --------------------------------------------------------------------------------------------
# Colour: the sRGB fix and L*
# --------------------------------------------------------------------------------------------


def test_srgb_to_linear_is_not_a_plain_divide() -> None:
    mid = shapes.srgb_to_linear((128, 128, 128))
    assert mid[0] == pytest.approx(0.2159, abs=1e-3)  # rr.rgb would give 0.502
    assert shapes.srgb_to_linear((255, 0, 0)) == pytest.approx((1.0, 0.0, 0.0))
    assert shapes.srgb_to_linear((8, 8, 8))[0] == pytest.approx(8 / 255 / 12.92, abs=1e-6)


def test_cie_lightness_anchors() -> None:
    assert shapes.cie_lightness((255, 255, 255)) == pytest.approx(100.0, abs=0.01)
    assert shapes.cie_lightness((0, 0, 0)) == pytest.approx(0.0, abs=0.01)
    assert 3.0 < shapes.cie_lightness((12, 12, 12)) < 5.0  # the 8-ball, under the L* 25 floor
    assert 37.0 < shapes.cie_lightness((26, 104, 62)) < 42.0  # tournament-green cloth ~ L* 40


def test_mm_scale_uses_the_anchor_object() -> None:
    # A O218 mm bowling ball whose footprint is 0.436 world units: 1 mm = 0.002 world.
    assert shapes.mm_scale(0.436, 0.218) == pytest.approx(0.002)
    with pytest.raises(ValueError):
        shapes.mm_scale(0.0, 0.218)


# --------------------------------------------------------------------------------------------
# Lathe profiles: max r == radius, poles at both ends, n non-decreasing
# --------------------------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["vacuum", "pin_head", "biscuit", "wooden_disc", "puck"])
def test_profiles_stay_inside_the_footprint_and_are_well_formed(kind: str) -> None:
    for radius, depth in ((0.5, 0.2), (0.12, 0.3), (1.0, 0.05)):
        prof = shapes.profile(kind, radius, depth)
        assert prof.shape[1] == 2 and len(prof) >= 4
        assert prof[0, 0] == 0.0 and prof[-1, 0] == 0.0
        assert prof[:, 0].max() == pytest.approx(radius)
        assert prof[:, 0].min() >= 0.0
        assert prof[:, 1].min() >= -1e-9 and prof[:, 1].max() == pytest.approx(depth)
        if kind != "puck":  # the v1 puck has a machined recess in its top: n dips by design
            assert np.all(np.diff(prof[:, 1]) >= -1e-9), f"{kind}: n must not go down"


def test_vacuum_profile_has_a_bumper_band_at_the_full_radius() -> None:
    prof = shapes.vacuum_profile(1.0, 0.5)
    at_full = prof[np.isclose(prof[:, 0], 1.0)]
    assert at_full[:, 1].max() - at_full[:, 1].min() >= 0.4 * 0.5  # a band, not an edge


# --------------------------------------------------------------------------------------------
# Feature layouts: everything inside the footprint
# --------------------------------------------------------------------------------------------


@pytest.mark.parametrize("long,short", [(31.8, 15.8), (15.8, 15.8), (64.0, 8.0), (5.0, 3.0)])
def test_stud_layout_stays_inside_the_rect_and_keeps_the_pitch(long: float, short: float) -> None:
    layout = shapes.stud_layout(long, short, 8.0)
    x, y = layout.positions[:, 0], layout.positions[:, 1]
    assert (np.abs(x) + layout.radius <= long / 2 + 1e-9).all()
    assert (np.abs(y) + layout.radius <= short / 2 + 1e-9).all()
    assert len(layout.positions) == layout.count[0] * layout.count[1] <= shapes.LEGO_MAX_STUDS
    assert layout.radius == pytest.approx(0.3 * layout.pitch)
    assert layout.height == pytest.approx(1.7 / 8.0 * layout.pitch)
    assert layout.to_dict()["count"] == list(layout.count)


def test_stud_layout_2x4_brick_is_exactly_eight_studs_on_pitch() -> None:
    layout = shapes.stud_layout(31.8, 15.8, 8.0)
    assert layout.count == (4, 2)
    assert layout.pitch == pytest.approx(7.9, abs=0.05)


def test_stud_layout_caps_the_count_rather_than_overflowing() -> None:
    layout = shapes.stud_layout(400.0, 400.0, 8.0)
    assert len(layout.positions) <= shapes.LEGO_MAX_STUDS
    with pytest.raises(ValueError):
        shapes.stud_layout(0.0, 1.0, 8.0)


def test_finger_holes_cluster_thirty_degrees_off_the_view_axis() -> None:
    radius = 0.109
    holes = shapes.finger_holes(radius)
    assert len(holes) == 3
    for hole in holes:
        assert np.linalg.norm(hole.direction) == pytest.approx(1.0)
        assert hole.radius == pytest.approx(0.0125)
        assert hole.depth == pytest.approx(0.030)
        assert hole.direction[2] > 0  # the mouths face the camera side, never the base
    mean = np.mean([h.direction for h in holes], axis=0)
    mean /= np.linalg.norm(mean)
    tilt = math.degrees(math.acos(mean[2]))
    assert 20.0 <= tilt <= 40.0
    assert mean[1] > 0  # away from the camera's tilt direction (+b)
    thumb, fingers = holes[2], holes[:2]
    assert fingers[0].direction[0] < 0 < fingers[1].direction[0]
    assert thumb.direction[1] < min(f.direction[1] for f in fingers)
    assert holes[0].to_dict()["radius"] == pytest.approx(0.0125)


def test_finger_holes_scale_with_the_ball_not_the_frame() -> None:
    small = shapes.finger_holes(0.05)
    assert small[0].radius == pytest.approx(0.0125 * 0.05 / 0.109)


@pytest.mark.parametrize("length,width", [(1.0, 0.42), (0.18, 0.075), (2.6, 1.0)])
def test_car_layout_stays_inside_the_rect_with_tyres_past_the_body(length: float, width: float):
    parts = shapes.car_layout(length, width)
    body = next(p for p in parts if p.name == "body")
    wheels = [p for p in parts if isinstance(p, shapes.Wheel)]
    assert len(wheels) == 4
    for part in parts:
        ea, eb = part.extent()
        assert ea <= length / 2 + 1e-9, part.name
        assert eb <= width / 2 + 1e-9, part.name
    for wheel in wheels:
        assert wheel.extent()[1] > body.extent()[1]  # the tyres show past the body sides
        assert wheel.centre[2] == pytest.approx(wheel.radius)  # resting on the ground
    top = max(p.centre[2] + p.size[2] / 2 for p in parts if isinstance(p, shapes.Box))
    assert top <= 0.34 * length  # a 1:24 die-cast is 55 mm tall on 180 mm (+ the glazing)
    assert {p.slot for p in parts} == {0, 1, 2, 3}


def test_crate_layout_union_is_exactly_the_box() -> None:
    boxes = shapes.crate_layout(1.0, 0.6, 0.6, 0.05)
    body = boxes[0]
    assert body.size == pytest.approx((0.9, 0.5, 0.5))
    assert max(b.extent()[0] for b in boxes) == pytest.approx(0.5)
    assert max(b.extent()[1] for b in boxes) == pytest.approx(0.3)
    assert max(b.centre[2] + b.size[2] / 2 for b in boxes) == pytest.approx(0.6)
    assert min(b.centre[2] - b.size[2] / 2 for b in boxes) == pytest.approx(0.0)
    assert sum(b.slot == shapes.CRATE_SLOT_TRIM for b in boxes) == 12
    thin = shapes.crate_layout(0.2, 0.2, 0.2, 0.5)
    assert thin[0].size[0] > 0  # the trim is capped at a quarter of the shortest side


def test_number_spot_faces_away_and_dips_below_the_equator() -> None:
    axis, half = shapes.number_spot_axis("top_down", 0.028575, 0.05715)
    assert axis[1] > 0 and axis[2] < 0 and abs(axis[0]) < 1e-9
    assert half == pytest.approx(math.degrees(math.asin(10.0 / 28.575)), abs=0.01)
    normals = np.array([axis, [0.0, 0.0, 1.0], -axis])
    assert shapes.cap_faces(normals, axis, half).tolist() == [True, False, False]


def test_bar_geometry_extends_half_a_width_like_rod_rail() -> None:
    verts, faces = shapes.bar_geometry(np.array([[-1.0, 0.0, 1.0, 0.0]]), 0.1, 0.1, sides=8)
    assert shapes.max_radial_extent(verts) == pytest.approx(math.hypot(1.1, 0.1), abs=1e-6)
    assert verts[:, 2].min() == pytest.approx(0.0) and verts[:, 2].max() == pytest.approx(0.2)
    assert len(faces) == 2 + 8
    assert shapes.bar_geometry(np.zeros((0, 4)), 0.1, 0.0)[1] == []
    assert shapes.inside_rect(verts, 2.2, 0.2)
    assert not shapes.inside_rect(verts, 2.0, 0.2)


def test_box_and_wheel_geometry_extents() -> None:
    verts, faces = shapes.box_geometry((0.5, 0.0, 0.25), (1.0, 0.4, 0.5))
    assert len(faces) == 6 and len(verts) == 8
    assert verts[:, 0].min() == 0.0 and verts[:, 0].max() == 1.0
    assert verts[:, 2].min() == 0.0 and verts[:, 2].max() == 0.5
    wv, wf = shapes.wheel_geometry((0.0, 0.3, 0.2), 0.2, 0.1, segments=12)
    assert len(wf) == 14
    assert wv[:, 1].min() == pytest.approx(0.25) and wv[:, 1].max() == pytest.approx(0.35)
    assert wv[:, 2].min() == pytest.approx(0.0, abs=1e-9)
    assert shapes.max_radial_extent(np.zeros((0, 3))) == 0.0


# --------------------------------------------------------------------------------------------
# SPEC section 4.3 carriers
# --------------------------------------------------------------------------------------------


def test_carrier_waiver_thresholds() -> None:
    assert shapes.carrier_waived(20.0, None)
    assert shapes.carrier_waived(None, 40.0)
    assert shapes.carrier_waived(30.0, 5.0)
    assert not shapes.carrier_waived(19.9, 39.9)
    assert not shapes.carrier_waived(None, None)


def test_rim_width_is_one_to_two_strokes_and_never_sub_filter() -> None:
    assert shapes.rim_px(1.0) == 2
    assert shapes.rim_px(2.0) == 3
    assert shapes.rim_px(4.0) == 6
    assert shapes.rim_px(40.0) == shapes.RIM_MAX_PX
    for stroke in (2.0, 3.0, 5.0):
        assert stroke <= shapes.rim_px(stroke) <= 2 * stroke


def test_rim_colour_is_the_opposite_lightness() -> None:
    assert shapes.rim_rgb((240, 150, 40), (26, 104, 62)) == shapes.RIM_LIGHT_RGB  # dark cloth
    assert shapes.rim_rgb((240, 150, 40), (232, 226, 214)) == shapes.RIM_DARK_RGB  # ivory
    assert shapes.rim_rgb((20, 20, 20)) == shapes.RIM_LIGHT_RGB  # no ground: opposite the ink
    assert shapes.rim_rgb((240, 240, 240)) == shapes.RIM_DARK_RGB


def test_plate_rules() -> None:
    assert shapes.plate_margin_px((0, 0, 9, 9)) == 2
    assert shapes.plate_margin_px((0, 0, 99, 39)) == 8
    assert shapes.plate_margin_px((0, 0, 999, 999)) == shapes.PLATE_MARGIN_MAX_PX
    assert shapes.plate_rgb((20, 120, 40)) == shapes.RIM_LIGHT_RGB  # paper under dark ink
    assert shapes.plate_rgb((40, 220, 60), lit=True) == (34, 34, 36)  # housing under an LED


# --------------------------------------------------------------------------------------------
# Connected components (the smoke check's instrument)
# --------------------------------------------------------------------------------------------


def test_connected_components_counts_eight_connected_regions() -> None:
    assert shapes.connected_components(np.zeros((4, 4), dtype=bool)) == 0
    diagonal = np.eye(6, dtype=bool)
    assert shapes.connected_components(diagonal) == 1
    two = np.zeros((6, 6), dtype=bool)
    two[0, 0] = True
    two[5, 5] = True
    assert shapes.connected_components(two) == 2
    ring = np.ones((5, 5), dtype=bool)
    ring[2, 2] = False
    assert shapes.connected_components(ring) == 1


# --------------------------------------------------------------------------------------------
# Static checks on the Blender-side modules (no bpy import)
# --------------------------------------------------------------------------------------------


def test_every_catalogue_key_has_a_builder_class_in_the_registry() -> None:
    keys = _class_keys(REAL_OBJECTS)
    missing = set(shapes.CATALOGUE) - set(keys)
    assert not missing, f"no Archetype subclass sets key= for {sorted(missing)}"
    source = REAL_OBJECTS.read_text()
    classes = source.split("REAL_CLASSES", 1)[1].split(")", 1)[0]
    for key, cls in keys.items():
        assert re.search(rf"\b{cls}\b", classes), f"{cls} ({key}) is not in REAL_CLASSES"
    assert "assert set(REAL_REGISTRY) == {PROC_PREFIX + k for k in shapes.CATALOGUE}" in source


def test_registration_hook_follows_the_v1_registry_assert_and_keeps_the_vocabulary() -> None:
    source = ARCHETYPES.read_text()
    v1_assert = source.index("assert set(REGISTRY) == set(ARCHETYPE_NAMES)")
    hook = source.index("_real_objects.register(REGISTRY)")
    assert v1_assert < hook, "proc: names must register after the v1 vocabulary check"
    tree = ast.parse(source)
    names = next(
        node.value.elts
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "ARCHETYPE_NAMES" for t in node.targets)
    )
    assert len(names) == 20 and not any("proc:" in n.value for n in names)


def test_register_never_overwrites_a_v1_name() -> None:
    for key in shapes.CATALOGUE:
        assert not key.startswith("proc:")
    source = REAL_OBJECTS.read_text()
    assert "registry[name] = archetype" in source
    assert "clashes with a v1 archetype" in source


def test_no_bpy_ops_in_the_builders() -> None:
    # bpy.ops depends on the window/view-layer context; the engine builds from data only.
    for path in (REAL_OBJECTS, REAL_BASE):
        assert "bpy.ops." not in path.read_text(), path.name


def test_every_emitted_part_is_pass_tagged_and_parented_with_matrix_parent_inverse() -> None:
    base = REAL_BASE.read_text()
    emit = base.split("def emit(", 1)[1].split("\n    def ", 1)[0]
    assert "obj.pass_index = spec.pass_index" in emit
    assert "matrix_parent_inverse" in emit
    main = REAL_OBJECTS.read_text()
    build = main.split("def build(", 1)[1]
    assert "obj.pass_index = int(pass_index)" in build
    assert "parent_keep(part.obj, primary)" in build
    keep = main.split("def parent_keep(", 1)[1].split("\n\n", 1)[0]
    assert "child.matrix_parent_inverse = parent.matrix_world.inverted()" in keep


def test_bowling_ball_bakes_its_three_boolean_finger_holes() -> None:
    source = REAL_OBJECTS.read_text()
    bake = source.split("def bake_holes(", 1)[1].split("\nclass ", 1)[0]
    assert '"BOOLEAN"' in bake and '"DIFFERENCE"' in bake
    assert "new_from_object" in bake  # baked through the depsgraph ...
    assert "bpy.data.objects.remove(obj)" in bake  # ... and the cutters deleted
    assert shapes.BOWLING_CLUSTER_TILT_DEG == 30.0


def test_billiard_ball_spot_only_off_answer_colours_and_no_coat() -> None:
    source = REAL_OBJECTS.read_text()
    ball = source.split("class BilliardBall(", 1)[1].split("\nclass ", 1)[0]
    assert 'spec.colour_rule == "free"' in ball
    assert "coat_max=0.0" in ball
    assert "roughness=shapes.BILLIARD_ROUGHNESS" in ball


def test_lifted_helpers_exist_and_rgb_is_fixed() -> None:
    source = REAL_OBJECTS.read_text()
    for name in (
        "make_car",
        "add_lego_studs",
        "lego_material",
        "mat_billiard_ball",
        "add_box",
        "add_cylinder",
        "add_sphere",
        "mat_principled",
        "parent_keep",
    ):
        assert re.search(rf"^def {name}\(", source, flags=re.M), name
    assert "def rgb(" not in source  # the defective divide-by-255 helper is not lifted
    assert "shapes.srgb_to_linear(values)" in source.split("def srgb(", 1)[1].split("\n\n", 1)[0]
    assert "import render_real_variants_blender" not in source
    assert "import render_real_variants_blender" not in REAL_BASE.read_text()


def test_smoke_script_covers_every_catalogue_key() -> None:
    source = SMOKE.read_text()
    scenarios = source.split("SCENARIOS", 1)[1].split("\n]\n", 1)[0]
    covered = set(re.findall(r'^\s*\("([a-z_]+)",', scenarios, flags=re.M))
    assert covered == set(shapes.CATALOGUE), sorted(set(shapes.CATALOGUE) ^ covered)
    assert "connected_components" in source and "IndexOB" in source


# --------------------------------------------------------------------------------------------
# natural-2500 pilot objects: the ported helpers and the twelve builders
# (docs/natural-2500/BUILDER-BRIEF.md, docs/natural-2500/builder-pilot-report.md)
# --------------------------------------------------------------------------------------------

import rich_geometry as rg  # noqa: E402

RICH = REPO / "scripts" / "bench500" / "rich_geometry.py"
OBJECT_CONFIGS = REPO / "configs" / "bench500" / "objects"

PILOT_OBJECTS: dict[str, str] = {
    "poker_chip": "disc",
    "scrabble_tile": "square",
    "domino_tile_heritage": "rect",
    "give_way_sign": "triangle",
    "hex_nut": "polygon",
    "jar_band": "ring",
    "pencil": "line",
    "steel_washer": "dot",
    "chessboard": "grid",
    "house_number": "digit",
    "ball_bearing": "ball",
    "beaker": "container",
}


def _regular(n: int, radius: float, rot: float = 0.0) -> np.ndarray:
    t = rot + 2 * math.pi * np.arange(n) / n
    return np.stack([radius * np.cos(t), radius * np.sin(t)], axis=1)


def _signed_volume(verts: np.ndarray, faces: list) -> float:
    v = np.asarray(verts, dtype=np.float64)
    total = 0.0
    for face in faces:
        p = v[list(face)]
        for i in range(1, len(face) - 1):
            total += float(np.dot(p[0], np.cross(p[i], p[i + 1]))) / 6.0
    return total


def _class_attribute(path: Path, name: str, attribute: str) -> int | None:
    tree = ast.parse(path.read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == name:
            for stmt in node.body:
                if (
                    isinstance(stmt, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == attribute for t in stmt.targets)
                    and isinstance(stmt.value, ast.Constant)
                ):
                    return stmt.value.value
    return None


# -- the ported helpers ----------------------------------------------------------------------


def test_rounded_outline_radius_is_independent_of_the_thin_axis() -> None:
    # The whole point of porting `rounded` (v2_assets.py:75): a bevel modifier's radius is
    # bounded by the thickness, a rounded outline's is not.
    thin = rg.rounded_prism((2.0, 1.0, 0.02), 0.3)[0]
    thick = rg.rounded_prism((2.0, 1.0, 0.9), 0.3)[0]
    assert np.allclose(thin[:, :2], thick[:, :2])
    outline = rg.rounded_outline(2.0, 1.0, 0.3)
    assert len(outline) == 4 * rg.ARC_POINTS
    assert outline[:, 0].max() == pytest.approx(1.0) and outline[:, 1].max() == pytest.approx(0.5)
    corner = np.array([1.0 - 0.3, 0.5 - 0.3])
    assert np.linalg.norm(outline[0] - corner) == pytest.approx(0.3)
    # clamped, never larger than the half-side
    assert np.abs(rg.rounded_outline(1.0, 1.0, 9.0)).max() == pytest.approx(0.5)


@pytest.mark.parametrize("axis", [0, 1, 2])
def test_rounded_prism_is_closed_outward_and_inside_its_box(axis: int) -> None:
    size = (1.4, 0.8, 0.25)
    verts, faces = rg.rounded_prism(size, 0.2, axis=axis)
    assert _signed_volume(verts, faces) > 0  # outward normals
    for i, extent in enumerate(size):
        assert np.abs(verts[:, i]).max() <= extent / 2 + 1e-9


def test_revolve_closes_a_bore_and_broadcasts_its_modulations() -> None:
    profile = np.array([[1.0, 0.0], [1.0, 0.4], [0.6, 0.4], [0.6, 0.0]])
    verts, faces = rg.revolve(profile, 32)
    assert _signed_volume(verts, faces) > 0
    assert np.hypot(verts[:, 0], verts[:, 1]).max() == pytest.approx(1.0)
    assert np.hypot(verts[:, 0], verts[:, 1]).min() == pytest.approx(0.6)
    lift = np.zeros((4, 32))
    lift[1] = 0.1
    raised = rg.revolve(profile, 32, axial=lift)[0]
    assert raised[:, 2].max() == pytest.approx(0.5)
    with pytest.raises(ValueError):
        rg.revolve(profile, 32, radii=np.ones(8))


def test_flute_and_knurl_only_ever_press_inward() -> None:
    verts, _ = rg.lathe(np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 0.5], [0.0, 0.5]]), 64)
    pressed = rg.flute(verts, 1.0, 12, 0.08)
    radius = np.hypot(pressed[:, 0], pressed[:, 1])
    assert radius.max() <= 1.0 + 1e-12  # the widest band is still the footprint
    assert radius.max() > 0.99 and radius.min() < 1e-9
    assert (rg.knurl(48, 12, 0.1) <= 1.0).all()


def test_well_sphere_leaves_exactly_the_mouth_it_was_asked_for() -> None:
    well = rg.Well((0.0, 0.0, 0.1), (0.0, 0.0, 1.0), 0.05, 0.02)
    centre, radius = well.sphere()
    assert centre[2] == pytest.approx(0.1 + radius - 0.02)
    mouth = math.sqrt(radius**2 - (radius - 0.02) ** 2)
    assert mouth == pytest.approx(0.05)


def test_concave_cap_sits_inside_the_well_with_its_rim_on_the_mouth_plane() -> None:
    well = rg.Well((0.0, 0.0, 0.1), (0.0, 0.0, 1.0), 0.05, 0.02)
    verts, faces = rg.concave_cap(well)
    assert verts[:, 2].max() <= 0.1 + 1e-9  # never pokes out of the face
    assert verts[:, 2].min() > 0.1 - 0.02  # never deeper than the cut
    normal = np.cross(*(verts[list(faces[0])][1:] - verts[list(faces[0])][0]))
    assert normal[2] > 0  # the dish reads as a recess, not a bubble


def test_uv_sphere_is_closed_and_outward() -> None:
    verts, faces = rg.uv_sphere(0.5, 32, 20)
    # A 32 x 20 polyhedron under-fills its sphere by a couple of percent; the sign is the point.
    assert _signed_volume(verts, faces) == pytest.approx(4 / 3 * math.pi * 0.125, rel=0.05)


def test_text_size_to_fit_is_conservative() -> None:
    assert rg.text_size_to_fit("AB", 1.0, None) == 1.0
    fitted = rg.text_size_to_fit("250 mL", 1.0, (0.6, 0.4))
    assert fitted * rg.GLYPH_ASPECT * len("250 mL") <= 0.6 + 1e-9
    assert fitted * rg.GLYPH_CAP <= 0.4 + 1e-9


def test_paper_sheet_is_flat_in_the_middle_and_curls_at_the_edges() -> None:
    verts, faces = rg.paper_sheet(1.0, 1.0, thickness=0.002)
    middle = verts[np.hypot(verts[:, 0], verts[:, 1]) < 0.15]
    assert np.allclose(middle[:, 2], 0.002, atol=1e-4)
    assert verts[:, 2].max() > 0.004 and len(faces) == 14 * 14


def test_ported_helpers_use_the_linearising_srgb() -> None:
    assert rg.srgb((128, 128, 128))[0] == pytest.approx(0.2159, abs=1e-3)
    source = RICH.read_text()
    assert "eg.srgb_to_linear" in source and "def rgb(" not in source
    assert "WEIGHTED_NORMAL" in source and "BOOLEAN" in source and '"FONT"' in source


# -- the shared stack helpers ------------------------------------------------------------------


def test_resample_ring_keeps_the_outline_and_gives_the_count_asked_for() -> None:
    triangle = _regular(3, 1.0, math.pi / 2)
    ring = shapes.resample_ring(triangle, 60)
    assert ring.shape == (60, 2)
    inradius, circumradius = shapes.ring_reach(ring)
    assert circumradius == pytest.approx(1.0, abs=1e-6)
    assert inradius == pytest.approx(0.5, abs=0.02)  # edge midpoints, not vertices


def test_tube_stack_caps_pair_outer_and_inner_at_the_same_azimuth() -> None:
    # The regression that sealed the hex nut's bore: an outer ring resampled from a polygon
    # starts at a vertex, circle_ring starts at azimuth 0, and the cap quads then spanned the
    # hole. circle_like puts the bore in phase with whatever outline it sits inside.
    base = shapes.resample_ring(_regular(6, 1.0), 60)
    bore = shapes.circle_like(base, 0.4)
    outer_angle = np.arctan2(base[:, 1], base[:, 0])
    inner_angle = np.arctan2(bore[:, 1], bore[:, 0])
    assert np.allclose(outer_angle, inner_angle)
    verts, faces, _ = shapes.tube_stack([base, base], [bore, bore], [0.0, 0.2])
    assert _signed_volume(verts, faces) > 0
    # nothing covers the axis: a vertical ray up the centre crosses no face
    for face in faces:
        poly = verts[list(face)][:, :2]
        assert not shapes._point_in_ring(np.zeros((1, 2)), poly)[0]


def test_interior_anchors_land_inside_a_concave_glyph_with_clearance() -> None:
    seven = np.array(
        [
            [-0.5, 0.5],
            [0.5, 0.5],
            [0.1, -0.5],
            [-0.15, -0.5],
            [0.2, 0.28],
            [-0.5, 0.28],
        ]
    )
    anchors = shapes.interior_anchors([seven], 2, 0.05)
    assert len(anchors) == 2
    pts = np.array(anchors)
    assert shapes._point_in_ring(pts, seven).all()  # the centroid of a "7" is not
    assert (shapes.edge_distance(pts, seven) >= 0.05).all()
    assert np.linalg.norm(pts[0] - pts[1]) > 0.5  # well separated


def test_edge_distance_measures_from_the_boundary_not_the_centre() -> None:
    square = np.array([[-1.0, -1.0], [1.0, -1.0], [1.0, 1.0], [-1.0, 1.0]])
    probes = np.array([[0.0, 0.0], [0.9, 0.9], [0.0, 0.95]])
    got = shapes.edge_distance(probes, square)
    assert got[0] == pytest.approx(1.0)
    assert got[1] == pytest.approx(0.1)  # a corner point is still 0.1 from its edges
    assert got[2] == pytest.approx(0.05)


# -- the twelve builders -----------------------------------------------------------------------


# How each pilot's canonical footprint is bounded: a disc by radius, a rect by its sides.
PILOT_BOUNDS: dict[str, tuple[str, float, float]] = {
    "poker_chip": ("disc", 0.5, 0.0),
    "scrabble_tile": ("rect", 1.0, 1.0),
    "domino_tile_heritage": ("rect", 2.0, 1.0),
    "give_way_sign": ("disc", 1.0, 0.0),
    "hex_nut": ("disc", 0.5, 0.0),
    "jar_band": ("disc", 0.5, 0.0),
    "pencil": ("rect", 2.0, 0.2),
    "steel_washer": ("disc", 0.5, 0.0),
    "chessboard": ("rect", 1.0, 1.0),
    "ball_bearing": ("disc", 0.5, 0.0),
    "beaker": ("disc", 0.5, 0.0),
}


def _pilot_geometry(key: str) -> tuple[np.ndarray, list, list, float]:
    """``(verts, faces, slots, reach)`` for one pilot object at a canonical footprint."""
    spec = shapes.CATALOGUE[key]
    if key == "poker_chip":
        mm = 1.0 / shapes.CHIP_DIAMETER_MM
        return (*shapes.poker_chip_geometry(0.5, spec.height_ratio, mm), 0.5)
    if key == "scrabble_tile":
        mm = 1.0 / shapes.TILE_SIDE_MM
        return (*shapes.scrabble_tile_geometry(1.0, 1.0, spec.height_ratio, mm), 0.5)
    if key == "domino_tile_heritage":
        mm = 2.0 / shapes.DOMINO_LONG_MM
        return (*shapes.domino_body_stack(2.0, 1.0, spec.height_ratio, mm), 1.0)
    if key == "give_way_sign":
        mm = 2.0 / shapes.SIGN_SIDE_MM
        return (*shapes.give_way_geometry(_regular(3, 1.0, math.pi / 2), 0.3, mm), 1.0)
    if key == "hex_nut":
        mm = 1.0 / shapes.NUT_ACROSS_FLATS_MM
        return (*shapes.hex_nut_geometry(_regular(6, 0.5), 0.13, mm), 0.5)
    if key == "jar_band":
        mm = 1.0 / shapes.BAND_DIAMETER_MM
        return (*shapes.jar_band_geometry(0.5, 0.31, 0.2, mm), 0.5)
    if key == "pencil":
        mm = 2.0 / shapes.PENCIL_LENGTH_MM
        return (*shapes.pencil_geometry(2.0, 0.2, mm), 1.0)
    if key == "steel_washer":
        mm = 1.0 / shapes.WASHER_DIAMETER_MM
        return (*shapes.steel_washer_geometry(0.5, 0.2, mm), 0.5)
    if key == "chessboard":
        mm = 1.0 / shapes.BOARD_SIDE_MM
        return (*shapes.chessboard_geometry(1.0, 1.0, 0.15, mm), 0.5)
    if key == "ball_bearing":
        mm = 1.0 / shapes.BEARING_DIAMETER_MM
        return (*shapes.ball_bearing_geometry(0.5, mm), 0.5)
    if key == "beaker":
        mm = 1.0 / shapes.BEAKER_DIAMETER_MM
        depth = spec.height_ratio
        verts, faces = rg.lathe(shapes.beaker_profile(0.5, depth, mm), 96)
        verts, _ = shapes.beaker_spout(verts, depth, mm)
        return verts, faces, shapes.beaker_slots(verts, faces, 0.5, depth, mm), 0.5
    raise AssertionError(f"no canonical geometry for {key}")


def test_every_pilot_object_has_a_catalogue_entry_a_class_and_a_descriptor() -> None:
    classes = _class_keys(REAL_OBJECTS)
    registry = REAL_OBJECTS.read_text().split("REAL_CLASSES", 1)[1].split(")", 1)[0]
    for key in PILOT_OBJECTS:
        assert key in shapes.CATALOGUE, key
        spec = shapes.CATALOGUE[key]
        assert spec.size_m > 0 and spec.height_ratio > 0, key
        assert shapes.ROUGHNESS_FLOOR <= spec.roughness <= 0.9, key
        assert key in classes, key
        assert re.search(rf"\b{classes[key]}\b", registry), key
        descriptor = json.loads((OBJECT_CONFIGS / f"{key}.json").read_text())
        assert descriptor["height_ratio"] == pytest.approx(spec.height_ratio, abs=5e-4), key
        assert descriptor["size_m"]["nominal"] == pytest.approx(spec.size_m), key
        assert "overhang_frac" in descriptor, f"{key} must declare its overhang (BRIEF inv. 1)"


@pytest.mark.parametrize("key", sorted(set(PILOT_OBJECTS) - {"house_number"}))
def test_pilot_geometry_builds_inside_its_footprint_and_rests_on_zero(key: str) -> None:
    verts, faces, slots, reach = _pilot_geometry(key)
    assert 20 <= len(verts) <= 40_000, f"{key}: {len(verts)} vertices"
    assert len(slots) == len(faces)
    assert verts[:, 2].min() == pytest.approx(0.0, abs=1e-9), f"{key} must rest on n = 0"
    assert verts[:, 2].max() > 0
    declared = json.loads((OBJECT_CONFIGS / f"{key}.json").read_text())["overhang_frac"]
    slack = 1.0 + (0.25 if declared else 0.0)  # a declared overhang may leave the footprint
    kind, first, second = PILOT_BOUNDS[key]
    if kind == "disc":
        assert np.hypot(verts[:, 0], verts[:, 1]).max() <= reach * slack + 1e-6, key
    else:
        assert shapes.inside_rect(verts, first * slack + 1e-6, second * slack + 1e-6), key


@pytest.mark.parametrize("key", sorted(set(PILOT_OBJECTS) - {"house_number"}))
def test_pilot_material_slots_match_what_the_builder_declares(key: str) -> None:
    classes = _class_keys(REAL_OBJECTS)
    declared = _class_attribute(REAL_OBJECTS, classes[key], "material_slots") or 1
    _, _, slots, _ = _pilot_geometry(key)
    assert max(slots) < declared, f"{key}: slot {max(slots)} but materials() returns {declared}"
    assert min(slots) == 0


def test_real_millimetre_features_scale_with_size_m_not_with_the_footprint() -> None:
    # SPEC D6: the anchor object is master. The same footprint bound to a bigger real chip
    # must give a proportionally smaller label recess, because the recess is 24 real mm.
    small = shapes.poker_chip_geometry(0.5, 0.0846, 1.0 / shapes.CHIP_DIAMETER_MM)[0]
    big = shapes.poker_chip_geometry(0.5, 0.0846, 1.0 / (2 * shapes.CHIP_DIAMETER_MM))[0]

    def recess(v: np.ndarray) -> float:
        """The label recess radius: the innermost ring of the lathe, poles excluded."""
        radius = np.hypot(v[:, 0], v[:, 1])
        return float(radius[radius > 1e-9].min())

    assert recess(small) == pytest.approx(shapes.CHIP_LABEL_DIAMETER_MM / 2 / 39.0)
    assert recess(big) == pytest.approx(recess(small) / 2)
    layers = shapes.domino_layers(2.0, 1.0, 0.3125, 2.0 / shapes.DOMINO_LONG_MM)
    assert layers["seam"] == pytest.approx(0.3125 - shapes.DOMINO_FACE_MM * 2.0 / 48.0, abs=1e-9)


def test_domino_pips_are_conventional_and_stay_on_their_own_half() -> None:
    assert shapes.pip_layout(0) == []
    assert len(shapes.pip_layout(6)) == 6 and (0.0, 0.0) not in shapes.pip_layout(6)
    assert (0.0, 0.0) in shapes.pip_layout(5)
    centres = shapes.domino_pip_centres(2.0, 1.0, 2.0 / 48.0, (6, 6))
    assert len(centres) == 12
    left = [x for x, _ in centres if x < 0]
    assert len(left) == 6 and max(left) < 0  # the groove is never crossed
    assert max(abs(x) for x, _ in centres) < 1.0 and max(abs(y) for _, y in centres) < 0.5


def test_beaker_declares_the_spout_it_actually_builds() -> None:
    mm = 1.0 / shapes.BEAKER_DIAMETER_MM
    depth = shapes.CATALOGUE["beaker"].height_ratio
    verts, _ = rg.lathe(shapes.beaker_profile(0.5, depth, mm), 96)
    barrel = np.hypot(verts[:, 0], verts[:, 1]).max()
    assert barrel == pytest.approx(0.5)
    spouted, overhang = shapes.beaker_spout(verts, depth, mm)
    assert overhang == pytest.approx(shapes.BEAKER_SPOUT_OUT_MM * mm)
    assert np.hypot(spouted[:, 0], spouted[:, 1]).max() == pytest.approx(
        barrel + overhang, rel=0.02
    )
    declared = json.loads((OBJECT_CONFIGS / "beaker.json").read_text())["overhang_frac"]
    assert 0.02 < declared < 0.06, "the declaration must be the measured spout, not a guess"


def test_the_pilot_builders_use_real_millimetres_and_the_emit_contract() -> None:
    source = REAL_OBJECTS.read_text()
    classes = _class_keys(source and REAL_OBJECTS)
    for key in PILOT_OBJECTS:
        body = source.split(f"class {classes[key]}(", 1)[1].split("\nclass ", 1)[0]
        assert "self.mm(" in body, f"{classes[key]} must size its features in real millimetres"
        if "def build_parts(" in body:
            assert "self.emit(" in body, f"{classes[key]} parts must carry the pass index"
        assert "rg." in body, f"{classes[key]} should build on the ported helpers"
