"""Gate every clip of the ltx-v1-h100 run and write per-clip reports plus a summary."""

import json
import sys
from pathlib import Path

sys.path.insert(0, "scripts/natural_alt")
import gate_ccnf as G

RUN = Path("outputs/natural-alt/runs/ltx-v1-h100")
INPUT = Path("outputs/natural-alt/input")

rows = []
for clip in sorted(RUN.glob("*/seed_*/candidate_15fps.mp4")):
    key = clip.parents[1].name
    seed = clip.parent.name.replace("seed_", "")
    report = G.gate_candidate(str(clip), str(INPUT / key))
    d = report.to_dict() if hasattr(report, "to_dict") else report
    (clip.parent / "gate_ccnf.json").write_text(json.dumps(d, indent=1))

    gates = {g["name"]: g["status"] for g in d["gates"]}
    fails = [g["name"] for g in d["gates"] if g["status"] == "FAIL"]
    g2b = next(g for g in d["gates"] if g["name"] == "G2b")["measurements"]
    g3 = next(g for g in d["gates"] if g["name"] == "G3")["measurements"]
    rows.append(
        {
            "family": key,
            "seed": seed,
            "verdict": d["verdict"],
            "failed_gates": fails,
            "camera_shift_px": g2b.get("max_shift_px"),
            "detection": g3.get("detection"),
            "fallen": g3.get("fallen"),
            "expected_fallen": g3.get("expected_fallen"),
            "endpoint_error_px": g3.get("endpoint_error_px"),
            "g3_reason": next(g for g in d["gates"] if g["name"] == "G3").get("reason", "")[:200],
        }
    )

summary = {
    "run": "ltx-v1-h100",
    "backend": "ltx",
    "model_id": "Lightricks/LTX-2.5-Diffusers",
    "gpu": "NVIDIA-H100-80GB-HBM3 (opportunistic)",
    "height": 480,
    "width": 832,
    "frames": 81,
    "n_clips": len(rows),
    "n_accept": sum(1 for r in rows if r["verdict"] == "ACCEPT"),
    "clips": rows,
}
Path("outputs/natural-alt/runs/ltx-v1-h100/gate_summary.json").write_text(
    json.dumps(summary, indent=1)
)
for r in rows:
    print(
        f"{r['family']:24s} {r['seed']} {r['verdict']:7s} "
        f"fails={','.join(r['failed_gates']):16s} cam={r['camera_shift_px']}"
    )
print(f"\n{summary['n_accept']}/{summary['n_clips']} ACCEPT")
