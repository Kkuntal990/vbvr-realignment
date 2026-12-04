#!/usr/bin/env python3
"""Offline photographed-pixel A2/B3 relocation candidate; no active installation."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

import cv2
import numpy as np


def mask_poly(shape, points):
    mask = np.zeros(shape, np.uint8)
    cv2.fillPoly(mask, [np.int32(points)], 255)
    return mask


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def blend(base, photo, alpha):
    a = np.clip(alpha, 0, 1)[..., None]
    return np.uint8(np.clip(base.astype(float)*(1-a)+photo.astype(float)*a, 0, 255))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--item", type=Path, required=True)
    ap.add_argument("--revision", default="c1")
    args = ap.parse_args()
    item = args.item.resolve()
    out = item / f"design/a2-b3-repair-{args.revision}"
    out.mkdir(exist_ok=False)
    shutil.copy2(__file__, out / "build.py")
    layout_path = item / "review/a2-closer-full-preflight-c-v3/full-layout-contact-report.json"
    layout = json.loads(layout_path.read_text())
    assert layout["model_pass"]
    source_path = item / "design/first-02.png"
    assert sha(source_path) == layout["source_photo_sha256"]
    source = cv2.imread(str(source_path))
    h, w = shape = source.shape[:2]
    contours = {
        "A2": [[397, 328], [404, 320], [412, 317], [421, 319], [478, 360], [488, 375],
               [493, 394], [499, 554], [497, 562], [489, 569], [482, 571], [409, 523],
               [402, 513], [399, 498], [395, 351]],
        "B3": [[937, 442], [946, 427], [992, 389], [1004, 382], [1013, 386], [1022, 393],
               [1026, 403], [1025, 423], [1009, 563], [1003, 581], [995, 591], [943, 637],
               [936, 641], [929, 639], [922, 633], [920, 625], [931, 463]],
        "A3": [[221, 416], [227, 408], [234, 406], [245, 412], [307, 458], [317, 474],
               [322, 494], [337, 650], [332, 661], [324, 665], [317, 663], [242, 616],
               [234, 605], [229, 586], [222, 443]],
        "B2": [[804, 381], [815, 362], [865, 324], [876, 319], [886, 323], [893, 331],
               [896, 344], [883, 515], [879, 531], [871, 542], [815, 569], [807, 572],
               [798, 567], [795, 559], [795, 538]],
    }
    bodies = {name: cv2.GaussianBlur(mask_poly(shape, contour).astype(float)/255, (3, 3), .35)
              for name, contour in contours.items()}
    shadow_polys = {
        "A2": [[400, 495], [495, 554], [497, 577], [455, 587], [180, 608], [164, 578], [258, 545]],
        "B3": [[925, 577], [1008, 595], [1009, 643], [933, 657], [768, 673], [754, 652], [813, 616]],
    }
    clean = source.copy()
    allowed = np.zeros(shape, bool)
    local_records = []
    for name in ["A2", "B3"]:
        body = np.uint8(bodies[name]*255)
        shadow_mask = mask_poly(shape, shadow_polys[name])
        remove = cv2.dilate(np.maximum(body, shadow_mask), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17)))
        ys, xs = np.nonzero(remove)
        bounds = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]
        source_quad = np.float32([[713, 20], [995, 20], [995, 242], [713, 242]])
        x0, y0, x1, y1 = bounds
        target_quad = np.float32([[x0-4, y0-4], [x1+4, y0-4], [x1+4, y1+4], [x0-4, y1+4]])
        H = cv2.getPerspectiveTransform(source_quad, target_quad)
        donor = cv2.warpPerspective(source, H, (w, h), flags=cv2.INTER_CUBIC)
        center = ((x0+x1)//2, (y0+y1)//2)
        roi = np.zeros(shape, bool); roi[y0:y1+1, x0:x1+1] = True
        # A full rectangle avoids imposing the old phone-shaped internal
        # boundary on the solution. Unchanged phone silhouettes crossing the
        # rectangle boundary are temporarily neutralized, then restored.
        rectangle = np.uint8(roi)*255
        border_area = cv2.dilate(rectangle, np.ones((41, 41), np.uint8)) > 0
        fixed = np.maximum(bodies["A3"], bodies["B2"]) > .01
        working = clean.copy()
        working[fixed & border_area] = donor[fixed & border_area]
        solved = cv2.seamlessClone(donor, working, rectangle.copy(), center, cv2.NORMAL_CLONE)
        clean[roi] = solved[roi]
        allowed |= roi
        cv2.imwrite(str(out / f"{name}-old-removal-mask.png"), remove)
        local_records.append({"phone": name, "removal_rect": bounds, "felt_donor_quad": source_quad.tolist(),
                              "donor_warp": H.tolist(), "remove_mask_sha256": sha(out / f"{name}-old-removal-mask.png")})
    for name in ["A3", "B2"]:
        clean = blend(clean, source, bodies[name])
        clean[bodies[name] > .999] = source[bodies[name] > .999]
    cv2.imwrite(str(out / "background-with-A2-B3-removed.png"), clean)
    # Fit only uniform per-phone scale to existing same-branch depth cues. No
    # phone is stretched into a canonical wireframe rectangle.
    measurements = {
        "A2": {"base": [446., 544.], "other_bases_y": [482.5, 544., 641.5], "heights": [198., 202., 209.]},
        "B3": {"base": [968., 615.5], "other_bases_y": [483., 545.5, 615.5], "heights": [196., 200., 205.]},
    }
    state = clean.copy()
    transforms = []
    target_layers = []
    old_gray = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY).astype(float)
    clean_gray = cv2.cvtColor(clean, cv2.COLOR_BGR2GRAY).astype(float)
    stationary = np.maximum(bodies["A3"], bodies["B2"])
    for name in ["A2", "B3"]:
        m = measurements[name]
        original = np.asarray(m["base"])
        target = np.asarray(layout["nodes"][name]["ground_center_px"])
        fit = np.polyfit(m["other_bases_y"], m["heights"], 1)
        scale = float(np.polyval(fit, target[1])/np.polyval(fit, original[1]))
        H = np.array([[scale, 0, target[0]-scale*original[0]], [0, scale, target[1]-scale*original[1]], [0, 0, 1]])
        alpha = bodies[name]
        target_alpha = np.clip(cv2.warpPerspective(alpha, H, (w, h), flags=cv2.INTER_CUBIC), 0, 1)
        rgb = cv2.warpPerspective(source.astype(float)*alpha[..., None], H, (w, h), flags=cv2.INTER_CUBIC)
        rgb = np.divide(rgb, target_alpha[..., None], out=np.zeros_like(rgb), where=target_alpha[..., None] > 1e-6)
        # Reuse the source's cast-shadow attenuation rather than copying wood
        # texture with the moved body. The final photo still needs native review.
        base_edge = np.asarray([[405, 521], [487, 567]] if name == "A2" else [[929, 640], [1007, 591]], float)
        new_edge = base_edge*scale + H[:2, 2]
        cast = np.array([-185., 24.])*scale
        cast_quad = np.concatenate([new_edge, (new_edge+cast)[::-1]])
        moved_shadow = cv2.GaussianBlur(mask_poly(shape, cast_quad).astype(float)/255, (0, 0), 4.)*.32
        contact = np.zeros(shape, np.uint8)
        cv2.line(contact, tuple(np.int32(new_edge[0])), tuple(np.int32(new_edge[1])), 255, 5)
        moved_shadow = np.maximum(moved_shadow, cv2.GaussianBlur(contact.astype(float)/255, (0, 0), 1.6)*.30)
        moved_shadow[stationary > .01] = 0
        state = np.uint8(np.clip(state.astype(float)*(1-moved_shadow[..., None]), 0, 255))
        allowed |= (moved_shadow > 0) | (target_alpha > 0)
        target_layers.append((rgb, target_alpha))
        transforms.append({"phone": name, "source_ground_midpoint": original.tolist(), "target_ground_midpoint": target.tolist(),
                           "uniform_scale": scale, "matrix": H.tolist(), "height_depth_fit": fit.tolist()})
        cv2.imwrite(str(out / f"{name}-source-alpha.png"), np.uint8(alpha*255))
        cv2.imwrite(str(out / f"{name}-target-alpha.png"), np.uint8(target_alpha*255))
    # Both moved phones are in front of their unchanged predecessors.
    for rgb, alpha in target_layers:
        state = blend(state, rgb, alpha)
    state[~allowed] = source[~allowed]
    cv2.imwrite(str(out / "derived-first.png"), state)
    cv2.imwrite(str(out / "allowed-change-mask.png"), np.uint8(allowed)*255)
    changed = np.any(state != source, axis=2)
    record = {"stage": "unreviewed photographic candidate", "author": "/root/pilot_frame_review_c", "api_calls": 0,
              "source_sha256": sha(source_path), "photo_sha256": sha(out / "derived-first.png"),
              "layout_sha256": sha(layout_path), "build_sha256": sha(out / "build.py"),
              "changed_pixels": int(changed.sum()), "changes_outside_allowed_mask": int(np.count_nonzero(changed & ~allowed)),
              "allowed_mask_sha256": sha(out / "allowed-change-mask.png"), "phone_transforms": transforms,
              "background_repairs": local_records,
              "limits": ["Source photographic phone pixels retain actual aspect ratio, case details and yaw.",
                         "Wood background and moved cast shadows are bounded local reconstructions, requiring independent native visual review.",
                         "Actual photo measurements must remain compatible with the independently checked geometric and dynamic proposal.",
                         "No endpoint, active gate, API request or Omni revision changed."]}
    (out / "provenance.json").write_text(json.dumps(record, indent=2)+"\n")
    print(json.dumps({"output": str(out), "outside_mask_changes": record["changes_outside_allowed_mask"], "transforms": transforms}, indent=2))


if __name__ == "__main__":
    main()
