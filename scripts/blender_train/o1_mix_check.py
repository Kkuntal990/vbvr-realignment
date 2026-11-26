"""O-1: does the rendered window show the copied record result, or the physical light sum?

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/o1_mix_check.py --run o1-probe1

Reads ``verify.json`` (rendered median colour of the window at the last key frame) and the
records. The window emits the record's result at unit gain, so the rendered colour is
compared directly with two predictions: the generator rule (``min(c1 + c2, 255)`` on sRGB
values, which the design copies) and the physical sum of the two lights in linear radiance
(``enc(lin(c1) + lin(c2))``). The rendered window must be nearer the rule on every clip
where the two are distinguishable (``rule_vs_physics`` above ``MIN_GAP``).
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)
MIN_GAP = 15.0


def lin(c) -> np.ndarray:
    """sRGB 0-255 -> linear."""
    v = np.asarray(c, float) / 255
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def enc(v) -> np.ndarray:
    """Linear -> sRGB 0-255 (clipped)."""
    v = np.clip(np.asarray(v, float), 0, 1)
    return 255 * np.where(v <= 0.0031308, 12.92 * v, 1.055 * v ** (1 / 2.4) - 0.055)


def check(rendered: list[float], record: dict) -> dict:
    """Rule vs physics distances for one clip."""
    lights = {e["id"]: e["attrs"]["light"] for e in record["entities"] if e["kind"] == "lamp"}
    a, b = lights["lamp_left"], lights["lamp_right"]
    rule = np.asarray(record["answer"]["result"], float)
    phys = enc(lin(a) + lin(b))
    rm = np.asarray(rendered, float)
    gap = float(np.linalg.norm(rule - phys))
    d_rule = float(np.linalg.norm(rm - rule))
    d_phys = float(np.linalg.norm(rm - phys))
    return {
        "rendered_window": rm.round().tolist(),
        "rule": rule.tolist(),
        "physics": phys.round().tolist(),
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
        if "zone_fill" in rgb:
            rows[r["clip"]] = check(rgb["zone_fill"], records[r["clip"]])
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
    (run / "o1_mix_check.json").write_text(
        json.dumps({"summary": summary, "clips": rows}, indent=1) + "\n"
    )


if __name__ == "__main__":
    main()
