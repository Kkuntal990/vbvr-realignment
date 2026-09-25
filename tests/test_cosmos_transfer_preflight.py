"""Regression coverage for metadata sidecars in transferred inference inputs."""

import importlib.util
from pathlib import Path

PATH = Path(__file__).parents[1] / "scripts/natural_frontier/preflight_cosmos_transfer.py"
SPEC = importlib.util.spec_from_file_location("cosmos_preflight", PATH)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_only_actual_specs_are_selected(tmp_path: Path) -> None:
    folder = tmp_path / "specs"
    folder.mkdir()
    families = ["G-12", "O-15", "O-17", "O-18", "O-32"]
    for family in families:
        (folder / f"{family}.json").write_text("{}")
        (folder / f"._{family}.json").write_bytes(b"macOS metadata, not JSON")
    assert [p.stem for p in MODULE.sample_specs(tmp_path)] == families
