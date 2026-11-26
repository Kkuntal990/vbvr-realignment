"""Per-family adapters: generator parameters -> :class:`TaskRecord`.

Each adapter module defines ``FAMILY`` and ``build(clip: SourceClip) -> TaskRecord``. The
timing constants in each module were fitted on locally staged source clips; the fit is
re-checked on every run by gate G1 (``scripts/blender_train/gate_g1.py``).
"""

from __future__ import annotations

from importlib import import_module
from pathlib import Path
from types import ModuleType

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import TaskRecord

_MODULES = {
    "O-53": "o53",
    "G-15": "g15",
    "O-23": "o23",
    "O-12": "o12",
}


def module_name(family: str) -> str:
    """Module name for ``family``: the registry entry, else the convention ``G-131 -> g131``."""
    return _MODULES.get(family, family.lower().replace("-", ""))


def families() -> list[str]:
    """Families with an adapter module (registered or found by convention)."""
    here = Path(__file__).parent
    found = {f"{m.stem[0].upper()}-{m.stem[1:]}" for m in here.glob("[go][0-9]*.py")}
    return sorted(set(_MODULES) | found)


def adapter(family: str) -> ModuleType:
    """Import the adapter module for ``family``."""
    name = module_name(family)
    if not (Path(__file__).parent / f"{name}.py").exists():
        raise KeyError(f"no adapter for {family}")
    return import_module(f"think_gen.blender_train.adapters.{name}")


def build(clip: SourceClip) -> TaskRecord:
    """Build and validate the task record for one source clip."""
    rec = adapter(clip.family).build(clip)
    rec.validate()
    return rec
