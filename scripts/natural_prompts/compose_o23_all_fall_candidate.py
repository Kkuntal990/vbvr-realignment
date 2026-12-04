#!/usr/bin/env python3
"""O23/00001 compact Y photograph from existing pixels; no API or activation."""
import argparse
import json
from pathlib import Path
import shutil

import cv2
import numpy as np

from rebuild_o23_photographic_tabletop import blend, poly, quilt_texture, sha


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--item", type=Path, required=True)
    ap.add_argument("--revision", default="c3")
    args = ap.parse_args()
    item = args.item.resolve()
    out = item / f"design/compact-fork-candidate-{args.revision}"
    out.mkdir(exist_ok=False)
    shutil.copy2(__file__, out / "build.py")
    helper = Path(__file__).with_name("rebuild_o23_photographic_tabletop.py")
    shutil.copy2(helper, out / "texture-helper.py")
    source_path = item / "design/count-repair-candidate-c2/derived-first.png"
    source = cv2.imread(str(source_path)); height, width = shape = source.shape[:2]
    layout_path = item / "review/c3-geometry-preflight-c/compact-layout-contact-report.json"
    layout = json.loads(layout_path.read_text())
    gate_path = item / "review/c3-geometry-preflight-c/independent-preflight-v2-a.json"
    gate = json.loads(gate_path.read_text())
    assert gate["proceed_to_photographic_construction"] and gate["layout_sha256"] == sha(layout_path)
    assert layout["source_photo_sha256"] == sha(source_path)
    contours = {
        "START": [[589, 29], [596, 20], [682, 20], [690, 28], [690, 154], [584, 161], [587, 41]],
        "T1": [[585, 172], [588, 162], [596, 157], [685, 157], [695, 168], [697, 342], [585, 344]],
        "A1": [[513, 276], [519, 265], [527, 261], [541, 266], [596, 293], [604, 307],
               [608, 324], [609, 472], [603, 483], [594, 487], [534, 455], [524, 444], [519, 429]],
        "A2": [[400, 325], [405, 315], [415, 311], [430, 317], [483, 344], [491, 359],
               [495, 378], [501, 525], [495, 537], [485, 541], [425, 507], [412, 495], [407, 476]],
        "A3": [[285, 385], [289, 375], [299, 370], [312, 375], [369, 405], [378, 418],
               [382, 438], [393, 587], [388, 598], [378, 603], [316, 568], [305, 558], [299, 541]],
        "B1_old": [[675, 277], [680, 266], [689, 263], [704, 270], [756, 299], [765, 312],
                   [770, 331], [766, 476], [759, 487], [748, 489], [688, 456], [679, 445], [675, 424]],
        "B2": [[795, 354], [805, 342], [858, 309], [869, 308], [878, 313], [881, 325],
               [873, 473], [869, 490], [858, 501], [805, 535], [794, 538], [784, 532], [785, 510]],
        "B3": [[906, 410], [916, 397], [971, 365], [981, 363], [991, 369], [996, 382],
               [981, 539], [977, 553], [966, 564], [913, 594], [903, 596], [893, 591], [895, 566]],
        "B4": [[1017, 468], [1027, 454], [1083, 425], [1094, 425], [1104, 432], [1108, 444],
               [1088, 602], [1083, 616], [1072, 628], [1019, 655], [1009, 655], [999, 648], [1002, 622]],
    }
    bodies = {}
    blue, green, red = [source[:, :, c].astype(float) for c in range(3)]
    for name, contour in contours.items():
        initial = poly(shape, contour)
        outer = cv2.dilate(initial, np.ones((11, 11), np.uint8)) > 0
        inner = cv2.erode(initial, np.ones((11, 11), np.uint8)) > 0
        seeds = np.zeros(shape, np.uint8); seeds[outer] = cv2.GC_PR_BGD; seeds[initial > 0] = cv2.GC_PR_FGD
        seeds[inner] = cv2.GC_FGD
        if name.startswith("A"):
            color = (red > 1.65*green) & (red-green > 55)
            seeds[inner] = cv2.GC_PR_FGD; seeds[inner & color] = cv2.GC_FGD
            wood_color = (red-green < 50) & (red > green+10) & (green > blue+10)
            # White identity paper is an internal phone surface, not wood.
            seeds[outer & wood_color & ~inner] = cv2.GC_BGD
        cv2.grabCut(source, seeds, None, np.zeros((1, 65)), np.zeros((1, 65)), 3, cv2.GC_INIT_WITH_MASK)
        body = np.uint8((seeds == cv2.GC_FGD) | (seeds == cv2.GC_PR_FGD))*255
        cc, _ = cv2.findContours(body, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        body[:] = 0; cv2.drawContours(body, [max(cc, key=cv2.contourArea)], -1, 255, -1)
        # Source START is already occluded by T1. Preserve that visible patch;
        # the translated lower part will correctly be hidden again by T1.
        if name == "START":
            body[160:] = 0
        bodies[name] = cv2.GaussianBlur(body.astype(np.float32)/255, (3, 3), .35)
        cv2.imwrite(str(out / f"{name}-source-alpha.png"), np.uint8(bodies[name]*255))
    all_bodies = np.maximum.reduce(list(bodies.values()))
    yy, xx = np.indices(shape)
    back_distance = (yy-(215-215/438*xx))/np.sqrt(1+(215/438)**2)
    front_distance = (1280+(228/203)*517-xx-(228/203)*yy)/np.sqrt(1+(228/203)**2)
    tabletop = (back_distance > 0) & (front_distance > 0)
    props = np.zeros(shape, np.uint8)
    for contour in [
        [[0, 196], [71, 204], [101, 237], [149, 267], [158, 330], [141, 360], [102, 375], [83, 388], [0, 392]],
        [[0, 409], [191, 345], [207, 357], [0, 454]],
        [[0, 465], [126, 397], [144, 407], [0, 481]],
        [[959, 85], [1198, 57], [1224, 93], [1110, 172], [1075, 173], [1101, 148], [970, 111]],
        [[1159, 111], [1280, 117], [1280, 298], [1135, 276]],
        [[1070, 267], [1168, 264], [1195, 326], [1105, 359], [1052, 311]],
        [[1161, 342], [1280, 342], [1280, 400], [1163, 393]],
    ]:
        props = np.maximum(props, poly(shape, contour))
    wood = tabletop & (props == 0) & (red > green+6) & (green > blue+8) & (green > 95)
    wood &= cv2.dilate(np.uint8(all_bodies > .01), np.ones((65, 65), np.uint8)) == 0
    x = (xx-width/2)/width; y = (yy-height/2)/height
    design = np.stack([np.ones(shape), x, y, x*x, x*y, y*y], axis=-1)
    sample = wood & (xx % 8 == 0) & (yy % 8 == 0)
    X = design[sample]; Y = source[sample].astype(float); fit = np.linalg.lstsq(X, Y, rcond=None)[0]
    for _ in range(4):
        residual = np.mean(Y-X@fit, axis=1)
        keep = (residual > np.percentile(residual, 20)) & (residual < np.percentile(residual, 92))
        fit = np.linalg.lstsq(X[keep], Y[keep], rcond=None)[0]
    illumination = design @ fit
    lowpass = cv2.GaussianBlur(source.astype(np.float32), (0, 0), 12)
    texture = source.astype(np.float32)-lowpass
    wood &= cv2.GaussianBlur(cv2.cvtColor(source, cv2.COLOR_BGR2GRAY).astype(float), (0, 0), 12) > 125
    quilt, positions, mapping = quilt_texture(texture, wood)
    rebuilt = np.uint8(np.clip(illumination+quilt, 0, 255))
    cv2.imwrite(str(out / "rebuilt-unshadowed-tabletop.png"), rebuilt)
    cv2.imwrite(str(out / "wood-donor-pool-mask.png"), np.uint8(wood)*255)
    # B1 must face the actual B2 branch. Transfer its original readable paper
    # onto a same-scene blue B2 material/view donor, without mirroring anything.
    B1_paper = np.float32([[696, 361], [731, 379], [731, 402], [696, 385]])
    B2_paper = np.float32([[824, 429], [853, 408], [853, 430], [823, 452]])
    label_H = cv2.getPerspectiveTransform(B1_paper, B2_paper)
    label_alpha = poly(shape, B1_paper).astype(float)/255
    label_target = np.clip(cv2.warpPerspective(label_alpha, label_H, (width, height), flags=cv2.INTER_CUBIC), 0, 1)
    source_label_white = (label_alpha > .5) & (np.min(source, axis=2) > 130)
    target_label_white = (poly(shape, B2_paper) > 0) & (np.min(source, axis=2) > 105)
    gain = np.median(source[target_label_white], axis=0)/np.median(source[source_label_white], axis=0)
    label_rgb = cv2.warpPerspective(source.astype(float)*gain*label_alpha[..., None], label_H, (width, height), flags=cv2.INTER_CUBIC)
    label_rgb = np.divide(label_rgb, label_target[..., None], out=np.zeros_like(label_rgb), where=label_target[..., None] > 1e-6)
    b1_donor = blend(source, label_rgb, label_target)
    cv2.imwrite(str(out / "B1-view-donor-with-original-paper.png"), b1_donor)
    source_bases = {"START": [640, 203], "T1": [640, 342.5], "A1": [563, 467], "A2": [453.5, 517.5],
                    "A3": [340.5, 580.5], "B1": [831, 515], "B2": [831, 515], "B3": [941, 569.5], "B4": [1048.5, 632.5]}
    source_heights = {"START": 183, "T1": 183, "A1": 181, "A2": 179, "A3": 183, "B1": 184, "B2": 184, "B3": 181, "B4": 185}
    transforms = {}; layers = {}; records = []
    for name, node in layout["nodes"].items():
        source_name = "B2" if name == "B1" else name
        base = np.asarray(source_bases[name], float); target = np.asarray(node["ground_center_px"])
        scale = 183/source_heights[name]
        H = np.array([[scale, 0, target[0]-scale*base[0]], [0, scale, target[1]-scale*base[1]], [0, 0, 1.]])
        transforms[name] = H
        alpha = bodies[source_name]
        photo = b1_donor if name == "B1" else source
        ta = np.clip(cv2.warpPerspective(alpha, H, (width, height), flags=cv2.INTER_CUBIC), 0, 1)
        rgb = cv2.warpPerspective(photo.astype(float)*alpha[..., None], H, (width, height), flags=cv2.INTER_CUBIC)
        rgb = np.divide(rgb, ta[..., None], out=np.zeros_like(rgb), where=ta[..., None] > 1e-6)
        layers[name] = (rgb, ta)
        cv2.imwrite(str(out / f"{name}-target-alpha.png"), np.uint8(ta*255))
        records.append({"phone": name, "donor_body": source_name, "source_base": base.tolist(), "target_base": target.tolist(),
                        "uniform_scale": scale, "matrix": H.tolist(), "mirrored": False})
    shadows = np.zeros(shape, np.float32)
    for name, node in layout["nodes"].items():
        edge = np.asarray(node["base_edge_px"])
        cast = np.array([190., 100.])
        quad = np.concatenate([edge, (edge+cast)[::-1]])
        shadows = np.maximum(shadows, cv2.GaussianBlur(poly(shape, quad).astype(np.float32)/255, (0, 0), 4.5)*.33)
    rebuilt = np.uint8(np.clip(rebuilt.astype(float)*(1-shadows[..., None]), 0, 255))
    prop_distance = cv2.distanceTransform(np.uint8(props == 0), cv2.DIST_L2, 5)
    scene_alpha = np.clip(back_distance/35, 0, 1)*np.clip(front_distance/35, 0, 1)*np.clip(prop_distance/40, 0, 1)
    scene = blend(source, rebuilt, scene_alpha); allowed = scene_alpha > 0
    order = sorted(layout["nodes"], key=lambda n: layout["nodes"][n]["ground_center_px"][1])
    for name in order:
        rgb, alpha = layers[name]
        edge = np.asarray(layout["nodes"][name]["base_edge_px"])
        line_y = edge[0, 1]+(xx-edge[0, 0])*(edge[1, 1]-edge[0, 1])/(edge[1, 0]-edge[0, 0])
        contact = cv2.dilate(alpha, np.ones((5, 5), np.uint8))
        contact *= np.clip((yy-(line_y-8))/5, 0, 1)*np.clip(((line_y+12)-yy)/5, 0, 1)
        contact = cv2.GaussianBlur(contact, (0, 0), .8)*.4
        scene = np.uint8(np.clip(scene.astype(float)*(1-contact[..., None]), 0, 255))
        scene = blend(scene, rgb, alpha); allowed |= (alpha > 0) | (contact > 0)
    scene[~allowed] = source[~allowed]
    cv2.imwrite(str(out / "derived-first.png"), scene)
    cv2.imwrite(str(out / "allowed-change-mask.png"), np.uint8(allowed)*255)
    changed = np.any(source != scene, axis=2)
    record = {"stage": "unreviewed actual photographic candidate", "author": "/root/pilot_frame_review_c", "api_calls": 0,
              "source_photo_sha256": sha(source_path), "photo_sha256": sha(out / "derived-first.png"),
              "layout_sha256": sha(layout_path), "independent_geometry_gate_sha256": sha(gate_path),
              "build_sha256": sha(out / "build.py"), "texture_helper_sha256": sha(helper),
              "phone_transforms": records, "B1_label_source_quad": B1_paper.tolist(), "B1_label_target_donor_quad": B2_paper.tolist(),
              "B1_label_illumination_gain_BGR": gain.tolist(),
              "START_label_policy": "Original paper moves with original START body and is correctly occluded behind T1; no label is pasted over T1.",
              "tabletop_method": "Existing photographed wood high frequencies quilted at original resolution under a robust broad RGB light fit; common upper-left-window cast direction and body-following contact shadows.",
              "wood_patch_size": 64, "wood_overlap": 16, "wood_donor_positions": positions, "quilt_source_mapping": mapping,
              "illumination_fit_coefficients_BGR": fit.tolist(), "shadow_cast_vector_px": [190., 100.],
              "changed_pixels": int(changed.sum()), "changes_outside_allowed_mask": int(np.count_nonzero(changed & ~allowed)),
              "allowed_mask_sha256": sha(out / "allowed-change-mask.png"),
              "limits": ["B1 uses the same-scene B2 photographed view as material completion for its corrected yaw, with B1's own paper transferred and appropriately shaded; the original B2 is still present exactly once.",
                         "All transformations are uniform scales/translations; A1 retains its measured narrower body aspect ratio.",
                         "Actual phone contacts, occlusions, T1 exposure, tabletop material and shadows require independent native inspection.",
                         "This is an initial-photo candidate, not approval of a settled endpoint or generated video. No paid call, gate, budget or active pointer changed."]}
    (out / "provenance.json").write_text(json.dumps(record, indent=2)+"\n")
    print(json.dumps({"output": str(out), "donor_patches": len(positions), "outside_mask_changes": record["changes_outside_allowed_mask"]}))


if __name__ == "__main__":
    main()
