#!/usr/bin/env python3
"""One planning packet per family: everything a variant author needs, and nothing else.

``bench500.py --summarize`` writes a 2.4 MB abstract summary of all 100 families.  Handing
that to a planner is both too much (99 families it does not need) and too little (it does not
say whether the family's colours are stable enough to bind by hue, which decides every
element's ``match``).  This module turns it into one self-contained Markdown packet per
family, joined to the task invariant recovered in the Blender inventory.

The two derived facts are the ones that decide a spec:

* **Colour stability.**  A hue may be bound with ``hue: <n>`` only when it appears in EVERY
  one of the family's five samples; otherwise the element must use a motion-class match
  (``moving`` / ``largest_moving`` / ``still`` / ``vanishing`` / ``late``) with ``hue: null``.
  Binding by a hue that sample 00003 does not have is the single most common way a variant
  passes review and then fails to bind.
* **Motion class per sample.**  How many objects move, stay, vanish or are born late, and
  whether that count is the same in all five samples.  A rule that differs per sample (O-43
  removes three objects in one sample and one in another) has to be written generically.

Example:
    python scripts/natural_alt/bench500_packets.py --out docs/real-omni-v3/packets
    python scripts/natural_alt/bench500_packets.py --families G-8 O-24 --out /tmp/packets
"""

from __future__ import annotations

import argparse
import json
import logging
import re
from collections import Counter
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

REPO = Path(__file__).resolve().parents[2]
DEFAULT_SUMMARY = REPO / "outputs" / "analysis" / "bench500_abstract_summary.json"
DEFAULT_INVENTORY = (
    REPO / "outputs" / "blender-natural-2500-20260917" / "planning" / "family-inventory.md"
)
DEFAULT_OUT = REPO / "docs" / "real-omni-v3" / "packets"

HUE_BIN = 12  # OpenCV hue units: the default hue_tol half-width, so two hues inside one bin
# cannot be told apart by the binder either
HUE_NAMES = (
    (0, "red"),
    (15, "orange"),
    (30, "yellow"),
    (45, "yellow-green"),
    (60, "green"),
    (90, "cyan"),
    (120, "blue"),
    (150, "magenta"),
    (170, "red"),
)


def hue_name(hue: int) -> str:
    """Nearest colour name for an OpenCV hue, for a human reading the packet."""
    return min(HUE_NAMES, key=lambda hn: min(abs(hn[0] - hue), 180 - abs(hn[0] - hue)))[1]


def read_inventory(path: Path) -> dict[str, dict[str, str]]:
    """Task invariants from the Blender family inventory's Markdown table.

    Args:
        path: The ``family-inventory.md`` file.

    Returns:
        Family id -> ``{"split", "name", "invariant", "recovery"}``; empty when absent.
    """
    if not path.exists():
        logger.warning("no family inventory at %s: packets will carry no task invariant", path)
        return {}
    rows: dict[str, dict[str, str]] = {}
    for line in path.read_text().splitlines():
        cells = [c.strip() for c in line.split("|")]
        # a data row is "| G-3 | ID | stable sort | invariant | recovery |" -> 7 cells with the
        # empty ends; the header separator's first cell is dashes
        if len(cells) < 6 or not re.fullmatch(r"[GO]-\d+", cells[1]):
            continue
        rows[cells[1]] = {
            "split": cells[2],
            "name": cells[3],
            "invariant": cells[4],
            "recovery": cells[5],
        }
    return rows


