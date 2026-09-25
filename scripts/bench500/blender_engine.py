#!/usr/bin/env python3
"""Render one bench500 plan in Blender: the answer-preserving natural re-staging of a bench clip.

Run through Blender (interface doc section 5)::

    blender -b --python-exit-code 1 --python scripts/bench500/blender_engine.py -- \\
      --plan PLAN.json --out RENDER_DIR --assets-root ASSETS \\
      [--probe] [--samples 32] [--device optix|cuda|cpu] [--overwrite]

The plan names the recovered state (``state.json`` + ``masks.npz`` beside it). Every state layer
becomes geometry through the archetype builders in ``archetypes.py``; placement is a pure
function of the state through ``engine_geometry.py``, so the render is answer-preserving by
construction and ``idpass.npz`` lets the gates verify it:

* world plane: abstract ``(u, v)`` -> plane-local ``(a, b, n)``; ``top_down`` plane at ``z = 0``,
  ``side`` plane vertical at ``y = 0`` with a floor below the play area and a backdrop behind;
* long-lens perspective camera that fills the native frame (fits it when tilted), with the full
  OpenCV intrinsics/extrinsics and the state-to-pixel homography in ``render.json``;
* static layers built once; rigid tracks as one object keyframed by transform; non-rigid tracks
  rebuilt every frame with object-space-stable UVs; presence by ``hide_render``;
* paint order becomes stacking along ``n`` and every raised vertex is ray-compensated, so the
  object-index pass lands on the state masks;
* the rendering-route realism stack (``scripts/themes/render_real_variants_blender.py``) supplies
  the Cycles budget, HDRI + white balance, sun, back light, PBR, surface wear, micro-bevel,
  foliage translucency, lens/sensor chain and AgX gating -- keyed generically by colour rule and
  archetype instead of by family.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import logging
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
for _path in (HERE, HERE.parent / "themes"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import archetypes as arch  # noqa: E402
import cue_kinds as ck  # noqa: E402
import engine_geometry as eg  # noqa: E402
import environment_build as eb  # noqa: E402
import environments as envs  # noqa: E402
import geometry_npz as gz  # noqa: E402
import render_real_variants_blender as rr  # noqa: E402

logger = logging.getLogger("bench500.blender_engine")

SCHEMA = "bench500-render/v1"
IDPASS_SCHEMA = "bench500-idpass/v1"
DIFFCOL_SCHEMA = "bench500-diffcol/v1"
# The albedo AOV (Cycles ``DiffCol``: base colour with no lighting, no specular, no shadow)
# is what the v3 colour gate reads, so a hue is measured on the material instead of on the
# lit beauty pixels. It is stored the way ``idpass.npz`` is -- one compressed npz, quarter
# resolution (``eg.ID_DOWNSAMPLE``), only on the frames the gate samples -- because a
# per-frame EXR directory costs ~40x the bytes for a read whose own filter is a hue over
# hundreds of pixels. It CANNOT be recovered after the fact: a render without it can only
# be colour-gated on beauty pixels (``colour_channel: "video_fallback"``).
DIFFCOL_DOWNSAMPLE = eg.ID_DOWNSAMPLE
DIFFCOL_SAMPLE_FRAMES = 24  # == gate_render.SAMPLE_FRAMES; the gate samples the same set
ALBEDO_NODE = "bench500_albedo_out"
REPO_ROOT = HERE.parents[1]
ASSET_INDEX = REPO_ROOT / "configs" / "bench500" / "asset_index.json"
GROUND_SPAN_FACTOR = 6.0
# Framing margin (plan camera.coverage < 1, top_down, plan ``surround``): the play area is the
# top of a board BOARD_HEIGHT thick with a BOARD_RIM_FRACTION rim, on the surround surface.
BOARD_HEIGHT = 0.12
# Without a board, world-cue elements stand this far (world units) beyond the play area.
WORLD_CUE_CLEARANCE = 0.3
MARK_EMISSION_FLOOR = 0.15
BOARD_RIM_FRACTION = 0.025
SURROUND_PROP_SCALE = 1.8
BACKDROP_GAP = 0.03
DEFAULT_FOCAL_MM = 105.0
ID_EPSILON = 0.001
MASK_SIMPLIFY_PX = 0.45
# Answer-bearing keep_hue surfaces reflect at most this Principled specular level (0.5 = F0 4 %):
# seen top-down through a long lens, a plastic tile mirrors the bright zenith of the HDRI as a
# white sheen over its whole face and the gate reads the saturation loss.
ANSWER_SPECULAR_LEVEL = 0.25
WEAR_SCRATCH_MIN_SCALE = 100.0
AUTO_EXPOSURE_PREVIEW_PX = 64
VIGNETTE_REFERENCE_PX = 1024.0
AUTO_EXPOSURE_MIN_LUMA = 0.16
AUTO_EXPOSURE_TARGET_LUMA = 0.30
AUTO_EXPOSURE_MAX_STOPS = 2.5
WEAR_SCRATCH_MAX_DETAIL = 2.0


# --------------------------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------------------------


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the arguments after Blender's ``--``."""
    if argv is None:
        argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--assets-root", type=Path, required=True)
    parser.add_argument("--probe", action="store_true", help="Render first/mid/last frames only.")
    parser.add_argument("--samples", type=int, default=0, help="Override plan render.samples.")
    parser.add_argument("--device", choices=("optix", "cuda", "cpu"), default="optix")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument(
        "--state", type=Path, default=None, help="Override the plan's state path (local runs)."
    )
    parser.add_argument("--threads", type=int, default=0, help="Fixed render threads (0 = auto).")
    parser.add_argument(
        "--only-frames",
        default="",
        help="Debug: comma-separated frame indices to render; status becomes 'partial'.",
    )
    parser.add_argument(
        "--downscale",
        type=int,
        default=1,
        help="Debug: render at W/N x H/N with identical framing (N must divide both); the ID "
        "pass is upsampled back to native size and status becomes 'preview'.",
    )
    parser.add_argument(
        "--allow-plan-status",
        action="append",
        default=[],
        help="DIAGNOSTIC: also render a plan whose compile status is this (repeatable; e.g. "
        "blocked_scale). Never accepts 'needs_plugin' or a foreign schema. Every render made "
        "this way is stamped diagnostic_plan_status in render.json -- it is a path proof, NOT "
        "a bench video: its answer is exactly what the compiler refused to vouch for.",
    )
    parser.add_argument(
        "--preview-size",
        type=int,
        default=0,
        help="Debug: render with the longer side at this many pixels (identical framing, "
        "nearest-neighbour ID-pass upsampling, status 'preview'); overrides --downscale.",
    )
    parser.add_argument(
        "--albedo",
        dest="albedo",
        action="store_true",
        default=True,
        help="Write the DiffCol albedo AOV (diffcol.npz) on the frames the gate samples. On by "
        "default: it is the pixel set the v3 colour gate reads and it CANNOT be recovered "
        "without re-rendering.",
    )
    parser.add_argument(
        "--no-albedo",
        dest="albedo",
        action="store_false",
        help="Skip the albedo AOV. A render made this way can only be colour-gated on beauty "
        "pixels (colour_channel: video_fallback).",
    )
    return parser.parse_args(argv)


def _evenly_spaced(n_total: int, n: int) -> list[int]:
    """``n`` evenly spaced indices over ``range(n_total)``, both ends included.

    Byte-identical to ``gate_render.evenly_spaced`` (the engine cannot import the gate): the
    albedo AOV must land on exactly the frames the gate samples.
    """
    if n_total <= 0:
        return []
    if n_total <= n:
        return list(range(n_total))
    return sorted({round(i * (n_total - 1) / (n - 1)) for i in range(n)})


# --------------------------------------------------------------------------------------------
# State layers
# --------------------------------------------------------------------------------------------


@dataclass
class LayerData:
    """One state layer (static or track) with lazy masks and footprints."""

    id: str
    kind: str
    entry: dict[str, Any]
    mapping: eg.PlaneMapping
    state_frames: int
    packed: np.ndarray | None
    order: int
    frames: dict[int, dict[str, Any]] = field(default_factory=dict)
    _mask_cache: dict[int, np.ndarray] = field(default_factory=dict)
    _union: np.ndarray | None = None
    # Answer-mark presentation (plan binding ``presentation``): absorbed layers painted as part
    # of this mark, a symmetric stroke growth and the stroke width the grown mark carries.
    merge: list["LayerData"] = field(default_factory=list)
    grow_px: int = 0
    thickness_override: float | None = None
    _presented_cache: dict[int, np.ndarray] = field(default_factory=dict)

    @property
    def rgb(self) -> tuple[int, int, int]:
        """Layer colour (0-255)."""
        colour = self.entry.get("rgb") or [128, 128, 128]
        return int(colour[0]), int(colour[1]), int(colour[2])

    @property
    def shape_class(self) -> str:
        """State shape class."""
        return str(self.entry.get("shape_class") or "polygon")

    @property
    def rigid(self) -> bool:
        """Whether a track moves as a rigid body."""
        return self.kind == "track" and bool(self.entry.get("rigid", False))

    def present(self, frame: int) -> bool:
        """Whether the layer exists at a frame."""
        return self.kind == "static" or frame in self.frames

    def present_frames(self) -> list[int]:
        """Frames the layer exists at."""
        if self.kind == "static":
            return list(range(self.state_frames))
        return sorted(self.frames)

    def mask(self, frame: int) -> np.ndarray | None:
        """Full-frame boolean mask at a frame, with any mark presentation applied."""
        if not self.merge and self.grow_px <= 0:
            return self._state_mask(frame)
        if frame not in self._presented_cache:
            base = self._state_mask(frame)
            if base is None:
                return None
            out = base.copy()
            for child in self.merge:
                if child.present(frame):
                    extra = child._state_mask(frame)
                    if extra is not None and extra.shape == out.shape:
                        out |= extra
            if len(self._presented_cache) > 8:
                self._presented_cache.clear()
            self._presented_cache[frame] = eg.grow_mask(out, self.grow_px)
        return self._presented_cache[frame]

    def _state_mask(self, frame: int) -> np.ndarray | None:
        """Full-frame boolean state mask at a frame (None without masks)."""
        if self.packed is None:
            return None
        index = 0
        if self.kind == "track":
            if self.packed.shape[0] == self.state_frames:
                index = frame
            else:
                ordered = sorted(self.frames)
                if frame not in self.frames:
                    return np.zeros((self.mapping.height, self.mapping.width), dtype=bool)
                index = ordered.index(frame)
        if index not in self._mask_cache:
            if len(self._mask_cache) > 8:
                self._mask_cache.clear()
            self._mask_cache[index] = eg.unpack_mask(self.packed[index], self.mapping.width)
        return self._mask_cache[index]

    def _packed_row(self, frame: int) -> bytes | None:
        """The packed state-mask row ``_state_mask`` unpacks at a frame (None without masks)."""
        if self.packed is None:
            return None
        index = 0
        if self.kind == "track":
            if self.packed.shape[0] == self.state_frames:
                index = frame
            elif frame not in self.frames:
                return b"absent"
            else:
                index = sorted(self.frames).index(frame)
        return self.packed[index].tobytes()

    def rebuild_signature(self, frame: int) -> str:
        """Hash of everything a per-frame rebuild of this layer reads at ``frame``.

        The footprint is a function of the frame's state entry, its mask (and those of merged
        children) and the presentation growth; two frames with the same signature build the
        same mesh and mask image, so ``SceneBuilder.apply_frame`` keeps the one it has.
        """
        item = self.entry if self.kind == "static" else self.frames.get(frame)
        rows: list[Any] = [self._packed_row(frame)]
        for child in self.merge:
            rows.append((child.id, child.present(frame), child._packed_row(frame)))
        return eg.frame_signature(item, rows, extra=(self.grow_px, self.thickness_override))

    def union_packed(self) -> np.ndarray:
        """Packed union of the layer's masks over all frames."""
        if self._union is None and (self.merge or self.grow_px > 0) and self.packed is not None:
            union = np.zeros((self.mapping.height, self.mapping.width), dtype=bool)
            for frame in self.present_frames():
                presented = self.mask(frame)
                if presented is not None:
                    union |= presented
            self._union = eg.pack_mask(union)
        if self._union is None:
            if self.packed is None:
                self._union = eg.pack_mask(self._raster_union())
            elif self.kind == "static" or self.packed.shape[0] == 1:
                self._union = self.packed[0].copy()
            else:
                selected = (
                    self.packed[[f for f in self.present_frames() if f < self.packed.shape[0]]]
                    if self.packed.shape[0] == self.state_frames
                    else self.packed
                )
                self._union = np.bitwise_or.reduce(selected, axis=0)
        return self._union

    def _raster_union(self) -> np.ndarray:
        mask = np.zeros((self.mapping.height, self.mapping.width), dtype=bool)
        entries = [self.entry] if self.kind == "static" else list(self.frames.values())
        for item in entries:
            bb = item.get("bbox")
            if bb:
                x0, y0, x1, y1 = (int(round(v)) for v in bb)
                mask[max(0, y0) : y1 + 1, max(0, x0) : x1 + 1] = True
        return mask

    def reference_frame(self) -> int:
        """The present frame with the largest area (least occluded), earliest on ties."""
        if self.kind == "static":
            return 0
        best, best_area = min(self.frames), -1.0
        for frame in sorted(self.frames):
            area = float(self.frames[frame].get("area") or 0.0)
            if area <= 0:
                m = self.mask(frame)
                area = float(m.sum()) if m is not None else 0.0
            if area > best_area:
                best, best_area = frame, area
        return best

    def footprint(self, frame: int) -> arch.Footprint:
        """Plane-coordinate footprint at a frame."""
        mapping = self.mapping
        k = mapping.k
        item = self.entry if self.kind == "static" else self.frames[frame]
        mask = self.mask(frame)
        if self.kind == "static":
            rings_px = eg.parse_rings(item.get("polygons")) + eg.parse_rings(item.get("holes"))
        else:
            rings_px = eg.parse_rings(item.get("polygon")) + eg.parse_rings(item.get("holes"))
        rings_px = [eg.clean_ring(r) for r in rings_px]
        rings_px = [r for r in rings_px if len(r) >= 3 and abs(eg.ring_signed_area(r)) > 0.25]
        hole_flags = None
        source = "none"
        if mask is not None and mask.any():
            # Masks are authoritative: trace their pixel edges exactly (simplified < 0.5 px).
            traced = eg.trace_mask_rings(mask)
            hole_flags = [eg.ring_signed_area(r) < 0 for r in traced]
            rings = []
            for ring in traced:
                simple = eg.simplify_ring(ring, MASK_SIMPLIFY_PX)
                a, b = mapping.edge_to_plane(simple[:, 0], simple[:, 1])
                rings.append(np.stack([a, b], axis=1))
            source = "mask_trace"
        elif rings_px:
            nesting = eg.ring_nesting(rings_px)
            rings = [
                mapping.points_to_plane(eg.offset_ring(r, -0.5 if hole else 0.5))
                for r, hole in zip(rings_px, nesting)
            ]
            hole_flags = list(nesting)
            source = "state_polygon"
        else:
            rings = []
        if mask is not None and mask.any():
            mcx, mcy, count = eg.mask_moments(mask)
            area = count * k * k
        else:
            mcx = mcy = float("nan")
            area = float(item.get("area") or 0.0) * k * k
            if area <= 0 and rings:
                area = abs(sum(eg.ring_signed_area(r) for r in rings))
        if self.kind == "track" and item.get("cx") is not None:
            cx, cy = float(item["cx"]), float(item["cy"])
        elif not math.isnan(mcx):
            cx, cy = mcx, mcy
        elif rings_px:
            cx, cy = eg.ring_centroid(max(rings_px, key=lambda r: abs(eg.ring_signed_area(r))))
        else:
            bb = item.get("bbox") or [0, 0, 0, 0]
            cx, cy = (bb[0] + bb[2]) / 2.0, (bb[1] + bb[3]) / 2.0
        ca, cb = mapping.uv_to_plane(cx, cy)
        segments = np.zeros((0, 4))
        raw = item.get("segments")
        if raw:
            seg = np.asarray(raw, dtype=np.float64).reshape(-1, 4)
            a1, b1 = mapping.uv_to_plane(seg[:, 0], seg[:, 1])
            a2, b2 = mapping.uv_to_plane(seg[:, 2], seg[:, 3])
            segments = np.stack([a1, b1, a2, b2], axis=1)
        thickness_px = (
            self.thickness_override
            or item.get("thickness_px")
            or self.entry.get("thickness_px")
            or 0.0
        )
        return arch.Footprint(
            rings=rings,
            centre=(float(ca), float(cb)),
            area=float(area),
            segments=segments,
            thickness=float(thickness_px) * k,
            mask=mask,
            mapping=mapping,
            shape_class=self.shape_class,
            hole_flags=hole_flags,
            source=source,
        )

    def union_footprint(self) -> arch.Footprint:
        """Footprint of the union over all frames (for supports built once)."""
        ref = self.footprint(self.reference_frame())
        mask = eg.unpack_mask(self.union_packed(), self.mapping.width)
        cx, cy, count = eg.mask_moments(mask)
        centre = ref.centre
        if count:
            a, b = self.mapping.uv_to_plane(cx, cy)
            centre = (float(a), float(b))
        return arch.replace(ref, mask=mask, centre=centre, is_union=True)


