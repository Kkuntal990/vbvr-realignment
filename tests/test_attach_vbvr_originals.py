"""Prevent family/filename-only matches from being labelled original VBVR."""

import importlib.util
from copy import deepcopy
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "attach_originals",
    Path(__file__).parents[1] / "scripts/natural_frontier/attach_vbvr_originals.py",
)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

SAMPLE = {
    "task_id": "x",
    "generator": "g",
    "param_hash": "abc",
    "parameters": {"colour": [0, 144, 161]},
    "generation": {"seed": 42, "git": {"commit": "abc"}},
}


def test_matching_identity():
    MODULE.check_identity(SAMPLE, deepcopy(SAMPLE))


@pytest.mark.parametrize("key", ["task_id", "generator", "param_hash", "parameters"])
def test_reject_partial_match(key):
    other = deepcopy(SAMPLE)
    other[key] = "different"
    with pytest.raises(ValueError):
        MODULE.check_identity(SAMPLE, other)


def test_reject_different_seed():
    other = deepcopy(SAMPLE)
    other["generation"]["seed"] = 43
    with pytest.raises(ValueError):
        MODULE.check_identity(SAMPLE, other)
