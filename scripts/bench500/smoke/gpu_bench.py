"""Blender GPU-lane smoke benchmark: the factory-startup cube scene under Cycles.

Run inside Blender (the smoke Job passes this file's text to ``--python-expr``). For each
backend in ``B500_SMOKE_BACKENDS`` (default ``OPTIX,CUDA``) it renders frames 1-3 at
``B500_SMOKE_RES`` px square with ``B500_SMOKE_SPP`` samples, then one CPU reference frame, and
prints ``B500_SMOKE {json}`` and writes the same JSON to ``B500_SMOKE_OUT``. Frame 1 carries
kernel load / BVH build, so ``steady_s_per_frame`` averages frames 2-3. A backend that
"renders" a black frame is reported as failed.
"""

import json
import logging
import os
import time

import bpy
import numpy as np

logger = logging.getLogger(__name__)


def render_frames(scene: "bpy.types.Scene", tag: str, frames: list[int], out_dir: str) -> dict:
    """Render frames to PNG and time each one; returns timings and mean frame value."""
    per, means, results = [], [], []
    for f in frames:
        scene.frame_set(f)
        scene.render.filepath = os.path.join(out_dir, f"{tag}_{f:04d}.png")
        t0 = time.perf_counter()
        results.append(sorted(bpy.ops.render.render(write_still=True)))
        per.append(round(time.perf_counter() - t0, 3))
        img = bpy.data.images.load(scene.render.filepath, check_existing=False)
        px = np.empty(len(img.pixels), dtype=np.float32)
        img.pixels.foreach_get(px)
        means.append(round(float(px.reshape(-1, 4)[:, :3].mean()), 4))
        bpy.data.images.remove(img)
    return {"seconds_per_frame": per, "mean_rgb": means, "op_results": results}


def main() -> None:
    """Benchmark every requested backend and write the JSON report."""
    res = int(os.environ.get("B500_SMOKE_RES", "1024"))
    spp = int(os.environ.get("B500_SMOKE_SPP", "32"))
    backends = [b for b in os.environ.get("B500_SMOKE_BACKENDS", "OPTIX,CUDA").split(",") if b]
    out_dir = os.environ.get("B500_SMOKE_DIR", "/tmp/b500-smoke")
    os.makedirs(out_dir, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.cycles.samples = spp
    scene.cycles.use_denoising = True
    scene.frame_start, scene.frame_end = 1, 3
    prefs = bpy.context.preferences.addons["cycles"].preferences
    report = {
        "blender": bpy.app.version_string,
        "resolution": res,
        "samples": spp,
        "frames": 3,
        "results": {},
    }
    for backend in backends:
        rec: dict = {}
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            names = []
            for d in prefs.devices:
                d.use = d.type == backend
                if d.use:
                    names.append(d.name)
            rec["devices"] = names
            if not names:
                rec.update(ok=False, error=f"no {backend} devices")
            else:
                scene.cycles.device = "GPU"
                rec.update(render_frames(scene, backend.lower(), [1, 2, 3], out_dir))
                rec["steady_s_per_frame"] = round(sum(rec["seconds_per_frame"][1:]) / 2, 3)
                rec["denoiser"] = scene.cycles.denoiser
                rec["ok"] = min(rec["mean_rgb"]) > 0.01 and all(
                    r == ["FINISHED"] for r in rec["op_results"]
                )
        except Exception as exc:  # report and move on to the next backend
            rec.update(ok=False, error=f"{type(exc).__name__}: {exc}")
        report["results"][backend] = rec
        print(f"B500_SMOKE_BACKEND {backend} {json.dumps(rec)}", flush=True)
    try:
        for d in prefs.devices:
            d.use = False
        scene.cycles.device = "CPU"
        scene.render.threads_mode = "FIXED"
        scene.render.threads = int(os.environ.get("B500_SMOKE_CPU_THREADS", "12"))
        cpu = render_frames(scene, "cpu", [2], out_dir)
        cpu["threads"] = scene.render.threads
        report["results"]["CPU_reference"] = cpu
    except Exception as exc:
        report["results"]["CPU_reference"] = {"error": f"{type(exc).__name__}: {exc}"}
    print("B500_SMOKE " + json.dumps(report), flush=True)
    out = os.environ.get("B500_SMOKE_OUT")
    if out:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w") as fh:
            json.dump(report, fh, indent=1)


if __name__ == "__main__":
    main()
