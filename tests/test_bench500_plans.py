"""Tests for the bench500 plan compiler, asset index and card validator."""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts" / "bench500"))

import compile_plans as cp  # noqa: E402
import validate_cards as vc  # noqa: E402

FIXTURES = REPO / "tests" / "fixtures" / "bench500"
CARD_PATH = FIXTURES / "cards" / "O-27.json"
STATE_PATH = FIXTURES / "states" / "O-27" / "00000" / "state.json"
INDEX_PATH = FIXTURES / "asset_index.json"
REAL_CARDS = REPO / "configs" / "bench500" / "families"
REAL_STATES = REPO / "outputs" / "bench500-blender" / "state-local"
REAL_INDEX = REPO / "configs" / "bench500" / "asset_index.json"


def load(path: Path) -> Any:
    return json.loads(path.read_text())


@pytest.fixture()
def card() -> dict[str, Any]:
    return load(CARD_PATH)


@pytest.fixture()
def state() -> dict[str, Any]:
    return load(STATE_PATH)


@pytest.fixture()
def index() -> dict[str, Any]:
    return load(INDEX_PATH)


def compile_fixture(
    card: dict[str, Any], state: dict[str, Any], index: dict[str, Any]
) -> cp.CompileResult:
    return cp.compile_sample(card, state, index, state_ref="/outputs/state.json")


def binding(plan: dict[str, Any], layer: str) -> dict[str, Any]:
    return next(b for b in plan["bindings"] if b["layer"] == layer)


# ------------------------------------------------------------------ seed + determinism


def test_seed_matches_contract() -> None:
    digest = hashlib.sha256(b"O-27|00000|o27_curling_sheet").hexdigest()
    assert cp.domain_seed("O-27", "00000", "o27_curling_sheet") == int(digest, 16) % 2**31


def test_same_inputs_give_byte_identical_plans(card, state, index) -> None:
    first = compile_fixture(card, state, index)
    second = compile_fixture(copy.deepcopy(card), copy.deepcopy(state), copy.deepcopy(index))
    assert set(first.plans) == {0, 1, 2, 3, 4}
    for d in range(5):
        assert cp.plan_bytes(first.plans[d]) == cp.plan_bytes(second.plans[d])


def test_cli_single_sample_is_byte_identical_across_runs(tmp_path: Path) -> None:
    outs = []
    for run in ("a", "b"):
        out = tmp_path / run / "O-27" / "00000"
        code = cp.main(
            [
                "--state",
                str(STATE_PATH),
                "--card",
                str(CARD_PATH),
                "--out",
                str(out),
                "--asset-index",
                str(INDEX_PATH),
                "--state-ref",
                "/outputs/bench500-blender/state/O-27/00000/state.json",
            ]
        )
        assert code == 0
        outs.append(out)
    for d in range(5):
        a = (outs[0] / f"{d}.json").read_bytes()
        b = (outs[1] / f"{d}.json").read_bytes()
        assert a == b
        plan = json.loads(a)
        assert plan["schema"] == "bench500-plan/v1"
        assert plan["state"] == "/outputs/bench500-blender/state/O-27/00000/state.json"
        assert len(plan["provenance"]["asset_index_sha256"]) == 64


def test_different_domains_get_different_seeds(card, state, index) -> None:
    result = compile_fixture(card, state, index)
    seeds = {plan["seed"] for plan in result.plans.values()}
    assert len(seeds) == 5
    for d, plan in result.plans.items():
        assert plan["domain_index"] == d
        assert plan["seed"] == cp.domain_seed("O-27", "00000", plan["domain_key"])


# ------------------------------------------------------------------ binding


def test_layers_bind_by_colour_shape_and_role(card, state, index) -> None:
    plan = compile_fixture(card, state, index).plans[0]
    assert binding(plan, "t0")["element"] == "e_ball_pink"
    assert binding(plan, "t1")["element"] == "e_ball_blue"  # measured 2.8 RGB off the hint
    assert binding(plan, "s0")["element"] == "e_target_pink"
    assert binding(plan, "s1")["element"] == "e_target_blue"
    report = plan["binding_report"]
    assert (report["layers"], report["bound"], report["unbound"]) == (6, 4, 2)
    assert report["coverage"] == pytest.approx(4 / 6, abs=1e-4)
    assert report["elements_without_layers"] == ["e_obstacle"]


def stray_track(state: dict[str, Any]) -> dict[str, Any]:
    """A moving green triangle far from both balls: unbound and not absorbable."""
    edited = copy.deepcopy(state)
    frames = [
        {
            "f": f,
            "cx": 420.0,
            "cy": 60.0 + 8 * f,
            "area": 300,
            "bbox": [410, 50 + 8 * f, 430, 70 + 8 * f],
        }
        for f in range(20)
    ]
    edited["tracks"].append(
        {"id": "t9", "rgb": [30, 170, 60], "shape_class": "triangle", "frames": frames}
    )
    return edited


def test_unbound_layers_fall_back_to_decal_in_own_colour(card, state, index) -> None:
    plan = compile_fixture(card, stray_track(state), index).plans[0]
    assert plan["unbound"] == ["s2", "t2", "t9"]
    for layer in ("s2", "t2", "t9"):
        b = binding(plan, layer)
        assert b["fallback"] is True
        assert b["element"] is None
    assert binding(plan, "s2")["archetype"] == "decal_paint"
    assert binding(plan, "t2")["archetype"] == "decal_paint"  # absorbed detail, never built
    # A moving unbound object is a solid in its own colour, not a flat decal.
    t9 = binding(plan, "t9")
    assert t9["archetype"] == "extruded_slab" and t9["height_world"] > 0
    assert t9["base_rgb"] == [30, 170, 60] and t9["colour_rule"] == "keep_hue"
    assert plan["binding_report"]["solid_fallback"] == ["t9"]
    assert binding(plan, "s2")["base_rgb"] == [40, 160, 60]
    # Unknown moving things are gated conservatively; unknown static decoration is not.
    assert binding(plan, "t9")["answer_bearing"] is True and binding(plan, "t9")["build"]
    assert binding(plan, "s2")["answer_bearing"] is False and binding(plan, "s2")["build"]
    reasons = {item["layer"]: item["reason"] for item in plan["unbound_detail"]}
    assert "no element within RGB 40" in reasons["s2"]


def test_highlight_riding_on_a_ball_is_absorbed(card, state, index) -> None:
    plan = compile_fixture(card, state, index).plans[0]
    highlight = binding(plan, "t2")  # the specular dot drawn on the pink ball
    assert highlight["absorbed_by"] == "t0"
    assert highlight["build"] is False
    assert highlight["answer_bearing"] is False
    assert highlight["pass_index"] is None
    report = plan["binding_report"]
    assert (report["absorbed"], report["painted_fallback"]) == (1, 1)
    assert report["coverage_with_absorbed"] == pytest.approx(5 / 6, abs=1e-4)


def test_small_fragments_bind_on_colour_despite_shape_class(card, state, index) -> None:
    edited = copy.deepcopy(state)
    dash = {
        "id": "s7",
        "rgb": [180, 90, 118],
        "shape_class": "text",  # what the builder calls a 20 px dash of a dashed ring
        "bbox": [150, 112, 156, 118],
        "area": 20,
        "thickness_px": 1.0,
    }
    big = {**dash, "id": "s8", "bbox": [150, 112, 250, 212], "area": 4000}
    edited["static_layers"] += [dash, big]
    plan = compile_fixture(card, edited, index).plans[0]
    assert binding(plan, "s7")["element"] == "e_target_pink"
    assert binding(plan, "s7")["match"]["shape"] == "fragment"
    assert binding(plan, "s8")["element"] is None  # a large "text" layer is not a ring


def test_colour_tolerance_is_40_rgb(card, state, index) -> None:
    near = copy.deepcopy(state)
    near["tracks"][0]["rgb"] = [240 - 22, 146 + 22, 176 + 22]  # distance 38.1
    for frame in near["tracks"][0]["frames"]:
        frame["rgb"] = near["tracks"][0]["rgb"]
    plan = compile_fixture(card, near, index).plans[0]
    assert binding(plan, "t0")["element"] == "e_ball_pink"
    far = copy.deepcopy(state)
    far["tracks"][0]["rgb"] = [240 - 25, 146 + 25, 176 + 25]  # distance 43.3
    for frame in far["tracks"][0]["frames"]:
        frame["rgb"] = far["tracks"][0]["rgb"]
    plan = compile_fixture(card, far, index).plans[0]
    assert binding(plan, "t0")["element"] is None


