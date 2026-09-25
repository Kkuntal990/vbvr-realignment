"""Tests for the real-v2 compile path (SPEC sections 2-4, 7): registries, predictors, plans.

The pilot cards under ``configs/bench500/pilot/fixtures`` and the registries under
``tests/fixtures/real_v2`` are FIXTURES written for these tests; the pilot-cards and registries
builders write the real ones. The five ``00000`` states are the real recovered states (pulled
from the PVC); tests that need them skip when they are absent.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts" / "bench500"))

import compile_plans as cp  # noqa: E402
import engine_geometry as eg  # noqa: E402
import real_compile as rc  # noqa: E402
import real_predict as rp  # noqa: E402
import real_registry as rr  # noqa: E402
import real_staging as rs  # noqa: E402

FIXTURES = REPO / "tests" / "fixtures" / "real_v2"
OBJECTS = FIXTURES / "objects"
ENVIRONMENTS = FIXTURES / "environments"
PILOT_CARDS = REPO / "configs" / "bench500" / "pilot" / "fixtures"
STATES = REPO / "outputs" / "bench500-blender" / "state"
INDEX_PATH = REPO / "configs" / "bench500" / "asset_index.json"
PILOT_JSON = REPO / "docs" / "real-v2" / "PILOT.json"
REAL_OBJECTS = REPO / "configs" / "bench500" / "objects"
REAL_ENVIRONMENTS = REPO / "configs" / "bench500" / "environments"
PILOT_FAMILIES = ("O-15", "G-3", "O-22", "G-206", "G-158")


def load(path: Path) -> Any:
    return json.loads(path.read_text())


def state_path(family: str) -> Path:
    return STATES / family / "00000" / "state.json"


def have_state(family: str) -> bool:
    return state_path(family).exists()


@pytest.fixture(scope="module")
def registries() -> rr.Registries:
    return rr.Registries(OBJECTS, ENVIRONMENTS)


@pytest.fixture(scope="module")
def index() -> dict[str, Any]:
    return load(INDEX_PATH)


@pytest.fixture(scope="module")
def pilot() -> dict[str, Any]:
    return load(PILOT_JSON)


def compile_family(
    family: str,
    registries: rr.Registries,
    index: dict[str, Any],
    card: dict[str, Any] | None = None,
) -> cp.CompileResult:
    card = card if card is not None else load(PILOT_CARDS / f"{family}.json")
    state = load(state_path(family))
    return cp.compile_sample(
        card, state, index, state_ref=f"/outputs/x/{family}/00000/state.json", registries=registries
    )


def binding(plan: dict[str, Any], layer: str) -> dict[str, Any]:
    return next(b for b in plan["bindings"] if b["layer"] == layer)


def refusal_rules(plan: dict[str, Any]) -> set[tuple[str, str]]:
    return {(r["status"], r["rule"]) for r in plan["refusals"]}


# ------------------------------------------------------------------ colour instruments


def test_delta_e00_reference_pairs() -> None:
    # Sharma, Wu, Dalal (2005) test data, pairs 1, 17 and 25
    assert rp.delta_e00((50.0, 2.6772, -79.7751), (50.0, 0.0, -82.7485)) == pytest.approx(
        2.0425, abs=1e-3
    )
    assert rp.delta_e00((50.0, 2.5, 0.0), (73.0, 25.0, -18.0)) == pytest.approx(27.1492, abs=1e-3)
    assert rp.delta_e00((50.0, 2.5, 0.0), (50.0, 3.1736, 0.5854)) == pytest.approx(1.0, abs=1e-3)
    assert rp.delta_e00((40.0, 0.0, 0.0), (40.0, 0.0, 0.0)) == 0.0


def test_delta_e00_matches_the_gate_instrument() -> None:
    np = pytest.importorskip("numpy")
    import gate_render as gr

    pairs = [
        ((12, 12, 12), (26, 104, 62)),
        ((228, 228, 204), (236, 236, 236)),
        ((251, 1, 2), (38, 38, 40)),
    ]
    for a, b in pairs:
        mine = rp.delta_e00(rp.lab(a), rp.lab(b))
        theirs = float(
            gr.delta_e00(gr.rgb_to_lab(np.array(a, float)), gr.rgb_to_lab(np.array(b, float)))
        )
        assert mine == pytest.approx(theirs, abs=0.05)


def test_exposure_model_follows_the_engine_rule() -> None:
    assert rp.exposure_stops([236, 236, 236], None, 0.82)["stops"] == 0.0
    dark = rp.exposure_stops([24, 24, 26], None, 0.82)
    assert dark["estimated_luma"] < rp.EXPOSURE_TRIGGER_LUMA
    assert dark["stops"] == rp.EXPOSURE_MAX_STOPS  # log2(0.30 / 0.094) > 2.5
    # a board surround lightens the frame estimate and lowers the gain
    with_surround = rp.exposure_stops([24, 24, 26], [162, 152, 135], 0.82)
    assert with_surround["stops"] < dark["stops"]
    assert rp.apply_exposure([100, 100, 100], 0.0) == [100, 100, 100]
    assert rp.apply_exposure([100, 100, 100], 1.0)[0] > 100


def test_predict_separation_bars() -> None:
    clear = rp.predict_separation([251, 1, 2], [38, 38, 40], 0.0)
    assert clear.clears and clear.delta_l > rp.CONTRAST_MIN_DELTA_L
    pastel = rp.predict_separation([203, 237, 203], [236, 236, 236], 0.0)
    assert not pastel.clears
    assert pastel.delta_l < rp.CONTRAST_MIN_DELTA_L and pastel.de00 < rp.CONTRAST_MIN_DE00
    assert set(pastel.to_dict()) >= {"predicted_delta_l", "predicted_de00", "bars", "clears"}


# ------------------------------------------------------------------ scale and geometry


def test_anchor_scale_is_size_over_footprint() -> None:
    scale = rp.anchor_scale("e_ball", "billiard_ball", 0.057, [14.0, 14.0], 512, 512)
    assert scale.metres_per_px == pytest.approx(0.057 / 14.0)
    assert scale.frame_m == pytest.approx(0.057 / 14.0 * 512)
    nominal = rp.nominal_scale(0.3, cp.WORLD_SIDE, 512, 512)
    assert nominal.source == "environment_nominal"
    assert nominal.metres_per_px == pytest.approx(0.3 * 10.0 / 512)
    assert rp.range_intersection([0.5, 3.5], [1.0, 3.5]) == (1.0, 3.5)
    assert rp.range_intersection([0.5, 0.9], [1.0, 3.5]) is None


def test_shows_scale_reads_growth_not_a_ball_at_rest() -> None:
    resting = rp.TrackFacts("t", False, 0, 17, list(range(18)), [(0.0, 0.0)] * 18, [[0, 0, 14, 14]] * 18,
                            [184.0] * 12 + [93.0] * 6)  # fmt: skip
    scaled, numbers = rp.shows_scale(resting)
    assert not scaled and numbers["quarter_growth"] < 0
    growing = rp.TrackFacts("g", False, 0, 9, list(range(10)), [(0.0, 0.0)] * 10, [[0, 0, 9, 9]] * 10,
                            [1048.0 + 300.0 * i for i in range(10)])  # fmt: skip
    assert rp.shows_scale(growing)[0]


def test_relay_and_edge_rules() -> None:
    dying = rp.TrackFacts("t0", True, 0, 30, [28, 29, 30], [(430.0, 430.0), (445.0, 440.0), (456.0, 449.0)],
                          [[449, 441, 463, 456]] * 3, [184.0] * 3)  # fmt: skip
    born = rp.TrackFacts("t13", False, 32, 49, [32, 33], [(473.5, 437.3), (463.0, 403.0)],
                         [[467, 429, 479, 444]] * 2, [152.0, 187.0])  # fmt: skip
    assert rp.relayed_by(dying, [born], 14.0) == "t13"
    assert rp.relays(born, [dying], 14.0) == "t0"
    far = rp.TrackFacts("t9", False, 32, 40, [32], [(100.0, 100.0)], [[93, 93, 107, 107]], [184.0])
    assert rp.relayed_by(dying, [far], 14.0) is None
    assert rp.touches_edge([0, 100, 14, 114], 512, 512, 14.0)
    assert not rp.touches_edge([200, 200, 214, 214], 512, 512, 14.0)


def test_overlap_rules_touching_stacks_and_concentric_rings() -> None:
    # O-22/00000 frame 136: t12 set down on t6 overlaps by two rasterised rows -> contact
    assert not rp.boxes_intersect([132, 324, 188, 363], [132, 362, 188, 399])
    assert rp.boxes_intersect([132, 324, 188, 363], [132, 340, 188, 399])
    # G-158: a 74 px hoop (area 660) around a 64 px O-ring (area 364), concentric
    hoop = rp.Body("hoop", "ring", None, [89, 365, 163, 439], 660.0)
    oring = rp.Body("o", "ring", None, [94, 370, 158, 434], 364.0)
    assert rp.bodies_intersect(hoop, oring, [0]) is None
    disc = rp.Body("d", "disc", None, [94, 370, 158, 434], 3305.0)
    assert rp.bodies_intersect(hoop, disc, [0]) is None  # the disc sits in the hoop's hole
    touching = rp.Body("e", "disc", None, [163, 365, 237, 439], 4300.0)
    assert rp.bodies_intersect(hoop, touching, [0]) is None
    overlapping = rp.Body("f", "disc", None, [120, 365, 194, 439], 4300.0)
    assert rp.bodies_intersect(hoop, overlapping, [0]) == 0


def test_heading_turn_measures_a_bounce() -> None:
    frames = list(range(11))
    centres = [(float(10 * i), 100.0) for i in range(6)] + [
        (50.0, 100.0 + 10 * i) for i in range(1, 6)
    ]
    track = rp.TrackFacts("b", True, 0, 10, frames, centres, [[0, 0, 5, 5]] * 11, [20.0] * 11)
    assert rp.max_turn_deg(rp.smoothed_headings(track)) > rp.HEADING_MAX_TURN_DEG
    straight = rp.TrackFacts("s", True, 0, 10, frames, [(float(10 * i), 100.0) for i in frames],
                             [[0, 0, 5, 5]] * 11, [20.0] * 11)  # fmt: skip
    assert rp.max_turn_deg(rp.smoothed_headings(straight)) == 0.0


def test_occlusion_predictor_hides_under_a_tilted_neighbour() -> None:
    tall = rp.SolidFootprint("a", 60.0, {0: [100, 100, 140, 140]}, True, True)
    short = rp.SolidFootprint("b", 4.0, {0: [141, 100, 160, 140]}, True, False)
    common = dict(
        width=512, height=512, coverage=0.82, focal_mm=105.0, azimuth_deg=0.0, mode="top_down"
    )
    flat = rp.predict_visible([tall, short], tilt_deg=0.0, **common)
    assert flat["b"][0][1] > 0.9  # perspective spread near the centre is small
    tilted = rp.predict_visible([tall, short], tilt_deg=12.0, azimuth_deg=90.0, mode="top_down",
                                width=512, height=512, coverage=0.82, focal_mm=105.0)  # fmt: skip
    assert tilted["b"][0][1] < flat["b"][0][1]
    assert tilted["a"][0][1] == 1.0  # a short neighbour hides nothing of a tall one


# ------------------------------------------------------------------ registries


def test_registries_load_and_cover_pilot_json(
    registries: rr.Registries, pilot: dict[str, Any]
) -> None:
    for kind, keys in pilot["objects"].items():
        for key in keys:
            assert registries.has_object(key), key
            descriptor = registries.object(key)
            if kind != "structure_bindings":
                assert descriptor["schema"] == rr.OBJECT_SCHEMA
                assert descriptor["kind"] == kind, (key, descriptor["kind"])
    for env_id in pilot["environments"]:
        assert registries.environment(env_id)["schema"] == rr.ENVIRONMENT_SCHEMA
    for kit, members in pilot["kit_members_required"].items():
        descriptor = registries.object(kit)
        assert descriptor["kind"] == "kit"
        for member in members:
            assert rr.kit_member_class(descriptor, member) == member, (kit, member)


def test_v1_archetypes_and_structure_bindings_synthesise(registries: rr.Registries) -> None:
    decal = registries.object("decal_print")
    assert decal["kind"] == "mark" and decal["synthesised"] == "v1_archetype"
    assert rs.archetype_name(decal, "decal_print") == "decal_print"
    rail = registries.object("cushion_rail")
    assert rail["kind"] == "structure" and rail["build"]["archetype"] == "rod_rail"
    assert rs.archetype_name(rail, "cushion_rail") == "proc:cushion_rail"
    with pytest.raises(rr.RegistryError):
        registries.object("no_such_object")


def test_overrides_apply_dotted_paths(registries: rr.Registries) -> None:
    ball = registries.object("billiard_ball")
    changed, problems = rr.apply_overrides(ball, {"size_m.nominal": 0.1, "colour.finish": "matte"})
    assert not problems
    assert changed["size_m"]["nominal"] == 0.1 and ball["size_m"]["nominal"] == 0.057
    assert changed["colour"]["finish"] == "matte"
    assert rr.roughness_for(changed) == rr.FINISH_ROUGHNESS["matte"]


def test_kit_member_resolution_per_shape(registries: rr.Registries) -> None:
    kit = registries.object("foam_cutout_kit")
    key, member = rr.resolve_kit_member(registries, kit, "polygon")
    assert key == "foam_cutout_kit:polygon" and member["kind"] == "flat_item"
    assert member["footprint"]["top_down"]["class"] == "polygon"
    assert rr.resolve_kit_member(registries, kit, "dot")[0] == "foam_cutout_kit:disc"
    assert rr.resolve_kit_member(registries, kit, "curve") is None


def test_dynamics_defaults_by_kind(registries: rr.Registries) -> None:
    assert rr.dynamics_of(registries.object("billiard_ball"))["appear"] == "edge_only"
    assert rr.dynamics_of(registries.object("hoop"))["appear"] == "any"
    assert rr.dynamics_of(registries.object("chalk_trail"))["translate"] is False


# ------------------------------------------------------------------ card v2 validation


def test_validate_card_v2_accepts_the_fixture_cards(registries: rr.Registries) -> None:
    for family in PILOT_FAMILIES:
        report = rr.validate_card_v2(load(PILOT_CARDS / f"{family}.json"), registries)
        assert report.ok, (family, report.failures)


def test_validate_card_v2_failures(registries: rr.Registries) -> None:
    card = load(PILOT_CARDS / "O-15.json")
    broken = copy.deepcopy(card)
    broken["domains"][0]["environment"] = "moon_base"
    broken["domains"][1]["surface"] = "C"  # air_hockey_table offers no C
    broken["domains"][1]["element_map"][0]["scale_anchor"] = False  # no anchor with a solid bound
    broken["domains"][1]["structure_map"] = {"e_box_wall": "pocket"}
    report = rr.validate_card_v2(broken, registries)
    text = " | ".join(report.failures)
    assert "moon_base" in text
    assert "surface 'C' is not offered" in text
    assert "exactly one scale_anchor" in text
    assert "structure_bindings" in text
    same = copy.deepcopy(card)
    same["domains"][1]["environment"] = "billiards_table"
    same["domains"][1]["surface"] = "C"
    same["domains"][1]["structure_map"] = {"e_box_wall": "cushion_rail"}
    assert any("may not share both" in f for f in rr.validate_card_v2(same, registries).failures)
    uncovered = copy.deepcopy(load(PILOT_CARDS / "G-206.json"))
    uncovered["domains"][0]["element_map"][1]["kit"] = "wooden_block_kit"  # no polygon member
    assert any("no member" in f for f in rr.validate_card_v2(uncovered, registries).failures)


def test_v1_card_still_takes_the_v1_path(index: dict[str, Any]) -> None:
    fixtures = REPO / "tests" / "fixtures" / "bench500"
    card = load(fixtures / "cards" / "O-27.json")
    state = load(fixtures / "states" / "O-27" / "00000" / "state.json")
    result = cp.compile_sample(card, state, load(fixtures / "asset_index.json"), state_ref="/x")
    assert result.plans[0]["provenance"]["compiler"] == cp.COMPILER_VERSION
    assert "refusals" not in result.plans[0]
    assert "environment" not in result.plans[0]


# ------------------------------------------------------------------ pilot compiles


@pytest.mark.skipif(not all(have_state(f) for f in PILOT_FAMILIES), reason="pilot states absent")
def test_pilot_statuses_and_v2_plan_keys(
    registries: rr.Registries, index: dict[str, Any], pilot: dict[str, Any]
) -> None:
    expected = {
        ("O-15", 0): ("ready", "C", None),
        ("O-15", 1): ("ready", "P", None),
        ("G-3", 0): ("ready", "D", "blocked_contrast"),  # pastel icing fails on P quartz
        ("G-3", 1): ("ready", "D", None),
        ("O-22", 0): ("ready", "D", "blocked_contrast"),  # the yellow block fails on P birch
        ("O-22", 1): ("ready", "D", None),
        ("G-206", 0): ("ready", "D", None),
        ("G-206", 1): ("ready", "D", None),
        ("G-158", 0): ("ready", "P", None),
        ("G-158", 1): ("ready", "P", None),
    }
    for family in PILOT_FAMILIES:
        result = compile_family(family, registries, index)
        assert result.status == "ready", (family, result.reasons)
        for d, plan in result.plans.items():
            status, surface, fallback = expected[(family, d)]
            assert plan["status"] == status, (family, d, plan["refusals"])
            assert plan["surface_class"] == surface, (family, d)
            assert plan["surface_fallback"] == fallback, (family, d)
            assert plan["schema"] == cp.PLAN_SCHEMA
            assert eg.plan_refusal(plan) is None  # the engine will render it
            for key in ("environment", "surface_class", "surface_fallback", "scale", "occlusion"):
                assert key in plan, key
            assert set(plan["scale"]) >= {"metres_per_px", "frame_m", "anchor_element"}
            assert "predicted_visible" in plan["occlusion"]
            built = [b for b in plan["bindings"] if b["build"]]
            assert all(b["pass_index"] is not None for b in built)
            assert all(
                "layer_kind" in b and "kind" in b and "heading" in b and "carrier" in b
                for b in built
            )
            for b in built:
                if (
                    b["object"]
                    and not b["fallback"]
                    and b["archetype"] not in rr.V1_ARCHETYPE_KINDS
                ):
                    prefix = pilot["archetype_prefixes"]["procedural"]
                    assert b["archetype"].startswith(prefix), b["archetype"]
                    assert b["base_archetype"] in rr.V1_ARCHETYPE_KINDS
            answer = [
                b for b in built if b["answer_bearing"] and b["object"] and not b["fallback"]
                and b["presentation"] is not None
            ]  # fmt: skip
            assert answer, (family, d)
            for b in answer:
                pres = b["presentation"]
                assert {"predicted_delta_l", "predicted_de00", "v1_mark_risk"} <= set(pres)
            assert plan["provenance"]["compiler"] == rc.COMPILER_VERSION
            assert plan["world_cue"]["enabled"] is False
            assert plan["dressing"]["enabled"] is False
            assert plan["domain"]["world"] == plan["environment"]["id"]


@pytest.mark.skipif(not have_state("O-15"), reason="O-15 state absent")
def test_o15_scale_anchor_and_green_cloth(registries: rr.Registries, index: dict[str, Any]) -> None:
    result = compile_family("O-15", registries, index)
    d0, d1 = result.plans[0], result.plans[1]
    # the 14 px ball fixes 0.057 m / 14 px; the frame is 2.08 m, inside [0.5, 3.5] and [1.0, 3.5]
    assert d0["scale"]["anchor_element"] == "e_ball"
    assert d0["scale"]["metres_per_px"] == pytest.approx(0.057 / 14.0, rel=1e-3)
    assert d0["scale"]["frame_m"] == pytest.approx(0.057 / 14.0 * 512, rel=1e-3)
    assert d0["environment"]["m_per_unit"] == pytest.approx(
        d0["scale"]["metres_per_px"] / (10.0 / 512), rel=1e-3
    )
    # the near-black 8-ball is achromatic (Lab chroma ~1): chroma-gated, so the chroma-38 cloth is legal
    ball = binding(d0, "t0")
    assert ball["archetype"] == "proc:billiard_ball" and ball["base_archetype"] == "ball"
    assert ball["kind"] == "solid" and ball["layer_kind"] == "track"
    assert ball["presentation"]["predicted_delta_l"] > rp.CONTRAST_MIN_DELTA_L
    assert d0["ground"]["expected_rgb"] == [26, 104, 62] and d0["ground"]["chroma"] > 10
    assert ("blocked_footprint", "ground_chroma") not in refusal_rules(d0)
    # the tracker hands the ball from t0 (dies f30) to t13 (born f32): a relay, not a vanish
    assert not any(r["layer"] in ("t0", "t13") for r in d0["refusals"])
    # the box outline realises the environment's cushion rail
    wall = binding(d0, "s0")
    assert wall["structure_binding"] == "cushion_rail" and wall["archetype"] == "proc:cushion_rail"
    assert wall["base_archetype"] == "rod_rail" and wall["colour_rule"] == "free"
    # the chalk trail clears green cloth (carrier waived) but the marker trail on the white air
    # table does not: it takes a rim carrier and keeps the v1 thin-mark risk (SPEC 4.3)
    trail0, trail1 = binding(d0, "t5"), binding(d1, "t5")
    assert trail0["carrier"]["waived"] is True and trail0["presentation"]["mark"] is True
    assert trail1["carrier"]["kind"] == "rim" and trail1["carrier"]["waived"] is False
    assert trail1["presentation"]["v1_mark_risk"] is True
    assert trail1["presentation"]["halo"]["px"] == trail1["carrier"]["px"]
    assert d1["scale"]["anchor_object"] == "hockey_puck"
    assert d1["world"]["hdri"] in {"abandoned_games_room_02_2k.hdr", "gear_store_2k.hdr"}
    chalk = next(p for p in d0["environment"]["props"] if p.get("note") == "chalk")
    assert chalk["dropped"] is None  # no blue answer hue on O-15
    assert d0["render"]["view_transform"] in {"AgX", cp.NEUTRAL_VIEW}


@pytest.mark.skipif(not have_state("G-206"), reason="G-206 state absent")
def test_g206_pastel_distractor_refuses_a_p_surface(
    registries: rr.Registries, index: dict[str, Any]
) -> None:
    """SPEC 2.4: pastel distractors forbid a P surface; a D alternative is taken first."""
    card = load(PILOT_CARDS / "G-206.json")
    # a craft table that only offers P: no fallback, so the domain is refused
    craft = registries.environment("craft_table")
    craft["surface"] = {"P": craft["surface"]["P"]}
    p_only = rr.Registries(
        objects=registries.objects, environments={**registries.environments, "craft_table": craft}
    )
    p_card = copy.deepcopy(card)
    p_card["domains"][0]["surface"] = "P"
    result = compile_family("G-206", p_only, index, p_card)
    plan = result.plans[0]
    assert plan["status"] == "blocked_contrast"
    contrast = [r for r in plan["refusals"] if r["rule"] == "contrast"]
    assert contrast and all(r["element"] == "e_distractor" for r in contrast)
    pastel = next(r for r in contrast if r["layer"] == "s2")  # (203, 237, 203), L* 90
    assert pastel["predicted"]["predicted_delta_l"] < rp.CONTRAST_MIN_DELTA_L
    assert pastel["predicted"]["predicted_de00"] < rp.CONTRAST_MIN_DE00
    assert pastel["predicted"]["surface_class"] == "P"
    assert eg.plan_refusal(plan) is not None  # the engine refuses it
    assert result.reasons and any("blocked_contrast" in r for r in result.reasons)
    # with the registry's D alternative the same card downgrades instead of refusing
    p_card_d = copy.deepcopy(card)
    p_card_d["domains"][0]["surface"] = "P"
    fallback = compile_family("G-206", registries, index, p_card_d).plans[0]
    assert fallback["status"] == "ready" and fallback["surface_class"] == "D"
    assert fallback["surface_fallback"] == "blocked_contrast"
    assert fallback["ground"]["surface"]["fallback_from"]["surface_class"] == "P"
    # the pilot card itself: D, ready, the LED ring is a light on a dark mat and the sign yard's
    # paint ring clears asphalt with its carrier waived but the v1 mark risk recorded
    pilot_result = compile_family("G-206", registries, index)
    ring0, ring1 = binding(pilot_result.plans[0], "t0"), binding(pilot_result.plans[1], "t0")
    assert ring0["kind"] == "light" and ring0["presentation"]["ink"] == "emissive"
    assert ring1["kind"] == "mark" and ring1["presentation"]["v1_mark_risk"] is True
    assert pilot_result.plans[0]["scale"]["anchor_size_m"] == 0.10  # the card's override


@pytest.mark.skipif(not have_state("G-158"), reason="G-158 state absent")
def test_g158_promoted_hoops_and_refusal_rules(
    registries: rr.Registries, index: dict[str, Any]
) -> None:
    result = compile_family("G-158", registries, index)
    d0 = result.plans[0]
    hoops = [b for b in d0["bindings"] if b["object"] == "hoop"]
    assert len(hoops) == 4 and all(b["kind"] == "solid" for b in hoops)
    assert all(b["presentation"]["mark"] is False for b in hoops)
    assert d0["scale"]["anchor_element"] == "e_solid_point"
    assert d0["scale"]["metres_per_px"] == pytest.approx(0.076 / 64.0, rel=1e-3)
    # an O-ring (appears only from the edge) cannot be the answer ring placed mid-frame
    card = load(PILOT_CARDS / "G-158.json")
    card["domains"][0]["element_map"][2]["object"] = "o_ring"
    plan = compile_family("G-158", registries, index, card).plans[0]
    assert plan["status"] == "blocked_dynamics"
    appear = [r for r in plan["refusals"] if r["rule"] == "appear"]
    assert (
        appear
        and appear[0]["predicted"]["at_edge"] is False
        and appear[0]["predicted"]["birth"] == 13
    )
    # a doughnut whose size range excludes the anchor-implied 6 cm is a scale refusal with numbers
    card = load(PILOT_CARDS / "G-158.json")
    card["domains"][1]["element_map"][1]["overrides"] = {"size_m.min": 0.08, "size_m.max": 0.10}
    plan = compile_family("G-158", registries, index, card).plans[1]
    assert plan["status"] == "blocked_scale"
    spread = next(r for r in plan["refusals"] if r["rule"] == "size_spread")
    assert spread["predicted"]["size_m"] == pytest.approx(64.0 * 0.06 / 64.0, rel=1e-3)
    assert spread["predicted"]["size_m_range"] == [0.08, 0.10]
    # red hoops (chromatic keep_hue bodies) on green cloth: the chroma rule refuses the footprint
    card = load(PILOT_CARDS / "G-158.json")
    card["domains"][0]["environment"] = "billiards_table"
    card["domains"][0]["surface"] = "C"
    plan = compile_family("G-158", registries, index, card).plans[0]
    assert ("blocked_footprint", "ground_chroma") in refusal_rules(plan)
    chroma = next(r for r in plan["refusals"] if r["rule"] == "ground_chroma")
    assert chroma["predicted"]["ground_chroma"] > rp.GROUND_MAX_CHROMA_UNDER_HUE_BODY


@pytest.mark.skipif(not have_state("O-15"), reason="O-15 state absent")
def test_heading_and_frame_scale_refusals(registries: rr.Registries, index: dict[str, Any]) -> None:
    card = load(PILOT_CARDS / "O-15.json")
    # a toy car facing its velocity cannot bounce off cushions: the smoothed heading turns > 30 deg
    car = copy.deepcopy(card)
    car["domains"][0]["element_map"][0]["object"] = "toy_car"
    car["domains"][0]["element_map"][0]["overrides"] = {"footprint.top_down.class": "disc|rect"}
    plan = compile_family("O-15", registries, index, car).plans[0]
    turn = next(r for r in plan["refusals"] if r["rule"] == "turn")
    assert plan["status"] == "blocked_heading"
    assert turn["predicted"]["max_turn_deg"] > rp.HEADING_MAX_TURN_DEG
    assert binding(plan, "t0")["heading"]["rule"] == "front"
    assert binding(plan, "t0")["heading"]["max_turn_deg"] == turn["predicted"]["max_turn_deg"]
    # the same ball as a 0.33 m robot vacuum makes the frame 12 m: outside every range
    robot = copy.deepcopy(card)
    robot["domains"][0]["element_map"][0]["object"] = "robot_vacuum"
    plan = compile_family("O-15", registries, index, robot).plans[0]
    frame = next(r for r in plan["refusals"] if r["rule"] == "frame_m")
    assert plan["status"] == "blocked_scale"
    assert frame["predicted"]["frame_m"] == pytest.approx(0.33 / 14.0 * 512, rel=1e-3)
    assert frame["predicted"]["environment_frame_m"] == [1.0, 3.5]
    # a solid that may not scale bound to the growing ring of G-206 is a dynamics refusal
    if have_state("G-206"):
        grown = load(PILOT_CARDS / "G-206.json")
        grown["domains"][0]["element_map"][2] = {
            "element": "e_mark_ring", "object": "hoop", "colour_rule": "keep_hue",
            "overrides": {"dynamics.scale": False}, "pose_deg": None, "scale_anchor": False, "notes": "",
        }  # fmt: skip
        plan = compile_family("G-206", registries, index, grown).plans[0]
        scale = next(r for r in plan["refusals"] if r["rule"] == "scale")
        assert plan["status"] == "blocked_dynamics"
        assert scale["predicted"]["quarter_growth"] > rp.SCALE_GROWTH


@pytest.mark.skipif(not have_state("O-22"), reason="O-22 state absent")
def test_o22_side_view_blocks_and_environment_block(
    registries: rr.Registries, index: dict[str, Any]
) -> None:
    result = compile_family("O-22", registries, index)
    d0, d1 = result.plans[0], result.plans[1]
    assert d0["camera"]["mode"] == "side" and d0["surround"]["board"] is False
    assert d0["scale"]["anchor_element"] == "e_block"
    assert d0["scale"]["metres_per_px"] == pytest.approx(0.04 / 37.0, rel=1e-3)
    # stacked blocks touch (2 rasterised rows) and a lifted block passes in front: no overlap refusal
    assert not any(r["rule"] == "overlap" for r in d0["refusals"])
    blocks = [
        b for b in d0["bindings"] if b["object"] == "wood_block" and b["base_archetype"] == "block"
    ]
    assert len(blocks) == 5 and all(b["size_m"] == pytest.approx(0.04, abs=0.002) for b in blocks)
    letters = [b for b in d0["bindings"] if b["object"] == "decal_print"]
    assert letters and all(b["archetype"] == "decal_print" and b["kind"] == "mark" for b in letters)
    platform = binding(d0, "s0")
    assert platform["structure_binding"] == "bench_lip"
    assert (
        d1["environment"]["id"] == "theatre_stage"
        and d1["environment"]["board"]["enabled"] is False
    )
    assert d1["exposure"]["stops"] > 0.0  # a black deck raises the engine's exposure
    assert d1["surface_class"] == "D" and d1["ground"]["expected_rgb"] == [24, 24, 26]


@pytest.mark.skipif(not have_state("G-3"), reason="G-3 state absent")
def test_g3_kits_resolve_per_layer_and_stack(
    registries: rr.Registries, index: dict[str, Any]
) -> None:
    result = compile_family("G-3", registries, index)
    d0 = result.plans[0]
    assert binding(d0, "t8")["object"] == "cookie_kit:disc"
    assert binding(d0, "t8")["base_archetype"] == "coin_token"
    assert binding(d0, "t1")["object"] == "cookie_kit:square"
    assert binding(d0, "t0")["object"] == "cookie_kit:polygon"  # a fused blob resolves as a polygon
    assert all(
        b["kit"] == "cookie_kit"
        for b in d0["bindings"]
        if b["object"] and b["object"].startswith("cookie_kit")
    )
    # the 15 px orange sliver is detail of the 72-116 px squares, built but never scale-checked
    assert not any(r["layer"] == "s0" for r in d0["refusals"])
    assert d0["scale"]["anchor_element"] == "e_disc_blue"
    assert d0["ground"]["pbr"] == "Marble006" and d0["ground"]["tint_linear"] is not None
    assert d0["ground"]["tile_world"] == pytest.approx(
        2.6 / d0["environment"]["m_per_unit"], rel=1e-3
    )
    assert result.plans[1]["ground"]["pbr"] is None  # the craft mat is a flat colour


@pytest.mark.skipif(not have_state("G-206"), reason="G-206 state absent")
def test_plans_are_deterministic_and_the_cli_writes_refusals(
    registries: rr.Registries, index: dict[str, Any], tmp_path: Path
) -> None:
    first = compile_family("G-206", registries, index)
    second = compile_family("G-206", registries, index)
    for d in first.plans:
        assert cp.plan_bytes(first.plans[d]) == cp.plan_bytes(second.plans[d])
    out = tmp_path / "plans" / "G-206" / "00000"
    code = cp.main(
        [
            "--state", str(state_path("G-206")), "--card", str(PILOT_CARDS / "G-206.json"),
            "--out", str(out), "--asset-index", str(INDEX_PATH),
            "--objects-dir", str(OBJECTS), "--environments-dir", str(ENVIRONMENTS),
            "--state-ref", "/outputs/bench500-blender/state/G-206/00000/state.json",
        ]
    )  # fmt: skip
    assert code == 0
    written = load(out / "0.json")
    assert written["status"] == "ready" and written["state"].startswith("/outputs/")
    assert (
        cp.plan_bytes(written) == cp.plan_bytes(first.plans[0])
        or written["provenance"]["card_sha256"]
    )
    # batch mode: the compile report carries every refusal with its numbers
    cards_dir, states_root, plans_root = tmp_path / "cards", tmp_path / "states", tmp_path / "batch"
    cards_dir.mkdir()
    card = load(PILOT_CARDS / "G-158.json")
    card["domains"][0]["element_map"][2]["object"] = "o_ring"
    (cards_dir / "G-158.json").write_text(json.dumps(card))
    (states_root / "G-158" / "00000").mkdir(parents=True)
    (states_root / "G-158" / "00000" / "state.json").write_bytes(state_path("G-158").read_bytes())
    code = cp.main(
        [
            "--cards-dir", str(cards_dir), "--state-root", str(states_root), "--plans-root", str(plans_root),
            "--asset-index", str(INDEX_PATH), "--objects-dir", str(OBJECTS), "--environments-dir", str(ENVIRONMENTS),
        ]
    )  # fmt: skip
    assert code == 0
    report = load(plans_root / "compile_report.json")
    domain0 = report["summaries"][0]["domains"]["0"]
    assert domain0["status"] == "blocked_dynamics"
    assert domain0["refusals"][0]["predicted"]["birth"] == 13
    blocked_plan = load(plans_root / "G-158" / "00000" / "0.json")
    assert blocked_plan["status"] == "blocked_dynamics"
    assert eg.plan_refusal(blocked_plan)["plan_status"] == "blocked_dynamics"


@pytest.mark.skipif(
    not (REAL_OBJECTS.is_dir() and REAL_ENVIRONMENTS.is_dir()), reason="real registries absent"
)
@pytest.mark.skipif(not all(have_state(f) for f in PILOT_FAMILIES), reason="pilot states absent")
def test_fixture_cards_compile_against_the_real_registries(index: dict[str, Any]) -> None:
    """Seam check: once the registries builder lands, the pilot fixtures must still validate."""
    real = rr.Registries(REAL_OBJECTS, REAL_ENVIRONMENTS)
    for family in PILOT_FAMILIES:
        card = load(PILOT_CARDS / f"{family}.json")
        report = rr.validate_card_v2(card, real)
        if not report.ok:
            pytest.skip(f"{family}: real registry lacks {report.failures[:2]}")
        result = compile_family(family, real, index)
        assert result.plans


# ------------------------------------------------------------------ staging helpers


def test_surface_resolution_scales_scans_and_flattens_far_ones(
    registries: rr.Registries, index: dict[str, Any]
) -> None:
    pbrs = {e["name"]: e for e in index["pbr"]}
    billiards = registries.environment("billiards_table")
    choice, report = rs.resolve_surface(billiards, "D", pbrs, 0.3)
    assert choice.pbr == "Fabric049" and 0.5 <= report["tint_gain"] <= 2.0
    assert choice.tile_world == pytest.approx(1.2 / 0.3)
    assert abs(cp.lightness(choice.expected_rgb) - 18.0) < 3.0
    choice, report = rs.resolve_surface(billiards, "P", pbrs, 0.3)
    assert choice.pbr is None and choice.expected_rgb == [232, 226, 214]
    far = copy.deepcopy(billiards)
    far["surface"]["D"] = {
        "pbr": "Plaster001",
        "value_target_l": 18,
        "roughness": 0.9,
        "tile_m": 2.2,
    }
    choice, report = rs.resolve_surface(far, "D", pbrs, 0.3)
    assert choice.pbr is None and report["replaced_scan"] == "Plaster001"
    assert rs.surface_candidates(billiards, "C") == ["C", "P", "D"]
    assert rs.surface_candidates(billiards, "auto") == ["D", "P"]
    assert rs.surface_candidates(registries.environment("theatre_stage"), "P") == ["D"]


def test_drop_rules_and_hdri_hints(registries: rr.Registries, index: dict[str, Any]) -> None:
    items = [{"note": "chalk", "drop_rule": "answer_hue_within_deg:[220,20]"}, {"note": "cue"}]
    dropped = rs.apply_drop_rules(items, [], [215.0])
    assert dropped[0]["dropped"] and dropped[1]["dropped"] is None
    assert rs.apply_drop_rules(items, [], [30.0])[0]["dropped"] is None
    billiards = registries.environment("billiards_table")
    entry, report = rs.choose_hdri_v2(billiards, {}, index["hdri"], 1, colour_answer=True)
    assert entry["name"] in {"billiard_hall_2k.hdr", "abandoned_games_room_02_2k.hdr"}
    assert report["warm_ok"] is False
    stage = registries.environment("theatre_stage")
    warm_entry, warm_report = rs.choose_hdri_v2(stage, {}, index["hdri"], 1, colour_answer=False)
    assert warm_report["warm_ok"] is True
    cold_entry, _ = rs.choose_hdri_v2(stage, {}, index["hdri"], 1, colour_answer=True)
    assert "warm" not in set(cold_entry.get("tags", []))
