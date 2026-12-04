#!/usr/bin/env python3
"""Blender entrypoint: detailed actors and explicit environmental geometry."""

from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "scripts" / "bench500"
if not BASE.exists():
    BASE = ROOT.parent / "vbvr-bench500-blender" / "scripts" / "bench500"
sys.path.insert(0, str(BASE))
sys.path.insert(0, str(ROOT / "scripts" / "themes"))
sys.path.append(str(Path(__file__).resolve().parent))

# Avoid collision with the existing bench500 module also named environments.
import importlib.util  # noqa: E402

import actors  # noqa: E402
import archetypes as arch  # noqa: E402
import blender_engine as engine  # noqa: E402
import carriers  # noqa: E402
import frame_cache  # noqa: E402
import gravity_scene  # noqa: E402
import numpy as np  # noqa: E402
import temporal  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "natural_environments", Path(__file__).with_name("environments.py")
)
natural_env = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = natural_env
spec.loader.exec_module(natural_env)
actors.register()


def resolve_exact(name, fp):
    if name not in arch.REGISTRY:
        raise ValueError(f"Unknown actor {name!r}; no generic replacement permitted")
    actor = arch.REGISTRY[name]
    reason = actor.accepts(fp)
    if reason is not None:
        raise ValueError(f"Actor {name!r} does not support footprint: {reason}")
    return actor, None


arch.resolve = resolve_exact


@dataclass
class ContentCamera(engine.eg.CameraModel):
    """Same calibrated projection, aimed at an explicit task-plane target."""

    target_a: float = 0.0
    target_b: float = 0.0

    def centre_local(self):
        return super().centre_local() + [self.target_a, self.target_b, 0.0]

    def rotation_local_to_cv(self):
        # Orientation follows the optical-axis offset, not the translated target.
        offset = engine.eg.CameraModel.centre_local(self)
        forward = -offset / np.linalg.norm(offset)
        right = np.cross(forward, [0.0, 1.0, 0.0])
        right /= np.linalg.norm(right)
        down = np.cross(forward, right)
        return np.stack([right, down / np.linalg.norm(down), forward])

    def to_dict(self, mapping):
        record = super().to_dict(mapping)
        record["target_plane_local"] = [self.target_a, self.target_b, 0.0]
        record["framing"] = "all-frame bound task content, with explicit calibrated target offset"
        return record