def load_layers(state: dict[str, Any], masks: Any, mapping: eg.PlaneMapping) -> list[LayerData]:
    """All state layers in paint order (static layers first, then tracks)."""
    layers: list[LayerData] = []
    frames = int(state["frames"])
    for kind, key in (("static", "static_layers"), ("track", "tracks")):
        for entry in state.get(key) or []:
            mask_key = entry.get("mask_key") or entry["id"]
            packed = masks[mask_key] if masks is not None and mask_key in masks else None
            if packed is not None and packed.ndim == 2:
                packed = packed[None]
            layer = LayerData(
                id=str(entry["id"]),
                kind=kind,
                entry=entry,
                mapping=mapping,
                state_frames=frames,
                packed=packed,
                order=len(layers),
            )
            if kind == "track":
                layer.frames = {int(fr["f"]): fr for fr in entry.get("frames") or []}
                if not layer.frames:
                    continue
            layers.append(layer)
    return layers


# --------------------------------------------------------------------------------------------
# Bindings
# --------------------------------------------------------------------------------------------

_ASSET_INDEX_CACHE: dict[str, Any] = {}


def _asset_index() -> dict[str, Any]:
    """The staged asset index, read once (empty when absent or unreadable)."""
    if "index" not in _ASSET_INDEX_CACHE:
        try:
            _ASSET_INDEX_CACHE["index"] = json.loads(ASSET_INDEX.read_text())
        except (OSError, ValueError):
            _ASSET_INDEX_CACHE["index"] = {}
    return _ASSET_INDEX_CACHE["index"]


def normalise_bindings(
    plan: dict[str, Any], layers: list[LayerData]
) -> tuple[list[arch.BuildSpec], list[dict[str, Any]]]:
    """One BuildSpec per state layer, in paint order; unbound/unlisted layers become decals."""
    by_layer: dict[str, dict[str, Any]] = {}
    issues: list[dict[str, Any]] = []
    known = {layer.id for layer in layers}
    for binding in plan.get("bindings") or []:
        lid = str(binding.get("layer"))
        if lid not in known:
            issues.append({"layer": lid, "issue": "binding names a layer absent from the state"})
            continue
        if lid in by_layer:
            issues.append({"layer": lid, "issue": "duplicate binding ignored"})
            continue
        by_layer[lid] = binding
    unbound_ids = set()
    for item in plan.get("unbound") or []:
        unbound_ids.add(str(item.get("layer") if isinstance(item, dict) else item))
    used = {int(b["pass_index"]) for b in by_layer.values() if b.get("pass_index")}
    next_free = max(used, default=0) + 1
    seen: set[int] = set()
    specs: list[arch.BuildSpec] = []
    for layer in layers:
        binding = by_layer.get(layer.id)
        if binding is not None and binding.get("build") is False:
            # Contract: skip build:false (an absorbed highlight/rim of a bound object, or a
            # layer the compiler chose not to build). Painting it would stamp the abstract
            # renderer's highlight onto the natural object.
            issues.append(
                {
                    "layer": layer.id,
                    "issue": "build:false -> skipped",
                    "absorbed_by": binding.get("absorbed_by"),
                }
            )
            continue
        if binding is None:
            issues.append(
                {
                    "layer": layer.id,
                    "issue": "unbound -> decal_paint"
                    if layer.id in unbound_ids
                    else "unlisted -> decal_paint",
                }
            )
            binding = {"layer": layer.id, "archetype": "decal_paint", "colour_rule": "keep_hue"}
        pass_index = int(binding.get("pass_index") or 0)
        if pass_index <= 0 or pass_index in seen:
            if pass_index in seen:
                issues.append(
                    {"layer": layer.id, "issue": f"pass_index {pass_index} duplicated; reassigned"}
                )
            while next_free in used or next_free in seen:
                next_free += 1
            pass_index = next_free
            next_free += 1
        seen.add(pass_index)
        rgb = binding.get("base_rgb") or list(layer.rgb)
        height = binding.get("height_world")
        tint = binding.get("tint_linear")
        tile = binding.get("tile_world")
        expected = binding.get("expected_rgb")
        patterns = eg.unplain_surface(binding, _asset_index())
        if patterns:
            # A plan compiled before the plain-surface rule: an answer surface is never built
            # on a striped / noisy scan; its flat colour is the plan's own base_rgb.
            issues.append(
                {
                    "layer": layer.id,
                    "issue": f"pbr {binding.get('pbr')} patterned ({','.join(patterns)}) on an "
                    "answer surface -> flat colour",
                }
            )
            binding = {**binding, "pbr": None, "tile_world": None}
            tint, tile, expected = None, None, rgb
        specs.append(
            arch.BuildSpec(
                layer=layer.id,
                element=binding.get("element"),
                archetype=str(binding.get("archetype") or "extruded_slab"),
                pass_index=pass_index,
                base_rgb=(int(rgb[0]), int(rgb[1]), int(rgb[2])),
                colour_rule=str(binding.get("colour_rule") or "keep_hue"),
                pbr=binding.get("pbr"),
                height_world=float(height) if height not in (None, "") else None,
                roughness=binding.get("roughness"),
                requested_archetype=str(binding.get("archetype") or "extruded_slab"),
                tint_linear=tuple(float(t) for t in tint[:3]) if tint else None,
                tile_world=float(tile) if tile else None,
                plan_tint="tint_linear" in binding,
                expected_rgb=tuple(int(round(c)) for c in expected[:3]) if expected else None,
                description=str(binding.get("description") or ""),
                answer_bearing=binding.get("answer_bearing") is True,
                presentation=binding.get("presentation")
                if isinstance(binding.get("presentation"), dict)
                else None,
            )
        )
    return specs, issues


def apply_mark_presentation(
    layers: list[LayerData], specs: list[arch.BuildSpec]
) -> list[dict[str, Any]]:
    """Wire each mark's merged children, stroke growth and stroke width into its LayerData.

    Returns:
        One record per presented mark for ``render.json``.
    """
    by_id = {layer.id: layer for layer in layers}
    records = []
    for spec in specs:
        pres = spec.presentation or {}
        if spec.layer not in by_id or not (pres.get("mark") or int(pres.get("grow_px") or 0) > 0):
            continue
        layer = by_id[spec.layer]
        layer.merge = [by_id[c] for c in pres.get("merge_absorbed") or [] if c in by_id]
        layer.grow_px = max(0, int(pres.get("grow_px") or 0))
        stroke = float(pres.get("stroke_px") or 0.0) + 2.0 * layer.grow_px
        if layer.grow_px > 0:
            layer.thickness_override = stroke
        layer._union = None
        layer._presented_cache.clear()
        records.append(
            {
                "layer": spec.layer,
                "merged": [c.id for c in layer.merge],
                "grow_px": layer.grow_px,
                "stroke_px": round(stroke, 3),
                "ink": pres.get("ink"),
                "emission": spec.emission(),
                "halo": list(spec.halo()) if spec.halo() else None,
            }
        )
    return records


# --------------------------------------------------------------------------------------------
# Scene
# --------------------------------------------------------------------------------------------


