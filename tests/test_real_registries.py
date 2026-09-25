"""real-v2 registries and validators: object descriptors, environment registries, card v2.

Every shipped descriptor and registry validates; a deliberately broken copy of each fails with
the right message; the v1 card path is untouched; the closed-form ``measured`` entries written
"by construction" agree with a numeric silhouette.
"""

from __future__ import annotations

import copy
import json
import math
import sys
from pathlib import Path
from typing import Any, Callable

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts" / "bench500"))

import validate_cards as vc  # noqa: E402
import validate_environments as ve  # noqa: E402
import validate_objects as vo  # noqa: E402

OBJECTS_DIR = REPO / "configs" / "bench500" / "objects"
ENVIRONMENTS_DIR = REPO / "configs" / "bench500" / "environments"
ASSET_INDEX = REPO / "configs" / "bench500" / "asset_index.json"
PILOT = REPO / "docs" / "real-v2" / "PILOT.json"
V2_CARDS = REPO / "tests" / "fixtures" / "bench500" / "real_v2"
V1_CARD = REPO / "tests" / "fixtures" / "bench500" / "cards" / "O-27.json"
REAL_CARDS = REPO / "configs" / "bench500" / "families"


def load(path: Path) -> Any:
    return json.loads(path.read_text())


@pytest.fixture(scope="module")
def pilot() -> dict[str, Any]:
    return load(PILOT)


@pytest.fixture(scope="module")
def objects() -> dict[str, dict[str, Any]]:
    return vo.load_registry(OBJECTS_DIR)


@pytest.fixture(scope="module")
def environments() -> dict[str, dict[str, Any]]:
    return ve.load_registry(ENVIRONMENTS_DIR)


@pytest.fixture(scope="module")
def index() -> ve.AssetIndex:
    return ve.load_asset_index(ASSET_INDEX)


@pytest.fixture(scope="module")
def registries() -> vc.Registries:
    return vc.Registries.load(OBJECTS_DIR, ENVIRONMENTS_DIR)


# ------------------------------------------------------------------ PILOT.json agreement


def test_constants_agree_with_pilot_json(pilot, objects, environments) -> None:
    assert vo.OBJECT_SCHEMA == pilot["object_schema"]
    assert ve.ENV_SCHEMA == pilot["environment_schema"]
    assert vc.CARD_SCHEMA_V2 == pilot["card_schema"]
    assert vo.GATE_VERSION == pilot["gate_version"]
    assert set(vo.KINDS) == set(pilot["object_kinds"])
    assert set(ve.NEW_CUE_KINDS) == set(pilot["cue_kinds_new"])
    assert {k: list(v) for k, v in vo.KIT_MEMBERS_REQUIRED.items()} == pilot["kit_members_required"]
    # PILOT.json names the hand-tuned pilot assets, not the whole registry: the natural-2500
    # campaign scaffolds the catalogue's 98 places alongside them, so the pilot set must still
    # be present but is no longer the entire registry.
    assert set(pilot["environments"]) <= set(environments)
    for kind, keys in pilot["objects"].items():
        want = "structure" if kind == "structure_bindings" else kind
        for key in keys:
            assert key in objects, key
            assert objects[key]["kind"] == want, (key, objects[key]["kind"], want)
    for kit, classes in pilot["kit_members_required"].items():
        members = objects[kit]["members"]
        assert set(classes) <= set(members), (kit, classes, members)


def test_pilot_stagings_are_valid_pairings(pilot, objects, environments) -> None:
    """Every PILOT staging names a registered environment offering that surface + camera."""
    for family in pilot["pilot"]:
        for domain in family["domains"]:
            env = environments[domain["environment"]]
            assert env["surface"].get(domain["surface"]) is not None, domain
            assert domain["camera"] in env["views"], domain


# ------------------------------------------------------------------ shipped files validate


def test_every_object_descriptor_validates(environments) -> None:
    paths = vo.descriptor_paths([OBJECTS_DIR])
    assert len(paths) >= 36
    reports = vo.validate_paths(paths, ENVIRONMENTS_DIR)
    bad = {r.key: r.failures for r in reports if r.failures}
    assert bad == {}
    # The residue is the object-registry debt recorded below: three environment keys objects
    # name that were never built, and the two pilot descriptors that predate the registry.
    debt = tuple(sorted(PHANTOM_ENVS | PILOT_REVERSE_DEBT))
    warned = {
        r.key: [m for m in r.warnings if not any(f"'{e}'" in m for e in debt)] for r in reports
    }
    assert {k: v for k, v in warned.items() if v} == {}


# Two warning classes the scaffolded catalogue carries on purpose: a place no object has been
# paired with yet (object-registry debt, see below), and a wet / iced / polished surface under
# the R5 play-area roughness floor. Anything else in a registry is a defect.
ALLOWED_ENV_WARNINGS = ("asymmetric pairing", "roughness")


