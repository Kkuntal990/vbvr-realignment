#!/usr/bin/env python3
"""Build cumulative O-29 candidates from the independently approved dock.

Offline only. All eleven frames require a new independent gate before Omni.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import shutil

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def poly(shape, points):
    mask = np.zeros(shape, np.uint8)
    cv2.fillPoly(mask, [np.int32(points)], 255)
    return mask


def blend(base, layer, alpha):
    a = np.clip(alpha, 0, 1)[..., None]
    return np.uint8(np.clip(base.astype(float)*(1-a) + layer.astype(float)*a, 0, 255))


def warp_layer(base, source, alpha, matrix):
    size = (base.shape[1], base.shape[0])
    a = cv2.warpPerspective(alpha, matrix, size, flags=cv2.INTER_CUBIC)
    a = np.clip(a, 0, 1)
    rgb = cv2.warpPerspective(source.astype(float)*alpha[..., None], matrix, size, flags=cv2.INTER_CUBIC)
    rgb = np.divide(rgb, a[..., None], out=np.zeros_like(rgb), where=a[..., None] > 1e-6)
    return blend(base, rgb, a), a


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--item", type=Path, required=True)
    ap.add_argument("--revision", default="c1")
    args = ap.parse_args()
    item = args.item.resolve()
    dock = item / "design/rigid-repair-candidate-c5"
    gate_path = item / "review/rigid-dock-c5-b.verdict.json"
    gate = json.loads(gate_path.read_text())
    if not gate.get("approve") or gate["photo_sha256"] != sha(dock / "k01.png"):
        raise ValueError("Exact shared dock approval required")
    out = item / f"design/rigid-transfer-candidate-{args.revision}"
    out.mkdir(exist_ok=False)
    shutil.copy2(__file__, out / "build.py")
    first = cv2.imread(str(item / "design/first-02.png"))
    base = cv2.imread(str(dock / "k01.png"))
    empty_path = item / "design/repairs/plate-empty-ball-wells-01.png"
    empty = cv2.imread(str(empty_path))
    shape = base.shape[:2]
    height, width = shape
    rec = json.loads((dock / "dock-provenance.json").read_text())
    H = np.asarray(rec["projection_H"])
    translation = np.asarray(rec["translation"])
    records = {"author": "/root/pilot_frame_review_c", "stage": "unreviewed complete anchor candidates",
               "api_calls": 0, "dock_sha256": sha(dock / "k01.png"), "dock_gate_sha256": sha(gate_path),
               "source_sha256": sha(item / "design/first-02.png"), "empty_well_donor_sha256": sha(empty_path),
               "script_sha256": sha(Path(__file__)), "build_copy_sha256": sha(out / "build.py"), "plan_sha256": sha(item / "plan.json"),
               "frames": [], "green_balls": [], "local_background_repairs": []}

    def world(point, z):
        hz = H.copy(); hz[1, 2] -= z
        q = np.linalg.inv(hz) @ np.r_[point, 1.0]
        return q[:2]/q[2]

    def project(xy, z):
        q = H @ np.r_[xy, 1.0]; q[1] -= z
        return q[:2]/q[2]

    def apply_h(matrix, point):
        q = matrix @ np.r_[point, 1.0]
        return q[:2]/q[2]

    prior = first.copy()
    def save_frame(index, frame, allowed=None):
        nonlocal prior
        path = out / f"k{index:02d}.png"
        cv2.imwrite(str(path), frame)
        changed = np.any(frame != prior, axis=2)
        row = {"index": index, "path": path.name, "sha256": sha(path),
               "changed_pixels_from_prior": int(changed.sum())}
        if allowed is not None:
            row["changes_outside_step_mask"] = int(np.count_nonzero(changed & ~allowed))
            mask_path = out / f"step-{index-1:02d}-allowed.png"
            cv2.imwrite(str(mask_path), np.uint8(allowed)*255)
            row["allowed_mask_sha256"] = sha(mask_path)
        records["frames"].append(row)
        prior = frame.copy()

    save_frame(0, first)
    save_frame(1, base, cv2.imread(str(dock / "allowed-change-mask.png"), 0) > 0)
    # Only a small physical paper rectangle covers each old numeral. The same
    # perspective is reused for the later preprinted8 patch.
    plaque_H = np.asarray(rec["components"]["plaque"]["warp"])
    A_quad_source = np.float32([[1040, 494], [1064, 479], [1094, 512], [1070, 527]])
    A_quad = np.float32([apply_h(plaque_H, q) for q in A_quad_source])
    B_quad = np.float32([[479, 108], [495, 114], [488, 138], [472, 132]])
    records["paper_quads"] = {"A_source": A_quad_source.tolist(), "A_docked": A_quad.tolist(), "B_fixed": B_quad.tolist()}
    rng = np.random.default_rng(290000)
    def add_paper(frame, quad, text=None, tone=(211, 222, 231)):
        ph, pw = 132, 104
        yy, xx = np.indices((ph, pw))
        grain = rng.normal(0, .7, (ph, pw)) + .8*(1-yy/ph)
        paper = np.uint8(np.clip(np.asarray(tone)[None, None, :] + grain[..., None], 0, 255))
        if text:
            im = Image.fromarray(cv2.cvtColor(paper, cv2.COLOR_BGR2RGB))
            draw = ImageDraw.Draw(im)
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 102)
            box = draw.textbbox((0, 0), text, font=font)
            draw.text(((pw-(box[2]-box[0]))/2-box[0], (ph-(box[3]-box[1]))/2-box[1]), text, font=font, fill=(39, 37, 33))
            paper = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)
        corners = np.float32([[0, 0], [pw-1, 0], [pw-1, ph-1], [0, ph-1]])
        matrix = cv2.getPerspectiveTransform(corners, quad)
        shadow = poly(shape, quad + np.array([.6, .8])) / 255.0
        shadow = cv2.GaussianBlur(shadow, (0, 0), .55)
        result = np.uint8(np.clip(frame.astype(float)*(1-.16*shadow[..., None]), 0, 255))
        result, alpha = warp_layer(result, paper, np.ones((ph, pw), float), matrix)
        return result, (alpha > 0) | (shadow > 0)
    k2, paper_a_mask = add_paper(base, A_quad)
    save_frame(2, k2, paper_a_mask)
    k3, paper_b_mask = add_paper(k2, B_quad, tone=(209, 222, 232))
    save_frame(3, k3, paper_b_mask)

    green = [[282, 166, 25, 24], [334, 153, 24, 24], [317, 185, 27, 25], [371, 170, 26, 25]]
    receiving = [[844, 504], [923, 451], [988, 408], [900, 366]]
    body_masks, ball_photos, removal_masks, warps, target_alphas = [], [], [], [], []
    front_contour = [[317, 164], [325, 165], [333, 169], [338, 175], [341, 183],
                     [342, 195], [339, 201], [330, 205], [320, 208], [309, 207],
                     [301, 204], [295, 199], [292, 192], [291, 183], [294, 175],
                     [300, 169], [308, 166]]
    right_contour = [[368, 147], [378, 148], [387, 154], [393, 162], [396, 173],
                     [395, 183], [390, 188], [382, 190], [369, 191], [356, 189],
                     [347, 186], [344, 177], [346, 167], [351, 158], [359, 151]]
    template_alpha = poly(shape, front_contour).astype(float)/255
    support_ys = [189, 176, 208, 193]
    # Native inspection of the actual visible well floors, below their top
    # rims. Perspective projection alone used the rim surface and left gaps.
    floor_support_y = [340.0, 307.0, 277.0, 247.0]
    for index, ((cx, cy, rx, ry), well) in enumerate(zip(green, receiving)):
        # Explicit inspected sphere contours exclude the identically green
        # tray. The two rear spheres have hidden lower regions: complete only
        # those regions from the fully visible same-material front sphere,
        # preserving each original visible upper highlight/identity region.
        if index < 2:
            s = rx/27
            complete_H = np.array([[s, 0, cx-s*317], [0, s, cy-s*185], [0, 0, 1]], float)
            donor = cv2.warpPerspective(first, complete_H, (width, height), flags=cv2.INTER_CUBIC)
            alpha = np.clip(cv2.warpPerspective(template_alpha, complete_H, (width, height), flags=cv2.INTER_CUBIC), 0, 1)
            cap_y = 169 if index == 0 else 160
            own_weight = np.clip((cap_y+2-np.indices(shape)[0])/4, 0, 1)
            ball_photo = blend(donor, first, own_weight)
            completion = "Hidden lower surface completed from the original fully visible front green sphere; own visible upper cap retained."
        else:
            alpha = poly(shape, front_contour if index == 2 else right_contour).astype(float)/255
            ball_photo = first
            completion = "Own fully visible source sphere only, with manually inspected tight contour."
        alpha = cv2.GaussianBlur(alpha, (3, 3), .35)
        mask = np.uint8(alpha > .01)*255
        body_masks.append(alpha)
        ball_photos.append(ball_photo)
        remove = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
        removal_masks.append(cv2.GaussianBlur(remove.astype(float)/255, (3, 3), .4))
        support = np.array([cx, support_ys[index]], float)
        old_world = world(support, -19)
        new_world = world(well, -10) + translation
        target_support = project(new_world, -10)
        scale = float((H @ np.r_[old_world, 1.0])[2] / (H @ np.r_[new_world, 1.0])[2])
        projected_support = target_support.copy()
        central = alpha[:, max(0, cx-8):cx+9]
        support[1] = np.nonzero(np.max(central, axis=1) > .5)[0].max()
        target_support[1] = floor_support_y[index]
        matrix = np.array([[scale, 0, target_support[0]-scale*support[0]],
                           [0, scale, target_support[1]-scale*support[1]], [0, 0, 1]], float)
        warps.append(matrix)
        target_alpha = np.clip(cv2.warpPerspective(alpha, matrix, (width, height), flags=cv2.INTER_CUBIC), 0, 1)
        target_alphas.append(target_alpha)
        records["green_balls"].append({"id": f"B_ball_{index+1}", "source_center": [cx, cy],
                                       "source_support": support.tolist(), "receiving_well_source": well,
                                       "target_support": target_support.tolist(), "uniform_scale": scale,
                                       "rim_projection_support": projected_support.tolist(),
                                       "support_method": "Actual source silhouette bottom aligned to the native visible receiving-well floor; original projective sphere scale retained.",
                                       "source_mask_area_px": int(np.count_nonzero(mask)),
                                       "hidden_surface_completion": completion})
        cv2.imwrite(str(out / f"green-{index+1}-source-alpha.png"), np.uint8(alpha*255))
        cv2.imwrite(str(out / f"green-{index+1}-target-alpha.png"), np.uint8(target_alpha*255))
    green_shadow_masks = []
    for index, row in enumerate(records["green_balls"]):
        x, y = row["target_support"]
        # Tight ambient contact hugs the lower silhouette, rather than a
        # displaced broad disk that reads as a floating sphere's shadow.
        alpha = target_alphas[index]
        shadow = cv2.dilate(alpha, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 5)))
        yy = np.indices(shape)[0]
        shadow *= np.clip((yy-(y-6))/5, 0, 1)
        shadow *= np.clip((y+3-yy)/3, 0, 1)
        green_shadow_masks.append(cv2.GaussianBlur(shadow, (0, 0), .65))
    previous_transfer_mask = np.zeros(shape, bool)
    k7 = None
    for count in range(1, 5):
        removed = np.maximum.reduce(removal_masks[:count])
        if count < 4:
            untouched_bodies = np.maximum.reduce(body_masks[count:])
            removed[untouched_bodies > .01] = 0
        frame = blend(k3, empty, removed)
        added_shadow = np.maximum.reduce(green_shadow_masks[:count])
        frame = np.uint8(np.clip(frame.astype(float)*(1-.46*added_shadow[..., None]), 0, 255))
        order = sorted(range(count), key=lambda i: records["green_balls"][i]["target_support"][1])
        for index in order:
            frame, _ = warp_layer(frame, ball_photos[index], body_masks[index], warps[index])
        current_mask = (removed > 0) | (added_shadow > 0) | (np.maximum.reduce(target_alphas[:count]) > 0)
        save_frame(3+count, frame, current_mask | previous_transfer_mask)
        previous_transfer_mask = current_mask
        k7 = frame

    # A local original-felt donor exposes B's former footprint. Its material is
    # projected as a plane, then blended only inside the exact removal masks.
    clean_felt = cv2.imread(str(dock / "background-with-A-removed.png"))
    # Use a completely photographed local felt rectangle. The prior plane
    # translation sampled outside the photo, contaminating the solver edge.
    felt_source_quad = np.float32([[640, 390], [1230, 390], [1230, 710], [640, 710]])
    felt_target_quad = np.float32([[180, 60], [590, 60], [590, 330], [180, 330]])
    felt_warp = cv2.getPerspectiveTransform(felt_source_quad, felt_target_quad)
    felt = cv2.warpPerspective(clean_felt, felt_warp, (width, height), flags=cv2.INTER_CUBIC)
    cv2.imwrite(str(out / "B-local-felt-donor.png"), felt)
    a_protect = np.zeros(shape, float)
    for mask_path in dock.glob("target-alpha-*.png"):
        layer_alpha = cv2.imread(str(mask_path), 0).astype(float)/255
        a_protect = 1-(1-a_protect)*(1-layer_alpha)
    for layer_alpha in target_alphas:
        a_protect = 1-(1-a_protect)*(1-layer_alpha)
    sign = poly(shape, [[452, 84], [522, 111], [510, 151], [560, 168], [556, 179], [438, 146]])
    sign_protect = cv2.dilate(sign, np.ones((7, 7), np.uint8))
    tray = poly(shape, [[400, 115], [545, 174], [551, 215], [354, 290], [211, 198], [219, 167]])
    tray = cv2.dilate(tray, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25)))
    full_B = cv2.dilate(np.maximum(tray, sign), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (23, 23)))
    total_guard = poly(shape, [[170, 94], [287, 64], [307, 116], [295, 126], [208, 148], [174, 137]])
    full_B[total_guard > 0] = 0
    # Solve the complete removal on a background with no newly composited A.
    # Internal protected-object boundaries otherwise retain green/wood colors
    # in the Poisson solution. Actual states restore A/sign pixels exactly.
    ys, xs = np.nonzero(full_B)
    full_center = ((int(xs.min())+int(xs.max()))//2, (int(ys.min())+int(ys.max()))//2)
    solver_roi = np.zeros(shape, np.uint8)
    solver_roi[ys.min():ys.max()+1, xs.min():xs.max()+1] = 255
    valid_donor = cv2.warpPerspective(np.full(shape, 255, np.uint8), felt_warp, (width, height))
    if np.any(valid_donor[solver_roi > 0] < 255):
        raise ValueError("Felt donor must cover the entire solver rectangle")
    full_removed = cv2.seamlessClone(felt, clean_felt, full_B.copy(), full_center, cv2.NORMAL_CLONE)
    cv2.imwrite(str(out / "B-fully-removed-background.png"), full_removed)
    # Keep the solver's entire matched boundary; cropping to a smaller inner
    # tray/sign mask makes a hard pale polygon. Foreground A is restored exactly.
    clean_state = k7.copy()
    clean_state[solver_roi > 0] = full_removed[solver_roi > 0]
    total_alpha = cv2.GaussianBlur(total_guard.astype(float)/255, (0, 0), 3.5)
    total_wood = poly(shape, [[176, 97], [283, 66], [303, 112], [192, 142], [178, 138]])
    total_alpha[total_wood > 0] = 1
    clean_state = blend(clean_state, k7, total_alpha)
    # Restore opaque A exactly, while recompositing its antialiased rim over
    # the newly exposed felt instead of retaining green B-background pixels.
    af = a_protect[..., None]
    foreground = np.divide(k7.astype(float)-clean_felt.astype(float)*(1-af), af,
                           out=np.zeros_like(k7, dtype=float), where=af > 1e-6)
    clean_state = blend(clean_state, np.clip(foreground, 0, 255), a_protect)
    clean_state[a_protect > .999] = k7[a_protect > .999]
    # Trace the actual wooden sign and foot only. The old dilation copied a
    # green tray-rim strip underneath the independent sign.
    sign_exact = poly(shape, [[452, 85], [520, 110], [509, 148], [559, 167],
                              [557, 173], [526, 170], [440, 141], [442, 131]])
    sign_restore = cv2.GaussianBlur(sign_exact.astype(float)/255, (3, 3), .35)
    sign_restore[a_protect > .01] = 0
    # Complete only the narrow base strip originally hidden by B's green rim.
    # Existing wood is the local photographic donor; no external imagery.
    b, g, r = [k7[:, :, channel].astype(float) for channel in range(3)]
    yy, xx = np.indices(shape)
    lower_strip = (yy > 138 + .32*(xx-440)) & (xx < 515)
    green_on_sign = ((g > r) & (g > 1.25*b) & (sign_restore > .01) & lower_strip).astype(np.uint8)*255
    completion_mask = cv2.dilate(green_on_sign, np.ones((3, 3), np.uint8))
    completion_mask[~lower_strip] = 0
    base_donor_H = cv2.getPerspectiveTransform(
        np.float32([[520, 156], [550, 165], [550, 169], [520, 161]]),
        np.float32([[439, 138], [500, 158], [500, 162], [439, 142]]))
    base_donor = cv2.warpPerspective(first, base_donor_H, (width, height), flags=cv2.INTER_CUBIC)
    base_completion_alpha = cv2.GaussianBlur(completion_mask.astype(float)/255, (3, 3), .4)
    sign_photo = blend(k7, base_donor, base_completion_alpha)
    cv2.imwrite(str(out / "B-sign-hidden-base-completion-mask.png"), completion_mask)
    foot_shadow = poly(shape, [[440, 139], [558, 171], [557, 175], [440, 144]]).astype(float)/255
    foot_shadow = cv2.GaussianBlur(foot_shadow, (0, 0), 1.5)
    foot_shadow[a_protect > .01] = 0
    k8 = np.uint8(np.clip(clean_state.astype(float)*(1-.22*foot_shadow[..., None]), 0, 255))
    k8 = blend(k8, sign_photo, sign_restore)
    save_frame(8, k8, (solver_roi > 0) | (sign_restore > 0) | (total_alpha > 0) | (a_protect > 0) | (foot_shadow > 0))
    k9 = clean_state
    save_frame(9, k9, (sign_restore > 0) | (foot_shadow > 0))
    cv2.imwrite(str(out / "B-complete-background-removal-mask.png"), full_B)
    cv2.imwrite(str(out / "B-complete-solver-rectangle-mask.png"), solver_roi)
    cv2.imwrite(str(out / "TOTAL-protected-shape-and-shadow.png"), total_guard)
    cv2.imwrite(str(out / "B-sign-restoration-alpha.png"), np.uint8(sign_restore*255))
    records["local_background_repairs"].append({"region": "B tray and separate sign background",
         "mask_sha256": sha(out / "B-complete-background-removal-mask.png"),
         "source_felt_photo_sha256": sha(dock / "background-with-A-removed.png"), "warp": felt_warp.tolist(),
         "source_felt_quad": felt_source_quad.tolist(), "target_felt_quad": felt_target_quad.tolist(),
         "solver_rectangle_mask_sha256": sha(out / "B-complete-solver-rectangle-mask.png"),
         "method": "Fully photographed felt crop resampled for texture and Poisson blended; entire solved rectangle retained. Restore opaque foreground A exactly and unmatte its antialiased edges from the former B background. Restore exact TOTAL wood with feathered original shadow. Retain B sign as a separate tight foreground layer in k08 only, completing a narrow green-occluded wood-base strip from local wood pixels.",
         "B_sign_completed_pixels": int(np.count_nonzero(green_on_sign))})
    k10, last_mask = add_paper(k9, A_quad, text="8")
    save_frame(10, k10, last_mask)
    # Restore k00/k01 bytes exactly from their reviewed originals.
    shutil.copy2(item / "design/first-02.png", out / "k00.png")
    shutil.copy2(dock / "k01.png", out / "k01.png")
    for row in records["frames"]:
        row["sha256"] = sha(out / row["path"])
    records["limits"] = ["All cumulative frames are unreviewed until a complete independent gate.",
                          "New paper props and exposed B felt are locally constructed photographic candidates.",
                          "Green-ball partial source occlusion, projected scale and receiving-well support require native inspection."]
    (out / "provenance.json").write_text(json.dumps(records, indent=2)+"\n")
    thumbs = []
    for index in range(11):
        tile = cv2.resize(cv2.imread(str(out / f"k{index:02d}.png")), (640, 360))
        cv2.putText(tile, f"k{index:02d}", (8, 28), cv2.FONT_HERSHEY_SIMPLEX, .8, (255, 255, 255), 2)
        thumbs.append(tile)
    thumbs.append(np.zeros_like(thumbs[0]))
    preview = np.concatenate([np.concatenate(thumbs[i:i+2], axis=1) for i in range(0, 12, 2)], axis=0)
    cv2.imwrite(str(out / "preview.jpg"), preview)
    print(json.dumps({"output": str(out), "frames": len(records["frames"]), "balls": records["green_balls"],
                      "outside_step_changes": [row.get("changes_outside_step_mask", 0) for row in records["frames"]]}, indent=2))


if __name__ == "__main__":
    main()
