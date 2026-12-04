"""Offline, reproducible donor-annulus salvage. No model calls; gate remains pending.

Run from the repository root with .venv/bin/python. The first image and donor are
immutable. Only the donor's red annulus and normalized local contact-shadow matte
are transferred; no donor wood, dish interior, or second ramekin is copied.
"""
from pathlib import Path
import hashlib
import json
import shutil
import sys

import cv2
import numpy as np

BASE = Path(__file__).resolve().parents[2]
RUN = BASE / 'outputs/omni-photoreal/runs/codex-eval500-20261005'
ITEM = RUN / 'G-134/00001'
ASSETS = ITEM / 'design/hoop-salvage'
ARCHIVE = ITEM / 'review/archive/failed-anchor-01'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def save(p, value):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value, indent=2) + '\n')


def main():
    first = ITEM / 'design/k00.png'
    donor_path = ITEM / 'design/edit-01.png'
    assert sha(first) == '72700d90c5f1cd418c18baa107915a2963bc542e6f7601ec9121184ae24e4fed'
    ASSETS.mkdir(parents=True, exist_ok=True)
    old_files = ['design/k01.png', 'design/steps.json', 'design/composition-record.json',
                 'review/keyframes-request.json', 'review/keyframes-verdict.json']
    if not ARCHIVE.exists():
        ARCHIVE.mkdir(parents=True)
        for name in old_files:
            dest = ARCHIVE / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ITEM / name, dest)
        save(ARCHIVE / 'archive-hashes.json', {n: sha(ARCHIVE / n) for n in old_files})
    assert sha(ARCHIVE / 'design/k01.png') == '7e7782294b24b0460e25ed6bd1c975de70668cef9f5d4ea7f7133c5e30b26e36'
    save(ITEM / 'review/keyframes-verdict.json', {
        'approve': False, 'status': 'pending_independent_review',
        'reviewer': 'composition worker, not an independent gate',
        'evidence': ['The rejected files are archived; a deterministic repair is being prepared.']})

    original = cv2.imread(str(first))
    donor = cv2.imread(str(donor_path))
    assert original.shape == donor.shape == (720, 1280, 3)
    yy, xx = np.indices(original.shape[:2])
    hsv = cv2.cvtColor(donor, cv2.COLOR_BGR2HSV)
    b, g, r = cv2.split(donor.astype(np.int16))
    radius = np.hypot(xx - 869, yy - 529)
    material = (((hsv[:, :, 0] < 5) | (hsv[:, :, 0] > 173)) &
                (r - g > 35) & (r - b > 35) & (radius > 115) & (radius < 165))
    material = cv2.morphologyEx(material.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    _, labels, stats, _ = cv2.connectedComponentsWithStats(material, 8)
    material = (labels == 1 + np.argmax(stats[1:, 4])).astype(np.uint8)
    contours, hierarchy = cv2.findContours(material, cv2.RETR_TREE, cv2.CHAIN_APPROX_NONE)
    outer_i = max(range(len(contours)), key=lambda i: cv2.contourArea(contours[i]))
    hole_i = int(hierarchy[0][outer_i][2])
    assert hole_i >= 0
    outer = cv2.fitEllipse(contours[outer_i])
    inner = cv2.fitEllipse(contours[hole_i])
    assert 290 < min(outer[1]) < max(outer[1]) < 310
    assert 240 < min(inner[1]) < max(inner[1]) < 265
    # Preserve the real donor shape, including thickness and lighting, by one
    # uniform scale. This yields ~178–181px outside and ~149–152px inside.
    scale = .6
    matrix = np.array([[scale, 0, 617 - scale * inner[0][0]],
                       [0, scale, 523 - scale * inner[0][1]]], np.float32)

    # Extract only low-frequency donor contact shading, avoiding donor wood grain.
    # Estimate unshadowed local luminance along each ray outside the hoop; transfer
    # attenuation onto ORIGINAL wood instead of copying donor background pixels.
    cx, cy = outer[0]
    angles = np.linspace(-np.pi, np.pi, 720, endpoint=False).astype(np.float32)
    radii = np.arange(138, 194, dtype=np.float32)
    mapx = cx + np.cos(angles)[:, None] * radii[None, :]
    mapy = cy + np.sin(angles)[:, None] * radii[None, :]
    luminance = cv2.cvtColor(donor, cv2.COLOR_BGR2GRAY).astype(np.float32)
    smooth = cv2.GaussianBlur(luminance, (0, 0), 2.0)
    sampled = cv2.remap(smooth, mapx, mapy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    reference = np.median(sampled[:, radii >= 176], axis=1)
    angle_index = ((np.arctan2(yy - cy, xx - cx) + np.pi) * 720 / (2 * np.pi)).astype(int) % 720
    expected = reference[angle_index]
    outer_fill = np.zeros_like(material)
    cv2.drawContours(outer_fill, contours, outer_i, 1, cv2.FILLED)
    outside_distance = cv2.distanceTransform(1 - outer_fill, cv2.DIST_L2, 5)
    band = (outside_distance > 0) & (outside_distance < 12)
    attenuation = np.clip(1 - smooth / np.maximum(expected, 1), 0, .55)
    shadow = attenuation * band * np.clip(1 - outside_distance / 12, 0, 1)
    shadow = cv2.GaussianBlur(shadow.astype(np.float32), (0, 0), 1.2)
    shadow[outer_fill > 0] = 0

    # All six original dish bodies and immediate rims are protected explicitly.
    protected = np.zeros_like(material)
    for cx1, cy1, rad in [(359, 189, 155), (615, 190, 64), (866, 191, 155),
                          (617, 523, 66), (867, 529, 155)]:
        cv2.circle(protected, (cx1, cy1), rad, 1, cv2.FILLED)
    cv2.fillPoly(protected, [np.array([[359, 369], [195, 665], [518, 665]], np.int32)], 1)

    # Premultiply before interpolation so no transparent donor background bleeds.
    alpha = material.astype(np.float32)
    target_alpha = cv2.warpAffine(alpha, matrix, (1280, 720), flags=cv2.INTER_LINEAR)
    premult = cv2.warpAffine(donor.astype(np.float32) * alpha[:, :, None], matrix,
                            (1280, 720), flags=cv2.INTER_LINEAR)
    target_shadow = cv2.warpAffine(shadow, matrix, (1280, 720), flags=cv2.INTER_LINEAR)
    assert np.max(target_alpha[protected > 0]) == 0, 'Hoop touches a protected dish'
    target_shadow[protected > 0] = 0
    canvas = original.astype(np.float32) * (1 - target_shadow[:, :, None])
    canvas = canvas * (1 - target_alpha[:, :, None]) + premult
    result = np.clip(np.rint(canvas), 0, 255).astype(np.uint8)
    result[protected > 0] = original[protected > 0]
    assert np.array_equal(result[protected > 0], original[protected > 0])
    assert min(inner[1]) * scale > 145
    final = ITEM / 'design/k01.png'
    cv2.imwrite(str(final), result)
    for name, arr in [('donor-material-mask.png', material * 255),
                      ('donor-shadow-matte.png', np.rint(shadow * 255).astype(np.uint8)),
                      ('target-hoop-mask.png', np.rint(target_alpha * 255).astype(np.uint8)),
                      ('target-shadow-matte.png', np.rint(target_shadow * 255).astype(np.uint8)),
                      ('protected-original-dishes.png', protected * 255)]:
        cv2.imwrite(str(ASSETS / name), arr)
    assert sha(first) == '72700d90c5f1cd418c18baa107915a2963bc542e6f7601ec9121184ae24e4fed'
    assert sha(ITEM / 'design/steps.json') == sha(ARCHIVE / 'design/steps.json')
    record = {
        'method': 'deterministic donor-annulus salvage', 'script': str(Path(__file__).relative_to(BASE)),
        'script_sha256': sha(Path(__file__)), 'source_sha256': sha(first),
        'donor': str(donor_path.relative_to(BASE)), 'donor_sha256': sha(donor_path),
        'failed_archive': str(ARCHIVE.relative_to(BASE)),
        'old_composition_sha256': sha(ARCHIVE / 'design/composition-record.json'),
        'old_steps_sha256': sha(ARCHIVE / 'design/steps.json'),
        'steps_sha256': sha(ITEM / 'design/steps.json'),
        'anchor_plan_sha256': sha(ITEM / 'anchor-plan.json'),
        'transform': matrix.tolist(), 'uniform_scale': scale,
        'donor_outer_ellipse': outer, 'donor_inner_ellipse': inner,
        'final_outer_diameters_px': [x * scale for x in outer[1]],
        'final_inner_diameters_px': [x * scale for x in inner[1]],
        'target_center_px': [617, 523], 'target_ramekin_outer_diameter_px': 118,
        'shadow_method': 'Donor exterior luminance attenuation relative to radial local background; low-pass only; multiplied onto original wood, never pasted donor grain.',
        'mask_sha256': {p.name: sha(p) for p in ASSETS.glob('*.png')},
        'protected_original_dish_pixels_changed': int(np.any(result != original, axis=2)[protected > 0].sum()),
        'frames': {'k00.png': sha(first), 'k01.png': sha(final)},
        'status': 'pending independent review; no approval issued', 'paid_calls': 0}
    save(ASSETS / 'repair-record.json', record)
    save(ITEM / 'design/composition-record.json', record)
    import run_stepwise_repairs as steps
    steps.ROOT = RUN
    spec = json.loads((ITEM / 'design/steps.json').read_text())
    steps.preview(ITEM, spec)
    request = json.loads((ITEM / 'review/keyframes-request.json').read_text())
    save(ITEM / 'review/keyframes-verdict.json', {
        'approve': False, 'status': 'pending_independent_review',
        'reviewer': 'composition worker /root/triplet_review_a; independent reviewer B required',
        'frame_sha256': request['frame_sha256'], 'steps_sha256': request['steps_sha256'],
        'evidence': ['Deterministic repair complete; original dishes protected and failed endpoint archived.'],
        'issues': [], 'repair_record': str((ASSETS / 'repair-record.json').relative_to(BASE))})
    print(json.dumps({'item': 'G-134/00001', 'frames': record['frames'],
                      'inside_diameters': record['final_inner_diameters_px'],
                      'protected_dish_pixels_changed': record['protected_original_dish_pixels_changed']}))


if __name__ == '__main__':
    main()