def test_shape_family_disc_dot_ring_but_not_line() -> None:
    assert cp.shape_match("dot", ["disc"]) == "family"
    assert cp.shape_match("ring", ["disc"]) == "family"
    assert cp.shape_match("disc", ["disc"]) == "exact"
    assert cp.shape_match("square", ["rect"]) == "family"
    assert cp.shape_match("line", ["disc"]) is None
    assert cp.shape_match("region", ["line"]) == "wildcard"
    assert cp.shape_match("disc", ["circle"]) == "exact"  # synonym


def test_role_compatibility_static_vs_track() -> None:
    def layer(kind: str, stationary: bool) -> cp.Layer:
        return cp.Layer("x", kind, 0, [0, 0, 0], [[0, 0, 0]], "disc", 10.0, stationary, 10)

    moving, parked, static = layer("track", False), layer("track", True), layer("static", True)
    assert cp.role_match(moving, "mover") == "exact"
    assert cp.role_match(moving, "static") is None
    assert cp.role_match(parked, "static") == "soft"  # a target a mover passes over
    assert cp.role_match(static, "structure") == "exact"
    assert cp.role_match(static, "appearing") is None
    assert cp.role_match(static, "mover") == "soft"  # a mover idle in this sample
    assert cp.role_match(static, "annotation_answer") == "exact"


def test_moving_track_does_not_bind_a_static_element(card, state, index) -> None:
    edited = copy.deepcopy(state)
    edited["tracks"][0]["rgb"] = [186, 76, 108]  # the pink TARGET's colour, but it moves
    for frame in edited["tracks"][0]["frames"]:
        frame["rgb"] = [186, 76, 108]
    edited["tracks"][0]["shape_class"] = "ring"
    plan = compile_fixture(card, edited, index).plans[0]
    assert binding(plan, "t0")["element"] is None


def test_pass_index_unique_and_answer_layers_first(card, state, index) -> None:
    plan = compile_fixture(card, state, index).plans[0]
    indexes = [b["pass_index"] for b in plan["bindings"] if b["build"]]
    assert sorted(indexes) == list(range(1, 6))
    assert binding(plan, "t0")["pass_index"] == 1
    assert binding(plan, "s2")["pass_index"] == 5  # the only non-answer layer comes last


def test_pass_index_overflow_is_null(card, state, index) -> None:
    many = copy.deepcopy(state)
    template = many["static_layers"][2]
    many["static_layers"] = [
        {**template, "id": f"s{i}", "mask_key": f"s{i}"} for i in range(cp.PASS_INDEX_MAX + 3)
    ]
    plan = compile_fixture(card, many, index).plans[0]
    built = [b for b in plan["bindings"] if b["build"]]
    overflow = plan["binding_report"]["pass_index_overflow"]
    assert len(overflow) == len(built) - cp.PASS_INDEX_MAX == 5
    assert all(binding(plan, layer)["pass_index"] is None for layer in overflow)
    real = [b["pass_index"] for b in plan["bindings"] if b["pass_index"] is not None]
    assert len(real) == len(set(real)) and max(real) == cp.PASS_INDEX_MAX


# ------------------------------------------------------------------ materials + ground


def test_material_hint_resolves_by_tag(card, state, index) -> None:
    plans = compile_fixture(card, state, index).plans
    stone = binding(plans[0], "t0")  # "polished granite" -> a stone-tagged set
    assert "stone" in next(e for e in index["pbr"] if e["name"] == stone["pbr"])["tags"]
    resin = binding(plans[1], "t0")  # "phenolic resin" -> plastic
    assert resin["pbr"] == "Plastic010"
    # Two layers with the same description share one scanned set.
    assert binding(plans[0], "t1")["pbr"] == stone["pbr"]


def test_keep_hue_tint_preserves_measured_hue(card, state, index) -> None:
    plan = compile_fixture(card, state, index).plans[0]
    for layer, rgb in (("t0", [240, 146, 176]), ("t1", [146, 186, 238])):
        b = binding(plan, layer)
        assert b["base_rgb"] == rgb
        assert b["tint_linear"] is not None
        expected_hue = cp.hsv(b["expected_rgb"])[0]
        assert cp.hue_distance(expected_hue, cp.hsv(rgb)[0]) <= 3.0
        entry = next(e for e in index["pbr"] if e["name"] == b["pbr"])
        mean = [a * t for a, t in zip(entry["albedo_linear"], b["tint_linear"])]
        assert cp.hue_distance(cp.hsv(cp.linear_to_rgb(mean))[0], cp.hsv(rgb)[0]) <= 3.0


def test_tint_towards_is_exact_when_reachable_and_scaled_when_not() -> None:
    tint, scale = cp.tint_towards([0.4, 0.4, 0.4], [188, 188, 188], [0.45, 0.45, 0.45])
    assert scale == 1.0
    assert cp.linear_to_rgb([0.4 * t for t in tint]) == [188, 188, 188]
    # A bright target on a dark, high-contrast map is capped by the brightest texel.
    tint, scale = cp.tint_towards([0.1, 0.1, 0.1], [255, 255, 255], [0.5, 0.5, 0.5])
    assert scale < 1.0
    assert max(t * 0.5 for t in tint) == pytest.approx(cp.TINT_PEAK_REFLECTANCE, abs=1e-3)


def test_keep_exact_switches_view_transform_and_needs_flat_map(card, state, index) -> None:
    plans = compile_fixture(card, state, index).plans
    assert plans[3]["render"]["view_transform"] == "Standard"
    assert plans[0]["render"]["view_transform"] == "AgX"  # pastel answers (S <= 0.59)
    b = binding(plans[3], "t0")
    assert b["colour_rule"] == "keep_exact"
    if b["pbr"] is not None:
        entry = next(e for e in index["pbr"] if e["name"] == b["pbr"])
        assert entry["value_spread"] <= cp.KEEP_EXACT_MAX_VALUE_SPREAD
        assert b["expected_rgb"] == b["base_rgb"]


def test_named_material_that_cannot_carry_colour_falls_back_to_flat(index) -> None:
    rng = cp.sub_rng(1, "t")
    only_dark_wood = [e for e in index["pbr"] if e["name"] == "Planks012"]
    choice = cp.resolve_material(
        "painted planks", "keep_exact", [40, 90, 230], only_dark_wood, rng, avoid_red=False
    )
    assert choice.pbr is None
    assert choice.base_rgb == [40, 90, 230]
    assert "Planks012" in choice.note


def test_answer_surface_skips_patterned_scans_without_reshuffling(index) -> None:
    """O-27/00001 d0/d4: the pink ball drew CorrugatedSteel005 and rendered in stripes.

    An answer-bearing keep-rule surface skips sets whose render-scale texture is stripes or
    fine noise, AFTER the seeded shuffle: a seed whose pick was already plain keeps it, so only
    plans that carried a patterned answer surface change.
    """
    pbrs = copy.deepcopy(index["pbr"])
    twin = copy.deepcopy(next(e for e in pbrs if e["name"] == "Metal032"))
    twin["name"] = striped = "CorrugatedSteel099"  # same statistics: a seeded tie with Metal032
    pbrs.append(twin)
    hint, rgb = "brushed steel ball", [241, 142, 173]

    def pick(seed: int, rule: str = "keep_hue", **kw: Any) -> cp.MaterialChoice:
        colour = rgb if rule != "free" else None
        return cp.resolve_material(hint, rule, colour, pbrs, cp.sub_rng(seed, "m"), **kw)

    picks = {seed: pick(seed, avoid_red=False) for seed in range(24)}
    names = {c.pbr for c in picks.values()}
    assert names == {"Metal032", striped}, names
    twin["ground_hazards"] = ["stripes"]
    assert cp.unplain_hazards(next(e for e in pbrs if e["name"] == striped)) == ["stripes"]
    for seed, before in picks.items():
        assert pick(seed, avoid_red=False).pbr == before.pbr  # plain=False ignores the hazard
        plain = pick(seed, avoid_red=False, plain=True)
        assert plain.pbr != striped
        if before.pbr != striped:
            assert plain.pbr == before.pbr and plain.note == before.note
        else:
            assert f"skipped patterned {striped} (stripes)" in plain.note
        free = pick(seed, "free", avoid_red=False, plain=True)
        assert free.pbr == pick(seed, "free", avoid_red=False).pbr  # only keep rules
    # every scan the hint names is patterned: a flat colour, never the striped set
    for entry in pbrs:
        entry["ground_hazards"] = ["fine_noise"]
    flat = cp.resolve_material(
        hint, "keep_hue", rgb, pbrs, cp.sub_rng(0, "m"), avoid_red=False, plain=True
    )
    assert flat.pbr is None and flat.base_rgb == rgb and "patterned" in flat.note


