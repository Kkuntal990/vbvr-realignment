"""Gate both LTX arms and print them side by side against the ltx-v1 baseline."""

import json
import sys
from pathlib import Path

sys.path.insert(0, "scripts/natural_alt")
import gate_ccnf as G
from gate_motion import gate_motion

INPUT = Path("outputs/natural-alt/input")
RUNS = {
    "v1-baseline": Path("outputs/natural-alt/runs/ltx-v1-h100"),
    "A-timing": Path("outputs/natural-alt/runs/ltx-a-timing"),
    "B-sampling": Path("outputs/natural-alt/runs/ltx-b-sampling"),
}

out = {}
for run, root in RUNS.items():
    for clip in sorted(root.glob("*/seed_*/candidate_*fps.mp4")):
        key = clip.parents[1].name
        seed = clip.parent.name.replace("seed_", "")
        d = G.gate_candidate(str(clip), str(INPUT / key))
        d = d.to_dict() if hasattr(d, "to_dict") else d
        (clip.parent / "gate_ccnf.json").write_text(json.dumps(d, indent=1))
        g3 = next(g for g in d["gates"] if g["name"] == "G3")
        m3 = g3["measurements"]
        try:
            mot = gate_motion(clip, INPUT / key).to_dict()
            path_ratio = mot.get("measurements", {}).get("observed", {}).get("path_ratio_frac")
            (clip.parent / "gate_motion.json").write_text(json.dumps(mot, indent=1))
        except Exception:  # noqa: BLE001
            path_ratio = None
        out.setdefault(key, {}).setdefault(seed, {})[run] = {
            "verdict": d["verdict"],
            "fails": [g["name"] for g in d["gates"] if g["status"] == "FAIL"],
            "endpoint_err": m3.get("endpoint_error_px"),
            "fallen": m3.get("fallen"),
            "path_ratio": path_ratio,
            "g3": (g3.get("reason") or "")[:95],
        }

Path("outputs/natural-alt/runs/arm_comparison.json").write_text(json.dumps(out, indent=1))
for key in sorted(out):
    print(f"\n=== {key} ===")
    for seed in sorted(out[key]):
        for run in ("v1-baseline", "A-timing", "B-sampling"):
            r = out[key][seed].get(run)
            if not r:
                continue
            print(
                f"  {seed} {run:12s} {r['verdict']:7s} fails={','.join(r['fails']) or '-':14s} "
                f"path={r['path_ratio']} endpt={r['endpoint_err']} | {r['g3']}"
            )
