"""Contract tests for the three-variant registry and the VIPE-grade prompt builders."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "natural_alt"))

import bench500  # noqa: E402
import generic_theme as GT  # noqa: E402
import google_client as G  # noqa: E402


def variant(key: str, vid: str) -> dict:
    """A minimal but complete v3 variant spec."""
    return {
        "key": key,
        "variant": vid,
        "domain_tag": key,
        "scene": f"a {key} seen from directly above",
        "camera": "from directly above",
        "ground_abstract": "the plain white background",
        "ground": "a scrubbed beech worktop, filling the whole frame",
        "setting": "a working bakery kitchen",
        "lighting": "Light comes from a window to the left, raking across the worktop.",
        "props": ["a folded linen cloth at the top right corner", "a dusted flour scoop far left"],
        "style": "Shot as a documentary photograph, shallow depth of field.",
        "motion_detail": "The tin rolls rather than slides, its seam turning as it goes.",
        "elements": [
            {
                "abstract": "the red circle near the bottom",
                "real": "a round red biscuit tin lid, the same red",
                "detail": "Its rim is rolled and slightly dented on one side.",
                "kind": "mover",
                "hue": 1,
                "match": "largest",
            }
        ],
        "motion": "The red lid rolls to the right and stops where <LAST_FRAME> shows it.",
        "bans": "hands, people, labels or text",
    }


def test_load_specs_v3_three_variants(tmp_path: Path) -> None:
    """A family's three stagings load in order with their variant ids."""
    reg = tmp_path / "reg.json"
    reg.write_text(
        json.dumps(
            {
                "G-8": {
                    "variants": [variant("bakery", "A"), variant("pool", "B"), variant("yard", "C")]
                }
            }
        )
    )
    specs = bench500.load_specs(reg)
    assert list(specs) == ["G-8"]
    assert [s["variant"] for s in specs["G-8"]] == ["A", "B", "C"]
    assert [s["key"] for s in specs["G-8"]] == ["bakery", "pool", "yard"]
    assert all(s["family"] == "G-8" for s in specs["G-8"])


def test_load_specs_filters_by_variant_id(tmp_path: Path) -> None:
    """``--variants B`` selects one staging without renumbering the rest."""
    reg = tmp_path / "reg.json"
    reg.write_text(
        json.dumps(
            {
                "G-8": {
                    "variants": [variant("bakery", "A"), variant("pool", "B"), variant("yard", "C")]
                }
            }
        )
    )
    specs = bench500.load_specs(reg, ["B"])
    assert [s["key"] for s in specs["G-8"]] == ["pool"]


def test_load_specs_reads_the_v1_chosen_shape(tmp_path: Path) -> None:
    """The one-variant-per-family registry still loads, as variant A."""
    reg = tmp_path / "reg.json"
    reg.write_text(json.dumps({"G-8": {"chosen": variant("bakery", "")}}))
    specs = bench500.load_specs(reg)
    assert [s["variant"] for s in specs["G-8"]] == ["A"]


def test_load_specs_rejects_duplicate_keys(tmp_path: Path) -> None:
    """Two stagings of one family may not share a key: they would share an output directory."""
    reg = tmp_path / "reg.json"
    reg.write_text(
        json.dumps({"G-8": {"variants": [variant("bakery", "A"), variant("bakery", "B")]}})
    )
    with pytest.raises(ValueError, match="duplicate variant keys"):
        bench500.load_specs(reg)


def staging(**kw: object) -> GT.Staging:
    """A staging carrying every VIPE field."""
    base = dict(
        family="G-8",
        key="bakery",
        scene="a bakery worktop seen from directly above",
        camera="from directly above",
        ground_abstract="the plain white background",
        ground="a scrubbed beech worktop",
        elements=[
            GT.Element(
                "the red circle",
                "a round red biscuit tin lid",
                track=1,
                kind="mover",
                detail="Its rim is rolled and dented on one side.",
            )
        ],
        motion="The lid rolls right and stops where <LAST_FRAME> shows it.",
        setting="a working bakery kitchen",
        lighting="Light rakes in from a window to the left.",
        props=("a folded linen cloth at the top right", "a flour scoop far left"),
        style="Shot as a documentary photograph.",
        motion_detail="The lid rolls rather than slides.",
    )
    base.update(kw)
    return GT.Staging(**base)  # type: ignore[arg-type]


