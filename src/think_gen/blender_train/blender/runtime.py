"""Render many training clips in one Blender process.

Run inside Blender 4.3.2::

    blender -b -t <threads> --python-exit-code 1 --python runtime.py -- \
        --jobs jobs.jsonl --out <dir> --assets <dir> --size 512 --samples 32 \
        [--device gpu|cpu] [--probe] [--masks-only]

``jobs.jsonl`` holds one JSON object per line: ``{"design": "O-53", "record": {...},
"seed": 123}``. For every job the runtime resets the scene, calls the family design's
``build``, renders the beauty frames (identical states are rendered once and copied),
renders a flat mask pass on the key frames, and writes ``manifest.json``. Video encoding
and verification run outside Blender.

A failed job is recorded in ``<out>/<clip>/error.txt`` and the process moves on; the exit
code is non-zero if any job failed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import time
import traceback
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[2]  # .../src
for p in (HERE / "vendor_eval_r2", SRC):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import render_designs as b  # noqa: E402

from think_gen.blender_train.blender import designs  # noqa: E402
from think_gen.blender_train.blender.common import Built, DesignContext  # noqa: E402
from think_gen.blender_train.record import TaskRecord  # noqa: E402

MASK_SCHEMA = "blender-train-mask/v1"


def parse() -> argparse.Namespace:
    """Arguments after ``--``."""
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--assets", type=Path, required=True)
    ap.add_argument("--size", type=int, default=512)
    ap.add_argument("--samples", type=int, default=32)
    ap.add_argument("--device", default="gpu")
    ap.add_argument("--probe", action="store_true", help="render key frames only")
    ap.add_argument("--threads", type=int, default=2)
    return ap.parse_args(argv)


def reset_scene() -> None:
    """Remove everything a previous clip created, keeping loaded images (HDRIs, textures)."""
    scene = bpy.context.scene
    if scene.rigidbody_world is not None:
        bpy.ops.rigidbody.world_remove()
    scene.frame_set(1)
    for coll in (
        bpy.data.objects,
        bpy.data.meshes,
        bpy.data.curves,
        bpy.data.materials,
        bpy.data.cameras,
        bpy.data.lights,
        bpy.data.actions,
        bpy.data.worlds,
        bpy.data.node_groups,
        bpy.data.fonts,
    ):
        for block in list(coll):
            try:
                coll.remove(block)
            except Exception:  # noqa: BLE001 - fonts in use by the UI may refuse
                pass
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    # Vendored modules cache datablocks by name; the blocks were just deleted.
    b.ANIM.clear()
    b.MATS.clear()
    for mod in ("render_any", "review_floorplan"):
        cache = getattr(sys.modules.get(mod), "_FONTS" if mod == "render_any" else "_MATS", None)
        if isinstance(cache, dict):
            cache.clear()


def configure(args: argparse.Namespace, rec: TaskRecord) -> list[str]:
    """Render settings shared by every family; returns the GPU device names in use."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = args.samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.04
    scene.cycles.use_denoising = True
    scene.cycles.use_animated_seed = False
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 12
    scene.render.use_persistent_data = True
    scene.render.resolution_x = scene.render.resolution_y = args.size
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.render.threads_mode = "FIXED"
    scene.render.threads = args.threads
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.fps = round(rec.fps)
    scene.frame_start, scene.frame_end = 1, rec.frames
    devices: list[str] = []
    if args.device != "cpu":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for backend in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = backend
                prefs.get_devices()
                for dev in prefs.devices:
                    dev.use = dev.type != "CPU"
                devices = [dev.name for dev in prefs.devices if dev.use]
                if devices:
                    scene.cycles.device = "GPU"
                    scene.cycles.denoiser = "OPTIX" if backend == "OPTIX" else "OPENIMAGEDENOISE"
                    break
            except Exception:  # noqa: BLE001 - backend unavailable on this node
                continue
        if not devices:
            raise RuntimeError("GPU requested but no CUDA/OptiX device is available")
    return devices


def key_frames(rec: TaskRecord) -> list[int]:
    """0-based frames that get a mask pass: first, last and every event frame."""
    fs = {0, rec.frames - 1}
    fs.update(int(e["frame"]) for e in rec.events if 0 <= int(e["frame"]) < rec.frames)
    return sorted(fs)


def state_key(rec: TaskRecord, built: Built, f: int) -> str:
    """Hash of everything that changes between frames; equal keys render identical images."""
    if built.state_key is not None:
        return built.state_key(f)
    return json.dumps([e.state(f) for e in rec.entities], sort_keys=True)


def objects_of(root: bpy.types.Object) -> list[bpy.types.Object]:
    """``root`` and all its descendants."""
    out = [root]
    for child in root.children_recursive:
        out.append(child)
    return out


def project(cam: bpy.types.Object, world: tuple[float, float, float], size: int) -> list[float]:
    """World point -> pixel (x right, y down) in the rendered frame."""
    import mathutils

    v = world_to_camera_view(bpy.context.scene, cam, mathutils.Vector(world))
    return [round(v.x * size, 2), round((1 - v.y) * size, 2), round(v.z, 4)]


