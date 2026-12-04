#!/usr/bin/env python3
"""Rebuild a coherent tabletop from existing photographed wood; no API calls."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

import cv2
import numpy as np


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def poly(shape, points):
    mask = np.zeros(shape, np.uint8)
    cv2.fillPoly(mask, [np.int32(points)], 255)
    return mask


def blend(base, layer, alpha):
    a = np.clip(alpha, 0, 1)[..., None]
    return np.uint8(np.clip(np.rint(base.astype(float)*(1-a)+layer.astype(float)*a), 0, 255))


def quilt_texture(texture, donor_mask, patch=64, overlap=16):
    """Match source high-frequency patches at overlapping photographed edges."""
    height, width = texture.shape[:2]
    integral = cv2.integral(donor_mask.astype(np.uint8))
    positions = []
    for y in range(0, height-patch, 8):
        for x in range(0, width-patch, 8):
            if integral[y+patch, x+patch]-integral[y, x+patch]-integral[y+patch, x]+integral[y, x] == patch*patch:
                positions.append((x, y))
    if len(positions) < 10:
        raise ValueError("Insufficient complete photographic wood patches")
    patches = np.asarray([texture[y:y+patch, x:x+patch] for x, y in positions])
    canvas = np.zeros((height+patch, width+patch, 3), np.float32)
    used = np.zeros(canvas.shape[:2], bool)
    rng = np.random.default_rng(230002)
    records = []
    for y in range(0, height, patch-overlap):
        for x in range(0, width, patch-overlap):
            region = canvas[y:y+patch, x:x+patch]
            occupied = used[y:y+patch, x:x+patch]
            if occupied.any():
                # Randomness among the best matches avoids a single repeated
                # scratch while preserving the existing grain orientation.
                error = np.mean((patches[:, occupied]-region[occupied])**2, axis=(1, 2))
                eligible = np.argpartition(error, min(7, len(error)-1))[:min(8, len(error))]
                chosen = int(rng.choice(eligible))
            else:
                chosen = int(rng.integers(len(patches)))
            weight = np.ones((patch, patch), np.float32)
            if x:
                weight[:, :overlap] *= np.linspace(0, 1, overlap)[None, :]
            if y:
                weight[:overlap, :] *= np.linspace(0, 1, overlap)[:, None]
            region[:] = region*(1-weight[..., None])+patches[chosen]*weight[..., None]
            used[y:y+patch, x:x+patch] = True
            records.append({"target_xy": [x, y], "source_xy": list(positions[chosen])})
    return canvas[:height, :width], positions, records


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--item", type=Path, required=True)
    ap.add_argument("--revision", default="c3")
    ap.add_argument("--background-from", type=Path)
    args = ap.parse_args()
    item = args.item.resolve()
    out = item / f"design/a2-b3-repair-{args.revision}"
    out.mkdir(exist_ok=False)
    shutil.copy2(__file__, out / "build.py")
    source_path = item / "design/first-02.png"
    source = cv2.imread(str(source_path))
    height, width = shape = source.shape[:2]
    layout_path = item / "review/a2-closer-full-preflight-c-v3/full-layout-contact-report.json"
    layout = json.loads(layout_path.read_text())
    assert sha(source_path) == layout["source_photo_sha256"]
    contours = {
        "trunk": [[588, 51], [592, 40], [600, 35], [680, 35], [692, 39], [697, 50],
                  [697, 118], [700, 135], [699, 207], [703, 223], [703, 414], [586, 417],
                  [583, 224], [586, 208], [584, 136], [588, 120]],
        "A1": [[521, 276], [526, 265], [536, 258], [546, 262], [598, 297], [607, 309],
               [612, 327], [614, 490], [611, 501], [604, 507], [596, 505], [533, 464],
               [526, 455], [523, 438], [519, 289]],
        "A2": [[397, 328], [404, 320], [412, 317], [421, 319], [478, 360], [488, 375],
               [493, 394], [499, 554], [497, 562], [489, 569], [482, 571], [409, 523],
               [416, 513], [409, 491], [403, 433], [398, 360]],
        "A3": [[221, 416], [227, 408], [234, 406], [245, 412], [307, 458], [317, 474],
               [322, 494], [337, 650], [332, 661], [324, 665], [317, 663], [242, 616],
               [240, 600], [234, 579], [228, 525], [224, 471], [222, 443]],
        "B1": [[679, 319], [686, 304], [699, 291], [741, 261], [751, 258], [760, 264],
               [766, 275], [767, 296], [761, 439], [757, 455], [749, 467], [693, 504],
               [685, 507], [678, 504], [673, 498], [672, 486]],
        "B2": [[804, 381], [815, 362], [865, 324], [876, 319], [886, 323], [893, 331],
               [896, 344], [883, 515], [879, 531], [871, 542], [815, 569], [807, 572],
               [798, 567], [795, 559], [795, 538]],
        "B3": [[937, 442], [946, 427], [992, 389], [1004, 382], [1013, 386], [1022, 393],
               [1026, 403], [1025, 423], [1009, 563], [1003, 581], [995, 591], [943, 637],
               [936, 641], [929, 639], [922, 633], [920, 625], [931, 463]],
    }
    bodies = {}
    src_b, src_g, src_r = [source[:, :, c].astype(float) for c in range(3)]
    for name, contour in contours.items():
        initial = poly(shape, contour)
        outer = cv2.dilate(initial, np.ones((9, 9), np.uint8)) > 0
        inner = cv2.erode(initial, np.ones((11, 11), np.uint8)) > 0
        seeds = np.zeros(shape, np.uint8)
        seeds[outer] = cv2.GC_PR_BGD
        seeds[initial > 0] = cv2.GC_PR_FGD
        seeds[inner] = cv2.GC_FGD
        if name.startswith("A"):
            # Chroma provides confident foreground/background seeds, not the
            # final contour: light reflections and dark sidewalls still belong
            # to the original phone and must not be cut off by hue thresholds.
            color = (src_r > 1.9*src_g) & (src_r-src_g > 65)
            seeds[inner] = cv2.GC_PR_FGD
            seeds[inner & color] = cv2.GC_FGD
            definite_wood = (src_r-src_g < 60) & (src_r > src_g+15) & (src_g > src_b+10)
            seeds[outer & definite_wood] = cv2.GC_BGD
        cv2.grabCut(source, seeds, None, np.zeros((1, 65)), np.zeros((1, 65)), 3, cv2.GC_INIT_WITH_MASK)
        body = np.uint8((seeds == cv2.GC_FGD) | (seeds == cv2.GC_PR_FGD))*255
        cc, _ = cv2.findContours(body, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        body[:] = 0
        cv2.drawContours(body, [max(cc, key=cv2.contourArea)], -1, 255, -1)
        alpha = cv2.GaussianBlur(body.astype(np.float32)/255, (3, 3), .35)
        bodies[name] = alpha
        cv2.imwrite(str(out / f"{name}-source-alpha.png"), np.uint8(alpha*255))
    all_bodies = np.maximum.reduce(list(bodies.values()))
    yy, xx = np.indices(shape)
    blue, green, red = [source[:, :, c].astype(float) for c in range(3)]
    wood = (red > green+10) & (green > blue+15) & (green > 115) & (red-green < 95)
    wood &= cv2.dilate(np.uint8(all_bodies > .01), np.ones((65, 65), np.uint8)) == 0
    # Explicit peripheral exclusions keep paper, pencils, cups, ruler and
    # shavings out of the photographed texture donor pool.
    props = np.zeros(shape, np.uint8)
    for polygon in [
        [[0, 0], [245, 0], [245, 115], [0, 117]],
        [[0, 85], [113, 113], [0, 266]],
        [[0, 225], [141, 156], [153, 179], [0, 294]],
        [[1005, 26], [1142, 30], [1145, 158], [998, 148]],
        [[1142, 0], [1280, 0], [1280, 169], [1116, 160]],
        [[1158, 244], [1236, 247], [1280, 447], [1280, 545]],
        [[1137, 478], [1280, 470], [1280, 720], [1120, 720], [1129, 621]],
    ]:
        props = np.maximum(props, poly(shape, polygon))
    wood &= props == 0
    # Smoothly estimate warm broad illumination with robust quadratic RGB fit.
    x = (xx-width/2)/width; y = (yy-height/2)/height
    design = np.stack([np.ones(shape), x, y, x*x, x*y, y*y], axis=-1)
    sample = wood & (xx % 8 == 0) & (yy % 8 == 0)
    X = design[sample]; Y = source[sample].astype(float)
    fit = np.linalg.lstsq(X, Y, rcond=None)[0]
    for _ in range(4):
        residual = np.mean(Y-X@fit, axis=1)
        keep = (residual > np.percentile(residual, 25)) & (residual < np.percentile(residual, 95))
        fit = np.linalg.lstsq(X[keep], Y[keep], rcond=None)[0]
    illumination = design @ fit
    # Large-scale shadows stay out of the texture; real fine grain and scratches
    # come only from source pixels, at their original sampling resolution.
    lowpass = cv2.GaussianBlur(source.astype(np.float32), (0, 0), 12)
    highpass = source.astype(np.float32)-lowpass
    wood &= cv2.GaussianBlur(cv2.cvtColor(source, cv2.COLOR_BGR2GRAY).astype(float), (0, 0), 12) > 145
    background_reuse = None
    if args.background_from:
        background_folder = args.background_from.resolve()
        background_record = json.loads((background_folder / "provenance.json").read_text())
        assert background_record["source_sha256"] == sha(source_path)
        rebuilt = cv2.imread(str(background_folder / "rebuilt-unshadowed-tabletop.png"))
        positions = background_record["wood_donor_positions"]
        quilt_record = background_record["quilt_source_mapping"]
        fit = np.asarray(background_record["illumination_fit_coefficients_BGR"])
        wood = cv2.imread(str(background_folder / "wood-donor-pool-mask.png"), 0) > 0
        background_reuse = {"path": str(background_folder / "rebuilt-unshadowed-tabletop.png"),
                            "sha256": sha(background_folder / "rebuilt-unshadowed-tabletop.png"),
                            "provenance_sha256": sha(background_folder / "provenance.json")}
    else:
        quilt, positions, quilt_record = quilt_texture(highpass, wood)
        rebuilt = np.uint8(np.clip(illumination+quilt, 0, 255))
    cv2.imwrite(str(out / "wood-donor-pool-mask.png"), np.uint8(wood)*255)
    cv2.imwrite(str(out / "rebuilt-unshadowed-tabletop.png"), rebuilt)
    transforms = {name: np.eye(3) for name in bodies}
    transform_records = []
    for name, base, depths, heights in [
        ("A2", [446., 544.], [482.5, 544., 641.5], [198., 202., 209.]),
        ("B3", [968., 615.5], [483., 545.5, 615.5], [196., 200., 205.]),
    ]:
        base = np.asarray(base)
        target = np.asarray(layout["nodes"][name]["ground_center_px"])
        depth_fit = np.polyfit(depths, heights, 1)
        scale = float(np.polyval(depth_fit, target[1])/np.polyval(depth_fit, base[1]))
        H = np.array([[scale, 0, target[0]-scale*base[0]], [0, scale, target[1]-scale*base[1]], [0, 0, 1.]])
        transforms[name] = H
        transform_records.append({"phone": name, "source_base": base.tolist(), "target_base": target.tolist(),
                                  "uniform_scale": scale, "matrix": H.tolist()})
    edges = {"START": [[588, 236], [697, 236]], "T1": [[586, 321], [699, 321]],
             "T2": [[586, 416], [700, 416]], "A1": [[530, 460], [600, 505]],
             "A2": [[405, 521], [487, 567]], "A3": [[244, 619], [328, 664]],
             "B1": [[686, 503], [750, 463]], "B2": [[806, 568], [878, 523]],
             "B3": [[929, 640], [1007, 591]]}
    shadow_total = np.zeros(shape, np.float32)
    for name, edge in edges.items():
        H = transforms.get(name, np.eye(3))
        e = np.asarray(edge)*H[0, 0]+H[:2, 2]
        cast = np.array([-185., 24.])*H[0, 0]
        cast_quad = np.concatenate([e, (e+cast)[::-1]])
        shadow = cv2.GaussianBlur(poly(shape, cast_quad).astype(np.float32)/255, (0, 0), 5.)*.32
        shadow_total = np.maximum(shadow_total, shadow)
    # Layered casts use a maximum attenuation: the same extended light cannot
    # be independently extinguished multiple times in overlapping phone shadows.
    rebuilt = np.uint8(np.clip(rebuilt.astype(float)*(1-shadow_total[..., None]), 0, 255))
    scene_alpha = np.clip((yy-248)/64, 0, 1)*np.clip((1140-xx)/90, 0, 1)
    # Keep peripheral props and their real photographed shadows exact, with
    # a broad outward feather into rebuilt wood rather than a polygon seam.
    prop_distance = cv2.distanceTransform(np.uint8(props == 0), cv2.DIST_L2, 5)
    scene_alpha *= np.clip(prop_distance/40., 0, 1)
    scene = blend(source, rebuilt, scene_alpha)
    allowed = scene_alpha > 0
    # Restore original photographed bodies back to front, moving only A2/B3.
    order = ["trunk", "A1", "B1", "A2", "B2", "B3", "A3"]
    for name in order:
        H = transforms[name]
        alpha = bodies[name]
        target_alpha = np.clip(cv2.warpPerspective(alpha, H, (width, height), flags=cv2.INTER_CUBIC), 0, 1)
        rgb = cv2.warpPerspective(source.astype(float)*alpha[..., None], H, (width, height), flags=cv2.INTER_CUBIC)
        rgb = np.divide(rgb, target_alpha[..., None], out=np.zeros_like(rgb), where=target_alpha[..., None] > 1e-6)
        if name != "trunk":
            e = np.asarray(edges[name])*H[0, 0]+H[:2, 2]
            # Contact AO follows the actual matte silhouette around the base.
            line_y = e[0, 1]+(xx-e[0, 0])*(e[1, 1]-e[0, 1])/(e[1, 0]-e[0, 0])
            contact = cv2.dilate(target_alpha, np.ones((5, 5), np.uint8))
            contact *= np.clip((yy-(line_y-8))/5, 0, 1)*np.clip(((line_y+12)-yy)/5, 0, 1)
            contact = cv2.GaussianBlur(contact, (0, 0), .8)*.40
            scene = np.uint8(np.clip(scene.astype(float)*(1-contact[..., None]), 0, 255))
            allowed |= contact > 0
        scene = blend(scene, rgb, target_alpha)
        if name not in ["A2", "B3"]:
            scene[target_alpha > .999] = source[target_alpha > .999]
        allowed |= target_alpha > 0
        cv2.imwrite(str(out / f"{name}-target-alpha.png"), np.uint8(target_alpha*255))
    scene[~allowed] = source[~allowed]
    cv2.imwrite(str(out / "derived-first.png"), scene)
    cv2.imwrite(str(out / "allowed-change-mask.png"), np.uint8(allowed)*255)
    changed = np.any(source != scene, axis=2)
    record = {"stage": "unreviewed broader tabletop reconstruction candidate", "author": "/root/pilot_frame_review_c",
              "api_calls": 0, "source_sha256": sha(source_path), "photo_sha256": sha(out / "derived-first.png"),
              "layout_sha256": sha(layout_path), "build_sha256": sha(out / "build.py"),
              "phone_transforms": transform_records,
              "tabletop_method": "Original-scale photographed high-frequency wood patches quilted with overlap matching; robust quadratic broad RGB illumination; common-direction cast shadows and matte-following contact shadows; original peripheral props and original phone pixels restored.",
              "wood_patch_size": 64, "wood_overlap": 16, "wood_donor_positions": positions,
              "background_reuse": background_reuse,
              "quilt_source_mapping": quilt_record, "illumination_fit_coefficients_BGR": fit.tolist(),
              "shadow_cast_vector_px": [-185., 24.], "shadow_attenuation": .32,
              "changed_pixels": int(changed.sum()), "changes_outside_allowed_mask": int(np.count_nonzero(changed & ~allowed)),
              "allowed_mask_sha256": sha(out / "allowed-change-mask.png"),
              "limits": ["Photographed grain is reused at original scale; its exact historical placement under old phones is intentionally reconstructed.",
                         "Shadow direction/softness are calibrated visually to the source lighting, not a recovered metric light source.",
                         "All nine actual phone identities, material details and uniform moved-phone scales need native independent inspection.",
                         "No endpoint, active gate, worker, model API call or budget changed."]}
    (out / "provenance.json").write_text(json.dumps(record, indent=2)+"\n")
    print(json.dumps({"output": str(out), "donor_patch_count": len(positions), "outside_mask_changes": record["changes_outside_allowed_mask"]}))


if __name__ == "__main__":
    main()