def test_every_environment_validates(index, pilot) -> None:
    paths = ve.registry_paths([ENVIRONMENTS_DIR])
    assert len(paths) >= len(pilot["environments"])
    reports = ve.validate_paths(paths, index, OBJECTS_DIR)
    bad = {r.env_id: r.failures for r in reports if r.failures}
    assert bad == {}
    pilots = set(pilot["environments"])
    warned = {r.env_id: r.warnings for r in reports if r.warnings and r.env_id in pilots}
    assert warned == {}
    unexpected = {
        r.env_id: [m for m in r.warnings if not any(a in m for a in ALLOWED_ENV_WARNINGS)]
        for r in reports
    }
    assert {k: v for k, v in unexpected.items() if v} == {}


# Object-registry debt, listed so it stays visible rather than silently tolerated.
# Environment keys objects name that were never built:
PHANTOM_ENVS = frozenset({"craft", "gym", "recording"})
# Catalogue places no object names in its ``envs``; their ``object_classes`` is a generic pool,
# so the forward pairing cannot be symmetric until the object registry pairs them.
# Two pilot descriptors predate most of the object registry, so objects name them without
# being named back. The pilots are hand-tuned assets and are not edited to suit a test.
PILOT_REVERSE_DEBT = frozenset({"parking_lot", "billiards_table"})
UNPAIRED_ENVS = frozenset(
    {
        "checkout_belt",
        "curling_sheet",
        "cyclorama",
        "dry_lakebed",
        "foosball_table",
        "forest_floor",
        "jewellers_bench",
        "lecture_bench",
        "paint_booth",
        "pastry_bench",
        "shuffleboard_table",
        "snow_field",
        "water_trough",
        "windowsill",
    }
)


def test_object_and_environment_pairings_are_symmetric(objects, environments) -> None:
    kit_of = {
        member: kit
        for kit, doc in objects.items()
        if doc["kind"] == "kit"
        for member in doc["members"].values()
    }
    unpaired = {
        env_id
        for env_id, env in environments.items()
        if any(env_id not in objects[key]["envs"] for key in env["object_classes"])
    }
    assert unpaired == UNPAIRED_ENVS & set(environments)
    for env_id, env in environments.items():
        if env_id in UNPAIRED_ENVS:
            continue
        for key in env["object_classes"]:
            assert env_id in objects[key]["envs"], (env_id, key)
    phantom = {e for doc in objects.values() for e in doc["envs"] if e not in environments}
    assert phantom == PHANTOM_ENVS
    reverse_debt = set()
    for key, doc in objects.items():
        for env_id in doc["envs"]:
            if env_id in PHANTOM_ENVS:
                continue
            listed = set(environments[env_id]["object_classes"])
            if key in listed or kit_of.get(key) in listed:
                continue
            reverse_debt.add(env_id)
    assert reverse_debt == PILOT_REVERSE_DEBT & set(environments)


def test_environment_surfaces_obey_the_class_rules(environments, index) -> None:
    """D = L* <= 20, P = L* >= 85, chroma <= 6, numeric targets; C only on billiards."""
    for env_id, env in environments.items():
        for cls, entry in env["surface"].items():
            if entry is None:
                continue
            target = entry["value_target_l"]
            assert isinstance(target, (int, float))
            if cls == "D":
                assert target <= 20, (env_id, target)
            if cls == "P":
                assert target >= 85, (env_id, target)
            if cls == "C":
                assert env_id == "billiards_table"
            rgb = entry["rgb"] if entry["pbr"] is None else index.pbr[entry["pbr"]]["albedo_rgb"]
            lightness, a, b = ve.lab_of(rgb)
            if cls != "C":
                assert math.hypot(a, b) <= 6.0, (env_id, cls, rgb)
            if entry["pbr"] is None:
                assert abs(lightness - target) <= 3.0, (env_id, cls, rgb, lightness)
            if entry["pbr"] is not None:
                hazards = set(index.pbr[entry["pbr"]]["ground_hazards"])
                assert not hazards & {"stripes", "fine_noise"}, (env_id, cls)


def test_environment_hdri_and_pbr_names_exist_in_the_index(environments, index) -> None:
    for env in environments.values():
        for stem in env["lighting"]["hdri_hints"]:
            assert stem in index.hdri, stem
        if env["board"]["enabled"]:
            assert env["board"]["surround_pbr"] in index.pbr
        for item in env["frame_kit"]:
            if "pbr" in item:
                assert item["pbr"] in index.pbr, item


# ------------------------------------------------------------------ closed forms


