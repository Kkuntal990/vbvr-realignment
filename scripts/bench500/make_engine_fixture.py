#!/usr/bin/env python3
"""Synthetic state + plans for exercising ``blender_engine.py`` before real states exist.

``build`` writes one ``bench500-state/v1`` sample -- a black 5x5 grid (static, with segments), a
dark-blue text label (static), a red disc sliding across the grid (rigid track), a blue liquid
region whose surface rises (non-rigid track) and a green bar that rotates (rigid track with an
angle) -- plus five ``bench500-plan/v1`` plans that between them bind every archetype in the
vocabulary, in both views and with one tilted camera. ``check`` compares a render's
``idpass.npz`` with the state: per bound layer and rendered frame, the ID-pass centroid against
the centroid of the layer's VISIBLE state pixels (its mask minus later-painted layers) pushed
through the render's state-to-pixel homography, plus quarter-resolution IoU.

Examples:
    .venv/bin/python scripts/bench500/make_engine_fixture.py build \\
        --out outputs/bench500-blender/fixtures/engine --size 256 --frames 3

    .venv/bin/python scripts/bench500/make_engine_fixture.py check \\
        --render outputs/bench500-blender/fixtures/engine/renders/FIX-ENGINE/00000/0
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import engine_geometry as eg  # noqa: E402

logger = logging.getLogger(__name__)

FAMILY = "FIX-ENGINE"
SAMPLE = "00000"
BACKGROUND = (255, 255, 255)
GRID_RGB = (20, 20, 20)
TEXT_RGB = (30, 40, 130)
DISC_RGB = (220, 40, 40)
LIQUID_RGB = (40, 90, 220)
BAR_RGB = (40, 170, 70)

# Five plans that together bind all 20 archetypes (layer order: s0 grid, s1 text, t0 disc,
# t1 liquid, t2 bar).
PLAN_TABLE: list[dict[str, Any]] = [
    {
        "key": "fix_top_groove_ball",
        "view": "top_down",
        "tilt": 0.0,
        "hdri": "art_studio_2k.hdr",
        "ground": {
            "pbr": "Wood048",
            "base_rgb": [180, 150, 110],
            "roughness": 0.5,
            "uv_scale": 6.0,
        },
        "archetypes": ["groove", "decal_print", "ball", "liquid_fill", "block"],
        "pbr": [None, "Paper001", None, None, "Wood062"],
        # A compiled-plan style tint (linear multiplier over the colour map) on the block.
        "tints": [None, None, None, None, [0.35, 1.25, 0.45]],
    },
    {
        "key": "fix_side_rail_coin",
        "view": "side",
        "tilt": 0.0,
        "hdri": "empty_warehouse_01_2k.hdr",
        "ground": {
            "pbr": "Concrete034",
            "base_rgb": [160, 160, 160],
            "roughness": 0.7,
            "uv_scale": 4.0,
        },
        "archetypes": ["rod_rail", "decal_print", "coin_token", "liquid_fill", "tile"],
        "pbr": ["Metal032", None, None, None, None],
    },
    {
        "key": "fix_top_tilt_walls",
        "view": "top_down",
        "tilt": 10.0,
        "azimuth": 12.0,
        "hdri": "farmland_overcast_2k.hdr",
        "ground": {
            "pbr": "PavingStones037",
            "base_rgb": [150, 145, 135],
            "roughness": 0.8,
            "uv_scale": 3.0,
        },
        "archetypes": ["wall_strip", "decal_paint", "stone_puck", "glass_block", "prism"],
        "pbr": ["Bricks031", None, "Marble012", None, None],
    },
    {
        "key": "fix_top_hedge_lamp",
        "view": "top_down",
        "tilt": 0.0,
        "hdri": "citrus_orchard_2k.hdr",
        "ground": {
            "pbr": "Gravel022",
            "base_rgb": [140, 130, 115],
            "roughness": 0.9,
            "uv_scale": 5.0,
        },
        "archetypes": ["foliage", "extruded_slab", "peg", "decal_paint", "emissive_light"],
        "pbr": ["Grass004", None, "Wood048", None, None],
        "colour_rules": [None, None, None, None, "keep_exact"],
    },
    {
        "key": "fix_side_rope_beam",
        "view": "side",
        "tilt": 6.0,
        "hdri": "school_hall_2k.hdr",
        "ground": {
            "pbr": "Planks012",
            "base_rgb": [170, 140, 100],
            "roughness": 0.6,
            "uv_scale": 4.0,
        },
        "archetypes": ["rope_line", "decal_print", "ring_hoop", "extruded_slab", "beam"],
        "pbr": ["Fabric034", None, "Metal007", "Wood048", None],
    },
]


# --------------------------------------------------------------------------------------------
# State
# --------------------------------------------------------------------------------------------


def contours(mask: np.ndarray) -> tuple[list[list[list[float]]], list[list[list[float]]]]:
    """Simplified outer rings and holes (OpenCV index coordinates)."""
    found, hierarchy = cv2.findContours(
        mask.astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE
    )
    outers, holes = [], []
    if hierarchy is None:
        return outers, holes
    for contour, info in zip(found, hierarchy[0]):
        approx = cv2.approxPolyDP(contour, 0.75, True).reshape(-1, 2)
        if len(approx) < 3:
            continue
        ring = approx.astype(float).tolist()
        (holes if info[3] >= 0 else outers).append(ring)
    return outers, holes


def bbox_of(mask: np.ndarray) -> list[int]:
    """Inclusive bbox."""
    bb = eg.mask_bbox(mask)
    return list(bb) if bb else [0, 0, 0, 0]


def build_state(
    width: int, height: int, frames: int, fps: float
) -> tuple[dict, dict, list[np.ndarray]]:
    """Draw the synthetic sample and describe it as a state."""
    side = min(width, height)
    margin = int(round(0.06 * side))
    x_lo, y_lo = (width - side) // 2 + margin, (height - side) // 2 + margin
    span = side - 2 * margin
    cell = span / 5.0
    thick = max(2, int(round(side / 128)))

    grid = np.zeros((height, width), dtype=bool)
    segments = []
    for i in range(6):
        x = int(round(x_lo + i * cell))
        y = int(round(y_lo + i * cell))
        x0 = min(max(x - thick // 2, 0), width - thick)
        y0 = min(max(y - thick // 2, 0), height - thick)
        grid[y_lo : y_lo + int(round(span)) + thick // 2, x0 : x0 + thick] = True
        grid[y0 : y0 + thick, x_lo : x_lo + int(round(span)) + thick // 2] = True
        xc = x0 + (thick - 1) / 2.0
        yc = y0 + (thick - 1) / 2.0
        segments.append([xc, float(y_lo), xc, float(y_lo + round(span) + thick // 2 - 1)])
        segments.append([float(x_lo), yc, float(x_lo + round(span) + thick // 2 - 1), yc])

    text = np.zeros((height, width), dtype=np.uint8)
    scale = cell / 40.0
    stroke = max(1, int(round(cell / 22)))
    (tw, th), _ = cv2.getTextSize("A7", cv2.FONT_HERSHEY_SIMPLEX, scale, stroke)
    org = (int(x_lo + cell / 2 - tw / 2), int(y_lo + cell / 2 + th / 2))
    cv2.putText(text, "A7", org, cv2.FONT_HERSHEY_SIMPLEX, scale, 255, stroke, cv2.LINE_8)
    text = text > 0

    disc_r = 0.3 * cell
    bar_w, bar_h = 0.8 * cell, 0.28 * cell
    liquid_x0 = int(round(x_lo + thick + 2))
    liquid_x1 = int(round(x_lo + 2 * cell - thick - 2))
    liquid_bottom = int(round(y_lo + 5 * cell - thick - 2))

    track_masks: dict[str, np.ndarray] = {
        k: np.zeros((frames, height, width), dtype=bool) for k in ("t0", "t1", "t2")
    }
    track_frames: dict[str, list[dict[str, Any]]] = {k: [] for k in ("t0", "t1", "t2")}
    previews = []
    for f in range(frames):
        t = f / max(1, frames - 1)
        disc = np.zeros((height, width), dtype=np.uint8)
        cx = x_lo + cell * (0.5 + 4 * t)
        cy = y_lo + cell * 2.5
        cv2.circle(
            disc,
            (int(round(cx * 16)), int(round(cy * 16))),
            int(round(disc_r * 16)),
            255,
            -1,
            cv2.LINE_8,
            4,
        )
        liquid = np.zeros((height, width), dtype=np.uint8)
        top = int(round(liquid_bottom - cell * (0.3 + 0.55 * t)))
        liquid[top : liquid_bottom + 1, liquid_x0 : liquid_x1 + 1] = 255
        bar = np.zeros((height, width), dtype=np.uint8)
        angle = 40.0 * t  # counter-clockwise as seen in the image
        box = cv2.boxPoints(((x_lo + cell * 3.5, y_lo + cell * 1.5), (bar_w, bar_h), -angle))
        cv2.fillPoly(bar, [np.round(box).astype(np.int32)], 255)
        for key, mask, rgb, ang in (
            ("t0", disc > 0, DISC_RGB, 0.0),
            ("t1", liquid > 0, LIQUID_RGB, 0.0),
            ("t2", bar > 0, BAR_RGB, angle),
        ):
            track_masks[key][f] = mask
            mcx, mcy, count = eg.mask_moments(mask)
            outers, _ = contours(mask)
            ring = max(outers, key=lambda r: abs(eg.ring_signed_area(r))) if outers else []
            track_frames[key].append(
                {
                    "f": f,
                    "cx": round(mcx, 4),
                    "cy": round(mcy, 4),
                    "angle": round(ang, 4),
                    "area": count,
                    "bbox": bbox_of(mask),
                    "rgb": list(rgb),
                    "polygon": ring,
                }
            )
        canvas = np.full((height, width, 3), BACKGROUND, dtype=np.uint8)
        for mask, rgb in (
            (grid, GRID_RGB),
            (text, TEXT_RGB),
            (track_masks["t0"][f], DISC_RGB),
            (track_masks["t1"][f], LIQUID_RGB),
            (track_masks["t2"][f], BAR_RGB),
        ):
            canvas[mask] = rgb
        previews.append(canvas)

    grid_outers, grid_holes = contours(grid)
    text_outers, text_holes = contours(text)
    state = {
        "schema": "bench500-state/v1",
        "family": FAMILY,
        "sample": SAMPLE,
        "split": "fixture",
        "source": "synthetic (make_engine_fixture.py)",
        "source_sha256": None,
        "width": width,
        "height": height,
        "fps": fps,
        "frames": frames,
        "background": {"rgb": list(BACKGROUND), "kind": "uniform"},
        "palette": [],
        "static_layers": [
            {
                "id": "s0",
                "rgb": list(GRID_RGB),
                "shape_class": "grid",
                "polygons": grid_outers,
                "holes": grid_holes,
                "bbox": bbox_of(grid),
                "area": int(grid.sum()),
                "thickness_px": float(thick),
                "segments": segments,
                "mask_key": "s0",
            },
            {
                "id": "s1",
                "rgb": list(TEXT_RGB),
                "shape_class": "text",
                "polygons": text_outers,
                "holes": text_holes,
                "bbox": bbox_of(text),
                "area": int(text.sum()),
                "mask_key": "s1",
            },
        ],
        "tracks": [
            {
                "id": "t0",
                "rgb": list(DISC_RGB),
                "shape_class": "disc",
                "rigid": True,
                "birth": 0,
                "death": frames - 1,
                "frames": track_frames["t0"],
                "mask_key": "t0",
            },
            {
                "id": "t1",
                "rgb": list(LIQUID_RGB),
                "shape_class": "region",
                "rigid": False,
                "birth": 0,
                "death": frames - 1,
                "frames": track_frames["t1"],
                "mask_key": "t1",
            },
            {
                "id": "t2",
                "rgb": list(BAR_RGB),
                "shape_class": "rect",
                "rigid": True,
                "birth": 0,
                "death": frames - 1,
                "frames": track_frames["t2"],
                "mask_key": "t2",
            },
        ],
        "events": [],
        "roundtrip": {
            "mean_iou": 1.0,
            "min_iou": 1.0,
            "worst_frame": 0,
            "pass": True,
            "note": "synthetic",
        },
    }
    masks = {
        "s0": eg.pack_mask(grid[None]),
        "s1": eg.pack_mask(text[None]),
        **{key: eg.pack_mask(value) for key, value in track_masks.items()},
    }
    return state, masks, previews


def build_plans(state: dict[str, Any], state_path: Path) -> list[dict[str, Any]]:
    """Five plans covering every archetype."""
    layers = [(s["id"], s["rgb"]) for s in state["static_layers"]] + [
        (t["id"], t["rgb"]) for t in state["tracks"]
    ]
    heights = {
        "wall_strip": 0.35,
        "foliage": 0.45,
        "rod_rail": 0.12,
        "block": 0.35,
        "peg": 0.6,
        "liquid_fill": 0.12,
    }
    plans = []
    for index, row in enumerate(PLAN_TABLE):
        bindings = []
        for pass_index, ((layer, rgb), archetype, pbr) in enumerate(
            zip(layers, row["archetypes"], row["pbr"]), 1
        ):
            rules = row.get("colour_rules") or [None] * len(layers)
            tint = (row.get("tints") or [None] * len(layers))[pass_index - 1]
            extra = {"tint_linear": tint} if tint is not None else {}
            bindings.append(
                {
                    **extra,
                    "layer": layer,
                    "element": f"e_{layer}",
                    "archetype": archetype,
                    "pbr": pbr,
                    "base_rgb": list(rgb),
                    "colour_rule": rules[pass_index - 1] or "keep_hue",
                    "height_world": heights.get(archetype),
                    "pass_index": pass_index,
                }
            )
        plans.append(
            {
                "schema": "bench500-plan/v1",
                "status": "ready",
                "family": FAMILY,
                "sample": SAMPLE,
                "domain_index": index,
                "domain_key": row["key"],
                "seed": eg.seed_from(FAMILY, SAMPLE, row["key"]),
                "state": str(state_path),
                "output": {
                    "width": state["width"],
                    "height": state["height"],
                    "fps": state["fps"],
                    "frames": state["frames"],
                },
                "view": row["view"],
                "camera": {
                    "mode": row["view"] if not row["tilt"] else "oblique_low",
                    "tilt_deg": row["tilt"],
                    "azimuth_deg": row.get("azimuth", 0.0),
                    "focal_mm": 105.0,
                },
                "world": {
                    "hdri": row["hdri"],
                    "hdri_strength": 1.0,
                    "sun": {"elevation_deg": 50.0, "azimuth_deg": 140.0, "energy": 2.0},
                    "back_light": True,
                },
                "ground": row["ground"],
                "bindings": bindings,
                "dressing": {
                    "enabled": row["view"] == "top_down",
                    "clearance": 0.22,
                    "count": 40,
                    "prompts": [],
                },
                "unbound": [],
                "render": {
                    "engine": "cycles",
                    "samples": 8,
                    "denoise": True,
                    "view_transform": "AgX",
                },
            }
        )
    return plans


def cmd_build(args: argparse.Namespace) -> None:
    """Write state, masks, previews and plans."""
    width = args.width or args.size
    height = args.height or args.size
    state, masks, previews = build_state(width, height, args.frames, args.fps)
    state_dir = args.out / "state" / FAMILY / SAMPLE
    state_dir.mkdir(parents=True, exist_ok=True)
    state_path = (state_dir / "state.json").resolve()
    state_path.write_text(json.dumps(state, indent=1) + "\n")
    np.savez_compressed(state_dir / "masks.npz", **masks)
    for f, canvas in enumerate(previews):
        cv2.imwrite(
            str(state_dir / f"abstract_{f:04d}.png"), cv2.cvtColor(canvas, cv2.COLOR_RGB2BGR)
        )
    plan_dir = args.out / "plans" / FAMILY / SAMPLE
    plan_dir.mkdir(parents=True, exist_ok=True)
    for plan in build_plans(state, state_path):
        (plan_dir / f"{plan['domain_index']}.json").write_text(json.dumps(plan, indent=1) + "\n")
    print(
        json.dumps(
            {
                "state": str(state_path),
                "plans": str(plan_dir.resolve()),
                "size": [width, height],
                "frames": args.frames,
            }
        )
    )


# --------------------------------------------------------------------------------------------
# Check
# --------------------------------------------------------------------------------------------


def cmd_check(args: argparse.Namespace) -> None:
    """Compare a render's ID pass with the state it was built from."""
    render = json.loads((args.render / "render.json").read_text())
    state_path = Path(args.state or render["state"])
    state = json.loads(state_path.read_text())
    masks = np.load(state_path.with_name("masks.npz"))
    idpass = np.load(args.render / "idpass.npz")
    width = int(state["width"])
    height = int(state["height"])
    hom = np.asarray(render["camera"]["state_uv_to_pixel_homography"])
    order = [s["id"] for s in state["static_layers"]] + [t["id"] for t in state["tracks"]]
    entries = {s["id"]: s for s in state["static_layers"]} | {t["id"]: t for t in state["tracks"]}

    def layer_mask(layer_id: str, frame: int) -> np.ndarray:
        entry = entries[layer_id]
        packed = masks[entry.get("mask_key") or layer_id]
        index = 0 if packed.shape[0] == 1 else frame
        return eg.unpack_mask(packed[index], width)

    results = []
    worst = 0.0
    for p, pass_index in enumerate(idpass["pass_index"]):
        layer_id = str(idpass["layer"][p])
        archetype = next(
            (b["archetype"] for b in render["bindings"] if b["layer"] == layer_id), "?"
        )
        errors, ious = [], []
        for i, frame in enumerate(idpass["frames"]):
            frame = int(frame)
            if entries[layer_id].get("frames") is not None and not any(
                fr["f"] == frame for fr in entries[layer_id]["frames"]
            ):
                continue
            visible = layer_mask(layer_id, frame).copy()
            for later in order[order.index(layer_id) + 1 :]:
                visible &= ~layer_mask(later, frame)
            # A centroid is not projectively invariant: warp the whole visible mask into render
            # pixels (index convention on both sides) and take the centroid there.
            warped = (
                cv2.warpPerspective(
                    visible.astype(np.uint8), hom, (width, height), flags=cv2.INTER_NEAREST
                )
                > 0
            )
            sx, sy, count = eg.mask_moments(warped)
            if count == 0 or idpass["count"][i, p] == 0:
                errors.append(float("inf") if count else 0.0)
                continue
            got = idpass["centroid"][i, p]
            errors.append(float(np.hypot(got[0] - sx, got[1] - sy)))
            hq, wq = (int(v) for v in idpass["mask_q_shape"])
            rendered = eg.unpack_mask(idpass["mask_q"][i, p], wq)
            truth = eg.downsample_majority(warped)
            union = (rendered | truth).sum()
            ious.append(float((rendered & truth).sum() / union) if union else 1.0)
        max_err = max(errors) if errors else float("nan")
        worst = max(worst, max_err) if errors else worst
        results.append(
            {
                "layer": layer_id,
                "pass_index": int(pass_index),
                "archetype": archetype,
                "max_centroid_err_px": round(max_err, 3),
                "mean_centroid_err_px": round(float(np.mean(errors)), 3) if errors else None,
                "min_iou_q": round(min(ious), 3) if ious else None,
            }
        )
    verdict = {
        "render": str(args.render),
        "domain_key": render.get("domain_key"),
        "view": render["world_mapping"]["view"],
        "tilt_deg": render["camera"]["tilt_deg"],
        "tolerance_px": args.tol,
        "worst_centroid_err_px": round(worst, 3),
        "pass": bool(worst <= args.tol),
        "layers": results,
    }
    print(json.dumps(verdict, indent=1))
    if args.strict and not verdict["pass"]:
        raise SystemExit(1)


def main() -> None:
    """CLI."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build")
    build.add_argument("--out", type=Path, default=Path("outputs/bench500-blender/fixtures/engine"))
    build.add_argument("--size", type=int, default=256)
    build.add_argument("--width", type=int, default=0)
    build.add_argument("--height", type=int, default=0)
    build.add_argument("--frames", type=int, default=3)
    build.add_argument("--fps", type=float, default=10.0)
    build.set_defaults(func=cmd_build)
    check = sub.add_parser("check")
    check.add_argument("--render", type=Path, required=True)
    check.add_argument("--state", type=Path, default=None)
    check.add_argument("--tol", type=float, default=2.0)
    check.add_argument("--strict", action="store_true")
    check.set_defaults(func=cmd_check)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
