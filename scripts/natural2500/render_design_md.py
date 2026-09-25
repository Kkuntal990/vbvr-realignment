#!/usr/bin/env python3
"""Render a natural-2500 design file as a readable brief, in the style of the design previews.

Example:
    python scripts/natural2500/render_design_md.py --family O-24
    python scripts/natural2500/render_design_md.py --all
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

ROOT = Path("outputs/blender-natural-2500-20260917")


def variant_md(v: dict[str, Any]) -> str:
    """One variant as a prose brief."""
    world = v.get("world", {})
    ground = v.get("ground", {})
    light = v.get("lighting", {})
    cam = v.get("camera", {})
    lines = [
        f"### {v['index']} — {v['title']}",
        "",
        f"*{v.get('one_line', '')}*",
        "",
        f"**Place.** {world.get('place', '')} — `{world.get('environment_key')}` "
        f"({world.get('category')}).",
        "",
        world.get("setting", ""),
        "",
        f"**Ground.** {ground.get('surface', '')} — {ground.get('material', '')} "
        f"(lightness class {ground.get('lightness_class')}).",
        f"**Backdrop.** {(v.get('backdrop') or {}).get('what', '')}.",
        f"**Light.** {light.get('key', '')}, {light.get('time', '')} — {light.get('mood', '')}.",
        f"**Camera.** {cam.get('view')}, {cam.get('lens_mm')} mm — {cam.get('framing', '')}",
        "",
        "**Objects.**",
        "",
    ]
    for o in v.get("objects", []):
        if o.get("drop"):
            lines.append(f"- `{o['element_id']}` — dropped: {o.get('drop_reason', '')}")
            continue
        size = o.get("size_m", {})
        dims = " x ".join(str(size.get(k)) for k in ("w", "d", "h") if size.get(k) is not None)
        lines.append(
            f"- **{o.get('real_object')}** (`{o['element_id']}` → `{o.get('object_class')}`, "
            f"{o.get('answer_role')}, {o.get('colour_binding')}) — {dims} m"
            + (f", after {size['reference']}" if size.get("reference") else "")
        )
        for c in o.get("construction", []):
            lines.append(f"  - {c}")
        if o.get("wear"):
            lines.append(f"  - wear: {'; '.join(o['wear'])}")
        if o.get("mark_presentation"):
            lines.append(f"  - carried as: {o['mark_presentation']}")
    lines += ["", "**Props.**", ""]
    for p in v.get("props", []):
        lines.append(f"- {p.get('name')} — {p.get('where')} ({p.get('why')})")
    if v.get("references"):
        lines += ["", "**References.**", ""]
        for r in v["references"]:
            lines.append(f"- [{r.get('what')}]({r.get('url')}) — {r.get('use')}")
    lines += [
        "",
        f"**Answer preservation.** {v.get('answer_preservation', '')}",
        "",
        f"**Plausibility.** {v.get('plausibility', '')}",
        "",
        f"**Distinct from.** {v.get('distinct_from', '')}",
        "",
    ]
    return "\n".join(lines)


def design_md(design: dict[str, Any]) -> str:
    """The whole family's five briefs."""
    head = [
        f"# {design['family']} — {design.get('family_name', '')}: five natural variants",
        "",
        f"**Task invariant.** {design.get('task_invariant', '')}",
        "",
        f"**View.** {design.get('view')}",
        "",
    ]
    return "\n".join(head) + "\n".join(variant_md(v) for v in design["variants"])


def main() -> None:
    """Render one design file or all of them."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--family")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--root", type=Path, default=ROOT)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    paths = (
        sorted((args.root / "designs").glob("*.json"))
        if args.all or not args.family
        else [args.root / "designs" / f"{args.family}.json"]
    )
    for path in paths:
        design = json.loads(path.read_text())
        path.with_suffix(".md").write_text(design_md(design))
    logger.info("rendered %d design briefs", len(paths))


if __name__ == "__main__":
    main()
