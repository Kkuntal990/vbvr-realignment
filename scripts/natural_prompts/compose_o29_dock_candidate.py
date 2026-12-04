#!/usr/bin/env python3
"""Compose an offline O-29 dock proof for independent native image review.

Writes only a new candidate folder. Does not install a frame or call a model.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import minimize_scalar


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def polygon(shape, points):
    mask = np.zeros(shape, dtype=np.uint8)
    cv2.fillPoly(mask, [np.asarray(points, np.int32)], 255)
    return mask


def blend(base, layer, alpha):
    alpha = np.clip(alpha, 0, 1)[..., None]
    return np.clip(base.astype(float) * (1 - alpha) + layer.astype(float) * alpha, 0, 255).astype(np.uint8)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--item", required=True, type=Path)
    parser.add_argument("--revision", default="c1")
    args = parser.parse_args()
    item = args.item.resolve()
    out = item / f"design/rigid-repair-candidate-{args.revision}"
    out.mkdir(exist_ok=True)
    first_path = item / "design/first-02.png"
    plate_path = item / "design/repairs/plate-A-scene-01.png"
    first = cv2.imread(str(first_path))
    plate = cv2.imread(str(plate_path))
    if first is None or plate is None or first.shape != plate.shape:
        raise ValueError("Recovered full-resolution source and removal plate are required")
    height, width = first.shape[:2]
    shape = (height, width)
    original_geometry = json.loads((item / "design/rigid-repair-proposed-c/geometry.json").read_text())
    if sha(first_path) != original_geometry["first_photo_sha256"]:
        raise ValueError("Source first-photo hash changed")
    source_top = np.array([[853, 283], [1099, 391], [860, 555], [612, 405]], dtype=np.float32)
    square = np.float32([[0, 0], [1, 0], [1, 1], [0, 1]])
    H = cv2.getPerspectiveTransform(square, source_top)
    floor_z = -38.0
    b_floor = np.array([[354, 274], [540, 204]], float)
    tangent = b_floor[1] - b_floor[0]
    n = np.array([-tangent[1], tangent[0]]) / np.linalg.norm(tangent)

    def project(xy, z=0):
        point = H @ np.r_[xy, 1.0]
        point[1] -= z
        return point[:2] / point[2]

    def world(pixel, z=0):
        hz = H.copy()
        hz[1, 2] -= z
        point = np.linalg.inv(hz) @ np.r_[pixel, 1.0]
        return point[:2] / point[2]

    def gaps(x):
        return np.array([np.dot(project(q + [x, .24], floor_z) - b_floor[0], n)
                         for q in np.array([[0, 0], [0, 1]])])

    fit = minimize_scalar(lambda x: float(sum((gaps(x)-2) ** 2)), bounds=(-2, -1), method="bounded")
    translation = np.array([fit.x, .24])
    target_top = np.array([project(q + translation) for q in square], np.float32)
    target_bottom = np.array([project(q + translation, floor_z) for q in square], np.float32)
    top_warp = cv2.getPerspectiveTransform(source_top, target_top)
    records = {"projection_H": H.tolist(), "translation": translation.tolist(),
               "floor_height": floor_z, "floor_gap_endpoints_px": gaps(fit.x).tolist(),
               "source_top": source_top.tolist(), "target_top": target_top.tolist(),
               "target_bottom": target_bottom.tolist(), "components": {}}
    allowed = np.zeros(shape, np.uint8)
    # The recovered donor differs elsewhere; only a bounded Poisson-blended
    # patch replaces the original assembly and its old shadow.
    old_assembly = np.int32([[850, 277], [1108, 387], [1125, 440], [1150, 520],
                            [1037, 621], [948, 566], [866, 634], [590, 461], [591, 397]])
    # Include the ground shadow between the tray, handle and angled plaque;
    # a concave body-only outline leaves detached dark felt remnants.
    remove = polygon(shape, cv2.convexHull(old_assembly).reshape(-1, 2))
    remove = cv2.dilate(remove, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (61, 61)))
    ys, xs = np.nonzero(remove)
    center = ((int(xs.min()) + int(xs.max())) // 2, (int(ys.min()) + int(ys.max())) // 2)
    # OpenCV can mutate its scratch mask; preserve the exact authorized region.
    cleaned = cv2.seamlessClone(plate, first, remove.copy(), center, cv2.NORMAL_CLONE)
    scene = first.copy()
    scene[remove > 0] = cleaned[remove > 0]
    allowed |= remove
    cv2.imwrite(str(out / "old-A-removal-mask.png"), remove)
    cv2.imwrite(str(out / "background-with-A-removed.png"), scene)

    # Rebuild contact shadow as attenuation of real, unchanged felt texture.
    # An actual-image reviewer must judge this single-view shadow approximation.
    silhouette = polygon(shape, target_bottom)
    cast = np.zeros(shape, np.uint8)
    for amount in np.linspace(0, 1, 10):
        cast = np.maximum(cast, polygon(shape, target_bottom + np.array([8, 10]) * amount))
    cast = cv2.GaussianBlur(cast.astype(float)/255, (0, 0), 3.5)
    b_object = polygon(shape, [[401, 120], [540, 176], [541, 205], [352, 274], [224, 192], [225, 169]])
    cast[b_object > 0] = 0
    scene = np.uint8(np.clip(scene.astype(float) * (1 - .38 * cast[..., None]), 0, 255))
    allowed[cast > 0] = 255
    cv2.imwrite(str(out / "new-A-shadow-alpha.png"), np.uint8(cast * 255))

    def put_component(name, source_image, source_mask, warp):
        nonlocal scene, allowed
        pixels = cv2.warpPerspective(source_image, warp, (width, height), flags=cv2.INTER_CUBIC)
        # Transform premultiplied pixels to avoid blue/wood halos at cutout edges.
        alpha_source = source_mask.astype(float) / 255
        premult = cv2.warpPerspective(source_image.astype(float) * alpha_source[..., None], warp,
                                     (width, height), flags=cv2.INTER_CUBIC)
        alpha = cv2.warpPerspective(alpha_source, warp, (width, height), flags=cv2.INTER_CUBIC)
        alpha = np.clip(alpha, 0, 1)
        recovered = np.divide(premult, alpha[..., None], out=np.zeros_like(premult), where=alpha[..., None] > 1e-6)
        scene = blend(scene, recovered, alpha)
        allowed[alpha > 0] = 255
        cv2.imwrite(str(out / f"source-mask-{name}.png"), source_mask)
        cv2.imwrite(str(out / f"target-alpha-{name}.png"), np.uint8(alpha * 255))
        records["components"][name] = {"warp": warp.tolist(), "source_mask_sha256": sha(out / f"source-mask-{name}.png")}

    # Visible walls have their own homographies. Their target vertices share
    # exact top and floor edges; the whole 3-D tray is never warped as a plane.
    left_quad = np.float32([[612, 405], [860, 555], [862, 600], [612, 449]])
    left_target = np.float32([target_top[3], target_top[2], target_bottom[2], target_bottom[3]])
    left_warp = cv2.getPerspectiveTransform(left_quad, left_target)
    right_quad = np.float32([[860, 555], [1099, 391], [1099, 435], [862, 600]])
    right_target = np.float32([target_top[2], target_top[1], target_bottom[1], target_bottom[2]])
    right_warp = cv2.getPerspectiveTransform(right_quad, right_target)
    # The photograph's plaque occludes part of the right wall. Split at the
    # real hinge axis so hinge leaves are not retained by both surface layers.
    plaque_quad = np.float32([[1059, 444], [1126, 520], [1025, 590], [950, 512]])
    plaque_assembly = polygon(shape, [[1039, 433], [1062, 446], [1130, 522],
                                     [1026, 597], [948, 534], [950, 502]])
    yy, xx = np.indices(shape)
    joint_y = 512 + (444 - 512) * (xx - 950) / (1059 - 950)
    plaque_front_mask = plaque_assembly.copy()
    plaque_front_mask[yy < joint_y] = 0
    plaque_mount_mask = plaque_assembly.copy()
    plaque_mount_mask[yy >= joint_y] = 0
    wall_mask = polygon(shape, right_quad)
    # The mount uses exactly the same wall homography, so retain it in that
    # contiguous surface. Subtracting it creates two half-alpha boundaries
    # whose sequential blending leaks blue felt through an artificial seam.
    wall_mask[plaque_front_mask > 0] = 0
    put_component("left-wall", first, polygon(shape, left_quad), left_warp)
    put_component("right-wall", first, wall_mask, right_warp)
    put_component("plaque-mount-and-upper-hinge-leaves", first, plaque_mount_mask, right_warp)

    # Red spheres are removed from the horizontal texture and restored below as
    # per-sphere cutouts. Hidden contact wells remain mostly occluded by spheres;
    # the four visible receiving wells and handhold stay original pixels.
    red_balls = [[707, 411, 35, 34], [762, 378, 33, 31], [767, 445, 36, 33], [821, 409, 34, 32]]
    red_masks = []
    red_union = np.zeros(shape, np.uint8)
    for cx, cy, rx, ry in red_balls:
        mask = np.zeros(shape, np.uint8)
        cv2.ellipse(mask, (cx, cy), (rx, ry), 0, 0, 360, 255, -1)
        red_masks.append(mask)
        red_union |= mask
    remove_red = cv2.dilate(red_union, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    top_source = cv2.inpaint(first, remove_red, 9, cv2.INPAINT_TELEA)
    cv2.imwrite(str(out / "red-sphere-removal-mask.png"), remove_red)
    put_component("top", top_source, polygon(shape, source_top), top_warp)
    # The handle is an independently recorded overlay at the supporting wall's
    # tangent plane. Its small protrusion is approximate, not exact 3-D recovery.
    handle = polygon(shape, [[676, 459], [699, 469], [695, 484], [708, 495],
                             [748, 511], [761, 509], [774, 518], [774, 530],
                             [760, 536], [735, 526], [689, 504], [677, 486]])
    put_component("handle", first, handle, left_warp)

    ball_records = []
    for index in [1, 0, 3, 2]:
        cx, cy, rx, ry = red_balls[index]
        support = np.array([cx, cy + .68 * ry])
        xy = world(support, -7)
        target_support = project(xy + translation, -7)
        source_den = (H @ np.r_[xy, 1.0])[2]
        target_den = (H @ np.r_[xy + translation, 1.0])[2]
        scale = source_den / target_den
        warp = np.array([[scale, 0, target_support[0] - scale * support[0]],
                         [0, scale, target_support[1] - scale * support[1]], [0, 0, 1]], float)
        put_component(f"red-{index+1}", first, red_masks[index], warp)
        ball_records.append({"id": f"A-red-{index+1}", "source_support": support.tolist(),
                             "target_support": target_support.tolist(), "uniform_scale": float(scale)})

    # The plaque remains at its actual attached angle. The top and bottom edges
    # are projected at distinct heights rather than rotating through the tray.
    def apply_h(warp, point):
        q = warp @ np.r_[point, 1.0]
        return q[:2] / q[2]
    plaque_target = np.float32([apply_h(right_warp, plaque_quad[0]),
                               project(world(plaque_quad[1], floor_z) + translation, floor_z),
                               project(world(plaque_quad[2], floor_z) + translation, floor_z),
                               apply_h(right_warp, plaque_quad[3])])
    plaque_warp = cv2.getPerspectiveTransform(plaque_quad, plaque_target)
    put_component("plaque", first, plaque_front_mask, plaque_warp)

    cv2.imwrite(str(out / "k00.png"), first)
    cv2.imwrite(str(out / "k01.png"), scene)
    cv2.imwrite(str(out / "allowed-change-mask.png"), allowed)
    records.update({"status": "dock proof only; not installed or approved", "author": "/root/pilot_frame_review_c",
                    "source_sha256": sha(first_path), "removal_donor_sha256": sha(plate_path),
                    "script_sha256": sha(Path(__file__)), "plan_sha256": sha(item / "plan.json"),
                    "red_balls": ball_records, "frame_sha256": sha(out / "k01.png"),
                    "changed_outside_allowed_mask": int(np.count_nonzero(np.any(first != scene, axis=2) & (allowed == 0))),
                    "api_calls": 0, "limits": ["No full 3-D reconstruction is claimed.",
                        "Hidden red-ball wood was locally inpainted; native exposed pixels must pass review.",
                        "Small handle protrusion uses a tangent-plane approximation.",
                        "All wall joins, ground contact, sphere support, old-A removal and new shadow require independent visual acceptance."]})
    (out / "dock-provenance.json").write_text(json.dumps(records, indent=2) + "\n")
    comparison = np.concatenate([first, scene], axis=0)
    cv2.imwrite(str(out / "dock-comparison.jpg"), comparison)
    print(json.dumps({"candidate": str(out / "k01.png"), "hash": records["frame_sha256"],
                      "floor_gap": records["floor_gap_endpoints_px"], "outside_changes": records["changed_outside_allowed_mask"]}, indent=2))


if __name__ == "__main__":
    main()