class NaturalScene(engine.SceneBuilder):
    last_record = None

    def __init__(self, plan, state, masks, assets):
        super().__init__(plan, state, masks, assets)
        by_id = {layer.id: layer for layer in self.layers}
        selected = [by_id[spec.layer] for spec in self.specs]
        packed = None
        for layer in selected:
            union = layer.union_packed()
            packed = union.copy() if packed is None else packed | union
        union = engine.eg.unpack_mask(packed, self.width) if packed is not None else None
        if union is None or not union.any():
            raise ValueError("Natural framing requires a nonempty, fully bound task envelope")
        ys, xs = np.nonzero(union)
        pad = max(3, int(round(max(self.width, self.height) * 0.008)))
        x0, y0 = max(0, int(xs.min()) - pad), max(0, int(ys.min()) - pad)
        x1, y1 = min(self.width, int(xs.max()) + 1 + pad), min(self.height, int(ys.max()) + 1 + pad)
        a0, b0 = self.mapping.edge_to_plane(x0, y1)
        a1, b1 = self.mapping.edge_to_plane(x1, y0)
        self.natural_content_bounds_local = [float(a0), float(b0), float(a1), float(b1)]
        heights = []
        for spec in self.specs:
            layer = by_id[spec.layer]
            fp = layer.footprint(layer.reference_frame())
            actor, _ = arch.resolve(spec.archetype, fp)
            if not actor.on_surface:
                heights.append(float(actor.depth(fp, spec)))
        ceiling = max(heights, default=0.08)
        if plan.get("family") in {"G-3", "G-25", "G-174"}:
            ceiling = max(ceiling, sum(heights))
        # Carriers have a visible construction margin around their task marks.
        rim = min(a1 - a0, b1 - b0) * 0.035 if plan["natural_design"].get("task_carrier") else 0.0
        tilt = float(
            plan.get("camera", {}).get("tilt_deg") or (8 if self.view == "top_down" else 0)
        )
        # Solid edges have small perspective offsets about their compensated centroid.
        safety = max(0.015, ceiling * math.tan(math.radians(abs(tilt))))
        corners = np.array(
            [
                [a, b, z]
                for a in (a0 - rim - safety, a1 + rim + safety)
                for b in (b0 - rim - safety, b1 + rim + safety)
                for z in (0.0, ceiling)
            ]
        )
        camera = ContentCamera(
            self.width,
            self.height,
            self.camera.focal_mm,
            tilt,
            self.camera.distance,
            self.view,
            self.camera.azimuth_deg,
            0.76,
            float((a0 + a1) / 2),
            float((b0 + b1) / 2),
        )
        inset = np.array([self.width, self.height]) * 0.12
        lower, upper = inset - 0.5, np.array([self.width, self.height]) - inset - 0.5
        lo, hi = max(2 * ceiling + 1, 2.0), max(self.camera.distance * 4, 40.0)
        for _ in range(55):
            camera.distance = (lo + hi) / 2
            projected = camera.project_local(corners)
            inside = (
                np.isfinite(projected).all()
                and np.all(projected >= lower)
                and np.all(projected <= upper)
            )
            if inside:
                hi = camera.distance
            else:
                lo = camera.distance
        camera.distance = hi
        self.camera = camera
        projected = camera.project_local(corners)
        self.natural_protected_pixel_bbox = [
            float(projected[:, 0].min()),
            float(projected[:, 1].min()),
            float(projected[:, 0].max()),
            float(projected[:, 1].max()),
        ]
        self.record["natural_framing"] = {
            "source_task_bbox_edge_px": [x0, y0, x1, y1],
            "all_source_frames_considered": self.frames,
            "bound_layers_considered": len(selected),
            "state_coordinates_modified": False,
            "local_task_bounds": self.natural_content_bounds_local,
            "protected_projection_bbox": self.natural_protected_pixel_bbox,
            "target_plane": [camera.target_a, camera.target_b, 0],
            "tilt_deg": tilt,
            "solid_height_envelope": ceiling,
            "method": "fit calibrated camera to full temporal task union; no marks discarded",
        }
        self._natural_lifts = {}
        NaturalScene.last_record = self.record

    def _resolve_layers(self):
        super()._resolve_layers()
        family = self.plan.get("family")
        if family not in {"G-3", "G-25", "G-174"} or self.view != "top_down":
            return
        solids = [r for r in self.runtimes if not r.archetype.on_surface]
        valid_count = (
            len(solids) == 6
            if family == "G-3"
            else len(solids) in {6, 7}
            if family == "G-174"
            else 2 <= len(solids) <= 6
        )
        if not valid_count or any(r.mode != "rigid" for r in solids):
            raise ValueError(f"{family} floor-contact placement requires recovered rigid pieces")
        radius = max(1, int(round(self.fps * 0.25)))
        lifts = []
        packed = [r.layer.packed for r in solids]
        if any(m is None or m.shape[0] != self.frames for m in packed):
            raise ValueError("Full-shape bitmasks must cover every native source frame")
        bits = np.unpackbits(np.arange(256, dtype=np.uint8)[:, None], axis=1).sum(axis=1)
        for i, runtime in enumerate(solids):
            needed = np.zeros(self.frames)
            overlaps = []
            for j, previous in enumerate(solids[:i]):
                overlap = np.array(
                    [
                        int(bits[np.bitwise_and(a, b)].sum()) >= 8
                        for a, b in zip(packed[i], packed[j], strict=True)
                    ]
                )
                needed[overlap] = np.maximum(
                    needed[overlap], lifts[j][overlap] + previous.depth + 0.002
                )
                if overlap.any():
                    overlaps.append(
                        {"over": previous.layer.id, "frames": np.flatnonzero(overlap).tolist()}
                    )
            smooth = needed.copy()
            for delta in range(1, radius + 1):
                weight = math.cos(delta / (radius + 1) * math.pi / 2) ** 2
                smooth[delta:] = np.maximum(smooth[delta:], needed[:-delta] * weight)
                smooth[:-delta] = np.maximum(smooth[:-delta], needed[delta:] * weight)
            runtime.base = 0.0
            lifts.append(smooth)
            self._natural_lifts[runtime.layer.id] = smooth
            self.record.setdefault("temporal_floor_contact", []).append(
                {
                    "layer": runtime.layer.id,
                    "maximum_lift": float(smooth.max()),
                    "rest_frames": np.flatnonzero(smooth < 1e-8).tolist(),
                    "lift_by_frame": smooth.tolist(),
                    "source_overlap": overlaps,
                    "ramp_frames": radius,
                    "centroid_projection_preserved": True,
                    "reason": (
                        "source painter-order crossings; floor contact outside local crossing ramps"
                    ),
                }
            )

    def _build_rigid(self, runtime, materials, name):
        super()._build_rigid(runtime, materials, name)
        if runtime.layer.id not in self._natural_lifts:
            return
        heights = self._natural_lifts[runtime.layer.id]
        centroid = runtime.archetype.centroid_height(runtime.depth)
        for frame in range(self.frames):
            if not runtime.layer.present(frame):
                continue
            item = runtime.layer.frames[frame]
            a, b = self.mapping.uv_to_plane(item["cx"], item["cy"])
            runtime.frame_locations[frame] = engine.compensated_location(
                self.ctx.camera_centre, (float(a), float(b)), float(heights[frame]), centroid
            )
        action = runtime.obj.animation_data.action
        for curve in list(action.fcurves):
            if curve.data_path == "location":
                action.fcurves.remove(curve)
        for axis in range(3):
            engine.set_fcurve(action, "location", axis, runtime.frame_locations[:, axis])

    def _build_surfaces(self):
        if self.view == "side":
            super()._build_surfaces()
        else:
            key, spec = natural_env.environment_spec(self.plan["natural_design"])
            material, material_record = natural_env._pbr_surface(self, key, spec)
            kit = natural_env._Kit(self.root, spec["accent_rgb"])
            ground = kit.box("continuous_worktop", (0, 0, -0.09), (40, 40, 0.18), material, 0.012)
            ground.name = "ground_plane"
            ground.visible_shadow = True
            self.ctx.ground_material = material
            self.board = None
            self.record["surfaces"] = {
                "ground": material_record,
                "continuous_worktop": True,
                "separate_play_board": False,
            }
        self.record["task_carrier"] = carriers.build(self, self.plan["natural_design"])

    def _build_world_cue(self):
        return {"kind": "explicit_natural_environment", "built": 0}

    def apply_frame(self, frame):
        super().apply_frame(frame)
        temporal.apply(self, frame)

    def _build_dressing(self):
        record = natural_env.build_environment(self, self.plan["natural_design"])
        if not record:
            raise RuntimeError("Environment builder returned no geometry record")
        record["task_carrier"] = self.record.get("task_carrier")
        record["gravity_room"] = gravity_scene.build(self, natural_env)
        return record