def reset_scene() -> None:
    """Empty the scene (objects, meshes, materials, images, lights, actions)."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for collection in (
        bpy.data.meshes,
        bpy.data.curves,
        bpy.data.cameras,
        bpy.data.lights,
        bpy.data.materials,
        bpy.data.images,
        bpy.data.actions,
        bpy.data.textures,
    ):
        for item in list(collection):
            try:
                collection.remove(item)
            except (RuntimeError, ReferenceError):
                pass
    if bpy.context.scene.world is None:
        bpy.context.scene.world = bpy.data.worlds.new("World")
    arch.reset_layer_images()


def box_mesh(
    name: str, lo: tuple[float, float, float], hi: tuple[float, float, float], tile: float
) -> bpy.types.Mesh:
    """Axis-aligned box in plane-local coordinates."""
    ring = np.array([[lo[0], lo[1]], [hi[0], lo[1]], [hi[0], hi[1]], [lo[0], hi[1]]])
    verts, faces = arch.extrude_rings([ring], lo[2], hi[2], None)
    # UVs stay in world units; the material's mapping scale (1 / tile) sets the life-size
    # repeat. Scaling the UVs by the tile as well would square it (a 3 m tile every 9 m).
    del tile
    return arch.make_mesh(name, verts, faces)


def surface_spec_material(
    ctx: arch.BuildContext, spec: dict[str, Any] | None, name: str
) -> tuple[bpy.types.Material, dict[str, Any]]:
    """Ground/backdrop material from a plan ``ground``-shaped dict."""
    spec = spec or {}
    set_name = spec.get("pbr")
    uv_scale = spec.get("uv_scale")
    if spec.get("tile_world"):
        tile = float(spec["tile_world"])
    elif uv_scale:
        tile = eg.WORLD_SIDE / float(uv_scale)
    else:
        tile = arch.pbr_tile(ctx, set_name) if set_name else 1.0
    keep = bool(spec.get("keep_colour"))
    rgb = spec.get("base_rgb") or [150, 146, 140]
    material = None
    tint = spec.get("tint_linear")
    if set_name:
        if "tint_linear" in spec:
            material = arch.pbr_material(ctx, name, set_name, tile_world=tile, tint_linear=tint)
        else:
            material = arch.pbr_material(
                ctx, name, set_name, hue_rgb=rgb if keep else None, tile_world=tile
            )
    record = {
        "pbr": set_name if material is not None else None,
        "tile_world": tile,
        "keep_colour": keep,
        "tint_linear": tint,
        "expected_rgb": spec.get("expected_rgb"),
    }
    finish = spec.get("finish")
    if material is None and not set_name and finish in FINISH_KINDS:
        material = finish_material(name, rgb, str(finish), spec.get("roughness"))
        record["finish"] = finish
        record["base_rgb"] = list(rgb)
    if material is None:
        variation = spec.get("variation")
        material = arch.solid_material(
            name,
            rgb,
            roughness=float(spec.get("roughness") or 0.6),
            variation=0.08 if variation is None else float(variation),
        )
        record["base_rgb"] = list(rgb)
        if set_name:
            record["pbr_missing"] = set_name
        if spec.get("normal_from"):
            # real-v2 (SPEC section 3.1): a flat class keeps a scan's relief without its colour
            # (ivory felt with the cloth's weave); plans without the key are untouched.
            record["normal_from"] = spec["normal_from"]
            record["normal_attached"] = eb.attach_normal_map(
                material, ctx.pbr_root, str(spec["normal_from"]), spec.get("normal_tile_world")
            )
    elif (
        spec.get("roughness") is not None
        and not arch._principled(material).inputs["Roughness"].is_linked
    ):
        arch._principled(material).inputs["Roughness"].default_value = float(spec["roughness"])
    elif spec.get("roughness_floor") is not None:
        # real-v2: the registry roughness clamps a scan's own map from below (Marble006 honed).
        record["roughness_floor"] = eb.floor_roughness(material, float(spec["roughness_floor"]))
    material["tile_world"] = tile
    return material, record


FINISH_KINDS = ("glass", "water")


def finish_material(
    name: str, rgb255: Any, finish: str, roughness: float | None
) -> bpy.types.Material:
    """A flat ground the scan library cannot represent: black glass or still water.

    Glass: the card colour under a clear coat (IOR 1.52, coat roughness 0.06) -- at normal
    incidence it reflects ~4 % of the sky, so a near-black counter stays dark with sharp lamp
    highlights. Water: IOR 1.33 with a faint noise ripple in the normal (bump 0.03), so the
    still surface breaks its reflections. Both skip ``rr`` wear.
    """
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    tree = material.node_tree
    bsdf = arch._principled(material)
    colour = arch.linear(rgb255)
    bsdf.inputs["Base Color"].default_value = colour
    bsdf.inputs["Roughness"].default_value = float(roughness if roughness is not None else 0.04)
    material.diffuse_color = colour
    if finish == "glass":
        bsdf.inputs["IOR"].default_value = 1.52
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 1.0
            bsdf.inputs["Coat Roughness"].default_value = 0.06
    else:
        bsdf.inputs["IOR"].default_value = 1.33
        coord = tree.nodes.new("ShaderNodeTexCoord")
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 2.5
        noise.inputs["Detail"].default_value = 3.0
        bump = tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.03
        tree.links.new(coord.outputs["Object"], noise.inputs["Vector"])
        tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf["wear_applied"] = True
    material["finish"] = finish
    return material


@dataclass
class LayerRuntime:
    """A built layer and how it changes per frame."""

    layer: LayerData
    spec: arch.BuildSpec
    archetype: arch.Archetype
    fallback: str | None
    depth: float
    base: float
    obj: bpy.types.Object | None = None
    parts: list[arch.Part] = field(default_factory=list)
    rotation_sign: int = 1
    reference_frame: int = 0
    mode: str = "static"
    union_crop: tuple[int, int, int, int] | None = None
    # Non-rigid layers: signature of the frame the current mesh was built from (None = never
    # rebuilt by apply_frame), and how many per-frame rebuilds that signature let us skip.
    built_signature: str | None = None
    rebuilds_skipped: int = 0
    # Rigid movers: the keyframed plane-local transforms, kept for geometry.npz (real-v2 D3).
    frame_locations: np.ndarray | None = None
    frame_rotations: np.ndarray | None = None
    frame_present: np.ndarray | None = None

    def primaries(self) -> list[bpy.types.Object]:
        """Objects that carry the pass index."""
        objs = [self.obj] if self.obj is not None else []
        return objs + [p.obj for p in self.parts if p.role == "primary"]

    def all_objects(self) -> list[bpy.types.Object]:
        """Primary plus every part."""
        objs = [self.obj] if self.obj is not None else []
        return objs + [p.obj for p in self.parts]

    def to_dict(self) -> dict[str, Any]:
        """Record for render.json."""
        return {
            "layer": self.layer.id,
            "kind": self.layer.kind,
            "element": self.spec.element,
            "requested_archetype": self.spec.requested_archetype,
            "archetype": self.archetype.name,
            "fallback": self.fallback,
            "pass_index": self.spec.pass_index,
            "colour_rule": self.spec.colour_rule,
            "base_rgb": list(self.spec.base_rgb),
            "pbr": self.spec.pbr,
            "mode": self.mode,
            "depth_world": round(self.depth, 6),
            "base_n": round(self.base, 6),
            "rotation_sign": self.rotation_sign,
            "reference_frame": self.reference_frame,
            "objects": [o.name for o in self.all_objects()],
        }


def compensated_location(
    camera_centre: np.ndarray, centre: tuple[float, float], base: float, centroid_height: float
) -> tuple[float, float, float]:
    """Object origin that puts its visual centroid on the ray through ``centre``."""
    point = eg.ray_compensate([[centre[0], centre[1], base + centroid_height]], camera_centre)[0]
    return float(point[0]), float(point[1]), float(base)


def set_fcurve(action: bpy.types.Action, path: str, index: int, values: np.ndarray) -> None:
    """Write one CONSTANT-interpolated keyframe per frame (scene frame = index + 1)."""
    curve = action.fcurves.new(path, index=index)
    count = len(values)
    curve.keyframe_points.add(count)
    co = np.empty(count * 2, dtype=np.float32)
    co[0::2] = np.arange(1, count + 1, dtype=np.float32)
    co[1::2] = np.asarray(values, dtype=np.float32)
    curve.keyframe_points.foreach_set("co", co)
    for point in curve.keyframe_points:
        point.interpolation = "CONSTANT"
    curve.update()


def keyframe_visibility(obj: bpy.types.Object, visible: np.ndarray) -> None:
    """Keyframe ``hide_render`` for every frame."""
    if obj.animation_data is None:
        obj.animation_data_create()
    if obj.animation_data.action is None:
        obj.animation_data.action = bpy.data.actions.new(f"{obj.name}_action")
    set_fcurve(obj.animation_data.action, "hide_render", 0, (~visible).astype(np.float32))


class SceneBuilder:
    """Builds the plan's scene and advances it frame by frame."""

    def __init__(
        self, plan: dict[str, Any], state: dict[str, Any], masks: Any, assets: Path
    ) -> None:
        self.plan = plan
        self.state = state
        self.assets = assets
        self.width = int(plan["output"]["width"])
        self.height = int(plan["output"]["height"])
        self.frames = int(plan["output"]["frames"])
        self.fps = float(plan["output"]["fps"])
        view = str(plan.get("view") or plan.get("camera", {}).get("mode") or "top_down")
        self.view = "side" if view == "side" else "top_down"
        self.mapping = eg.PlaneMapping(self.width, self.height, self.view)
        asset_index: dict[str, Any] = {}
        if ASSET_INDEX.is_file():
            try:
                asset_index = json.loads(ASSET_INDEX.read_text())
            except (OSError, ValueError):
                asset_index = {}
        self.asset_index = asset_index
        # real-v2 (SPEC section 7, engine): a plan naming ``environment`` is routed through the
        # registry; every other plan takes the v1 path below unchanged.
        self.env = envs.resolve_plan_environment(
            plan, asset_index=asset_index, hdri_root=self.assets / "hdri"
        )
        camera = plan.get("camera") or {}
        coverage = float(camera.get("coverage") or (self.env.coverage if self.env else 1.0))
        self.camera = eg.fit_camera(
            self.mapping,
            float(camera.get("focal_mm") or DEFAULT_FOCAL_MM),
            float(camera.get("tilt_deg") or 0.0),
            azimuth_deg=float(camera.get("azimuth_deg") or 0.0),
            coverage=coverage,
        )
        self.board: dict[str, float] | None = None
        self.layers = load_layers(state, masks, self.mapping)
        self.specs, self.binding_issues = normalise_bindings(plan, self.layers)
        self.runtimes: list[LayerRuntime] = []
        self.record: dict[str, Any] = {}
        self.record["marks"] = apply_mark_presentation(self.layers, self.specs)
        self.key = f"b500:{plan.get('family')}:{plan.get('sample')}:{plan.get('domain_key')}"
        seed = plan.get("seed")
        if seed is None:
            seed = eg.seed_from(plan.get("family"), plan.get("sample"), plan.get("domain_key"))
        self.seed = int(seed)
        self.downscale = 1
        self._others: dict[str, np.ndarray] = {}
        self._all_union: np.ndarray | None = None

    # -- helpers ------------------------------------------------------------------------------

    def others_mask(self, layer_id: str) -> np.ndarray:
        """Union over all frames of every layer except ``layer_id``."""
        if layer_id not in self._others:
            packed = None
            for layer in self.layers:
                if layer.id == layer_id:
                    continue
                union = layer.union_packed()
                packed = union.copy() if packed is None else packed | union
            if packed is None:
                self._others[layer_id] = np.zeros((self.height, self.width), dtype=bool)
            else:
                self._others[layer_id] = eg.unpack_mask(packed, self.width)
        return self._others[layer_id]

    def all_union(self) -> np.ndarray:
        """Union of every layer over every frame."""
        if self._all_union is None:
            packed = None
            for layer in self.layers:
                union = layer.union_packed()
                packed = union.copy() if packed is None else packed | union
            self._all_union = (
                np.zeros((self.height, self.width), dtype=bool)
                if packed is None
                else eg.unpack_mask(packed, self.width)
            )
        return self._all_union

    # -- build --------------------------------------------------------------------------------

    def build(self) -> None:
        """Create root, camera, ground, layers, lights and dressing."""
        scene = bpy.context.scene
        root = bpy.data.objects.new("plane_root", None)
        scene.collection.objects.link(root)
        root.matrix_world = Matrix(
            [list(row) + [0.0] for row in self.mapping.basis().tolist()] + [[0.0, 0.0, 0.0, 1.0]]
        )
        self.root = root
        self.ctx = arch.BuildContext(
            mapping=self.mapping,
            camera_centre=self.camera.centre_local(),
            root=root,
            pbr_root=self.assets / "pbr",
            asset_index=self.asset_index,
            rng=np.random.default_rng(self.seed),
            others_mask=self.others_mask,
        )
        self._build_camera()
        self._resolve_layers()
        self._build_surfaces()
        for runtime in self.runtimes:
            self._build_layer(runtime)
        self._build_lights()
        self.record["world_cue"] = self._build_world_cue()
        self.record["dressing"] = self._build_dressing()

    def _build_camera(self) -> None:
        scene = bpy.context.scene
        data = bpy.data.cameras.new("camera")
        data.type = "PERSP"
        data.lens = self.camera.focal_mm
        data.sensor_fit = self.camera.sensor_fit
        data.sensor_width = eg.SENSOR_MM
        data.sensor_height = eg.SENSOR_MM
        data.clip_start = max(0.05, 0.02 * self.camera.distance)
        data.clip_end = self.camera.distance * 4.0 + 200.0
        obj = bpy.data.objects.new("camera", data)
        scene.collection.objects.link(obj)
        obj.matrix_world = Matrix(self.camera.blender_matrix_world(self.mapping).tolist())
        scene.camera = obj
        bpy.context.view_layer.update()
        # Cross-check the numpy camera against Blender's own projection.
        test = np.array(
            [[0.0, 0.0, 0.0], [self.mapping.half_a * 0.8, -self.mapping.half_b * 0.6, 0.3]]
        )
        expected = self.camera.project_local(test)
        worst = 0.0
        for local, px in zip(test, expected):
            world = self.mapping.plane_to_world(local)[0]
            got = rr.project_world_to_pixel(world)
            if got is None:
                raise RuntimeError("camera cross-check: test point behind the camera")
            # rr projects to the scene's (possibly --downscale'd) edge-convention pixels.
            ds = float(self.downscale)
            worst = max(
                worst, float(np.hypot(got[0] * ds - 0.5 - px[0], got[1] * ds - 0.5 - px[1]))
            )
        if worst > 0.05:
            raise RuntimeError(f"camera model disagrees with Blender by {worst:.3f} px")
        self.record["camera_crosscheck_px"] = worst

    def _resolve_layers(self) -> None:
        """Pick builders, depths, rigid reference frames and paint-order bases."""
        by_id = {layer.id: layer for layer in self.layers}
        runtimes = []
        for spec in self.specs:
            layer = by_id[spec.layer]
            ref = layer.reference_frame()
            fp = layer.footprint(ref)
            archetype, fallback = arch.resolve(spec.archetype, fp)
            if fallback:
                spec = arch.replace(spec, archetype=archetype.name)
            depth = float(archetype.depth(fp, spec))
            mode = "static" if layer.kind == "static" else ("rigid" if layer.rigid else "nonrigid")
            runtimes.append(
                LayerRuntime(
                    layer=layer,
                    spec=spec,
                    archetype=archetype,
                    fallback=fallback,
                    depth=depth,
                    base=0.0,
                    reference_frame=ref,
                    mode=mode,
                )
            )
        if self.view == "side":
            solids = [r.depth for r in runtimes if not r.archetype.on_surface]
            self.backdrop_n = -(max(solids, default=0.0) / 2.0 + BACKDROP_GAP)
        else:
            self.backdrop_n = 0.0
        default_base = {}
        for runtime in runtimes:
            if self.view == "top_down":
                default_base[runtime.layer.id] = 0.0
            elif runtime.archetype.on_surface:
                default_base[runtime.layer.id] = self.backdrop_n
            else:
                default_base[runtime.layer.id] = -runtime.depth / 2.0
        bases = eg.stack_bases(
            [r.layer.id for r in runtimes],
            {r.layer.id: r.layer.union_packed() for r in runtimes},
            default_base,
            {r.layer.id: r.depth for r in runtimes},
            epsilon=ID_EPSILON,
            pocket_parents={
                r.layer.id for r in runtimes if r.layer.shape_class in eg.POCKET_PARENT_SHAPES
            },
        )
        for runtime in runtimes:
            runtime.base = bases[runtime.layer.id]
        self.runtimes = runtimes

    def _build_surfaces(self) -> None:
        """Ground (top_down) or floor + backdrop (side)."""
        if self.env is not None:
            self._build_surfaces_v2()
            return
        ctx = self.ctx
        span = eg.WORLD_SIDE * GROUND_SPAN_FACTOR
        ground_mat, ground_rec = surface_spec_material(
            ctx, self.plan.get("ground"), "ground_material"
        )
        ctx.ground_material = ground_mat
        record: dict[str, Any] = {"ground": ground_rec}
        surround_spec = self.plan.get("surround")
        if (
            self.view == "top_down"
            and self.camera.coverage < 1.0
            and isinstance(surround_spec, dict)
            and surround_spec.get("board", True)
        ):
            # The play area is the top of a board (a chip, a deck, a tray) standing on the
            # domain's surrounding surface; the framing margin shows its edge and surroundings.
            height = float(surround_spec.get("board_height") or BOARD_HEIGHT)
            rim = BOARD_RIM_FRACTION * 2.0 * max(self.mapping.half_a, self.mapping.half_b)
            ha, hb = self.mapping.half_a + rim, self.mapping.half_b + rim
            board = box_mesh("ground_board", (-ha, -hb, -height), (ha, hb, 0.0), 1.0)
            board.materials.append(ground_mat)
            board_obj = arch.new_object(ctx, "ground_board", board)
            arch.add_bevel(board_obj, min(0.35 * height, 0.5 * rim))
            surround_mat, surround_rec = surface_spec_material(
                ctx, surround_spec, "surround_material"
            )
            floor = box_mesh(
                "surround_plane",
                (-span / 2, -span / 2, -height - 0.1),
                (span / 2, span / 2, -height),
                surround_mat["tile_world"],
            )
            floor.materials.append(surround_mat)
            arch.new_object(ctx, "surround_plane", floor)
            self.board = {"half_a": ha, "half_b": hb, "height": height, "rim": rim}
            record["surround"] = surround_rec
            record["board"] = {k: round(v, 5) for k, v in self.board.items()}
        elif self.view == "top_down":
            mesh = box_mesh(
                "ground_plane",
                (-span / 2, -span / 2, -0.1),
                (span / 2, span / 2, 0.0),
                ground_mat["tile_world"],
            )
            mesh.materials.append(ground_mat)
            arch.new_object(ctx, "ground_plane", mesh)
        else:
            floor_spec = self.plan.get("floor") or self.plan.get("ground")
            floor_mat, floor_rec = surface_spec_material(ctx, floor_spec, "floor_material")
            record["floor"] = floor_rec
            b_floor = -self.mapping.half_b
            floor = box_mesh(
                "ground_floor",
                (-span / 2, b_floor - 0.1, self.backdrop_n - 1.0),
                (span / 2, b_floor, span / 2),
                floor_mat["tile_world"],
            )
            floor.materials.append(floor_mat)
            arch.new_object(ctx, "ground_floor", floor)
            backdrop_spec = self.plan.get("backdrop") or self.plan.get("ground")
            if backdrop_spec is not self.plan.get("ground"):
                back_mat, back_rec = surface_spec_material(ctx, backdrop_spec, "backdrop_material")
                record["backdrop"] = back_rec
            else:
                back_mat = ground_mat
            backdrop = box_mesh(
                "backdrop",
                (-span / 2, b_floor - 0.1, self.backdrop_n - 0.1),
                (span / 2, span / 2, self.backdrop_n),
                back_mat["tile_world"],
            )
            backdrop.materials.append(back_mat)
            arch.new_object(ctx, "backdrop", backdrop)
            record["floor_b"] = b_floor
            record["backdrop_n"] = self.backdrop_n
        self.record["surfaces"] = record

    def _build_surfaces_v2(self) -> None:
        """real-v2 surfaces: the registry class on a board whose rim is in world units.

        SPEC section 3.2 row 0: ``board.rim`` replaces ``BOARD_RIM_FRACTION`` so the frame kit
        has a known rim to stand on; the surround is the registry's ``surround_pbr``. Side
        views (section 3.1): the backdrop IS the play surface the gates sample, so it is the
        resolved class (plain, in band) and the floor slab carries the same material.
        """
        env, ctx = self.env, self.ctx
        span = eg.WORLD_SIDE * GROUND_SPAN_FACTOR
        ground_mat, ground_rec = surface_spec_material(
            ctx, env.surface.to_spec(), "ground_material"
        )
        ctx.ground_material = ground_mat
        surface_rec = {
            **ground_rec,
            "class": env.surface_class,
            "surface_fallback": env.surface_fallback,
            "value_target_l": env.surface.value_target_l,
            "expected_rgb": list(env.surface.expected_rgb),
            "source": env.surface.source,
            "note": env.surface.note,
        }
        record: dict[str, Any] = {"ground": surface_rec}
        if self.view == "top_down" and env.board is not None:
            height, rim = float(env.board["height"]), float(env.board["rim"])
            ha, hb = self.mapping.half_a + rim, self.mapping.half_b + rim
            board = box_mesh("ground_board", (-ha, -hb, -height), (ha, hb, 0.0), 1.0)
            board.materials.append(ground_mat)
            board_obj = arch.new_object(ctx, "ground_board", board)
            # A table edge is nearly square; the v1 fillet (0.35 x height) would round a
            # 0.35-thick slate by 0.12 and float the rail band over it.
            arch.add_bevel(board_obj, min(0.35 * height, 0.5 * rim, 0.03))
            surround_mat, surround_rec = surface_spec_material(
                ctx, env.surround, "surround_material"
            )
            floor = box_mesh(
                "surround_plane",
                (-span / 2, -span / 2, -height - 0.1),
                (span / 2, span / 2, -height),
                surround_mat["tile_world"],
            )
            floor.materials.append(surround_mat)
            arch.new_object(ctx, "surround_plane", floor)
            self.board = {"half_a": ha, "half_b": hb, "height": height, "rim": rim}
            record["surround"] = surround_rec
            record["board"] = {
                **{k: round(v, 5) for k, v in self.board.items()},
                "rim_source": "registry board.rim (world units)",
            }
        elif self.view == "top_down":
            mesh = box_mesh(
                "ground_plane",
                (-span / 2, -span / 2, -0.1),
                (span / 2, span / 2, 0.0),
                ground_mat["tile_world"],
            )
            mesh.materials.append(ground_mat)
            arch.new_object(ctx, "ground_plane", mesh)
            record["board"] = None
        else:
            b_floor = -self.mapping.half_b
            floor = box_mesh(
                "ground_floor",
                (-span / 2, b_floor - 0.1, self.backdrop_n - 1.0),
                (span / 2, b_floor, span / 2),
                ground_mat["tile_world"],
            )
            floor.materials.append(ground_mat)
            arch.new_object(ctx, "ground_floor", floor)
            record["floor"] = {**ground_rec, "rule": "side view: floor = the play surface"}
            backdrop_spec = env.backdrop.to_spec() if env.backdrop else env.surface.to_spec()
            back_mat, back_rec = surface_spec_material(ctx, backdrop_spec, "backdrop_material")
            backdrop = box_mesh(
                "backdrop",
                (-span / 2, b_floor - 0.1, self.backdrop_n - 0.1),
                (span / 2, span / 2, self.backdrop_n),
                back_mat["tile_world"],
            )
            backdrop.materials.append(back_mat)
            arch.new_object(ctx, "backdrop", backdrop)
            record["backdrop"] = {
                **back_rec,
                "rule": "side view: the backdrop is the play surface (plain, in class)",
                "expected_rgb": list((env.backdrop or env.surface).expected_rgb),
            }
            record["floor_b"] = b_floor
            record["backdrop_n"] = self.backdrop_n
        self.record["surfaces"] = record

    def _build_layer(self, runtime: LayerRuntime) -> None:
        ctx, spec, archetype, layer = self.ctx, runtime.spec, runtime.archetype, runtime.layer
        name = f"L_{layer.id}"
        materials = archetype.materials(ctx, spec)
        camera_centre = ctx.camera_centre
        if runtime.mode == "static":
            fp = layer.footprint(0)
            if archetype.centred:
                mesh = archetype.mesh(ctx, fp.relative(), spec, runtime.depth, 0.0, None, name)
            else:
                mesh = archetype.mesh(
                    ctx, fp, spec, runtime.depth, runtime.base, camera_centre, name
                )
            self._attach(runtime, mesh, materials, name)
            if archetype.centred:
                runtime.obj.location = compensated_location(
                    camera_centre, fp.centre, runtime.base, archetype.centroid_height(runtime.depth)
                )
            archetype.configure(ctx, runtime.obj, fp, runtime.depth)
            runtime.parts = archetype.parts(
                ctx, fp, spec, runtime.depth, runtime.base, camera_centre, False
            )
        elif runtime.mode == "rigid":
            self._build_rigid(runtime, materials, name)
        else:
            self._build_nonrigid(runtime, materials, name)
        for obj in runtime.primaries():
            obj.pass_index = spec.pass_index
        outline = spec.halo() if not archetype.decal else None
        if outline is not None:
            self._build_outline(runtime, *outline)

    def _build_outline(self, runtime: LayerRuntime, rgb: tuple[int, int, int], px: int) -> None:
        """A contrasting underlay ``px`` wider than a solid answer object (plan ``outline``).

        Laid on the ground plane (top-down only), under every layer, so it shows only on free
        ground beyond the silhouette and never covers another layer's pixels; carries no pass
        index. Static objects get it in place and rigid movers carry it as a child; non-rigid
        solids are noted and left without one.
        """
        layer, spec = runtime.layer, runtime.spec
        key = f"{layer.id}_outline"
        if runtime.mode == "nonrigid" or self.view != "top_down":
            self.ctx.note(layer.id, f"outline: {runtime.mode} {self.view} solid not outlined")
            return
        ref = 0 if runtime.mode == "static" else runtime.reference_frame
        fp = layer.footprint(ref)
        if fp.mask is None or not fp.mask.any():
            return
        grown = eg.grow_mask(fp.mask, px)
        ys, xs = np.nonzero(grown)
        fp = arch.replace(
            fp, mask=grown, crop_box=(int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))
        )
        o_spec = arch.replace(spec, layer=key, presentation=None, base_rgb=rgb)
        image = arch.ensure_layer_image(key)
        material = arch.decal_material(f"{key}_paint", image, rgb, roughness=0.7)
        if runtime.mode == "static":
            mesh = arch.decal_quad_mesh(
                self.ctx, fp, o_spec, ID_EPSILON / 4.0, self.ctx.camera_centre, key
            )
        else:
            mesh = arch.decal_quad_mesh(
                self.ctx, fp.relative(), o_spec, ID_EPSILON / 4.0 - runtime.base, None, key
            )
        mesh.materials.append(material)
        obj = arch.new_object(self.ctx, key, mesh)
        obj.visible_shadow = False
        if runtime.mode == "rigid" and runtime.obj is not None:
            obj.parent = runtime.obj
            obj.matrix_parent_inverse = Matrix.Identity(4)
            keyframe_visibility(
                obj, np.array([layer.present(f) for f in range(self.frames)], dtype=bool)
            )
        runtime.parts.append(arch.Part(obj, "support"))
        self.record.setdefault("outlines", []).append(
            {"layer": layer.id, "rgb": list(rgb), "px": int(px), "mode": runtime.mode}
        )

    def _attach(
        self, runtime: LayerRuntime, mesh: bpy.types.Mesh, materials: list, name: str
    ) -> None:
        for material in materials:
            mesh.materials.append(material)
        runtime.obj = arch.new_object(self.ctx, name, mesh)

    def _build_rigid(self, runtime: LayerRuntime, materials: list, name: str) -> None:
        ctx, spec, archetype, layer = self.ctx, runtime.spec, runtime.archetype, runtime.layer
        ref = runtime.reference_frame
        fp_ref = layer.footprint(ref)
        rel = fp_ref.relative()
        mesh = archetype.mesh(ctx, rel, spec, runtime.depth, 0.0, None, name)
        self._attach(runtime, mesh, materials, name)
        archetype.configure(ctx, runtime.obj, rel, runtime.depth)
        parts = archetype.parts(ctx, rel, spec, runtime.depth, 0.0, None, True)
        for part in parts:
            # Built relative to the footprint centre, so they ride on the primary object.
            part.obj.parent = runtime.obj
            part.obj.matrix_parent_inverse = Matrix.Identity(4)
        runtime.parts = parts

        ref_angle = float(layer.frames[ref].get("angle") or 0.0)
        samples = []
        for frame in layer.present_frames():
            if abs(float(layer.frames[frame].get("angle") or 0.0) - ref_angle) >= 2.0:
                fp = layer.footprint(frame)
                if fp.rings:
                    ring = max(fp.rings, key=lambda r: abs(eg.ring_signed_area(r)))
                    samples.append(
                        (ring, fp.centre, float(layer.frames[frame].get("angle") or 0.0))
                    )
        if samples and rel.rings:
            ring_ref = max(fp_ref.rings, key=lambda r: abs(eg.ring_signed_area(r)))
            runtime.rotation_sign = eg.rotation_sign(ring_ref, fp_ref.centre, ref_angle, samples)

        count = self.frames
        present = np.zeros(count, dtype=bool)
        locs = np.zeros((count, 3))
        rots = np.zeros(count)
        last = None
        centroid_h = archetype.centroid_height(runtime.depth)
        for frame in range(count):
            if layer.present(frame):
                item = layer.frames[frame]
                a, b = self.mapping.uv_to_plane(float(item["cx"]), float(item["cy"]))
                loc = compensated_location(
                    ctx.camera_centre, (float(a), float(b)), runtime.base, centroid_h
                )
                rot = math.radians(
                    runtime.rotation_sign * (float(item.get("angle") or 0.0) - ref_angle)
                )
                last = (loc, rot)
                present[frame] = True
            elif last is None:
                nxt = min(f for f in layer.frames)
                item = layer.frames[nxt]
                a, b = self.mapping.uv_to_plane(float(item["cx"]), float(item["cy"]))
                loc = compensated_location(
                    ctx.camera_centre, (float(a), float(b)), runtime.base, centroid_h
                )
                rot = 0.0
            else:
                loc, rot = last
            locs[frame] = loc
            rots[frame] = rot
        runtime.frame_locations, runtime.frame_rotations = locs, rots
        runtime.frame_present = present
        obj = runtime.obj
        obj.animation_data_create()
        action = bpy.data.actions.new(f"{name}_action")
        obj.animation_data.action = action
        for axis in range(3):
            set_fcurve(action, "location", axis, locs[:, axis])
        set_fcurve(action, "rotation_euler", 2, rots)
        set_fcurve(action, "hide_render", 0, (~present).astype(np.float32))
        for part in runtime.parts:
            keyframe_visibility(part.obj, present)

    def _build_nonrigid(self, runtime: LayerRuntime, materials: list, name: str) -> None:
        ctx, spec, archetype, layer = self.ctx, runtime.spec, runtime.archetype, runtime.layer
        union = layer.union_footprint()
        runtime.union_crop = union.crop()
        first = layer.present_frames()[0]
        fp = self._frame_footprint(runtime, first)
        mesh = self._frame_mesh(runtime, fp, name)
        self._attach(runtime, mesh, materials, name)
        archetype.configure(ctx, runtime.obj, fp, runtime.depth)
        runtime.parts = archetype.parts(
            ctx, union, spec, runtime.depth, runtime.base, ctx.camera_centre, False
        )
        runtime._current_frame = first  # type: ignore[attr-defined]

    def _frame_footprint(self, runtime: LayerRuntime, frame: int) -> arch.Footprint:
        fp = runtime.layer.footprint(frame)
        if runtime.archetype.uses_image and runtime.union_crop is not None:
            fp = arch.replace(fp, crop_box=runtime.union_crop)
        return fp

    def _frame_mesh(
        self, runtime: LayerRuntime, fp: arch.Footprint, name: str, frame: int | None = None
    ) -> bpy.types.Mesh:
        archetype = runtime.archetype
        if archetype.centred:
            return archetype.mesh(
                self.ctx,
                fp.relative(),
                runtime.spec,
                archetype.depth(fp, runtime.spec),
                0.0,
                None,
                name,
            )
        mesh = archetype.mesh(
            self.ctx, fp, runtime.spec, runtime.depth, runtime.base, self.ctx.camera_centre, name
        )
        if frame is not None and not (archetype.decal or archetype.uses_image):
            layer = runtime.layer
            first = layer.present_frames()[0]
            ref, cur = (
                layer.frames.get(first, {}).get("bbox"),
                layer.frames.get(frame, {}).get("bbox"),
            )
            if ref and cur:
                du, dv = eg.texture_anchor_px(ref, cur)
                arch.shift_world_uvs(mesh, du * self.mapping.k, -dv * self.mapping.k)
                runtime.uv_anchor_px = (du, dv)  # type: ignore[attr-defined]
        return mesh

    def apply_frame(self, frame: int) -> None:
        """Advance the scene to a frame (keyframes, rebuilt meshes, visibility)."""
        scene = bpy.context.scene
        scene.frame_set(frame + 1)
        for runtime in self.runtimes:
            if runtime.mode != "nonrigid":
                continue
            layer = runtime.layer
            visible = layer.present(frame)
            signature = layer.rebuild_signature(frame) if visible else None
            if visible and signature == runtime.built_signature:
                # Same entry and mask as the frame the current mesh came from (a mark holding
                # still, a fragment between flickers): rebuilding would trace, triangulate and
                # upload an identical mesh and mask image (G-3: 37 % of non-rigid rebuilds).
                runtime.rebuilds_skipped += 1
            elif visible:
                fp = self._frame_footprint(runtime, frame)
                old = runtime.obj.data
                mesh = self._frame_mesh(runtime, fp, old.name, frame)
                for material in old.materials:
                    mesh.materials.append(material)
                runtime.obj.data = mesh
                bpy.data.meshes.remove(old)
                if runtime.archetype.centred:
                    depth = runtime.archetype.depth(fp, runtime.spec)
                    runtime.obj.location = compensated_location(
                        self.ctx.camera_centre,
                        fp.centre,
                        runtime.base,
                        runtime.archetype.centroid_height(depth),
                    )
                runtime.built_signature = signature
            for obj in runtime.all_objects():
                obj.hide_render = not visible

    # -- lights and realism -------------------------------------------------------------------

    def _environment_world(self, world_spec: dict[str, Any]) -> dict[str, Any]:
        """real-v2: the registry's HDRI selection and sun rule unless the plan overrides them.

        A card may still override the map (SPEC section 2.2 ``lighting`` as an override); the
        registry's ``sun`` (false indoors) always wins because the sun rule is a property of
        the place, not of the map.
        """
        env = self.env
        out = dict(world_spec)
        if out.get("hdri"):
            out["hdri_selection"] = {"hdri": out["hdri"], "reason": "plan override"}
            if not env.lighting.get("sun"):
                out["sun"] = env.sun
            elif not isinstance(out.get("sun"), dict):
                out["sun"] = env.sun
        else:
            out["hdri"] = env.hdri.get("hdri")
            out["hdri_strength"] = env.hdri.get("hdri_strength") or 1.0
            out["hdri_selection"] = {k: v for k, v in env.hdri.items() if k != "entry"}
            out["sun"] = env.sun
        return out

    def _build_lights(self) -> None:
        world_spec = dict(self.plan.get("world") or {})
        if self.env is not None:
            world_spec = self._environment_world(world_spec)
        scene = bpy.context.scene
        rr.HDRI_FOR_VARIANT[self.key] = world_spec.get("hdri")
        rr.HDRI_STRENGTH_FOR_VARIANT.pop(self.key, None)
        rr.LIGHTING.hdri_root = self.assets / "hdri"
        rr.LIGHTING.pbr_root = self.assets / "pbr"
        strength = float(world_spec.get("hdri_strength") or 1.0)
        hdri = (
            rr.setup_world_hdri(self.key, self.assets / "hdri", strength)
            if world_spec.get("hdri")
            else None
        )
        if hdri is None:
            scene.world.use_nodes = False
            scene.world.color = (0.035, 0.035, 0.035)
        balance_rule = "sphere"
        if hdri is not None and self.view == "top_down":
            balance_rule = self._balance_upper_hemisphere() or balance_rule
        lights: dict[str, Any] = {
            "hdri": hdri,
            "hdri_requested": world_spec.get("hdri"),
            "hdri_strength": strength,
            "white_balance_gains": list(rr.WHITE_BALANCE_GAINS.get(self.key, ())),
            "white_balance_rule": balance_rule,
        }
        key_energy = float(world_spec.get("key_energy") or 120.0)
        positions = {
            "top_down": (
                ("key", (-4.5, -3.0, 9.0), 1.0, 7.0),
                ("fill", (4.5, 2.5, 7.0), 0.55, 6.0),
            ),
            "side": (("key", (-4.5, 3.0, 9.0), 1.0, 7.0), ("fill", (4.5, 1.0, 7.0), 0.55, 6.0)),
        }[self.view]
        key_k = None
        if self.env is not None:
            # SPEC section 3.1: keys 4500-6000 K, indoor key elevation >= 60 deg.
            positions = envs.key_light_positions(
                self.view, float(self.env.lighting.get("key_elevation_min") or 0.0)
            )
            key_k = self.env.lighting.get("key_k")
            lights["key_local"] = list(positions[0][1])
            lights["key_k"] = key_k
            lights["hdri_selection"] = world_spec.get("hdri_selection")
        for label, local, scale, size in positions:
            data = bpy.data.lights.new(label, type="AREA")
            data.energy = key_energy * scale
            data.shape = "DISK"
            data.size = size
            if key_k is not None:
                lights["key_temperature_mode"] = eb.set_light_temperature(data, float(key_k))
            obj = bpy.data.objects.new(label, data)
            scene.collection.objects.link(obj)
            world = Vector(self.mapping.plane_to_world(local)[0].tolist())
            obj.location = world
            obj.rotation_mode = "QUATERNION"
            obj.rotation_quaternion = (Vector((0.0, 0.0, 0.0)) - world).to_track_quat("-Z", "Y")
            obj.visible_camera = False
        lights["key_energy"] = key_energy
        sun = world_spec.get("sun")
        if isinstance(sun, dict) and sun.get("enabled") is False:
            lights["sun"] = {"enabled": False, "reason": sun.get("reason")}
            sun = None
        if sun:
            sun = sun if isinstance(sun, dict) else {}
            rr.add_sun(
                elevation_degrees=float(sun.get("elevation_deg", 54.0)),
                azimuth_degrees=float(sun.get("azimuth_deg", 135.0)),
                energy=float(sun.get("energy", 2.0)),
            )
            lights["sun"] = {
                "enabled": True,
                "elevation_deg": float(sun.get("elevation_deg", 54.0)),
                "azimuth_deg": float(sun.get("azimuth_deg", 135.0)),
                "energy": float(sun.get("energy", 2.0)),
            }
        rr.FAMILY_HALF_WIDTH[self.key] = max(self.mapping.half_a, self.mapping.half_b)
        # Kicker only. rr's light table is a single emissive panel centred under the whole
        # play area; on a generic stacked scene it slides between layers and covers every
        # decal and groove beneath the transmissive layer (seen on the first fixture render).
        rr.BACKLIT_FAMILIES.discard(self.key)
        back = world_spec.get("back_light", True)
        if back:
            scale = float(back.get("energy_scale", 1.0)) if isinstance(back, dict) else 1.0
            lights["back_light"] = rr.add_back_light(self.key, energy_scale=scale)
            lights["back_light"]["light_table"] = "disabled in the generic engine"
        self.record["lights"] = lights

    def _balance_upper_hemisphere(self) -> str | None:
        """Re-derive the HDRI white balance from the light a top-down play area receives.

        Returns:
            ``"upper_hemisphere"`` when the world's balance node was updated, else None.
        """
        world = bpy.context.scene.world
        if world is None or not world.use_nodes or world.node_tree is None:
            return None
        nodes = world.node_tree.nodes
        balance = next(
            (n for n in nodes if n.type == "VECT_MATH" and n.operation == "MULTIPLY"), None
        )
        environment = next((n for n in nodes if n.type == "TEX_ENVIRONMENT"), None)
        if balance is None or environment is None or environment.image is None:
            return None
        width, height = environment.image.size
        if width <= 0 or height <= 0:
            return None
        buffer = np.empty(width * height * 4, dtype=np.float32)
        environment.image.pixels.foreach_get(buffer)
        pixels = buffer.reshape(height, width, 4)[::4, ::4, :3]
        gains = eg.upper_hemisphere_gains(pixels)
        balance.inputs[1].default_value = gains
        rr.WHITE_BALANCE_GAINS[self.key] = gains
        return "upper_hemisphere"

    def _build_dressing(self) -> dict[str, Any]:
        cfg = self.plan.get("dressing") or {}
        count = int(cfg.get("count") or 0)
        if not cfg.get("enabled") or count <= 0:
            return {"placed": 0, "skipped": "disabled"}
        if self.view != "top_down":
            return {"placed": 0, "skipped": "side view: the play area has no ground to dress"}
        k = self.mapping.k
        clearance = float(cfg.get("clearance") or 0.22)
        prop = float(np.clip(0.0045 * eg.WORLD_SIDE * math.sqrt(2.0), 2.0 * k, clearance * 0.6))
        reach_px = (clearance + prop) / k
        factor = eg.ID_DOWNSAMPLE
        union = self.all_union()
        hq, wq = -(-self.height // factor), -(-self.width // factor)
        padded = np.zeros((hq * factor, wq * factor), dtype=bool)
        padded[: self.height, : self.width] = union
        blocked = padded.reshape(hq, factor, wq, factor).any(axis=(1, 3))
        blocked = eg.dilate(blocked, int(math.ceil(reach_px / factor)) + 1)
        rng = np.random.default_rng(self.seed * 7919 + 13)
        templates, source = self._dressing_templates(prop, rng)
        if not templates:
            return {"placed": 0, "skipped": "no dressing templates"}
        surround_templates = templates
        if self.board is not None and source.startswith("procedural"):
            surround_templates, _ = self._dressing_templates(prop, rng, "surround")
        placed = 0
        on_surround = 0
        attempts = 0
        margin = prop
        # Sample over everything the camera sees: the play area and, with a framing margin,
        # the board rim and the surround around it (the margin must not read as empty).
        reach = 1.0 / max(self.camera.coverage, 0.2)
        if abs(self.camera.tilt_deg) > 1e-9:
            reach *= 1.5
        span_a, span_b = self.mapping.half_a * reach, self.mapping.half_b * reach
        if self.camera.coverage >= 1.0:
            span_a, span_b = self.mapping.half_a - margin, self.mapping.half_b - margin
        surround_count = int(round(count * (1.0 / max(self.camera.coverage, 0.2) ** 2 - 1.0)))
        while placed < count + surround_count and attempts < (count + surround_count) * 40:
            attempts += 1
            a = float(rng.uniform(-span_a, span_a))
            b = float(rng.uniform(-span_b, span_b))
            inside_play = (
                abs(a) <= self.mapping.half_a - margin and abs(b) <= self.mapping.half_b - margin
            )
            if inside_play and placed - on_surround >= count:
                continue
            if not inside_play and on_surround >= surround_count:
                continue
            n = 0.0
            if self.board is not None and not (
                abs(a) <= self.board["half_a"] + margin and abs(b) <= self.board["half_b"] + margin
            ):
                n = -self.board["height"]
            elif not inside_play:
                continue  # on the board rim or its edge: keep the edge clean
            if inside_play:
                u, v = self.mapping.plane_to_uv(a, b)
                qx, qy = int(u) // factor, int(v) // factor
                if not (0 <= qx < wq and 0 <= qy < hq) or blocked[qy, qx]:
                    continue
            else:
                px = self.camera.project_local(np.array([[a, b, n]]))[0]
                if not (0.0 <= px[0] < self.width and 0.0 <= px[1] < self.height):
                    continue
            pool = templates if inside_play else surround_templates
            template = pool[int(rng.integers(len(pool)))]
            size = float(rng.uniform(0.5, 1.3)) * (1.0 if inside_play else SURROUND_PROP_SCALE)
            obj = rr.instance_of(
                template,
                "dressing",
                (a, b, n),
                (0.0, 0.0, float(rng.uniform(0.0, math.tau))),
                (size, size, size),
            )
            obj.parent = self.root
            placed += 1
            on_surround += not inside_play
        return {
            "placed": placed,
            "on_surround": on_surround,
            "requested": count + surround_count,
            "clearance_world": clearance,
            "prop_world": prop,
            "source": source,
            "rule": "outside the all-frame union of every layer, dilated by clearance + prop; "
            "plus the visible surround beyond the board",
        }

    def _build_world_cue(self) -> dict[str, Any]:
        """World-specific set elements outside the play area (plan ``world_cue``).

        Built from ``eg.cue_primitives`` on the surround beyond the board (or on the ground
        beyond the play area plus WORLD_CUE_CLEARANCE when there is no board), each primitive
        dropped if its projection reaches the play area at floor or top-of-layers height.
        """
        if self.env is not None:
            return self._build_environment_kit()
        cue = self.plan.get("world_cue") or {}
        if not cue.get("enabled"):
            return {"built": 0, "skipped": cue.get("reason") or "no world_cue"}
        if self.view != "top_down" or self.camera.coverage >= 1.0:
            return {"built": 0, "skipped": "needs a top-down framed view"}
        ha, hb = self.mapping.half_a, self.mapping.half_b
        if self.board is not None:
            inner_a, inner_b = self.board["half_a"], self.board["half_b"]
            n0 = -self.board["height"]
        else:
            inner_a, inner_b = ha + WORLD_CUE_CLEARANCE, hb + WORLD_CUE_CLEARANCE
            n0 = 0.0
        tilted = abs(self.camera.tilt_deg) > 1e-9
        reach = 1.0 / max(self.camera.coverage, 0.2) * (1.5 if tilted else 1.1)
        reach_a, reach_b = ha * reach, hb * reach
        play_top = max((r.base + r.depth for r in self.runtimes), default=0.0)
        built, dropped = [], []
        for index, item in enumerate(cue.get("items") or []):
            prims = eg.cue_primitives(item, inner_a, inner_b, reach_a, reach_b, n0)
            materials: dict[tuple[int, ...] | None, bpy.types.Material] = {}
            count = 0
            for p_index, prim in enumerate(prims):
                if eg.cue_intrudes(self.camera, prim, (ha, hb), play_top, self.width, self.height):
                    dropped.append(f"{item.get('type')}#{p_index}")
                    continue
                key = tuple(prim["rgb"]) if prim.get("rgb") else None
                if key not in materials:
                    name = f"cue_{index}_{item.get('type')}" + ("_alt" if key else "")
                    material = None
                    if item.get("pbr") and key is None:
                        material = arch.pbr_material(
                            self.ctx, name, item["pbr"], tile_world=item.get("tile_world")
                        )
                    if material is None:
                        material = arch.solid_material(
                            name,
                            list(key) if key else item.get("base_rgb") or [150, 150, 150],
                            roughness=float(item.get("roughness") or 0.55),
                            variation=0.06,
                        )
                    materials[key] = material
                obj = self._cue_object(f"cue_{index}_{p_index}", prim, materials[key])
                if obj is not None:
                    count += 1
            built.append({"type": item.get("type"), "primitives": count, "pbr": item.get("pbr")})
        return {
            "kind": cue.get("kind"),
            "built": sum(b["primitives"] for b in built),
            "items": built,
            "dropped_intruding": dropped,
            "surface_n": round(n0, 4),
        }

    def _build_environment_kit(self) -> dict[str, Any]:
        """real-v2: the registry frame kit, props and wear replace ``world_cue``.

        ``cue_kinds`` / ``environments.layout_kit`` decide the geometry and placement (on the
        board rim at ``n0 = 0``, on the surround at ``-board.height``, or on a side view's
        floor margins); every primitive is dropped when its projection reaches the play area
        (``eg.cue_intrudes``), exactly as the v1 cue is. Nothing built here carries a pass
        index.
        """
        env = self.env
        ha, hb = self.mapping.half_a, self.mapping.half_b
        if self.camera.coverage >= 1.0:
            return {"kind": f"environment:{env.env.id}", "built": 0, "skipped": "no framing margin"}
        tilted = abs(self.camera.tilt_deg) > 1e-9
        reach = 1.0 / max(self.camera.coverage, 0.2) * (1.5 if tilted else 1.1)
        light_ab = envs.light_vector_ab(env.sun, env.hdri.get("entry"))
        common = {
            "half_a": ha,
            "half_b": hb,
            "view": self.view,
            "board": env.board,
            "reach": (ha * reach, hb * reach),
            "asset_index": self.asset_index,
            "m_per_unit": env.m_per_unit,
            "answers": env.answers,
            "light_ab": light_ab,
            "sun_enabled": bool(env.sun.get("enabled")),
            "surface_class": env.surface_class,
        }
        placed, dropped = envs.layout_kit(env.kit_items, **common)
        rim_rgb = next(
            (p.material.get("expected_rgb") for p in reversed(placed)
             if p.on == "board" and p.item.get("type") in ("edge_strip", "slab")),
            None,
        )  # fmt: skip
        wear = envs.wear_items(
            env.wear,
            board=env.board,
            surface_rgb=list(env.surface.expected_rgb),
            surround_rgb=env.surround.get("expected_rgb") if env.surround else None,
            rim_rgb=rim_rgb,
        )
        wear_placed, wear_dropped = envs.layout_kit(wear, **common)
        play_top = max((r.base + r.depth for r in self.runtimes), default=0.0)
        built: list[dict[str, Any]] = []
        intruding: list[str] = []
        kit_count = len(placed)
        for index, item in enumerate([*placed, *wear_placed]):
            transform = None
            if item.on == "floor":
                prims, _side = ck.floor_margin_item(item.item, ha, envs.FLOOR_ITEM_GAP)
                depth = max((ck.primitive_bbox(p)[1][1] for p in prims), default=0.0)
                transform = ck.floor_frame(-hb, depth + envs.FLOOR_ITEM_FRONT)
            else:
                # Wear decals (envs.wear_items) speak the wear vocabulary -- smudge, stain,
                # edge_wear, scuff_arcs, crack, drips -- which the cue builder does not know;
                # routing them through primitives_for raises "unknown cue kind".
                build = ck.wear_primitives if index >= kit_count else ck.primitives_for
                prims = build(
                    item.item, item.inner[0], item.inner[1], item.reach[0], item.reach[1], item.n0
                )
                prims = ck.apply_gaps(prims, item.gaps, item.inner[0], item.inner[1])
            base_name = f"kit_{index}_{item.item.get('type')}"
            materials: dict[tuple[Any, ...], bpy.types.Material] = {}
            count = 0
            for p_index, prim in enumerate(prims):
                proxy = ck.box_proxy(prim, transform)
                if eg.cue_intrudes(self.camera, proxy, (ha, hb), play_top, self.width, self.height):
                    intruding.append(f"{item.label}#{p_index}")
                    continue
                key: tuple[Any, ...] = ("base",)
                if prim.get("rgb"):
                    key = ("rgb", *prim["rgb"])
                elif prim.get("shade"):
                    key = ("shade", prim["shade"])
                if key not in materials:
                    if key[0] == "base":
                        materials[key] = eb.kit_material(self.ctx, item.material, base_name)
                    else:
                        rgb = (
                            list(key[1:])
                            if key[0] == "rgb"
                            else ck.shade_rgb(item.material["base_rgb"], float(key[1]))
                        )
                        materials[key] = arch.solid_material(
                            f"{base_name}_{key[0]}", rgb,
                            roughness=float(item.material.get("roughness") or 0.55),
                            variation=0.03,
                        )  # fmt: skip
                objs = eb.build_primitive(
                    self.ctx, f"{base_name}_{p_index}", prim, materials[key], transform,
                    assets_root=self.assets,
                )  # fmt: skip
                count += len(objs)
            built.append({**item.to_dict(), "primitives": len(prims), "objects": count})
        record = {
            "kind": f"environment:{env.env.id}",
            "built": sum(b["objects"] for b in built),
            "items": built,
            "dropped": [*dropped, *wear_dropped],
            "wear_skipped": envs.wear_skipped(env.wear),
            "dropped_intruding": intruding,
            "surface_n": {"board": 0.0, "surround": -env.board["height"] if env.board else 0.0},
            "rule": "frame_kit + props + wear from the registry; on:board stands on the rim at "
            "n0 = 0; every primitive whose projection reaches the play area is dropped",
        }
        self.record["environment"] = {**env.to_dict(), "kit": record}
        return record

    def _cue_object(
        self, name: str, prim: dict[str, Any], material: bpy.types.Material
    ) -> bpy.types.Object | None:
        kind = prim["kind"]
        if kind == "box":
            lo, hi = prim["lo"], prim["hi"]
            if min(top - bottom for top, bottom in zip(hi, lo)) <= 0:
                return None
            mesh = box_mesh(name, tuple(lo), tuple(hi), 1.0)
            offset = (0.0, 0.0, 0.0)
        else:
            if kind == "cylinder":
                verts, faces = arch.cylinder_geometry(float(prim["radius"]), float(prim["depth"]))
            elif kind == "torus":
                verts, faces = arch.torus_geometry(float(prim["major"]), float(prim["minor"]))
            else:
                verts, faces = arch.sphere_geometry(float(prim["radius"]))
                verts = verts.copy()
                verts[:, 2] = (verts[:, 2] - verts[:, 2].min()) * (
                    float(prim["height"]) / max(float(np.ptp(verts[:, 2])), 1e-6)
                )
            mesh = arch.make_mesh(name, np.asarray(verts), faces, smooth=kind != "cylinder")
            offset = (float(prim["centre"][0]), float(prim["centre"][1]), float(prim["n0"]))
        mesh.materials.append(material)
        obj = arch.new_object(self.ctx, name, mesh)
        obj.location = offset
        if prim.get("bevel"):
            arch.add_bevel(obj, float(prim["bevel"]))
        return obj

    def _dressing_templates(
        self, prop: float, rng: np.random.Generator, surface: str = "ground"
    ) -> tuple[list, str]:
        for candidate in (self.assets / "dressing", self.assets.parent / "dressing"):
            manifest = candidate / "manifest.json"
            if not manifest.is_file():
                continue
            templates = []
            for asset in json.loads(manifest.read_text()).get("assets", []):
                if asset.get("vertices", 0) > 250_000:
                    continue
                short = asset["factory"].rpartition(".")[2]
                colour, roughness = rr.DRESSING_MATERIALS.get(short, ((124, 124, 118), 0.88))
                template = rr.infinigen_template(
                    candidate,
                    short,
                    index=int(asset["name"].rpartition("_")[2]),
                    height=prop,
                    max_reach=prop,
                    material=rr.mat_principled(f"dressing_{short}", colour, roughness=roughness),
                )
                if template is not None:
                    templates.append(template)
            if templates:
                return templates, str(candidate)
        colour, roughness = rr.DRESSING_MATERIALS["BlenderRockFactory"]
        surface_spec = self.plan.get(surface) or {}
        ground = surface_spec.get("expected_rgb") or surface_spec.get("base_rgb")
        if ground:
            # Grit in the ground's own colour, a shade darker: it breaks up a clean surface
            # without reading as extra dark dots in tasks whose answer IS a set of dots.
            colour = tuple(int(round(0.78 * float(c))) for c in list(ground)[:3])
        material = rr.mat_principled(f"dressing_pebble_{surface}", colour, roughness=roughness)
        templates = []
        for index in range(3):
            mesh = bpy.data.meshes.new(f"pebble_{surface}_{index}")
            bm = bmesh.new()
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
            for vert in bm.verts:
                vert.co.x *= 1.0 + 0.25 * index
                vert.co *= 1.0 + float(rng.uniform(-0.12, 0.12))
            for vert in bm.verts:
                vert.co.z = max(vert.co.z * 0.55, -0.2)
            bm.to_mesh(mesh)
            bm.free()
            mesh.transform(Matrix.Diagonal((prop / 2, prop / 2, prop / 2, 1.0)))
            mesh.materials.append(material)
            if hasattr(mesh, "shade_smooth"):
                mesh.shade_smooth()
            template = bpy.data.objects.new(f"pebble_template_{surface}_{index}", mesh)
            bpy.context.scene.collection.objects.link(template)
            template.location = (0.0, 0.0, -50.0)
            template.hide_render = True
            templates.append(template)
        return templates, f"procedural_pebbles rgb={list(colour)}"

    def write_geometry(self, path: Path, frames: list[int]) -> dict[str, Any]:
        """``geometry.npz`` (``bench500-geometry/v1``) for every rigid solid, from transforms.

        SPEC D3: ``proc:`` solids keep the v1 centroid anchor, a ``model:`` binding sits on its
        base; the footprint ring is the reference frame's outer ring about the object origin,
        the per-frame origin is the keyframed (ray-compensated) location the render used.
        Non-rigid solids, decals and on-surface archetypes are listed as skipped.
        """
        records: list[gz.SolidRecord] = []
        skipped: list[dict[str, Any]] = []
        for runtime in self.runtimes:
            archetype, layer = runtime.archetype, runtime.layer
            if archetype.decal or archetype.on_surface:
                continue
            if runtime.mode == "nonrigid":
                skipped.append({"layer": layer.id, "reason": "non-rigid solid: rebuilt per frame"})
                continue
            ref = runtime.reference_frame if runtime.mode == "rigid" else 0
            fp = layer.footprint(ref)
            outer = [r for r, hole in zip(fp.rings, fp.holes) if not hole]
            if not outer:
                skipped.append({"layer": layer.id, "reason": "no outer ring"})
                continue
            ring = max(outer, key=lambda r: abs(eg.ring_signed_area(r)))
            centre = np.array(fp.centre, dtype=np.float64)
            centroid_h = archetype.centroid_height(runtime.depth)
            if runtime.mode == "rigid" and runtime.frame_locations is not None:
                locs, rots, present = (
                    runtime.frame_locations,
                    runtime.frame_rotations,
                    runtime.frame_present,
                )
            else:
                if archetype.centred:
                    loc = compensated_location(
                        self.ctx.camera_centre, fp.centre, runtime.base, centroid_h
                    )
                else:
                    loc = (float(centre[0]), float(centre[1]), float(runtime.base))
                locs = np.tile(np.asarray(loc, dtype=np.float64), (self.frames, 1))
                rots = np.zeros(self.frames)
                present = np.ones(self.frames, dtype=bool)
            requested = str(runtime.spec.requested_archetype or "")
            records.append(
                gz.SolidRecord(
                    layer=layer.id,
                    pass_index=runtime.spec.pass_index,
                    mode=runtime.mode,
                    anchor_mode="base" if requested.startswith("model:") else "centroid",
                    base=float(runtime.base),
                    depth=float(runtime.depth),
                    ring_rel=np.asarray(ring, dtype=np.float64) - centre,
                    centroid_height=float(centroid_h),
                    locations=np.asarray(locs, dtype=np.float64),
                    rotations=np.asarray(rots, dtype=np.float64),
                    present=np.asarray(present, dtype=bool),
                )
            )
        entry = self.env.hdri.get("entry") if self.env is not None else None
        light_dir, source = gz.light_direction_local(self.record.get("lights"), entry, self.mapping)
        return gz.write_geometry_npz(
            path,
            records,
            frames,
            self.camera,
            self.mapping,
            light_dir,
            source,
            width=self.width,
            height=self.height,
            shadow_plane_n=self.backdrop_n if self.view == "side" else None,
            skipped=skipped,
        )

    def _protect_answer_surfaces(self) -> list[str]:
        """Exclude answer-bearing keep_hue surfaces from wear (edge lightening, roughness drift).

        ``rr.apply_surface_wear`` screens worn edges toward white and adds +/-0.3 roughness
        drift, which on a saturated flat tile reads as a pale sheen and costs the colour the
        gate measures. The ground and decoration keep their wear.
        """
        protected: list[str] = []
        for runtime in self.runtimes:
            spec = runtime.spec
            if not spec.answer_bearing or spec.colour_rule != "keep_hue":
                continue
            for obj in runtime.primaries():
                for slot in obj.material_slots:
                    material = slot.material
                    if material is None or not material.use_nodes:
                        continue
                    for node in material.node_tree.nodes:
                        if node.type == "BSDF_PRINCIPLED" and not node.get("wear_applied"):
                            node["wear_applied"] = True
                            if "Specular IOR Level" in node.inputs and not material.get(
                                "keep_exact"
                            ):
                                node.inputs["Specular IOR Level"].default_value = min(
                                    float(node.inputs["Specular IOR Level"].default_value),
                                    ANSWER_SPECULAR_LEVEL,
                                )
                            protected.append(material.name)
        return sorted(set(protected))

    def _skip_micro_bevel(self) -> int:
        """Keep the shading-level bevel (4 extra rays per shade point) off surfaces it cannot help.

        Flat surfaces (ground, board, surround, floor, backdrop), image-masked decals and
        grooves, dressing, and solids whose mesh already carries a geometric bevel gain nothing
        from a 1-2 px normal bevel; measured on G-13 d0 it was a quarter of the frame time.

        Returns:
            How many materials were excluded.
        """
        keep: set[str] = set()
        skip: set[str] = set()
        for obj in bpy.data.objects:
            if obj.type != "MESH":
                continue
            flat = (
                obj.name.startswith(("ground_", "surround_", "backdrop", "dressing", "pebble_"))
                or obj.modifiers.get("fillet") is not None
            )
            for slot in obj.material_slots:
                if slot.material is None:
                    continue
                decal = any(n.type == "TEX_IMAGE" for n in slot.material.node_tree.nodes) and any(
                    n.type == "BSDF_TRANSPARENT" for n in slot.material.node_tree.nodes
                )
                (skip if flat or decal else keep).add(slot.material.name)
        count = 0
        for name in skip - keep:
            material = bpy.data.materials.get(name)
            if material is None or not material.use_nodes:
                continue
            for node in material.node_tree.nodes:
                if node.type == "BSDF_PRINCIPLED" and not node.get("micro_bevel_applied"):
                    node["micro_bevel_applied"] = True
                    count += 1
        return count

    def apply_realism(self) -> dict[str, Any]:
        """Wear, micro-bevel, translucency and view transform, gated by colour rule."""
        render_cfg = self.plan.get("render") or {}
        keep_exact = any(r.spec.colour_rule == "keep_exact" for r in self.runtimes)
        wanted = str(render_cfg.get("view_transform") or "AgX")
        standard = keep_exact or wanted == "Standard"
        if standard:
            rr.COLOUR_ANSWER_FAMILIES.add(self.key)
        else:
            rr.COLOUR_ANSWER_FAMILIES.discard(self.key)
        record: dict[str, Any] = {"keep_exact_present": keep_exact}
        if any(r.archetype.name == "foliage" for r in self.runtimes) and render_cfg.get(
            "translucent_foliage", True
        ):
            record["foliage_translucency_materials"] = rr.apply_foliage_translucency(self.key)
        wear = bool(render_cfg.get("wear", True)) and not keep_exact
        if wear:
            record["wear_protected_materials"] = self._protect_answer_surfaces()
            rr.apply_surface_wear(self.key)
            record["wear_noise_octaves_capped"] = cap_subpixel_noise_detail()
        record["surface_wear"] = wear
        if render_cfg.get("micro_bevel", True):
            record["micro_bevel_skipped"] = self._skip_micro_bevel()
            record["micro_bevel_materials"] = rr.apply_micro_bevel()
        rr.apply_view_transform(self.key)
        scene = bpy.context.scene
        if not standard and wanted != "AgX":
            # A saturation-preserving transform (compiler: saturated keep_hue answer colours).
            # AgX bleaches a saturated yellow to khaki well below white: measured on G-13, a
            # (253,254,0) tile displayed at S 0.46-0.62 under AgX Medium High Contrast.
            try:
                scene.view_settings.view_transform = wanted
                scene.view_settings.look = str(render_cfg.get("look") or "None")
            except TypeError as exc:
                logger.warning("view transform %s unavailable (%s); Standard", wanted, exc)
                scene.view_settings.view_transform = "Standard"
                scene.view_settings.look = "None"
        record["view_transform"] = scene.view_settings.view_transform
        record["view_look"] = scene.view_settings.look
        record["camera_response"] = bool(render_cfg.get("camera_response", True)) and not keep_exact
        return record


# --------------------------------------------------------------------------------------------
# Render loop
# --------------------------------------------------------------------------------------------


class BlenderStdoutCapture:
    """Route Blender's C-level stdout to a local file for the duration of one render call.

    In background mode Blender prints and flushes one status line per render phase (~86 per
    frame: object sync, 30 "Updating ..." steps, samples, 45 compositor operations, saves).
    Production redirects the engine's output to ``engine.log`` on the CephFS PVC, where every
    flushed line cost 0.03-0.19 s (median 0.083 s over 212 production renders, 2026-09-15):
    ~7 s of every frame at 512 and 1024 px alike, against 2-6 s of actual path tracing. Only
    fd 1 is redirected (Python logging stays on stderr); the captured text is parsed into
    per-phase timings by ``eg.render_stdout_phases`` and its tail is echoed to stderr when
    the render raises. The capture file lives in the system temp directory, never beside the
    outputs: Blender still flushes per line, so a capture file on the PVC would pay the same
    cost.
    """

    TAIL_LINES = 40

    def __init__(self, directory: Path | None = None) -> None:
        self.directory = directory
        self.path: Path | None = None
        self.text = ""
        self._saved_fd: int | None = None

    @staticmethod
    def _flush() -> None:
        sys.stdout.flush()
        try:
            ctypes.CDLL(None).fflush(None)  # C stdio buffers (Blender's printf)
        except (OSError, AttributeError):
            pass

    def __enter__(self) -> "BlenderStdoutCapture":
        self._flush()
        fd, name = tempfile.mkstemp(
            prefix="b500_blender_stdout_", suffix=".log", dir=self.directory
        )
        self.path = Path(name)
        self._saved_fd = os.dup(1)
        try:
            os.dup2(fd, 1)
        finally:
            os.close(fd)
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self._flush()
        if self._saved_fd is not None:
            os.dup2(self._saved_fd, 1)
            os.close(self._saved_fd)
            self._saved_fd = None
        try:
            self.text = self.path.read_text(errors="replace") if self.path else ""
            if self.path:
                self.path.unlink()
        except OSError:
            self.text = ""
        if exc_type is not None and self.text:
            tail = self.text.splitlines()[-self.TAIL_LINES :]
            sys.stderr.write("\n".join(["captured Blender output (tail):", *tail]) + "\n")


class _Passthrough:
    """No-op stand-in for :class:`BlenderStdoutCapture` (``B500_BLENDER_STDOUT=passthrough``)."""

    text = ""

    def __enter__(self) -> "_Passthrough":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None


def render_output_capture() -> BlenderStdoutCapture | _Passthrough:
    """The stdout capture for one render call; ``B500_BLENDER_STDOUT=passthrough`` disables it."""
    if os.environ.get("B500_BLENDER_STDOUT", "capture").strip().lower() == "passthrough":
        return _Passthrough()
    return BlenderStdoutCapture()


def auto_exposure(
    scene: bpy.types.Scene, builder: "SceneBuilder", tmp_dir: Path, index_dir: Path
) -> dict[str, Any]:
    """Brighten a scene whose first frame would display too dark; never darken one.

    A tiny, undenoised preview of frame 0 (AUTO_EXPOSURE_PREVIEW_PX, 16 spp, through the same
    compositor chain as the frames) measures the mean Rec.709 display luma (of the stored sRGB
    values); below AUTO_EXPOSURE_MIN_LUMA the
    view exposure is raised by log2(AUTO_EXPOSURE_TARGET_LUMA / mean) stops, at most
    AUTO_EXPOSURE_MAX_STOPS. Measured on the pilot: G-45 d1 (night map, 57 % dark maze walls)
    rendered every frame at mean luma 0.023 and failed ``technical``. Exposure scales linear
    radiance, so hue and the object-index pass are untouched.

    Returns:
        ``{"preview_mean_luma", "exposure_stops"}``.
    """
    render = scene.render
    saved = (
        render.resolution_x,
        render.resolution_y,
        scene.cycles.samples,
        scene.cycles.use_denoising,
        render.filepath,
    )
    aspect = render.resolution_y / max(render.resolution_x, 1)
    render.resolution_x = AUTO_EXPOSURE_PREVIEW_PX
    render.resolution_y = max(8, int(round(AUTO_EXPOSURE_PREVIEW_PX * aspect)))
    scene.cycles.samples = 16
    scene.cycles.use_denoising = False
    path = tmp_dir / "_exposure_probe.png"
    try:
        builder.apply_frame(0)
        render.filepath = str(path)
        with render_output_capture():
            bpy.ops.render.render(write_still=True)
        image = bpy.data.images.load(str(path), check_existing=False)
        try:
            w, h = image.size
            buffer = np.empty(w * h * image.channels, dtype=np.float32)
            image.pixels.foreach_get(buffer)
            rgb = buffer.reshape(h, w, image.channels)[..., :3]
            mean = float((rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)).mean())
        finally:
            bpy.data.images.remove(image)
    finally:
        (
            render.resolution_x,
            render.resolution_y,
            scene.cycles.samples,
            scene.cycles.use_denoising,
            render.filepath,
        ) = saved
        path.unlink(missing_ok=True)
        for stale in index_dir.glob("idx_*.exr"):
            stale.unlink()  # the probe's object-index output; frames write their own
        for stale in index_dir.parent.glob("_alb/alb_*.exr"):
            stale.unlink()
    stops = 0.0
    if mean < AUTO_EXPOSURE_MIN_LUMA:
        stops = min(AUTO_EXPOSURE_MAX_STOPS, math.log2(AUTO_EXPOSURE_TARGET_LUMA / max(mean, 1e-4)))
        scene.view_settings.exposure = float(stops)
    return {"preview_mean_luma": round(mean, 4), "exposure_stops": round(stops, 3)}


