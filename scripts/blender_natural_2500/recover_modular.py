#!/usr/bin/env python3
"""Recover O-25 as coherent closed modules under one calibrated orthographic view.

This is a source-measured 3D interpretation, not recovered generator metadata.
The source draws open-sided pictograms. Closing their bodies and adding a rear
support fixture are deliberate naturalisation changes, recorded in the contract.
CPU only: this module emits mesh data and poses; it never invokes Blender.
"""

# ruff: noqa: E501
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
from typing import Any

import cv2
import numpy as np

VERSION = "o25-modular-grid-v1"
PROJECTION = np.array([[10 * math.sqrt(3), 10 * math.sqrt(3), 0], [-10, 10, -24.0]])
ORIGIN = np.array([271.0, 382.0])
BRICK_HEIGHT = 1.2  # physical stud pitches; makes the 2D basis an orthographic camera


def read_frames(path: Path) -> tuple[list[np.ndarray], float]:
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot decode {path}")
    fps = float(cap.get(cv2.CAP_PROP_FPS))
    frames = []
    while True:
        okay, frame = cap.read()
        if not okay:
            break
        frames.append(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    cap.release()
    return frames, fps


def project(position: list[float] | np.ndarray) -> list[float]:
    """Grid z is measured in brick heights; x/y are measured in stud pitches."""
    return (PROJECTION @ np.asarray(position) + ORIGIN).tolist()


def module(part_id: str, position: list, size: list, colour: str) -> dict:
    return {
        "id": part_id,
        "position_grid": position,
        "size_studs": size,
        "colour_class": colour,
        "rotation_euler_xyz": [0, 0, 0],
        "stud_centres_grid": [
            [position[0] + i + 0.5, position[1] + j + 0.5, position[2] + size[2]]
            for i in range(size[0])
            for j in range(size[1])
        ],
        "answer_bearing": True,
        "element": "e_base_structure",
    }


def source_layout(sample: str) -> tuple[list[dict], dict]:
    """Explicit grid hypotheses audited against each source's visible stud grid."""
    if sample == "00000":
        fixed = [module("base_0", [0, 0, 0], [4, 2, 1], "red")]
        moving = module("incoming", [-4, 0, 0], [4, 2, 1], "red")
    elif sample in {"00001", "00004"}:
        fixed = [
            module("base_0", [-4, 0, 0], [4, 2, 1], "blue"),
            module("base_1", [0, 0, 0], [4, 2, 1], "blue"),
        ]
        moving = module("incoming", [2, 0, 1], [2, 1, 1], "black")
    elif sample in {"00002", "00003"}:
        fixed = [module(f"step_{i}", [-2 * i, 0, i], [4, 2, 1], "white") for i in range(3)]
        if sample == "00002":
            fixed.append(module("previous_red_step", [-4, 0, 3], [2, 2, 1], "red"))
        moving = module(
            "incoming", [-6, 0, 4] if sample == "00002" else [-4, 0, 3], [2, 2, 1], "red"
        )
    else:
        raise ValueError(f"Unsupported O-25 sample {sample}")
    moving["element"] = "e_moving_piece"
    return fixed, moving


def colour_mask(frame: np.ndarray, colour: str) -> np.ndarray:
    rgb = frame.astype(np.int16)
    if colour == "black":
        return rgb.max(axis=2) < 70
    return (
        (rgb[:, :, 0] > rgb[:, :, 1] + 60)
        & (rgb[:, :, 0] > rgb[:, :, 2] + 60)
        & (rgb[:, :, 0] > 90)
    )


def callout_template(first: np.ndarray, colour: str) -> tuple[np.ndarray, dict]:
    mask = colour_mask(first, colour)
    mask[:180] = False
    mask[290:] = False
    mask[:, :60] = False
    mask[:, 170:] = False
    count, labels, statistics, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    if count < 2:
        raise RuntimeError("Callout part was not found")
    label = 1 + int(np.argmax(statistics[1:, 4]))
    x, y, w, h, area = map(int, statistics[label])
    if area < 500:
        raise RuntimeError("Callout component is too small")
    return (labels[y : y + h, x : x + w] == label).astype(np.float32), {
        "bbox_px": [x, y, w, h],
        "colour_pixels": area,
        "method": "largest matching-colour component inside the observed instruction panel",
    }


def track_incoming(frames: list[np.ndarray], incoming: dict) -> dict:
    """Fit 2D translations of the actual instruction-part mask, with occlusion noted."""
    template, template_info = callout_template(frames[0], incoming["colour_class"])
    masks = [colour_mask(f, incoming["colour_class"]) for f in frames]
    positions, scores, counts = [], [], []
    endpoint_x = project(incoming["position_grid"])[0]
    for index, mask in enumerate(masks):
        fresh = mask.copy()
        fresh[masks[0]] = False  # remove pre-existing assembly and instruction copy
        fresh[:, :150] = False
        fresh[:, 450:] = False
        # A disappearing callout arrow changes black pixels; it cannot be an entering part.
        count = int(fresh[:100].sum()) if index < 13 else int(fresh.sum())
        padded = np.pad(fresh, ((100, 100), (100, 100))).astype(np.float32)
        score = cv2.matchTemplate(padded, template, cv2.TM_CCORR_NORMED)
        score[:20] = 0
        score[550:] = 0
        score[:, :250] = 0
        score[:, 540:] = 0
        if index >= 24:
            # Same-colour older steps must not steal the incoming part's identity.
            max_x = int(endpoint_x + 25)
            score[:, max_x + 100 :] = 0
        _, value, _, xy = cv2.minMaxLoc(score)
        positions.append([int(xy[0] - 100), int(xy[1] - 100)])
        scores.append(float(value))
        counts.append(count)
    candidates = [f for f, n in enumerate(counts) if f >= 8 and n >= 30 and scores[f] > 0.1]
    if not candidates:
        raise RuntimeError("No source-observed incoming part")
    first_visible = min(candidates)
    end = np.median(np.asarray(positions[-8:]), axis=0)
    target = np.asarray(incoming["position_grid"], dtype=float)
    poses = []
    for f, xy in enumerate(positions):
        visible = f >= first_visible
        delta = np.asarray(xy, dtype=float) - end
        dx = delta[0] / PROJECTION[0, 0]
        dz = (PROJECTION[1, 0] * dx - delta[1]) / 24
        position = target + [dx, 0, dz] if visible else target.copy()
        poses.append(
            {
                "frame": f,
                "visible": visible,
                "position_grid": position.tolist(),
                "translation_px": xy if visible else None,
                "template_cosine_score": scores[f] if visible else None,
                "source_partially_outside_image": bool(visible and xy[1] < 0),
            }
        )
    settled = next(
        f
        for f in range(first_visible, len(frames))
        if all(np.linalg.norm(np.asarray(p) - end) <= 2 for p in positions[f:])
    )
    full = [scores[f] for f in range(first_visible, len(frames)) if positions[f][1] >= 0]
    if not full or min(full) < 0.55:
        raise RuntimeError(
            f"Unreliable source-template placement, minimum full-frame score={min(full) if full else None}"
        )
    return {
        "poses": poses,
        "first_visible_frame": first_visible,
        "settled_frame_within_2px": settled,
        "end_template_origin_px": end.tolist(),
        "template": template_info,
        "fit": {
            "metric": "binary source-colour/template cosine similarity; not silhouette IoU",
            "fully_in_image_min": min(full),
            "fully_in_image_mean": float(np.mean(full)),
            "all_scores": scores,
            "limitation": "Yellow halo, compression and same-colour occlusion lower template scores; source has 1–2 px raster jitter.",
        },
    }


def stud_anchors(frame: np.ndarray, parts: list[dict]) -> dict:
    """Measure visible elliptical stud contours around projected source grid locations."""
    records, attempted = [], 0
    for part in parts:
        if part["colour_class"] == "black":
            continue
        channel = 2 if part["colour_class"] == "blue" else 0
        for world in part["stud_centres_grid"]:
            predicted = np.asarray(project(world))
            x, y = np.rint(predicted).astype(int)
            if x < 10 or x >= frame.shape[1] - 11 or y < 6 or y >= frame.shape[0] - 7:
                continue
            attempted += 1
            patch = frame[y - 6 : y + 7, x - 10 : x + 11]
            mask = (patch[:, :, channel] < 185).astype(np.uint8)
            contours, _ = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
            candidates = []
            for contour in contours:
                if len(contour) < 5 or not 8 < cv2.contourArea(contour) < 120:
                    continue
                (cx, cy), (w, h), _ = cv2.fitEllipse(contour)
                if not 3 < min(w, h) < 12 or not 8 < max(w, h) < 21:
                    continue
                measured = np.array([x - 10 + cx, y - 6 + cy])
                residual = float(np.linalg.norm(measured - predicted))
                if residual < 4:
                    candidates.append((residual, measured))
            if candidates:
                residual, measured = min(candidates, key=lambda item: item[0])
                records.append(
                    {
                        "part": part["id"],
                        "grid": world,
                        "predicted_px": predicted.tolist(),
                        "measured_px": measured.tolist(),
                        "residual_px": residual,
                    }
                )
    errors = [r["residual_px"] for r in records]
    return {
        "method": "local ellipse-contour fit to source stud rings; 4 px association radius",
        "attempted": attempted,
        "resolved": len(records),
        "unresolved": attempted - len(records),
        "median_residual_px": float(np.median(errors)) if errors else None,
        "max_residual_px": max(errors) if errors else None,
        "anchors": records,
        "limitations": "Occluded rings, dark-on-dark rings and codec-soft edges remain unresolved; association is conditional on the grid hypothesis.",
    }


def mesh_data(size_studs: list[int], style: str = "lego") -> dict[str, Any]:
    """Closed body mesh plus explicit per-grid-point connector construction.

    Mesh uses physical stud-pitch units with grid y mapped to negative world y,
    local bottom origin; Blender caller
    converts pose_grid.z using BRICK_HEIGHT and parents all components together.
    One module is one answer object even though it has multiple connector meshes.
    """
    x, y, height = size_studs
    z = height * BRICK_HEIGHT
    vertices = [
        [0, 0, 0],
        [x, 0, 0],
        [x, -y, 0],
        [0, -y, 0],
        [0, 0, z],
        [x, 0, z],
        [x, -y, z],
        [0, -y, z],
    ]
    faces = [[0, 3, 2, 1], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7], [4, 5, 6, 7]]
    faces = [list(reversed(face)) for face in faces]
    joint_types = {
        "lego": "moulded_cylindrical_stud",
        "wood": "rounded_wooden_dowel",
        "ceramic": "glazed_locating_nub",
        "pcb": "insulated_mounting_boss",
        "foam": "soft_rounded_connector",
    }
    if style not in joint_types:
        raise ValueError(f"Unknown module style {style}")
    return {
        "vertices": vertices,
        "faces": faces,
        "body_bevel": 0.025,
        "connectors": [
            {
                "centre": [i + 0.5, -(j + 0.5), z + 0.08],
                "radius": 0.30,
                "height": 0.16,
                "axis": [0, 0, 1],
                "segments": 32,
                "joint_type": joint_types[style],
            }
            for i in range(x)
            for j in range(y)
        ],
        "underside": {
            "type": "matching_blind_sockets",
            "radius": 0.31,
            "depth": 0.17,
            "visible_only_when_exposed": True,
        },
        "style": style,
        "object_identity": "body and all connectors share one rigid parent",
    }