def hue_stability(fam: dict[str, Any]) -> dict[str, Any]:
    """Which hue bins appear in every sample, and are therefore safe to bind by hue.

    Args:
        fam: One family's entry in the abstract summary.

    Returns:
        ``{"bins": {bin: {"samples": n, "stable": bool, ...}}, "stable": [...], "verdict": str}``.
    """
    samples = [s for s in fam["samples"] if "tracks" in s]
    n = len(samples)
    per_sample: list[set[int]] = []
    areas: dict[int, list[int]] = {}
    for s in samples:
        binned = set()
        for t in s["tracks"]:
            b = int(round(t["hue"] / HUE_BIN)) * HUE_BIN
            binned.add(b)
            areas.setdefault(b, []).append(t["max_area"])
        per_sample.append(binned)
    counts = Counter(b for st in per_sample for b in st)
    bins = {
        str(b): {
            "hue": b,
            "name": hue_name(b),
            "in_samples": c,
            "stable": c == n,
            "median_area_px": int(sorted(areas[b])[len(areas[b]) // 2]),
        }
        for b, c in sorted(counts.items())
    }
    stable = [b for b, v in bins.items() if v["stable"]]
    verdict = (
        "FIXED - every listed hue appears in all five samples; elements may bind by hue"
        if len(stable) == len(bins) and bins
        else (
            f"VARYING - only {len(stable)} of {len(bins)} hue bins appear in all five samples; "
            "elements whose hue is not in the stable list MUST use hue: null with a motion-class "
            "match"
        )
    )
    return {"n_samples": n, "bins": bins, "stable_hues": stable, "verdict": verdict}


def motion_profile(fam: dict[str, Any]) -> dict[str, Any]:
    """Per-sample counts of moving / still / late-born / ending-early tracks."""
    rows = []
    for s in fam["samples"]:
        tracks = s.get("tracks", [])
        last = s.get("n_frames", 0) - 1
        rows.append(
            {
                "sample": s["sample"],
                "n_tracks": len(tracks),
                "moving": sum(1 for t in tracks if t["moving"]),
                "still": sum(1 for t in tracks if not t["moving"] and t["first"] == 0),
                "late_born": sum(1 for t in tracks if t["first"] > 0),
                "ends_early": sum(1 for t in tracks if t["last"] < last),
                "truncated": s.get("tracks_truncated", 0),
            }
        )
    keys = ("moving", "still", "late_born", "ends_early")
    consistent = {k: len({r[k] for r in rows}) == 1 for k in keys}
    return {"per_sample": rows, "consistent": consistent}


def track_table(sample: dict[str, Any], limit: int = 24) -> str:
    """One sample's tracks as a Markdown table, biggest first."""
    tracks = sorted(sample.get("tracks", []), key=lambda t: -t["max_area"])[:limit]
    out = [
        "| id | hue | colour | area px | frames | moves | path px | start (x,y) | end (x,y) |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for t in tracks:
        out.append(
            f"| {t['id']} | {t['hue']} | {hue_name(t['hue'])} | {t['max_area']} | "
            f"{t['first']}-{t['last']} | {'YES' if t['moving'] else 'no'} | {t['path_px']} | "
            f"{tuple(t['start'])} | {tuple(t['end'])} |"
        )
    extra = len(sample.get("tracks", [])) - len(tracks) + sample.get("tracks_truncated", 0)
    if extra > 0:
        out.append(f"\n({extra} smaller tracks not listed.)")
    return "\n".join(out)


def packet(fam: dict[str, Any], inv: dict[str, str] | None) -> str:
    """The Markdown planning packet for one family."""
    fid = fam["family"]
    hs = hue_stability(fam)
    mp = motion_profile(fam)
    lines = [
        f"# {fid} — {fam['title'].replace('_', ' ')}",
        "",
        f"- **Split:** {fam['domain']}",
        f"- **Bench directory:** `{fam['famdir']}`",
        f"- **Samples:** {len(fam['samples'])}",
    ]
    if inv:
        lines += [
            f"- **Task invariant (from the Blender inventory):** {inv['invariant']}",
            f"- **Recovery / prior render evidence:** {inv['recovery']}",
        ]
    lines += ["", "## Colour binding", "", f"**{hs['verdict']}**", ""]
    lines += [
        "| hue bin | colour | in n/5 samples | stable | median area px |",
        "|---|---|---|---|---|",
    ]
    for v in hs["bins"].values():
        lines.append(
            f"| {v['hue']} | {v['name']} | {v['in_samples']}/{hs['n_samples']} | "
            f"{'yes' if v['stable'] else 'NO'} | {v['median_area_px']} |"
        )
    lines += [
        "",
        "An element may use `hue: <n>` only for a hue bin marked stable. For anything else use "
        "`hue: null` with a motion-class `match` (`moving`, `largest_moving`, `still`, "
        "`vanishing`, `late`) and write `abstract`/`real` generically, so the same phrase is "
        "true of all five samples.",
        "",
        "## Motion profile",
        "",
        "| sample | tracks | moving | still | late-born | ends early |",
        "|---|---|---|---|---|---|",
    ]
    for r in mp["per_sample"]:
        lines.append(
            f"| {r['sample']} | {r['n_tracks']} | {r['moving']} | {r['still']} | "
            f"{r['late_born']} | {r['ends_early']} |"
        )
    inconsistent = [k for k, ok in mp["consistent"].items() if not ok]
    if inconsistent:
        lines += [
            "",
            f"**The counts differ across samples for: {', '.join(inconsistent)}.** The elements "
            "must be written for the family's RULE, not for sample 00000 — use motion-class "
            "matches and a generic phrase, and check the five prompts below for a rule that "
            "changes per sample.",
        ]
    lines += ["", "## The five samples", ""]
    for s in fam["samples"]:
        if "error" in s:
            lines += [f"### {s['sample']}", "", f"ERROR: {s['error']}", ""]
            continue
        w, h = s["size"]
        aspect = "square" if 0.9 <= w / h <= 1.15 else ("portrait" if w < h else "landscape")
        lines += [
            f"### {s['sample']}",
            "",
            f"`{w}x{h}` ({aspect}), {s['n_frames']} frames at {s['fps']:g} fps = {s['seconds']}s, "
            f"{s['n_tracks']} tracks ({s['n_moving']} moving, {s['n_late_born']} late-born)",
            "",
            "**Prompt:**",
            "",
            "> " + s["prompt"].replace("\n", "\n> "),
            "",
            track_table(s),
            "",
        ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    p.add_argument("--inventory", type=Path, default=DEFAULT_INVENTORY)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--families", nargs="*", default=None)
    a = p.parse_args(argv)
    summary = json.loads(a.summary.read_text())
    inv = read_inventory(a.inventory)
    a.out.mkdir(parents=True, exist_ok=True)
    index: dict[str, Any] = {}
    for fid, fam in sorted(summary.items()):
        if a.families and fid not in a.families:
            continue
        (a.out / f"{fid}.md").write_text(packet(fam, inv.get(fid)))
        hs = hue_stability(fam)
        mp = motion_profile(fam)
        index[fid] = {
            "family": fid,
            "title": fam["title"],
            "domain": fam["domain"],
            "colour": "FIXED" if hs["verdict"].startswith("FIXED") else "VARYING",
            "stable_hues": [int(x) for x in hs["stable_hues"]],
            "n_hue_bins": len(hs["bins"]),
            "moving": [r["moving"] for r in mp["per_sample"]],
            "late_born": [r["late_born"] for r in mp["per_sample"]],
            "ends_early": [r["ends_early"] for r in mp["per_sample"]],
            "invariant": (inv.get(fid) or {}).get("invariant", ""),
            "packet": str((a.out / f"{fid}.md").relative_to(REPO)),
        }
    (a.out / "index.json").write_text(json.dumps(index, indent=1))
    fixed = sum(1 for v in index.values() if v["colour"] == "FIXED")
    logger.info(
        "wrote %d packets to %s (%d FIXED colour, %d VARYING)",
        len(index),
        a.out,
        fixed,
        len(index) - fixed,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
