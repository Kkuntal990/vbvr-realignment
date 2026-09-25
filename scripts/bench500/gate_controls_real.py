#!/usr/bin/env python3
"""real-v2 rows of ``gate_controls.py`` (SPEC §4.4): the v2 synthetic unit and its corruptions.

The v2 synthetic unit re-stages ``gate_controls``' scene through the v2 plan path: the red
mover is a tall ``proc:hockey_puck`` (D16 body test), the blue target a ``model:syn_crate``
(a box with a dark trim rim: object pass = the whole body, material pass = the colourable
face only), the engine files a real render writes for them -- ``geometry.npz`` (footprint /
OBB / cast shadow from the plan's sun), ``matpass.npz``, ``render.json.models[]`` -- plus the
object descriptors the gates read, with ``measured`` declared by ``measure_model.py`` on the
clean render's own passes (one instrument). Every corruption below injects exactly one defect
so the control matrix can show which gate catches it and which must stay silent.
"""

from __future__ import annotations

import hashlib
import json
import math
import shutil
import sys
from pathlib import Path
from typing import Any, Iterable, Sequence

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gate_controls as gc  # noqa: E402
import gate_real as real  # noqa: E402
import gate_render as gr  # noqa: E402
import measure_model as mm  # noqa: E402

MODEL_ASSET = "syn_crate"
MODEL_BLEND_REL = f"models/synthetic/{MODEL_ASSET}/{MODEL_ASSET}.blend"
MODEL_BLEND_BYTES = b"BLENDER-synthetic syn_crate: one object, Z-up, origin at base centre\n"
PROC_KEY = "hockey_puck"
SUN_ELEVATION_DEG = 40.0
SUN_AZIMUTH_DEG = 30.0
SHADOW_DARKEN = 0.35
TRIM_PX = 2
SHRINK_AREA = 0.6
OFFSET_FRAC = 0.05
OCCLUDER_FRAC = 0.6
OCCLUDER_FRAMES_FRAC = 0.10
SHADOW_ROW_DARKEN = 0.30
HUE_SHIFT_CV = 20  # +40 deg in OpenCV's 0..180 hue units
# v3 rows (GATE-ADAPTATION §6). ``PROC_ROWS`` target the tall ``proc:`` solid, because that is
# what the natural-2500 catalogue is made of and what the v3 relief had to reach.
PROC_ROWS = ("specular_blowout", "moulding_body", "moulding_overclaimed", "detached_part")
SPECULAR_COVER = 0.6  # share of the body a broad highlight sheet covers in the BEAUTY frame
SPECULAR_LEVEL = 252  # every covered pixel's second-largest channel reaches this: hue is gone
WARM_KEY_GAIN = (0.80, 0.98, 1.18)  # BGR: a 3200 K key on a daylight-balanced render
MOULD_EXTENT = 1.30  # the moulded body's area as a share of its footprint (band [0.80, 1.25]
# for a ratio-1.00 claim, so an OVERCLAIMED descriptor fails extent; an honest 1.30 passes)
MOULD_MIN_CELLS = 12  # a target thinner than this at quarter resolution carries no moulding
DETACHED_FRAC = 0.12  # share of the target's ID cells moved into a disconnected blob
DETACHED_OFFSET_CELLS = 8


def model_sha256() -> str:
    """sha256 of the fake baked model file (descriptor = render.json = file)."""
    return hashlib.sha256(MODEL_BLEND_BYTES).hexdigest()


def sun_direction() -> np.ndarray:
    """Light travel direction (from the sun toward the ground) of the synthetic sun."""
    e, a = math.radians(SUN_ELEVATION_DEG), math.radians(SUN_AZIMUTH_DEG)
    return -np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])


def shadow_offset_px(height_world: float, k: float) -> tuple[float, float]:
    """State-pixel offset of a point at ``height_world`` cast onto the plane by the sun."""
    d = sun_direction()
    t = -height_world / d[2]
    return float(t * d[0] / k), float(-t * d[1] / k)


def shadow_polygon(base: np.ndarray, height_world: float, k: float) -> np.ndarray:
    """Convex hull (state px) of a base polygon and its top cast onto the plane."""
    dx, dy = shadow_offset_px(height_world, k)
    pts = np.concatenate([base, base + np.array([dx, dy])], axis=0).astype(np.float32)
    return cv2.convexHull(pts).reshape(-1, 2).astype(np.float64)


def v2_bindings(spec: gc.SyntheticSpec) -> list[dict[str, Any]]:
    """The v2 plan bindings (SPEC §7 keys) of the synthetic scene."""
    k = gr.WORLD_SIDE / max(spec.width, spec.height)
    sc = gc.synthetic_scene(spec)
    puck_fp = 2.0 * sc["red"]["radius"] * k
    crate_fp = 2.0 * sc["blue"]["half"] * k
    return [
        {
            "layer": "s0",
            "element": "e_structure",
            "archetype": "wall_strip",
            "kind": "structure",
            "object": None,
            "pbr": None,
            "base_rgb": [30, 30, 30],
            "expected_rgb": [30, 30, 30],
            "colour_rule": "free",
            "height_world": 0.2,
            "footprint_world": 3.0 * k,
            "pass_index": 1,
            "answer_bearing": False,
        },
        {
            "layer": "t0",
            "element": "e_mover_red",
            "archetype": f"proc:{PROC_KEY}",
            "kind": "solid",
            "object": PROC_KEY,
            "pbr": None,
            "base_rgb": [210, 40, 40],
            "expected_rgb": [210, 40, 40],
            "colour_rule": "keep_hue",
            "height_world": 0.3,
            "footprint_world": round(puck_fp, 4),
            "pass_index": 2,
            "answer_bearing": True,
        },
        {
            "layer": "t1",
            "element": "e_target_blue",
            "archetype": f"model:{MODEL_ASSET}",
            "kind": "solid",
            "object": MODEL_ASSET,
            "pbr": None,
            "base_rgb": [40, 70, 200],
            "expected_rgb": [40, 70, 200],
            "colour_rule": "keep_hue",
            "height_world": 0.4,
            "footprint_world": round(crate_fp, 4),
            "pass_index": 3,
            "answer_bearing": True,
        },
    ]