def _cylinder_silhouette_area(r: float, h: float, tilt_deg: float, cells: int = 700) -> float:
    """Orthographic silhouette area of a vertical cylinder tilted about x, by rasterisation.

    The cross-section at height z projects to an ellipse centred at ``(0, -z sin t)`` with
    semi-axes ``(r, r cos t)``; the silhouette is the union over z. Independent of the closed
    form the descriptors carry (it never uses the band formula).
    """
    np = pytest.importorskip("numpy")
    tilt = math.radians(tilt_deg)
    span = r + h + 0.1
    axis = (np.arange(cells) + 0.5) / cells * 2 * span - span
    xs, ys = np.meshgrid(axis, axis)
    inside = np.zeros_like(xs, dtype=bool)
    for z in np.linspace(0.0, h, 240):
        cy = -z * math.sin(tilt)
        inside |= (xs / r) ** 2 + ((ys - cy) / (r * math.cos(tilt))) ** 2 <= 1.0
    cell = 2 * span / cells
    return float(inside.sum()) * cell * cell


@pytest.mark.parametrize("tilt", [12.0, 30.0])
def test_cylinder_view_class_closed_form_matches_a_numeric_silhouette(tilt: float) -> None:
    """ratio = 1 + 4h/(pi d) tan(tilt) for a vertical cylinder (hockey_puck's measured block)."""
    pytest.importorskip("numpy")
    puck = load(OBJECTS_DIR / "hockey_puck.json")
    d = puck["size_m"]["nominal"]
    h = d * puck["height_ratio"]
    r = d / 2.0
    area = _cylinder_silhouette_area(r, h, tilt)
    footprint = math.pi * r * r * math.cos(math.radians(tilt))
    numeric = area / footprint
    declared = puck["measured"]["view_class"][str(int(tilt))]["ratio"]
    closed = 1.0 + 4.0 * h / (math.pi * d) * math.tan(math.radians(tilt))
    assert declared == pytest.approx(closed, abs=0.01)
    assert numeric == pytest.approx(closed, rel=0.02)


@pytest.mark.parametrize("key", ["billiard_ball", "plain_ball"])
def test_sphere_view_class_is_one_over_cos_tilt(key: str) -> None:
    doc = load(OBJECTS_DIR / f"{key}.json")
    for bucket, entry in doc["measured"]["view_class"].items():
        assert entry["cover"] == 1.0
        assert entry["ratio"] == pytest.approx(
            1.0 / math.cos(math.radians(float(bucket))), abs=0.01
        )
    assert set(doc["measured"]["derived"]) >= {"view_class", "anchor", "top_fill"}
    assert doc["measured"]["tool"] is None and doc["measured"]["gate_version"] is None


def test_billiard_ball_is_the_spec_object() -> None:
    ball = load(OBJECTS_DIR / "billiard_ball.json")
    assert ball["size_m"]["nominal"] == pytest.approx(0.05715)
    assert ball["colour"]["roughness"] == 0.35
    assert "no number spot" in ball["build"]["recipe"].lower()
    puck = load(OBJECTS_DIR / "hockey_puck.json")
    assert puck["size_m"]["nominal"] == pytest.approx(0.0762)
    assert puck["height_ratio"] == pytest.approx(0.025 / 0.0762, abs=1e-3)
    foam = load(OBJECTS_DIR / "foam_square.json")
    assert foam["height_ratio"] * foam["size_m"]["nominal"] == pytest.approx(0.005, abs=1e-4)
    cookie = load(OBJECTS_DIR / "cookie_disc.json")
    assert cookie["size_m"]["nominal"] == pytest.approx(0.07)
    block = load(OBJECTS_DIR / "wood_block.json")
    assert block["size_m"]["nominal"] == 0.04 and block["height_ratio"] == 1.0


# ------------------------------------------------------------------ broken descriptors


def object_failures(key: str, mutate: Callable[[dict[str, Any]], None]) -> list[str]:
    registry = vo.load_registry(OBJECTS_DIR)
    doc = copy.deepcopy(registry[key])
    mutate(doc)
    registry[key] = doc
    return vo.validate_object(doc, OBJECTS_DIR / f"{key}.json", registry).failures


def set_path(doc: dict[str, Any], dotted: str, value: Any) -> None:
    """Set ``doc["a"]["b"][2]["c"]`` from ``"a.b.2.c"`` (digits index lists)."""
    node: Any = doc
    parts = dotted.split(".")
    for part in parts[:-1]:
        node = node[int(part)] if isinstance(node, list) else node[part]
    last = parts[-1]
    if isinstance(node, list):
        node[int(last)] = value
    else:
        node[last] = value


