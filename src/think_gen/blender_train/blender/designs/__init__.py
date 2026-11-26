"""Registry of training designs. Each module defines ``FAMILY``, ``VERSION`` and ``build``."""

from __future__ import annotations

from importlib import import_module
from types import ModuleType

_MODULES = {"O-53": "o53", "O-23": "o23", "G-15": "g15", "O-12": "o12"}


def get(family: str) -> ModuleType:
    """Import the design module for ``family``."""
    name = _MODULES.get(family, family.lower().replace("-", ""))
    return import_module(f"think_gen.blender_train.blender.designs.{name}")
