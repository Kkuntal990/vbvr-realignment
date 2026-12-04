"""Reuse exactly repeated natural-scene states, retaining every native frame/pass.

Only the generic measured-state renderer uses this cache. Physics renderers and
unreviewed animation paths are excluded. Nothing is inferred from image similarity.
"""

from __future__ import annotations

import hashlib
import inspect
import os
import shutil
from pathlib import Path

import bpy
import numpy as np


class FrameCache:
    def __init__(self, builder, root):
        self.root = root
        self.root.mkdir()
        self.entries = {}
        self.record = builder.record["exact_frame_reuse"] = {
            "method": "source masks and entries plus evaluated scene transforms and visibility",
            "native_timing_preserved": True,
            "cycles_renders": 0,
            "reused_frames": [],
            "disabled_reason": self.unsupported_animation(),
        }

    @staticmethod
    def unsupported_animation():
        scene = bpy.context.scene
        if scene.cycles.use_animated_seed or scene.render.use_motion_blur:
            return "animated sampling or motion blur"
        for collection in (
            bpy.data.objects,
            bpy.data.materials,
            bpy.data.node_groups,
            bpy.data.worlds,
            bpy.data.cameras,
            bpy.data.lights,
            bpy.data.meshes,
            bpy.data.scenes,
        ):
            for data in collection:
                if getattr(data, "rigid_body", None):
                    return "rigid-body dynamics"
                trees = [data, getattr(data, "node_tree", None)]
                for item in trees:
                    animation = getattr(item, "animation_data", None)
                    if not animation:
                        continue
                    if animation.drivers or animation.nla_tracks:
                        return "drivers or NLA animation"
                    if animation.action:
                        if not isinstance(item, bpy.types.Object) or any(
                            f.data_path not in {"location", "rotation_euler", "hide_render"}
                            for f in animation.action.fcurves
                        ):
                            return "animation outside measured object pose/visibility"
        return None

    def key(self, builder, frame, albedo):
        digest = hashlib.sha256(bytes([albedo]))
        for runtime in builder.runtimes:
            layer = runtime.layer
            digest.update(layer.id.encode() + b"\0")
            digest.update(bytes([layer.present(frame)]))
            digest.update(layer.rebuild_signature(frame).encode())
        bpy.context.view_layer.update()
        for obj in sorted(bpy.context.scene.objects, key=lambda obj: obj.name):
            digest.update(obj.name.encode() + b"\0")
            digest.update(bytes([obj.hide_render]))
            digest.update(np.asarray(obj.matrix_world, dtype=np.float64).tobytes())
        return digest.hexdigest()

    def render(self, builder, frame, scene, index_dir, albedo_dir, albedo):
        files = {
            "beauty.png": Path(scene.render.filepath),
            "index.exr": index_dir / f"idx_{frame + 1:04d}.exr",
        }
        if albedo:
            files["albedo.exr"] = albedo_dir / f"alb_{frame + 1:04d}.exr"
        key = None if self.record["disabled_reason"] else self.key(builder, frame, albedo)
        if key is not None and key in self.entries:
            original = self.entries[key]
            for name, target in files.items():
                shutil.copyfile(self.root / key / name, target)
            self.record["reused_frames"].append({"frame": frame, "from": original, "key": key})
            return
        bpy.ops.render.render(write_still=True)
        self.record["cycles_renders"] += 1
        if key is None:
            return
        folder = self.root / key
        folder.mkdir()
        for name, source in files.items():
            if not source.is_file():
                raise RuntimeError(f"Missing render pass for frame cache: {source}")
            shutil.copyfile(source, folder / name)
        self.entries[key] = frame


def render_frame(builder, frame, scene, index_dir, albedo_dir, albedo):
    cache = getattr(builder, "_natural_frame_cache", None)
    if cache is None:
        cache = builder._natural_frame_cache = FrameCache(builder, index_dir.parent / "_reuse")
    cache.render(builder, frame, scene, index_dir, albedo_dir, albedo)


def install(engine):
    """Apply a checked, process-local hook without editing the shared base renderer."""
    if os.environ.get("BN2500_DISABLE_FRAME_CACHE") == "1":
        return
    source = inspect.getsource(engine.render)
    old = "                bpy.ops.render.render(write_still=True)"
    new = (
        "                _natural_render_frame(builder, frame, scene, index_dir, "
        "albedo_dir, frame in albedo_at)"
    )
    cleanup = "        shutil.rmtree(albedo_dir, ignore_errors=True)"
    if source.count(old) != 1 or source.count(cleanup) != 1:
        raise RuntimeError("Base render loop changed; frame-cache hook needs review")
    source = source.replace(old, new).replace(
        cleanup, cleanup + '\n        shutil.rmtree(out / "_reuse", ignore_errors=True)'
    )
    namespace = dict(engine.render.__globals__)
    namespace["_natural_render_frame"] = render_frame
    exec(compile(source, str(Path(__file__)) + ":render-hook", "exec"), namespace)
    engine.render = namespace["render"]
