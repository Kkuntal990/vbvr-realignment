"""Offline checks for G-14 / G-17 over all 10,000 clips of a family (no Blender, no video).

Builds every record, applies the design's prompt rules (parsed from the design module,
which imports bpy, so it is not imported here) and counts flags, moves and frame counts:
the defect register and the "rules match every v8 prompt" evidence of the design.

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g14_check.py --family G-14
"""

from __future__ import annotations

import argparse
import ast
import json
from collections import Counter
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.params import iter_family

DESIGNS = Path(__file__).resolve().parents[2] / "src/think_gen/blender_train/blender/designs"


def design_constant(family: str, name: str):  # noqa: ANN201 - any literal
    """A literal module-level constant of a design module, parsed without importing it."""
    path = DESIGNS / f"{family.lower().replace('-', '')}.py"
    for node in ast.parse(path.read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise KeyError(name)


def phrase_map(text: str, rules: list[tuple[str, str]]) -> str:
    """Same contract as ``blender.common.phrase_map``: every rule must match."""
    for old, new in rules:
        if old not in text:
            raise ValueError(f"prompt rule did not match: {old!r}")
        text = text.replace(old, new)
    return text


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--family", required=True, choices=["G-14", "G-17"])
    a = ap.parse_args()
    rules = [tuple(r) for r in design_constant(a.family, "PROMPT_RULES")]
    stats: Counter = Counter()
    flags: Counter = Counter()
    moves: Counter = Counter()
    frames: Counter = Counter()
    misses: Counter = Counter()
    prompts: Counter = Counter()
    for clip in iter_family(a.family):
        rec = adapters.build(clip)
        stats["clips"] += 1
        flags.update(rec.flags)
        moves[rec.answer["moves"]] += 1
        frames[rec.frames] += 1
        try:
            prompts[phrase_map(rec.prompt, rules)] += 1
        except ValueError as e:
            misses[str(e)] += 1
    out = {
        "family": a.family,
        **stats,
        "flags": dict(flags),
        "moves": {"min": min(moves), "max": max(moves)},
        "frames": {"min": min(frames), "max": max(frames)},
        "prompt_rule_misses": sum(misses.values()),
        "miss_reasons": dict(misses),
        "natural_prompts": len(prompts),
        "example_prompt": prompts.most_common(1)[0][0] if prompts else None,
    }
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
