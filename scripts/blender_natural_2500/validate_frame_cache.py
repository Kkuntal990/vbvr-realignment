#!/usr/bin/env python3
"""Compare repeated-state renders and all audit passes on a prepared namespace pod."""

import argparse
import inspect
import json
import subprocess

import cluster
import validation


def verify(bundle):
    import importlib.util
    import json
    import os
    import pathlib
    import subprocess
    import sys

    import numpy as np
    from PIL import Image

    root = pathlib.Path("/tmp/bn2500/source-" + bundle)
    folder = pathlib.Path("/tmp/bn2500/cache-verification-" + bundle[:12])
    folder.mkdir(exist_ok=True)
    sys.path.insert(0, str(root / "scripts/blender_natural_2500"))
    spec = importlib.util.spec_from_file_location(
        "campaign_compiler", root / "scripts/blender_natural_2500/compile.py"
    )
    compiler = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(compiler)
    state = pathlib.Path("/outputs/bench500-blender/state/G-158/00000/state.json")
    inventory = json.loads((root / "configs/blender_natural_2500/inventory.json").read_text())
    prompt = next(
        sample["prompt"]
        for family in inventory["families"]
        if family["family_id"] == "G-158"
        for sample in family["samples"]
        if sample["sample_id"] == "00000"
    )
    compiler.compile_sample(
        state, root / "configs/blender_natural_2500/families/G-158.json", folder / "plans", prompt
    )
    driver = folder / "driver.py"
    driver.write_text(
        "import sys\nsys.path.insert(0,"
        + repr(str(root / "scripts/blender_natural_2500"))
        + ")\nfrom render import engine, NaturalScene\na=engine.parse_args()\n"
        + "remove=engine.shutil.rmtree\n"
        + 'engine.shutil.rmtree=lambda p,**kw: None if str(p).endswith("/_frames") '
        'else remove(p,**kw)\n'
        'r=engine.render(a)\nr["exact_frame_reuse"]=NaturalScene.last_record.get("exact_frame_reuse")\n'
        'engine.write_json(a.out/"render.json",r)\n'
    )
    for mode in ["baseline", "cached"]:
        env = dict(os.environ, BN2500_DISABLE_FRAME_CACHE="1" if mode == "baseline" else "0")
        command = [
            "/tmp/bn2500/blender/blender",
            "--background",
            "--python-exit-code",
            "1",
            "--threads",
            "2",
            "--python",
            str(driver),
            "--",
            "--plan",
            str(folder / "plans/4.json"),
            "--out",
            str(folder / mode),
            "--assets-root",
            "/tmp/bn2500/assets",
            "--device",
            "optix",
            "--threads",
            "2",
            "--preview-size",
            "384",
            "--samples",
            "24",
            "--only-frames",
            "0,1,2,60,61,75",
        ]
        logpath = folder / (mode + ".log")
        with logpath.open("w") as log:
            status = subprocess.run(
                command, env=env, stdout=log, stderr=subprocess.STDOUT
            ).returncode
        if status:
            raise RuntimeError(logpath.read_text()[-5000:])
        print("finished", mode, flush=True)
    a, b = [folder / name for name in ["baseline", "cached"]]
    result = {
        "bundle_id": bundle,
        "frames": [0, 1, 2, 60, 61, 75],
        "matches": {},
        "pixel_comparisons": {},
        "pixel_tolerance": (
            "max 1/255 and mean 0.02/255 for GPU rounding; object-index arrays exact"
        ),
    }
    for name in ["idpass.npz", "diffcol.npz"]:
        with np.load(a / name) as x, np.load(b / name) as y:
            checks = []
            for k in x.files:
                if name == "diffcol.npz" and k == "rgb":
                    delta = np.abs(x[k].astype(float) - y[k])
                    result["pixel_comparisons"]["diffcol"] = {
                        "maximum": float(delta.max()),
                        "mean": float(delta.mean()),
                    }
                    checks.append(delta.max() <= 1 and delta.mean() <= 0.02)
                else:
                    checks.append(
                        np.array_equal(x[k], y[k], equal_nan=True)
                        if x[k].dtype.kind in "fc"
                        else np.array_equal(x[k], y[k])
                    )
            result["matches"][name] = bool(all(checks))
    for frame in result["frames"]:
        name = f"_frames/{frame:04d}.png"
        delta = np.abs(
            np.array(Image.open(a / name)).astype(float) - np.array(Image.open(b / name))
        )
        result["pixel_comparisons"][name] = {
            "maximum": float(delta.max()),
            "mean": float(delta.mean()),
        }
        result["matches"][name] = bool(delta.max() <= 1 and delta.mean() <= 0.02)
    result["cache"] = json.loads((b / "render.json").read_text())["exact_frame_reuse"]
    result["timings"] = {
        name: json.loads((folder / name / "render.json").read_text())["timings"]
        for name in ["baseline", "cached"]
    }
    result["pass"] = bool(
        all(result["matches"].values())
        and result["cache"]
        and len(result["cache"]["reused_frames"]) >= 2
    )
    out = pathlib.Path("/outputs/blender-natural-2500-20260917/qa/frame-cache-verification.json")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result), flush=True)
    if not result["pass"]:
        raise RuntimeError("Frame-cache verification failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-id", required=True)
    parser.add_argument("--pod", required=True)
    args = parser.parse_args()
    bundle = cluster.digest(args.bundle_id)
    subprocess.run(
        cluster.kubectl("exec", "-i", args.pod, "--", "python3", "-c", validation.PREPARE, bundle),
        check=True,
    )
    code = inspect.getsource(verify) + "\nverify(" + json.dumps(bundle) + ")\n"
    return subprocess.run(
        cluster.kubectl(
            "exec", "-i", args.pod, "--", "/tmp/bn2500/venv/bin/python", "-u", "-c", code
        )
    ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