@pytest.mark.skipif(not REAL_INDEX.exists(), reason="real asset index absent")
def test_real_index_answer_ball_never_lands_on_corrugated_steel() -> None:
    index = load(REAL_INDEX)
    hazards = {e["name"]: cp.unplain_hazards(e) for e in index["pbr"] if cp.unplain_hazards(e)}
    assert hazards["CorrugatedSteel005"] == ["stripes"] and "Planks012" in hazards
    hint = "matte pink leather pink leather boccia training ball with a steel core"
    hit = 0
    for seed in range(12):
        args = (hint, "keep_hue", [241, 142, 173], index["pbr"])
        old = cp.resolve_material(*args, cp.sub_rng(seed, "m"), avoid_red=False)
        new = cp.resolve_material(*args, cp.sub_rng(seed, "m"), avoid_red=False, plain=True)
        assert new.pbr not in hazards
        hit += old.pbr == "CorrugatedSteel005"
    assert hit  # the production failure is reachable from this hint


def test_colours_clash_rule() -> None:
    assert cp.colours_clash([220, 40, 40], [200, 60, 50])  # same hue, same value
    assert not cp.colours_clash([220, 40, 40], [40, 200, 60])  # hue far apart
    assert not cp.colours_clash([220, 40, 40], [80, 14, 14])  # same hue, value contrast
    assert cp.colours_clash([128, 128, 128], [140, 140, 140])  # two greys, same value
    assert not cp.colours_clash([128, 128, 128], [20, 20, 20])


def test_ground_never_shares_an_answer_hue(card, state, index) -> None:
    edited = copy.deepcopy(card)
    edited["domains"][1]["ground"] = {
        "description": "pink felt cloth",
        "material_hint": "felt",
        "keep_colour": False,
    }
    plan = compile_fixture(edited, state, index).plans[1]
    ground = plan["ground"]
    assert ground["clash"] is False
    answer = [b["base_rgb"] for b in plan["bindings"] if b["answer_bearing"]]
    assert answer
    for colour in answer:
        assert not cp.colours_clash(ground["expected_rgb"], colour)
    assert ground["tries"] >= 2  # the described pink was refused first


def test_ground_keeps_a_named_set_that_clashes_and_shifts_its_value(index) -> None:
    """The card's material class survives a clash: a value variant of the SAME set is tried.

    Bricks031 is the only "bricks" scan and it is brick-red. The old compiler swapped it for an
    unrelated set (G-219/00003: four of five domains walked 59-71 candidates to Paper001); now
    the half-luminance brick separates from the red answer by value and is kept.
    """
    rng = cp.sub_rng(7, "ground")
    domain = {"ground": {"description": "old brick floor", "material_hint": "bricks"}}
    red = [200, 30, 30]
    choice, report = cp.resolve_ground(domain, [255, 255, 255], [red], index["pbr"], rng)
    assert choice.pbr == "Bricks031" and report["class_matched"] is True
    assert report["clash"] is False and report["tries"] >= 2
    assert choice.tint_linear == [0.5, 0.5, 0.5]
    assert not cp.colours_clash(choice.expected_rgb, red)
    # With a blue answer the same hint keeps the bricks untinted.
    choice, report = cp.resolve_ground(
        domain, [255, 255, 255], [[40, 80, 200]], index["pbr"], cp.sub_rng(7, "ground")
    )
    assert choice.pbr == "Bricks031" and report["tries"] == 1 and choice.tint_linear is None


# ------------------------------------------------------------------ world, heights, camera


def test_hdri_follows_lighting_hint(card, state, index) -> None:
    plans = compile_fixture(card, state, index).plans
    tags = {h["name"]: set(h["tags"]) for h in index["hdri"]}
    assert "indoor" in tags[plans[0]["world"]["hdri"]]
    assert plans[1]["world"]["hdri"] == "billiard_hall_2k.hdr"
    lawn = plans[2]["world"]
    assert "outdoor" in tags[lawn["hdri"]]
    assert plans[4]["world"]["hdri"] == "parking_garage_2k.hdr"
    for plan in plans.values():
        entry = next(h for h in index["hdri"] if h["name"] == plan["world"]["hdri"])
        assert plan["world"]["hdri_strength"] == pytest.approx(
            entry["strength_suggested"], abs=1e-3
        )


def test_sun_only_for_sunlit_outdoor_maps(card, state, index) -> None:
    plans = compile_fixture(card, state, index).plans
    assert plans[0]["world"]["sun"]["enabled"] is False
    lawn = plans[2]["world"]
    entry = next(h for h in index["hdri"] if h["name"] == lawn["hdri"])
    if "sunny" in entry["tags"]:
        assert lawn["sun"]["enabled"] is True
        assert lawn["sun"]["azimuth_deg"] == pytest.approx(
            (entry["key_azimuth_deg"] + 90.0) % 360.0, abs=1e-3
        )


def test_heights_follow_rule_and_archetype() -> None:
    footprint = 1.0
    heights = {rule: cp.height_for("block", rule, footprint)[1] for rule in cp.HEIGHT_FACTOR}
    assert heights["flat"] < heights["low"] < heights["medium"] < heights["tall"]
    assert cp.height_for("ball", "tall", 0.8)[1] == pytest.approx(0.8)
    assert cp.height_for("decal_paint", "tall", 0.8)[1] == 0.0
    assert cp.height_for("coin_token", "tall", 1.0)[1] <= 0.15
    assert cp.height_for("block", None, 1.0)[0] == "medium"


def test_heights_scale_with_footprint(card, state, index) -> None:
    plan = compile_fixture(card, state, index).plans[4]  # tall pegs
    peg = binding(plan, "t0")
    assert peg["archetype"] == "peg"
    assert peg["height_world"] == pytest.approx(1.6 * peg["footprint_world"], rel=1e-3)
    # 60 px disc on a 512 px frame -> 60 * 10 / 512 world units.
    assert peg["footprint_world"] == pytest.approx(60 * 10 / 512, rel=1e-3)


def test_oblique_camera_is_seeded_and_bounded(card, state, index) -> None:
    plans = compile_fixture(card, state, index).plans
    cam = plans[2]["camera"]
    assert cam["mode"] == "oblique_low"
    assert cp.OBLIQUE_TILT_RANGE[0] <= cam["tilt_deg"] <= cp.OBLIQUE_TILT_RANGE[1]
    assert plans[0]["camera"]["tilt_deg"] == 0.0


def test_archetype_incompatible_with_shape_downgrades(card, state, index) -> None:
    edited = copy.deepcopy(card)
    edited["elements"].append(
        {
            "id": "e_scribble",
            "rgb_hint": [40, 160, 60],
            "shape_class": "polyline",
            "role": "structure",
            "answer_bearing": False,
            "count": "1",
        }
    )
    edited["domains"][0]["element_map"].append(
        {
            "element": "e_scribble",
            "archetype": "ball",
            "description": "wrong archetype",
            "material_hint": "rubber",
            "colour_rule": "free",
            "height_rule": "low",
        }
    )
    plan = compile_fixture(edited, state, index).plans[0]
    b = binding(plan, "s2")
    assert b["element"] == "e_scribble"
    assert b["archetype"] == "extruded_slab"
    assert any("(ball <- polyline): s2" in w for w in plan["binding_report"]["warnings"])
    assert "cannot take a polyline" in b["note"]


# ------------------------------------------------------------------ status + batch


def test_roundtrip_failure_blocks_without_plugin(tmp_path: Path, card, state, index) -> None:
    failed = copy.deepcopy(state)
    failed["roundtrip"] = {"mean_iou": 0.7, "min_iou": 0.5, "worst_frame": 3, "pass": False}
    result = compile_fixture(card, failed, index)
    assert result.status == "blocked_roundtrip"
    out = tmp_path / "plans"
    assert cp.write_result(result, out, allow_blocked=False) == cp.EXIT_BLOCKED
    assert (out / "blocked.json").exists()
    assert not (out / "0.json").exists()

    # A wanted plugin never unblocks a broken state, and never blocks a good one.
    plugin = copy.deepcopy(card)
    plugin["plugin"] = {"needed": True, "reason": "dashed rings need a ring recovery"}
    result = compile_fixture(plugin, failed, index)
    assert result.status == "blocked_roundtrip"
    result = compile_fixture(plugin, state, index)
    assert result.status == "ready"
    assert any("plugin wanted" in r for r in result.reasons)
    out2 = tmp_path / "plans2"
    assert cp.write_result(result, out2, allow_blocked=False) == 0
    assert (out2 / "4.json").exists() and not (out2 / "blocked.json").exists()

    # A marginal miss (min 0.84, mean 0.95) renders; the gates decide.
    marginal = copy.deepcopy(state)
    marginal["roundtrip"] = {"mean_iou": 0.95, "min_iou": 0.84, "worst_frame": 3, "pass": False}
    result = compile_fixture(card, marginal, index)
    assert result.status == "ready"
    assert any("marginal" in r for r in result.reasons)