def fixture(parts: list[dict], incoming: dict) -> dict:
    top = max(p["position_grid"][2] + p["size_studs"][2] for p in parts + [incoming])
    left = min(p["position_grid"][0] for p in parts + [incoming])
    right = max(p["position_grid"][0] + p["size_studs"][0] for p in parts + [incoming])
    return {
        "id": "rear_support_fixture",
        "answer_bearing": False,
        "colour_class": "neutral_metal",
        "construction": "one continuous narrow rear mounting spine with hidden rear tabs supporting every elevated module",
        "position_grid": [left - 0.3, -0.24, 0],
        "size_grid": [right - left + 0.6, 0.12, top],
        "render_as": "open rail frame, not an opaque backing sheet",
        "rails": [
            {
                "start_grid": [left - 0.2, -0.24, h],
                "end_grid": [right + 0.2, -0.24, h],
                "radius_studs": 0.035,
            }
            for h in range(top + 1)
        ],
        "uprights": [
            {"start_grid": [a, -0.24, 0], "end_grid": [a, -0.24, top], "radius_studs": 0.045}
            for a in [left - 0.2, right + 0.2]
        ],
        "placement_constraint": "behind all task parts and target studs; never occlude instruction overlays; neutral continuous support is not a candidate brick",
        "reason": "The source staircase contains edge-only overhangs; support makes the naturalised assembly physically stable without adding answer blocks.",
    }


