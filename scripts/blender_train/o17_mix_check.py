"""O-17: does the rendered overlap show the copied record colour, or the physical product?

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o17_mix_check.py --run o17-probe2

Reads ``verify.json`` (rendered median colour of each filter and of the overlap at the
identity frame) and the records. Per clip a per-channel linear gain ``g`` (the pad's
displayed white times the film losses) is fitted from the two single filters
(``lin(rendered) = g * lin(source)``), and the overlap is predicted two ways: the record's
"subtractive" colour (the generator rule ``255 - norm(c1 + c2)``, which the design copies)
and what two stacked absorbing filters physically transmit (``g * lin(c1) * lin(c2)``).
The rendered overlap must be nearer the rule on every clip where the two predictions are
distinguishable (``rule_vs_physics`` above ``MIN_GAP``); the report counts it.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)
MIN_GAP = 25.0  # RGB distance below which rule and physics cannot be told apart


def lin(c) -> np.ndarray:
    """sRGB 0-255 -> linear."""
    v = np.asarray(c, float) / 255
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def enc(v) -> np.ndarray:
    """Linear -> sRGB 0-255 (clipped)."""
    v = np.clip(np.asarray(v, float), 0, 1)
    return 255 * np.where(v <= 0.0031308, 12.92 * v, 1.055 * v ** (1 / 2.4) - 0.055)


def check(rendered: dict, record: dict) -> dict:
    """Rule vs physics distances for one clip."""
    col = {e["id"]: e["color"] for e in record["entities"]}
    a, b, t = col["disc_a"], col["disc_b"], col["overlap"]
    ra, rb, rm = (np.asarray(rendered[k], float) for k in ("disc_a", "disc_b", "overlap"))
    xs = np.stack([lin(a), lin(b)])
    ys = np.stack([lin(ra), lin(rb)])
    g = (xs * ys).sum(0) / np.maximum((xs * xs).sum(0), 1e-9)
    rule = enc(g * lin(t))
    phys = enc(g * lin(a) * lin(b))
    d_rule = float(np.linalg.norm(rm - rule))
    d_phys = float(np.linalg.norm(rm - phys))
    gap = float(np.linalg.norm(rule - phys))
    return {
        "gain": g.round(3).tolist(),
        "rendered_overlap": rm.round().tolist(),
        "pred_rule": rule.round().tolist(),
        "pred_physics": phys.round().tolist(),
        "d_rule": round(d_rule, 1),
        "d_physics": round(d_phys, 1),
        "rule_vs_physics": round(gap, 1),
        "follows_rule": d_rule < d_phys if gap >= MIN_GAP else None,
    }


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--out", type=Path, default=Path("outputs/blender-train-1m/runs"))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    run = a.out / a.run
    records = {}
    for jf in sorted((run / "jobs").glob("*.jsonl")):
        for line in jf.read_text().splitlines():
            if line.strip():
                rec = json.loads(line)["record"]
                records[f"{rec['family']}_{rec['clip_id']}"] = rec
    rows = {}
    for r in json.loads((run / "verify.json").read_text())["results"]:
        rgb = r.get("stats", {}).get("rendered_rgb", {})
        if {"disc_a", "disc_b", "overlap"} <= set(rgb):
            rows[r["clip"]] = check(rgb, records[r["clip"]])
    for k, v in rows.items():
        logger.info("%s %s", k, json.dumps(v))
    told = [v for v in rows.values() if v["follows_rule"] is not None]
    summary = {
        "clips": len(rows),
        "distinguishable": len(told),
        "follow_rule": sum(v["follows_rule"] for v in told),
        "median_d_rule": float(np.median([v["d_rule"] for v in rows.values()])) if rows else None,
    }
    logger.info(json.dumps(summary))
    (run / "o17_mix_check.json").write_text(
        json.dumps({"summary": summary, "clips": rows}, indent=1) + "\n"
    )


if __name__ == "__main__":
    main()