def test_rich_prompt_carries_every_vipe_clause() -> None:
    """Detail, props, lighting and style all reach the first-plate prompt at level rich."""
    p = GT.prompt_first(staging(), "rich")
    assert "rolled and dented" in p
    assert "folded linen cloth at the top right" in p
    assert "rakes in from a window" in p
    assert "documentary photograph" in p
    assert "a working bakery kitchen" in p
    # the preserve clause must stay LAST: it is the instruction the edit must not lose
    assert p.rstrip().endswith("Add nothing else.")


def test_thin_prompt_drops_them_all() -> None:
    """The thin arm is the pre-2026-09-17 recipe, so the cost of detail stays measurable."""
    p = GT.prompt_first(staging(), "thin")
    for absent in ("rolled and dented", "linen cloth", "rakes in", "documentary", "bakery kitchen"):
        assert absent not in p
    assert "a round red biscuit tin lid" in p


def test_rich_prompt_degrades_to_thin_without_the_new_fields() -> None:
    """An old spec with no VIPE fields gains the opening lock and nothing else."""
    bare = staging(
        setting="",
        lighting="",
        props=(),
        style="",
        elements=[GT.Element("the red circle", "a lid")],
    )
    rich, thin = GT.prompt_first(bare, "rich"), GT.prompt_first(bare, "thin")
    # rich adds only STRUCTURAL clauses -- the lock and the edge-to-edge rule, both true of
    # every staging -- and no authored content, because this spec has none to add
    assert "keeps its exact position, size, shape, outline and colour" in rich
    assert "runs past all four edges" in rich
    for clause in ("Every object in the source", "That surface runs past all four edges"):
        assert clause not in thin
    body = rich[rich.index("The scene is") :]
    assert (
        body.replace(
            "That surface runs past all four edges of the picture: no table edge, rim, border, "
            "tray or floor is visible around it. ",
            "",
        )
        == thin[thin.index("The scene is") :]
    )


def test_the_lock_forbids_a_hollow_replacement() -> None:
    """MEASURED 2026-09-17: three of three G-8 plates turned filled shapes into hollow frames.

    ``gate_first`` needs a blob of the object's hue at least a quarter of its abstract area,
    so a ring of the right colour around a compost-coloured middle reads as absent (the green
    rectangle came back ``inf``).
    """
    p = GT.prompt_first(staging(), "rich")
    assert "one solid area of that colour" in p
    assert "never a hollow outline, ring, frame or rim" in p


def test_the_lock_is_bracketed_at_both_ends() -> None:
    """Attention thins out over later clauses, and Google's own edit formula preserves last."""
    p = GT.prompt_first(staging(), "rich")
    opening = p.index("keeps its exact position")
    closing = p.index("Keep every object listed above")
    assert opening < p.index("The scene is") < closing
    assert p.rstrip().endswith("Add nothing else.")


def test_video_prompt_stays_short_and_names_both_roles() -> None:
    """The plates carry appearance; the video prompt adds at most one motion sentence."""
    rich = GT.prompt_video(staging(), "rich")
    thin = GT.prompt_video(staging(), "thin")
    assert "<FIRST_FRAME>" in rich and "<LAST_FRAME>" in rich
    assert "rolls rather than slides" in rich
    assert "rolls rather than slides" not in thin
    assert len(rich.split()) < 90


def test_key_pool_is_index_pinned(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """One shard holds one key for its whole life, so an interaction resumes on its own key."""
    pool = tmp_path / "keys.json"
    pool.write_text(
        json.dumps(
            {
                "version": 1,
                "keys": [
                    {
                        "name": f"key-{i:02d}",
                        "project": "unknown",
                        "api_key": f"AQ.key{i}xxxxxxxxxxxxxxxx",
                    }
                    for i in range(5)
                ],
            }
        )
    )
    monkeypatch.setenv("GOOGLE_API_KEYS_FILE", str(pool))
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    seen = []
    for i in range(7):
        monkeypatch.setenv("GOOGLE_KEY_INDEX", str(i))
        seen.append(G.api_key())
    assert len(set(seen)) == 5
    assert seen[0] == seen[5]  # index wraps, and the same index always gives the same key


def test_explicit_key_beats_the_pool(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """An explicitly passed key is never overridden by a pool file."""
    pool = tmp_path / "keys.json"
    pool.write_text(
        json.dumps(
            {
                "version": 1,
                "keys": [{"name": "a", "project": "unknown", "api_key": "AQ.poolxxxxxxxxxxxxxxxx"}],
            }
        )
    )
    monkeypatch.setenv("GOOGLE_API_KEYS_FILE", str(pool))
    assert G.api_key("AQ.explicitxxxxxxxxxxxxxx") == "AQ.explicitxxxxxxxxxxxxxx"
