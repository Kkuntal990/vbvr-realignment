#!/usr/bin/env python3
"""Parse the master vocabulary research tables into the closed catalogue JSON files.

`docs/natural-2500/vocabulary-research.md` is the human document: 93 environments in 12 category
tables and 182 objects in 15 shape-class tables, each with a real size and the construction detail
that makes it read as a manufactured thing. This turns those tables into
`vocab/environments.json` and `vocab/objects.json`, which the allocator, the designers and the
object scaffolder all read.

Example:
    python scripts/natural2500/parse_vocabulary.py \
        --research docs/natural-2500/vocabulary-research.md \
        --out outputs/blender-natural-2500-20260917/vocab
"""

from __future__ import annotations

import argparse
import json
import logging
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

CATEGORY = {
    "Domestic": "domestic",
    "Food & drink": "food_drink",
    "Workshop & making": "workshop",
    "Retail": "retail",
    "Sport & games": "sport_games",
    "Transport": "transport",
    "Industrial": "industrial",
    "Institutional": "institutional",
    "Outdoor & nature": "outdoor_nature",
    "Water": "water",
    "Performance": "performance",
    "Lab & technical": "lab_technical",
}
CAMS = {"T": "top_down", "S": "side", "O": "oblique_low"}
# The family element tables and the catalogue headings name the same shapes differently; an
# unmapped synonym silently leaves a family with no candidate object (it cost O-44 its allocation).
SYNONYMS = {
    "line": ["polyline", "curve", "segment"],
    "segment": ["line", "polyline", "curve"],
    "dot": ["point"],
    "point": ["dot"],
    "grid": ["board"],
    "board": ["grid"],
    "region": ["zone"],
    "zone": ["region"],
    "text": ["numeral", "digit"],
    "numeral": ["text"],
    "ring": ["annulus"],
    "annulus": ["ring"],
    "container": ["tube"],
    "tube": ["container"],
    "agent": ["vehicle"],
    "vehicle": ["agent"],
    "ball": ["disc"],
}
KIND_FOR_CLASS = {
    "line": "mark",
    "arrow": "mark",
    "text": "flat_item",
    "region": "structure",
    "grid": "structure",
    "container": "container",
    "agent": "vehicle",
    "dot": "solid",
    "ball": "solid",
}
NUM = r"(\d+(?:\.\d+)?)"


def cell(text: str) -> str:
    """Strip markdown emphasis from a table cell, keeping backticks so keys stay findable."""
    return text.replace("**", "").replace("*", "").strip()


def keys_in(text: str) -> list[str]:
    """Backticked keys inside a cell."""
    return re.findall(r"`([a-z0-9_]+)`", text)


def parse_size(text: str) -> dict[str, float]:
    """Turn a size cell like '⌀0.039 × 0.0033' or '0.10 × 0.10 × 0.007' into w/d/h metres."""
    piece = re.split(r"\bor\b|;|,", text)[0]
    piece = piece.replace("×", "x").replace("⌀", "D")
    nums = [float(x) for x in re.findall(NUM, piece)]
    disc = "D" in piece
    if not nums:
        return {"w": 0.05, "d": 0.05, "h": 0.01}
    if disc:
        w = d = nums[0]
        h = nums[1] if len(nums) > 1 else round(nums[0] * 0.2, 4)
        return {"w": w, "d": d, "h": h}
    if len(nums) >= 3:
        return {"w": nums[0], "d": nums[1], "h": nums[2]}
    if len(nums) == 2:
        return {"w": nums[0], "d": nums[1], "h": round(min(nums) * 0.15, 4)}
    return {"w": nums[0], "d": nums[0], "h": round(nums[0] * 0.15, 4)}


def parse_tone(text: str) -> list[str]:
    """Lightness classes a surface can honestly be built in."""
    head = text.split("(")[0]
    out = [c for c in ("P", "D") if c in head]
    if not out:
        out = ["P", "D"] if "M" in head else ["P"]
    if "M" in head and len(out) < 2 and "via" in text:
        for c in ("P", "D"):
            if c in text and c not in out:
                out.append(c)
    return out


def split_list(text: str) -> list[str]:
    """Comma-separated prop or feature list."""
    return [p.strip() for p in re.split(r",(?![^(]*\))", text) if p.strip()]


