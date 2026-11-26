"""O-16: does the rendered overlap follow the source rule (copied colour) or physics?

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o16_mix_check.py --run o16-probe1

Reads ``verify.json`` (rendered median colour of each pool at the identity frame) and the
records. Per clip, a per-channel linear gain ``g`` is fitted from the two single-colour
pools (``lin(rendered) = g * lin(source)``), and the overlap is predicted two ways: the
recorded mixed colour (the generator rule, what the design copies) and the physical sum
of the two lights. The rendered overlap must be nearer the rule on every clip where the
two predictions are distinguishable.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)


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
    a, b, t = col["pool_a"], col["pool_b"], col["pool_mix"]
    ra, rb, rm = (np.asarray(rendered[k], float) for k in ("pool_a", "pool_b", "pool_mix"))
    xs = np.stack([lin(a), lin(b)])
    ys = np.stack([lin(ra), lin(rb)])
    g = (xs * ys).sum(0) / np.maximum((xs * xs).sum(0), 1e-9)
    rule = enc(g * lin(t))
    phys = enc(g * (lin(a) + lin(b)))
    return {
        "gain": g.round(3).tolist(),
        "rendered_mix": rm.round().tolist(),
        "pred_rule": rule.round().tolist(),
        "pred_physics": phys.round().tolist(),
        "d_rule": round(float(np.linalg.norm(rm - rule)), 1),
        "d_physics": round(float(np.linalg.norm(rm - phys)), 1),
        "rule_vs_physics": round(float(np.linalg.norm(rule - phys)), 1),
        "single_pool_err": [
            round(float(np.linalg.norm(ra - enc(g * lin(a)))), 1),
            round(float(np.linalg.norm(rb - enc(g * lin(b)))), 1),
        ],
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
        if {"pool_a", "pool_b", "pool_mix"} <= set(rgb):
            rows[r["clip"]] = check(rgb, records[r["clip"]])
    for k, v in rows.items():
        logger.info("%s %s", k, json.dumps(v))
    (run / "o16_mix_check.json").write_text(json.dumps(rows, indent=1) + "\n")


if __name__ == "__main__":
    main()