def v2_plan_extras(spec: gc.SyntheticSpec) -> dict[str, Any]:
    """Top-level v2 plan keys (SPEC §7) and the sun the shadows are cast by."""
    k = gr.WORLD_SIDE / max(spec.width, spec.height)
    sc = gc.synthetic_scene(spec)
    return {
        "environment": "syn_bench",
        "surface_class": "P",
        "surface_fallback": None,
        "scale": {
            "metres_per_px": round(0.12 / (2.0 * sc["blue"]["half"]), 6),
            "frame_m": round(0.12 / (2.0 * sc["blue"]["half"]) * max(spec.width, spec.height), 3),
            "anchor_element": "e_target_blue",
        },
        "world": {
            "hdri": None,
            "hdri_strength": 1.0,
            "sun": {
                "enabled": True,
                "elevation_deg": SUN_ELEVATION_DEG,
                "azimuth_deg": SUN_AZIMUTH_DEG,
                "energy": 3.0,
                "direction": [round(float(v), 6) for v in sun_direction()],
            },
            "back_light": False,
        },
        "world_side_k": k,
    }


# --------------------------------------------------------------------------------------------
# descriptors
# --------------------------------------------------------------------------------------------


def descriptor_crate(measured: dict[str, Any] | None) -> dict[str, Any]:
    """The ``model:`` descriptor of the synthetic crate (SPEC §2.1)."""
    return {
        "schema": real.OBJECT_SCHEMA,
        "key": MODEL_ASSET,
        "name": "synthetic crate",
        "kind": "solid",
        "build": {
            "kind": "model",
            "asset_id": MODEL_ASSET,
            "blend": MODEL_BLEND_REL,
            "accepts": ["rect", "square"],
            "long_axis": "x",
            "tintable": True,
            "pick_by_colour": False,
        },
        "footprint": {
            "top_down": {"class": "rect", "iou": 0.95, "aspect": [1.0, 1.0]},
            "oblique_low": {"class": "rect", "iou": 0.9, "aspect": [1.0, 1.1]},
            "side": None,
        },
        "size_m": {
            "axis": "width",
            "nominal": 0.12,
            "min": 0.1,
            "max": 0.14,
            "variability": "fixed",
        },
        "height_ratio": 1.0,
        "colour": {
            "colourable": True,
            "region": "body",
            "visible_fraction": {"top_down": 0.7, "oblique_low": 0.65, "side": 0.6},
            "finish": "matte",
            "highlight_fraction": 0.02,
            "metallic": 0.0,
            "hues": "any",
            "white_ok": True,
            "black_ok": True,
            "pastel_ok": True,
            "contrast_carrier": "none",
        },
        "heading": "none",
        "symmetry": 4,
        "dynamics": {
            "translate": True,
            "rotate": "visible",
            "scale": False,
            "recolour": False,
            "appear": "edge_only",
            "vanish": "edge_or_pocket",
            "overlap": "forbid",
            "stack": True,
        },
        "roles_ok": ["mover", "static", "appearing"],
        "envs": ["syn_bench"],
        "frame_m": [0.3, 3.0],
        "measured": measured,
        "provenance": {
            "source": "synthetic",
            "source_id": MODEL_ASSET,
            "licence": "CC0-1.0",
            "url": None,
            "author": "gate_controls_real.py",
            "attribution": "",
            "sha256": model_sha256(),
            "fetched": None,
            "generated": False,
            "modified": "",
        },
        "notes": "synthetic control asset: a box with a dark trim rim",
    }


def descriptor_puck() -> dict[str, Any]:
    """The ``proc:`` descriptor of the synthetic puck (footprint IoU = expected silhouette)."""
    return {
        "schema": real.OBJECT_SCHEMA,
        "key": PROC_KEY,
        "name": "hockey puck",
        "kind": "solid",
        "build": {
            "kind": "param",
            "archetype": "stone_puck",
            "recipe": "lathe puck",
            "features": [],
        },
        "footprint": {
            "top_down": {"class": "disc", "iou": 0.98, "aspect": [1.0, 1.0]},
            "oblique_low": {"class": "disc", "iou": 0.95, "aspect": [1.0, 1.05]},
            "side": {"class": "rect", "iou": 0.9, "aspect": [3.0, 1.0]},
        },
        "size_m": {
            "axis": "diameter",
            "nominal": 0.076,
            "min": 0.07,
            "max": 0.08,
            "variability": "fixed",
        },
        "height_ratio": 0.33,
        "colour": {"colourable": True, "region": "whole", "finish": "matte", "hues": "any"},
        "heading": "none",
        "symmetry": 0,
        "dynamics": {"translate": True, "rotate": "invisible", "scale": False, "recolour": False},
        "roles_ok": ["mover", "static"],
        "envs": ["syn_bench"],
        "frame_m": [0.3, 3.0],
        "measured": {
            "gate_version": gr.GATE_VERSION,
            "tool": mm.MEASURE_TOOL,
            "view_class": {},
            "anchor": "centroid",
        },
        "provenance": {"source": "param", "licence": None, "generated": False, "sha256": None},
        "notes": "",
    }


def write_descriptors(root: Path, measured: dict[str, Any]) -> tuple[Path, Path]:
    """Write the fixture's descriptors and fake asset file.

    Returns:
        ``(objects_dir, assets_root)``.
    """
    objects = root / "objects"
    objects.mkdir(parents=True, exist_ok=True)
    (objects / f"{MODEL_ASSET}.json").write_text(json.dumps(descriptor_crate(measured), indent=1))
    (objects / f"{PROC_KEY}.json").write_text(json.dumps(descriptor_puck(), indent=1))
    assets = root / "assets"
    blend = assets / MODEL_BLEND_REL
    blend.parent.mkdir(parents=True, exist_ok=True)
    blend.write_bytes(MODEL_BLEND_BYTES)
    return objects, assets


def declare_from_render(render_dir: Path, pass_index: int = 3) -> dict[str, Any]:
    """Declare the crate's ``measured`` block from a clean render's own passes (one instrument)."""
    idp = gr.load_idpass(render_dir / "idpass.npz")
    mat = gr.load_idpass(render_dir / "matpass.npz")
    geom = real.load_geometry(render_dir / "geometry.npz")
    view0 = mm.measure_passes(idp, mat, geom, pass_index)
    col, gcol = idp.column(pass_index), geom.column(pass_index)
    f0 = next(f for f in range(idp.frames) if idp.count[f, col] > 0)
    fp = real.raster_quarter(geom.footprint_poly(f0, gcol), geom.width, geom.height, idp.hq, idp.wq)
    return mm.measured_block(
        {"0": view0},
        albedo=[35.0, 30.0, -65.0],
        roughness_min=0.5,
        top_fill_value=mm.top_fill(idp.mask(f0, col), fp),
        anchor="base",
        faces=12,
        bbox_m=[0.12, 0.12, 0.12],
    )