def compensate_mark_emission(stops: float) -> list[dict[str, Any]]:
    """Divide lit mark inks by the exposure boost so they display at their planned level.

    Auto exposure multiplies emission with everything else: G-219/00003 d1's red LED ring at
    strength 1.5 under a +2.5 stop night boost displayed pink-white. The strength is scaled by
    2^-stops, floored at MARK_EMISSION_FLOOR.
    """
    changed = []
    if stops <= 0.0:
        return changed
    for material in bpy.data.materials:
        base = material.get("emission")
        if base is None or material.node_tree is None:
            continue
        strength = max(MARK_EMISSION_FLOOR, float(base) / (2.0**stops))
        for node in material.node_tree.nodes:
            if node.name == "mark_glow":
                node.inputs["Strength"].default_value = strength
        changed.append({"material": material.name, "strength": round(strength, 4)})
    return changed


def cap_subpixel_noise_detail(
    min_scale: float = WEAR_SCRATCH_MIN_SCALE, max_detail: float = WEAR_SCRATCH_MAX_DETAIL
) -> int:
    """Cap the octave count of fine scratch noise whose extra octaves are below a pixel.

    ``rr.apply_surface_wear`` adds a Scale-220, Detail-8 noise to every material. One world unit
    spans ~100 render pixels at 1024 px, so its base feature is already ~0.5 px and octaves past
    the second only cost shader time on every sample (the wear chain was ~15 % of a G-13 frame).

    Returns:
        How many noise nodes were capped.
    """
    capped = 0
    for material in bpy.data.materials:
        if not material.use_nodes or material.node_tree is None:
            continue
        for node in material.node_tree.nodes:
            if node.type != "TEX_NOISE":
                continue
            scale, detail = node.inputs["Scale"], node.inputs["Detail"]
            if scale.is_linked or detail.is_linked:
                continue
            if scale.default_value >= min_scale and detail.default_value > max_detail:
                detail.default_value = max_detail
                capped += 1
    return capped


