#!/usr/bin/env python3
"""Dry-bind natural variants against every sample of their family, before any API spend.

Reads either the assembled registry (``natural_variants_v1.json``: one chosen variant per
family) or a directory of ideation files (``ideation_v1/<family>.json``: three variants
each) and, for every variant and every one of the family's five samples, runs
:func:`bench500.bind` on the sample's abstract tracks.  Reports, per variant: samples where
a required element (mover / vanisher / trail / beam) found no track, samples with large
moving tracks bound to nothing, and whether the variant is bound by hue while the family's
colours vary.  No model is called.

Example:
    python scripts/natural_alt/bench500_validate.py --ideation outputs/analysis/ideation_v1
    python scripts/natural_alt/bench500_validate.py \\
        --registry outputs/analysis/natural_variants_v1.json
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import bench500  # noqa: E402
import generic_theme as GT  # noqa: E402

logger = logging.getLogger(__name__)

AREA_SPREAD_MAX = 5.0  # one element's bound tracks may differ this much in area before its
# single generic phrase stops being true of all of them


def check_variant(
    fam: str, v: dict[str, Any], items: list[bench500.Item], cache_root: Path
) -> dict[str, Any]:
    """Bind one variant to every sample; summarise."""
    spec = dict(v) | {"family": fam, "key": v["key"]}
    rows = []
    spread: dict[str, list[float]] = {}
    for it in items:
        ab = GT.upscaled_abstract(it.abstract_dir, cache_root / fam / it.sample)
        tracks, _f, _fps = GT.tracks_for(ab)
        b = bench500.bind(spec, tracks, ab)
        by_id = {t.track_id: t for t in tracks}
        # one generic element can bind tracks of wildly different size, and then its one phrase
        # is false for most of them.  MEASURED on G-8: a `still` element bound three shapes of
        # 10-18k px AND an 816 px star marker sitting inside one of them, and the plate came
        # back with no star at all (239 px error).  A marker is not an instance of the generic
        # noun; exclude it with min_area and give it its own element.
        per_el: dict[str, list[int]] = {}
        for e in b.staging.elements:
            if e.track in by_id:
                per_el.setdefault(e.abstract, []).append(int(max(by_id[e.track].areas)))
        for abstract, areas in per_el.items():
            if len(areas) > 1 and min(areas) > 0:
                spread.setdefault(abstract, []).append(max(areas) / min(areas))
        rows.append(
            {
                "sample": it.sample,
                "missing": b.report.get("missing", []),
                "unbound_moving": b.report.get("unbound_moving", 0),
                "bound": [(e.kind, e.track) for e in b.staging.elements if e.track is not None],
                "n_tracks": len(tracks),
            }
        )
    kinds = {e["kind"] for e in v["elements"]}
    wide = {a: round(max(r), 1) for a, r in spread.items() if max(r) >= AREA_SPREAD_MAX}
    return {
        "key": v["key"],
        "domain_tag": v.get("domain_tag"),
        "feasibility": v.get("feasibility"),
        "kinds": sorted(kinds),
        "samples_missing": [r["sample"] for r in rows if r["missing"]],
        "missing_detail": {r["sample"]: r["missing"] for r in rows if r["missing"]},
        "samples_unbound_moving": [r["sample"] for r in rows if r["unbound_moving"]],
        "bound_counts": [len(r["bound"]) for r in rows],
        "area_spread": wide,
        "ok": all(not r["missing"] for r in rows),
    }


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    logging.basicConfig(level=logging.WARNING)
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument(
        "--ideation", type=Path, default=None, help="directory of per-family ideation files"
    )
    p.add_argument("--registry", type=Path, default=None, help="assembled registry JSON")
    p.add_argument("--families", nargs="*", default=None)
    p.add_argument("--bench-root", type=Path, default=bench500.DEFAULT_BENCH)
    p.add_argument("--cache-root", type=Path, default=bench500.LOCAL_ROOT / "up")
    p.add_argument("--json", type=Path, default=None)
    a = p.parse_args(argv)
    by_fam: dict[str, list[bench500.Item]] = {}
    for it in bench500.list_items(a.bench_root):
        by_fam.setdefault(it.family, []).append(it)
    variants: dict[str, list[dict[str, Any]]] = {}
    if a.ideation:
        for f in sorted(a.ideation.glob("*.json")):
            d = json.loads(f.read_text())
            variants[d["family"]] = d["variants"]
    if a.registry:
        # load_specs reads both shapes: v3's {"variants": [...]} and v1's {"chosen": {...}}
        variants.update(bench500.load_specs(a.registry))
    if a.families:
        variants = {k: v for k, v in variants.items() if k in set(a.families)}
    report: dict[str, Any] = {}
    n_ok = n_var = 0
    for fam in sorted(variants):
        rows = []
        for v in variants[fam]:
            try:
                r = check_variant(fam, v, by_fam[fam], a.cache_root)
            except Exception as exc:  # noqa: BLE001
                r = {
                    "key": v.get("key"),
                    "error": f"{type(exc).__name__}: {str(exc)[:160]}",
                    "ok": False,
                }
            rows.append(r)
            n_var += 1
            n_ok += int(r["ok"])
            flag = "ok " if r["ok"] else "BAD"
            kinds = ",".join(r.get("kinds", []))[:40]
            print(
                f"{flag} {fam:6s} {r.get('key', '?'):36s} kinds={kinds:40s} "
                f"missing@{r.get('samples_missing', [])} "
                f"unbound-moving@{r.get('samples_unbound_moving', [])} "
                f"bound={r.get('bound_counts', [])} {r.get('error', '')}"
            )
            if r.get("samples_unbound_moving"):
                print(
                    "    unbound MOVING tracks: the gates ignore them, but the benchmark's own "
                    "prompt may not. G-8 says 'track the movement with the green border' and the "
                    "border was left unbound, so the plate has no border for the prompt to refer "
                    "to. Read the five prompts and give every feature they NAME an element."
                )
            for abstract, ratio in (r.get("area_spread") or {}).items():
                print(
                    f"    area-spread x{ratio}: {abstract!r} binds tracks of very different "
                    "size, so its one phrase cannot be true of all of them. Exclude the small "
                    "ones with min_area and give them their own element."
                )
        report[fam] = rows
    print(f"\n{n_ok}/{n_var} variants bind on all samples")
    if a.json:
        a.json.write_text(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