# --------------------------------------------------------------------------------------------
# the v2 synthetic render
# --------------------------------------------------------------------------------------------


def render_synthetic_v2(spec: gc.SyntheticSpec, plan: dict[str, Any], out_dir: Path) -> None:
    """Draw the v2 unit: video, ``idpass.npz``, ``matpass.npz``, ``geometry.npz``, ``render.json``.

    The puck is drawn as in v1 (top face at ``height_world``, the v1 object channel with the
    h/2 homography); the crate is a box -- the convex hull of its base and top projections --
    filled blue with a dark ``TRIM_PX`` rim (object pass = whole body, material pass = the blue
    face only). Shadows are cast by the plan's sun inside each solid's ``shadow_poly``, which
    is also what ``geometry.npz`` records, so the shadow exclusion the gates apply is exact.
    """
    w, h, t = spec.width, spec.height, spec.frames
    k = gr.WORLD_SIDE / max(w, h)
    centre, rows, focal = gc.synthetic_camera(spec)
    cx0, cy0 = w / 2.0 - 0.5, h / 2.0 - 0.5
    sc = gc.synthetic_scene(spec)
    heights = {b["layer"]: float(b["height_world"]) for b in plan["bindings"]}
    passes = {b["layer"]: int(b["pass_index"]) for b in plan["bindings"]}

    def to_world(points: np.ndarray, z: float) -> np.ndarray:
        a = (points[:, 0] + 0.5 - w / 2.0) * k
        b = (h / 2.0 - points[:, 1] - 0.5) * k
        if spec.view == "side":
            return np.stack([a, np.full_like(a, -z), b], axis=1)
        return np.stack([a, b, np.full_like(a, z)], axis=1)

    def to_pixels(points: np.ndarray, z: float) -> np.ndarray:
        cam = (to_world(points, z) - centre) @ rows.T
        return np.stack(
            [cx0 + focal * cam[:, 0] / cam[:, 2], cy0 + focal * cam[:, 1] / cam[:, 2]], axis=1
        )

    def depth(points: np.ndarray) -> float:
        return float(np.linalg.norm(to_world(points, 0.0).mean(axis=0) - centre))

    rng = np.random.default_rng(int(plan["seed"]))
    coarse = cv2.resize(
        rng.normal(0, 1, (h // 8, w // 8)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC
    )
    fine = rng.normal(0, 1, (h, w)).astype(np.float32)
    texture = 9.0 * coarse + 4.0 * cv2.GaussianBlur(fine, (0, 0), 0.8)
    ground = np.clip(
        np.array(plan["ground"]["base_rgb"][::-1], np.float32)[None, None] + texture[..., None],
        0,
        255,
    )
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    vignette = 1.0 - 0.10 * (((xx - cx0) / w) ** 2 + ((yy - cy0) / h) ** 2)
    ground *= vignette[..., None]
    s_mask = gc._structure_mask(sc, (h, w), lambda p: to_pixels(p, heights["s0"]))
    geometry = real.empty_geometry([passes["t0"], passes["t1"]], t, h, w)
    labels: list[np.ndarray] = []
    materials: list[np.ndarray] = []
    frames: list[np.ndarray] = []
    # The albedo AOV the v3 colour mark reads: every material's base colour with no shadow, no
    # shading gradient, no specular and no vignette. The fixture knows them exactly.
    albedo: list[np.ndarray] = []
    ground_albedo = np.array(plan["ground"]["base_rgb"][::-1], np.float32)[None, None]
    bpoly_state = gc._square(*sc["blue"]["centre"], sc["blue"]["half"])
    for f in range(t):
        img = ground.copy()
        alb = np.broadcast_to(ground_albedo, (h, w, 3)).copy()
        lab = np.zeros((h, w), dtype=np.int32)
        mat = np.zeros((h, w), dtype=np.int32)
        rcx, rcy = sc["red"]["centres"][f]
        r_state = gc._disc(rcx, rcy, sc["red"]["radius"], 64)
        r_poly = to_pixels(r_state, heights["t0"])
        r_mask = gc._fill((h, w), [r_poly])
        blue_on = f >= sc["blue"]["birth"]
        # geometry: footprint on the plane, OBB corners at base and top, cast shadow, depth
        solids = [("t0", r_state, heights["t0"], 0)]
        if blue_on:
            solids.append(("t1", bpoly_state, heights["t1"], 1))
        shadow = np.zeros((h, w), dtype=np.float32)
        for lid, state_poly, height, col in solids:
            x0, y0 = state_poly.min(axis=0)
            x1, y1 = state_poly.max(axis=0)
            corners = np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]])
            geometry.footprint[f][col] = to_pixels(state_poly, 0.0)
            geometry.obb_base[f, col] = to_pixels(corners, 0.0)
            geometry.obb_top[f, col] = to_pixels(corners, height)
            sh = to_pixels(shadow_polygon(state_poly, height, k), 0.0)
            geometry.shadow[f][col] = sh
            geometry.anchor_depth[f, col] = depth(state_poly)
            shadow[gc._fill((h, w), [sh])] = 1.0
        shadow = cv2.GaussianBlur(shadow, (0, 0), 1.5)
        img *= (1.0 - SHADOW_DARKEN * shadow)[..., None]
        for i, (lid, _pid, spec_m) in enumerate(gc._mark_layers(sc)):
            outer, inner = gc._mark_rings(sc, i)
            ring = gc._fill((h, w), [to_pixels(outer, 0.0)]) & ~gc._fill(
                (h, w), [to_pixels(inner, 0.0)]
            )
            img[ring] = np.array(spec_m["rgb"][::-1], np.float32)
            alb[ring] = np.array(spec_m["rgb"][::-1], np.float32)
            lab[ring] = passes[lid]
            mat[ring] = passes[lid]
        img[s_mask] = np.array([30, 32, 34], np.float32) + 0.3 * texture[s_mask][:, None]
        alb[s_mask] = np.array([30, 32, 34], np.float32)
        lab[s_mask] = passes["s0"]
        if blue_on:
            base_px = to_pixels(bpoly_state, 0.0)
            top_px = to_pixels(bpoly_state, heights["t1"])
            hull = cv2.convexHull(
                np.concatenate([base_px, top_px], axis=0).astype(np.float32)
            ).reshape(-1, 2)
            body = gc._fill((h, w), [hull])
            face = cv2.erode(body.astype(np.uint8), gr._kernel(TRIM_PX)).astype(bool)
            shade = 1.0 + 0.03 * ((xx - hull[:, 0].mean()) / 20.0)
            col = np.array(sc["blue"]["rgb"][::-1], np.float32)
            img[body] = np.array([30, 30, 34], np.float32)
            img[face] = col[None] * shade[face][:, None]
            alb[body] = np.array([30, 30, 34], np.float32)
            alb[face] = col[None]
            lab[body] = passes["t1"]
            mat[face] = passes["t1"]
        pc = r_poly.mean(axis=0)
        rad = np.abs(r_poly - pc).max()
        d = (-(xx - pc[0]) - (yy - pc[1])) / (rad * math.sqrt(2.0))
        shade = 1.0 + 0.12 * d
        col = np.array(sc["red"]["rgb"][::-1], np.float32)
        img[r_mask] = col[None] * shade[r_mask][:, None]
        alb[r_mask] = col[None]
        spec_mask = ((xx - (pc[0] - 0.4 * rad)) ** 2 + (yy - (pc[1] - 0.4 * rad)) ** 2) <= 2.2**2
        img[spec_mask & r_mask] = (235, 240, 245)
        lab[r_mask] = passes["t0"]
        mat[r_mask] = passes["t0"]
        img = cv2.GaussianBlur(np.clip(img, 0, 255), (0, 0), 0.6)
        frames.append(np.clip(img + 0.5, 0, 255).astype(np.uint8))
        albedo.append(np.clip(alb[..., ::-1] + 0.5, 0, 255).astype(np.uint8))
        labels.append(lab)
        materials.append(mat)
    out_dir.mkdir(parents=True, exist_ok=True)
    gc.write_video(out_dir / "video.mp4", frames, spec.fps, w, h)
    gc.save_idpass(out_dir / "idpass.npz", gc.idpass_from_labels(labels, sorted(passes.values())))
    gc.save_idpass(
        out_dir / "matpass.npz", gc.idpass_from_labels(materials, [passes["t0"], passes["t1"]])
    )
    real.save_geometry(out_dir / "geometry.npz", geometry)
    gc.save_diffcol(out_dir / "diffcol.npz", list(range(t)), np.stack(albedo))
    render = {
        "schema": "bench500-render/v1",
        "status": "complete",
        "plan_sha256": None,
        "seed": plan["seed"],
        "blender_version": "synthetic",
        "device": "cpu",
        "gpu_name": None,
        "camera": gc.camera_record(spec, centre, rows, focal),
        "ray_compensated": spec.ray_compensated,
        "world_mapping": {
            "world_side": gr.WORLD_SIDE,
            "plane": "xz" if spec.view == "side" else "xy",
        },
        "dressing": {"count": int(plan["dressing"]["count"])},
        "timings": {"total_s": 1.5 + plan["domain_index"]},
        "models": [
            {
                "layer": "t1",
                "pass_index": passes["t1"],
                "asset_id": MODEL_ASSET,
                "sha256": model_sha256(),
                "licence": "CC0-1.0",
                "attribution": "",
                "anchor_mode": "base",
                "view_class": 0,
                "colourable_materials": ["body"],
                "trim_materials": ["rim"],
            }
        ],
        "objects": [{"layer": "t0", "pass_index": passes["t0"], "proc": PROC_KEY, "features": []}],
        "diffcol": {"path": "diffcol.npz", "schema": "bench500-diffcol/v1", "downsample": 1},
    }
    (out_dir / "render.json").write_text(json.dumps(render, indent=2))


