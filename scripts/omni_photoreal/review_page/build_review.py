"""Build media + data for the smoke-20260925 review page."""
import json, subprocess
from pathlib import Path

RUNS = [Path('/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/omni-photoreal/runs/smoke-20260925'),
        Path('/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/omni-photoreal/runs/family-G-3')]
OUT = Path('/private/tmp/claude-501/-Users-kuntalkokate-svcl-projects-vbvr-realignment/213fcf9e-32d3-4120-8406-cf013ddf375a/scratchpad/review')
MEDIA = OUT / 'media'

ARMS = {
    'faithful': 'Keep-everything prompt, no reference image',
    'camera': '"Film it for real" prompt, no reference image',
    'camera+plate': '"Film it for real" + photographic opening frame as reference',
    'camera+plate+still': 'as above + "nothing moves after the last movement"',
    'camera+plate+trim': 'photo reference + still tail cut from the guide',
    'camera+plate+trim+still': 'photo reference + tail cut + stillness clause',
    'camera+bgplate+still': 'room-only photo reference (objects removed) + stillness clause',
    'camera+plates2+still': 'photographic first AND last frames as references + stillness clause',
    'camera+frames+still': 'photographic first/last frames as frame roles + stillness clause',
    'camera2+still': '"Film it for real" (no tripod wording) + stillness clause, no reference image',
    'transfer:transfer': 'NEW: natural first frame split into a room plate + object cut-outs, sent as references; Omni edits the Blender motion',
    'transfer:text': 'NEW: the same natural design described in words only (no images)',
    'transfer:firstframe': 'NEW: the whole natural first frame declared as the first frame of the edit (undocumented form)',
    'transfer:transfer+persist': 'NEW + clause: every object stays in view and moves only when carried',
    'transfer:objects+persist': 'NEW: object cut-outs only (no room plate) + persistence clause',
    'transfer:transferset': 'NEW: room plate + cut-outs showing each kind as a full set (count-accurate)',
    'transfer:text+clean': 'NEW: natural design in words, on the guide with the answer outlines removed',
    'camera3+clean+still': 'Replacement-free "remake as real footage" prompt, on the cleaned guide',
    'transfer:text+clean+hands': 'NEW: a baker\'s hands replace the gantry (words only, cleaned guide)',
}
G3 = {
    'attempt-01': 'Extra bowl and extra tin appear; row order wrong.',
    'attempt-02': 'Bowls end in the right order, but extra bowls sit in front of the row and the tins are out of order.',
    'attempt-03': 'Final row is right, but the small bowl vanishes after about 2.5 s and a large bowl vanishes at the end; the opening is re-staged and zoomed.',
    'attempt-04': 'Frame 0 already has five bowls and four tins.',
    'attempt-06': 'Extra dishes at frame 0; camera zoomed in.',
    'attempt-08': 'Best so far: real pick-and-place robot, final row right. But the small bowl pops in at about 2 s, the tins change size to make a neat progression, and the Blender answer outlines stay on the table.',
    'attempt-09': 'Final row has only two bowls and two tins, in the wrong order.',
    'attempt-10': 'Frame 0 has about five bowls and four tins.',
    'attempt-11': 'A fourth tin at the start; one tin is still stranded below the row at the end.',
    'attempt-22': 'Hands: very natural close-up footage, but extra tins and no final row.',
    'attempt-23': 'Hands: natural; ends with bowls and tins side by side but not one sorted row.',
    'attempt-24': 'Hands, overhead view: about four bowls and six tins; ends clustered.',
    'attempt-25': 'Hands, side view: three bowls in a row at the end, tins scattered and one extra.',
}

