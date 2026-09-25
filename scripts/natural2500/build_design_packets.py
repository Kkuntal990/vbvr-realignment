#!/usr/bin/env python3
"""Write one design packet per VBVR-Bench family for the natural-2500 design pass.

A packet is the single document a designer reads before proposing five natural
re-stagings of a family: the measured task and motion invariants, the answer-bearing
elements with their abstract colours, the recovery needs and risks, the five source
prompts, the prior (rejected as thin) domain one-liners, and the paths to the contact
sheet and first/final frames so the designer can look at the abstract clip.

Example:
    python scripts/natural2500/build_design_packets.py \
        --inventory outputs/blender-natural-2500-20260917/planning/family-inventory.json \
        --packets outputs/bench500-blender/packets \
        --out outputs/blender-natural-2500-20260917/packets
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def _bullets(items: list[Any], limit: int = 12) -> str:
    """Render a list of strings as markdown bullets."""
    out = []
    for it in items[:limit]:
        out.append(f"- {it}")
    if len(items) > limit:
        out.append(f"- _(+{len(items) - limit} more in family-inventory.json)_")
    return "\n".join(out) if out else "_none recorded_"


def _elements_table(elements: list[dict[str, Any]]) -> str:
    """Render the answer-bearing element list as a markdown table."""
    head = (
        "| element | abstract appearance | shape class | role | answer? | count | abstract RGB |\n"
        "|---|---|---|---|---|---|---|\n"
    )
    rows = []
    for e in elements:
        rgb = e.get("rgb_hint")
        rgb_s = json.dumps(rgb) if rgb is not None else "-"
        rows.append(
            "| `{id}` | {ab} | {sc} | {ro} | {an} | {ct} | {rgb} |".format(
                id=e.get("id", "?"),
                ab=str(e.get("abstract", "")).replace("|", "/"),
                sc=e.get("shape_class", "?"),
                ro=e.get("role", "?"),
                an="**yes**" if e.get("answer_bearing") else "no",
                ct=e.get("count", "?"),
                rgb=rgb_s,
            )
        )
    return head + "\n".join(rows)


def build_packet(fam: dict[str, Any], packets_root: Path, repo: Path) -> str:
    """Build the markdown design packet for one family."""
    fid = fam["family_id"]
    samples = fam["samples"]
    sheet = packets_root / fid / "sheet.jpg"
    first = packets_root / fid / "first_frame_00.png"
    final = packets_root / fid / "final_frame_00.png"

    prompts = []
    for p in fam.get("representative_prompts", []):
        ids = ", ".join(p.get("sample_ids", []))
        prompts.append(f"**samples {ids}** — {p.get('text', '').strip()}")

    prior = []
    pdc = fam.get("prior_design_card") or {}
    for d in pdc.get("domains", []) or []:
        prior.append(
            f"`{d.get('key', '?')}` ({d.get('world_category', '?')}) — {d.get('world', '')}. "
            f"{d.get('setting', '')}"
        )

    rec = fam.get("recovery") or {}
    native = samples[0]["native_video"] if samples else {}

    lines = [
        f"# Design packet — {fid} · {fam.get('family_name', '')}",
        "",
        f"- **split**: {fam['split']}  ·  **view (prior card)**: {fam.get('prior_card_view', '?')}"
        f"  ·  **tier**: {fam.get('prior_card_tier', '?')}",
        f"- **reasoning type**: {fam.get('reasoning_type', '?')}",
        f"- **samples**: {fam['sample_count']}  ·  **variants to design**: 5"
        f"  ·  **videos this family owns**: {fam.get('planned_variant_count', 25)}",
        f"- **native clip**: {native.get('width', '?')}x{native.get('height', '?')}"
        f" · {native.get('r_frame_rate', '?')} fps · {native.get('nb_frames', '?')} frames",
        "",
        "## Look at the abstract clip before designing",
        "",
        f"- contact sheet (5 samples x 8 frames): `{sheet.relative_to(repo) if sheet.is_absolute() else sheet}`",
        f"- first frame: `{first}`",
        f"- final frame: `{final}`",
        "",
        "Per-sample first/final frames:",
        "",
    ]
    for s in samples:
        lines.append(f"- `{s['sample_id']}` — first `{s['first_frame_path']}` · final `{s['final_frame_path']}`")

    lines += [
        "",
        "## Task invariant (what the video must still ask and answer)",
        "",
        fam.get("task_invariant", ""),
        "",
        "## Motion invariant (measured from all five source clips)",
        "",
        fam.get("motion_invariant", ""),
        "",
        "## Source prompts",
        "",
        _bullets(prompts, limit=6),
        "",
        "## Elements that must survive the re-staging",
        "",
        _elements_table(fam.get("answer_bearing_elements", [])),
        "",
        "## Recovery",
        "",
        f"- generic recovery sufficient: **{rec.get('generic_ok')}**",
        "",
        _bullets(rec.get("needs", []) or [], limit=10),
        "",
        "## Documented risks (these bite the staging, read them)",
        "",
        _bullets(fam.get("documented_risks", []) or [], limit=10),
        "",
        "## Prior domain one-liners — REJECTED AS TOO THIN, do not reuse",
        "",
        "These are the five worlds the previous pass proposed. They named a place but never the",
        "object's construction, its materials, its wear, or the props around it, and the renders",
        "came out as flat diagrams in real materials. Your designs must not repeat these worlds and",
        "must be far more specific.",
        "",
        _bullets(prior, limit=6),
        "",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    """Write one packet per family."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--inventory", type=Path, required=True)
    ap.add_argument("--packets", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    repo = Path.cwd()
    inv = json.loads(args.inventory.read_text())
    args.out.mkdir(parents=True, exist_ok=True)
    for fam in inv["families"]:
        text = build_packet(fam, args.packets, repo)
        (args.out / f"{fam['family_id']}.md").write_text(text)
    logger.info("wrote %d packets to %s", len(inv["families"]), args.out)


if __name__ == "__main__":
    main()
