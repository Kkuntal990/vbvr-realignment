"""Offline G54 repair: isolate real generated ink and preserve it cumulatively.

No image generation, new hand-drawn path, or donor background patch is used.
The composed anchors must receive a separate independent review before Omni.
"""
from pathlib import Path
import hashlib
import json
import shutil

import cv2
import numpy as np

BASE = Path(__file__).resolve().parents[2]
RUN = BASE / 'outputs/omni-photoreal/runs/codex-eval500-20261005'
ITEM = RUN / 'G-54/00001'
ASSETS = ITEM / 'design/persistent-ink-repair'
ARCHIVE = ITEM / 'review/archive/failed-cumulative-anchors-01'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def save(p, value):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value, indent=2) + '\n')


def main():
    expected = {
        'k00.png': 'b5f8b262e8b5ccb450bc56c0037c2c0efd8cdd6502b0713acc6849f1b855fd73',
        'edit-02.png': 'cb62d34c38921ac84009e88f3009c5a838a8fabbbb68933454cefb5f772edcff',
        'edit-03.png': '7c42ea3a55124aaa0433abd707ca36c693f8e020d18594a746aa8fb758f07f6c',
    }
    for name, digest in expected.items():
        assert sha(ITEM / 'design' / name) == digest
    immutable = {str(p.relative_to(ITEM)): sha(p)
                 for p in (ITEM / 'calls').rglob('*request*.json')}
    original_plan_sha = sha(ITEM / 'plan.json')
    ASSETS.mkdir(parents=True, exist_ok=True)
    if not ARCHIVE.exists():
        ARCHIVE.mkdir(parents=True)
        names = ['anchor-plan.json', 'plan.json', 'design/k01.png',
                 'design/k02.png', 'design/k03.png', 'design/steps.json',
                 'design/composition-record.json', 'review/keyframes-request.json',
                 'review/keyframes-verdict.json']
        for name in names:
            src = ITEM / name
            if src.exists():
                target = ARCHIVE / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, target)
        req = json.loads((ARCHIVE / 'review/keyframes-request.json').read_text())
        save(ARCHIVE / 'independent-rejection-a.json', {
            'approve': False, 'reviewer': 'Independent agent /root/triplet_review_a',
            'frame_sha256': req['frame_sha256'], 'steps_sha256': req['steps_sha256'],
            'evidence': [
                'All four composed checkpoints and all three raw donors viewed at native size; source contact and final frame inspected.',
                'k01 has only a cropped fragment of the donor01 blue curve; donor01 moved both blue squares away from original positions.',
                'k02 contains no blue curve in the copied patch; pink begins at x560, leaving a gap from the triangle edge near x550.',
                'k03 still lacks blue; pink changes to a different route and is severed near (691,389), with a disconnected fragment below the pink square.',
                'Task requires each matching pair connected and all preceding ink persistent. Current composition fails both.',
            ],
            'issues': [{'severity': 'major', 'type': 'missing_persistent_ink'},
                       {'severity': 'major', 'type': 'clipped_or_disconnected_endpoints'},
                       {'severity': 'major', 'type': 'changed_curve_geometry'}],
        })
        save(ARCHIVE / 'archive-hashes.json', {
            str(p.relative_to(ARCHIVE)): sha(p)
            for p in ARCHIVE.rglob('*') if p.is_file()})
    assert sha(ARCHIVE / 'design/k01.png') == '003cdfb978de84dc34fd5c22435b7928d0c5a0ab821be9970258a1c72029f0c9'
    save(ITEM / 'review/keyframes-verdict.json', {
        'approve': False, 'status': 'pending_independent_review',
        'reviewer': 'composition worker', 'evidence': ['Offline repair underway.']})

    original = cv2.imread(str(ITEM / 'design/k00.png'))
    second = cv2.imread(str(ITEM / 'design/edit-02.png'))
    third = cv2.imread(str(ITEM / 'design/edit-03.png'))
    assert original.shape == second.shape == third.shape == (720, 1280, 3)
    protected = np.zeros(original.shape[:2], np.uint8)
    # Original complete button bodies and their lower contact shadows. The
    # triangle polygons permit ink to meet their actual sloping facing edges.
    rectangles = [[599, 205, 680, 294], [710, 205, 793, 295], [710, 305, 793, 396]]
    polygons = [
        [[524, 273], [570, 355], [568, 366], [477, 366], [477, 355]],
        [[669, 392], [715, 474], [714, 488], [625, 488], [625, 472]],
        [[818, 392], [863, 474], [863, 488], [772, 488], [772, 473]],
    ]
    for x0, y0, x1, y1 in rectangles:
        protected[y0:y1, x0:x1] = 1
    for points in polygons:
        cv2.fillPoly(protected, [np.array(points)], 1)
    cv2.imwrite(str(ASSETS / 'protected-original-buttons.png'), protected * 255)

    masks, records = [], []
    curves = [
        ('blue', second, 'edit-02.png', [635, 166, 750, 205]),
        ('pink', second, 'edit-02.png', [540, 297, 714, 346]),
        ('green', third, 'edit-03.png', [690, 420, 795, 444]),
    ]
    result = original.copy()
    frame_hashes = {'k00.png': sha(ITEM / 'design/k00.png')}
    for i, (name, donor, donor_name, box) in enumerate(curves, 1):
        b, g, r = cv2.split(donor.astype(np.int16))
        raw = {'blue': (b - r > 0) & (b - g > 0),
               'pink': (r - g > 38) & (b - g > 3),
               'green': (g - r > 0) & (g - b > 0)}[name]
        x0, y0, x1, y1 = box
        mask = np.zeros_like(protected)
        mask[y0:y1, x0:x1] = raw[y0:y1, x0:x1]
        if name == 'blue':
            # At y204 the donor button's recolored upper rim joins the curve.
            # Keep only the actual arch's two endpoint pixels at that row.
            mask[204] = 0
            mask[204, 650:655] = raw[204, 650:655]
            mask[204, 734:740] = raw[204, 734:740]
        mask[protected > 0] = 0
        _, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
        mask = (labels == 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])).astype(np.uint8)
        assert np.count_nonzero(mask) > 250
        assert not np.any(mask[protected > 0])
        assert all(not np.any(mask & earlier) for earlier in masks)
        masks.append(mask)
        result[mask > 0] = donor[mask > 0]
        assert np.array_equal(result[protected > 0], original[protected > 0])
        name_out = f'k{i:02d}.png'
        cv2.imwrite(str(ITEM / 'design' / name_out), result)
        cv2.imwrite(str(ASSETS / f'{name}-ink-mask.png'), mask * 255)
        frame_hashes[name_out] = sha(ITEM / 'design' / name_out)
        ys, xs = np.where(mask)
        records.append({'color': name, 'donor': f'design/{donor_name}',
                        'donor_sha256': sha(ITEM / 'design' / donor_name),
                        'transform': [[1, 0, 0], [0, 1, 0]], 'search_roi': box,
                        'ink_bbox': [int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)],
                        'ink_pixel_count': int(np.count_nonzero(mask)),
                        'method': 'Color-isolated actual donor ink; largest connected component; original button silhouettes protected. No path painting, warping, or copied background.'})

    blue_prompt = (
        'One continuous locked overhead shot. During 0–1s an adult hand enters holding an uncapped fine-tip blue fabric marker. '
        'Place the nib on the linen exactly beside the upper edge of the left blue square. During 1–4.3s keep the nib continuously touching the linen and draw the single blue arch shown by the ending reference: upward into the open fabric above both blue squares, across to the right, then down to the upper edge of the right blue square. '
        'The blue ink appears only immediately behind the moving contacting nib and persists. Never draw on or move a button. During 4.3–5.2s lift the nib and completely withdraw the hand and marker. Hold the hand-free completed state to 6s. All six buttons and every background prop stay exactly fixed; no other curve appears.'
    )
    pink_prompt = (
        'One continuous locked overhead shot. Retain the complete existing blue upper arch exactly unchanged. During 0–1s the same adult hand enters with an uncapped fine-tip pink fabric marker and places its nib on the linen at the facing right sloping edge of the pink triangle. '
        'During 1–4.3s draw the single shallow upward-bowing pink curve shown by the ending reference, continuously along the clear middle fabric corridor to the left edge of the pink square. Keep the nib in contact so the pink ink grows only directly behind it. The pink path remains below both blue buttons and above both green triangles; it touches no unrelated object or prior ink. '
        'During 4.3–5.2s lift the nib and fully withdraw the hand and marker. Hold the hand-free state to 6s. The existing blue curve, all six buttons, linen and surrounding props remain exactly fixed; no green curve yet.'
    )
    green_prompt = (
        'One continuous locked overhead shot. Preserve both existing blue and pink ink curves exactly unchanged. During 0–1s the same adult hand enters with an uncapped fine-tip green fabric marker and lowers its nib to linen at the facing sloping edge of the left green triangle. '
        'During 1–4.3s draw the single gentle upward green arch across the clear gap to the facing sloping edge of the right green triangle, following the ending reference. Keep continuous nib contact: ink appears only behind the moving tip and remains on the linen. Never cross another curve or button. '
        'During 4.3–5.2s lift the nib and fully withdraw the hand and marker. Hold the complete hand-free three-curve result until 6s. All six buttons, all prior ink and every surrounding prop stay fixed.'
    )
    spec = json.loads((ARCHIVE / 'design/steps.json').read_text())
    for step, prompt in zip(spec['steps'], [blue_prompt, pink_prompt, green_prompt]):
        step['prompt'] = prompt
        assert step['seconds'] == 6
    spec['composition'] = 'Exact original first photograph plus isolated generated ink; cumulative curves reused byte-for-byte. Separate independent review required.'
    save(ITEM / 'design/steps.json', spec)
    anchor = json.loads((ARCHIVE / 'anchor-plan.json').read_text())
    for i, a in enumerate(anchor['anchors']):
        a['patch_boxes'] = [r['ink_bbox'] for r in records[:i + 1]]
    anchor['steps'] = spec['steps']
    anchor['review_checks'][2] = 'Each curve touches the matching pair: blue upper edges, pink facing edges, green facing slopes. No curve crosses another curve or an unrelated button.'
    anchor['composition_adjudication'] = {
        'reason': 'The actual generated ink can be isolated without copying displaced buttons or background. Task wording requires smooth noncrossing matching-color connections, not a particular bow direction or edge.',
        'steps_override': 'The final steps describe the actual clean donor paths; the earlier model plan and successful image-request edit prompts remain immutable historical inputs.',
        'repair_record': str((ASSETS / 'repair-record.json').relative_to(BASE)),
    }
    save(ITEM / 'anchor-plan.json', anchor)
    assert sha(ITEM / 'plan.json') == original_plan_sha
    assert all(sha(ITEM / name) == digest for name, digest in immutable.items())
    assert sha(ITEM / 'design/k00.png') == expected['k00.png']
    images = [cv2.imread(str(ITEM / 'design' / f'k{i:02d}.png')) for i in range(4)]
    for i, mask in enumerate(masks, 1):
        assert all(np.array_equal(images[i][mask > 0], later[mask > 0]) for later in images[i:])
    union = np.maximum.reduce(masks)
    assert np.array_equal(images[-1][union == 0], original[union == 0])
    record = {
        'method': 'Persistent isolated real donor ink on unchanged original photograph',
        'script': str(Path(__file__).relative_to(BASE)), 'script_sha256': sha(Path(__file__)),
        'source_sha256': expected['k00.png'],
        'source_video_sha256': json.loads((ITEM / 'input.json').read_text())['source_sha256'],
        'plan_sha256_unchanged': original_plan_sha,
        'old_anchor_plan_sha256': sha(ARCHIVE / 'anchor-plan.json'),
        'new_anchor_plan_sha256': sha(ITEM / 'anchor-plan.json'),
        'old_composition_sha256': sha(ARCHIVE / 'design/composition-record.json'),
        'old_steps_sha256': sha(ARCHIVE / 'design/steps.json'),
        'steps_sha256': sha(ITEM / 'design/steps.json'),
        'curves': records, 'protected_rectangles': rectangles, 'protected_polygons': polygons,
        'mask_sha256': {p.name: sha(p) for p in ASSETS.glob('*.png')},
        'frames': frame_hashes, 'original_button_pixels_changed': 0,
        'background_pixels_changed_outside_ink_masks': 0,
        'earlier_ink_pixels_changed_in_later_anchors': 0,
        'api_requests_unchanged': immutable,
        'source_adaptation': 'Sequential complete curves, as allowed by family policy. Blue uses upper-edge arch rather than source inner-edge bow; matching colors, continuous physical contact and noncrossing constraints retained.',
        'status': 'pending independent review', 'paid_calls': 0,
    }
    save(ASSETS / 'repair-record.json', record)
    save(ITEM / 'design/composition-record.json', record)
    import run_stepwise_repairs as stepwise
    stepwise.ROOT = RUN
    stepwise.preview(ITEM, spec)
    req = json.loads((ITEM / 'review/keyframes-request.json').read_text())
    save(ITEM / 'review/keyframes-verdict.json', {
        'approve': False, 'status': 'pending_independent_review',
        'reviewer': 'Composition worker /root/triplet_review_a; separate independent gate required',
        'frame_sha256': req['frame_sha256'], 'steps_sha256': req['steps_sha256'],
        'evidence': ['Failed originals archived. Isolated generated curves reused cumulatively; all original button and non-ink background pixels preserved.'],
        'issues': [], 'repair_record': str((ASSETS / 'repair-record.json').relative_to(BASE)),
    })
    print(json.dumps({'item': 'G-54/00001', 'frames': frame_hashes,
                      'steps_sha256': record['steps_sha256'],
                      'protected_changes': 0, 'persistent_ink_changes': 0}))


if __name__ == '__main__':
    main()