NOTES = {  # verified by eye in this session
    'O-24/00000/attempt-01': 'Near-identical to the Blender render. Around 4–5 s two standing dominoes in the middle twist into each other and settle back.',
    'O-24/00000/attempt-02': 'The grey void became a real room. A tripod appears under the table (from the word "tripod"). A third domino falls; the chain should stop after two.',
    'O-24/00000/attempt-03': 'Most camera-like O-24 draw. Near the end a ninth domino stands at the start of the chain.',
    'O-24/00000/attempt-05': 'No movement after the cascade, but the extra domino at the start of the chain is back in the last frame.',
    'O-24/00000/attempt-09': 'The opening layout is wrong: three dominoes, gap, five (should be two, gap, six), copied from the reference image\'s ghost patches.',
    'O-62/00000/attempt-01': 'Looks like real footage. The flight matches; at the end the ball lands and rolls away, while the Blender ball vanishes into the ground (the original task lets it fall through).',
    'G-21/00000/attempt-01': 'The blue backdrop became a second red curtain, and at the end the curtain valance is back at the top. The three objects end the same.',
    'O-39/00000/attempt-01': 'From the contact sheet: the maze holds, but most of the path markers never appear.',
    'O-24/00000/attempt-16': 'A real parlor (green banker\'s lamp, bookshelf, leather chair). The whole chain falls: the gap does not stop it.',
    'O-24/00000/attempt-17': 'Same look as draw 16; the whole chain falls again.',
    'O-15/00000/attempt-06': 'Real billiard parlor. The ball follows the guide\'s position frame by frame, with no second ball.',
    'O-62/00000/attempt-06': 'Foggy concrete lot, forest, real mast. The flight matches the guide; at the end the ball lands and rolls (the Blender ball vanishes).',
    'O-39/00000/attempt-06': 'Farm-field corn maze from above. Corn markers appear along part of the route.',
    'O-39/00000/attempt-07': 'The walker crosses the maze to the exit tyre; one frame may show a second person (check); few markers appear.',
    'G-21/00000/attempt-06': 'Attic puppet theatre. The curtain drops and rises; the three objects are unchanged; it ends raised rather than gone.',
    'G-21/00000/attempt-07': 'As draw 6; the objects show through the half-lowered curtain.',
}
IMPORTANT_ROLES = ('moves', 'changes', 'marker')
NOTES['G-3/00001/attempt-07'] = 'Hands: natural, but extra triangles; no single row at the end.'
NOTES['G-3/00001/attempt-08'] = 'Hands, overhead: extra triangles and squares; partial row.'
for a, note in G3.items():
    NOTES[f'G-3/00000/{a}'] = note
PLATES = {'+plate': ['plate'], '+bgplate': ['plate-background'], '+plates2': ['plate', 'plate-last'], '+frames': ['plate', 'plate-last']}

def sh(cmd):
    subprocess.run(cmd, check=True)