def test_invalid_card_or_foreign_state_raises(card, state, index) -> None:
    bad = copy.deepcopy(card)
    bad["domains"] = bad["domains"][:4]
    with pytest.raises(cp.CompileError):
        compile_fixture(bad, state, index)
    foreign = copy.deepcopy(state)
    foreign["family"] = "G-12"
    with pytest.raises(cp.CompileError):
        compile_fixture(card, foreign, index)


def test_batch_mode_writes_plans_and_report(tmp_path: Path) -> None:
    cards = tmp_path / "families"
    cards.mkdir()
    (cards / "O-27.json").write_text(CARD_PATH.read_text())
    states = tmp_path / "state"
    (states / "O-27" / "00000").mkdir(parents=True)
    (states / "O-27" / "00000" / "state.json").write_text(STATE_PATH.read_text())
    plans = tmp_path / "plans"
    code = cp.main(
        [
            "--cards-dir",
            str(cards),
            "--state-root",
            str(states),
            "--plans-root",
            str(plans),
            "--asset-index",
            str(INDEX_PATH),
        ]
    )
    assert code == 0
    assert sorted(p.name for p in (plans / "O-27" / "00000").glob("*.json")) == [
        f"{d}.json" for d in range(5)
    ]
    report = load(plans / "compile_report.json")
    assert report["plans"] == 5
    assert report["mean_coverage"] == pytest.approx(4 / 6, abs=1e-4)
    plan = load(plans / "O-27" / "00000" / "0.json")
    assert plan["state"] == "/outputs/bench500-blender/state/O-27/00000/state.json"


# ------------------------------------------------------------------ card validation


def failures_after(card: dict[str, Any], mutate) -> list[str]:
    edited = copy.deepcopy(card)
    mutate(edited)
    return vc.validate_card(edited, CARD_PATH).failures


def test_fixture_card_is_valid(card) -> None:
    report = vc.validate_card(card, CARD_PATH)
    assert report.ok, report.failures
    assert report.warnings == []


@pytest.mark.parametrize(
    ("mutate", "needle"),
    [
        # Five is the floor, not the ceiling: the 2026-09-15 re-seed appends corrective
        # domains 5..7 to families whose first five all failed, so dropping one still fails
        # but adding one must not.
        (lambda c: c["domains"].pop(), "want at least 5"),
        (lambda c: c["domains"][4].update(index=3), "exactly once"),
        (lambda c: c["domains"][1].update(key="curling_sheet_b"), "not prefixed"),
        (lambda c: c["domains"][1].update(key="o27_curling_sheet"), "duplicated"),
        (lambda c: c["domains"][2]["element_map"][0].update(archetype="hovercraft"), "vocabulary"),
        (lambda c: c["domains"][2]["element_map"][0].update(archetype="custom:kite"), "plugin"),
        (lambda c: c["domains"][2]["element_map"][0].update(element="e_nope"), "resolve"),
        (
            lambda c: c["domains"][2]["element_map"][0].update(colour_rule="keep_colour"),
            "colour_rule",
        ),
        (lambda c: c["domains"][2]["element_map"][0].update(colour_rule="free"), "answer-bearing"),
        (lambda c: c["domains"][3].update(world_category="Sports"), "distinct"),
        (lambda c: c["domains"][0].update(camera="side"), "incompatible"),
        (lambda c: c.update(schema="bench500-card/v0"), "schema"),
        (lambda c: c["elements"][0].update(role="hero"), "roles vocab"),
    ],
)
def test_card_rule_violations_fail(card, mutate, needle: str) -> None:
    failures = failures_after(card, mutate)
    assert any(needle in f for f in failures), failures


def test_custom_archetype_with_plugin_passes(card) -> None:
    def mutate(c: dict[str, Any]) -> None:
        c["domains"][2]["element_map"][0]["archetype"] = "custom:kite on a string"
        c["plugin"] = {"needed": True, "reason": "kite rig"}

    assert failures_after(card, mutate) == []


def test_validate_cli_exit_codes(tmp_path: Path, card) -> None:
    good = tmp_path / "good"
    good.mkdir()
    (good / "O-27.json").write_text(json.dumps(card))
    assert vc.main([str(good)]) == 0
    bad = tmp_path / "bad"
    bad.mkdir()
    broken = copy.deepcopy(card)
    broken["domains"][0]["world_category"] = broken["domains"][1]["world_category"]
    (bad / "O-27.json").write_text(json.dumps(broken))
    assert vc.main([str(bad)]) == 1
    # A key reused by a second card fails across cards.
    other = copy.deepcopy(card)
    other["family"] = "O-28"
    for domain in other["domains"]:
        domain["key"] = domain["key"].replace("o27_", "o28_")
    other["domains"][0]["key"] = "o28_curling_sheet"
    (good / "O-28.json").write_text(json.dumps(other))
    assert vc.main([str(good)]) == 0
    assert vc.main([str(tmp_path / "missing.json")]) == 1
    (tmp_path / "none").mkdir()
    assert vc.main([str(tmp_path / "none")]) == 2


# ------------------------------------------------------------------ asset index


def test_asset_index_measures_synthetic_assets(tmp_path: Path) -> None:
    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    import asset_index as ai

    root = tmp_path / "assets"
    (root / "hdri").mkdir(parents=True)
    height, width = 64, 128
    warm = np.full((height, width, 3), (0.20, 0.35, 0.60), np.float32)  # BGR: red-heavy
    warm[2:4, 60:62] = (40.0, 60.0, 80.0)  # a small hot key light near the zenith
    cv2.imwrite(str(root / "hdri" / "sunny_field_2k.hdr"), warm)
    cool = np.full((height, width, 3), (0.9, 0.6, 0.45), np.float32)
    cv2.imwrite(str(root / "hdri" / "studio_room_2k.hdr"), cool)
    (root / "hdri" / "._sunny_field_2k.hdr").write_bytes(b"\0" * 163)

    red = root / "pbr" / "Fabric099"
    red.mkdir(parents=True)
    rng = np.random.default_rng(0)

    def textured(bgr: tuple[int, int, int]) -> np.ndarray:
        # +-1 grain keeps the PNG above the 1 KB truncated-download floor.
        grain = rng.integers(-1, 2, size=(256, 256, 1))
        return np.clip(np.array(bgr)[None, None, :] + grain, 0, 255).astype(np.uint8)

    cv2.imwrite(str(red / "Fabric099_1K-JPG_Color.png"), textured((40, 40, 200)))  # BGR red
    rough = np.clip(204 + rng.integers(-1, 2, size=(256, 256)), 0, 255).astype(np.uint8)
    cv2.imwrite(str(red / "Fabric099_1K-JPG_Roughness.png"), rough)
    grey = root / "pbr" / "PavingStones123"
    grey.mkdir()
    cv2.imwrite(str(grey / "PavingStones123_1K-JPG_Color.png"), textured((180, 180, 180)))
    (grey / "._PavingStones123_1K-JPG_Color.png").write_bytes(b"\0" * 163)

    index = ai.build_index(root)
    hdris = {h["stem"]: h for h in index["hdri"]}
    assert set(hdris) == {"sunny_field", "studio_room"}  # the AppleDouble stub is skipped
    assert hdris["sunny_field"]["cct_k"] < hdris["studio_room"]["cct_k"]
    assert "warm" in hdris["sunny_field"]["tags"] and "outdoor" in hdris["sunny_field"]["tags"]
    assert {"indoor", "studio"} <= set(hdris["studio_room"]["tags"])
    assert hdris["sunny_field"]["key_elevation_deg"] > 60.0
    assert hdris["sunny_field"]["key_fraction"] > hdris["studio_room"]["key_fraction"]

    pbrs = {p["name"]: p for p in index["pbr"]}
    fabric = pbrs["Fabric099"]
    assert fabric["hue_deg"] < 5 or fabric["hue_deg"] > 355
    assert fabric["saturation"] > 0.7
    assert fabric["roughness_mean"] == pytest.approx(0.8, abs=0.01)
    assert "fabric" in fabric["tags"] and "red" in fabric["hazards"]
    stones = pbrs["PavingStones123"]
    assert {"paving", "stone", "neutral"} <= set(stones["tags"])
    assert stones["roughness_mean"] is None and stones["tintable"] is True
    assert all(abs(c - 180) <= 1 for c in stones["albedo_rgb"])
    assert index["textures"]["selectable"] is False

    out = tmp_path / "index.json"
    ai.write_index(index, out)
    first = out.read_bytes()
    ai.write_index(ai.build_index(root), out)
    assert out.read_bytes() == first