def apply_render_budget(scene: bpy.types.Scene, render_cfg: dict[str, Any]) -> dict[str, Any]:
    """Apply the plan's sampling/bounce/denoise budget on top of ``rr.configure_render``.

    Every key is optional: a plan without it keeps rr's value (12/4/4/12 bounces, adaptive
    sampling at Cycles' 0.01 default, caustics and light tree on), so older plans render as
    before. Returns the settings actually in force, for ``render.json``.
    """
    cycles = scene.cycles
    if "adaptive_threshold" in render_cfg:
        cycles.use_adaptive_sampling = True
        cycles.adaptive_threshold = float(render_cfg["adaptive_threshold"])
    if "adaptive_min_samples" in render_cfg:
        cycles.adaptive_min_samples = int(render_cfg["adaptive_min_samples"])
    bounces = render_cfg.get("bounces")
    if isinstance(bounces, dict):
        for key, attr in (
            ("max", "max_bounces"),
            ("diffuse", "diffuse_bounces"),
            ("glossy", "glossy_bounces"),
            ("transmission", "transmission_bounces"),
            ("transparent", "transparent_max_bounces"),
            ("volume", "volume_bounces"),
        ):
            if key in bounces:
                setattr(cycles, attr, int(bounces[key]))
    if "caustics" in render_cfg:
        cycles.caustics_reflective = bool(render_cfg["caustics"])
        cycles.caustics_refractive = bool(render_cfg["caustics"])
    if "light_tree" in render_cfg:
        cycles.use_light_tree = bool(render_cfg["light_tree"])
    if "denoise_prefilter" in render_cfg:
        cycles.denoising_prefilter = str(render_cfg["denoise_prefilter"])
    if "denoise_quality" in render_cfg and hasattr(cycles, "denoising_quality"):
        cycles.denoising_quality = str(render_cfg["denoise_quality"])
    return {
        "samples": cycles.samples,
        "adaptive_sampling": cycles.use_adaptive_sampling,
        "adaptive_threshold": round(float(cycles.adaptive_threshold), 5),
        "adaptive_min_samples": cycles.adaptive_min_samples,
        "denoise": cycles.use_denoising,
        "denoiser": cycles.denoiser,
        "denoise_prefilter": cycles.denoising_prefilter,
        "denoise_quality": getattr(cycles, "denoising_quality", None),
        "caustics": bool(cycles.caustics_reflective or cycles.caustics_refractive),
        "light_tree": cycles.use_light_tree,
        "persistent_data": scene.render.use_persistent_data,
    }


