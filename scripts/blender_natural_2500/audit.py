#!/usr/bin/env python3
"""Compile all 500 source samples without Blender or GPU allocation."""

import argparse
import importlib.util
import json
import shutil
import tempfile
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--bundle-root", type=Path, required=True)
    p.add_argument("--campaign-root", type=Path, required=True)
    a = p.parse_args()
    spec = importlib.util.spec_from_file_location(
        "natural_compile", Path(__file__).with_name("compile.py")
    )
    compiler = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(compiler)
    inventory = json.loads(
        (a.bundle_root / "configs/blender_natural_2500/inventory.json").read_text()
    )
    report = {"samples": [], "ready_variants": 0, "blocked_variants": 0}
    with tempfile.TemporaryDirectory(prefix="bn2500-audit-") as temp:
        out = Path(temp) / "plans"
        for family in inventory["families"]:
            fid = family["family_id"]
            for sample in family["samples"]:
                sid = sample["sample_id"]
                state = a.campaign_root / "state" / fid / sid / "state.json"
                if not state.exists():
                    state = Path("/outputs/bench500-blender/state") / fid / sid / "state.json"
                try:
                    plans = compiler.compile_sample(
                        state,
                        a.bundle_root / "configs/blender_natural_2500/families" / f"{fid}.json",
                        out,
                        sample["prompt"],
                    )
                    ready = sum(plan["status"] == "ready" for plan in plans)
                    reasons = sorted({r for plan in plans for r in plan["refusals"]})
                    report["samples"].append(
                        {"family": fid, "sample": sid, "ready": ready, "reasons": reasons}
                    )
                    report["ready_variants"] += ready
                    report["blocked_variants"] += 5 - ready
                    if reasons:
                        print(fid, sid, reasons, flush=True)
                except Exception as exc:
                    report["samples"].append(
                        {"family": fid, "sample": sid, "ready": 0, "error": str(exc)}
                    )
                    report["blocked_variants"] += 5
                shutil.rmtree(out, ignore_errors=True)
            compiler.write(a.campaign_root / "planning/compile-audit.json", report)
            print("AUDIT", fid, report["ready_variants"], report["blocked_variants"], flush=True)
    print(json.dumps({k: v for k, v in report.items() if k != "samples"}))


if __name__ == "__main__":
    main()
