#!/usr/bin/env python3
"""Write one slot card per family: its five allocated (place, object) pairs, spelled out.

A designer should not have to read a 182-entry catalogue to find the six entries that concern it.
The card carries the allocated environment and hero object for each of the five variants, their
full catalogue records, and the alternates it may swap to without breaking the campaign's variety
guarantees.

Example:
    python scripts/natural2500/build_slot_cards.py --root outputs/blender-natural-2500-20260917
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def env_md(e: dict[str, Any]) -> str:
    """One environment as a block."""
    s = e.get("surface", {})
    return "\n".join(
        [
            f"**`{e['key']}`** — {e.get('name', '')}  ·  category `{e.get('category')}`",
            f"- surface: {s.get('what', '')}  (tone {s.get('tone_note', '')}; may be built "
            f"{', '.join(s.get('classes_offered', []))})",
            f"- backdrop: {(e.get('backdrop') or {}).get('what', '')}",
            f"- props available: {', '.join(e.get('props', []))}",
            f"- light: {(e.get('lighting') or {}).get('key', '')}",
            f"- views: {', '.join(e.get('views', []))}  ·  metres per world unit {e.get('m_per_unit')}"
            f"  ·  frame {e.get('frame_m')}",
        ]
    )


def obj_md(o: dict[str, Any]) -> str:
    """One object as a block."""
    size = o.get("size_m", {})
    dims = " x ".join(f"{size.get(k)}" for k in ("w", "d", "h"))
    lines = [
        f"**`{o['key']}`** — {o.get('name', '')}  ·  shape classes {', '.join(o.get('shape_classes', []))}",
        f"- real size: {dims} m  ({o.get('size_reference', '')})",
        "- construction the builder will produce:",
    ]
    lines += [f"  - {c}" for c in o.get("construction", [])]
    if o.get("environments"):
        lines.append(f"- belongs in: {', '.join('`' + k + '`' for k in o['environments'])}")
    return "\n".join(lines)


def main() -> None:
    """Write one card per family."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    alloc = json.loads((args.root / "allocation" / "allocation.json").read_text())
    envs = {e["key"]: e for e in json.loads((args.root / "vocab" / "environments.json").read_text())["environments"]}
    objs = {o["key"]: o for o in json.loads((args.root / "vocab" / "objects.json").read_text())["objects"]}
    additions = args.root / "vocab" / "additions.json"
    if additions.exists():
        extra = json.loads(additions.read_text())
        envs.update({e["key"]: e for e in extra.get("environments", [])})
        objs.update({o["key"]: o for o in extra.get("objects", [])})
    out = args.root / "allocation" / "slots"
    out.mkdir(parents=True, exist_ok=True)

    for fid, row in alloc["families"].items():
        lines = [
            f"# Allocated slots — {fid} · {row.get('family_name', '')}",
            "",
            f"- view **{row.get('view')}** (never change it)  ·  hero shape classes "
            f"{', '.join(row.get('shape_classes', []))}",
            f"- answer colours mean L* {row.get('answer_mean_lstar')} → this family wants a "
            f"**{row.get('wanted_ground_class')}** ground so its marks contrast",
            "",
            "Each variant below has an allocated place and hero object. They are chosen so the five",
            "are mutually distinct and so the campaign never reuses a (place, object) pair. Use the",
            "primary unless it is a genuinely bad fit; if you swap, swap to a listed alternate and",
            "say why. Every other element you map may come from anywhere in the catalogue.",
            "",
        ]
        for v in row["variants"]:
            lines += [
                f"## Variant {v['index']}",
                "",
                env_md(envs[v["environment_key"]]),
                "",
                obj_md(objs[v["hero_object_class"]]),
                "",
                f"- alternate objects: {', '.join('`' + k + '`' for k in v.get('alternate_objects', []))}",
                f"- alternate places: {', '.join('`' + k + '`' for k in v.get('alternate_environments', []))}",
                "",
            ]
        (out / f"{fid}.md").write_text("\n".join(lines))
    logger.info("wrote %d slot cards to %s", len(alloc["families"]), out)


if __name__ == "__main__":
    main()