def setup_compositor(
    index_dir: Path, camera_response: bool, albedo_dir: Path | None = None
) -> dict[str, Any]:
    """Beauty through the lens chain to Composite; object index (and albedo) to an EXR per frame.

    ``albedo_dir`` adds the ``DiffCol`` pass -- the lighting-free base colour -- on a second file
    output node, muted by default so it costs nothing on the frames the gate does not sample
    (``set_albedo_output``). The pass itself is free: Cycles writes base colour out of the same
    path-trace, so only the EXR write and its read are new work.
    """
    scene = bpy.context.scene
    view_layer = bpy.context.view_layer
    view_layer.use_pass_object_index = True
    view_layer.pass_alpha_threshold = 0.5
    scene.use_nodes = True
    tree = scene.node_tree
    tree.nodes.clear()
    layers = tree.nodes.new("CompositorNodeRLayers")
    composite = tree.nodes.new("CompositorNodeComposite")
    beauty = layers.outputs["Image"]
    record: dict[str, Any] = {"camera_response": camera_response}
    if camera_response:
        beauty = rr.build_camera_response(tree, beauty)
        for node in tree.nodes:
            if node.bl_idname == "CompositorNodeBlur" and not node.use_relative:
                # rr's vignette blur is 220 px absolute, tuned at 1024 px: a 384 px preview
                # got a vignette so wide it darkened the frame centre by 12 %. Make it a fixed
                # fraction of the frame so every resolution shows the same look.
                node.use_relative = True
                node.aspect_correction = "NONE"
                node.factor_x = 100.0 * node.size_x / VIGNETTE_REFERENCE_PX
                node.factor_y = 100.0 * node.size_y / VIGNETTE_REFERENCE_PX
                record["vignette_blur_fraction"] = round(node.size_x / VIGNETTE_REFERENCE_PX, 4)
            if node.bl_idname == "CompositorNodeLensdist":
                # Geometric distortion would move the beauty off the undistorted ID pass and
                # the recorded camera; keep only the chromatic dispersion.
                for name in ("Distortion", "Distort"):
                    if name in node.inputs:
                        node.inputs[name].default_value = 0.0
                record["lens_distortion"] = 0.0
                record["dispersion"] = float(node.inputs["Dispersion"].default_value)
    tree.links.new(beauty, composite.inputs["Image"])
    output = tree.nodes.new("CompositorNodeOutputFile")
    output.base_path = str(index_dir)
    output.file_slots[0].path = "idx_"
    output.format.file_format = "OPEN_EXR"
    output.format.color_mode = "RGB"
    output.format.color_depth = "32"
    tree.links.new(layers.outputs["IndexOB"], output.inputs[0])
    record["albedo_aov"] = False
    if albedo_dir is not None:
        view_layer.use_pass_diffuse_color = True
        if "DiffCol" in layers.outputs:
            albedo = tree.nodes.new("CompositorNodeOutputFile")
            albedo.name = albedo.label = ALBEDO_NODE
            albedo.base_path = str(albedo_dir)
            albedo.file_slots[0].path = "alb_"
            albedo.format.file_format = "OPEN_EXR"
            albedo.format.color_mode = "RGB"
            albedo.format.color_depth = "16"  # half float: albedo is 0..1, 8 bytes/px saved
            albedo.mute = True
            tree.links.new(layers.outputs["DiffCol"], albedo.inputs[0])
            record["albedo_aov"] = True
        else:
            view_layer.use_pass_diffuse_color = False
            logger.warning("render layer has no DiffCol output; albedo AOV disabled")
    return record


