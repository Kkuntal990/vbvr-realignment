"""O-52 offline checks over all 10,000 clips: records build, prompt rules match, legibility.

* every clip's record builds and validates (the rule simulation equals the stored final
  state and countdown on every light);
* the design's ``PROMPT_RULES`` match every v8 prompt (``phrase_map`` refuses a miss);
* the natural prompt keeps every light's direction, colour and countdown sentence.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o52_prompt_check.py
"""

from __future__ import annotations

import ast
import json
from collections import Counter
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.params import iter_family

DESIGN = Path(__file__).parents[2] / "src/think_gen/blender_train/blender/designs/o52.py"


def rules() -> list[tuple[str, str]]:
    """``PROMPT_RULES`` read from the design without importing Blender modules."""
    for node in ast.parse(DESIGN.read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "PROMPT_RULES" for t in node.targets
        ):
            return eval(compile(ast.Expression(node.value), str(DESIGN), "eval"))  # noqa: S307
    raise KeyError("PROMPT_RULES")


def phrase_map(text: str, rs: list[tuple[str, str]]) -> str:
    """Same contract as ``blender.common.phrase_map`` (that module imports bpy)."""
    for old, new in rs:
        if old not in text:
            raise ValueError(f"prompt rule did not match: {old!r}")
        text = text.replace(old, new)
    return text


def main() -> None:
    """CLI entry point."""
    rs = rules()
    out: Counter = Counter()
    longest = 0
    for clip in iter_family("O-52"):
        out["clips"] += 1
        rec = adapters.build(clip)
        try:
            text = phrase_map(rec.prompt, rs)
        except ValueError:
            out["rule_miss"] += 1
            continue
        longest = max(longest, len(text))
        for d, v in rec.scene["lights"].items():
            c, n = v["initial"]
            if f"{d.capitalize()} light is {c} with {n}s countdown" not in text:
                out["light_sentence_missing"] += 1
        out[f"lights_{len(rec.scene['lights'])}"] += 1
        out[f"frames_{rec.frames}"] += 1
    out["longest_prompt_chars"] = longest
    print(json.dumps(dict(sorted(out.items())), indent=1))


if __name__ == "__main__":
    main()