@pytest.mark.parametrize(
    ("key", "mutate", "needle"),
    [
        ("billiard_ball", lambda d: d.update(schema="bench500-object/v0"), "schema"),
        ("billiard_ball", lambda d: d.update(key="cue_ball"), "does not match file name"),
        ("billiard_ball", lambda d: d.update(kind="thing"), "kind"),
        ("billiard_ball", lambda d: set_path(d, "build.archetype", "hovercraft"), "vocabulary"),
        ("billiard_ball", lambda d: set_path(d, "colour.metallic", 0.3), "metallic"),
        ("billiard_ball", lambda d: set_path(d, "colour.roughness", 0.2), "roughness"),
        ("billiard_ball", lambda d: set_path(d, "dynamics.scale", True), "kind table"),
        ("billiard_ball", lambda d: set_path(d, "dynamics.appear", "fade"), "drawing or fading"),
        ("billiard_ball", lambda d: set_path(d, "measured.faces", 4704), "by hand"),
        (
            "billiard_ball",
            lambda d: set_path(d, "measured.gate_version", "real-v1.9"),
            "provenance FAIL",
        ),
        ("billiard_ball", lambda d: set_path(d, "measured.anchor", "base"), "D3"),
        ("billiard_ball", lambda d: set_path(d, "provenance.generated", True), "generative"),
        ("billiard_ball", lambda d: set_path(d, "size_m.min", 0.09), "min <= nominal"),
        ("billiard_ball", lambda d: d.update(frame_m=[3.5, 0.5]), "frame_m"),
        (
            "billiard_ball",
            lambda d: d.update(footprint={c: None for c in vc.CAMERAS}),
            "no usable camera",
        ),
        (
            "billiard_ball",
            lambda d: set_path(d, "colour.visible_fraction", {"top_down": 0.9}),
            "usable",
        ),
        ("billiard_ball", lambda d: d.update(roles_ok=["hero"]), "roles"),
        ("chalk_trail", lambda d: d.update(height_ratio=0.2), "must be 0"),
        ("chalk_trail", lambda d: set_path(d, "dynamics.translate", True), "kind table"),
        ("cushion_rail", lambda d: set_path(d, "dynamics.appear", True), "kind table"),
        ("cookie_kit", lambda d: d["members"].pop("ring"), "PILOT-required"),
        ("cookie_kit", lambda d: d["members"].update(disc="billiard_ball"), "kit member_kind"),
        (
            "cookie_kit",
            lambda d: d["members"].update(disc="cookie_square"),
            "does not carry the class",
        ),
        ("cookie_kit", lambda d: d["members"].update(disc="nope"), "does not exist"),
        ("cookie_kit", lambda d: set_path(d, "build.archetype", "tile"), "must be null"),
        ("hockey_puck", lambda d: d.update(members={"disc": "cookie_disc"}), "only a kit"),
        ("led_ring", lambda d: d.update(surfaces_ok=["X"]), "surfaces_ok"),
        ("toy_car", lambda d: d.update(heading="sideways"), "heading"),
    ],
)
def test_broken_descriptor_fails(key: str, mutate, needle: str) -> None:
    failures = object_failures(key, mutate)
    assert any(needle in f for f in failures), failures


def test_model_build_must_be_measured_and_licensed() -> None:
    def to_model(doc: dict[str, Any]) -> None:
        doc["build"] = {
            "kind": "model",
            "asset_id": "car_01",
            "blend": "car_01.blend",
            "accepts": ["rect"],
            "long_axis": "x",
            "tintable": True,
            "pick_by_colour": None,
            "top": {"fill": 0.85, "aspect": [2.2, 2.6]},
            "side": {"fill": 0.8, "aspect": [2.2, 3.0]},
        }
        doc["provenance"].update(
            source="objaverse",
            licence="CC-BY-4.0",
            sha256="ab" * 32,
            url="https://example.org",
            source_id="x",
            fetched="2026-09-16",
        )
        doc["measured"]["anchor"] = "base"

    failures = object_failures("toy_car", to_model)
    assert any("measure_model.py" in f for f in failures), failures
    assert any("attribution" in f for f in failures), failures

    def measured_model(doc: dict[str, Any]) -> None:
        to_model(doc)
        doc["provenance"]["attribution"] = "someone, CC-BY 4.0"
        doc["measured"].update(tool="measure_model.py", gate_version="real-v2.0", derived=[])

    assert object_failures("toy_car", measured_model) == []


def test_footprint_iou_bars_warn() -> None:
    registry = vo.load_registry(OBJECTS_DIR)
    doc = copy.deepcopy(registry["billiard_ball"])
    doc["footprint"]["top_down"]["iou"] = 0.7
    report = vo.validate_object(doc, OBJECTS_DIR / "billiard_ball.json", registry)
    assert report.ok
    assert any("answer-bearing" in w for w in report.warnings), report.warnings
    doc["footprint"]["top_down"]["iou"] = 0.5
    report = vo.validate_object(doc, OBJECTS_DIR / "billiard_ball.json", registry)
    assert any("dressing bar" in w for w in report.warnings), report.warnings