draws, blocked, plates_done = [], [], set()
for result_path in sorted(p for RUN in RUNS for p in RUN.glob('*/*/attempt-*/result.json')):
    a = result_path.parent
    item_dir = a.parent
    r = json.loads(result_path.read_text())
    key = f"{r['item']}/{a.name}"
    if r.get('status') == 'not_sent':
        continue
    if r.get('status') != 'ok':
        blocked.append({'key': key, 'item': r['item'], 'attempt': a.name, 'arm': r.get('arm', ''), 'error': r.get('error', '')[:160]})
        continue
    slug = f"{r['item'].replace('/', '_')}_{a.name}"
    guide = item_dir / (r['guide'] if isinstance(r.get('guide'), str) else 'guide/guide.mp4')
    clip = MEDIA / f'{slug}.mp4'
    if not clip.exists():
        sh(['ffmpeg', '-v', 'error', '-y', '-i', str(guide), '-i', str(a / 'omni.mp4'),
            '-filter_complex', '[0:v]scale=640:360,setsar=1[g];[1:v]scale=640:360,setsar=1[d];[g][d]vstack=inputs=2[v]',
            '-map', '[v]', '-map', '1:a?', '-c:v', 'libx264', '-preset', 'slow', '-crf', '27', '-pix_fmt', 'yuv420p',
            '-c:a', 'aac', '-b:a', '64k', '-movflags', '+faststart', '-shortest', str(clip)])
    poster = MEDIA / f'{slug}.jpg'
    if not poster.exists():
        dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(clip)], capture_output=True, text=True).stdout)
        sh(['ffmpeg', '-v', 'error', '-y', '-ss', f'{dur * 0.55:.2f}', '-i', str(clip), '-frames:v', '1', '-q:v', '5', str(poster)])
    arm = r.get('arm', 'faithful')
    refs = []
    design_path = item_dir / 'design' / 'design.json'
    design = json.loads(design_path.read_text()) if design_path.exists() else None
    if arm.startswith('transfer:'):
        wanted = []
        if arm == 'transfer:transfer':
            wanted = [('environment.png', 'Room plate (objects removed)')] + [
                (p.name, 'Object cut-out') for p in sorted((item_dir / 'design').glob('object-*.png'))]
        elif arm == 'transfer:firstframe':
            wanted = [('natural_first.png', 'Natural first frame')]
        for fname, label in wanted:
            name = f"{r['item'].replace('/', '_')}_design_{fname.replace('.png', '')}.jpg"
            if name not in plates_done:
                sh(['ffmpeg', '-v', 'error', '-y', '-i', str(item_dir / 'design' / fname), '-vf', 'scale=480:-2', '-q:v', '4', str(MEDIA / name)])
                plates_done.add(name)
            refs.append({'file': f'media/{name}', 'label': label})
    for tag, folders in ({} if arm.startswith('transfer:') else PLATES).items():
        if arm.split('+still')[0].endswith(tag) or f'{tag}+' in arm + '+':
            for f in folders:
                src = item_dir / f / 'plate.png'
                name = f"{r['item'].replace('/', '_')}_{f}.jpg"
                if src.exists():
                    if name not in plates_done:
                        sh(['ffmpeg', '-v', 'error', '-y', '-i', str(src), '-vf', 'scale=480:-2', '-q:v', '4', str(MEDIA / name)])
                        plates_done.add(name)
                    refs.append({'file': f'media/{name}', 'label': {'plate': 'Opening frame', 'plate-background': 'Room only', 'plate-last': 'Final frame'}[f]})
            break
    gates = json.loads((a / 'gates.json').read_text()) if (a / 'gates.json').exists() else {}
    review = json.loads((a / 'review.json').read_text()) if (a / 'review.json').exists() else {}
    scene = json.loads((item_dir / 'scene.json').read_text())
    review_counts = review.get('count_mismatch') or []
    if design and arm.startswith('transfer:'):
        keep = [o['real_object'].lower() for o in design['objects'] if o['role'] in IMPORTANT_ROLES]
        review_counts = [c for c in review_counts if any(k in c.lower() for k in keep)]
        review = dict(review, count_mismatch=review_counts)
    draws.append({
        'key': key, 'slug': slug, 'item': r['item'], 'family': r['item'].split('/')[0], 'attempt': a.name,
        'group': 'new' if arm.startswith('transfer:') else 'earlier',
        'design_setting': design['setting'] if design and arm.startswith('transfer:') else '',
        'arm': arm, 'arm_text': ARMS.get(arm, arm), 'clip': f'media/{slug}.mp4', 'poster': f'media/{slug}.jpg',
        'refs': refs, 'scene': scene['scene'], 'prompt': r['prompt'], 'seconds': r.get('elapsed_s'),
        'gate_flags': [f for f in gates.get('flags', []) if f != 'barely_restyled'],
        'hard_flags': [f for f in gates.get('flags', []) if f in ('cut', 'camera_reframed')],
        'barely_restyled': 'barely_restyled' in gates.get('flags', []),
        'gate_numbers': {k: gates.get(k) for k in ('outside_window_share', 'outcome_extra', 'outcome_missing', 'motion_iou', 'camera_drift_px')},
        'review': {k: review.get(k) for k in ('count_mismatch', 'added_in_draw', 'missing_in_draw', 'same_ending', 'ending_difference', 'realism', 'realism_problems',
                                                'version', 'added_or_duplicated', 'missing', 'motion_similar', 'motion_notes', 'physically_plausible', 'physics_notes', 'same_outcome', 'outcome_notes', 'flags')},
        'auto_pass': (None if review.get('version') != 2 else (not [f for f in gates.get('flags', []) if f in ('cut', 'camera_reframed')] and not review.get('flags'))),
        'note': NOTES.get(key, ''),
    })
data = {'run': 'smoke-20260925', 'draws': draws, 'blocked': blocked}
(OUT / 'review-data.json').write_text(json.dumps(data, indent=1, ensure_ascii=False))
total = sum(p.stat().st_size for p in MEDIA.iterdir())
print(len(draws), 'draws,', len(blocked), 'blocked,', len(list(MEDIA.iterdir())), 'media files,', f'{total/1e6:.1f} MB')
print('largest', max((p.stat().st_size, p.name) for p in MEDIA.iterdir()))