def set_albedo_output(enabled: bool) -> None:
    """Un/mute the albedo file-output node (no-op when the AOV was never set up)."""
    tree = bpy.context.scene.node_tree
    node = None if tree is None else tree.nodes.get(ALBEDO_NODE)
    if node is not None:
        node.mute = not enabled


def read_albedo_exr(path: Path, width: int, height: int) -> np.ndarray:
    """Read a ``DiffCol`` EXR as an ``(H, W, 3)`` uint8 sRGB array, row 0 at the top.

    The pass is linear base colour in 0..1; it is stored sRGB-encoded so the gate reads it in
    the same encoding as the video (``gate_real.diffcol_frame`` does the same for loose EXRs).
    """
    image = bpy.data.images.load(str(path), check_existing=False)
    try:
        image.colorspace_settings.name = "Non-Color"
        w, h = image.size
        channels = image.channels
        if (w, h) != (width, height):
            raise RuntimeError(f"albedo pass is {w}x{h}, expected {width}x{height}")
        buffer = np.empty(w * h * channels, dtype=np.float32)
        image.pixels.foreach_get(buffer)
        lin = np.clip(buffer.reshape(h, w, channels)[::-1, :, :3], 0.0, 1.0)
        srgb = np.where(lin <= 0.0031308, 12.92 * lin, 1.055 * np.power(lin, 1.0 / 2.4) - 0.055)
        return np.clip(srgb * 255.0 + 0.5, 0, 255).astype(np.uint8)
    finally:
        bpy.data.images.remove(image)


def downsample_albedo(rgb: np.ndarray, factor: int = DIFFCOL_DOWNSAMPLE) -> np.ndarray:
    """Block-mean an ``(H, W, 3)`` uint8 image to ``(ceil(H/f), ceil(W/f), 3)`` uint8.

    Edge blocks are padded by edge replication so the grid matches ``idpass.npz``'s quarter
    cells exactly (``gate_render.block_downsample``), and a cell straddling two materials reads
    their mean -- the gate erodes the mask it reads on, so such cells rarely enter a hue.
    """
    if factor <= 1:
        return rgb
    h, w = rgb.shape[:2]
    hq, wq = -(-h // factor), -(-w // factor)
    pad = np.pad(rgb, ((0, hq * factor - h), (0, wq * factor - w), (0, 0)), mode="edge")
    blocks = pad.reshape(hq, factor, wq, factor, 3).astype(np.float32)
    return np.clip(blocks.mean(axis=(1, 3)) + 0.5, 0, 255).astype(np.uint8)


def read_index_exr(path: Path, width: int, height: int) -> np.ndarray:
    """Read an object-index EXR as an ``(H, W)`` int array, row 0 at the top."""
    image = bpy.data.images.load(str(path), check_existing=False)
    try:
        image.colorspace_settings.name = "Non-Color"
        w, h = image.size
        channels = image.channels
        if (w, h) != (width, height):
            raise RuntimeError(f"index pass is {w}x{h}, expected {width}x{height}")
        buffer = np.empty(w * h * channels, dtype=np.float32)
        image.pixels.foreach_get(buffer)
        values = buffer.reshape(h, w, channels)[::-1, :, 0]
        return np.rint(values).astype(np.int32)
    finally:
        bpy.data.images.remove(image)


def ffprobe_video(path: Path) -> dict[str, Any]:
    """Width, height, fps and exact decoded frame count of a video."""
    ffprobe = shutil.which("ffprobe") or "/usr/bin/ffprobe"
    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-count_frames",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,r_frame_rate,nb_read_frames,codec_name,pix_fmt",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    stream = json.loads(result.stdout)["streams"][0]
    num, den = (int(x) for x in stream["r_frame_rate"].split("/"))
    return {
        "width": int(stream["width"]),
        "height": int(stream["height"]),
        "fps": num / den if den else 0.0,
        "frames": int(stream["nb_read_frames"]),
        "codec": stream.get("codec_name"),
        "pix_fmt": stream.get("pix_fmt"),
    }


def gpu_name() -> str | None:
    """First GPU name from nvidia-smi, if present."""
    smi = shutil.which("nvidia-smi")
    if not smi:
        return None
    result = subprocess.run(
        [smi, "--query-gpu=name", "--format=csv,noheader"],
        capture_output=True,
        text=True,
        check=False,
    )
    names = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    return names[0] if names else None


def write_json(path: Path, payload: dict[str, Any]) -> None:
    """Atomic JSON write."""
    tmp = path.with_name(path.name + ".partial")
    tmp.write_text(json.dumps(payload, indent=2, default=_json_default) + "\n")
    os.replace(tmp, path)


def _json_default(value: Any) -> Any:
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, Path):
        return str(value)
    return str(value)