def test_validate_objects_cli(tmp_path: Path) -> None:
    good = tmp_path / "good"
    good.mkdir()
    for key in ("billiard_ball", "hockey_puck"):
        (good / f"{key}.json").write_text((OBJECTS_DIR / f"{key}.json").read_text())
    assert vo.main([str(good), "--environments", str(ENVIRONMENTS_DIR)]) == 0
    bad = tmp_path / "bad"
    bad.mkdir()
    broken = load(OBJECTS_DIR / "billiard_ball.json")
    broken["colour"]["metallic"] = 1.0
    (bad / "billiard_ball.json").write_text(json.dumps(broken))
    assert vo.main([str(bad)]) == 1
    (tmp_path / "none").mkdir()
    assert vo.main([str(tmp_path / "none")]) == 2
    (bad / "unreadable.json").write_text("{")
    assert vo.main([str(bad / "unreadable.json")]) == 1


# ------------------------------------------------------------------ broken environments


def env_failures(env_id: str, mutate: Callable[[dict[str, Any]], None]) -> list[str]:
    index = ve.load_asset_index(ASSET_INDEX)
    objects = vo.load_registry(OBJECTS_DIR)
    doc = copy.deepcopy(load(ENVIRONMENTS_DIR / f"{env_id}.json"))
    mutate(doc)
    return ve.validate_environment(
        doc, ENVIRONMENTS_DIR / f"{env_id}.json", index, objects
    ).failures


def _sun_on(doc: dict[str, Any]) -> None:
    doc["lighting"].update(sun=True, sun_elevation_min=50, tall_props_down_sun=True)


@pytest.mark.parametrize(
    ("env_id", "mutate", "needle"),
    [
        ("billiards_table", lambda d: d.update(schema="x"), "schema"),
        ("billiards_table", lambda d: d.update(id="pool_table"), "does not match file name"),
        ("billiards_table", lambda d: set_path(d, "surface.D.value_target_l", 30), "class D"),
        ("billiards_table", lambda d: set_path(d, "surface.P.value_target_l", 80), "class P"),
        (
            "billiards_table",
            lambda d: set_path(d, "surface.D.value_target_l", "charcoal"),
            "never a word",
        ),
        ("billiards_table", lambda d: set_path(d, "surface.D.pbr", "Velvet999"), "asset index"),
        (
            "workbench",
            lambda d: set_path(
                d,
                "surface.P",
                {"pbr": "Snow011", "value_target_l": 86, "roughness": 0.5, "tile_m": 1.6},
            ),
            "render-scale hazards",
        ),
        (
            "workbench",
            lambda d: set_path(
                d,
                "surface.D",
                {"pbr": "Concrete034", "value_target_l": 20, "roughness": 0.5, "tile_m": 2.2},
            ),
            "more than one stop",
        ),
        ("craft_table", lambda d: set_path(d, "surface.P.rgb", [200, 200, 200]), "has L*"),
        ("craft_table", lambda d: set_path(d, "surface.P.rgb", [232, 226, 200]), "chroma"),
        ("craft_table", lambda d: set_path(d, "surface.P.variation", 0.2), "variation"),
        ("craft_table", lambda d: set_path(d, "surface.D.roughness", 0.2), "roughness"),
        (
            "air_hockey_table",
            lambda d: d["surface"].update(
                C=copy.deepcopy(load(ENVIRONMENTS_DIR / "billiards_table.json")["surface"]["C"])
            ),
            "only allowed",
        ),
        ("billiards_table", lambda d: set_path(d, "board.rim", 0.3), "narrower"),
        ("billiards_table", lambda d: set_path(d, "board.surround_pbr", "Nope001"), "asset index"),
        ("billiards_table", lambda d: set_path(d, "frame_kit.0.type", "hedge"), "cue vocabulary"),
        (
            "theatre_stage",
            lambda d: d["frame_kit"].append(
                {
                    "type": "edge_strip",
                    "on": "board",
                    "sides": "all",
                    "width": 0.2,
                    "height": 0.1,
                    "rgb": [40, 40, 40],
                }
            ),
            "no board",
        ),
        ("billiards_table", lambda d: set_path(d, "frame_kit.0.rgb", [220, 60, 60]), "R3"),
        ("billiards_table", lambda d: d["props"][1].pop("drop_rule"), "drop_rule"),
        ("billiards_table", lambda d: set_path(d, "props.0.model", "mesh:cue"), "proc:<key>"),
        (
            "billiards_table",
            lambda d: set_path(d, "props.0.model", "proc:lightsaber"),
            "neither in",
        ),
        (
            "billiards_table",
            lambda d: set_path(d, "props.0.drop_rule", "sometimes"),
            "answer_hue_within_deg",
        ),
        (
            "billiards_table",
            lambda d: d["lighting"]["hdri_hints"].append("lythwood_lounge"),
            "warm",
        ),
        ("billiards_table", lambda d: set_path(d, "lighting.key_k", 3000), "key_k"),
        (
            "billiards_table",
            lambda d: set_path(d, "lighting.key_elevation_min", 30),
            "key_elevation_min",
        ),
        (
            "billiards_table",
            lambda d: set_path(d, "lighting.hdri_hints", ["mars_base"]),
            "not an indexed HDRI",
        ),
        ("billiards_table", _sun_on, "outdoor map"),
        (
            "parking_lot",
            lambda d: set_path(d, "lighting.sun_elevation_min", 20),
            "sun_elevation_min",
        ),
        ("parking_lot", lambda d: d["props"][0].update(min_out=0.2), ">= 1.0 out"),
        ("billiards_table", lambda d: set_path(d, "scale.frame_m", [5.0, 10.0]), "nominal frame"),
        ("billiards_table", lambda d: set_path(d, "scale.frame_m", [3.5, 1.0]), "frame_m"),
        (
            "billiards_table",
            lambda d: d["structure_bindings"].update({"rect|line": "billiard_ball"}),
            "is kind",
        ),
        (
            "billiards_table",
            lambda d: d["structure_bindings"].update({"rect|line": "hedge_wall"}),
            "not in the object registry",
        ),
        (
            "billiards_table",
            lambda d: d["structure_bindings"].update({"blob": "cushion_rail"}),
            "shape-class union",
        ),
        (
            "billiards_table",
            lambda d: d["object_classes"].append("unicorn"),
            "not in the object registry",
        ),
        ("workbench", lambda d: d.update(backdrop=None), "backdrop"),
        (
            "billiards_table",
            lambda d: d.update(backdrop={"class": "same_as_surface"}),
            "backdrop must be null",
        ),
        ("billiards_table", lambda d: d.update(mechanisms=[]), "mechanisms"),
        ("billiards_table", lambda d: d.update(views=["top_down", "drone"]), "views"),
        ("billiards_table", lambda d: d.update(coverage={"top_down": 0.82}), "coverage"),
        ("billiards_table", lambda d: d.update(wear=["Chalk Smudge"]), "wear"),
        (
            "kitchen_counter",
            lambda d: set_path(d, "variants.baking_tray.surface.P.value_target_l", 60),
            "class P",
        ),
        (
            "billiards_table",
            lambda d: d.update(provenance={"pbr": "guess", "models": []}),
            "provenance",
        ),
    ],
)
def test_broken_environment_fails(env_id: str, mutate, needle: str) -> None:
    failures = env_failures(env_id, mutate)
    assert any(needle in f for f in failures), failures