engine.SceneBuilder = NaturalScene
frame_cache.install(engine)


def main():
    namespace_file = Path("/var/run/secrets/kubernetes.io/serviceaccount/namespace")
    if not namespace_file.exists() or namespace_file.read_text().strip() != "svcl-self-improve":
        raise RuntimeError("This campaign must render inside svcl-self-improve pods/jobs")
    args = engine.parse_args()
    record = engine.render(args)
    if NaturalScene.last_record is not None:
        for key in (
            "natural_framing",
            "temporal_floor_contact",
            "task_carrier",
            "temporal_identity_colours",
            "temporal_measured_opacity",
            "temporal_measured_emission",
            "exact_frame_reuse",
        ):
            record[key] = NaturalScene.last_record.get(key)
    record["campaign"] = "blender-natural-2500-20260917"
    record["execution_namespace"] = "svcl-self-improve"
    record["natural_design"] = json.loads(args.plan.read_text())["natural_design"]
    record["visual_review"] = "pending"
    record["semantic_review"] = "pending"
    # The inherited engine calls any non-native resolution a preview, including a complete
    # 1280px video. Preserve that field and label only verified full sequences rendered.
    record["inherited_status"] = record["status"]
    if record.get("video", {}).get("verified") and not args.probe:
        record["status"] = "rendered"
    elif args.probe and record.get("frames_rendered", 0) > 0:
        record["status"] = "probe"
    engine.write_json(args.out / "render.json", record)
    if record["status"] not in {"rendered", "probe"}:
        raise RuntimeError(f"Render failed: {record['status']}")


if __name__ == "__main__":
    main()