# --------------------------------------------------------------------------------------------
# corruptions
# --------------------------------------------------------------------------------------------


def model_target(plan: dict[str, Any]) -> int:
    """Pass index of the plan's first ``model:`` binding.

    Raises:
        ValueError: When the plan binds no model.
    """
    for b in gc._answer_bindings(plan):
        if real.archetype_build(b.get("archetype"))[0] == "model":
            return int(b["pass_index"])
    raise ValueError("plan has no model: binding")


def tall_proc_target(plan: dict[str, Any]) -> int:
    """Pass index of the plan's first tall ``proc:`` solid (the D16 body test).

    Raises:
        ValueError: When the plan binds none.
    """
    for b in gc._answer_bindings(plan):
        if real.archetype_build(b.get("archetype"))[0] == "proc" and real.body_test_applies(
            b, float(b.get("footprint_world") or 0.0)
        ):
            return int(b["pass_index"])
    raise ValueError("plan has no tall proc: solid")


def _restat(idp: gr.IdPass, mq: np.ndarray, col: int) -> None:
    """Recompute count/centroid/bbox of one column from its (edited) quarter masks."""
    for f in range(idp.frames):
        ys, xs = np.nonzero(mq[f, col])
        if len(xs) == 0:
            idp.count[f, col] = 0
            idp.centroid[f, col] = np.nan
            idp.bbox[f, col] = -1
            continue
        idp.count[f, col] = len(xs) * gr.QUARTER * gr.QUARTER
        idp.centroid[f, col] = [gr.quarter_to_full(xs.mean()), gr.quarter_to_full(ys.mean())]
        idp.bbox[f, col] = [
            xs.min() * gr.QUARTER,
            ys.min() * gr.QUARTER,
            (xs.max() + 1) * gr.QUARTER - 1,
            (ys.max() + 1) * gr.QUARTER - 1,
        ]


def _full(mask_q: np.ndarray, h: int, w: int, grow: int = 0) -> np.ndarray:
    m = gr.upsample_quarter(mask_q, h, w).astype(np.uint8)
    return cv2.dilate(m, gr._kernel(grow)).astype(bool) if grow else m.astype(bool)


def _all_objects(idp: gr.IdPass, f: int, h: int, w: int, grow: int = 2) -> np.ndarray:
    return _full(idp.union(f), h, w, grow) if f < idp.frames else np.zeros((h, w), bool)