def srgb_to_linear(v: float) -> float:
    """Inverse sRGB transfer for one channel in [0, 1]."""
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def render_masks(
    rec: TaskRecord, built: Built, frames: list[int], dest: Path, size: int
) -> dict[str, list[int]]:
    """Flat Workbench pass: each task/marker entity in its own colour, the rest black.

    Occlusion by props is real (props render black and hide what is behind them), which is
    exactly what the visibility check needs. Returns the colour assigned to each entity.
    """
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "FLAT"
    scene.display.shading.color_type = "OBJECT"
    scene.display.render_aa = "OFF"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    # Designs may set exposure/gamma for the beauty pass (O-12); mask colours must be exact.
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    scene.world.color = (0, 0, 0)
    scene.render.dither_intensity = 0.0
    for ob in scene.objects:
        ob.color = (0, 0, 0, 1)
    colors: dict[str, list[int]] = {}

    def paint(obs: list, c: list[int]) -> None:
        lin = [srgb_to_linear(v / 255) for v in c]  # stored as sRGB by the Standard view
        for ob in obs:
            ob.color = (*lin, 1)

    def code(i: int) -> list[int]:
        return [(i * 37) % 251 + 4, (i * 91) % 247 + 4, (i * 53) % 241 + 4]

    for i, (eid, roots) in enumerate(built.entity_objects.items(), 1):
        colors[eid] = code(i)
        paint([ob for r in roots for ob in objects_of(r)], code(i))
    for i, (eid, parts) in enumerate(built.identity_objects.items(), 101):
        colors[f"{eid}#identity"] = code(i)
        paint(list(parts), code(i))
    dest.mkdir(parents=True, exist_ok=True)
    for f in frames:
        scene.frame_set(f + 1)
        scene.render.filepath = str(dest / f"mask_{f:04d}.png")
        bpy.ops.render.render(write_still=True)
    return colors


def run_job(job: dict, args: argparse.Namespace) -> dict:
    """Build, render and describe one clip."""
    t0 = time.time()
    rec = TaskRecord.from_dict(job["record"])
    out = args.out / f"{rec.family}_{rec.clip_id}"
    if (out / "manifest.json").exists():
        return json.loads((out / "manifest.json").read_text())
    shutil.rmtree(out, ignore_errors=True)
    (out / "frames").mkdir(parents=True)
    reset_scene()
    b.ASSETS = args.assets
    devices = configure(args, rec)
    ctx = DesignContext(seed=int(job.get("seed", 0)), assets=args.assets, size=args.size)
    built = designs.get(job["design"]).build(rec, ctx)
    scene = bpy.context.scene
    scene.camera = built.camera
    bpy.context.view_layer.update()
    t_build = time.time() - t0
    frames = key_frames(rec) if args.probe else list(range(rec.frames))
    cache: dict[str, Path] = {}
    rendered = 0
    for f in frames:
        scene.frame_set(f + 1)
        dest = out / "frames" / f"frame_{f + 1:04d}.png"
        k = state_key(rec, built, f)
        if k in cache:
            shutil.copy2(cache[k], dest)
            continue
        scene.render.filepath = str(dest)
        bpy.ops.render.render(write_still=True)
        cache[k] = dest
        rendered += 1
    t_render = time.time() - t0 - t_build
    # Projected anchors for every entity on every key frame, from the live scene.
    kf = key_frames(rec)
    anchors: dict[str, dict[str, list[float]]] = {}
    # The camera may be animated (O-55 orbit): projection and masks already use each frame's
    # live camera; its world matrix per key frame is recorded for family checks.
    camera_key_frames: dict[str, list[list[float]]] = {}
    for f in kf:
        scene.frame_set(f + 1)
        bpy.context.view_layer.update()
        camera_key_frames[str(f)] = [list(r) for r in built.camera.matrix_world]
        for eid, fn in built.anchors.items():
            anchors.setdefault(eid, {})[str(f)] = project(built.camera, fn(f), args.size)
    cam = built.camera
    camera = {
        "matrix_world": [list(r) for r in cam.matrix_world],
        "projection": cam.data.type,
        "lens_mm": cam.data.lens,
        "sensor_width_mm": cam.data.sensor_width,
        "ortho_scale": cam.data.ortho_scale if cam.data.type == "ORTHO" else None,
    }
    mask_colors = render_masks(rec, built, kf, out / "masks", args.size)
    manifest = {
        "schema": "blender-train-manifest/v1",
        "family": rec.family,
        "clip_id": rec.clip_id,
        "design": job["design"],
        "design_version": designs.get(job["design"]).VERSION,
        "seed": ctx.seed,
        "frames": rec.frames,
        "fps": rec.fps,
        "rendered_frames": len(frames),
        "unique_renders": rendered,
        "probe": args.probe,
        "size": args.size,
        "samples": args.samples,
        "blender": bpy.app.version_string,
        "devices": devices,
        "camera": camera,
        "camera_key_frames": camera_key_frames,
        "key_frames": kf,
        "anchors": anchors,
        "mask_schema": MASK_SCHEMA,
        "mask_colors": mask_colors,
        "entity_roles": {e.id: e.role for e in rec.entities},
        "natural_prompt": built.prompt,
        "audit": built.audit,
        "record_sha256": hashlib.sha256(
            json.dumps(job["record"], sort_keys=True).encode()
        ).hexdigest(),
        "seconds": {
            "build": round(t_build, 2),
            "render": round(t_render, 2),
            "total": round(time.time() - t0, 2),
        },
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    return manifest


def main() -> None:
    """Entry point inside Blender."""
    args = parse()
    args.out.mkdir(parents=True, exist_ok=True)
    failed = 0
    for line in args.jobs.read_text().splitlines():
        if not line.strip():
            continue
        job = json.loads(line)
        rec = job["record"]
        name = f"{rec['family']}_{rec['clip_id']}"
        try:
            m = run_job(job, args)
            print("CLIP_DONE", name, json.dumps(m["seconds"]), flush=True)
        except Exception:  # noqa: BLE001 - record and continue with the next clip
            failed += 1
            (args.out / name).mkdir(parents=True, exist_ok=True)
            (args.out / name / "error.txt").write_text(traceback.format_exc())
            print("CLIP_FAILED", name, traceback.format_exc(), flush=True)
    if failed:
        raise SystemExit(f"{failed} clip(s) failed")


if __name__ == "__main__":
    main()
