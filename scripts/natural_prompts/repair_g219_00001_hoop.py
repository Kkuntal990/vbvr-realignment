"""Offline G219 crop repair: retain the real complete donor hoop, protect coasters."""
from pathlib import Path
import hashlib
import json
import shutil

import cv2
import numpy as np

BASE = Path(__file__).resolve().parents[2]
RUN = BASE / 'outputs/omni-photoreal/runs/codex-eval500-20261005'
ITEM = RUN / 'G-219/00001'
ASSETS = ITEM / 'design/hoop-patch-repair'
ARCHIVE = ITEM / 'review/archive/clipped-anchor-01'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def save(p, value):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value, indent=2) + '\n')


def main():
    first = ITEM / 'design/k00.png'
    donor_path = ITEM / 'design/edit-01.png'
    assert sha(first) == 'ef9f03017cd9915712f3dff22a3f162723279c00eec46f637ba5666b855292cc'
    assert sha(donor_path) == 'e697c60a7477cc534c99a80f73f67252338ff358dba3e838e41a4d86d9095a2f'
    request_hashes = {str(p.relative_to(ITEM)): sha(p) for p in (ITEM / 'calls').glob('*/*request*.json')}
    ASSETS.mkdir(parents=True, exist_ok=True)
    if not ARCHIVE.exists():
        ARCHIVE.mkdir(parents=True)
        names = ['anchor-plan.json', 'design/k01.png', 'design/steps.json',
                 'design/composition-record.json', 'review/keyframes-request.json',
                 'review/keyframes-verdict.json']
        copied = {}
        for name in names:
            src = ITEM / name
            if src.exists():
                dest = ARCHIVE / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)
                copied[name] = sha(dest)
        save(ARCHIVE / 'archive-hashes.json', copied)
        save(ARCHIVE / 'inspection.json', {'result': 'rejected cropped endpoint',
             'evidence': 'The old patch150<=y<320 cuts off the upper arc of a complete donor ring at y87–284, leaving a U-shaped marker.'})
    assert sha(ARCHIVE / 'design/k01.png') == '0a1292b22cdcfb748871fba5a154722246832fc29076baf6bb618d5f680ef2dc'
    save(ITEM / 'review/keyframes-verdict.json', {'approve': False,
         'status': 'pending_independent_review', 'reviewer': 'composition worker',
         'evidence': ['Clipped endpoint archived; local repair underway.']})

    original = cv2.imread(str(first))
    donor = cv2.imread(str(donor_path))
    assert original.shape == donor.shape == (720, 1280, 3)
    hsv = cv2.cvtColor(donor, cv2.COLOR_BGR2HSV)
    b, g, r = cv2.split(donor.astype(np.int16))
    yy, xx = np.indices(original.shape[:2])
    mask = (((hsv[:, :, 0] < 7) | (hsv[:, :, 0] > 173)) &
            (r - g > 45) & (r - b > 40) &
            (xx > 400) & (xx < 630) & (yy > 75) & (yy < 300)).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    mask = (labels == 1 + np.argmax(stats[1:, 4])).astype(np.uint8)
    contours, hierarchy = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_NONE)
    outer_i = max(range(len(contours)), key=lambda i: cv2.contourArea(contours[i]))
    hole_i = int(hierarchy[0][outer_i][2])
    assert hole_i >= 0
    outer, inner = cv2.fitEllipse(contours[outer_i]), cv2.fitEllipse(contours[hole_i])
    assert min(inner[1]) > 175
    assert max(outer[1]) < 205

    # The donor is already positioned correctly. Extract its real local shadow
    # as attenuation relative to the original wood, not as a donor background crop.
    distance = cv2.distanceTransform(1 - mask, cv2.DIST_L2, 5)
    band = (distance > 0) & (distance < 10)
    light0 = cv2.GaussianBlur(cv2.cvtColor(original, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 1.5)
    light1 = cv2.GaussianBlur(cv2.cvtColor(donor, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 1.5)
    shadow = np.clip(1 - light1 / np.maximum(light0, 1), 0, .55)
    shadow *= band * np.clip(1 - distance / 10, 0, 1)
    shadow = cv2.GaussianBlur(shadow.astype(np.float32), (0, 0), .8)
    shadow[mask > 0] = 0

    protected = np.zeros_like(mask)
    boxes = [[465, 136, 570, 242], [832, 123, 963, 257],
             [680, 388, 809, 507], [680, 539, 811, 675]]
    for x0, y0, x1, y1 in boxes:
        protected[y0:y1, x0:x1] = 1
    assert not np.any(mask[protected > 0])
    shadow[protected > 0] = 0
    result = np.rint(original.astype(np.float32) * (1 - shadow[:, :, None])).clip(0, 255).astype(np.uint8)
    result[mask > 0] = donor[mask > 0]
    result[protected > 0] = original[protected > 0]
    assert np.array_equal(result[protected > 0], original[protected > 0])
    cv2.imwrite(str(ITEM / 'design/k01.png'), result)
    for name, arr in [('donor-hoop-mask.png', mask * 255),
                      ('contact-shadow-matte.png', np.rint(shadow * 255).astype(np.uint8)),
                      ('protected-coasters.png', protected * 255)]:
        cv2.imwrite(str(ASSETS / name), arr)

    # Correct only local composition geometry; the successful edit prompt and
    # immutable API request bodies remain byte-for-byte unchanged.
    anchor = json.loads((ITEM / 'anchor-plan.json').read_text())
    old_anchor = json.loads((ARCHIVE / 'anchor-plan.json').read_text())
    anchor['anchors'][0]['patch_boxes'] = [[405, 75, 625, 300]]
    anchor['objects'][0]['box'] = [467, 137, 566, 238]
    anchor['objects'][1]['box'] = [834, 127, 958, 250]
    assert anchor['anchors'][0]['edit_prompt'] == old_anchor['anchors'][0]['edit_prompt']
    save(ITEM / 'anchor-plan.json', anchor)
    assert request_hashes == {n: sha(ITEM / n) for n in request_hashes}
    assert sha(first) == 'ef9f03017cd9915712f3dff22a3f162723279c00eec46f637ba5666b855292cc'
    assert sha(ITEM / 'design/steps.json') == sha(ARCHIVE / 'design/steps.json')
    record = {'method': 'complete real donor hoop with protected original coasters',
        'script': str(Path(__file__).relative_to(BASE)), 'script_sha256': sha(Path(__file__)),
        'source_sha256': sha(first), 'donor_sha256': sha(donor_path),
        'donor': str(donor_path.relative_to(BASE)), 'transform': [[1, 0, 0], [0, 1, 0]],
        'donor_outer_ellipse': outer, 'donor_inner_ellipse': inner,
        'minimum_inner_diameter_px': min(inner[1]), 'square_diagonal_px_approx': 134,
        'old_anchor_plan_sha256': sha(ARCHIVE / 'anchor-plan.json'),
        'new_anchor_plan_sha256': sha(ITEM / 'anchor-plan.json'),
        'old_composition_sha256': sha(ARCHIVE / 'design/composition-record.json'),
        'old_steps_sha256': sha(ARCHIVE / 'design/steps.json'),
        'steps_sha256': sha(ITEM / 'design/steps.json'),
        'api_request_sha256_unchanged': request_hashes,
        'mask_sha256': {p.name: sha(p) for p in ASSETS.glob('*.png')},
        'frames': {'k00.png': sha(first), 'k01.png': sha(ITEM / 'design/k01.png')},
        'protected_original_coaster_pixels_changed': 0,
        'shadow_method': 'Donor/original low-pass luminance ratio within10px of actual hoop, applied as attenuation to original wood; no donor wood patch.',
        'status': 'pending independent review', 'paid_calls': 0}
    save(ASSETS / 'repair-record.json', record)
    save(ITEM / 'design/composition-record.json', record)
    import run_stepwise_repairs as stepwise
    stepwise.ROOT = RUN
    stepwise.preview(ITEM, json.loads((ITEM / 'design/steps.json').read_text()))
    q = json.loads((ITEM / 'review/keyframes-request.json').read_text())
    save(ITEM / 'review/keyframes-verdict.json', {'approve': False,
        'status': 'pending_independent_review',
        'reviewer': 'composition worker /root/triplet_review_a; separate independent gate required',
        'frame_sha256': q['frame_sha256'], 'steps_sha256': q['steps_sha256'],
        'evidence': ['Complete hoop restored; exact original coasters protected.'], 'issues': [],
        'repair_record': str((ASSETS / 'repair-record.json').relative_to(BASE))})
    print(json.dumps({'item': 'G-219/00001', 'frames': record['frames'],
                      'minimum_inner_diameter_px': min(inner[1]), 'protected_changes': 0}))


if __name__ == '__main__':
    main()