def recover_clip(source_dir: Path, out_dir: Path) -> dict:
    source = source_dir / "ground_truth.mp4"
    frames, fps = read_frames(source)
    sample = source_dir.name
    if len(frames) != 52 or frames[0].shape[:2] != (512, 512):
        raise RuntimeError("O-25 source differs from audited native 52-frame 512px set")
    parts, incoming = source_layout(sample)
    trajectory = track_incoming(frames, incoming)
    initial_anchors = stud_anchors(frames[0], parts)
    final_anchors = stud_anchors(frames[-1], parts + [incoming])
    if initial_anchors["resolved"] < 2:
        raise RuntimeError("Insufficient measured source stud anchors")
    styles = {}
    for style in ["lego", "wood", "ceramic", "pcb", "foam"]:
        styles[style] = {
            "meshes_by_size": {
                "x".join(map(str, p["size_studs"])): mesh_data(p["size_studs"], style)
                for p in parts + [incoming]
            }
        }
    contract = {
        "schema": "natural2500-modular-scene/v1",
        "recovery_version": VERSION,
        "family": "O-25",
        "sample": sample,
        "source": str(source.resolve()),
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "frames": len(frames),
        "fps": fps,
        "width": 512,
        "height": 512,
        "camera": {
            "type": "orthographic",
            "origin_image_px": ORIGIN.tolist(),
            "grid_to_image_matrix": PROJECTION.tolist(),
            "grid_z_physical_scale": BRICK_HEIGHT,
            "grid_to_physical_matrix": [[1, 0, 0], [0, -1, 0], [0, 0, BRICK_HEIGHT]],
            "physical_to_image_matrix": [
                [10 * math.sqrt(3), -10 * math.sqrt(3), 0],
                [-10, -10, -20],
            ],
            "pixels_per_physical_stud": math.sqrt(600),
            "orthographic_vertical_span_studs": 512 / math.sqrt(600),
            "screen_right_world": [1 / math.sqrt(2), -1 / math.sqrt(2), 0],
            "screen_up_world": [1 / math.sqrt(6), 1 / math.sqrt(6), 2 / math.sqrt(6)],
            "camera_backward_world": [-1 / math.sqrt(3), -1 / math.sqrt(3), 1 / math.sqrt(3)],
            "view_direction_world": [1 / math.sqrt(3), 1 / math.sqrt(3), -1 / math.sqrt(3)],
            "image_y_direction": "down",
            "calibration": "one shared regular stud grid, audited against visible source ellipses; not recovered generator metadata",
        },
        "static_parts": parts,
        "incoming_part": incoming,
        "trajectory": trajectory,
        "styles": styles,
        "fixture": fixture(parts, incoming),
        "physical_object_count_initial": len(parts),
        "physical_object_count_final": len(parts) + 1,
        "instruction_layers": {
            "source": "existing recovered masks and event timing",
            "elements": [
                "e_callout_piece",
                "e_callout_box",
                "e_arrow",
                "e_highlight_ring",
                "e_step_badge",
            ],
            "policy": "retain exact source instruction pixels/timing as a separate shared instruction surface; do not treat them as extra physical modules",
        },
        "validation": {
            "status": "measured_geometry_and_trajectory_contract; awaiting Blender projection probe",
            "initial_stud_anchors": initial_anchors,
            "final_stud_anchors": final_anchors,
            "fit_metric": "visible stud-centre residuals and incoming-part template translation; full naturalised silhouette intentionally differs",
        },
        "assumptions": [
            "Single source view does not uniquely determine depth. Incoming y is held at its target y; x and height are solved from measured image translations.",
            "Static/target grid occupancy is an explicit interpretation of visible stud rows and source colours, not latent metadata.",
            "The pictorial source omits body side faces. Naturalised modules close these faces; this deliberately adds a visible physical surface.",
            "Connector height and hidden underside sockets are inferred physical detail; observed stud-centre count and pitch remain fixed.",
            "A neutral rear fixture supports source overhangs and is nonanswer context.",
            "Source 00001 and 00004 are byte-identical videos despite differing prose prompts.",
        ],
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    temp = out_dir / "modular-scene.json.tmp"
    temp.write_text(json.dumps(contract, indent=2) + "\n")
    os.replace(temp, out_dir / "modular-scene.json")
    return {
        "sample": sample,
        "source_sha256": contract["source_sha256"],
        "initial_count": len(parts),
        "final_count": len(parts) + 1,
        "first_visible_frame": trajectory["first_visible_frame"],
        "settled_frame": trajectory["settled_frame_within_2px"],
        "template_min": trajectory["fit"]["fully_in_image_min"],
        "template_mean": trajectory["fit"]["fully_in_image_mean"],
        "initial_anchors": initial_anchors["resolved"],
        "final_anchors": final_anchors["resolved"],
        "max_anchor_residual_px": max(
            initial_anchors["max_residual_px"], final_anchors["max_residual_px"]
        ),
        "status": contract["validation"]["status"],
        "contract": str(out_dir / "modular-scene.json"),
    }


def prepare(source_dir: Path, state_dir: Path, out_dir: Path) -> dict:
    """Publish only an additive modular contract; never overwrite generic state/masks."""
    del state_dir
    return recover_clip(Path(source_dir), Path(out_dir))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--out-root", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    reports = [
        recover_clip(args.source_root / f"{i:05d}", args.out_root / f"{i:05d}") for i in range(5)
    ]
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({"version": VERSION, "samples": reports}, indent=2) + "\n")
    print(json.dumps(reports, indent=2))


if __name__ == "__main__":
    main()