def _shift_q(mq: np.ndarray, col: int, cells: int) -> None:
    moved = np.zeros_like(mq[:, col])
    if cells > 0:
        moved[..., cells:] = mq[:, col, :, : mq.shape[-1] - cells]
    mq[:, col] = moved


def _hue_shift(frame: np.ndarray, sel: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    hue = hsv[..., 0].astype(np.int32)
    hsv[..., 0] = np.where(sel, (hue + HUE_SHIFT_CV) % 180, hue).astype(np.uint8)
    return cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)


def _mould_body(
    idp: gr.IdPass,
    geom: Any,
    mq: np.ndarray,
    mmq: np.ndarray | None,
    col: int,
    mcol: int | None,
    gcol: int | None,
    present: Sequence[int],
    h: int,
    w: int,
) -> dict[str, Any]:
    """Give the target a MOULDING: a body that is inset from its footprint and juts out of it.

    This is the object ``BUILDER-BRIEF.md:63`` used to forbid -- "a handle, spout or overhang
    that leaves the footprint will fail both the smoke test and the silhouette gate ... model it
    within the footprint or choose another object" -- i.e. the constraint that makes a scene less
    recognisable. v3 changes the constraint instead (GATE-ADAPTATION §2.5.3), so the fixture has
    to be able to draw one.

    The body is the eroded footprint united with a handle attached to its right; the footprint
    polygon in ``geometry.npz`` is UNTOUCHED (it is the answer), and the OBB is widened to the
    moulded body's own box, which is what an engine that BUILT this body would write. Placement
    read 2 therefore cancels the handle on both sides, exactly as §2.3 claims.

    Returns:
        ``{"silhouette_iou", "extent", "cover", "overhang_frac", "handle_cells"}`` -- measured,
        so ``moulding_body`` can declare what it drew and ``moulding_overclaimed`` can overclaim
        it.
    """
    ious, extents, covers, overhangs = [], [], [], []
    handle_cells = 0
    added: dict[int, np.ndarray] = {}
    for f in present:
        base = mq[f, col].copy()
        area = int(base.sum())
        if area < MOULD_MIN_CELLS:
            continue
        ys, xs = np.nonzero(base)
        y0, y1 = int(ys.min()), int(ys.max())
        x0, x1 = int(xs.min()), int(xs.max())
        want = max(1, int(round((MOULD_EXTENT - 1.0) * area)))
        # The moulding is SYMMETRIC -- a flange on both sides -- so the body's centroid does not
        # move. That keeps the row a test of SHAPE (silhouette, extent, overhang) and not an
        # accidental displacement test, which placement already owns.
        new_mask = base
        for width_cells in range(1, mq.shape[3]):
            handle = np.zeros_like(base)
            handle[y0 : y1 + 1, max(0, x0 - width_cells) : x0 + 1] = True
            handle[y0 : y1 + 1, x1 : min(mq.shape[3], x1 + width_cells + 1)] = True
            cand = base | handle
            if int(cand.sum()) - area >= want or width_cells >= mq.shape[3] - 1:
                new_mask = cand
                handle_cells = int(cand.sum()) - area
                break
        added[f] = new_mask & ~base
        mq[f, col] = new_mask
        if mmq is not None and mcol is not None:
            mmq[f, mcol] = new_mask
        inter = float((new_mask & base).sum())
        union = float((new_mask | base).sum())
        ious.append(inter / union if union else 0.0)
        extents.append(float(new_mask.sum()) / area)
        covers.append(inter / area)
        overhangs.append(1.0 - inter / max(float(new_mask.sum()), 1.0))
        if geom is not None and gcol is not None:
            nys, nxs = np.nonzero(new_mask)
            bx0 = float(nxs.min()) * gr.QUARTER
            bx1 = float(nxs.max() + 1) * gr.QUARTER
            by0 = float(nys.min()) * gr.QUARTER
            by1 = float(nys.max() + 1) * gr.QUARTER
            box = np.array([[bx0, by0], [bx1, by0], [bx1, by1], [bx0, by1]], dtype=np.float32)
            if np.isfinite(geom.obb_base[f, gcol]).all():
                geom.obb_base[f, gcol] = box
            if np.isfinite(geom.obb_top[f, gcol]).all():
                geom.obb_top[f, gcol] = box
    if not ious:
        raise ValueError("moulding row needs a target whose quarter mask resolves a body")
    return {
        "added_cells": added,
        "silhouette_iou": round(float(np.median(ious)), 4),
        "extent": round(float(np.median(extents)), 4),
        "cover": round(float(np.median(covers)), 4),
        "overhang_frac": round(float(np.median(overhangs)), 4),
        "handle_cells": handle_cells,
        "frames": len(ious),
    }


def _cells(points: np.ndarray, shape: tuple[int, int]) -> np.ndarray:
    """Boolean quarter-cell mask of an ``(N, 2)`` array of ``(row, col)`` cells."""
    m = np.zeros(shape, dtype=bool)
    if len(points):
        m[tuple(points.T)] = True
    return m


def _body_rgb(plan: dict[str, Any], pass_index: int) -> np.ndarray:
    """BGR base colour of the binding with this pass index."""
    for b in plan.get("bindings") or []:
        if int(b.get("pass_index") or 0) == int(pass_index):
            return np.array((b.get("expected_rgb") or b["base_rgb"])[::-1], np.uint8)
    return np.array((200, 200, 200), np.uint8)


def _paint_cells(
    dst: Path,
    src: Path,
    add: dict[int, np.ndarray],
    colour: np.ndarray,
    fps: float,
    h: int,
    w: int,
    frames_iter: Iterable[np.ndarray],
    remove: dict[int, np.ndarray] | None = None,
) -> None:
    """Paint (and un-paint) body pixels in the video AND the albedo, so both stay consistent.

    A row that reshapes the ID pass without repainting the render makes the body's new cells
    read as ground, which the visibility report then correctly calls invisible -- a fixture
    artefact, not the defect under test.
    """

    def gen() -> Iterable[np.ndarray]:
        for f, frame in enumerate(frames_iter):
            sel, cut = add.get(f), (remove or {}).get(f)
            if sel is None and cut is None:
                yield frame
                continue
            frame = frame.copy()
            if cut is not None and cut.any():
                frame[cut] = cv2.inpaint(frame, cut.astype(np.uint8), 5, cv2.INPAINT_TELEA)[cut]
            if sel is not None and sel.any():
                frame[sel] = colour
            yield frame

    gc.write_video(dst / "video.mp4", gen(), fps, w, h)
    dc = gc.load_diffcol(dst / "diffcol.npz") or gc.load_diffcol(src / "diffcol.npz")
    if dc is None:
        return
    dframes, drgb = dc
    out = drgb.copy()
    for i, f in enumerate(dframes.tolist()):
        cut = (remove or {}).get(int(f))
        sel = add.get(int(f))
        if cut is not None and cut.any():
            out[i][cut] = out[i][~cut].reshape(-1, 3).mean(axis=0).astype(np.uint8)
        if sel is not None and sel.any():
            out[i][sel] = colour[::-1]
    gc.save_diffcol(dst / "diffcol.npz", dframes, out)