def test_environment_warnings(index) -> None:
    objects = vo.load_registry(OBJECTS_DIR)
    doc = copy.deepcopy(load(ENVIRONMENTS_DIR / "craft_table.json"))
    doc["surface"]["D"]["roughness"] = 0.4
    report = ve.validate_environment(doc, ENVIRONMENTS_DIR / "craft_table.json", index, objects)
    assert report.ok
    assert any("R5" in w for w in report.warnings), report.warnings


def test_validate_environments_cli(tmp_path: Path) -> None:
    good = tmp_path / "good"
    good.mkdir()
    (good / "billiards_table.json").write_text(
        (ENVIRONMENTS_DIR / "billiards_table.json").read_text()
    )
    argv = ["--asset-index", str(ASSET_INDEX), "--objects", str(OBJECTS_DIR)]
    assert ve.main([str(good), *argv]) == 0
    bad = tmp_path / "bad"
    bad.mkdir()
    broken = load(ENVIRONMENTS_DIR / "billiards_table.json")
    broken["surface"]["D"]["value_target_l"] = "dark"
    (bad / "billiards_table.json").write_text(json.dumps(broken))
    assert ve.main([str(bad), *argv]) == 1
    (tmp_path / "none").mkdir()
    assert ve.main([str(tmp_path / "none"), *argv]) == 2


# ------------------------------------------------------------------ card v2


@pytest.fixture()
def o15() -> dict[str, Any]:
    return load(V2_CARDS / "O-15.json")


@pytest.fixture()
def o22() -> dict[str, Any]:
    return load(V2_CARDS / "O-22.json")


def card_failures(
    card: dict[str, Any], family: str, mutate, registries: vc.Registries
) -> list[str]:
    edited = copy.deepcopy(card)
    mutate(edited)
    return vc.validate_card(edited, V2_CARDS / f"{family}.json", registries).failures


