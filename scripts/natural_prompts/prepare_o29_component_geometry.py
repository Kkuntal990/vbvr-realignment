#!/usr/bin/env python3
"""Prepare O-29 masks and diagnostic projections, without creating task anchors.

This is an offline, review-only aid. It never calls a model, installs a frame,
changes a generation budget, or asserts that the reconstructed pose is valid.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import minimize_scalar


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--item", type=Path, required=True)
    args = parser.parse_args()
    item = args.item.resolve()
    out = item / "review/offline-geometry-linux-c"
    out.mkdir(parents=True, exist_ok=True)
    first = item / "design/first-02.png"
    image = cv2.imread(str(first))
    height, width = image.shape[:2]
    geo_file = item / "design/rigid-repair-proposed-c/geometry.json"
    geo = json.loads(geo_file.read_text())
    if sha(first) != geo["first_photo_sha256"]:
        raise ValueError("First photo does not match the reviewed geometry proposal")
    H = np.asarray(geo["plane_model"]["H_A_top"], dtype=float)
    original_translation = np.asarray(geo["plane_model"]["translation_world_xy"])
    # The visible floor contacts are separate from the top rim. These two
    # native B points are manually inspected; they are not 3-D calibration.
    b_floor = np.asarray([[354.0, 274.0], [540.0, 204.0]])
    tangent = b_floor[1] - b_floor[0]
    normal = np.asarray([-tangent[1], tangent[0]]) / np.linalg.norm(tangent)
    corners = np.asarray([[0, 0], [1, 0], [1, 1], [0, 1]], dtype=float)
    floor_z = -38.0

    def project(world_xy: np.ndarray, z: float = 0) -> np.ndarray:
        q = H @ np.r_[world_xy, 1.0]
        q[1] -= z
        return q[:2] / q[2]

    def distances(translation: np.ndarray) -> list[float]:
        return [float(np.dot(project(corners[k] + translation, floor_z)
                             - b_floor[0], normal)) for k in (0, 3)]

    fit = minimize_scalar(
        lambda x: sum((np.asarray(distances(np.asarray([x, 0.24]))) - 2) ** 2),
        bounds=(-2, -1), method="bounded")
    revised_translation = np.asarray([fit.x, 0.24])

    polygons = {
        "A_top_outer": [[853, 283], [1099, 391], [860, 555], [612, 405]],
        "A_front_left_wall": [[612, 405], [860, 555], [862, 600], [612, 449]],
        "A_front_right_wall": [[860, 555], [1099, 391], [1099, 435], [862, 600]],
        "A_plaque_face": [[1045, 444], [1126, 520], [1025, 590], [954, 512]],
        "A_plaque_assembly": [[1039, 433], [1134, 522], [1026, 599],
                              [948, 535], [950, 502]],
        "A_full_assembly": [[852, 281], [1101, 389], [1101, 437],
                            [1133, 521], [1026, 600], [949, 541],
                            [862, 602], [611, 450], [611, 404]],
        "A_old_assembly_and_shadow": [[850, 277], [1108, 387], [1125, 440],
                                     [1150, 520], [1037, 621], [948, 566],
                                     [866, 634], [590, 461], [591, 397]],
        "B_tray": [[401, 120], [540, 176], [541, 205], [352, 274],
                   [224, 192], [225, 169]],
        "B_sign_and_foot": [[452, 86], [520, 112], [508, 151],
                            [557, 168], [554, 175], [440, 143]],
        "B_tray_and_shadow": [[401, 117], [545, 177], [551, 216],
                              [354, 290], [213, 197], [222, 166]],
    }
    # Ellipses are conservative candidate silhouettes requiring manual native
    # inspection and an eventual alpha-edge pass, not ready-to-use cutout alphas.
    balls = {
        "A_red_1": [707, 411, 35, 34], "A_red_2": [762, 378, 33, 31],
        "A_red_3": [767, 445, 36, 33], "A_red_4": [821, 409, 34, 32],
        "B_green_1": [282, 166, 25, 24], "B_green_2": [334, 153, 24, 24],
        "B_green_3": [317, 185, 27, 25], "B_green_4": [371, 170, 26, 25],
    }
    masks = {}
    for name, points in polygons.items():
        mask = np.zeros((height, width), dtype=np.uint8)
        cv2.fillPoly(mask, [np.asarray(points, dtype=np.int32)], 255)
        path = out / f"mask-{name}.png"
        cv2.imwrite(str(path), mask)
        masks[name] = {"path": str(path.relative_to(item)), "sha256": sha(path),
                       "kind": "candidate polygon requiring donor-edge inspection"}
    for name, (cx, cy, rx, ry) in balls.items():
        mask = np.zeros((height, width), dtype=np.uint8)
        cv2.ellipse(mask, (cx, cy), (rx, ry), 0, 0, 360, 255, -1)
        path = out / f"mask-{name}.png"
        cv2.imwrite(str(path), mask)
        masks[name] = {"path": str(path.relative_to(item)), "sha256": sha(path),
                       "kind": "candidate ellipse, NOT an approved alpha"}
    diagram = image.copy()
    for name, poly in polygons.items():
        if name in {"A_old_assembly_and_shadow", "B_tray_and_shadow", "A_full_assembly"}:
            continue
        cv2.polylines(diagram, [np.asarray(poly, dtype=np.int32)], True,
                      (0, 255, 255), 1, cv2.LINE_AA)
    for name, (cx, cy, rx, ry) in balls.items():
        cv2.ellipse(diagram, (cx, cy), (rx, ry), 0, 0, 360,
                    (255, 255, 0), 1, cv2.LINE_AA)
        cv2.putText(diagram, name.replace("_red", "").replace("_green", ""),
                    (cx - 15, cy), cv2.FONT_HERSHEY_SIMPLEX, .35,
                    (255, 255, 255), 1, cv2.LINE_AA)
    cv2.putText(diagram, "COMPONENT MASK DIAGNOSTIC - NOT A TASK FRAME", (30, 690),
                cv2.FONT_HERSHEY_SIMPLEX, .7, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.imwrite(str(out / "component-map.jpg"), diagram)

    poses = []
    for label, translation in [("Original proposal", original_translation),
                               ("Floor-clearance proposal", revised_translation)]:
        top = np.asarray([project(q + translation) for q in corners])
        bottom = np.asarray([project(q + translation, floor_z) for q in corners])
        diagnostic = image.copy()
        cv2.polylines(diagnostic, [top.astype(np.int32)], True, (30, 220, 255), 2)
        cv2.polylines(diagnostic, [bottom.astype(np.int32)], True, (255, 180, 30), 2)
        for a, b in zip(top, bottom):
            cv2.line(diagnostic, a.astype(int), b.astype(int), (255, 180, 30), 1)
        cv2.line(diagnostic, b_floor[0].astype(int), b_floor[1].astype(int),
                 (70, 255, 70), 3)
        cv2.putText(diagnostic, label + " - DIAGNOSTIC ONLY", (25, 660),
                    cv2.FONT_HERSHEY_SIMPLEX, .7, (255, 255, 255), 2)
        cv2.putText(diagnostic, "Yellow: top / Blue: inferred bottom / Green: B floor edge",
                    (25, 691), cv2.FONT_HERSHEY_SIMPLEX, .5, (255, 255, 255), 1)
        filename = "pose-original.jpg" if label.startswith("Original") else "pose-floor-fit.jpg"
        cv2.imwrite(str(out / filename), diagnostic)
        poses.append({"name": label, "translation_world_xy": translation.tolist(),
                      "top_quad": top.round(3).tolist(),
                      "bottom_quad": bottom.round(3).tolist(),
                      "signed_floor_clearance_at_back_edge_endpoints_px": distances(translation),
                      "diagnostic": str((out / filename).relative_to(item))})
    report = {
        "status": "Offline preparation only; NOT installed or approved anchors",
        "author": "/root/pilot_frame_review_c",
        "first_photo_sha256": sha(first), "geometry_proposal_sha256": sha(geo_file),
        "script_sha256": sha(Path(__file__)),
        "source_resolution": [width, height], "component_masks": masks,
        "polygon_coordinates": polygons, "ball_candidate_ellipses": balls,
        "poses": poses, "floor_height_parameter": floor_z,
        "critical_findings": [
            "The original top-edge fit leaves inferred ground clearance of 12 to 16 pixels; it is not a dock.",
            "Changing only translation x from -1.5 to approximately -1.598 reduces the inferred signed clearance to 0.45 to 3.39 pixels.",
            "These numbers depend on an approximate single-view height model. Actual native composite contact, wall consistency and shadows must still pass independent review.",
            "The empty-well donor reportedly changed A topology. Do not transplant the whole A interior: preserve the four visible original empty wells and handle slot; repair each red-ball well locally from a corresponding original empty well.",
            "Sphere silhouettes require per-ball scale and support placement rather than top-plane warping. The mask ellipses here are review guides, not finished alphas.",
            "The B tray/sign removal still needs a clean felt donor in those exact regions; the A-removal donor alone cannot establish unseen felt texture or lighting under B.",
        ],
        "pending_dependencies": [
            "Reconcile and inspect the two already generated Mac donor images before any new paid request.",
            "Refine face-specific transformations, ball alpha boundaries and ground-contact shadow with the actual donors.",
            "Construct all eleven states; retain the same four red and four green ball identities.",
            "Independent first/all-anchor/prompt hash-bound approval before any Omni call.",
        ],
        "api_calls": 0, "installed_frames": 0,
    }
    (out / "geometry-status.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"output": str(out), "poses": poses}, indent=2))


if __name__ == "__main__":
    main()
