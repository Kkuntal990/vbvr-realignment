"""Stand-in for ``blender_engine.py`` used only to smoke-test the probe queue lane.

Honours the engine CLI of interface doc section 5 (``--plan --out --assets-root [--probe]
[--samples] [--device] [--overwrite]``), renders the factory cube at 256 px on the requested
device, writes ``probe_first.png``/``probe_mid.png``/``probe_last.png`` and a ``render.json``
with the device and GPU name, and exits non-zero if the plan cannot be read. It is copied into
a throwaway snapshot at ``scripts/bench500/blender_engine.py`` by the smoke Job; it is never
staged under that name from the worktree.
"""

import argparse
import json
import os
import sys
import time

import bpy


def main() -> None:
    """Parse engine args, render three probe frames and write render.json."""
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--assets-root", default="")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--samples", type=int, default=8)
    ap.add_argument("--device", default="optix")
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args(argv)
    with open(args.plan) as fh:
        plan = json.load(fh)
    t0 = time.perf_counter()
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.render.resolution_x = scene.render.resolution_y = 256
    scene.render.resolution_percentage = 100
    scene.cycles.samples = args.samples
    devices = []
    if args.device != "cpu":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = args.device.upper()
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type == args.device.upper()
            if d.use:
                devices.append(d.name)
        scene.cycles.device = "GPU" if devices else "CPU"
    os.makedirs(args.out, exist_ok=True)
    for name, frame in (("first", 1), ("mid", 2), ("last", 3)):
        scene.frame_set(frame)
        scene.render.filepath = os.path.join(args.out, f"probe_{name}.png")
        bpy.ops.render.render(write_still=True)
    render = {
        "status": "probe" if args.probe else "complete",
        "stub": True,
        "plan_family": plan.get("family"),
        "plan_state": plan.get("state"),
        "device": f"{args.device}:{scene.cycles.device}",
        "gpu_name": devices[0] if devices else None,
        "samples": args.samples,
        "seconds": round(time.perf_counter() - t0, 3),
        "blender": bpy.app.version_string,
    }
    with open(os.path.join(args.out, "render.json"), "w") as fh:
        json.dump(render, fh, indent=1)
    print("STUB_ENGINE " + json.dumps(render), flush=True)


if __name__ == "__main__":
    main()