# ------------------------------------------------------------------ real cards / states


def real_cards() -> list[Path]:
    return sorted(REAL_CARDS.glob("*.json")) if REAL_CARDS.is_dir() else []


def synthetic_state(card: dict[str, Any]) -> dict[str, Any]:
    """A state with one layer per element, coloured and shaped from the card's own hints."""
    statics, tracks = [], []
    for position, element in enumerate(card["elements"]):
        hints = cp.hint_colours(element) or [[100, 100, 100]]
        shapes = vc.split_shape_classes(element.get("shape_class")) or ["region"]
        rgb = [int(c) for c in hints[0]]
        x, y = 40 + 60 * (position % 12), 40 + 60 * (position // 12)
        box = [x, y, x + 40, y + 40]
        if element.get("role") in cp.TRACK_ROLES:
            frames = [
                {"f": f, "cx": x + 20 + f, "cy": y + 20, "area": 1600, "bbox": box, "rgb": rgb}
                for f in range(10)
            ]
            tracks.append(
                {"id": f"t{position}", "rgb": rgb, "shape_class": shapes[0], "frames": frames}
            )
        else:
            statics.append(
                {
                    "id": f"s{position}",
                    "rgb": rgb,
                    "shape_class": shapes[0],
                    "bbox": box,
                    "area": 1600,
                    "thickness_px": 3.0,
                }
            )
    return {
        "schema": "bench500-state/v1",
        "family": card["family"],
        "sample": "00000",
        "width": 1024,
        "height": 1024,
        "fps": 16.0,
        "frames": 10,
        "background": {"rgb": [255, 255, 255]},
        "static_layers": statics,
        "tracks": tracks,
        "roundtrip": {"pass": True},
    }


@pytest.mark.skipif(not real_cards(), reason="no real family cards written yet")
def test_real_valid_cards_compile_against_their_own_hints() -> None:
    index = load(REAL_INDEX) if REAL_INDEX.exists() else load(INDEX_PATH)
    compiled = 0
    for path in real_cards():
        card, report = vc.load_and_validate(path)
        if not report.ok:
            continue
        result = cp.compile_sample(card, synthetic_state(card), index, state_ref="x")
        # Every domain the card declares gets a plan -- five for most families, eight for the
        # 44 that gained corrective re-seed domains on 2026-09-15.
        assert set(result.plans) == set(range(len(card["domains"])))
        for plan in result.plans.values():
            indexes = [b["pass_index"] for b in plan["bindings"] if b["pass_index"] is not None]
            assert len(indexes) == len(set(indexes))
            assert plan["world"]["hdri"] is not None
        compiled += 1
    if compiled == 0:
        pytest.skip("no real card is valid yet")


@pytest.mark.skipif(not REAL_STATES.is_dir(), reason="no real states extracted yet")
def test_real_states_compile_with_fixture_card_when_family_matches(index) -> None:
    for state_path in sorted(REAL_STATES.glob("*/*/state.json")):
        state = load(state_path)
        card_path = REAL_CARDS / f"{state.get('family')}.json"
        if not card_path.exists():
            continue
        card, report = vc.load_and_validate(card_path)
        if not report.ok:
            continue
        result = cp.compile_sample(card, state, index, state_ref=str(state_path))
        assert set(result.plans) == set(range(len(card["domains"])))


# ------------------------------------------------------------ hint semantics (real-card lessons)


def ground_of(description: str, index: dict[str, Any], answers=None) -> cp.MaterialChoice:
    domain = {"ground": {"description": description, "material_hint": "", "keep_colour": False}}
    choice, _ = cp.resolve_ground(
        domain, [255, 255, 255], answers or [[20, 60, 220]], index["pbr"], cp.sub_rng(3, "g")
    )
    return choice


def test_ground_tone_words_and_hazard_exclusions(index) -> None:
    assert ground_of("pale birch plywood bench top", index).pbr == "Wood048"
    assert ground_of("dark oak planks", index).pbr == "Planks012"
    # Tiles074 is a black-and-cream chequer: never a floor, whatever the hint says.
    assert ground_of("ceramic tile floor", index).pbr != "Tiles074"
    # Fabric054 is a tartan print (chroma spread 13.8): excluded from grounds.
    assert ground_of("red tartan fabric", index, answers=[[20, 200, 40]]).pbr != "Fabric054"


def test_dark_scan_can_carry_a_dark_colour(index) -> None:
    choice = cp.resolve_material(
        "matte black nitrile rubber",
        "keep_hue",
        [12, 12, 12],
        index["pbr"],
        cp.sub_rng(1, "m"),
        avoid_red=False,
    )
    assert choice.pbr == "Rubber004"
    light = cp.resolve_material(
        "matte yellow rubber",
        "keep_hue",
        [240, 220, 30],
        index["pbr"],
        cp.sub_rng(1, "m"),
        avoid_red=False,
    )
    assert light.pbr is None and "Rubber004" in light.note


def test_unscanned_materials_are_flat_and_metals_need_asking(index) -> None:
    glass = cp.resolve_material(
        "clear glass with orange dye",
        "keep_hue",
        [250, 150, 10],
        index["pbr"],
        cp.sub_rng(1, "m"),
        avoid_red=False,
    )
    assert glass.pbr is None and glass.roughness == pytest.approx(0.05)
    unnamed = cp.resolve_material(
        "pigmented mystery compound",
        "keep_hue",
        [250, 150, 10],
        index["pbr"],
        cp.sub_rng(1, "m"),
        avoid_red=False,
    )
    assert unnamed.pbr is not None
    tags = next(e for e in index["pbr"] if e["name"] == unnamed.pbr)["tags"]
    assert "metal" not in tags


def test_finish_words_pick_by_measured_roughness(index) -> None:
    polished = cp.resolve_material(
        "polished stone", "free", None, index["pbr"], cp.sub_rng(1, "m"), avoid_red=False
    )
    assert polished.pbr == "Marble012"  # roughness 0.066 vs Bricks031 0.68


def test_stationary_parent_absorbs_only_its_antialiased_fringe(card, state, index) -> None:
    edited = copy.deepcopy(state)
    ring_box = [300, 300, 380, 380]
    frames = [
        {"f": f, "cx": 340.0, "cy": 340.0, "area": 900, "bbox": ring_box} for f in range(10, 35)
    ]
    edited["tracks"].append(
        {"id": "t20", "rgb": [186, 76, 108], "shape_class": "ring", "frames": frames}
    )
    fringe = [
        {"f": f, "cx": 310.0, "cy": 330.0, "area": 12, "bbox": [306, 326, 312, 332]}
        for f in range(12, 30)
    ]
    edited["tracks"].append(
        {"id": "t21", "rgb": [210, 184, 189], "shape_class": "text", "frames": fringe}
    )
    stranger = [dict(item) for item in fringe]
    edited["tracks"].append(
        {"id": "t22", "rgb": [20, 170, 60], "shape_class": "text", "frames": stranger}
    )
    card = copy.deepcopy(card)
    card["elements"].append(
        {
            "id": "e_mark",
            "rgb_hint": [186, 76, 108],
            "shape_class": "ring",
            "role": "annotation_answer",
            "answer_bearing": True,
            "count": "1",
        }
    )
    plan = compile_fixture(card, edited, index).plans[4]
    assert binding(plan, "t20")["element"] in {"e_mark", "e_target_pink"}
    assert binding(plan, "t21")["absorbed_by"] == "t20"
    assert binding(plan, "t22")["absorbed_by"] is None
    assert cp.on_blend([220, 128, 128], [200, 0, 0], [255, 255, 255], cp.BLEND_TOLERANCE)
    assert not cp.on_blend([20, 170, 60], [200, 0, 0], [255, 255, 255], cp.BLEND_TOLERANCE)


def test_hdri_hint_naming_a_map_selects_it(index) -> None:
    domain = {
        "lighting": {"hdri_hint": "school_hall", "mood": "warm sunset outdoor", "time": "day"}
    }
    entry, report = cp.choose_hdri(domain, index["hdri"], cp.sub_rng(1, "h"))
    assert entry["name"] == "school_hall_2k.hdr"


def moving_disc(state: dict[str, Any], tid: str, rgb: list[int], x0: float, area: int) -> dict:
    """A track hopping 40 px per frame along y = 700."""
    edited = copy.deepcopy(state)
    r = max(2, int(round((area / 3.14159) ** 0.5)))
    frames = [
        {
            "f": f,
            "cx": x0 + 40 * f,
            "cy": 700.0,
            "area": area,
            "bbox": [x0 + 40 * f - r, 700 - r, x0 + 40 * f + r, 700 + r],
        }
        for f in range(12)
    ]
    edited["tracks"].append({"id": tid, "rgb": rgb, "shape_class": "disc", "frames": frames})
    return edited


def test_unbound_moving_disc_becomes_a_puck_and_absorbs_its_slivers(card, state, index) -> None:
    """G-13/00000: the agent's colour was quantised away, so no element took the moving disc.

    It must be a 3D puck in its own measured colour, and the tiny chroma-bleed slivers riding
    inside it -- bound to a card element only through the fragment rule -- are its detail.
    """
    edited = moving_disc(state, "t9", [20, 20, 230], 100.0, 2400)
    sliver = moving_disc(edited, "t10", [240, 146, 176], 100.0, 20)["tracks"][-1]
    sliver["shape_class"] = "text"
    edited["tracks"].append(sliver)
    plan = compile_fixture(card, edited, index).plans[0]
    puck = binding(plan, "t9")
    assert puck["archetype"] == "stone_puck" and puck["element"] is None
    assert puck["base_rgb"] == [20, 20, 230] and puck["height_world"] > 0
    assert puck["answer_bearing"] is True and puck["build"] is True
    detail = binding(plan, "t10")
    assert detail["element"] is None and detail["absorbed_by"] == "t9"
    assert detail["build"] is False and detail["pass_index"] is None
    reason = next(x["reason"] for x in plan["unbound_detail"] if x["layer"] == "t10")
    assert reason.startswith("fragment bound to e_ball_pink")
    assert plan["binding_report"]["solid_fallback"] == ["t9"]


def test_stationary_unbound_disc_stays_a_decal(card, state, index) -> None:
    edited = moving_disc(state, "t9", [20, 20, 230], 100.0, 2400)
    for frame in edited["tracks"][-1]["frames"]:
        frame["cx"], frame["bbox"] = 100.0, [72, 672, 128, 728]
    plan = compile_fixture(card, edited, index).plans[0]
    assert binding(plan, "t9")["archetype"] == "decal_paint"
    assert plan["binding_report"]["solid_fallback"] == []


def g13_like_state() -> dict[str, Any]:
    """A G-13-shaped state: cells, a digit, 1 px border slivers, and a green edge flicker."""

    def square(sid: str, rgb: list[int], x0: int, y0: int, shape: str = "square") -> dict:
        return {
            "id": sid,
            "rgb": rgb,
            "shape_class": shape,
            "bbox": [x0, y0, x0 + 100, y0 + 100],
            "area": 10000,
            "thickness_px": 40.0,
            "polygons": [[[x0, y0], [x0 + 100, y0], [x0 + 100, y0 + 100], [x0, y0 + 100]]],
        }

    statics = [
        square("s0", [252, 0, 0], 715, 511),
        square("s1", [253, 254, 0], 306, 306),
        {
            "id": "s2",  # the yellow ring round the red cell
            "rgb": [253, 254, 0],
            "shape_class": "polyline",
            "bbox": [714, 510, 816, 612],
            "area": 204,
            "thickness_px": 1.0,
        },
        {
            "id": "s3",  # the digit: a real glyph, never absorbed
            "rgb": [7, 5, 4],
            "shape_class": "text",
            "bbox": [351, 351, 359, 375],
            "area": 93,
            "thickness_px": 2.82,
        },
    ]
    sliver_frames = [
        {"f": f, "cx": 306.0, "cy": 197.0, "area": 5, "bbox": [306, 190, 306, 204]}
        for f in range(4, 10)
    ]
    return {
        "schema": "bench500-state/v1",
        "family": "G-13",
        "sample": "00000",
        "width": 1024,
        "height": 1024,
        "fps": 10.0,
        "frames": 10,
        "background": {"rgb": [252, 254, 251]},
        "static_layers": statics + [square("s4", [0, 254, 0], 204, 103)],
        "tracks": [
            {
                "id": "t0",
                "rgb": [0, 254, 0],
                "shape_class": "text",
                "thickness_px": 1.0,
                "frames": sliver_frames,
            }
        ],
        "events": [],
        "roundtrip": {"pass": True, "mean_iou": 0.99, "min_iou": 0.99},
    }


@pytest.mark.skipif(not (REAL_CARDS / "G-13.json").exists(), reason="real G-13 card absent")
def test_one_pixel_border_slivers_are_absorbed_by_their_cell(index) -> None:
    card = load(REAL_CARDS / "G-13.json")
    plan = cp.compile_sample(card, g13_like_state(), index, state_ref="/s.json").plans[0]
    ring = binding(plan, "s2")
    assert ring["absorbed_by"] == "s0" and ring["build"] is False
    assert ring["answer_bearing"] is False and ring["pass_index"] is None
    reason = next(x["reason"] for x in plan["unbound_detail"] if x["layer"] == "s2")
    assert "sliver on its border" in reason
    flicker = binding(plan, "t0")  # a stationary 1 px track on the green cell's edge
    assert flicker["absorbed_by"] == "s4" and flicker["build"] is False
    digit = binding(plan, "s3")
    assert digit["build"] is True and digit["absorbed_by"] is None
    assert binding(plan, "s0")["build"] is True


def test_saturated_answer_colour_renders_through_pbr_neutral(card, state, index) -> None:
    """AgX bleached G-13's (253,254,0) tiles to khaki; a saturated answer switches the view."""
    edited = copy.deepcopy(state)
    edited["tracks"][1]["rgb"] = [20, 60, 250]  # the blue ball, now a saturated primary
    for frame in edited["tracks"][1]["frames"]:
        frame["rgb"] = [20, 60, 250]
    card = copy.deepcopy(card)
    blue = next(e for e in card["elements"] if e["id"] == "e_ball_blue")
    blue["rgb_hint"] = [20, 60, 250]
    plans = compile_fixture(card, edited, index).plans
    assert binding(plans[0], "t1")["colour_rule"] == "keep_hue"
    assert plans[0]["render"]["view_transform"] == "Khronos PBR Neutral"
    assert plans[3]["render"]["view_transform"] == "Standard"  # keep_exact still wins


@pytest.mark.skipif(not (REAL_CARDS / "G-13.json").exists(), reason="real G-13 card absent")
def test_low_contrast_structure_is_revalued_off_the_ground(index) -> None:
    """G-13's light-grey 1 px lattice vanished on a light ground; structure must read."""
    card = load(REAL_CARDS / "G-13.json")
    state = g13_like_state()
    state["static_layers"].append(
        {
            "id": "s9",
            "rgb": [204, 204, 204],
            "shape_class": "grid",
            "bbox": [0, 0, 1023, 1023],
            "area": 22000,
            "thickness_px": 1.0,
        }
    )
    plans = cp.compile_sample(card, state, index, state_ref="/s.json").plans
    checked = 0
    for plan in plans.values():
        grid = binding(plan, "s9")
        if grid["element"] != "e_grid_lines" or not grid["build"]:
            continue
        ground_l = cp.lightness(plan["ground"]["expected_rgb"])
        factor = cp.GROOVE_FLOOR_FACTOR if grid["archetype"] == "groove" else 1.0
        shown = [c * factor for c in grid["expected_rgb"]]
        assert abs(cp.lightness(shown) - ground_l) >= cp.STRUCTURE_MIN_DELTA_L
        if "contrast_adjusted" in grid:
            assert grid["contrast_adjusted"]["from_rgb"] != grid["expected_rgb"]
            checked += 1
    assert checked >= 1  # at least one domain's ground forced a re-value


def test_with_lightness_keeps_hue_and_hits_target() -> None:
    for rgb, target in (([204, 204, 204], 40.0), ([90, 140, 200], 75.0), ([30, 30, 30], 60.0)):
        out = cp.with_lightness(rgb, target)
        assert cp.lightness(out) == pytest.approx(target, abs=1.5)
        if cp.hsv(rgb)[1] > 0.2:
            assert cp.hue_distance(cp.hsv(out)[0], cp.hsv(rgb)[0]) < 4.0


def test_asset_index_flags_render_scale_ground_hazards(tmp_path: Path) -> None:
    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    import asset_index as ai

    rng = np.random.default_rng(3)
    root = tmp_path / "assets"
    stripes = root / "pbr" / "CorrugatedSteel099"
    stripes.mkdir(parents=True)
    base = np.full((512, 512, 3), 150, np.uint8) + rng.integers(0, 3, (512, 512, 3)).astype(
        np.uint8
    )
    cv2.imwrite(str(stripes / "CorrugatedSteel099_1K-JPG_Color.png"), base)
    x = np.arange(512)
    normal = np.full((512, 512, 3), 128, np.uint8)
    normal[..., 2] = (128 + 90 * np.sin(2 * np.pi * x / 6.0)).astype(np.uint8)[None, :]
    normal[..., 0] = 255
    cv2.imwrite(str(stripes / "CorrugatedSteel099_1K-JPG_NormalGL.png"), normal)
    flat = root / "pbr" / "Plastic099"
    flat.mkdir()
    cv2.imwrite(
        str(flat / "Plastic099_1K-JPG_Color.png"),
        np.full((256, 256, 3), 170, np.uint8) + rng.integers(0, 2, (256, 256, 3)).astype(np.uint8),
    )
    index = ai.build_index(root)
    by = {p["name"]: p for p in index["pbr"]}
    assert "stripes" in by["CorrugatedSteel099"]["ground_hazards"]
    assert by["CorrugatedSteel099"]["relief_anisotropy"] > 0.8
    assert by["Plastic099"]["ground_hazards"] == ["flat"]


def test_ground_avoids_hazard_sets_while_any_other_set_survives(index) -> None:
    pbrs = copy.deepcopy(index["pbr"])
    wanted = cp.material_candidates(
        "plain matte ground", None, "free", pbrs, tinted=False, avoid_red=False, ground=True
    )
    top = wanted[0][2]
    for entry in pbrs:
        if entry["name"] == top:
            entry["ground_hazards"] = ["stripes"]
    again = cp.material_candidates(
        "plain matte ground", None, "free", pbrs, tinted=False, avoid_red=False, ground=True
    )
    assert again and top not in [c[2] for c in again]
    for entry in pbrs:
        entry["ground_hazards"] = ["flat"]  # every set hazardous: fall back to the old ranking
    fallback = cp.material_candidates(
        "plain matte ground", None, "free", pbrs, tinted=False, avoid_red=False, ground=True
    )
    assert [c[2] for c in fallback] == [c[2] for c in wanted]


def test_plans_frame_the_play_area_with_a_margin_and_a_surround(card, state, index) -> None:
    plans = compile_fixture(card, state, index).plans
    for plan in plans.values():
        assert plan["camera"]["coverage"] == cp.FRAME_COVERAGE
        surround = plan["surround"]
        assert isinstance(surround["board"], bool) and surround["note"]
        if surround["board"]:
            assert surround["pbr"] != plan["ground"]["pbr"] or surround["pbr"] is None
            delta = abs(
                cp.lightness(surround["expected_rgb"])
                - cp.lightness(plan["ground"]["expected_rgb"])
            )
            assert delta >= cp.SURROUND_MIN_DELTA_L
        render = plan["render"]
        assert render["samples"] == cp.RENDER_SAMPLES and render["denoise"] is True
        transmissive = any(
            b["build"] and b["archetype"] in cp.BUDGET_TRANSMISSIVE_ARCHETYPES
            for b in plan["bindings"]
        )
        assert render["bounces"] == (cp.BOUNCES_TRANSMISSIVE if transmissive else cp.BOUNCES_OPAQUE)
        assert render["caustics"] is transmissive


@pytest.mark.skipif(
    not (REAL_CARDS / "G-13.json").exists() or not REAL_INDEX.exists(), reason="real inputs absent"
)
def test_real_card_indoor_worlds_get_a_board_on_a_separated_surround() -> None:
    card = load(REAL_CARDS / "G-13.json")
    plans = cp.compile_sample(card, g13_like_state(), load(REAL_INDEX), state_ref="/s.json").plans
    boards = 0
    for plan in plans.values():
        category = plan["domain"]["world_category"]
        surround = plan["surround"]
        assert surround["board"] is (
            category in cp.SURROUND_WORDS and category not in cp.OPEN_GROUND_CATEGORIES
        )
        if surround["board"]:
            boards += 1
            ground_l = cp.lightness(plan["ground"]["expected_rgb"])
            assert abs(cp.lightness(surround["expected_rgb"]) - ground_l) >= cp.SURROUND_MIN_DELTA_L
            assert surround["pbr"] is None or surround["pbr"] != plan["ground"]["pbr"]
        hazards = {e["name"]: e.get("ground_hazards") for e in load(REAL_INDEX)["pbr"]}
        assert not hazards.get(plan["ground"]["pbr"]), plan["ground"]
    assert boards >= 3


def test_thin_rim_passing_between_disc_tracks_is_absorbed_by_the_union() -> None:
    """G-3/00000: a 1 px disc rim rides t8 on 31 and t10 on 36 of its 74 frames (91 %).

    No single parent reaches ABSORB_MIN_FRACTION, so the rim was built as its own decal under
    the coin tokens and failed placement at 32-44 px. A thick child, or one that only ever sits
    inside stationary layers, is still not swallowed.
    """

    def track(tid: str, boxes: dict[int, list[float]], stationary: bool = False, thick=None):
        return cp.Layer(
            id=tid,
            kind="track",
            order=0,
            rgb=[45, 81, 155],
            rgbs=[[45, 81, 155]],
            shape_class="curve",
            footprint_px=10.0,
            stationary=stationary,
            frames_present=len(boxes),
            boxes=boxes,
            thickness_px=thick,
        )

    disc_a = track(
        "t8", {f: [100.0 + 5 * f, 100.0, 200.0 + 5 * f, 200.0] for f in range(40)}, thick=90
    )
    disc_b = track(
        "t10", {f: [100.0 + 5 * f, 100.0, 200.0 + 5 * f, 200.0] for f in range(40, 74)}, thick=90
    )
    rim_boxes = {f: [102.0 + 5 * f, 150.0, 110.0 + 5 * f, 198.0] for f in range(74)}
    for f in (37, 38, 39, 70, 71, 72):  # frames where the rim pokes outside both boxes
        rim_boxes[f] = [60.0 + 5 * f, 150.0, 110.0 + 5 * f, 198.0]
    rim = track("t30", rim_boxes, thick=1.0)
    assert cp.absorbing_parent(rim, [disc_a]) is None  # 40 / 74 on its own
    found = cp.absorbing_parent(rim, [disc_a, disc_b])
    assert found is not None and found[0].id == "t8" and found[1] >= cp.ABSORB_MIN_FRACTION
    fat = track("t31", rim_boxes, thick=6.0)
    assert cp.absorbing_parent(fat, [disc_a, disc_b]) is None
    # G-174: a rim track linked across two passing circles spans arcs of both on some frames
    left = track("t2", {f: [100.0, 100.0, 190.0, 190.0] for f in range(20)}, thick=90)
    right = track("t14", {f: [170.0, 100.0, 260.0, 190.0] for f in range(20)}, thick=90)
    spanning = track("t17", {f: [110.0, 105.0, 250.0, 185.0] for f in range(20)}, thick=1.0)
    found = cp.absorbing_parent(spanning, [left, right])
    assert found is not None and found[0].id in ("t2", "t14")
    assert cp.absorbing_parent(spanning, [left]) is None
    body = track("t1", dict(spanning.boxes), thick=1.0)  # G-25: a 20053 px piece read 1 px thick
    body.area_px = 20053.0
    assert cp.absorbing_parent(body, [left, right]) is None
    rest_a = track("s_a", disc_a.boxes, stationary=True, thick=90)
    rest_b = track("s_b", disc_b.boxes, stationary=True, thick=90)
    assert cp.absorbing_parent(rim, [rest_a, rest_b]) is None  # never rides a mover


def test_fade_stage_of_a_growing_mark_is_absorbed_by_the_mark() -> None:
    """G-217/00001: the red ring fades in through a pink ring (frames 21-42) that was built as a
    second hoop under the red one; the red track exists only from frame 34 and grows as arcs."""

    def track(tid: str, rgb: list[int], boxes: dict[int, list[float]]) -> cp.Layer:
        return cp.Layer(
            id=tid,
            kind="track",
            order=0,
            rgb=rgb,
            rgbs=[rgb],
            shape_class="ring",
            footprint_px=70.0,
            stationary=False,
            frames_present=len(boxes),
            boxes=boxes,
            thickness_px=4.48,
        )

    full = [477.0, 477.0, 547.0, 547.0]
    red = track(
        "t1",
        [250, 2, 3],
        {f: [477.0, 477.0, min(547.0, 480.0 + 3 * (f - 33)), 547.0] for f in range(34, 60)},
    )
    pink = track("t0", [247, 108, 112], {f: list(full) for f in range(21, 43)})
    white = [251, 253, 250]
    found = cp.absorbing_parent(pink, [red], white, {"t1"})
    assert found is not None and found[0].id == "t1"
    assert cp.absorbing_parent(pink, [red], white, set()) is None  # not a mark: frames rule
    blue = track("t9", [60, 60, 240], {f: list(full) for f in range(21, 43)})
    assert cp.absorbing_parent(blue, [red], white, {"t1"}) is None  # not on the red's blend


def test_a_speck_in_a_large_parents_own_colour_is_the_parent() -> None:
    """G-222/00002: 41 px of the orange disc's colour at the tangent point (until the mark covers
    them) became a 4 px slab inside the disc's coin; the 5 % parent cap refused the disc."""

    def layer(
        lid: str, kind: str, rgb: list[int], bbox: list[float], area: float, **kw
    ) -> cp.Layer:
        return cp.Layer(
            id=lid,
            kind=kind,
            order=0,
            rgb=rgb,
            rgbs=[rgb],
            shape_class=kw.get("shape", "text"),
            footprint_px=10.0,
            stationary=True,
            frames_present=26,
            area_px=area,
            boxes=kw.get("boxes", {}),
            bbox=bbox if kind == "static" else None,
            thickness_px=kw.get("thick", 1.0),
        )

    frame_area = 1024.0 * 1024.0
    disc = layer(
        "s0", "static", [241, 153, 15], [312, 308, 794, 790], 183023.0, shape="disc", thick=8.3
    )
    box = [377.0, 709.0, 396.0, 727.0]
    speck = layer(
        "t0", "track", [241, 153, 15], None, 41.0, boxes={f: list(box) for f in range(26)}
    )
    assert cp.edge_parent(speck, [disc], frame_area) is disc
    other = layer("t1", "track", [81, 4, 4], None, 41.0, boxes={f: list(box) for f in range(26)})
    assert cp.edge_parent(other, [disc], frame_area) is None  # another colour: still capped


# ------------------------------------------------------------------ answer colour check


def recoloured_track(state: dict[str, Any], track_id: str, rgb: list[int]) -> dict[str, Any]:
    """A copy of ``state`` whose track ``track_id`` is recovered in ``rgb`` on every frame."""
    out = copy.deepcopy(state)
    track = next(t for t in out["tracks"] if t["id"] == track_id)
    track["rgb"] = list(rgb)
    for frame in track["frames"]:
        if "rgb" in frame:
            frame["rgb"] = list(rgb)
    return out


def test_mover_recovered_in_another_hue_family_blocks_when_the_prompt_names_it(
    tmp_path: Path, card, state, index
) -> None:
    """G-13: the orange agent recovered as its yellow waypoints rendered yellow in 25 videos.

    Every gate compares against that same state, so only the card hint can see it: a mover with
    one chromatic hint whose hue family the prompt names and no track within 15 degrees blocks.
    """
    prompt = "Move the pink ball and the blue ball into their matching dashed rings."
    clean = cp.compile_sample(card, state, index, state_ref="x", prompt=prompt)
    check = clean.plans[0]["binding_report"]["answer_colour_check"]
    assert clean.status == "ready" and check["mismatches"] == []
    assert check["checked"] == ["e_ball_pink", "e_ball_blue"]

    shifted = recoloured_track(state, "t0", [240, 140, 196])  # 12 degrees off the pink hint
    assert cp.compile_sample(card, shifted, index, state_ref="x", prompt=prompt).status == "ready"

    yellow = recoloured_track(state, "t0", [250, 230, 40])
    result = cp.compile_sample(card, yellow, index, state_ref="x", prompt=prompt)
    assert result.status == "blocked_state_colour"
    miss = result.plans[0]["binding_report"]["answer_colour_check"]["mismatches"]
    assert [m["element"] for m in miss] == ["e_ball_pink"]
    assert miss[0]["blocking"] and miss[0]["named"] and miss[0]["family"] == ["pink"]
    assert any("e_ball_pink" in r for r in result.reasons)
    out = tmp_path / "plans"
    assert cp.write_result(result, out, allow_blocked=False) == cp.EXIT_BLOCKED
    assert (out / "blocked.json").exists() and not (out / "0.json").exists()

    # an unnamed colour (no prompt, or a prompt without the word) is only a warning
    for text in (None, "Move each ball into its ring."):
        result = cp.compile_sample(card, yellow, index, state_ref="x", prompt=text)
        assert result.status == "ready"
        miss = result.plans[0]["binding_report"]["answer_colour_check"]["mismatches"]
        assert miss and not miss[0]["blocking"]
    # per-sample colour lists never block: the hint may describe another sample
    multi = copy.deepcopy(card)
    pink = next(e for e in multi["elements"] if e["id"] == "e_ball_pink")
    pink["rgb_hint"] = [[240, 146, 176], [40, 200, 90]]
    result = cp.compile_sample(multi, yellow, index, state_ref="x", prompt=prompt + " green")
    assert result.status == "ready"


def test_hue_family_names_and_orange_is_not_yellow() -> None:
    assert cp.hue_family(cp.hsv([252, 156, 12])[0])[0] == "orange"
    assert cp.hue_family(cp.hsv([253, 254, 0])[0])[0] == "yellow"
    assert cp.hue_family(cp.hsv([252, 12, 20])[0])[0] == "red"
    assert cp.hue_distance(cp.hsv([252, 156, 12])[0], cp.hsv([253, 254, 0])[0]) > (
        cp.ANSWER_HUE_FAMILY_MAX_DEG
    )


def test_unbound_answer_element_is_reported_not_blocking(card, state, index) -> None:
    """O-27: target-ring hints 56-83 RGB off the recovered rings left both targets unbound."""
    far = copy.deepcopy(card)
    for element in far["elements"]:
        if element["id"] == "e_ball_blue":
            element["rgb_hint"] = [40, 40, 250]  # far from the recovered (146, 186, 238)
    result = compile_fixture(far, state, index)
    assert result.status == "ready"
    report = result.plans[0]["binding_report"]
    assert "e_ball_blue" in report["answer_elements_without_layers"]
    assert "e_obstacle" not in report["answer_elements_without_layers"]
    assert any("bound to no layer: e_ball_blue" in w for w in report["warnings"])


def test_prompt_is_read_beside_the_state_source(tmp_path: Path) -> None:
    sample = tmp_path / "G-13_x" / "00001"
    sample.mkdir(parents=True)
    (sample / "prompt.txt").write_text("An orange circular agent.")
    state = {"source": str(sample / "ground_truth.mp4")}
    assert cp.load_prompt(state) == "An orange circular agent."
    assert cp.load_prompt({"source": str(tmp_path / "nope" / "ground_truth.mp4")}) is None
    explicit = tmp_path / "p.txt"
    explicit.write_text("explicit")
    assert cp.load_prompt(state, explicit) == "explicit"


def test_a_filled_body_bound_as_a_decal_is_not_laid_as_a_thin_mark(card, state, index) -> None:
    """G-3/00001: a 124 px square recovered as a 2.82 px polyline got a mark presentation."""
    plan = compile_fixture(card, state, index).plans[0]
    assert (binding(plan, "s0")["presentation"] or {}).get("mark") is True  # the ring is a mark
    solid = copy.deepcopy(state)
    ring = solid["static_layers"][0]
    ring.update({"shape_class": "polyline", "bbox": [150, 115, 220, 185], "area": 4600})
    plan = compile_fixture(card, solid, index).plans[0]
    s0 = binding(plan, "s0")
    assert s0["element"] == "e_target_pink" and s0["answer_bearing"] is True
    assert s0["presentation"] is None
    layers = {layer.id: layer for layer in cp.state_layers(solid)}
    assert layers["s0"].body and not layers["s1"].body


def test_soft_clash_keeps_an_achromatic_mark_off_a_ground_of_its_lightness() -> None:
    """G-240/00001 d4: black borders on a (68, 68, 70) felt passed colours_clash (V 0.27)."""
    black, felt = [1, 1, 1], [68, 68, 70]
    assert not cp.colours_clash(felt, black)
    assert cp.soft_clash(felt, black)
    assert not cp.soft_clash([181, 181, 181], black)
    # A chromatic ink keeps the solid rule: its presentation lights it on a dark ground.
    assert not cp.soft_clash([30, 32, 35], [250, 1, 2])
    assert cp.soft_clash([200, 60, 50], [220, 40, 40])