def _mould_descriptors(dst: Path, plan: dict[str, Any], info: dict[str, Any], honest: bool) -> Path:
    """Write the moulded body's descriptor beside the corrupted render.

    ``honest`` declares exactly what ``_mould_body`` drew, so every v3 bar is the object's own
    claim and the row must pass. Otherwise the descriptor overclaims -- footprint IoU 0.95,
    ratio 1.00, no overhang -- and the row must fail, because a declared bar that cannot be
    wrong is not a measurement.
    """
    view = str((plan.get("camera") or {}).get("mode") or plan.get("view") or "top_down")
    desc = descriptor_puck()
    fp = dict(desc["footprint"].get(view) or {"class": "disc", "aspect": [1.0, 1.0]})
    if honest:
        fp["iou"] = float(info["silhouette_iou"])
        fp["overhang_frac"] = float(info["overhang_frac"])
        measured = {"cover": float(info["cover"]), "ratio": float(info["extent"])}
    else:
        fp["iou"] = 0.95
        fp["overhang_frac"] = 0.0
        measured = {"cover": 1.0, "ratio": 1.0}
    desc["footprint"][view] = fp
    desc["measured"] = {
        "gate_version": gr.GATE_VERSION_V2,
        "tool": mm.MEASURE_TOOL,
        "view_class": {"0": {**measured, "colourable": 1.0}},
        "anchor": "centroid",
    }
    objects = dst / "objects"
    objects.mkdir(parents=True, exist_ok=True)
    (objects / f"{PROC_KEY}.json").write_text(json.dumps(desc, indent=1))
    (objects / f"{MODEL_ASSET}.json").write_text(
        json.dumps(
            descriptor_crate(declare_from_render(dst.parent.parent / "renders" / "clean"))
            if (dst.parent.parent / "renders" / "clean" / "idpass.npz").exists()
            else descriptor_crate(None),
            indent=1,
        )
    )
    return objects