def test_v2_fixture_cards_validate(o15, o22, registries) -> None:
    for card, family in ((o15, "O-15"), (o22, "O-22")):
        report = vc.validate_card(card, V2_CARDS / f"{family}.json", registries)
        assert report.ok, report.failures
        assert any("pilot card" in w for w in report.warnings)
        # The only other warning the O-15 pilot carries is the LED in the puck on the white
        # top: the contrast predictor's call, not the validator's (SPEC §4.3 / §4.2).
        others = [w for w in report.warnings if "pilot card" not in w]
        assert all("contrast predictor" in w for w in others), others


def test_v2_dispatch_uses_the_repo_registries_by_default(o15) -> None:
    report = vc.validate_card(o15, V2_CARDS / "O-15.json")
    assert report.ok, report.failures
    report = vc.validate_card(o15)  # compile_plans calls it this way
    assert report.ok, report.failures


def test_v1_path_is_untouched() -> None:
    card = load(V1_CARD)
    report = vc.validate_card(card, V1_CARD)
    assert report.ok and report.warnings == []
    assert vc.validate_card(card).ok
    unknown = copy.deepcopy(card)
    unknown["schema"] = "bench500-card/v3"
    assert any("schema" in f for f in vc.validate_card(unknown, V1_CARD).failures)
    for path in sorted(REAL_CARDS.glob("*.json")):
        _card, report = vc.load_and_validate(path)
        assert report.ok, (path.name, report.failures)


@pytest.mark.parametrize(
    ("family", "mutate", "needle"),
    [
        (
            "O-15",
            lambda c: c["domains"][0].update(environment="snooker_hall"),
            "environment registry",
        ),
        ("O-15", lambda c: c["domains"][1].update(surface="C"), "not offered"),
        ("O-15", lambda c: c["domains"][1].update(surface="X"), "surface"),
        ("O-15", lambda c: c["domains"][0].update(camera="side"), "incompatible"),
        ("O-22", lambda c: c["domains"][0].update(camera="top_down"), "incompatible"),
        (
            "O-15",
            lambda c: c["domains"][1].update(environment="billiards_table", surface="C"),
            "repeats environment",
        ),
        (
            "O-15",
            lambda c: c["domains"][0]["element_map"][0].update(object="cue_ball"),
            "not in the object registry",
        ),
        (
            "O-15",
            lambda c: c["domains"][0]["element_map"][0].update(object="cookie_kit"),
            "is a kit",
        ),
        (
            "O-15",
            lambda c: c["domains"][0]["element_map"][1].update(kit="billiard_ball"),
            "exactly one of object / kit",
        ),
        (
            "O-15",
            lambda c: (
                c["domains"][0]["element_map"][1].pop("object"),
                c["domains"][0]["element_map"][1].update(kit="billiard_ball"),
            ),
            "not a kit",
        ),
        (
            "O-15",
            lambda c: c["domains"][0]["element_map"][1].update(scale_anchor=True),
            "scale anchors",
        ),
        (
            "O-15",
            lambda c: c["domains"][0]["element_map"][0].update(scale_anchor=False),
            "scale anchors",
        ),
        ("O-15", lambda c: c["domains"][0]["element_map"][0].update(archetype="ball"), "v1 keys"),
        (
            "O-15",
            lambda c: c["domains"][0]["structure_map"].update(e_box_wall="table_rail"),
            "structure_bindings value",
        ),
        (
            "O-15",
            lambda c: c["domains"][0]["structure_map"].update(e_ball="cushion_rail"),
            "one route",
        ),
        (
            "O-15",
            lambda c: c["domains"][0]["structure_map"].update(e_nope="cushion_rail"),
            "resolve",
        ),
        (
            "O-15",
            lambda c: c["domains"][0].update(structure_map="the cushions form the box"),
            "structure_map must be an object",
        ),
        (
            "O-15",
            lambda c: c["domains"][0]["element_map"].append(
                {"element": "e_box_wall", "object": "rod", "colour_rule": "free"}
            ),
            "structure",
        ),
        (
            "O-15",
            lambda c: c["domains"][0]["element_map"][0].update(
                overrides={"size_m.diameter_mm": 57}
            ),
            "does not resolve",
        ),
        ("O-15", lambda c: c["domains"][0].update(variant="snooker"), "not declared"),
        (
            "O-15",
            lambda c: c["domains"][0]["element_map"][1].update(colour_rule="free"),
            "answer-bearing",
        ),
        (
            "O-15",
            lambda c: (
                c["domains"][0]["element_map"][1].pop("object"),
                c["domains"][0]["element_map"][1].update(kit="cookie_kit"),
            ),
            "no member for shape classes",
        ),
        (
            "O-15",
            lambda c: c["domains"][0]["element_map"][3].update(scale_anchor=True),
            "scale_anchor on a",
        ),
        ("O-15", lambda c: c["domains"].pop(), "want at least 2"),
        ("O-15", lambda c: c["domains"][1].update(index=0), "exactly once"),
        ("O-15", lambda c: c["domains"][1].update(key="o15_billiards_green_cloth"), "duplicated"),
        ("O-15", lambda c: c["domains"][1].update(key="air_hockey"), "not prefixed"),
        ("O-15", lambda c: c["domains"][0].update(lighting={"mood": "warm"}), "lighting"),
        ("O-15", lambda c: c["elements"][0].update(role="hero"), "roles vocab"),
        (
            "O-22",
            lambda c: c["domains"][0]["element_map"][0].update(object="led_sign"),
            "scale_anchor on a",
        ),
    ],
)
def test_v2_rule_violations_fail(family: str, mutate, needle: str, registries) -> None:
    card = load(V2_CARDS / f"{family}.json")
    failures = card_failures(card, family, mutate, registries)
    assert any(needle in f for f in failures), failures


