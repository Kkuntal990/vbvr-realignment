"""Unit enumeration, card validation and shard balancing for the bench500 Kubernetes lane."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "bench500"))

import make_units as mu  # noqa: E402


def write_card(cards: Path, family: str, n: int = 5, over: dict | None = None) -> None:
    cards.mkdir(parents=True, exist_ok=True)
    card = {
        "schema": "bench500-card/v1",
        "family": family,
        "domains": [{"index": i, "key": f"{family.lower()}_d{i}"} for i in range(n)],
    }
    card.update(over or {})
    (cards / f"{family}.json").write_text(json.dumps(card))


def fake_bench(root: Path) -> Path:
    """Two families x two samples, geometry supplied by packets (no decoding)."""
    bench, packets = root / "bench", root / "packets"
    geo = {"G-1": (512, 512, 10.0, 35), "O-2": (1024, 1024, 16.0, 81)}
    for split, fam, gen in (
        ("In-Domain_50", "G-1", "G-1_thing_data-generator"),
        ("Out-of-Domain_50", "O-2", "O-2_other_data-generator"),
    ):
        rows = []
        for s in ("00000", "00001"):
            d = bench / split / gen / s
            d.mkdir(parents=True)
            (d / "ground_truth.mp4").write_bytes(b"")
            w, h, fps, n = geo[fam]
            rows.append({"sample": s, "width": w, "height": h, "fps": fps, "frames": n})
        (packets / fam).mkdir(parents=True)
        (packets / fam / "packet.json").write_text(json.dumps({"samples": rows}))
    return bench


def test_balance_is_lpt_and_deterministic() -> None:
    costs = [(f"u{i}", c) for i, c in enumerate([10, 9, 8, 7, 6, 5, 4, 3, 2, 1])]
    a1, loads = mu.balance(costs, 3)
    a2, _ = mu.balance(list(reversed(costs)), 3)
    assert a1 == a2
    assert sum(loads) == 55
    assert max(loads) - min(loads) <= 2  # LPT on this input: 19/18/18
    assert set(a1.values()) == {0, 1, 2}


def test_balance_beats_round_robin_on_skewed_costs() -> None:
    costs = [("big", 1000)] + [(f"s{i}", 10) for i in range(99)]
    _, loads = mu.balance(costs, 10)
    assert max(loads) == 1000  # the one huge unit alone
    assert sorted(loads)[:9] == [110] * 9  # 99 small units spread 11 per shard


def test_balance_rejects_zero_shards() -> None:
    with pytest.raises(ValueError):
        mu.balance([("a", 1)], 0)


@pytest.mark.parametrize(
    ("over", "n", "reason"),
    [
        ({"schema": "bench500-card/v0"}, 5, "schema"),
        ({"family": "G-9"}, 5, "family field"),
        ({}, 4, "domain indices"),
    ],
)
def test_check_card_rejects_malformed(tmp_path: Path, over: dict, n: int, reason: str) -> None:
    write_card(tmp_path, "G-1", n=n, over=over)
    cc = mu.check_card(tmp_path / "G-1.json", "G-1")
    assert not cc.ok and reason in cc.reason


def test_check_card_handles_missing_and_partial_write(tmp_path: Path) -> None:
    assert mu.check_card(tmp_path / "G-1.json", "G-1").reason == "missing"
    (tmp_path / "G-1.json").write_text('{"schema": "bench500-card/v1", "fam')
    assert mu.check_card(tmp_path / "G-1.json", "G-1").reason.startswith("unreadable")


def test_build_units_counts_paths_and_missing_cards(tmp_path: Path) -> None:
    bench = fake_bench(tmp_path)
    samples = mu.enumerate_samples(bench, tmp_path / "packets")
    assert [(s.family, s.sample) for s in samples] == [
        ("G-1", "00000"),
        ("G-1", "00001"),
        ("O-2", "00000"),
        ("O-2", "00001"),
    ]
    assert all(s.geometry_source == "packet" for s in samples)
    cards = tmp_path / "cards"
    write_card(cards, "O-2")
    doc = mu.build_units(samples, cards, render_shards=3, state_shards=2)

    assert doc["missing_cards"] == ["G-1"]
    assert doc["state"]["units_total"] == 4  # state is card-agnostic
    assert doc["render"]["units_total"] == 2 * 5  # O-2 only
    unit = next(u for u in doc["render"]["units"] if u["id"] == "O-2/00001/3")
    assert unit["cost"] == 81 * 1024 * 1024
    assert unit["clip"] == (
        "/outputs/vbvr-bench/Out-of-Domain_50/O-2_other_data-generator/00001/ground_truth.mp4"
    )
    assert unit["plan"] == "/outputs/bench500-blender/plans/O-2/00001/3.json"
    assert unit["render_dir"] == "/outputs/bench500-blender/renders/O-2/00001/3"
    assert unit["gate"] == "/outputs/bench500-blender/gates/O-2/00001/3.json"
    assert unit["state"] == "/outputs/bench500-blender/state/O-2/00001/state.json"
    assert unit["domain_key"] == "o-2_d3"
    assert sum(doc["render"]["shard_units"]) == 10
    assert sum(doc["render"]["shard_costs"]) == doc["render"]["cost_total"]


def test_write_outputs_shard_files_partition_units(tmp_path: Path) -> None:
    bench = fake_bench(tmp_path)
    samples = mu.enumerate_samples(bench, tmp_path / "packets")
    cards = tmp_path / "cards"
    write_card(cards, "G-1")
    write_card(cards, "O-2")
    doc = mu.build_units(samples, cards, render_shards=4, state_shards=2)
    out = tmp_path / "units"
    (out / "shards").mkdir(parents=True)
    (out / "shards" / "render-099.json").write_text("{}")  # stale file from a wider run
    mu.write_outputs(doc, out)
    names = sorted(p.name for p in (out / "shards").glob("*.json"))
    assert names == [f"render-{k:03d}.json" for k in range(4)] + [
        f"state-{k:03d}.json" for k in range(2)
    ]
    ids = []
    for k in range(4):
        shard = json.loads((out / "shards" / f"render-{k:03d}.json").read_text())
        assert shard["schema"] == "bench500-shard/v1" and shard["shard"] == k
        ids += [u["id"] for u in shard["units"]]
    assert sorted(ids) == sorted(u["id"] for u in doc["render"]["units"])
    assert len(ids) == 20


def test_push_refuses_destinations_outside_route_root(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        mu.push(tmp_path, "/outputs/think-gen-src-bench500/units", force=True)