def corrupt_v2(
    src: Path, dst: Path, kind: str, plan: dict[str, Any], target: int | None = None
) -> dict[str, Any]:
    """Copy a v2 render dir with exactly one of the real-v2 defects (SPEC §4.4 rows).

    Args:
        src: Clean render dir (with ``matpass.npz`` and ``geometry.npz``).
        dst: Output render dir (replaced).
        kind: One of the v2 control names.
        plan: The render's plan.
        target: Pass index to corrupt (default: the model binding; the tall proc solid for
            ``shadow_ring``).

    Returns:
        Description of the corruption.

    Raises:
        ValueError: When the plan has no binding the row needs.
    """
    if target is None:
        target = (
            tall_proc_target(plan) if kind in ("shadow_ring",) + PROC_ROWS else model_target(plan)
        )
    idp = gr.load_idpass(src / "idpass.npz")
    mat = gr.load_idpass(src / "matpass.npz") if (src / "matpass.npz").exists() else None
    geom = real.load_geometry(src / "geometry.npz") if (src / "geometry.npz").exists() else None
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    render = json.loads((src / "render.json").read_text())
    col = idp.column(target)
    if col is None:
        raise ValueError(f"pass {target} not in idpass")
    mcol = mat.column(target) if mat is not None else None
    gcol = geom.column(target) if geom is not None else None
    h, w = idp.height, idp.width
    fps = gr.video_fps(src / "video.mp4")
    info: dict[str, Any] = {"kind": kind, "target_pass": target}
    present = [int(f) for f in np.nonzero(idp.count[:, col] > 0)[0]]
    mq = gc._unpacked(idp)
    mmq = gc._unpacked(mat) if mat is not None else None
    frames_iter: Iterable[np.ndarray] = gr.iter_video(src / "video.mp4")
    video_written = False

    def body_full(f: int) -> np.ndarray:
        # The colourable body at full resolution (material pass), else the object mask.
        if mmq is not None and mcol is not None:
            return _full(mmq[f, mcol] & mq[f, col], h, w)
        return _full(mq[f, col], h, w)

    if kind == "model_missing":
        info["frames"] = len(present)

        def gen() -> Iterable[np.ndarray]:
            for f, frame in enumerate(frames_iter):
                if f in present:
                    frame = cv2.inpaint(
                        frame, _full(mq[f, col], h, w, 2).astype(np.uint8), 5, cv2.INPAINT_TELEA
                    )
                yield frame

        gc.write_video(dst / "video.mp4", gen(), fps, w, h)
        video_written = True
        mq[:, col] = False
        if mmq is not None and mcol is not None:
            mmq[:, mcol] = False
    elif kind == "model_shrunk":
        s = math.sqrt(SHRINK_AREA)
        info["scale"] = round(s, 4)
        affine: dict[int, np.ndarray] = {}
        for f in present:
            cx, cy = (float(v) for v in idp.centroid[f, col])
            affine[f] = np.float32([[s, 0, (1 - s) * cx], [0, s, (1 - s) * cy]])

        def gen() -> Iterable[np.ndarray]:
            for f, frame in enumerate(frames_iter):
                if f in affine:
                    m = _full(mq[f, col], h, w).astype(np.float32)
                    obj = frame.copy()
                    frame = cv2.inpaint(
                        frame, _full(mq[f, col], h, w, 2).astype(np.uint8), 5, cv2.INPAINT_TELEA
                    )
                    warped = cv2.warpAffine(obj, affine[f], (w, h), flags=cv2.INTER_LINEAR)
                    mw = cv2.warpAffine(m, affine[f], (w, h), flags=cv2.INTER_LINEAR) >= 0.5
                    frame[mw] = warped[mw]
                yield frame

        gc.write_video(dst / "video.mp4", gen(), fps, w, h)
        video_written = True
        for f, a in affine.items():
            m = _full(mq[f, col], h, w).astype(np.float32)
            mq[f, col] = gr.block_downsample(cv2.warpAffine(m, a, (w, h)) >= 0.5) >= 0.5
            if mmq is not None and mcol is not None:
                mm_full = _full(mmq[f, mcol], h, w).astype(np.float32)
                mmq[f, mcol] = gr.block_downsample(cv2.warpAffine(mm_full, a, (w, h)) >= 0.5) >= 0.5
    elif kind == "model_offset":
        dx = int(gr.QUARTER * round(OFFSET_FRAC * w / gr.QUARTER))
        info["dx_px"] = dx

        def gen() -> Iterable[np.ndarray]:
            for f, frame in enumerate(frames_iter):
                if f in present:
                    m = _full(mq[f, col], h, w, 2)
                    obj = frame.copy()
                    frame = cv2.inpaint(frame, m.astype(np.uint8), 5, cv2.INPAINT_TELEA)
                    shifted = np.zeros_like(m)
                    shifted[:, dx:] = m[:, : w - dx]
                    r, c = np.nonzero(shifted)
                    frame[r, c] = obj[r, c - dx]
                yield frame

        gc.write_video(dst / "video.mp4", gen(), fps, w, h)
        video_written = True
        _shift_q(mq, col, dx // gr.QUARTER)
        if mmq is not None and mcol is not None:
            _shift_q(mmq, mcol, dx // gr.QUARTER)
    elif kind == "footprint_offset":
        if geom is None or gcol is None:
            raise ValueError("footprint_offset needs geometry.npz with the target pass")
        dx = OFFSET_FRAC * w
        info["dx_px"] = round(dx, 2)
        for f in range(geom.frames):
            for polys in (geom.footprint, geom.shadow):
                if polys[f][gcol] is not None:
                    polys[f][gcol] = polys[f][gcol] + np.array([dx, 0.0])
            geom.obb_base[f, gcol, :, 0] += dx
            geom.obb_top[f, gcol, :, 0] += dx
    elif kind in ("body_recoloured", "trim_recoloured"):
        info["hue_shift_deg"] = 2 * HUE_SHIFT_CV

        def gen() -> Iterable[np.ndarray]:
            for f, frame in enumerate(frames_iter):
                if f in present:
                    body = body_full(f)
                    sel = (
                        body if kind == "body_recoloured" else (_full(mq[f, col], h, w, 1) & ~body)
                    )
                    frame = _hue_shift(frame, sel)
                yield frame

        gc.write_video(dst / "video.mp4", gen(), fps, w, h)
        video_written = True
    elif kind == "invisible_body":

        def gen() -> Iterable[np.ndarray]:
            for f, frame in enumerate(frames_iter):
                if f in present:
                    ground = frame[~_all_objects(idp, f, h, w, 3)]
                    colour = (
                        np.median(ground.reshape(-1, 3), axis=0) if len(ground) else np.zeros(3)
                    )
                    frame = frame.copy()
                    frame[body_full(f)] = np.clip(colour + 0.5, 0, 255).astype(np.uint8)
                yield frame

        gc.write_video(dst / "video.mp4", gen(), fps, w, h)
        video_written = True
    elif kind in ("shadow_only", "shadow_ring"):
        if geom is None or gcol is None:
            raise ValueError(f"{kind} needs geometry.npz with the target pass")
        info["darken"] = SHADOW_ROW_DARKEN

        def gen() -> Iterable[np.ndarray]:
            for f, frame in enumerate(frames_iter):
                poly = geom.shadow_poly(f, gcol)
                if poly is not None:
                    sel = real.raster_full(poly, w, h) & ~_all_objects(idp, f, h, w, 1)
                    frame = frame.copy()
                    frame[sel] = np.clip(
                        frame[sel].astype(np.float32) * (1.0 - SHADOW_ROW_DARKEN), 0, 255
                    ).astype(np.uint8)
                yield frame

        gc.write_video(dst / "video.mp4", gen(), fps, w, h)
        video_written = True
    elif kind == "unplanned_occluder":
        if geom is None or gcol is None:
            raise ValueError("unplanned_occluder needs geometry.npz with the target pass")
        others = [b for b in plan["bindings"] if b.get("pass_index") and b["pass_index"] != target]
        occ_b = next((b for b in others if b.get("answer_bearing")), others[0] if others else None)
        if occ_b is None:
            raise ValueError("no other binding to paint as the occluder")
        occ_pid = int(occ_b["pass_index"])
        occ_col = idp.column(occ_pid)
        if occ_col is None:
            raise ValueError(f"occluder pass {occ_pid} not in idpass")
        n = max(1, math.ceil(OCCLUDER_FRAMES_FRAC * len(present)))
        picks = [present[i] for i in gr.evenly_spaced(len(present), n + 2)[1:-1]][:n] or present[:1]
        info.update(frames=picks, occluder_pass=occ_pid, covered_fraction=OCCLUDER_FRAC)
        colour = np.array((occ_b.get("expected_rgb") or occ_b["base_rgb"])[::-1], np.uint8)
        regions: dict[int, np.ndarray] = {}
        for f in picks:
            fp = real.raster_full(geom.footprint_poly(f, gcol), w, h)
            ys, xs = np.nonzero(fp)
            if len(xs) == 0:
                continue
            cut = xs.min() + OCCLUDER_FRAC * (xs.max() + 1 - xs.min())
            region = fp.copy()
            region[:, int(round(cut)) :] = False
            regions[f] = region

        def gen() -> Iterable[np.ndarray]:
            for f, frame in enumerate(frames_iter):
                if f in regions:
                    frame = frame.copy()
                    frame[regions[f]] = colour
                yield frame

        gc.write_video(dst / "video.mp4", gen(), fps, w, h)
        video_written = True
        for f, region in regions.items():
            rq = gr.block_downsample(region) >= 0.5
            mq[f, occ_col] |= rq
            mq[f, col] &= ~rq
            if mmq is not None and mcol is not None:
                mmq[f, mcol] &= ~rq
        _restat(idp, mq, occ_col)
    elif kind == "specular_blowout":
        # The brief's first request. A broad specular sheet over the body in the BEAUTY frame,
        # every covered pixel's second-largest channel driven to SPECULAR_LEVEL so the v1/v2
        # ``DIFFUSE_CLIP_LEVEL`` filter discards it -- and the albedo untouched, so under v3 the
        # colour mark reads the material and is unmoved. Under v2 this row FAILs colour with
        # ``value: null``, "no diffuse-colour pixels", which is the signature 55 of the 273
        # measured colour failures in the shipped corpus carry. That FAIL is the before-picture.
        info.update(cover=SPECULAR_COVER, level=SPECULAR_LEVEL)
        sheets: dict[int, np.ndarray] = {}
        for f in present:
            body = body_full(f)
            ys, xs = np.nonzero(body)
            if len(xs) == 0:
                continue
            cut = ys.min() + SPECULAR_COVER * (ys.max() + 1 - ys.min())
            sheet = body.copy()
            sheet[int(round(cut)) :, :] = False
            sheets[f] = sheet if sheet.any() else body

        def gen() -> Iterable[np.ndarray]:
            for f, frame in enumerate(frames_iter):
                sheet = sheets.get(f)
                if sheet is not None:
                    frame = frame.copy()
                    px = frame[sheet].astype(np.int32)
                    # Lift every channel to at least SPECULAR_LEVEL - 3 and the two brightest to
                    # SPECULAR_LEVEL: the hue survives in ordering but not in chroma.
                    px = np.maximum(px, SPECULAR_LEVEL - 3)
                    order = np.argsort(px, axis=1)
                    rows = np.arange(len(px))
                    px[rows, order[:, 2]] = 255
                    px[rows, order[:, 1]] = SPECULAR_LEVEL
                    frame[sheet] = px.astype(np.uint8)
                yield frame

        gc.write_video(dst / "video.mp4", gen(), fps, w, h)
        video_written = True
    elif kind == "warm_key":
        # The pair's other half: a 3200 K key moves the BEAUTY frame and nothing else. Under the
        # owner's rule that is not a defect, so the row must fail nothing and the record must
        # carry a non-zero ``video_value - value`` with ``attribution: lighting``.
        info["gain_bgr"] = list(WARM_KEY_GAIN)
        gain = np.array(WARM_KEY_GAIN, np.float32)

        def gen() -> Iterable[np.ndarray]:
            for _f, frame in enumerate(frames_iter):
                yield np.clip(frame.astype(np.float32) * gain[None, None], 0, 255).astype(np.uint8)

        gc.write_video(dst / "video.mp4", gen(), fps, w, h)
        video_written = True
    elif kind == "albedo_recoloured":
        # +40 degrees of hue on the ALBEDO only. With ``specular_blowout`` this pair proves the
        # read MOVED rather than merely loosened: one fails colour and the other must not.
        dc = gc.load_diffcol(dst / "diffcol.npz") or gc.load_diffcol(src / "diffcol.npz")
        if dc is None:
            raise ValueError("albedo_recoloured needs diffcol.npz (the albedo AOV)")
        dframes, drgb = dc
        out = drgb.copy()
        for i, f in enumerate(dframes.tolist()):
            if int(f) not in present:
                continue
            m = body_full(int(f))
            hsv = cv2.cvtColor(out[i][..., ::-1], cv2.COLOR_RGB2HSV)
            hue = hsv[..., 0].astype(np.int32)
            hsv[..., 0] = np.where(m, (hue + HUE_SHIFT_CV) % 180, hue).astype(np.uint8)
            out[i] = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)
        gc.save_diffcol(dst / "diffcol.npz", dframes, out)
        info["hue_shift_deg"] = 40
    elif kind == "detached_part":
        # A part that lost its ``pass_index``, a detached lid, a floating label: the ID region of
        # one gated pass becomes two. presence, placement and embodiment all absorb it today
        # (the area and the centroid are preserved on purpose), so only ``identity`` can see it.
        info.update(fraction=DETACHED_FRAC, offset_cells=DETACHED_OFFSET_CELLS)
        moved = 0
        detached: dict[int, np.ndarray] = {}
        gone: dict[int, np.ndarray] = {}
        for f in present:
            cells = np.argwhere(mq[f, col])
            if len(cells) < 20:
                continue
            n = max(1, int(round(DETACHED_FRAC * len(cells))))
            pick = cells[np.argsort(cells[:, 1])[-n:]]  # the rightmost cells, kept contiguous
            mq[f, col][tuple(pick.T)] = False
            tgt = pick + np.array([0, DETACHED_OFFSET_CELLS])
            tgt = tgt[(tgt[:, 1] >= 0) & (tgt[:, 1] < mq.shape[3])]
            mq[f, col][tuple(tgt.T)] = True
            blob = np.zeros_like(mq[f, col])
            blob[tuple(tgt.T)] = True
            detached[f] = _full(blob, h, w)
            gone[f] = _full(np.zeros_like(blob) | _cells(pick, blob.shape), h, w)
            moved += len(tgt)
        info["cells_moved"] = moved
        _paint_cells(dst, src, detached, _body_rgb(plan, target), fps, h, w, frames_iter, gone)
        video_written = True
    elif kind in ("moulding_body", "moulding_overclaimed"):
        mould = _mould_body(idp, geom, mq, mmq, col, mcol, gcol, present, h, w)
        painted = {f: _full(cells, h, w) for f, cells in mould.pop("added_cells").items()}
        info.update(**mould)
        _paint_cells(dst, src, painted, _body_rgb(plan, target), fps, h, w, frames_iter)
        video_written = True
        info["objects_dir"] = str(
            _mould_descriptors(dst, plan, info, honest=kind == "moulding_body")
        )
    elif kind == "licence_stripped":
        for entry in render.get("models") or []:
            entry.pop("licence", None)
        info["models"] = len(render.get("models") or [])
    else:
        raise ValueError(f"unknown v2 control {kind}")

    if not video_written:
        shutil.copy2(src / "video.mp4", dst / "video.mp4")
    _restat(idp, mq, col)
    gc._save_unpacked(dst / "idpass.npz", idp, mq)
    if mat is not None and mmq is not None:
        if mcol is not None:
            _restat(mat, mmq, mcol)
        gc._save_unpacked(dst / "matpass.npz", mat, mmq)
    if geom is not None:
        real.save_geometry(dst / "geometry.npz", geom)
    (dst / "render.json").write_text(json.dumps({**render, "control": info}, indent=2))
    return info
