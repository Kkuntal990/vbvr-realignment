"""Tests for the five real-v2 pilot cards (``configs/bench500/pilot/<F>.json``).

The pilot cards are the card side of ``docs/real-v2/SPEC.md`` section 5: five families, two
stagings each, every identifier pinned by ``docs/real-v2/PILOT.json``. These tests hold the
cards to that contract without needing the object / environment registries (another builder's
module): every key is checked against PILOT.json, and the registry-backed checks skip with a
reason until the registries land.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts" / "bench500"))

import validate_cards as vc  # noqa: E402

PILOT_JSON = REPO / "docs" / "real-v2" / "PILOT.json"
PILOT_DIR = REPO / "configs" / "bench500" / "pilot"
FAMILIES_DIR = REPO / "configs" / "bench500" / "families"
OBJECTS_DIR = REPO / "configs" / "bench500" / "objects"
ENVIRONMENTS_DIR = REPO / "configs" / "bench500" / "environments"
DOMAIN_REGISTRY = REPO / "configs" / "bench500" / "domain_registry.json"
REVIEW_SHEET = REPO / "docs" / "real-v2" / "PILOT-REVIEW-SHEET.md"

PILOT: dict[str, Any] = json.loads(PILOT_JSON.read_text())
FAMILIES: list[str] = [p["family"] for p in PILOT["pilot"]]

# SPEC section 2.2: the v1 fields a v2 card carries unchanged.
UNCHANGED = (
    "family",
    "split",
    "generator",
    "task",
    "reasoning_type",
    "tier",
    "view",
    "elements",
    "roles_vocab",
    "dynamics",
    "recovery",
    "plugin",
    "risks",
)
TOP_LEVEL = {"schema", "domains", *UNCHANGED}
DOMAIN_KEYS = {
    "index",
    "key",
    "environment",
    "surface",
    "camera",
    "element_map",
    "structure_map",
    "description",
    "answer_preservation",
    "distinct_from",
}
ENTRY_KEYS = {"element", "colour_rule", "overrides", "pose_deg", "scale_anchor", "notes"}
# Dotted override paths start at one of the descriptor's top-level fields (SPEC section 2.1).
DESCRIPTOR_FIELDS = {
    "build",
    "footprint",
    "size_m",
    "height_ratio",
    "colour",
    "heading",
    "dynamics",
}

KIT_KEYS: set[str] = set(PILOT["objects"]["kit"])
STRUCTURE_KEYS: set[str] = set(PILOT["objects"]["structure_bindings"])
OBJECT_KEYS: set[str] = {
    key
    for kind, keys in PILOT["objects"].items()
    if kind not in {"kit", "structure_bindings"}
    for key in keys
}
BODY_KEYS: set[str] = set(PILOT["objects"]["solid"]) | set(PILOT["objects"]["flat_item"]) | KIT_KEYS

# SPEC section 5 (and the worked examples 2.3 / 2.4): the bindings the owner asked to see.
EXPECTED_BINDINGS: dict[tuple[str, int], dict[str, str]] = {
    ("O-15", 0): {
        "e_ball": "billiard_ball",
        "e_trail": "chalk_trail",
        "e_velocity_arrow": "chalk_arrow",
        "e_stop_marker": "chalk_dot",
        "e_box_wall": "cushion_rail",
    },
    ("O-15", 1): {
        "e_ball": "hockey_puck",
        "e_trail": "marker_trail",
        "e_stop_marker": "led_dot",
        "e_box_wall": "table_rail",
    },
    ("G-3", 0): {
        piece: "cookie_kit"
        for piece in (
            "e_disc_blue",
            "e_disc_red",
            "e_disc_orange",
            "e_square_orange",
            "e_square_green",
            "e_square_blue",
            "e_triangle_orange",
        )
    },
    ("G-3", 1): {
        piece: "foam_cutout_kit"
        for piece in (
            "e_disc_blue",
            "e_disc_red",
            "e_disc_orange",
            "e_square_orange",
            "e_square_green",
            "e_square_blue",
            "e_triangle_orange",
        )
    },
    ("O-22", 0): {
        "e_block": "wood_block",
        "e_target_block": "wood_block",
        "e_platform": "bench_lip",
        "e_divider": "rod",
        "e_header_text": "label_card",
        "e_move_counter": "label_card",
        "e_solved_text": "printed_card",
    },
    ("O-22", 1): {
        "e_block": "stage_crate",
        "e_target_block": "stage_crate",
        "e_platform": "deck_edge",
        "e_solved_text": "led_sign",
    },
    ("G-206", 0): {
        "e_pentagon": "foam_cutout_kit",
        "e_distractor": "foam_cutout_kit",
        "e_mark_ring": "led_ring",
    },
    ("G-206", 1): {
        "e_pentagon": "sign_blank_kit",
        "e_distractor": "sign_blank_kit",
        "e_mark_ring": "paint_ring",
    },
    ("G-158", 0): {
        "e_solid_point": "hockey_puck",
        "e_hollow_point": "o_ring",
        "e_mark_ring": "hoop",
    },
    ("G-158", 1): {"e_solid_point": "cookie_kit", "e_hollow_point": "donut", "e_mark_ring": "hoop"},
}
EXPECTED_ANCHOR: dict[tuple[str, int], str] = {
    ("O-15", 0): "e_ball",
    ("O-15", 1): "e_ball",
    ("G-3", 0): "e_disc_blue",
    ("G-3", 1): "e_disc_blue",
    ("O-22", 0): "e_block",
    ("O-22", 1): "e_block",
    ("G-206", 0): "e_pentagon",
    ("G-206", 1): "e_pentagon",
    ("G-158", 0): "e_solid_point",
    ("G-158", 1): "e_hollow_point",
}
# Kit-member gaps the cards knowingly carry against PILOT.json's *required* members (the landed
# descriptor may add more): G-3's squares are declared ``square|rect`` and the required
# cookie_kit members have no ``rect``.
KNOWN_KIT_GAPS: set[tuple[str, str]] = {("cookie_kit", "rect")}
# Non-answer elements a card leaves unbound on purpose, with the reason in the domain's
# description: G-3's ~2 px outline is merged into each piece by the rigid_pieces plugin and no
# kit has a ``polyline`` member, so validate_cards v2 refuses any kit binding for it.
UNMAPPED_BY_DESIGN: set[tuple[str, str]] = {("G-3", "e_outline_dark")}


def load(path: Path) -> Any:
    return json.loads(path.read_text())


def pilot_card(family: str) -> dict[str, Any]:
    return load(PILOT_DIR / f"{family}.json")


def v1_card(family: str) -> dict[str, Any]:
    return load(FAMILIES_DIR / f"{family}.json")


def elements_by_id(card: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {e["id"]: e for e in card["elements"]}


def bindings_of(domain: dict[str, Any]) -> dict[str, str]:
    """Element -> bound key over element_map (object or kit) and structure_map."""
    out: dict[str, str] = {}
    for entry in domain["element_map"]:
        out[entry["element"]] = entry.get("object") or entry.get("kit")
    out.update(domain["structure_map"])
    return out


def sentences(text: str) -> int:
    """Count sentence terminators followed by whitespace or the end of the text."""
    return len(re.findall(r"[.!?](?=\s|$)", text.strip()))


def pilot_domains() -> list[tuple[str, int]]:
    return [(p["family"], d["index"]) for p in PILOT["pilot"] for d in p["domains"]]


def validator_supports_v2() -> bool:
    return PILOT["card_schema"] in Path(vc.__file__).read_text()


def registries_present() -> bool:
    return OBJECTS_DIR.is_dir() and ENVIRONMENTS_DIR.is_dir()


# ------------------------------------------------------------------------ files and copies


def test_pilot_dir_holds_exactly_the_five_families() -> None:
    assert sorted(p.stem for p in PILOT_DIR.glob("*.json")) == sorted(FAMILIES)


@pytest.mark.parametrize("family", FAMILIES)
def test_schema_family_and_top_level_keys(family: str) -> None:
    card = pilot_card(family)
    assert card["schema"] == PILOT["card_schema"]
    assert card["family"] == family
    assert set(card) == TOP_LEVEL, sorted(set(card) ^ TOP_LEVEL)
    assert card["plugin"]["needed"] in (True, False)


@pytest.mark.parametrize("family", FAMILIES)
def test_unchanged_fields_are_copied_from_the_v1_card(family: str) -> None:
    v1 = v1_card(family)
    card = pilot_card(family)
    for key in UNCHANGED:
        if key in v1:
            assert card[key] == v1[key], key
        else:
            # O-15's v1 card never carried roles_vocab; the pilot card adds the standard string.
            assert key == "roles_vocab"
            assert card[key] == v1_card("G-206")["roles_vocab"]


@pytest.mark.parametrize("family", FAMILIES)
def test_production_card_is_still_v1_and_valid(family: str) -> None:
    path = FAMILIES_DIR / f"{family}.json"
    card = load(path)
    assert card["schema"] == vc.CARD_SCHEMA
    assert vc.validate_card(card, path).failures == []


# ------------------------------------------------------------------------ pinned identifiers


@pytest.mark.parametrize("family", FAMILIES)
def test_domains_are_exactly_the_pinned_pilot_stagings(family: str) -> None:
    card = pilot_card(family)
    pinned = next(p for p in PILOT["pilot"] if p["family"] == family)["domains"]
    assert [d["index"] for d in card["domains"]] == [0, 1]
    for got, want in zip(card["domains"], pinned, strict=True):
        for key in ("index", "key", "environment", "surface", "camera"):
            assert got[key] == want[key], (family, want["index"], key)
        assert set(got) == DOMAIN_KEYS, sorted(set(got) ^ DOMAIN_KEYS)


@pytest.mark.parametrize("family", FAMILIES)
def test_domain_keys_are_prefixed_unique_and_new(family: str) -> None:
    card = pilot_card(family)
    prefix = vc.key_prefix(family)
    production_keys = {
        d["key"] for path in FAMILIES_DIR.glob("*.json") for d in load(path)["domains"]
    }
    ledger_keys = {row["key"] for row in load(DOMAIN_REGISTRY)["rows"]}
    keys = [d["key"] for d in card["domains"]]
    assert len(set(keys)) == len(keys)
    for key in keys:
        assert key.startswith(prefix)
        assert vc.KEY_BODY.fullmatch(key[len(prefix) :])
        assert key not in production_keys, key
        assert key not in ledger_keys, key


def test_domain_keys_unique_across_the_five_cards() -> None:
    keys = [d["key"] for family in FAMILIES for d in pilot_card(family)["domains"]]
    assert len(keys) == 10 and len(set(keys)) == 10


@pytest.mark.parametrize(("family", "index"), pilot_domains())
def test_environment_surface_and_camera_are_pinned_vocabulary(family: str, index: int) -> None:
    card = pilot_card(family)
    domain = card["domains"][index]
    assert domain["environment"] in PILOT["environments"]
    assert domain["surface"] in PILOT["surface_classes"]
    assert domain["camera"] in vc.CAMERAS
    assert domain["camera"] in vc.CAMERAS_FOR_VIEW[card["view"]]


@pytest.mark.parametrize("family", FAMILIES)
def test_two_domains_do_not_share_environment_and_surface(family: str) -> None:
    pairs = [(d["environment"], d["surface"]) for d in pilot_card(family)["domains"]]
    assert len(set(pairs)) == len(pairs)


# ------------------------------------------------------------------------ element maps


@pytest.mark.parametrize(("family", "index"), pilot_domains())
def test_every_non_background_element_is_mapped_exactly_once(family: str, index: int) -> None:
    card = pilot_card(family)
    domain = card["domains"][index]
    elements = elements_by_id(card)
    mapped = [e["element"] for e in domain["element_map"]] + list(domain["structure_map"])
    assert len(set(mapped)) == len(mapped), "an element is mapped twice"
    background = {eid for eid, e in elements.items() if e["role"] == "background"}
    assert not background & set(mapped), "background elements are never mapped"
    by_design = {eid for fam, eid in UNMAPPED_BY_DESIGN if fam == family}
    for eid in by_design:
        assert not elements[eid]["answer_bearing"], eid
        assert eid in domain["description"], f"{eid} unbound without a stated reason"
    assert set(mapped) == set(elements) - background - by_design


@pytest.mark.parametrize(("family", "index"), pilot_domains())
def test_element_map_entries_have_the_v2_shape(family: str, index: int) -> None:
    card = pilot_card(family)
    elements = elements_by_id(card)
    for entry in card["domains"][index]["element_map"]:
        assert ("object" in entry) != ("kit" in entry), entry["element"]
        assert set(entry) - {"object", "kit"} == ENTRY_KEYS, entry["element"]
        assert entry["colour_rule"] in vc.COLOUR_RULES
        if elements[entry["element"]]["answer_bearing"]:
            assert entry["colour_rule"] != "free", entry["element"]
        assert isinstance(entry["overrides"], dict)
        for path in entry["overrides"]:
            assert path.split(".")[0] in DESCRIPTOR_FIELDS, path
        assert entry["pose_deg"] is None or isinstance(entry["pose_deg"], (int, float))
        assert isinstance(entry["scale_anchor"], bool)
        assert isinstance(entry["notes"], str) and entry["notes"]


@pytest.mark.parametrize(("family", "index"), pilot_domains())
def test_every_mapped_key_is_pinned_in_pilot_json(family: str, index: int) -> None:
    domain = pilot_card(family)["domains"][index]
    for entry in domain["element_map"]:
        if "object" in entry:
            assert entry["object"] in OBJECT_KEYS, entry["object"]
        else:
            assert entry["kit"] in KIT_KEYS, entry["kit"]
    for element, binding in domain["structure_map"].items():
        assert binding in STRUCTURE_KEYS, (element, binding)


@pytest.mark.parametrize(("family", "index"), pilot_domains())
def test_exactly_one_scale_anchor_on_a_body(family: str, index: int) -> None:
    domain = pilot_card(family)["domains"][index]
    anchors = [e for e in domain["element_map"] if e["scale_anchor"]]
    assert len(anchors) == 1
    assert anchors[0]["element"] == EXPECTED_ANCHOR[(family, index)]
    assert (anchors[0].get("object") or anchors[0].get("kit")) in BODY_KEYS


@pytest.mark.parametrize(("family", "index"), pilot_domains())
def test_spec_section5_bindings(family: str, index: int) -> None:
    got = bindings_of(pilot_card(family)["domains"][index])
    for element, key in EXPECTED_BINDINGS[(family, index)].items():
        assert got.get(element) == key, (element, got.get(element))


@pytest.mark.parametrize(("family", "index"), pilot_domains())
def test_facts_are_one_sentence_each(family: str, index: int) -> None:
    domain = pilot_card(family)["domains"][index]
    for key in ("answer_preservation", "distinct_from"):
        text = domain[key]
        assert text.strip(), key
        assert sentences(text) <= 1, (key, text)
    assert domain["description"].strip()


def test_kit_unions_are_covered_except_the_known_gaps() -> None:
    """A union element bound to a kit must be covered by every class it names (SPEC 2.1)."""
    gaps: set[tuple[str, str]] = set()
    for family in FAMILIES:
        card = pilot_card(family)
        elements = elements_by_id(card)
        for domain in card["domains"]:
            for entry in domain["element_map"]:
                if "kit" not in entry:
                    continue
                members = set(PILOT["kit_members_required"][entry["kit"]])
                for cls in vc.split_shape_classes(elements[entry["element"]]["shape_class"]):
                    if cls not in members:
                        gaps.add((entry["kit"], cls))
    assert gaps == KNOWN_KIT_GAPS


def test_worked_example_o15_domain0_matches_spec() -> None:
    domain = pilot_card("O-15")["domains"][0]
    assert domain["structure_map"] == {"e_box_wall": "cushion_rail"}
    assert domain["description"] == (
        "pool table, tournament-green cloth, ball rolls and rebounds off the cushions; chalk "
        "shed behind it"
    )
    assert domain["answer_preservation"] == (
        "the ball is keyframed on the recovered track; the cushions stand on the recovered rect "
        "at its exact footprint; trail and dot are the recovered masks"
    )
    assert domain["distinct_from"] == "domain 1 is air_hockey_table / P"


def test_worked_example_g206_domain0_matches_spec() -> None:
    domain = pilot_card("G-206")["domains"][0]
    pentagon = next(e for e in domain["element_map"] if e["element"] == "e_pentagon")
    assert pentagon["overrides"] == {"size_m.nominal": 0.10}
    assert pentagon["scale_anchor"] is True
    assert domain["structure_map"] == {}
    assert domain["distinct_from"] == (
        "domain 1 is parking_lot / D with sign_blank_kit and a paint-robot ring"
    )


def test_g206_sign_yard_scale_is_a_different_scale() -> None:
    """SPEC section 5 wants the same pentagon under two very different scales.

    The section's 0.85 m / 6.4 m figures assumed a ~120 px pentagon; 00000's is ~195 px, so
    the sign blank is the 0.9 m size (0.75 m lands the frame under parking_lot's 4 m floor).
    The invariant is the ratio, not the illustrative numbers.
    """
    domains = pilot_card("G-206")["domains"]
    sizes = [
        next(e for e in d["element_map"] if e["element"] == "e_pentagon")["overrides"][
            "size_m.nominal"
        ]
        for d in domains
    ]
    assert sizes[1] / sizes[0] >= 5.0


# ------------------------------------------------------------------------ anchor arithmetic

STATE_ROOTS = (
    REPO / "outputs" / "bench500-blender" / "state",
    REPO / "outputs" / "bench500-blender" / "state-local",
)
# Shape families of the v1 binder (interfaces doc section 4, "Binding rules"); an element and
# a layer bind when they share a class or a family, or when either side is polygon/region.
SHAPE_FAMILIES = (
    {"disc", "dot", "ring"},
    {"rect", "square"},
    {"square", "dot"},
    {"triangle", "polygon", "arrow"},
    {"line", "polyline", "curve", "arrow"},
    {"grid", "line", "polyline"},
    {"ring", "curve", "polyline"},
)


def state_for(family: str) -> dict[str, Any] | None:
    for root in STATE_ROOTS:
        path = root / family / "00000" / "state.json"
        if path.is_file():
            return load(path)
    return None


def shapes_compatible(element_shapes: list[str], layer_shape: str) -> bool:
    wild = {"polygon", "region"}
    if layer_shape in wild or wild & set(element_shapes):
        return True
    for shape in element_shapes:
        if shape == layer_shape or any({shape, layer_shape} <= fam for fam in SHAPE_FAMILIES):
            return True
    return False


def anchor_short_side_px(card: dict[str, Any], element: str, state: dict[str, Any]) -> int:
    """Largest short bbox side over the layers that bind the element (colour <= 40, shape)."""
    spec = elements_by_id(card)[element]
    hints = spec["rgb_hint"]
    hints = hints if isinstance(hints[0], list) else [hints]
    shapes = vc.split_shape_classes(spec["shape_class"])
    best = 0
    layers = [(s["rgb"], s["shape_class"], s["bbox"]) for s in state["static_layers"]]
    layers += [(t["rgb"], t["shape_class"], t["frames"][0]["bbox"]) for t in state["tracks"]]
    for rgb, shape, bbox in layers:
        close = min(sum((a - b) ** 2 for a, b in zip(rgb, h, strict=True)) ** 0.5 for h in hints)
        if close > 40 or not shapes_compatible(shapes, shape):
            continue
        best = max(best, min(bbox[2] - bbox[0], bbox[3] - bbox[1]))
    return best


@pytest.mark.parametrize(("family", "index"), pilot_domains())
def test_anchor_scale_lands_inside_object_and_environment_frames(family: str, index: int) -> None:
    """metres_per_px = size_m / footprint_px(anchor) (SPEC D6) must give an admissible frame."""
    if not registries_present():
        pytest.skip("object/environment registries not on disk yet (registries builder)")
    state = state_for(family)
    if state is None:
        pytest.skip(f"no 00000 state for {family} under {[str(r) for r in STATE_ROOTS]}")
    card = pilot_card(family)
    domain = card["domains"][index]
    anchor = next(e for e in domain["element_map"] if e["scale_anchor"])
    key = anchor.get("object") or anchor.get("kit")
    descriptor = load(OBJECTS_DIR / f"{key}.json")
    env = load(ENVIRONMENTS_DIR / f"{domain['environment']}.json")
    size = dict(descriptor["size_m"])
    for path, value in anchor["overrides"].items():
        if path.startswith("size_m."):
            size[path.split(".", 1)[1]] = value
    px = anchor_short_side_px(card, anchor["element"], state)
    assert px > 0, f"no layer of {family}/00000 binds the anchor {anchor['element']}"
    metres_per_px = size["nominal"] / px
    frame_m = min(state["width"], state["height"]) * metres_per_px
    low = max(descriptor["frame_m"][0], env["scale"]["frame_m"][0])
    high = min(descriptor["frame_m"][1], env["scale"]["frame_m"][1])
    assert low <= frame_m <= high, (domain["key"], px, metres_per_px, frame_m, (low, high))


# ------------------------------------------------------------------------ registry-backed


def test_validate_cards_v2_accepts_the_pilot_cards() -> None:
    if not validator_supports_v2():
        pytest.skip("validate_cards.py has no bench500-card/v2 path yet (registries builder)")
    if not registries_present():
        pytest.skip("object/environment registries not on disk yet (registries builder)")
    reports = vc.validate_paths(sorted(PILOT_DIR.glob("*.json")))
    assert all(r.ok for r in reports), [r.failures for r in reports if not r.ok]


def test_every_mapped_key_resolves_in_the_registries() -> None:
    if not registries_present():
        pytest.skip("object/environment registries not on disk yet (registries builder)")
    for family in FAMILIES:
        card = pilot_card(family)
        for domain in card["domains"]:
            env = load(ENVIRONMENTS_DIR / f"{domain['environment']}.json")
            assert env["schema"] == PILOT["environment_schema"]
            assert env["id"] == domain["environment"]
            assert domain["surface"] in env["surface"], (domain["key"], domain["surface"])
            assert domain["camera"] in env["views"], (domain["key"], domain["camera"])
            offered = set(env["structure_bindings"].values())
            for element, binding in domain["structure_map"].items():
                assert binding in offered, (domain["key"], element, binding)
            for entry in domain["element_map"]:
                key = entry.get("object") or entry.get("kit")
                descriptor = load(OBJECTS_DIR / f"{key}.json")
                assert descriptor["schema"] == PILOT["object_schema"]
                assert descriptor["key"] == key
                if "kit" in entry:
                    assert descriptor["kind"] == "kit"
                    required = set(PILOT["kit_members_required"][key])
                    assert required <= set(descriptor["members"]), key


# ------------------------------------------------------------------------ review sheet


def test_review_sheet_covers_all_ten_stagings() -> None:
    text = REVIEW_SHEET.read_text()
    for family in FAMILIES:
        for domain in pilot_card(family)["domains"]:
            assert domain["key"] in text, domain["key"]
