"""Tests for the VBVR-Reorganized re-prompting join (scripts/data/prepare_vbvr_reorg.py)."""

from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "data" / "prepare_vbvr_reorg.py"


def _load_script() -> ModuleType:
    """Import the entry-point script as a module (it lives outside the package)."""
    spec = importlib.util.spec_from_file_location("prepare_vbvr_reorg", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


reorg = _load_script()

GEN_A = "G-13_grid_number_sequence_data-generator"
GEN_B = "G-11_handle_object_reappearance_data-generator"


def _clip(generator: str, index: int) -> str:
    return f"{generator}/task/sample_{index:08d}/ground_truth.mp4"


def _write_csv(path: Path, header: list[str], rows: list[list[str]]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


@pytest.fixture()
def dataset(tmp_path: Path) -> dict[str, Path]:
    """A 3-clip clip list plus a reorganized prompt CSV covering all of them."""
    clip_list = tmp_path / "metadata.csv"
    _write_csv(
        clip_list,
        ["video", "prompt"],
        [
            [_clip(GEN_A, 0), "OLD leaky prompt: first identify the step, then pick."],
            [_clip(GEN_A, 1), "OLD unchanged prompt."],
            [_clip(GEN_B, 0), "Move the object up off-screen."],
        ],
    )
    prompts = tmp_path / "new_prompts_all.csv"
    _write_csv(
        prompts,
        ["video", "prompt", "frame_rate"],
        [
            # Extra rows the clip list does not reference must be ignored.
            ["extracted/" + _clip(GEN_A, 9), "NOT IN CLIP LIST", "16"],
            ["extracted/" + _clip(GEN_A, 0), "NEW clean prompt: pick the option.", "16"],
            ["extracted/" + _clip(GEN_A, 1), "OLD unchanged prompt.", "16"],
            ["extracted/" + _clip(GEN_B, 0), "Move the object up off-screen.", "16"],
        ],
    )
    return {"clip_list": clip_list, "prompts": prompts, "out": tmp_path / "out"}


def test_generator_of() -> None:
    assert reorg.generator_of(_clip(GEN_A, 3)) == GEN_A


def test_strip_prefix_and_filter_to_clip_list(dataset: dict[str, Path]) -> None:
    clips = reorg.load_clip_list(dataset["clip_list"])
    kept = reorg.load_new_prompts(dataset["prompts"], "extracted/", set(clips))
    assert set(kept) == set(clips)  # prefix stripped, out-of-list row dropped
    assert kept[_clip(GEN_A, 0)] == "NEW clean prompt: pick the option."


def test_join_writes_matched_rows_and_report(
    dataset: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "prepare_vbvr_reorg.py",
            "--prompts-csv",
            str(dataset["prompts"]),
            "--clip-list",
            str(dataset["clip_list"]),
            "--out",
            str(dataset["out"]),
        ],
    )
    reorg.main()

    with (dataset["out"] / "metadata.csv").open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert [r["video"] for r in rows] == [_clip(GEN_A, 0), _clip(GEN_A, 1), _clip(GEN_B, 0)]
    assert rows[0]["prompt"] == "NEW clean prompt: pick the option."

    import json

    report = json.loads((dataset["out"] / "metadata.report.json").read_text())
    assert report["written"] == 3
    assert report["unmatched"] == 0
    assert report["changed"] == 1  # only GEN_A/0 differs
    assert report["generators"] == 2
    assert report["generators_changed"] == 1


def test_per_generator_limit(dataset: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "prepare_vbvr_reorg.py",
            "--prompts-csv",
            str(dataset["prompts"]),
            "--clip-list",
            str(dataset["clip_list"]),
            "--out",
            str(dataset["out"]),
            "--per-generator-limit",
            "1",
        ],
    )
    reorg.main()
    with (dataset["out"] / "metadata.csv").open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert [r["video"] for r in rows] == [_clip(GEN_A, 0), _clip(GEN_B, 0)]


def test_missing_prompt_fails_loudly(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    clip_list = tmp_path / "metadata.csv"
    _write_csv(clip_list, ["video", "prompt"], [[_clip(GEN_A, 0), "old"]])
    prompts = tmp_path / "new_prompts_all.csv"
    _write_csv(prompts, ["video", "prompt", "frame_rate"], [])

    argv = [
        "prepare_vbvr_reorg.py",
        "--prompts-csv",
        str(prompts),
        "--clip-list",
        str(clip_list),
        "--out",
        str(tmp_path / "out"),
    ]
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(SystemExit):
        reorg.main()

    monkeypatch.setattr(sys, "argv", argv + ["--allow-missing"])
    reorg.main()
    with (tmp_path / "out" / "metadata.csv").open(newline="") as handle:
        assert list(csv.DictReader(handle)) == []


def test_multiline_prompts_survive_roundtrip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """~5% of VBVR prompts embed newlines — they must not corrupt the join."""
    multiline = "Line one.\nLine two, with a comma.\nLine three."
    clip_list = tmp_path / "metadata.csv"
    _write_csv(clip_list, ["video", "prompt"], [[_clip(GEN_A, 0), "old"]])
    prompts = tmp_path / "new_prompts_all.csv"
    _write_csv(
        prompts,
        ["video", "prompt", "frame_rate"],
        [["extracted/" + _clip(GEN_A, 0), multiline, "16"]],
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "prepare_vbvr_reorg.py",
            "--prompts-csv",
            str(prompts),
            "--clip-list",
            str(clip_list),
            "--out",
            str(tmp_path / "out"),
        ],
    )
    reorg.main()
    with (tmp_path / "out" / "metadata.csv").open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows[0]["prompt"] == multiline
