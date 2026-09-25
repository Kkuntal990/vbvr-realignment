"""Asset index provenance and the material vocabulary the family cards ask for."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts" / "bench500"))

import asset_tags as at  # noqa: E402

REAL_INDEX = REPO / "configs" / "bench500" / "asset_index.json"


def test_read_provenance_uses_the_sidecar_and_falls_back(tmp_path: Path) -> None:
    pytest.importorskip("cv2")
    import asset_index as ai

    with_sidecar = tmp_path / "Tatami001"
    with_sidecar.mkdir()
    (with_sidecar / "SOURCE.json").write_text(
        json.dumps(
            {
                "source": "ambientCG",
                "licence": "CC0 1.0",
                "url": "https://ambientcg.com/view?id=Tatami001",
            }
        )
    )
    assert ai.read_provenance(with_sidecar) == (
        "ambientCG",
        "CC0 1.0",
        "https://ambientcg.com/view?id=Tatami001",
    )
    bare = tmp_path / "Mystery001"
    bare.mkdir()
    assert ai.read_provenance(bare) == (ai.UNKNOWN_SOURCE, None, None)
    broken = tmp_path / "Broken001"
    broken.mkdir()
    (broken / "SOURCE.json").write_text("{not json")
    assert ai.read_provenance(broken) == (ai.UNKNOWN_SOURCE, None, None)


def test_index_carries_provenance_and_new_material_tags(tmp_path: Path) -> None:
    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    import asset_index as ai

    rng = np.random.default_rng(0)

    def write_set(name: str, bgr: tuple[int, int, int], sidecar: dict | None) -> None:
        folder = tmp_path / "pbr" / name
        folder.mkdir(parents=True)
        grain = rng.integers(-1, 2, size=(256, 256, 1))
        image = np.clip(np.array(bgr)[None, None, :] + grain, 0, 255).astype(np.uint8)
        cv2.imwrite(str(folder / f"{name}_1K-JPG_Color.png"), image)
        if sidecar is not None:
            (folder / "SOURCE.json").write_text(json.dumps(sidecar))

    write_set("Tatami003", (90, 120, 166), {"source": "ambientCG", "licence": "CC0 1.0"})
    write_set("SlateFloor", (30, 30, 42), {"source": "Poly Haven", "url": "https://polyhaven.com"})
    write_set("Cork002", (102, 130, 175), None)
    pbrs = {p["name"]: p for p in ai.build_index(tmp_path)["pbr"]}
    assert pbrs["Tatami003"]["source"] == "ambientCG"
    assert pbrs["Tatami003"]["licence"] == "CC0 1.0" and pbrs["Tatami003"]["url"] is None
    assert {"tatami", "woven"} <= set(pbrs["Tatami003"]["tags"])
    assert pbrs["Tatami003"]["tile_world"] == at.TILE_WORLD_BY_TAG["tatami"]
    assert pbrs["SlateFloor"]["source"] == "Poly Haven" and "stone" in pbrs["SlateFloor"]["tags"]
    assert pbrs["Cork002"]["source"] == ai.UNKNOWN_SOURCE and pbrs["Cork002"]["licence"] is None
    assert "cork" in pbrs["Cork002"]["tags"]


def test_new_material_words_map_to_tags() -> None:
    assert at.material_tags_for_words(["tarmac"]) == ["asphalt", "concrete"]
    assert at.material_tags_for_words(["tatami"]) == ["tatami", "woven"]
    assert at.material_tags_for_words(["wicker"]) == ["woven"]
    assert at.material_tags_for_words(["cork", "pinboard"]) == ["cork"]
    assert at.material_tags_for_words(["stucco"]) == ["plaster"]
    assert at.material_tags_for_words(["travertine"]) == ["marble", "stone"]
    assert at.material_tags_for_words(["linoleum"]) == ["plastic"]


def test_straw_as_a_colour_does_not_become_a_woven_ground() -> None:
    weights = at.weighted_material_tags(at.text_words("pale straw-coloured dry close-mown turf"))
    assert "woven" not in weights and weights["grass"] == 1.0


def test_glass_and_water_are_procedural_classes_not_scan_tags() -> None:
    words = at.text_words("glossy near-black glass counter top | black glass")
    assert at.procedural_material_classes(words) == ["glass"]
    assert at.weighted_material_tags(words) == {}
    water = at.text_words("still dark water over a black pool liner")
    assert at.procedural_material_classes(water) == ["water"]
    assert at.procedural_material_classes(at.text_words("matte charcoal laminate")) == []


@pytest.mark.skipif(not REAL_INDEX.exists(), reason="real asset index absent")
def test_real_index_is_licensed_and_covers_dark_ground_classes() -> None:
    pbrs = json.loads(REAL_INDEX.read_text())["pbr"]
    for entry in pbrs:
        assert entry["source"] in {"ambientCG", "Poly Haven"}, entry["name"]
        assert entry["licence"] == "CC0 1.0" and entry["url"], entry["name"]

    def dark(tag: str, max_value: float = 0.35) -> list[str]:
        return [e["name"] for e in pbrs if tag in e["tags"] and e["value"] <= max_value]

    # The classes the cards' dark grounds name (black tatami is a tint of a tatami scan).
    for tag in ("asphalt", "marble", "terrazzo", "rubber", "carpet", "stone", "tile", "wood"):
        assert dark(tag), tag
    for tag in ("tatami", "woven", "cork", "plaster"):
        assert any(tag in e["tags"] for e in pbrs), tag
