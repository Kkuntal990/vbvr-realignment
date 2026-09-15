#!/usr/bin/env python3
"""Progress, yield and spend of a bench500 run, from the files it leaves behind.

Counts what exists under ``<out>/<family>/<sample>/`` -- plate candidates, ground plates,
sprites, Omni draws, gate verdicts, reviewer picks -- and tallies them per family and per
domain.  Spend is estimated from the file counts at the list prices recorded in
``docs/natural-omni-family-notes.md`` (Nano Banana Pro ~$0.13 per plate, Omni Flash ~$0.65
per 720p clip); it is an estimate, not a bill.

Example:
    python scripts/natural_alt/bench500_status.py --out /outputs/natural-bench500
    python scripts/natural_alt/bench500_status.py --out outputs/bench500/out --json status.json
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

NB_USD = 0.13
OMNI_USD = 0.65


def item_status(d: Path) -> dict[str, Any]:
    """One sample directory -> counts and verdicts."""
    rec: dict[str, Any] = {"family": d.parent.name, "sample": d.name}
    rec["nb_calls"] = (
        len(list(d.glob("first_cand_*.png")))
        + int((d / "ground_cand.png").exists())
        + int((d / "trail_sprite.png").exists())
        + int((d / "plate_first_polished.png").exists())
    )
    draws = sorted(d.glob("draw_*/omni.mp4"))
    rec["omni_clips"] = len(draws)
    verdicts = []
    for v in draws:
        sc = v.with_suffix(".score.json")
        if sc.exists():
            try:
                verdicts.append(json.loads(sc.read_text())["verdict"])
            except (json.JSONDecodeError, KeyError):
                verdicts.append("?")
    rec["accepted"] = sum(1 for v in verdicts if v == "ACCEPT")
    rec["verdicts"] = verdicts
    rec["plates"] = (d / "plate_final.png").exists()
    item = d / "item.json"
    if item.exists():
        try:
            it = json.loads(item.read_text())
            rec["verdict"] = it.get("verdict")
            rec["complete"] = bool(it.get("complete"))
            rec["error"] = it.get("error")
        except json.JSONDecodeError:
            rec["verdict"] = "?"
    review = d / "review.json"
    if review.exists():
        try:
            rv = json.loads(review.read_text())
            rec["review_best"] = rv.get("best")
            rec["review_confidence"] = rv.get("confidence")
        except json.JSONDecodeError:
            pass
    return rec


def tally(out: Path) -> dict[str, Any]:
    """Whole-run status."""
    items = [
        item_status(d) for d in sorted(out.glob("*/*")) if d.is_dir() and not d.name.startswith("_")
    ]
    fam: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "items": 0,
            "complete": 0,
            "with_pass": 0,
            "clips": 0,
            "accepted": 0,
            "verdicts": defaultdict(int),
        }
    )
    for r in items:
        f = fam[r["family"]]
        f["items"] += 1
        f["complete"] += int(r.get("complete", False))
        f["with_pass"] += int(r["accepted"] > 0)
        f["clips"] += r["omni_clips"]
        f["accepted"] += r["accepted"]
        f["verdicts"][r.get("verdict") or "running"] += 1
    nb = sum(r["nb_calls"] for r in items)
    clips = sum(r["omni_clips"] for r in items)
    return {
        "out": str(out),
        "items_started": len(items),
        "items_complete": sum(1 for r in items if r.get("complete")),
        "items_with_pass": sum(1 for r in items if r["accepted"] > 0),
        "clips": clips,
        "clips_accepted": sum(r["accepted"] for r in items),
        "nb_calls": nb,
        "spend_usd_estimate": round(nb * NB_USD + clips * OMNI_USD, 2),
        "verdict_counts": dict(
            sorted(
                defaultdict(
                    int, {k: v for r in items for k, v in [(r.get("verdict") or "running", 1)]}
                ).items()
            )
        ),
        "families": {k: {**v, "verdicts": dict(v["verdicts"])} for k, v in sorted(fam.items())},
        "items": items,
    }


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--json", type=Path, default=None)
    p.add_argument("--families", action="store_true", help="print the per-family table")
    a = p.parse_args(argv)
    t = tally(a.out)
    vc: dict[str, int] = defaultdict(int)
    for r in t["items"]:
        vc[r.get("verdict") or "running"] += 1
    t["verdict_counts"] = dict(sorted(vc.items()))
    print(
        f"items {t['items_complete']}/{t['items_started']} complete, "
        f"{t['items_with_pass']} with a pass; "
        f"clips {t['clips_accepted']}/{t['clips']} accepted; NB calls {t['nb_calls']}; "
        f"~${t['spend_usd_estimate']}; verdicts {t['verdict_counts']}"
    )
    if a.families:
        for k, v in t["families"].items():
            print(
                f"  {k:7s} items {v['complete']}/{v['items']} pass-items {v['with_pass']} "
                f"clips {v['accepted']}/{v['clips']} {v['verdicts']}"
            )
    if a.json:
        a.json.write_text(json.dumps(t, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