def table_rows(lines: list[str], start: int) -> tuple[list[list[str]], int]:
    """Rows of the markdown table starting at or after `start`."""
    rows: list[list[str]] = []
    i = start
    seen_header = False
    while i < len(lines):
        line = lines[i]
        if line.startswith("|"):
            parts = [cell(p) for p in line.strip().strip("|").split("|")]
            if set("".join(parts)) <= set("-: "):
                seen_header = True
            elif seen_header:
                rows.append(parts)
        elif rows:
            break
        i += 1
    return rows, i


def parse_environments(lines: list[str]) -> list[dict[str, Any]]:
    """Section 2's twelve category tables."""
    out: list[dict[str, Any]] = []
    for i, line in enumerate(lines):
        m = re.match(r"^### 2\.\d+ (.+?) — \d+", line)
        if not m:
            continue
        category = CATEGORY.get(m.group(1).strip())
        if category is None:
            continue
        rows, _ = table_rows(lines, i + 1)
        for r in rows:
            if len(r) < 9:
                continue
            key, place, surface, backdrop, props, light, cams, tone, mu = r[:9]
            found = keys_in(key)
            key = found[0] if found else key.strip("` ")
            classes = parse_tone(tone)
            try:
                m_per_unit = float(re.findall(NUM, mu)[0])
            except (IndexError, ValueError):
                m_per_unit = 0.15
            views = [CAMS[c] for c in cams.split() if c in CAMS] or ["top_down"]
            out.append(
                {
                    "key": key,
                    "name": place.replace("`", ""),
                    "category": category,
                    "surface": {
                        "what": surface,
                        "material": surface,
                        "lightness_class": classes[0],
                        "classes_offered": classes,
                        "tone_note": tone,
                    },
                    "backdrop": {"what": backdrop, "distance_m": None, "material": backdrop},
                    "props": split_list(props),
                    "lighting": {"key": light, "hdri_hint": None, "time": None, "practicals": []},
                    "views": views,
                    "m_per_unit": m_per_unit,
                    "frame_m": [round(m_per_unit * 8.2 * 0.5, 3), round(m_per_unit * 8.2 * 2.0, 3)],
                    "notes": "",
                }
            )
    return out


def parse_objects(lines: list[str]) -> list[dict[str, Any]]:
    """Section 3's fifteen shape-class tables."""
    out: list[dict[str, Any]] = []
    for i, line in enumerate(lines):
        m = re.match(r"^### 3\.\d+ (.+?) — \d+", line)
        if not m:
            continue
        label = cell(m.group(1)).replace("`", "")
        classes = [c.strip() for c in re.split(r"/|\band\b", label) if c.strip()]
        primary = classes[0].split()[0]
        rows, _ = table_rows(lines, i + 1)
        for r in rows:
            if len(r) < 5:
                continue
            key_cell, real, size, construction, envs = r[:5]
            found = keys_in(key_cell)
            key = found[0] if found else key_cell.strip("` ")
            shape_classes = [primary] + [c.split()[0] for c in classes[1:]]
            for base in list(shape_classes):
                shape_classes.extend(SYNONYMS.get(base, []))
            out.append(
                {
                    "key": key,
                    "name": real.replace("`", ""),
                    "shape_classes": sorted(set(shape_classes)),
                    "kind": KIND_FOR_CLASS.get(primary, "solid" if primary not in {"line", "arrow"} else "mark"),
                    "size_m": parse_size(size),
                    "size_reference": size,
                    "construction": split_list(construction),
                    "build": {"primitive": "block", "features": []},
                    "environments": keys_in(envs),
                    "views": ["top_down", "oblique_low", "side"],
                    "colourable": True,
                    "notes": "",
                }
            )
    return out


def main() -> None:
    """Write the two catalogue files."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--research", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    lines = args.research.read_text().splitlines()
    envs = parse_environments(lines)
    objects = parse_objects(lines)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "environments.json").write_text(
        json.dumps({"schema": "natural2500-env/v1", "environments": envs}, indent=1) + "\n"
    )
    (args.out / "objects.json").write_text(
        json.dumps({"schema": "natural2500-object/v1", "objects": objects}, indent=1) + "\n"
    )
    dup_e = len(envs) - len({e["key"] for e in envs})
    dup_o = len(objects) - len({o["key"] for o in objects})
    logger.info("environments %d (%d duplicate keys), objects %d (%d duplicate keys)", len(envs), dup_e, len(objects), dup_o)


if __name__ == "__main__":
    main()