def test_v2_background_is_never_mapped(o22, registries) -> None:
    def mutate(c: dict[str, Any]) -> None:
        c["domains"][0]["element_map"].append(
            {"element": "e_background", "object": "label_card", "colour_rule": "free"}
        )

    failures = card_failures(o22, "O-22", mutate, registries)
    assert any("background element" in f for f in failures), failures


def test_v2_marks_only_domain_needs_no_anchor(o15, registries) -> None:
    def mutate(c: dict[str, Any]) -> None:
        domain = c["domains"][0]
        domain["element_map"] = [e for e in domain["element_map"] if e["element"] != "e_ball"]

    report_failures = card_failures(o15, "O-15", mutate, registries)
    assert not any("scale anchors" in f for f in report_failures), report_failures


def test_v2_warnings(o15, registries) -> None:
    edited = copy.deepcopy(o15)
    edited["domains"][0]["world"] = "pool hall"
    edited["domains"][0]["element_map"][0]["object"] = "stage_crate"
    report = vc.validate_card(edited, V2_CARDS / "O-15.json", registries)
    assert report.ok, report.failures
    assert any("v1 keys" in w for w in report.warnings)
    assert any("not registered for environment" in w for w in report.warnings)
    edited["domains"][0]["element_map"][0]["overrides"] = {"size_m.nominal": "big"}
    report = vc.validate_card(edited, V2_CARDS / "O-15.json", registries)
    assert any("changes the field's type" in w for w in report.warnings)


def test_v2_camera_must_be_offered_by_the_environment(o22, registries) -> None:
    def mutate(c: dict[str, Any]) -> None:
        # theatre_stage offers oblique_low; a made-up registry without it must refuse it.
        c["domains"][1]["camera"] = "oblique_low"

    narrowed = vc.Registries(
        objects=registries.objects,
        environments={
            k: (dict(v, views=["top_down", "side"]) if k == "theatre_stage" else v)
            for k, v in registries.environments.items()
        },
    )
    failures = card_failures(o22, "O-22", mutate, narrowed)
    assert any("not a view" in f for f in failures), failures
    assert card_failures(o22, "O-22", mutate, registries) == []


def test_validate_cards_cli_with_v2_registries(tmp_path: Path, o15) -> None:
    good = tmp_path / "good"
    good.mkdir()
    (good / "O-15.json").write_text(json.dumps(o15))
    argv = ["--objects", str(OBJECTS_DIR), "--environments", str(ENVIRONMENTS_DIR)]
    assert vc.main([str(good), *argv]) == 0
    assert vc.main([str(good), *argv, "--strict"]) == 1  # the pilot-card warning
    bad = tmp_path / "bad"
    bad.mkdir()
    broken = copy.deepcopy(o15)
    broken["domains"][0]["environment"] = "moon"
    (bad / "O-15.json").write_text(json.dumps(broken))
    assert vc.main([str(bad), *argv]) == 1
    # A v2 key reused by a second card fails across cards, as in v1.
    other = copy.deepcopy(o15)
    other["family"] = "O-16"
    for domain in other["domains"]:
        domain["key"] = domain["key"].replace("o15_", "o16_")
    other["domains"][0]["key"] = "o15_billiards_green_cloth"
    (good / "O-16.json").write_text(json.dumps(other))
    assert vc.main([str(good), *argv]) == 1


def test_resolve_override() -> None:
    doc = {"size_m": {"nominal": 0.05}, "colour": {"finish": "satin"}}
    assert vc.resolve_override(doc, "size_m.nominal") == (True, 0.05)
    assert vc.resolve_override(doc, "colour.finish") == (True, "satin")
    assert vc.resolve_override(doc, "colour.gloss") == (False, None)
    assert vc.resolve_override(doc, "size_m.nominal.x") == (False, None)