def render(args: argparse.Namespace) -> dict[str, Any]:
    """Render one plan; returns the render record."""
    started = time.time()
    timings: dict[str, Any] = {}
    plan_path = args.plan.resolve()
    plan = json.loads(plan_path.read_text())
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    render_json = out / "render.json"
    previous = {}
    if render_json.is_file():
        try:
            previous = json.loads(render_json.read_text())
        except ValueError:
            previous = {}
    refusal = eg.plan_refusal(plan)
    diagnostic_status = None
    if (
        refusal is not None
        and isinstance(plan, dict)
        and plan.get("status") in set(args.allow_plan_status)
        and plan.get("status") not in (None, "needs_plugin")
        and refusal.get("plan_schema") == eg.PLAN_SCHEMA
    ):
        diagnostic_status = plan["status"]
        logger.warning(
            "DIAGNOSTIC RENDER: plan status %r was allowed by --allow-plan-status; the answer "
            "is NOT vouched for",
            diagnostic_status,
        )
        refusal = None
    if refusal is not None:
        record = {
            "schema": SCHEMA,
            "status": "refused",
            "refusal": refusal,
            "family": plan.get("family") if isinstance(plan, dict) else None,
            "sample": plan.get("sample") if isinstance(plan, dict) else None,
            "domain_index": plan.get("domain_index") if isinstance(plan, dict) else None,
            "domain_key": plan.get("domain_key") if isinstance(plan, dict) else None,
            "plan": str(plan_path),
            "plan_sha256": eg.sha256_file(plan_path),
            "blender_version": bpy.app.version_string,
            "requested_device": args.device,
            "probe": bool(args.probe),
            "started_unix": started,
            "finished_unix": time.time(),
            "host": os.uname().nodename,
            "stale_outputs": sorted(
                path.name
                for path in out.iterdir()
                if path.name in ("video.mp4", "idpass.npz", "diffcol.npz")
                or path.name.startswith("probe_")
            ),
            "timings": {"total_s": round(time.time() - started, 3)},
        }
        write_json(render_json, record)
        logger.warning("refused %s: %s", plan_path, refusal["reason"])
        return record

    plan_sha = eg.sha256_file(plan_path)
    if previous and previous.get("plan_sha256") != plan_sha:
        previous = {}  # the plan changed since that render: never reuse it
    downscale = max(1, int(getattr(args, "downscale", 1) or 1))
    preview_size = max(0, int(getattr(args, "preview_size", 0) or 0))
    if not args.overwrite and not args.only_frames and downscale == 1 and not preview_size:
        if args.probe and previous.get("status") == "probe" and (out / "probe_last.png").is_file():
            logger.info("probe already complete in %s; skipping", out)
            return previous
        if (
            not args.probe
            and previous.get("status") == "complete"
            and (out / "video.mp4").is_file()
        ):
            logger.info("render already complete in %s; skipping", out)
            return previous

    state_path = Path(args.state or plan["state"])
    record: dict[str, Any] = {
        "schema": SCHEMA,
        "status": "running",
        "diagnostic_plan_status": diagnostic_status,
        "family": plan.get("family"),
        "sample": plan.get("sample"),
        "domain_index": plan.get("domain_index"),
        "domain_key": plan.get("domain_key"),
        "plan": str(plan_path),
        "plan_sha256": plan_sha,
        "state": str(state_path),
        "blender_version": bpy.app.version_string,
        "requested_device": args.device,
        "probe": bool(args.probe),
        "started_unix": started,
        "host": os.uname().nodename,
    }
    write_json(render_json, record)
    try:
        state = json.loads(state_path.read_text())
        record["state_sha256"] = eg.sha256_file(state_path)
        masks_path = state_path.with_name("masks.npz")
        masks = np.load(masks_path) if masks_path.is_file() else None
        if masks is None:
            logger.warning("no masks.npz beside %s; decals and gates lose exactness", state_path)
        output = plan["output"]
        for key in ("width", "height", "frames"):
            if int(output[key]) != int(state[key]):
                raise ValueError(f"plan output {key}={output[key]} != state {key}={state[key]}")
        width, height, frames, fps = (
            int(output["width"]),
            int(output["height"]),
            int(output["frames"]),
            float(output["fps"]),
        )
        record["output"] = {"width": width, "height": height, "fps": fps, "frames": frames}
        if preview_size:
            render_w = max(1, round(width * preview_size / max(width, height)))
            render_h = max(1, round(height * preview_size / max(width, height)))
            if abs(render_w * height - render_h * width) > max(width, height) // 2:
                raise ValueError(f"--preview-size {preview_size} distorts {width}x{height}")
        else:
            if width % downscale or height % downscale:
                raise ValueError(f"--downscale {downscale} does not divide {width}x{height}")
            render_w, render_h = width // downscale, height // downscale
        record["downscale"] = round(width / render_w, 6) if render_w != width else 1

        t = time.time()
        reset_scene()
        render_cfg = plan.get("render") or {}
        samples = int(args.samples or render_cfg.get("samples") or 32)
        enabled = rr.configure_render(
            SimpleNamespace(
                resolution=width,
                resolution_y=height,
                samples=samples,
                engine="cycles",
                device=args.device,
            )
        )
        scene = bpy.context.scene
        scene.cycles.use_denoising = bool(render_cfg.get("denoise", True))
        record["cycles"] = apply_render_budget(scene, render_cfg)
        if (render_w, render_h) != (width, height):
            scene.render.resolution_x = render_w
            scene.render.resolution_y = render_h
            scene.render.resolution_percentage = 100
        if args.threads > 0:
            scene.render.threads_mode = "FIXED"
            scene.render.threads = args.threads
        scene.render.fps = max(1, int(round(fps)))
        scene.render.fps_base = scene.render.fps / fps
        scene.frame_start, scene.frame_end = 1, frames
        record.update(
            samples=samples,
            enabled_devices=list(enabled),
            device=("gpu:" + ",".join(enabled)) if enabled else "cpu",
            gpu_name=gpu_name(),
            threads=scene.render.threads,
        )
        builder = SceneBuilder(plan, state, masks, args.assets_root)
        builder.downscale = width / render_w
        record["seed"] = builder.seed
        builder.build()
        realism = builder.apply_realism()
        index_dir = out / "_idx"
        frames_dir = out / "_frames"
        albedo_dir = out / "_alb"
        for directory in (index_dir, frames_dir, albedo_dir):
            shutil.rmtree(directory, ignore_errors=True)
            directory.mkdir(parents=True)
        realism["compositor"] = setup_compositor(
            index_dir, realism["camera_response"], albedo_dir if args.albedo else None
        )
        if render_cfg.get("auto_exposure", True):
            realism["auto_exposure"] = auto_exposure(scene, builder, frames_dir, index_dir)
            realism["mark_emission"] = compensate_mark_emission(
                float(realism["auto_exposure"].get("exposure_stops") or 0.0)
            )
        timings["build_s"] = round(time.time() - t, 3)

        record["camera"] = builder.camera.to_dict(builder.mapping)
        record["camera"]["blender_crosscheck_px"] = builder.record.get("camera_crosscheck_px")
        record["world_mapping"] = builder.mapping.to_dict()
        record["bindings"] = [r.to_dict() for r in builder.runtimes]
        record["binding_issues"] = builder.binding_issues
        ground_spec = plan.get("ground") or {}
        record["low_contrast_layers"] = eg.low_contrast_layers(
            ground_spec.get("expected_rgb") or ground_spec.get("base_rgb"),
            [
                (r.layer.id, r.archetype.name, r.spec.expected_rgb or r.spec.base_rgb)
                for r in builder.runtimes
            ],
        )
        if record["low_contrast_layers"]:
            logger.warning(
                "%d layer(s) nearly match the ground colour: %s",
                len(record["low_contrast_layers"]),
                [item["layer"] for item in record["low_contrast_layers"]],
            )
        record["build_notes"] = builder.ctx.notes
        record["surfaces"] = builder.record.get("surfaces")
        record["lights"] = builder.record.get("lights")
        record["dressing"] = builder.record.get("dressing")
        record["world_cue"] = builder.record.get("world_cue")
        record["outlines"] = builder.record.get("outlines", [])
        record["marks"] = builder.record.get("marks")
        if builder.env is not None:
            # real-v2 outputs (SPEC section 4): the registry record and objects[]; the v1 record
            # keeps its keys byte-for-byte.
            record["environment"] = builder.record.get("environment")
            record["objects"] = envs.object_records(plan, builder.runtimes)
        record["realism"] = realism
        record["white_balance"] = {
            "applied": rr.WHITE_BALANCE,
            "gains": list(rr.WHITE_BALANCE_GAINS.get(builder.key, ())),
        }
        record["bounces"] = {
            "max": scene.cycles.max_bounces,
            "diffuse": scene.cycles.diffuse_bounces,
            "glossy": scene.cycles.glossy_bounces,
            "transmission": scene.cycles.transmission_bounces,
            "transparent": scene.cycles.transparent_max_bounces,
            "volume": scene.cycles.volume_bounces,
        }

        if args.only_frames:
            to_render = sorted({int(x) for x in args.only_frames.split(",") if x.strip()})
        elif args.probe:
            to_render = sorted({0, frames // 2, frames - 1})
        else:
            to_render = list(range(frames))
        to_render = [f for f in to_render if 0 <= f < frames]
        passes = [r.spec.pass_index for r in builder.runtimes]
        n = len(to_render)
        hq, wq = -(-height // eg.ID_DOWNSAMPLE), -(-width // eg.ID_DOWNSAMPLE)
        # The albedo AOV is written on exactly the frames gate_render samples
        # (``evenly_spaced(n_frames, SAMPLE_FRAMES)`` over the clip's own frame numbers), so
        # the gate finds one for every frame it reads colour on.
        albedo_frames = sorted(_evenly_spaced(frames, DIFFCOL_SAMPLE_FRAMES)) if args.albedo else []
        albedo_frames = [f for f in albedo_frames if f in set(to_render)]
        albedo_rgb = np.zeros((len(albedo_frames), hq, wq, 3), dtype=np.uint8)
        albedo_at = {f: i for i, f in enumerate(albedo_frames)}
        count = np.zeros((n, len(passes)), dtype=np.int32)
        centroid = np.full((n, len(passes), 2), np.nan, dtype=np.float32)
        bbox = np.full((n, len(passes), 4), -1, dtype=np.int32)
        mask_q = np.zeros((n, len(passes), hq, -(-wq // 8)), dtype=np.uint8)
        frame_seconds = []
        phases: dict[str, list[float]] = {}

        def note_phase(key: str, value: float | None) -> None:
            if value is not None:
                phases.setdefault(key, []).append(float(value))

        t_render = time.time()
        for i, frame in enumerate(to_render):
            tf = time.time()
            builder.apply_frame(frame)
            t_blender = time.time()
            note_phase("apply_frame_s", t_blender - tf)
            if args.albedo:
                set_albedo_output(frame in albedo_at)
            scene.render.filepath = str(frames_dir / f"{frame:04d}.png")
            capture = render_output_capture()
            with capture:
                bpy.ops.render.render(write_still=True)
            t_index = time.time()
            note_phase("blender_render_s", t_index - t_blender)
            if isinstance(capture, BlenderStdoutCapture):
                for key, value in eg.render_stdout_phases(capture.text).items():
                    note_phase(key if key == "lines" else f"blender_{key}", value)
            exr = index_dir / f"idx_{frame + 1:04d}.exr"
            if not exr.is_file():
                raise RuntimeError(f"object-index pass not written for frame {frame}: {exr}")
            index = read_index_exr(exr, render_w, render_h)
            if (render_w, render_h) != (width, height):
                rows = np.arange(height) * render_h // height
                cols = np.arange(width) * render_w // width
                index = index[rows][:, cols]
            t_stats = time.time()
            note_phase("index_read_s", t_stats - t_index)
            stats = eg.idpass_frame_stats(index, passes)
            exr.unlink()
            count[i] = stats["count"]
            centroid[i] = stats["centroid"]
            bbox[i] = stats["bbox"]
            mask_q[i] = stats["mask_q"]
            note_phase("idpass_stats_s", time.time() - t_stats)
            if frame in albedo_at:
                t_alb = time.time()
                alb = albedo_dir / f"alb_{frame + 1:04d}.exr"
                if not alb.is_file():
                    raise RuntimeError(f"albedo pass not written for frame {frame}: {alb}")
                rgb_full = read_albedo_exr(alb, render_w, render_h)
                if (render_w, render_h) != (width, height):
                    rgb_full = rgb_full[np.arange(height) * render_h // height][
                        :, np.arange(width) * render_w // width
                    ]
                albedo_rgb[albedo_at[frame]] = downsample_albedo(rgb_full)
                alb.unlink()
                note_phase("albedo_read_s", time.time() - t_alb)
            frame_seconds.append(time.time() - tf)
            logger.info("frame %d/%d (%d) in %.2fs", i + 1, n, frame, frame_seconds[-1])
        timings["render_s"] = round(time.time() - t_render, 3)
        timings["frame_s_mean"] = round(float(np.mean(frame_seconds)), 3) if frame_seconds else None
        timings["frame_s_max"] = round(float(np.max(frame_seconds)), 3) if frame_seconds else None
        # Per-frame means: engine-side wall phases plus Blender's own split of the render call
        # (sync / path trace incl. denoise / composite / save) parsed from its status lines.
        timings["frame_phases_mean"] = {
            key: round(float(np.mean(values)), 4) for key, values in sorted(phases.items())
        }
        timings["nonrigid_rebuilds_skipped"] = sum(r.rebuilds_skipped for r in builder.runtimes)

        np.savez_compressed(
            out / "idpass.npz",
            schema=np.array(IDPASS_SCHEMA),
            frames=np.asarray(to_render, dtype=np.int32),
            pass_index=np.asarray(passes, dtype=np.int32),
            layer=np.asarray([r.layer.id for r in builder.runtimes]),
            count=count,
            centroid=centroid,
            bbox=bbox,
            mask_q=mask_q,
            mask_q_shape=np.asarray([hq, wq], dtype=np.int32),
            downsample=np.asarray(eg.ID_DOWNSAMPLE, dtype=np.int32),
            width=np.asarray(width, dtype=np.int32),
            height=np.asarray(height, dtype=np.int32),
        )
        if albedo_frames:
            np.savez_compressed(
                out / "diffcol.npz",
                schema=np.array(DIFFCOL_SCHEMA),
                frames=np.asarray(albedo_frames, dtype=np.int32),
                rgb=albedo_rgb,
                downsample=np.asarray(DIFFCOL_DOWNSAMPLE, dtype=np.int32),
                width=np.asarray(width, dtype=np.int32),
                height=np.asarray(height, dtype=np.int32),
            )
            record["diffcol"] = {
                "path": "diffcol.npz",
                "schema": DIFFCOL_SCHEMA,
                "pass": "DiffCol (Cycles diffuse colour: albedo, no lighting)",
                "frames": albedo_frames,
                "downsample": DIFFCOL_DOWNSAMPLE,
                "encoding": "sRGB uint8, block mean over each downsample cell",
                "bytes": (out / "diffcol.npz").stat().st_size,
            }
        elif args.albedo:
            record["diffcol"] = None
        if builder.env is not None:
            record["geometry"] = builder.write_geometry(out / "geometry.npz", to_render)
        rendered = [frames_dir / f"{f:04d}.png" for f in to_render]
        probe_frames = {
            "first": to_render[0],
            "mid": to_render[len(to_render) // 2],
            "last": to_render[-1],
        }
        if not args.only_frames and not args.probe:
            probe_frames = {"first": 0, "mid": frames // 2, "last": frames - 1}
        for label, frame in probe_frames.items():
            shutil.copy2(frames_dir / f"{frame:04d}.png", out / f"probe_{label}.png")
        record["probe_frames"] = probe_frames

        status = "partial" if args.only_frames else ("probe" if args.probe else "complete")
        if (render_w, render_h) != (width, height) and status != "partial":
            status = "preview"
        video_w, video_h = render_w, render_h
        if status == "complete" or (status == "preview" and not args.probe):
            t = time.time()
            rr.FPS = fps
            video = out / "video.mp4"
            rr.encode_video(frames_dir, video)
            info = ffprobe_video(video)
            timings["encode_s"] = round(time.time() - t, 3)
            ok = (
                info["width"] == video_w
                and info["height"] == video_h
                and info["frames"] == frames
                and abs(info["fps"] - fps) < 1e-3
            )
            record["video"] = {"path": "video.mp4", **info, "verified": ok}
            if not ok:
                raise RuntimeError(f"encoded video does not match native format: {info}")
        record["frames_rendered"] = len(rendered)
        shutil.rmtree(frames_dir, ignore_errors=True)
        shutil.rmtree(index_dir, ignore_errors=True)
        shutil.rmtree(albedo_dir, ignore_errors=True)
        timings["total_s"] = round(time.time() - started, 3)
        record["timings"] = timings
        record["idpass"] = {
            "path": "idpass.npz",
            "schema": IDPASS_SCHEMA,
            "pass_to_layer": {str(r.spec.pass_index): r.layer.id for r in builder.runtimes},
            "centroid_convention": "opencv_index [x, y]",
            "mask_q": "block-majority at 1/4 resolution, np.packbits(axis=-1)",
        }
        record["status"] = status
        record["finished_unix"] = time.time()
        write_json(render_json, record)
        return record
    except Exception as exc:
        record["status"] = "failed"
        record["error"] = f"{type(exc).__name__}: {exc}"
        record["traceback"] = traceback.format_exc()
        record["timings"] = {**timings, "total_s": round(time.time() - started, 3)}
        write_json(render_json, record)
        raise


def main() -> None:
    """Entry point under Blender."""
    logging.basicConfig(
        level=logging.INFO,
        stream=sys.stdout,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    args = parse_args()
    record = render(args)
    logger.info(
        "status=%s total=%ss", record.get("status"), (record.get("timings") or {}).get("total_s")
    )


if __name__ == "__main__":
    main()
